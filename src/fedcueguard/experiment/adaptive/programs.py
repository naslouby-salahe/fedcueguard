import hashlib
import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from statistics import fmean

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.holdout import program_splits
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport, build_components
from fedcueguard.experiment.adaptive.observations import (
    Evidence,
    Host,
    Timing,
    benchmark,
    measurement_host,
    observations,
    screened_sources,
)
from fedcueguard.experiment.adaptive.prefix_training import (
    PrefixModel,
    histogram_model,
    prefix_variant,
    source_probability,
)
from fedcueguard.experiment.compact import (
    CompactContext,
    donor_variant,
    rotation_context,
    support_bytes,
    training_layout,
)
from fedcueguard.experiment.support import HeldOut, measure, rotation_support
from fedcueguard.learning.adaptive_ferns import EpisodeMasses, masses_from_groups
from fedcueguard.learning.residual import (
    Decision,
    decide,
    guarded_masses,
    prefix_running_mean,
    residual_masses,
)
from fedcueguard.protocol.detector import (
    Detector,
    decode_detector,
    detector_scores,
    encode_detector,
)
from fedcueguard.protocol.donor import DonorField, Proxy, proxy_groups
from fedcueguard.runtime.logs import stage, step
from fedcueguard.types import (
    Architecture,
    ByteCount,
    DataIntegrityError,
    FamilyLabel,
    FileDigest,
    FloatVector,
    FrozenRecord,
    ItemCount,
    OperatingPoint,
    ProgramCase,
    ProgramHash,
    ProgramMethod,
    ProxyFault,
    ReleaseFormat,
    Repetition,
    Rotation,
    Share,
    SplitRole,
    Switch,
)


class Condition(FrozenRecord):
    case: ProgramCase
    fault: ProxyFault
    rate: Share
    repeat: Repetition


class Cohort(FrozenRecord):
    names: tuple[ProgramHash, ...]
    families: tuple[FamilyLabel, ...]
    lengths: list[ItemCount]
    benign: list[Switch]


class Training(FrozenRecord):
    decision: Decision
    flips: tuple[ItemCount, ...]
    masks: ByteCount
    donor: ByteCount
    upload: ByteCount
    control: ByteCount


class ProgramFit(FrozenRecord):
    rotation: Rotation
    condition: Condition
    method: ProgramMethod
    calibration_runs: ItemCount
    positive_runs: ItemCount
    benign_runs: ItemCount
    detector_sha256: FileDigest
    detector_bytes: ByteCount
    training_bytes: ByteCount
    coverage: Share
    fpr: Share
    any_hit: Share
    first_window_hit: Share
    reverse_coverage: Share
    reverse_fpr: Share
    evidence: Evidence
    training: Training
    timing: Timing | None


class ProgramSummary(FrozenRecord):
    case: ProgramCase
    fault: ProxyFault
    rate: Share
    method: ProgramMethod
    fits: ItemCount
    coverage: Share
    fpr: Share
    minimum_coverage: Share
    worst_fpr: Share


class Population(FrozenRecord):
    architecture: Architecture
    family: FamilyLabel
    component: ItemCount
    name: ProgramHash


class ProgramReport(FrozenRecord):
    host: Host
    summaries: tuple[ProgramSummary, ...]
    fits: tuple[ProgramFit, ...]
    population: tuple[Population, ...]
    cohorts: tuple[Cohort, ...]


@dataclass(frozen=True, slots=True)
class ProgramTrial:
    index: ItemCount
    condition: Condition
    context: CompactContext
    proxies: tuple[Proxy, ...]


@dataclass(frozen=True, slots=True)
class _Candidate:
    method: ProgramMethod
    detector: Detector
    training_bytes: ByteCount
    training: Training


def conditions(case: ProgramCase, rates: tuple[Share, ...] | None = None) -> Iterator[Condition]:
    yield Condition(case=case, fault=ProxyFault.CLEAN, rate=Share(0), repeat=Repetition(0))
    if case is ProgramCase.STANDARD:
        for fault in (ProxyFault.INDEPENDENT, ProxyFault.CLUSTERED):
            for rate in study_config().generalization.flip_rates if rates is None else rates:
                for repeat in range(study_config().faults.repetitions):
                    yield Condition(case=case, fault=fault, rate=rate, repeat=Repetition(repeat))


