import hashlib
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast

import numpy as np
import pytest
import yaml

from fedcueguard.config import study_config_path
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import build_components, manifest_digest, split_programs
from fedcueguard.types import (
    Architecture,
    DatasetName,
    FileName,
    FloatVector,
    PreparedTable,
    Rotation,
    Seed,
)
from tests.support.workspace import reload_configuration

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


def source_path(name: str) -> Path:
    return Path("data") / "raw" / DATASET / name


def prepared_path(table: PreparedTable) -> Path:
    return Path("data") / "prepared" / DATASET / table


def z_scores(values: FloatVector) -> FloatVector:
    centred = values - np.mean(values, dtype=np.float64)
    return centred / np.std(values, dtype=np.float64)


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


def program_arrays(programs: list[Program]) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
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
    table, windows = program_arrays(programs)
    order = np.argsort(table["md5"])
    rank = np.argsort(order)
    ordered = windows["W"][np.argsort(rank[windows["who"]], kind="stable")]
    return {
        "programs": len(programs),
        "traffic_batch": 500000,
        "host_batch": 1000000,
        "sampling_seed": 0,
        "benign_programs": sum(item.family == "Benign" for item in programs),
        "windows_per_program": PER_PROGRAM,
        "panel_lengths_sha256": _digest(np.full(len(programs), PER_PROGRAM, dtype="<i8")),
        "windows_sha256": _digest(ordered.astype("<f4")),
        "syscall_totals_sha256": _digest(table["Hs"][order].astype("<f8")),
        "network_columns": ["cue"],
    }


type Arrays = dict[str, np.ndarray]


def _sorted_copies(table: Arrays, windows: Arrays) -> dict[PreparedTable, np.ndarray]:
    order = np.argsort(table["md5"])
    rank = np.argsort(order)
    return {
        PreparedTable.HASHES: table["md5"][order],
        PreparedTable.ARCHITECTURES: table["arch"][order],
        PreparedTable.FAMILIES: table["family"][order],
        PreparedTable.TRAFFIC: table["X"][order].astype("<f8"),
        PreparedTable.SYSCALLS: table["Hs"][order].astype("<f8"),
        PreparedTable.WINDOWS: windows["W"][np.argsort(rank[windows["who"]], kind="stable")],
        PreparedTable.PANEL_LENGTHS: np.full(len(order), PER_PROGRAM, dtype="<i8"),
        PreparedTable.SOURCE_ORDER: order.astype("<i8"),
    }


