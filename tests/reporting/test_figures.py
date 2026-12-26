import csv
import json
import shutil
from pathlib import Path
from statistics import fmean
from typing import cast

import duckdb
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import study_config
from fedcueguard.experiment.adaptive.observations import measurement_host
from fedcueguard.reporting.paper.catalog import Library
from fedcueguard.reporting.paper.study_charts import draw
from fedcueguard.types import BaselineMethod, DataIntegrityError, PaperSQL, PublicationArea
from tests.support.tables import write_signed_tables

RESULTS = Path(__file__).resolve().parents[2] / "results"
requires_results = pytest.mark.skipif(
    not RESULTS.exists(), reason="Run make results to verify the generated study"
)
type Row = dict[str, str]


def _table(name: str) -> list[Row]:
    with next((RESULTS / "tables").rglob(name)).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _group(row: Row) -> list[Row]:
    return [
        r
        for r in _table("program_fits.csv")
        if all(r[k] == row[k] for k in ("case", "fault", "rate"))
    ]


@requires_results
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


@pytest.mark.parametrize("row", _table("weighting_comparison.csv") if RESULTS.exists() else [])
@requires_results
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
@requires_results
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


def _reports(monkeypatch: pytest.MonkeyPatch) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5, "excess_probability": 0.5})
    out = Path("outputs/reports")
    out.mkdir(parents=True, exist_ok=True)

    def save(name: str, data: object) -> None:
        (out / f"{name}.json").write_text(json.dumps(data))

    rotation = {"seed": 41, "recipient": "mips"}
    names = [f"{i:064x}" for i in range(study_config().contract.programs)]
    sample = {
        "names": names[:2],
        "families": ["Benign", "Mirai"],
        "lengths": [10, 10],
        "benign": [1, 0],
    }
    population = [
        {"name": name, "architecture": "mips", "family": "Mirai" if i else "Benign", "component": i}
        for i, name in enumerate(names)
    ]
    save(
        "splits",
        {
            "components": len(names),
            "manifests": [
                {
                    "rotation": rotation,
                    "roles": {
                        k: [names[i + 3]]
                        for i, k in enumerate(
                            ["arm", "mips", "mipsel", "x86", "adapt", "calibration"]
                        )
                    }
                    | {"test": names[:2]},
                }
            ],
        },
    )
    evidence = {
        "threshold": 0.5,
        "maximum": [0.1, 0.9],
        "first": [0.1, 0.6],
        "first_hit": [0, 1],
        "hits": [0, 9],
        "reverse_hits": [0, 9],
        "any_hit": 1,
        "first_rate": 1,
        "calibration": [0.5],
        "example": [0.1, 0.1],
        "replay": [{"samples": 1, "draws": 1, "coverage": 0.9, "fpr": 0.0}],
    }
    base = {"rotation": rotation, "coverage": 0.9, "fpr": 0.0, "evidence": evidence}
    save(
        "baselines",
        {
            "rounds": 1,
            "study": measurement_host().study,
            "corruption": 0.1,
            "fits": [
                {
                    **base,
                    "case": case,
                    "method": method,
                    "wire": 100,
                    "release": 32,
                    "donor": 5,
                    "checkpoints": [{"wire": 100, "threshold": 0.5, "coverage": 0.9, "fpr": 0.0}],
                }
                for case in ("clean", "iid10", "excluded")
                for method in BaselineMethod
            ],
        },
    )
    fits: list[dict[str, object]] = []
    summaries: list[dict[str, object]] = []
    site = {
        "positive": 5,
        "size": 10,
        "ordinary": 0.8,
        "weighted": 0.6,
        "positive_mass": 1,
        "negative_mass": 1,
        "vote": "strong",
        "max_weight": 1,
    }
    training = {
        "masks": 1,
        "upload": 88,
        "control": 6,
        "donor": 5,
        "flips": [0] * 3,
        "decision": {"sites": [site] * 3, "mode": "weighted"},
    }
    timing = {
        "microseconds": 1,
        "peak": 100,
        "windows": 20,
        "repeats": 5,
        "columns": 3,
        "bitmap": 5,
        "codes": 10,
    }
    for case, fault, rate in (
        ("standard", "clean", 0.0),
        ("excluded", "clean", 0.0),
        ("standard", "iid", 0.1),
    ):
        condition = {"case": case, "fault": fault, "rate": rate}
        for method in ("guarded-residual", "residual", "plain"):
            fits.append(
                {
                    **base,
                    "method": method,
                    "condition": {**condition, "repeat": 0},
                    "calibration_runs": 1,
                    "positive_runs": 1,
                    "benign_runs": 1,
                    "detector_sha256": "f" * 64,
                    "detector_bytes": 32,
                    "training_bytes": 100,
                    "first_window_hit": 1,
                    "any_hit": 1,
                    "reverse_coverage": 0.9,
                    "reverse_fpr": 0,
                    "training": training,
                    "timing": timing,
                }
            )
            summaries.append(
                {
                    **condition,
                    "method": method,
                    "fits": 1,
                    "coverage": 0.9,
                    "fpr": 0,
                    "minimum_coverage": 0.9,
                    "worst_fpr": 0,
                }
            )
    save(
        "programs",
        {
            "host": measurement_host().model_dump(),
            "fits": fits,
            "summaries": summaries,
            "population": population,
            "cohorts": [sample] * 2,
        },
    )
    scores = {"coverage": 0.9, "false_alerts": 0.0, "any_hit": 1.0}
    measures = {
        "ranking": {"roc_auc": 0.9, "average_precision": 0.9},
        "population_tail": scores,
        "marginal": scores,
    }
    for name in ("forests", "federated"):
        save(
            name,
            {
                "supported_fits": 1,
                "variants": [
                    {
                        "variant": {"rule": "rank", "pooling": "fed", "learner": "avg"},
                        "means": measures,
                    }
                ],
            },
        )
    save(
        "residual",
        {
            "fits": [
                {
                    "rotation": rotation,
                    "profile": "guarded-residual",
                    "fit": {"metrics": measures},
                    "window_metrics": measures,
                    "resettable_metrics": measures,
                    "threshold": 0.5,
                    "window_threshold": 0.5,
                    "restart_aware_threshold": 0.5,
                }
            ]
        },
    )
    gen = {
        "recipient": "mips",
        "calibration_runs": 20,
        "positive_runs": 20,
        "benign_runs": 20,
        "supported": 1,
        "matched_coverage": 0.9,
        "tail_coverage": 0.9,
        "false_alerts": 0.0,
    }
    save(
        "generalization",
        {
            "lofo_rows": [{**gen, "family": "Mirai"}],
            "cluster_rows": [{**gen, "fold": 0}],
            "fault_rows": [
                {
                    "kind": "shuffle",
                    "rate": 1.0,
                    "corrupted": 1,
                    "ungated_coverage": 0.8,
                    "screened_coverage": 0.9,
                    "fallback_rate": 0.0,
                }
            ],
        },
    )
    shutil.copy(RESULTS.parent / "configs/replay.yaml", "configs/replay.yaml")
    folder = Path("configs/publication")
    shutil.copytree(RESULTS.parent / folder, folder)
    path = folder / "catalog.json"
    doc = cast("dict[str, list[dict[str, object]]]", json.loads(path.read_text()))
    doc["figures"] = [
        f
        for f in doc["figures"]
        if f["name"] in ("method", "paired_gains", "residual_weights", "guard_decisions")
    ]
    doc["tables"] = [
        t
        for t in doc["tables"]
        if t["name"] in ("program_fits", "matched_baselines", "weighting_comparison")
    ]
    path.write_text(json.dumps(doc))


