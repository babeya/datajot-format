# DataJot Format

**Version 1.0 · Working draft** · [Français](README.fr.md) · [Apache-2.0](LICENSE)

A `.datajot` file carries a local snapshot of time series, measurements, units, categories, display settings and saved charts. You can inspect it with a ZIP viewer and a text editor. No DataJot installation, iCloud account or network connection is required to read the data.

This repository defines the interchange format. The draft can change before release. It does not imply support in a shipping version of the app.

| Start here | What you will find |
| --- | --- |
| [Specification](specifications/1.0/README.md) | Archive layout, precision, validation, restore requirements and versioning |
| [Field dictionary](specifications/1.0/model.md) | All eleven record types, their relationships and the meaning of optional values |
| [JSON Schema](specifications/1.0/schema.json) | Manifest, ten catalog arrays and an individual measurement |
| [Example archive](examples/home.datajot) · [Manifest](examples/manifest.json) | Synthetic data with a shared configuration, an empty series and a chart whose third source is missing |
| [Reader](tools/datajot.py) · [Expected CSV](examples/measurements.csv) | Independent validation and measurement recovery |

## Find a measurement by hand

Rename a copy of [home.datajot](examples/home.datajot) to `home.zip` and read `README.txt`. In `series.json`, look for **Salon**. Its `measurementsFile` points to `measurements/room.jsonl`. The last two lines have the same timestamp and value, 21.375. Both are real occurrences in this example. The series specifies a display precision of two decimal places. The archive keeps the original value.

Follow `unitRef` to `units.json` and the series’ storage key to `subunits.json` to see that this is a temperature in °C. All definitions are in the file.

**Keep personal archives private.** This draft uses an unencrypted ZIP. A backup can only contain data present on the exporting device. The example uses fictional data. Please use synthetic examples when reporting issues.

## Validate and recover

From the repository root, use Python 3.9 or later and install the reader dependency in a virtual environment. The commands below use a POSIX shell.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python tools/datajot.py examples/home.datajot
.venv/bin/python tools/datajot.py examples/home.datajot --csv
```

Validation prints the verified counts. The example has three series and six measurements, including one unassigned row. With `--csv` the reader validates first, then emits `seriesRef,date,value` on standard output. Join `seriesRef` to `ref` in `series.json`. The reserved value `_unassigned` denotes a missing series. The CSV omits empty series and catalog metadata. Keep the original archive for a complete restore.

The reader loads the catalogs and reads each measurement stream line by line. Its own limits are 100,000 ZIP entries, 64 MiB combined for catalogs, instructions and manifest, 32 GiB of total uncompressed data and 64 KiB per measurement line. These are implementation limits. It checks consistency inside a file and cannot check for records missing on the device. It never writes to the app database.

## Reproduce the example

```sh
.venv/bin/python examples/build.py
.venv/bin/python -m unittest discover -s tests -v
```

The builder uses fixed timestamps, deterministic IDs and stored ZIP entries. Tests compare the resulting archive with the example, exercise Deflate, check the CSV and reject damaged or inconsistent inputs. See [the tests](tests/test_format.py) for the exact cases.

Before stabilizing 1.0, verify an export and isolated restore against real app model objects, including subsecond timestamps, optional relationships, large histories and concurrent changes. The example reader demonstrates independent recovery of the file contents.

The specification, synthetic examples and tools are distributed under the [Apache License 2.0](LICENSE).
