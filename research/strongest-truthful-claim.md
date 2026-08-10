# Strongest Truthful Claim

## Short Version

V9.1 improved pathogenic recall in internal development, but no unopened final validation has been completed.

## Medium Version

Variant Time Machine built historical ClinVar VUS reclassification datasets and tested multiple leakage-audited models. V9.1 achieved 88.38% balanced accuracy and 89.78% pathogenic recall in a fully nested internal-development estimate on 1,000 previously opened records, reducing false negatives compared with V8. However, because the labels were already opened during prior analysis and paired intervals with V8 cross zero, V9.1 is not an independent final validation result.

## Judge/Mentor Version

Variant Time Machine uses historical ClinVar snapshots to ask whether information available when a record was classified as a variant of uncertain significance can predict the direction of a later clear aggregate classification. V8 remains the strongest frozen retrospective-looking result, with 89.5% accuracy on its 1,000-row evaluation, while V9.1 is the strongest internal-development candidate. V9.1 raised pathogenic recall from V8's 83.33% to 89.78% and reduced false negatives from 31 to 19, but accuracy fell to 87.5% and false positives rose from 74 to 106. The paired interval against V8 crosses zero, and the labels had already been opened, so final sealed validation on genuinely unopened later data is still pending. This is retrospective research, not medical advice or clinical validation.

## Original V9 Context

Original V9 is preserved and scored lower than V8. Lower performance after manual-review or cleaner-dataset work can sometimes reflect a harder or differently constructed cohort rather than simple model failure. In this specific run, however, no human-reviewed clean labels were available: original V9 used the same 1,000 opened V8 rows with unchanged labels. Its lower score is reported rather than hidden.

## One-Sentence Takeaway

V8 remains the strongest frozen public-looking result, while V9.1 is the strongest internal-development candidate for a future sealed validation.

## Required Boundaries

- V9.1 is not an official final model.
- The existing 1,000 labels cannot be reused as an independent final test.
- V9.1 did not prove clear superiority over V8 or original V9.
- Scores from different cohorts must not be described as direct improvements.
- The task is conditional on records that later obtained a clear aggregate direction; it does not predict whether a VUS will resolve.
- No model in this project is clinically validated or suitable for medical interpretation.
