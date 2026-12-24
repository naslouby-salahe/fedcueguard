import csv
import json
import shutil
from pathlib import Path
from statistics import fmean

import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.types import BaselineMethod, DataIntegrityError, Figure

RESULTS = Path(__file__).resolve().parents[2] / "results"
type Row = dict[str, str]


def _table(name: str) -> list[Row]:
    with (RESULTS / "tables" / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _group(row: Row) -> list[Row]:
    return [
        r
        for r in _table("program_fits.csv")
        if all(r[k] == row[k] for k in ("case", "fault", "rate"))
    ]


def test_program_summaries_match_all_released_fits() -> None:
    fits = _table("program_fits.csv")
    assert len(fits) == 760
    assert len(
        {
            (r["case"], r["fault"], r["rate"], r["repeat"], r["recipient"], r["seed"], r["method"])
            for r in fits
        }
    ) == len(fits)
    rows = _table("performance.csv")
    assert len(rows) == 24
    assert sum(int(r["rows"]) for r in rows) == len(fits)
    for row in rows:
        matches = [r for r in _group(row) if r["method"] == row["method"]]
        assert len(matches) == int(row["rows"])
        for metric in ("coverage", "fpr", "release", "training_bytes"):
            assert fmean(float(r[metric]) for r in matches) == pytest.approx(float(row[metric]))
        assert min(float(r["coverage"]) for r in matches) == float(row["min_coverage"])
        assert max(float(r["fpr"]) for r in matches) == float(row["max_fpr"])


@pytest.mark.parametrize("row", _table("weighting_comparison.csv"))
def test_matched_detectors(row: Row) -> None:
    index = {(r["recipient"], r["seed"], r["repeat"], r["method"]): r for r in _group(row)}
    keys = [key[:3] for key in index if key[-1] == "guarded-residual"]
    assert len(keys) == int(row["pairs"])
    for method in ("plain", "residual"):
        same = sum(
            index[*k, "guarded-residual"]["sha256"] == index[*k, method]["sha256"] for k in keys
        )
        assert same == int(row[f"same_{method}"])
    gains = [
        float(index[*k, "guarded-residual"]["coverage"]) - float(index[*k, "plain"]["coverage"])
        for k in keys
    ]
    assert sum(g > 0 for g in gains) == int(row["wins"])
    assert sum(g < 0 for g in gains) == int(row["losses"])
    assert gains.count(0) == int(row["ties"])
    assert fmean(gains) == pytest.approx(float(row["delta_coverage"]))


@pytest.mark.parametrize("case", ["clean", "excluded", "iid10"])
def test_baselines_share_recipients_and_mask_zero(case: str) -> None:
    rows = [r for r in _table("matched_baselines.csv") if r["case"] == case]
    assert len(rows) == 6
    guarded = [
        r
        for r in _table("program_fits.csv")
        if r["method"] == "guarded-residual"
        and r["case"] == ("excluded" if case == "excluded" else "standard")
        and r["fault"] == ("iid" if case == "iid10" else "clean")
        and float(r["rate"]) == (0.1 if case == "iid10" else 0)
        and r["repeat"] == "0"
    ]
    for row in rows:
        fits = (
            guarded
            if row["method"] == "guarded"
            else [
                r
                for r in _table("baseline_fits.csv")
                if r["case"] == case and r["method"] == row["method"]
            ]
        )
        assert len(fits) == len(guarded) == int(row["rows"])
        assert {(r["recipient"], r["seed"]) for r in fits} == {
            (r["recipient"], r["seed"]) for r in guarded
        }
        for metric in ("coverage", "fpr", "release"):
            assert fmean(float(r[metric]) for r in fits) == pytest.approx(float(row[metric]))


def _reports() -> None:
    out = Path("outputs/reports")
    out.mkdir(parents=True, exist_ok=True)
    rotation = {"seed": 41, "recipient": "mips"}
    comparisons = [
        {
            "rotation": rotation,
            "case": case,
            "method": method,
            "coverage": 0.8,
            "fpr": 0.01,
            "wire": 120,
            "release": 100,
        }
        for case in ("clean", "iid10", "excluded")
        for method in BaselineMethod
    ]
    (out / "baselines.json").write_text(
        json.dumps({"rounds": 1, "corruption": 0.1, "fits": comparisons})
    )
    fits: list[dict[str, object]] = []
    summaries: list[dict[str, object]] = []
    for case, fault, rate in (
        ("standard", "clean", 0.0),
        ("excluded", "clean", 0.0),
        ("standard", "iid", 0.1),
    ):
        condition = {"case": case, "fault": fault, "rate": rate}
        for method in ("guarded-residual", "residual", "plain"):
            values = {"method": method, "coverage": 0.9, "fpr": 0.02}
            fits.append(
                {
                    **values,
                    "rotation": rotation,
                    "condition": {**condition, "repeat": 0},
                    "calibration_runs": 100,
                    "positive_runs": 25,
                    "benign_runs": 100,
                    "detector_sha256": "f" * 64,
                    "detector_bytes": 32,
                    "training_bytes": 100,
                    "first_window_hit": 0.8,
                    "any_hit": 1.0,
                    "reverse_coverage": 0.85,
                    "reverse_fpr": 0.04,
                }
            )
            summaries.append(
                {**values, **condition, "fits": 1, "minimum_coverage": 0.9, "worst_fpr": 0.02}
            )
    (out / "programs.json").write_text(json.dumps({"fits": fits, "summaries": summaries}))
    for name in ("forests", "federated"):
        (out / f"{name}.json").write_text(
            json.dumps({"supported_fits": 0, "variants": [], "results": []})
        )
    (out / "generalization.json").write_text(
        json.dumps({"lofo_rows": [], "cluster_rows": [], "fault_rows": []})
    )
    shutil.copytree(RESULTS.parent / "configs/figures", Path("configs/figures"))


def test_results_builds_a_new_directory_from_reports() -> None:
    _reports()
    assert not Path("results").exists()
    result = CliRunner().invoke(app, ["results"])
    assert result.exit_code == 0, result.output
    for root in (Path("results"), RESULTS):
        assert {p.name for p in root.iterdir()} == {"figures", "tables"}
        for figure in Figure:
            for suffix, signature in [("png", b"\x89PNG"), ("pdf", b"%PDF-")]:
                assert (root / "figures" / f"{figure}.{suffix}").read_bytes().startswith(signature)
    assert len(Path("results/tables/program_fits.csv").read_text().splitlines()) == 10


def test_unpaired_control_stops_before_writing() -> None:
    _reports()
    path = Path("outputs/reports/baselines.json")
    path.write_text(path.read_text().replace('"mips"', '"arm"', 1))
    result = CliRunner().invoke(app, ["results"])
    assert isinstance(result.exception, DataIntegrityError)
    assert "Unpaired" in str(result.exception)
    assert not Path("results").exists()
