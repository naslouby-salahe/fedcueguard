from pathlib import Path

import pytest

import fedcueguard.datasets.external.cohorts.diad as diad_mod
import fedcueguard.datasets.external.cohorts.edge_iiot as edge_mod
import fedcueguard.datasets.external.cohorts.gotham as gotham_mod
import fedcueguard.datasets.external.cohorts.hitl as hitl_mod
import fedcueguard.datasets.external.cohorts.nbaiot as nbaiot_mod
import fedcueguard.datasets.external.loader as loader_mod
from fedcueguard.config import study_config
from fedcueguard.datasets.external.cohorts.episodes import parse_token
from fedcueguard.datasets.external.loader import load_external_dataset
from fedcueguard.types import (
    CsvToken,
    DiadAttack,
    DiadTextColumn,
    EdgeAttack,
    EdgeTextColumn,
    ExternalDataset,
    FileName,
    GothamFeature,
    HitlFeature,
    TrafficBucket,
)
from tests.support.files import write_csv

EPISODE = 16
FEATURES = ("f_weight", "f_mean", "f_var")


def _cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def location(dataset: ExternalDataset) -> Path:
        return tmp_path / "cache" / f"{dataset}.npz"

    monkeypatch.setattr(loader_mod, "external_cache_path", location)


def test_hex_and_decimal_tokens_parse_and_garbage_is_zero() -> None:
    assert parse_token(CsvToken("0x10")) == 16.0
    assert parse_token(CsvToken("2.5")) == 2.5
    assert parse_token(CsvToken("-2.5")) == -2.5
    assert parse_token(CsvToken("0xabc")) == 2748.0
    assert parse_token(CsvToken("0xzz")) == 0.0
    assert parse_token(CsvToken("abc")) == 0.0


