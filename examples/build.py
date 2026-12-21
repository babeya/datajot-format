"""Build the synthetic Home archive with the Python standard library."""

import hashlib
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZIP_STORED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent

CREATED = "2026-01-03T08:00:00Z"


def identifier(key):
    return str(uuid5(NAMESPACE_URL, "datajot-format/1.0/example/" + key))


def presentation(default, lines):
    return {
        "showAverage": default, "showMedian": default, "showMax": default,
        "showMin": default, "showSum": default, "showCount": default,
        "showAverageOnChart": lines, "showMedianOnChart": lines,
        "showMaxOnChart": lines, "showMinOnChart": lines,
    }


def series(ref, name, empty=False):
    return {
        "ref": ref, "id": identifier(ref), "key": None, "name": name,
        "descriptionText": None, "unit": "C", "aggregationMethod": "average",
        "iconName": "thermometer", "colorHex": "#1C5979", "precision": 2,
        "displaySubUnitKeys": None, "chartType": "line",
        "defaultView": None if empty else "chart", "categoryRef": "home",
        "unitRef": "temperature", "visualizationRef": "weather",
        "measurementsFile": f"measurements/{ref}.jsonl",
        "nullCollections": ["entries"] if empty else [],
    }


def member(source, order):
    ref = f"member-{order}"

    return {
        "ref": ref, "id": identifier(ref), "chartRef": "comparison",
        "sourceRef": source, "sourceID": identifier(source or "removed"),
        "order": order, "automaticStyleIndex": order, "isVisibleByDefault": True,
        "labelOverride": None, "chartTypeOverrideRawValue": None,
        "styleIndexOverride": None, "lineWidthOverride": None,
        **presentation(None, None),
        "showAverage": False if order == 0 else None,
    }


def catalogs():
    return {
        "categories": [{
            "ref": "home", "key": "home", "name": "Maison", "descriptionText": None,
            "colorHex": None, "iconName": "house", "order": 0, "nullCollections": [],
        }],
        "units": [{
            "ref": "temperature", "id": identifier("temperature"), "key": "temperature",
            "baseUnit": "C", "title": "Température", "nullCollections": [],
        }],
        "subunits": [{
            "ref": "celsius", "id": identifier("celsius"), "key": "C", "title": "Celsius",
            "abbreviation": "°C", "factor": 1.0, "unitRef": "temperature",
        }],
        "series": [series("room", "Salon"), series("outside", "Balcon"),
                   series("workshop", "Atelier", empty=True)],
        "visualizations": [{
            "ref": "weather", "id": identifier("weather"), "primaryStatisticRawValue": "average",
            "key": None, "label": "Confort", **presentation(True, False),
            "autoScaleYAxis": False, "includesEmptyAggregates": False,
            "emptyAggregateFillStrategyRawValue": "previousValue",
            "thresholdAxisLabelDisplayMode": "valueAndLabel",
            "averageColorHex": "#6C3D92", "medianColorHex": None, "maxColorHex": None,
            "minColorHex": None, "sumColorHex": None, "countColorHex": None,
            "nullCollections": [],
        }],
        "thresholds": [{
            "ref": "high", "id": identifier("high"), "visualizationRef": "weather",
            "operatorType": ">=", "value": 25.0, "label": "Chaud",
            "colorHex": "#E8134B", "order": 0,
        }],
        "bounds": [
            {"ref": "default", "id": identifier("default"), "visualizationRef": "weather",
             "chartAxisRef": None, "lowerBound": None, "upperBound": 35, "granularity": None},
            {"ref": "daily", "id": identifier("daily"), "visualizationRef": None,
             "chartAxisRef": "left", "lowerBound": -10, "upperBound": 40, "granularity": "day"},
        ],
        "charts": [{
            "ref": "comparison", "id": identifier("comparison"), "name": "Intérieur et extérieur",
            "createdAt": "2026-01-01T10:00:00Z", "updatedAt": CREATED,
            "showsLegend": True, "showsAxes": True, "densityRawValue": "compact",
            "categoryRef": "home", "nullCollections": [],
        }],
        "chartSeries": [member("room", 0), member("outside", 1), member(None, 2)],
        "chartAxes": [{
            "ref": "left", "id": identifier("left"), "chartRef": "comparison",
            "unitRef": "temperature", "unitID": identifier("temperature"),
            "sourceRef": None, "sourceID": None, "positionOverrideRawValue": "leading",
            "displaySubunitKey": "C", "boundsSubunitKey": "C", "autoScaleYAxis": False,
            "nullCollections": [],
        }],
    }


def streams():
    return {
        "room": [("2026-01-01T07:30:00.123046875Z", 20.125),
                 ("2026-01-02T07:30:00Z", 21.375),
                 ("2026-01-02T07:30:00Z", 21.375)],
        "outside": [("2026-01-01T07:30:00Z", -1.25), ("2026-01-02T07:30:00Z", 0.0)],
        "workshop": [],
        "_unassigned": [("2026-01-03T07:30:00Z", 4.500000000000001)],
    }


def encode(data, *, indent=2):
    text = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=indent)

    return (text + "\n").encode("utf-8")


def payloads():
    data = catalogs()
    content = {name + ".json": encode(rows) for name, rows in data.items()}

    content["README.txt"] = (HERE / "README.txt").read_bytes()
    for ref, values in streams().items():
        content[f"measurements/{ref}.jsonl"] = b"".join(
            encode({"date": date, "value": value}, indent=None) for date, value in values
        )

    return content


def manifest(content):
    counts = {name: len(rows) for name, rows in catalogs().items()}

    counts["measurements"] = sum(len(rows) for rows in streams().values())

    return {
        "format": "datajot", "formatVersion": "1.0", "createdAt": CREATED,
        "producer": "DataJot Format example generator", "scope": "local", "counts": counts,
        "files": [
            {"path": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            for path, data in sorted(content.items())
        ],
    }


def write(target, content, summary):
    # Fixed metadata and stored entries make reference bytes reproducible across platforms.
    with ZipFile(target, "w") as archive:
        for name, data in [("manifest.json", encode(summary)), *sorted(content.items())]:
            info = ZipInfo(name, (2026, 1, 3, 8, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16

            archive.writestr(info, data, compress_type=ZIP_STORED)


if __name__ == "__main__":
    files = payloads()

    summary = manifest(files)

    write(HERE / "home.datajot", files, summary)
    (HERE / "manifest.json").write_bytes(encode(summary))
