# V10 Pre-registration

Written 2026-11-21, before any V10 feature was computed or any V10 model was trained.

## Why V10

V8 got 105 of its 1,000 sealed test variants wrong. 86 of those 105 were missense, even though only 230 of the 1,000 were missense. On missense alone, V8's balanced accuracy was 63.8%. When geneticists judge a missense variant, they lean on evidence V8 never had: earlier calls at the same amino acid, hot spots in the protein, how a gene's other variants turned out, and how much the gene tolerates change. V10 adds that evidence. Every new clue comes only from data that was public on the prediction date.

## Hypotheses

1. **Primary.** On the final sealed test (Future Validation Lock cohort, answers from the first unopened ClinVar release dated January 2027 or later), V10's balanced accuracy is higher than V8's.
2. **Secondary.** On the missense variants in that test, V10's balanced accuracy is higher than V8's.

## What does not change

- The Future Validation Lock (`research/future-validation-lock.md`) and its frozen July 2026 candidate cohort. V8, original V9 and V9.1 stay frozen exactly as they are.
- The rule that no ClinVar release dated after July 2, 2026 may be downloaded, opened or queried until V10 is frozen and its predictions are hashed.
- V8's 64 features and their code (`v8_features` in `src/variant_time_machine/ai_temporal_v8.py`).

## Fixing what earlier versions did poorly

Atticus asked for V10 to fix anything the earlier versions did that could be done better. Before any V10 computation, I checked V8's errors by consequence. Two weak spots showed up:

1. **Missense:** 86 of 105 errors. The residue, gene and constraint features below address this.
2. **"Noncoding" lumps very different variants together.** All 6 noncoding false negatives are near a splice site or in a UTR: c.67+5, c.86+4, c.970-3, c.1097-11, c.2309+1169, c.\*7920. V8's text parser gives a splice-region change such as c.67+5 the same "noncoding" flag as a deep intronic one. It also only checks for stop-loss and start-loss variants in a crude way. V10 adds 8 consequence-detail features.

## New features (30)

### Consequence detail (8): all targets, parsed from the coding HGVS in the record name

| Feature | Definition |
|---|---|
| `splice_region_donor` | intronic offset +3 to +6 (e.g. c.67+5G>A) |
| `splice_region_acceptor` | intronic offset -3 to -12 (e.g. c.970-3C>G) |
| `deep_intronic` | intronic offset beyond +6 or -12 (e.g. c.2309+1169G>T) |
| `log1p_intronic_offset` | log(1 + smallest absolute intronic offset); 0 if not intronic |
| `utr5` | 5' UTR position (c.-N with no intronic offset) |
| `utr3` | 3' UTR position (c.\*N) |
| `start_loss` | protein change at Met1 (p.Met1?, p.Met1Xxx, p.0) |
| `stop_loss` | protein change starting at Ter with an extension (p.Ter...ext or p.\*...ext) |

Offsets +1/+2 and -1/-2 stay in V8's existing canonical splice feature. These do not replace any V8 feature; they add detail.

The **predictor snapshot** is the ClinVar release a row is predicted from: 2022-01-06 for older-era development rows, 2024-01-04 for newer-era rows, 2026-07-02 for the final test. Every count below uses only that snapshot. The target variant itself is always left out of its own counts.

**Classified neighbors.** Counts include only records with germline origin.
- **Pathogenic-direction (P/LP):** the aggregate classification is Pathogenic, Likely pathogenic, or Pathogenic/Likely pathogenic.
- **Benign-direction (B/LB):** the aggregate classification is Benign, Likely benign, or Benign/Likely benign.
- Every other classification counts in neither group.

**Protein position.** This comes from the `(p.XxxNNNYyy)` part of the record name, using three-letter amino acid codes. A target is "missense" when that part shows one amino acid replaced by a different one. Gene and position are matched together.

**Gene.** This is the symbol in the `NM_...(GENE):` part of the name. If the name has none, it's the record's single normalized gene token. If neither exists, the gene is missing.

### Residue features (8): missense targets only, 0 otherwise

| Feature | Definition |
|---|---|
| `residue_parsed` | 1 if the target is missense with a parsed gene and position |
| `log1p_same_residue_plp` | P/LP missense at the same gene and position (other amino acid) |
| `log1p_same_residue_blb` | B/LB missense at the same gene and position |
| `same_aa_change_plp` | 1 if a different record with the identical amino acid change is P/LP |
| `log1p_window5_plp` | P/LP missense within 5 residues, not the same residue |
| `log1p_window5_blb` | B/LB missense within 5 residues, not the same residue |
| `log1p_window25_plp` | P/LP missense within 25 residues, not the same residue |
| `log1p_window25_blb` | B/LB missense within 25 residues, not the same residue |

