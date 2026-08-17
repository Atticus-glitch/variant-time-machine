# What I Need Feedback On

## 1. Is my validation design clear and fair?

Does my wording make it immediately clear that January 2022, January 2024, July 2026, and all 1,000 comparison labels have been opened? I want a reader to understand that V8 is retrospective, V9.1 is internal development, and neither is an independent final validation or sealed final test.

## 2. Are my claims too strong?

Which sentences in my abstract, feedback summary, or presentation sound stronger than the results support? In particular, is it clear that this work predicts neither resolution, disease, disease risk, nor patient outcomes, and that V9.1 did not establish superiority over V8?

## 3. Does my label construction make sense?

The task keeps variants that were uncertain in an older official ClinVar snapshot and are already known to have a safely matched, clear later benign-direction or pathogenic-direction aggregate label. Are the matching, normalization, and exclusion rules defensible? Does using aggregate rather than condition-specific labels create a problem I need to address more directly?

## 4. What would a science fair judge likely challenge?

Would a judge focus most on conditioning the cohort on clear later outcomes, dependence among rows, leakage, the opened labels, authorship, or the absence of final validation? What evidence should I keep ready instead of trying to answer every concern with another score?

## 5. What should I explain more clearly?

Which step is hardest to follow: how a VUS enters the cohort, what direction means, how the historical cutoff works, why opened labels cannot be final, or why V9.1 can have higher pathogenic recall but lower accuracy? Is it also clear that VUS is not one uniform bucket and that uncertain does not mean equally uncertain? I want the explanation to be understandable without removing the scientific boundary.

## 6. Is the no-medical-advice boundary strong enough?

Is it sufficiently clear that the target is historical ClinVar aggregate label movement, not diagnosis, disease risk, patient outcome, or clinical classification? Are there examples or phrases I should remove because a reader could still mistake this for a patient tool?

## 7. What should I do before January 2027?

What can I improve through documentation, code audit, external review, label-definition review, negative controls, or presentation without training another model or touching frozen artifacts? Which work would add credibility, and which work would only create the appearance of progress?

## 8. Would multi-interval training improve the project?

For a later project, would development across several historical intervals reduce dependence on one period and make time drift easier to study? How should those intervals be separated from a genuinely unopened final test? This is a future design question, not authorization to train now.

## 9. What should I avoid doing?

Besides the frozen prohibitions, what tempting analysis would weaken the project? I especially want to avoid selecting favorable subgroups, treating manual review as new final evidence, overstating the paired comparison, or changing language in a way that implies medical use.

## 10. What would make the project publishable or more rigorous?

What would an expert expect beyond the January 2027-or-later test: independent label review, condition-specific outcomes, external replication, a formal analysis plan, stronger dependence modeling, or different statistics? Which addition would address the largest weakness rather than just make the project longer? V8, original V9, V9.1, and the opened labels must remain unchanged.

## 11. Is the relationship to VUS subclassing accurate?

Some clinical labs use or have used submitter-specific ideas such as VUS-low, VUS-mid, and VUS-high; these are not universal official guideline tiers. Does the packet make it clear that Variant Time Machine did not invent VUS subclassing? Is the project framed accurately as a historical validation study of public ClinVar reclassification signals that may overlap with subclassing but does not replace expert variant interpretation?

## 12. Am I interpreting the signal too strongly?

One possible explanation is that older VUS records already contain evidence-strength patterns related to being closer to benign or pathogenic. Have I stated clearly enough that this is an interpretation, not proven biological causation? What analysis after the frozen future test could help distinguish existing evidence-strength patterns, submission artifacts, and other explanations without changing the current locked process?
