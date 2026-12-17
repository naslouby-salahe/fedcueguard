import csv
from collections.abc import Sequence
from pathlib import Path

import pytest

import fedcueguard.datasets.external.ciciomt as ciciomt_mod
import fedcueguard.datasets.external.ciciot as ciciot_mod
import fedcueguard.datasets.external.loader as loader_mod
import fedcueguard.datasets.external.ton_iot as ton_mod
from fedcueguard.config import study_config
from fedcueguard.datasets.external.loader import load_external_dataset
from fedcueguard.types import (
    ExternalDataset,
    ExternalSubdir,
    TonLinuxHeader,
    TonNetworkHeader,
)


def _write_csv(path: Path, header: Sequence[str], rows: Sequence[Sequence[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def _row_from_fields(size: int, fields: dict[int, object]) -> list[object]:
    row: list[object] = ["0"] * size
    for index, value in fields.items():
        row[index] = value
    return row


def test_load_ton_iot_builds_sites_and_caches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    linux = tmp_path / "ton" / "Linux_process_1.csv"
    net = tmp_path / "ton" / "Network_dataset_1.csv"
    linux_hdr = [
        TonLinuxHeader.TS,
        TonLinuxHeader.TRUN,
        TonLinuxHeader.TSLPU,
        TonLinuxHeader.POLI,
        TonLinuxHeader.RTPR,
        TonLinuxHeader.STATE,
        TonLinuxHeader.CPU,
        TonLinuxHeader.CMD,
    ]
    net_hdr: list[str] = [
        "ts",
        TonNetworkHeader.PROTO,
        TonNetworkHeader.SERVICE,
        TonNetworkHeader.DURATION,
        TonNetworkHeader.SRC_BYTES,
        TonNetworkHeader.DST_BYTES,
        TonNetworkHeader.CONN_STATE,
        TonNetworkHeader.MISSED_BYTES,
        TonNetworkHeader.SRC_PKTS,
        TonNetworkHeader.SRC_IP_BYTES,
        TonNetworkHeader.DST_PKTS,
        TonNetworkHeader.DST_IP_BYTES,
        TonNetworkHeader.DNS_QUERY,
        TonNetworkHeader.SSL_VERSION,
        TonNetworkHeader.HTTP_METHOD,
        TonNetworkHeader.WEIRD_NAME,
        TonNetworkHeader.TYPE,
    ]
    linux_rows: list[list[object]] = []
    net_rows: list[list[object]] = []
    for ep in range(248):
        ts = ep * 60 + 5
        linux_rows.append(
            _row_from_fields(
                len(linux_hdr),
                {
                    0: ts,
                    1: "1" if ep >= 4 else "0",
                    3: "norm",
                    4: "N",
                    5: "S",
                    7: f"cmd_{ep % 3}",
                },
            )
        )
        net_rows.extend(
            _row_from_fields(
                len(net_hdr),
                {
                    0: ts + j,
                    1: "tcp",
                    2: "http" if ep >= 4 else "-",
                    3: "0.1",
                    6: "S0" if ep >= 4 else "SF",
                    12: "-",
                    13: "-",
                    14: "-",
                    15: "-",
                    16: "ddos" if ep >= 4 else "normal",
                },
            )
            for j in range(16)
        )
    _write_csv(linux, linux_hdr, linux_rows)
    _write_csv(net, net_hdr, net_rows)

    monkeypatch.setattr(ton_mod, "ton_iot_csv_files", lambda: ((linux,), (net,)))
    monkeypatch.setattr(loader_mod, "ton_iot_csv_files", lambda: ((linux,), (net,)))
    cache = tmp_path / "cache" / "ton_iot.npz"

    def _cache(_dataset: ExternalDataset) -> Path:
        return cache

    monkeypatch.setattr(loader_mod, "external_cache_path", _cache)

    cohort = load_external_dataset(ExternalDataset.TON_IOT)
    assert len(cohort.sites) == study_config().external.site_count
    assert all(site.hosts is not None for site in cohort.sites)
    assert cache.is_file()
    cached = load_external_dataset(ExternalDataset.TON_IOT)
    assert sum(len(site.buckets) for site in cached.sites) == 240
    before = cache.read_bytes()
    net.write_text(net.read_text().replace("ddos", "normal"))
    load_external_dataset(ExternalDataset.TON_IOT)
    assert cache.read_bytes() != before


def test_load_ciciot_and_ciciomt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cols = list(study_config().contract.network_columns)
    merged_files: list[Path] = []
    for idx in range(4):
        file = tmp_path / "ciciot" / f"Merged{idx:02d}.csv"
        rows: list[list[object]] = []
        for label in ("BENIGN", "DDoS-Syn_Flood"):
            for _row in range(16):
                vals = [
                    1.0 if (label != "BENIGN" and col == "syn_flag_number") else 0.1 for col in cols
                ]
                rows.append([*vals, label])
        _write_csv(file, [*cols, "label"], rows)
        merged_files.append(file)

    ciciomt_cols = ["Duration" if col == "Time_To_Live" else col for col in cols]
    train_ben = tmp_path / "iomt" / "train" / "Benign_train.pcap.csv"
    train_atk = tmp_path / "iomt" / "train" / "MQTT-DDoS_train.pcap.csv"
    test_ben = tmp_path / "iomt" / "test" / "Benign_test.pcap.csv"
    test_atk = tmp_path / "iomt" / "test" / "MQTT-DDoS_test.pcap.csv"
    _write_csv(train_ben, ciciomt_cols, [[0.1] * len(cols) for _ in range(8 * 16)])
    _write_csv(train_atk, ciciomt_cols, [[1.0] * len(cols) for _ in range(6 * 16)])
    _write_csv(test_ben, ciciomt_cols, [[0.1] * len(cols) for _ in range(16)])
    _write_csv(test_atk, ciciomt_cols, [[1.0] * len(cols) for _ in range(16)])

    def _iomt_files(split: ExternalSubdir) -> tuple[Path, ...]:
        return (train_ben, train_atk) if split is ExternalSubdir.TRAIN else (test_ben, test_atk)

    def _ext_cache(dataset: ExternalDataset) -> Path:
        return tmp_path / "cache" / f"{dataset}.npz"

    monkeypatch.setattr(ciciot_mod, "ciciot_csv_files", lambda: tuple(merged_files))
    monkeypatch.setattr(loader_mod, "ciciot_csv_files", lambda: tuple(merged_files))
    monkeypatch.setattr(ciciomt_mod, "ciciomt_csv_files", _iomt_files)
    monkeypatch.setattr(loader_mod, "ciciomt_csv_files", _iomt_files)
    monkeypatch.setattr(loader_mod, "external_cache_path", _ext_cache)

    ciciot = load_external_dataset(ExternalDataset.CIC_IOT_2023)
    assert len(ciciot.sites) == 4
    ciciomt = load_external_dataset(ExternalDataset.CICIOMT_2024)
    assert ciciomt.calibration is not None
    assert len(ciciomt.sites) == study_config().external.site_count
