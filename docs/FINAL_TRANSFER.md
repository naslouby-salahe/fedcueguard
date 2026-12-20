# Final transfer study

The CLI default remains **guarded-residual**. Both guarded profiles now limit positive source mass in one failure mode. Scoring, deployment format, calibration, layout 5, four folds and the residual floor of 0.1 are unchanged. Earlier checkpoints are [6ce18a5](https://github.com/naslouby-salahe/fedcueguard/tree/6ce18a5) and [b2d0abe](https://github.com/naslouby-salahe/fedcueguard/tree/b2d0abe). All figures below are development evidence.

## Why the Mirai minimum fell

With Mirai removed from training the residual vote failed on every rotation. The earlier fallback pooled proxy memberships by count. On the worst split, ARM seed 45, the source with the most positives supplied no actual malware at all. The source with three positives had perfect precision. This is visible in the [post-fit source audit](../results/transfer/support_pool.json). The labels used to diagnose this result never enter the guard.

| Source | Proxy positives / programs | True positives / actual malware | Old positive share | New positive share |
|---|---:|---:|---:|---:|
| MIPS | 111 / 232 | 7 / 7 | 33.64% | 36.36% |
| MIPSEL | 216 / 246 | 0 / 0 | 65.45% | 36.36% |
| x86 | 3 / 312 | 3 / 4 | 0.91% | 27.27% |

The median malicious prefix score was −0.460 against a cutoff of −0.366. Recalibrating each fit on the same benign examples, square-root scaling of negative counts alone took coverage from 46.52% to 48.06%. Scaling positives alone reached 60.73%, both reached 63.29%, and equal positive source weights reached 75.26%. Equal weighting of both classes reached 77.47% on that split but gave a higher worst false-alert rate across layouts. The [720 ablations](validation/support_pool.py) hold the split, features and scoring procedure fixed. The neural controls use local class-weighted losses and avoid this exact count-pooling step. These experiments isolate a failure of our aggregation. They cannot attribute the neural methods' performance to any single optimizer or architecture choice.

### Rule and design history

The initial hypothesis at b2d0abe was scarcity **without** a majority-positive site. The counts contradicted that hypothesis. A [count-only cap](../results/transfer/count_only.csv) on rejected fits with any positive count between one and four increased mean false alerts on matched scarce support from 1.35% to 1.45%. The retained rule requires conflicting evidence across sources. This choice followed inspection of development results. It was not selected in the inner folds.

Let F be the configured fold count, g the local binary proxy and n its sum. Use [residual masses](WEIGHTING.md#guarded-residual-voting) on a successful vote. Otherwise, when one site has 0 < n ≤ F and a positive fraction below half, and another site has a positive fraction above half, use

~~~text
positive mass per program = g × F / max(F, n)
negative mass per program = 1 − g
~~~

In all other fallback cases use g and 1 − g. This limits positive mass to min(F, n), preserves zero support, and never upweights an individual program in absolute terms. Small groups can still gain substantial relative influence, including when wrong. The simulator evaluates local support in memory. Two Boolean flags fit beside the existing three-way vote in one byte, and one response byte suffices for three decisions. The extra flags disclose coarse support. The accounting assumes this packing, with no claim of secure aggregation. No recipient labels, architecture names, family names or seeds control the branch.

## Matched results

Strict prefix coverage and benign-run false alerts in percent. The [paired table](../results/transfer/matched.csv) includes all 800 neural results, full-batch CUDA and minibatch CPU, at rounds 10 and 50. Below are the 50-round minibatch comparisons on identical keys with the same calibration policy. Each minimum is over the 20 Mirai rotations. Different methods can have different worst rotations.

| Method | Clean coverage / alerts | 10% flips / alerts | Mirai coverage / alerts | Mirai minimum |
|---|---:|---:|---:|---:|
| Prior guarded | 95.10 / 0.93 | 94.11 / 1.02 | 88.03 / 1.50 | 46.52 |
| Current guarded | 95.10 / 0.93 | 94.11 / 1.02 | 90.00 / 1.50 | 69.16 |
| FedAvg | 91.41 / 1.42 | 93.73 / 1.19 | 77.82 / 1.70 | 52.38 |
| FedProx | 92.14 / 1.20 | 93.68 / 1.64 | 77.18 / 1.70 | 53.12 |
| FedMD-inspired | 89.17 / 1.81 | 89.99 / 2.04 | 79.80 / 2.20 | 54.17 |
| Sentinel-inspired | 89.63 / 1.46 | 94.24 / 1.18 | 75.78 / 1.50 | 51.55 |

The [replay audit](../results/transfer/transfer_audit.json) compared 55 splits, 1,856 inner records and 5,090 outer records. Every inner record and selected method matched. Only ARM seeds 43 and 45 changed, from 69.00% to 80.69% and 46.52% to 74.19%. Seed 44 now sets the minimum. No false-alert result changed. ARM has just ten benign tests per split. The mean gain of 1.97 points has a 95% paired architecture bootstrap range of 0.00 to 5.90 points, enumerating all 256 resamples and keeping seeds together. This describes four architectures and excludes selection uncertainty. The minimum is an observed extreme.

Across [layouts 5, 10 and 17](../results/transfer/breadth.csv), six of 2,340 records changed. Mean Mirai prefix coverage rose from 87.68% to 89.90% and minimum coverage from 43.68% to 69.16%. Mean and worst alerts stayed at 1.17% and 5.00%. Raw-window minimum coverage rose from 39.57% to 63.23%. Other family exclusions, corruption tests and matched scarce-support results were unchanged. See the [calibration breakdown](../results/transfer/final_table.csv). Layout 5 Mirai training traffic stayed at 22,953 bytes on average and mean detector size fell from 1,990.15 to 1,989.90 bytes. Clean detectors averaged 2,234 bytes. These are simulated message and serialized detector sizes.

## External evidence

### Feng

The [old raw endpoint failure](SUBMISSION.md#independent-device-study) remains. The filtered protocol holds out one of eight devices, uses 120 trusted benign epochs for reference and 120 more for calibration, then tests remaining recordings. Reference-relative centered ranks and absolute deviations produce 106 inputs. The fixed ridge model gives equal weight to each source and class. Smooth the projected score by adding one twenty-fourth of the difference from the current state, starting at zero and resetting after gaps. Alert above the larger of 0.25 and the calibrated cutoff. The [replay](../results/transfer/feng_replay.json) checks scalar and vector decisions after packing the coefficients. The 424 bytes cover 106 float32 weights versus 2,552 bytes for the prior 319 float64 weights. Both need local reference data. A span of 24 half-minute epochs can delay detection.

| Source supervision | Mean attack epoch hit | Minimum device hit | Mean alerts | Worst alerts |
|---|---:|---:|---:|---:|
| Previous multiscale labels | 50.68 | 11.79 | 1.10 | 5.00 |
| Fixed memory, labels | 52.21 | 35.96 | 0.37 | 2.94 |
| Fixed memory, peer proxy | 39.25 | 23.98 | 1.99 | 10.88 |
| Fixed memory, traffic proxy | 41.19 | 17.22 | 2.08 | 16.61 |

The [grid](../results/transfer/feng_memory.json) retains signed and absolute drift, five spans and three cutoff policies. Span 24 was added between 16 and 32 after exploration. The fixed choice improved two devices and lost ground on six, including 14.16 points on device 6. Inner device selection reached 57.37% mean hit but 3.43% mean and 20.08% worst alerts. We rejected that trade.

Some attack recordings on devices 3, 4 and 7 predate their benign references. For a second analysis, keep only tests strictly later than calibration, dropping 7,668 earlier attack epochs. The old and new supervised means were 45.49% and 45.26%, with minima of 0% and 0.42%. Device 7 retains only one attack condition. The matched recording result therefore supports a better worst-device trade on that protocol. It does not establish improved prospective mean detection. The Feng model stays separate from the program release.

### Secondary benchmark and alternatives

Use **N-BaIoT** for the secondary network transfer benchmark. The [89 capture hashes and results](../results/transfer/independent.json) cover nine devices. For each of seven recipients with Mirai, train on labeled benign and Gafgyt blocks from the eight other devices. No Mirai enters training. Use complete disjoint blocks of 16 successive rows within each file, averaging signed log features from 12 fixed columns. The first 120 benign blocks define the reference, the next 120 calibrate, and remaining benign blocks and all five Mirai files test. Layout 5 and seed 41 are fixed. Each device contributes equally to the mean.

| View | Mean block hit | Minimum hit | Mean alerts | Worst alerts |
|---|---:|---:|---:|---:|
| Signed thresholds | 85.16 | 47.18 | 2.48 | 11.63 |
| Absolute tail | 93.17 | 67.23 | 1.99 | 9.29 |
| Reference range | 99.92 | 99.63 | 0.66 | 1.32 |

The range view subtracts the largest reference absolute deviation, floored at one, from absolute median-centered deviations in units of the interquartile range floored at 0.1. Plain and guarded histograms tied. Counting exceeded dimensions alone reached 75.13% at 0.41% alerts. Excluding same-name vendor siblings retained at least 99.82% hit on the four applicable devices. Mean guarded detector size was 1,633 bytes and modeled training traffic 23,910 bytes. The representation was chosen after inspecting alternatives. Adjacent blocks share underlying traffic history, and different captures can differ for reasons unrelated to malware. This tests network preprocessing and histogram transfer with source labels. It provides no independent evidence of gains from proxy supervision or residual weighting.

The [Android control](../results/transfer/android.json) used CIC-InvesAndMal2019, five held-out categories, disjoint seeded benign partitions and log summaries of 12 numeric flow fields per application. We excluded seven unidentified inputs and 63 repeated keys. Guarded detection was 6.89% at 1.96% alerts. The [industrial control](../results/transfer/industrial.json) used X-IIoTID, three January source dates and 15 later eligible dates, with at least 1,000 examples per class per eligible day and up to 2,000 sampled training flows per source. Evaluation starts after the first 240 benign flows by timestamp. There were 223,589 network parse failures and 332 metadata failures. The [complete-case check](../results/transfer/industrial_complete.json) also dropped 896 rows missing host fields. Allowing those at recipients left the range view weak at 0.72% supervised detection and 0.93% peer detection. The [signed view](../results/transfer/industrial_signed.json) reached 11.22% supervised at 0.29% alerts. Neither dataset is a convincing replacement for paired program validation.

The shared raw directory also contained TwinView-IoT with paired malware but no matching paired benign executions in the inspected manifests, partial LinuxIoTMalware archives, LSPR24 event data and CICAPT-IIoT2024 phase data. No samples were executed. CICMalDroid-2020 and CIC-AndMal2017 were excluded while downloading.

## Reproduction and verdict

Use the Linux [preparation instructions](CONSISTENCY.md#reproduction) and [filtered Feng caches and bursts](TRANSFER_AUDIT.md#reproduction). The three additional numeric corpora are expected under ../datp-shared-data/raw relative to the repository. The following commands use archived neural runs from [the two comparison schedules](DEFAULT.md). Old checksum lists apply at their respective commits. The count-only table and complete-case industrial table are intermediate snapshots. Current scripts regenerate the retained rules.

~~~bash
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
uv sync --locked
sha256sum -c results/transfer/SHA256SUMS
uv run --locked python -m docs.validation.support_pool
uv run --locked python -m docs.validation.nested
uv run --locked python -m docs.validation.final_table
uv run --locked python -m docs.validation.breadth
uv run --locked python -m docs.validation.expanded_table --transfer
uv run --locked python -m docs.validation.transfer_audit
uv run --locked python -m docs.validation.feng_memory --filtered
uv run --locked python -m docs.validation.feng_replay --filtered
uv run --locked python -m docs.validation.independent
uv run --locked python -m docs.validation.transfer_controls
make check
make build
~~~

The original 60 CPU minutes were an upper bound for the initial candidate search. Jobs stop when their matrices finish. The full-batch neural run used an RTX 5060 Ti. The minibatch controls, compact aggregation and transfer analysis used CPU. The separate pytest session limit is 240 seconds.

**Reviewer assessment.** The methods contribution is a compact source-level decision about when to trust residual weighting and when to limit concentrated positive evidence. It preserves the measured clean and faulted operating points and corrects a specific failure with no new inference state. A methods submission is defensible with the development designation, all comparator qualifications, and the reported negative controls. Broad independent validation of paired cross-modal transfer remains unsupported. Four architectures, repeated development access, small benign tests and synthetic proxy faults limit claims about generalization. The forest still leads clean coverage and Sentinel-inspired slightly leads the matched random-flip mean. No hardware, privacy or adversarial-client guarantee is implied.
