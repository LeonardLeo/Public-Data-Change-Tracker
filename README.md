# Public Data Change Tracker

Development statistics can change long after the year they describe. Comparing two releases should make it possible to tell which values were revised, which were withdrawn and which records appeared for the first time.

The current prototype stores dated observation snapshots in SQLite and produces an interactive revision register. Each release has a source reference and SHA-256 fingerprint of the imported CSV. The included demonstration uses invented observations, not official development statistics.

## Run the prototype

Python 3.10 or later. The core comparison uses the standard library.

```bash
python -m demo.generate
python -m unittest discover -s tests -v
```

Open `demo/index.html` in a browser. Search by economy or indicator, filter by change type, browse pages and inspect the selected record.

To compare your own normalized CSVs:

```bash
python -m tracker --db releases.sqlite ingest before.csv 2025-01-28 "Source reference" --kind official
python -m tracker --db releases.sqlite ingest after.csv 2025-12-19 "Source reference" --kind official
python -m tracker --db releases.sqlite report 2025-01-28 2025-12-19 comparison.html
```

CSV columns: `economy,indicator,year,value`. Empty values and `..` represent missing observations. The caller must verify source authenticity, licensing and consistent indicator definitions. `official` is a caller-supplied label, not an authenticity check. The hash covers the normalized CSV, not its upstream archive. Imports are transactional; repeated identical imports are idempotent and changed content cannot overwrite an existing release via the importer.

## Data and interpretation

The intended first source is the [World Development Indicators archives](https://datatopics.worldbank.org/world-development-indicators/wdi-archives.html). The archive workbook adapter and official-data validation are not yet implemented. Differences are numerical observations, not proof of errors or changes in definition. Relative differences are undefined at zero and rounded for display. A missing value is distinct from an absent record.

BuildML integration is not yet implemented or tested. The planned model will prioritize unusual revisions using previously observed revisions for training and a later release pair for evaluation. Deterministic comparisons remain the source of truth.

The prototype generates a self-contained report in memory; large releases require a paginated query service rather than embedding all changes in a single page.

![Desktop prototype using synthetic data](demo/desktop.png)

Browser smoke tests: `CHROMIUM_PATH=/usr/bin/chromium python tests/browser_check.py` (requires Playwright and Chromium; omit the environment variable for a Playwright-managed browser).
