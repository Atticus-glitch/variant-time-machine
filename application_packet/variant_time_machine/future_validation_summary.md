# Future Validation Summary

## The basic promise

The project will make its predictions before it gets the answers. The model artifact, input rules, and evaluation procedure are already frozen. Future labels will be opened only after the July 2026 predictor-only candidates, features, and predictions have been saved and publicly time-bound.

This matters because the January 2022, January 2024, and July 2026 snapshots have already been used or opened in ways that make them ineligible. The opened 1,000 rows are also ineligible. The earliest official snapshot with genuinely unopened answers is January 2027-or-later.

## What is frozen

V8 and the original V9 are frozen. V9.1 is frozen as the strongest internal-development candidate, but it is not the official final model and has not received independent final validation.

The locked future evaluation identifies these exact records:

| Item | Value |
|---|---|
| Lock commit | `00f65baffbb3a64f44112aafa79396cca31ed614` |
| GitHub commit | <https://github.com/Atticus-glitch/variant-time-machine/commit/00f65baffbb3a64f44112aafa79396cca31ed614> |
| Artifact SHA-256 | `0d7a19a6289041daf79e56e7e407aa735d691742f01537ef64efbcb937533c13` |
| Lock SHA-256 | `2ee5159a0813d9888e513e691fde7d91b24987ce4eab40386891358e977b2a2f` |

The hashes act like file fingerprints. If a locked file changes, its fingerprint changes too. They make the exact artifact and lock checkable instead of asking readers to trust a filename.

## Why an external timestamp matters

A date written in a local file is not enough because a computer's local clock or the file itself can be changed. An unedited GitHub commit comment has a server-recorded timestamp outside the local machine. Binding the prediction and artifact hashes to that comment provides evidence that those exact commitments existed before the future labels were acquired.

The timestamp proves timing and file identity, not model quality. It does not show that the features are leak-free, that the model generalizes, or that its output is medically useful.

## January 2027-or-later process

1. Materialize the July 2026 predictor-only candidate set and allowed older-only features without acquiring or opening future archive labels.
2. Run the unchanged frozen artifact on those inputs.
3. Save the predictions and the exact inputs needed to identify the evaluated rows.
4. Hash the prediction files and relevant locked records.
5. Commit those records to GitHub.
6. Bind the hashes to an unedited GitHub commit comment so the GitHub server records the time.
7. Only after those steps, acquire and open the January 2027-or-later archive labels.
8. Match the committed predictions to the newly available answers and evaluate once.
9. Report the full result, including confusion counts, class-specific recall, balanced accuracy, uncertainty, exclusions, and any process deviation.

Prediction must come before label access. There will be no post-label tuning, threshold adjustment, feature change, row-rule change, model selection, or second attempt on that answer snapshot. Any later improvement must become a new development cycle and wait for a different genuinely unopened snapshot.

## What the result will and will not mean

The future test will ask whether the frozen model transfers to a later ClinVar period for this same narrow task: predicting benign-direction versus pathogenic-direction aggregate label movement among variants known to reach a clear later classification.

A strong result would support that limited claim. A weak result would be reported and would show that the internal evidence transferred poorly or not at all. Either result can teach us about time drift, overfitting, and the stability of the error tradeoff.

Even a strong result would not predict whether a VUS resolves, disease, disease risk, or patient outcome. It would not make the model medical advice or establish clinical validity. One future snapshot is an important test, not the end of validation.
