# Limitations and No Medical Advice

## What this project does

This project asks a narrow historical question. Among variants already known to later reach a clear ClinVar aggregate classification, can older information predict whether the aggregate label moved in a benign direction or a pathogenic direction?

It does not predict whether a VUS will resolve. It does not predict disease, disease risk, diagnosis, treatment response, or patient outcome.

## VUS is not one uniform category

Uncertain does not mean equally uncertain. Some VUS lean benign, some are more truly unclear, and some lean pathogenic. Some clinical labs use or have used submitter-specific subclass ideas such as VUS-low, VUS-mid, and VUS-high; these are not universal official guideline tiers. Variant Time Machine did not invent VUS subclassing and does not replace expert variant interpretation.

Variant Time Machine is a historical validation project. It tests whether public historical ClinVar data contains signals that predict later VUS reclassification direction. This may overlap with VUS subclassing, but it does not replace expert variant interpretation.

**Source note:** After outside expert feedback, I added a clearer limitation: VUS is not one uniform category. Some labs use submitter-specific lower, middle, and higher-suspicion subclasses, not universal official guideline tiers. Variant Time Machine should be understood as a historical validation study of public ClinVar reclassification signals, not as a replacement for expert variant interpretation. The feedback was about this limitation and does not imply review or endorsement of the full project.

## Not medical advice

This work must not be used to classify a patient's variant or to make decisions about testing, diagnosis, treatment, screening, pregnancy, or family members. A prediction of pathogenic direction is not a diagnosis. A prediction of benign direction is not reassurance about a person's health.

The target is a change in a database's aggregate label, not a clinical event. A false negative means the model predicted benign direction but the later aggregate label moved pathogenic direction. A false positive means the model predicted pathogenic direction but the later aggregate label moved benign direction. These are label-direction errors, not missed diagnoses or incorrect patient decisions.

## Evidence limits

V8 and the original V9 are frozen. V9.1 is also frozen and is the strongest internal-development candidate, but it is not the official final model. There has been no independent final validation and no sealed final test of V9.1.

The January 2022, January 2024, and July 2026 snapshots are ineligible for final evaluation. The 1,000-row label set was also opened, so it is ineligible. January 2027-or-later is the earliest official snapshot that can provide genuinely unopened answers.

The V8 and V9.1 comparison is not symmetric. V8 was evaluated while the 1,000 rows were sealed. V9.1 was developed after those labels were available. Its nested internal estimate is useful development evidence, but it cannot recreate a sealed test.

The paired interval for V9.1 minus V8 on the primary metric is [-0.0123, 0.0378]. Because it crosses zero, these data do not show a clear primary-metric advantage for V9.1.

## Dataset limits

The study population is selected using future knowledge: every included variant is known to later reach a clear benign-direction or pathogenic-direction classification. Results therefore do not tell us how the model would behave across all VUS records or which records will resolve.

The opened evaluation has 1,000 rows. That is enough to expose tradeoffs, but it is not enough to settle performance across all genes, variant types, conditions, review levels, submitters, or time periods. The class counts are also uneven, so accuracy alone can hide weaker performance on one direction.

ClinVar aggregate labels are useful historical records, not perfect ground truth. They can change as evidence and submissions change, and they do not contain all patient-level context. Patterns learned from past ClinVar records may weaken as submission practices, review standards, and the mix of variants change.

## Feature and interpretation limits

V9.1 uses 64 older-only fields about consequence and type, ClinVar review and submission metadata, record completeness and representation, and simple amino-acid chemistry indicators. Gene identity and future fields are forbidden.

There is no formal, reliable ranking of individual features. Ablation suggests consequence information carried much of the signal, while allowed metadata and other fields changed performance. That supports cautious statements about groups of features, not claims that one field explains a prediction.

One possible explanation for the signal is that older VUS records already contain evidence-strength patterns related to being closer to benign or pathogenic. This is an interpretation, not proven biological causation. The model may partly reflect existing expert evidence or submission patterns, but this study does not establish exactly why the signal appears and does not show that a model can replace expert interpretation.

The consequence-only baseline uses 17 consequence and type features. On the opened 1,000 rows it reached 80.9% accuracy, 83.50% balanced accuracy, and 87.63% pathogenic recall. This comparison shows how far broad mutation category alone can go. It is not a medical baseline and does not establish clinical usefulness.

## Leakage and generalization limits

The project limits leakage with an older-only feature allowlist, forbidden future and identity fields, grouping by connected gene components, frozen manifests and hashes, pre-label prediction commitments, and audits. These controls reduce known risks. They cannot prove that no subtle time signal, record artifact, dependency, or other shortcut remains.

The lock proves which artifact and procedure were committed at a particular externally recorded time. It does not prove scientific correctness, absence of leakage, or broad generalization. Only a genuinely unopened future evaluation can test transfer to the next time period, and even one successful future evaluation would not establish clinical validity.

## A future score may fall

The January 2027-or-later score may be lower than the internal estimate or may fail to support the internal signal. That could happen because of ordinary sampling uncertainty, overfitting during development, changes in ClinVar, or a hidden shortcut that no longer works. A lower score must be reported without tuning the model on those answers.

A lower result could still be useful. It could show which internal conclusions did not transfer, measure time drift, reveal an error tradeoff, and give later studies a more honest starting point. Scientific value can come from finding a limit, not only from confirming a high score.
