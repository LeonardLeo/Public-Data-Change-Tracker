# Public Data Change Tracker

Development statistics are often revised years after they are first published. A figure downloaded today may differ from the one used in an earlier report, even when both refer to the same country, indicator and year.

Public Data Change Tracker makes those revisions visible. It compares archived releases of the World Bank's World Development Indicators (WDI), preserves the source of each observation and lets analysts reconstruct historical versions of a dataset.

![Revision prevalence by indicator and decade, magnitude distributions and revision behaviour groups](docs/screenshots/desktop-overview.png)

## What changes between releases?

The January and December 2025 comparison covers ten health and development indicators from 1960 to 2025. Six imported releases spanning December 2024 to April 2026 contain 1,034,740 stored observations, including missing cells and observations repeated across vintages.

| January to December 2025 | Observation keys |
|---|---:|
| Compared | 172,900 |
| Numerical revisions | 59,664 |
| Previously missing values filled | 7,121 |
| Values withdrawn | 132 |
| Added keys | 2,660 |

Added keys in this comparison correspond to the new 2024 observation-year column. They do not all contain published values. The heatmap denominator is the number of observations with comparable numeric values in both releases; its percentages measure revision prevalence, not the rate of erroneous data.

### Nigeria's life expectancy estimates

The January 2025 vintage reported 52.887 years for 2020 and 52.676 for 2021. The June vintage reported 53.072 and 53.455 for those same years. A researcher reproducing a historical report using only the newest release could therefore change the direction of its reported trend.

The [Nigeria case study](docs/nigeria-life-expectancy.md) follows the published values across releases and investigates the associated metadata. The case distinguishes published estimates from changes in the underlying population.

![Historical release comparison for an individual economy and indicator](docs/screenshots/desktop-history.png)

## Research workspace

The overview links to a paginated observation register. Choose Largest relative changes to review numeric revisions by absolute symmetric change, using 2 × |new − old| / (|old| + |new|). This transparent ordering is available independently of the optional BuildML ranking, which serves as an exploratory alternative. Analysts can compare revisions by economy, indicator and observation decade, inspect the archived source rows, and save decisions in a separate local journal. The release-history view reconstructs the latest imported vintage available by a selected publication date.

Country, Series, Footnote, Country-series and Series-time worksheets are compared when their keys are recognised. For the January to December 2025 comparison, the supplemental annotation audit identified 27,971 changed keys. These include added, removed and amended notes; they are not causal explanations for numerical revisions.

![Archived source notes and evidence register](docs/screenshots/desktop-annotations.png)

The uncertainty-bound register compares publisher-reported intervals extracted from changed observation footnotes. In the reference pair it found 27,886 relevant observation keys, including 811 disjoint intervals and 4,514 added bounds. It shows additions, removals, overlapping and disjoint bounds alongside the corresponding point estimates and original worksheet references. Interval overlap is descriptive, not a statistical significance test.

![Published uncertainty bounds with source-linked point estimates](docs/screenshots/desktop-uncertainty.png)

The [analytical reconciliation](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/48042450748) independently checked 70 heatmap cells, 102,557 comparable numeric observations and all 27,886 interval records.

The workspace also supports filtered JSON exports, expandable release totals and focused chart navigation on smaller screens. Archived region classifications are used for filtering; missing classifications are not assumed to be aggregates.

## Revision analysis with BuildML

BuildML is used for indicator-specific Isolation Forest rankings and standardised KMeans clustering of economy-indicator revision profiles. Its source is pinned in `requirements-ml.txt`.

The clustering experiment fitted 1,533 profiles and assigned another 525 profiles held out by economy. Four descriptive groups emerged, with a held-out silhouette score of 0.401. Independently reconstructed features and a direct scikit-learn KMeans fit reproduced the held-out assignments (adjusted Rand index 1.0). These groups describe revision behaviour, not error classes.

![Revision behaviour profile register](docs/screenshots/desktop-patterns.png)

The controlled fault experiments compare BuildML and direct scikit-learn Isolation Forest against simple statistical rankings. BuildML reproduced the scikit-learn results, but the magnitude baseline performed better on several magnitude-related scenarios. Direction-reversal detection remained weak. Adding historical direction and neighbouring-year features did not improve the detector.

