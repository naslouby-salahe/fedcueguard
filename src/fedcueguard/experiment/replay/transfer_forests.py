from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from fedcueguard.config import replay_config, study_config
from fedcueguard.experiment.adaptive.comparison import Job, TrainingBatch, statistics
from fedcueguard.experiment.replay.cohort import TransferCohort
from fedcueguard.experiment.replay.transfer_metrics import FrozenFit, transfer_scores
from fedcueguard.experiment.support import measure
from fedcueguard.learning.baselines.forest import local_forests
from fedcueguard.learning.baselines.neural import features
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    DataIntegrityError,
    IntVector,
    ItemCount,
    OperatingPoint,
    PaperLabel,
    Seed,
)

if TYPE_CHECKING:
    from _csv import Writer


@dataclass(frozen=True, slots=True)
class ForestRun:
    job: Job
    batch: TrainingBatch


@step
def full_forest(writer: Writer, fit: FrozenFit, run: ForestRun, extra: TransferCohort) -> None:
    setup = run.job.setup
    held = setup.context.held
    seed = Seed(study_config().baselines.seed + setup.index)
    pred = local_forests(
        run.batch.samples, features(np.vstack([held.windows, extra.windows])), seed
    )
    check = prefix_running_mean(
        pred.scores[: len(held.windows)],
        np.concatenate([held.lengths, held.calibration]),
        ItemCount(0),
    )
    _, cuts = measure(held, check)
    threshold = cuts[OperatingPoint.POPULATION_TAIL]
    if threshold is None or not math.isclose(
        threshold, fit.threshold, rel_tol=replay_config().tolerance
    ):
        raise DataIntegrityError(f"Forest threshold mismatch for {fit.key}")
    transfer_scores(writer, fit, extra, pred.scores[len(held.windows) :])


@step
def small_forests(writer: Writer, key: PaperLabel, run: ForestRun) -> None:
    setup = run.job.setup
    held = setup.context.held
    seed = Seed(study_config().baselines.seed + setup.index)
    lengths = held.lengths
    starts: IntVector = np.cumsum(lengths) - lengths
    test = features(held.windows)
    for size in replay_config().forest_sizes:
        pred = local_forests(run.batch.samples, test, seed, size)
        metrics = statistics(run.job, pred)
        moving = prefix_running_mean(pred.scores[: lengths.sum().item()], lengths, ItemCount(0))
        hits = np.maximum.reduceat(moving, starts) > metrics.threshold
        writer.writerow(
            [
                key,
                run.job.case,
                size.trees,
                size.depth,
                pred.release,
                metrics.coverage,
                metrics.fpr,
                hits[~held.benign].sum(),
                hits[held.benign].sum(),
                metrics.threshold,
            ]
        )
