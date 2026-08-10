# Sealed Final Test Protocol

## Purpose

This protocol governs the first legitimate final evaluation of the frozen V9.1 candidate. It does not authorize a download or an evaluation today.

The repository currently contains a completion-state validator, not the final label-joining and metric-recomputation evaluator. Final completion is deliberately disabled until that evaluator, the predictor-only cohort builder, and an externally visible pre-label prediction-commitment hash and Git commit are frozen and pushed before answer labels are accessed.

## Required Sequence

1. Select and document the final-test membership rule before any later labels are inspected.
2. Freeze the model artifact, SHA-256, feature list, preprocessing code, and threshold before final evaluation.
3. Build old-snapshot features without opening or loading the newer answer labels.
4. Generate and save one prediction for every precommitted candidate before labels are loaded.
5. Hash the complete predictions file and record its row count, schema, candidate-membership hash, and creation time before labels are loaded.
6. Load newer labels only after the prediction commitment exists.
7. Keep every test record Variation-ID-disjoint and connected predictor-time gene-component-disjoint from all development and previously opened evaluation data. If zero overlap cannot be achieved, stop: that cohort cannot support the official final claim.
8. Run the final test once.
9. Permit a rerun only for a documented implementation bug. Preserve the original outputs, publish the bug report, identify whether labels were exposed, and state whether the rerun remains scientifically valid.
10. Report all eligible records, exclusions, class balance, metrics, uncertainty, calibration, baselines, failures, and unfavorable results.
11. Make no clinical, medical, diagnostic, patient-care, or condition-specific validity claim.

## Before-Label Commitment

The following must exist and be hashed before opening the newer snapshot:

- `outputs/final_validation/v9_1_candidate_manifest.json`
- predictor snapshot provenance and checksum
- candidate membership file built from predictor-time information only
- prior Variation-ID and connected-component exclusion ledger
- unlabeled feature table
- V9.1 predictions file
- `outputs/final_validation/v9_1_prediction_commitment.json`, recording the prediction-file SHA-256, row count, columns, predictor snapshot checksum, candidate-membership checksum, unlabeled-feature checksum, exclusion-ledger checksum, artifact checksum, exact threshold, evaluator checksum, and a declaration that labels were not loaded
- exact evaluator code and metric definitions
- majority and consequence-only baseline definitions

## Completion Gate

Final validation may be marked complete only when all three files exist:

- `outputs/final_validation/v9_1_final_predictions.csv`
- `outputs/final_validation/v9_1_final_metrics.json`
- `outputs/final_validation/v9_1_final_report.md`

The metrics record must identify the predictor and answer snapshots, prediction commitment hash, test size, class distribution, accuracy, balanced accuracy, component-weighted balanced accuracy when applicable, macro F1, both recalls, false positives, false negatives, the full confusion matrix, bootstrap intervals, calibration, majority baseline, consequence-only baseline, exclusions, and whether one-time evaluation integrity passed.

If any prerequisite is absent, `final_test_evaluated` remains false and dashboard status remains: **Final validation pending — no unopened final test set available yet.**

## Comparison Rule

V8 or V7 comparisons are allowed only when their frozen predictions can be generated legitimately on exactly the same final records without using later information. Scores from different cohorts must be shown separately with a warning and must not be described as paired improvement.
