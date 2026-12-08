# Evaluation protocol

The six releases from December 2024 to April 2026 are development data. April 2026 was examined in the temporal experiment and the later contextual ablation, so it is no longer an independent test set.

The World Bank [archive catalogue](https://datatopics.worldbank.org/world-development-indicators/wdi-archives.html) lists later vintages dated [15 July 2026](https://databank.worldbank.org/data/download/Archive/WDI_excel_2026_07_15.zip), [8 October 2026](https://databankfiles.worldbank.org/public/ddpext_download/Archive/WDI_EXCEL_2026_10_08.zip) and [11 November 2026](https://databank.worldbank.org/data/download/Archive/WDI_EXCEL_2026_11_11.zip). These links are identified from the catalogue; the corresponding observation data have not been imported or analysed in the present development work.

## Reservation

Reserve the October to November 2026 comparison for final evaluation. July and October releases may be used for development before the model is frozen. Do not inspect the November observations, derived revision counts or scores during feature selection.

Before opening the reserved vintage, record the exact commit, indicator scope, inclusion rules, model configurations, random seeds, fault definitions and metrics. Retain simple magnitude and robust baselines. Evaluate all selected methods on the same eligible rows and report exclusions, uncertainty and negative results. If results guide further model changes, mark the reserved period as development data and identify another independent evaluation source.

Synthetic fault experiments measure detection of the injected perturbations only. A separate real-review sample needs source-based analyst annotations, clear ambiguity handling, and ideally independent double review. Neither a high model score nor a changed WDI value is proof of an error.

This document reserves an evaluation period; it does not claim that final evaluation or independent review has been completed.

## Review sample

Run `python -m tracker.review_sample 2025-01-28 2025-12-19` to create a deterministic, stratified sample of changed observations with source references and two blank reviewer forms. The sample does not reveal model scores. Reviewers should work independently, record their source evidence and reconcile disagreements after their first pass. The strata deliberately oversample some change types; do not use an unweighted result to estimate prevalence. No reviewer labels have been supplied.
