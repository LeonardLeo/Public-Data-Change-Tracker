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

The archive importer has been tested on generated workbooks, but not yet on the official archive files. Metadata worksheet names and series labels are retained; definitions and footnotes are not yet parsed. Regional aggregates remain alongside individual economies. Do not sum them together or interpret a numerical difference as proof of an error.

## Normalized CSVs

```bash
python -m tracker --db releases.sqlite ingest before.csv 2025-01-28 "Source reference" --kind official
python -m tracker --db releases.sqlite ingest after.csv 2025-12-19 "Source reference" --kind official
python -m tracker --db releases.sqlite report 2025-01-28 2025-12-19 comparison.html
```

CSV columns: economy, indicator, year, value. Empty values and two dots represent missing observations. The official label is supplied by the caller and is not an authenticity check.

## Current scope

BuildML integration and historical anomaly-model evaluation remain outstanding. Deterministic comparisons are the source of truth. The current report embeds its changes in HTML; full-volume comparisons will need a paginated query service.

Browser smoke tests require Playwright and Chromium. Run `python tests/browser_check.py` after generating the demo, or set CHROMIUM_PATH to use an existing Chromium installation.
