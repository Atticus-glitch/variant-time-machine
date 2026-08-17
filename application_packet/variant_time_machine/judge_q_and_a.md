# Judge Questions and Answers

1. **What is ClinVar?**

   ClinVar is a public archive that collects reports about genetic variants and their relationships to health conditions. Different submitters can provide evidence and classifications, and ClinVar publishes an aggregate classification that can change over time.

2. **What is a VUS?**

   VUS means "variant of uncertain significance." It is a genetic variant for which the available evidence is not strong enough to call it benign or pathogenic. VUS is not one uniform bucket: some lean benign, some are more truly unclear, and some lean pathogenic.

3. **What exactly does the project predict?**

   It predicts the direction of historical ClinVar aggregate label movement: benign direction or pathogenic direction. It only studies variants already known, in hindsight, to later reach a clear classification in one of those directions.

4. **Can you explain the task with no genetics background?**

   Imagine an old record marked uncertain. Much later, that record gets a clear category. Using only information available in the older record, the model guesses which of two category directions the record later took.

5. **Are you predicting disease, disease risk, or patient outcomes?**

   No. The target is movement in a database's aggregate label. It is not whether someone has a disease, will develop one, or should receive a particular treatment.

6. **Does the project predict whether a VUS will resolve?**

   No. The dataset includes variants selected because they are already known to later reach a clear benign-direction or pathogenic-direction classification. It does not predict which unresolved variants will ever resolve.

7. **Why is this not medical advice?**

   The model was built for a narrow historical research question and has no independent final validation. Its outputs are not patient-specific and must not guide diagnosis, testing, treatment, counseling, or family decisions.

8. **What does a false negative mean here?**

   A false negative means predicted benign direction but later aggregate label moved pathogenic direction. This is a label-direction error, not a missed diagnosis or an incorrect patient decision.

9. **What does a false positive mean here?**

   A false positive means predicted pathogenic direction but later aggregate label moved benign direction. Again, this is a label-direction error, not proof that anyone received bad medical advice.

10. **Why can a model with lower accuracy still matter?**

   Overall accuracy can hide which class gets missed. V9.1 had lower accuracy than V8 on the opened 1,000 rows, but it caught more pathogenic-direction cases: 89.78% recall instead of 83.33%. That tradeoff may be worth studying even though it is not automatically better.

11. **What is balanced accuracy?**

   Balanced accuracy is the average of recall for the benign-direction and pathogenic-direction classes. It gives both classes equal weight, which helps when one class has many more examples.

12. **Why is pathogenic recall important?**

   It measures how often later pathogenic-direction movement was identified within this historical task. Missing fewer such movements is a meaningful research goal, but it must not be described as finding disease or protecting patients.

13. **Why did false positives increase in V9.1?**

   V9.1 was more willing to predict pathogenic direction. On the same opened rows, false positives rose from 74 to 106 while false negatives fell from 31 to 19. That is the cost of its higher pathogenic recall.

14. **Which performed better, V8 or V9.1?**

   There is no clean overall winner. V8 had 89.5% accuracy, 87.12% balanced accuracy, 83.33% pathogenic recall, 90.91% benign recall, and 84.04% macro F1, with 31 false negatives and 74 false positives. V9.1 had 87.5% accuracy, 88.38% balanced accuracy, 89.78% pathogenic recall, 86.98% benign recall, and 82.33% macro F1, with 19 false negatives and 106 false positives. Its component-weighted balanced accuracy was 89.39% when that weighting was used. The paired, component-weighted balanced-accuracy interval was [-0.0123, 0.0378] and crossed zero. The comparison is also asymmetric because V8 was evaluated while the rows were sealed, but V9.1 was developed after those labels had been opened. V9.1 is internal only, so there is no clear overall winner.

15. **What is the difference between development evidence and final evidence?**

   Development evidence helps choose and understand a model. Final evidence must come from data that stayed genuinely unopened through every choice. V9.1 is the frozen strongest internal-development candidate, not the official final model.

16. **Why are the 1,000 rows not a final test?**

   Their labels were opened and then used during V9.1 development. Once answers influence model choices or interpretation, those rows cannot provide an independent final result.

17. **What is leakage?**

   Leakage happens when a model gets information that would not truly have been available at prediction time, or when related examples cross evaluation boundaries in a way that makes performance look better than it should.

18. **What leakage controls did you use?**

   The project uses an older-only feature allowlist, forbids future and identity fields, groups by connected gene components, freezes manifests and hashes, commits predictions before labels are opened, and audits the process. These controls reduce known risks but cannot prove that no subtle leakage remains.

19. **What does the lock prove?**

   The lock identifies an exact artifact and procedure before future labels are acquired. Hashes can show whether locked files changed, and an external GitHub timestamp can show when the commitment existed. The lock does not prove that the model is correct, clinically useful, leak-free, or broadly generalizable.

20. **Why should anyone trust the result?**

   Trust should come from a checkable process, limited claims, and a genuinely future evaluation, not from a confident presentation. Right now the internal results are evidence worth testing, not final proof.

21. **Why must the next official snapshot be January 2027 or later?**

   January 2022, January 2024, July 2026, and the opened 1,000 rows are already ineligible. January 2027-or-later is the earliest official snapshot that can still provide genuinely unopened answers after the July 2026 prediction commitment.

22. **What would count as success?**

   Success first means following the locked process without opening labels early or tuning afterward. Scientifically, it would mean the future results still show useful separation between benign-direction and pathogenic-direction movement, with uncertainty reported clearly.

