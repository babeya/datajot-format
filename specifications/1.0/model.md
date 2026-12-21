# DataJot 1.0 field dictionary

[Archive specification](README.md) · [Machine-readable types](schema.json) · [Worked example](../../examples/home.datajot)

The eleven sections below cover the persisted domain model. Names in parentheses identify the corresponding record type. The schema fixes the spelling, type and nullability of every wire key. Below, **?** permits an explicit JSON null. Every field, including a nullable one, must appear.

## Identity and relationships

Every catalog row has a string `ref` allocated by the writer. Each catalog except categories also stores its original UUID `id`. Categories have no portable stored UUID. A measurement is an occurrence in a stream. Never serialize a database row locator or infer identity from labels, user keys or values.

A non-null `…Ref` must resolve to one row of the indicated catalog. Resolve it by `ref` even when stored UUIDs or user keys repeat. Keep an existing stored UUID on restoration. Do not manufacture a live link by matching a retained target UUID. That distinction lets a chart remember a deleted source.

Relationships are written once. The following table specifies their reverse direction. The final column lists the exact collection names used by `nullCollections`.

| Child field or stream | Parent catalog | Inverse collection |
| --- | --- | --- |
| `series.categoryRef` | categories | `series` |
| `charts.categoryRef` | categories | `charts` |
| `subunits.unitRef` | units | `subUnits` |
| `series.unitRef` | units | `series` |
| `chartAxes.unitRef` | units | `chartAxisPreferences` |
| Series measurement stream | series | `entries` |
| `chartSeries.sourceRef` | series | `chartSeries` |
| `chartAxes.sourceRef` | series | `chartAxisPreferences` |
| `series.visualizationRef` | visualizations | `series` |
| `thresholds.visualizationRef` | visualizations | `thresholds` |
| `bounds.visualizationRef` | visualizations | `yAxisBounds` |
| `chartSeries.chartRef` | charts | `series` |
| `chartAxes.chartRef` | charts | `axisPreferences` |
| `bounds.chartAxisRef` | chartAxes | `bounds` |

Each parent row in this table has a required `nullCollections` array of distinct names. Include a name only when the original optional collection was null. Its presence forbids any corresponding child. If absent from the array, reconstruct the collection from child links, using an empty list when there are none. For example, `"nullCollections":["entries"]` on a series requires its zero-byte stream. With `"nullCollections":[]` that same file means a present, empty collection. Do not attach unrelated rows to fill a missing relationship.

Catalog row order is immaterial. Preserve stored order values, gaps and ties. Preserve array order for compound display keys. All fields ending in `RawValue` are open strings. Keep unknown values verbatim, including values that a particular renderer ignores.

## 1. Categories (Category)

`categories.json` organizes series and charts. In addition to `ref` and `nullCollections`, store `name` (string), `order` (integer, ascending), `key` (string?), `descriptionText` (string?), `iconName` (string?) and `colorHex` (string?). A key can be shared by multiple categories. Preserve categories with no children.

## 2. Units (DJUnit)

`units.json` stores `ref`, `id`, `nullCollections` and three strings. `key` is the integration key, `title` is the display name and `baseUnit` is the base subunit key. Preserve the strings even when a subunit is unavailable.

## 3. Subunits (DJSubUnit)

`subunits.json` stores `ref`, `id`, `unitRef` (units?), `key`, `title` and `abbreviation` (strings) and `factor` (real). One unit of this subunit equals `factor` base units. For compatible subunits, multiply by the source factor and divide by the target factor to display a value. Never rewrite a saved measurement during that conversion. An unavailable or ambiguous subunit must not trigger a guessed conversion.

## 4. Series (Series)

`series.json` stores `ref`, `id`, `nullCollections` and the following fields.

| Fields | Type and meaning |
| --- | --- |
| `name`, `key`, `descriptionText` | Name (string), integration key (string?) and description (string?) |
| `categoryRef`, `unitRef`, `visualizationRef` | Optional links to categories, units and visualizations respectively |
| `unit` | String? Storage subunit key within the linked unit, or free text when no registered unit exists |
| `aggregationMethod` | `average`, `sum`, `last`, `min` or `max` for a time bucket |
| `iconName`, `colorHex` | Optional symbol and stored color strings |
| `precision` | Integer number of displayed decimal places. Stored values keep their original precision. |
| `displaySubUnitKeys` | Ordered string array? Null selects decimal formatting. Preserve a list of compound display subunits as given. |
| `chartType` | `line`, `area`, `bar`, `point` or null |
| `defaultView` | `chart`, `measures` or null. Preserve a legacy null even when the display falls back to a chart. |
| `measurementsFile` | Exactly `measurements/<ref>.jsonl` using this row’s own `ref` |

## 5. Measurements (MeasureEntry)

