from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from fedcueguard.config import study_config
from fedcueguard.experiment.adaptive.programs import ProgramContext
from fedcueguard.experiment.replay.cohort import ReplayInputs, TransferCohort
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.protocol.detector import Detector, detector_scores
from fedcueguard.types import (
    BaselineMethod,
    BoolVector,
    DataIntegrityError,
    FloatVector,
    IntVector,
    ItemCount,
    PaperLabel,
    ProgramMethod,
    ScoreValue,
    TrafficFamily,
    TransferGroup,
)

if TYPE_CHECKING:
    from _csv import Writer


@dataclass(frozen=True, slots=True)
class FrozenFit:
    key: PaperLabel
    method: ProgramMethod | BaselineMethod
    threshold: ScoreValue


@dataclass(frozen=True, slots=True)
class ScoredRuns:
    scores: FloatVector
    lengths: IntVector
    families: NDArray[np.str_]
    group: TransferGroup


def _report(writer: Writer, fit: FrozenFit, runs: ScoredRuns, mask: BoolVector) -> None:
    moving = prefix_running_mean(runs.scores, runs.lengths, ItemCount(0))
    hits: IntVector = np.add.reduceat(
        moving > fit.threshold, np.cumsum(runs.lengths) - runs.lengths
    )
    benign = np.equal(runs.families, TrafficFamily.BENIGN)
    pos = ~benign & mask
    neg = benign & mask
    tail = pos & np.not_equal(runs.families, study_config().generalization.source_family)
    writer.writerow(
        [
            fit.key,
            fit.method,
            runs.group,
            fit.threshold,
            pos.sum(),
            neg.sum(),
            tail.sum(),
            np.sum(hits[pos] > 0),
            np.sum(hits[neg] > 0),
            np.sum(hits[tail] > 0),
            np.mean(hits[pos] / runs.lengths[pos]) if pos.any() else "",
        ]
    )


def transfer_scores(
    writer: Writer, fit: FrozenFit, cohort: TransferCohort, scores: FloatVector
) -> None:
    for group, mask in (
        (TransferGroup.ALL, np.ones(len(cohort.lengths), dtype=np.bool_)),
        (TransferGroup.DISTANT, cohort.distant),
    ):
        _report(writer, fit, ScoredRuns(scores, cohort.lengths, cohort.families, group), mask)


@dataclass(frozen=True, slots=True)
class FrozenDetector:
    fit: FrozenFit
    detector: Detector


def score_detector(
    writer: Writer, model: FrozenDetector, setup: ProgramContext, data: ReplayInputs
) -> None:
    ctx = setup.context
    extra = data.extra[ctx.rotation.recipient]
    transfer_scores(writer, model.fit, extra, detector_scores(model.detector, extra.windows))
    lengths = ctx.held.lengths
    starts: IntVector = np.cumsum(lengths) - lengths
    order: IntVector = np.concatenate(
        [
            np.argsort(data.positions[name]) + start
            for name, start in zip(setup.cohort.names, starts.flat, strict=True)
        ]
    )
    total = lengths.sum().item()
    raw = detector_scores(model.detector, ctx.held.windows[:total])
    families = np.asarray(setup.cohort.families, dtype=np.str_)
    mask = np.ones(len(lengths), dtype=np.bool_)
    _report(writer, model.fit, ScoredRuns(raw[order], lengths, families, TransferGroup.FILE), mask)
    first = np.vstack([data.first[name] for name in setup.cohort.names]).astype(np.float64)
    if len(first) != total:
        raise DataIntegrityError(f"Unexpected first-window count for {model.fit.key}")
    scores = detector_scores(model.detector, first)
    _report(writer, model.fit, ScoredRuns(scores, lengths, families, TransferGroup.FIRST), mask)
