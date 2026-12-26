# FedCueGuard

FedCueGuard trains a compact malware detector using paired system calls and network traffic from multiple labs. It needs only network traffic and program boundaries for prediction.

## Main experiment

Download the [CIC-YNU-IoTMal 2026 Parquet files](https://www.unb.ca/cic/datasets/ynu-iot-2026.html). Extract `pcap.parquet`, `sar.parquet` and `strace.parquet` for each architecture under `data/raw/cic_ynu_iotmal_2026/{arm,mips,mipsel,x86}/`.

Use Linux, Python 3.12, uv and Make.

```bash
make setup
make prepare          # Build development tables from Parquet
uv run --locked fedcueguard splits
make experiment       # Train and evaluate models, proxy faults and family holdouts
make baselines        # Run additional reference models
make generalization   # Test family and cluster holdouts on CIC-YNU
make results          # Build all figures, panels and tables
make release          # Export the seed 41 MIPS detector
make predict REQUEST=request.csv PREDICTIONS=predictions.csv
```

Experiments write to `outputs/reports/`. Run `make results` after the three experiments to build `results/tables/` and `results/figures/`. Each prediction CSV input should contain one program with up to 16 rows and the 39 headers listed in `configs/study.yaml` under `contract.network_columns`.

See the [manuscript audit](manuscript/AUDIT.md) for the additional controls and frozen transfer analyses.

## Optional external evaluations

After `make prepare`, download the CSV files for any of these datasets under `data/shared/`. Run `make external DATASET=hitl_iot` with the corresponding dataset ID. Run `make results` again to include all available external evaluations under their separate protocols.

| Dataset ID | Path under `data/shared/` |
|---|---|
| `ton_iot` | `TON-IoT/Processed_datasets/` (Linux process and network CSVs) |
| `cic_iot_2023` | `CIC_IOT_Dataset2023/CSV/MERGED_CSV/Merged*.csv` |
| `ciciomt_2024` | `CICIoMT2024/WiFI_and_MQTT/attacks/CSV/{train,test}/` |
| `n_baiot` | `N-BaIoT/` (one folder per device with benign and attack CSVs) |
| `gotham_2025` | `Gotham2025/extracted/processed/iotsim-*.csv` |
| `edge_iiotset` | `Edge-IIoTset/Edge-IIoTset dataset/{Normal traffic,Attack traffic}/` |
| `cic_iot_diad_2024` | `CIC_IoT_DIAD_2024/Anomaly Detection - Flow Based features/` |
| `hitl_iot` | `HITL-IoT/HITL-IoT_dataset.csv` |