Each line contains `date` (UTC instant) and `value` (real). The stream determines the optional series relationship. `measurements/_unassigned.jsonl` represents null. Each row has its own identity within the archive by path and line number. Keep both identical measurements and multiple different values at the same instant. An empty stream cannot stand in for a failed read.

## 6. Visualization configurations (SeriesVisualisationConfig)

`visualizations.json` stores `ref`, `id` and `nullCollections`. Several series can share one configuration. A configuration can also exist without any series.

| Fields | Type and meaning |
| --- | --- |
| `key`, `label` | Optional integration key and display label strings |
| `primaryStatisticRawValue` | String? Known choices, in fallback order, are `average`, `median`, `maximum`, `minimum`, `sum` and `count`. Preserve the choice even when hidden. |
| `showAverage`, `showMedian`, `showMax`, `showMin`, `showSum`, `showCount` | Booleans for statistic visibility |
| `showAverageOnChart`, `showMedianOnChart`, `showMaxOnChart`, `showMinOnChart` | Booleans for chart reference lines |
| `averageColorHex`, `medianColorHex`, `maxColorHex`, `minColorHex`, `sumColorHex`, `countColorHex` | Optional color strings. Preserve null instead of materializing a display fallback. |
| `autoScaleYAxis` | Boolean. Keep manual bounds even when this flag is true. |
| `includesEmptyAggregates` | Boolean? True enables filling. Both null and false disable filling, but remain distinct stored values. |
| `emptyAggregateFillStrategyRawValue` | String? Known values are `zero` and `previousValue`. Preserve even when filling is off. |
| `thresholdAxisLabelDisplayMode` | `value`, `label`, `valueAndLabel` or null |

## 7. Thresholds (ThresholdConfig)

`thresholds.json` stores `ref`, `id`, `visualizationRef` (visualizations?), `operatorType` (one of `>=`, `>`, `<=`, `<`), `value` (real), `label` (string?), `colorHex` (string) and `order` (integer). The comparison places the observed value on the left. Preserve display order because the first matching threshold determines the color.

## 8. Y-axis bounds (YAxisBoundsConfig)

`bounds.json` stores `ref`, `id`, `lowerBound` (real?), `upperBound` (real?) and `granularity` (`raw`, `hour`, `day`, `week`, `month` or null). Null granularity selects the default bounds. An absent limit is distinct from a limit of zero. `visualizationRef` (visualizations?) and `chartAxisRef` (chartAxes?) are mutually exclusive. Both may be null for a detached record. Preserve both kinds of owner in their original unit context.

## 9. Saved charts (ChartDefinition)

`charts.json` stores `ref`, `id`, `nullCollections`, `name` (string), `categoryRef` (categories?), `createdAt` and `updatedAt` (UTC instants), `showsLegend` and `showsAxes` (booleans) and `densityRawValue` (string?, currently `regular` or `compact`). Preserve an empty name even when a renderer derives the title from sources. The current viewport and temporary date selection are presentation state.

## 10. Chart members (ChartSeries)

`chartSeries.json` stores `ref` and `id` plus the following. Preserve a membership even when the source has disappeared.

| Fields | Type and meaning |
| --- | --- |
| `chartRef`, `sourceRef` | Optional links to charts and series |
| `sourceID` | Required retained series UUID, independent of the live link |
| `order`, `automaticStyleIndex` | Integers. Display members by ascending order with the member UUID as the tie-breaker. Keep the assigned automatic style slot. |
| `isVisibleByDefault` | Boolean for initial visibility |
| `labelOverride`, `chartTypeOverrideRawValue` | String? Known chart types match the series choices. |
| `styleIndexOverride`, `lineWidthOverride` | Optional integer style slot and optional real line width |
| `showAverage`, `showMedian`, `showMax`, `showMin`, `showSum`, `showCount` | Optional boolean overrides for the six statistic choices |
| `showAverageOnChart`, `showMedianOnChart`, `showMaxOnChart`, `showMinOnChart` | Optional boolean overrides for the four reference lines |

For each override, null inherits the source setting. Explicit false suppresses a setting even if the source enables it. Restoring a chart must not overwrite the original source configuration.

## 11. Chart axis preferences (ChartAxisPreferences)

`chartAxes.json` stores `ref`, `id`, `nullCollections` and `chartRef` (charts?). The target has two independent forms of identity.

- A unit group uses `unitRef` (units?) and `unitID` (retained UUID?).
- A free-text series group uses `sourceRef` (series?) and `sourceID` (retained UUID?).
- If all four fields are null, the group is unitless. Having any unit target and any series target simultaneously is invalid. Within one group, preserve both stored fields even when a link is absent. A retained UUID alone is valid.

`positionOverrideRawValue` (string?) recognizes `leading` and `trailing`. `displaySubunitKey` and `boundsSubunitKey` (strings?) separately identify the displayed subunit and the subunit of saved limits. `autoScaleYAxis` (boolean?) is an optional scaling override. Preserve only explicit choices. Never expand inferred axes into new persistent rows.
