import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.partition import program_means, signed_log, signed_log_windows
from fedcueguard.runtime.logs import step
from fedcueguard.types import FloatMatrix, FloatVector, IntVector, ItemCount, Panels, StepSize


@dataclass(frozen=True, slots=True)
class DesignMap:
    mean: FloatVector
    deviation: FloatVector
    projection: FloatMatrix
    phase: FloatVector


@dataclass(frozen=True, slots=True)
class Equations:
    gram: FloatMatrix
    rhs: FloatMatrix


@dataclass(frozen=True, slots=True)
class Fleet:
    grams: FloatMatrix
    rhs: FloatMatrix
    weights: FloatVector


@step
def fit_design(panels: Sequence[Panels]) -> DesignMap:
    rules = study_config().matched
    logged = [signed_log(panel) for panel in panels]
    mean = np.mean([program_means(item).mean(axis=0) for item in logged], axis=0)
    spread = np.mean(
        [
            program_means(Panels((item.windows - mean) ** 2, item.lengths)).mean(axis=0)
            for item in logged
        ],
        axis=0,
    )
    columns = len(panels[0].windows.T)
    generator = np.random.default_rng(rules.map_seed)
    scales = np.repeat(
        [block.scale for block in rules.blocks], [block.count for block in rules.blocks]
    )
    draw = generator.normal(size=(rules.cosines, columns))
    return DesignMap(
        mean=np.asarray(mean, dtype=np.float64),
        deviation=np.maximum(np.sqrt(spread), rules.deviation_floor),
        projection=draw * scales[:, np.newaxis] / math.sqrt(columns),
        phase=generator.uniform(0, 2 * np.pi, rules.cosines),
    )


def design_matrix(design: DesignMap, windows: FloatMatrix) -> FloatMatrix:
    clip = study_config().matched.clip
    z = np.clip((signed_log_windows(windows) - design.mean) / design.deviation, -clip, clip)
    root = math.sqrt(len(windows.T))
    angles = np.asarray(z @ design.projection.T + design.phase, dtype=np.float64)
    cosines = np.cos(angles) / math.sqrt(len(design.phase) / 2)
    return np.column_stack([z / root, (windows > 0) / root, cosines, np.ones(len(z))])


def site_equations(rows: FloatMatrix, lengths: IntVector, targets: FloatMatrix) -> Equations:
    weights = np.repeat(1 / (lengths * len(lengths)), lengths)[:, np.newaxis]
    repeated = np.repeat(targets, lengths, axis=0)
    return Equations(rows.T @ (rows * weights), rows.T @ (repeated * weights))


def build_fleet(equations: Sequence[Equations], runs: Sequence[ItemCount]) -> Fleet:
    grams = np.stack([item.gram for item in equations])
    regular = study_config().matched.ridge * np.eye(len(grams.T))
    return Fleet(
        grams=grams + regular,
        rhs=np.stack([item.rhs for item in equations]),
        weights=np.asarray(runs, dtype=np.float64) / sum(runs),
    )


def shared_exact(fleet: Fleet) -> FloatMatrix:
    gram = np.asarray(np.average(fleet.grams, axis=0, weights=fleet.weights), dtype=np.float64)
    rhs = np.asarray(np.average(fleet.rhs, axis=0, weights=fleet.weights), dtype=np.float64)
    return np.asarray(np.linalg.solve(gram, rhs), dtype=np.float64)


def local_exact(fleet: Fleet) -> FloatMatrix:
    return np.asarray(np.linalg.solve(fleet.grams, fleet.rhs), dtype=np.float64)


def personalized(fleet: Fleet, reference: FloatMatrix) -> FloatMatrix:
    penalty = study_config().matched.personal
    regular = fleet.grams + penalty * np.eye(len(reference))
    return np.asarray(np.linalg.solve(regular, fleet.rhs + penalty * reference), dtype=np.float64)


def local_step(fleet: Fleet, models: FloatMatrix, rate: StepSize) -> FloatMatrix:
    return np.asarray(models - rate * (fleet.grams @ models - fleet.rhs), dtype=np.float64)


@step
def federated_average(fleet: Fleet) -> FloatMatrix:
    rules = study_config().matched
    rate = StepSize(1 / np.linalg.eigvalsh(fleet.grams)[:, -1].max())
    state = np.zeros(fleet.rhs.shape[1:])
    for _ in range(rules.rounds):
        models = state[np.newaxis]
        for _ in range(rules.local_steps):
            models = local_step(fleet, models, rate)
        state = np.asarray(np.average(models, axis=0, weights=fleet.weights), dtype=np.float64)
    return state
