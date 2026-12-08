# Reconstructing a historical life expectancy report

Suppose an analyst prepared a report on Nigeria's life expectancy in early 2025 and needed to reproduce it a year later. Fetching the current World Development Indicators values would not reproduce the figures originally available.

The indicator is `SP.DYN.LE00.IN` (life expectancy at birth, total, years); the economy code is `NGA`.

## What was available at each date?

The following values were extracted from the six archived WDI workbooks through the historical query engine. They are published estimates, not observed lifespans of individual people.

| Observation year | 28 Jan 2025 | 5 Jun 2025 | 19 Dec 2025 | 9 Apr 2026 |
|---|---:|---:|---:|---:|
| 2018 | 52.554 | 52.669 | 52.669 | 52.669 |
| 2019 | 52.910 | 53.009 | 53.009 | 53.009 |
| 2020 | 52.887 | 53.072 | 53.072 | 53.072 |
| 2021 | 52.676 | 53.455 | 53.455 | 53.455 |
| 2022 | 53.633 | 54.079 | 54.079 | 54.079 |
| 2023 | Missing | 54.462 | 54.462 | 54.462 |
| 2024 | Absent | Missing | Missing | 54.635 |

The January vintage showed a decline between the 2020 and 2021 estimates (52.887 to 52.676). The June vintage instead showed an increase (53.072 to 53.455). This changes the description of that historical interval. It does not establish that a health event occurred between publication dates or that the older estimate was an error.

The 2024 observation illustrates another important distinction: its key was absent in January, present with a missing value in June and December, and populated in April 2026. Treating all three situations as zero would misrepresent the series.

## Investigating the source

The January–December 2025 metadata comparison records changes to the indicator's source description, methodology text, limitations, short definition and unit field. The archived source rows are Series row 1305 and Series row 1329. The December metadata explicitly describes the use of interpolated population-projection data. These changes provide context but do not prove the cause of the Nigerian revision.

## Reproduce the investigation

1. Import the January and December 2025 workbooks following the repository README, then run `python -m tracker.archive_catalog` to import the four additional vintages.
2. Run `python -m tracker.workspace 2025-01-28 2025-12-19`.
3. Open Release history, select Nigeria's economy code and life expectancy, and set the observation window to 2018–2024.
4. Set the as-of date to 28 January 2025, then 5 June 2025, then 9 April 2026. Export each result and inspect the source fingerprints.
5. Open Metadata changes, select the same indicator and inspect the source and methodology fields. Record any evidence-based review conclusion separately from the original data.

The [historical workflow](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/47972765466) includes the generated `historical-series-example.json` artifact with all six vintages and their source fingerprints. The [application workflow](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/47972765523) includes the metadata comparison and source reconciliation outputs.

This is a reproducible case study, not evidence of adoption or measured time savings by an external analyst.
