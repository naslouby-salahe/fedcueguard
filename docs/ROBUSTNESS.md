# Delayed feedback, host supervision and DIAD

> The [final transfer study](FINAL_TRANSFER.md) updates the guarded fallback, Mirai comparisons, external evidence and reviewer assessment. The results below describe the earlier implementation.

[Current release evidence](DEFAULT.md) covers guarded program and window scoring, new source faults, family holdouts and two training schedules for four neural controls. Earlier experiments below retain their own protocols.

The [final stress matrix](FINAL_PHASE.md#before-and-after) adds the guarded release, component exclusions and paired architecture resampling. [The vote derivation](WEIGHTING.md#guarded-residual-voting) specifies its failure modes.

[Transfer audit](TRANSFER_AUDIT.md) · [Weighting analysis](WEIGHTING.md)

The later experiments test clustered proxy errors, architecture and family shift, and the trade-off between fast recovery and sustained attack coverage.

[Submission evidence](SUBMISSION.md) · [Literature and novelty](NOVELTY.md) · [Independent device study](SUBMISSION.md#independent-device-study)

18 December 2026 · Exploratory experiments

See the [next study](FRONTIER.md) for early-only TON under episode resets, DIAD specialists and additional controls. The findings below describe the earlier models.

**The clearest gain came from combining broader source references with a conservative threshold on recent verified benign traffic.** TON-IoT results were consistent across 0, 10, 25 and 50 episodes of delay with spread references. Early-only references still failed under delay. On DIAD, fitting with separate recipient benign examples sharply reduced sensitivity to the reference schedule. ARP remains the largest gap.

Use the [filterable results](../results/scorecard.html) offline or open the [CSV](../results/scorecard.csv). The [previous study](FOLLOWUP.md) gives the compact alternatives and the sealed replay. The new forests pool training rows in a research simulation. They require more resources and access to data than the compact federated protocol. No release default changed.

## How to read the ratings

The current [scorecard](../results/scorecard.html) reserves Strong for settings with a reported worst FPR. Mean only marks passing averages without that statistic. A minimum coverage below 80% is flagged separately. Mixed-stream onset diagnostics lack a comparable benign episode FPR and remain unrated. The counts below refer to the earlier grading procedure.

I used a descriptive threshold of 80% mean coverage and the existing 5% benign alert target. A strong row must meet both and must have no reported worst FPR above 5%. A weak row misses at least one condition. A blank worst FPR means only the aggregate was assessed. Inspect minimum coverage for consistency across fits. Unrated rows include missing calibration support, timing, communication, matched-only endpoints and statistical contrasts. The rating is a screening rule chosen for this report.

Each external setting has four simulated recipient sites and five repeats. Coverage averages the fraction of flagged windows within each attack episode. FPR counts benign episodes with at least one alert. Complete-episode models use episode sensitivity instead. Rates are percentages. Layouts, policies and paired ablations reuse observations. Counting table rows as independent studies would overstate the evidence.

## TON-IoT

### Effect of verification delay

All rows below use spread references, host selection and the damped score. Source-only describes fitting. Both versions use recipient benign scores for calibration. The previous compact host approach with delayed feedback and a peer threshold gave 74.13% coverage at 2.53% FPR with one fit over 5%. The new model also changes architecture and cost.

| Training | Delay | Coverage | Minimum | FPR | Worst FPR | Over 5% |
|---|---:|---:|---:|---:|---:|---:|
| Source only | 0 | 90.50 | 85.85 | 0.71 | 1.62 | 0/20 |
| Source only | 10 | 90.62 | 86.34 | 0.89 | 2.43 | 0/20 |
| Source only | 25 | 90.92 | 87.37 | 1.01 | 3.34 | 0/20 |
| Source only | 50 | 91.26 | 87.44 | 1.26 | 4.26 | 0/20 |
| Personalized | 0 | 88.92 | 81.78 | 0.55 | 1.52 | 0/20 |
| Personalized | 10 | 89.07 | 82.38 | 0.74 | 2.43 | 0/20 |
| Personalized | 25 | 89.31 | 83.39 | 0.93 | 3.95 | 0/20 |
| Personalized | 50 | 89.63 | 84.53 | 0.99 | 3.95 | 0/20 |

At 25 episodes of delay the personalized model using recent verification alone exceeded 5% on five fits. The peer threshold brought this to zero. With only the earliest source references, the same combined rule yielded 83.17% coverage at 5.33% FPR and 10 failures. Raising the threshold to the largest pending peak after three provisional alerts during a quiet period still left nine failures. We rejected that change. Permuting the evaluation order reduced the source-only spread model to 87.12% coverage, with a minimum of 69.40%. Panel order matters.

### Does host selection help?

The table uses spread references and a 25-episode delay. The source-only host model exceeded all-unlabeled coverage by 3.63 points, shuffled selection by 2.21 and traffic novelty by 0.93. Matched traffic exceeded host coverage by 0.26 points.

| Source target | Source-only coverage / FPR | Personalized coverage / FPR |
|---|---:|---:|
| Host | 90.92 / 1.01 | 89.31 / 0.93 |
| Traffic | 89.99 / 0.72 | 91.15 / 0.79 |
| Matched traffic | 91.18 / 0.93 | 90.60 / 0.80 |
| Shuffled host | 88.71 / 0.80 | 87.89 / 0.56 |
| All unlabeled | 87.29 / 1.03 | 89.51 / 0.82 |
| Host weighted | 88.46 / 1.02 | 87.03 / 0.78 |
| Shuffled weights | 86.58 / 0.75 | 87.94 / 0.73 |

At 25 episodes of delay, the personalized host model beat personalized traffic novelty in only 3 of 20 paired spread fits. The mean differences by site were −1.59, −0.48, −1.90 and −3.36 points. Increasing the weights of host-selected examples yielded 87.03% versus 87.94% with shuffled weights. With traffic changes as extra features, requiring both cues gave 89.82% versus 89.86% with shuffled host agreement. High absolute host performance alone does not demonstrate an incremental host benefit.

## DIAD

The original frozen boosted detector reached 3.60% coverage. The prior damped forest under combined calibration ranged from 3.33% with early references to 63.99% with spread references. For a controlled comparison, the rows below use the same new Extra Trees learner and local calibration throughout. Personalization reallocates half the recipient benign calibration episodes to training, leaving 63 for threshold selection.

| Training | References | Coverage | Minimum | FPR | Worst FPR | Over 5% |
|---|---|---:|---:|---:|---:|---:|
| Source only | Early | 10.26 | 3.63 | 0.91 | 3.17 | 0/20 |
| Source only | Spread | 76.49 | 62.71 | 2.90 | 7.94 | 3/20 |
| Personalized | Early | 77.88 | 68.78 | 3.17 | 7.14 | 2/20 |
| Personalized | Spread | 76.14 | 66.64 | 2.10 | 3.97 | 0/20 |

The reference sensitivity gap shrank from 66.23 to 1.74 points. With the additional peer threshold, personalized coverage was 67.00% early and 74.89% spread. Worst FPR fell to 2.38% and 3.97% respectively. Removing both port columns reduced local coverage to 76.59% and 74.35% and increased worst FPR to 7.94% and 6.35%. Adding changes between successive flows reduced coverage to 61.82% and 58.70%. Alternative score transforms in the [stress tests](../results/followup/stability.csv) also fell short of 80%.

| DIAD bucket, personalized local coverage | Early | Spread |
|---|---:|---:|
| arp | 45.08 | 45.29 |
| other_attack | 66.39 | 63.38 |
| icmp_dos | 77.32 | 70.13 |
| mirai | 74.31 | 76.12 |
| recon | 84.36 | 83.33 |
| udp_dos | 85.17 | 80.17 |
| tcp_dos | 92.21 | 92.83 |
| syn_dos | 96.31 | 96.84 |

Bucket rows use the same benign denominator. Source and recipient panels can originate in the same collection files, and the input builder forms label-homogeneous episodes. The score uses no future windows but may benefit from those boundaries. A new collection with naturally segmented mixed traffic and independent sites is needed to assess deployment performance.

## Methods and replay

Each source supplies 80 known benign episodes, either the earliest or evenly spread across its history. Every fourth is held out, leaving 60 per source for negative training and 60 pooled for a threshold floor. Spread requires access to later verified history. Other episodes are unlabeled. Selection uses nearest benign Manhattan distance above the source median on host flags or scaled traffic summaries. Matched traffic uses the host positive count. Shuffled masks preserve that count. Weighted targets retain every unlabeled episode, tripling selected weights before normalizing their mean.

The model uses 64 extremely randomized trees, at most 128 leaves per tree, a minimum leaf size of two and balanced bootstrap weights. Inputs are signed log traffic features. Personalization takes the first half of the original recipient calibration panel for negative training. Remaining calibration episodes and every test episode stay outside fitting. For probability score p, the damped score at window t is the sum of −log(1.001 − p) since the episode began divided by t + 1. It resets at every boundary.

Local calibration uses the population-tail rank on held-out benign maxima. Peer calibration also enforces the maximum held-out source score. Delayed calibration uses the larger of that source maximum and the largest of the latest 100 verified benign peaks, initialized from recipient calibration. At episode i with delay d only test indices strictly below i − d can supply feedback. The permuted stress test uses seed 713. Delays count episodes, not clock time. Cells with fewer than 100 calibration records omit rolling policies.

Run the [main experiment commands](EXPERIMENTS.md#inputs-and-replay), including the eight external identifiers for a complete exploration, and the [earlier follow-up](FOLLOWUP.md#reproduction) with authorized data. We replayed sealed Arm A and checked the archived Arm B evidence. The original sealed generator and an independent replacement holdout are unavailable. The original DIAD file remains intact beside the [new replay](../results/followup/diad_replay.json). Stochastic perturbation draws and machine-dependent timings were refreshed. The CLI can reuse matching intermediate results.

From the project root, these commands write new JSON under outputs and rebuild the table from saved evidence under results. Compare the rows separately from the source fingerprints, which can change when the cohort builder changes. The raw rebuild reproduced the existing TON, Edge and DIAD archive digests.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for study in robust families sequence stability
do
    uv run --locked python -m docs.validation."$study"
done
uv run --locked python -m docs.validation.followup
uv run --locked python -m docs.validation.scorecard
```
