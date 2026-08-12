# Three-Minute Explanation

Imagine that a genetic variant is listed in ClinVar as uncertain in one year, then moves toward a clear pathogenic classification several years later. Could the older record have given an early signal about the direction of that change?

That is the question behind Variant Time Machine. ClinVar is a public archive of variant interpretations submitted by laboratories and other groups. Its aggregate classification is not fixed forever. It can change as evidence and submissions change. A variant of uncertain significance, usually called a VUS, is one whose clinical meaning is not clear enough to classify as benign or pathogenic.

My task is narrower than predicting the future of every VUS. I study variants already known to later reach a clear benign-direction or pathogenic-direction aggregate classification. Using information available in an older ClinVar snapshot, the model predicts which direction the later label moved. It does not predict whether a VUS will ever resolve. It also does not predict a person's actual disease risk, health outcome, or treatment.

Historical snapshots make this possible. They let me reconstruct what was visible at an earlier date, then compare it with a later classification. However, that setup only works as a fair test if the later labels were still hidden when the predictions were fixed. Once I have opened a snapshot, I cannot honestly turn it back into unseen data.

The project has a frozen V8 model, a frozen original V9 model, and a frozen V9.1 candidate. V9.1 is currently the strongest internal-development candidate, not the official final model.

On the same opened cohort of 1,000 records, V8 had 89.5% accuracy, 87.12% balanced accuracy, 83.33% pathogenic-direction recall, and 84.04% macro F1. It produced 740 true negatives, 74 false positives, 31 false negatives, and 155 true positives.

V9.1's fully nested internal estimate had 87.5% accuracy, 88.38% balanced accuracy, 89.78% pathogenic-direction recall, and 82.33% macro F1. It produced 708 true negatives, 106 false positives, 19 false negatives, and 167 true positives.

Those numbers show a tradeoff. V9.1 reduced missed pathogenic-direction cases from 31 to 19, but increased false alarms from 74 to 106. Its balanced accuracy was a little higher, while its overall accuracy and macro F1 were lower. The paired, component-weighted balanced-accuracy interval for V9.1 minus V8 was [-0.0123, 0.0378]. Because that interval crosses zero, it does not show a clear win.

There is another reason to be careful. V8 was sealed before it was tested on these labels, but V9.1 was developed using the opened labels. That makes the comparison asymmetric. V9.1's result is useful internal evidence, but it is not independent final validation.

The January 2022, January 2024, and July 2026 snapshots have been opened, along with the 1,000-row same-record cohort. None can serve as the final test. The earliest acceptable test is a genuinely unopened official ClinVar snapshot from January 2027 or later.

Before opening those future labels, I need to save the predictions, hash the file, commit it, and create an external GitHub timestamp. Then the timestamp can show that the answers were fixed before the future labels were known. If V9.1 performs well there, that would be much stronger evidence. Until then, the honest conclusion is limited: V9.1 may exchange more false alarms for fewer missed pathogenic-direction movements, but the project does not yet have an independently validated final model.
