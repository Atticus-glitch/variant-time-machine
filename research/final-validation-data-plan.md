# Final Validation Data Plan

## Decision

No truly unopened final test set exists in the current repository. V9.1 must remain an internal-development candidate, and final validation must not be run on any local cohort. The next defensible opportunity is a future official ClinVar snapshot whose later labels have not been accessed before V9.1 predictions are frozen.

## Current Evidence Inventory

| Snapshot | Official source | Retrieved before | Compressed size | Opened status |
|---|---|---:|---:|---|
| 2022-01-06 | NCBI ClinVar archive, `variant_summary_2022-01.txt.gz` | 2026-07-28 | 95,791,203 bytes | Opened; used for 2022-to-2024 development |
| 2024-01-04 | NCBI ClinVar archive, `variant_summary_2024-01.txt.gz` | 2026-07-28 | 223,649,945 bytes | Opened; used as labels and later as V7/V8 predictors |
| 2026-07-02 | NCBI ClinVar archive, `variant_summary_2026-07.txt.gz` | 2026-08-02 | 439,937,684 bytes | Opened; used for V7/V8 answers and V9/V9.1 analysis |

The current raw ClinVar directory is about 725 MB. Existing processed data are about 5.2 GB, including a 3.4 GB historical index. The machine currently has about 42 GB free. A future snapshot near the July 2026 scale is estimated at roughly 450-550 MB compressed, with approximately 4-8 GB of temporary and processed storage depending on whether a full index or a streaming cohort builder is used. These are planning estimates, not an authorization to download.

The dashboard's automatic safeguards currently require explicit confirmation for large transfers, cap ordinary large downloads at 500,000,000 bytes, reserve 20 GB free, and cap historical transfers at the smallest of 5 GB, 10% of free space, and free space above the reserve. A future snapshot may exceed the ordinary 500 MB threshold and therefore requires a reviewed size/checksum configuration and dashboard confirmation.

## Option A: Later Official ClinVar Snapshot

| Item | Assessment |
|---|---|
| Candidate date | January 2027 or later, after enough time for July 2026 VUS records to resolve |
| Candidate source | NCBI ClinVar official archived `variant_summary` release; exact URL, byte size, and checksum must be verified before configuration |
| Accessed before | No such snapshot is present or recorded in this repository as of 2026-08-10 |
| Estimated compressed size | 450-550 MB based on the 439,937,684-byte July 2026 archive |
| Estimated processed size | 4-8 GB with a full index; less with a streaming, candidate-only evaluator |
| Safety fit | Likely fits 42 GB free space, but may exceed the 500 MB confirmation threshold; no download without dashboard approval |
| Can form old-VUS to later-resolved examples | Yes: use July 2026 as the predictor snapshot, select July VUS candidates before later labels are loaded, then evaluate only safely matched clear later directions |
| Leakage risk | Later labels, candidate eligibility, and outcome balance must remain unseen until predictions and their hash are frozen |
| Recommendation | Preferred future route; freeze candidate membership, prior-component exclusions, features, and predictions before obtaining or reading the later answer snapshot |

January 2027 is a planning target, not a guaranteed release filename or a promise of enough eligible outcomes. If too few records have resolved, preserve the seal and wait for a later snapshot rather than changing membership after seeing labels.

## Option B: Different Existing Date Interval

| Older snapshot | Newer snapshot | Used before | Likely eligible records | Estimated transfer | Scientific value | Risk and recommendation |
|---|---|---|---|---:|---|---|
| 2022-01-06 | 2024-01-04 | Both opened; 8,818 clear outcomes used in development | Known and already analyzed | 0 local transfer | Retrospective development only | Not a final test |
| 2024-01-04 | 2026-07-02 | Both opened; July labels used in V7-V9.1 | At least 10,876 safe clear V7 outcomes and 1,491 V8-safe rows were processed | 0 local transfer | Retrospective robustness only | Not a final test |
| 2022-01-06 | 2026-07-02 | Both source snapshots opened and model decisions postdate inspection | Not precommitted | 0 local transfer | Post hoc long-interval analysis | High selection/leakage risk; not a final test |

Recommendation: do not relabel any of these intervals as independent validation.

## Option C: Existing Unopened Component/Gene-Disjoint Subset

The V8 vault process identified 1,491 safe gene-disjoint July-label rows across 728 components and selected 1,000 rows across 559 components. Up to 491 rows and 169 components were not selected into the published V8 test, but their labels and eligibility were already computationally read from the opened July archive. Their exact V9.1 predictions and final-test membership were not sealed before result inspection.

| Question | Answer |
|---|---|
| Count | At most 491 residual safe rows; exact wholly unselected-component count is not recorded |
| Class balance | Not safely reportable as a sealed-test property without reopening answer-derived selection data |
| Were labels opened? | Yes, by the answer scan and eligibility construction |
| Can they be a final test? | No |
| Limitation | Choosing them now would be post hoc after V7, V8, V9, and V9.1 results were known |

Recommendation: preserve these rows from further score chasing. An exploratory analysis would not become final validation merely because the rows were absent from the published 1,000-row table.

## Option D: No Sealed Test Available

This is the current state. No final metrics were generated. The exact next step is:

1. Keep `outputs/final_validation/v9_1_candidate_manifest.json` frozen.
2. Build a July 2026 predictor-only candidate table without consulting any later release.
3. Exclude every Variation ID and connected predictor-time gene component appearing in development or opened evaluations.
4. Use and independently verify the frozen predictor-only builder and append-only metric-recomputing evaluator recorded by `research/future-validation-lock.md`; do not alter them after future labels are seen.
5. Generate and hash V9.1 predictions, then push an externally visible commitment before downloading or reading the future answer snapshot.
6. Obtain explicit dashboard confirmation for the later archive after its official size and checksum are recorded.
7. Run the one-time evaluator under `research/sealed-final-test-protocol.md` and report every result.

Until those steps are possible, stop. Do not create V10 and do not reuse the existing 1,000 labels as a final exam.
