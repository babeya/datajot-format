"""Validate a DataJot 1.0 draft archive and optionally recover its measurement rows."""

import argparse
import csv
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
import stat
import sys
import zipfile
import zlib

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]

SCHEMA = json.loads((ROOT / "specifications/1.0/schema.json").read_text(encoding="utf-8"))

VALIDATOR = Draft202012Validator(SCHEMA)

INSTANT = re.compile(SCHEMA["$defs"]["instant"]["pattern"])

CATALOGS = tuple(k for k in SCHEMA["properties"]["counts"]["required"] if k != "measurements")

# Resource limits of this reader, independent of the wire format.
MAX_CATALOG_BYTES = 64 * 1024**2

MAX_TOTAL_BYTES = 32 * 1024**3

MAX_LINE = 64 * 1024

# (child table, field) -> (target table, inverse relationship)
LINKS = {
    ("series", "categoryRef"): ("categories", "series"),
    ("series", "unitRef"): ("units", "series"),
    ("series", "visualizationRef"): ("visualizations", "series"),
    ("subunits", "unitRef"): ("units", "subUnits"),
    ("thresholds", "visualizationRef"): ("visualizations", "thresholds"),
    ("bounds", "visualizationRef"): ("visualizations", "yAxisBounds"),
    ("bounds", "chartAxisRef"): ("chartAxes", "bounds"),
    ("charts", "categoryRef"): ("categories", "charts"),
    ("chartSeries", "chartRef"): ("charts", "series"),
    ("chartSeries", "sourceRef"): ("series", "chartSeries"),
    ("chartAxes", "chartRef"): ("charts", "axisPreferences"),
    ("chartAxes", "unitRef"): ("units", "chartAxisPreferences"),
    ("chartAxes", "sourceRef"): ("series", "chartAxisPreferences"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_pairs(items):
    result = {}

    for key, value in items:
        require(key not in result, "duplicate JSON key")
        result[key] = value

    return result


def finite(token):
    number = float(token)

    require(math.isfinite(number), "expected a finite number")
    if number == 0.0:
        require(Decimal(token).is_zero(), "value underflows binary64")

    return number


def decode(data):
    value = json.loads(data.decode("utf-8"), object_pairs_hook=unique_pairs,
                       parse_constant=finite, parse_float=finite)

    # Reject isolated surrogate escapes even when the underlying bytes are valid UTF-8.
    if b"\\u" in data:
        json.dumps(value, ensure_ascii=False).encode("utf-8")

    return value


def check_instant(value):
    require(isinstance(value, str) and INSTANT.fullmatch(value), "invalid UTC timestamp")

    # Check calendar components without truncating or normalizing the original fraction.
    try:
        datetime.fromisoformat(value[:19])
    except ValueError:
        raise ValueError("invalid calendar date") from None


def check_schema(value, name):
    validator = VALIDATOR if name == "manifest" else VALIDATOR.evolve(schema=SCHEMA["$defs"][name])
    error = next(validator.iter_errors(value), None)

    if error is not None:
        raise ValueError(f"{name}{error.json_path}: failed {error.validator}")


def inventory(archive):
    entries = archive.infolist()
    paths = {entry.filename for entry in entries}

    require(len(entries) <= 100_000, "too many entries for this reader")
    require(len(paths) == len(entries), "duplicate ZIP path")
    require(sum(e.file_size for e in entries) <= MAX_TOTAL_BYTES, "archive exceeds reader limit")
    for entry in entries:
        mode = stat.S_IFMT(entry.external_attr >> 16)

        require(entry.orig_filename == entry.filename and not entry.is_dir(), "invalid ZIP name")
        require(mode in (0, stat.S_IFREG) and not entry.flag_bits & 1, "unsupported ZIP entry")
        require(entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                "unsupported ZIP compression")

    required = {f"{name}.json" for name in CATALOGS} | {"README.txt", "manifest.json"}

    require(required <= paths, "missing catalog, README or manifest")
    require(sum(archive.getinfo(p).file_size for p in required) <= MAX_CATALOG_BYTES,
            "catalogs exceed reader limit")
    manifest = decode(archive.read("manifest.json"))

    check_schema(manifest, "manifest")
    check_instant(manifest["createdAt"])
    files = {item["path"]: item for item in manifest["files"]}

    require(len(files) == len(manifest["files"]), "duplicate manifest path")
    require(set(files) == paths - {"manifest.json"}, "manifest inventory mismatch")
    for path, item in files.items():
        require(archive.getinfo(path).file_size == item["bytes"], "entry size mismatch")

    return manifest, files


def read_catalogs(archive, manifest, files):
    tables = {}

    for path in ["README.txt", *(f"{name}.json" for name in CATALOGS)]:
        data = archive.read(path)

        require(len(data) == files[path]["bytes"], f"{path}: size mismatch")
        require(hashlib.sha256(data).hexdigest() == files[path]["sha256"], f"{path}: digest mismatch")
        if path == "README.txt":
            require(data.decode("utf-8").strip(), "empty README")
            continue

        name = path[:-5]
        rows = decode(data)

        check_schema(rows, name)
        require(len(rows) == manifest["counts"][name], f"{name}: count mismatch")
        tables[name] = {row["ref"]: row for row in rows}
        require(len(tables[name]) == len(rows), f"{name}: duplicate ref")

    return tables


def check_links(tables):
    for (name, field), (target, inverse) in LINKS.items():
        for row in tables[name].values():
            key = row[field]

            if key is not None:
                require(key in tables[target], f"{name}: unresolved {field}")
                require(inverse not in tables[target][key]["nullCollections"],
                        f"{target}: {inverse} marked null but has rows")

    for row in tables["charts"].values():
        check_instant(row["createdAt"])
        check_instant(row["updatedAt"])

    for row in tables["bounds"].values():
        require(not (row["visualizationRef"] and row["chartAxisRef"]), "two bounds owners")

    for row in tables["chartAxes"].values():
        unit = row["unitRef"] or row["unitID"]
        source = row["sourceRef"] or row["sourceID"]

        require(not (unit and source), "mixed axis targets")

    for key, series in tables["series"].items():
        require(series["measurementsFile"] == f"measurements/{key}.jsonl",
                "stream does not match series ref")


def measurement(line):
    """Check the small per-line schema in constant space on the hot path."""
    require(len(line) <= MAX_LINE and line.endswith(b"\n"), "oversized or unterminated line")
    row = decode(line)

    require(type(row) is dict and row.keys() == {"date", "value"}, "invalid measurement keys")
    check_instant(row["date"])
    value = row["value"]

    require(type(value) in (float, int) and abs(value) <= sys.float_info.max, "invalid value")

    return row


def streams(archive, tables, files, writer=None):
    total = 0

    for key in [*tables["series"], "_unassigned"]:
        path = f"measurements/{key}.jsonl"
        digest = hashlib.sha256()
        size = 0

        with archive.open(path) as stream:
            for index, line in enumerate(iter(lambda: stream.readline(MAX_LINE + 1), b""), 1):
                digest.update(line)
                size += len(line)
                try:
                    row = measurement(line)
                except ValueError as exc:
                    raise ValueError(f"{path} line {index}: {exc}") from exc

                total += 1
                if writer:
                    writer.writerow([key, row["date"], row["value"]])

        require(size == files[path]["bytes"] and digest.hexdigest() == files[path]["sha256"],
                f"{path}: corrupt stream")
        if size and key != "_unassigned":
            require("entries" not in tables["series"][key]["nullCollections"],
                    "series marked entries null but has measurements")

    return total


def validate(source, csv_output=None):
    """Validate all payloads before emitting even a CSV header. Never unpack to disk."""
    with zipfile.ZipFile(source) as archive:
        manifest, files = inventory(archive)
        tables = read_catalogs(archive, manifest, files)

        check_links(tables)
        paths = {f"{name}.json" for name in CATALOGS} | {"README.txt", "measurements/_unassigned.jsonl"}
        paths.update(row["measurementsFile"] for row in tables["series"].values())

        require(set(files) == paths, "unexpected or missing payload")
        count = streams(archive, tables, files)

        require(count == manifest["counts"]["measurements"], "measurement count mismatch")
        if csv_output is not None:
            writer = csv.writer(csv_output, lineterminator="\n")

            writer.writerow(["seriesRef", "date", "value"])
            streams(archive, tables, files, writer)

        return manifest["counts"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("archive", type=Path)
    parser.add_argument("--csv", action="store_true", help="write measurement CSV to stdout")
    args = parser.parse_args()

    try:
        counts = validate(args.archive, sys.stdout if args.csv else None)
    except (OSError, ValueError, zipfile.BadZipFile, zlib.error, RecursionError, EOFError,
            NotImplementedError, OverflowError) as exc:
        parser.exit(1, f"Could not validate archive: {exc}\n")

    if not args.csv:
        print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
