# FedCueGuard research guide

[Transfer audit](TRANSFER_AUDIT.md) · [Weighting analysis](WEIGHTING.md)

Separate the supported development endpoint from family holdouts and continuous specialist replays. Use the original profile for reproduction and label guard or reset variants exploratory.

[Submission evidence](SUBMISSION.md) · [Literature and novelty](NOVELTY.md) · [Independent device study](SUBMISSION.md#independent-device-study)

The paired development result applies to the supported program executions. The separate Feng replication failed on independent device logs. Keep the earlier sealed analysis, the exploratory prefix profiles and the external device experiment separate.

[Run the framework](../README.md) · [Evidence archive](../results/studies.zip) · [Configuration](../configs/study.yaml) · [Replay tests](../tests/evaluation/test_confirmation.py)

## Decision and scope

Use the three-cycle exposure detector as the reference. Use two cycles and uint8 uploads when memory and bandwidth matter most. Both profiles keep smoothing at 0.001. The detector consumes network features only. Training requires paired host and network observations at source sites. The recipient needs an independent benign calibration sample.

The strongest evidence supports exposure weighting and compact inference. Under the frozen development thresholds, the small detector covered 86.88% of malicious windows averaged by execution, with a 0.54% benign-run alert rate. The unrestricted forest covered 84.80% at 0.46%. The forest had higher AUC and won on some recipients. A separate validation arm lacked enough benign runs to estimate the strict endpoint.

[Current release](#current-release) · [Confirmation](#confirmation) · [External studies](#external-studies) · [Replay](#evidence-and-replay) · [C benchmarks](#c-benchmarks) · [Reference algorithm](#1-problem-roles-and-fixed-decisions) · [Certificate proof](#5-directed-certificate-for-the-trimmed-largest-gap) · [Compact objective](#133-from-peer-groups-to-a-traffic-only-score) · [Development audit](#14-development-audit-and-compact-sensitivity-analysis)

## Current release

The default learner uses the same SYN cue for sender screening and teaching. The optional deviation and maximum-z modes require a known-benign source reference. A missing reference raises an error. These modes use benign labels. Recipient calibration always uses trusted benign runs. The optional local negative adjustment uses only trusted benign records in ADAPT, a different component partition. Without those rows the model keeps the pooled denominator.

Each donor path in the guarded compact learner sends progressive bit planes through the simulated session. The receiver checks the resulting partition against the configured cue. A failed check falls back to traffic groups. The adaptive donor variant uses an accepted external partition only when more than half of its assignments are high, otherwise it checks its local moment. The certificate establishes partition equality under consistent messages. It conveys no protection against arbitrary malicious updates.

### Prefix release profiles

The `residual` and `traffic-soft` profiles use the compact cyclic wire format with distinct, configuration-bound manifests. Run `fedcueguard residual` after preparing development data. The report contains one fit per supported rotation and profile at the first configured layout. The [validation study](CONSISTENCY.md#prefix-detectors) also repeats the comparison five layouts later. Both profiles retain the default strict calibration rank. Neither uses feedback updates, peer calibration or local negative adjustment.

For residual training, each source computes a program feature vector by concatenating mean signed log-transformed traffic values and mean positive-presence indicators. A balanced logistic model predicts the guarded donor group from these features. Four shuffled stratified folds use the rotation seed plus the zero-based source position. Scaling uses the training fold only. A source with fewer than four examples in either class falls back to the group prior. Group membership is a proxy and disagreement need not imply malware.

For proxy membership $g$ and out-of-fold probability $p$, the two masses are $g(0.1+(1-p)^2)$ and $(1-g)(0.1+p^2)$. The first weights within-run occupancy shares, the second weights whether a run ever reached a cell. Each source sends two little-endian binary64 class totals followed by the existing sparse histogram encoding. The coordinator decodes the packet before pooling each row by its corresponding mass. This exposes class totals to the coordinator and supplies no formal privacy guarantee.

The traffic-only alternative fits five ordinary traffic-group teachers with equal source pooling. Each source scores its own runs with all five serialized teachers. It standardizes mean program scores locally, clips to ±10 and takes the logistic transform of twice that value. These soft memberships define the student masses directly. Accounting includes teacher uploads, unicast model delivery to every source and the mass-weighted student upload. The paired study infrastructure still loads host tables. The student targets use only traffic.

For both profiles the score at window $t$ is the arithmetic mean of quantized detector scores since the program began. Calibration uses maxima of these running means over trusted benign programs. Release training only needs sources and calibration. Inference starts a new program per request, with an additional reset every `contract.windows_per_program` windows. A missed boundary after a shortened program can still misalign scores. A client splitting a program into independent requests will reset prematurely. Use the bound manifest and ordered windows. The `residual-window` and `traffic-soft-window` variants use the same respective model weights with a separate strict threshold on benign raw-score maxima. They score each window independently. The restart-aware accumulator cutoff in the diagnostic report is separate from both release operating points. The [C99 harness](edge/stream_bench.c) accepts explicit boundary flags and supports chunked replay.

### Operating points

- **Matched** is an interpolated ranking comparison using evaluation labels. It cannot determine a deployed threshold.
- **Marginal** uses the order statistic in §9.1 for a next-run comparison.
- **Population tail** is the default serialized threshold. For a fixed scorer and independent identically distributed benign run maxima, select the smallest rank k satisfying §9.2. Scores must strictly exceed the threshold. Fewer than 59 runs at the default settings imply abstention with no rank or bound. A 20-run support cutoff for reporting is separate.
- For n local calibration runs and confidence 1−δ, the manifest stores the upper bound given by the (1−δ) quantile of Beta(n+1−k, k). Only k=n reduces to 1−δ^(1/n). At n=100 the strict rank is 99 with bound 4.66%. Marginal rank 96 would give 8.92%.
- Optional peer pooling can only raise a supported local threshold. Peer training proxy negatives never increase the local count or rescue an unavailable rank. The bound applies conservatively through the local threshold. Disable pooling when comparing standard payloads. Peer score transmission adds traffic outside those estimates.
- A shift in benign workloads can invalidate the sampling assumption. Monitor verified benign **run** alerts by site and period. Suspend automated use when support or representativeness is lost. Refit on independent data before making a new risk claim.

### Verified feedback

The following feedback procedure applies to the earlier per-window profiles. Static prediction never learns from incoming traffic. To use the same threshold rule as the development feedback simulation set a positive `calibration.aci_step` before release and supply `predict --feedback PATH`. A supported release writes the initial record outside the detector bundle, for example `outputs/feedback/seed41_mips.json`. Copy it before starting a session because a new release for that rotation refreshes the initial file. The manifest binds its initial maxima. The JSON record contains `detector_sha256` from release.json, `calibration` with one trusted initial maximum per local calibration run and `verified` with prior verified-benign run maxima in chronological order. Keep this history locally under access control. The digest and count checks cannot authenticate an operator's labels.

Pass one complete run per request. Reuse the complete history across requests. The predictor reconstructs the last 120 observations by default and updates the rate once per prior verified run using its alert under the preceding threshold. It uses one threshold for every window of the current run. Append its maximum only after independent benign verification. Never append an unverified or malicious run. The caller owns the history. Adaptive predictions have no static population-tail guarantee. The development study assumes immediate trusted feedback in test order. Prediction and evaluation share the same binomial rank at the current bounded rate, using the maximum when no rank qualifies. For maxima 1 through 120 at rate 0.05, the threshold is 119. Older feedback releases used an interpolated quantile. Regenerate releases and restart feedback histories when upgrading. The ACI step of 0.10 reached 5.0024% FPR on development, just above the target.

### Perturbation experiments

The privacy configuration controls Gaussian noise simulations. Zero disables each channel. Fresh draws use system entropy as well as the configured stream identifiers. Cached experiment outputs represent the same draw. Use separate working directories for independent repetitions. The archived scripts use fixed experimental seeds for replay.

There is **no formal differential privacy guarantee**. The nominal noise scales assume bounded contributions and fixed grouping. Standardization, changes in proxy membership, private counts, screening, masks, feedback and repeated releases require a joint adjacency and composition analysis. Neither the nominal epsilon settings nor clipping establish such a guarantee. At nominal setting 8, the archived moment-only experiment retained 90.22% matched and 86.23% strict coverage for three cycles. Perturbing both channels substantially reduced coverage. The archived mode names describe the interventions only.

## Confirmation

The [CICIoMT ARP refit](CONSISTENCY.md#external-replication) used labeled training flows and previously evaluated test files. It supplies exploratory transfer evidence for a training recipe. No new sealed or independently preregistered evaluation of the prefix profiles has taken place.

The archive contains the exact protocol text, recorded hashes and saved results of the 17 December 2026 evaluation. The protocol and results first appear together in commit `5d85e4f`. Their matching hash establishes content identity. Independent preregistration timing and a single execution cannot be established from that history. A subsequent [exploratory replay](FOLLOWUP.md) reopened Arm A and DIAD. Its additional policies were studied after the original results were known. All confirmation tables here retain their original meaning.

Of 4,207 sealed programs, 2,325 were benign and 1,882 positive. Mirai supplied 1,808 positives. Only 596 programs had maximum cosine similarity below 0.99 against development. That filter measures dissimilarity. It cannot establish independent collection. The supported dissimilar test population consists of 173 benign and 103 positive programs.

| Recipient | Calibration | Test benign / positive | Dissimilar benign / positive | Exposure gain over window, Arm A strict | Arm B matched gain |
|---|---:|---:|---:|---:|---:|
| MIPS | 285 | 286 / 426 | 33 / 37 | +1.56 pp | +4.81 pp |
| MIPSel | 310 | 311 / 340 | 51 / 24 | +1.97 pp | +2.51 pp |
| x86 | 316 | 316 / 430 | 89 / 42 | +2.33 pp | +2.03 pp |
| ARM, unsupported | 250 | 251 / 686 | 8 / 81 | unavailable | unavailable |

Arm A transferred development fits. ARM reached 50.81% matched descriptively. The other three recipients contributed 15 rotations and five layouts for each compact variant. Seeds and layouts reuse programs. The 75 fit outcomes are dependent.

| Frozen Arm A model | Matched | Tail coverage | Tail FPR | Dissimilar coverage | Dissimilar FPR |
|---|---:|---:|---:|---:|---:|
| compact_3c_f32 | 91.18% | 87.26% | 0.54% | 81.19% | 1.51% |
| compact_3c_u16 | 91.18% | 87.26% | 0.54% | 81.19% | 1.54% |
| compact_3c_u8 | 91.17% | 87.21% | 0.54% | 81.12% | 1.51% |
| compact_2c_f32 | 91.17% | 86.92% | 0.54% | 80.79% | 1.57% |
| compact_2c_u8 | 91.16% | 86.88% | 0.54% | 80.74% | 1.57% |
| compact_3c_adaptive | 91.18% | 87.24% | 0.54% | 81.16% | 1.51% |
| compact_3c_win | 90.71% | 85.31% | 0.47% | 77.88% | 0.89% |
| compact_3c_local | 90.79% | 85.96% | 0.59% | 79.80% | 1.50% |
| compact_3c_2means | 89.02% | 82.50% | 0.62% | 75.59% | 1.03% |
| lookup_39bit | 90.35% | 79.05% | 0.44% | 73.03% | 1.42% |
| forest_10_pair | 88.29% | 75.60% | 0.55% | 66.03% | 1.38% |
| forest_17_pair | 90.02% | 82.86% | 0.45% | 74.70% | 0.84% |
| forest_16_donor | 91.38% | 84.80% | 0.46% | 77.73% | 1.21% |

Recalibration on all sealed benign calibration records gave the three-cycle model 91.23% coverage and 4.67% mean FPR, but 44/75 fits exceeded 5%. On dissimilar programs the FPR rose to 8.48% (51/75). Two-cycle uint8 reached 8.04% (50/75), the unrestricted forest 6.14% (10/15) and the small forest 10.21% (14/15). The frozen two-cycle detector also exceeded 5% on two dissimilar fits. These outcomes limit transfer claims.

Arm B reconstructed components within the sealed corpus. Cross-corpus component independence is unverified. Of 20 rotations, MIPS supported five, MIPSel three, x86 five and ARM none. No unused-component rotation qualified. Calibration counts of 38–56 precluded strict thresholds on every rotation. The matched endpoint remains available.

| Arm B model | Matched | Marginal FPR | Upload B | Training B | Detector B |
|---|---:|---:|---:|---:|---:|
| Three cycles float32 | 87.22% | 2.91% | 24,812 | 25,136 | 2,171 |
| Three cycles uint8 | 87.18% | 2.93% | 8,474 | 8,798 | 2,022 |
| Two cycles float32 | 86.92% | 2.71% | 16,621 | 16,945 | 1,457 |
| Two cycles uint8 | 86.95% | 2.71% | 5,665 | 5,989 | 1,357 |
| Window | 84.01% | 2.88% | 24,812 | 25,136 | 2,168 |
| Local host | 85.96% | 3.41% | 25,530 | 25,575 | 2,171 |
| Two means | 84.17% | 2.27% | 26,371 | 26,416 | 2,169 |

Training counts one standalone layout, including uploads, actual simulated donor status, masks, bit planes and replies, plus two feature masks up and one down per source. Three sources and 39 columns cost 45 B. The table restores those 45 B to local rows missing that charge in the archive. Shared setup can be amortized across layouts. This excludes transport, authentication, retries, model delivery, feedback history and optional peer calibration. Counts for the forest and lookup controls are incomplete. A zero for missing donor or dictionary traffic in a raw export means unknown. The forest node payload excludes a ten-byte header and four bytes per tree in the C container. Consequently no complete wire-cost advantage over those families is inferred.

### Hypotheses

| Claim | Evidence and boundary |
|---|---|
| H1 Small detector | Supported for frozen Arm A on average. The three-cycle model trails the unrestricted forest by 3.31 pp on x86. Arm B matched scores were 84.68% for ten leaves, 87.51% for seventeen and 88.50% unrestricted. Arm B cannot decide strict superiority. |
| H2 Exposure | Supported on each measurable pooled endpoint. Arm B gained 3.21 pp over window (12 wins in 13 rotations, reported interval 1.79–4.95 pp) and 1.26 pp over local supervision. Shared programs limit independence. |
| H3 Quantization | At fixed three cycles, uint8 cuts upload 65.8% and costs 0.04 pp matched in B and 0.05 pp strict in A. Combining fewer cycles with quantization cuts upload 77.2% but loses 0.27 and 0.38 pp, exceeding the 0.25 pp tolerance. |
| H4 Exchange | All 39 saved Arm B exchanges agree. The certificate in §5 gives the mathematical assumptions. |
| H5 Corruption | One and two shuffled sites improved from 52.07% and 21.93% to 84.68% and 83.57%. Sign inversion improved from 49.92% and 21.05% to 85.47% and 84.38%. These tests cover specific faults only. |

## External studies

**The 5% false-alert target failed on TON-IoT.** With the three-cycle max-z detector, guarded host transfer reached 82.72% strict coverage at 10.39% mean FPR. Three of four recipients exceeded 5%, with FPRs of 1.64%, 8.74%, 18.84% and 12.34%. The traffic control reached 80.93% at 9.49%. At matched alert rates, guarded coverage fell to 30.44% versus 62.79% for traffic. The 46 accepted proposals out of 48 across four cues show that the gates operated, but acceptance did not predict benefit under this shift. The single-column comparison favored guarded transfer at matched rates. These heterogeneous results weaken a general claim of host-transfer superiority.

On CIC-IoT-2023, one recipient reached 8.80% FPR despite a 3.60% mean. On CICIoMT2024, the unrestricted forest reached 87.05% strict coverage at 4.00% FPR, ahead of the three-cycle max-z model at 82.81% and 2.80%. Assess operating points jointly. Strict names the calibration policy, not a guarantee of achieved FPR. No test-based threshold adjustment was applied.

**Adaptive ferns and supervision.** External fits select up to 28 tests in total, with at most two thresholds on one column. The tests feed cyclic six-bit cells. The boosted model uses two base cycles and one residual-weighted cycle. Each site uses up to 80 known benign episodes for negative mass. Proxy positives outside that set contribute positive mass. The six open max-z traffic cohorts averaged 82.94% matched and 76.84% strict coverage at 3.29% FPR. Giving the full forest the same supervised examples produced 87.03% strict coverage at 5.60% FPR. Removing repeated positive feature sequences left 78.10% adaptive strict coverage. In the [paired TON-IoT study](EXPERIMENTS.md#paired-host-study), traffic alone led matched and sliding coverage across the three training policies. The evidence supports adaptive learning under limited supervision. It does not establish a consistent benefit from host features.

These gains did not hold on CIC-IoT-DIAD-2024, the holdout cohort. It was evaluated once under the original recorded freeze. Under max-z the adaptive detector reached 9.4% matched and 3.6% strict coverage, below the three-cycle baseline (15.1% and 3.9%) and well below the unrestricted forest (30.6% and 22.0%). Every model is weak there, with AUC between 0.67 and 0.83, and the cause has not been established. The six-cohort improvement is development evidence, so it supports no general external claim. The per-cohort tables are in [the experiment results](EXPERIMENTS.md#external-benchmarks).

**HITL-IoT.** The [supplementary protocol](HITL_PROTOCOL.md) used single flows and ten numeric traffic columns. All sign tests were constant, which stopped the first baseline fit before measurement. After documenting the constant-score fallback, the completed evaluation found 82.69% strict coverage at 3.95% FPR for adaptive max-z versus 87.73% at 3.70% for the full forest. Each of the four adaptive recipients stayed under 5%. The CSV provenance is uncertain. This is a separate exploratory result with a different observation unit.

The [current experiment tables](EXPERIMENTS.md) document the reruns, including the training-only feature cuts, independent components, explicit support counts and guarded TON-IoT transfer. The following figures describe the original archived studies. They used different sampling and evaluation procedures. Use the current tables for the promoted CLI.

### Archived external experiments

These exploratory results belong to the recorded experimental procedures. The current safeguards have not been independently validated on new external collections.

- **TON-IoT** paired host and traffic observations over 7,625 one-minute episodes. Across four campaign partitions adaptive transfer increased matched coverage from 30.18% to 41.81%. One sign inversion reduced guarded performance from 34.98% to 32.80%. In the mixed chronological study, benign feedback reduced FPR from 12.49–13.66% to 4.52–4.60% with coverage of 73.95–75.79%. Feedback delays and selective verification were outside the study.
- **CIC-IoT-2023** grouped 16 rows of the same labeled category into synthetic episodes. Four file partitions simulate sites. The two-cycle model moved from 18.55% to 68.47% matched with a trusted benign reference. The earlier local adaptation result of 62.95% reused calibration data to fit the denominator. It cannot establish independent calibration performance.
- **CICIoMT2024** randomly split training examples into three simulated sites. The multicue two-cycle detector reached 81.64% matched and 81.62% tail coverage with 3.50% FPR. Training used known benign examples. This assesses a traffic-only extension. It cannot establish real institutional heterogeneity.
- **Other controls** include family and cluster holdouts, partial corruption, class mix and precision studies in the archive. Quantile indicators improved AUC but reduced strict coverage from 86.44% to 74.58% at two extra cuts. The development family holdout reached 89.26% strict coverage on the tested non-Mirai families. Cluster holdout reached 84.60%. Prior pooling simulations could inflate violations across architectures. The current conservative peer rule is different.

## Evidence and replay

The [study archive](../results/studies.zip) contains the frozen protocol as protocol.txt, all saved study tables under results/, the available experimental sources, two development reports per archived profile and a C replay kit. The original experiment generators for phases 2, 3, 5 and 6 were absent from the checkout and Git history. The available outputs support arithmetic replay, not a new raw-data confirmation. The original bootstrap draws and row-level predictions cannot be recovered from summaries. Keep the sealed files closed. A future independent validation needs a new cohort and a separately timestamped protocol.

From the project root, run the following with the locked environment.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
uv run --locked pytest -n 0 --no-cov tests/evaluation/test_confirmation.py
uv run --locked fedcueguard profiles
uv run --locked fedcueguard generalization
uv run --locked fedcueguard perturbations
uv run --locked fedcueguard drift
uv run --locked fedcueguard calibration
uv run --locked fedcueguard external ton_iot
uv run --locked fedcueguard external cic_iot_2023
uv run --locked fedcueguard external ciciomt_2024
uv run --locked fedcueguard external n_baiot
uv run --locked fedcueguard external gotham_2025
uv run --locked fedcueguard external edge_iiotset
uv run --locked python docs/validation/paired.py
```

The last command generates the paired TON-IoT controls from the cache. The routine replay omits the DIAD and HITL-IoT evaluations. Preserve their saved outcomes. The confirmation tests check saved fit rows, reported means, violation counts, protocol identity, contrasts and communication accounting in the archive. These checks establish arithmetic consistency. They cannot establish the original execution time, independence or a new confirmation. The current CLI outputs are listed in [Experiments](EXPERIMENTS.md).

### Replication from input data

```bash
uv run --locked fedcueguard replicate
uv run --locked fedcueguard replicate --cohort path/to/cohort
```

The first command uses verified development data. The second requires the development installation and an approved cohort directory containing `programs.npz`, `windows.npz` and `digests.json`. The JSON object must map those two filenames to their independently supplied SHA-256 hex digests. Confirm feature order, population, participant permissions and independence separately. File integrity cannot establish provenance or freedom from overlap.

The development run uses 20 rotations and excludes the five that fail the support rule. The cohort option constructs components within that cohort, uses the first configured edge seed and holds out each architecture once. It trains and evaluates within the supplied cohort. Neither command measures frozen cross-corpus transfer. Both compare three-cycle exposure, two-cycle uint8 exposure and three-cycle window accounting alongside the lean, lean-boosted and full adaptive profiles with five layouts per supported rotation under the published configuration. The JSON under `outputs/replicate/` records support, strict availability, median encoded detector bytes and rounded mean upload and training payloads. Per-layout records include bytes for donor traffic, masks, histogram uploads, adaptive discovery in both directions and intermediate model redistribution. The [cost specification](EXPERIMENTS.md#development-replication) gives the encoding assumptions. All adaptive discovery messages are modeled in a single process. Undefined endpoints are null. The broad forest and federated comparisons use `results`.

### Archived development and rehearsal evidence

The archive contains a wider grid of thirteen confirmation models plus a development-only two-cycle uint16 control. Of 20 rotations, 15 met the support rule. The archive stores all 810 fits, including every layout, in development/arm_b.csv. The 45 progressive checks all agreed with full projection. The 360 fault records cover raw and screened transfer, two corruption types, one or two sites and three repeats. The first layout is fixed for this stress test. A sign reversal changes the transmitted moment after screening. Site selection rotates once per repeat. The fault CSV uses the package codes raw for unguarded and bad for screened.

The component bootstrap draws 400 shared exponential weight vectors with seed 9317, ordering components by first source position. It holds trained models and calibration fixed. It also excludes components used in adaptation in a separate panel with 14 supported rotations. For three cycles, the mean strict-coverage advantage over window accounting was 2.19 pp with a conditional 95% interval of 1.81–2.53 pp. Against the unrestricted forest it was 2.33 pp with interval 1.45–3.33 pp. This estimates test-population variability conditional on the development fits.

**Communication comparison.** These archived runs account for donor traffic for both paired and unrestricted forests. The forest upload includes four length bytes per tree, and delivery adds a ten-byte header. The modeled lookup upload charges four bytes per source for a count, then five bytes per observed pattern and two float32 masses. Lookup delivery charges a 16-byte header plus a five-byte key and one signed weight per union pattern. These are estimates of payload under specified encodings. They exclude transport and model distribution from the training column. Earlier raw tables retain their original boundaries.

**Transfer rehearsal.** The archived runner separated one third of development components using the same fixed seed before fitting. It ran both evaluation arms. Arm A uses the recorded SHA-256 benign split, both calibration modes and both cosine strata. All test programs passed the dissimilarity filter by construction. Across 15 supported training rotations the three-cycle detector reached 90.07% matched coverage. Only 70/75 fits had enough training-side calibration for the strict threshold. Their frozen strict coverage was 85.71% at 0.62% benign alerts. The small model reached 85.01% at 0.58% on the same eligible fits. Arm B had only two supported rotations and neither could estimate the strict endpoint. The rehearsal checks the implementation within development data. It adds no independent confirmation cohort.

The archived scripts depend on their original package interfaces. Treat the saved tables as fixed evidence. The current replication commands have the narrower scope described above.

### Current development replay

Run `compact`, `costs` and `release 41 mips` in a fresh directory with a copy of configs/ and a link to the verified data/prepared/ folder. Use the absolute path to the installed fedcueguard executable. For the second run change only compact.cycles to 2 and compact.upload_precision to uint8. Review outputs/reports/compact.json and costs.json. In the archive, development/ contains both profile summaries and layout costs from this procedure.

| Profile | Matched | Strict | Benign alerts | Mean upload | Mean training | Median detector |
|---|---:|---:|---:|---:|---:|---:|
| Three cycles float32 | 90.31% | 86.44% | 1.25% | 26,470 B | 26,828 B | 2,267 B |
| Two cycles uint8 | 90.25% | 86.00% | 1.25% | 5,900 B | 6,257 B | 1,368 B |
| Lean adaptive | 90.17% | 87.67% | 1.49% | 6,803 B | 12,471 B | 1,749 B |
| Lean boosted | 90.30% | 87.94% | 1.57% | 10,192 B | 21,102 B | 2,519 B |
| Full adaptive boosted | 90.10% | 87.91% | 0.99% | 9,958 B | 31,554 B | 2,485 B |

The two fixed profiles use 312.6 B mean progressive donor payload. The small profile saves 76.7% of modeled training bytes with 0.43 pp less strict coverage, computed before rounding. These development results reuse the original study partitions.

### Adaptive release and scoring

Development uses proxy masses and up to 31 tests. A mandatory presence test consumes one of the two allowed slots on its column. The lean profiles evaluate one candidate quantile at 0.55 alongside presence. Full adaptive uses five candidate quantiles per positive-valued column. The learner averages local cuts and evaluates per-site rates at shared cut values. Test lists use float32 thresholds. The detector stores signed int8 evidence. Boosting distributes the quantized first stage to compute local residual weights.

Use `release 41 mips --profile lean`, `--profile lean-boosted` or `--profile adaptive`. The directory and feedback file append the profile to the rotation name. The default remains the configured fixed detector. The manifest binds profile, layout, rotation, study settings, calibration and detector digest. Prediction checks the network schema and follows the manifest format. The adaptive path applies only local calibration. It does not pool peer maxima. The archived confirmation row named `compact_3c_adaptive` predates adaptive ferns and does not confirm these profiles.

## C benchmarks

Generate fixtures from verified development data and run all C99 parity and RAM comparisons from the root.

```bash
uv run --locked fedcueguard edge
bash docs/edge/verify.sh
```

The script builds both C99 references with GCC (`-O3 -std=c99 -Wall -Wextra -Werror`) and checks all 15 fixtures under `outputs/edge/` (compact three-cycle, compact two-cycle, adaptive three-cycle, and the two forests for each of three seeds). For one compact fixture use the following commands.

```bash
gcc -O3 -std=c99 -Wall -Wextra -Wpedantic docs/edge/compact_bench.c -o /tmp/compact_bench -lm
a=outputs/edge
/tmp/compact_bench "$a/compact_2c_s41_mips.bin" 2 "$a/windows_s41_mips.bin" "$a/compact_2c_s41_mips.ref"
```

The forest command takes model, windows and reference paths without a cycle argument. Supply matching trusted fixtures on little-endian hosts. Windows begin with two uint32 counts (windows, columns), followed by row-major float32 features. The reference contains one float64 score per window. Use the producer's cycle count. The threshold is embedded. A release that abstains requires the caller to honor abstention.

The desktop replay in edge/edge.txt matched every Python score and per-window decision on 12 fixtures. For seed 41 MIPS the two-cycle model used 1,545 serialized bytes and 4,116 decoded model bytes, down from 15,244 with expanded float weights. The median was 136.5 ns per window on this host. Timing uses 500 repeated calls per sampled window. The adaptive-fern scorer passed on all three fixtures with zero score error, using 2,381 B to 2,492 B on the wire, 6,737 B of decoded RAM against the 8,192 B edge limit and a median near 130 ns per window. Decoded sizes of the older compact scorers rose by 16 B to 6,162 B and 4,132 B for seed 41 MIPS when the scorer structure gained fields. Decoded bytes include the model structure, layout and weights. They exclude loader buffers, inputs, allocator overhead, stack and executable. Scoring allocates nothing after loading. Benchmark the same fixtures on the intended physical target before claiming device latency, peak memory or energy.

## Reading the technical record

Sections 1–12 describe the original single-provider forest reference and its development evidence. Sections 13–14 describe the compact study, controls and development diagnostics. The deployment instructions above govern current releases. Development timings and earlier marginal-threshold comparisons below are retained for historical comparison.

## 1. Problem, roles and fixed decisions

### 1.1 Roles and observation boundary

In each experiment, hold out a recipient $r$. The three other sites form the training set of labs $\mathcal S$. Select a provider $j\in\mathcal S$ before training. The two remaining sites $\mathcal P_j=\mathcal S\setminus\{j\}$ are senders. Repeat with each eligible provider. The provider is also the coordinator. No central server needs to see the raw records. The experiments simulate these roles in one process.

| Role | Permitted information | Output | Excluded from its learning interface |
|---|---|---|---|
| Offline data custodian | Development identifiers, architecture, family and paired summaries for grouping | Role assignments, manifests and benchmark truth | No trainable model or feature derived from IDs |
| Sender | Own paired traffic panels and host indicators | Availability byte and, if accepted, moment mask and requested bit planes | Other labs' examples, recipient features, verdicts |
| Provider | Own paired panels, two message streams and fixed settings | One fitted 16-tree network regressor | Source verdicts, peer records, recipient test data |
| Recipient calibration | Fixed regressor and distinct known-benign traffic panels | Scalar alert threshold | Host signals, positive validation labels, test data |
| Recipient inference | A network feature vector, frozen regressor and threshold | One score and one binary alert | Host, time order, execution identity, peer connectivity |
| Evaluator | Held-out network panels and truth after fitting | Group-aware metrics and paired comparisons | Any feedback into the fit or calibration of that run |

A sender and the provider must each be able to pair a host profile with network observations from the same local execution. The recipient has a permanent network-only observation boundary. There is no required identity match across institutions. A common syscall vocabulary at training sites and a common traffic schema at all sites are necessary. An unavailable measurement is not evidence that a syscall was absent. A production adapter must distinguish those cases.

This is federated transfer of a training statistic followed by local learning. No global forest is averaged in the reference method. The information restriction is a study scenario, not a law of the dataset. A pooled process could simulate this protocol. There is no claim that distributed access is intrinsically more informative than centralized access.

### 1.2 Reference choices and alternatives

| Decision | Reference for reproduction | Alternative and interpretation |
|---|---|---|
| Sender count | Two external peers, excluding the provider | Largest other peer for a lower-cost comparison |
| Supervision | No purchased training verdicts. Use a positively oriented SYN cue and host co-occurrence | True verdicts only in explicitly supervised diagnostics |
| Screening | Each sender tests its own pairing, then provider tests the one retained partition | Always accept, sender only, provider only and local ranks are controls |
| Precision | Signed 24-bit teacher, progressive planes, first check after four planes, directed trim certificate | Fixed eight bits for a one-message experimental alternative. No universal identity guarantee |
| Training target | Sum of two standardized fields, or traffic midranks on fallback | Hard group alone and within-group rank ordering remain ablations |
| Ranker | One provider's 16-tree ExtraTrees regressor | 6/5/5 trees from three sites only when model sharing is possible |
| Primary ranking endpoint | Mean positive-run window coverage at 5% negative-run any-hit probability | Any-hit recall and ordinary window metrics answer different questions |
| Operational threshold | Marginal order statistic, strict exceedance | A stricter per-fit tail bound is a separate operating point. Choose before evaluation |
| Evidence status | Development rotations, group-disjoint within a rotation | Fresh independent collection needed for external claims |

The label budget counts zero malware adjudications for source training. The method uses development-informed cue semantics and known benign calibration executions. It is not a label-free deployment. The external sender contributes no detector, and the recipient receives no host summaries. The evaluation harness has truth to build comparisons. The standalone learning interfaces do not require it.

## 2. Data, pairing and experimental units

### 2.1 Development data contract

Start with the published per-architecture Parquet tables of [CIC-YNU-IoTMal 2026](https://www.unb.ca/cic/datasets/ynu-iot-2026.html), subject to the collection’s access terms. The starting point is extracted windows. A fresh packet capture or raw syscall trace requires a compatible upstream extractor. This specification does not reconstruct those tools or establish equivalence for another version.

#### From source rows to paired programs

1. Process `arm`, `mips`, `mipsel`, `x86` in that order. In each architecture read `pcap.parquet`, `sar.parquet` and `strace.parquet` in published order. Before any aggregation exclude hashes whose last character, lowercased, is in `cdef`. Keep the original `Hash` string for sorting, joins and hashing. Never use reserved records to construct development groups.
2. Join by exact `Hash` within architecture. Require at least one row in all three tables. Use `MalwareFamily` from traffic (last occurrence in file order), drop `Unknown` and label `Benign` as 0 and every other retained family as 1 for evaluation. Flag conflicting labels in new data. Architecture comes from the source partition. Verify globally unique retained hashes. Resource rows determine eligibility only. No resource measurements enter grouping or training.
3. For traffic, exclude `Hash`, `MalwareFamily` and `Arch`. Check the 39 columns below in order. Read float64, replace NaN with zero and positive and negative infinities with $10^{12}$ and $-10^{12}$ respectively. Keep finite values unchanged. In the reference reduction, process batches of 500,000 rows, stable-sort each filtered batch by hash, then accumulate per-hash sums, squared sums and maxima across batches.
4. For syscall columns beginning with `Call_`, remove that prefix, strip all leading underscores and apply the regex substitution `(_time64|64|32)$` → empty **once**. Then map `newselect` → `select`, `llseek` → `lseek` and `send2` → `send`. Sort the union of these names over the four schemas lexicographically. In batches of 1,000,000 rows, sum each original count column by hash (skip nulls, all-null sum zero), convert sums to float64 and add into the corresponding coordinate of a zero-initialized 167-vector $C_i$. Add collisions, including across batches. For this benchmark a coordinate absent from one architecture contributes zero. Missing entire host records are excluded by step 2. Use $h_{ik}=\mathbf1\{C_{ik}>0\}$ for learning and counts for grouping.
5. Check for 12,816 distinct programs, comprising 6,998 benign, 5,560 Mirai and 258 other positives. Labels describe executions. A flagged malicious window means a flagged window from a positive program. Individual packets have no such verified labels here.

#### Two uses of traffic

**Leakage control.** For each retained program use **all** $N_i$ traffic rows $w$ to form a 118-coordinate summary. Concatenate in blocks, preserving column order within each block.

$$\mu_i=\frac{\sum w}{N_i},\qquad \sigma_i=\sqrt{\max(0,\frac{\sum w^2}{N_i}-\mu_i^2)},\qquad T_i=[\mu_i,\sigma_i,\max w,\log(1+N_i)].$$

All operations on windows are coordinatewise. There are 1,864,915 eligible windows before sampling. The log count undergoes the signed log again in §2.2.

**Learning and scoring.** Make a second pass over traffic in the same file and row order. Initialize a single NumPy `default_rng(0)` (PCG64) before the first architecture. After filtering to retained hashes, assign each surviving row one successive float64 uniform key with `rng.random`. For each program keep the smallest $\min(16,N_i)$ keys without replacement in ascending key order. The streaming equivalent concatenates prior survivors before new rows per hash and keeps `argsort(keys)[:16]` after each batch. Cast retained values to float32, then promote to float64 for calculations. Preserve this order within each owner when assembling panels in split order. Expect 205,020 sampled rows. No signed log, summary, resource feature or identifier enters the 39-column forest input. The cue averages column 5 (`syn_flag_number`), distinct from column 12 (`syn_count`).

See the ordered network schema in [study.yaml](../configs/study.yaml).

<details>
<summary>Host schema and extraction conventions</summary>

#### Ordered syscall dictionary

Indices are zero-based. Short strings such as `cloc`, `g` and `wri` are literal normalized source names. Expanding them would change the benchmark. They should not be interpreted as verified portable syscall identities.

~~~text
000  accept                    001  access                    002  bind                      003  brk
004  cacheflush                005  chdir                     006  chmod                     007  chown
008  cloc                      009  clock_gettime             010  clock_nanosleep           011  clone
012  close                     013  connect                   014  dup                       015  dup2
016  epoll_create1             017  epoll_ctl                 018  epoll_pwait               019  epoll_wait
020  execve                    021  exit                      022  exit_group                023  fc
024  fchdir                    025  fcntl                     026  flock                     027  fork
028  fstat                     029  fstatat                   030  fsync                     031  ftruncate
032  futex                     033  g                         034  ge                        035  get
036  getcwd                    037  getd                      038  getdents                  039  getegid
040  geteuid                   041  getgid                    042  getpgid                   043  getpid
044  getppid                   045  getpriority               046  getrandom                 047  getrlimit
048  getrusage                 049  getsockname               050  getsockopt                051  gett
052  getti                     053  gettid                    054  gettime                   055  gettimeofday
056  getuid                    057  inotify_add_watch         058  inotify_init              059  inotify_init1
060  ioct                      061  ioctl                     062  kill                      063  link
064  listen                    065  lseek                     066  lstat                     067  madvise
068  membarrier                069  mkdir                     070  mmap                      071  mmap2
072  mount                     073  mprotect                  074  mremap                    075  munmap
076  na                        077  nanosleep                 078  open                      079  openat
080  pause                     081  pipe                      082  pipe2                     083  poll
084  prctl                     085  pread                     086  prlimit                   087  ptrace
088  pwrite                    089  r                         090  re                        091  read
092  readlin                   093  readlink                  094  readv                     095  recv
096  recvfrom                  097  recvmsg                   098  rename                    099  restart_syscall
100  rmdir                     101  rt_                       102  rt_si                     103  rt_sig
104  rt_sigact                 105  rt_sigaction              106  rt_sigprocmask            107  rt_sigreturn
108  rt_sigsuspend             109  s                         110  sched_getaffinity         111  sched_setaffinity
112  sched_yield               113  select                    114  send                      115  sendfile
116  sendmsg                   117  sendto                    118  set_robust_list           119  set_thread_area
120  set_tid_address           121  set_tls                   122  setgid                    123  setitimer
124  setpgid                   125  setpriority               126  setresuid                 127  setrlimit
128  setsid                    129  setso                     130  setsockopt                131  setuid
132  shmat                     133  shmget                    134  shutdown                  135  sigaltstack
136  sigreturn                 137  socke                     138  socket                    139  stat
140  statfs                    141  statx                     142  swapoff                   143  symlink
144  sync                      145  syscall_0x193             146  sysinfo                   147  syslog
148  tgkill                    149  tim                       150  time                      151  times
152  tkill                     153  truncate                  154  ugetrlimit                155  umask
156  umount                    157  umount2                   158  uname                     159  unlink
160  unlinkat                  161  utimensat                 162  vfork                     163  wait4
164  wri                       165  write                     166  writev
~~~

For deployment validate extractor version, units, ordered names and presence semantics. Bind a schema digest to each model. A width check cannot detect a column permutation. If sites cannot align the host schema, record that limitation and evaluate traffic-only training separately.

</details>

#### Feature reconstruction checks

Sort programs by original hash string. For sampled windows, concatenate panels in that order, keeping ascending random key order within each. Hash the contiguous row-major little-endian bytes without a header. These SHA-256 values check the development inputs separately from split membership.

| Array | Shape and type | SHA-256 |
|---|---|---|
| Panel lengths | 12,816 signed int64 | `05232b4e55f0ae9b2100c744569c6bed555535a2a1d40c66789aeda90f553a13` |
| Retained windows | 205,020 × 39 float32 | `39ee3846b8aad2a3da103a2e367d78fa6ad2e3f485f4892d608617d7964e9653` |
| Syscall totals before binarization | 12,816 × 167 float64 | `a34c0e79d5878e76e7a69593c57e51f15d0e4d2f43d9b3a1f41fb65e3c95b2e9` |

For site $s$ and program $i$, write the sampled panel as $X_{si}=(x_{si1},\ldots,x_{si m_{si}})$ with $1\le m_{si}\le16$. Pair it with the presence vector $h_{si}$ by program hash. The learner uses no time order.

### 2.2 Exact partition procedure

For each program concatenate $T_i$ and $C_i$ to obtain 285 values. Apply $L(v)=\operatorname{sign}(v)\log(1+|v|)$ elementwise using `log1p`. Divide the resulting row by its Euclidean norm plus $10^{-12}$ in float64 and cast to float32. Connect programs across all four architectures whenever the float32 dot product is at least 0.99 (reference matrix multiplication in blocks of 2,000 rows). Include isolated vertices. Take undirected connected components, including transitive links. Expect **2,429 components**. This offline benchmark design requires privileged information across sites. A real federation would need an independently justified grouping procedure.

For each seed 41–45 and each recipient in the order above, reset the generator. The following pseudocode uses NumPy random calls and Python string order. Component labels themselves do not determine visitation order.

~~~text
groups = components ordered by smallest original Hash string
rng = numpy.random.default_rng(seed)
U = rng.random(len(groups))                 # draw all before any choice
roles = sorted(architectures excluding recipient) + ["adapt", "calibration", "test"]
parts = {role: [] for role in roles}
for group, u in zip(groups, U):
    if u < 0.50:
        sites = sorted(unique architectures in group excluding recipient)
        if len(sites) == 0: continue
        role = str(rng.choice(sites))       # also call with one eligible site
        candidates = group members of architecture role
    else:
        role = "adapt" if u < 0.65 else ("calibration" if u < 0.80 else "test")
        candidates = group members of recipient architecture
        if role == "calibration": keep only known benign candidates
    if no candidates: continue              # no reassignment or replacement
    digest(h) = SHA256(UTF8(str(seed) + ":" + role + ":" + h))
    parts[role].append(candidate Hash minimizing digest, ties by smallest Hash)
for role in roles: sort parts[role] lexicographically
manifest = SHA256(UTF8(json.dumps(parts, sort_keys=True))).hexdigest()
~~~

Use ordinary decimal seed text, default Python JSON escaping and separators (`, ` and `: `), no final newline. Include empty lists. Assert that each component contributes at most one program globally within this rotation. Reserve adaptation rows unused. Retain all sampled windows of each selected program. In sorted order each training site serves once as provider while the remaining two act as peers. Reuse the same manifest and model budget across methods. Programs may recur across rotations. Section 12 gives all 20 expected digests.

For the supported descriptive mean, require at least 20 distinct calibration groups and at least 20 test groups **in each class**. This descriptive cutoff has no formal power justification. Each entry below gives calibration count / benign test count / positive test count.

| Recipient | 41 | 42 | 43 | 44 | 45 |
| --- | --- | --- | --- | --- | --- |
| ARM | 12 / 18 / 89 | 13 / 11 / 76 | 10 / 11 / 84 | 11 / 18 / 72 | 9 / 20 / 64 |
| MIPS | 90 / 119 / 49 | 92 / 125 / 50 | 72 / 133 / 47 | 92 / 118 / 51 | 86 / 123 / 30 |
| MIPSel | 87 / 116 / 43 | 92 / 120 / 43 | 84 / 128 / 50 | 104 / 132 / 43 | 90 / 117 / 27 |
| x86 | 105 / 112 / 52 | 92 / 139 / 60 | 101 / 127 / 53 | 94 / 125 / 53 | 110 / 122 / 37 |

### 2.3 Seed and arithmetic contract

Use zero-based target index $a$ in the fixed order above and zero-based lab position $s$ in the sorted training list. Let $b$ be the rotation seed. Use a fresh NumPy default_rng for each listed permutation stream. Draw each permutation successively with rng.permutation on the original vector. These streams define repeatable development rotations. They reuse the same institutions simulated by architecture.

| Operation | Seed or ordered seed vector |
|---|---|
| Component allocation | $b$ |
| Sender permutation stream | $[b,a,s,822]$ |
| Provider permutation stream | $[b,a,j,500]$, where $j$ is provider position |
| Forest random state | $100b+3a+j$ |
| Pairing disruption, replicate $k=0,1,2$ | $[b,a,s,661,k]$ |
| Common conditional group weights | 9317, reset to the same component-indexed stream per fit |

Use float64 for cues, tests and model inputs, signed int64 for certificate sums and row differences, and explicit binary serialization for the wire. Let $Z(v)=(v-\bar v)/\max(\sqrt{\sum_i(v_i-\bar v)^2/n},10^{-14})$. Use population normalization. A constant vector standardizes to zero. Numerical tie tolerances apply to the Monte Carlo comparisons only. The integer certificate uses strict comparisons without an epsilon.

## 3. From private panels to a training target

### 3.1 Local field and sender reliability

Define $H_s$ to have rows $h_{si}^\top$ and let $u_s=Z(v_s)$, where $v_{si}=m_{si}^{-1}\sum_\ell x_{si\ell,5}$. This traffic cue is assumed to point toward malware. The assumption can be wrong in another network. The statistic weights each run equally, regardless of panel size.

Each sender constructs a $1000\times n_s$ matrix $U_s$. Row zero is the observed $u_s$. Each of the next 999 rows is an independent random permutation of that same vector, sampled with replacement across permutations. Never permute individual windows. Set

$$Q_t=\left\|\frac{1}{n_s}U_s[t,:]H_s\right\|_2^2,\qquad
p_s=\frac{1}{1000}\sum_{t=0}^{999}\mathbf1\{Q_t\ge Q_0-10^{-12}\}.$$

If at most 25 rows qualify, transmit a positive status byte and prepare the moment stream. Otherwise send the zero status byte and end the sender's participation. No sender examines a provider score or target verdict to decide eligibility. The transmitted real direction before quantization is $w_s=H_s^\top Z(u_s)/n_s$. The implementation standardizes the already standardized cue once again for the moment. This is immaterial for nondegenerate inputs in exact arithmetic. Retain the second call for reproducibility.

Under the null that run-to-profile linkage is exchangeable conditional on each lab's fixed data, the observed-inclusive upper-tail construction is conservative, including ties. Two planned sender tests at .025 give a union bound of .05 on accepting any true null in that pair. No independence between the two tests is required for this bound. This is not a bound on the probability of importing a harmful peer. The tests ask whether there is alignment with a cue. Shared build patterns or a common nuisance can produce genuine alignment.

### 3.2 Peer exclusion and finite-sample leverage

For provider $j$ let $\mathcal A_j$ denote the accepted subset of the two other sites. Give each sender equal weight through its own normalized moment. The provider contributes no term to the incoming projection. Division by the number of senders is unnecessary because a positive common rescaling preserves all gap comparisons. Use the sum of transmitted integers in §4.

The decomposition below explains why exclusion can help. Let $Y$ be binary truth, $\pi_s=\Pr_s(Y=1)$ and $d_s=E_s[h\mid Y=1]-E_s[h\mid Y=0]$. For the population counterpart of the centered moment,

$$\operatorname{Cov}_s(h,u)=
\pi_s(1-\pi_s)d_s\big(E_s[u\mid Y=1]-E_s[u\mid Y=0]\big)
+E_s[\operatorname{Cov}_s(h,u\mid Y)].$$

This follows by conditioning the covariance on $Y$. A provider with few examples of one class can estimate a direction dominated by a within-class traffic subgroup. A different lab may still have a useful between-class signal. Applying the external direction to local host rows avoids directly reusing that provider's nuisance covariance. It does not remove all nuisance dependence. The provider still uses its own cue to check orientation and train. This is a finite-data and distribution-shift hypothesis, not an information gain beyond the network Bayes optimum.

A sufficient deterministic condition illustrates the scope. Suppose the true classes both meet the trim requirement. Suppose every projected positive exceeds every negative and the interclass gap is strictly greater than every admissible adjacent gap within either class. Then the ordered gap rule returns the class labels. It follows by comparison of the feasible cuts. The condition is unobserved when training without labels. For a counterexample let $h$ encode only a binary collector setting independent of $Y$ and let $u$ increase with that setting. Both alignment tests can pass and the partition can be stable while containing no malware information. An unlabeled check cannot rule this out.

### 3.3 Provider membership rule

For a score vector $z$ of length $n\ge2$, let $m=\lceil n/20\rceil$. Stable-sort ascending, using one-based order statistics in the following equation.

$$k^*=\min\arg\max_{m\le k\le n-m}(z_{(k+1)}-z_{(k)}).$$

If the winning gap is strictly positive set $g_i=\mathbf1\{z_i\ge z_{(k^*+1)}\}$. If no admissible positive gap exists, set all $g_i=1/2$. A tie in positive gap size uses the earliest position. Equal projected values never split. The reference input is $z=H_j\sum_{s\in\mathcal A_j}W_s$ for the fixed-point vectors in §4. The accelerated decoder may return the same membership without fully reconstructing $z$.

If no peers pass, skip the projection. Otherwise, after establishing one grouping, build $U_j$ as for a sender using the provider permutation stream. Compute

$$D_t=U_j[t,:]Z(g),\qquad
p_j=\frac{1}{1000}\sum_{t=0}^{999}\mathbf1\{D_t\ge D_0-10^{-10}\}.$$

Accept when at most 50 rows qualify. The alternative is one-sided because the direction is prespecified. A constant group field makes every comparison tie and is rejected. The candidate tested here is the single sum of accepted peer directions. Choosing the best of multiple partitions using the same provider cue and then quoting this test would change its interpretation. The candidate must be constructed without using that cue. Receiver validity additionally assumes conditional exchangeability given the external selection and the provider host rows. The sender and receiver bounds are separate. They do not define a combined system error or a false-alert guarantee.

### 3.4 Target, model and score

Let $\operatorname{rank}(u)$ be ascending ranks beginning at one with the mean rank for ties. Choose

$$t_j=
\begin{cases}
Z(g)+Z(u_j), & |\mathcal A_j|>0\ \text{and}\ p_j\le .05,\\
\operatorname{rank}(u_j), & \text{otherwise}.
\end{cases}$$

Standardize $t_j$ once more before regression. A failed screen uses local ranks. Setting the coefficient of $Z(g)$ to zero in the accepted branch instead gives standardized SYN. These two controls differ. With a constant local cue the rank fallback is constant, so the scorer is uninformative. Report that condition. Do not silently buy labels, reverse orientation or select a new cue.

For nonconstant standardized fields $a,b$ with unit empirical norm under $\langle x,y\rangle_n=x^\top y/n$, every unit vector $v$ satisfies $\min(\langle v,a\rangle_n,\langle v,b\rangle_n)\le\|a+b\|_n/2$. The normalized sum attains equality if $a+b\ne0$. This is the angle-bisector justification for the fixed equal weighting. It balances agreement with proxies and gives no predictive-risk guarantee. Exact opposition fails the receiver test.

The local squared-error criterion corresponding to the training weights is

$$\mathcal L_j(f)=\frac1{n_j}\sum_{i=1}^{n_j}\frac1{m_{ji}}\sum_{\ell=1}^{m_{ji}}
\left[f(x_{ji\ell})-Z(t_j)_i\right]^2.$$

Use scikit-learn ExtraTreesRegressor with 16 trees, squared-error splits, max_features set to sqrt, no maximum depth, minimum leaf size 2 windows, default minimum split size 2, no bootstrap and one worker. Pass sample_weight equal to $1/m_{ji}$ for each window and the fixed random state. The factor $1/n_j$ is common to all training weights. The randomized greedy fit does not solve the global minimization over forests. Predict by the arithmetic mean of the 16 tree outputs. The output is a ranking score, not a probability. No post-fit combination with SYN is performed.

## 4. Wire protocol and exact reference

### 4.1 Numerical representation

For binary column $h$ with mean $p$ and a centered cue of empirical norm at most one, $|w_{s,k}|\le\sqrt{p(1-p)}\le1/2$ by Cauchy–Schwarz. Define

$$W_{s,k}=\operatorname{clip}\!\left(\operatorname{roundEven}(2^{24}w_{s,k}),-2^{23},2^{23}-1\right).$$

Use nearest-integer rounding with ties to even. The positive endpoint saturates one integer below $2^{23}$. Thus an unsaturated coordinate has error at most $2^{-25}$ and the positive endpoint can have error $2^{-24}$ in real units, ignoring upstream floating-point error. **Exact means identical to this fixed-point teacher.** It does not mean identical to every continuous projection.

### 4.2 Messages, sizes and ordering

| Stage | Sender to provider | Provider action |
|---|---|---|
| Eligibility | One byte per planned sender. 0 ends participation, 1 continues. | If none continue, select ranks. One active sender is sufficient. |
| Mask | For each active sender transmit the 167 indicators $M_{s,k}=\mathbf1\{W_{s,k}\ne0\}$ in dictionary order, padded to 21 bytes. | Treat masked-out coordinates as exact zero. Count active coefficients for each column. |
| Planes | For each nonzero entry encode $W_{s,k}+2^{23}$ as unsigned 24-bit offset binary. Send the most significant bit of each retained coordinate first, followed by successive planes. | Read all active senders' current planes before updating the common interval. No response is required for the first three planes. |
| Check | First delivery includes four planes. Then one more plane per requested round. | Stop if the certificate succeeds or at plane 24. Count one response byte per active sender at each check before plane 24, including an early stop. |
| Output | No host examples, local score vector or peer forest is transmitted. | Apply the single provider check, choose the training target and fit the forest. |

Within a plane use increasing feature index, pack the first bit in the most significant position of the first byte, and zero-pad the final byte. Each plane has its own byte boundary. Use big bit order as in NumPy packbits and unpackbits. Status and masks are separate. The generator models control flow by advancing streams. The one-byte response is accounted for rather than sent through an actual network. Framing, authentication and transport costs are outside the simulation.

For $b$ received planes and prefix integer $P_{s,k}^{(b)}$ of a nonzero coefficient, the signed lower endpoint is $-2^{23}+2^{24-b}P_{s,k}^{(b)}$. Add $2^{24-b}-1$ for the upper endpoint. It is safe to include zero in an intermediate interval even when the mask excludes it. Sum endpoints over accepted senders to give $\ell$ and $u$ in each coordinate. Write $c=\ell+u$ and $r=u-\ell$. Then every possible **doubled** sum $v$ belongs to $c+[-r,r]$. At full resolution $r=0$ and $c=2\sum_sW_s$. Positive doubling preserves all memberships and ties.

With $a$ accepted peers and $q_s$ nonzero coordinates at sender $s$, the modeled number of bytes from both directions, including statuses, for $4\le b\le24$ is

$$B(b)=2+\sum_{s\in\mathcal A_j}\big[21+b\lceil q_s/8\rceil\big]+a\min(b-3,20).$$

With no accepted sender, $B=2$ and there are no plane rounds. At four planes an early stop entails one reply per sender. Full precision has 21 plane rounds and only 20 replies per sender. For example, if 100 and 104 coordinates are active and the stop is at seven planes, the payload is $2+42+7(13+13)+8=234$ bytes over four plane rounds.

### 4.3 End-to-end pseudocode

~~~text
FitProvider(provider j, two peers, ordered schemas, rotation seeds)
    Validate pairing, component ownership, schema, finite observations and panel lengths
    Compute every site's own standardized run cue on that site's records
    At each peer run the sender test and transmit the status
    If neither peer passed, set target to local cue midranks
    Otherwise
        Receive masks and initialize signed lower endpoints
        For b from 1 through 24
            Receive exactly one more plane from each active peer
            Update c and r from the accumulated prefixes
            If b < 4, continue
            If b = 24 or the directed certificate succeeds
                Resolve the grouping with Cut(H_j c)
                Stop requesting planes
                Exit loop
        Evaluate that one grouping with the provider permutation test
        Use the standardized sum on acceptance and local cue midranks otherwise
    Fit the 16-tree network regressor on standardized targets and run-balanced weights
    Return regressor, schema identifier, training provenance and protocol diagnostics

Calibrate(regressor, disjoint benign panels, prespecified policy)
    Score each window and retain each panel maximum
    Set the threshold by the selected order statistic from section 9
    Return a frozen threshold tied to this model and schema

Predict(window)
    Validate one complete 39-column vector in the agreed order
    Compute the mean tree score
    Return score and the indicator that score strictly exceeds the frozen threshold
~~~

The exact sender streams are the reference path. A one-shot eight-plane variant substitutes the midpoint grouping without a certificate. Test it separately with the screens enabled before treating it as a drop-in replacement under damaged linkage. Prior clean agreement does not prove agreement on a new collection.

## 5. Directed certificate for the trimmed largest gap

### Why the original graph was conservative

Let $n$ be the provider run count and $m=\lceil n/20\rceil$. Sort projected scores ascending. The winning gap is the earliest largest adjacent difference after any $k$ with $m\le k\le n-m$. A zero winning gap gives constant half labels. The previous proof ruled out **every** internal rival gap by requiring connectivity on both sides. An isolated extreme row can force more bits even if the only competing split it induces is too small to be admissible.

The directed test treats each certified comparison as a directed implication and tests the cardinality of the remaining alternatives. It supports the same membership rule and fallback. It does not change the trained objective.

### Lemma and proof

At any message prefix, write the doubled coefficient box as $v=c+\delta$ with $|\delta|\le r$ coordinatewise. Midpoint sorting gives candidate lower block $A$ and upper block $B$. For each $p\in B,n'\in A$ let $e=h_p-h_{n'}$. Require

$$L=\min_e(e^\top c-|e|^\top r)>0.$$

Then every completion preserves the candidate block order, even if observations reorder internally. For any vector $u$, a sufficient condition that its signed projection is strictly smaller than every possible cross-block separation is

$$\min_e\big[(e-u)^\top c-|e-u|^\top r\big]>0.$$

It is exact for this particular strict comparison over the continuous box because the minimum of a linear function is achieved by taking each endpoint against the corresponding sign. The box may contain impossible completions, which is conservative. A cheap sufficient test uses $u^\top c+|u|^\top r<L$. For binary rows the exact expression saves $2\sum_{k:e_k=u_k\ne0}r_k$ relative to independently bounding the two edges for each $e$.

Construct a separate graph on each block.

- On $A$, insert $i\to j$ when the test succeeds for $u=h_j-h_i$. A rival prefix containing $i$ but excluding $j$ would have gap at most $u^\top v$, strictly below the candidate. A competitive lower prefix must therefore contain every outgoing neighbor of every included vertex.
- On $B$, use $u=h_i-h_j$. The same argument applies to an **upper suffix**. It too must be closed under outgoing edges. Reversing the orientation on the upper side is essential.

For a nonempty graph $G$ with $q$ vertices, the largest proper outgoing-closed set, allowing the empty set, has size

$$ M(G)=q-\min_{C\ {\rm source\ SCC}} |C|. $$

Indeed a closed set is a union of strongly connected components. Its nonempty complement is predecessor-closed in the acyclic condensation and must contain a source component. Conversely, dropping just one source component always leaves an outgoing-closed set. Dropping the smallest such component proves equality.

**Stopping rule.** Accept if both $M(G_A)<m$ and $M(G_B)<m$ and the strict separation test holds. Every admissible competing cut must split exactly one candidate block since $A$ precedes $B$ for all completions. If it splits $A$, its lower prefix is proper and must contain at least $m$ runs. If it splits $B$, its upper suffix must do so. Both contradict the respective closure bound. Thus every possible completion has the same winning membership and orientation. This is sufficient, not necessary. A graph-closed set may have no realization as a prefix of any feasible projection. The proof certifies the training partition, not the false-alert rate, malware truth, or minimum possible communication.

**Corollary for the training pipeline.** Fix the private records, peer decisions, coefficient quantization, provider permutation stream and learner seed. If the check stops early, the provider computes the same binary vector as full decoding. Otherwise the fallback to plane 24 computes that vector or the same constant half field by construction. Since the provider test uses only this field and the unchanged local cue, its tail count and its acceptance decision are identical. The regressor receives exactly the same target, examples and weights under either decoding path. With a deterministic implementation in the same numerical environment, the fitted score function is therefore unchanged. This argument would fail if the provider used the partially decoded projection magnitudes as training weights. Only membership may enter the learned field.

### Implementation of the graph check

Use coordinatewise absolute values. For each cross pair store its lower bound. For the cheap within-block comparisons, use the signed midpoint difference and the weighted Hamming distance between binary rows. The cheap test can add all valid directed edges in a dense array. If that graph is inconclusive, inspect both directed orientations of each adjacent pair in midpoint order, checking the cross pairs that the cheap bound could not decide. For entries in $\{-1,0,1\}$, $|e_k-u_k|=|e_k|+|u_k|-2\mathbf1\{e_k=u_k\ne0\}$. This is why shared uncertainty may certify more edges than separate bounds.

~~~text
Certify(H, c, r)
    Form the candidate from Cut(H c)
    If constant or the smallest lower cross-gap bound is nonpositive, return false
    For the lower block and then the upper block
        Build directed edges with the signed cheap test
        Compute strong components and their incoming edges from other components
        If block size minus smallest source-component size is less than m, continue
        Attempt the stronger shared-uncertainty tests on missing adjacent edges
        Recompute components and the largest proper closed-set size
        If that size is at least m, return false
    Return true
~~~

A source strongly connected component (SCC) has no incoming arc from another SCC. A component that fills its graph is its only source, giving largest proper closed size zero. A failed certificate is inconclusive. It never instructs the learner to change the grouping or relax a strict inequality.

### Strict improvement and implementation boundaries

Take 21 binary rows with one $(1,0)$, nine $(0,0)$ and eleven $(0,1)$. Let $c=(-10,4)$ and $r=(1,1)$. The isolated low outlier has the largest gap but cannot stand alone since $m=2$. The winning feasible split is ten versus eleven. The low graph permits only the singleton as its largest proper closed prefix. The high graph is connected. The directed test succeeds while the untrimmed and undirected checks fail. This is a constructive separation even before considering real data.

Both senders pack a nonzero mask, then offset-binary coefficient planes. The provider receives four planes before its first check and requests one additional plane per round as needed. All row differences are represented in integer arithmetic, with weighted Hamming distances calculated in float64 within exact integer range. Skip an expensive refinement if more than 20,000 cross pairs remain ambiguous. Extra exact tests are limited to adjacent midpoint-order pairs. Omitting an edge only weakens the test. Full decoding settles ties deterministically. The maximum number of sequential plane rounds is 21. The graphs require quadratic memory in the provider run count. These assumptions and resource limits matter outside the current data.

### Verification and costs

Independent enumerations checked the closure formula against brute force on 930 directed graphs. On 1,000 generated boxes with 21–24 rows, 163 certified early, including 31 additional successes relative to the untrimmed variant. All 7,277 integer completions of those accepted boxes gave the claimed partition. Ties and constant inputs were also checked. Across all development fits the decoder reproduced every fixed-point reference partition.

| Clean two-peer policy | Mean bytes | Mean plane rounds | Worst bytes |
|---|---:|---:|---:|
| Prior coupled certificate | 288.27 | 8.53 | 736 |
| Directed without trim | 288.27 | 8.53 | 736 |
| Trim without direction | 288.27 | 8.53 | 736 |
| Directed trim, simple independent edge bounds | 251.67 | 7.27 | 390 |
| Directed trim, shared uncertainty | 249.73 | 7.20 | 390 |
| Above with four initial planes | **243.73** | **4.20** | 384 |
| Fixed eight bits, no general certificate | 256.76 | 1 | 266 |

The ablations above exclude two sender status bytes. Eleven of 45 fits required fewer planes than the prior certificate and none required more. Opening with four planes saved six feedback bytes here. The prior rule with the same batching would average 282.27 bytes before status. Most of the reduction came from combining direction and trimming.

**Absolute cost on the same 45 clean fits.** Below, all policies include both statuses, both masks and any feedback. A one-shot policy sends all its planes together and requires no replies. Maxima are observed values.

| Policy | Mean bytes | Maximum bytes | Mean plane rounds | Guaranteed 24-bit grouping |
|---|---:|---:|---:|---|
| One-shot 24-bit | 688.27 | 716 | 1 | Yes |
| One-shot 8-bit | 258.76 | 268 | 1 | No |
| FedCueGuard progressive | 245.73 | 386 | 4.20 | Yes |

With 100 and 104 active coordinates, both senders need 13 bytes per plane. One-shot 24-bit costs $2+42+24(13+13)=668$ bytes. Progressive transmission reaching 24 planes adds 40 feedback bytes for **708 bytes**. That is a full-length session for one mask pair. Comparing means, the certificate saves **442.53 bytes** against one-shot 24-bit and **13.02 bytes** against one-shot 8-bit (differences computed before rounding).

Eight bits reproduced every observed clean grouping. It also had fewer rounds and a smaller observed maximum. Prefer it when occasional disagreement is acceptable and latency matters. For exact agreement, one-shot 24-bit is simpler when a few hundred bytes are cheap. Progressive transmission buys exact agreement with a smaller mean payload in this sample. Extra round trips and framing could consume the savings. The median serialized detector was **1,582,251 bytes** on the separate provider-to-recipient path. Saving 443 bytes is about 0.028% of that size. No end-to-end bandwidth or latency advantage has been demonstrated.

## 6. Scientific novelty and claims

**Defensible contribution.** A lab can determine one trimmed, oriented grouping of its own private rows from incomplete peer moment messages. The directed closure test exploits the fact that a competing prefix must contain at least a prescribed number of runs and that every distance depends on the same unknown coefficient vector. This certifies the grouping before a single provider alignment test and local network fit. The practical contribution is preserving clean results while recovering toward a local fallback under simulated linkage loss. Evidence for the certificate and for detection gain must be reported separately.

The linked sources identify prior operations and delimit the contribution. This comparison cannot establish worldwide priority.

### Prior-art comparison

This is a targeted search, not a systematic review. Search families covered partial least squares (PLS) and federated PLS, cross-modal transfer with missing modalities, personalized peer selection, dependence testing, projection spacing, size-constrained clustering, directed linkage, uncertain graph queries, distributed quantization, and progressive classification. Each comparison concerns the specified mathematical operation. Software replication of every cited method remains outside this evaluation.

| Work and location | Closest shared operation | What survives the comparison |
|---|---|---|
| [Druilhet and Mom, Eq. 7](https://lmbp.uca.fr/~druilhet/PLS.pdf) | Maximizing covariance of the projected predictor and scalar response under a unit norm constraint gives the normalized cross-product. | Take syscall presence as predictor and the local SYN cue as response. The peer direction before rounding is exactly first-component PLS on weighted, site-centered blocks. Neither a new projection nor a fundamentally new spectral learner is defensible. |
| [P3LS, Algorithms 1–2](https://arxiv.org/abs/2401.14884) | SVD of cross-products, masks and distributed regression. | Sending sufficient statistics for PLS is not the distinction. Relay reconstructs a particular local pseudo-label partition without needing all coefficient digits. P3LS addresses a different confidentiality objective. We provide no cryptographic substitute. |
| [Barshan et al.](https://uwaterloo.ca/data-analytics/sites/default/files/uploads/documents/barshan_supervised_preprint.pdf) and [Ren et al., empirical HSIC](https://proceedings.mlr.press/v238/ren24a/ren24a.pdf) | Hilbert–Schmidt independence criterion with linear kernels. | The squared norm of the sender moment is biased empirical linear HSIC with the $n^{-2}$ convention. For a scalar cue the dependence matrix is rank at most one. Its leading direction is also the linear supervised PCA direction up to sign when nonzero. Thus the earlier aspiration to escape supervised PCA by changing just the direction fails. |
| [Peña and Prieto, spacing procedure](https://halweb.uc3m.es/esp/personal/personas/dpena/publications/ingles/2001JASA_prieto.pdf) and [Zadeh and Ben-David, single linkage](https://web.stanford.edu/~rezab/papers/slunique.pdf) | Gaps in one-dimensional projections and edge-order clustering. | At minimum size one, splitting at the largest consecutive gap is cutting a longest edge of a one-dimensional minimum spanning tree. Orientation and deterministic tie handling specify an implementation. |
| [Laber and Murtinho, Algorithm 1 and Theorem 4.1](https://arxiv.org/abs/2401.07091) | Minimum spacing under minimum cluster size and bicriteria clustering. | Minimum size is established. Our two blocks must be a prefix and a suffix of an unknown scalar projection. We certify the winner for a family of projections. Their general metric optimization problem must not be conflated with our restriction. |
| [Carlsson et al., nonreciprocal clustering and Proposition 2](https://arxiv.org/abs/1301.7724) | Directed paths with bounded edge costs allow mutual reachability. | Strong components are standard. Our directed edges are logical implications about any rival prefix. The smallest source component determines the largest proper closed subset allowed by those implications. We need neither mutual reachability of every vertex nor a whole hierarchy. |
| [Mathwieser and Çela, MST uncertainty and verification](https://arxiv.org/abs/2211.15611) | Adaptive information queries for graph problems with uncertain weights. | A peer bit plane changes a common coefficient box for every row pair. The stopping predicate is invariant membership in one trimmed split. Independent edge uncertainty discards cancellation. No competitive ratio or optimal query policy is claimed. |
| [Hanna et al., system model](https://arxiv.org/abs/1911.00216) and [Daumé et al., §4](https://proceedings.mlr.press/v22/daume12/daume12.pdf) | Distributed quantization for classification and interactive communication for learning. | Task-sensitive compression and adaptive learning exchanges are established. Here the provider holds the private design matrix. The unknown quantities are remote training coefficients. Partial reconstruction suffices before a local forest is fit. |
| [FedFomo, §3](https://arxiv.org/abs/2012.08565) and [FedMIR](https://www.mdpi.com/1424-8220/26/10/2954) | Local evaluation of remote models or missing-modality completion and routing. | The proposed check uses no validation verdicts, transferred detector or imputed host at the recipient. It can test only association with a proxy. These methods use different information and are conceptual comparisons, not measured wins. |
| [Phipson and Smyth, §6](https://gksmyth.github.io/pubs/PermPValuesPreprint.pdf) | Monte Carlo permutations with replacement. | The observed-assignment-inclusive tail fraction is a conservative randomization construction under the stated null. It is not an original statistical test. |

### Exact reductions and limits

Stack the peer blocks after multiplying both centered host columns and standardized cues by $n_s^{-1/2}$. The resulting product $X^\top y$ is $\sum_s H_s^\top u_s/n_s$ since $1^\top u_s=0$. Maximizing $(v^\top X^\top y)^2$ over unit $v$ gives the same direction up to sign. This is a mathematical reduction prior to quantization. A pooled unweighted concatenation would weight labs differently. The inspected code also standardizes twice for numerical stability. A zero product has no preferred orientation.

Likewise, for the sender $K=HH^\top$, $L=uu^\top$ and centering matrix $C$, $n^{-2}\operatorname{tr}(KCLC)=\|H^\top u/n\|^2$ for a centered cue. Statistical alignment is not causal evidence of transfer. A shared build environment alone could induce a large value. A good detector under covariate shift is not identified by these unlabeled associations.

A central implementation with access to every lab's statistics can simulate the method. Its value must be established under the communication and observation constraints. Removing the certificate leaves a plausible but conventional low-bit projection-and-distillation pipeline. Removing sender and receiver tests preserves the clean endpoint but exposes linkage-fault failures. Removing host transfer makes the empirical effect on the weak provider disappear. Removing the second peer costs little on average. Removing the directed trim rule increases certified bytes. This is the appropriate granularity for novelty claims.

The main unresolved priority question is whether an existing robust ordered-clustering or distributed decision-certification method already derives the same directed closed-set condition for partial projections. Generic SCC routines, PLS, standard quantization or a permission to trim cannot answer it. A publication should present the lemma as a derivation for this problem, with no “first” claim. The application also needs independent evidence that the asymmetric restriction occurs in deployments.

## 7. How to evaluate the statistical claims

### 7.1 Primary estimand

Let $I_+$ and $I_-$ index positive and benign test runs at the recipient. Let $s_{i\ell}$ denote a network score, $M_i=\max_\ell s_{i\ell}$, and $d_\tau(s)=\mathbf1\{s>\tau\}$. Each run contributes unit mass within its class. Define

$$F(\tau)=\frac{1}{|I_-|}\sum_{i\in I_-}d_\tau(M_i),\qquad
C(\tau)=\frac{1}{|I_+|}\sum_{i\in I_+}\frac{1}{m_i}\sum_{\ell=1}^{m_i}d_\tau(s_{i\ell}),$$

$$A(\tau)=\frac{1}{|I_+|}\sum_{i\in I_+}d_\tau(M_i).$$

The primary endpoint is $C$ at matched $F=.05$. Use all threshold points, without dropping intermediate points. If .05 is between two adjacent false-positive rates, interpolate coverage linearly at that boundary. A probabilistic interpretation uses one common randomized decision for all tied windows within a run. Retain the highest attained recall at repeated false-positive rates. The scoring code duplicates each benign maximum across its windows with weight $1/m_i$ and keeps each positive window's own score at the same weight. This produces the desired run-weighted ROC. The rule uses test truth for **retrospective comparison only**. It is not the threshold installed on a device.

The secondary endpoint is $A$ at matched $F=.05$. The ordinary window endpoint instead gives each window equal weight and matches benign **window** false positives at .05. ROC AUC and average precision use ordinary window scores and inherited execution labels. Calibrated columns use $F,C,A$ at the threshold selected in §9, with no interpolation. For example, a run with four positive windows and one alert contributes .25 to $C$ and one to $A$. Reducing coverage can leave any-hit detection almost unchanged. Tests on up to 16 unordered windows cannot estimate time to detection, alerts per day or the probability of an alert over an unbounded stream.

### 7.2 Comparison units and controls

Each of the three training labs is evaluated as the provider in each rotation. Arithmetic means first weight providers equally within a rotation and then weight supported recipient/seed rotations equally. The provider-specific comparison holds the provider fixed and pairs scores on the same recipient runs. The weakest-provider summary takes the minimum of the three values in each rotation and then averages. Selecting the best provider using test outcomes is an oracle diagnostic only.

For the local and peer ablations, use the same learner, same weights, same panel allocation and same model seed. Unless a rule says otherwise, add the standardized grouping to the same standardized local SYN cue before fitting.

| Rule | Precisely what changes |
|---|---|
| FedCueGuard | Use the sum of the two external host moments. The guarded and unscreened methods have identical clean outcomes here. |
| Local host grouping | Use only the provider's own host moment in the same gap rule. This isolates importing a direction. |
| Largest peer only | Use only the other lab with the largest training run count. Resolve ties in the sorted lab order. |
| Local traffic ranks | Fit on local cue midranks alone. This is the actual fallback. |
| Traffic summaries (156 indicators) | Replace binary syscall presence by 39 positive-mean indicators and three within-site quartile exceedances per feature, for 156 binary coordinates. Compute peer moments and apply them to the provider in this representation. |
| Pooled | Include the provider's moment with both peers. This changes the direction, independently of the screening question. |
| Fully supervised diagnostic | Replace the binary proxy with verified run labels while retaining the local cue. Extra information makes this an unequal-budget reference. |
| Shared ensemble (16 trees) | Fit each provider with peer assistance and average predictions from its first 6, 5 or 5 trees in sorted lab order. This assumes full model exchange. |
| Linkage controls | Replace whole host profiles by permutations within site after selecting one representative per component. Hold cues and the remaining sites fixed. No individual windows are separately shuffled. |

The reference procedure does not average trained peer forests. The shared comparator uses multiple training corpora and extra training work, even though its deployed tree count is identical. The 156-indicator control is a specific traffic representation. Its performance does not bound all network-only methods. It exchanges summary statistics. Section 13 adds network-only FL, personalization and privileged proxy distillation.

### 7.3 Main measurements

Percentages below come from the stored supported rotations. Matched, Any and Window use the three definitions above. CalFPR, CalCov and CalAny use the original marginal rule. The comparison is on intact links. In the clean sample the guarded method retains both peers, so the unscreened sum and FedCueGuard yield identical metrics.

| Rule | Matched | Any | Window | AUC | AP | CalFPR | CalCov | CalAny |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FedCueGuard | 88.51 | 98.21 | 93.35 | 97.55 | 96.83 | 3.92 | 87.54 | 97.85 |
| Local host grouping | 86.77 | 98.04 | 92.62 | 97.47 | 96.64 | 4.32 | 85.75 | 97.68 |
| Local traffic ranks | 86.23 | 97.21 | 91.81 | 96.90 | 96.00 | 4.53 | 85.61 | 97.16 |
| Traffic summaries (156 indicators) | 84.53 | 97.43 | 91.56 | 97.00 | 95.98 | 4.66 | 82.88 | 96.94 |
| Largest peer only | 88.20 | 98.15 | 93.30 | 97.58 | 96.83 | 4.13 | 87.31 | 97.73 |
| Shared ensemble (16 trees) | 90.67 | 98.84 | 93.65 | 97.63 | 96.95 | 3.48 | 89.91 | 98.49 |

**Interpretation.** Against the equivalent local host rule, ARM gains 4.97 percentage points, with median gain 4.86 and 14 wins out of 15. Against local SYN ranks it gains 2.43 points. The other providers together gain just 0.13 points over local host fitting. Across all providers the mean gain is 1.74 points, the median zero. The second peer adds 0.31 points on average over one, also median zero. One ARM-to-x86 rotation accounts for much of that difference. Dropping that rotation as a sensitivity check reduces the mean incremental gain to 0.10 points. It remains in all primary results.

**ARM was the lowest-scoring provider in all 15 supported rotations**, strictly below both others on matched coverage for FedCueGuard, local host grouping, local traffic ranks, the largest peer and the 156-indicator traffic control separately. The ARM comparison and the minimum-provider comparison therefore reuse the same outcomes. The ARM focus was chosen after seeing these results. Processor architecture, workload and site identity are confounded.

The mean minimum coverage over the three providers was 84.02% for the relay, 79.05% for local gap and 81.59% for local rank. In 45 paired comparisons against local gap, the relay won 19, lost 10 and tied 16. Against local ranks it won 43 and lost two. Against one peer it won eight, lost eight and tied 29. Among providers other than ARM the local gap comparison produced five wins, nine losses and 16 ties. This is a concentrated benefit, not evidence that every provider improves.

The original teacher ablations also explain why the traffic term stayed. Hard peer groups alone reached 87.63% matched coverage and 98.85% matched any-hit versus 88.51% and 98.21% with the sum. Combining the fields lifted calibrated coverage from 83.11% to 87.54% but cost 0.64 points of matched any-hit. The ARM provider's calibrated mean rose from 69.15% to 82.31%. In the original hard-label diagnosis, three ARM-to-MIPS fits fell below 15% calibrated coverage. The minimum over supported ARM-provider outcomes after combining signals was 69.06%. This is development-guided selection. The evidence identifies sensitivity to the field construction without isolating a causal mechanism.

### 7.4 Architecture and seed breakdown

In the next table “provider ARM” means models trained on ARM for other recipients. “Recipient ARM” means detectors trained elsewhere evaluated on ARM. The latter has no supported calibration estimate. All mean metrics in the recipient table average the three providers and five seeds. The ARM row is excluded from the supported mean. Here n/a means the calibration rank is unavailable. The retrospective ranking metrics remain descriptive.

| Recipient | Use | Matched | Any | Window | AUC | AP | CalFPR | CalCov | CalAny |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ARM | descriptive | 67.98 | 90.45 | 73.39 | 87.14 | 97.38 | n/a | n/a | n/a |
| MIPS | supported | 91.20 | 99.01 | 94.53 | 97.97 | 97.32 | 3.04 | 89.82 | 98.43 |
| MIPSel | supported | 91.46 | 99.44 | 95.08 | 98.31 | 97.55 | 4.46 | 90.71 | 99.44 |
| x86 | supported | 82.87 | 96.18 | 90.44 | 96.37 | 95.62 | 4.27 | 82.09 | 95.67 |

For each supported rotation, the first four scores below use ARM as provider. The final two entries average all three providers for that recipient. All are matched coverage percentages. The unrounded per-fit evidence and stress data allow inspection of each case.

| Seed | Recipient | ARM local host | ARM ranks | ARM largest peer | ARM FedCueGuard | All local host | All FedCueGuard |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 41 | MIPS | 85.97 | 87.12 | 90.69 | 90.69 | 89.41 | 90.86 |
| 41 | MIPSel | 86.92 | 88.66 | 92.15 | 92.15 | 92.83 | 94.57 |
| 41 | x86 | 73.32 | 74.64 | 82.09 | 82.09 | 81.65 | 84.50 |
| 42 | MIPS | 87.62 | 85.75 | 88.50 | 88.50 | 92.62 | 92.83 |
| 42 | MIPSel | 78.78 | 84.01 | 87.79 | 87.79 | 88.32 | 90.79 |
| 42 | x86 | 72.08 | 71.25 | 69.06 | 69.06 | 79.97 | 79.31 |
| 43 | MIPS | 81.52 | 86.30 | 87.50 | 88.03 | 87.54 | 89.94 |
| 43 | MIPSel | 76.75 | 82.62 | 87.88 | 88.00 | 87.83 | 91.54 |
| 43 | x86 | 63.92 | 69.46 | 66.63 | 76.18 | 76.77 | 80.86 |
| 44 | MIPS | 87.38 | 87.50 | 88.11 | 88.11 | 92.57 | 92.93 |
| 44 | MIPSel | 84.74 | 85.32 | 86.19 | 86.19 | 90.65 | 90.75 |
| 44 | x86 | 73.82 | 82.67 | 78.30 | 78.30 | 82.63 | 85.53 |
| 45 | MIPS | 81.88 | 82.50 | 83.75 | 83.75 | 88.12 | 89.44 |
| 45 | MIPSel | 80.32 | 80.09 | 85.19 | 85.19 | 88.04 | 89.66 |
| 45 | x86 | 70.71 | 75.98 | 76.22 | 76.22 | 82.62 | 84.18 |

### 7.5 What the uncertainty ranges mean

The table reports FedCueGuard minus each comparator. The “Other providers” category pools the two non-ARM providers in each supported rotation. Mean and median refer to the observed paired differences across fits. P2.5 and P97.5 are quantiles of the reweighted mean differences. All four columns use percentage points.

The paired reweighting uses 400 draws with a common exponential weight per global component ID across rotations and recalculates the matched operating point. Conditional central 95% ranges for FedCueGuard minus local host are +0.98 to +2.09 points overall, +2.77 to +6.27 with ARM training and −0.35 to +0.31 elsewhere. FedCueGuard minus the largest peer ranges from −0.07 to +0.49 overall. These describe sensitivity of fixed scores to test-group weighting. They omit training variation, repeated design choices, family dependence and site sampling. They are not confirmation intervals.

| Provider | Comparator | Fits | Mean | Median | P2.5 | P97.5 |
| --- | --- | --- | --- | --- | --- | --- |
| All providers | Local host grouping | 45 | 1.74 | 0.00 | 0.98 | 2.09 |
| All providers | Largest peer only | 45 | 0.31 | 0.00 | -0.07 | 0.49 |
| All providers | Local traffic ranks | 45 | 2.28 | 2.12 | 1.35 | 2.86 |
| All providers | Traffic summaries (156 indicators) | 45 | 3.98 | 2.50 | 3.11 | 5.39 |
| ARM | Local host grouping | 15 | 4.97 | 4.86 | 2.77 | 6.27 |
| ARM | Largest peer only | 15 | 0.68 | 0.00 | 0.11 | 1.09 |
| ARM | Local traffic ranks | 15 | 2.43 | 2.75 | 0.36 | 3.46 |
| ARM | Traffic summaries (156 indicators) | 15 | 8.31 | 8.54 | 6.04 | 10.67 |
| Other providers | Local host grouping | 30 | 0.13 | 0.00 | -0.35 | 0.31 |
| Other providers | Largest peer only | 30 | 0.12 | 0.00 | -0.28 | 0.30 |
| Other providers | Local traffic ranks | 30 | 2.21 | 2.12 | 1.64 | 2.85 |
| Other providers | Traffic summaries (156 indicators) | 30 | 1.82 | 1.51 | 1.30 | 3.08 |

For each replicate, the same component receives the same exponential weight wherever it appears, preserving pairing across compared models. Multiply test windows by that component weight and inverse panel length, recompute the empirical ROC boundary, then average paired differences. The extra deterministic unit-weight row in the bootstrap helper checks its ordinary metric implementation. It is not an extra draw. No tests were used to select a “significant” recipient. The ARM-provider emphasis arose after observing development results. With only a few proxy sites, neither a narrow conditional range nor a large number of repeated fits demonstrates site-population validity.

## 8. Pairing faults and ablations

The site-specific intervention holds the provider fixed while shuffling whole host profiles within each peer, then reverses that intervention. Each group contributes one representative. A traffic-only counterpart uses positive presence and within-lab quartiles on all 39 network features, yielding 156 binary coordinates alongside the 167 host coordinates. This is a closer capacity control than 39 presence bits, although its features are correlated and it is not an upper bound on traffic-only methods.

The following are stress experiments, **not measured linkage error rates**. For each supported provider fit, repeat each imposed fault with three seeded whole-group permutations. Each condition therefore has 135 fits, compared with 45 clean fits. “Both checks” denotes sender-side dependence screening and one provider-side alignment test on the retained sum. The stress results are exploratory.

| Condition | Original sum | Provider checks sum | Sender check only | Both checks | Rank fallback alone | Mean two-check bytes |
|---|---:|---:|---:|---:|---:|---:|
| Clean | 88.51% | 88.51% | 88.51% | 88.51% | 86.23% | 245.73 |
| Larger peer mispaired | 87.53% | 87.53% | 87.77% | 87.77% | 86.23% | 143.14 |
| Smaller peer mispaired | 88.18% | 88.18% | 88.20% | 88.20% | 86.23% | 108.61 |
| Both peers mispaired | 66.00% | 85.65% | 85.26% | 86.19% | 86.23% | 8.01 |
| Provider mispaired | 81.33% | 85.90% | 81.33% | 85.90% | 86.23% | 245.73 |

This is recovery toward a good local fallback under severe linkage loss. Saying that the checks improve normal detection by 20 points would be misleading. The receiver-only check already recovers much of the damage. The sender check primarily saves messages on damaged links. With both peers shuffled the dual rule used the fallback 133/135 times. When only the provider was shuffled it used the fallback 126/135 times. With clean records every supported fit retained both peers. A wrong pairing may occur gradually or systematically rather than as a uniform permutation. None of these cases tests malicious manipulation, partial linkage, natural temporal drift or confidentiality.

An additional alternative tested all three candidate partitions at the provider with a Bonferroni adjustment and selected among them. It reached 85.96% with both peers shuffled and 86.20% with provider shuffling. It needs individual sender partitions as well as their sum. The final version certifies only one sum and can avoid sending uninformative summaries. The largest-peer control achieved 88.20% on clean data. Its clean score alone cannot establish fault tolerance.

**Reproduction of the stress arms.** The larger and smaller peer are defined by local training run counts excluding the current provider, in stable descending order. For each repetition use one permutation of complete host rows per affected lab. The original cues, network learner, data roles, and calibration examples stay fixed. When the provider alone is disrupted, recalculating the sender tests cannot detect that local mismatch. This is why a separate receiver check is useful.

Each supported stress condition contains 15 rotations × 3 providers × 3 repetitions. Under only the larger peer's fault, the dual rule used the smaller peer alone in 134/135 fits. Under only the smaller peer's fault it used the larger peer alone in 132/135. With both senders mispaired, calibrated coverage rose from 64.25% to 85.58% and realized benign alerts moved from 4.33% to 4.49%. With only provider mispairing calibrated coverage rose from 79.99% to 85.18%, and benign alerts moved from 4.34% to 4.42%. Local ranks alone were competitive in both severe cases. Reliability means recovery toward a local baseline here. It does not mean that every unusable link can be detected.

The sender check was added after observing provider-only screening failures. When both peers were mispaired, adding it improved the provider-only result by 0.54 points. When the provider was mispaired it added zero. The respective two-check results remained **0.04 and 0.33 points below** using local ranks alone. These comparisons show recovery toward baseline under simulated faults. Independent tests with naturally occurring errors remain necessary.

## 9. Calibration and deployment policy

### 9.1 Marginal comparison policy

For $n_0$ distinct known-benign calibration runs, get one maximum score per run and sort ascending to obtain $B_{(1)},\ldots,B_{(n_0)}$. Use $k_0=\lceil .95(n_0+1)\rceil$. Set $\tau=B_{(k_0)}$ if $k_0\le n_0$ and $+\infty$ otherwise. The operational alert is $\mathbf1\{f(x)>\tau\}$, strictly greater. Each decision uses only a window. The calibration and evaluation tasks require offline grouping to measure repeat contacts.

Under exchangeability of the calibration maxima and the next benign maximum, conditional on a fixed independent scorer, the next rank is uniform after random tie breaking. The strict threshold is conservative on ties, giving marginal exceedance probability at most $(n_0+1-k_0)/(n_0+1)$ when the rank is available. This is a probability averaged over calibration draws. It does not force each realized site or fixed calibration panel below 5%. With fewer than 19 calibration runs the default rank is unavailable. The separate support convention uses 20. A device with an infinite threshold is uncalibrated and produces no alerts. It must not be reported as having validated zero false alarms.

### 9.2 Population-tail release policy

Under §9.1 the mean benign test alert rate was 3.92%, yet **14/45** supported fits exceeded 5% and the maximum was 8.47%. To limit the chance of selecting a threshold with excessive population risk, use the following alternative with $n=n_0$.

A stricter alternative follows the [Neyman–Pearson order-statistic framework](https://www.jmlr.org/papers/volume25/22-0795/22-0795.pdf). For a fixed scorer independent of i.i.d. benign calibration maxima, set the smallest $k$ satisfying

$$\Pr\{\operatorname{Binomial}(n,.95)\ge k\}\le .05.$$

Use the $k$th smallest maximum with strict exceedance or infinity for $k>n$. If the true tail above the selected threshold exceeds .05, at least $k$ draws must be strictly below the population .95 quantile. The probability for each draw is at most .95. This gives the binomial bound even with atoms. It is per fit, over calibration samples, under the stated assumptions. It is neither simultaneous protection for all sites nor a guarantee about finite test fractions. Existing panel grouping and real-world drift may invalidate the assumptions.

| Peer classifier | Mean calibrated coverage | Mean benign-run hits | Fits above 5% | Calibrated any-hit |
|---|---:|---:|---:|---:|
| Original marginal rule | 87.54% | 3.92% | 14/45 | 97.85% |
| Stricter rule | 79.19% | 1.06% | 1/45 | 96.13% |

The stricter option costs 8.35 coverage points. Its one empirical exceedance was 5.60% on x86 at seed 44. ARM-provider coverage under the stricter rule was 70.64% versus 66.21% with the local host counterpart and 69.76% with local ranks. Use the operating point justified by the intended false-alert requirement. The improved framework does not silently switch the primary endpoint.

For instance, with 90 calibration runs the marginal rule uses the 87th maximum. The stricter rule uses the 90th maximum. For this second policy, a finite threshold becomes possible when $.95^{n_0}\le .05$, first at 59 independent benign runs. At $n_0=0$ both policies abstain. The formula describes a single calibrated classifier. Repeated model selection on the same calibration panel or changed panel construction invalidates the stated interpretation. Never choose between the two policies by looking at test coverage.

## 10. Engineering evidence and limitations

The development simulation separated sender, receiver, fitting and inference. Peers yield only status, mask and requested bit-plane bytes. The provider reconstructs a partition without reading their full vectors. The simulator controls continuation by advancing generators and counts a one-byte response per active peer for each nonfinal request or stop. No real network transport was measured. The test harness has ground truth for evaluation. Neither training function receives verdicts. An extra inference column is rejected. Protocol costs assume a common, already aligned 167-column syscall dictionary. Cross-architecture syscall semantics and dictionary agreement require validation at new sites. These messages have no formal privacy protection. Per-coordinate summaries, masks, status and reply counts can disclose local properties.

The end-to-end replay recalculated sender decisions and receiver fields from cached data and refit each distinct provider target. Identical targets within a provider rotation reuse their fitted model. The replay checked message counts, acceptance or fallback and every metric against all **780** records, including unsupported recipients. These are 20 rotations × 3 providers × (one clean case + four stresses × three permutations), not 780 independent tests. Prediction equivalence for certified splits follows from identical targets and seeds. Direct assertions compare all eight metrics, not every raw predicted value.

For the 45 supported clean fits, median in-process protocol plus local fitting time was 69.8 ms with a 37.5–132.1 ms range, excluding cache loading, initial cue computation and calibration. The serialized scikit-learn regressor took a median 1,582,251 bytes. Median batch throughput corresponded to 0.94 microseconds per window over five prediction calls per fit. This is workstation batch timing, not single-sample latency on a constrained endpoint. Peak process RSS across the replay was about 523 MiB including the dataset and harness. Hardware suitability remains open.

### 10.1 Computational costs

Let $d=167$, $R=1000$ including the original permutation and $n$ be the number of provider runs. A sender's dependence test costs $O(R n_s d)$ operations with dense products. The current vectorized code stores $O(R n_s+R d)$ intermediate values. A provider computes one local alignment in $O(Rn)$ after decoding. These permutations cost computation even when they save traffic.

For one certificate check, computing all pairwise weighted Hamming distances costs $O(n^2 d)$ and the graph representation consumes $O(n^2)$ memory. Strong components require linear time in vertices plus retained edges. The optional exact comparisons are more expensive. At most order $n$ neighbor directions each scan up to order $n^2$ cross pairs and compare at most 20,000 ambiguous differences in $d$ coordinates. A conservative additional time bound is $O(n^3+n\,d\min(n^2,20000))$ per check. Full decoding bypasses the last check. Do not infer scalability to very large providers from these small panels. A production implementation can decline extra edge refinements and request more planes while preserving correctness.

At inference, a single window visits one path in each of 16 trees. Cost is the sum of path lengths and the score reduction, plus feature extraction. There is no imposed maximum depth. Serialized size is estimator-dependent. The 102-byte example in the earlier risk-tree study is a different classifier with a different training algorithm. Do not use it as the relay's memory footprint.

### 10.2 Limitations that change the claim

| Limitation | Consequence for the claim | Specific next test or mitigation |
|---|---|---|
| Architecture is a proxy for an institution | Results do not establish independent organizational transfer | Select providers by a real operational role before evaluating new sites |
| Benign generation and positive family concentration | Host and SYN associations may identify the collection pipeline | Measure realistic benign applications, family-held-out outcomes and time shift |
| Poor support for ARM recipients | No validated ARM-recipient operating point | Increase independent benign panels and report how many sites abstain |
| Development reuse | Design and comparator choices depend on the same collection | Use a distinct, lawful corpus or genuinely unseen groups under a recorded protocol |
| Shared host vocabulary | Different syscall availability or instrumentation can corrupt alignment | Compare actual extractor semantics, structural missingness and explicit mapping errors |
| Random stress disruptions | The benefit need not transfer to partial or correlated faults | Test realistic linkage errors with independent provenance and severity strata |
| Positive cue orientation | A coherent but irrelevant signature can pass both checks | Evaluate across networks with different benign TCP usage and cue reversal |
| Disclosure through the protocol | Masks, directions, test status and stopping times can reveal site characteristics | Quantify disclosure and account for the effect of any protection on the coefficient box |
| Transfer of a forest to the recipient | Training traffic savings do not imply small inference memory | Measure full delivery, extraction, cold-start and per-window latency on target hardware |
| Other learning paradigms | Equal local tree counts do not cover all credible alternatives | Validate the additional §13 comparisons across independent sites |

Raw records stay local in the mathematical protocol. The simulator does not implement secure aggregation, differential privacy, authenticated transport, malicious-participant tolerance or protection against inference from summaries. No classifier can be assumed robust to untrusted updates. The precision proof assumes honest, internally consistent prefixes and fixed local rows. A protection mechanism changing coefficients changes the reference teacher unless its perturbation is included in the certified interval.

## 11. Implementation checks

### 11.1 Acceptance tests for faithful implementation

| Test | Expected behavior |
|---|---|
| Constant cue or all identical host rows | No spurious positive sender evidence. The constant provider partition fails the receiver test. A constant fallback yields an explicitly uninformative scorer. |
| One failed sender | Only the retained sender contributes coefficients. The original cutoff remains .025 for each planned peer. |
| Two failed senders | Two status bytes, no planes, no provider projection and rank fallback |
| Positive and negative endpoint | Signed integers saturate at 8,388,607 and −8,388,608 respectively. Zero coordinates remain masked. |
| Identical top gaps | Earliest feasible gap wins at full precision. A tie cannot be certified by replacing strict comparisons with non-strict ones. |
| Small samples | Trim is ceil(n/20). Check the discontinuity at 20 to 21 and 40 to 41. Fewer than two provider runs cannot support a split. |
| Correlated coefficient uncertainty | Compare each certified candidate against all completions on small boxes. Verify the upper-side edge orientation explicitly. |
| Input boundary | Reject host columns, reordered or nonfinite network input, mismatched schema and missing owner rows. Width alone cannot detect a concealed reorder. |
| Calibration | Scores equal to the threshold are not alerts. Missing rank yields abstention. No recipient test labels enter selection. |
| Reproducibility | Recreate the existing manifests, reference group fields and all eight metrics. For a new numerical backend, explain any rounding differences before interpreting detection changes. |

## 12. Reproduction and evidence map

The reference package includes development preparation, teaching, evaluation and design checks. Source telemetry, fitted estimators and per-fit predictions are excluded. Section 13 reports separate research experiments. The observed replay environment used Python 3.12.3, NumPy 2.3.5, SciPy 1.18.0 and scikit-learn 1.8.0. These versions describe one environment and do not guarantee bitwise identity across platforms.

1. Reconstruct the two traffic views and syscall counts in §2.1. Verify the ordered names, hash restrictions, owner counts and sampled panel sizes before assigning roles.
2. Rebuild §2.2 independently. For seed 41 with ARM held out, expect 285 MIPS, 293 MIPSel and 381 x86 training programs, 57 unused adaptation programs, 12 benign calibration programs and 107 test programs (18 benign, 89 positive). Compare all digests below. They check role membership and ordering only. They cannot detect altered feature values or different sampled windows.
3. Fit the full 24-bit reference first. For seed 41 with MIPS held out and ARM training, both sender p-values were 0.001. Both peers passed, the progressive exchange used 218 bytes and matched coverage was 90.69%. Establish agreement of memberships, fallback decisions and targets before comparing fitted predictions.
4. Compare the three communication policies on identical masks. Reproduce clean results for 60 fits, report the 45 supported fits separately and mark unavailable calibration as n/a. Then repeat the four faults with three permutations each. Log per-fit counts and all eight metrics. Report discrepancies before interpreting pooled scores.

### Reproduction commands

The package runs the retained studies through the CLI. Study commands check prepared digests. The default configuration binds cached stages to the complete CLI source snapshot. The costs and compact sensitivity commands recompute measurements. Release and prediction have separate artifact paths. Cold runs take about 5 to 25 seconds per study and about a minute for the guard ablations, which fit about 1,200 forests. Cached runs of a single study take about a second.

| Command | Reproduces |
|---|---|
| `splits`, `screen`, `teach`, `evaluate`, `exchange` | §2.2 digests, the sender check, the reference table in §7.3 and the exchange sizes in §4 |
| `compact`, `release`, `predict` | The compact detector in §13.3, §13.4 and its serialization, calibrated release and standalone inference |
| `forests`, `budget`, `federated`, `attribution` | The comparisons and contrasts in §13.5 |
| `faults`, `guards` | The source-wide faults in §13.5 and the pairing faults and guard ablations in §8 |
| `uncertainty` | The ranges in §7.5 |
| `subsets`, `enrichment` | The source-removal and training-mix observations in §13.6 |
| `costs` | The size, memory and timing measurements in §10.1 and §13.4 |
| `results` | Runs every study and writes the CSV tables under `results/` |

Prepared tables include `source_order.npy`, the position of every program in the source file. The bootstrap labels a global component by the smallest source position among its programs, which reproduces the saved draws exactly. A table sorted by hash would number the components differently and shift every interval by about 0.05 points.

### Expected split digests

| Seed | Recipient | SHA-256 of role manifest |
|---:|---|---|
| 41 | arm | `0d799b77088dfffc384bc5dd1911d7362d95d343752a4c4b2e1b280ead84a7a7` |
| 41 | mips | `89bae03921e8ccab8dc3ed3979d65f8114117a2e924a4a63979667eff5b65923` |
| 41 | mipsel | `63b488b1d175c54a11a72bb09fa6d8ac21c9c737ad413641b4715e65f1bb6054` |
| 41 | x86 | `51ab4d0f88892e17cd2dd03ddcd2559e9720a68f071298c5cd196733ec642c9f` |
| 42 | arm | `d055fa32e9e6909cb6371b77feeacae7c362575977cf20661ada6bd5f4836a22` |
| 42 | mips | `358c14c310cf79f9c984f15b346004397c41ec973d9c0d97b9fbee4fae3dfd48` |
| 42 | mipsel | `e416de82a9062ed4fc5be05c9edf1d0220aedfe7f2b8c34f2db438afd1268bce` |
| 42 | x86 | `3f763f4d48978884524c5f2ca9eeda0660b132b3e5f0c002901e8a675eb601bd` |
| 43 | arm | `9bde750d24ffc42312c5c006df103601e84096baa390071b848b8bbe33734e9d` |
| 43 | mips | `62f49aa8c569129abefbefc4b600d933e307c367828cc2b1b43478f9cdfa966a` |
| 43 | mipsel | `3bd44bab1432641f6facba1239681966060b2cd3a9498c1657ba385cf03ebbba` |
| 43 | x86 | `63a25cd64db1ccd001006cf312d8e2cfd514a0000154608396f815ae635f3e67` |
| 44 | arm | `ee49f6cea55d31d37f6164f66b343b6f0804c49c9bae235e3566204e4758a909` |
| 44 | mips | `99c0bae2b54da3021a0849e03a4b25cd1910f6cd0bfa020903484b52cf732b99` |
| 44 | mipsel | `d98f1d36358f19fb088f2eb403ee76fc2a8f2f1d5a09363fa61b7665546dd542` |
| 44 | x86 | `318864d4dcf4fdff715054b6b1088e62621de7abbb9f10ba796b3a0687eef6d5` |
| 45 | arm | `01404e4a6eee2c11f1eb84bb443b131cd7378444bdbb3aced6cb1fd8f06096e0` |
| 45 | mips | `fa2eee808244cdbd118ccb05e8b3312d5d6a103c6ba23f91d8ba46f920183f4e` |
| 45 | mipsel | `eef9d7ffbcbacbb6e40f954d8640e8d8cacc7f4a382cbea6757a2880433b8542` |
| 45 | x86 | `f489a25b6c549541bd43f3cf9ea6921b53b091d719816683dbb1e4789fad9bef` |

## 13. Compact detector and comparison study

### 13.1 Decision and evidence boundary

**Carry forward the compact detector as the preferred size-constrained research candidate.** It averaged **90.31%** matched coverage with a median **2,267 bytes** including a threshold. A small shared forest reached **88.32%** at 2,650 bytes. Where the size constraint is immaterial, the strongest tested 16-tree ensemble reached **90.74%**. The compact detector gives up some ranking quality, and the evidence does not establish superiority across independent sites.

Sections 1–12 specify the archived reference and its experiments. In the new variant every rich site builds its own groups and sends traffic histograms. The server constructs a **single common detector**. One external direction per site suffices on this benchmark. The exact progressive certificate is optional for recovering a group assignment and is outside the compact model's accuracy claim. Keep the original forest as a regression reference.

All results here are exploratory. The [rotation-level measurements](../results/development_comparisons.csv) include losses, unsupported recipients and stress controls. These original measurements predate the current release policy. The study reuses the same development programs. Subsequent random layouts and subsamples probe sensitivity, with no independent confirmation.

### 13.2 What the original comparisons missed

The original single-provider lift conflated two questions. Does a peer improve one source's grouping? Can a federation aggregate useful information without moving trees? To separate these, change the supervision and hold the deployed ensemble composition fixed at 6/5/5 trees. Fit 16 per source and use the leading trees, with site predictions weighted by the tree counts. Each shared result contributes once per rotation.

| Supervision | Mean single-provider coverage | Shared 16 | Shared 48 |
|---|---:|---:|---:|
| Local network midranks | 86.23 | 86.93 | 88.02 |
| Continuous network cue | 85.50 | 88.60 | 89.32 |
| Local host grouping plus cue | 86.77 | 90.69 | 90.78 |
| Largest peer plus cue | 88.20 | **90.74** | 90.86 |
| Both peers plus cue | **88.51** | 90.67 | **90.96** |
| Cross-fitted privileged teacher plus cue | 85.68 | 90.17 | 90.76 |

External minus local host coverage changes from +1.74 points for single fits to about −0.02 with shared trees. For 14 of the 30 non-ARM fits the local and two-peer cuts were identical. Mean disagreement across the 15 ARM fits was 8.09% of training runs. It was below 1% in each other sorted source position. Identical cuts with the same cue, learner and seed imply identical fits. Within-group rank corrections using only the common signed part of two peer projections reduced single-provider coverage to 85.53%. Continuous peer projections yielded 85.79%. These results motivate changing what the sites aggregate.

**Additional baselines.** All student tasks here use the same network inputs and zero training verdicts. Only the offline stress sampler in §13.6 uses class labels to choose the source mix. The comparison family includes these concrete implementations.

- **Privileged distillation.** Within each source, permute programs using the forest seed and split into four folds using NumPy array_split. For each fold train a 16-tree ExtraTrees regressor on the remaining syscall presence rows to predict the standardized cue. Use square-root feature sampling, leaf minimum two and forest seed plus fold index. Predict each held-out program once. The original student receives the sum of standardized cue and standardized out-of-fold score, then standardizes that sum. The compact student uses the two-means split of the held-out predictions. Repeat with program-mean network features to check the value of privilege. This is proxy regression distillation, with 64 additional teacher trees per site. A label-trained teacher would change the supervision budget.
- **Network FedAvg.** Use a fixed feature map with 143 coordinates. Signed-log transform each window and center and scale by the equal-site mean and standard deviation, each run weighted equally within its site. Floor the deviation at 0.001 and clip the result $z$ to $[-5,5]$. Concatenate $z/\sqrt{39}$, 39 raw positive indicators divided by $\sqrt{39}$, 64 cosine features and an intercept. For the cosine features draw a 64 by 39 standard normal matrix using NumPy default_rng(1729). Scale its rows by 0.5, 1 or 2 for blocks of 22, 21 and 21 respectively and divide by $\sqrt{39}$. Draw 64 subsequent uniform phases in $[0,2\pi)$ and use $\cos(Wz+b)/\sqrt{32}$.
- **Optimization and personalization.** For source $s$ with design matrix $X_s$, let $D_s$ give window $i\ell$ weight $1/(n_s m_i)$. Set $A_s=X_s^\top D_sX_s+0.001I$, $b_s=X_s^\top D_s t_s$ using the run target repeated across its windows. Start at zero. Each of 50 rounds takes five full-batch local steps with gradient $A_s w-b_s$ and step size $1/\max_s\lambda_{\max}(A_s)$. Average by source run counts. The first local update from a common nonzero iterate was checked against the pooled gradient. Solve the weighted normal equations separately for an optimization control. For personalization solve $(A_s+0.01I)w_s=b_s+0.01w_{\rm global}$. Recipient adaptation uses only reserved adaptation programs, the source transform and an adaptation-local network target. It never sees calibration or test labels.

| Learner | Matched | Marginal FPR | Calibrated coverage |
|---|---:|---:|---:|
| Network FedAvg, continuous cue | 86.07 | 3.74 | 85.40 |
| Network ridge, exact shared solve | 86.49 | 3.48 | 85.52 |
| Network ridge, personalized at source | 87.14 | 3.95 | 86.46 |
| Network ridge, personalized at recipient | 87.75 | 4.55 | 87.26 |
| Two-peer ridge, exact shared solve | 89.68 | 4.33 | 89.35 |
| Two-peer ridge, personalized at source | 89.83 | 4.56 | 89.33 |

The fixed-map methods give controlled FL comparisons. They leave neural and supervised alternatives open. Solver costs, transfer sizes, adaptation access and hypothesis classes differ. The closest controls use the same compact representation in §13.5.

### 13.3 From peer groups to a traffic-only score

1. **Form proxy groups.** Use §2 and the §3.1 permutation test at each source. Require the source and its donor to pass the local check. Choose the largest passing other site by number of training programs, breaking ties in sorted order. Use that site's full signed 24-bit moment and the receiver's own presence rows in the trimmed rule. Require a nonconstant cut and the §3 provider alignment check. All 45 supported clean source decisions passed. On failure use a traffic-only two-means cut. Sort standardized run cues and maximize $(\sum_{i\le k}u_{(i)})^2/[k(n-k)]$ over distinct adjacent values, choosing the first maximum. Assign the high side to group 1. A constant cue has no directional information. Treat such a source as unavailable for deployment. This compact fallback differs from the reference forest's midranks. Screening is a heuristic under adaptive selection. The individual permutation levels do not certify the joint decision.
2. **Agree on feature groups.** Use the 39 positive indicators $b(x)=\mathbf1\{x>0\}$. Take the union of sitewise observed binary values for each coordinate. Keep sorted coordinates exhibiting both values across the training sites. Two 39-bit presence masks per site suffice. For seed $b$ and layout repetition $r=5,\ldots,9$, generate three permutations of the retained coordinates with separate NumPy default_rng seeds $b+400+100r+1000i$ for $i=0,1,2$. For each permutation of length $d$, all $d$ cyclic positions define feature groups. At position $j$ take indices $j,j-1,\ldots,j-5$ modulo $d$. Pack their positive indicators into bits 0 through 5. There are $L=3d$ groups with 64 cells each. Every active coordinate appears 18 times. Layouts 0–4 informed development. Each repetition is one detector, with no averaging of five predictions at inference.
3. **Count coverage and exposure separately.** Denote cell membership by $c_l(x)$. For positive proxy runs count the fraction of windows in each cell. For negative proxy runs count a cell once if any of their windows reaches it. For each site and cell form

$$P_{slk}=\frac{1}{n_s^+}\sum_{i:g_i=1}\frac{1}{m_i}\sum_h\mathbf1\{c_l(x_{ih})=k\},\qquad
A_{slk}=\frac{1}{n_s^-}\sum_{i:g_i=0}\mathbf1\{\exists h:c_l(x_{ih})=k\}.$$

The clean estimates require both groups. With a single group the contrast lacks identification. A production system should abstain or apply an explicit fallback and record it. The simulation divides by the larger of one and each group count, yielding zero for an absent class. Do not renormalize $A$ to sum to one. Its sum is the mean number of occupied cells per negative run.

4. **Aggregate before scoring.** Each lab sends both arrays as float32 values with one nonzero bitmap. Decode and average the two arrays separately with equal site weights to obtain $P,A$. Set $\epsilon=0.001$ and $w_{lk}=\log[(P_{lk}+\epsilon)/(A_{lk}+\epsilon)]$. Round to float32. The recipient uses $S(x)=L^{-1}\sum_l w_{l,c_l(x)}$ after quantization. It needs no host record, program ID, history or access to a peer. Apply the marginal threshold in §9 to the decoded scorer and use strict exceedance.

**Why these counts belong in the objective.** Write $t=w/2$ and $F$ for its average score. Let expectations first choose a site uniformly, then a run uniformly in the specified proxy class. Jensen's inequality bounds the positive mean window loss by an average of per-cell exponentials. On the negative side, the maximum of a sum is bounded by the sum of maxima. Each per-group maximum of positive exponentials is bounded by their sum over distinct occupied cells. Consequently,

$$\mathbb E_+\left[\frac1m\sum_h e^{-F(x_h)}\right]+\mathbb E_-\left[\max_h e^{F(x_h)}\right]
\le \frac1L\sum_{lk}\left[P_{lk}e^{-t_{lk}}+A_{lk}e^{t_{lk}}\right].$$

Adding $\epsilon$ to both weights gives a strictly convex separable upper bound. Differentiating gives the unique minimizer $t_{lk}=\frac12\log[(P_{lk}+\epsilon)/(A_{lk}+\epsilon)]$. Doubling preserves ranking before rounding. This is an empirical proxy-risk result. It provides no 5% operating-point guarantee. The upper bound can overcharge a run that visits many cells. The observed loss of AUC is consistent with optimizing a different target. In a separate 32-group pilot, twelve rounds reallocating cost to the highest-scoring occupied cells yielded 90.13% versus 90.25% with one exposure summary. We retained the simpler exchange.

**Novelty boundary.** Grouped binary tests and log evidence have established precedent in [Özuysal et al., Fast Keypoint Recognition Using Random Ferns](https://www.cse.unr.edu/~bebis/CS491Y/Papers/Ozuysal10.pdf). Multiple-instance ferns have also appeared in [visual tracking](https://www.joca.cn/EN/abstract/abstract16029.shtml). The contribution to investigate is the specific combination of externally oriented host groups, separate fractional coverage and distinct-run exposure summaries, and a common traffic scorer with a separable risk bound. The distinction from ordinary class histograms disappears for single-window runs. No priority or publication guarantee follows from this targeted check.

### 13.4 Size, precision and actual costs

The on-wire scorer consists of a little-endian uint16 group count, a float64 threshold, the configured base permutations as one byte per coordinate, a float32 scale, a big-bit-order nonzero bitmap and signed int8 nonzero values in group-major order. Use scale $\max|w|/127$, round to nearest even and decode by multiplying by the scale. Encode a zero array with scale zero. Regenerate all five other cyclic shifts at the receiver. The exact byte count for $L$ groups and $q$ nonzero quantized cells is $14+L+8L+q$. The schema and protocol version are assumed known. Invalid or unauthenticated messages require separate handling before deployment.

For weights bounded away from scale underflow, nearest rounding alone perturbs a window average by at most half a scale unit in real arithmetic. Two scores separated by more than one scale unit retain their order under that perturbation. Closer scores may tie or flip. The bound excludes floating-point evaluation and says nothing about errors in the host teacher. Calibration uses quantized scores. Compact model serialization was decoded and the threshold and all evaluated scores checked for equality with the quantized in-memory representation. Removing redundant cyclic indices left every recorded metric unchanged.

| Quantity | Measurement on 15 supported rotations × 5 layouts |
|---|---:|
| Delivered detector, min / median / max bytes | 2,099 / 2,267 / 2,557 |
| Decoded index matrix, float64 weights and threshold, median bytes | 45,074 |
| Three histogram uploads together, mean bytes | 26,470.4 |
| Median vectorized batch scoring time per window | 0.58 µs |
| Small forest control, encoded bytes | 2,650 |
| Unrestricted 16-tree, one-peer forest, median encoded bytes | 104,030 |

The histogram total excludes donor moments, source selection, support discovery, transport, framing and model delivery. For full fixed-point messages add the actual nonzero-mask and plane costs from §4 per donor link. Site support can be represented with two packed 39-bit masks per site. A coordinator must return the global active set if it is not already shared. The compact branch exchanges substantially more during training than the original moment-only relay. It saves **delivery bytes**. The median receiver arrays exclude execution temporaries, Python overhead and feature extraction. Timings use batch operations on the development workstation. End-device memory and single-window latency are open.

For a fairer encoding comparison, use preorder traversal with a one-byte feature index and float32 threshold per internal node, or marker 255 and float32 prediction per leaf. Round split thresholds down to the nearest representable float32 when needed to preserve routing on float32 inputs. The study serialized and replayed each tree and compared its outputs with float32-rounded predictions. The forest budget adds ten bytes for a count and threshold to the measured nodes. The original 1.58 MB Python object is an unsuitable denominator for this comparison. Under these formats, the compact detector is about **46 times smaller** than the unrestricted 16-tree comparator, using the ratio of medians.

### 13.5 Practical comparisons and attribution

For each row, average repetitions within recipient/seed first and then average the same 15 supported rotations. The new scorer was selected after comparing pilot layouts. Five further layouts per split assess layout sensitivity. The number of statistically independent data sets remains one. All units below are percent.

| Detector | Matched | Any | Window | AUC | AP | CalFPR | CalCov | CalAny |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Compact, one screened peer per site** | **90.31** | 98.84 | 91.72 | 94.97 | 94.52 | 4.34 | 89.73 | 98.79 |
| Two peers per site | 90.25 | 98.84 | 91.72 | 94.94 | 94.51 | 4.38 | 89.65 | 98.72 |
| Local host groups, federated counts | 89.74 | 98.05 | 91.70 | 94.95 | 94.48 | 4.30 | 89.14 | 97.96 |
| Negative window fractions in place of exposure | 89.35 | 98.67 | 91.69 | 96.50 | 95.60 | 4.27 | 88.49 | 98.33 |
| Average site log scores after local estimation | 90.20 | 98.84 | 91.85 | 95.12 | 94.69 | 4.54 | 89.54 | 98.65 |
| Traffic only, above local mean SYN | 87.89 | 97.59 | 91.73 | 94.77 | 94.38 | 4.25 | 87.40 | 97.45 |
| Traffic only, two-means SYN | 87.56 | 97.57 | 91.67 | 94.73 | 94.34 | 4.25 | 87.22 | 97.50 |
| Cross-fitted privileged teacher | 88.19 | 97.66 | 91.78 | 94.97 | 94.50 | 4.35 | 87.58 | 97.45 |
| Shared forest, 17 leaves per tree, peer groups alone | 88.32 | 98.22 | 91.99 | 96.05 | 95.54 | 4.99 | 88.03 | 98.33 |
| Shared forest, unrestricted depth, one peer plus cue | 90.74 | 99.07 | 93.71 | 97.60 | 96.94 | 4.14 | 90.42 | 98.92 |

The small forest uses the §7 sharing allocation and at most 17 leaves per tree. It trains only 6/5/5 trees. Pure peer groups outperformed that small forest's mixed one-peer target (86.73%), local host mix (86.78%), two-peer mix (86.71%) and continuous traffic cue (84.30%). With a larger model budget the ordering changes. The measured size comparison covers these tested encodings, with no global efficiency-optimality claim.

| Source of change | Mean gain in matched points | Median gain | Wins / losses / ties |
|---|---:|---:|---:|
| Compact versus small group-only forest | +1.98 | +1.86 | 14 / 1 / 0 |
| Host-assisted versus above-mean traffic | +2.41 | +2.50 | 15 / 0 / 0 |
| Exposure versus window accounting | +0.95 | +0.66 | 15 / 0 / 0 |
| External versus local host groups | +0.56 | +0.57 | 11 / 3 / 1 |
| One versus two external directions | +0.05 | 0.00 | 3 / 4 / 8 |
| Aggregating counts versus averaging site scores | +0.10 | +0.03 | 9 / 5 / 1 |

Differences use unrounded scores. Counts use a numerical equality tolerance of $10^{-9}$ percentage points. The strongest consistent result concerns exposure accounting and host versus traffic supervision. The incremental benefit of aggregating counts before scoring is small. The two-peer protocol did not earn its extra coordination here. The single-peer option still uses three contributing labs in the complete system.

| Recipient | Compact | Local host | Above-mean traffic | Small forest | Unrestricted forest |
|---|---:|---:|---:|---:|---:|
| MIPS | 92.52 | 92.08 | 90.58 | 90.31 | 92.64 |
| MIPSel | 93.16 | 92.66 | 90.49 | 90.15 | 93.41 |
| x86 | 85.24 | 84.50 | 82.59 | 84.50 | 86.18 |

The ARM recipient remains unsupported. Its retrospective matched coverage was about 68% for the first compact layout. All calibrated ARM results are n/a. For supported recipients **29/75** compact layout fits exceeded 5% benign hits, with a maximum of 12%. Five layouts on each rotation share calibration and test programs. This count cannot be compared as independent trials with the original 14/45. An operational false-alert guarantee requires further work.

### 13.6 Where importing a direction helps

**Remove ARM entirely.** Recompute the active vocabulary, groups and histograms using only the other two training sites. Keep test and calibration roles unchanged. Their local host groups yield 90.36% and exchanging directions yields 90.37%, an unrounded +0.0055 points with 13 ties, two wins and no losses. Above-mean traffic reaches 89.77%. A single provider in sorted training position two, using its own host grouping and its own histogram, reaches 90.48% in the original rotations. This position changes identity by recipient. These observations rule out a general claim that all sites or all collaborations improve.

**Training-mix intervention.** To separate architecture from class composition, train a single compact detector on 50 programs at each non-ARM provider. Use original source pools, the largest remaining donor at its full source size and untouched recipient partitions. The donor was also non-ARM in every such comparison. For each test rotation and provider independently permute the negative and then positive source indices, taking prefixes of the requested sizes and sorting the combined indices. Use NumPy default_rng with seed vector $[b,a,j,921,k]$, with $k=0,1,2$ initially and $3,4,5$ in the repeat. Set the layout seed to $b+900+100(k\bmod3)$. Labels determine **only the offline sampling condition** and the diagnostic proxy error. The learner uses the source's own training rows. The provider and local alternatives both check alignment, with two-means traffic fallback. Only the external rule checks the donor. Each cell averages 15 rotations × 2 providers × 3 repeats.

| Positives out of 50 | Initial local | Initial external | Gain | Repeat local | Repeat external | Gain |
|---|---:|---:|---:|---:|---:|---:|
| 5 | 89.03 | 88.85 | −0.18 | 88.94 | 88.48 | −0.46 |
| 25 | 87.91 | 87.44 | −0.47 | 89.15 | 89.38 | +0.23 |
| 45 | 71.46 | **77.15** | **+5.69** | 77.17 | **81.58** | **+4.41** |

At 45 positives the external method reached 77.15% and 81.58% in the two series. The initial local group error was 1.82% versus 0.04% with the external direction. A small number of incorrect group assignments can strongly perturb an estimate based on only five negatives. The first-pass matched gains by provider were +7.13 points on MIPS, +0.45 on MIPSel and +9.50 on x86. Paired rotation means gave 12 wins, one loss and two ties initially, then 11 wins, two losses and two ties. The balanced and predominantly benign conditions show why collaboration should not be assumed beneficial. A follow-up heuristic accepting the peer cut only when its high group is the majority reached 88.94%, 89.15% and 81.58% in the repeat. It was developed after seeing the initial results. It is a candidate for independent testing, with no validated deployment trigger.

**Fault checks.** For the first of the five later layouts, permute whole host rows independently at selected sources using §2.3. Corrupt each singleton or pair in turn for three permutations, or all three together for three permutations. Recompute local tests, donor choice, proxy groups, summaries and thresholds. The ungated comparison always uses the largest other site. The guarded system falls back to the traffic grouping whenever local or donor evidence is insufficient.

| Corrupted sources | Ungated | Screened | Traffic-only fallback |
|---|---:|---:|---:|
| One | 58.81 | 88.53 | 87.44 |
| Two | 27.60 | 87.43 | 87.44 |
| Three | 1.65 | 87.44 | 87.44 |

The severe cases recover to the traffic baseline. The magnitude of collapse in this compact score reflects reliance on oriented hard groups. Do not use these interventions to predict naturally occurring mismatch rates. A reader should distinguish these source-wide faults from the single-provider experiments in §8.

### 13.7 How to read the rotation export

The command line writes its own rotation export, `results/rotation_metrics.csv`. It has one row per study, variant, split seed and recipient, with the within-rotation fit count and every ranking, marginal and population-tail metric as a percentage. Variant names combine the rule, accounting or pooling, donor count, subset sites, training-mix series, positives and arm. Studies covered are compact, forests, budget, federated, subsets and enrichment. The same folder holds the variant means, paired contrasts, uncertainty intervals and cost tables. The forests study reproduces bridge. Scarcity and challenger remain historical. Of 2,315 corresponding rows, 2,307 match all eight published metrics at six decimals. Eight AUC values fall on a rounding boundary and differ by one last digit. The initial majority heuristic adds 45 rows without historical counterparts. The repeat series of the training-mix study and its majority rule are part of the enrichment command.

The saved export uses the layout below. In [development_comparisons.csv](../results/development_comparisons.csv), one row represents one study, variant, split seed and recipient. Each metric is a percentage. Filter on supported before taking a simple mean. The first five metrics are ranking measurements in §7 order. The last three use the marginal rule. The within_rotation_count column counts fits, layout repetitions or interventions averaged inside that row. Do not use it as a weight across rotations. The same programs recur across seeds. None of the files supplies independent site-level replicates.

| Study | Reading the variant names |
|---|---|
| bridge | The base name is supervision. rank, cue, local, one, peer and distill denote traffic ranks, cue, local host, largest donor, two donors and the cross-fitted teacher. An unprefixed result averages three providers. fed means 6/5/5 trees, personal gives the designated provider eight trees and each other provider four, and all48 averages all trees. soft, localsoft and intersect check continuous scores and within-group consensus. |
| matched_fl | avg is FedAvg, ridge is the shared exact solution, localfit is the local exact solution, private and privateavg are source personalization from the corresponding shared solution, and adapt uses the recipient adaptation partition. hybrid combines standardized cue and cue midranks. |
| selection | one is the proposed compact branch. dual uses up to two screened donors. local keeps the same pooled histograms with locally derived cuts. net, sign and rank use two-means, above-mean and above-median-rank traffic splits. distill and traffic_teacher use host and network proxy teachers. window changes negative accounting and vote averages independently computed site log scores before quantization. bad and raw encode screened and unscreened faults with the number of disrupted sites appended. |
| selection subsets | src0, src1 and src2 index sorted training sites. They contribute only their own histogram. The one variant still uses a donor direction. The pair prefix keeps the two later sites. In pair_two_sites they exchange directions. For supported rotations only, position zero is ARM. |
| challenger | kmeans and far cluster syscall presence using ten-start k-means and farthest-point initialization respectively. refit reassigns by nearest local centroid once. choice compares the worst leave-one-out normalized squared-distance margin of the candidate groups. majority takes the external cut only when its high group exceeds half the source. |
| budget | compact_pair uses the largest donor's hard groups alone in the small forest. compact_one adds the cue. full_one removes the leaf cap. binary and continuous use network-only k-means over standardized run means of presence and signed-log traffic. |
| scarcity | The first number is the local training count and the final number is the sorted provider position. Sources are sampled without replacement irrespective of family. The donor keeps its original data. |
| enrichment and margin | The first number is the number of positives out of 50. gate and localgate are the checked external and local cuts. peer and local omit alignment screening. anchor transfers the midpoint between the donor's two projected groups. anchorgate also checks its alignment. The repeat adds centroid, margin and majority diagnostics. Each row averages two providers and three subsamples. Unsupported rotations were skipped for these diagnostics. |

## 14. Development audit and compact sensitivity analysis

The sensitivity study fixes the trained models and samples 400 vectors of independent exponential weights, indexed by the original connected components in §7.5 order. One component receives the same weight across every layout, rotation, comparator and profile within a draw. Compute the matched endpoint within each layout, average over layouts, take a paired rotation difference, then average the differences over supported rotations. Use the 2.5th and 97.5th percentiles of these paired averages. The all-ones run recovers the reported point estimate. These ranges condition on fitted models, splits and development choices.

For the second panel, remove every evaluation component with a representative in any adaptation role across seeds or recipients. Retain the original thresholds, training roles and support minimum. Record sample counts even where the endpoint becomes unavailable. This limits one reuse pathway. It cannot reverse exploration on the original corpus or establish independence between sites.

The sender eligibility set follows the retained sites in the two-site study. A change to the variant order cannot select the donor used for fault assessment or release verification. Standard release uses source panels and recipient calibration. Local adaptation also uses verified benign ADAPT panels. The offline custodian still constructs the benchmark groups from the complete development tables. The release procedure no longer evaluates the test partition. The cyclic-int8-v1 manifest binds the parsed study configuration, release context, format and detector digest. Its calibration identifier is the digest of the full partition manifest, which includes the calibration role. The old unversioned manifests require regeneration. Detector payload sizes exclude this metadata.

The current implementation packs binary groups one plane at a time and stores only occupied cell columns for each site's run summaries. It restores the common full cell order before transmission. Empty cells have zero mass, so the change preserves the objective and packet format. Training memory for the two dense frequency matrices at a source becomes proportional to runs times occupied cells. Worst-case storage remains proportional to runs times all cells.

### Development diagnostics

#### What the performance numbers measure

Each matched figure is the mean fraction of malicious windows flagged per malicious run at an interpolated 5% benign-run alert rate. Any flagged window alerts a benign run. This ranking measure uses evaluation labels retrospectively. Marginal columns use a strict threshold set on separate benign calibration runs. Averages give each supported rotation the same weight after averaging layouts. There are five seeds, three supported recipients per seed and five layouts per compact method. ARM as recipient had 9–13 calibration runs. The benchmark retains its rows and abstains where calibration is unavailable.

| Method | Matched % | Marginal coverage % | Benign alerts % | ROC AUC % | Median detector bytes |
|---|---:|---:|---:|---:|---:|
| Reference, three cycles, 0.001 | 90.31 | 89.73 | 4.34 | 94.97 | 2,267 |
| Two cycles, 0.001 | 90.26 | 89.69 | 4.50 | 95.03 | 1,519 |
| Three cycles, 0.000001 | 90.52 | 90.06 | 4.28 | 94.96 | 2,263 |
| Two cycles, 0.000001 | 90.52 | 90.07 | 4.44 | 95.01 | 1,513 |
| Shared forest, 10 leaves, hard donor groups | 84.41 | 84.75 | 5.04 | 95.65 | 1,530 |
| Unrestricted shared forest, 16 trees, one donor | 90.74 | 90.42 | 4.14 | 97.60 | 104,030 |
| Shared forest, 48 trees, two peers | 90.96 | 90.51 | 3.64 | 97.89 | Unmeasured |

The 10-leaf budget follows from 16 trees, five bytes per node and a ten-byte header. All five capped targets were run. The hard donor target led this group. At 17 leaves the strongest small forest scored 88.32% at 2,650 bytes. The two-cycle detector ranged from 1,380 to 1,685 bytes, so the 1,530-byte comparison matches typical size and does not impose a hard cap. FedAvg with peer targets reached 88.34%, shared exact ridge 89.68% and personalized ridge 89.83%. These are controlled feature-map comparisons. They do not exhaust multimodal FL. The unrestricted forests still lead on broad ranking quality. See [all means](../results/variant_means.csv).

##### Provider and recipient heterogeneity

For the original single-provider forest, the matched mean was 88.51% versus 86.77% for local host grouping, 86.23% for traffic ranks, 88.20% for the largest peer and 84.53% for traffic summaries. The local-host difference was +1.74 points, conditional interval +0.98 to +2.09, median zero. The incremental gain over the largest peer was +0.31 [−0.07, +0.49]. ARM as provider was selected for inspection after observing performance.

| Provider | Reference % | Local host % | Difference in points |
|---|---:|---:|---:|
| ARM | 84.02 | 79.05 | +4.97 |
| MIPS | 90.06 | 90.21 | −0.14 |
| MIPSel | 89.74 | 89.10 | +0.63 |
| x86 | 92.48 | 92.59 | −0.11 |

For the compact method, removing ARM leaves 90.362% with local groups and 90.368% with two-site exchange. The corresponding two-cycle results are 90.270% and 90.274%. Pooling, model architecture and cross-site supervision must therefore be credited separately.

| Compact recipient | Three cycles % | Two cycles % | Two-cycle marginal alerts % |
|---|---:|---:|---:|
| MIPS | 92.52 | 92.54 | 5.09 |
| MIPSel | 93.16 | 93.11 | 4.40 |
| x86 | 85.24 | 85.12 | 4.01 |

The two-cycle means by seed 41–45 were 90.41, 90.80, 88.30, 91.38 and 90.39%. x86 remains the weakest supported recipient. Marginal alerts exceeded 5% in 29 of 75 reference layouts and 30 of 75 two-cycle layouts, reaching 12.0% and 10.4%. The stricter tail rule reduced both counts to zero on these panels, while coverage fell to 86.44% and 86.05%. A mean below 5% cannot serve as a per-site guarantee.

#### Development experiments and failed hypotheses

The initial hypothesis was that a mixture of window frequency and distinct-run exposure could improve ranking without losing matched coverage. The 50/50 mixture scored 89.32% on the adaptation panels, against 89.41% for exposure alone. Window frequency alone improved AUC but lowered matched coverage to 88.62%. This is consistent with different losses for an average window and an alert on any window.

The second experiment varied smoothing over orders of magnitude and removed complete balanced cycles. Dropping one cycle preserves equal feature participation and lowers the number of lookups and histogram cells by a third. Smaller smoothing increases the absolute log ratio when one class has no observations in a cell. It also increases sensitivity to sparse class counts. The [adaptation grid](../results/adaptation_grid.csv) includes all 16 settings. Two cycles and 0.000001 reached 89.66% against 89.41% for the reference, winning 12 of 15 rotations after the configured tie tolerance. Three cycles with that smoothing reached 89.78%. The smaller combination was selected for its size before comparing development evaluation panels. Adaptation labels were used only for offline selection. This is another reason the experiment cannot establish prospective accuracy.

The low-smoothing candidate beat the reference by 0.220 points [0.030, 0.436] on all supported rotations. The one-factor controls show that nearly all the gain came from smoothing. Removing all components previously seen in adaptation reduced the difference to +0.116 [−0.146, +0.487]. Of 1,329 distinct evaluation components across supported rotations, 679 occurred in an adaptation role. Seed 45 MIPSel retained only 19 positives and fell below the unchanged support minimum. The other 14 comparisons remain in the filtered estimate.

For two cycles with 0.001 smoothing, external versus local grouping gained +0.644 [0.433, 1.244] overall and +0.566 [0.369, 1.443] on the filtered panel. Exposure versus window accounting gained +0.936 [0.575, 1.676] and +0.537 [0.382, 1.454], respectively. With very low smoothing the filtered exposure contrast shrank to +0.104 [−0.077, 0.598]. These intervals reuse 400 shared exponential component-weight draws. They condition on training and model selection. They omit variation due to new labs, refitting and multiplicity.

##### Small training pools and linkage faults

Matched coverage with 45 positives among 50 source programs illustrates the cost of a small prior. The enrichment study samples by truth offline, keeps original donor pools and evaluates individual non-ARM sources. Its gate checks donor eligibility and receiver alignment. This diagnostic differs from screening the full three-site learner.

| External guidance | Initial % | Repeat % |
|---|---:|---:|
| Three cycles, 0.001 | 77.15 | 81.58 |
| Two cycles, 0.001 | 78.15 | 80.54 |
| Two cycles, 0.000001 | 66.64 | 69.91 |

The original gains over matched local grouping were +5.69 and +4.41 points in this setting. At 5 and 25 positives, gains ranged from −0.47 to +0.23. Five negative programs give weak evidence about rare benign exposures. The observed instability is consistent with that mechanism, although it does not isolate all sources of error. The post hoc majority rule is retained as a diagnostic. There is no validated trigger for selecting a model by presumed prevalence.

On the first layout, shuffling host linkage at one, two and all three sites reduced unguarded two-cycle coverage to 58.80%, 26.74% and 1.67%. Screening and fallback recovered 88.64%, 87.13% and 87.14%. All-three failure is close to the two-means traffic control at 87.47% averaged across layouts. For the reference forest, both-peer corruption went from 66.00% to 86.19% with 133 fallbacks in 135 fits. Provider corruption went from 81.33% to 85.90% with 126 fallbacks. Local ranks alone reached 86.23%. Random mispairing is a linkage stress test. It supplies no guarantee against malicious clients or distribution shift.

#### Leakage, family support and practical costs

No exact 39-value evaluation window matched a training window in the supported splits using bytewise equality after conversion to float64. In contrast, 98.73% of evaluation windows on average had a previously observed 39-bit positive-indicator pattern. A direct training-pattern lookup using identical proxy groups and exposure counting reached 88.41% matched coverage and 86.84% calibrated coverage with 3.01% alerts. This diagnostic suggests that pattern reuse explains much of the achievable performance. The projected groups improve on this particular lookup. Behavior on genuinely unfamiliar traffic remains unknown.

The [dataset description](https://www.unb.ca/cic/datasets/ynu-iot-2026.html) identifies generated benign programs and controlled malware execution. The supported positive evaluation appearances comprised 646 Mirai, 29 DarkNexus and 13 Gafgyt, representing 461, 25 and seven distinct programs respectively. Marginal coverage averaged over appearances and layouts for the reference was 89.05%, 93.58% and 96.54% respectively. These latter two numbers have very little independent support. No other family had supported evaluation appearances. No claim about previously unseen malware families or real benign background rates follows.

##### What has to move

For the original 45 provider fits, progressive decoding agreed with the 24-bit grouping in every case, at 245.73 bytes and 4.20 rounds on average. Fixed eight-bit messages also agreed in all 45, at 258.76 bytes in one round. The certificate guarantees agreement with the finite teacher under its assumptions. The observed 13.02-byte saving alone is unlikely to justify additional round trips in a latency-sensitive setting.

A separate check replayed the compact learner's 45 actual single-donor links through the reference message routines. Each source chose the largest eligible other site. Summing the three links per rotation, including one status byte per link, gave 1,030.8 bytes on average for full planes, 387.6 for eight bits and 312.6 for progressive transmission. All three recovered the same groups in each observed case. The compact fit uses full moments. This replay is a communication estimate, separate from its training path.

Adding the full donor messages to the measured histograms gives mean traffic of 27,501.2 bytes for the reference compact model and 18,805.8 for two cycles. With two packed presence masks per site and three unicast returns of the active mask, add another 45 bytes. The figures exclude eligibility coordination, site-size exchange, transport, authentication and retransmission. A separate model transfer is needed for each recipient. The one-provider and pooled studies solve different sharing problems.

## Profile replay

Run in the project root under Linux with the locked environment. Only the verified development tables are needed. Keep the reference and each sensitivity profile in separate working directories. These commands use a new directory for the additional profiles and print its location. They never write to the original study configuration.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
uv sync --locked
bin="$PWD/.venv/bin/fedcueguard"
for command in prepare splits screen teach evaluate exchange results sensitivity; do
    "$bin" "$command"
done
audit=$(mktemp -d "$PWD/outputs/profiles.XXXXXX")
echo "$audit"
for name in lean cycles2 smooth6 size10; do
    dir="$audit/$name"
    mkdir -p "$dir/configs" "$dir/data"
    ln -s "$PWD/data/prepared" "$dir/data/prepared"
    cp configs/*.yaml "$dir/configs/"
    (
        cd "$dir"
        case "$name" in
            lean|cycles2) sed -i 's/^  cycles: 3$/  cycles: 2/' configs/study.yaml ;;
        esac
        case "$name" in
            lean|smooth6) sed -i 's/^  smoothing: 0.001$/  smoothing: 0.000001/' configs/study.yaml ;;
        esac
        case "$name" in
            size10) sed -i 's/^  leaves: 17$/  leaves: 10/' configs/study.yaml
                    "$bin" budget ;;
            smooth6) "$bin" compact ;;
            *) for command in compact sensitivity subsets faults enrichment costs; do
                   "$bin" "$command"
               done ;;
        esac
    )
done
```

The reference profile uses the tracked YAMLs. The candidate in the tables is `lean`. The two single-factor controls are `cycles2` and `smooth6`. The near-size comparator is `size10`. Keep the matching full study configuration for decoding a release. Versioned manifests use a digest of the parsed study settings, release context, format and detector digest. Rebuild older manifests from the corresponding source configuration. The binary assumes the same cycle count, cell width and traffic schema as its producer. Compare the `run_started` fingerprints before combining results. These are source and configuration digests, not signed attestations.

### How to reconstruct the paired comparisons

The `sensitivity` command writes `outputs/reports/sensitivity.json` in each working directory. It refits the selected model and two controls on each layout. For a given rotation each estimate has an unweighted observation and a vector of conditional estimates in the same draw order across configurations. All values in the JSON are fractions. The following computes paired effects in percentage points. Use the same shell as above.

```bash
.venv/bin/python - "$audit" <<'PY'
import json
import sys
from pathlib import Path
import numpy as np

report = Path("outputs/reports/sensitivity.json")
profiles = [Path("."), Path(sys.argv[1]) / "lean", Path(sys.argv[1]) / "cycles2"]
data = [json.loads((root / report).read_text()) for root in profiles]
for panel in ("all", "unused"):
    paired = []
    for rows in zip(*(p[panel] for p in data), strict=True):
        for key in ("rotation", "supported", "benign", "positive"):
            assert all(r[key] == rows[0][key] for r in rows)
        if rows[0]["supported"]:
            paired.append([[e["observed"], *e["draws"]] for r in rows for e in r["estimates"]])
    # Within each profile the order is donor exposure, local exposure, donor window.
    values = 100 * np.asarray(paired)
    for a, b in [(3,0),(0,1),(0,2),(3,4),(3,5),(4,1),(6,0),(6,7),(6,8)]:
        diff = values[:,a] - values[:,b]
        observed = diff[:,0]
        draws = diff[:,1:].mean(axis=0)
        print(panel, a, b, len(diff), observed.mean(), np.median(observed),
              (observed > 1e-9).sum(), (observed < -1e-9).sum(),
              np.quantile(draws, [.025, .975]))
PY
```

The two panels use the same frozen models. The second removes the union of all adaptation components from the evaluation rows, leaves calibration alone, then reapplies the original support criterion. Do not average the two panels together. A missing metric remains unavailable. Average within rotation before averaging rotations. Use strict differences beyond the configured tolerance for win counts.

### Additional diagnostics

The adaptation grid is an offline labeled development analysis. For each manifest use `training_sites`, `screen_senders` and `proxy_groups` with the released rule. Score only `SplitRole.ADAPT` and require at least 20 runs of each class. Use all five original layouts. For each prefix of one, two or three whole cycles retain its columns and corresponding contiguous blocks of 64 cells. Decode the per-site float32 histograms, average by site, and replace the negative mass by the indicated convex combination of exposure and negative window frequency. Compute the log ratio after adding the paired smoothing value to both masses. Round to float32 and requantize separately for each prefix. Apply `fit_metrics` with no calibration thresholds. Average matched coverage and pooled-window AUC across layouts within rotation, then across rotations. The byte estimate uses §13.4. The exploratory mixtures were evaluated for accuracy only. The original comparison and all additional settings are in [the grid](../results/adaptation_grid.csv).

The direct lookup check uses packed 39-bit sign patterns as keys. Retain the training union, with no evaluation keys added. Give each site the same weight. For each pattern use mean within-run frequency over positive proxy runs and mean occurrence over negative proxy runs. Round both arrays to float32 for each site and pool in float64. Apply the same smoothing, float32 log evidence and signed eight-bit quantization as the compact method. Give an unseen key score zero. Use the unchanged calibration and test partitions. This is a diagnostic with a simulated shared dictionary. It does not establish a private protocol or a measured packet size.

For the family breakdown, take each layout's strict marginal decisions on the original evaluation runs. Average fractions of windows flagged per run, then pool run appearances by malware family across supported rotations and layouts. Count unique development programs separately. This descriptive weighting differs from the primary equal-rotation estimate.

The supporting CSVs are audit snapshots. `results` refreshes the original five tables. The additional profiles, paired intervals and diagnostics require the separate runs above.
