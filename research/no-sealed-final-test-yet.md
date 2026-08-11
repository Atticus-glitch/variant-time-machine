# No Sealed Final Test Yet

## Why V9.1 Is Not Official Final

V9.1 was selected with fully nested grouped validation, but all 1,000 evaluation labels had already been opened during V8 analysis. Nested validation improves the honesty of internal model selection; it cannot turn reused labels into a new independent final exam.

The existing records have been exposed through V8 metrics and predictions, error analysis, the manual-review queue, original V9 training, V9.1 feature/model selection, and V9.1 out-of-fold predictions. Reusing them again would measure adaptation to known evidence rather than untouched generalization.

## Data Needed Next

The project needs an official ClinVar snapshot later than July 2, 2026 that has not been accessed before predictions are frozen. The recommended planning interval is July 2026 predictor data to January 2027 or a later answer snapshot. Before the later labels are read, the project must preselect July VUS candidates, remove prior Variation IDs and connected gene components, build older-only features, generate V9.1 predictions, and hash the predictions file.

Based on the July 2026 archive, plan for roughly 450-550 MB compressed download and 4-8 GB of temporary/processed storage. The current machine has enough free disk in principle, but the archive may exceed the 500 MB large-download threshold. Its exact official size, URL, and checksum must be reviewed in the dashboard, and the user must explicitly confirm the transfer.

## Exact Next Step

Do not download or score anything yet. Preserve and review the frozen predictor-only July 2026 candidate builder, exclusion ledger rules, and metric-recomputing one-time evaluator recorded by the Future Validation Lock. Before accessing a genuinely later official snapshot, generate predictions, hash them, and push an externally visible pre-label commitment. Then follow `research/sealed-final-test-protocol.md` once and report the result even if it is worse.

**Final validation pending — no unopened final test set available yet.**
