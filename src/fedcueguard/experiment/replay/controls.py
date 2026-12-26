from __future__ import annotations

import csv
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from fedcueguard.config import replay_config, study_config
from fedcueguard.datasets.holdout import program_splits
from fedcueguard.datasets.programs import Programs, load_programs
from fedcueguard.datasets.splits import SplitReport, reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import histogram_model, prefix_variant
from fedcueguard.experiment.adaptive.programs import (
    ProgramContext,
    ProgramFit,
    ProgramTrial,
    conditions,
    program_contexts,
    replay_score,
    rotation_fits,
    targets,
)
from fedcueguard.experiment.compact import TrainingLayout, donor_variant, training_layout
from fedcueguard.experiment.replay.records import evidence_writer
from fedcueguard.paths import performance_file
from fedcueguard.protocol.donor import DonorField, proxy_groups
from fedcueguard.runtime.logs import stage, step
from fedcueguard.types import (
    BoolVector,
    CompactVariant,
    ControlPartition,
    ControlStatistic,
    DataIntegrityError,
    EvidenceFile,
    FitColumn,
    FitTable,
    GroupRule,
    ItemCount,
    Membership,
    ProgramCase,
    ProgramHash,
    ProgramMethod,
    ProxyFault,
    ReleaseFormat,
    Switch,
    TextEncoding,
)

if TYPE_CHECKING:
    from _csv import Writer


def standard_contexts(programs: Programs, splits: SplitReport) -> Iterator[ProgramContext]:
    for setup in program_contexts(programs, splits):
        if setup.case is ProgramCase.STANDARD:
            yield setup


def control_trial(setup: ProgramContext, partition: ControlPartition) -> ProgramTrial:
    ctx = setup.context
    variant = donor_variant()
    if partition is ControlPartition.LOCAL:
        variant = CompactVariant(
            rule=GroupRule.LOCAL_HOST, accounting=variant.accounting, donors=ItemCount(0)
        )
    elif partition is ControlPartition.CUE:
        variant = prefix_variant(ReleaseFormat.TRAFFIC_SOFT)
    field = DonorField(ctx.sites.views, ctx.passed, ctx.rotation)
    proxies = proxy_groups(field, variant, ctx.sites.panels)
    return ProgramTrial(setup.index, next(conditions(setup.case)), ctx, proxies)


def _malware(
    programs: Programs, names: tuple[ProgramHash, ...], predicted: BoolVector
) -> BoolVector:
    if len(names) != len(predicted):
        raise DataIntegrityError("Proxy and label counts differ")
    return np.array([name not in programs.benign for name in names], dtype=np.bool_)


@step
def _agreement(root: Path, programs: Programs, splits: SplitReport) -> None:
    manifests = {
        (a.case, a.manifest.rotation): a.manifest for a in program_splits(programs, splits)
    }
    with evidence_writer(root, EvidenceFile.PROXY_AGREEMENT) as writer:
        writer.writerow(
            (
                FitColumn.CASE,
                FitColumn.ROTATION,
                "grouping",
                "source",
                "count",
                "proxy",
                "malware",
                "true_positive",
            )
        )
        for setup in program_contexts(programs, splits):
            ctx = setup.context
            rotation = ctx.rotation
            manifest = manifests[setup.case, rotation]
            for group in (ControlPartition.PEER, ControlPartition.LOCAL):
                trial = control_trial(setup, group)
                for site, proxy in zip(ctx.sites.views, trial.proxies, strict=True):
                    names = manifest.roles[site.lab]
                    predicted = proxy.groups > Membership.UNDECIDED
                    malware = _malware(programs, names, predicted)
                    overlap = np.count_nonzero(np.logical_and(predicted, malware))
                    writer.writerow(
                        (
                            setup.case,
                            f"{rotation.recipient}-{rotation.seed}",
                            group,
                            site.lab,
                            len(predicted),
                            predicted.sum(),
                            malware.sum(),
                            overlap,
                        )
                    )


def _counts(layout: TrainingLayout, statistic: ControlStatistic) -> TrainingLayout:
    if statistic is ControlStatistic.MIXED:
        return layout
    return replace(
        layout,
        coverage=tuple(
            replace(v, seen=v.share)
            if statistic is ControlStatistic.SHARE
            else replace(v, share=v.seen)
            for v in layout.coverage
        ),
    )


