# Three-Minute Explanation

Imagine that a genetic variant is listed in ClinVar as uncertain in one year, then moves toward a clear pathogenic classification several years later. Could the older record have given an early signal about the direction of that change?

That is the question behind Variant Time Machine. ClinVar is a public archive of submitted variant interpretations, and its aggregate classifications can change as evidence changes. A variant of uncertain significance, or VUS, does not have enough evidence for a clear benign or pathogenic classification.

VUS is not one uniform bucket. Some VUS lean benign, some remain more truly unclear, and some lean pathogenic. Some labs use or have used submitter-specific labels such as VUS-low, VUS-mid, and VUS-high; these are not universal official guideline tiers. My project did not invent that idea and does not replace expert interpretation. It asks whether older public ClinVar records contain signals that predict later VUS reclassification direction.

The task is narrower than predicting every VUS. I study variants already known to later reach a clear benign or pathogenic direction. The model sees an older snapshot and predicts which direction the later aggregate label moved. It does not predict whether a VUS will resolve, disease risk, patient outcome, or treatment.

Historical snapshots make this possible, but the test is fair only if later labels remain hidden while predictions are fixed. Once a snapshot has been opened, it cannot become unseen data again.

The project has frozen V8 and original V9 models, plus V9.1, the frozen strongest internal-development candidate. V9.1 is not the official final model.

On the same opened cohort of 1,000 records, V8 had 89.5% accuracy, 83.33% pathogenic-direction recall, 74 false positives, and 31 false negatives. V9.1's fully nested internal estimate had 87.5% accuracy, 89.78% pathogenic-direction recall, 106 false positives, and 19 false negatives.

V9.1 therefore raised more false alarms but missed fewer pathogenic-direction cases. The paired component-weighted balanced-accuracy interval for V9.1 minus V8 was [-0.0123, 0.0378]. Because it crosses zero, the comparison does not show a clear win.

V8 was sealed before evaluation on these labels, while V9.1 was developed using the opened labels. V9.1's result is useful internal evidence, not independent final validation. The model may partly reflect evidence-strength patterns already present in older VUS records, but that does not prove biological causation or reproduce expert review.

The January 2022, January 2024, and July 2026 snapshots and the 1,000-row cohort have all been opened. The earliest acceptable final test is a genuinely unopened official ClinVar snapshot from January 2027 or later.

Before opening those future labels, I must save, hash, commit, and externally timestamp the predictions. V9.1 may perform more weakly or fail to support the internal signal. Until that test, the limited conclusion is that V9.1 exchanged more false alarms for fewer missed pathogenic-direction movements in internal development. The project does not yet have an independently validated final model.
