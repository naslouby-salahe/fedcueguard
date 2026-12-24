from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from multiprocessing import get_context

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport
from fedcueguard.experiment.adaptive.observations import Evidence, observations
from fedcueguard.experiment.adaptive.programs import (
    Condition,
    ProgramContext,
    ProgramTrial,
    program_contexts,
    proxy_targets,
)
from fedcueguard.experiment.compact import donor_variant
from fedcueguard.experiment.support import measure
from fedcueguard.learning.baselines.forest import local_forests
from fedcueguard.learning.baselines.neural import Prediction, Samples, features, train_neural
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.protocol.donor import DonorField, proxy_groups
from fedcueguard.runtime.logs import configure_logging, stage, tracked
from fedcueguard.runtime.reuse import fingerprint
from fedcueguard.types import (
    BaselineMethod,
    ByteCount,
    ComparisonCase,
    DataIntegrityError,
    FileDigest,
    FrozenRecord,
    ItemCount,
    Metric,
    OperatingPoint,
    OperationName,
    ProgramCase,
    ProxyFault,
    Repetition,
    Rotation,
    RoundCount,
    ScoreValue,
    Seed,
    Share,
    Switch,
)


class RoundMetrics(FrozenRecord):
    coverage: Share
    fpr: Share
    wire: ByteCount
    threshold: ScoreValue


class BaselineFit(FrozenRecord):
    case: ComparisonCase
    rotation: Rotation
    method: BaselineMethod
    coverage: Share
    fpr: Share
    release: ByteCount
    wire: ByteCount
    evidence: Evidence
    checkpoints: tuple[RoundMetrics, ...]
    donor: ByteCount


class BaselineReport(FrozenRecord):
    rounds: RoundCount
    corruption: Share
    fits: tuple[BaselineFit, ...]
    study: FileDigest


@dataclass(frozen=True, slots=True)
class _Job:
    setup: ProgramContext
    case: ComparisonCase


@dataclass(frozen=True, slots=True)
class TrainingBatch:
    samples: list[Samples]
    donor: ByteCount


def _samples(job: _Job) -> TrainingBatch:
    import torch

    ctx = job.setup.context
    rules = study_config().baselines
    noisy = job.case is ComparisonCase.CORRUPTED
    condition = Condition(
        case=job.setup.case,
        fault=ProxyFault.INDEPENDENT if noisy else ProxyFault.CLEAN,
        rate=rules.corruption if noisy else Share(0),
        repeat=Repetition(0),
    )
    field = DonorField(ctx.sites.views, ctx.passed, ctx.rotation)
    trial = ProgramTrial(
        job.setup.index, condition, ctx, proxy_groups(field, donor_variant(), ctx.sites.panels)
    )
    data: list[Samples] = []
    for j, panel in enumerate(ctx.sites.panels):
        targets = proxy_targets(trial, ItemCount(j))
        rng = np.random.default_rng([rules.alignment_seed, trial.index, j])
        picked = rng.permutation(len(targets))[: rules.alignment_programs]
        mask = np.repeat(np.isin(np.arange(len(targets)), picked), panel.lengths)
        y = torch.tensor(np.repeat(targets, panel.lengths), dtype=torch.long)
        data.append(Samples(features(panel.windows), y, torch.tensor(mask)))
    return TrainingBatch(data, ByteCount(sum(v.payload for v in trial.proxies)))


def _statistics(job: _Job, output: Prediction) -> RoundMetrics:
    ctx = job.setup.context
    held = ctx.held
    lens = np.concatenate([held.lengths, held.calibration])
    metrics, cuts = measure(held, prefix_running_mean(output.scores, lens, ItemCount(0)))
    scores = metrics[OperatingPoint.POPULATION_TAIL]
    coverage = scores[Metric.COVERAGE]
    fpr = scores[Metric.FALSE_ALERTS]
    cut = cuts[OperatingPoint.POPULATION_TAIL]
    if cut is None or coverage is None or fpr is None:
        raise DataIntegrityError("Unsupported calibration in neural comparison")
    return RoundMetrics(coverage=coverage, fpr=fpr, threshold=cut, wire=output.wire)


def _compare(job: _Job) -> list[BaselineFit]:
    import torch

    torch.set_num_threads(1)
    batch = _samples(job)
    data = batch.samples
    held = job.setup.context.held
    test = features(held.windows)
    seed = Seed(study_config().baselines.seed + job.setup.index)
    rows: list[BaselineFit] = []
    for method in BaselineMethod:
        checkpoints: list[RoundMetrics] = []
        stream = (
            iter([local_forests(data, test, seed)])
            if method is BaselineMethod.FOREST
            else train_neural(data, test, method, seed)
        )
        output = next(stream)
        checkpoints.append(_statistics(job, output))
        for output in stream:
            checkpoints.append(_statistics(job, output))
        measured = checkpoints[-1]
        rows.append(
            BaselineFit(
                case=job.case,
                rotation=job.setup.context.rotation,
                method=method,
                coverage=measured.coverage,
                fpr=measured.fpr,
                release=output.release,
                wire=output.wire,
                donor=batch.donor,
                evidence=observations(held, output.scores, measured.threshold, Switch(0)),
                checkpoints=tuple(checkpoints),
            )
        )
    return rows


@stage
def evaluate_baselines(programs: Programs, splits: SplitReport) -> BaselineReport:
    jobs: list[_Job] = []
    for setup in program_contexts(programs, splits):
        if setup.case is ProgramCase.STANDARD:
            jobs.extend([_Job(setup, ComparisonCase.CLEAN), _Job(setup, ComparisonCase.CORRUPTED)])
        elif setup.case is ProgramCase.EXCLUDED:
            jobs.append(_Job(setup, ComparisonCase.EXCLUDED))
    with ProcessPoolExecutor(
        initializer=configure_logging,
        max_workers=study_config().baselines.workers,
        mp_context=get_context("spawn"),
    ) as pool:
        groups = tracked(pool.map(_compare, jobs), ItemCount(len(jobs)), OperationName("baselines"))
        return BaselineReport(
            study=fingerprint(study_config()),
            rounds=study_config().baselines.rounds,
            corruption=study_config().baselines.corruption,
            fits=tuple(fit for group in groups for fit in group),
        )
