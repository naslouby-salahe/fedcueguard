import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.paths import edge_directory
from fedcueguard.types import LogEvent, SourcePattern
from tests.support.tables import write_signed_tables


def test_edge_export_writes_binary_models_windows_and_parity_references(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    result = CliRunner().invoke(app, ["edge"])
    assert result.exit_code == 0, result.output
    assert LogEvent.EDGE_EXPORTED in result.output
    root = edge_directory()
    assert root.is_dir()
    windows = list(root.glob(SourcePattern.EDGE_WINDOWS.format(tag="*")))
    assert windows
    models = list(root.glob("compact_3c_*.bin"))
    refs = list(root.glob("compact_3c_*.ref"))
    assert len(models) == len(windows)
    assert len(refs) == len(windows)
