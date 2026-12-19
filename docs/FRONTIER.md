# Early calibration, ARP and noisy supervision

[Submission evidence](SUBMISSION.md) · [Literature and novelty](NOVELTY.md) · [Independent device study](SUBMISSION.md#independent-device-study)

18 December 2026 · Exploratory follow-up to [the delayed feedback study](ROBUSTNESS.md)

See [the later host and DIAD tests](CONSISTENCY.md) for the expanded scorecard and the failed transfer to the ends of the flow files.

**The most useful change on TON was to reset evidence at episode boundaries. On DIAD the largest ARP gain required source attack labels.** For deployments with ARP counters, the UNSW results justify a separate sensor study. The traffic-only controls remain competitive. These experiments do not establish a consistent incremental benefit from privileged host information.

At the time of this study, of 5,601 comparisons, 1,379 were strong, 4,076 weak and 146 unrated. These include correlated parameter sweeps and family breakdowns. The [offline table](../results/scorecard.html) and [CSV](../results/scorecard.csv) include failed settings, family results and the previous comparisons. The [per-fit records](../results/followup/) retain the original precision. All rates below are percentages. Strong means at least 80 mean coverage with mean and reported worst benign alert rates at most 5. Minimum coverage can still be poor. The threshold is descriptive.

The flow studies average the fraction of flagged windows per attack episode and count any alert in a benign episode as a false alert. Each fit holds out one of four constructed recipient sites. Repeats reuse episodes. Family rows share the detector's benign denominator. The experiments use pooled training, known episode boundaries and previously examined panels. Hyperparameters, margins and examples were selected after inspecting results. They are unsuitable as fresh confirmation. The compact federated implementation and [sealed evidence](FOLLOWUP.md) are unchanged.

## TON-IoT with early references

The previous source-only host model at delay 25 scored 79.28 coverage with 5.43 mean and 10.64 worst FPR. Ten of 20 fits exceeded 5. The new host reset score met the alert target in all 20 fits at every delay in both orders.

| Feedback delay in completed episodes | Original coverage | Mean FPR | Worst FPR | Permuted coverage | Mean FPR | Worst FPR |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 82.28 | 1.51 | 3.04 | 81.20 | 1.60 | 3.34 |
| 10 | 82.33 | 1.51 | 3.04 | 81.23 | 1.60 | 3.34 |
| 25 | 82.37 | 1.51 | 3.04 | 81.28 | 1.60 | 3.34 |
| 50 | 82.48 | 1.96 | 4.86 | 81.38 | 1.62 | 3.34 |

Search **horizon** for the full grid. The first 80 verified benign episodes at each source supply 60 training negatives after reserving every fourth. A forest learns from host novelty above the median among unknown episodes. At inference, TCP outside S0 and OTH earns half a point plus half the predicted probability. TCP outside SF adds another half point. Divide cumulative evidence by the number of windows so far plus 1.25. Use the maximum of the last 100 verified benign peaks, initialized from recipient calibration, excluding the latest delayed episodes. Clip the cutoff to [0.60, 0.70]. The bounds are empirical and can override calibration. No future windows enter the prefix. This assumes the recorded connection state is available when scoring.

At delay 25 the reset detector caught 92.19% of attack episodes. Minimum window coverage was 78.21. Matched traffic, ordinary traffic, shuffled selection and transport rules alone achieved 82.32, 82.33, 82.38 and 82.11 mean coverage respectively. Deterministic transport in fixed order counts once per site. Carrying the previous two episode means into the score looked stronger at 88.35 coverage and 1.42 FPR, but permutation raised FPR to 51.87. Reject that approach. Where spread references are available, the previous 90.92 coverage at 1.01 FPR remains preferable.

The traffic-only response rule with fixed carryover reached 90.60% coverage at 1.97% mean FPR in panel order. Permuting episodes raised mean FPR to 69.15%. This apparent improvement is order-dependent and unsuitable as a general operating rule.

The later [balanced noise comparison](CONSISTENCY.md#prefix-detectors) reports both the host and traffic arms. The [completion-order study](CONSISTENCY.md#diad-streams) separates homogeneous episodes from mixed attack onsets.

## DIAD and GOTHAM transfer

In **transfer_stress**, the weak target marks all episodes outside the first 80 known benign source examples as positive. Sparse training uses up to 16 labeled attacks per family per source, and full training uses every source label. Add the first half of the recipient benign calibration panel to training and reserve the rest for thresholds. Compare randomized trees, boosting and their blend. The margin models accumulate negative log benign probability with one zero observation and add the indicated margin to the population-tail cutoff.

| Setting | Fits | Coverage | Minimum | ARP | Minimum ARP | Mean FPR | Worst FPR |
|---|---:|---:|---:|---:|---:|---:|---:|
| GOTHAM weak trees +0.10 | 20 | 99.95 | 99.22 | — | — | 0.19 | 2.27 |
| DIAD weak boosting +0.10 | 20 | 83.79 | 67.37 | 54.66 | 31.97 | 2.06 | 4.76 |
| DIAD dual 0.25 +0.35 | 40 | 86.01 | 66.09 | 80.27 | 42.09 | 1.94 | 5.56 |
| DIAD dual 0.75 +0.25 | 40 | 82.63 | 61.23 | 82.70 | 44.16 | 1.96 | 4.76 |
| DIAD ensemble dual 0.25 +0.25 | 20 | 88.24 | 74.67 | 80.05 | 56.56 | 1.87 | 3.97 |
| DIAD crossfit dual 0.25 +0.30 | 20 | 88.71 | 76.55 | 83.07 | 55.44 | 2.38 | 4.76 |
| DIAD crossfit dual 0.50 +0.30 | 20 | 87.20 | 74.32 | 83.98 | 56.72 | 2.02 | 4.76 |

Cross-fitting rotates four folds of recipient benign episodes. Each calibration score comes from a model that excluded the entire episode. Test logits average all four models. Take the higher of the ARP score and the penalized broad score before calibrating their combined peak. At a 0.50 penalty, raising the margin from 0.20 to 0.30 reduced mean ARP coverage from 86.77 to 83.98 and eliminated the one FPR breach. This is the strongest mean ARP result among the dual models meeting the alert limit. The other-attack mean remained weak at 75.57. Different model counts for calibration and testing preclude an exchangeability guarantee.

GOTHAM's weakest family mean was UDP denial of service at 99.69. Grouped, capped episodes within one corpus can be very easy to separate. The result supports this panel only. Generalization to independent networks is open.

The **specialist** requires labeled source attacks. Fit two boosted classifiers on random 60% subsamples of the available training windows, one for any attack and one for ARP versus benign. Accumulate softplus logits with one zero observation. Subtract each classifier's maximum held-out benign score. Penalize the broad classifier by the dual parameter and threshold the higher signal. The initial 0.25 penalty and 0.35 margin passed the first five repeats but breached the FPR limit once in the next five. The 0.75 penalty at margin 0.25 gave 82.82 and 82.58 ARP coverage across those halves, with no breaches.

The **ensemble** averages logits from five subsamples and interleaves recipient adaptation and calibration episodes. Both changed together. Its other-attack mean was only 77.01 and its weakest recon fit reached 39.97. Even the stronger aggregate results leave substantial site variation.

## Independent ARP measurements

Keep DIAD for continuity. A packet check on the first 65,536 packets of each of two DIAD ARP and four benign recordings counts distinct local IPv4 addresses with multiple observed MAC owners. Two conflicts triggered alarms after 459 and 3,067 packets and none on benign recordings. The rule checks 192.168 addresses excluding .255 and ignores null and broadcast MACs. The threshold was chosen after inspection. Address reassignment could also trigger it. Disjoint blocks of 1,024, 4,096 and 16,384 packets yielded 25.00, 84.38 and 100% positive-block detections with zero observed benign alerts. Recording labels do not identify individual malicious packets.

In **UNSW-IoT-Attack-Flows**, subtract the ToLocal ARP packet count from FromLocal. Calibrate per device on maxima from ten-row blocks in the first 1,440 pre-attack observations with a cutoff floor of zero. All 30 annotated events across ten devices triggered. Mean full-interval minute coverage was **93.67%**, minimum device mean 90%. Removing one minute at both ends gave 100%. Background blocks exclude gaps and the two minutes around every annotated attack as well as the attacks themselves. Mean background alert rate was 0.16%, worst 1.20%. Volume alone gave 94.00% full coverage but 0.84% mean and 4.76% worst background alerts. These annotations cover a limited campaign. Background traffic may contain unannotated events. The sensor and units differ from the flow experiment.

## Noisy summaries and host supervision

Each row uses 15 supported development rotations with five draws each. The new method centers fern occupancy shares, normalizes each row, projects centered group assignments onto them and adds Gaussian noise to the pooled sum. Combine the quantized score through a scaled tanh with distance to the nearest trusted benign binary traffic pattern from separate adaptation programs. Divide the running sum by the prefix length plus three. All methods use the population-tail operating point.

| Nominal epsilon | Original coverage | Pooled fusion coverage | Minimum | Mean FPR | Worst FPR | Second host grid coverage with 0.10 margin | Worst FPR |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 12.66 | 91.74 | 83.17 | 1.20 | 4.80 | 89.25 | 4.80 |
| 2 | 35.02 | 92.07 | 85.00 | 1.17 | 4.80 | 90.23 | 4.80 |
| 4 | 66.18 | 92.02 | 85.50 | 1.34 | 4.80 | 90.08 | 4.00 |
| 8 | 76.36 | 91.91 | 85.83 | 1.36 | 4.72 | 89.83 | 4.00 |
| 16 | 81.86 | 91.82 | 85.61 | 1.38 | 4.72 | 89.74 | 4.00 |

At epsilon 1, distance alone with the same delay scored 88.32 coverage at 1.29 FPR. In **privileged**, using common additive noise, guarded host groups gave 91.76 coverage versus 92.14 for traffic, 92.05 for their average and 88.74 for shuffled groups. Host and traffic exceeded the FPR budget in one and three of 75 fits respectively. In **replicate**, an extra 0.10 margin held worst host FPR to 4.80 but minimum coverage fell to 73.56. The traffic control with the same margin achieved 90.21 mean and 81.04 minimum coverage. Prefer that simpler control where host collection is costly.

These gains require local benign examples and a different aggregation protocol. The original pipeline has separate random draws. Perturbed host moments use fresh randomness, while the sketch noise uses paired seeds across targets within each grid. Epsilon indexes a stress test. A sensitivity scale of two for the pooled noise does not account for data-dependent centers, group selection, repeated releases or local reference use. No end-to-end differential privacy claim follows.

## Reproduction

Prepare the [original inputs and caches](EXPERIMENTS.md#inputs-and-replay) first. Packet CSVs and UNSW flowstats and annotations are read from the shared data directory. No raw data are included. From the project root run the following commands.

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for study in horizon transfer_stress specialist crossfit bindings noisy privileged
do
    uv run --locked python -m docs.validation.$study
done
uv run --locked python -m docs.validation.specialist --ensemble
uv run --locked python -m docs.validation.privileged --replicate
```

These write JSON under `outputs/`. Compare against the same filenames under `results/followup/`. To regenerate the [scorecard](../results/scorecard.csv) from published records run `uv run --locked python -m docs.validation.scorecard`. Replacing published evidence is a separate step. Runtime and stochastic results can vary.
