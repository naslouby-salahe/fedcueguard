import csv
import hashlib
import math
from collections import defaultdict
from io import StringIO
from pathlib import Path
from statistics import fmean
from zipfile import ZipFile

import pytest

EVIDENCE = Path(__file__).resolve().parents[2] / "results/studies.zip"
PREFIX = "results/exp_6_sealed_"
type Row = dict[str, str]


def _rows(table: str) -> list[Row]:
    with ZipFile(EVIDENCE) as archive:
        text = archive.read(f"{PREFIX}{table}.csv").decode()
    return list(csv.DictReader(StringIO(text)))


def test_the_study_archive_has_the_recorded_protocol_and_only_intact_members() -> None:
    with ZipFile(EVIDENCE) as archive:
        assert archive.testzip() is None
        digest = hashlib.sha256(archive.read("protocol.txt")).hexdigest()
        assert digest == "c96dfbfde986fea1cee08a147034989c5829fd2abf6dd094dc1cfae62c8986ad"
        assert digest in archive.read(f"{PREFIX}meta.json").decode()
        assert len(archive.namelist()) == len(set(archive.namelist()))
        assert all(
            name.endswith((".py", ".csv", ".json", ".txt", ".sh")) for name in archive.namelist()
        )


@pytest.mark.parametrize(("arm", "size", "groups"), [("arm_a", 3920, 104), ("arm_b", 637, 13)])
def test_every_confirmation_summary_replays_from_individual_fits(
    arm: str, size: int, groups: int
) -> None:
    fits = _rows(arm)
    summary = _rows(f"{arm}_summary")
    assert len(fits) == size
    assert len(summary) == groups
    keys = ("model", "dev_supported", "stratum", "cal_mode")
    grouped: dict[tuple[str, ...], list[Row]] = defaultdict(list)
    for fit in fits:
        grouped[tuple(fit.get(k, "") for k in keys)].append(fit)
    for row in summary:
        rows = grouped.pop(tuple(row.get(k, "") for k in keys))
        assert len({(r["seed"], r["recipient"], r["layout"]) for r in rows}) == len(rows)
        assert len({(r["seed"], r["recipient"]) for r in rows}) == int(row["rotations"])
        for metric in row.keys() - set(keys) - {"rotations", "tail_viols"}:
            actual = fmean(float(r[metric]) for r in rows)
            tolerance = 0.051 if metric.endswith("_bytes") else 0.00011
            assert actual == pytest.approx(float(row[metric]), abs=tolerance, nan_ok=True), (
                row,
                metric,
            )
        rates = [float(r["tail_fpr"]) for r in rows if math.isfinite(float(r["tail_fpr"]))]
        assert row["tail_viols"] == f"{sum(rate > 5 for rate in rates)}/{len(rates)}"
    assert not grouped


def test_progressive_payload_and_precision_contrasts_are_paired_by_rotation() -> None:
    exchanges = _rows("exchange")
    assert len({(r["seed"], r["recipient"], r["site"]) for r in exchanges}) == 39
    assert len(exchanges) == 39
    assert all(r["exact_agree"] == "1" for r in exchanges)
    payload: dict[tuple[str, str], int] = defaultdict(int)
    for row in exchanges:
        payload[row["seed"], row["recipient"]] += int(row["payload_bytes"])
    scores: dict[str, dict[tuple[str, str], list[float]]] = defaultdict(lambda: defaultdict(list))
    for row in _rows("arm_b"):
        key = row["seed"], row["recipient"]
        if row["model"].startswith("compact") and int(row["donor_bytes"]):
            assert int(row["donor_bytes"]) == payload[key]
            assert int(row["total_train_bytes"]) == payload[key] + 45 + int(row["upload_bytes"])
        scores[row["model"]][key].append(float(row["matched"]))
    assert len(payload) == 13
    intervals = _rows("arm_b_intervals")
    assert len(intervals) == 24
    for pair in intervals:
        left, right = scores[pair["anchor"]], scores[pair["comparator"]]
        assert left.keys() == right.keys() == payload.keys()
        delta = [fmean(left[k]) - fmean(right[k]) for k in payload]
        assert fmean(delta) == pytest.approx(float(pair["mean_diff_pp"]), abs=0.00016)


def test_replication_includes_all_models_and_reports_unsupported_rotations() -> None:
    with ZipFile(EVIDENCE) as archive:
        source = archive.read("replicate.py")
        digest = hashlib.sha256(source).hexdigest().encode()
        assert digest in archive.read("development/inputs.json")
        assert digest in archive.read("rehearsal/inputs.json")
        report = archive.read("development/replication.csv").decode()
        summaries = list(csv.DictReader(StringIO(report)))
        support = list(csv.DictReader(StringIO(archive.read("development/support.csv").decode())))
    assert len(support) == 20
    assert sum(int(row["supported"]) for row in support) == 15
    assert {row["model"] for row in summaries} == {row["model"] for row in _rows("arm_b")} | {
        "compact_2c_u16"
    }
    assert all(int(row["rotations"]) == 15 for row in summaries)
    saved = {row["model"]: row for row in summaries}
    assert float(saved["compact_3c_f32"]["matched"]) == pytest.approx(90.3053, abs=0.0001)
    assert float(saved["compact_2c_u8"]["tail_cov"]) == pytest.approx(86.0034, abs=0.0001)


def _replication_rows(path: str) -> list[Row]:
    with ZipFile(EVIDENCE) as archive:
        return list(csv.DictReader(StringIO(archive.read(path).decode())))


def test_new_fits_match_the_published_precision_grid_and_charge_every_training_path() -> None:
    fits = _replication_rows("development/arm_b.csv")
    assert len(fits) == 810
    for row in fits:
        cost = sum(int(row[field]) for field in ("donor_bytes", "mask_bytes", "upload_bytes"))
        assert cost == int(row["training_bytes"])
        assert int(row["upload_bytes"]) > 0
        if row["model"].startswith("compact_"):
            assert int(row["mask_bytes"]) == 45
        else:
            assert int(row["donor_bytes"]) > 0
    for reference in _replication_rows("results/exp_2a_unified_upload.csv"):
        precision = {"8": "u8", "16": "u16", "32": "f32"}[reference["upload_bits"]]
        model = f"compact_{reference['cycles']}c_{precision}"
        selected = [row for row in fits if row["model"] == model]
        assert len(selected) == 75
        for key in ("matched", "tail_cov", "tail_fpr", "roc_auc", "marg_fpr"):
            assert fmean(float(row[key]) for row in selected) == pytest.approx(
                float(reference[key]), abs=0.0001
            )
        assert fmean(float(row["training_bytes"]) for row in selected) == pytest.approx(
            float(reference["total_train_bytes_mean"]), abs=0.0051
        )


def test_transfer_rehearsal_has_distinct_components_and_preserves_unsupported_endpoints() -> None:
    counts = _replication_rows("rehearsal/transfer_support.csv")
    assert len(counts) == 4
    for row in counts:
        assert row["distinct_benign"] == row["test_benign"]
        assert row["distinct_positive"] == row["test_positive"]
    rows = _replication_rows("rehearsal/arm_a.csv")
    assert len(rows) == 3920
    assert {row["calibration"] for row in rows} == {"frozen", "local"}
    assert {row["stratum"] for row in rows} == {"all", "distinct"}
    assert all(
        math.isnan(float(row["tail_cov"])) for row in _replication_rows("rehearsal/arm_b.csv")
    )
    assert len(_replication_rows("development/exchange.csv")) == 45
    assert len(_replication_rows("development/faults.csv")) == 360
