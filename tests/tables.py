import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from typing import cast

import numpy as np
import yaml

from fedcueguard.paths import data_config_path, design_config_path, development_file
from fedcueguard.types import Architecture, DatasetName, FileName
from tests.workspace import reload_configuration

DATASET = DatasetName("sample")
PROGRAMS = FileName("programs.npz")
WINDOWS = FileName("windows.npz")
PER_PROGRAM = 2


@dataclass(frozen=True, slots=True)
class Program:
    name: str
    arch: Architecture
    family: str
    profile: int
    traffic: float = 1.0


def population(count: int = 40) -> list[Program]:
    architectures = list(Architecture)
    return [
        Program(
            name=f"{index:032x}0",
            arch=architectures[index % len(architectures)],
            family="Benign" if index % 3 else "Mirai",
            profile=index // 2,
        )
        for index in range(count)
    ]


def altered(programs: list[Program], name: str) -> list[Program]:
    return [replace(programs[0], name=name), *programs[1:]]


def _digest(array: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def _arrays(programs: list[Program]) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
    profiles = np.eye(1 + max(item.profile for item in programs))
    table = {
        "md5": np.array([item.name for item in programs]),
        "arch": np.array([item.arch for item in programs]),
        "family": np.array([item.family for item in programs]),
        "X": np.array([[item.traffic] for item in programs]),
        "Hs": np.array([profiles[item.profile] * 1000 for item in programs]),
    }
    owners = np.repeat(np.arange(len(programs)), PER_PROGRAM + 1)
    windows = {
        "W": np.arange(len(programs) * PER_PROGRAM, dtype=np.float32).reshape(-1, 1),
        "who": np.repeat(np.arange(len(programs)), PER_PROGRAM),
        "length": np.bincount(owners),
    }
    return table, windows


def contract(programs: list[Program]) -> dict[str, object]:
    table, windows = _arrays(programs)
    order = np.argsort(table["md5"])
    rank = np.argsort(order)
    ordered = windows["W"][np.argsort(rank[windows["who"]], kind="stable")]
    return {
        "programs": len(programs),
        "benign_programs": sum(item.family == "Benign" for item in programs),
        "windows_per_program": PER_PROGRAM,
        "panel_lengths_sha256": _digest(np.full(len(programs), PER_PROGRAM, dtype="<i8")),
        "windows_sha256": _digest(ordered.astype("<f4")),
        "syscall_totals_sha256": _digest(table["Hs"][order].astype("<f8")),
    }


def write_tables(
    programs: list[Program], settings: dict[str, object], window_value: float | None = None
) -> None:
    table, windows = _arrays(programs)
    if window_value is not None:
        windows["W"][0] = window_value
    files = {PROGRAMS: table, WINDOWS: windows}
    for name, arrays in files.items():
        target = development_file(DATASET, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        cast("Callable[..., None]", np.savez)(target, **arrays)
    entries = [{"name": name, "sha256": _digest_file(name)} for name in files]
    data_config_path().write_text(
        yaml.safe_dump({"dataset": DATASET, "development_files": entries}), encoding="utf-8"
    )
    design_config_path().write_text(yaml.safe_dump(settings), encoding="utf-8")
    reload_configuration()


def _digest_file(name: FileName) -> str:
    return hashlib.sha256(development_file(DATASET, name).read_bytes()).hexdigest()


def settings(
    programs: list[Program],
    manifests: Mapping[int, Mapping[str, str]],
    changes: Mapping[str, object] | None = None,
) -> dict[str, object]:
    return {
        "program_table": str(PROGRAMS),
        "window_table": str(WINDOWS),
        "contract": {**contract(programs), **(changes or {})},
        "sender": {
            "cue_column": 0,
            "permutations": 1000,
            "passing_rows": 25,
            "stream": 822,
            "tie_tolerance": 1e-12,
            "spread_floor": 1e-14,
        },
        "split": {
            "similarity": 0.99,
            "norm_floor": 1e-12,
            "block_rows": 7,
            "training_below": 0.5,
            "adaptation_below": 0.65,
            "calibration_below": 0.8,
        },
        "expected_manifests": manifests,
    }


def unknown_manifests() -> dict[int, dict[str, str]]:
    return {41: {str(recipient): "0" * 64 for recipient in Architecture}}