### Gene features (9): all targets

| Feature | Definition |
|---|---|
| `gene_context_missing` | 1 if no gene could be assigned |
| `log1p_gene_missense_plp` | P/LP missense records in the gene |
| `log1p_gene_missense_blb` | B/LB missense records in the gene |
| `gene_missense_path_fraction` | (P/LP missense + 1) / (P/LP missense + B/LB missense + 2) |
| `log1p_gene_lof_plp` | P/LP stop-gain or frameshift records in the gene |
| `log1p_gene_all_plp` | all P/LP records in the gene |
| `log1p_gene_all_blb` | all B/LB records in the gene |
| `gene_all_path_fraction` | (all P/LP + 1) / (all P/LP + all B/LB + 2) |
| `log1p_gene_vus` | records in the gene whose aggregate is exactly Uncertain significance |

### Gene constraint features (5): gnomAD v2.1.1 (published 2019)

The source is `gnomad.v2.1.1.lof_metrics.by_gene.txt.bgz`, joined on gene symbol. When a gene has several transcripts, the canonical one is used.

| Feature | Definition |
|---|---|
| `constraint_missing` | 1 if the gene isn't in the table |
| `mis_z` | missense Z score (0 if missing) |
| `oe_mis` | observed/expected missense (1 if missing) |
| `oe_lof_upper` | LOEUF (1 if missing) |
| `pli` | pLI (0 if missing) |

**Still forbidden:** gene identity as a model input, Variation ID, exact position as a number, condition identity, any field from a later release, and any earlier model's predictions or correctness.

## Data

- **Development:** the 9,818-row V8 development set plus the 1,000 opened V8 test rows (10,818 rows). All of these labels are already opened.
- **Final test:** the frozen Future Validation Lock cohort, scored once.

## Model selection

- **Candidates:**
  - ExtraTrees with V9.1's frozen configuration: no depth limit, `min_samples_leaf=5`, `class_weight="balanced"`, 500 trees, seed 20260810.
  - HistGradientBoosting: learning rate 0.05 or 0.1, max depth 3 or 6, 300 iterations, balanced class weights.
  - Logistic regression on standardized features: L2 penalty, C of 0.1 or 1, balanced class weights.
- **Selection:** 5-fold cross-validation, grouped by connected gene component. Each row is weighted 1 / (size of its component). The metric is weighted balanced accuracy. If two candidates are within 0.005, the simpler one wins (logistic, then HistGradientBoosting, then ExtraTrees).
- **Threshold:** the one that maximizes weighted balanced accuracy on the selected candidate's out-of-fold probabilities.

## Development estimate (reported as development only)

This repeats V9.1's design so the three models can be compared on the same rows:
- The 1,000 opened rows keep their frozen outer folds (`outputs/v9_exploratory/fold_assignments.csv`).
- In each outer fold, V10 trains on the 9,818 development rows plus the opened rows from the other folds. It picks its model and threshold inside that training data only, then predicts the held-out fold.
- V10's out-of-fold predictions are compared with V8's sealed predictions and V9.1's nested out-of-fold predictions on the same 1,000 rows. The comparison includes 10,000-replicate component-bootstrap intervals, with the missense subset reported separately.
- An ablation uses the fixed ExtraTrees configuration on four feature sets: V8 features; plus residue; plus residue and gene; plus residue, gene and constraint.

These numbers use labels that were already opened. They can never be reported as a final or independent result.

## Freeze and final test

1. Fit the selected candidate on all 10,818 rows. Save the model, feature list, configuration, threshold and code commit, with SHA-256 hashes, in `outputs/v10/`.
2. Compute V10 features for the frozen July 2026 candidate cohort from the July 2026 release only. Save every prediction and its SHA-256 hash before any later ClinVar release is downloaded. With Atticus's approval, push the hash to GitHub so it carries a public timestamp.
3. When the January 2027 (or later) release is evaluated, score V8, V9.1 and V10 once each, using the lock's answer rules.

## Decision rule

The primary comparison is the paired component-bootstrap 95% interval for balanced accuracy, V10 minus V8, on the final test:
- Entirely above zero: V10 is better.
- Containing zero: no clear difference.
- Entirely below zero: V10 is worse.

The same rule is applied to the missense subset as a secondary result. Every result is reported, whichever way it goes.
