# Reproducibility and verification

## Reference analysis

The [reference validation](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/48042450748) reconstructs the January and December 2025 releases from fingerprint-checked source workbooks, verifies the database, compares metadata, and executes the ranking, clustering and interval analyses.

| Verification | Result |
|---|---:|
| Unit tests | 93 passed |
| Source-review sample checks | 268 matched |
| Heatmap cells independently reconciled | 70 |
| Comparable numeric observations | 102,557 |
| Numeric revisions | 59,664 |
| Published interval records reconciled | 27,886 |
| Point-containment checks | 51,232 |

The reconciliation procedure independently joins the original imported observations and reconstructs the heatmap denominators and interval relationships. Run `PYTHONPATH=. python tests/reconcile_analysis.py` after generating the analytical artifacts. The original workflow includes the machine-readable reconciliation report.

## Independent BuildML reconciliation

The exported reference comparison was used to independently reconstruct 14,406 profile values across 2,058 economy-indicator profiles, and verify all 500 ranked observations. Training and held-out economy codes were disjoint. Using training-only standardization, a direct scikit-learn KMeans reproduction achieved an adjusted Rand index of 1.0 against BuildML's 525 held-out assignments. Silhouette, Calinski–Harabasz and Davies–Bouldin scores were independently reproduced.

The reproducible check is `PYTHONPATH=. python tests/reconcile_buildml.py` after generating the comparison, ranking and pattern artifacts. It verifies numerical consistency of the analytical workflow, not independent error labels or causal categories.

## Browser checks and performance

The reference validation exercised desktop, tablet and mobile layouts, source-row inspection, keyboard navigation, revision-magnitude ordering, history exports and journal persistence. The minimum active heatmap text contrast was 5.65:1. Browser tests are not equivalent to full accessibility conformance or human usability studies.

A small concurrent loopback query test checked 168 responses at one, four and eight clients, without discrepancies. Cold index construction took about 3.55 seconds; same-process cached openings took about 0.12 seconds. The derived index occupied 121 MB. These are local measurements rather than production deployment results.

## Historical reconstruction and evaluation

The [six-release workflow](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/48042450775) verifies chronological reconstruction and the Nigeria life-expectancy research exercise. The [unchanged-release exercise](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/48040984498) checks the October–November 2026 comparison, with 175,560 unchanged observation keys, at desktop, mobile and narrow-screen widths.

Magnitude ranking and robust statistical baselines are retained because they performed well in the controlled perturbation experiments. BuildML rankings and clusters are descriptive research tools. See [the evaluation protocol](evaluation-protocol.md) for the exact experiments and their limitations.

## Reproduce the source data

The [clean acquisition workflow](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/48040345963) downloads the original workbooks into an empty directory and reproduces the reference import and comparison. The current source tree does not bundle these raw workbooks. Their previously committed versions remain in earlier Git history. See [data sources](data-sources.md) for attribution and terms.
