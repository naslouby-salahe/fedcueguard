from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.adaptive.comparison import Job, samples
from fedcueguard.experiment.adaptive.prefix_training import histogram_model
from fedcueguard.experiment.adaptive.programs import (
    ProgramContext,
    program_contexts,
    replay_score,
    targets,
)
from fedcueguard.experiment.compact import training_layout
from fedcueguard.experiment.replay.controls import control_trial
from fedcueguard.experiment.replay.records import (
    FitReference,
    TransferInputs,
    evidence_writer,
    references,
)
from fedcueguard.experiment.replay.transfer_forests import ForestRun, full_forest, small_forests
from fedcueguard.experiment.replay.transfer_metrics import (
    FrozenDetector,
    FrozenFit,
    score_detector,
)
from fedcueguard.runtime.logs import stage, step
from fedcueguard.types import (
    BaselineMethod,
    ComparisonCase,
    ControlPartition,
    DataIntegrityError,
    EvidenceFile,
    FitColumn,
    PaperLabel,
    PoolDecision,
    ProgramCase,
    ProgramMethod,
    Switch,
)

if TYPE_CHECKING:
    from _csv import Writer


@dataclass(frozen=True, slots=True)
class _Outputs:
    transfer: Writer
    small: Writer
    uncapped: Writer


def _headers(out: _Outputs) -> None:
    out.transfer.writerow(
        [
            FitColumn.ROTATION,
            FitColumn.METHOD,
            "group",
            FitColumn.THRESHOLD,
            "malware",
            "benign",
            "other",
            "detected",
            "alerts",
            "other_detected",
            "coverage",
        ]
    )
    out.small.writerow(
        [
            FitColumn.ROTATION,
            FitColumn.CASE,
            "trees",
            "depth",
            "bytes",
            "coverage",
            "fpr",
            "detected",
            "alerts",
            FitColumn.THRESHOLD,
        ]
    )
    out.uncapped.writerow(
        [
            FitColumn.ROTATION,
            FitColumn.CASE,
            "decision",
            "uncapped_digest",
            "coverage",
            "fpr",
            "any_hit",
        ]
    )


@step
def _detectors(
    setup: ProgramContext, key: PaperLabel, inputs: TransferInputs, out: _Outputs
) -> None:
    ctx = setup.context
    panels = ctx.sites.panels
    trial = control_trial(setup, ControlPartition.PEER)
    obs = targets(trial)
    layout = training_layout(panels, ctx.rotation.seed, study_config().compact.first_layout)
    for method in (ProgramMethod.GUARDED, ProgramMethod.PLAIN, ProgramMethod.TRAFFIC):
        selected = method
        if method is ProgramMethod.GUARDED and obs.decision.mode is not PoolDecision.ACCEPT:
            selected = ProgramMethod.PLAIN
        model = histogram_model(layout, obs.arms[selected], Switch(1))
        fit = replay_score(trial, model, obs.decision, obs.flips)
        if fit.detector_sha256 != inputs.digests.get(FitReference(setup.case, key, selected)):
            raise DataIntegrityError(f"Transfer detector mismatch for {key}, {selected}")
        if method is ProgramMethod.GUARDED:
            out.uncapped.writerow(
                [
                    key,
                    setup.case,
                    obs.decision.mode,
                    fit.detector_sha256,
                    fit.coverage,
                    fit.fpr,
                    fit.any_hit,
                ]
            )
        if setup.case is ProgramCase.STANDARD:
            frozen = FrozenDetector(FrozenFit(key, method, fit.evidence.threshold), model.detector)
            score_detector(out.transfer, frozen, setup, inputs.data)


@step
def _forests(
    setup: ProgramContext, key: PaperLabel, inputs: TransferInputs, writers: _Outputs
) -> None:
    if setup.case is ProgramCase.SCARCE:
        return
    cases = (
        (ComparisonCase.EXCLUDED,)
        if setup.case is ProgramCase.EXCLUDED
        else (ComparisonCase.CLEAN, ComparisonCase.CORRUPTED)
    )
    for case in cases:
        job = Job(setup, case)
        batch = samples(job)
        if case is ComparisonCase.CLEAN:
            fit = FrozenFit(key, BaselineMethod.FOREST, inputs.thresholds[key])
            full_forest(
                writers.transfer,
                fit,
                ForestRun(job, batch),
                inputs.data.extra[setup.context.rotation.recipient],
            )
        small_forests(writers.small, key, ForestRun(job, batch))


@stage
def replay(root: Path) -> None:
    import torch

    torch.set_num_threads(1)
    programs = load_programs()
    splits = reproduce_splits(programs)
    inputs = references(root, programs)
    with (
        evidence_writer(root, EvidenceFile.TRANSFER) as out,
        evidence_writer(root, EvidenceFile.SMALL_FORESTS) as small,
        evidence_writer(root, EvidenceFile.UNCAPPED) as uncapped,
    ):
        writers = _Outputs(out, small, uncapped)
        _headers(writers)
        for setup in program_contexts(programs, splits):
            rotation = setup.context.rotation
            key = PaperLabel(f"{rotation.recipient}-{rotation.seed}")
            _detectors(setup, key, inputs, writers)
            _forests(setup, key, inputs, writers)
