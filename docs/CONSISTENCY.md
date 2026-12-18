# Host supervision and DIAD consistency

18 December 2026 · Exploratory follow-up to [the early calibration study](FRONTIER.md)

**The compact detector gained coverage from host supervision on all three supported development architectures. DIAD performance depended heavily on how the flow files were split.** These findings apply to the protocols below. Production settings, original scores and sealed artifacts remain unchanged.

Use the [searchable table](../results/scorecard.html) offline or the [CSV](../results/scorecard.csv). The table contains 9,459 comparisons including all 5,601 previous rows. Of those, 2,200 are strong, 7,113 weak and 146 unrated. The ratings use [the previous rule](ROBUSTNESS.md#how-to-read-the-ratings). Rows include related settings and repeated controls. They are dependent observations.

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

## Reproduction

Prepare the [development inputs and DIAD cache](EXPERIMENTS.md#inputs-and-replay) and the six shared DIAD flow CSVs. Run from the repository root. The contrast study writes intermediate logits under outputs, which consensus reads in the next step.

```bash
set -e
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for study in swaps signatures contrast consensus checkpoint chronology
do
    uv run --locked python -m docs.validation.$study
done
uv run --locked python -m docs.validation.swaps --extra
```

Compare the seven JSON files in `outputs/` with the corresponding [published records](../results/followup/). The scorecard reads published records. Rebuild it with `uv run --locked python -m docs.validation.scorecard`. The old sealed replay remains documented in [FOLLOWUP.md](FOLLOWUP.md).
