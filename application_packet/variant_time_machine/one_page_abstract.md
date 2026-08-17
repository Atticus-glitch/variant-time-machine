# Variant Time Machine: One-Page Abstract

A genetic variant can sit in ClinVar with an uncertain classification, then receive a clearer classification years later as evidence changes. This project asks a narrow historical question: among variants already known to eventually reach a clear benign-direction or pathogenic-direction aggregate classification, could information available in an earlier ClinVar snapshot predict which direction the aggregate label would move?

ClinVar is a public archive of submitted variant interpretations. By comparing dated snapshots, the project turns changes in its aggregate classifications into a historical prediction task. A model sees only information available at an earlier cutoff and predicts the direction of a later clear classification. The study evaluates ClinVar label movement, not whether a variant of uncertain significance, or VUS, will resolve. It also does not predict disease risk, clinical outcome, or treatment response.

VUS is not one uniform bucket. Some VUS lean benign, some remain more truly unclear, and some lean pathogenic. Some laboratories use or have used submitter-specific labels such as VUS-low, VUS-mid, and VUS-high; these are not universal official guideline tiers. Variant Time Machine did not invent VUS subclassing and does not replace expert interpretation. It tests whether older public ClinVar records contain signals that predict later VUS reclassification direction.

The project produced frozen V8 and original V9 models, plus V9.1, the frozen strongest internal-development candidate. V9.1 is not the official final model. On the same opened cohort of 1,000 records, V8 reached 89.5% accuracy, 87.12% balanced accuracy, and 83.33% pathogenic-direction recall, with 74 false positives and 31 false negatives.

V9.1's fully nested internal estimate reached 87.5% accuracy, 88.38% balanced accuracy, and 89.78% pathogenic-direction recall, with 106 false positives and 19 false negatives. It raised more false alarms than V8 but missed fewer pathogenic-direction cases. Its component-weighted balanced accuracy was 89.39%. The paired component-weighted balanced-accuracy interval for V9.1 minus V8 was [-0.0123, 0.0378]. Because it crosses zero, the result does not establish that V9.1 is better.

The comparison is also asymmetric: V8 was sealed before evaluation on these labels, while V9.1 was developed using opened labels. One possible explanation for the signal is that older VUS records already contain evidence-strength patterns related to being closer to benign or pathogenic. That is an interpretation of model behavior, not proof of biological causation or expert reasoning.

The January 2022, January 2024, and July 2026 snapshots and the 1,000-row cohort have all been opened. None is eligible for final validation. The earliest acceptable final test is a genuinely unopened official ClinVar snapshot from January 2027 or later.

Before those future labels are opened, the complete prediction file must be saved, hashed, committed, and externally timestamped on GitHub. Only then can the labels be compared with the locked predictions. This provides evidence that the predictions existed before the answers were visible.

The future result may be weaker or may fail to support the internal signal. Until that test happens, V9.1 remains an internal candidate with a visible error tradeoff, not a validated clinical tool. Predicting ClinVar aggregate label direction is not the same as predicting disease or deciding patient care.

**Source note:** After outside expert feedback, I clarified that VUS is not one uniform category and that some labs use submitter-specific suspicion levels. Variant Time Machine is a historical validation study of public ClinVar reclassification signals, not a replacement for expert interpretation. This note reports feedback on the framing, not a review or endorsement of the full project.
