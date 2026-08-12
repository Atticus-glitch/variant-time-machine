# Ten-Minute Judge Explanation

## 1. Research Question

Imagine looking at a genetic variant in an older ClinVar record. At that time, its classification is uncertain. Years later, ClinVar's aggregate label moves toward a clear benign or pathogenic classification. My research question is: could information in that older snapshot have predicted the direction of the later label movement?

The wording matters. I am studying variants already known to later reach a clear benign-direction or pathogenic-direction aggregate classification. I am not predicting which uncertain variants will eventually resolve. I am also not predicting whether a person will develop a disease. This is a prediction about the movement of a database label over time.

## 2. Why It Matters

ClinVar records change as evidence and submitted interpretations change. Studying that history may reveal early signals of later classification direction.

The two kinds of mistakes also have different meanings. A false alarm predicts pathogenic-direction movement when the later label moves in the benign direction. A missed case predicts benign-direction movement when the later label actually moves in the pathogenic direction. Depending on the research goal, reducing missed pathogenic-direction cases may be worth accepting more false alarms. But that choice has to be visible. It should not be hidden inside one overall accuracy number.

This work is not ready for clinical use. A ClinVar aggregate label is not a diagnosis, and label movement is not the same as biological truth or patient outcome. The value of this project is currently methodological: can a locked model make an honest prediction about a future database snapshot?

## 3. Dataset

ClinVar is a public archive where laboratories and other submitters report interpretations of genetic variants. A variant of uncertain significance, or VUS, lacks enough evidence for a clear benign or pathogenic classification.

My dataset is built around historical records for variants that are already known to later reach a clear direction. The target has two classes: benign-direction movement and pathogenic-direction movement. The model uses information available at an earlier historical cutoff and is evaluated against the later aggregate classification.

The main reported comparison uses the same cohort of 1,000 records for V8 and V9.1. Those records and their labels have now been opened. That makes them useful for analysis and model development, but it also limits what can be claimed from them.

## 4. Historical Setup

Historical ClinVar snapshots act like photographs of the database at different dates. An earlier snapshot shows what the record looked like before its later clear classification. A later snapshot provides the direction the aggregate label eventually took.

This design prevents a basic form of time leakage only when the cutoff is respected. Information that appeared after the historical date cannot be treated as if it had been known earlier. Just as important, a later snapshot cannot count as unseen validation after its labels have been inspected.

The January 2022, January 2024, and July 2026 snapshots have all been opened. The 1,000-row same-record cohort has also been opened. They can support internal comparisons, debugging, and learning, but none can be the final validation set.

## 5. Model Design

The project has gone through several frozen versions. V8 is frozen. The original V9 is also frozen. V9.1 is frozen as the strongest internal-development candidate, but it is not the official final model.

The modeling rule is simple even though the task is difficult: use only information available at the historical point, predict one of the two movement directions, and score it against the later clear aggregate label. I report several metrics because each answers a different question.

Accuracy is the fraction of all records classified correctly. Balanced accuracy gives equal weight to performance in the two classes, which is useful when the class counts are uneven. Pathogenic-direction recall asks what fraction of actual pathogenic-direction movements the model found. Macro F1 gives equal weight to the F1 score of each class. The confusion matrix makes the error tradeoff concrete by showing true negatives, false positives, false negatives, and true positives.

## 6. Validation Problem

The hardest part of this project is no longer just fitting a model. It is preserving a test that can still answer the question honestly.

If I inspect labels and then adjust a model, those labels become development information. Even if I later rerun the adjusted model on the same rows, the result is not an independent final test. The model-building process has already learned from that data, directly or indirectly.

That is why the V8 and V9.1 comparison is asymmetric. V8 was sealed before evaluation on the opened labels. V9.1 was developed using those opened labels. Its fully nested estimate is still internal; it does not make the data unopened again. The V9.1 result is not final validation.

## 7. V8 Result

On the opened 1,000-record cohort, V8 achieved 89.5% accuracy, 87.12% balanced accuracy, 83.33% pathogenic-direction recall, and 84.04% macro F1.

Its confusion matrix was:

- 740 true negatives
- 74 false positives
- 31 false negatives
- 155 true positives

