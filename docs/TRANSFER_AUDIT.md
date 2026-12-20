# Transfer, cost and recovery

[Current release evidence](DEFAULT.md) covers guarded program and window scoring, new source faults, family holdouts and two training schedules for four neural controls. Earlier experiments below retain their own protocols.

20 December 2026 · [Submission evidence](SUBMISSION.md) · [Scorecard](../results/scorecard.html) · [Weighting analysis](WEIGHTING.md)

**Write the paper around compact, traffic-only inference from paired source executions.** A larger forest detects more of each attack. Traffic-only training can beat residual weighting when the dominant malware family disappears. Independent device recordings remain difficult. All new experiments reuse development data or previously explored recordings. They inform model design and cannot serve as an untouched confirmation.

## Matched competitors

The [810 comparator records](../results/followup/challengers.json) and [420 size and teacher controls](../results/followup/budget_controls.json) cover the same 15 supported architecture and seed pairs. Each method sees either the same guarded source proxy or the actual source labels. Training uses no recipient data. All use network-only test windows, the program prefix mean, strict local calibration on benign maxima, and the same tests. Coverage averages the fraction of windows alerted within each malicious program. FPR counts benign programs with any alert. Each rotation has equal weight. The compact rows average two layouts per rotation. Other methods fit once per rotation, with repeated checkpoints for the neural methods. No test checkpoint selection enters the table.

