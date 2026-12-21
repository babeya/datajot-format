Reading a DataJot 1.0 draft archive offline

This file is a ZIP archive. Work on a copy. If your archive viewer needs a
.zip extension, rename the copy. Never run files from a backup. This format
is unencrypted. Keep the file private.

Open manifest.json as UTF-8 text for the creation time and counts. This
snapshot contains what one device could read locally. Other devices may
have additional changes.

Look up a name in series.json. Follow measurementsFile to its UTF-8 text
file. Each line is a separate JSON object. The date is in UTC and value
is in the series storage unit. Keep all lines, including repetitions.
An empty file is a valid empty series. The _unassigned.jsonl stream
holds entries without a series. Do not guess which series they belong to.

A field ending in Ref points to a ref in another catalog. In particular,
match categoryRef in categories.json and unitRef in units.json. The unit
field in a series is its storage key or free text. For a registered unit,
match the key within subunits.json using the same unitRef. Multiply by
the storage subunit factor to convert to the base unit.

For chart composition, join charts.json to chartSeries.json on chartRef.
Use sourceRef to find the series. A missing source can still have a saved
sourceID. Other catalogs preserve visualizations, thresholds, axis choices
and bounds.

Before restoring, check the version, every listed file, its byte length
and SHA-256, all links and counts. A digest can detect accidental changes.
It does not prove who made this archive. Never erase existing data based
only on the summary.

Full draft specification and tools
https://github.com/babeya/datajot-format