def test_results_builds_a_new_directory_from_reports(monkeypatch: pytest.MonkeyPatch) -> None:
    _reports(monkeypatch)
    assert not Path("results").exists()
    result = CliRunner().invoke(app, ["results", "--scope", "reports"])
    assert result.exit_code == 0, (result.output, result.exception)
    assert len(Path("results/tables/performance/program_fits.csv").read_text().splitlines()) == 10
    assert len(list(Path("results/figures").rglob("*.pdf"))) == 6

    assert {p.name for p in Path("results").iterdir()} == {"figures", "tables"}


@requires_results
def test_publication_files_match_catalog() -> None:
    catalog = Library.model_validate_json(
        (RESULTS.parent / "configs/publication/catalog.json").read_bytes()
    )
    external = any(
        row["source"].endswith("/external.json") for row in _table("reproducibility_manifest.csv")
    )
    expected: set[Path] = set()
    for chart in catalog.figures:
        if chart.area is PublicationArea.TRANSFER and not external:
            continue
        stem = RESULTS / "figures" / chart.area / chart.name
        stems = [stem]
        if len(chart.panels) > 1:
            stems.extend(stem.with_name(f"{stem.name}_{i + 1}") for i in range(len(chart.panels)))
        expected.update(p.with_suffix(ext) for p in stems for ext in (".pdf", ".png", ".svg"))
    for table in catalog.tables:
        if table.area is PublicationArea.TRANSFER and not external:
            continue
        stem = RESULTS / "tables" / table.area / table.name
        expected.add(stem.with_suffix(".csv"))
        if table.summary:
            expected.update(stem.with_suffix(ext) for ext in (".pdf", ".tex"))
    evidence = (
        "clean_controls",
        "fixed_tests",
        "isolated_labs",
        "low_noise",
        "proxy_agreement",
        "small_forests",
        "transfer",
        "uncapped",
    )
    expected.update(RESULTS / "evidence" / f"{name}.csv" for name in evidence)
    study = (
        "recipient_support",
        "grouping",
        "paired_gains",
        "paired_alerts",
        "vote_trials",
        "vote_sensitivity",
        "frozen_transfer",
        "communication_performance",
        "detectors",
    )
    expected.update(RESULTS / "tables/study" / f"{name}.csv" for name in study)
    if external:
        expected.add(RESULTS / "tables/study/external.csv")
    for name in ("paired_gains", "vote_sensitivity", "communication_performance"):
        expected.add(RESULTS / "figures/study" / f"{name}.pdf")
    assert {p for p in RESULTS.rglob("*") if p.is_file()} == expected
    for path in expected:
        data = path.read_bytes()
        assert data
        if path.suffix == ".pdf":
            assert data.startswith(b"%PDF-")
        if path.suffix == ".png":
            assert data.startswith(b"\x89PNG")
        if path.suffix == ".svg":
            assert b"<svg" in data


