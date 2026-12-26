from dataclasses import replace

import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.datasets.programs import Programs, assemble, load_programs
from fedcueguard.datasets.splits import (
    build_components,
    deduplicate_runs,
    manifest_digest,
    split_programs,
)
from fedcueguard.paths import split_report_path
from fedcueguard.types import (
    Architecture,
    ConfigurationError,
    DataIntegrityError,
    PreparedTable,
    Rotation,
    Seed,
    SplitRole,
)
from tests.support.tables import (
    Program,
    altered,
    population,
    settings,
    unknown_manifests,
    with_rules,
    write_tables,
)


def _load(programs: list[Program], changes: dict[str, object] | None = None) -> Programs:
    write_tables(programs, settings(programs, unknown_manifests(), changes))
    return load_programs()


def test_programs_come_back_in_hash_order_whatever_the_file_order() -> None:
    programs = _load(list(reversed(population())))
    assert list(programs.hashes) == sorted(programs.hashes)


@pytest.mark.parametrize(
    ("programs", "message"),
    [
        (altered(population(), population()[1].name), "duplicate"),
        (altered(population(), "0" * 32 + "f"), "reserved"),
        ([replace(population()[0], traffic=float("nan")), *population()[1:]], "finite"),
    ],
)
def test_data_that_breaks_the_contract_is_refused(programs: list[Program], message: str) -> None:
    with pytest.raises(DataIntegrityError, match=message):
        _ = _load(programs)


def test_programs_with_the_same_behaviour_form_one_component() -> None:
    programs = _load(population())
    groups = build_components(programs)
    assert sorted(len(group) for group in groups) == [2] * 20


@pytest.mark.parametrize("recipient", list(Architecture))
def test_a_split_never_leaks_between_roles(recipient: Architecture) -> None:
    programs = _load(population())
    groups = build_components(programs)
    manifest = split_programs(programs, groups, Rotation(seed=Seed(41), recipient=recipient))
    chosen = [name for names in manifest.roles.values() for name in names]
    group_of = {programs.hashes[index]: number for number, g in enumerate(groups) for index in g}
    assert len({group_of[name] for name in chosen}) == len(chosen)
    assert recipient not in manifest.roles
    assert set(manifest.roles[SplitRole.CALIBRATION]) <= programs.benign
    assert all(list(names) == sorted(names) for names in manifest.roles.values())


def test_the_splits_command_stops_on_a_digest_that_does_not_match() -> None:
    write_tables(population(), settings(population(), unknown_manifests()))
    result = CliRunner().invoke(app, ["splits"])
    assert isinstance(result.exception, DataIntegrityError)
    assert not split_report_path().exists()


def test_the_splits_command_writes_the_verified_manifests() -> None:
    programs = _load(population())
    groups = build_components(programs)
    expected = {
        41: {
            str(recipient): manifest_digest(
                split_programs(programs, groups, Rotation(seed=Seed(41), recipient=recipient))
            )
            for recipient in Architecture
        }
    }
    write_tables(population(), settings(population(), expected))
    result = CliRunner().invoke(app, ["splits"])
    assert result.exit_code == 0, result.output
    assert split_report_path().is_file()


def test_a_cue_column_outside_the_window_table_is_refused() -> None:
    programs = population()
    document = settings(programs, unknown_manifests())
    write_tables(programs, with_rules(document, "cue", {"column": 7}))
    with pytest.raises(DataIntegrityError, match="cue column"):
        _ = load_programs()


def test_a_study_that_expects_no_splits_is_refused() -> None:
    programs = population()
    write_tables(programs, settings(programs, {}))
    with pytest.raises(ConfigurationError, match="expected_manifests"):
        _ = load_programs()


def test_behaviour_seen_only_at_the_recipient_never_becomes_training_data() -> None:
    lonely = [replace(item, arch=Architecture.ARM) for item in population()]
    programs = _load(lonely)
    groups = build_components(programs)
    rotation = Rotation(seed=Seed(41), recipient=Architecture.ARM)
    manifest = split_programs(programs, groups, rotation)
    assert not any(manifest.roles[site] for site in Architecture if site in manifest.roles)
    assert manifest.roles[SplitRole.TEST]


def _at_angles(degrees: list[int]) -> Programs:
    radians = np.radians(degrees)
    count = len(degrees)
    return assemble(
        {
            PreparedTable.HASHES: np.array([f"{index:032x}0" for index in range(count)]),
            PreparedTable.ARCHITECTURES: np.array([Architecture.ARM] * count),
            PreparedTable.FAMILIES: np.array(["Benign"] * count),
            PreparedTable.TRAFFIC: np.expm1(3 * np.cos(radians)).reshape(-1, 1),
            PreparedTable.SYSCALLS: np.expm1(3 * np.sin(radians)).reshape(-1, 1),
            PreparedTable.WINDOWS: np.zeros((count, 1), dtype=np.float32),
            PreparedTable.PANEL_LENGTHS: np.ones(count, dtype=np.int64),
        }
    )


def test_a_chain_of_near_duplicates_is_one_component_in_first_member_order() -> None:
    programs = _at_angles([30, 0, 90, 48, 12, 54, 6, 36, 18, 42, 24, 84])
    assert build_components(programs) == ((0, 1, 3, 4, 5, 6, 7, 8, 9, 10), (2, 11))


def test_deduplicate_runs_keeps_first_representative_per_component() -> None:
    programs = _at_angles([30, 0, 90, 48, 12, 54, 6, 36, 18, 42, 24, 84])
    kept = deduplicate_runs(programs, programs.hashes)
    assert kept == (programs.hashes[0], programs.hashes[2])
    distinct = deduplicate_runs(programs, (programs.hashes[0], programs.hashes[2]))
    assert distinct == (programs.hashes[0], programs.hashes[2])
