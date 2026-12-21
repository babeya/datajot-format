"""Exercise the published bytes and rebuild deliberately inconsistent test graphs."""

import io
import json
from pathlib import Path
import unittest
import warnings
import zipfile

from jsonschema import Draft202012Validator

from examples import build
from tools import datajot


HOME = Path(__file__).resolve().parents[1] / "examples/home.datajot"


def packed(content, summary=None):
    target = io.BytesIO()

    build.write(target, content, summary if summary is not None else build.manifest(content))
    target.seek(0)

    return target


def change(content, table, **changes):
    name = table + ".json"
    rows = json.loads(content[name])

    rows[0].update(changes)
    content[name] = build.encode(rows)


class FormatTests(unittest.TestCase):
    def assert_rejected(self, archive, message):
        out = io.StringIO()

        with self.assertRaisesRegex(ValueError, message):
            datajot.validate(archive, out)
        self.assertEqual(out.getvalue(), "")

    def test_examples_are_reproducible_and_lossless(self):
        Draft202012Validator.check_schema(datajot.SCHEMA)
        self.assertEqual(packed(build.payloads()).getvalue(), HOME.read_bytes())
        out = io.StringIO()
        counts = datajot.validate(HOME, out)

        self.assertEqual(counts["series"], 3)
        self.assertEqual(counts["measurements"], 6)
        self.assertEqual(out.getvalue().encode(), HOME.with_name("measurements.csv").read_bytes())
        self.assertEqual(out.getvalue().count("room,2026-01-02T07:30:00Z,21.375\n"), 2)
        with zipfile.ZipFile(HOME) as archive:
            self.assertEqual(archive.read("manifest.json"), HOME.with_name("manifest.json").read_bytes())
            self.assertEqual(archive.read("measurements/workshop.jsonl"), b"")
            members = json.loads(archive.read("chartSeries.json"))

            self.assertIsNone(members[2]["sourceRef"])
            self.assertIsNotNone(members[2]["sourceID"])
            self.assertIs(members[0]["showAverage"], False)
            self.assertIsNone(members[1]["showAverage"])

    def test_empty_snapshot(self):
        files = {f"{name}.json": b"[]" for name in datajot.CATALOGS}

        files.update({"README.txt": b"Empty snapshot", "measurements/_unassigned.jsonl": b""})
        summary = build.manifest(files)
        summary["counts"] = dict.fromkeys(summary["counts"], 0)

        self.assertEqual(datajot.validate(packed(files, summary)), summary["counts"])

    def test_version_and_manifest(self):
        files = build.payloads()

        for key, value in [("formatVersion", "2.0"), ("formatVersion", 1.0),
                           ("scope", "synced"), ("createdAt", "2026-02-29T00:00:00Z")]:
            with self.subTest(key=key):
                summary = build.manifest(files)
                summary[key] = value

                self.assert_rejected(packed(files, summary), "manifest|calendar")

        summary = build.manifest(files)
        summary["files"].append(summary["files"][0])

        self.assert_rejected(packed(files, summary), "duplicate manifest path")

    def test_counts_and_missing_stream(self):
        files = build.payloads()

        for name in ("measurements", "chartAxes"):
            summary = build.manifest(files)
            summary["counts"][name] += 1

            self.assert_rejected(packed(files, summary), "count mismatch")

        del files["measurements/workshop.jsonl"]

        self.assert_rejected(packed(files), "missing payload")

    def test_corruption_even_after_zip_crc_recomputed(self):
        files = build.payloads()
        summary = build.manifest(files)
        files["measurements/room.jsonl"] = files["measurements/room.jsonl"].replace(b"20.125", b"30.125")

        self.assert_rejected(packed(files, summary), "corrupt stream")
        files["series.json"] += b" "

        self.assert_rejected(packed(files, summary), "size mismatch")

    def test_truncated_zip_or_repeated_entry(self):
        with self.assertRaises(zipfile.BadZipFile):
            datajot.validate(io.BytesIO(HOME.read_bytes()[:-30]))

        archive = packed(build.payloads())

        with warnings.catch_warnings(), zipfile.ZipFile(archive, "a") as z:
            warnings.simplefilter("ignore", UserWarning)
            z.writestr("series.json", b"[]")

        self.assert_rejected(archive, "duplicate ZIP path")

    def test_unexpected_paths_and_redirected_streams(self):
        files = build.payloads()
        files["../extra.json"] = b"[]"

        self.assert_rejected(packed(files), "unexpected")
        files = build.payloads()

        change(files, "series", measurementsFile="measurements/outside.jsonl")
        self.assert_rejected(packed(files), "does not match")

    def test_inconsistent_links_and_kinds(self):
        cases = [
            ("series", {"categoryRef": "weather"}, "unresolved categoryRef"),
            ("categories", {"nullCollections": ["charts"]}, "marked null"),
            ("series", {"nullCollections": ["entries"]}, "entries null"),
            ("bounds", {"chartAxisRef": "left"}, "two bounds owners"),
            ("chartAxes", {"sourceRef": "room"}, "mixed axis"),
            ("chartSeries", {"ref": "member-2"}, "duplicate ref"),
            ("chartSeries", {"sourceRef": "gone"}, "unresolved sourceRef"),
            ("thresholds", {"operatorType": "=="}, "enum"),
            ("visualizations", {"showMedian": None}, "type"),
            ("units", {"additional": True}, "additionalProperties"),
        ]

        for table, patch, message in cases:
            with self.subTest(table=table, patch=patch):
                files = build.payloads()

                change(files, table, **patch)
                self.assert_rejected(packed(files), message)

    def test_future_raw_values_and_detached_links_survive(self):
        files = build.payloads()

        change(files, "visualizations", emptyAggregateFillStrategyRawValue="future")
        change(files, "chartAxes", unitRef=None, positionOverrideRawValue="future")
        change(files, "charts", densityRawValue="future")
        change(files, "chartSeries", chartTypeOverrideRawValue="future")
        self.assertEqual(datajot.validate(packed(files))["chartSeries"], 3)

    def test_invalid_lines(self):
        valid = b'{"date":"2026-01-02T07:30:00Z","value":12}\n'
        invalid = [b"\n", valid.rstrip(), valid.replace(b"12", b"true"),
                   valid.replace(b"12", b"NaN"), valid.replace(b"12", b"1e500"), valid.replace(b"12", b"1e-500"),
                   valid.replace(b"12", b'12,"value":13'), valid.replace(b"12", b"null"),
                   valid.replace(b"Z", b"+01:00"), valid.replace(b"01-02", b"02-30"),
                   valid.replace(b"12", b'1,"x":null'), b"\xff\n"]

        for line in invalid:
            with self.subTest(line=line):
                files = build.payloads()
                files["measurements/_unassigned.jsonl"] = line

                self.assert_rejected(packed(files), "line 1")

    def test_measurement_schema_agrees_with_stream_reader(self):
        validator = datajot.VALIDATOR.evolve(schema=datajot.SCHEMA["$defs"]["measurement"])

        for value in (0, 3.141592653589793, -1.5, 5e-324, None, "1", True, [1]):
            row = {"date": "2026-01-01T00:00:00.00000000001Z", "value": value}

            if validator.is_valid(row):
                self.assertEqual(datajot.measurement(build.encode(row, indent=None)), row)
            else:
                with self.assertRaises(ValueError):
                    datajot.measurement(build.encode(row, indent=None))

    def test_deflated_archive_with_identical_rows(self):
        files = build.payloads()
        files["measurements/room.jsonl"] = b'{"date":"2026-01-01T00:00:00Z","value":1}\n' * 1000
        summary = build.manifest(files)
        summary["counts"]["measurements"] = 1003
        archive = io.BytesIO()

        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", build.encode(summary))
            for path, data in files.items():
                z.writestr(path, data)

        self.assertEqual(datajot.validate(archive)["measurements"], 1003)
