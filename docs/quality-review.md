# Verification and acceptance

## Review 1 — analytical correctness

The verified reference run (48040683913) passed 92 unit tests and three responsive browser configurations. An independent cross-artifact reconciliation of its exported numerical observations, metadata and uncertainty results checked all 27,886 interval records, 24,838 corresponding changed observation records, 3,048 unchanged numerical keys with altered bounds and 51,232 point-containment checks. All matched. A separate database-level reconciliation is now included in CI to reproduce denominator and interval checks directly from the imported snapshots.

The October–November 2026 negative control contained 175,560 unchanged observation keys. Its real-data browser exercise passed at 1440, 390 and 320 pixels (run 48040984498). It is not a positive anomaly-detection benchmark.

The earlier synthetic perturbation tests show that simple magnitude rankings can outperform the Isolation Forest ranking. The numerical register therefore provides a transparent magnitude ordering without requiring the machine-learning dependencies. BuildML ranking remains an exploratory, indicator-specific alternative. No independent human interpretation or confirmed-error labels are claimed.

## Review 2 — application and accessibility

The desktop, tablet and mobile uncertainty screenshots from run 48040683913 were visually inspected. The desktop overview measured 1440 × 1247 pixels, the mobile overview 390 × 1300 pixels. The mobile uncertainty inspector remains dense; visual and keyboard checks for the current commit are required. Full accessibility conformance is not established by these browser checks.

## Review 3 — repository and reproducibility

The original reference workbooks can be acquired from the publisher and fingerprint-verified in a clean directory (run 48040345963). Full workbooks have been removed from the current development tree; historical Git objects are unaffected. Validate all workflows, current README image references and actual repository metadata before closure. A merge must not precede the acceptance decision.

The three review areas remain open until final-head validation and any outstanding corrective work are complete.
