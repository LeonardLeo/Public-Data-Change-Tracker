# Evaluation protocol

The six releases from December 2024 to April 2026 are development data. April 2026 was examined in the temporal experiment and the later contextual ablation, so it is no longer an independent test set.

The World Bank [archive catalogue](https://datatopics.worldbank.org/world-development-indicators/wdi-archives.html) lists later vintages dated [15 July 2026](https://databank.worldbank.org/data/download/Archive/WDI_excel_2026_07_15.zip), [8 October 2026](https://databankfiles.worldbank.org/public/ddpext_download/Archive/WDI_EXCEL_2026_10_08.zip) and [11 November 2026](https://databank.worldbank.org/data/download/Archive/WDI_EXCEL_2026_11_11.zip). These links were identified from the catalogue before the evaluation configuration was frozen.

## Reservation

Reserve the October to November 2026 comparison for final evaluation. July and October releases may be used for development before the model is frozen. Do not inspect the November observations, derived revision counts or scores during feature selection.

Before opening the reserved vintage, record the exact commit, indicator scope, inclusion rules, model configurations, random seeds, fault definitions and metrics. Retain simple magnitude and robust baselines. Evaluate all selected methods on the same eligible rows and report exclusions, uncertainty and negative results. If results guide further model changes, mark the reserved period as development data and identify another independent evaluation source.

Synthetic fault experiments measure detection of the injected perturbations only. A separate real-review sample needs source-based analyst annotations, clear ambiguity handling, and ideally independent double review. Neither a high model score nor a changed WDI value is proof of an error.

The reserved acquisition ran after the configuration was frozen. The result is recorded below.

## Review sample

Run `python -m tracker.review_sample 2025-01-28 2025-12-19` to create a deterministic, stratified sample of changed observations with source references and two blank reviewer forms. The sample does not reveal model scores. Reviewers should work independently, record their source evidence and reconcile disagreements after their first pass. The strata deliberately oversample some change types; do not use an unweighted result to estimate prevalence. No reviewer labels have been supplied.

## Locked evaluation configuration

Frozen development commit: `12288c97b66d9a3e2adad16248a082402539a1da`. The evaluation workflow checks that the temporal experiment, feature extraction, perturbation and metric implementations, import and history logic, and dependency requirements match this commit before reading the reserved observations.

- Scope: the original ten indicators and observation years 1960–2025. Include revised, nonmissing numeric pairs only; minimum 100 training and 100 test revisions per eligible indicator. Include all published economy codes and disclose overlapping aggregates.
- Training: eight earlier vintages, seven adjacent comparisons ending 8 October 2026. Testing: 8 October to 11 November 2026, with no November rows in fitting.
- Methods: original BuildML Isolation Forest and direct scikit-learn equivalent (100 trees, contamination 0.05, seed 42), absolute symmetric change and training-only median/MAD. The magnitude baseline is the preferred simple ranking for magnitude-related faults; no method is designated effective for direction reversal. Contextual BuildML is excluded from the locked primary comparison because it worsened development results.
- Seed 42, three separate perturbation scenarios, floor of 10% of each eligible indicator's test revisions (minimum one). Spikes and decimal shifts use the existing benchmark implementation; direction reversal reflects the revised value around the earlier value. The existing spike fallback is retained where a perturbation would leave the value unchanged.
- Primary metric: per-indicator average precision and unweighted macro-average precision. Secondary metrics: ROC AUC, precision and recall at the seeded review budget, unmodified alert rate and counts. Report all per-indicator results, exclusions, and min/max average precision across indicators as descriptive heterogeneity rather than confidence intervals.
- The July, October and November archive downloads are new acquisitions. Record their exact archive and workbook fingerprints; no pre-existing publisher checksum is claimed. Keep the frozen development and final-evaluation artifacts separate.
- Results will not be used to tune this model while retaining an independent evaluation claim. This is a later-publication synthetic-fault experiment, not independently labelled real-error detection.

The source-review sample produced 134 records across 45 strata; human reviews are still unfilled.

## Locked evaluation outcome

The [locked run](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/48034205794) successfully acquired and imported all three later archives, but the frozen experiment stopped with `No eligible indicators`. The minimum of 100 training and 100 test numeric revisions per indicator was not relaxed. No average precision or other model metric can be reported for this pair. Acquisition fingerprints were retained. A separate diagnostic audit records the observed counts against the original threshold without fitting or selecting a model. This pair must not be presented as a successful independent validation.

The independent human-review sample is distinct from automated source-cell reconciliation. Automated findings can prefill factual source evidence but cannot be passed off as independent analyst interpretations.

The command `python -m tracker.review_evidence EARLIER_XLSX LATER_XLSX` independently scans source worksheet keys and attaches exact observation cells, archived notes and fingerprint checks to the blinded packet. Both reviewer forms remain untouched. Automated evidence is not a human interpretation or a model error label.

The [eligibility audit](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/48037552427) reproduced the pinned acquisitions and found all 175,560 observation keys unchanged, including zero numeric revisions for each of the ten indicators. This confirms ineligibility; no model was fitted. The pair is useful as an unchanged-release functional test, not a positive fault-detection benchmark.
