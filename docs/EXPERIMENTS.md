# Experiment results · 20 December 2026

> The [final transfer study](FINAL_TRANSFER.md) updates the guarded fallback, Mirai comparisons, external evidence and reviewer assessment. The results below describe the earlier implementation.

[Transfer audit](TRANSFER_AUDIT.md) · [Weighting analysis](WEIGHTING.md)

The forest reached 95.94% proxy coverage at 1.70% alerts. The released model uses far fewer bytes. The source screen abstained on all Feng targets.

[Submission evidence](SUBMISSION.md) · [Literature and novelty](NOVELTY.md) · [Independent device study](SUBMISSION.md#independent-device-study)

The paired development result applies to the supported program executions. The separate Feng replication failed on independent device logs. Keep the earlier sealed analysis, the exploratory prefix profiles and the external device experiment separate.

The single residual prefix detector reached 95.12% development coverage at 0.93% benign-run alerts. In the earlier per-window comparison, the lean adaptive detector improves development strict coverage while reducing modeled traffic. The full boosted detector has the lowest development false-alert rate among the replication profiles. On the six open external cohorts a forest with the same trusted benign supervision outperforms adaptive ferns in average coverage, with more false alerts. The original DIAD holdout failed. Later [ARP experiments](CONSISTENCY.md#diad-streams) use a different split and endpoint. The new [HITL-IoT check](HITL_PROTOCOL.md) gives a different result on single flows. Neither cohort enters the six-cohort average.

[Research methods](FINAL_RESEARCH_DESIGN.md) · [Current reports](../results/current/) · [All baseline variants](../results/variant_means.csv) · [Individual rotation metrics](../results/rotation_metrics.csv) · [Replay instructions](#inputs-and-replay)

All coverage and false-alert values below are percentages. Each execution gets equal weight within its class. Coverage measures the fraction of malicious windows flagged per positive execution. Any-hit measures whether an execution produced at least one alert. FPR is the fraction of benign executions with any alert. Matched coverage uses labels retrospectively. Strict coverage uses a threshold from benign calibration for a nominal 5% tail target. A dash means unavailable. The empirical 5% criterion is informative only for the indicated population. Dependence, repeated subjects and distribution shifts limit any interpretation as a future risk guarantee.

The [follow-up study](FOLLOWUP.md) reports separate post-hoc comparisons of host selection, running scores, delayed feedback and sealed threshold transfer. All original holdout results below refer to the earlier protocol.

## Prefix profiles

The [residual study](CONSISTENCY.md#prefix-detectors) adds two release profiles. In the [CLI replay](../results/followup/prefix_report.json), layout 5 reached 95.10% strict coverage with 0.93% benign alerts for `residual` and 93.94% with 0.80% for `traffic-soft`. Layout 10 reached 95.14% with 0.93% and 94.10% with 0.96%, respectively. The two layouts reuse the same 15 development splits. Pooling them gives 95.12% and 94.02%. The original per-window tables below retain their original endpoints.

The stateless `residual-window` and `traffic-soft-window` releases reached 86.21% and 80.29% on layout 5. On a separate [DIAD synthetic stream evaluation](CONSISTENCY.md#synthetic-onset-and-recovery), restart-aware calibration cut mean background starts by 91.8% at a cost of 20 fewer short attacks detected in 320 trials.

The [reproduction instructions](CONSISTENCY.md#reproduction) cover the CLI, wire replay, reference controls and C99 benchmark. The [scorecard](../results/scorecard.html) distinguishes passing averages without a reported worst FPR from Strong results. Search for “synthetic onset”, “Missed resets”, “Window loss” and “DIAD elapsed” to inspect the stress results. Per-hour false alerts and episode FPR have different denominators.

## Latest robustness experiments

Read the [paired host and DIAD transfer tests](CONSISTENCY.md) for the latest results, the failed file-order check and the limits of the timestamp-ordered benchmark.

See the [early calibration and ARP study](FRONTIER.md) for the later TON, DIAD, GOTHAM, UNSW and noise experiments.

The [robustness report](ROBUSTNESS.md) compares delayed verification, source-only training, recipient personalization and DIAD attack families. See the [searchable scorecard](../results/scorecard.html) or [CSV table](../results/scorecard.csv) for all settings and ratings. Download the HTML file to filter it offline.

## Development replication

The [replication file](../results/current/replicate.json) records all 450 fits. Each profile uses five layouts on each of 15 eligible rotations. The five ARM rotations lacked support. Programs recur across seeds. Detector sizes are medians. Upload is the mean histogram payload alone. Training includes donor exchange, support masks, histogram uploads and all modeled adaptive discovery and boosting messages. It excludes transport, setup outside the model, final delivery and feedback.

| Detector | Rotations | Strict fits | Matched | Strict | FPR | Detector B | Upload B | Training B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| compact_three_cycle_float32 | 15 | 75 | 90.31 | 86.44 | 1.25 | 2267 | 26470 | 26828 |
| compact_two_cycle_uint8 | 15 | 75 | 90.25 | 86.00 | 1.25 | 1368 | 5900 | 6257 |
| compact_three_cycle_window | 15 | 75 | 89.35 | 84.25 | 1.33 | 2254 | 26470 | 26828 |
| lean | 15 | 75 | 90.17 | 87.67 | 1.49 | 1749 | 6803 | 12471 |
| lean-boosted | 15 | 75 | 90.30 | 87.94 | 1.57 | 2519 | 10192 | 21102 |
| compact_adaptive_boosted | 15 | 75 | 90.10 | 87.91 | 0.99 | 2485 | 9958 | 31554 |

**The lean profiles improved strict coverage in all five seed averages.** Relative to the original three-cycle float32 model, lean saves 53.5% of training traffic and gains 1.23 percentage points of strict coverage. Lean-boosted saves 21.3% and gains 1.50 points. Both have higher FPR and slightly lower matched coverage. Full adaptive reduces FPR from 1.25% to 0.99% while costing 17.6% more to train. The small fixed model saves 76.7% of training bytes for a 0.43 point strict loss. Exposure weighting gains 2.19 points over window accounting.

Development adaptive profiles retain at most 31 tests with at most two per column, counting the zero cut. The old counter allowed a third test on some columns. Correcting it changed full adaptive from 87.99% to 87.91% strict coverage. Lean uses one positive-value quantile per column at the midpoint of the configured range (0.55). Full discovery uses five. Both average per-site quantiles. Lean stops after two cycles. Both boosted profiles add one cycle weighted by residuals from the quantized base model.

| Profile | Discovery up B | Discovery down B | Intermediate model down B |
| --- | ---: | ---: | ---: |
| lean | 3,905.6 | 1,405 | 0 |
| lean-boosted | 3,905.6 | 1,405 | 5,241.5 |
| compact_adaptive_boosted | 13,000 | 3,077 | 5,161.4 |

Each training site sends one dense float64 quantile grid and two float64 candidate-rate vectors. It receives candidate and selected test lists, each with a uint16 count and five bytes per entry (uint8 column, float32 cut). Boosting distributes the serialized first-stage detector to each site. Layout seeds and settings are shared in advance. Other mean costs are 312.6 donor bytes and 45 support-mask bytes. Totals are rounded once. These are per-fit application payload estimates from a centralized simulation. The former 10,342 B estimate omitted discovery and intermediate delivery.

The [paired sensitivity analysis](../results/current/paired_contrasts.json) averages paired differences across recipients and layouts within each seed, then resamples the five seed means with replacement 10,000 times. The middle 95% of strict differences span +0.23 to +2.34 points for lean, +0.48 to +2.68 for lean-boosted and +0.49 to +2.67 for full adaptive. These ranges describe sensitivity to these splits. Overlap and development selection preclude interpreting them as independent population intervals.

## Profile experiments

**Strong compression result, mixed alternatives.** This sweep uses the first layout. Cycle rows hold precision fixed at float32. Precision rows hold the cycle count fixed at three. The lookup size is modeled. Median and quartile cuts are fit once on concatenated source windows, then applied unchanged to calibration and test. The latter expands the indicators to two per column at the 50th and 75th percentiles. These are pooled research controls. The size estimate includes float64 cuts, but calculating the shared cuts requires extra access to source data and is outside the upload estimate. The normal deployment format supports positive tests. Bootstrap contrasts across overlapping rotations are descriptive.

| Variant | Strict fits | Matched | Strict | FPR | AUC | Mean detector B | Upload B |
| --- | --- | --- | --- | --- | --- | --- | --- |
| compact_3c | 15 | 90.18 | 86.03 | 1.24 | 0.9493 | 2232 | 26207 |
| compact_2c | 15 | 90.24 | 86.09 | 1.01 | 0.9498 | 1506 | 17681 |
| upload_float32 | 15 | 90.18 | 86.03 | 1.24 | 0.9493 | 2232 | 26207 |
| upload_uint16 | 15 | 90.18 | 86.03 | 1.24 | 0.9493 | 2232 | 15139 |
| upload_uint8 | 15 | 90.17 | 85.93 | 1.24 | 0.9492 | 2007 | 8796 |
| lookup_39bit | 15 | 88.06 | 79.08 | 1.29 | 0.9610 | 3908 | 8958 |
| mixture_1.0 | 15 | 90.18 | 86.03 | 1.24 | 0.9493 | 2232 | 26207 |
| mixture_0.5 | 15 | 89.81 | 85.38 | 1.03 | 0.9512 | 2230 | 26207 |
| mixture_0.0 | 15 | 89.17 | 83.06 | 0.98 | 0.9650 | 2224 | 26207 |
| cut_positive | 15 | 90.18 | 86.03 | 1.24 | 0.9493 | 2232 | 26207 |
| cut_median | 15 | 89.06 | 84.59 | 1.32 | 0.9654 | 4038 | 47722 |
| cut_quartiles | 15 | 89.46 | 84.67 | 1.27 | 0.9638 | 7197 | 82042 |

## Generalization

**Limited support.** For family holdouts, the candidate source pools exclude the named family. Cluster holdouts reserve entire similarity components by fold. In both cases the deterministic selection gives test observations first choice of components, then calibration, then peer sites. Each component contributes at most one program across all roles. Sender checks run on the resulting training sites. A ranking row requires at least 20 calibration, 20 benign test and 20 positive test programs. Strict thresholds need at least 59 calibration observations. No unsupported row enters a mean. These are first-layout stress tests. Simulated partitions and the similarity heuristic limit independence claims.

| Family | Recipient | Calibration | Test benign | Test positive | Matched | Strict | FPR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DarkNexus | arm | 27 | 42 | 12 | — | — | — |
| DarkNexus | mips | 276 | 325 | 13 | — | — | — |
| DarkNexus | mipsel | 291 | 325 | 7 | — | — | — |
| DarkNexus | x86 | 282 | 366 | 9 | — | — | — |
| Gafgyt | arm | 27 | 42 | 3 | — | — | — |
| Gafgyt | mips | 276 | 325 | 8 | — | — | — |
| Gafgyt | mipsel | 291 | 325 | 10 | — | — | — |
| Gafgyt | x86 | 282 | 366 | 6 | — | — | — |
| Generic | arm | 27 | 42 | 8 | — | — | — |
| Generic | mips | 276 | 325 | 1 | — | — | — |
| Generic | mipsel | 291 | 325 | 2 | — | — | — |
| Generic | x86 | 282 | 366 | 3 | — | — | — |
| Mirai | arm | 27 | 42 | 354 | 70.57 | — | — |
| Mirai | mips | 276 | 325 | 209 | 91.81 | 91.81 | 4.62 |
| Mirai | mipsel | 291 | 325 | 189 | 92.77 | 91.44 | 2.15 |
| Mirai | x86 | 282 | 366 | 243 | 84.98 | 82.39 | 3.01 |
| Tsunami | arm | 27 | 42 | 2 | — | — | — |
| Tsunami | mips | 276 | 325 | 0 | — | — | — |
| Tsunami | mipsel | 291 | 325 | 0 | — | — | — |
| Tsunami | x86 | 282 | 366 | 0 | — | — | — |

Available means across 4 ranking and 3 strict rows among 20 candidates give 85.03% matched coverage, 88.54% strict coverage and 3.26% FPR. These means use different denominators.

| Fold | Recipient | Calibration | Test benign | Test positive | Matched | Strict | FPR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | arm | 2 | 8 | 70 | — | — | — |
| 0 | mips | 42 | 67 | 45 | 89.44 | — | — |
| 0 | mipsel | 57 | 68 | 36 | 96.70 | — | — |
| 0 | x86 | 65 | 80 | 59 | 88.35 | 79.87 | 2.50 |
| 1 | arm | 4 | 14 | 83 | — | — | — |
| 1 | mips | 63 | 61 | 39 | 93.11 | 83.65 | 0.00 |
| 1 | mipsel | 58 | 68 | 42 | 92.56 | — | — |
| 1 | x86 | 44 | 63 | 54 | 87.31 | — | — |
| 2 | arm | 4 | 4 | 67 | — | — | — |
| 2 | mips | 57 | 68 | 51 | 95.34 | — | — |
| 2 | mipsel | 55 | 62 | 41 | 95.27 | — | — |
| 2 | x86 | 62 | 81 | 50 | 83.26 | 78.50 | 1.23 |
| 3 | arm | 5 | 7 | 80 | — | — | — |
| 3 | mips | 58 | 67 | 52 | 90.50 | — | — |
| 3 | mipsel | 56 | 59 | 49 | 92.47 | — | — |
| 3 | x86 | 49 | 65 | 49 | 81.95 | — | — |
| 4 | arm | 10 | 11 | 70 | — | — | — |
| 4 | mips | 57 | 61 | 39 | 95.03 | — | — |
| 4 | mipsel | 66 | 67 | 34 | 92.98 | 93.01 | 5.97 |
| 4 | x86 | 66 | 73 | 44 | 83.38 | 80.68 | 1.37 |

Available means across 15 ranking and 5 strict rows among 20 candidates give 90.51% matched coverage, 83.14% strict coverage and 2.21% FPR. These means use different denominators.

## Partial corruption

**Mixed.** One designated source is corrupted per rotation. Screening and the local check can help or hurt. These comparisons do not establish protection against arbitrary adversaries.

| Mode | Rate | Unguarded matched | Screened matched | Fallback |
| --- | --- | --- | --- | --- |
| shuffle | 1.0 | 88.48 | 88.02 | 33.33 |
| sign_flip | 1.0 | 84.35 | 88.02 | 33.33 |
| partial_shuffle | 0.1 | 89.54 | 89.54 | 0.00 |
| partial_shuffle | 0.25 | 89.14 | 89.14 | 0.00 |
| partial_shuffle | 0.5 | 88.47 | 88.47 | 0.00 |
| missing_syscalls | 0.2 | 90.21 | 90.21 | 0.00 |
| missing_syscalls | 0.4 | 90.00 | 90.00 | 0.00 |
| missing_syscalls | 0.6 | 89.69 | 89.69 | 0.00 |

## Calibration budget

**Useful boundaries, limited support at high budgets.** Each eligible rotation supplies 50 subsamples without replacement within each draw. Repeated draws reuse records. The bound is the nominal one-sided upper tail rate for the order statistic, including the best attainable maximum-score bound when the target is infeasible. Its formula can be computed without empirical observations. No scores were resampled to pretend that 120 or 200 distinct observations were available.

| Budget | Eligible rotations | Bound | Marginal coverage | Marginal FPR | Strict | Strict FPR |
| --- | --- | --- | --- | --- | --- | --- |
| 20 | 15 | 13.91 | 88.57 | 4.34 | — | — |
| 30 | 15 | 9.50 | 87.70 | 2.96 | — | — |
| 40 | 15 | 7.22 | 89.31 | 4.53 | — | — |
| 50 | 15 | 5.82 | 88.76 | 3.74 | — | — |
| 59 | 15 | 4.95 | 89.47 | 4.65 | 86.37 | 1.47 |
| 80 | 14 | 3.68 | 89.73 | 4.64 | 85.60 | 1.11 |
| 120 | 0 | 3.89 | — | — | — | — |
| 200 | 0 | 4.52 | — | — | — | — |

## Streaming calibration

**Improved, with two limits.** The stream follows the development test order. This is a simulation with immediate, complete verification of benign executions after prediction. It does not measure deployable adaptation to chronological drift. Each execution receives one threshold before its scores enter the update. Static and sliding policies use a quantile fallback if the tail threshold is unavailable. Decay uses the floored Kish effective sample size to select a binomial rank for a weighted quantile. This is a heuristic for unequal weights. Adaptive conformal uses the actual buffer length and the current alert rate for its binomial rank. The predictor now uses this same rank. If no rank qualifies, both adaptive paths use the observed maximum. Exponential decay fell from 5.32% and 5.79% FPR to 0.49%, at the cost of 5.6 coverage points (84.39% against 89.99% and 89.91%). Adaptive conformal fell from 5.49%, 5.70% and 6.72% to 3.82%, 4.30% and 5.00% and kept 88.63% to 89.20% coverage. The 0.10 setting rounds to 5.00% but exceeds the target at 5.0024% and the empirical value remains descriptive. Exponential decay with these two decay rates now yields identical outcomes. The JSON policy rows already use percentage units. The replication and external reports use fractions.

| Policy | Parameter | FPR | Coverage | Any-hit |
| --- | --- | --- | --- | --- |
| static | 0.0 | 1.24 | 86.03 | 98.37 |
| sliding_window | 60.0 | 1.56 | 86.09 | 98.42 |
| sliding_window | 100.0 | 1.78 | 87.28 | 98.54 |
| exponential_decay | 0.97 | 0.49 | 84.39 | 97.84 |
| exponential_decay | 0.95 | 0.49 | 84.39 | 97.84 |
| adaptive_conformal | 0.02 | 3.82 | 88.63 | 98.81 |
| adaptive_conformal | 0.05 | 4.30 | 89.20 | 98.94 |
| adaptive_conformal | 0.1 | 5.00 | 88.67 | 98.70 |

| Calibration | Mean runs | Strict fits | Strict | Strict FPR | Marginal FPR |
| --- | --- | --- | --- | --- | --- |
| raw | 93 | 15 | 86.03 | 1.24 | 4.23 |
| deduplicated | 93 | 15 | 86.03 | 1.24 | 4.23 |

## Noise sensitivity

**Weak at high noise.** The nominal epsilon is a noise-scale parameter with delta 0.00001. There is no end-to-end differential privacy guarantee. The table records one stochastic run of each setting. Fresh entropy changes the draws. Comparisons between denoising settings are exploratory.

| Nominal epsilon | Denoise | Strict fits | Matched | Strict | FPR |
| --- | --- | --- | --- | --- | --- |
| 16.0 | 0 | 15 | 88.11 | 80.39 | 0.75 |
| 16.0 | 1 | 15 | 89.18 | 82.00 | 0.91 |
| 8.0 | 0 | 15 | 86.23 | 75.36 | 1.18 |
| 8.0 | 1 | 15 | 88.16 | 79.17 | 0.84 |
| 4.0 | 0 | 15 | 76.31 | 59.64 | 0.74 |
| 4.0 | 1 | 15 | 83.14 | 70.92 | 1.37 |
| 2.0 | 0 | 15 | 62.80 | 36.20 | 0.85 |
| 2.0 | 1 | 15 | 59.85 | 39.58 | 1.17 |
| 1.0 | 0 | 15 | 28.53 | 16.08 | 1.87 |
| 1.0 | 1 | 15 | 30.92 | 13.84 | 0.99 |

## External benchmarks

**The 5% false-alert target failed on TON-IoT.** With the three-cycle max-z detector, guarded host transfer reached 82.72% strict coverage at 10.39% mean FPR. Three of four recipients exceeded 5%, with FPRs of 1.64%, 8.74%, 18.84% and 12.34%. The traffic control reached 80.93% at 9.49%. At matched alert rates, guarded coverage fell to 30.44% versus 62.79% for traffic. The 46 accepted proposals out of 48 across four cues show that the gates operated, but acceptance did not predict benefit under this shift. The single-column comparison favored guarded transfer at matched rates. These heterogeneous results weaken a general claim of host-transfer superiority.

On CIC-IoT-2023, one recipient reached 8.80% FPR despite a 3.60% mean. On CICIoMT2024, the unrestricted forest reached 87.05% strict coverage at 4.00% FPR, ahead of the three-cycle max-z model at 82.81% and 2.80%. Assess operating points jointly. Strict identifies the calibration policy. Its empirical FPR can exceed the target. No test-based threshold adjustment was applied.

**Adaptive ferns.** External discovery selects up to 28 tests in total and at most two per column. A boosted fit adds a residual-weighted cycle after two base cycles. Up to 80 trusted benign episodes per source supply the only negatives. Positive proxy episodes outside that reference supply the positives. Other episodes carry zero histogram mass, although their windows can influence candidate cuts. This differs from development, where proxy groups define both masses.

**Historical tuning comparison.** The before column comes from project notes for the earlier adaptive implementation. It is not a rerun of an archived executable. The after column uses reference supervision. The six open cohorts informed configuration choices. The unchanged DIAD report follows the original protocol. The separate HITL-IoT evaluation is outside this comparison.

| Cohort | Cue | Before M | After M | Three-cycle baseline M | Forest M | After AUC |
| --- | --- | --- | --- | --- | --- | --- |
| CIC-IoT-2023 | multicue_maxz | 77.9 | 87.1 | 58.9 | 71.0 | 0.949 |
| CIC-IoT-2023 | benign_deviation | 86.7 | 87.0 | 68.7 | 87.9 | 0.951 |
| CICIoMT2024 | multicue_maxz | 85.1 | 85.1 | 82.8 | 91.6 | 0.988 |
| Edge-IIoTset | multicue_maxz | 59.0 | 97.4 | 61.9 | 77.7 | 0.991 |
| Edge-IIoTset | benign_deviation | 17.3 | 97.5 | 4.3 | 8.1 | 0.991 |
| Edge-IIoTset | robust_deviation | 15.2 | 96.4 | 8.6 | 29.5 | 0.989 |
| Gotham2025 | multicue_maxz | 41.9 | 67.8 | 27.5 | 57.1 | 0.857 |
| Gotham2025 | benign_deviation | 40.0 | 65.4 | 21.3 | 58.2 | 0.866 |
| Gotham2025 | robust_deviation | 65.0 | 69.5 | 42.8 | 56.4 | 0.844 |
| N-BaIoT | multicue_maxz | 99.9 | 97.1 | 65.2 | 94.4 | 0.999 |
| N-BaIoT | benign_deviation | 93.9 | 96.9 | 49.2 | 90.1 | 0.999 |
| N-BaIoT | robust_deviation | 84.0 | 94.1 | 48.3 | 48.4 | 0.966 |
| TON-IoT traffic | multicue_maxz | 59.8 | 63.1 | 62.8 | 45.4 | 0.979 |
| TON-IoT traffic | benign_deviation | 37.8 | 59.4 | 48.4 | 25.9 | 0.978 |
| TON-IoT traffic | robust_deviation | 27.7 | 59.5 | 30.1 | 28.1 | 0.975 |
| TON-IoT guarded host | benign_deviation | 34.2 | 58.7 | 30.4 | 29.2 | 0.980 |
| TON-IoT guarded host | robust_deviation | 46.7 | 62.1 | 30.4 | 28.7 | 0.977 |
| TON-IoT guarded host | multicue_maxz | 70.5 | 62.6 | 30.4 | 20.6 | 0.978 |

Mean matched max-z traffic coverage rose from about 70.6% to 82.94% on the six open cohorts. N-BaIoT regressed and CICIoMT2024 was effectively unchanged. TON-IoT guarded host also regressed. Use the controls below to distinguish supervision from architecture.

**Operating limits.** Across cues, boosted adaptive TON-IoT FPR ranges from 8.86% to 10.55% for traffic and 7.54% to 9.66% for guarded host. CICIoMT2024 ranges from 5.20% to 5.60%. On Edge-IIoTset max-z, strict coverage is 56.32% at 0.00% FPR. The marginal policy reaches 88.11% at 3.20% FPR, with a different statistical objective. The strict rank at 125 benign calibration episodes is 123, the third-highest score. The saved evidence cannot attribute the gap to a single outlier.

**Holdout cohort: the gains did not hold.** CIC-IoT-DIAD-2024 was evaluated once under the original freeze, according to the project record. The loader uses only the flow CSVs, takes labels from file names, skips five header-less one-row TCP-flood stubs and cuts each file into four chronological sites, giving 126 benign calibration, 126 benign test and 1,637 attack test episodes per site. The adaptive detector did worse than the baseline under max-z (9.4 against 15.1 matched, 3.6 against 3.9 strict) and under benign deviation (13.6 against 17.7). The unrestricted forest was best (30.6 matched and 22.0 strict under max-z, AUC 0.832). Every model is weak on this cohort, with AUC between 0.67 and 0.83. The six-cohort improvement therefore cannot be called general. The cause is not established, and the result was left as measured without any change to code or configuration.

**CIC-IoT-2023 gives mixed results.** Sorted merged files are divided into four disjoint file groups. Each synthetic episode combines 16 rows from a label-derived category. The file grouping cannot prove independent capture sessions. The configured max-z compact model trails the forest and the full-vector benign-deviation control. The previous 68.69% matched result used all columns for max-z. It is superseded for this configuration.

**CICIoMT2024 gives encouraging compact results.** The native training split supplies three simulated sites and a separate benign calibration subset. The native test split stays separate. The loader uses duration in the column slot occupied by TTL in the development schema. The two fields measure different quantities. A single test split and artificial sites limit generalization.

**TON-IoT tests paired supervision.** The loader aligns host and traffic by minute, hashes command names into 128 bins using the first eight SHA-256 bytes interpreted on the study machine and includes host flags. This avoids learning a command vocabulary from held-out data. Sixty consecutive observed episodes form a block. Two observed episodes are omitted after each block, and the next block goes to the next site cyclically. This yields four simulated sites. It is a retrospective blocked evaluation, with possible campaign dependence and no claim of forecasting. Interleaving replaces the original contiguous split after its class imbalance became known. Treat this design as exploratory. The earlier 38.92% matched and 1.35% strict FPR combined missing observations with zeros and should be retired.

The traffic condition uses traffic groups. For the paired condition, senders screen the cue against host indicators, exchange progressive moments and check the proposed grouping locally. Guarded adaptive fits further compare host, traffic and their intersection by out-of-fold utility. They reserve the first half of the recipient benign pool for local negative adaptation, leaving 152, 155, 165 and 154 runs for calibration. The two sets are disjoint. The JSON calibration_runs field gives each model’s actual calibration counts. The split field calibration describes the original pool. Accepted proposals count the initial guard before utility selection.

On TON-IoT the single cue is connection failure and max-z uses the ten specified connection features. Other cohorts map the configured names when available, falling back to the first column for single and all columns for max-z. Benign and robust deviation use the full vector. Reference-dependent cues and learners require trusted benign examples. All sliding results assume immediate verification of benign episodes. Several loaders interleave files or construct label-homogeneous episodes. Their ordering is synthetic.

The numeric columns are unweighted means across eligible recipients, with counts shown separately for ranking and strict metrics. The strict threshold requires sufficient calibration and both test classes. Per-site results, including the marginal operating point, are in the linked JSON. False-alert rates are descriptive under dependence.

### Reference supervision and repeated features

The following means give each of the six open cohorts equal weight. They use the traffic max-z path. Both reference controls restrict training to the trusted negative examples and the cue-positive examples outside the reference. The adaptive model uses these same supervision masses, with all training windows available for unsupervised cut discovery. The `reference_unlabeled` control ignores the cue and treats every unverified run as positive. Its performance depends on the training mixture. The six open studies are exploratory.

| Model | Matched | Strict | FPR | Strict after removing matches | Sliding coverage | Sliding FPR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| compact_three_cycle_float32 | 59.85 | 46.89 | 2.78 | 46.96 | 51.39 | 1.51 |
| reference_compact | 64.88 | 52.58 | 3.46 | 52.85 | 54.65 | 1.39 |
| forest_full_donor | 72.86 | 65.65 | 5.59 | 65.88 | 64.00 | 1.69 |
| reference_forest | 87.30 | 87.03 | 5.60 | 86.62 | 83.20 | 1.75 |
| compact_adaptive_boosted | 82.93 | 76.84 | 3.29 | 78.10 | 76.29 | 1.26 |
| reference_unlabeled | 82.13 | 79.50 | 3.41 | 80.77 | 77.03 | 1.24 |

The reference forest gains 21.38 strict points over its original supervision. It also exceeds the mean 5% alert target. The adaptive advantage over the original forest therefore cannot be assigned to architecture alone. The unlabeled control gains 2.65 strict points over adaptive max-z while losing 0.80 matched points. This weakens the case for universal cue benefit. On Edge-IIoTset it reaches 65.3% strict coverage versus 56.3% with the cue.

For each recipient the sensitivity analysis hashes the entire ordered numeric episode after preprocessing. It removes only positive test episodes whose feature bytes occur in a source panel. All test benign observations, model weights and calibration thresholds stay fixed. Numeric repetitions may occur in distinct captures. This check does not establish independence or detect near duplication.

| Cohort | Repeated / total positive | Adaptive strict | After removal | Matched after removal |
| --- | ---: | ---: | ---: | ---: |
| cic_iot_2023 | 0 / 4800 | 85.91 | 85.91 | 87.09 |
| ciciomt_2024 | 0 / 1270 | 85.14 | 85.14 | 85.07 |
| ton_iot | 9 / 4881 | 75.55 | 75.71 | 63.14 |
| n_baiot | 442 / 3838 | 90.21 | 96.20 | 99.57 |
| gotham_2025 | 730 / 8000 | 67.92 | 69.20 | 69.10 |
| edge_iiotset | 12 / 4688 | 56.32 | 56.46 | 97.42 |

### Paired host study

The [180 fits](../results/current/ton_paired.json) cover four TON-IoT recipients, five layouts per recipient, three grouping rules and three training policies. All use max-z, two base cycles and one boosted cycle. The same disjoint local adaptation is applied to every arm, including traffic. This differs from the main table, where only adaptive host rows use local adaptation. Guarded uses the initial checked host proposals with fallback. Agreement intersects them with traffic positives. Reference uses at most 28 tests and two per column. Wide allows 34 and three. Proxy uses the complement of the proposed positives for negatives. Sliding uses 100 verified benign observations. ACI uses a 120-observation buffer and step 0.02. Each uses immediate verified benign feedback after prediction.

| Policy | Grouping | Matched | Strict | FPR | Sliding | Sliding FPR | ACI | ACI FPR |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| reference | traffic | 62.47 | 71.38 | 9.96 | 61.89 | 2.00 | 64.92 | 4.81 |
| reference | guarded | 57.77 | 70.96 | 9.66 | 56.40 | 1.93 | 57.29 | 4.77 |
| reference | agreement | 62.05 | 72.10 | 10.00 | 61.38 | 2.05 | 60.75 | 4.81 |
| reference-wide | traffic | 64.90 | 81.91 | 10.58 | 62.82 | 2.58 | 64.58 | 4.92 |
| reference-wide | guarded | 54.60 | 78.91 | 10.81 | 56.75 | 2.70 | 55.86 | 4.82 |
| reference-wide | agreement | 63.05 | 79.55 | 10.50 | 61.32 | 2.60 | 62.88 | 4.89 |
| proxy-wide | traffic | 67.40 | 78.86 | 10.03 | 63.99 | 2.64 | 67.73 | 4.92 |
| proxy-wide | guarded | 35.34 | 68.14 | 10.64 | 48.52 | 2.26 | 51.83 | 4.71 |
| proxy-wide | agreement | 62.89 | 77.98 | 10.84 | 62.37 | 2.63 | 58.48 | 4.87 |

Every static variant missed the 5% target. Verified feedback reduced mean alerts in all nine comparisons, with lower coverage than static scoring in most cases. Under the same adaptation budget, agreement mitigated some negative transfer, but traffic alone led matched and sliding coverage in every policy. This experiment does not support general host superiority. Reused layouts and simulated sites limit inference.

### Supplementary HITL-IoT evaluation

The [protocol](HITL_PROTOCOL.md) and [scoring hashes](../results/hitl_scoring.sha256) describe the data and a baseline failure before metrics were computed. One completed evaluation used 16,000 flows from four blocks. The adaptive max-z detector reached 82.69% strict coverage at 3.95% FPR. All four blocks stayed below 5%. The full forest reached 87.73% at 3.70%. Constant sign tests left the original compact model with no discriminating features. Its 5% matched value comes entirely from interpolation. This dataset supports continuous cuts over fixed positive tests in this setting. It provides no evidence of a host-transfer advantage. The source provenance is unverified.

| Block | Calibration | Benign test | Attack test | Adaptive strict | FPR |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 1707 | 1708 | 585 | 78.46 | 4.68 |
| 1 | 1710 | 1710 | 580 | 82.07 | 2.92 |
| 2 | 1698 | 1699 | 603 | 87.06 | 4.36 |
| 3 | 1688 | 1689 | 623 | 83.15 | 3.85 |

The linked reports include per-recipient calibration sizes, marginal results and strict and matched estimates after excluding repeated positive features. DIAD retains its original fields.

### [cic_iot_2023](../results/current/cic_iot_2023.json)

| Recipient | Calibration | Benign test | Positive test |
| --- | --- | --- | --- |
| 0 | 125 | 125 | 1200 |
| 1 | 125 | 125 | 1200 |
| 2 | 125 | 125 | 1200 |
| 3 | 125 | 125 | 1200 |

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC | Stream cov | Stream FPR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 4 | 4 | 18.25 | 16.81 | 0.60 | 42.23 | 0.5683 | 16.50 | 1.40 |
| traffic | single_column | compact_two_cycle_uint8 | 4 | 4 | 18.26 | 16.47 | 0.80 | 39.98 | 0.6058 | 16.39 | 1.40 |
| traffic | single_column | compact_three_cycle_window | 4 | 4 | 18.93 | 17.39 | 2.20 | 45.65 | 0.4947 | 16.96 | 2.00 |
| traffic | single_column | forest_small_pair | 4 | 4 | 31.11 | 28.10 | 2.80 | 46.06 | 0.4345 | 28.14 | 2.60 |
| traffic | single_column | forest_full_donor | 4 | 4 | 19.42 | 18.45 | 2.40 | 37.56 | 0.6011 | 17.90 | 1.20 |
| traffic | single_column | compact_adaptive | 4 | 4 | 86.52 | 83.86 | 2.80 | 99.10 | 0.9576 | 81.16 | 2.00 |
| traffic | single_column | compact_adaptive_boosted | 4 | 4 | 86.65 | 85.52 | 2.60 | 99.21 | 0.9573 | 83.52 | 2.20 |
| traffic | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 68.66 | 62.96 | 3.40 | 92.29 | 0.8574 | 53.37 | 2.00 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 67.98 | 59.45 | 3.20 | 87.50 | 0.8597 | 49.77 | 2.00 |
| traffic | benign_deviation | compact_three_cycle_window | 4 | 4 | 66.61 | 60.94 | 3.20 | 92.27 | 0.9307 | 47.92 | 1.80 |
| traffic | benign_deviation | forest_small_pair | 4 | 4 | 86.51 | 86.19 | 2.80 | 99.29 | 0.9658 | 85.91 | 2.00 |
| traffic | benign_deviation | forest_full_donor | 4 | 4 | 87.87 | 87.37 | 3.20 | 99.79 | 0.9821 | 87.00 | 1.60 |
| traffic | benign_deviation | compact_adaptive | 4 | 4 | 86.85 | 85.35 | 1.80 | 98.96 | 0.9522 | 84.76 | 1.40 |
| traffic | benign_deviation | compact_adaptive_boosted | 4 | 4 | 86.98 | 85.57 | 2.00 | 99.10 | 0.9515 | 85.06 | 1.20 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 58.90 | 51.29 | 3.60 | 79.27 | 0.7954 | 41.52 | 1.80 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 58.41 | 51.59 | 3.40 | 79.27 | 0.7990 | 41.60 | 1.80 |
| traffic | multicue_maxz | compact_three_cycle_window | 4 | 4 | 55.25 | 46.11 | 3.20 | 72.85 | 0.8903 | 42.28 | 1.80 |
| traffic | multicue_maxz | forest_small_pair | 4 | 4 | 70.05 | 67.47 | 2.00 | 77.17 | 0.8898 | 67.37 | 1.20 |
| traffic | multicue_maxz | forest_full_donor | 4 | 4 | 71.00 | 70.41 | 3.00 | 83.38 | 0.8932 | 70.59 | 3.00 |
| traffic | multicue_maxz | compact_adaptive | 4 | 4 | 87.00 | 85.69 | 2.60 | 99.06 | 0.9497 | 84.35 | 1.40 |
| traffic | multicue_maxz | compact_adaptive_boosted | 4 | 4 | 87.09 | 85.91 | 2.60 | 99.17 | 0.9487 | 84.72 | 1.40 |
| traffic | multicue_maxz | reference_compact | 4 | 4 | 69.10 | 57.56 | 4.00 | 87.56 | 0.8735 | 51.89 | 1.80 |
| traffic | multicue_maxz | reference_forest | 4 | 4 | 87.02 | 86.65 | 3.40 | 99.75 | 0.9815 | 86.39 | 2.40 |
| traffic | multicue_maxz | reference_unlabeled | 4 | 4 | 87.15 | 86.04 | 2.00 | 99.35 | 0.9300 | 85.45 | 1.20 |
| traffic | robust_deviation | compact_three_cycle_float32 | 4 | 4 | 68.47 | 59.71 | 2.60 | 87.06 | 0.8481 | 48.18 | 2.00 |
| traffic | robust_deviation | compact_two_cycle_uint8 | 4 | 4 | 68.43 | 60.42 | 3.00 | 87.02 | 0.8515 | 47.60 | 2.00 |
| traffic | robust_deviation | compact_three_cycle_window | 4 | 4 | 66.62 | 59.65 | 3.20 | 87.65 | 0.9254 | 49.40 | 1.80 |
| traffic | robust_deviation | forest_small_pair | 4 | 4 | 86.22 | 85.80 | 3.00 | 98.54 | 0.9656 | 85.68 | 1.80 |
| traffic | robust_deviation | forest_full_donor | 4 | 4 | 86.63 | 86.31 | 3.60 | 99.23 | 0.9796 | 86.09 | 3.00 |
| traffic | robust_deviation | compact_adaptive | 4 | 4 | 86.87 | 85.47 | 2.00 | 98.96 | 0.9539 | 84.84 | 1.40 |
| traffic | robust_deviation | compact_adaptive_boosted | 4 | 4 | 86.96 | 85.75 | 2.20 | 99.17 | 0.9527 | 85.25 | 1.40 |

### [ciciomt_2024](../results/current/ciciomt_2024.json)

| Recipient | Calibration | Benign test | Positive test |
| --- | --- | --- | --- |
| 0 | 250 | 250 | 1270 |

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC | Stream cov | Stream FPR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 1 | 1 | 31.72 | 31.69 | 1.60 | 35.04 | 0.5582 | 31.69 | 2.00 |
| traffic | single_column | compact_two_cycle_uint8 | 1 | 1 | 31.57 | 31.55 | 1.60 | 35.43 | 0.5604 | 31.55 | 2.00 |
| traffic | single_column | compact_three_cycle_window | 1 | 1 | 21.27 | 21.25 | 3.60 | 26.46 | 0.5528 | 21.25 | 2.00 |
| traffic | single_column | forest_small_pair | 1 | 1 | 44.26 | 45.22 | 5.20 | 52.05 | 0.5680 | 26.71 | 2.40 |
| traffic | single_column | forest_full_donor | 1 | 1 | 26.64 | 27.03 | 6.40 | 31.89 | 0.5132 | 25.96 | 1.60 |
| traffic | single_column | compact_adaptive | 1 | 1 | 79.74 | 79.62 | 4.00 | 83.62 | 0.9829 | 79.74 | 2.40 |
| traffic | single_column | compact_adaptive_boosted | 1 | 1 | 79.61 | 79.74 | 5.60 | 84.02 | 0.9818 | 79.74 | 2.80 |
| traffic | benign_deviation | compact_three_cycle_float32 | 1 | 1 | 82.76 | 82.74 | 2.80 | 88.58 | 0.9352 | 78.00 | 2.00 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 1 | 1 | 82.68 | 82.66 | 2.80 | 88.58 | 0.9354 | 77.92 | 2.00 |
| traffic | benign_deviation | compact_three_cycle_window | 1 | 1 | 78.88 | 78.86 | 4.40 | 87.56 | 0.9302 | 74.13 | 2.00 |
| traffic | benign_deviation | forest_small_pair | 1 | 1 | 77.80 | 76.01 | 4.00 | 89.29 | 0.9846 | 72.95 | 2.40 |
| traffic | benign_deviation | forest_full_donor | 1 | 1 | 94.13 | 94.02 | 4.00 | 97.48 | 0.9933 | 93.30 | 1.20 |
| traffic | benign_deviation | compact_adaptive | 1 | 1 | 84.73 | 84.72 | 4.80 | 89.13 | 0.9871 | 80.42 | 2.40 |
| traffic | benign_deviation | compact_adaptive_boosted | 1 | 1 | 85.00 | 85.00 | 5.20 | 89.29 | 0.9881 | 83.24 | 2.40 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 1 | 1 | 82.84 | 82.81 | 2.80 | 88.58 | 0.9357 | 78.08 | 2.00 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 1 | 1 | 82.74 | 82.72 | 2.80 | 88.58 | 0.9357 | 77.98 | 2.00 |
| traffic | multicue_maxz | compact_three_cycle_window | 1 | 1 | 79.23 | 79.20 | 4.40 | 87.64 | 0.9303 | 74.47 | 2.00 |
| traffic | multicue_maxz | forest_small_pair | 1 | 1 | 80.69 | 74.35 | 4.00 | 87.80 | 0.9846 | 84.76 | 2.80 |
| traffic | multicue_maxz | forest_full_donor | 1 | 1 | 91.55 | 87.05 | 4.00 | 97.17 | 0.9939 | 87.47 | 0.00 |
| traffic | multicue_maxz | compact_adaptive | 1 | 1 | 84.85 | 84.81 | 4.80 | 89.13 | 0.9866 | 80.47 | 2.40 |
| traffic | multicue_maxz | compact_adaptive_boosted | 1 | 1 | 85.07 | 85.14 | 5.20 | 89.76 | 0.9882 | 83.30 | 2.40 |
| traffic | multicue_maxz | reference_compact | 1 | 1 | 82.83 | 82.81 | 2.80 | 88.58 | 0.9356 | 78.07 | 2.00 |
| traffic | multicue_maxz | reference_forest | 1 | 1 | 93.36 | 94.28 | 5.20 | 99.06 | 0.9937 | 88.84 | 2.00 |
| traffic | multicue_maxz | reference_unlabeled | 1 | 1 | 85.09 | 85.16 | 5.20 | 89.76 | 0.9880 | 83.28 | 2.40 |
| traffic | robust_deviation | compact_three_cycle_float32 | 1 | 1 | 82.81 | 82.79 | 2.80 | 88.58 | 0.9354 | 78.06 | 2.00 |
| traffic | robust_deviation | compact_two_cycle_uint8 | 1 | 1 | 82.70 | 82.67 | 2.80 | 88.58 | 0.9347 | 77.94 | 2.00 |
| traffic | robust_deviation | compact_three_cycle_window | 1 | 1 | 79.20 | 79.18 | 4.40 | 87.64 | 0.9302 | 74.45 | 2.00 |
| traffic | robust_deviation | forest_small_pair | 1 | 1 | 82.77 | 73.87 | 4.00 | 88.82 | 0.9862 | 82.15 | 2.40 |
| traffic | robust_deviation | forest_full_donor | 1 | 1 | 94.16 | 94.64 | 7.20 | 98.58 | 0.9926 | 87.79 | 1.20 |
| traffic | robust_deviation | compact_adaptive | 1 | 1 | 84.76 | 84.75 | 4.80 | 89.13 | 0.9870 | 80.44 | 2.40 |
| traffic | robust_deviation | compact_adaptive_boosted | 1 | 1 | 85.00 | 85.04 | 5.20 | 89.29 | 0.9881 | 83.24 | 2.40 |

### [ton_iot](../results/current/ton_iot.json)

| Recipient | Calibration | Benign test | Positive test |
| --- | --- | --- | --- |
| 0 | 303 | 304 | 1253 |
| 1 | 309 | 309 | 1242 |
| 2 | 329 | 329 | 1202 |
| 3 | 308 | 308 | 1184 |

Accepted host transfers and donor bytes are listed in single-column, benign-deviation, max-z and robust-deviation order. Each split has three sources per cue.

| Recipient | Accepted sources | Donor B |
| --- | --- | --- |
| 0 | 3, 3, 3, 3 | 909, 639, 729, 693 |
| 1 | 3, 3, 3, 3 | 909, 621, 801, 675 |
| 2 | 2, 3, 3, 3 | 855, 729, 729, 639 |
| 3 | 2, 3, 3, 3 | 873, 639, 747, 603 |

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC | Stream cov | Stream FPR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 4 | 4 | 45.03 | 45.92 | 2.97 | 67.02 | 0.8658 | 31.62 | 1.12 |
| traffic | single_column | compact_two_cycle_uint8 | 4 | 4 | 45.33 | 46.56 | 2.89 | 68.59 | 0.8662 | 32.26 | 1.04 |
| traffic | single_column | compact_three_cycle_window | 4 | 4 | 44.27 | 44.90 | 2.90 | 62.88 | 0.8583 | 30.76 | 1.12 |
| traffic | single_column | forest_small_pair | 4 | 4 | 44.47 | 45.14 | 2.90 | 64.06 | 0.6869 | 30.97 | 1.13 |
| traffic | single_column | forest_full_donor | 4 | 4 | 45.05 | 45.74 | 7.65 | 64.54 | 0.7215 | 45.35 | 2.31 |
| traffic | single_column | compact_adaptive | 4 | 4 | 64.10 | 83.33 | 10.62 | 98.38 | 0.9737 | 54.08 | 2.24 |
| traffic | single_column | compact_adaptive_boosted | 4 | 4 | 66.50 | 78.65 | 10.55 | 96.67 | 0.9733 | 51.15 | 2.16 |
| guarded_host | single_column | compact_three_cycle_float32 | 4 | 4 | 52.51 | 85.50 | 10.86 | 98.04 | 0.9693 | 51.82 | 2.32 |
| guarded_host | single_column | compact_two_cycle_uint8 | 4 | 4 | 54.35 | 84.23 | 11.02 | 97.76 | 0.9723 | 51.44 | 2.08 |
| guarded_host | single_column | compact_three_cycle_window | 4 | 4 | 52.68 | 83.13 | 10.22 | 97.56 | 0.9785 | 42.39 | 2.00 |
| guarded_host | single_column | forest_small_pair | 4 | 4 | 48.49 | 51.18 | 7.60 | 77.94 | 0.9655 | 31.74 | 1.51 |
| guarded_host | single_column | forest_full_donor | 4 | 4 | 45.27 | 67.69 | 10.87 | 90.56 | 0.9711 | 29.96 | 2.64 |
| guarded_host | single_column | compact_adaptive | 4 | 4 | 64.90 | 71.50 | 8.01 | 91.95 | 0.9752 | 56.76 | 2.15 |
| guarded_host | single_column | compact_adaptive_boosted | 4 | 4 | 67.61 | 72.79 | 7.54 | 92.05 | 0.9750 | 51.96 | 2.40 |
| traffic | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 48.39 | 83.10 | 10.47 | 97.60 | 0.9725 | 55.43 | 2.16 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 58.14 | 83.18 | 10.47 | 97.58 | 0.9767 | 57.38 | 2.16 |
| traffic | benign_deviation | compact_three_cycle_window | 4 | 4 | 30.41 | 75.65 | 9.75 | 95.62 | 0.9642 | 38.18 | 1.92 |
| traffic | benign_deviation | forest_small_pair | 4 | 4 | 26.98 | 56.52 | 9.68 | 80.59 | 0.9528 | 26.24 | 1.44 |
| traffic | benign_deviation | forest_full_donor | 4 | 4 | 25.89 | 89.01 | 11.03 | 98.39 | 0.9627 | 52.72 | 2.86 |
| traffic | benign_deviation | compact_adaptive | 4 | 4 | 57.35 | 80.97 | 9.67 | 97.48 | 0.9769 | 51.91 | 1.84 |
| traffic | benign_deviation | compact_adaptive_boosted | 4 | 4 | 59.42 | 80.97 | 9.75 | 97.48 | 0.9777 | 52.18 | 1.92 |
| guarded_host | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 30.44 | 82.64 | 10.47 | 97.56 | 0.9661 | 35.50 | 1.76 |
| guarded_host | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 30.42 | 82.62 | 10.39 | 97.54 | 0.9654 | 43.58 | 1.76 |
| guarded_host | benign_deviation | compact_three_cycle_window | 4 | 4 | 19.75 | 24.53 | 9.67 | 54.49 | 0.9519 | 18.33 | 1.60 |
| guarded_host | benign_deviation | forest_small_pair | 4 | 4 | 19.89 | 27.15 | 9.43 | 54.47 | 0.9471 | 21.06 | 1.67 |
| guarded_host | benign_deviation | forest_full_donor | 4 | 4 | 29.22 | 69.66 | 10.56 | 81.23 | 0.9626 | 36.20 | 2.94 |
| guarded_host | benign_deviation | compact_adaptive | 4 | 4 | 58.81 | 71.67 | 9.91 | 91.35 | 0.9782 | 58.43 | 2.32 |
| guarded_host | benign_deviation | compact_adaptive_boosted | 4 | 4 | 58.67 | 71.07 | 9.66 | 91.35 | 0.9799 | 57.76 | 2.08 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 62.79 | 80.93 | 9.49 | 96.83 | 0.9696 | 65.11 | 2.64 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 63.11 | 80.61 | 9.56 | 96.85 | 0.9697 | 65.52 | 2.56 |
| traffic | multicue_maxz | compact_three_cycle_window | 4 | 4 | 57.38 | 62.68 | 5.19 | 90.81 | 0.9601 | 47.22 | 2.57 |
| traffic | multicue_maxz | forest_small_pair | 4 | 4 | 54.09 | 48.94 | 4.35 | 74.56 | 0.9187 | 34.39 | 1.83 |
| traffic | multicue_maxz | forest_full_donor | 4 | 4 | 45.45 | 47.62 | 11.06 | 69.13 | 0.9377 | 46.15 | 3.20 |
| traffic | multicue_maxz | compact_adaptive | 4 | 4 | 64.79 | 81.17 | 9.43 | 97.43 | 0.9789 | 57.22 | 1.91 |
| traffic | multicue_maxz | compact_adaptive_boosted | 4 | 4 | 63.09 | 75.55 | 8.86 | 95.38 | 0.9792 | 57.94 | 2.00 |
| traffic | multicue_maxz | reference_compact | 4 | 4 | 68.06 | 86.73 | 10.65 | 98.81 | 0.9789 | 62.18 | 2.16 |
| traffic | multicue_maxz | reference_forest | 4 | 4 | 64.68 | 87.35 | 10.33 | 98.61 | 0.9724 | 65.05 | 2.33 |
| traffic | multicue_maxz | reference_unlabeled | 4 | 4 | 57.54 | 81.98 | 9.75 | 97.42 | 0.9472 | 54.64 | 2.08 |
| guarded_host | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 30.44 | 82.72 | 10.39 | 97.56 | 0.9661 | 43.33 | 1.92 |
| guarded_host | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 30.42 | 82.66 | 10.39 | 97.54 | 0.9654 | 43.59 | 1.84 |
| guarded_host | multicue_maxz | compact_three_cycle_window | 4 | 4 | 19.75 | 27.65 | 9.51 | 55.84 | 0.9582 | 21.45 | 1.60 |
| guarded_host | multicue_maxz | forest_small_pair | 4 | 4 | 18.76 | 30.15 | 9.66 | 57.47 | 0.9476 | 20.85 | 1.43 |
| guarded_host | multicue_maxz | forest_full_donor | 4 | 4 | 20.56 | 69.10 | 10.88 | 81.59 | 0.9636 | 33.95 | 3.02 |
| guarded_host | multicue_maxz | compact_adaptive | 4 | 4 | 61.42 | 67.04 | 9.28 | 86.41 | 0.9782 | 61.79 | 2.00 |
| guarded_host | multicue_maxz | compact_adaptive_boosted | 4 | 4 | 62.60 | 67.79 | 9.50 | 88.68 | 0.9780 | 62.34 | 2.00 |
| guarded_host | multicue_maxz | reference_compact | 4 | 4 | 58.18 | 83.43 | 10.63 | 97.60 | 0.9779 | 53.56 | 2.23 |
| guarded_host | multicue_maxz | reference_forest | 4 | 4 | 50.67 | 84.15 | 10.81 | 96.99 | 0.9689 | 37.58 | 1.85 |
| guarded_host | multicue_maxz | reference_adaptive | 4 | 4 | 54.87 | 82.14 | 10.08 | 97.52 | 0.9774 | 52.67 | 2.16 |
| traffic | robust_deviation | compact_three_cycle_float32 | 4 | 4 | 30.10 | 47.62 | 9.13 | 73.28 | 0.9629 | 37.76 | 1.44 |
| traffic | robust_deviation | compact_two_cycle_uint8 | 4 | 4 | 30.22 | 51.98 | 9.13 | 77.73 | 0.9628 | 31.03 | 1.52 |
| traffic | robust_deviation | compact_three_cycle_window | 4 | 4 | 30.13 | 37.50 | 9.28 | 63.64 | 0.9612 | 26.28 | 1.52 |
| traffic | robust_deviation | forest_small_pair | 4 | 4 | 27.92 | 33.41 | 9.35 | 60.30 | 0.9577 | 14.90 | 1.11 |
| traffic | robust_deviation | forest_full_donor | 4 | 4 | 28.08 | 37.48 | 8.63 | 64.57 | 0.9600 | 25.57 | 2.32 |
| traffic | robust_deviation | compact_adaptive | 4 | 4 | 57.31 | 80.00 | 9.43 | 97.38 | 0.9745 | 51.22 | 1.59 |
| traffic | robust_deviation | compact_adaptive_boosted | 4 | 4 | 59.54 | 81.00 | 9.84 | 97.48 | 0.9751 | 51.88 | 1.92 |
| guarded_host | robust_deviation | compact_three_cycle_float32 | 4 | 4 | 30.44 | 82.58 | 10.47 | 97.54 | 0.9661 | 35.51 | 1.84 |
| guarded_host | robust_deviation | compact_two_cycle_uint8 | 4 | 4 | 30.42 | 82.67 | 10.39 | 97.54 | 0.9655 | 43.59 | 1.84 |
| guarded_host | robust_deviation | compact_three_cycle_window | 4 | 4 | 19.75 | 24.56 | 9.51 | 54.61 | 0.9524 | 18.34 | 1.60 |
| guarded_host | robust_deviation | forest_small_pair | 4 | 4 | 19.89 | 29.28 | 9.58 | 57.09 | 0.9475 | 21.00 | 1.67 |
| guarded_host | robust_deviation | forest_full_donor | 4 | 4 | 28.75 | 69.14 | 10.16 | 81.10 | 0.9581 | 35.80 | 3.02 |
| guarded_host | robust_deviation | compact_adaptive | 4 | 4 | 60.28 | 59.83 | 8.94 | 73.99 | 0.9771 | 55.72 | 1.43 |
| guarded_host | robust_deviation | compact_adaptive_boosted | 4 | 4 | 62.14 | 70.75 | 9.18 | 89.79 | 0.9774 | 58.66 | 1.84 |

### [n_baiot](../results/current/n_baiot.json)

| Recipient | Calibration | Benign test | Positive test |
| --- | --- | --- | --- |
| 0 | 126 | 126 | 938 |
| 1 | 125 | 125 | 1000 |
| 2 | 125 | 125 | 900 |
| 3 | 125 | 125 | 1000 |

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC | Stream cov | Stream FPR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 4 | 4 | 31.37 | 10.48 | 0.40 | 10.81 | 0.9173 | 21.80 | 2.00 |
| traffic | single_column | compact_two_cycle_uint8 | 4 | 4 | 31.43 | 11.05 | 0.60 | 11.41 | 0.9114 | 21.80 | 2.40 |
| traffic | single_column | compact_three_cycle_window | 4 | 4 | 13.76 | 10.21 | 1.40 | 10.54 | 0.8909 | 11.19 | 2.00 |
| traffic | single_column | forest_small_pair | 4 | 4 | 87.92 | 81.15 | 9.20 | 83.92 | 0.9784 | 85.75 | 4.40 |
| traffic | single_column | forest_full_donor | 4 | 4 | 78.26 | 78.24 | 9.60 | 81.38 | 0.9567 | 77.58 | 3.60 |
| traffic | single_column | compact_adaptive | 4 | 4 | 96.52 | 87.30 | 9.20 | 88.79 | 0.9973 | 90.13 | 1.60 |
| traffic | single_column | compact_adaptive_boosted | 4 | 4 | 95.89 | 87.31 | 9.40 | 88.79 | 0.9967 | 89.59 | 1.80 |
| traffic | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 49.19 | 0.84 | 0.20 | 0.97 | 0.9502 | 34.98 | 1.40 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 45.23 | 1.05 | 0.20 | 1.10 | 0.9464 | 34.34 | 1.40 |
| traffic | benign_deviation | compact_three_cycle_window | 4 | 4 | 49.12 | 5.20 | 0.20 | 5.63 | 0.9202 | 36.01 | 1.20 |
| traffic | benign_deviation | forest_small_pair | 4 | 4 | 99.49 | 90.22 | 10.00 | 90.77 | 0.9979 | 93.86 | 2.60 |
| traffic | benign_deviation | forest_full_donor | 4 | 4 | 90.08 | 89.83 | 10.60 | 90.61 | 0.9647 | 89.82 | 3.40 |
| traffic | benign_deviation | compact_adaptive | 4 | 4 | 96.92 | 90.10 | 2.00 | 90.67 | 0.9988 | 90.13 | 1.20 |
| traffic | benign_deviation | compact_adaptive_boosted | 4 | 4 | 96.92 | 90.10 | 2.00 | 90.67 | 0.9987 | 90.13 | 1.20 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 65.20 | 0.31 | 0.00 | 2.08 | 0.9894 | 50.13 | 1.20 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 61.95 | 0.29 | 0.00 | 2.03 | 0.9890 | 50.05 | 1.20 |
| traffic | multicue_maxz | compact_three_cycle_window | 4 | 4 | 55.41 | 0.04 | 0.00 | 0.53 | 0.9893 | 35.80 | 1.20 |
| traffic | multicue_maxz | forest_small_pair | 4 | 4 | 99.90 | 86.27 | 0.20 | 87.58 | 0.9998 | 99.24 | 1.20 |
| traffic | multicue_maxz | forest_full_donor | 4 | 4 | 94.40 | 94.32 | 10.20 | 94.50 | 0.9992 | 94.40 | 2.20 |
| traffic | multicue_maxz | compact_adaptive | 4 | 4 | 97.07 | 90.22 | 1.40 | 90.72 | 0.9993 | 95.83 | 0.80 |
| traffic | multicue_maxz | compact_adaptive_boosted | 4 | 4 | 97.10 | 90.21 | 1.20 | 90.72 | 0.9992 | 95.96 | 0.80 |
| traffic | multicue_maxz | reference_compact | 4 | 4 | 61.43 | 0.30 | 0.00 | 2.08 | 0.9887 | 48.44 | 1.20 |
| traffic | multicue_maxz | reference_forest | 4 | 4 | 99.98 | 99.60 | 11.00 | 99.92 | 1.0000 | 99.97 | 1.80 |
| traffic | multicue_maxz | reference_unlabeled | 4 | 4 | 97.11 | 90.26 | 1.60 | 90.72 | 0.9977 | 95.85 | 0.80 |
| traffic | robust_deviation | compact_three_cycle_float32 | 4 | 4 | 48.32 | 0.80 | 0.00 | 1.03 | 0.9435 | 31.82 | 0.80 |
| traffic | robust_deviation | compact_two_cycle_uint8 | 4 | 4 | 48.28 | 0.80 | 0.00 | 1.03 | 0.9431 | 31.81 | 0.80 |
| traffic | robust_deviation | compact_three_cycle_window | 4 | 4 | 40.08 | 0.79 | 0.00 | 0.97 | 0.8879 | 24.92 | 1.79 |
| traffic | robust_deviation | forest_small_pair | 4 | 4 | 63.38 | 57.19 | 9.80 | 60.41 | 0.9175 | 53.09 | 2.00 |
| traffic | robust_deviation | forest_full_donor | 4 | 4 | 48.37 | 17.46 | 1.20 | 21.18 | 0.9164 | 44.37 | 0.80 |
| traffic | robust_deviation | compact_adaptive | 4 | 4 | 94.12 | 90.13 | 2.20 | 90.72 | 0.9966 | 93.98 | 1.60 |
| traffic | robust_deviation | compact_adaptive_boosted | 4 | 4 | 94.10 | 90.22 | 1.60 | 90.72 | 0.9661 | 93.98 | 1.20 |

### [gotham_2025](../results/current/gotham_2025.json)

| Recipient | Calibration | Benign test | Positive test |
| --- | --- | --- | --- |
| 0 | 128 | 128 | 1600 |
| 1 | 132 | 132 | 2400 |
| 2 | 126 | 126 | 2400 |
| 3 | 135 | 135 | 1600 |

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC | Stream cov | Stream FPR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 4 | 4 | 2.13 | 0.00 | 0.00 | 0.00 | 0.3346 | 0.00 | 0.00 |
| traffic | single_column | compact_two_cycle_uint8 | 4 | 4 | 2.13 | 0.00 | 0.00 | 0.00 | 0.3761 | 0.00 | 0.00 |
| traffic | single_column | compact_three_cycle_window | 4 | 4 | 8.34 | 6.21 | 0.00 | 7.74 | 0.3382 | 6.21 | 0.00 |
| traffic | single_column | forest_small_pair | 4 | 4 | 29.75 | 16.18 | 0.20 | 22.84 | 0.4066 | 16.18 | 0.40 |
| traffic | single_column | forest_full_donor | 4 | 4 | 27.91 | 23.48 | 0.00 | 27.17 | 0.4249 | 24.32 | 0.38 |
| traffic | single_column | compact_adaptive | 4 | 4 | 26.85 | 26.85 | 0.79 | 30.67 | 0.6506 | 26.85 | 0.20 |
| traffic | single_column | compact_adaptive_boosted | 4 | 4 | 26.16 | 26.16 | 0.79 | 30.67 | 0.6477 | 26.15 | 0.20 |
| traffic | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 21.33 | 18.49 | 0.00 | 18.95 | 0.7490 | 18.49 | 0.00 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 21.33 | 18.49 | 0.00 | 18.95 | 0.7513 | 18.49 | 0.00 |
| traffic | benign_deviation | compact_three_cycle_window | 4 | 4 | 21.33 | 18.49 | 0.00 | 18.95 | 0.7459 | 18.49 | 0.00 |
| traffic | benign_deviation | forest_small_pair | 4 | 4 | 22.63 | 23.77 | 1.89 | 28.81 | 0.7939 | 22.49 | 0.38 |
| traffic | benign_deviation | forest_full_donor | 4 | 4 | 58.15 | 61.66 | 2.48 | 61.67 | 0.8620 | 50.83 | 0.76 |
| traffic | benign_deviation | compact_adaptive | 4 | 4 | 55.89 | 55.48 | 0.00 | 71.33 | 0.8492 | 55.48 | 0.00 |
| traffic | benign_deviation | compact_adaptive_boosted | 4 | 4 | 65.44 | 65.03 | 0.00 | 71.56 | 0.8664 | 65.03 | 0.00 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 27.55 | 24.70 | 0.00 | 26.69 | 0.7519 | 24.70 | 0.00 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 27.81 | 24.70 | 0.00 | 26.69 | 0.7700 | 24.70 | 0.00 |
| traffic | multicue_maxz | compact_three_cycle_window | 4 | 4 | 21.33 | 18.49 | 0.00 | 18.95 | 0.7459 | 18.49 | 0.00 |
| traffic | multicue_maxz | forest_small_pair | 4 | 4 | 27.50 | 27.05 | 0.00 | 31.45 | 0.8369 | 27.05 | 0.00 |
| traffic | multicue_maxz | forest_full_donor | 4 | 4 | 57.11 | 60.12 | 2.68 | 64.50 | 0.8598 | 52.55 | 0.76 |
| traffic | multicue_maxz | compact_adaptive | 4 | 4 | 59.70 | 59.96 | 1.89 | 75.39 | 0.8350 | 59.53 | 0.38 |
| traffic | multicue_maxz | compact_adaptive_boosted | 4 | 4 | 67.83 | 67.92 | 1.89 | 75.11 | 0.8573 | 67.66 | 0.38 |
| traffic | multicue_maxz | reference_compact | 4 | 4 | 36.87 | 36.37 | 1.89 | 40.30 | 0.7856 | 31.48 | 0.38 |
| traffic | multicue_maxz | reference_forest | 4 | 4 | 78.86 | 79.22 | 2.48 | 81.25 | 0.9350 | 78.26 | 0.77 |
| traffic | multicue_maxz | reference_unlabeled | 4 | 4 | 68.15 | 68.24 | 1.89 | 75.42 | 0.8793 | 67.98 | 0.38 |
| traffic | robust_deviation | compact_three_cycle_float32 | 4 | 4 | 42.78 | 43.06 | 2.48 | 44.29 | 0.7389 | 26.08 | 0.57 |
| traffic | robust_deviation | compact_two_cycle_uint8 | 4 | 4 | 42.77 | 43.06 | 2.48 | 44.29 | 0.7391 | 26.08 | 0.57 |
| traffic | robust_deviation | compact_three_cycle_window | 4 | 4 | 27.15 | 24.30 | 0.00 | 26.69 | 0.7343 | 24.30 | 0.00 |
| traffic | robust_deviation | forest_small_pair | 4 | 4 | 49.80 | 51.53 | 2.48 | 54.73 | 0.8041 | 33.84 | 1.15 |
| traffic | robust_deviation | forest_full_donor | 4 | 4 | 56.36 | 53.62 | 2.29 | 54.74 | 0.8098 | 53.55 | 0.59 |
| traffic | robust_deviation | compact_adaptive | 4 | 4 | 61.76 | 62.62 | 1.89 | 68.88 | 0.8352 | 61.67 | 0.38 |
| traffic | robust_deviation | compact_adaptive_boosted | 4 | 4 | 69.49 | 70.40 | 1.89 | 76.77 | 0.8444 | 69.39 | 0.38 |

### [edge_iiotset](../results/current/edge_iiotset.json)

| Recipient | Calibration | Benign test | Positive test |
| --- | --- | --- | --- |
| 0 | 125 | 125 | 1172 |
| 1 | 125 | 125 | 1172 |
| 2 | 125 | 125 | 1172 |
| 3 | 125 | 125 | 1172 |

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC | Stream cov | Stream FPR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 4 | 4 | 0.00 | 0.00 | 0.00 | 0.00 | 0.5723 | 0.00 | 0.00 |
| traffic | single_column | compact_two_cycle_uint8 | 4 | 4 | 0.00 | 0.00 | 0.00 | 0.00 | 0.5877 | 0.00 | 0.00 |
| traffic | single_column | compact_three_cycle_window | 4 | 4 | 0.00 | 0.00 | 0.00 | 0.00 | 0.5280 | 0.00 | 0.00 |
| traffic | single_column | forest_small_pair | 4 | 4 | 0.00 | 0.00 | 1.60 | 0.04 | 0.6266 | 0.00 | 1.80 |
| traffic | single_column | forest_full_donor | 4 | 4 | 0.00 | 0.00 | 1.20 | 0.04 | 0.5741 | 0.00 | 1.40 |
| traffic | single_column | compact_adaptive | 4 | 4 | 0.00 | 0.00 | 0.00 | 0.00 | 0.8754 | 0.00 | 0.00 |
| traffic | single_column | compact_adaptive_boosted | 4 | 4 | 0.00 | 0.00 | 0.00 | 0.00 | 0.8711 | 0.00 | 0.00 |
| traffic | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 4.32 | 4.32 | 0.00 | 4.56 | 0.8113 | 4.32 | 0.00 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 8.63 | 8.63 | 0.00 | 9.17 | 0.8109 | 8.63 | 0.00 |
| traffic | benign_deviation | compact_three_cycle_window | 4 | 4 | 17.38 | 17.38 | 0.00 | 18.32 | 0.8560 | 17.38 | 0.00 |
| traffic | benign_deviation | forest_small_pair | 4 | 4 | 12.84 | 12.85 | 1.40 | 14.04 | 0.8983 | 12.85 | 0.40 |
| traffic | benign_deviation | forest_full_donor | 4 | 4 | 8.15 | 0.00 | 0.00 | 0.00 | 0.9235 | 0.00 | 0.00 |
| traffic | benign_deviation | compact_adaptive | 4 | 4 | 97.98 | 56.03 | 0.00 | 79.33 | 0.9924 | 69.20 | 0.60 |
| traffic | benign_deviation | compact_adaptive_boosted | 4 | 4 | 97.51 | 53.55 | 0.00 | 78.80 | 0.9911 | 66.09 | 0.60 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 61.85 | 41.27 | 0.80 | 55.31 | 0.8684 | 48.83 | 1.40 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 65.12 | 42.08 | 0.80 | 55.70 | 0.8693 | 49.79 | 1.40 |
| traffic | multicue_maxz | compact_three_cycle_window | 4 | 4 | 54.35 | 34.36 | 0.80 | 41.64 | 0.9068 | 43.25 | 1.40 |
| traffic | multicue_maxz | forest_small_pair | 4 | 4 | 42.39 | 33.17 | 0.20 | 40.74 | 0.9395 | 33.22 | 0.40 |
| traffic | multicue_maxz | forest_full_donor | 4 | 4 | 77.66 | 34.36 | 2.60 | 57.55 | 0.9878 | 32.84 | 1.00 |
| traffic | multicue_maxz | compact_adaptive | 4 | 4 | 97.59 | 54.21 | 0.00 | 76.77 | 0.9927 | 71.42 | 0.60 |
| traffic | multicue_maxz | compact_adaptive_boosted | 4 | 4 | 97.43 | 56.32 | 0.00 | 79.59 | 0.9911 | 68.19 | 0.60 |
| traffic | multicue_maxz | reference_compact | 4 | 4 | 70.99 | 51.74 | 1.40 | 71.33 | 0.9041 | 55.82 | 0.80 |
| traffic | multicue_maxz | reference_forest | 4 | 4 | 99.89 | 75.08 | 1.20 | 85.58 | 0.9991 | 80.68 | 1.20 |
| traffic | multicue_maxz | reference_unlabeled | 4 | 4 | 97.77 | 65.32 | 0.00 | 87.73 | 0.9922 | 74.97 | 0.60 |
| traffic | robust_deviation | compact_three_cycle_float32 | 4 | 4 | 8.64 | 8.64 | 0.00 | 9.15 | 0.8165 | 8.64 | 0.00 |
| traffic | robust_deviation | compact_two_cycle_uint8 | 4 | 4 | 12.95 | 12.95 | 0.00 | 13.74 | 0.8063 | 12.95 | 0.00 |
| traffic | robust_deviation | compact_three_cycle_window | 4 | 4 | 17.49 | 17.49 | 0.00 | 18.32 | 0.8385 | 17.49 | 0.00 |
| traffic | robust_deviation | forest_small_pair | 4 | 4 | 13.66 | 13.66 | 0.00 | 16.04 | 0.8718 | 13.66 | 0.00 |
| traffic | robust_deviation | forest_full_donor | 4 | 4 | 29.46 | 0.00 | 0.00 | 0.00 | 0.9403 | 0.00 | 0.00 |
| traffic | robust_deviation | compact_adaptive | 4 | 4 | 91.88 | 58.77 | 0.00 | 81.72 | 0.9866 | 60.85 | 0.60 |
| traffic | robust_deviation | compact_adaptive_boosted | 4 | 4 | 96.44 | 58.75 | 0.00 | 81.72 | 0.9890 | 63.59 | 0.60 |

### [hitl_iot](../results/current/hitl_iot.json)

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC | Stream cov | Stream FPR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | single_column | compact_two_cycle_uint8 | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | single_column | compact_three_cycle_window | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | single_column | forest_small_pair | 4 | 4 | 4.99 | 3.69 | 3.59 | 3.69 | 0.4948 | 1.60 | 1.98 |
| traffic | single_column | forest_full_donor | 4 | 4 | 3.89 | 0.00 | 0.00 | 0.00 | 0.5113 | 0.00 | 0.00 |
| traffic | single_column | compact_adaptive | 4 | 4 | 49.99 | 48.45 | 3.57 | 48.45 | 0.7527 | 45.76 | 1.76 |
| traffic | single_column | compact_adaptive_boosted | 4 | 4 | 49.59 | 48.93 | 3.94 | 48.93 | 0.7545 | 46.31 | 1.70 |
| traffic | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | benign_deviation | compact_three_cycle_window | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | benign_deviation | forest_small_pair | 4 | 4 | 90.71 | 89.72 | 3.91 | 89.72 | 0.9629 | 78.22 | 1.95 |
| traffic | benign_deviation | forest_full_donor | 4 | 4 | 87.40 | 84.88 | 3.88 | 84.88 | 0.9476 | 74.19 | 1.91 |
| traffic | benign_deviation | compact_adaptive | 4 | 4 | 83.00 | 82.03 | 4.09 | 82.03 | 0.9496 | 77.62 | 2.01 |
| traffic | benign_deviation | compact_adaptive_boosted | 4 | 4 | 82.97 | 82.03 | 3.98 | 82.03 | 0.9503 | 77.63 | 2.03 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | multicue_maxz | compact_three_cycle_window | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | multicue_maxz | forest_small_pair | 4 | 4 | 90.62 | 90.19 | 4.01 | 90.19 | 0.9625 | 82.79 | 1.85 |
| traffic | multicue_maxz | forest_full_donor | 4 | 4 | 89.44 | 87.73 | 3.70 | 87.73 | 0.9532 | 76.99 | 1.87 |
| traffic | multicue_maxz | compact_adaptive | 4 | 4 | 84.00 | 82.74 | 3.88 | 82.74 | 0.9520 | 78.17 | 1.95 |
| traffic | multicue_maxz | compact_adaptive_boosted | 4 | 4 | 84.08 | 82.69 | 3.95 | 82.69 | 0.9525 | 78.37 | 2.03 |
| traffic | multicue_maxz | reference_compact | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | multicue_maxz | reference_forest | 4 | 4 | 86.94 | 86.70 | 4.32 | 86.70 | 0.9613 | 79.41 | 1.90 |
| traffic | multicue_maxz | reference_unlabeled | 4 | 4 | 82.35 | 81.31 | 4.14 | 81.31 | 0.9341 | 76.38 | 2.04 |
| traffic | robust_deviation | compact_three_cycle_float32 | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | robust_deviation | compact_two_cycle_uint8 | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | robust_deviation | compact_three_cycle_window | 4 | 4 | 5.00 | 0.00 | 0.00 | 0.00 | 0.5000 | 0.00 | 0.00 |
| traffic | robust_deviation | forest_small_pair | 4 | 4 | 76.73 | 73.39 | 3.75 | 73.39 | 0.9251 | 61.30 | 1.84 |
| traffic | robust_deviation | forest_full_donor | 4 | 4 | 60.04 | 56.91 | 4.12 | 56.91 | 0.8994 | 29.83 | 1.69 |
| traffic | robust_deviation | compact_adaptive | 4 | 4 | 78.09 | 77.16 | 3.88 | 77.16 | 0.9311 | 71.65 | 1.98 |
| traffic | robust_deviation | compact_adaptive_boosted | 4 | 4 | 78.97 | 78.21 | 3.92 | 78.21 | 0.9322 | 72.62 | 1.88 |

### [cic_iot_diad_2024](../results/current/cic_iot_diad_2024.json)

| Recipient | Calibration | Benign test | Positive test |
| --- | --- | --- | --- |
| 0 | 126 | 126 | 1637 |
| 1 | 126 | 126 | 1637 |
| 2 | 126 | 126 | 1637 |
| 3 | 126 | 126 | 1637 |

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC | Stream cov | Stream FPR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 4 | 4 | 13.77 | 3.77 | 0.00 | 4.83 | 0.5778 | 6.57 | 0.40 |
| traffic | single_column | compact_two_cycle_uint8 | 4 | 4 | 13.77 | 3.77 | 0.00 | 4.83 | 0.5765 | 6.57 | 0.40 |
| traffic | single_column | compact_three_cycle_window | 4 | 4 | 2.42 | 0.00 | 0.00 | 0.00 | 0.5527 | 0.52 | 0.00 |
| traffic | single_column | forest_small_pair | 4 | 4 | 6.52 | 6.21 | 1.39 | 11.07 | 0.5322 | 6.08 | 0.99 |
| traffic | single_column | forest_full_donor | 4 | 4 | 7.27 | 1.13 | 5.95 | 3.83 | 0.4220 | 5.34 | 1.39 |
| traffic | single_column | compact_adaptive | 4 | 4 | 15.20 | 3.85 | 0.40 | 15.13 | 0.7368 | 4.37 | 0.40 |
| traffic | single_column | compact_adaptive_boosted | 4 | 4 | 15.30 | 3.96 | 0.79 | 16.80 | 0.7279 | 3.96 | 0.79 |
| traffic | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 17.73 | 11.18 | 0.60 | 20.46 | 0.7241 | 12.98 | 0.60 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 21.07 | 11.62 | 0.60 | 21.21 | 0.7234 | 13.46 | 0.99 |
| traffic | benign_deviation | compact_three_cycle_window | 4 | 4 | 8.25 | 7.18 | 0.60 | 21.17 | 0.6756 | 7.16 | 0.79 |
| traffic | benign_deviation | forest_small_pair | 4 | 4 | 9.87 | 6.92 | 1.79 | 13.06 | 0.6781 | 6.79 | 1.39 |
| traffic | benign_deviation | forest_full_donor | 4 | 4 | 17.89 | 15.16 | 1.59 | 32.57 | 0.6952 | 13.85 | 1.98 |
| traffic | benign_deviation | compact_adaptive | 4 | 4 | 13.83 | 6.04 | 0.40 | 14.91 | 0.6879 | 6.04 | 0.40 |
| traffic | benign_deviation | compact_adaptive_boosted | 4 | 4 | 13.58 | 6.02 | 0.40 | 14.72 | 0.6761 | 6.02 | 0.40 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 15.08 | 3.85 | 0.00 | 5.24 | 0.7566 | 6.65 | 0.40 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 15.17 | 3.85 | 0.00 | 5.24 | 0.7569 | 6.65 | 0.40 |
| traffic | multicue_maxz | compact_three_cycle_window | 4 | 4 | 16.76 | 8.52 | 0.00 | 14.45 | 0.7558 | 10.35 | 0.40 |
| traffic | multicue_maxz | forest_small_pair | 4 | 4 | 11.67 | 9.39 | 1.39 | 18.01 | 0.7736 | 8.85 | 0.60 |
| traffic | multicue_maxz | forest_full_donor | 4 | 4 | 30.63 | 21.96 | 2.18 | 51.24 | 0.8324 | 21.59 | 1.98 |
| traffic | multicue_maxz | compact_adaptive | 4 | 4 | 8.13 | 2.04 | 0.99 | 5.93 | 0.7651 | 2.03 | 0.40 |
| traffic | multicue_maxz | compact_adaptive_boosted | 4 | 4 | 9.43 | 3.60 | 1.19 | 9.50 | 0.7656 | 3.60 | 0.60 |
| traffic | robust_deviation | compact_three_cycle_float32 | 4 | 4 | 13.66 | 3.78 | 0.00 | 4.95 | 0.7397 | 6.58 | 0.40 |
| traffic | robust_deviation | compact_two_cycle_uint8 | 4 | 4 | 13.72 | 3.85 | 0.00 | 5.25 | 0.7371 | 6.65 | 0.40 |
| traffic | robust_deviation | compact_three_cycle_window | 4 | 4 | 13.72 | 3.85 | 0.00 | 5.18 | 0.7467 | 6.64 | 0.40 |
| traffic | robust_deviation | forest_small_pair | 4 | 4 | 22.99 | 17.10 | 1.19 | 25.43 | 0.7607 | 16.68 | 0.60 |
| traffic | robust_deviation | forest_full_donor | 4 | 4 | 31.79 | 30.12 | 2.78 | 45.39 | 0.8014 | 29.40 | 2.18 |
| traffic | robust_deviation | compact_adaptive | 4 | 4 | 8.28 | 0.06 | 0.00 | 0.11 | 0.7356 | 0.06 | 0.00 |
| traffic | robust_deviation | compact_adaptive_boosted | 4 | 4 | 9.52 | 1.30 | 0.00 | 2.37 | 0.7352 | 1.30 | 0.00 |

## Development comparison grid

The full grid retains every variant, including poor outcomes. These are descriptive comparisons across supported rotations. Use the matched column for retrospective ranking comparisons and the strict column for fixed-threshold behavior. AUC measures ranking over all thresholds. High AUC alone does not ensure good coverage at the chosen operating point. See the [complete table](../results/variant_means.csv) for average precision, marginal results and other endpoints.

### Compact

Exposure with one donor is competitive. The second donor adds little here.

| Variant | Matched | Strict | FPR | Strict any-hit | AUC |
| --- | --- | --- | --- | --- | --- |
| donor_exposure_1 | 90.31 | 86.44 | 1.25 | 98.15 | 0.9497 |
| donor_exposure_2 | 90.25 | 86.13 | 1.25 | 97.97 | 0.9494 |
| local_host_exposure_0 | 89.74 | 84.81 | 1.21 | 97.38 | 0.9495 |
| donor_window_1 | 89.35 | 84.25 | 1.33 | 97.63 | 0.9650 |
| donor_vote_1 | 90.20 | 85.97 | 1.25 | 98.03 | 0.9512 |
| above_mean_exposure_0 | 87.89 | 82.37 | 1.42 | 96.45 | 0.9477 |
| two_means_exposure_0 | 87.56 | 80.97 | 1.47 | 96.25 | 0.9473 |
| above_median_exposure_0 | 78.20 | 68.18 | 0.93 | 94.11 | 0.9451 |
| privileged_teacher_exposure_0 | 88.19 | 82.41 | 1.27 | 96.66 | 0.9497 |
| traffic_teacher_exposure_0 | 87.42 | 80.95 | 1.46 | 96.36 | 0.9470 |
| binary_kmeans_exposure_0 | 83.27 | 62.60 | 1.12 | 92.65 | 0.9446 |
| continuous_kmeans_exposure_0 | 86.18 | 77.91 | 1.31 | 96.02 | 0.9458 |

### Forests

Some pooled forests approach the compact detector at the strict operating point.

| Variant | Matched | Strict | FPR | Strict any-hit | AUC |
| --- | --- | --- | --- | --- | --- |
| rank_individual | 86.23 | 76.53 | 1.27 | 95.45 | 0.9690 |
| rank_fed | 86.93 | 74.31 | 1.06 | 95.12 | 0.9746 |
| rank_personal | 87.32 | 76.25 | 1.13 | 95.23 | 0.9748 |
| rank_all48 | 88.02 | 78.61 | 0.97 | 95.25 | 0.9767 |
| cue_individual | 85.50 | 77.06 | 1.27 | 95.86 | 0.9706 |
| cue_fed | 88.60 | 79.55 | 1.30 | 96.11 | 0.9778 |
| cue_personal | 88.68 | 79.26 | 1.03 | 96.17 | 0.9775 |
| cue_all48 | 89.32 | 82.27 | 0.75 | 95.74 | 0.9801 |
| local_individual | 86.77 | 77.79 | 0.98 | 95.62 | 0.9747 |
| local_fed | 90.69 | 83.86 | 1.08 | 97.32 | 0.9764 |
| local_personal | 90.63 | 84.04 | 0.99 | 97.27 | 0.9768 |
| local_all48 | 90.78 | 85.05 | 0.71 | 97.18 | 0.9788 |
| peer_individual | 88.51 | 79.19 | 1.06 | 96.13 | 0.9755 |
| peer_fed | 90.67 | 83.92 | 1.03 | 97.13 | 0.9763 |
| peer_personal | 90.65 | 84.06 | 1.17 | 97.06 | 0.9771 |
| peer_all48 | 90.96 | 85.87 | 0.93 | 97.58 | 0.9789 |
| one_individual | 88.20 | 79.08 | 1.05 | 96.13 | 0.9758 |
| one_fed | 90.74 | 84.11 | 1.02 | 97.42 | 0.9760 |
| one_personal | 90.69 | 85.13 | 1.19 | 97.35 | 0.9766 |
| one_all48 | 90.86 | 85.78 | 0.77 | 97.30 | 0.9789 |
| distill_individual | 85.68 | 73.94 | 1.06 | 94.60 | 0.9736 |
| distill_fed | 90.17 | 79.10 | 0.90 | 96.54 | 0.9791 |
| distill_personal | 90.16 | 78.86 | 0.96 | 96.17 | 0.9797 |
| distill_all48 | 90.76 | 82.94 | 0.65 | 96.75 | 0.9811 |
| intersect_individual | 85.53 | 75.63 | 1.13 | 95.14 | 0.9718 |
| intersect_fed | 90.12 | 78.41 | 1.43 | 95.42 | 0.9742 |
| intersect_personal | 90.03 | 80.80 | 1.34 | 96.16 | 0.9745 |
| intersect_all48 | 90.63 | 84.25 | 1.08 | 96.81 | 0.9762 |
| soft_individual | 85.79 | 73.44 | 0.86 | 93.91 | 0.9730 |
| soft_fed | 90.30 | 79.20 | 0.59 | 96.08 | 0.9760 |
| soft_personal | 90.35 | 79.88 | 0.70 | 96.42 | 0.9763 |
| soft_all48 | 90.64 | 81.60 | 0.64 | 96.93 | 0.9775 |
| localsoft_individual | 85.31 | 77.73 | 1.20 | 95.73 | 0.9720 |
| localsoft_fed | 90.23 | 82.67 | 1.29 | 96.93 | 0.9757 |
| localsoft_personal | 90.02 | 82.38 | 1.08 | 96.90 | 0.9765 |
| localsoft_all48 | 90.60 | 84.49 | 1.07 | 96.88 | 0.9780 |

### Budget

The small paired forest gives a useful size-constrained comparator.

| Variant | Matched | Strict | FPR | Strict any-hit | AUC |
| --- | --- | --- | --- | --- | --- |
| local_17 | 86.78 | 76.87 | 1.21 | 96.26 | 0.9577 |
| donor_17 | 86.73 | 77.15 | 1.25 | 96.24 | 0.9592 |
| cue_17 | 84.30 | 72.29 | 1.12 | 94.70 | 0.9528 |
| pair_17 | 88.32 | 81.47 | 1.09 | 97.06 | 0.9605 |
| peer_17 | 86.71 | 76.55 | 1.31 | 95.66 | 0.9601 |
| donor_None | 90.74 | 84.11 | 1.02 | 97.42 | 0.9760 |

### Federated

Compare training objectives and information access before interpreting differences.

| Variant | Matched | Strict | FPR | Strict any-hit | AUC |
| --- | --- | --- | --- | --- | --- |
| avg_rank | 77.22 | 63.63 | 1.12 | 92.46 | 0.9699 |
| avg_cue | 86.07 | 78.90 | 1.28 | 95.39 | 0.9769 |
| avg_hybrid | 83.31 | 73.86 | 1.45 | 94.53 | 0.9752 |
| avg_local | 88.10 | 82.20 | 1.33 | 96.81 | 0.9760 |
| avg_peer | 88.34 | 82.52 | 1.44 | 96.93 | 0.9756 |
| avg_distill | 86.69 | 79.36 | 1.45 | 96.40 | 0.9782 |
| ridge_rank | 76.84 | 64.30 | 1.41 | 90.07 | 0.9642 |
| ridge_cue | 86.49 | 79.92 | 1.10 | 95.25 | 0.9637 |
| ridge_hybrid | 83.82 | 76.78 | 1.20 | 94.94 | 0.9655 |
| ridge_local | 89.53 | 83.82 | 1.51 | 96.77 | 0.9704 |
| ridge_peer | 89.68 | 83.81 | 1.33 | 96.66 | 0.9702 |
| ridge_distill | 88.22 | 80.87 | 1.00 | 96.16 | 0.9694 |
| localfit_rank | 82.75 | 66.45 | 1.16 | 93.10 | 0.9707 |
| localfit_cue | 86.38 | 79.38 | 1.15 | 95.11 | 0.9716 |
| localfit_hybrid | 86.03 | 77.83 | 1.17 | 95.19 | 0.9727 |
| localfit_local | 86.86 | 80.48 | 1.46 | 95.92 | 0.9751 |
| localfit_peer | 88.45 | 81.30 | 1.36 | 96.37 | 0.9754 |
| localfit_distill | 85.14 | 78.28 | 1.24 | 95.28 | 0.9731 |
| private_rank | 80.15 | 68.83 | 1.11 | 92.95 | 0.9664 |
| private_cue | 87.14 | 80.38 | 1.22 | 95.38 | 0.9673 |
| private_hybrid | 85.09 | 78.06 | 1.15 | 94.93 | 0.9684 |
| private_local | 89.53 | 84.30 | 1.44 | 96.64 | 0.9724 |
| private_peer | 89.83 | 84.84 | 1.49 | 96.82 | 0.9718 |
| private_distill | 88.07 | 81.15 | 1.36 | 96.13 | 0.9723 |
| privateavg_rank | 80.09 | 65.26 | 1.13 | 93.21 | 0.9702 |
| privateavg_cue | 86.49 | 78.96 | 1.22 | 95.43 | 0.9755 |
| privateavg_hybrid | 84.62 | 75.56 | 1.16 | 94.87 | 0.9746 |
| privateavg_local | 88.59 | 81.99 | 1.37 | 96.43 | 0.9758 |
| privateavg_peer | 88.87 | 82.58 | 1.40 | 96.58 | 0.9754 |
| privateavg_distill | 86.94 | 78.76 | 1.24 | 95.75 | 0.9764 |
| adapt_rank | 78.71 | 66.98 | 1.07 | 92.42 | 0.9800 |
| adapt_cue | 87.75 | 82.19 | 1.23 | 95.83 | 0.9801 |
| adapt_hybrid | 85.29 | 79.16 | 1.12 | 95.09 | 0.9825 |

### Subsets

The dependence on which sources participate limits claims about federation size.

| Variant | Matched | Strict | FPR | Strict any-hit | AUC |
| --- | --- | --- | --- | --- | --- |
| local_0 | 72.64 | 51.96 | 1.37 | 90.66 | 0.9583 |
| net_0 | 77.19 | 52.02 | 1.23 | 90.74 | 0.9430 |
| one_0 | 89.02 | 82.07 | 1.44 | 96.94 | 0.9592 |
| local_1 | 90.48 | 86.94 | 1.49 | 98.12 | 0.9561 |
| net_1 | 89.59 | 85.00 | 1.63 | 97.31 | 0.9549 |
| one_1 | 90.48 | 86.94 | 1.49 | 98.12 | 0.9561 |
| local_2 | 89.98 | 86.05 | 1.51 | 98.16 | 0.9490 |
| net_2 | 87.81 | 82.35 | 1.37 | 97.00 | 0.9464 |
| one_2 | 89.99 | 86.15 | 1.49 | 98.16 | 0.9489 |
| local_1-2 | 90.36 | 86.73 | 1.41 | 98.24 | 0.9520 |
| net_1-2 | 89.04 | 84.47 | 1.48 | 96.94 | 0.9505 |
| sign_1-2 | 89.77 | 85.79 | 1.38 | 97.55 | 0.9505 |
| two_sites_1-2 | 90.37 | 86.76 | 1.42 | 98.27 | 0.9520 |

### Enrichment

The advantage varies with the positive training fraction. Replicated high-prevalence gains do not extend uniformly to low prevalence.

| Variant | Matched | Strict | FPR | Strict any-hit | AUC |
| --- | --- | --- | --- | --- | --- |
| initial_5_net | 87.34 | 76.68 | 1.49 | 96.48 | 0.9506 |
| initial_5_localgate | 89.03 | 81.11 | 1.44 | 97.61 | 0.9525 |
| initial_5_gate | 88.85 | 80.55 | 1.43 | 97.59 | 0.9522 |
| initial_5_majority | 89.03 | 81.11 | 1.44 | 97.61 | 0.9525 |
| initial_25_net | 82.62 | 63.03 | 1.26 | 90.09 | 0.9500 |
| initial_25_localgate | 87.91 | 80.70 | 1.44 | 97.13 | 0.9533 |
| initial_25_gate | 87.44 | 80.63 | 1.45 | 97.28 | 0.9534 |
| initial_25_majority | 87.91 | 80.70 | 1.44 | 97.13 | 0.9533 |
| initial_45_net | 59.72 | 34.31 | 1.01 | 76.24 | 0.9419 |
| initial_45_localgate | 71.46 | 63.28 | 0.99 | 89.03 | 0.9502 |
| initial_45_gate | 77.15 | 70.36 | 1.06 | 93.90 | 0.9515 |
| initial_45_majority | 77.15 | 70.36 | 1.06 | 93.90 | 0.9515 |
| repeat_5_net | 87.97 | 78.89 | 1.52 | 96.67 | 0.9513 |
| repeat_5_localgate | 88.94 | 81.57 | 1.38 | 97.35 | 0.9526 |
| repeat_5_gate | 88.48 | 80.54 | 1.34 | 96.79 | 0.9522 |
| repeat_5_majority | 88.94 | 81.57 | 1.38 | 97.35 | 0.9526 |
| repeat_25_net | 81.47 | 65.34 | 1.37 | 92.94 | 0.9496 |
| repeat_25_localgate | 89.15 | 82.06 | 1.28 | 97.47 | 0.9529 |
| repeat_25_gate | 89.38 | 81.97 | 1.35 | 97.48 | 0.9528 |
| repeat_25_majority | 89.15 | 82.06 | 1.28 | 97.47 | 0.9529 |
| repeat_45_net | 56.92 | 33.42 | 1.12 | 74.44 | 0.9415 |
| repeat_45_localgate | 77.17 | 67.02 | 1.11 | 92.25 | 0.9520 |
| repeat_45_gate | 81.58 | 72.58 | 1.15 | 95.04 | 0.9528 |
| repeat_45_majority | 81.58 | 72.58 | 1.15 | 95.04 | 0.9528 |

## Paired contrasts and uncertainty

**Strongest for exposure and host supervision within this design.** Mean and median differences are matched coverage percentage points. Wins are paired by rotation and are dependent. The uncertainty table concerns the reference comparisons with fixed fits. The bootstrap resamples component weights and does not represent uncertainty over new laboratories.

| name | mean_difference | median_difference | wins | losses | ties |
| --- | --- | --- | --- | --- | --- |
| compact_versus_small_forest | 1.984781 | 1.862745 | 14 | 1 | 0 |
| host_versus_traffic | 2.414848 | 2.500000 | 15 | 0 | 0 |
| exposure_versus_window | 0.953977 | 0.661765 | 15 | 0 | 0 |
| external_versus_local | 0.561074 | 0.565625 | 11 | 3 | 1 |
| one_versus_two | 0.054967 | 0.000000 | 3 | 4 | 8 |
| counts_versus_scores | 0.104910 | 0.029070 | 9 | 5 | 1 |
| enrichment_initial_5 | -0.175741 | 0.000000 | 2 | 6 | 7 |
| enrichment_initial_25 | -0.466487 | 0.000000 | 1 | 3 | 11 |
| enrichment_initial_45 | 5.691781 | 4.946705 | 12 | 1 | 2 |
| enrichment_repeat_5 | -0.460473 | 0.000000 | 3 | 5 | 7 |
| enrichment_repeat_25 | 0.231743 | 0.000000 | 3 | 1 | 11 |
| enrichment_repeat_45 | 4.414517 | 3.458333 | 11 | 2 | 2 |

| group | comparator | fits | mean_difference | median_difference | lower | upper |
| --- | --- | --- | --- | --- | --- | --- |
| all | local_host_grouping | 45 | 1.740739 | 0.000000 | 0.975861 | 2.094741 |
| all | largest_peer_only | 45 | 0.309177 | 0.000000 | -0.067222 | 0.488647 |
| all | local_traffic_ranks | 45 | 2.279491 | 2.125000 | 1.348617 | 2.856186 |
| all | traffic_summaries | 45 | 3.984553 | 2.500000 | 3.113403 | 5.385179 |
| arm | local_host_grouping | 15 | 4.968978 | 4.861111 | 2.767860 | 6.267558 |
| arm | largest_peer_only | 15 | 0.680587 | 0.000000 | 0.109645 | 1.092788 |
| arm | local_traffic_ranks | 15 | 2.425295 | 2.750000 | 0.361458 | 3.464202 |
| arm | traffic_summaries | 15 | 8.312362 | 8.541667 | 6.039923 | 10.666664 |
| others | local_host_grouping | 30 | 0.126619 | 0.000000 | -0.352235 | 0.307640 |
| others | largest_peer_only | 30 | 0.123472 | 0.000000 | -0.279517 | 0.299464 |
| others | local_traffic_ranks | 30 | 2.206589 | 2.123821 | 1.638166 | 2.848177 |
| others | traffic_summaries | 30 | 1.820649 | 1.506966 | 1.299506 | 3.076452 |

### Adaptation sensitivity

The unused panel excludes components previously used for adaptation. The two panels have different support.

| Panel | Rule | Accounting | Rotations | Matched |
| --- | --- | --- | --- | --- |
| all | donor | exposure | 15 | 90.31 |
| all | local_host | exposure | 15 | 89.74 |
| all | donor | window | 15 | 89.35 |
| unused | donor | exposure | 14 | 90.79 |
| unused | local_host | exposure | 14 | 90.23 |
| unused | donor | window | 14 | 90.29 |

## Exchange and reliability checks

**Strong byte savings in these comparisons.** The progressive exchange preserves the checked partition in all observed cases but needs more rounds. The short transmission also agreed in these examples. This observation does not prove a general certificate for the short encoding.

| Exchange | Agreements | Comparisons | Mean rounds | Mean bytes | Max bytes |
| --- | --- | --- | --- | --- | --- |
| progressive | 45 | 45 | 4.2 | 245.73 | 386 |
| one_shot_full | 45 | 45 | 1.0 | 688.27 | 716 |
| one_shot_short | 45 | 45 | 1.0 | 258.76 | 268 |

Teaching accepted 60 proposals, with 0 fallbacks. The following source-wide pairing stress test compares unguarded (raw) and screened (bad) variants. The guard ablations below vary the corrupted party. Large gains under pairing faults coexist with weaker results for some partial corruptions.

| Arm | Corrupted sources | Matched | Strict | FPR |
| --- | --- | --- | --- | --- |
| raw | 1 | 58.81 | 50.34 | 0.79 |
| bad | 1 | 88.53 | 82.27 | 0.87 |
| raw | 2 | 27.60 | 24.13 | 0.27 |
| bad | 2 | 87.43 | 79.41 | 1.09 |
| raw | 3 | 1.65 | 1.53 | 0.02 |
| bad | 3 | 87.44 | 79.37 | 1.10 |

| Condition | Arm | Fits | Matched | Strict | FPR |
| --- | --- | --- | --- | --- | --- |
| clean | sum | 45 | 88.51 | 79.19 | 1.06 |
| clean | one | 45 | 88.20 | 79.08 | 1.05 |
| clean | sum_test | 45 | 88.51 | 79.19 | 1.06 |
| clean | one_test | 45 | 88.20 | 79.08 | 1.05 |
| clean | individual_test | 45 | 88.51 | 79.19 | 1.06 |
| clean | rank | 45 | 86.23 | 76.53 | 1.27 |
| clean | sender_only | 45 | 88.51 | 79.19 | 1.06 |
| clean | both_checks | 45 | 88.51 | 79.19 | 1.06 |
| larger | sum | 135 | 87.53 | 75.10 | 0.98 |
| larger | one | 135 | 62.62 | 50.71 | 1.08 |
| larger | sum_test | 135 | 87.53 | 75.10 | 0.98 |
| larger | one_test | 135 | 85.90 | 76.59 | 1.15 |
| larger | individual_test | 135 | 87.72 | 75.41 | 0.93 |
| larger | rank | 135 | 86.23 | 76.53 | 1.27 |
| larger | sender_only | 135 | 87.77 | 75.45 | 1.04 |
| larger | both_checks | 135 | 87.77 | 75.45 | 1.04 |
| smaller | sum | 135 | 88.18 | 79.07 | 1.06 |
| smaller | one | 135 | 88.20 | 79.08 | 1.05 |
| smaller | sum_test | 135 | 88.18 | 79.07 | 1.06 |
| smaller | one_test | 135 | 88.20 | 79.08 | 1.05 |
| smaller | individual_test | 135 | 88.21 | 79.13 | 1.05 |
| smaller | rank | 135 | 86.23 | 76.53 | 1.27 |
| smaller | sender_only | 135 | 88.20 | 79.08 | 1.05 |
| smaller | both_checks | 135 | 88.20 | 79.08 | 1.05 |
| both | sum | 135 | 66.00 | 54.47 | 1.15 |
| both | one | 135 | 62.62 | 50.71 | 1.08 |
| both | sum_test | 135 | 85.65 | 75.89 | 1.29 |
| both | one_test | 135 | 85.90 | 76.59 | 1.15 |
| both | individual_test | 135 | 85.96 | 75.92 | 1.16 |
| both | rank | 135 | 86.23 | 76.53 | 1.27 |
| both | sender_only | 135 | 85.26 | 75.55 | 1.24 |
| both | both_checks | 135 | 86.19 | 76.47 | 1.24 |
| provider | sum | 135 | 81.33 | 68.01 | 1.27 |
| provider | one | 135 | 81.32 | 67.92 | 1.18 |
| provider | sum_test | 135 | 85.90 | 76.16 | 1.17 |
| provider | one_test | 135 | 85.95 | 75.89 | 1.21 |
| provider | individual_test | 135 | 86.20 | 76.42 | 1.24 |
| provider | rank | 135 | 86.23 | 76.53 | 1.27 |
| provider | sender_only | 135 | 81.33 | 68.01 | 1.27 |
| provider | both_checks | 135 | 85.90 | 76.16 | 1.17 |

## Desktop scorer agreement

**Strong implementation check.** The C scorers and Python reference agree on the decisions below, including the new adaptive-fern scorer. The adaptive detector needs 6,737 B of decoded RAM against 8,192 B for the edge budget, which leaves 1,455 B. The compact three-cycle and two-cycle scorers now need 5,952 B to 6,162 B and 3,992 B to 4,132 B, about 16 B above the earlier figures because the scorer structure gained fields. RAM refers to decoded scorer storage. Runtime depends on system load. These measurements are from the desktop verification harness. See [resource measurements](../results/costs.csv) for the development pipeline.

| Fixture | Detector | Wire B | RAM B | Max error | Alerts / reference | Median ns | p95 ns | p99 ns |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| s41_mips | compact_3c | 2284 | 6162 | 0.000e+00 | 697/697 | 197.7 | 256.6 | 348.9 |
| s41_mips | compact_2c | 1545 | 4132 | 0.000e+00 | 673/673 | 132.2 | 166.2 | 201.1 |
| s41_mips | adaptive_3c | 2381 | 6737 | 0.000e+00 | 701/701 | 136.3 | 238.2 | 263.4 |
| s41_mips | forest_10 | 1594 | 3768 | 0.000e+00 | 709/709 | 35.1 | 43.8 | 62.4 |
| s41_mips | forest_16 | 101894 | 244488 | 0.000e+00 | 732/732 | 129.2 | 198.4 | 238.1 |
| s42_mipsel | compact_3c | 2193 | 6162 | 0.000e+00 | 648/648 | 197.7 | 340.2 | 367.4 |
| s42_mipsel | compact_2c | 1529 | 4132 | 0.000e+00 | 639/639 | 132.9 | 219.0 | 235.9 |
| s42_mipsel | adaptive_3c | 2386 | 6737 | 0.000e+00 | 614/614 | 138.7 | 235.7 | 272.6 |
| s42_mipsel | forest_10 | 1594 | 3768 | 0.000e+00 | 667/667 | 37.9 | 67.1 | 131.3 |
| s42_mipsel | forest_16 | 105854 | 253992 | 0.000e+00 | 686/686 | 137.7 | 211.4 | 275.9 |
| s43_x86 | compact_3c | 2099 | 5952 | 0.000e+00 | 672/672 | 193.0 | 301.5 | 378.2 |
| s43_x86 | compact_2c | 1408 | 3992 | 0.000e+00 | 673/673 | 128.6 | 206.7 | 254.6 |
| s43_x86 | adaptive_3c | 2492 | 6737 | 0.000e+00 | 683/683 | 137.5 | 218.7 | 288.8 |
| s43_x86 | forest_10 | 1594 | 3768 | 0.000e+00 | 600/600 | 33.2 | 51.3 | 72.9 |
| s43_x86 | forest_16 | 90494 | 217128 | 0.000e+00 | 719/719 | 142.0 | 232.0 | 293.4 |

## Inputs and replay

Run from the project root with the published configuration and verified development tables. The [quick start](../README.md#quick-start) describes preparation. The eight external input roots relative to `data/shared/` are listed below. Keep telemetry and generated caches local.

- `TON-IoT/Processed_datasets/` with `Processed_Linux_dataset/Linux_process_*.csv` and `Processed_Network_dataset/Network_dataset_*.csv`
- `CIC_IOT_Dataset2023/CSV/MERGED_CSV/Merged*.csv`
- `CICIoMT2024/WiFI_and_MQTT/attacks/CSV/` with `train/*.csv` and `test/*.csv`
- `N-BaIoT/` with one folder per device holding benign and attack CSVs
- `Gotham2025/extracted/processed/` with the processed CSV files
- `Edge-IIoTset/Edge-IIoTset dataset/` with the normal-traffic and attack CSV folders
- `CIC_IoT_DIAD_2024/` flow CSVs (the original holdout cohort, subsequently revisited)
- `HITL-IoT/HITL-IoT_dataset.csv` with the checksum in the [protocol](HITL_PROTOCOL.md)

```bash
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for stage in results exchange sensitivity replicate profiles generalization perturbations drift calibration edge
do
    uv run --locked fedcueguard "$stage"
done
for dataset in ton_iot cic_iot_2023 ciciomt_2024 n_baiot gotham_2025 edge_iiotset
do
    uv run --locked fedcueguard external "$dataset"
done
bash docs/edge/verify.sh
make check
make build
```

The six open external commands produce `outputs/reports/<dataset>/external.json`. Development replication writes `outputs/replicate/split_development/replicate.json`. The [snapshots](../results/current/) retain development fit details and recipient results. The [paired script](validation/paired.py) reads the local TON-IoT cache after its CLI run and checks the archive and settings digests. Run `uv run --locked python docs/validation/paired.py` to generate `outputs/paired.json`. Run `uv run --locked python docs/validation/contrasts.py` to recompute paired seed summaries from the published replication. The two held-out reports are excluded from routine replay. Their CLI identifiers are `cic_iot_diad_2024` and `hitl_iot`. Replaying either cannot supply a new independent result.

The earlier confirmation archive, profile and adaptation grids and interval tables remain unchanged. The initial audit fixes kept sealed inputs closed. The subsequent follow-up reused them for exploratory Arm A comparisons. The historical DIAD JSON keeps its original schema. The revised experiments use verified local development inputs and simulated external sites. A future confirmatory claim needs a new prespecified study.