def proxy_targets(trial: ProgramTrial, index: ItemCount) -> FloatVector:
    cond = trial.condition
    g = trial.proxies[index].groups
    if cond.fault is ProxyFault.CLEAN:
        return g
    stream = study_config().generalization.corruption_stream
    draws: FloatVector = np.random.default_rng([stream, cond.repeat, trial.index, index]).random(
        len(g)
    )
    mask = draws < cond.rate
    if cond.fault is ProxyFault.CLUSTERED:
        order = np.argsort(trial.context.sites.views[index].cue, kind="stable")
        mask = np.zeros_like(mask)
        start = math.floor(draws.item(0) * len(g))
        mask[np.roll(order, start)[: round(cond.rate * len(g))]] = True
    return np.where(mask, 1 - g, g)


@dataclass(frozen=True, slots=True)
class Targets:
    arms: dict[ProgramMethod, list[EpisodeMasses]]
    decision: Decision
    flips: tuple[ItemCount, ...]


def targets(trial: ProgramTrial) -> Targets:
    ctx = trial.context
    groups = [proxy_targets(trial, ItemCount(i)) for i in range(len(trial.proxies))]
    pairs = [
        (g, source_probability(panel, g, ctx.rotation.seed, ItemCount(i)))
        for i, (g, panel) in enumerate(zip(groups, ctx.sites.panels, strict=True))
    ]
    decision = decide(pairs)
    out = {
        ProgramMethod.PLAIN: [masses_from_groups(g) for g in groups],
        ProgramMethod.RESIDUAL: [residual_masses(g, p) for g, p in pairs],
        ProgramMethod.GUARDED: guarded_masses(pairs, decision),
    }
    if trial.condition.fault is ProxyFault.CLEAN:
        field = DonorField(ctx.sites.views, ctx.passed, ctx.rotation)
        traffic = proxy_groups(field, prefix_variant(ReleaseFormat.TRAFFIC_SOFT), ctx.sites.panels)
        out[ProgramMethod.TRAFFIC] = [masses_from_groups(v.groups) for v in traffic]
    return Targets(
        out,
        decision,
        tuple(
            ItemCount(sum(a.item() != b.item() for a, b in zip(g.flat, v.groups.flat, strict=True)))
            for g, v in zip(groups, trial.proxies, strict=True)
        ),
    )


def _reverse(held: HeldOut, raw: FloatVector) -> FloatVector:
    starts = np.cumsum(held.lengths) - held.lengths
    reverse = np.repeat(2 * starts + held.lengths - 1, held.lengths) - np.arange(held.lengths.sum())
    return prefix_running_mean(raw[reverse], held.lengths, ItemCount(0))


@step
def _score(trial: ProgramTrial, candidate: _Candidate) -> ProgramFit:
    held = trial.context.held
    detector = candidate.detector
    raw = detector_scores(detector, held.windows)
    lengths = np.concatenate((held.lengths, held.calibration))
    scores = prefix_running_mean(raw, lengths, ItemCount(0))
    _, cuts = measure(held, scores)
    threshold = cuts[OperatingPoint.POPULATION_TAIL]
    if threshold is None:
        raise DataIntegrityError("Not enough benign calibration runs for the program experiment")
    payload = encode_detector(Detector(detector.layout, detector.levels, threshold))
    restored = decode_detector(payload)
    if restored.threshold != threshold or not np.array_equal(
        detector_scores(restored, held.windows), raw
    ):
        raise DataIntegrityError("Program release replay mismatch")
    starts = np.cumsum(held.lengths) - held.lengths
    test = scores[: held.lengths.sum()] > threshold
    hits = np.add.reduceat(test, starts)
    reverse = np.add.reduceat(_reverse(held, raw) > threshold, starts)
    positive = ~held.benign
    return ProgramFit(
        training=candidate.training,
        timing=benchmark(held, restored)
        if candidate.method is ProgramMethod.GUARDED and trial.condition.fault is ProxyFault.CLEAN
        else None,
        evidence=observations(
            held,
            raw,
            threshold,
            Switch(
                candidate.method is ProgramMethod.GUARDED
                and trial.condition.fault is ProxyFault.CLEAN
            ),
        ),
        rotation=trial.context.rotation,
        condition=trial.condition,
        method=candidate.method,
        calibration_runs=ItemCount(len(held.calibration)),
        positive_runs=ItemCount(positive.sum().item()),
        benign_runs=ItemCount(held.benign.sum().item()),
        detector_sha256=FileDigest(hashlib.sha256(payload).hexdigest()),
        detector_bytes=ByteCount(len(payload)),
        training_bytes=candidate.training_bytes,
        coverage=Share(np.mean(hits[positive] / held.lengths[positive]).item()),
        fpr=Share(np.mean(hits[held.benign] > 0).item()),
        any_hit=Share(np.mean(hits[positive] > 0).item()),
        first_window_hit=Share(np.mean(test[starts][positive]).item()),
        reverse_coverage=Share(np.mean(reverse[positive] / held.lengths[positive]).item()),
        reverse_fpr=Share(np.mean(reverse[held.benign] > 0).item()),
    )


