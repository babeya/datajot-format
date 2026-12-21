# DataJot backup format 1.0

**Public working draft** · [Field dictionary](model.md) · [JSON Schema](schema.json) · [Reference archive](../../examples/home.datajot)

A `.datajot` file records a portable snapshot of one local dataset. A reader can recover the graph, including unused objects, and iterate the measurements of one series without loading the other histories. A writer can create an archive without using Apple frameworks.

This draft defines complete archives. Readers may also provide partial recovery when clearly labelled. Here **must** indicates a conformance requirement, **should** a recommendation and **may** a choice.

## 1. Scope

Export every persisted domain record visible to a single consistent local read, including disconnected rows, empty series and records outside the current view or date range. If a consistent read cannot be obtained, retry or fail the export. Never label an incomplete pass as a complete backup. A writer should stage output privately, verify the finished archive and replace the destination only on success.

The snapshot includes all eleven kinds in the [field dictionary](model.md). It excludes app preferences, permissions, credentials, device paths, local database keys, transactions, synchronization queues, cloud metadata, diagnostic logs, caches and computed chart data. No server, account, network or template catalog is required to interpret the archive. A device may lack changes held by another device. `scope` conveys no synchronization guarantee.

## 2. Container

Use one [ZIP](https://www.loc.gov/preservation/digital/formats/fdd/fdd000354.shtml) archive with extension `.datajot`. ZIP64 size and entry counts are allowed. Use method 0 (stored) or 8 (Deflate) per entry. Use regular files only, no encryption, split volumes, explicit directory entries or links. Every path below is case sensitive, relative to the root and unique. Do not include an enclosing folder, alternate separators or extra entries. Order has no meaning.

| Required path | Contents |
| --- | --- |
| `manifest.json` | One manifest object |
| `README.txt` | Nonempty UTF-8 instructions for offline recovery, including how to find a series and interpret rows |
| `categories.json`, `units.json`, `subunits.json` | One array per catalog |
| `series.json`, `visualizations.json`, `thresholds.json`, `bounds.json` | One array per catalog |
| `charts.json`, `chartSeries.json`, `chartAxes.json` | One array per catalog |
| `measurements/<ref>.jsonl` | Exactly one file per series, using that series’ `ref` |
| `measurements/_unassigned.jsonl` | All measurements with a null series relationship |

All ten catalogs and the unassigned stream are required even for an empty dataset. Use `[]` for an empty catalog and zero bytes for an empty stream. No measurement row is repeated in a catalog. Writers should make `README.txt` usable without a website. [Example instructions](../../examples/README.txt) can be adapted.

### Manifest

| Field | Contract |
| --- | --- |
| `format` | Exact string `"datajot"` |
| `formatVersion` | Exact string `"1.0"`, independent of the app release |
| `createdAt` | UTC instant of snapshot creation |
| `producer` | String naming the writer, optionally with its application version. Omit personal and device identifiers from this value. |
| `scope` | Exact string `"local"` |
| `counts` | Object with a nonnegative integer for each catalog basename without `.json`, plus `measurements` for the combined line count across all streams, including unassigned rows |
| `files` | Unordered array with one entry per file other than `manifest.json`. No duplicates or omissions. |

Each file entry has exactly three fields. `path` is the full internal path, `bytes` the nonnegative length of its **uncompressed bytes**, and `sha256` the 64 lowercase hexadecimal digits of SHA-256 over those same bytes. Hash the original bytes including whitespace and final line terminators. Never reserialize before checking. The manifest excludes itself to avoid a circular digest. This detects accidental damage. A party able to change the file can also replace the manifest.

See the [actual manifest](../../examples/manifest.json) for a complete instance. Always treat the archive as private data. Anyone who obtains a copy can read it.

## 3. Encoding and precision

Use [JSON](https://www.rfc-editor.org/rfc/rfc8259) in UTF-8 without a BOM. Keys are unique within each object. Strings consist of Unicode scalar values. Preserve case, whitespace and Unicode without normalization. Every listed field is required, including nullable fields. Use JSON `null` for an absent optional value. Missing keys, unknown keys and duplicate keys are errors in 1.0. Preserve empty strings, zero, false and empty lists as distinct values.

- **Integers** use signed 64-bit values. Counts and byte lengths are nonnegative. Read integer tokens without passing through a floating-point conversion.
- **Real values** are finite IEEE 754 binary64 numbers. Write a round-trippable JSON number, using enough significant digits to recover the stored value. Preserve negative zero as `-0.0`. Do not round to display precision or convert storage units. If a value cannot be represented, report it and stop. Never substitute zero or silently drop a row.
- **Instants** use the UTC subset of [RFC 3339](https://www.rfc-editor.org/rfc/rfc3339), e.g. `2026-01-01T07:30:00.123456789Z`. Use valid Gregorian dates in years 0001–9999, uppercase `T` and `Z`, a 24-hour clock, seconds 00–59 and an optional period followed by one or more fractional digits. Carry sufficient digits for the original instant to round-trip. Keep the original text if the reader’s time type is less precise. Writers using binary64 seconds relative to 2001-01-01 UTC should verify the round trip in that epoch without rounding through integer milliseconds.
- **UUIDs** use lowercase 8-4-4-4-12 hexadecimal text with hyphens. **Archive references** match `[a-z][a-z0-9-]{0,62}` in full. They are unique only within their own catalog. A local ref and a stored UUID have different roles.
- **Measurements** use [JSON Lines](https://jsonlines.org/). Each line contains exactly one object with `date` and `value` followed by LF. CRLF is accepted. Blank lines and a missing final LF on a nonempty stream are errors. Preserve every occurrence, even if its timestamp and value are identical to another row. Row order is not a deduplication rule. Writers should emit chronological order when practical.

Example of two independent measurements in one file

```jsonl
{"date":"2026-01-02T07:30:00Z","value":21.375}
{"date":"2026-01-02T07:30:00Z","value":21.375}
```

## 4. Reading and restoring

1. Inspect the ZIP directory without extracting paths to the filesystem. Check entry types, allowed compression, uniqueness and resource limits. Treat names, text and values as untrusted input. Never execute archive content.
2. Require the exact format and a supported version. Verify the manifest, exact inventory, lengths, checksums and CRCs. Bound memory, decompressed bytes, entry and row sizes. Report any reader limit as a failure to process the file.
3. Validate each catalog and line with the [schema](schema.json) or equivalent checks. Compare counts, dates, path ownership, references, inverse relationships and exclusive owners as described in the [field dictionary](model.md). Object validation alone cannot prove these cross-file rules.
4. For a full restore, build an isolated, empty destination. Allocate each catalog record once. Resolve relationships by catalog and `ref` after allocation. Reconstruct the inverse collections. Read streams incrementally and preserve the individual rows. Never merge by name, key, time or value. Preserve stored UUIDs and unresolved historical targets.
5. Check the reconstructed graph and counts before making it available. An interrupted or rejected restore must leave the previous dataset intact. If a destination cannot represent the snapshot faithfully, report the limitation. An optional partial recovery must identify what it skipped.

Restoring into an existing populated database, triggering iCloud synchronization and erasing remote data are outside this contract. A CSV extraction is a projection of measurements only.

### Schema entry points

The [Draft 2020-12](https://json-schema.org/draft/2020-12) schema is self-contained and uses only local references. Its root validates `manifest.json`. To validate a catalog use `#/$defs/<basename>`, e.g. `#/$defs/chartSeries` for the **array** in `chartSeries.json`. Use `#/$defs/measurement` for each **individual object** in a stream. Retain the root schema for local reference resolution.

Calendar validity, ZIP structure, cross-record constraints and consistency with the source snapshot require separate checks. The [example reader](../../tools/datajot.py) illustrates archive validation and CSV recovery. It cannot certify what was present on the device.

## 5. Evolution

The version consists of two decimal components written as a string. A stable major version keeps the meaning of its fields. An additive, optional feature may increment the minor component. Changing an existing field’s units, meaning, required shape or identity semantics requires a new major version and documented migration steps.

A reader must explicitly support the declared version before claiming a complete restore. In particular a strict 1.0 reader must not silently discard future fields. Unrecognized strings in the documented open raw-value fields are valid 1.0 data and must be retained.

Archive published stable schemas, examples and expected results by version. Exercise older fixtures when adding a new reader. This draft can change before the first stable release. Experimental 0.x demonstrations are outside the 1.0 contract.
