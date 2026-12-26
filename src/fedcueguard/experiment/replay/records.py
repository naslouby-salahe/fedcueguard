from __future__ import annotations

import csv
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from fedcueguard.datasets.programs import Programs
from fedcueguard.experiment.replay.cohort import ReplayInputs, load_replay
from fedcueguard.paths import evidence_file, performance_file
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BaselineMethod,
    ComparisonCase,
    EvidenceFile,
    FileDigest,
    FitColumn,
    FitTable,
    PaperLabel,
    ProgramCase,
    ProgramMethod,
    ProxyFault,
    ScoreValue,
    TextEncoding,
)

if TYPE_CHECKING:
    from _csv import Writer


@step
@contextmanager
def evidence_writer(root: Path, name: EvidenceFile) -> Generator[Writer]:
    path = evidence_file(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding=TextEncoding.UTF8, newline="") as stream:
        yield csv.writer(stream, lineterminator="\n")


@dataclass(frozen=True, slots=True)
class FitReference:
    case: ProgramCase
    rotation: PaperLabel
    method: ProgramMethod


@dataclass(frozen=True, slots=True)
class TransferInputs:
    data: ReplayInputs
    thresholds: dict[PaperLabel, ScoreValue]
    digests: dict[FitReference, FileDigest]


@step
def references(root: Path, programs: Programs) -> TransferInputs:
    with performance_file(root, FitTable.BASELINE_FITS).open(encoding=TextEncoding.UTF8) as base:
        thresholds = {
            PaperLabel(r[FitColumn.ROTATION]): ScoreValue(np.float64(r[FitColumn.THRESHOLD]).item())
            for r in csv.DictReader(base)
            if r[FitColumn.CASE] == ComparisonCase.CLEAN
            and r[FitColumn.METHOD] == BaselineMethod.FOREST
        }
    with performance_file(root, FitTable.PROGRAM_FITS).open(encoding=TextEncoding.UTF8) as source:
        digests = {
            FitReference(
                ProgramCase(r[FitColumn.CASE]),
                PaperLabel(r[FitColumn.ROTATION]),
                ProgramMethod(r[FitColumn.METHOD]),
            ): FileDigest(r[FitColumn.DIGEST])
            for r in csv.DictReader(source)
            if r[FitColumn.FAULT] == ProxyFault.CLEAN
        }
    return TransferInputs(load_replay(programs), thresholds, digests)