@step
def rotation_fits(
    ctx: CompactContext, index: ItemCount, case: ProgramCase, rates: tuple[Share, ...] | None = None
) -> Iterator[ProgramFit]:
    panels = ctx.sites.panels
    proxies = proxy_groups(
        DonorField(ctx.sites.views, ctx.passed, ctx.rotation), donor_variant(), panels
    )
    layout = training_layout(panels, ctx.rotation.seed, study_config().compact.first_layout)
    masks = support_bytes(panels)
    for condition in conditions(case, rates):
        trial = ProgramTrial(index, condition, ctx, proxies)
        observed = targets(trial)
        for method, masses in observed.arms.items():
            model = histogram_model(layout, masses, Switch(1))
            donor = 0 if method is ProgramMethod.TRAFFIC else sum(v.payload for v in proxies)
            control = 2 * len(panels) if method is ProgramMethod.GUARDED else 0
            size = ByteCount(masks + model.upload + donor + control)
            yield _score(
                trial,
                _Candidate(
                    method,
                    model.detector,
                    size,
                    Training(
                        decision=observed.decision,
                        flips=observed.flips,
                        masks=masks,
                        donor=ByteCount(donor),
                        upload=model.upload,
                        control=ByteCount(control),
                    ),
                ),
            )


def _summary(rows: Sequence[ProgramFit]) -> ProgramSummary:
    first = rows[0]
    cond = first.condition
    return ProgramSummary(
        case=cond.case,
        fault=cond.fault,
        rate=cond.rate,
        method=first.method,
        fits=ItemCount(len(rows)),
        coverage=Share(fmean(v.coverage for v in rows)),
        fpr=Share(fmean(v.fpr for v in rows)),
        minimum_coverage=min(v.coverage for v in rows),
        worst_fpr=max(v.fpr for v in rows),
    )


@dataclass(frozen=True, slots=True)
class _Group:
    case: ProgramCase
    fault: ProxyFault
    rate: Share
    method: ProgramMethod


@dataclass(frozen=True, slots=True)
class ProgramContext:
    case: ProgramCase
    index: ItemCount
    context: CompactContext
    cohort: Cohort


@step
def program_contexts(programs: Programs, splits: SplitReport) -> Iterator[ProgramContext]:
    for split in program_splits(programs, splits):
        case, manifest, index = split.case, split.manifest, split.index
        if case is ProgramCase.STANDARD and not rotation_support(programs, manifest).supported:
            continue
        passed = screened_sources(programs, manifest, splits.components)
        ctx = rotation_context(programs, manifest, passed)
        names = manifest.roles[SplitRole.TEST]
        yield ProgramContext(
            case,
            index,
            ctx,
            Cohort(
                names=names,
                families=tuple(programs.families[programs.positions[n]] for n in names),
                lengths=[ItemCount(v.item()) for v in ctx.held.lengths.flat],
                benign=[Switch(v.item()) for v in ctx.held.benign.flat],
            ),
        )


@stage
def evaluate_programs(programs: Programs, splits: SplitReport) -> ProgramReport:
    rows: list[ProgramFit] = []
    grouped: dict[_Group, list[ProgramFit]] = {}
    cohorts: list[Cohort] = []
    for setup in program_contexts(programs, splits):
        cohorts.append(setup.cohort)
        for row in rotation_fits(setup.context, setup.index, setup.case):
            cond = row.condition
            grouped.setdefault(_Group(setup.case, cond.fault, cond.rate, row.method), []).append(
                row
            )
            rows.append(row)
    if not rows:
        raise DataIntegrityError("No supported rotations for program evaluation")
    return ProgramReport(
        host=measurement_host(),
        population=tuple(
            Population(
                architecture=programs.architectures[k],
                family=programs.families[k],
                name=programs.hashes[k],
                component=ItemCount(i),
            )
            for i, g in enumerate(build_components(programs))
            for k in g
        ),
        cohorts=tuple(cohorts),
        summaries=tuple(_summary(group) for group in grouped.values()),
        fits=tuple(rows),
    )


def replay_score(
    trial: ProgramTrial, model: PrefixModel, decision: Decision, flips: tuple[ItemCount, ...]
) -> ProgramFit:
    training = Training(
        decision=decision,
        flips=flips,
        masks=ByteCount(0),
        donor=ByteCount(0),
        upload=model.upload,
        control=ByteCount(0),
    )
    return _score(trial, _Candidate(ProgramMethod.PLAIN, model.detector, model.upload, training))
