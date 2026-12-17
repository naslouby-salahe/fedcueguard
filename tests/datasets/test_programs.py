from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from fedcueguard.config import (
    RuntimeSettings,
    StudyConfig,
    load_config,
    runtime_config_path,
    runtime_settings,
    study_config,
    study_config_path,
)
from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.paths import development_file, prepared_file
from fedcueguard.types import (
    ConfigurationError,
    DataIntegrityError,
    DatasetName,
    FileName,
    PreparedTable,
)
from tests.architecture.source_index import REPOSITORY_ROOT
from tests.support.tables import (
    DATASET,
    population,
    prepared_path,
    settings,
    source_path,
    unknown_manifests,
    with_rules,
    write_tables,
)
from tests.support.workspace import RUNTIME, reload_configuration, write_runtime_config


def _use_dataset(name: str) -> None:
    study = study_config_path().read_text(encoding="utf-8")
    _ = study_config_path().write_text(
        study.replace(f"dataset: {DATASET}", f"dataset: {name}"), encoding="utf-8"
    )
    reload_configuration()


def _verify() -> None:
    _ = verify_development_data()


def test_files_matching_their_digests_are_accepted() -> None:
    _verify()


@pytest.mark.parametrize("table", list(PreparedTable))
def test_changed_bytes_in_any_loaded_table_are_rejected(table: PreparedTable) -> None:
    _ = prepared_path(table).write_bytes(b"changed")
    with pytest.raises(DataIntegrityError, match="Digest mismatch"):
        _verify()


def test_absent_file_is_rejected() -> None:
    prepared_path(PreparedTable.HASHES).unlink()
    with pytest.raises(DataIntegrityError, match="fedcueguard prepare"):
        _verify()


@pytest.mark.parametrize("dataset", ["../elsewhere", "a/b", ".."])
def test_prepared_tables_cannot_leave_their_directory(dataset: str) -> None:
    _use_dataset(dataset)
    with pytest.raises(DataIntegrityError, match="Refused"):
        _ = prepared_file(PreparedTable.HASHES)


@pytest.mark.parametrize(
    "name",
    [
        "sealed_windows.npz",
        "Sealed_windows.npz",
        "../sealed_windows.npz",
        "x/../sealed_windows.npz",
        "a/b.npz",
        "..",
        "/etc/hosts",
    ],
)
def test_sealed_or_escaping_file_names_are_refused(name: str) -> None:
    with pytest.raises(DataIntegrityError, match="Refused"):
        development_file(FileName(name))


def test_a_link_to_a_sealed_file_is_refused_like_the_file_itself() -> None:
    sealed = source_path("sealed_windows.npz")
    _ = sealed.write_bytes(b"reserved")
    source_path("dev_link.npz").symlink_to(sealed.resolve())
    with pytest.raises(DataIntegrityError, match="Refused"):
        development_file(FileName("dev_link.npz"))


@pytest.mark.parametrize("dataset", ["../elsewhere", "a/b", ".."])
def test_dataset_names_cannot_leave_the_raw_data_directory(dataset: str) -> None:
    _use_dataset(dataset)
    with pytest.raises(DataIntegrityError, match="Refused"):
        development_file(FileName("dev.npz"))


def test_valid_configuration_loads_as_a_frozen_record() -> None:
    config = study_config()
    assert config.dataset == DATASET
    with pytest.raises(ValidationError):
        config.dataset = DatasetName("other")


@pytest.mark.parametrize(
    "text", ["dataset: sample\n", "dataset: sample\nextra: 1\n", "tables: {}\n", ": :\n"]
)
def test_incomplete_unknown_or_unparsable_configuration_is_rejected(text: str) -> None:
    study_config_path().write_text(text, encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_config(study_config_path(), StudyConfig)


def test_missing_configuration_is_rejected() -> None:
    study_config_path().unlink()
    with pytest.raises(ConfigurationError):
        load_config(study_config_path(), StudyConfig)


@pytest.mark.parametrize(
    ("valid", "broken"),
    [
        ("workers: 4", "workers: 0"),
        ("report_every_seconds: 3600", "report_every_seconds: 0"),
        ("calls_logged_in_full: 20\n", ""),
        ("hash_code: false", "hash_code: 2"),
        ("hash_code: false", "hash_code: false\nextra: 1"),
    ],
)
def test_unusable_runtime_settings_are_rejected(valid: str, broken: str) -> None:
    assert valid in RUNTIME
    write_runtime_config(RUNTIME.replace(valid, broken))
    with pytest.raises(ConfigurationError):
        runtime_settings()


@pytest.mark.parametrize(
    ("path", "model"),
    [(study_config_path(), StudyConfig), (runtime_config_path(), RuntimeSettings)],
)
def test_the_committed_configuration_files_are_valid(
    path: Path, model: type[StudyConfig | RuntimeSettings]
) -> None:
    assert load_config(REPOSITORY_ROOT / path, model)


@pytest.mark.parametrize("manifests", [{41: {}}, {41: {"arm": "0" * 64}}])
def test_a_study_that_leaves_out_a_recipient_is_refused(
    manifests: dict[int, dict[str, str]],
) -> None:
    programs = population()
    write_tables(programs, settings(programs, manifests))
    with pytest.raises(ConfigurationError, match="expected_manifests"):
        _ = study_config()


@pytest.mark.parametrize("side", ["sender", "receiver"])
@pytest.mark.parametrize("limit", [1000, 5000])
def test_a_pass_limit_that_every_result_would_meet_is_refused(side: str, limit: int) -> None:
    programs = population()
    document = settings(programs, unknown_manifests())
    write_tables(programs, with_rules(document, side, {"passing_rows": limit}))
    with pytest.raises(ConfigurationError, match="passing_rows"):
        _ = study_config()


def test_panels_hold_each_programs_own_windows_in_the_order_asked() -> None:
    panels = load_programs().panels_of(np.array([3, 0], dtype=np.intp))
    assert panels.lengths.tolist() == [2, 2]
    assert panels.windows[:, 0].tolist() == [6, 7, 0, 1]


@pytest.mark.parametrize(
    ("section", "changes"),
    [
        ("compact", {"level_bits": 1}),
        ("compact", {"level_bits": 9}),
        ("split", {"adaptation_below": 0.4}),
        ("matched", {"adapted": ["peer"]}),
        ("matched", {"adapted": ["hybrid"], "rules": ["rank"]}),
        ("uncertainty", {"draws": 0}),
        ("uncertainty", {"lower": 0.99}),
        ("evaluation", {"false_alert_rate": 1}),
        ("calibration", {"alert_rate": 0}),
        ("calibration", {"excess_probability": 1}),
        ("calibration", {"aci_min_rate": 0.5}),
        ("privacy", {"delta": 1.5}),
        ("faults", {"corrupted": [4]}),
        ("faults", {"repetitions": 0}),
        ("enrichment", {"positives": [10]}),
        ("enrichment", {"repetitions": 0}),
    ],
)
def test_infeasible_scientific_settings_are_refused_before_training(
    section: str, changes: dict[str, object]
) -> None:
    programs = population()
    document = with_rules(settings(programs, unknown_manifests()), section, changes)
    write_tables(programs, document)
    with pytest.raises(ConfigurationError, match=section):
        _ = study_config()
