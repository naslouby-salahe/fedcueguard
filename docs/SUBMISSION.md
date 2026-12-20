# Submission evidence and limits

> The [final transfer study](FINAL_TRANSFER.md) updates the guarded fallback, Mirai comparisons, external evidence and reviewer assessment. The results below describe the earlier implementation.

[Current release evidence](DEFAULT.md) covers guarded program and window scoring, new source faults, family holdouts and two training schedules for four neural controls. Earlier experiments below retain their own protocols.

See [the final reviewer verdict](FINAL_PHASE.md#reviewer-verdict) for the guarded release and scope of submission. The earlier comparisons below remain the historical record.

20 December 2026 · [Literature review](NOVELTY.md) · [Scorecard](../results/scorecard.html) · [CSV](../results/scorecard.csv)

**Ready to write a focused methods paper.** The evidence supports a small traffic detector learned from distributed paired executions under a specific calibration protocol. The independent device experiment failed. Submitting a broad claim of general IoT malware detection would be premature.

The [new transfer and cost audit](TRANSFER_AUDIT.md) adds federated comparisons, simultaneous family and architecture exclusions, richer Feng features, source-only screening and long replay. The [weighting analysis](WEIGHTING.md) derives the floor bounds and shows why errors in the proxy can reverse the gain. Restoring Mirai at matched low source counts barely moved coverage. Discuss [source support](TRANSFER_AUDIT.md#matched-source-counts) alongside family transfer. Treat the older recovery results below as baselines.

## What drives the gain

The [840 fits](../results/followup/mechanism.json) cover 28 arms on layouts 5 and 10 of 15 supported development rotations. The same recipient programs, architecture splits and benign calibration rank are used within each comparison. Uniform or class-mass pooling refers to aggregation across sources. FPR counts benign runs with any alert. Coverage averages the fraction of malicious windows flagged within each program. All table rates are percentages.

| Training rule | Coverage | Minimum | FPR | Worst FPR |
|---|---:|---:|---:|---:|
| Traffic grouping, equal pooling | 91.60 | 81.77 | 1.04 | 5.47 |
| Traffic grouping, residual weights and mass pooling | 91.65 | 82.29 | 1.12 | 5.47 |
| Traffic ranking using donor group size, residual weights | 94.65 | 86.68 | 0.77 | 2.54 |
| Donor groups, equal pooling | 93.97 | 85.97 | 1.23 | 5.47 |
| Donor groups, mass pooling | 94.44 | 87.38 | 1.18 | 3.94 |
| Residual weights, equal pooling | 95.11 | 87.85 | 1.00 | 4.69 |
| **Released residual rule, mass pooling** | **95.12** | **88.21** | **0.93** | **3.13** |
| Linear absolute error | 95.19 | 88.56 | 0.91 | 2.56 |
| Uncertainty weight using 4p(1−p) | 95.34 | 88.80 | 1.14 | 3.42 |
| Quartic error | 94.97 | 88.09 | 0.87 | 3.13 |
| Easy examples emphasized | 93.96 | 86.09 | 1.21 | 4.69 |
| Squared error without floor | 43.00 | 0.00 | 0.11 | 0.82 |
| Soft proxy probabilities only | 93.69 | 85.61 | 1.15 | 4.69 |
| Equal mix of hard proxy and traffic probabilities | 93.96 | 86.20 | 1.16 | 4.69 |
| Labeled host logistic teacher | 94.21 | 86.91 | 1.21 | 4.69 |
| Equal mix of labeled teacher and source labels | 94.30 | 87.03 | 1.21 | 4.69 |
| Actual source malware labels | 94.45 | 87.38 | 1.21 | 4.69 |
| Actual source labels with residual weights | 95.13 | 88.21 | 1.01 | 3.13 |

**Correction.** The earlier `oracle_resid_cnt` arm ranks traffic by the donor-positive count. It has no malware labels. The new `source_labels` arms use real training labels. The privileged logistic teacher uses balanced source-specific, four-fold predictions from host features. All these students use the same compact tables. The source labels and additional privileged controls never enter the deployed residual training path.

Ten within-group probability permutations preserved weight distributions while breaking their assignment to programs. Coverage fell to 94.35–94.57%. Correct assignment matters. Simply changing pooling from equal to mass weighting without residuals gained 0.46 points. With residuals the pooling difference was 0.013 points. The floor prevents a severe loss of coverage in these experiments.

The [additional 1,050 fits](../results/followup/layout_check.json) test layouts 15–24 on the same 15 splits. Linear weights retained a coverage edge of 0.08 points over squared weights (95.19 vs 95.10), but had higher mean and worst FPR (1.01 / 3.79 vs 0.99 / 3.42). Uncertainty weights reached 95.29 with 1.21 / 4.92 FPR. Quartic weighting breached 5% on at least one fit. Keep the existing default. No one exponent dominated both endpoints. More layouts measure sensitivity to feature grouping, not independent generalization.

### Statistical interpretation

[Paired estimates](../results/followup/uncertainty.json) use 5,000 draws of independent exponential weights for 1,329 distinct similarity components represented in the test sets. Within a draw the same component weight follows every program across models, layouts and seeds. Normalize separately within each fit and class, then average the 30 paired differences equally. The 2.5th and 97.5th percentiles measure conditional sensitivity to the sampled test mix. Models, thresholds and architectures stay fixed. Intervals exclude training and selection uncertainty and have no multiplicity adjustment.

| Residual minus comparator | Coverage difference, points | 95% conditional interval |
|---|---:|---:|
| Ordinary traffic | +3.517 | +2.455 to +4.832 |
| Traffic with residuals | +3.465 | +2.424 to +4.790 |
| Donor-count traffic ranking with residuals | +0.473 | +0.256 to +0.764 |
| Original donor | +1.147 | +0.677 to +1.784 |
| Donor with mass pooling | +0.682 | +0.368 to +1.127 |
| Residual with equal pooling | +0.013 | −0.153 to +0.173 |
| Labeled host teacher | +0.913 | +0.516 to +1.456 |
| Labeled residual | −0.014 | −0.041 to −0.002 |

Against residual traffic grouping, the gain was 2.50 points on MIPS, 2.29 on MIPSel and 5.60 on x86. Against ordinary traffic, the FPR difference was −0.109 points with interval −0.653 to +0.418. There is insufficient evidence to claim a consistent FPR reduction. The labeled residual result is numerically close and does not establish equivalence. The three supported architectures are too few for a reliable population-level inference across architectures.

### Central supervised comparison

[Forty-five centralized fits](../results/followup/central.json) used labeled source windows, class balance, cumulative mean probabilities and the same recipient calibration and test runs. Logistic regression used signed-log scaling. The forest used 100 trees with maximum depth 12. Histogram gradient boosting used 100 iterations and 31 leaves.

| Model | Coverage | Minimum | FPR | Worst FPR |
|---|---:|---:|---:|---:|
| Logistic regression | 89.34 | 54.51 | 1.46 | 4.00 |
| Random forest | 95.34 | 86.11 | 1.18 | 3.94 |
| Histogram boosting | 94.30 | 80.23 | 1.57 | 3.45 |

The forest led average coverage by 0.22 points. FedCueGuard had better minimum coverage and fewer false alerts on this comparison. The forest assumes centralized labeled data. The residual release averages 2,244 deployment bytes and 26,684 training payload bytes. These counts exclude transport overhead, local data collection, preprocessing and secure aggregation.

## Independent device study

[Protocol](EXTERNAL_PROTOCOL.md) · [182-file manifest](validation/feng_files.json) · [Raw traffic results](../results/followup/crowdsensing.json) · [Complete-episode controls](../results/followup/external_controls.json)

The [Feng dataset](https://doi.org/10.57760/sciencedb.25380) was collected independently on eight Raspberry Pi devices. We used V2 packet metadata and resource logs. The public 32-feature table includes socket calls that a network gateway cannot directly observe. Using the raw logs avoids calling such features network traffic. All file sizes and provider checksums were verified. No raw logs, addresses or binaries are distributed here.

The plan was committed at `7f318bb` before the first fit. We inspected schemas and timestamps during preparation. The two device 8 recordings assigned to conditions 2 and 3 had overlapping timestamps and identical aggregate measurements. Both sets of 479 ambiguous epochs were removed. Repeated packet bins within one condition use the first available copy. One malformed host row was skipped. The logs lacked aligned host summaries for 139 additional source epochs. These epochs were excluded from source fitting. Recipient traffic evaluation requires no host rows.

Each device uses its first 60 normal 30-second episodes for feature normalization, the next 60 for recipient calibration, and subsequent normal plus malware conditions for testing. Across held-out devices this gives 2,903 benign and 29,389 malware-condition test episodes. Conditions identify recordings, not verified malicious activity within each window. Sequential epochs are dependent. Protocol supervision includes trusted normal reference data.

Each five-second summary counts packets, bytes, protocol classes, size groups, selected service ports and maximum length. Absolute deviations from reference medians use an interquartile scale floored at one. Subtract 0.5, 2 and 8 to get 36 traffic features. The initial five-cut encoding exceeded the 39-column detector limit and was rejected before scoring. Host features use five cuts on 12 CPU, memory, I/O and scheduler fields. Each source computes a fixed-point host moment against traffic deviation. The largest other source projects its direction onto local host indicators. The simplified positive-alignment check used traffic fallback in 19 of 56 decisions. The experiment preserves cross-fitting, weighted table exchange, layout 5, seed 41 and calibration. It replaces the program-specific feature extractor and sender guard. This is a method transfer test on independent data, not an unchanged-binary validation.

| Rule | Mean coverage | Mean FPR | Worst FPR |
|---|---:|---:|---:|
| Peer residual | 0.09 | 0.03 | 0.28 |
| Traffic residual | 0.61 | 1.17 | 4.35 |
| Local host residual | 0.20 | 0.87 | 6.65 |
| Labeled compact residual | 0.00 | 0.07 | 0.28 |
| Direct traffic deviation | 0.68 | 2.03 | 7.52 |

**The primary contrast failed.** Peer residual coverage was zero on seven devices. Such low false alerts reflect near silence. The labeled compact control also failed. Host grouping alone cannot explain the failure.

The [filtered rerun](../results/followup/crowdsensing_filtered.json) excluded packets touching port 22 or ports 5000–5010, a sensitivity check for capture-related traffic. The packet timeline stayed fixed. Peer residual remained at zero and traffic residual reached 1.26% coverage. [Richer packet summaries](../results/followup/external_controls_filtered.json) used totals, dispersion and ratios. At the end of an episode, supervised boosting detected 16.70% before filtering and 22.45% after filtering, with worst FPR of 3.35% and 4.86%. Nearest-neighbor detection reached 21.46% after filtering but exceeded 10% worst FPR. Isolation forests and direct deviation controls also failed.

With recipient **host measurements**, supervised boosting reached 74.77% episode detection at 14.21% worst FPR. The largest host deviation reached 83.58% but worst FPR rose to 71.51%. Host-only diagnostics exclude unavailable observations. These findings are consistent with weak traffic evidence, calibration shift or inadequate feature extraction. They do not establish which mechanism dominates or an upper bound on all traffic detectors.

## Alert recovery

[Duration and rolling controls](../results/followup/recovery.json) · [Accumulator resets](../results/followup/rearm.json) · [Fast-path sweep](../results/followup/accelerate.json) · [Streaming implementation](validation/rearm.py)

The ARP experiment operates on boosted classifier logits, separate from the compact program detector. The baseline uses restart-aware calibration. First compare immediate positive gating, finite-window averages and closing displayed alerts after streaks of nonpositive observations. Display-only closing after one observation preserved onsets but reduced attack-flow alerts from 2,226 to 1,242. It cannot rearm a stale internal state. An eight-flow rolling detector caught 318/320 but produced 13.10 starts/hour.

The improved filter resets the actual slow and fast state on the third consecutive nonpositive input while the previous step is alerting. It immediately processes that third value from a clean state. The optional fast path flags any raw logit above 4.5 before clipping. This extra event never feeds back into the accumulator. Its threshold applies only to this model and score scale.

| DIAD first 16-flow burst | Fresh hits / 320 | Alerted attack flows / 5,120 | Alerted benign flows after burst / 81,920 | Background starts/hour, mean / worst |
|---|---:|---:|---:|---:|
| Restart-aware baseline | 295 | 2,226 | 2,033 | 0.63 / 1.91 |
| Reset after two | 295 | 1,947 | 288 | 0.55 / 1.14 |
| Reset after three | 295 | 2,110 | 632 | 0.58 / 1.14 |
| Reset after three plus fast path | 317 | 2,750 | 633 | 0.90 / 1.66 |

All baseline first-burst hits were retained. Reset after three reduced post-burst alerted flows by 68.9%. It left 240 suffixes with at least one alert versus 271 previously. A shorter duration does not imply clean termination. Both three-step variants detected every 64- and 128-flow first burst on the original slices. At 128 flows the faster setting reduced attack-flow coverage from 88.86% to 77.74%.

With two 16-flow attacks separated by four benign flows, fresh second detections rose from 132/320 to 294 with reset alone and 302 with the fast path. After a 16-flow gap the counts were 281, 295 and 318. A baseline detection can be lost on individual repeated trials even when totals improve. For CICIoMT, resetting after three retained 30/30 short first detections and reduced post-burst alerted flows from 365 to 72. Every short suffix still had an alert. The fast path added one background start on 28,206 benign flows.

**Sensitivity to slice selection.** The fast threshold was explored after the first sweep. Additional non-overlapping slices of the same DIAD recordings used 16 trials per available pairing. Six pairs supported the middle slice and eight supported the last slice. The middle slice is the penultimate available block. Short first-burst hits rose from 42/96 to 65/96 and from 75/128 to 87/128. No baseline first hit was lost on these slices. One previous second detection was lost at a four-flow gap in the middle slice. The background is shared with model selection. Treat these as sensitivity checks. The drop from 317/320 on the first slice rules out describing that figure as expected field performance.

Use `RecoveryFilter(threshold, span=3)` for the lower background rate or explicitly set `fast=4.5` for the experimental high-recall setting. Pass raw logits to `step` or consecutive arrays to `update` and keep the instance across chunks. No production release changes implicitly.

## Embedded and host checks

[Compiled benchmark](../results/followup/arm_replay.json) · [Harness](validation/arm_replay.py)

The benchmark embeds the decoded seed-41 MIPS recipient detector in a freestanding Thumb image, links the same C scoring kernel with software floating point and executes it in Unicorn. Cortex-M0 and Cortex-M4 compiler targets each matched all 4,128 flags from Python at `-Os`, `-O2` and `-O3`. All runs returned 750 alerts. The input fixture includes calibration windows, so this is a parity count.

| Target | Image including model and support code | Observed stack bytes touched |
|---|---:|---:|
| Cortex-M0 | 12,452–12,524 B | 120–136 |
| Cortex-M4 | 9,866–9,900 B | 104 |

The stack measurement uses a sentinel and excludes input/output buffers, startup and application code. Image size differs from serialized wire size. A host rerun on the same fixture measured median pass times of 215.1, 197.9 and 203.2 ns per window at the three optimization levels. Emulation provides no physical timing, memory guarantee or power measurement.

## Reproduction

Run [preparation and baseline studies](CONSISTENCY.md#reproduction) and the residual seed-41 MIPS release first. The confirmation script now saves local logits. The independent study needs roughly 1.4 GB of raw CSV files plus cache space. The download option fetches only the listed public metadata tables.

```bash
set -e
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for study in mechanism layout_check central recovery rearm accelerate
do
    uv run --locked python -m docs.validation.$study
done
uv run --locked python -m docs.validation.crowdsensing --download
uv run --locked python -m docs.validation.external_controls
uv run --locked python -m docs.validation.crowdsensing --filtered
uv run --locked python -m docs.validation.external_controls --filtered
uv run --locked --with unicorn==2.1.4 python -m docs.validation.arm_replay
```

ARM replay needs host GCC, `arm-none-eabi-gcc`, `arm-none-eabi-nm` and `arm-none-eabi-objcopy` on PATH. The recorded versions are GCC 13.3.0 and Arm GNU 13.2.1. Compare generated JSON with [published records](../results/followup/). The scorecard reads published files. Regenerate it with `uv run --locked python -m docs.validation.scorecard`.

## Before submission

1. Freeze the manuscript endpoint and the supported population. Make the failed device study visible in the abstract and limitations.
2. Test the frozen training recipe on a new corpus with separately captured benign and malicious program executions and paired network and host traces. The independent crowdsensing study answers a different question.
3. Present the matched FedAvg, FedProx, forest and distillation controls with their byte assumptions. Require an independently verified reproduction for direct claims about Sentinel.
4. Obtain independently timestamped attack starts and ends for recovery claims. Limit deployment statements to measured host costs, serialized bytes and emulated parity.