def test_nbaiot_groups_devices_into_disjoint_sites(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    devices: list[Path] = []
    for index in range(5):
        device = tmp_path / "nbaiot" / f"dev{index}"
        write_csv(device / "benign_traffic.csv", FEATURES, [[0.5, 1.0, 0.1]] * (EPISODE * 8))
        for family, stem in (("mirai_attacks", "syn"), ("gafgyt_attacks", "junk")):
            write_csv(device / family / f"{stem}.csv", FEATURES, [[9.0, 7.0, 3.0]] * (EPISODE * 8))
        devices.append(device)
    monkeypatch.setattr(nbaiot_mod, "nbaiot_devices", lambda: tuple(devices))
    files = tuple(path for device in devices for path in sorted(device.rglob("*.csv")))
    monkeypatch.setattr(loader_mod, "nbaiot_csv_files", lambda: files)
    _cache(tmp_path, monkeypatch)

    cohort = load_external_dataset(ExternalDataset.N_BAIOT)

    assert len(cohort.sites) == study_config().external.site_count
    assert cohort.columns == FEATURES
    for site in cohort.sites:
        assert TrafficBucket.BENIGN in site.buckets
        assert TrafficBucket.SYN_DOS in site.buckets
        assert TrafficBucket.OTHER_ATTACK in site.buckets
        assert site.panels.windows.shape == (len(site.buckets) * EPISODE, len(FEATURES))


def test_nbaiot_rejects_mismatched_columns(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    devices: list[Path] = []
    for index in range(4):
        device = tmp_path / "nbaiot" / f"dev{index}"
        header = FEATURES if index else (*FEATURES, "extra")
        width = len(header)
        write_csv(device / "benign_traffic.csv", header, [[0.5] * width] * (EPISODE * 2))
        write_csv(device / "mirai_attacks" / "syn.csv", header, [[9.0] * width] * (EPISODE * 2))
        devices.append(device)
    monkeypatch.setattr(nbaiot_mod, "nbaiot_devices", lambda: tuple(devices))
    with pytest.raises(Exception, match="Unexpected N-BaIoT columns"):
        nbaiot_mod.build_nbaiot()


def test_gotham_sites_follow_device_families(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    header = [*(str(name) for name in GothamFeature), "label"]
    labels = ("Benign", "Mirai UDP Flooding", "TCP Scan", "Unknown")
    files: list[Path] = []
    for family in ("air-quality", "cooler-motor", "domotic-monitor", "city-power"):
        for number in (1, 2):
            rows = [
                [*(["0x02"] + ["64"] * (len(header) - 2)), label]
                for label in labels
                for _ in range(EPISODE * 2)
            ]
            path = tmp_path / "gotham" / f"iotsim-{family}-{number}.csv"
            write_csv(path, header, rows)
            files.append(path)
    monkeypatch.setattr(gotham_mod, "gotham_csv_files", lambda: tuple(files))
    monkeypatch.setattr(loader_mod, "gotham_csv_files", lambda: tuple(files))
    _cache(tmp_path, monkeypatch)

    cohort = load_external_dataset(ExternalDataset.GOTHAM_2025)

    assert len(cohort.sites) == study_config().external.site_count
    assert cohort.columns == tuple(str(name) for name in GothamFeature)
    kinds = {bucket for site in cohort.sites for bucket in site.buckets}
    assert {TrafficBucket.BENIGN, TrafficBucket.UDP_DOS, TrafficBucket.RECON} <= kinds


def test_gotham_rejects_unexpected_file_names(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gotham_mod, "gotham_csv_files", lambda: (Path("stray.csv"),))
    with pytest.raises(Exception, match="Unexpected Gotham2025 file name"):
        gotham_mod.build_gotham()


def test_edge_iiot_cuts_each_file_into_chronological_sites(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    header = ["frame.time", "tcp.len", "tcp.flags", "tcp.payload", "Attack_label", "Attack_type"]
    skipped = {str(name) for name in EdgeTextColumn}
    assert skipped >= {"frame.time", "tcp.payload", "Attack_type"}

    def rows(kind: str, value: str) -> list[list[object]]:
        return [["t", value, "0x10", "ab12", 0, kind] for _ in range(EPISODE * 16)]

    normal = [tmp_path / "edge" / f"dev{i}" / f"dev{i}.csv" for i in range(2)]
    attacks = {
        EdgeAttack.DDOS_UDP: "9",
        EdgeAttack.PORT_SCANNING: "7",
        EdgeAttack.MITM: "5",
    }
    for path in normal:
        write_csv(path, header, rows(EdgeAttack.NORMAL, "1"))
    attack_files: list[Path] = []
    for kind, value in attacks.items():
        path = tmp_path / "edge" / f"{kind}.csv"
        write_csv(path, header, rows(kind, value))
        attack_files.append(path)
    found = (tuple(normal), tuple(attack_files))
    monkeypatch.setattr(edge_mod, "edge_iiot_csv_files", lambda: found)
    monkeypatch.setattr(loader_mod, "edge_iiot_csv_files", lambda: found)
    _cache(tmp_path, monkeypatch)

    cohort = load_external_dataset(ExternalDataset.EDGE_IIOTSET)

    assert cohort.columns == ("tcp.len", "tcp.flags")
    assert len(cohort.sites) == study_config().external.site_count
    kinds = {bucket for site in cohort.sites for bucket in site.buckets}
    assert {
        TrafficBucket.BENIGN,
        TrafficBucket.UDP_DOS,
        TrafficBucket.RECON,
        TrafficBucket.ARP,
    } <= kinds
    assert all(site.hosts is None for site in cohort.sites)


def test_diad_flow_files_are_bucketed_by_name_and_headerless_stubs_are_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = [DiadTextColumn.FLOW_ID, DiadTextColumn.SRC_IP, DiadTextColumn.TIMESTAMP]
    header = [*text, "Flow Duration", "Total Fwd Packet", DiadTextColumn.LABEL]
    names = {
        f"{DiadAttack.BENIGN}.pcap_Flow.csv": "1",
        f"{DiadAttack.BENIGN}1.pcap_Flow.csv": "2",
        f"{DiadAttack.SYN}1.pcap_Flow.csv": "50",
        f"{DiadAttack.ICMP_FLOOD}3.pcap_Flow.csv": "70",
        f"{DiadAttack.ARP_SPOOFING}.pcap_Flow.csv": "90",
        "DictionaryBruteForce.pcap_Flow.csv": "30",
    }
    files: list[Path] = []
    for name, value in names.items():
        path = tmp_path / "diad" / name
        write_csv(
            path,
            header,
            [["id", "10.0.0.1", "t", value, value, "NeedManualLabel"]] * (EPISODE * 16),
        )
        files.append(path)
    stub = tmp_path / "diad" / f"{DiadAttack.DOS_TCP}.pcap_Flow.csv"
    stub.write_text("a-flow-id,10.0.0.1,t,5,5,NeedManualLabel\n", encoding="utf-8")
    found = (*files, stub)
    monkeypatch.setattr(diad_mod, "diad_csv_files", lambda: found)
    monkeypatch.setattr(loader_mod, "diad_csv_files", lambda: found)
    _cache(tmp_path, monkeypatch)

    cohort = load_external_dataset(ExternalDataset.CIC_IOT_DIAD_2024)

    assert cohort.columns == ("Flow Duration", "Total Fwd Packet")
    assert len(cohort.sites) == study_config().external.site_count
    kinds = {bucket for site in cohort.sites for bucket in site.buckets}
    assert kinds == {
        TrafficBucket.BENIGN,
        TrafficBucket.SYN_DOS,
        TrafficBucket.ICMP_DOS,
        TrafficBucket.ARP,
        TrafficBucket.OTHER_ATTACK,
    }
    assert (
        diad_mod.bucket_for_stem(FileName("DDoS-ACK_Fragmentation5.pcap_Flow"))
        is TrafficBucket.TCP_DOS
    )
    assert (
        diad_mod.bucket_for_stem(FileName("Mirai-greeth_flood21.pcap_Flow")) is TrafficBucket.MIRAI
    )
    assert diad_mod.bucket_for_stem(FileName("XSS.pcap_Flow")) is TrafficBucket.OTHER_ATTACK


def test_hitl_uses_flow_fields_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "flows.csv"
    write_csv(
        path,
        ["timestamp", "is_attack", "risk_score", *HitlFeature],
        [
            [f"{i:02}", i % 2 == 1, int(i % 2 == 1), *([i + 1] * len(HitlFeature))]
            for i in reversed(range(16))
        ],
    )
    _cache(tmp_path, monkeypatch)
    monkeypatch.setattr(hitl_mod, "hitl_csv_file", lambda: path)
    monkeypatch.setattr(loader_mod, "hitl_csv_file", lambda: path)
    cohort = load_external_dataset(ExternalDataset.HITL)
    assert cohort.columns == tuple(HitlFeature)
    assert [s.panels.windows[0, 0] for s in cohort.sites] == [1, 5, 9, 13]
    assert all(s.panels.lengths.tolist() == [1] * 4 for s in cohort.sites)
