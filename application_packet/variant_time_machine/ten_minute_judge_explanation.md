# Ten-Minute Judge Explanation

## 1. Research Question

Imagine looking at a genetic variant in an older ClinVar record. Its classification is uncertain. Years later, ClinVar's aggregate label moves toward a clear benign or pathogenic classification. My research question is: could information in that older snapshot have predicted the direction of the later label movement?

I study variants already known to later reach a clear benign-direction or pathogenic-direction aggregate classification. I am not predicting which uncertain variants will resolve, whether a person will develop a disease, or what treatment someone should receive. The target is the movement of a database label over time.

## 2. Why It Matters

ClinVar records change as evidence and submitted interpretations change. Studying that history may reveal early signals of later classification direction.

Scientists already know that VUS is not one uniform category. Some VUS lean benign, some remain more truly unclear, and some lean pathogenic. Some laboratories use or have used submitter-specific labels such as VUS-low, VUS-mid, and VUS-high; these are not universal official guideline tiers. Variant Time Machine did not invent VUS subclassing. Its contribution is a time-based public ClinVar validation design with a frozen future test.

The two kinds of error also differ. A false alarm predicts pathogenic-direction movement when the label moves in the benign direction. A missed case predicts benign-direction movement when it moves in the pathogenic direction. Reducing missed cases may be worth more false alarms for some research goals, but that tradeoff must be reported rather than hidden inside one accuracy number.

## 3. Dataset

ClinVar is a public archive where laboratories and other submitters report variant interpretations. A variant of uncertain significance, or VUS, lacks enough evidence for a clear benign or pathogenic classification.

Variant Time Machine is a historical validation project. For variants known in hindsight to reach a clear direction, the model uses information available at an earlier cutoff to predict the later aggregate classification direction. This may overlap with VUS subclassing, but it does not create a clinical subclass system or replace expert interpretation.

The main comparison uses the same 1,000 records for V8 and V9.1. Those labels are now opened, so they can support development and analysis but not independent final validation.

## 4. Historical Setup

Historical ClinVar snapshots act like photographs of the database at different dates. An earlier snapshot shows what was visible before a later clear classification. A later snapshot provides the direction the aggregate label took.

This design only prevents time leakage when the cutoff is respected. Information appearing after the historical date cannot be treated as older evidence. A later snapshot also cannot count as unseen validation after its labels have been inspected.

The January 2022, January 2024, and July 2026 snapshots and the 1,000-row cohort have all been opened. They can support internal comparisons, but none can be the final validation set.

## 5. Model Design

The project has frozen V8 and original V9 models. V9.1 is frozen as the strongest internal-development candidate, but it is not the official final model.

The rule is to use only information available at the historical point, predict one of two movement directions, and score that prediction against the later aggregate label. I report several metrics because each answers a different question. Accuracy measures all correct predictions. Balanced accuracy averages recall across the two directions. Pathogenic-direction recall measures how many actual pathogenic-direction movements were found. Macro F1 balances precision and recall for both directions. The confusion matrix exposes the error tradeoff.

The model may partly detect evidence-strength patterns already present in older records. That is one possible interpretation, not proof of biological causation or proof that the model reproduces expert reasoning.

## 6. Validation Problem

The hardest part is preserving a fair test. Once labels are inspected and used to adjust a model, they become development information. Rerunning the adjusted model on the same rows does not make them independent again.

That is why the V8 and V9.1 comparison is asymmetric. V8 was sealed before evaluation on these labels. V9.1 was developed using the opened labels. Its fully nested estimate is useful internal evidence, but it does not restore unopened data and is not final validation.

## 7. V8 Result

On the opened 1,000-record cohort, V8 achieved 89.5% accuracy, 87.12% balanced accuracy, 83.33% pathogenic-direction recall, 90.91% benign-direction recall, and 84.04% macro F1.

Its confusion matrix was 740 true negatives, 74 false positives, 31 false negatives, and 155 true positives. V8 classified most records correctly but missed 31 pathogenic-direction cases. Its pre-evaluation seal gives this result stronger separation between model choice and evaluation than the later V9.1 estimate, but the cohort is now opened and cannot be reused as a future final test.

## 8. V9.1 Result

V9.1's fully nested internal estimate on the same cohort was 87.5% accuracy, 88.38% balanced accuracy, 89.78% pathogenic-direction recall, 86.98% benign-direction recall, and 82.33% macro F1. Its confusion matrix was 708 true negatives, 106 false positives, 19 false negatives, and 167 true positives.

Compared with V8, V9.1 reduced false negatives from 31 to 19 and increased pathogenic-direction recall from 83.33% to 89.78%. It also increased false positives from 74 to 106, while overall accuracy and macro F1 fell. V9.1 exchanged more false alarms for fewer missed pathogenic-direction movements. That is a tradeoff, not a simple overall win.

V9.1's component-weighted balanced accuracy was 89.39%. The paired component-weighted balanced-accuracy interval for V9.1 minus V8 was [-0.0123, 0.0378]. Because it crosses zero, the difference is compatible with V9.1 being slightly worse, essentially tied, or somewhat better on that metric. Combined with the asymmetric development history, this means there is no clear winner.

## 9. Main Limitations

The main limitation is the lack of independent final validation. V9.1 has not faced a sealed final test, and an opened snapshot cannot become held out again by changing its name or rerunning the analysis.

Interpretation is another limitation. Because VUS already spans lower to higher suspicion, some signal may reflect evidence-strength patterns in older records. The project does not show that the model discovered a biological mechanism, invented VUS subclassing, or can replace expert review.

The target is also narrow. The cohort starts with variants known to later reach a clear direction, so the results do not estimate whether an arbitrary VUS will resolve. They do not establish disease risk or patient outcomes. The claim must remain about ClinVar aggregate label movement.

## 10. Future Sealed Validation

The earliest acceptable final source is a genuinely unopened official ClinVar snapshot from January 2027 or later. The date alone is not enough; the labels must remain unopened until the predictions are locked.

Before accessing those labels, I will save the complete prediction file, calculate its cryptographic hash, commit it, and obtain an external GitHub timestamp. The hash acts like a fingerprint, while the commit and timestamp show when that exact file existed. Only then can the future labels be opened and compared with the predictions.

The future test will report the confusion matrix, balanced accuracy, pathogenic-direction recall, accuracy, and macro F1 without post-label tuning. It may be weaker or may fail to support the internal signal. That would still be scientifically useful because it would show that the development evidence did not transfer. A stronger result would provide the first independent support for the frozen candidate. Neither outcome would make this a patient-risk model.

## 11. What I Learned

The clearest lesson was that evaluation is part of the experiment, not paperwork afterward. Improving a score matters less if the project cannot show which labels were seen, when the model was frozen, and whether the test was independent.

I also learned why one metric is incomplete. V9.1 improved balanced accuracy and pathogenic-direction recall but lowered overall accuracy and macro F1. Its confusion matrix shows the cost: 32 more false positives for 12 fewer false negatives. The data reveal that tradeoff but do not decide which error matters more.

Most importantly, I learned to make the claim match the target. This project tests whether older public ClinVar records predict later aggregate label direction within a selected cohort. It does not predict VUS resolution, disease risk, or patient outcomes. It may overlap with existing VUS subclass ideas, but it does not replace expert interpretation.

The next meaningful result must come from predictions fixed and publicly timestamped before an eligible future snapshot is opened. Until then, V9.1 remains a frozen internal candidate with fewer missed pathogenic-direction cases, more false alarms, and no independent final validation.
