# V10 Development Results

**Status: development estimate.** These numbers come from the same 1,000 test variants that were already opened for V8, and those rows also guided V10's design. This is not a final or independent result. The real test is the sealed January 2027 evaluation, described in `ai-temporal-v10-preregistration.md`.

Source: `outputs/v10/development/v10_development_report.json` (full run, 2026-11-21, after the audit fixes in `ai-temporal-v10-leakage-audit.md`).

## What V10 is

V10 is V8's 64 clues plus 30 new ones, all taken from the snapshot that was public on the prediction date:

| Group | Clues | What it adds |
|---|---:|---|
| Consequence detail | 8 | Splits V8's single "noncoding" group into splice-region, deep intronic and UTR variants; flags start loss and stop loss |
| Residue evidence | 8 | Earlier pathogenic or benign calls at the same amino acid and within 5 or 25 amino acids |
| Gene evidence | 9 | How the gene's other variants were classified, with the target itself left out |
| Gene constraint | 5 | gnomAD v2.1.1 (2019): how much the gene tolerates changes in healthy people |

Model selection was nested and grouped by gene component. In every outer fold it picked a **logistic regression**. Other models scored within 0.005, and the pre-registered rule then prefers the simpler one.

## Same 1,000 opened variants

| Model | Balanced accuracy | Accuracy | Pathogenic caught | Benign caught | ROC AUC | Missed | False alarms |
|---|---:|---:|---:|---:|---:|---:|---:|
| V8 (sealed) | 87.1% | 89.5% | 83.3% | 90.9% | 0.946 | 31 | 74 |
| V8's 64 clues, V10's design (fair baseline) | 86.4% | 88.3% | 83.3% | 89.4% | 0.949 | 31 | 86 |
| V9.1 (nested) | 88.4% | 87.5% | 89.8% | 87.0% | 0.957 | 19 | 106 |
| **V10 (nested)** | **91.6%** | **93.1%** | 89.2% | 94.0% | 0.966 | 20 | 49 |

## Missense only (230 variants)

| Model | Balanced accuracy | ROC AUC | Missed | False alarms |
|---|---:|---:|---:|---:|
| V8 (sealed) | 63.8% | 0.644 | 22 | 64 |
| V8's 64 clues, V10's design | 59.0% | 0.642 | 24 | 75 |
| V9.1 | 61.2% | 0.685 | 13 | 95 |
| **V10** | **76.6%** | 0.844 | 16 | 37 |

## Paired component-bootstrap 95% intervals (balanced accuracy, 10,000 replicates)

| Comparison | Interval |
|---|---|
| V10 minus V8's clues in the same design, all (**the fair comparison**) | +2.1 to +8.5 points |
| V10 minus V8's clues in the same design, missense | +8.5 to +26.6 points |
| V10 minus V8 sealed, all | +1.6 to +7.6 points |
| V10 minus V9.1, all | +0.5 to +6.0 points |
| V10 minus V8 sealed, missense | +4.6 to +20.8 points |

All intervals are above zero. On development data that is encouraging, but it is not proof.

## Where the gain comes from (ExtraTrees ablation, nested)

| Clues | Balanced accuracy, all | Balanced accuracy, missense |
|---|---:|---:|
| V8 only | 87.7% | 58.3% |
| + consequence detail | 88.7% | 61.0% |
| + residue evidence | 91.0% | 73.6% |
| + gene evidence | 91.9% | 77.4% |
| + gnomAD constraint (all V10) | 91.7% | 77.2% |

Residue evidence matters most. For a missense variant, knowing whether nearby amino acids already had pathogenic or benign calls is the biggest single improvement. Among opened missense rows, a pathogenic call at the same residue existed for 23% of variants that later went pathogenic, compared with 1% of those that went benign (leakage audit). The audit's logistic ablation found the gene and gnomAD groups add little. They stay because they were pre-registered.

## Freeze (2026-11-21)

- **Final model:** logistic regression, C = 1.0, threshold 0.54. It was selected on all 10,818 development rows (`outputs/v10/v10_freeze_manifest.json`).
- **Predictions:** made for all 296,627 Future Validation Lock cohort variants from the July 2026 release only. 69,691 are predicted pathogenic.
- **Fingerprints:**
  - `final_test_predictions.csv`: SHA-256 `536e2333…8a6f`, committed in e3b2196.
  - The model file is git-ignored, like V9.1's. Its SHA-256 is in the manifest.
- **Earlier run:** a freeze run made before the audit fixes was overwritten. No ClinVar release after July 2, 2026 was touched by either run.
- **Hashes are of the files as written.** Git on Windows may convert line endings when it checks files out, which changes a file's SHA-256. Verify against the committed blobs.

## Caveats

- **Adaptive design.** The labels on these 1,000 rows were opened before V10 was designed, and V8's errors on them motivated V10. The estimate is therefore optimistic.
- **Asymmetric comparison.** V8's predictions were sealed before these labels were opened. V10's nested estimate also trains on about 800 opened rows from the same cohort. That's why the fair baseline row exists.
- **Correlated rows.** The 1,000 rows come from 559 gene components, so they are not 1,000 independent samples. The intervals resample whole components and are wide.