def test_unpaired_control_stops_before_writing(monkeypatch: pytest.MonkeyPatch) -> None:
    _reports(monkeypatch)
    path = Path("outputs/reports/baselines.json")
    path.write_text(path.read_text().replace('"mips"', '"arm"', 1))
    result = CliRunner().invoke(app, ["results", "--scope", "reports"])
    assert isinstance(result.exception, DataIntegrityError)
    assert "Unpaired" in str(result.exception)
    assert not Path("results").exists()


@requires_results
def test_neural_endpoints_use_all_fixed_rounds() -> None:
    keys = ("case", "recipient", "seed", "method")
    history: dict[tuple[str, ...], list[Row]] = {}
    for entry in _table("round_metrics.csv"):
        history.setdefault(tuple(entry[k] for k in keys), []).append(entry)
    for fit in _table("baseline_fits.csv"):
        if fit["method"] == "forest":
            continue
        steps = history.pop(tuple(fit[k] for k in keys))
        assert [int(row["step"]) for row in steps] == list(range(1, int(fit["rounds"]) + 1))
        for metric in ("coverage", "fpr", "threshold"):
            assert steps[-1][metric] == fit[metric]
        assert steps[-1]["training_bytes"] == fit["total_bytes"]
    assert not history


@requires_results
def test_guard_decisions_match_individual_source_votes() -> None:
    votes: dict[tuple[str, ...], list[str]] = {}
    keys = ("scenario", "recipient", "seed", "repeat")
    for site in _table("source_reliability.csv"):
        votes.setdefault(tuple(site[k] for k in keys), []).append(site["vote"])
    for decision in _table("guard_decisions.csv"):
        group = votes.pop(tuple(decision[k] for k in keys))
        assert len(group) == 3
        for vote in ("strong", "weak"):
            assert group.count(vote) == int(decision[vote])
        vetoes = sum(vote not in ("strong", "weak") for vote in group)
        assert vetoes == int(decision["vetoes"])
        assert (decision["decision"] == "weighted") == (not vetoes and group.count("strong") >= 2)
    assert not votes


def test_publication_sql_is_packaged_outside_configuration() -> None:
    root = RESULTS.parent
    queries = root / "src/fedcueguard/reporting/paper/sql"
    assert {path.name for path in queries.glob("*.sql")} == set(PaperSQL)
    assert not list((root / "configs").rglob("*.sql"))
    catalog = Library.model_validate_json((root / "configs/publication/catalog.json").read_bytes())
    for chart in catalog.figures:
        for panel in chart.panels:
            assert bool(panel.source) != bool(panel.strokes)
    for table in catalog.tables:
        assert bool(table.summary) == bool(table.headings)


def test_report_only_command_protects_full_study() -> None:
    path = Path("results/evidence/transfer.csv")
    path.parent.mkdir(parents=True)
    path.write_text("existing")
    result = CliRunner().invoke(app, ["results", "--scope", "reports"])
    assert isinstance(result.exception, DataIntegrityError)
    assert "make results" in str(result.exception)
    assert path.read_text() == "existing"


@requires_results
def test_study_summaries_reproduce_clean_and_corrupted_rotations() -> None:
    rows = _table("grouping.csv")
    peer = next(
        r
        for r in rows
        if r["grouping"] == "peer"
        and r["method"] == "guarded-residual"
        and r["statistics"] == "mixed"
    )
    assert round(float(peer["coverage"]) * 100, 2) == 95.10
    assert round(float(peer["hit"]) * 100, 2) == 96.24
    votes = _table("vote_sensitivity.csv")
    assert len(votes) == 10
    assert all(int(r["trials"]) == 45 for r in votes)
    assert sum(int(r["full_vote"]) for r in votes if float(r["rate"]) >= 0.1) == 0
    assert len(_table("communication_performance.csv")) == 22


@requires_results
def test_study_charts_render_from_archived_tables() -> None:
    root = Path("results")
    folder = root / "figures/study"
    folder.mkdir(parents=True)
    shutil.copytree(RESULTS.parent / "configs/publication", "configs/publication")
    with duckdb.connect() as db:
        for name in ("paired_gains", "communication_performance", "vote_sensitivity"):
            source = RESULTS / "tables/study" / f"{name}.csv"
            db.read_csv(source.as_posix()).create_view(name)
        draw(root, db)
    assert len(list(folder.glob("*.pdf"))) == 3
    assert all(path.read_bytes().startswith(b"%PDF") for path in folder.iterdir())
