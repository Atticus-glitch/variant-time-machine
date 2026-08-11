# Future Validation Lock

## Lock State

**Status: SEALED_WAITING_FOR_FUTURE_DATA**

| Lock field | Value |
|---|---|
| Project | Variant Time Machine |
| Created | `2026-08-10T22:49:25Z` |
| Updated for GitHub publication | `2026-08-11T00:46:42Z` |
| Git commit before this update | `57abdd9a7a2ea08c36cfeb78dae8deb9ec669d1f` |

V9.1 is frozen as an internal-development candidate. No independent final validation has been completed. The project is waiting for a genuinely unopened January 2027-or-later ClinVar snapshot. Do not use the opened 1,000-record development cohort as final validation. Predictions must be saved and hashed before future labels are opened.

**Changing the model after inspecting future labels invalidates the sealed test.**

No final test has been evaluated. This document does not authorize a download, label extraction, model search, threshold change, or clinical claim.

## Frozen Candidate

| Item | Frozen value |
|---|---|
| Candidate | V9.1 internal-development candidate |
| V8 registry | `outputs/model_registry/model_v8.json`; SHA-256 `999bfb8b7823085f50958a21e2212a0e2f914d5586c2295139ed8624aa68998a` |
| Original V9 registry | `outputs/model_registry/model_v9_original.json`; SHA-256 `d01c8089e972ff37f4f9ca0134213261b83fc69f82dee3be2df18d8485a689db` |
| V9.1 registry | `outputs/model_registry/model_v9_1.json`; SHA-256 `c65cb451b114304744768d03a39bb2d299773a7aeb3953b7e1fe5705b69e2625` |
| Artifact | `outputs/v9_1_development/model.joblib` |
| Artifact SHA-256 | `0d7a19a6289041daf79e56e7e407aa735d691742f01537ef64efbcb937533c13` |
| Candidate manifest | `outputs/final_validation/v9_1_candidate_manifest.json` |
| Git state before this lock | `57abdd9a7a2ea08c36cfeb78dae8deb9ec669d1f` |
| Primary threshold | Frozen reported value `0.50`; exact inference value `0.4999999999999998` |
| Safety threshold | Frozen reported value `0.37`; exact value `0.3699999999999999`; report-only |
| Selected family | ExtraTrees |
| Selected configuration | `depth_None_min_5_class_balanced` |
| Feature set | Ordered 64-feature `all_allowed_non_leaky` list in `outputs/leakage_audits/v9_1_feature_audit.json` |
| Preprocessing | `v8_features` in `src/variant_time_machine/ai_temporal_v8.py` |
| Final test evaluated | `false` |
| Official final model | `false` |
| Independent final test | `false` |

The primary threshold must not be rounded to `0.5` during inference. The safety threshold is not an alternative decision threshold and must not be tuned or promoted after future labels are seen.

## Opened Snapshots

The following snapshots are permanently ineligible as unopened final tests:

| Snapshot | Status |
|---|---|
| January 6, 2022 | Accessed |
| January 4, 2024 | Accessed |
| July 2, 2026 | Accessed |

The 1,000-record cohort used in V8, original V9, and V9.1 analysis is also opened and permanently ineligible as independent final validation.

The earliest acceptable answer snapshot is an official ClinVar release dated **January 1, 2027 or later**. Reaching that date does not itself make a release valid. The project must first confirm that the exact archive has never been downloaded, parsed, queried, previewed, indexed, or otherwise accessed by the project before the prediction commitment.

## Final Validation State

- Final validation: **not run**.
- Sealed final test available today: **no**.
- Official final model: **false**.
- Independent final test: **false**.
- Earliest acceptable answer snapshot: **January 2027 or later**.
- Forbidden sources: the opened January 2022, January 2024, and July 2026 snapshots, plus the opened 1,000-record development cohort.
- Core rule: save predictions, calculate their SHA-256, and externally timestamp that hash before any future outcome labels are opened.

## Frozen Predictor Cohort Definition

The candidate population is determined entirely from the official July 2, 2026 predictor archive with SHA-256 `b3da921c707ff50cb4822f04d961834a9e89ef864b4c28bb5308245b93ac4077`. Future outcomes may not affect membership.

The exact deterministic membership rule is:

1. Aggregate every July 2026 source row by canonical numeric Variation ID before applying eligibility rules.
2. Require the complete aggregate germline clinical-significance set to be exactly `Uncertain significance`.
3. Require the aggregate origin scope to be exactly `germline`.
4. Require a nonempty canonical Allele ID set and at least one usable predictor-time gene token.
5. Normalize gene tokens using NFKC, uppercase text, splitting on comma, semicolon, or pipe, and removing empty values, `-`, and `NOT PROVIDED`.
6. Build connected components across the complete eligible July candidate graph before exclusions. Records sharing any normalized gene token are connected transitively.
7. Exclude an entire component if any member Variation ID or any component gene token appears in the frozen prior-exposure universe.
8. Include every remaining candidate. Do not class-balance, inspect model probabilities, select a favorable fixed count, or use later resolution status.
9. Sort membership by numeric Variation ID and use canonical UTF-8 serialization with fixed columns and LF line endings.
10. Do not add replacements when candidates remain uncertain, disappear, change scope, or fail the frozen answer match.