The [evaluation protocol](docs/evaluation-protocol.md) describes the chronological experiments. The locked October–November 2026 comparison contained 175,560 unchanged observation keys and zero numerical revisions. No indicator met the predefined minimum sample rule, so this pair has no model-performance scores. The experiments use controlled perturbations; source-based interpretation is a separate review task.

## Run locally

Python 3.10 or later. Clone the repository and run from its root directory. The reference workbooks are acquired and fingerprint-checked with `python -m tracker.bootstrap` (existing matching workbooks are reused).

```bash
python -m pip install -r requirements.txt
python -m tracker.bootstrap
python -m tracker.wdi data/WDI_excel_2025_01_28/WDIEXCEL.xlsx 2025-01-28 https://databank.worldbank.org/data/download/Archive/WDI_excel_2025_01_28.zip
python -m tracker.wdi data/WDI_excel_2025_12_19/WDIEXCEL.xlsx 2025-12-19 https://databank.worldbank.org/data/download/Archive/WDI_excel_2025_12_19.zip
python -m tracker.metadata 2025-01-28 2025-12-19 data/WDI_excel_2025_01_28/WDIEXCEL.xlsx data/WDI_excel_2025_12_19/WDIEXCEL.xlsx
python -m tracker.uncertainty
python -m tracker.workspace 2025-01-28 2025-12-19 --cache-directory .review-cache
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). To enable the machine-learning views, install the optional requirements and generate the analytical artifacts before starting the workspace:

```bash
python -m pip install -r requirements-ml.txt
python -m tracker.intelligence 2025-01-28 2025-12-19
python -m tracker.benchmark 2025-01-28 2025-12-19
python -m tracker.patterns 2025-01-28 2025-12-19
```

To reconstruct the six development vintages and evaluate the earlier chronological comparison:

```bash
python -m tracker.archive_catalog
python -m tracker.temporal
```

Restart the workspace after generating additional artifacts. Downloaded archives are kept locally and checked against recorded fingerprints. Imports are transactional and cannot overwrite a release with different bytes or a different extraction scope.

The importer also accepts a single-workbook ZIP or an extracted XLSX. Alternative indicator scopes must be consistent across compared releases. A normalized CSV with `economy,indicator,year,value` columns can be imported using `python -m tracker ingest`; this does not provide archived workbook metadata.

## Implementation and verification

The source database stores immutable release records, normalized observations, workbook fingerprints and source-row references. The review service uses bounded, parameterized SQLite queries. Decisions are stored separately from the source observations.

The optional derived cache reduces repeat index-opening time. In the verified run, initial cache construction took 3.55 seconds and subsequent same-process openings took about 0.12 seconds. The cache occupied about 121 MB. This is a local benchmark, not a production-scale deployment measurement. Close source writers before enabling the cache. Deleting the derived cache does not delete releases or the decision journal.

```bash
python -m unittest discover -s tests -v
python -m tracker.cache_performance 2025-01-28 2025-12-19
python -m tracker.http_performance 2025-01-28 2025-12-19
```

The [real-data validation workflow](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/48042450748) records source-cell reconciliation, metadata processing, BuildML experiments, performance measurements and desktop, tablet and mobile browser checks. The [historical validation workflow](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/48042450775) reconstructs six releases and evaluates the earlier chronological holdout. The screenshots above show the application with archived WDI observations. See [reproducibility and verification](docs/quality-review.md) for the independent analytical checks.

## Scope and limitations

This is a local, single-user research application. The selected indicators are not the entire WDI catalogue. Country and regional aggregate records can overlap, so their values should not be summed together. A source fingerprint identifies bytes, not their authenticity. Excel numeric cells are interpreted through the workbook reader before decimal comparisons. Anomaly scores are indicator-specific review priorities rather than estimated error probabilities.

**Data:** The World Bank: [World Development Indicators](https://datatopics.worldbank.org/world-development-indicators/wdi-archives.html), archived releases. See [data sources and terms](docs/data-sources.md) for attribution and licensing.
