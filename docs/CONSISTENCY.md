# Host supervision and DIAD consistency

19 December 2026 · Exploratory follow-up to [the early calibration study](FRONTIER.md)

**The compact detector gained coverage from host supervision on all three supported development architectures. DIAD performance depended heavily on how the flow files were split.** These findings apply to the protocols below. New profiles are opt-in. The earlier studies below keep their original settings and sealed artifacts.

Use the [searchable table](../results/scorecard.html) offline or the [CSV](../results/scorecard.csv). The 12,089 comparisons include 2,587 Strong, 7,473 Weak, 30 Mean only and 1,999 Unrated rows. See [the rating criteria](ROBUSTNESS.md#how-to-read-the-ratings). Rows include related settings and repeated controls. They are dependent observations.

The [transfer audit](TRANSFER_AUDIT.md) adds matched comparisons, low-support holdouts, source screening and continuous replay. The [weighting study](WEIGHTING.md) covers floors and proxy noise. The [submission evidence](SUBMISSION.md) covers the failed independent device replication, new supervised controls, component-level uncertainty, improved recovery, and ARM emulation. The comparisons below describe earlier protocols.

## Paired compact detectors

Train five quantized detectors with the existing sender checks and donor fallback. Average their window scores, then take the running mean since the current program started. Calibrate the combined score on trusted local benign programs. The traffic controls use the same uploads, ensemble size, layouts, episode boundaries and calibration procedure. The donor method also exchanges host summaries. All inference uses network windows alone.

Each block uses the same 15 supported recipient and split-seed pairs. The second uses five different layouts. Coverage averages the fraction of detected windows per malicious program. FPR is the fraction of benign programs with any alert. Rates are percentages. Matched coverage uses test labels to compare ranking at equal false-alert rates. It is a retrospective diagnostic.

| Layout block | Groups | Coverage | Minimum | Mean FPR | Worst FPR | Matched | Donor wins / ties / losses |
|---|---|---:|---:|---:|---:|---:|---|
| First | Guarded donor | 94.05 | 85.85 | 1.34 | 4.69 | 95.77 | — |
| First | Two-means traffic | 91.66 | 83.05 | 1.02 | 4.69 | 94.43 | 14 / 1 / 0 |
| First | Above-mean traffic | 92.02 | 83.89 | 1.02 | 4.69 | 94.64 | 14 / 1 / 0 |
| First | Traffic ranked to donor count | 93.27 | 85.02 | 1.13 | 4.69 | 95.12 | 14 / 1 / 0 |
| Second | Guarded donor | 94.03 | 85.97 | 1.13 | 3.91 | 95.83 | — |
| Second | Two-means traffic | 91.83 | 83.44 | 1.02 | 4.69 | 94.46 | 14 / 0 / 1 |
| Second | Above-mean traffic | 92.15 | 84.32 | 0.96 | 4.69 | 94.64 | 14 / 0 / 1 |
| Second | Traffic ranked to donor count | 93.30 | 85.14 | 1.07 | 5.47 | 95.10 | 13 / 1 / 1 |

The size control uses the positive count from the host policy, then ranks examples by traffic alone. This gives it extra information. Conversely, forcing donor groups to match the two-means count reduced first-block coverage to 91.66. Group size accounts for part of the gain. The remaining lift over the donor-count control was 0.77 and 0.74 percentage points with slightly higher mean FPR. MIPSel seed 42 tied the first time and lost by 0.15 points the second time. The [earlier high-noise and TON controls](FRONTIER.md) still limit claims outside this setting.

| Recipient | First donor | First size control | Second donor | Second size control |
|---|---:|---:|---:|---:|
| MIPS | 95.57 | 95.07 | 95.54 | 94.91 |
| MIPSel | 96.28 | 95.59 | 96.31 | 95.67 |
| x86 | 90.29 | 89.16 | 90.25 | 89.31 |

Search **swaps** and **swaps_extra** for single layouts, score averaging, running means, slower accumulation, randomized rankings and fixed count controls. The single-layout donor achieved 86.44 coverage at 1.25 FPR in the first block. Much of the absolute gain comes from accumulating scores.

### Deployment check

The [bundle replay](validation/bundle.py) encodes five existing compact detectors with a shared cutoff and lengths. It decodes network-only predictors, sums their scores and updates one running total and count per episode. Across 870 bundles, all 3,650,520 window decisions matched the offline comparison, including calibration windows. The two donor blocks averaged 11,351 and 11,307 bytes per bundle. Five model evaluations and explicit program resets cost more than the released single detector. This checks decision parity on the host machine. Device latency, memory, energy and reset reliability remain unmeasured. The DIAD boosted models use pooled labeled training and have no compact deployment claim.

## DIAD flow experiments

### Existing four recipients

Train a general attack classifier and an ARP-versus-benign classifier with labeled source windows alone. Average five boosted logit pairs, clip each channel to [−2, 4], and divide its cumulative sum by the number of observed flows plus 12. Take the larger of the ARP channel and the general channel minus 0.25. Add 0.05 to the benign population-tail cutoff. This setting was selected on the existing panels. Search **consensus capped k12_penalty0.25 0.05** in the table. The other studies include single models under **contrast** and additive feature histograms under **signatures**.

| Constructed recipient | Overall coverage | ARP coverage | Benign FPR |
|---|---:|---:|---:|
| 0 | 79.95 | 80.25 | 2.38 |
| 1 | 92.33 | 94.34 | 4.76 |
| 2 | 91.68 | 96.06 | 3.97 |
| 3 | 87.18 | 93.44 | 0.00 |
| Mean | 87.79 | 91.02 | 2.78 |

The weakest ARP recipient cleared 80% narrowly. Other attacks averaged 79.59 and the weakest recon result was 47.16. These recipients come from portions of the same recordings.

### Failed transfer to file endings

We fixed the above recipe before scoring the last 2,560 valid rows of each of four benign and two ARP flow files. These rows were outside the original file heads. The four original models averaged 98.30 ARP coverage and **100% benign FPR**. A second split holding out an ARP file and two benign files from fitting gave 60.00 coverage and 94.38 FPR. Reject the file-head model for transfer. The [underlying records](../results/followup/checkpoint.json) include both failures.

All six files contain backward timestamp steps. File position is a poor substitute for time. Every flow label reads `NeedManualLabel`. All DIAD scores here measure detection inside recordings assigned to attack or benign categories. Individual malicious flows have no verified ground truth.

### Timestamp-ordered recording split

After the failed transfer, we evaluated a separate ARP-only protocol. For each of eight pairings, exclude a complete ARP file and one benign file from model training. Sort each recording by timestamp with stable ties. Sample up to 20,000 rows per remaining file, average three boosted classifiers, and reserve the first quarter of the held-out benign file for local calibration. Evaluate the remaining benign rows and the held-out ARP file in separate nonoverlapping episodes. Drop incomplete trailing episodes. Time, text identifiers and labels are excluded from features. Use the same capped evidence, denominator offset and margin described above, with only the ARP channel.

| Flows per episode | Mean coverage | Minimum | Mean FPR | Worst FPR | Rating |
|---:|---:|---:|---:|---:|---|
| 16 | 75.23 | 66.46 | 2.99 | 6.64 | Weak |
| 64 | 88.23 | 83.91 | 2.04 | 5.56 | Weak |
| 128 | 92.07 | 89.44 | 1.89 | 3.84 | Strong |

The 128-flow score updates after each flow. Longer episodes retain more evidence and change both the benign denominator and calibration support. The test uses homogeneous recordings, completed flow features and offline timestamps. Mixed traffic, brief attacks and actual flow completion order could change performance. Two attack files recur across eight comparisons. The split tests transfer across recordings within DIAD and supplies no new sealed corpus. See the [recording counts and per-pair results](../results/followup/chronology.json).

## Prefix detectors

**The single residual model is the best size and coverage trade-off in this comparison.** It uses guarded host groups during training and only network windows during prediction. The [method](FINAL_RESEARCH_DESIGN.md#prefix-release-profiles) gives the four-fold supervision rule, class weights and wire format. The [full study](../results/followup/residual_host.json) covers layouts 5–9 and 10–14. Singles use the first layout of each block. These are two runs on the same 15 supported splits. ARM remains unsupported. The [CLI report](../results/followup/prefix_report.json) covers layout 5.

| Running score | Coverage % | Mean / worst benign-run alerts % | Residual wins / ties / losses on coverage |
|---|---:|---:|---:|
| Single residual | 95.12 | 0.93 / 3.13 | — |
| Five residual models | 95.17 | 0.94 / 3.13 | 4 / 19 / 7 |
| Original single donor | 93.97 | 1.23 / 5.47 | 23 / 6 / 1 |
| Traffic grouping | 91.60 | 1.04 / 5.47 | 30 / 0 / 0 |
| Traffic grouping with residual weights | 91.65 | 1.12 / 5.47 | 29 / 1 / 0 |
| Traffic ranking matched to donor count | 94.65 | 0.77 / 2.54 | 21 / 8 / 1 |
| Traffic-only soft distillation | 94.02 | 0.88 / 3.13 | 26 / 3 / 1 |

The single residual model averaged 95.95% on MIPS, 97.29% on MIPSel and 92.12% on x86. Traffic grouping reached 93.60%, 94.90% and 86.31%. The count-matched traffic control had fewer false alerts. Despite the `oracle` name it only uses donor group size. The [actual supervised controls](SUBMISSION.md#what-drives-the-gain) use source malware labels. The single residual model averaged 2,244 bytes versus 11,334 for five models. Its 26,684 training bytes include uploads, masks and donor delivery. The soft student needs 213,086 training bytes including teacher delivery, despite a similar 2,237-byte release.

### Noise and modality controls

In the paired simulations, balanced traffic and original host grouping stayed at or below 4.80% worst benign alerts at every tested epsilon from 1 to 16. Original traffic grouping reached 5.60% at 1, 4 and 8. Balanced host grouping reached 5.60% at 1. At epsilon 1 balanced traffic achieved 92.11% mean coverage and 85.00% minimum. Each setting reuses 15 splits with five repeats. Only simulations use reproducible noise. These stress tests provide no formal privacy guarantee.

The TON early-reference comparison favored traffic at all four sites, with source AUC 0.982–0.999 versus 0.810–0.855 for host features. Spread references improved host AUC to 0.886–0.932. Host supervision is most useful where it contributes information missing from traffic.

### Boundaries and deployment

The diagnostic resettable accumulator on layout 5 reached 93.38% coverage at 0.72% mean and 2.54% worst benign alerts for residual scores. It sacrifices coverage for fewer false alerts with known boundaries. The release uses the running mean.

The [C99 replay](../results/followup/deployment.json) checks 60 layout-block-one models at four chunk sizes with supplied and missing resets. All 2,014,080 window comparisons agreed with Python. The single residual model used up to 6,418 bytes for decoded storage and state. Median host time per window across fit medians was 194.4 ns versus 951.6 ns for five models. Each fit used 101 ordered passes. These are host timings. Energy estimates and storage counts do not establish device power, stack usage or latency.

12,812 of 12,816 development programs have exactly 16 windows. The 16-window cap recovers most missed boundaries in this setting. With every reset missing, the capped model still reached 26.79% worst benign-run alerts versus 100% uncapped. Dropping half the windows gave 94.59% coverage among retained windows but only 47.56% against all original malicious windows. One episode lost every window.

Where boundaries are unavailable, `residual-window` and `traffic-soft-window` use separate thresholds calibrated on raw program maxima. Layout 5 reached 86.21% and 80.29% coverage with 1.01% and 0.95% mean benign-run alerts. Worst rates were 3.20% and 3.03%. Minimum coverage fell to 69.48% and 56.85%. The test still measures alerts per original program, so an arbitrary deployment stream needs its own evaluation.

## DIAD streams

The [recording study](../results/followup/diad_arp.json) pairs two ARP and four benign files eight ways. Labels describe entire recordings. Ordering by timestamp plus duration in microseconds estimates completion time from coarse timestamps. Packet exports lack a wall clock to verify interval labels. Unsorted file endings still failed. The supervised gradient-boosting model uses labeled sources. Adaptation uses four contiguous held-out folds of the initial benign quarter, with later calibration folds available during fitting. It requires trusted benign data and no recipient attack labels. The remaining benign rows form the test set.

For homogeneous episodes, cells report mean coverage (minimum) and mean benign-episode alerts (maximum) in percent. A Strong mean can mask a pairing below 80%.

| Protocol and variant | w=16 cov (min) / FPR (worst) | w=64 cov (min) / FPR (worst) | w=128 cov (min) / FPR (worst) |
|---|---:|---:|---:|
| `comp_crossfit_hgb prefix_k12` | **80.05 (74.60) / 2.39 (4.44)** Strong | **90.93 (87.13) / 2.00 (3.49)** Strong | **93.69 (91.71) / 1.53 (4.65)** Strong |
| `comp_crossfit_hgb resettable_fs` | 78.80 (73.67) / 2.40 (4.49) Weak | **90.43 (86.73) / 1.98 (3.49)** Strong | **92.80 (90.56) / 1.22 (2.42)** Strong |
| `comp_src_hgb prefix_k12` (source-only) | 77.23 (70.46) / 2.36 (4.39) Weak | **89.74 (85.63) / 1.80 (3.64)** Strong | **92.93 (90.62) / 1.36 (3.64)** Strong |
| `compact_summary` (39.9 kB int8 table) | 50.61 (23.88) / 0.28 (1.01) Weak | 76.68 (47.23) / 0.21 (0.65) Weak | **84.62 (62.22) / 0.13 (0.65)** Strong |

At a fixed 60 seconds, the source-only prefix reached 92.08% coverage with 1.44% mean and 3.48% worst benign alerts across six valid pairings. On the original four recipients the dual-channel model at penalty 0.25 reached 94.93% ARP, 85.16% reconnaissance and 91.52% overall coverage at 3.17% mean and 4.76% worst benign alerts. These panels reuse recordings and follow model selection.

### Synthetic onset and recovery

The [continuous replay](../results/followup/continuous.json) inserts 16, 64 or 128 ARP flows between two 256-flow benign segments, with 40 trials per pairing. A hit requires a new alert during the attack. Background rates count alert starts on uninterrupted benign recordings and average the eight rates. The same background appears at all widths.

[Restart-aware calibration](../src/fedcueguard/learning/stream_calibration.py) takes the larger strict cutoff from continuous and independently restarted benign 64-flow blocks. Both policies add 0.07 in this experiment. The accumulator runs through each entire trial.

| Adapted policy | Mean / worst starts per hour | New hits at 16 / 64 / 128 out of 320 | Trials with prior alerts at 16 | Hits after clean prefixes at 16 |
|---|---:|---:|---:|---:|
| Continuous calibration | 7.70 / 23.58 | 315 / 320 / 320 | 244 | 75 of 76 |
| Restart-aware calibration | 0.63 / 1.91 | 295 / 320 / 320 | 5 | 291 of 315 |

Restart calibration reduced mean starts by 91.8%. Short-attack flow coverage fell from 61.04% to 43.48%. At 64 and 128 flows it reached 82.96% and 88.86%. Recovery remains poor. At 16 flows, 271 of 320 suffixes contained alerts, including alerts continuing from the attack. Requiring three consecutive crossings above the calibration maximum plus margin lowered the rate to 0.22 per hour but caught only 230 short attacks. Source-only restart calibration caught 293 short attacks at 1.29 starts per hour. These exploratory comparisons do not measure live onset latency.

## External replication

The [CICIoMT replay](../results/followup/confirmation.json) refits on labeled CICIoMT training data. Earlier evaluation already used all 1,744 ARP test rows and 4,000 benign rows. The adapted model used 9,401 benign calibration rows and 28,206 later test rows. It reached 94.50%, 98.96% and 99.46% coverage with 2.50%, 1.82% and 2.27% benign alerts at 16, 64 and 128 flows. Source-only benign alerts reached 9.5–11.1%.

Restart calibration detected 30/30, 27/27 and 13/13 synthetic attacks with one prior-alert trial at each width and zero alert starts on the uninterrupted benign test sequence. Every suffix still contained alerts. This is a reused-file replication. Independent confirmation remains open.

On UNSW, instantaneous ARP imbalance detected all 30 attacks with 93.67% full coverage and 0.16% mean / 1.20% worst benign alerts. Accumulation failed on two devices. Keep the instantaneous rule for these direct counters. TON host and network rows lack the program pairing needed to replicate the residual detector.

## Reproduction

Follow [input preparation](EXPERIMENTS.md#inputs-and-replay) first. The current studies require development programs, TON, the six DIAD flow files and packet exports, CICIoMT and UNSW. Run from the repository root with a C99 compiler.

```bash
set -e
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
uv run --locked fedcueguard residual
for study in residual_host deployment diad_arp continuous confirmation verify_prefix
do
    uv run --locked python -m docs.validation.$study
done
```

Use `uv run --locked python -m docs.validation.diad_arp --recompute` to force a score refit before continuous replay. Compare `outputs/*.json` with [published records](../results/followup/) and `outputs/reports/residual.json` with [the current three-profile report](../results/final/prefix_report.json). Timing varies by host. The scorecard reads the published files. Rebuild with `uv run --locked python -m docs.validation.scorecard`.

For the earlier studies, contrast supplies logits to consensus. See [FOLLOWUP](FOLLOWUP.md) for the sealed replay.

```bash
for study in swaps signatures contrast consensus checkpoint chronology
do
    uv run --locked python -m docs.validation.$study
done
uv run --locked python -m docs.validation.swaps --extra
```