The prior-exposure universe includes all records whose later labels were computationally or manually accessed before this lock, including the broad Clue Score data, V7 and V8 temporal tests, V9/V9.1 development records, and recorded pilot histories. The JSON lock records the source hashes. Before any future archive is accessed, the predictor-only builder must save and hash a canonical prior-exclusion ledger derived from those frozen sources.

The frozen identity fields are Variation ID, predictor snapshot date, predictor Allele IDs, normalized predictor gene tokens, predictor-time component SHA-256, and a canonical predictor-identity SHA-256. Allele IDs, gene identity, component identity, RCV identity, phenotype identity, and absolute coordinates are audit fields only. They are not V9.1 model inputs.

The membership table is deliberately not materialized by this lock task. Its source, executable builder, identity schema, canonical CSV quoting and line endings, component hashing, prior-source extraction, and exclusions are frozen now in `src/variant_time_machine/future_candidate_cohort.py`. It must be materialized, hashed, and committed before a future outcome archive is downloaded or accessed. This preserves the January workflow without making membership outcome-dependent.

## Frozen Future Answer Rule

After predictions are sealed, the one-time evaluator may score only precommitted candidates that satisfy all of these rules in the authenticated answer archive:

1. The Variation ID is present in the frozen predictor membership.
2. The nonempty canonical Allele ID set exactly matches the predictor identity.
3. The answer scope is exclusively germline.
4. The aggregate germline classification is unambiguous and maps to one frozen benign-direction or pathogenic-direction outcome.
5. Missing, unresolved, conflicting, identity-changed, and scope-changed candidates remain in the accounting and are never replaced.

The evaluated outcome subset will therefore usually be smaller than the predictor membership. The final report must reconcile every sealed prediction as evaluated or as one predeclared exclusion category.

## Contamination Rules

- Do not train V10, V11, or another candidate on the opened cohort and call it independent evidence.
- Do not refit, recalibrate, replace, serialize again, or otherwise modify the V9.1 artifact.
- Do not alter the feature order, preprocessing, primary threshold, safety threshold use, candidate-selection rules, membership rule, or answer rule.
- Do not inspect counts, labels, class balance, resolution rates, or subgroup outcomes from a future archive before predictions and their commitment are externally published.
- Do not choose January versus a later answer date after examining January outcomes. If a predeclared release is inadequate, preserve all original files and document the stop decision before considering a later release.
- Do not call development, nested validation, or an opened retrospective cohort an independent final result.
- Do not use the result clinically or medically.

## January 2027 Checklist

1. Confirm official ClinVar snapshot exists.
2. Confirm it has not previously been accessed by the project.
3. Record source URL, release date, and SHA-256.
4. Download safely.
5. Build candidate feature table from allowed old information only.
6. Do not load final outcome labels yet.
7. Run frozen V9.1 candidate.
8. Save predictions.
9. Hash predictions with SHA-256.
10. Commit or otherwise externally timestamp prediction hashes.
11. Only then extract January 2027-or-later labels.
12. Evaluate once.
13. Report metrics honestly.
14. Compare to baselines where fair.
15. Do not tune the model after seeing labels.
16. If a bug requires rerun, document the bug, changed code, old hash, new hash, and reason.

The task inventory above preserves the requested human checklist. The executable lock is stricter: it requires the prediction Git anchor to predate archive acquisition. Therefore step 4 is limited to safe transfer planning until steps 5 through 10 are complete; no future answer-archive bytes may be downloaded, parsed, previewed, indexed, or queried before that anchor exists.

The external timestamp in step 10 must be an unedited GitHub commit comment. Its GitHub-server `created_at` must bind the public prediction commit, prediction SHA-256, and Future Validation Lock SHA-256. A local commit date or a typed URL is not sufficient.

## Append-Only Completion

The static lock and frozen V9.1 candidate manifest always retain `final_test_evaluated: false`; they are never edited to signal completion. `src/variant_time_machine/future_validation_evaluator.py` computes later status from append-only files. It verifies that the prediction commitment is byte-identical to the version in the named pre-label Git commit, reruns the frozen cohort builder, rehashes membership and exclusions, requires the exact ordered 64-feature table, reloads the frozen V9.1 artifact, reproduces every probability and thresholded prediction, rebuilds labeled outcomes directly from the authenticated future archive, and recomputes metrics, baselines, calibration, and draw-specific component-bootstrap intervals. Evaluated plus unresolved/excluded rows must reconcile to every sealed prediction. A separate final-result Git anchor must contain byte-identical answer metadata, labeled outcomes, metrics, and report. This replaces the older intentionally disabled planning validator for the future experiment without changing that historical file.

## Integrity

`outputs/final_validation/future_validation_lock.json` is the machine-readable contract. It records SHA-256 hashes for the artifact, registry, run manifest, candidate manifest, feature audit, preprocessing, V9.1 selection configuration, threshold selection, sealed protocol, this document, deterministic cohort builder, append-only future evaluator, and lock validator. It also contains a canonical payload SHA-256 computed with the digest field omitted.

The canonical payload digest detects accidental edits but is not an external signature because it can be recomputed. Git publication of the lock is the durable public commitment. Any later prediction commitment must cite this lock, its Git commit, and all materialized candidate hashes before future labels are accessed.

This is preliminary research infrastructure, not clinical validation and not a medical tool.

## Clinical-Use Boundary

This project is not medical advice, is not diagnostic, and is not for patient decision-making.