| Method | Proxy coverage % | Proxy FPR % | Worst % | Label coverage % | Label FPR % | Proxy training B | Proxy release B |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Residual](SUBMISSION.md#what-drives-the-gain) | 95.12 | 0.93 | 3.13 | 95.13 | 1.01 | 26,684 | 2,244 |
| Local forest ensemble, depth 12 | 95.94 | 1.70 | 3.39 | 95.98 | 1.64 | 1,812,665 | 1,812,360 |
| Boosted host teacher, 50% blend | 94.21 | 1.21 | 4.69 | 94.21 | 1.21 | 34,280 | 2,242 |
| Boosted host teacher, soft targets only | 94.10 | 1.18 | 4.69 | 94.09 | 1.18 | 34,280 | 2,242 |
| FedAvg | 92.11 | 0.98 | 3.39 | 91.69 | 0.87 | 6,242,713 | 20,816 |
| FedAvg, 12 hidden units | 84.95 | 1.99 | 6.78 | 85.06 | 1.93 | 607,513 | 2,032 |
| FedAvg, 4 hidden units | 72.90 | 1.23 | 5.47 | 72.95 | 1.18 | 204,313 | 688 |
| FedProx, μ = 0.1 | 89.38 | 1.36 | 5.08 | 89.32 | 1.25 | 6,242,713 | 20,816 |
| FedProx, μ = 1 | 77.39 | 1.17 | 3.91 | 77.25 | 1.12 | 6,242,713 | 20,816 |
| FedMD adaptation | 91.40 | 1.84 | 5.93 | 91.76 | 2.00 | 757,713 | 206,752 |
| Sentinel adaptation | 89.49 | 1.35 | 5.08 | 88.99 | 1.30 | 6,242,713 | 20,816 |

The proxy forest gains 0.82 percentage points in coverage and costs 0.77 points in FPR. Its stated representation is about 808 times the residual release size. An optimized tree codec could narrow that gap. The smallest neural student is smaller than FedCueGuard and reaches zero coverage in at least one rotation. Minimum proxy coverage for full FedAvg is 77.60%, versus 88.21% for residual. These are descriptive differences. The [component intervals](SUBMISSION.md#statistical-interpretation) cover earlier comparisons only.

### What the implementations measure

- [FedAvg](https://proceedings.mlr.press/v54/mcmahan17a) and [FedProx](https://proceedings.mlsys.org/paper_files/paper/2020/file/1f5fe83998a09396ebe6477d9475ba0c-Paper.pdf) use all sources, window-count averaging and one shuffled epoch per round. FedProx adds μ/2 times the squared distance to the incoming model. Each local optimizer restarts each round. The MLP uses 64, 32 and 16 ReLU units, two output logits, effective-number class weights with β = 0.999, AdamW at 0.003 and batches of 512. Inputs use signed log-one-plus magnitude. Tiny models replace the hidden stack with one layer. Round 50 is reported alongside checkpoints 1, 5, 10 and 25 in the scorecard. Proxy FedAvg rose from 75.61% at round 10 to 92.11% at 50. All 510 earlier records through round 10 including forests matched on rerun.
- The [FedMD](https://arxiv.org/abs/1910.03581) adaptation designates 64 windows per source as shared alignment data, excluding them from private optimization. This can split source programs. Sharing those windows relaxes the data boundary. Three different widths train privately once, then alternate mean-logit matching and private cross-entropy. The released model averages their probabilities. No independent public pretraining set was assumed.
- The [Sentinel paper](https://doi.org/10.1109/JIOT.2026.3650848) and [public implementation](https://github.com/GURPREET-WEB/Sentinel) informed the binary control. It keeps a double-width mentor at each source, projects its middle layer onto the student, combines class-weighted losses, bidirectional temperature-scaled KL (0.2) and MSE plus half cosine distance (0.08), and averages unit directions scaled by mean update norm. Temperature is 3 × 0.95^(round/10). The global student goes to an unseen recipient. Fixed loss weights, no memory bank or server momentum, a common optimizer schedule and no recipient personalization make this a mechanism comparison. It does not reproduce the authors' full system.
- The forest averages three local 32-tree balanced forests with equal source weight. Both depths 4 and 12 are recorded. The privileged-information control cross-fits a balanced gradient-boosted host classifier in four folds per source, then distills its probability or a half-label blend into the compact traffic histogram. This extends the [logistic teacher](SUBMISSION.md#what-drives-the-gain). It tests generalized distillation, without fitting an SVM+ objective.
- **Accounting.** Compact models use encoded payloads including masks, class masses and donor costs as applicable. Other models use logical bytes. FedAvg, FedProx and Sentinel count 32-bit model tensors each way per source per round. The forest counts the node and value arrays once. FedMD counts the shared pool delivered to each source, both logit directions and final model collection, assuming the pool is already staged. Neural and tree releases add eight threshold bytes. Proxy rows add mean donor traffic of 312.6 B to training. No headers for transport, framework serialization, optimizer state, runtime code, privacy protocol or compression are estimated. These are model and training comparisons, not measured link traffic.

## Simultaneous architecture and family holdouts

The [component experiment](../results/followup/family_transfer.json) reuses each source manifest after excluding every component containing the withheld family anywhere and all selected recipient components. It reruns sender screening. Each recipient supplies one representative per available target attack component and separate pure benign groups. Benign selections are fixed across families per rotation. Seeds 41–45 vary representatives and source composition. Layout 5 is fixed. The all-family reference also removes recipient test components from sources. Its test population differs from the primary experiment.

| Withheld | Target components by ARM / MIPS / MIPSEL / x86 | Residual % | Plain donor % | Guard % |
|---|---|---:|---:|---:|
| Mirai | 354 / 209 / 189 / 243 | 65.32 | 88.03 | 88.03 |
| DarkNexus | 12 / 13 / 7 / 9 | 94.01 | 92.62 | 93.67 |
| Gafgyt | 3 / 8 / 10 / 6 | 99.74 | 99.74 | 99.74 |
| Generic | 8 / 1 / 2 / 3 | 96.17 | 95.94 | 96.17 |
| Tsunami | 2 / 0 / 0 / 0 | 100.00 | 100.00 | 100.00 |
| All families eligible | pooled within recipient | 92.51 | 91.48 | 92.02 |

The final calibration uses 100 benign components and 100 benign tests per non-ARM target. ARM has 69 usable benign components. Using 59 for calibration leaves ten tests. One mistake means 10% FPR. ARM all-family residual coverage was 81.51% with one false alert over five overlapping ten-test splits. All 15- and 30-component calibrations abstained. The files also report 59-component calibration elsewhere. No missing Tsunami targets count as successes. Generic is a label bucket. Repeated splits reuse groups and the tiny families cannot establish broad transfer. Execution order has no verified collection chronology for temporal malware holdouts.

**Mirai is the material failure.** Residual coverage by architecture was 44.98%, 63.34%, 76.40% and 76.59%. The [source guard](WEIGHTING.md#proxy-corruption) reached 68.11%, 96.14%, 97.10% and 90.77%. Its mean FPR rose from 0.55% to 1.50% while the worst fell from 8% to 5%. Traffic-soft reached 85.99% at 0.60% FPR. Plain traffic reached 88.77% but worst FPR was 10%. Uniform donor masses alone matched the guard in aggregate. Removing Mirai also reduces positive source support, so this experiment mixes family shift and scarcity.

### Matched source counts

The [support control](../results/followup/support_control.json) keeps the same recipient tests and calibration, identical benign sources and the same attack count at each source. Draw positives again from eligible disjoint components, now allowing Mirai. Across the 20 rotations, 321 of 349 source attack selections were Mirai, versus zero in the holdout. These are selections across repeated fits, not unique samples. Each rotation had just 9–23 attack examples in training.

Residual coverage moved from 65.32% to 65.72% and mean FPR fell from 0.55% to 0.05%. Plain donor coverage moved from 88.03% to 88.63%. **Restoring Mirai at the same low support did little for mean coverage.** The evidence points to scarcity as a major contributor. It cannot isolate every effect of family composition or establish a minimum safe sample count. Use the low-support fallback comparison in the main paper.

## Feng and the next dataset

**Keep Feng as a negative external result. Do not add another traffic-only collection to the primary paper.** It answers a useful question about failure across sensors. The [original protocol](EXTERNAL_PROTOCOL.md) and the [failed primary contrast](SUBMISSION.md#independent-device-study) stand. Here we test richer measurements and longer history after seeing the failure. These rows score the end of each completed 30-second episode. They cannot replace prefix coverage.

The [extraction](validation/bursts.py) verifies source files, omits both directions of ports 22 and 5000–5010, and checks each epoch's retained packet count against the existing extraction. Features include gap quantiles, bursts separated by more than 10 ms, 100 ms bin occupancy, packet-size dispersion, service direction by low port, and counts of distinct endpoints and ports. No endpoint value, timestamp or recording name enters a model. We keep the original ambiguous-time exclusion. Some malware recordings on devices 3, 4 and 7 predate the normal recording. This is offline reference transfer. History uses only past and current contiguous epochs, with resets on timestamp gaps. There were no contiguous cross-condition joins.

| [Device-held-out control](../results/followup/feng_shift.json) | Reference + calibration | Mean hit % | Mean FPR % | Worst FPR % |
|---|---|---:|---:|---:|
| Shrinkage distance | 60 + 60 | 21.31 | 2.34 | 6.14 |
| Boosting, log packet features | 60 + 60 | 24.16 | 1.28 | 3.07 |
| Boosting, robust scaling | 60 + 60 | 25.53 | 1.35 | 4.47 |
| Boosting, device ranks | 120 + 120 | 29.40 | 1.48 | 4.20 |
| Boosting, 4 epochs | 120 + 120 | 40.47 | 0.78 | 3.36 |
| Boosting, 16 epochs | 60 + 60 | 56.43 | 8.42 | 15.92 |
| Boosting, 16 epochs | 120 + 120 | 45.37 | 1.25 | 7.95 |
| Extra trees, 16 epochs | 120 + 120 | 47.38 | 1.78 | 10.88 |

The four-epoch model gives the highest mean hit among these supervised sweeps that stayed below 5% FPR on every device. Its device hit rates ranged from 4.1% to 92.6%. All eight devices contribute equally. The larger reference leaves 1,943 benign tests versus 2,903 originally, with 29,389 malware-condition episodes in both. These are recording labels, and adjacent episodes remain dependent.

The [compact ablation](../results/followup/feng_compact.json) uses 120 + 120 epochs and 12 features at three thresholds within the detector's input budget. History models use packet count, destination and destination-port diversity, mean packet size, longest burst and median gap, plus their trailing means. The single-epoch alternative uses six additional instantaneous features. This changes feature composition as well as history. At 16 epochs peer residual reached 13.76% versus 11.54% traffic residual, winning on five of eight devices. Plain peer reached 15.10% and source-label residual reached 40.38% with 12.50% worst FPR. The apparent peer benefit reverses at four epochs, 8.60% versus 11.14%. No compact arm passed the original performance target.

A [nested source-only screen](../results/followup/applicability.json) tested whether to proceed at all. Exclude the outer recipient, train on six devices and rotate the seventh for validation. Require at least 80% mean inner hit and at most 5% FPR in every inner fold. The best inner means across outer recipients were 28.89% for robust scaling, 42.75% for four epochs and 53.19% for 16 epochs. **All 24 decisions abstained.** This screen needs labeled validation sources and was designed after exploration. The outer numbers above are diagnostic results without the screen. There is no measurable accepted-case accuracy.

### Acquisition criteria

Require benign and malicious executions sampled under comparable conditions, linked host telemetry and gateway-observable traffic, execution boundaries, component identifiers for deduplication, and enough independent benign runs for disjoint reference, calibration and tests. Preserve raw timestamps for a temporal study. Freeze the feature map, fallback, endpoint and acceptance rule before opening held-out results.

- [IoT-23](https://www.stratosphereips.org/datasets-iot23) has 20 malicious captures and three benign captures on different devices. It cannot establish the paired training claim.
- [Linux IoT malware traces](https://zenodo.org/records/22697306) cover useful architectures and recent samples. The described static features and system-call traces do not establish a paired benign and gateway-traffic population.
- [CICMalDroid 2020](https://www.unb.ca/cic/datasets/maldroid-2020.html) would change the application platform to Android. That could support a separate cross-platform study after checking raw alignment.

None of these candidates supplied a verified like-for-like independent replication. The dataset search is not exhaustive. Removing Feng would conceal the clearest evidence of limited transportability.

## Continuous recovery

The [long replay](../results/followup/long_replay.json) tests 37 policies on eight DIAD file pairs and one CICIoMT adaptation. For width w, insert disjoint attack blocks sampled evenly across the positive file after the first 256 flows in successive 512-flow benign blocks. Keep the rest of the benign file. Each policy sees one continuous score stream with no boundary flags or resets between attacks. Score starts during each burst, delay in flows among hits, total alerted attack flows, and alerted flows over the following 256 benign flows. Separately replay the uninterrupted benign file. Pairings reuse captures and widths overlap. These are constructed trials, not independent incidents. DIAD background hours are estimates.

| DIAD, 16 flows | Onsets / 1,160 | Active attack % | Alerted suffix flows | Mean starts/h |
|---|---:|---:|---:|---:|
| Restart-aware | 934 | 36.47 | 6,292 | 0.628 |
| Previous fast | 1,055 | 43.88 | 1,999 | 0.896 |
| Paired, 3 negatives | 1,064 | 44.72 | 1,999 | 0.896 |
| Paired, 2 negatives | 1,064 | 42.70 | 991 | 0.870 |
| Paired, 1 negative | 1,064 | 35.06 | 139 | 0.953 |
| Paired, strong negatives at −2 | 1,064 | 44.48 | 1,642 | 0.891 |

**Promote the two-negative option for onset and reset experiments.** Use `PairedFilter(cut, span=2)` from [long_replay.py](validation/long_replay.py) on the same raw specialist logits. It retains the slow accumulator and strict single-logit trigger above 4.5. Two consecutive logits above 3.5 also trigger a flag. Only slow state drives the negative reset streak. Keep one instance across chunks. Neither fast condition feeds back into the accumulator. The two-negative option preserved all previously detected onsets at all four widths in this replay. At 8 flows it rose from 823 to 843, at 32 from 1,137 to 1,138, and at 128 it held 854/855. Median and 90th percentile delay among 16-flow hits remained 4 and 11 flows. CICIoMT held 52/55 and reduced the suffix count from 106 to 52 with one background start. No IoMT hourly rate is available.

**Sustained coverage costs matter.** At 128 flows the two-negative option drops from 77.19% to 66.52% active coverage. For a compromise, `StrengthFilter(cut, -2)` requires two consecutive logits at or below −2 to shorten the usual three-negative reset. It retains 75.87% at that width. The three-negative paired option holds 77.33%. A calibration-maximum trigger plus one unit of margin missed 74 previous 16-flow hits. A multiscale scan at the calibration maxima raised starts to 3.65/h. Immediate clearing sacrifices too much within-attack evidence for a general default.

The [earlier slice replay](../results/followup/paired_check.json) separately checks the old protocol. Paired reset at two preserved 317/320 first-slice hits and improved middle plus last hits from 152 to 154/224. Combined suffix flows dropped from 867 to 399. With four benign flows between bursts, second onsets rose from 451 to 473/544. IoMT retained 30/30 initial hits and improved second hits from 27 to 30/30. These recordings were used during exploration. Confirm on independently annotated starts and ends before making claims about real recovery latency.

## Reproduction

Run the [existing preparation, logits and Feng steps](SUBMISSION.md#reproduction) first, including filtered and unfiltered caches. Run from the repository root under Linux with the locked environment. The experiments use CPU execution. The reference release, sealed records and study configuration remain unchanged.

```bash
set -e
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for study in challengers budget_controls family_transfer support_control weight_study proxy_guard \
             bursts feng_shift feng_compact applicability long_replay paired_check
do
    uv run --locked python -m docs.validation.$study
done
for study in challengers budget_controls family_transfer support_control weight_study proxy_guard \
             feng_shift feng_compact applicability long_replay paired_check
do
    cmp "outputs/$study.json" "results/followup/$study.json"
done
uv run --locked python -m docs.validation.scorecard
make check
make build
```

`bursts` produces local feature arrays only. The other eleven commands produce JSON files. Floating-point results can differ across libraries or processors. Compare metrics, split identities and flags if exact file comparisons fail. The scorecard reads published files. Arm emulation is a separate earlier study. No physical device is needed for these commands.
