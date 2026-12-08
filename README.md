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

Deterministic comparisons are the source of truth. The standalone report embeds its changes in HTML. The local review workspace instead returns bounded pages through a read-only query service. The review index is built in memory at startup; it is not yet an out-of-core or multi-user service.

## Review metadata and unusual revisions

After importing the two workbooks, run:

```bash
python -m tracker.metadata 2025-01-28 2025-12-19 data/WDI_excel_2025_01_28/WDIEXCEL.xlsx data/WDI_excel_2025_12_19/WDIEXCEL.xlsx
python -m tracker.verify 2025-01-28 2025-12-19 data/WDI_excel_2025_01_28/WDIEXCEL.xlsx data/WDI_excel_2025_12_19/WDIEXCEL.xlsx
python -m pip install -r requirements-ml.txt
python -m tracker.intelligence 2025-01-28 2025-12-19
```

The metadata audit compares the Series and Country worksheets, preserves source row numbers and refuses mismatched workbook hashes. It does not infer causes or compare footnotes yet.

BuildML is pinned to a source commit. An Isolation Forest is fitted separately for each eligible indicator using disjoint economy-code groups. The held-out review queue contains up to 50 observations per indicator, with model scores and a symmetric-change magnitude baseline. Overlap between the rankings is descriptive, not proof that either finds errors. There are only two source releases, so this is a cross-sectional experiment rather than a historical predictive benchmark. Regional aggregates may overlap constituent economies. Scores must not be compared across different indicators.

The audit outputs are written under `artifacts/`. The validation workflow uploads them with the comparison report when all checks succeed.

## Controlled benchmark and review workspace

```bash
python -m tracker.benchmark 2025-01-28 2025-12-19
python -m tracker.workspace 2025-01-28 2025-12-19
```

Open http://127.0.0.1:8000. The workspace provides numerical revisions, metadata changes, BuildML rankings, release history and model evaluation. Select an economy, indicator and as-of date to compare the latest compatible imported vintages. History includes up to 12 releases and 151 observation years; missing and absent values remain distinct. The date selects the latest available imported release, not a reconstruction of intervening unpublished releases. Export the current filtered page or the selected historical series as JSON, including release identities and source fingerprints. Queries return at most 100 rows per request. Imported snapshots remain read-only during review.

The benchmark perturbs a fixed random 10% sample of held-out revisions using artificial spikes and decimal shifts, then compares BuildML, direct scikit-learn Isolation Forest and a symmetric-change magnitude ranking. Training data are unmodified, and the economy groups are disjoint. Average precision, ROC AUC, precision and recall at the seeded-fault review budget are reported per indicator and as macro averages. Untouched revisions are not verified error-free records. Results establish performance on this controlled task only, not real-world error detection or future-release accuracy. The two Isolation Forest implementations share a model family.

In the first [completed benchmark experiment](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/47968709842), BuildML and direct scikit-learn Isolation Forest both achieved macro average precision of 0.8282 and ROC AUC of 0.9513. The magnitude baseline achieved 0.8432 and 0.9528, respectively. The simpler baseline was stronger on these magnitude-oriented injected faults. The browser stage of that run identified a mobile layout defect.

Real-data browser checks and screenshots are generated in GitHub Actions; see the workflow artifacts. The historical explorer has access to the two currently imported source releases; further releases are required for temporal model validation.

Browser smoke tests require Playwright and Chromium. Run `python tests/browser_check.py` after generating the demo, or set CHROMIUM_PATH to use an existing Chromium installation.
