# FedCueGuard

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25664791.svg)](https://doi.org/10.5281/zenodo.25664791)

FedCueGuard trains a compact IoT malware detector from paired system calls and network traffic. Simulated laboratories derive proxy labels from peer summaries of host activity. When a traffic predictor disagrees with these labels, the laboratories test whether increasing the weight of those examples preserves group separation. A vote determines which counts they pool. The recipient calibrates the detector on benign runs. Prediction requires only traffic features and program boundaries.

The experiments cover bounded executions on a Mirai-dominated corpus. Performance on concurrent network traffic remains untested.

## Quick start

Use Linux, Python 3.12, Git, GNU Make and uv. From the repository root, install the locked environment and run the tests without downloading datasets.

```sh
uv sync --locked
make test
```

For development in a Git clone, `make setup` also installs the pre-commit hooks. The lockfile uses the CUDA 13.0 build of PyTorch.

## Reproduce the study

Download the [CIC-YNU-IoTMal 2026 Parquet data](https://www.unb.ca/cic/datasets/ynu-iot-2026.html). Under `data/raw/cic_ynu_iotmal_2026/`, create `arm/`, `mips/`, `mipsel/` and `x86/`. Each directory must contain exactly one copy of `pcap.parquet`, `sar.parquet` and `strace.parquet`. Nested directories are supported.

```sh
make prepare
make experiment
make baselines
make generalization
make results
```

`make prepare` checks the data against [the study configuration](configs/study.yaml), writes arrays to `data/prepared/` and records the splits. Experiments save local reports in `outputs/reports/`. To reproduce all external comparisons, run the eight [external evaluations](#external-evaluations) before the final step.

| Experiment | Objective | Dataset | Command |
|---|---|---|---|
| Program detection | Compare weighting rules with and without injected proxy errors, scarce training data and Mirai exclusion | CIC-YNU-IoTMal | `make experiment` |
| Reference models | Compare forests, residual models and federated baselines, including storage and communication | CIC-YNU-IoTMal | `make baselines` |
| Generalization | Test family and cluster holdouts | CIC-YNU-IoTMal | `make generalization` |
| External components | Compare cue and detector variants under dataset-specific protocols | Eight datasets below | `make external DATASET=hitl_iot` |
| Controls and transfer | Replay isolated sources, grouping and count ablations, low proxy error rates, small forests and frozen detectors | CIC-YNU-IoTMal and available external reports | `make results` |

The primary evaluation averages 15 dependent rotations over seeds 41–45 and recipients MIPS, MIPSel and x86. ARM lacks sufficient benign calibration runs. Coverage averages the fraction of windows flagged per malicious program. Program detection and false-positive rates count runs with at least one alert.

Generated reports and results stay local. Keep the raw Parquet files, prepared arrays and reports available. **`make results` replaces `results/`** with regenerated evidence, tables and figures. The file `results/tables/efficiency/reproducibility_manifest.csv` records report and configuration hashes. A run without external reports omits the corresponding comparisons.

### External evaluations

Obtain CSVs from the dataset providers and place them under `data/shared/`. After `make prepare`, run `make external DATASET=hitl_iot`, substituting each desired ID. Retain the N-BaIoT, HITL-IoT and CIC IoT-DIAD CSVs for threshold diagnostics when their reports are present.

| Dataset ID | Path under `data/shared/` |
|---|---|
| `ton_iot` | `TON-IoT/Processed_datasets/` with `Processed_Linux_dataset/Linux_process_*.csv` and `Processed_Network_dataset/Network_dataset_*.csv` |
| `cic_iot_2023` | `CIC_IOT_Dataset2023/CSV/MERGED_CSV/Merged*.csv` |
| `ciciomt_2024` | `CICIoMT2024/WiFI_and_MQTT/attacks/CSV/{train,test}/` |
| `n_baiot` | `N-BaIoT/` with `benign_traffic.csv` and attack folders per device |
| `gotham_2025` | `Gotham2025/extracted/processed/iotsim-*.csv` |
| `edge_iiotset` | `Edge-IIoTset/Edge-IIoTset dataset/` with `Normal traffic/*/*.csv` and `Attack traffic/*.csv` |
| `cic_iot_diad_2024` | `CIC_IoT_DIAD_2024/Anomaly Detection - Flow Based features/` |
| `hitl_iot` | `HITL-IoT/HITL-IoT_dataset.csv` |

## Prediction

After preparation, run `make release` to export the seed 41 MIPS detector locally under `outputs/releases/`. Put one execution in `data/request.csv` with the 39 headers in `contract.network_columns` in their configured order and 1–16 finite numeric rows. Run `make predict` to write one score and verdict per window to `outputs/predictions.csv`. Both targets accept `SEED` and `RECIPIENT`. Use `REQUEST` and `PREDICTIONS` to override CSV paths.

## Command reference

Use `uv run --locked fedcueguard --help` for the installed CLI. Prefix each CLI subcommand with `uv run --locked fedcueguard`.

| Command | Purpose |
|---|---|
| `make prepare` | Run `parquet` and `splits`. The separate CLI command `prepare` reads archived NPZ inputs listed in `tables.source`. |
| `make experiment`, `make generalization`, `make external DATASET=hitl_iot` | Run `experiment`, `generalization` or `external hitl_iot` respectively. |
| `make baselines` | Run `baselines`, `residual`, `forests` and `federated` in order. |
| `make results` | Rebuild the complete study. The CLI command `results` runs the same workflow. Use `results --scope reports` for base reports in a checkout without existing study evidence. |
| `make release`, `make predict` | Run `release` and `predict` with the defaults above. |
| `make setup` | Sync the locked environment and install Git hooks. |
| `make test` | Run pytest with branch coverage and a 90% coverage floor. Run again after `make results` to include checks against the generated study. |
| `make fast` | Check SQL, Python lint and types, then run tests without coverage, stopping on failure. |
| `make check` | Run the full quality suite, including security, import, dependency and complexity checks. |
| `make lint-sql`, `make format` | Lint SQL or apply SQL fixes and format Python. |
| `make build` | Build the wheel and source distribution in `dist/`. |

## Citation

Cite [FedCueGuard v1.0.1 on Zenodo](https://doi.org/10.5281/zenodo.25664884) if you used this release. [CITATION.cff](CITATION.cff) includes affiliations and ORCIDs.

```bibtex
@software{fedcueguard,
  author  = {Naslouby, Salaheddine and Lachgar, Mohamed and Hrimech, Hamid},
  title   = {{FedCueGuard}: Federated {IoT} Malware Detection through Cross-Modal Proxy Supervision and Guarded Reweighting},
  version = {1.0.1},
  year = {2026},
  publisher = {Zenodo},
  doi = {10.5281/zenodo.25664884},
  url     = {https://github.com/naslouby-salahe/fedcueguard}
}
```

## License

The software uses the [MIT License](LICENSE). Datasets remain subject to their providers’ terms and citation requirements.
