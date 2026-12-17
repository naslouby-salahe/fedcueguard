# Experiment results · 17 December 2026

The development study supports a smaller detector with similar coverage. External performance depends strongly on the input representation. The evidence for generalization to rare families remains limited.

[Research methods](FINAL_RESEARCH_DESIGN.md) · [Current reports](../results/current/) · [All baseline variants](../results/variant_means.csv) · [Individual rotation metrics](../results/rotation_metrics.csv) · [Replay instructions](#inputs-and-replay)

All coverage and false-alert values below are percentages. Each execution gets equal weight within its class. Coverage measures the fraction of malicious windows flagged per positive execution. Any-hit measures whether an execution produced at least one alert. FPR is the fraction of benign executions with any alert. Matched coverage uses labels retrospectively. Strict coverage uses a threshold from benign calibration for a nominal 5% tail target. A dash means unavailable. The empirical 5% criterion is informative only for the indicated population. Dependence, repeated subjects and distribution shifts limit any interpretation as a future risk guarantee.

## Development replication

**Strong efficiency evidence.** Each row averages five layouts on each of 15 eligible rotations. The five ARM rotations lacked support. Recipient rotations overlap across seeds. These 75 fits are dependent. Detector sizes are medians. Mean training bytes include uploads, donor exchange and masks. They exclude transport, setup outside the model, delivery and feedback.

| Detector | Rotations | Strict fits | Matched | Strict | FPR | Detector B | Upload B | Training B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| compact_three_cycle_float32 | 15 | 75 | 90.31 | 86.44 | 1.25 | 2267 | 26470 | 26828 |
| compact_two_cycle_uint8 | 15 | 75 | 90.25 | 86.00 | 1.25 | 1368 | 5900 | 6257 |
| compact_three_cycle_window | 15 | 75 | 89.35 | 84.25 | 1.33 | 2254 | 26470 | 26828 |

The smaller model saves 76.7% of modeled training bytes and 39.7% of detector bytes. The unrounded strict difference is 0.43 percentage points. Exposure weighting improves strict coverage by 2.19 points over window accounting on the reference layout grid. A paired advantage in these runs does not imply equivalence, population superiority or independent confirmation.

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

**Mixed.** The stream follows the development test order. This is a simulation with immediate, complete verification of benign executions after prediction. It does not measure deployable adaptation to chronological drift. Each execution receives one threshold before its scores enter the update. Static and sliding policies use a quantile fallback if the tail threshold is unavailable. Several adaptive settings exceed the 5% empirical target. The JSON policy rows already use percentage units. Other JSON metrics use fractions.

| Policy | Parameter | FPR | Coverage | Any-hit |
| --- | --- | --- | --- | --- |
| static | 0.0 | 1.24 | 86.03 | 98.37 |
| sliding_window | 60.0 | 1.56 | 86.09 | 98.42 |
| sliding_window | 100.0 | 1.78 | 87.28 | 98.54 |
| exponential_decay | 0.97 | 5.32 | 89.99 | 98.94 |
| exponential_decay | 0.95 | 5.79 | 89.91 | 98.94 |
| adaptive_conformal | 0.02 | 5.49 | 90.19 | 99.07 |
| adaptive_conformal | 0.05 | 5.70 | 90.12 | 99.07 |
| adaptive_conformal | 0.1 | 6.72 | 89.93 | 98.95 |

| Calibration | Mean runs | Strict fits | Strict | Strict FPR | Marginal FPR |
| --- | --- | --- | --- | --- | --- |
| raw | 93 | 15 | 86.03 | 1.24 | 4.23 |
| deduplicated | 93 | 15 | 86.03 | 1.24 | 4.23 |

## Noise sensitivity

**Weak at high noise.** The nominal epsilon is a noise-scale parameter with delta 0.00001. There is no end-to-end differential privacy guarantee. The table records one stochastic run of each setting. Fresh entropy changes the draws. Comparisons between denoising settings are exploratory.

| Nominal epsilon | Denoise | Strict fits | Matched | Strict | FPR |
| --- | --- | --- | --- | --- | --- |
| 16.0 | 0 | 15 | 89.28 | 81.58 | 0.90 |
| 16.0 | 1 | 15 | 89.29 | 82.40 | 1.08 |
| 8.0 | 0 | 15 | 86.31 | 78.74 | 1.26 |
| 8.0 | 1 | 15 | 88.28 | 79.40 | 0.84 |
| 4.0 | 0 | 15 | 78.50 | 61.64 | 1.04 |
| 4.0 | 1 | 15 | 76.70 | 63.76 | 1.27 |
| 2.0 | 0 | 15 | 55.75 | 40.90 | 1.11 |
| 2.0 | 1 | 15 | 53.88 | 28.20 | 1.06 |
| 1.0 | 0 | 15 | 21.30 | 12.25 | 1.34 |
| 1.0 | 1 | 15 | 23.41 | 13.66 | 1.01 |

## External benchmarks

**The 5% false-alert target failed on TON-IoT.** With the three-cycle max-z detector, guarded host transfer reached 82.72% strict coverage at 10.39% mean FPR. Three of four recipients exceeded 5%, with FPRs of 1.64%, 8.74%, 18.84% and 12.34%. The traffic control reached 80.93% at 9.49%. At matched alert rates, guarded coverage fell to 30.44% versus 62.79% for traffic. The 34 accepted proposals out of 36 show that the gates operated, but acceptance did not predict benefit under this shift. The single-column comparison favored guarded transfer at matched rates. These heterogeneous results weaken a general claim of host-transfer superiority.

On CIC-IoT-2023, one recipient reached 8.80% FPR despite a 3.60% mean. On CICIoMT2024, the unrestricted forest reached 87.05% strict coverage at 4.00% FPR, ahead of the three-cycle max-z model at 82.81% and 2.80%. Assess operating points jointly. Strict identifies the calibration policy. Its empirical FPR can exceed the target. No test-based threshold adjustment was applied.

**CIC-IoT-2023 gives mixed results.** Sorted merged files are divided into four disjoint file groups. Each synthetic episode combines 16 rows from a label-derived category. The file grouping cannot prove independent capture sessions. The configured max-z compact model trails the forest and the full-vector benign-deviation control. The previous 68.69% matched result used all columns for max-z. It is superseded for this configuration.

**CICIoMT2024 gives encouraging compact results.** The native training split supplies three simulated sites and a separate benign calibration subset. The native test split stays separate. The loader uses duration in the column slot occupied by TTL in the development schema. The two fields measure different quantities. A single test split and artificial sites limit generalization.

**TON-IoT tests paired supervision.** The loader aligns host and traffic by minute, hashes command names into 128 bins using the first eight SHA-256 bytes interpreted on the study machine and includes host flags. This avoids learning a command vocabulary from held-out data. Sixty consecutive observed episodes form a block. Two observed episodes are omitted after each block, and the next block goes to the next site cyclically. This yields four simulated sites. It is a retrospective blocked evaluation, with possible campaign dependence and no claim of forecasting. Interleaving replaces the original contiguous split after its class imbalance became known. Treat this design as exploratory. The earlier 38.92% matched and 1.35% strict FPR combined missing observations with zeros and should be retired.

The CIC datasets and the traffic control use traffic groups. For the paired condition, senders screen the source cue against host indicators, exchange progressive moments and check the proposed partition locally with fallback to traffic. Synthetic architecture identifiers determine random streams. Forest identifiers describe capacity settings from the shared experiment grid. The supervision column identifies the grouping actually supplied to each learner.

Single-column uses the configured development feature on CIC and connection failure on TON-IoT. Benign deviation uses the full vector. Max-z maps the ten configured CIC indices through the ordered feature names. The TON-IoT set is unestablished connections, duration, source and destination bytes, missed bytes, source and destination packets, source and destination IP bytes and state S0. The two reference-based cues use up to 80 known benign training episodes per site. The external studies therefore assume access to trusted references. They do not establish performance under the primary label budget.

The numeric columns are unweighted means across eligible recipients, with counts shown separately for ranking and strict metrics. The strict threshold requires sufficient calibration and both test classes. Per-site results, including the marginal operating point, are in the linked JSON. False-alert rates are descriptive under dependence.

### [cic_iot_2023](../results/current/cic_iot_2023.json)

| Recipient | Calibration | Benign test | Positive test |
| --- | --- | --- | --- |
| 0 | 125 | 125 | 1200 |
| 1 | 125 | 125 | 1200 |
| 2 | 125 | 125 | 1200 |
| 3 | 125 | 125 | 1200 |

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 4 | 4 | 18.25 | 16.81 | 0.60 | 42.23 | 0.5683 |
| traffic | single_column | compact_two_cycle_uint8 | 4 | 4 | 18.26 | 16.47 | 0.80 | 39.98 | 0.6058 |
| traffic | single_column | compact_three_cycle_window | 4 | 4 | 18.93 | 17.39 | 2.20 | 45.65 | 0.4947 |
| traffic | single_column | forest_small_pair | 4 | 4 | 31.11 | 28.10 | 2.80 | 46.06 | 0.4345 |
| traffic | single_column | forest_full_donor | 4 | 4 | 19.42 | 18.45 | 2.40 | 37.56 | 0.6011 |
| traffic | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 68.66 | 62.96 | 3.40 | 92.29 | 0.8574 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 67.98 | 59.45 | 3.20 | 87.50 | 0.8597 |
| traffic | benign_deviation | compact_three_cycle_window | 4 | 4 | 66.61 | 60.94 | 3.20 | 92.27 | 0.9307 |
| traffic | benign_deviation | forest_small_pair | 4 | 4 | 86.51 | 86.19 | 2.80 | 99.29 | 0.9658 |
| traffic | benign_deviation | forest_full_donor | 4 | 4 | 87.87 | 87.37 | 3.20 | 99.79 | 0.9821 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 58.90 | 51.29 | 3.60 | 79.27 | 0.7954 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 58.41 | 51.59 | 3.40 | 79.27 | 0.7990 |
| traffic | multicue_maxz | compact_three_cycle_window | 4 | 4 | 55.25 | 46.11 | 3.20 | 72.85 | 0.8903 |
| traffic | multicue_maxz | forest_small_pair | 4 | 4 | 70.05 | 67.47 | 2.00 | 77.17 | 0.8898 |
| traffic | multicue_maxz | forest_full_donor | 4 | 4 | 71.00 | 70.41 | 3.00 | 83.38 | 0.8932 |

### [ciciomt_2024](../results/current/ciciomt_2024.json)

| Recipient | Calibration | Benign test | Positive test |
| --- | --- | --- | --- |
| 0 | 250 | 250 | 1270 |

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 1 | 1 | 31.72 | 31.69 | 1.60 | 35.04 | 0.5582 |
| traffic | single_column | compact_two_cycle_uint8 | 1 | 1 | 31.57 | 31.55 | 1.60 | 35.43 | 0.5604 |
| traffic | single_column | compact_three_cycle_window | 1 | 1 | 21.27 | 21.25 | 3.60 | 26.46 | 0.5528 |
| traffic | single_column | forest_small_pair | 1 | 1 | 44.26 | 45.22 | 5.20 | 52.05 | 0.5680 |
| traffic | single_column | forest_full_donor | 1 | 1 | 26.64 | 27.03 | 6.40 | 31.89 | 0.5132 |
| traffic | benign_deviation | compact_three_cycle_float32 | 1 | 1 | 82.76 | 82.74 | 2.80 | 88.58 | 0.9352 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 1 | 1 | 82.68 | 82.66 | 2.80 | 88.58 | 0.9354 |
| traffic | benign_deviation | compact_three_cycle_window | 1 | 1 | 78.88 | 78.86 | 4.40 | 87.56 | 0.9302 |
| traffic | benign_deviation | forest_small_pair | 1 | 1 | 77.80 | 76.01 | 4.00 | 89.29 | 0.9846 |
| traffic | benign_deviation | forest_full_donor | 1 | 1 | 94.13 | 94.02 | 4.00 | 97.48 | 0.9933 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 1 | 1 | 82.84 | 82.81 | 2.80 | 88.58 | 0.9357 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 1 | 1 | 82.74 | 82.72 | 2.80 | 88.58 | 0.9357 |
| traffic | multicue_maxz | compact_three_cycle_window | 1 | 1 | 79.23 | 79.20 | 4.40 | 87.64 | 0.9303 |
| traffic | multicue_maxz | forest_small_pair | 1 | 1 | 80.69 | 74.35 | 4.00 | 87.80 | 0.9846 |
| traffic | multicue_maxz | forest_full_donor | 1 | 1 | 91.55 | 87.05 | 4.00 | 97.17 | 0.9939 |

### [ton_iot](../results/current/ton_iot.json)

| Recipient | Calibration | Benign test | Positive test |
| --- | --- | --- | --- |
| 0 | 303 | 304 | 1253 |
| 1 | 309 | 309 | 1242 |
| 2 | 329 | 329 | 1202 |
| 3 | 308 | 308 | 1184 |

Accepted host transfers and donor bytes are listed in single-column, benign-deviation and max-z order. Each split has three sources per cue.

| Recipient | Accepted sources | Donor B |
| --- | --- | --- |
| 0 | 3, 3, 3 | 909, 639, 729 |
| 1 | 3, 3, 3 | 909, 621, 801 |
| 2 | 2, 3, 3 | 855, 729, 729 |
| 3 | 2, 3, 3 | 873, 639, 747 |

| Supervision | Cue | Detector | Ranking n | Strict n | Matched | Strict | FPR | Any-hit | AUC |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| traffic | single_column | compact_three_cycle_float32 | 4 | 4 | 45.03 | 45.92 | 2.97 | 67.02 | 0.8658 |
| traffic | single_column | compact_two_cycle_uint8 | 4 | 4 | 45.33 | 46.56 | 2.89 | 68.59 | 0.8662 |
| traffic | single_column | compact_three_cycle_window | 4 | 4 | 44.27 | 44.90 | 2.90 | 62.88 | 0.8583 |
| traffic | single_column | forest_small_pair | 4 | 4 | 44.47 | 45.14 | 2.90 | 64.06 | 0.6869 |
| traffic | single_column | forest_full_donor | 4 | 4 | 45.05 | 45.74 | 7.65 | 64.54 | 0.7215 |
| guarded_host | single_column | compact_three_cycle_float32 | 4 | 4 | 52.51 | 85.50 | 10.86 | 98.04 | 0.9693 |
| guarded_host | single_column | compact_two_cycle_uint8 | 4 | 4 | 54.35 | 84.23 | 11.02 | 97.76 | 0.9723 |
| guarded_host | single_column | compact_three_cycle_window | 4 | 4 | 52.68 | 83.13 | 10.22 | 97.56 | 0.9785 |
| guarded_host | single_column | forest_small_pair | 4 | 4 | 48.49 | 51.18 | 7.60 | 77.94 | 0.9655 |
| guarded_host | single_column | forest_full_donor | 4 | 4 | 45.27 | 67.69 | 10.87 | 90.56 | 0.9711 |
| traffic | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 48.39 | 83.10 | 10.47 | 97.60 | 0.9725 |
| traffic | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 58.14 | 83.18 | 10.47 | 97.58 | 0.9767 |
| traffic | benign_deviation | compact_three_cycle_window | 4 | 4 | 30.41 | 75.65 | 9.75 | 95.62 | 0.9642 |
| traffic | benign_deviation | forest_small_pair | 4 | 4 | 26.98 | 56.52 | 9.68 | 80.59 | 0.9528 |
| traffic | benign_deviation | forest_full_donor | 4 | 4 | 25.89 | 89.01 | 11.03 | 98.39 | 0.9627 |
| guarded_host | benign_deviation | compact_three_cycle_float32 | 4 | 4 | 30.44 | 82.64 | 10.47 | 97.56 | 0.9661 |
| guarded_host | benign_deviation | compact_two_cycle_uint8 | 4 | 4 | 30.42 | 82.62 | 10.39 | 97.54 | 0.9654 |
| guarded_host | benign_deviation | compact_three_cycle_window | 4 | 4 | 19.75 | 24.53 | 9.67 | 54.49 | 0.9519 |
| guarded_host | benign_deviation | forest_small_pair | 4 | 4 | 19.89 | 27.15 | 9.43 | 54.47 | 0.9471 |
| guarded_host | benign_deviation | forest_full_donor | 4 | 4 | 29.22 | 69.66 | 10.56 | 81.23 | 0.9626 |
| traffic | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 62.79 | 80.93 | 9.49 | 96.83 | 0.9696 |
| traffic | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 63.11 | 80.61 | 9.56 | 96.85 | 0.9697 |
| traffic | multicue_maxz | compact_three_cycle_window | 4 | 4 | 57.38 | 62.68 | 5.19 | 90.81 | 0.9601 |
| traffic | multicue_maxz | forest_small_pair | 4 | 4 | 54.09 | 48.94 | 4.35 | 74.56 | 0.9187 |
| traffic | multicue_maxz | forest_full_donor | 4 | 4 | 45.45 | 47.62 | 11.06 | 69.13 | 0.9377 |
| guarded_host | multicue_maxz | compact_three_cycle_float32 | 4 | 4 | 30.44 | 82.72 | 10.39 | 97.56 | 0.9661 |
| guarded_host | multicue_maxz | compact_two_cycle_uint8 | 4 | 4 | 30.42 | 82.66 | 10.39 | 97.54 | 0.9654 |
| guarded_host | multicue_maxz | compact_three_cycle_window | 4 | 4 | 19.75 | 27.65 | 9.51 | 55.84 | 0.9582 |
| guarded_host | multicue_maxz | forest_small_pair | 4 | 4 | 18.76 | 30.15 | 9.66 | 57.47 | 0.9476 |
| guarded_host | multicue_maxz | forest_full_donor | 4 | 4 | 20.56 | 69.10 | 10.88 | 81.59 | 0.9636 |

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

**Strong implementation check.** The C scorers and Python reference agree on the decisions below. RAM refers to decoded scorer storage. Runtime depends on system load. These measurements are from the desktop verification harness. See [resource measurements](../results/costs.csv) for the development pipeline.

| Fixture | Detector | Wire B | RAM B | Max error | Alerts / reference | Median ns | p95 ns | p99 ns |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| s41_mips | compact_3c | 2284 | 6146 | 0.000e+00 | 697/697 | 241.2 | 362.7 | 415.2 |
| s41_mips | compact_2c | 1545 | 4116 | 0.000e+00 | 673/673 | 193.5 | 251.2 | 297.2 |
| s41_mips | forest_10 | 1594 | 3768 | 0.000e+00 | 709/709 | 54.1 | 73.9 | 90.5 |
| s41_mips | forest_16 | 101894 | 244488 | 0.000e+00 | 732/732 | 147.9 | 253.7 | 293.6 |
| s42_mipsel | compact_3c | 2193 | 6146 | 0.000e+00 | 648/648 | 210.5 | 360.0 | 388.5 |
| s42_mipsel | compact_2c | 1529 | 4116 | 0.000e+00 | 639/639 | 140.4 | 238.3 | 282.5 |
| s42_mipsel | forest_10 | 1594 | 3768 | 0.000e+00 | 667/667 | 38.2 | 43.5 | 69.3 |
| s42_mipsel | forest_16 | 105854 | 253992 | 0.000e+00 | 686/686 | 150.5 | 277.4 | 336.1 |
| s43_x86 | compact_3c | 2099 | 5936 | 0.000e+00 | 672/672 | 201.7 | 235.7 | 279.3 |
| s43_x86 | compact_2c | 1408 | 3976 | 0.000e+00 | 673/673 | 135.1 | 172.9 | 289.8 |
| s43_x86 | forest_10 | 1594 | 3768 | 0.000e+00 | 600/600 | 34.7 | 45.7 | 62.8 |
| s43_x86 | forest_16 | 90494 | 217128 | 0.000e+00 | 719/719 | 161.3 | 291.0 | 333.8 |

## Inputs and replay

Run from the project root with the published configuration and verified development tables. The [quick start](../README.md#quick-start) describes preparation. The three external input roots relative to `data/shared/` are listed below. Keep telemetry and generated caches local.

- `TON-IoT/Processed_datasets/` with `Processed_Linux_dataset/Linux_process_*.csv` and `Processed_Network_dataset/Network_dataset_*.csv`
- `CIC_IOT_Dataset2023/CSV/MERGED_CSV/Merged*.csv`
- `CICIoMT2024/WiFI_and_MQTT/attacks/CSV/` with `train/*.csv` and `test/*.csv`

```bash
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for stage in results exchange sensitivity replicate profiles generalization perturbations drift calibration edge
do
    uv run --locked fedcueguard "$stage"
done
for dataset in ton_iot cic_iot_2023 ciciomt_2024
do
    uv run --locked fedcueguard external "$dataset"
done
bash docs/edge/verify.sh
make check
make build
```

The baseline suite writes five CSVs in `results/`. Its scientific tables matched the prior run exactly. Timings vary. Extension reports are written to `outputs/reports/`, with per-dataset `external.json` files and a separate `outputs/replicate/split_development/replicate.json`. The [published snapshots](../results/current/) contain aggregate metrics and per-site external results. The controls snapshot omits assignments, predictions and bootstrap draws. The cache sidecars bind source contents, dataset code, study settings and the resulting archive. The caches are local and should be rebuilt if a sidecar is corrupted. Hashes check reproducibility within a trusted workspace.

The wider confirmation archive, previous profile grid, adaptation grid and earlier interval tables are retained as previously recorded evidence. The independent sealed files remained closed. The above replay excludes the earlier confirmation generator and any new hardware or fresh-cohort evaluation. External episodes, alternative layouts and policy choices are exploratory. Selection for release requires a new prespecified evaluation.
