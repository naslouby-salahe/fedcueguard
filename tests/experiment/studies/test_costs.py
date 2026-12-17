import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.evaluation.studies.costs import CostReport
from fedcueguard.paths import compact_report_path, cost_report_path
from fedcueguard.types import LogEvent
from tests.support.tables import write_signed_tables


def test_every_layout_of_every_supported_rotation_is_costed_and_sizes_match_the_compact_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    assert CliRunner().invoke(app, ["compact"]).exit_code == 0
    run = CliRunner().invoke(app, ["costs"])
    assert run.exit_code == 0, run.output
    assert LogEvent.COSTS_MEASURED in run.output
    report = load_config(cost_report_path(), CostReport)
    compact = load_config(compact_report_path(), CompactReport)
    rules = study_config().compact
    supported = [result for result in report.results if result.supported]
    assert report.supported_fits == len(supported)
    for result in supported:
        assert len(result.layouts) == rules.layouts
        assert result.protocol_seconds > 0
        for layout in result.layouts:
            assert layout.detector_bytes > 0
            assert layout.decoded_bytes > 0
            assert layout.upload_bytes > 0
            assert layout.mask_bytes == 9
            assert layout.donor_bytes > 0
            assert (
                layout.training_bytes
                == layout.mask_bytes + layout.donor_bytes + layout.upload_bytes
            )
            assert layout.window_microseconds > 0
            assert layout.fit_seconds > 0
    released = next(item for item in compact.variants if item.variant == rules.released)
    assert report.detector_bytes.smallest == released.size.smallest
    assert report.detector_bytes.median == released.size.median
    assert report.detector_bytes.largest == released.size.largest
    assert report.upload_bytes.mean == pytest.approx(released.size.mean_upload)
    for spread in (
        report.detector_bytes,
        report.upload_bytes,
        report.decoded_bytes,
        report.window_microseconds,
        report.fit_seconds,
        report.protocol_seconds,
    ):
        assert spread.smallest <= spread.median <= spread.largest
        assert spread.smallest <= spread.mean <= spread.largest
    assert report.peak_memory > 0