23. **What would count as failure?**

   Opening labels before predictions are committed, changing the model after seeing labels, or breaking the hash chain would invalidate the test. A future score near chance, unstable class performance, or a large drop would also weaken the model's scientific claim.

24. **What if the future score is lower?**

   Report it. A lower score could reveal time drift, hidden overfitting, dataset differences, or ordinary uncertainty. The result could still be useful by showing where internal development evidence did not transfer and by setting a more accurate baseline for later work. Future validation may be weaker or may fail to support the internal signal.

25. **Why not use a bigger neural network?**

   The dataset and features are structured, and the main problem is credible evaluation rather than model size. A larger model could add tuning choices and overfitting without fixing selection bias, leakage risk, or the lack of an unopened final test.

26. **What features seem useful?**

   V9.1 uses 64 older-only fields covering consequence and variant type, ClinVar review and submission metadata, record completeness and representation, and simple amino-acid chemistry indicators. Ablation suggests consequence information carried much of the signal, while the other allowed fields changed performance.

27. **Which individual feature matters most?**

   I do not have a formal, reliable individual-feature ranking. The evidence supports a statement about feature groups, especially consequence information, not a confident claim that one field drives the model.

28. **What is the consequence-only baseline?**

   It uses only 17 consequence and type features. On the same opened 1,000 rows, it reached 80.9% accuracy, 83.50% balanced accuracy, and 87.63% pathogenic recall. It shows how far broad mutation category alone can go; it is not a medical baseline.

29. **How do you know the model did not cheat?**

   I cannot prove that in an absolute sense. Future fields and gene identity are forbidden, related genes are grouped through connected components, allowed fields are audited, and frozen manifests and hashes make changes visible. Those steps address known routes, while the future test is needed to expose problems the audits may have missed.

30. **Could a geneticist use this model today?**

   Not for patient care. A researcher could inspect it as a reproducible historical experiment or use its questions to design a stronger study. A geneticist should not use its output to classify a patient's variant or make a clinical decision.

31. **What are the ethical risks?**

   The largest risk is overclaiming: turning a database-label experiment into a story about diagnosing people. Other risks include false reassurance, unnecessary alarm, hidden dataset bias, and treating aggregate classifications as if they were complete patient evidence.

32. **What did you personally do?**

   I remained responsible for the research question, the constraints on what information was allowed, the project decisions, the interpretation of results, and the claims made here. I am not claiming unsupported solo credit for every tool-assisted coding or editing step.

33. **What did OpenCode or other AI assistance help with?**

   I used OpenCode as coding, editing, and testing assistance. It helped carry out and check work, but it did not independently choose the scientific question or take responsibility for the constraints, decisions, interpretation, or claims; I did.

34. **What would you improve next?**

   I would complete the locked January 2027-or-later evaluation first. After that one evaluation is recorded, I would study calibration, subgroup stability, time drift, and simpler models on newly separated development data rather than tuning on the future answers.

35. **What did you learn?**

   I learned that evaluation design can matter more than squeezing out another point of accuracy. I also learned that a model can improve one kind of error while worsening another, so a single headline score is not enough.

36. **Why forbid gene identity?**

   Gene names can act like shortcuts when related variants appear across splits. Removing identity fields and grouping connected gene components pushes the model toward older record characteristics instead of memorizing which genes tended to receive particular later labels.

37. **Are ClinVar aggregate labels perfect ground truth?**

   No. They summarize submitted classifications and can reflect disagreement, evidence changes, review status, and submission patterns. They are the historical target in this project, not a complete or permanent statement about a patient.

38. **What happens in the official future test?**

   The unchanged artifact runs on July 2026 predictor-only candidates and features. Predictions are saved, hashed, committed, and bound to an unedited GitHub commit-comment server timestamp before any future archive labels are acquired or opened. Then the labels are evaluated once, with no post-label tuning.

39. **Don't scientists already know some VUS are more suspicious than others?**

   Yes. Scientists already know VUS is not one uniform category, and uncertain does not mean equally uncertain. Some VUS lean benign, some are more truly unclear, and some lean pathogenic. Some clinical labs use or have used submitter-specific labels such as VUS-low, VUS-mid, and VUS-high; these are not universal official guideline tiers. The project does not claim to invent that. Its value is testing older public ClinVar records against later reclassification direction while separating development from future validation.

40. **How is your project different from VUS subclassing?**

   VUS subclassing describes levels of suspicion within the uncertain category. Variant Time Machine is a historical validation project: it tests whether public historical ClinVar data contains signals that predict later VUS reclassification direction. The ideas may overlap, but the project does not create a clinical subclass system and does not replace expert variant interpretation.

41. **Does this mean your model is just learning existing expert evidence?**

   It may be learning patterns related to evidence strength that were already present in older ClinVar records. That is one possible explanation for the signal, not a proven account of what every feature means. The result does not prove biological causation, does not show that the model reproduces a full expert review, and does not establish that the signal will survive the unopened future test.

42. **Why does the project still matter if VUS-low, VUS-mid, and VUS-high already exist?**

   The contribution is not the idea that uncertainty has levels. The contribution is the time-based public ClinVar validation design: use older public records, predict later reclassification direction, keep development evidence separate, and freeze predictions before opening a January 2027-or-later snapshot. That creates a checkable test of whether the historical signal transfers forward. It may fail or be weaker, which is why the frozen future test matters.

43. **Would your model be useful if professional guidelines add official VUS subclasses?**

   It could still be useful as a research test of whether older public records predict later label direction, but official subclasses would not validate the model or turn it into a clinical tool. The study would need to state how its historical target relates to the new categories, and the unopened future evaluation would still be required. Expert interpretation and professional guidelines would remain the authority for variant classification.