def _file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_prepared(copies: dict[PreparedTable, np.ndarray]) -> dict[str, str]:
    digests: dict[str, str] = {}
    for name, array in copies.items():
        target = prepared_path(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        np.save(target, array)
        digests[str(name)] = _file_digest(target)
    return digests


def write_tables(
    programs: list[Program],
    settings: dict[str, object],
    damage: Callable[[Arrays, Arrays], None] | None = None,
) -> None:
    table, windows = program_arrays(programs)
    if damage is not None:
        damage(table, windows)
    source: dict[str, dict[str, str]] = {}
    for role, name, arrays in [("programs", PROGRAMS, table), ("windows", WINDOWS, windows)]:
        target = source_path(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        cast("Callable[..., None]", np.savez)(target, **arrays)
        source[role] = {"name": str(name), "sha256": _file_digest(target)}
    if damage is None:
        prepared = _write_prepared(_sorted_copies(table, windows))
    else:
        prepared = {str(name): "0" * 64 for name in PreparedTable}
    tables = {"source": source, "prepared": prepared}
    study = {"dataset": str(DATASET), "tables": tables, **settings}
    study_config_path().parent.mkdir(exist_ok=True)
    study_config_path().write_text(yaml.safe_dump(study), encoding="utf-8")
    reload_configuration()


def settings(
    programs: list[Program],
    manifests: Mapping[int, Mapping[str, str]],
    changes: Mapping[str, object] | None = None,
) -> dict[str, object]:
    return {
        "contract": {**contract(programs), **(changes or {})},
        "cue": {
            "mode": "single_column",
            "column": 0,
            "columns": [0],
            "spread_floor": 1e-14,
            "deviation_floor": 0.05,
            "z_clip": 10.0,
            "robust_floor": 0.1,
            "mad_scale": 1.4826,
            "lower_quartile": 0.25,
            "upper_quartile": 0.75,
            "topk_divisor": 4,
            "min_topk": 3,
        },
        "privacy": {
            "moment_epsilon": 0.0,
            "upload_epsilon": 0.0,
            "delta": 1e-5,
            "cue_clip": 3.0,
            "host_l2_clip": 8.0,
            "denoise_uploads": 0,
            "stream": 1103,
        },
        "sender": {
            "permutations": 1000,
            "passing_rows": 25,
            "stream": 822,
            "tie_tolerance": 1e-12,
        },
        "receiver": {
            "permutations": 1000,
            "passing_rows": 50,
            "stream": 500,
            "tie_tolerance": 1e-10,
        },
        "teacher": {"fraction_bits": 24, "trim_divisor": 20},
        "forest": {
            "trees": 16,
            "leaf_windows": 2,
            "features_per_split": "sqrt",
            "seed_per_rotation": 100,
            "seed_per_recipient": 3,
        },
        "cost_repeats": 2,
        "enrichment": {"programs": 10, "stream": 921, "repetitions": 2, "positives": [2, 4]},
        "subsets": [
            {"sites": [0], "rule": "local"},
            {"sites": [1], "rule": "one"},
            {"sites": [2], "rule": "net"},
            {"sites": [1, 2], "rule": "two_sites"},
            {"sites": [1, 2], "rule": "sign"},
            {"sites": [0, 1, 2], "rule": "local"},
        ],
        "uncertainty": {
            "seed": 9317,
            "comparators": [
                "local_host_grouping",
                "largest_peer_only",
                "local_traffic_ranks",
                "traffic_summaries",
            ],
            "draws": 12,
            "lower": 0.025,
            "upper": 0.975,
        },
        "faults": {"stream": 661, "repetitions": 3, "corrupted": [1, 2, 3]},
        "baselines": {
            "trees": 2,
            "depth": 3,
            "workers": 1,
            "seed": 1701,
            "alignment_seed": 371,
            "alignment_programs": 4,
            "width": 64,
            "batch": 512,
            "rounds": 1,
            "rate": 0.003,
            "decay": 0.001,
            "proximal": 0.005,
            "temperature": 3.0,
            "cooling": 0.95,
            "cooling_rounds": 10,
            "cosine": 0.5,
            "distill": 0.2,
            "match": 0.08,
            "norm_floor": 1e-08,
            "corruption": 0.1,
        },
        "matched": {
            "rules": ["rank", "cue", "hybrid", "local", "peer", "distill"],
            "adapted": ["rank", "cue", "hybrid"],
            "map_seed": 1729,
            "cosines": 4,
            "blocks": [
                {"scale": 0.5, "count": 1},
                {"scale": 1.0, "count": 1},
                {"scale": 2.0, "count": 2},
            ],
            "deviation_floor": 0.001,
            "clip": 5.0,
            "ridge": 0.001,
            "personal": 0.01,
            "rounds": 50,
            "local_steps": 5,
        },
        "budget": {
            "leaves": 4,
            "header": 10,
            "donors": 1,
            "capped": ["local", "pair"],
            "uncapped": ["donor"],
        },
        "forest_study": {
            "rules": ["rank", "local", "intersect"],
            "poolings": ["individual", "fed", "personal", "all48"],
            "own_trees": 8,
            "other_trees": 4,
        },
        "evaluation": {
            "false_alert_rate": 0.05,
            "support_minimum": 1,
            "indicator_quantiles": [0.25, 0.5, 0.75],
            "paired_tolerance": 1e-11,
        },
        "calibration": {
            "alert_rate": 0.05,
            "excess_probability": 0.05,
            "deduplicate_components": 0,
            "pool_peer_maxima": 0,
            "aci_step": 0.0,
            "aci_window": 120,
            "aci_min_rate": 0.001,
            "aci_max_rate": 0.25,
        },
        "protocol": {"initial_planes": 4, "short_planes": 8, "refinement_limit": 20000},
        "compact": {
            "cell_bits": 6,
            "cycles": 3,
            "first_layout": 5,
            "layouts": 2,
            "seed_offset": 400,
            "layout_stride": 100,
            "cycle_stride": 1000,
            "smoothing": 0.001,
            "scale_floor": 0.001,
            "kmeans_restarts": 2,
            "level_bits": 8,
            "upload_precision": "float32",
            "local_benign_weight": 0.0,
            "teacher_folds": 4,
            "released": {"rule": "donor", "accounting": "exposure", "donors": 1},
            "variants": [
                {"rule": "donor", "accounting": "exposure", "donors": 1},
                {"rule": "local_host", "accounting": "exposure", "donors": 0},
                {"rule": "donor", "accounting": "exposure", "donors": 2},
                {"rule": "above_mean", "accounting": "exposure", "donors": 0},
                {"rule": "donor", "accounting": "window", "donors": 1},
                {"rule": "donor", "accounting": "vote", "donors": 1},
                {"rule": "two_means", "accounting": "exposure", "donors": 0},
                {"rule": "traffic_teacher", "accounting": "exposure", "donors": 0},
            ],
        },
        "edge": {
            "rotations": [
                {"seed": 41, "recipient": "mips"},
                {"seed": 41, "recipient": "mipsel"},
                {"seed": 41, "recipient": "x86"},
            ],
            "secondary_cycles": 2,
        },
        "profiles": {
            "cycles": [3, 2],
            "precisions": ["float32", "uint16", "uint8"],
            "mixtures": [1.0, 0.5, 0.0],
            "cuts": ["positive", "median", "quartiles"],
            "median_quantiles": [0.5],
            "quartile_quantiles": [0.5, 0.75],
            "small_leaves": 10,
        },
        "generalization": {
            "calibration_size": 100,
            "arm_calibration": 59,
            "benign_stream": 7023,
            "attack_stream": 7024,
            "support_stream": 3277,
            "corruption_stream": 8001,
            "flip_rates": [0.1, 0.2],
            "cluster_folds": 5,
            "partial_rates": [0.1, 0.25, 0.5],
            "dropout_rates": [0.2, 0.4, 0.6],
            "source_family": "Mirai",
        },
        "perturbations": {
            "epsilons": [16.0, 8.0, 4.0, 2.0, 1.0],
            "delta": 1.0e-5,
            "denoise": [0, 1],
        },
        "drift": {
            "sliding_windows": [60, 100],
            "decay_factors": [0.97, 0.95],
            "aci_steps": [0.02, 0.05, 0.1],
            "decay_buffer": 200,
        },
        "calibration_curve": {
            "sample_counts": [20, 30, 40, 50, 59, 80, 120, 200],
            "draws": 5,
            "seed": 4242,
        },
        "external": {
            "episode_seconds": 60,
            "command_vocab": 128,
            "windows_per_episode": 16,
            "site_count": 4,
            "block_episodes": 60,
            "guard_episodes": 2,
            "benign_cap": 20,
            "attack_cap": 15,
            "max_window_value": 1.0e12,
            "reference_cap": 10,
            "stream_window": 5,
        },
        "adaptive": {
            "max_tests": 31,
            "external_max_tests": 28,
            "max_per_column": 2,
            "stability_penalty": 0.3,
            "dev_stability_penalty": 0.0,
            "base_cycles": 2,
            "boost_cycles": 1,
            "boost_eta": 1.0,
            "dev_worst_mix": 0.25,
            "external_worst_mix": 0.35,
            "external_smoothing": 0.002,
            "local_adapt_fraction": 0.5,
            "local_adapt_weight": 0.9,
            "oof_margin": 0.05,
            "quantile_low": 0.2,
            "quantile_high": 0.9,
            "upload_precision": "uint8",
            "logit_clip": 10.0,
            "boost_floor": 0.2,
            "rate_floor": 1e-4,
            "var_floor": 1e-6,
            "tie_tolerance": 1e-9,
            "oof_low_quantile": 0.3,
            "oof_high_quantile": 0.7,
            "min_positive_samples": 10,
            "quantile_points": 5,
            "min_base_columns": 15,
            "min_adapt_runs": 80,
            "min_strict_runs": 59,
            "oof_cycles": 2,
        },
        "residual": {
            "floor": 0.1,
            "logistic_c": 0.5,
            "logistic_iterations": 500,
            "reset_k_slow": 12.0,
            "reset_alpha_fast": 1.0 / 12.0,
            "reset_up": 0.25,
            "reset_down": -0.35,
            "reset_floor": -1.0,
            "reset_horizon_cap": 128.0,
            "reset_seed_steps": 4.0,
            "reset_fast_penalty": 0.45,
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


def true_manifests(programs: list[Program]) -> dict[int, dict[str, str]]:
    write_tables(programs, settings(programs, unknown_manifests()))
    loaded = load_programs()
    groups = build_components(loaded)
    rotations = [Rotation(seed=Seed(41), recipient=recipient) for recipient in Architecture]
    return {
        41: {
            str(item.recipient): manifest_digest(split_programs(loaded, groups, item))
            for item in rotations
        }
    }


def with_rules(
    document: dict[str, object], section: str, changes: Mapping[str, object]
) -> dict[str, object]:
    rules = cast("dict[str, object]", document[section])
    return {**document, section: {**rules, **changes}}


def write_reproducible_tables() -> tuple[list[Program], dict[int, dict[str, str]]]:
    programs = population(200)
    manifests = true_manifests(programs)
    write_tables(programs, settings(programs, manifests))
    return programs, manifests


def write_signed_tables(
    monkeypatch: pytest.MonkeyPatch, rules: Mapping[str, object], count: int = 120
) -> None:
    original = program_arrays

    def signed(programs: list[Program]) -> tuple[Arrays, Arrays]:
        found, windows = original(programs)
        windows["W"] = windows["W"] - len(programs)
        return found, windows

    monkeypatch.setattr(sys.modules[__name__], "program_arrays", signed)
    programs = population(count)
    document = with_rules(settings(programs, true_manifests(programs)), "calibration", rules)
    write_tables(programs, document)
