# FedCueGuard

**Reliability-Aware Federated Cross-Modal Supervision for Network-Only Malware Detection under Permanent Observation Asymmetry**

[Current results](docs/EXPERIMENTS.md) · [Research guide](docs/FINAL_RESEARCH_DESIGN.md) · [Confirmation](docs/FINAL_RESEARCH_DESIGN.md#confirmation) · [Evidence archive](results/studies.zip) · [Citation](CITATION.cff) · [License](LICENSE)

FedCueGuard trains a network-only malware detector from paired host and traffic records distributed across labs. Each source checks the relationship between its host activity and a traffic cue, then shares compact summaries. A second check determines whether a peer's proposed grouping is useful locally. Each source sends cell statistics for a shared collection of binary feature tests. Exposure weighting counts how many presumed benign runs reach a cell. A recipient calibrates the resulting score on its own trusted benign traffic.

## Results at a glance

| Development profile | Matched coverage | Strict coverage | Mean training payload | Median detector |
|---|---:|---:|---:|---:|
| Three cycles, float32 uploads | 90.31% | 86.44% | 26,828 B | 2,267 B |
| Two cycles, uint8 uploads | 90.25% | 86.00% | 6,257 B | 1,368 B |

The current replication reproduced these results on 15 supported rotations with five layouts each. Layouts and seeds reuse programs. The smaller configuration reduces modeled training traffic by **76.7%**. The totals include progressive donor exchange, feature masks and histogram uploads. Deployment, transport and optional feedback traffic are separate.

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
uv run --locked fedcueguard predict outputs/releases/seed41_mips request.csv predictions.csv
```

Prediction expects a CSV header matching the ordered network schema and one row per window. Keep the matching config and release manifest with detector.bin. Regenerate earlier releases. For the smaller profile, set `compact.cycles` to 2 and `compact.upload_precision` to `uint8` before fitting. Run different profiles in separate working directories.

**Release behavior.** A strict population-tail threshold requires 59 independent benign calibration runs at the default settings. Missing support yields abstention. The matched endpoint uses test labels for retrospective comparisons. Optional [verified feedback](docs/FINAL_RESEARCH_DESIGN.md#verified-feedback) requires an explicit history. The noise experiments carry no formal privacy guarantee.

## Verification

```bash
make check
make build
uv run --locked pytest -n 0 --no-cov tests/evaluation/test_confirmation.py
```

The last command replays summary arithmetic using saved fit rows without raw telemetry. The original sealed generator is unavailable. The [replication runner](docs/FINAL_RESEARCH_DESIGN.md#replication-from-input-data) compares three compact variants across layouts. The broader comparison suite runs through `results`. The archived confirmation and transfer rehearsal are separate studies. See [evidence and replay](docs/FINAL_RESEARCH_DESIGN.md#evidence-and-replay) for the archive contents and [C benchmarks](docs/FINAL_RESEARCH_DESIGN.md#c-benchmarks) for the desktop scorer measurements.

## External studies

Place the collections under `data/shared/` following the [input layout](docs/EXPERIMENTS.md#inputs-and-replay). Run `uv run --locked fedcueguard external` followed by `ton_iot`, `cic_iot_2023`, `ciciomt_2024`, `n_baiot`, `gotham_2025`, `edge_iiotset` or `cic_iot_diad_2024`. These experiments use simulated sites and trusted benign references. Only TON-IoT includes paired host and traffic data. The other experiments assess traffic-only transfer.

The adaptive-fern detector raised matched coverage on six open cohorts (mean 70.6% to 82.9% under max-z) and on development strict coverage (86.44% to 87.99% at 1.01% FPR with a 62% smaller upload). **The gains did not hold on the CIC-IoT-DIAD-2024 holdout**, which was evaluated once after freezing the code: the adaptive detector reached 9.4% matched coverage against 15.1% for the three-cycle baseline and 30.6% for the unrestricted forest. See the [per-cohort tables](docs/EXPERIMENTS.md#external-benchmarks). See [all variants and denominators](docs/EXPERIMENTS.md) before comparing results.

## Command reference

| Command | What it produces | Design section |
|---|---|---|
| `splits`, `screen` | Group-disjoint rotations and the sender check | §2.2, §3.1 |
| `teach`, `evaluate` | Training targets and the reference forests with five comparison methods | §3, §7 |
| `exchange` | Progressive and fixed-precision message sizes and the certificate | §4, §5 |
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
| `external` | Cross-site and multi-cue evaluation on external benchmarks (`ton_iot`, `cic_iot_2023`, `ciciomt_2024`, `n_baiot`, `gotham_2025`, `edge_iiotset`, `cic_iot_diad_2024`) | [Experiments](docs/EXPERIMENTS.md) |
| `replicate` | Three compact variants plus the adaptive-fern detector on verified development splits or a cohort with a digest manifest | [Experiments](docs/EXPERIMENTS.md) |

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
