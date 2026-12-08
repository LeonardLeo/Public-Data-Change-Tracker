# Public Data Change Tracker

Development statistics can change long after the year they describe. Comparing two releases makes it possible to see which values were revised, which were withdrawn and which records appeared for the first time.

The tracker stores dated observation snapshots in SQLite and produces an interactive revision register. Each imported archive has a source reference, archive and workbook SHA-256 fingerprints, an extraction scope and source-row references.

## Run the demonstration

Python 3.10 or later.

```bash
python -m pip install -r requirements.txt
python -m demo.generate
python -m unittest discover -s tests -v
```

Open `demo/index.html` in a browser. The demonstration uses invented observations, not World Bank values. Search by economy or indicator, filter by change type, browse pages and inspect the selected record.

## Compare WDI archives

Download the January and December 2025 archives from the [World Development Indicators archives](https://datatopics.worldbank.org/world-development-indicators/wdi-archives.html) and store them locally in `raw/`. Do not commit the source archives.

```bash
python -m tracker.wdi raw/WDI_excel_2025_01_28.zip 2025-01-28 https://databank.worldbank.org/data/download/Archive/WDI_excel_2025_01_28.zip
python -m tracker.wdi raw/WDI_excel_2025_12_19.zip 2025-12-19 https://databank.worldbank.org/data/download/Archive/WDI_excel_2025_12_19.zip
python -m tracker report 2025-01-28 2025-12-19 comparison.html
```

For the extracted workbooks already present locally, use `data/WDI_excel_2025_01_28/WDIEXCEL.xlsx` and `data/WDI_excel_2025_12_19/WDIEXCEL.xlsx` in place of the ZIP paths. Adjust local filenames as needed. The importer accepts an XLSX workbook or a ZIP containing one XLSX file. If the archive has several workbooks, extract the data workbook locally and supply it directly. The default scope is ten health and development indicators from 1960 to 2025. Use the same `--start`, `--end` and `--indicators` options for both releases.

Imports are transactional and idempotent. A previously imported release cannot be overwritten with different source bytes or a different extraction scope. Blank cells remain distinct from absent records. Fingerprints identify file contents; they do not authenticate the source. Excel numerical cells are read through openpyxl before Decimal comparison.

The archive importer has passed [GitHub Actions validation](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/47966396450) against both uploaded WDI workbooks. It imported 170,240 and 172,900 observations, respectively. The comparison detected 59,664 numerical revisions, 7,121 previously missing values filled, 132 values withdrawn and 2,660 additional observation keys, corresponding to the new 2024 column. These counts include small numerical differences and blank observation keys. Regional aggregates remain alongside individual economies. Do not sum them together or interpret a numerical difference as proof of an error.

## Normalized CSVs

```bash
python -m tracker --db releases.sqlite ingest before.csv 2025-01-28 "Source reference" --kind official
python -m tracker --db releases.sqlite ingest after.csv 2025-12-19 "Source reference" --kind official
python -m tracker --db releases.sqlite report 2025-01-28 2025-12-19 comparison.html
```

CSV columns: economy, indicator, year, value. Empty values and two dots represent missing observations. The official label is supplied by the caller and is not an authenticity check.

## Current scope

Deterministic comparisons are the source of truth. The standalone report embeds its changes in HTML. The local review workspace instead returns bounded pages through a read-only query service. By default the review index is built in memory at startup. Use `--cache-directory .review-cache` on the workspace command to reuse an optional on-disk derived index keyed to the exact source database, analysis artifacts and implementation. Cache creation still builds the index in memory; reopening uses the cached read-only index. Close all source writers before caching. The journal is never cached. Delete the derived cache directory to reclaim disk space; this does not delete original releases or decisions.

## Review metadata and unusual revisions

After importing the two workbooks, run:

```bash
python -m tracker.metadata 2025-01-28 2025-12-19 data/WDI_excel_2025_01_28/WDIEXCEL.xlsx data/WDI_excel_2025_12_19/WDIEXCEL.xlsx
python -m tracker.verify 2025-01-28 2025-12-19 data/WDI_excel_2025_01_28/WDIEXCEL.xlsx data/WDI_excel_2025_12_19/WDIEXCEL.xlsx
python -m pip install -r requirements-ml.txt
python -m tracker.intelligence 2025-01-28 2025-12-19
```

The metadata audit compares the Series and Country worksheets, preserves source row numbers and refuses mismatched workbook hashes. It does not infer causes. Supplemental footnote, series-time and country-series comparisons use recognised composite keys, preserve multiple rows for one key and report unparsed years or unsupported schemas separately.

BuildML is pinned to a source commit. An Isolation Forest is fitted separately for each eligible indicator using disjoint economy-code groups. The held-out review queue contains up to 50 observations per indicator, with model scores and a symmetric-change magnitude baseline. Overlap between the rankings is descriptive, not proof that either finds errors. There are only two source releases, so this is a cross-sectional experiment rather than a historical predictive benchmark. Regional aggregates may overlap constituent economies. Scores must not be compared across different indicators.

The audit outputs are written under `artifacts/`. The validation workflow uploads them with the comparison report when all checks succeed.

## Controlled benchmark and review workspace

```bash
python -m tracker.benchmark 2025-01-28 2025-12-19
python -m tracker.workspace 2025-01-28 2025-12-19
```

Open http://127.0.0.1:8000. The workspace opens on revision prevalence by indicator and decade, with magnitude distributions and economy drill-downs. It also provides numerical revisions, metadata changes, BuildML rankings, revision behaviour profiles, release history and model evaluation. Archived region assignments can be used to filter observation records; missing classifications are left unclassified rather than assumed to represent aggregates. Select an economy, indicator and as-of date to compare the latest compatible imported vintages. History includes up to 12 releases and 151 observation years; missing and absent values remain distinct. The date selects the latest available imported release, not a reconstruction of intervening unpublished releases. Export the current filtered page or the selected historical series as JSON, including release identities and source fingerprints. Queries return at most 100 rows per request. Imported snapshots remain read-only during review. On a numerical revision or BuildML review item, record a disposition and a note in the evidence inspector. Decisions are saved in a separate local SQLite journal (default `releases-decisions.sqlite`, or use `--journal PATH`). Each decision is bound to the source pair fingerprints and observation key; later decisions append events instead of overwriting earlier entries. The interface shows the last 20 events. This is a single-user localhost application, not an authenticated multi-user service.

The benchmark perturbs a fixed random 10% sample of held-out revisions using artificial spikes and decimal shifts, then compares BuildML, direct scikit-learn Isolation Forest and a symmetric-change magnitude ranking. Training data are unmodified, and the economy groups are disjoint. Average precision, ROC AUC, precision and recall at the seeded-fault review budget are reported per indicator and as macro averages. Untouched revisions are not verified error-free records. Results establish performance on this controlled task only, not real-world error detection or future-release accuracy. The two Isolation Forest implementations share a model family.

In the first [completed benchmark experiment](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/47968709842), BuildML and direct scikit-learn Isolation Forest both achieved macro average precision of 0.8282 and ROC AUC of 0.9513. The magnitude baseline achieved 0.8432 and 0.9528, respectively. The simpler baseline was stronger on these magnitude-oriented injected faults. The browser stage of that run identified a mobile layout defect.

Real-data browser checks and screenshots are generated in GitHub Actions; see the workflow artifacts. The default two-release validation remains reproducible. Four additional archives have also passed the separate [historical ingestion workflow](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/47970288836), giving six compatible releases and 1,034,740 stored observation records (including missing entries and repeated vintage keys).

To expand a local database after importing the original pair:

```bash
python -m tracker.archive_catalog
python -m tracker.temporal
```

The chronological experiment fits detectors on four adjacent earlier release comparisons and reserves the final December 2025–April 2026 comparison for testing. The [first completed experiment](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/47971808393) used 78,517 training revisions and 26,675 test revisions across eight eligible indicators. BuildML average precision was 70.17% for spikes, 99.12% for decimal shifts and 10.40% for direction reversal. Magnitude and robust statistical baselines performed better in this experiment; direction reversal was poorly detected by all approaches. Three controlled perturbation scenarios (spikes, decimal shifts and reversal of revision direction) are evaluated separately. The additional median/MAD baseline learns its centre and scale from earlier revisions only. This experiment is about reviewing observed revisions after publication, not predicting future statistics. Its seeded labels are not genuine error labels, and repeated economy/year keys may appear across vintages.

The evaluation panel displays the chronological artifact when all of its release fingerprints match the locally imported snapshots. Measure bounded query latency and Python allocation peaks with `python -m tracker.performance 2025-01-28 2025-12-19`. The measurement excludes HTTP and browser rendering; Python allocations are not total process memory.

The full six-release database is rebuilt locally or on the historical workflow runner. See [Reconstructing a historical life expectancy report](docs/nigeria-life-expectancy.md) for a reproducible case study based on the archived Nigeria series.

For descriptive revision-profile clustering, run `python -m tracker.patterns 2025-01-28 2025-12-19` before starting the workspace. The analysis fits standardization and four KMeans clusters through BuildML on economy-grouped training profiles and evaluates held-out profiles, including stability across initialization seeds. Profiles cover changed numeric series only. Clusters are descriptive and not error labels. The contextual anomaly ablation did not improve the original detector and is retained as a negative result. Downloaded source archives are not added to the repository. The four historical archive fingerprints are pinned to the successful acquisition run; a modified or corrupt cache is rejected. If a download fails, its temporary partial file is removed. Investigate a fingerprint mismatch rather than replacing the recorded snapshot silently.

Run `python -m tracker.http_performance 2025-01-28 2025-12-19` to measure uninstrumented startup, Linux process RSS and concurrent loopback requests. Use `python -m tracker.cache_performance 2025-01-28 2025-12-19` to compare cold and warm index opening with exact query reconciliation. See [evaluation protocol](docs/evaluation-protocol.md) for the reserved late-2026 holdout.

Browser smoke tests require Playwright and Chromium. Run `python tests/browser_check.py` after generating the demo, or set CHROMIUM_PATH to use an existing Chromium installation.
