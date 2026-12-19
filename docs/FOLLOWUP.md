# Host supervision, calibration and transfer

[Submission evidence](SUBMISSION.md) · [Literature and novelty](NOVELTY.md) · [Independent device study](SUBMISSION.md#independent-device-study)

18 December 2026 · Exploratory follow-up

**The strongest repeatable improvement in these runs came from using the current episode’s score history.** On Edge-IIoTset this worked with a fixed local threshold. TON-IoT depended on verified benign feedback. Host information helped against some controls, with no consistent advantage across source sampling schedules. DIAD was highly sensitive to which benign examples the sources supplied.

We revisited DIAD and sealed Arm A after seeing the original outcomes. The comparisons below include policies chosen during this investigation. They cannot confirm generalization independently. The [original results](EXPERIMENTS.md), [sealed archive](../results/studies.zip), HITL scoring files and release defaults remain separate.

## Latest robustness experiments

The [robustness report](ROBUSTNESS.md) compares delayed verification, source-only training, recipient personalization and DIAD attack families. See the [searchable scorecard](../results/scorecard.html) or [CSV table](../results/scorecard.csv) for all settings and ratings. Download the HTML file to filter it offline.

## What changed on the external cohorts

Coverage is the mean percentage of flagged windows per attack episode. False alerts count benign episodes with any alert. Each row averages four simulated recipient sites and five layouts or forest seeds. Worst FPR is the largest of those 20 values. These repeat fits reuse episodes. The [full table](../results/followup/external.csv) also gives minimum coverage and the count above 5%. Numbers are rounded from the saved runs.

| Cohort and recipe | Source references | Calibration | Coverage % | False alerts % | Worst FPR % |
|---|---|---|---:|---:|---:|
| TON host compact, individual windows | Early | Verified | 53.82 | 2.08 | 2.91 |
| TON host compact, running mean | Early | Local | 98.03 | 10.97 | 20.06 |
| TON host compact, running mean | Early | Verified | 77.06 | 3.05 | 3.95 |
| TON host compact, running mean | Spread | Verified | 81.64 | 3.05 | 4.26 |
| TON traffic forest, running mean | Spread | Verified | 88.98 | 3.33 | 4.56 |
| TON traffic forest, running mean | Spread | Combined | 84.87 | 1.06 | 2.27 |
| Edge compact, individual windows | Early | Local | 71.55 | 0.00 | 0.00 |
| Edge compact, running mean | Early | Local | 93.08 | 1.00 | 4.00 |
| Edge compact, running mean | Early | Verified | 94.23 | 0.96 | 2.40 |
| Edge forest, running mean | Early | Local | 99.80 | 1.28 | 3.20 |
| DIAD compact, individual windows | Early | Local | 11.74 | 2.02 | 3.17 |
| DIAD compact, running mean | Early | Local | 32.22 | 1.63 | 4.76 |
| DIAD compact, running mean | Spread | Local | 31.59 | 2.30 | 3.97 |
| DIAD damped forest | Early | Combined | 3.33 | 0.20 | 0.79 |
| DIAD damped forest | Spread | Combined | 63.99 | 1.51 | 3.97 |

On Edge, the minimum compact running coverage with early references was 68.64% versus 99.31% for the forest. On DIAD, spread references and local calibration alone gave the damped forest 67.69% coverage, but 8 of 20 fits exceeded 5% false alerts. With the combined rule, minimum coverage rose from 0% with early references to 53.47% with spread references. This requires broader access to historical benign data and verified feedback. For early-only deployment the compact running model is the more defensible DIAD candidate. Its coverage remains low.

### Does TON benefit from host data?

Each source scores unlabeled episodes by nearest Manhattan distance to known benign command and flag vectors. The host rule keeps distances strictly above the median. Traffic uses the same rule on scaled traffic summaries. Matched traffic selects exactly the host count by traffic novelty, breaking ties randomly. Shuffling permutes the host selection within each source. The all-unlabeled control uses no host information. All deployment scores use traffic only.

| Compact running mean with verified feedback | Early coverage / FPR % | Spread coverage / FPR % |
|---|---:|---:|
| All unlabeled | 75.92 / 2.88 | 81.82 / 2.95 |
| Traffic | 76.26 / 3.37 | 80.01 / 3.12 |
| Matched traffic | 75.81 / 3.39 | 78.90 / 3.10 |
| Shuffled | 75.92 / 2.86 | 83.90 / 2.91 |
| Host | 77.06 / 3.05 | 81.64 / 3.05 |

The host rule beat traffic on 11 of 20 paired early fits and 12 of 20 spread fits. Mean spread coverage differences by recipient were +2.45, +6.22, −1.13 and −1.00 points. Against shuffled supervision the spread difference was −2.26 points. Keep host selection optional. Edge and DIAD lack paired host measurements.

A second experiment supplied running means and variances of signed log traffic features to the compact learner. We used squared percentile ranks of host novelty, traffic novelty, shuffled host novelty or the product of both ranks as positive weights. With spread references and verified feedback, soft host supervision reached 77.54% at 2.91% versus soft traffic at 72.46% and shuffled soft weights at 76.11%. Early references reversed that advantage (72.51%, 73.69% and 73.16% respectively). The joint rule reached only 68.87% with spread references.

### What happens if verification takes longer?

The delayed rule withholds the previous 25 completed test episodes from the verified history. Delayed combined also enforces the peer threshold. Each pair below gives coverage and false alerts in percent. For the two TON models, 10 of 20 delayed fits exceeded 5%. Adding the peer threshold reduced that count to one each, with a worst FPR of 5.52%.

| Spread references | Delayed | Delayed combined |
|---|---:|---:|
| TON host compact, running mean | 82.79 / 5.99 | 74.13 / 2.53 |
| TON traffic forest, running mean | 89.62 / 6.17 | 85.05 / 2.30 |
| DIAD damped forest | 67.08 / 2.50 | 64.04 / 1.63 |

With early references, the TON host compact running mean still exceeded the target on ten delayed combined fits. Edge with early references was less sensitive. Its compact running mean reached 94.25% coverage and 1.24% false alerts with delayed verification alone. For TON deployments with delayed labels, test drift on a new stream before selecting a rule. The spread traffic compact running mean with delayed combined calibration stayed below 5% on all fits but averaged only 70.02% coverage and fell to 36.47% in one fit.

## Sealed Arm A

The [replay](validation/transfer.py) checked the two sealed file digests, program ID separation, per-architecture counts and 596 programs below 0.99 maximum development cosine similarity. It sorted benign program IDs by the SHA-256 digest of `sealed_cal:<md5>` within architecture, reserving the first half for calibration. The fixed three-cycle float32 and two-cycle uint8 baselines reproduced all 600 supported archived comparisons of coverage, any-hit and false alerts to the reported precision. Training used development programs only. ARM lacked development support. The distant test subset has just 173 benign and 103 positive programs across supported architectures.

| Model and threshold | All coverage / FPR % | Distant coverage / FPR % | Fits above 5%, all / distant |
|---|---:|---:|---:|
| Fixed, midpoint | 90.39 / 2.27 | 85.73 / 3.95 | 0 / 23 |
| Fixed, frozen | 87.26 / 0.54 | 81.19 / 1.51 | 0 / 0 |
| Small, frozen | 86.88 / 0.54 | 80.74 / 1.57 | 0 / 2 |
| Lean boosted, frozen | 88.57 / 0.63 | 83.11 / 1.26 | 0 / 0 |
| Lean boosted, local | 91.02 / 4.23 | 86.56 / 8.48 | 16 / 72 |
| Lean boosted, midpoint | 90.22 / 1.71 | 85.45 / 3.32 | 0 / 5 |
| Lean boosted, anchored | 89.54 / 1.13 | 84.45 / 2.38 | 0 / 1 |
| Lean, frozen | 88.27 / 0.60 | 82.68 / 1.12 | 0 / 0 |
| Lean, anchored | 89.30 / 1.11 | 84.11 / 2.14 | 0 / 0 |

Fixed midpoint produced the highest all-program mean coverage among the passing settings, but distant FPR exceeded 5% in 23 fits. Lean anchored passed on both panels. These post-hoc results do not test the [new prefix profiles](CONSISTENCY.md#prefix-detectors).

The frozen cutoff comes from development. Local uses sealed calibration benign program maxima. Midpoint averages the two cutoffs and anchored gives development three quarters of the weight. Both rules enforce the local cutoff as a minimum. We added the anchored comparison after seeing midpoint failures. It gave lean a worst distant FPR of 4.49% and a minimum distant coverage of 74.85% over 75 fits. Without local labels, frozen lean boosted is a strong alternative. The [full sealed table](../results/followup/sealed.csv) includes all five models and four policies. Fits share programs across rotations and layouts. Mirai accounts for 1,808 of 1,882 positives in the full corpus.

Arm B remains limited by 38–56 calibration examples per supported rotation. The existing strict rank requires at least 59. We reviewed the [archived evidence](FINAL_RESEARCH_DESIGN.md#confirmation) and retained its unavailable strict endpoints. A new collection with sufficient independent benign calibration and a fresh evaluation population is needed.

## How to interpret the comparison

- Each recipient contributes the first half of its benign episodes for local calibration. The other benign episodes and all attacks are scored in panel order. Each of the other three sites supplies 80 trusted benign references. Early takes the first 80. Spread takes 80 evenly spaced across the entire benign history. Every fourth reference is withheld from training, leaving 60 per source for fitting and 60 in total for a peer threshold. Spread requires access to later verified source history.
- The compact learner fits boosted adaptive ferns without recipient adaptation and scores after encoding and decoding. Layouts run from 5 to 9. Three source forests vote by averaging probabilities from 32 trees each, with at most 32 leaves per tree. These larger models have no compact communication or privacy claim. All non-TON comparisons use every unlabeled source episode as a noisy positive.
- A running score at position t is the sum of scores so far divided by t. The damped forest uses t + 1 to reduce early spikes. State resets at episode boundaries. The separate `episode` rows use summary features over a complete episode. Their coverage is episode sensitivity and cannot be compared directly with window coverage.
- Local uses the population-tail rank on benign episode maxima. Verified uses the second largest peak among the last 100 known benign episodes, initialized from calibration. It assumes accurate feedback after each episode. Peer takes the larger of the local threshold and the maximum withheld source peak. Combined applies that same lower bound to verified thresholds. Alerts require strict exceedance.
- Episode boundaries matter. Edge and DIAD group flows by label within files, and simulated sites can share collection conditions. TON uses minute blocks and sampled windows. A running mean can exploit homogeneous episodes even without reading future windows. Calibration data can occur later in the original collection than attacks. These replays cannot establish prospective performance on an unsegmented mixed stream.

## Reproduction

From the repository root, run `uv run --locked python -m docs.validation.followup` to verify the archived baseline comparisons and regenerate both CSV tables from the published JSON files. The underlying counts and individual results are in [shift.json](../results/followup/shift.json), [history.json](../results/followup/history.json) and [transfer.json](../results/followup/transfer.json).

For a new exploratory run, use the [external cache setup](EXPERIMENTS.md#inputs-and-replay) for TON, Edge and DIAD. The scripts check cohort archive and settings digests. The transfer script requires the development inputs plus the original sealed_per_binary.npz and sealed_windows16.npz under data/raw/cic_ynu_iotmal_2026. Running it accesses sealed data again.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
uv run --locked python -m docs.validation.shift
uv run --locked python -m docs.validation.history
uv run --locked python -m docs.validation.transfer
uv run --locked python -c 'import json; print([json.load(open("outputs/"+n+".json"))["rows"] == json.load(open("results/followup/"+n+".json"))["rows"] for n in ("shift","history")])'
cmp outputs/transfer_followup.json results/followup/transfer.json
```

The research runners leave the saved evidence untouched. Compare rows separately from cache provenance. The raw rebuild changed the source digests while reproducing the same cohort archive hashes.
