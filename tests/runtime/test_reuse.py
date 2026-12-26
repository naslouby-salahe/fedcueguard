from functools import partial
from pathlib import Path

import numpy as np
import pytest
from structlog.testing import capture_logs
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.paths import screen_report_path
from fedcueguard.runtime.reuse import code_fingerprint, reuse, reuse_array
from fedcueguard.types import (
    CachedStage,
    FloatMatrix,
    FrozenRecord,
    ItemCount,
    LogEvent,
    SciencePackage,
)
from tests.support.tables import settings, with_rules, write_reproducible_tables, write_tables
from tests.support.workspace import runtime_text, write_runtime_config


class _Inputs(FrozenRecord):
    size: ItemCount


class _Answer(FrozenRecord):
    size: ItemCount
    doubled: ItemCount


def _double(calls: list[ItemCount], size: ItemCount) -> _Answer:
    calls.append(size)
    return _Answer(size=size, doubled=ItemCount(2 * size))


def _ask(calls: list[ItemCount], size: int) -> _Answer:
    inputs = _Inputs(size=ItemCount(size))
    return reuse(CachedStage.SPLITS, inputs, _Answer, partial(_double, calls, inputs.size))


def test_the_same_inputs_are_computed_once() -> None:
    calls: list[ItemCount] = []
    with capture_logs() as logs:
        first = _ask(calls, 3)
        second = _ask(calls, 3)
    assert second == first
    assert calls == [3]
    assert LogEvent.RESULT_REUSED in [entry["event"] for entry in logs]


def test_different_inputs_are_computed_again() -> None:
    calls: list[ItemCount] = []
    assert (_ask(calls, 3).doubled, _ask(calls, 4).doubled) == (6, 8)
    assert calls == [3, 4]


def test_a_damaged_cache_entry_is_reported_and_rebuilt() -> None:
    calls: list[ItemCount] = []
    _ = _ask(calls, 3)
    (entry,) = Path("outputs/cache").rglob("*.json")
    _ = entry.write_text("{", encoding="utf-8")
    with capture_logs() as logs:
        assert _ask(calls, 3).doubled == 6
    assert calls == [3, 3]
    assert LogEvent.RESULT_UNREADABLE in [item["event"] for item in logs]


def _fake_package(root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (root / "core").mkdir(parents=True)
    _ = (root / "types.py").write_text("", encoding="utf-8")
    source = root / "core" / "maths.py"
    _ = source.write_text("one", encoding="utf-8")

    def fake_root() -> Path:
        return root

    monkeypatch.setattr("fedcueguard.paths.package_root", fake_root)
    return source


def test_hashed_code_changes_the_key_when_it_is_edited(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_runtime_config(runtime_text({"hash_code": True}))
    source = _fake_package(tmp_path / "package", monkeypatch)
    before = code_fingerprint((SciencePackage.CORE,))
    assert before is not None
    assert code_fingerprint((SciencePackage.CORE,)) == before
    _ = source.write_text("two", encoding="utf-8")
    assert code_fingerprint((SciencePackage.CORE,)) != before


def test_the_real_packages_can_be_hashed() -> None:
    write_runtime_config(runtime_text({"hash_code": True}))
    assert code_fingerprint(tuple(SciencePackage)) != code_fingerprint((SciencePackage.CORE,))


def test_development_runs_do_not_hash_the_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = _fake_package(tmp_path / "package", monkeypatch)
    assert code_fingerprint((SciencePackage.CORE,)) is None


def _reused_stages(output: str) -> set[CachedStage]:
    lines = [line for line in output.splitlines() if LogEvent.RESULT_REUSED in line]
    return {stage for stage in CachedStage if any(f'"{stage}"' in line for line in lines)}


def test_a_second_run_reuses_results_and_a_rule_change_redoes_only_what_it_affects() -> None:
    programs, manifests = write_reproducible_tables()
    first = CliRunner().invoke(app, ["screen"])
    report = screen_report_path().read_bytes()
    second = CliRunner().invoke(app, ["screen"])
    assert (first.exit_code, second.exit_code) == (0, 0), second.output
    assert _reused_stages(first.output) == set()
    assert _reused_stages(second.output) == {CachedStage.SPLITS, CachedStage.SENDERS}
    assert screen_report_path().read_bytes() == report
    document = settings(programs, manifests)
    write_tables(programs, with_rules(document, "sender", {"passing_rows": 24}))
    third = CliRunner().invoke(app, ["screen"])
    assert _reused_stages(third.output) == {CachedStage.SPLITS}


def _grid(calls: list[ItemCount], size: ItemCount) -> FloatMatrix:
    calls.append(size)
    return np.arange(2 * size, dtype=np.float64).reshape(2, -1)


def _ask_array(calls: list[ItemCount], size: ItemCount) -> FloatMatrix:
    inputs = _Inputs(size=size)
    return reuse_array(CachedStage.FITS, inputs, partial(_grid, calls, size))


def test_an_array_result_is_computed_once_and_rebuilt_if_damaged() -> None:
    calls: list[ItemCount] = []
    first = _ask_array(calls, ItemCount(3))
    assert np.array_equal(_ask_array(calls, ItemCount(3)), first)
    assert calls == [3]
    (entry,) = Path("outputs/cache/fits").glob("*.npy")
    _ = entry.write_bytes(b"damaged")
    with capture_logs() as logs:
        assert np.array_equal(_ask_array(calls, ItemCount(3)), first)
    assert calls == [3, 3]
    assert LogEvent.RESULT_UNREADABLE in [entry["event"] for entry in logs]


def test_each_cli_invocation_binds_cache_entries_to_the_complete_source_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = write_reproducible_tables()
    write_runtime_config(runtime_text({"hash_code": True}))
    root = tmp_path / "package"
    _ = _fake_package(root, monkeypatch)
    nested = root / "experiment" / "studies" / "sources"
    nested.mkdir(parents=True)
    runner = CliRunner()
    first = runner.invoke(app, ["screen"])
    assert first.exit_code == 0
    assert _reused_stages(runner.invoke(app, ["screen"]).output) == {
        CachedStage.SPLITS,
        CachedStage.SENDERS,
    }
    _ = (nested / "study.py").write_text("changed")
    revised = runner.invoke(app, ["screen"])
    assert revised.exit_code == 0
    assert not _reused_stages(revised.output)
