import csv
from decimal import Decimal
from pathlib import Path
from statistics import fmean

import pytest

from fedcueguard.evaluation.studies.extensions.external import ExternalReport
from fedcueguard.evaluation.studies.extensions.replicate import ReplicateReport
from fedcueguard.types import ExternalDataset

RESULTS = Path(__file__).resolve().parents[2] / "results"
CURRENT = RESULTS / "current"


@pytest.mark.parametrize("dataset", list(ExternalDataset))
def test_external_report_matches_site_evidence(dataset: ExternalDataset) -> None:
    report = ExternalReport.model_validate_json((CURRENT / f"{dataset}.json").read_bytes())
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
        assert len(matched) == row.matched_sites
        assert len(tail) == len(alerts) == row.tail_sites
        assert row.matched_coverage == (pytest.approx(fmean(matched)) if matched else None)
        assert row.tail_coverage == (pytest.approx(fmean(tail)) if tail else None)
        assert row.tail_false_alerts == (pytest.approx(fmean(alerts)) if alerts else None)


def test_compact_replication_matches_rotation_table() -> None:
    report = ReplicateReport.model_validate_json((CURRENT / "replicate.json").read_bytes())
    with (RESULTS / "rotation_metrics.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["study"] == "compact" and r["supported"] == "1"]
    for variant, rep in zip(("donor_exposure_1", "donor_window_1"), report.rows[::2], strict=True):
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
    reference, small, _, adaptive = report.rows
    assert small.training_bytes
    assert reference.training_bytes
    assert small.training_bytes < reference.training_bytes
    assert small.detector_bytes
    assert reference.detector_bytes
    assert small.detector_bytes < reference.detector_bytes
    assert adaptive.training_bytes
    assert adaptive.training_bytes < reference.training_bytes
    assert adaptive.layouts_evaluated == adaptive.strict_fits == reference.layouts_evaluated
    assert adaptive.tail_coverage is not None
    assert reference.tail_coverage is not None
    assert adaptive.tail_coverage > reference.tail_coverage