def _compare(
    setup: ProgramContext, group: ControlPartition, layout: TrainingLayout, writer: Writer
) -> dict[ProgramMethod, ProgramFit]:
    trial = control_trial(setup, group)
    observed = targets(trial)
    rotation = setup.context.rotation
    results: dict[ProgramMethod, ProgramFit] = {}
    for method in (ProgramMethod.PLAIN, ProgramMethod.GUARDED):
        extended = group is ControlPartition.PEER and method is ProgramMethod.GUARDED
        for statistic in ControlStatistic if extended else (ControlStatistic.MIXED,):
            model = histogram_model(_counts(layout, statistic), observed.arms[method], Switch(1))
            fit = replay_score(trial, model, observed.decision, observed.flips)
            if statistic is ControlStatistic.MIXED:
                results[method] = fit
            writer.writerow(
                (
                    f"{rotation.recipient}-{rotation.seed}",
                    group,
                    sum(v.accepted for v in trial.proxies),
                    observed.decision.mode,
                    method,
                    statistic,
                    fit.coverage,
                    fit.fpr,
                    fit.any_hit,
                    fit.detector_sha256,
                )
            )
    return results


@step
def _clean(root: Path, programs: Programs, splits: SplitReport) -> None:
    with performance_file(root, FitTable.PROGRAM_FITS).open(encoding=TextEncoding.UTF8) as source:
        reference = {
            (r[FitColumn.ROTATION], r[FitColumn.METHOD]): r[FitColumn.DIGEST]
            for r in csv.DictReader(source)
            if r[FitColumn.CASE] == ProgramCase.STANDARD and r[FitColumn.FAULT] == ProxyFault.CLEAN
        }
    with evidence_writer(root, EvidenceFile.CLEAN_CONTROLS) as writer:
        writer.writerow(
            (
                FitColumn.ROTATION,
                "partition",
                "accepted",
                "decision",
                FitColumn.METHOD,
                "statistics",
                "coverage",
                "fpr",
                "any_hit",
                FitColumn.DIGEST,
            )
        )
        for setup in standard_contexts(programs, splits):
            rotation = setup.context.rotation
            layout = training_layout(
                setup.context.sites.panels, rotation.seed, study_config().compact.first_layout
            )
            fits = {group: _compare(setup, group, layout, writer) for group in ControlPartition}
            matched = fits[ControlPartition.PEER]
            matched[ProgramMethod.TRAFFIC] = fits[ControlPartition.CUE][ProgramMethod.PLAIN]
            for method, fit in matched.items():
                if (
                    reference.get((f"{rotation.recipient}-{rotation.seed}", method))
                    != fit.detector_sha256
                ):
                    raise DataIntegrityError(f"Detector mismatch for {rotation} and {method}")


def _write_gaps(writer: Writer, fit: ProgramFit) -> None:
    decision = fit.training.decision
    weighted = sorted(q.weighted for q in decision.sites if q.weighted is not None)
    ordinary = sorted(q.ordinary for q in decision.sites if q.ordinary is not None)
    if len(weighted) != len(decision.sites) or len(ordinary) != len(decision.sites):
        raise DataIntegrityError(f"Missing decision gap for {fit.rotation}")
    condition = fit.condition
    writer.writerow(
        (
            fit.rotation.recipient,
            fit.rotation.seed,
            condition.fault,
            condition.rate,
            condition.repeat,
            fit.method,
            decision.mode,
            weighted[0],
            weighted[1],
            ordinary[1],
            fit.coverage,
            fit.fpr,
            fit.any_hit,
            fit.detector_sha256,
            ordinary[0],
        )
    )


@stage
def replay(root: Path) -> None:
    programs = load_programs()
    splits = reproduce_splits(programs)
    _agreement(root, programs, splits)
    _clean(root, programs, splits)
    with evidence_writer(root, EvidenceFile.LOW_NOISE) as writer:
        writer.writerow(
            (
                "recipient",
                "seed",
                FitColumn.FAULT,
                "rate",
                "repeat",
                FitColumn.METHOD,
                "decision",
                "min_gap",
                "median_gap",
                "median_ordinary",
                "coverage",
                "fpr",
                "any_hit",
                FitColumn.DIGEST,
                "min_ordinary",
            )
        )
        rates = replay_config().flip_rates
        for setup in standard_contexts(programs, splits):
            for fit in rotation_fits(setup.context, setup.index, setup.case, rates):
                if fit.condition.rate and fit.method is not ProgramMethod.TRAFFIC:
                    _write_gaps(writer, fit)
