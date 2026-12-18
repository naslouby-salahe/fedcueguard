import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path
from statistics import fmean
from typing import NotRequired, TypedDict, cast

import pytest

from fedcueguard.evaluation.studies.extensions.external import ExternalReport
from fedcueguard.evaluation.studies.extensions.replicate import ReplicateReport
from fedcueguard.types import ExternalDataset

RESULTS = Path(__file__).resolve().parents[2] / "results"
CURRENT = RESULTS / "current"


class _SavedSite(TypedDict):
    rows: list[dict[str, object]]
    repeated_positive: NotRequired[int]


class _SavedEvaluation(_SavedSite):
    splits: list[_SavedSite]


@pytest.mark.parametrize("dataset", list(ExternalDataset))
def test_external_report_matches_site_evidence(dataset: ExternalDataset) -> None:
    raw = (CURRENT / f"{dataset}.json").read_bytes()
    if dataset is ExternalDataset.CIC_IOT_DIAD_2024:
        assert hashlib.sha256(raw).hexdigest() == (
            "d53f248a3178c600e546c71f2a263ffc1c24727073307497e49971324fa75b7d"
        )
        # Adapt only the in-memory schema to check the original summary arithmetic.
        frozen = cast(_SavedEvaluation, json.loads(raw))
        for saved in frozen["splits"]:
            saved["repeated_positive"] = 0
        for part in [frozen, *frozen["splits"]]:
            for entry in part["rows"]:
                entry.update(
                    calibration_runs=[],
                    novel_matched=None,
                    novel_strict=None,
                    marginal_coverage=None,
                )
        raw = json.dumps(frozen).encode()
    report = ExternalReport.model_validate_json(raw)
    assert report.dataset == dataset
    assert len(report.splits) == (1 if dataset is ExternalDataset.CICIOMT_2024 else 4)
    for index, row in enumerate(report.rows):
        sites = [split.rows[index] for split in report.splits]
        assert all(
            (s.model, s.cue, s.supervision) == (row.model, row.cue, row.supervision) for s in sites
        )
        matched = [s.matched_coverage for s in sites if s.matched_coverage is not None]
        tail = [s.tail_coverage for s in sites if s.tail_coverage is not None]
        alerts = [s.tail_false_alerts for s in sites if s.tail_false_alerts is not None]
        if dataset is not ExternalDataset.CIC_IOT_DIAD_2024:
            assert row.calibration_runs == tuple(site.calibration_runs[0] for site in sites)
            for split, site in zip(report.splits, sites, strict=True):
                adapted = row.supervision == "guarded_host" and row.model.startswith(
                    "compact_adaptive"
                )
                assert site.calibration_runs == (
                    split.calibration - (split.calibration // 2 if adapted else 0),
                )
            for metric in ("novel_strict", "novel_matched", "marginal_coverage"):
                assert getattr(row, metric) == pytest.approx(
                    fmean(getattr(site, metric) for site in sites)
                )
        assert len(matched) == row.matched_sites
        assert len(tail) == len(alerts) == row.tail_sites
        assert row.matched_coverage == (pytest.approx(fmean(matched)) if matched else None)
        assert row.tail_coverage == (pytest.approx(fmean(tail)) if tail else None)
        assert row.tail_false_alerts == (pytest.approx(fmean(alerts)) if alerts else None)


def test_compact_replication_matches_rotation_table() -> None:
    report = ReplicateReport.model_validate_json((CURRENT / "replicate.json").read_bytes())
    with (RESULTS / "rotation_metrics.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["study"] == "compact" and r["supported"] == "1"]
    for variant, rep in zip(("donor_exposure_1", "donor_window_1"), report.rows[:3:2], strict=True):
        subset = [r for r in rows if r["variant"] == variant]
        assert len(subset) == rep.evaluated_rotations == rep.supported_fits
        assert rep.layouts_evaluated == 5 * len(subset) == rep.strict_fits
        for key, value in (
            ("population_tail_coverage", rep.tail_coverage),
            ("ranking_matched_coverage", rep.matched_coverage),
            ("population_tail_false_alerts", rep.false_alerts),
        ):
            assert value is not None
            assert fmean(Decimal(r[key]) for r in subset) == pytest.approx(100 * value, abs=1e-6)
    reference, small, _, lean, efficient, adaptive = report.rows
    assert small.training_bytes
    assert reference.training_bytes
    assert small.training_bytes < reference.training_bytes
    assert small.detector_bytes
    assert reference.detector_bytes
    assert small.detector_bytes < reference.detector_bytes
    assert adaptive.training_bytes
    assert lean.training_bytes
    assert efficient.training_bytes
    assert lean.training_bytes < efficient.training_bytes < reference.training_bytes
    assert adaptive.training_bytes > reference.training_bytes
    for model in report.rows:
        assert len(model.fits) == model.layouts_evaluated
        assert len({(f.rotation.seed, f.rotation.recipient, f.layout) for f in model.fits}) == 75
        assert model.training_bytes == round(fmean(f.training_bytes for f in model.fits))
        assert model.tail_coverage == pytest.approx(
            fmean(f.strict for f in model.fits if f.strict is not None)
        )
        for f in model.fits:
            assert (
                f.training_bytes
                == f.donor_bytes
                + f.mask_bytes
                + f.upload_bytes
                + f.discovery_up
                + f.discovery_down
                + f.boost_down
            )
    assert adaptive.layouts_evaluated == adaptive.strict_fits == reference.layouts_evaluated
    assert adaptive.tail_coverage is not None
    assert reference.tail_coverage is not None
    assert adaptive.tail_coverage > reference.tail_coverage
