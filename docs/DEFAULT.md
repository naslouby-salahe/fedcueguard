# Guarded scoring as the release default

> The [final transfer study](FINAL_TRANSFER.md) updates the guarded fallback, Mirai comparisons, external evidence and reviewer assessment. The results below describe the earlier implementation.

## Decision and migration

New CLI releases use **guarded-residual**. The earlier safeguard was opt-in because the old CLI operated on individual windows and could consume verified feedback. A release default is a choice of operating mode. Evidence for how well it will travel to unseen networks is a separate question.

| Available input | Release profile | Scoring behavior |
|---|---|---|
| Ordered windows of a program | guarded-residual (default) | Prefix mean, fresh state per CSV and at the configured 16-window cap |
| Unreliable program boundaries | guarded-residual-window | Raw score with a separate threshold calibrated on benign run maxima |
| Existing feedback integration | cyclic-int8-v1 | Original independent-window detector and feedback path |
| Ablation | residual or residual-window | Same corresponding score with unconditional residual weighting |

Use the [quick start](../README.md#quick-start). The default directory now ends in **_guarded-residual**. A previous unsuffixed directory can still contain a valid older model. Update callers that construct paths. Prediction follows the recorded manifest. Low-level functions that decode unlabelled inputs retain their historical conventions. New guarded profiles use static calibration. Keep the release and its manifest together. At the configured population-tail operating point fewer than 59 calibration runs yield abstention.

Each source computes the [weighted separation vote](WEIGHTING.md#guarded-residual-voting) from its own traffic scores and group masses. A constant predictor now vetoes weighting explicitly, even if rounding could create a tiny positive gap. This matters when the cross-fit has too few examples. No raw probabilities need to leave the source. The extra coordination costs one vote and one response byte per site in the simulation.

## Expanded stress tests

[All compact results](../results/expanded/breadth.json) and [summary](../results/expanded/breadth.csv) include layouts 5, 10 and 17. The same source perturbation is used across layouts, scoring rules and methods. Each fit uses the established source-only screen and layout, independent benign calibration and strict comparison. Each row below averages layouts and rotations equally. Coverage averages the fraction of flagged windows per malicious run. FPR is the fraction of benign runs with any alert. Both are percentages. Repeated layouts share programs.

| Source condition | Unguarded coverage / FPR | Guarded coverage / FPR | Worst guarded coverage | Guarded raw-window coverage |
|---|---:|---:|---:|---:|
| Clean | 95.10 / 1.04 | 95.10 / 1.04 | 88.09 | 86.10 |
| 2% random flips | 93.80 / 0.80 | 94.20 / 1.18 | 85.38 | 84.93 |
| 5% random flips | 86.10 / 0.20 | 94.07 / 1.04 | 85.50 | 84.40 |
| 20% flips at largest source only | 68.10 / 0.15 | 94.16 / 0.90 | 85.38 | 83.17 |
| Miss 25% of proxy positives | 61.42 / 0.22 | 93.11 / 1.02 | 84.79 | 79.11 |
| Flip 10% of proxy negatives | 95.09 / 0.71 | 94.70 / 1.06 | 86.08 | 86.33 |

The guard accepted all 15 clean fits, one of 15 at 2% noise, and none of the remaining faulted fits. Under fallback the plain model accounts for performance. It reached 94.39 / 1.20 clean. A guard can be too conservative, particularly with false positives alone. These masks use one new draw per source and rotation, with nested draws for the different rates. They test noisy membership rather than arbitrary sensor changes. [The original corruption matrix](FINAL_PHASE.md#before-and-after) provides three replicates at higher rates.

The stateless option flags at least one window on 98.37% of clean malicious runs versus 96.48% for prefixes, but covers less of each run and increases benign alerts from 1.04% to 1.29%. It still uses known benign runs for calibration. It has no false-alarm-per-hour guarantee on unsegmented traffic.

### Architecture and malware group held out together

The [component protocol](TRANSFER_AUDIT.md#simultaneous-architecture-and-family-holdouts) removes whole source components containing the test group, screens remaining senders again and draws distinct benign calibration and test components. The all-group reference removes recipient components without withholding a family. Its test set differs from the standard study.

| Target | Rotations | Fewest attack programs per split | Guarded coverage / FPR % | Minimum coverage % |
|---|---:|---:|---:|---:|
| All groups | 20 | 202 | 92.57 / 1.70 | 80.42 |
| Mirai | 20 | 189 | 87.68 / 1.17 | 43.68 |
| DarkNexus | 20 | 7 | 93.92 / 1.90 | 78.65 |
| Gafgyt | 20 | 3 | 99.74 / 1.78 | 98.96 |
| Generic | 20 | 1 | 96.09 / 1.95 | 83.59 |
| Tsunami | 5 | 2 | 100.00 / 2.00 | 100.00 |

Mirai removal triggered fallback throughout. Without the guard coverage averaged 65.23%. The other groups kept residual weighting. ARM has only ten benign tests in this protocol. Worst FPR reached 10% in every family except Mirai, where it reached 5%. Generic is a dataset bucket. Tsunami lacks support on three architectures. These small denominators make the perfect mean especially fragile.

We also tested switching to square-root class mass pooling whenever the guard rejected residuals. This increased minimum Mirai coverage from 43.68% to 63.12% and mean coverage to 89.41%. Worst Mirai FPR increased to 6%. It lowered mean coverage under each of the five new proxy faults and worsened the earlier severe clustered minimum. Keep plain pooling as the shared fallback. Square-root pooling is retained in the ablation records.

## Four federated comparators

The [matched table](../results/expanded/matched.csv) compares every method with the same rotation, donor setup, proxy mask, prefix scoring and benign calibration. Clean and random corruption use the 15 supported standard rotations. Mirai uses 20 family rotations. For this comparison we use layout 5 and replicate zero of the earlier 10% random mask, so the guarded mean differs slightly from the three-replicate estimate. The table gives coverage / FPR percentages at round 50 for the minibatch schedule. The compact detector requires one histogram pooling stage after setup.

| Method | Clean | 10% random | Mirai excluded | Minimum Mirai | Clean training B | Release B |
|---|---:|---:|---:|---:|---:|---:|
| Guarded residual | 95.10 / 0.93 | 94.11 / 1.02 | 88.03 / 1.50 | 46.52 | 26,619 | 2,234 |
| FedAvg | 91.41 / 1.42 | 93.73 / 1.19 | 77.82 / 1.70 | 52.38 | 6,242,713 | 20,816 |
| FedProx | 92.14 / 1.20 | 93.68 / 1.64 | 77.18 / 1.70 | 53.12 | 6,242,713 | 20,816 |
| FedMD-inspired | 89.17 / 1.81 | 89.99 / 2.04 | 79.80 / 2.20 | 54.17 | 784,842 | 206,752 |
| Sentinel-inspired | 89.63 / 1.46 | 94.24 / 1.18 | 75.78 / 1.50 | 51.55 | 6,242,713 | 20,816 |

The strongest clean neural result here is FedProx. It trails by 2.96 coverage points with a paired architecture resampling range of 2.58 to 3.25 points in favor of guarded scoring. Under random corruption Sentinel leads by 0.13 points with a range from −0.22 to +0.50 for Sentinel minus guarded. Its minimum coverage was 84.43% versus 86.32%. Every neural method beat the guarded minimum on Mirai exclusion. The larger forest still leads clean coverage in the [earlier comparison](TRANSFER_AUDIT.md#matched-competitors).

[Full-batch CUDA](../results/expanded/expanded.json) and [minibatch CPU](../results/expanded/minibatch.json) each contain 400 results at rounds 10 and 50. Full-batch clean coverage at round 50 ranged from 78.32% to 81.33%. We added the minibatch check after observing weaker full-batch performance. Both schedules are retained. The actual optimizer step counts differ, so differences cannot be attributed to the processor alone. The earlier [tiny CUDA controls](FINAL_PHASE.md#communication-and-neural-controls) provide the approximately byte-matched comparison. The larger networks here deliberately have more capacity.

### Implementation and interpretation

The [training code](validation/expanded.py) uses signed-log traffic features, inverse class-frequency loss, AdamW at 0.003, weight decay 0.001 and fresh optimizer state per round except for FedMD. Each client takes three full-batch steps or one shuffled epoch in batches of 512. Models use hidden widths 64, 32 and 16. Proxy groups are repeated across each program's windows. No evaluation signal affects fitting.

- FedAvg averages client vectors by local window count. FedProx adds half of 0.01 times squared distance to the fixed incoming vector.
- FedMD-inspired uses three different network widths. Each source contributes four seeded whole programs to a shared alignment pool. All their windows are excluded from private gradient steps. Local proxy construction precedes this partition. One private training stage precedes alternating mean-logit matching and private updates. The recipient averages probabilities. The shared pool relaxes the privacy boundary. Costs include a pool upload, distribution to all clients, bidirectional logits and final model collection.
- Sentinel-inspired uses the [previous mentor loss and update rule](TRANSFER_AUDIT.md#what-the-implementations-measure) with persistent double-width mentors and projections. The global student predicts without recipient personalization. Neither adaptation is an author-verified reproduction.
- Training bytes are logical tensor payloads plus donor exchange or encoded compact messages, excluding transport overhead. Release counts include threshold storage. The table generator requires every scheduled key exactly once and checks donor byte agreement. It computes neural minus compact differences within each rotation and enumerates architecture bootstrap draws as in the [nested study](FINAL_PHASE.md#isolation-and-statistical-interpretation). Only three or four architectures are available. Intervals summarize sensitivity, without treating seeds as independent devices.

## Submission scope

The evidence supports a broader comparison across source reliability, family exclusion, two scoring modes, training schedules and resource budgets. The automatic safeguard was developed using this corpus. The extra fault patterns and layouts provide additional checks on reused data. The independent [Feng result](FINAL_PHASE.md#feng-campaign) still limits claims across sensors. A default choice does not turn a development study into independent confirmation. State the weaker Mirai minimum, the Sentinel result and the negative external transfer study alongside the clean and stress results.

## Reproduction

Use the [development preparation](../README.md#quick-start) from the repository root under Linux. PyTorch CUDA is needed for the full-batch comparison. The minibatch run uses four CPU workers. No recipient host table enters the prediction features. The matched table reads the immutable earlier layout-5 records, which were replayed with the updated constant-predictor check. All earlier nested scores and calibrated hashes were unchanged.

~~~bash
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
sha256sum -c results/expanded/SHA256SUMS
uv sync --locked
uv run --locked python -m docs.validation.breadth
uv run --locked python -m docs.validation.expanded
uv run --locked python -m docs.validation.expanded --minibatch
uv run --locked python -m docs.validation.expanded_table
cmp outputs/breadth.json results/expanded/breadth.json
cmp outputs/breadth.csv results/expanded/breadth.csv
cmp outputs/expanded.json results/expanded/expanded.json
cmp outputs/minibatch.json results/expanded/minibatch.json
cmp outputs/matched.csv results/expanded/matched.csv
uv run --locked fedcueguard release 41 mips
uv run --locked fedcueguard release 41 mips --profile guarded-residual-window
make check
make build
~~~

The scripts replace the local outputs and leave tracked evidence unchanged. Bitwise comparisons assume the same libraries and numerical backend. On other devices check split keys, thresholds, metrics and binary decisions. The RTX 5060 Ti replay matched all 400 full-batch records. The two seed-41 MIPS manifests both describe 2,286-byte binaries with 90 calibration programs. Their respective thresholds are −0.1330115610 and 0.1868372481. Always read the threshold from the corresponding release.
