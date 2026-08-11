# Sealed Final Test Protocol

## Purpose

This protocol governs the first legitimate final evaluation of the frozen V9.1 candidate. It does not authorize a download or an evaluation today.

The original V9.1 candidate manifest preserves its legacy planning gate and disabled completion validator. The subsequently frozen Future Validation Lock adds the deterministic predictor-only cohort builder and append-only label-joining and metric-recomputation evaluator. For the future experiment, `outputs/final_validation/future_validation_lock.json` and `src/variant_time_machine/future_validation_evaluator.py` supersede that legacy completion-state gate without changing the V9.1 model artifact.

## Required Sequence

1. Select and document the final-test membership rule before any later labels are inspected.
2. Freeze the model artifact, SHA-256, feature list, preprocessing code, and threshold before final evaluation.
3. Build old-snapshot features without opening or loading the newer answer labels.
4. Generate and save one prediction for every precommitted candidate before labels are loaded.
5. Hash the complete predictions file and record its row count, schema, candidate-membership hash, and creation time before labels are loaded.
6. Load newer labels only after the prediction commitment and exact lock/prediction commits are verifiably public on GitHub, and an unedited GitHub commit comment provides a server-created timestamp binding the prediction SHA-256 and lock SHA-256.
7. Keep every test record Variation-ID-disjoint and connected predictor-time gene-component-disjoint from all development and previously opened evaluation data. If zero overlap cannot be achieved, stop: that cohort cannot support the official final claim.
8. Run the final test once.
9. Permit a rerun only for a documented implementation bug. Preserve the original outputs, publish the bug report, identify whether labels were exposed, and state whether the rerun remains scientifically valid.
10. Report all eligible records, exclusions, class balance, metrics, uncertainty, calibration, baselines, failures, and unfavorable results.
11. Make no clinical, medical, diagnostic, patient-care, or condition-specific validity claim.

## Before-Label Commitment

The following must exist and be hashed before opening the newer snapshot:

- `outputs/final_validation/v9_1_candidate_manifest.json`
- `outputs/final_validation/future_validation_lock.json` and the public Git commit containing its byte-identical contents
- predictor snapshot provenance and checksum
- candidate membership file built from predictor-time information only
- prior Variation-ID and connected-component exclusion ledger
- unlabeled feature table
- V9.1 predictions file
- `outputs/final_validation/v9_1_prediction_commitment.json`, recording the prediction-file SHA-256, row count, columns, predictor snapshot checksum, candidate-membership checksum, unlabeled-feature checksum, exclusion-ledger checksum, artifact checksum, exact threshold, evaluator checksum, and a declaration that labels were not loaded
- `outputs/final_validation/v9_1_prediction_git_anchor.json`, naming a public GitHub commit that contains the byte-identical prediction commitment and the API URL of an unedited GitHub commit comment whose server timestamp binds the commit, prediction SHA-256, and lock SHA-256
- exact evaluator code and metric definitions
- majority and consequence-only baseline definitions

## Completion Gate

Final validation may be marked complete only when all of these files exist and pass the Future Validation Lock evaluator:

- `outputs/final_validation/future_candidate_identity_manifest.json`
- `outputs/final_validation/future_candidate_membership.csv`
- `outputs/final_validation/future_prior_exclusion_ledger.csv`
- `outputs/final_validation/future_unlabeled_features.csv`
- `outputs/final_validation/v9_1_final_predictions.csv`
- `outputs/final_validation/v9_1_prediction_commitment.json`
- `outputs/final_validation/v9_1_prediction_git_anchor.json`
- `outputs/final_validation/future_answer_snapshot_metadata.json`
- `outputs/final_validation/future_labeled_outcomes.csv`
- `outputs/final_validation/v9_1_final_metrics.json`
- `outputs/final_validation/v9_1_final_report.md`
- `outputs/final_validation/v9_1_final_result_git_anchor.json`

The evaluator must reproduce candidate membership and 64-feature values from the frozen July source, reproduce every probability with the frozen V9.1 artifact, derive labels from the authenticated future archive, reconcile every evaluated or excluded prediction row, and recompute the test size, class distribution, accuracy, balanced accuracy, component-weighted balanced accuracy, macro F1, both recalls, false positives, false negatives, confusion matrix, component-bootstrap intervals, calibration, majority baseline, consequence-only baseline, and exclusions.

If any prerequisite is absent or either Git commit is not verifiably public, `final_test_evaluated` remains false and dashboard status remains: **SEALED_WAITING_FOR_FUTURE_DATA**.

## Comparison Rule

V8 or V7 comparisons are allowed only when their frozen predictions can be generated legitimately on exactly the same final records without using later information. Scores from different cohorts must be shown separately with a warning and must not be described as paired improvement.
