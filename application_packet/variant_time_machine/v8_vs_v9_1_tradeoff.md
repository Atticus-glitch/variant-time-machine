# V8 vs. V9.1: The Tradeoff

## Simple version

V8 got more rows right overall. V9.1 missed fewer cases whose later aggregate label moved in the pathogenic direction, but it also raised more false alarms.

"V9.1 traded more false alarms for fewer missed pathogenic-direction cases."

Neither result shows that a patient did or did not have a disease. The model predicts historical direction of ClinVar aggregate label movement among variants already known to later reach a clear classification.

## Same opened 1,000 rows

| Measure | V8 | V9.1 internal nested estimate | Difference to notice |
|---|---:|---:|---|
| Accuracy | 89.5% | 87.5% | V8 higher by 2.0 percentage points |
| Balanced accuracy | 87.12% | 88.38% | V9.1 higher by 1.26 points |
| Pathogenic recall | 83.33% | 89.78% | V9.1 higher by 6.45 points |
| Benign recall | 90.91% | 86.98% | V8 higher by 3.93 points |
| Macro F1 | 84.04% | 82.33% | V8 higher by 1.71 points |
| True negatives | 740 | 708 | V8 correctly identified 32 more benign-direction rows |
| False positives | 74 | 106 | V9.1 produced 32 more false alarms |
| False negatives | 31 | 19 | V9.1 missed 12 fewer pathogenic-direction rows |
| True positives | 155 | 167 | V9.1 correctly identified 12 more pathogenic-direction rows |

A false negative means predicted benign direction but later aggregate label moved pathogenic direction. A false positive means predicted pathogenic direction but later aggregate label moved benign direction. These are label-direction errors, not missed diagnoses or incorrect patient decisions.

## Why lower accuracy can still be worth examining

The rows are unevenly split between the two directions. Accuracy is strongly influenced by the larger benign-direction group. Balanced accuracy gives equal weight to recall in both directions, while pathogenic recall focuses on how often pathogenic-direction movement was caught.

V9.1 lowered accuracy because its extra pathogenic-direction predictions included both useful catches and extra false alarms. Whether that error tradeoff is preferable depends on the research goal. It is not enough to call V9.1 better based only on one metric.

The consequence-only baseline gives more context. It uses 17 consequence and type features and reached 80.9% accuracy, 83.50% balanced accuracy, and 87.63% pathogenic recall on the same rows. It shows that broad mutation category carries substantial signal, but it is a comparison model, not a medical standard.

## Why the interval matters

For the primary paired comparison, V9.1 minus V8 has interval [-0.0123, 0.0378]. It includes negative values, zero, and positive values. In plain language, the observed data are compatible with V9.1 being a little worse, effectively tied, or a little better on that primary measure. Because the interval crosses zero, it does not establish a clear primary-metric improvement.

"V9.1 did not clearly beat V8 because the paired interval crossed zero."

## Why this is internal evidence only

V8 was evaluated while the labels were sealed, while V9.1 used opened labels during development. That makes the comparison asymmetric.

That difference matters. V8's result was produced without access to the 1,000 answers. V9.1 was selected and studied after those labels had been opened, even though its reported number uses a nested internal estimate. Careful internal estimation can reduce optimism, but it cannot turn opened labels back into an independent test.

V8, the original V9, and V9.1 are frozen. V9.1 is the strongest internal-development candidate, not the official final model. The earliest official genuinely unopened answer snapshot is January 2027-or-later. Until that future evaluation is completed without post-label tuning, this table describes an internal tradeoff rather than a final result.
