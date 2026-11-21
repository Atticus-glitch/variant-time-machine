# V10 Leakage Audit (2026-11-21)

An independent reviewer read the V10 code before the freeze, re-ran parts of it and wrote its own ablations. The question was whether V10's development gain could come from data leakage.

**Verdict: no leak was found that inflates the result.** The gain comes mainly from residue evidence: earlier pathogenic calls at the same amino acid or nearby, as they stood in the January 2024 snapshot. That is properly dated clinical evidence, the same kind experts use (ACMG PM5 and PM1).

## Checked and fine

- **Right snapshot.** Older-era rows use January 2022 evidence. Newer-era and opened rows use January 2024. Every target is a VUS in its own snapshot. Nothing from July 2026 enters development.
- **Self-exclusion.** There is one row per variant per snapshot, so nothing is counted twice across genome assemblies. Targets are VUS, so they never enter their own residue lists.
- **Duplicate records.** No opened target's coding change appears under a different Variation ID in January 2024.
- **`same_aa_change_plp`.** It fires on 1 of the 1,000 opened rows. Dropping it changes balanced accuracy by less than 0.1 points.
- **Folds.** 0 of 559 opened gene components are split across outer folds. Inner folds group by component as well. Test genes never appear in training, so the gene features can't memorize genes.
- **Labels.** Every opened label is the automatic ClinVar outcome; none were relabeled by hand.

## Problems found and what was done

| # | Finding | Action |
|---|---|---|
| 1 | **Adaptive design.** V10's features were chosen after studying V8's errors on these same 1,000 rows, so the development estimate is optimistic. Leaving out the 6 named splice/UTR rows shrinks the consequence-detail gain from +1.4 to +0.9 balanced accuracy points. | Stated as a caveat. Only the sealed January 2027 test can settle it. |
| 2 | **Unfair headline comparison.** V8 was sealed and trained on 9,818 rows. V10's nested estimate also trains on about 800 opened rows from the same cohort. The fair baseline is V8's 64 features run through V10's exact design (about 86.7% with logistic regression, 87.7% with ExtraTrees). | Added to `scripts/run_v10_development.py` as "V8_features_same_design" with paired intervals. |
| 3 | The first report was the quick run. | The full run was repeated with the fixes below. |
| 4 | **Gene name mismatch.** For one opened row, the name says KCNQ1 but the gene tokens say KCNQ1OT1, so it pulled KCNQ1 evidence. | Fixed before the freeze: `assign_gene` now uses the name's gene only if the record's own gene tokens agree. |
| 5 | **Parser.** Frameshifts such as `p.Arg12Glyfs*5` were parsed as missense. This affected 198 of 1.19 million records and no opened targets. | Fixed before the freeze, with tests. |

## Reviewer's ablation

Logistic regression, nested design. Balanced accuracy on all rows / missense rows.

| Clues | All | Missense |
|---|---:|---:|
| V8 only | 86.7% | 59.3% |
| All V10 | 91.8% | 77.1% |
| V10 without residue | 91.1% | 72.8% |
| V10 without consequence detail | 90.4% | 75.8% |
| V10 without gene | 92.2% | 77.6% |
| V10 without constraint | 92.8% | 79.6% |
| V8 + residue only | 90.9% | 75.2% |

The gene and gnomAD constraint groups add nothing in this development data and may slightly hurt. They stay in V10 anyway, because they were pre-registered. Removing them now would mean tuning on labels that have already been opened.