These numbers show that V8 classified most records correctly, but it missed 31 pathogenic-direction cases. Because V8 was sealed before these labels were opened, this result has a stronger separation between model choice and evaluation than the later V9.1 estimate. Still, the cohort is now opened, so it cannot be reused as a future final test.

## 8. V9.1 Result

V9.1's fully nested internal estimate on the same 1,000 opened records was 87.5% accuracy, 88.38% balanced accuracy, 89.78% pathogenic-direction recall, and 82.33% macro F1.

Its confusion matrix was:

- 708 true negatives
- 106 false positives
- 19 false negatives
- 167 true positives

Compared with V8, V9.1 found more of the pathogenic-direction cases. The number of false negatives fell from 31 to 19, and pathogenic-direction recall rose from 83.33% to 89.78%. But the number of false positives rose from 74 to 106. Overall accuracy fell from 89.5% to 87.5%, and macro F1 fell from 84.04% to 82.33%. Balanced accuracy increased from 87.12% to 88.38%.

So V9.1 made a specific trade: more false alarms in exchange for fewer missed pathogenic-direction movements. I do not think the honest summary is simply that V9.1 is better.

The paired, component-weighted balanced-accuracy interval for V9.1 minus V8 was [-0.0123, 0.0378]. The interval crosses zero. In plain language, the measured difference is compatible with V9.1 being slightly worse, essentially tied, or somewhat better on that metric. Combined with the asymmetric development history, this means there is no clear winner.

## 9. Main Limitation

The main limitation is the lack of independent final validation. V9.1 is the strongest internal-development candidate, but it has not faced a sealed final test. I cannot solve that problem by calling an old snapshot "held out" after I have already seen it.

This limitation affects the strength of the conclusion, not just the wording. Internal estimates can help choose a candidate and understand its errors. They cannot prove how well the whole development process will generalize to genuinely unseen future labels.

There is also a boundary on the target itself. The cohort starts with variants known to later reach a clear benign or pathogenic direction. Therefore, the results do not estimate the chance that an arbitrary VUS will resolve. They also do not establish actual disease risk or patient outcomes. Extending the claim beyond ClinVar aggregate label movement would answer a different question from the one tested here.

## 10. Future Sealed Validation

The earliest acceptable final validation source is a genuinely unopened official ClinVar snapshot from January 2027 or later. The date alone is not enough. The labels must truly remain unopened until after the predictions are locked.

Before those future labels are accessed, I will save the complete prediction file, calculate and record its cryptographic hash, commit it, and obtain an external GitHub timestamp. The hash acts like a fingerprint: if even one prediction changes, the fingerprint changes. The commit and external timestamp provide public evidence of when that exact file existed.

Only after those steps can the future labels be opened and compared with the predictions. That order creates a clear audit trail. It separates prediction from evaluation and prevents quiet revisions after seeing the answers.

The future test should report the same kinds of results used here, including the confusion matrix, balanced accuracy, pathogenic-direction recall, accuracy, and macro F1. Whatever the result, it should be reported as it is. A weaker result would be scientifically useful because it would reveal that the internal development evidence did not carry forward. A stronger result would provide the first independent support for the frozen candidate. Neither outcome would turn this into a patient-risk model.

## 11. What I Learned

The clearest lesson was that model evaluation is part of the experiment, not paperwork after the experiment. I began with the instinct to improve scores. I ended up paying just as much attention to which labels had been seen, when a model was frozen, and whether a result could still count as independent.

I also learned why one metric can tell an incomplete story. V9.1 improved balanced accuracy and pathogenic-direction recall, yet lowered overall accuracy and macro F1. Its confusion matrix explains why: it accepted 32 additional false positives while reducing false negatives by 12. Whether that trade is desirable depends on the purpose of the model. The data do not make that value judgment for us.

Most importantly, I learned to make the claim match the target. This project predicts the historical direction of ClinVar aggregate label movement within a selected group of variants. It does not predict VUS resolution, disease risk, or patient outcomes. That narrower statement may sound less dramatic, but it is the statement the experiment can actually support.

The next meaningful result cannot come from another pass over the same opened records. It has to come from a prediction file that is fixed, fingerprinted, and publicly timestamped before an eligible future snapshot is opened. Until then, V9.1 remains what the evidence says it is: a frozen internal candidate with fewer missed pathogenic-direction cases, more false alarms, and no independent final validation yet.
