# FedCueGuard

**[Current release and transfer results](docs/FINAL_TRANSFER.md)** · [Guarded scoring, family transfer and four federated comparisons](docs/DEFAULT.md) · [Earlier nested selection and Feng study](docs/FINAL_PHASE.md)

**Reliability-Aware Federated Cross-Modal Supervision for Network-Only Malware Detection under Permanent Observation Asymmetry**

[Literature and novelty](docs/NOVELTY.md) · [Submission evidence](docs/SUBMISSION.md) · [Current results](docs/EXPERIMENTS.md) · [Research guide](docs/FINAL_RESEARCH_DESIGN.md) · [Confirmation](docs/FINAL_RESEARCH_DESIGN.md#confirmation) · [Evidence archive](results/studies.zip) · [Citation](CITATION.cff) · [License](LICENSE)

FedCueGuard trains a network-only malware detector from paired host and traffic records distributed across labs. Each source checks the relationship between its host activity and a traffic cue, then shares compact summaries. A second check determines whether a peer's proposed grouping is useful locally. Each source sends cell statistics for a shared collection of binary feature tests. Exposure weighting counts how many presumed benign runs reach a cell. A recipient calibrates the resulting score on its own trusted benign traffic.

## Results at a glance

On layout 5, `guarded-residual` preserved all 15 clean residual detectors at 95.10% coverage and 0.93% false alerts. At 10% random proxy corruption it switched to uniform weighting and reached 94.04% coverage at 1.02% false alerts. Unguarded residual reached 27.96% at 0.09%. This exploratory result uses simulated flips. [See the full trade-offs](docs/FINAL_PHASE.md#before-and-after).

**The single residual detector reached 95.12% strict coverage at 0.93% benign-run alerts** on CIC-YNU-IoTMal development data. Its average serialized size was 2,244 bytes. It gained 3.52 percentage points over a single traffic baseline and 1.15 over the original donor with the same running score. Relative to the five-detector residual ensemble it gave up 0.05 points and saved 80% of deployment bytes.

**Where it holds up.** The [matched source comparisons](docs/TRANSFER_AUDIT.md) found a forest with higher coverage (95.94%) at 1.70% benign alerts and about 1.8 MB of model arrays. Residual coverage was 65.32% with Mirai excluded and 65.72% with Mirai restored at the same low training counts. The experimental [source guard](docs/WEIGHTING.md#proxy-corruption) and uniform donor weighting both reached 88.03% there. The [current default](docs/FINAL_TRANSFER.md) reached 90.00% without Mirai on that layout, with 69.16% minimum coverage and 1.50% mean false alerts.

**External evidence.** The [device transfer experiments](docs/FINAL_TRANSFER.md#external-evidence) cover N-BaIoT, Feng, Android and industrial traffic. N-BaIoT reached 99.92% block detection with labeled source traffic. Plain pooling matched that result.

**External limit.** The [independent eight-device study](docs/SUBMISSION.md#independent-device-study) failed. On raw crowdsensing logs, a separately fitted version of the host-proxy method covered 0.09% of malware-condition windows versus 0.61% for residual traffic grouping. The development result applies to the paired program protocol. It does not establish general IoT performance.

| Prefix profile | Coverage | Minimum | Mean FPR | Worst FPR | Mean training bytes | Mean detector bytes |
|---|---:|---:|---:|---:|---:|---:|
| `residual` | 95.12% | 88.21% | 0.93% | 3.13% | 26,684 | 2,244 |
| `traffic-soft` | 94.02% | 84.79% | 0.88% | 3.13% | 213,086 | 2,237 |

Both profiles average the first layout in each of two blocks on the same 15 supported rotations. Training bytes include source masks, actual encoded uploads, donor exchange and teacher distribution. The traffic-only control uses no host grouping and trains five teachers. It uses the same paired development loader. Deployment uses network windows alone. [Per-fit records](results/followup/residual_host.json) and [paired comparisons](docs/CONSISTENCY.md#prefix-detectors) describe the trade-offs. ARM lacks development support. Independent confirmation on another per-program corpus remains open.

The [continuous stream experiments](docs/TRANSFER_AUDIT.md#continuous-recovery) are separate from program detection. The two-negative paired filter retained short onsets and roughly halved lingering alerts in DIAD replays. Sustained coverage fell on long attacks. It is an experimental Python option.

### Earlier per-window profiles

| Development profile | Matched | Strict | Benign alerts | Training bytes | Detector bytes |
|---|---:|---:|---:|---:|---:|
| Three cycles, float32 | 90.31% | 86.44% | 1.25% | 26,828 | 2,267 |
| Two cycles, uint8 | 90.25% | 86.00% | 1.25% | 6,257 | 1,368 |
| Lean adaptive | 90.17% | 87.67% | 1.49% | 12,471 | 1,749 |
| Lean boosted | 90.30% | 87.94% | 1.57% | 21,102 | 2,519 |
| Full adaptive boosted | 90.10% | 87.91% | 0.99% | 31,554 | 2,485 |

**Lean adaptive** gained 1.23 points of strict coverage while reducing modeled training traffic by 53.5% versus the three-cycle baseline. Lean boosted gained 1.50 points and saved 21.3%. Both improved strict coverage in all five seed averages, with more benign alerts. Full adaptive had the lowest false-alert rate. Counting test discovery and model redistribution makes it 17.6% more expensive to train than the baseline. The fixed two-cycle profile remains smallest.

Each row summarizes 15 supported development rotations with five layouts each. Seeds reuse programs. Training bytes are rounded means including donor exchange, masks, histogram uploads, discovery and intermediate model delivery. Final deployment, transport and feedback are separate. Detector sizes are medians. See [per-fit results and paired comparisons](docs/EXPERIMENTS.md#development-replication).

**External limits.** The three-cycle max-z detector reached 82.81% strict coverage at 2.80% benign alerts on CICIoMT2024 and 51.29% at 3.60% on CIC-IoT-2023. On TON-IoT, guarded host transfer reached 82.72% at **10.39%** benign alerts. Three of four simulated recipients exceeded 5%. The [site-level results](docs/EXPERIMENTS.md#external-benchmarks) show why coverage alone is insufficient.

On the saved sealed evaluation, the small detector reached **86.88% strict coverage** at 0.54% benign-run alerts with frozen thresholds, compared with 84.80% for the unrestricted forest. Coverage on development-dissimilar examples fell to 80.74%. Only 276 dissimilar test programs belonged to supported recipients. Recalibration under shift exceeded the 5% target. The [evidence guide](docs/FINAL_RESEARCH_DESIGN.md#confirmation) covers these limitations, unavailable endpoints and the provenance of the saved results.

## Quick start

Use Linux, Python 3.12 and the locked environment. Development data are separate. Put the two development inputs listed in [study.yaml](configs/study.yaml) under `data/raw/cic_ynu_iotmal_2026/`. No sealed files are required.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
make setup
uv run --locked fedcueguard prepare
uv run --locked fedcueguard compact
uv run --locked fedcueguard costs
uv run --locked fedcueguard release 41 mips
uv run --locked fedcueguard predict outputs/releases/seed41_mips_guarded-residual request.csv predictions.csv
```

**Migration from the old CLI default.** A bare release now uses `guarded-residual`. Each CSV should contain one program in order. The old unsuffixed directory remains untouched. To preserve independent windows and verified feedback, use `--profile cyclic-int8-v1` and the original `outputs/releases/seed41_mips` directory. If you prefer independent windows with guarded training, use `--profile guarded-residual-window`.

To reproduce the first layout and release the prefix profiles, run the following commands after preparation.

```bash
uv run --locked fedcueguard residual
uv run --locked fedcueguard release 41 mips --profile residual
uv run --locked fedcueguard release 41 mips --profile guarded-residual
uv run --locked fedcueguard predict outputs/releases/seed41_mips_residual request.csv predictions.csv
uv run --locked fedcueguard release 41 mips --profile traffic-soft
uv run --locked fedcueguard predict outputs/releases/seed41_mips_traffic-soft request.csv predictions.csv
```

The [current prefix report](results/final/prefix_report.json) corresponds to `outputs/reports/residual.json`. It uses layout 5 only. Pass one complete program per CSV in observation order. Each request starts fresh. The running mean also restarts after the configured 16-window program limit. Keep the manifest with the detector so prediction applies the correct score. The three prefix profiles use static calibration and reject feedback. The default release uses a running mean. The manifest selects the scoring rule during prediction.

When program boundaries are unreliable, use a stateless profile with its own raw-score threshold. On layout 5, `residual-window` reached 86.21% coverage and `traffic-soft-window` reached 80.29%. Both stayed below 3.21% worst benign-program alerts. These rates use the original program boundaries for evaluation.

```bash
uv run --locked fedcueguard release 41 mips --profile guarded-residual-window
uv run --locked fedcueguard predict outputs/releases/seed41_mips_guarded-residual-window request.csv predictions.csv
uv run --locked fedcueguard release 41 mips --profile residual-window
uv run --locked fedcueguard predict outputs/releases/seed41_mips_residual-window request.csv predictions.csv
uv run --locked fedcueguard release 41 mips --profile traffic-soft-window
uv run --locked fedcueguard predict outputs/releases/seed41_mips_traffic-soft-window request.csv predictions.csv
```

For adaptive releases, add `--profile lean`, `--profile lean-boosted` or `--profile adaptive`. Each has its own detector directory and feedback history.

```bash
uv run --locked fedcueguard release 41 mips --profile lean
uv run --locked fedcueguard predict outputs/releases/seed41_mips_lean request.csv predictions.csv
```

Prediction expects a CSV header matching the ordered network schema and one row per window. Keep the matching config and release manifest with detector.bin. Regenerate earlier releases. For the smaller profile, set `compact.cycles` to 2 and `compact.upload_precision` to `uint8` before fitting. Run different profiles in separate working directories.

**Release behavior.** A strict population-tail threshold requires 59 independent benign calibration runs at the default settings. Missing support yields abstention. The matched endpoint uses test labels for retrospective comparisons. Optional [verified feedback](docs/FINAL_RESEARCH_DESIGN.md#verified-feedback) requires an explicit history. The noise experiments carry no formal privacy guarantee.

## New comparisons

- [Mechanism controls](docs/SUBMISSION.md#what-drives-the-gain) separate supervised labels, host proxy quality and program weighting. The labeled residual detector reached 95.13%. The central supervised forest reached 95.34% at 1.18% benign alerts. The ordinary traffic comparison favored the residual detector by 3.52 points with a conditional component interval of 2.46–4.83.
- [ARM emulation](docs/SUBMISSION.md#embedded-and-host-checks) matched all 4,128 alerts and clears per build on Cortex-M0 and Cortex-M4 targets at three optimization levels. No physical-device timings are implied.
- [Alert recovery](docs/SUBMISSION.md#alert-recovery) reset the accumulator after three nonpositive scores. It preserved 295/320 first-burst detections and reduced lingering alert volume by 68.9%. The optional fast path reached 317/320 at 0.90 starts/hour, but only 152/224 on later slices. The [paired reset](docs/TRANSFER_AUDIT.md#continuous-recovery) reached 317/320 and 154/224. On the same short trials, lingering alerts fell from 867 to 399 flows. This is a separate ARP experiment.

## Earlier robustness experiments

On [synthetic DIAD streams](docs/CONSISTENCY.md#synthetic-onset-and-recovery), accounting for restarts during calibration lowered mean benign alert starts from 7.70 to 0.63 per hour. New detections fell from 315 to 295 of 320 short attacks. All 320 attacks triggered at each longer duration. Alerts often persisted after attacks ended.

The [host and DIAD consistency study](docs/CONSISTENCY.md) compares paired traffic controls and tests whole recordings. The original DIAD model failed on file endings. Timestamp-ordered ARP transfer improved with longer episodes. The 16-flow completion-order experiment averaged 80.05% coverage but fell to 74.60% on one pairing. The CICIoMT ARP refit reused earlier test files. See the [research handoff](RESUME.md) for open questions.

The [early calibration and ARP study](docs/FRONTIER.md) evaluates episode resets on TON, supervised DIAD specialists, UNSW counters, GOTHAM transfer and noisy host controls. These experiments use additional assumptions and leave the release defaults unchanged.

The [robustness report](docs/ROBUSTNESS.md) compares delayed verification, source-only training, recipient personalization and DIAD attack families. See the [searchable scorecard](results/scorecard.html) or [CSV table](results/scorecard.csv) for all settings and ratings. Download the HTML file to filter it offline.

## Verification

```bash
make check
make build
uv run --locked pytest -n 0 --no-cov tests/evaluation/test_confirmation.py
```

The last command replays summary arithmetic using saved fit rows without raw telemetry. The original sealed generator is unavailable. The [replication runner](docs/FINAL_RESEARCH_DESIGN.md#replication-from-input-data) compares three fixed and three adaptive profiles across layouts. The broader comparison suite runs through `results`. The archived confirmation and transfer rehearsal are separate studies. See [evidence and replay](docs/FINAL_RESEARCH_DESIGN.md#evidence-and-replay) for the archive contents and [C benchmarks](docs/FINAL_RESEARCH_DESIGN.md#c-benchmarks) for the desktop scorer measurements.

## External studies

Place collections under `data/shared/` following the [input layout](docs/EXPERIMENTS.md#inputs-and-replay). The six open cohorts use simulated sites and trusted benign references. Only TON-IoT aligns host and traffic observations by minute. It lacks program-level pairing. Its [paired comparison](docs/EXPERIMENTS.md#paired-host-study) favored traffic alone under the same adaptation budget.

On the six open cohorts, the adaptive max-z traffic model averaged **76.84% strict coverage at 3.29% benign alerts**. Excluding repeated attack features raised coverage to 78.10%. A forest given the same reference supervision reached 87.03% at 5.60%. These are unweighted cohort means from development experiments.

**The two additional cohorts gave different results.** On the saved DIAD holdout, adaptive strict coverage was 3.60%, below the original compact detector at 3.85% and forest at 21.96%. On [HITL-IoT](docs/HITL_PROTOCOL.md), adaptive reached 82.69% at 3.95% benign alerts. The forest reached 87.73% at 3.70%. The original detector produced constant scores. See [all variants, site counts and limitations](docs/EXPERIMENTS.md#external-benchmarks).

The [exploratory follow-up](docs/FOLLOWUP.md) revisits TON-IoT, Edge-IIoTset, DIAD and sealed transfer. Compact running scores reached 93.08% coverage at 1.00% benign alerts on Edge and 32.22% at 1.63% on DIAD with early references. TON-IoT needed verified feedback to keep alerts low consistently. The original holdout evidence and release defaults remain unchanged.

## Command reference

| Command | What it produces | Design section |
|---|---|---|
| `splits`, `screen` | Group-disjoint rotations and the sender check | §2.2, §3.1 |
| `teach`, `evaluate` | Training targets and the reference forests with five comparison methods | §3, §7 |
| `exchange` | Progressive and fixed-precision message sizes and the certificate | §4, §5 |
| `residual` | Per-rotation thresholds, metrics and training costs for both prefix profiles | [Prefix detectors](docs/CONSISTENCY.md#prefix-detectors) |
| `compact` | The compact detector and its grouping and accounting variants | §13.3, §13.5 |
| `release`, `predict` | A bound, serialized detector and standalone inference with abstention | §9, §13.4 |
| `forests`, `budget` | Compact and unrestricted forest comparisons and encoded sizes | §13.5 |
| `federated` | Network FedAvg, exact ridge, personalization and privileged distillation | §13.5 |
| `attribution` | Paired contrasts that separate architecture from supervision | §13.5 |
| `faults`, `guards` | Source-wide and pairing faults and the guard ablations | §8, §13.5 |
| `uncertainty` | Conditional bootstrap over component weights for the reference forests | §7.5 |
| `sensitivity` | Paired compact estimates with and without previously used adaptation components | §14 |
| `subsets`, `enrichment` | Source-subset and training-mix studies | §13.6 |
| `costs` | Bytes, memory and timing measurements | §10.1, §13.4 |
| `results` | Runs the original comparison suite and writes the CSV tables under `results/` | §13.7 |
| `edge` | Exports binary edge fixtures and reference scores verified by `docs/edge/verify.sh` | §10.2 |
| `profiles` | Compact cycle, upload precision, lookup, negative mixture and feature cut profiles | [Experiments](docs/EXPERIMENTS.md) |
| `generalization` | Leave-one-family-out, cluster-split cross-validation and extended fault modes | [Experiments](docs/EXPERIMENTS.md) |
| `perturbations` | Moment and histogram upload noise perturbation sensitivity sweeps | [Experiments](docs/EXPERIMENTS.md) |
| `drift` | Calibration deduplication and streaming conformal adaptation policy sweeps | [Experiments](docs/EXPERIMENTS.md) |
| `calibration` | Finite-sample conformal calibration curves across sample budgets | [Experiments](docs/EXPERIMENTS.md) |
| `external` | Cross-site and multi-cue evaluation on external benchmarks (`ton_iot`, `cic_iot_2023`, `ciciomt_2024`, `n_baiot`, `gotham_2025`, `edge_iiotset`, `cic_iot_diad_2024`, `hitl_iot`) | [Experiments](docs/EXPERIMENTS.md) |
| `replicate` | Three fixed and three adaptive profiles on verified development splits or a cohort with a digest manifest | [Experiments](docs/EXPERIMENTS.md) |

`results` writes `rotation_metrics.csv`, `variant_means.csv`, `contrasts.csv`, `uncertainty_intervals.csv` and `costs.csv` under `results/`. `development_comparisons.csv` there is the earlier saved evidence and is never overwritten.

## Citation

If you use this design or its exploratory findings, cite the repository and include the commit you consulted. Machine-readable metadata is available in [CITATION.cff](CITATION.cff).

```bibtex
@misc{naslouby2026fedcueguard,
  author = {Naslouby, Salaheddine},
  title  = {{FedCueGuard} --- Reliability-Aware Federated Cross-Modal Supervision for Network-Only Malware Detection under Permanent Observation Asymmetry},
  year   = {2026},
  url    = {https://github.com/naslouby-salahe/fedcueguard},
  note   = {Research design}
}
```

## Author and license

[Salaheddine Naslouby](https://orcid.org/0009-0002-7295-7816) · [GitHub](https://github.com/naslouby-salahe)

The original work in this repository is licensed under the [MIT License](LICENSE). Referenced datasets and third-party publications retain their own terms.
