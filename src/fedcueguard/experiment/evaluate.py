from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from importlib.metadata import version

import numpy as np

from fedcueguard.config import DataContract, DevelopmentTables, ForestRules, study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.metrics import fit_metrics
from fedcueguard.evaluation.summary import EvaluationReport, FitEvaluation, summarize
from fedcueguard.experiment.comparisons import rule_targets
from fedcueguard.experiment.teach import TeachingReport
from fedcueguard.learning.calibration import calibration_thresholds
from fedcueguard.learning.forest import forest_scores, shared_ensemble
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse_array
from fedcueguard.types import (
    CachedStage,
    ComparisonRule,
    FileDigest,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    ItemCount,
    Library,
    LibraryVersion,
    LogEvent,
    LogField,
    LogFields,
    LogLevel,
    Metric,
    OperatingPoint,
    OperationName,
    Rotation,
    RotationLab,
    SciencePackage,
    SplitRole,
    Switch,
    TargetValue,
)


class _FitInputs(FrozenRecord):
    code: FileDigest | None
    learner: LibraryVersion
    tables: DevelopmentTables
    contract: DataContract
    forest: ForestRules
    manifest: FileDigest
    provider: RotationLab
    target: tuple[TargetValue, ...]


@dataclass(frozen=True, slots=True)
class _Fit:
    manifest: SplitManifest
    inputs: _FitInputs


@dataclass(frozen=True, slots=True)
class _Plan:
    fits: Mapping[RotationLab, Mapping[ComparisonRule, FileDigest]]
    unique: Mapping[FileDigest, _Fit]


def _plan(programs: Programs, splits: SplitReport, teaching: TeachingReport) -> _Plan:
    config = study_config()
    code = code_fingerprint(
        (SciencePackage.DATASETS, SciencePackage.LEARNING, SciencePackage.EXPERIMENT)
    )
    learner = LibraryVersion(version(Library.SCIKIT_LEARN))
    manifests = {manifest.rotation: manifest for manifest in splits.manifests}
    fits: dict[RotationLab, dict[ComparisonRule, FileDigest]] = {}
    unique: dict[FileDigest, _Fit] = {}
    for item in teaching.results:
        manifest = manifests[item.provider.rotation]
        fits[item.provider] = {}
        for rule, target in rule_targets(programs, manifest, item).targets.items():
            inputs = _FitInputs(
                code=code,
                learner=learner,
                tables=config.tables,
                contract=config.contract,
                forest=config.forest,
                manifest=fingerprint(manifest),
                provider=item.provider,
                target=target,
            )
            key = fingerprint(inputs)
            fits[item.provider][rule] = key
            unique[key] = _Fit(manifest, inputs)
    return _Plan(fits, unique)


def _scores(programs: Programs, fit: _Fit) -> FloatMatrix:
    roles = fit.manifest.roles
    provider = fit.inputs.provider
    test = programs.panels_of(programs.rows_of(roles[SplitRole.TEST])).windows
    calibration = programs.panels_of(programs.rows_of(roles[SplitRole.CALIBRATION])).windows
    return forest_scores(
        programs.panels_of(programs.rows_of(roles[provider.lab])),
        np.array(fit.inputs.target, dtype=np.float64),
        np.concatenate([test, calibration]),
        provider,
    )


def _cached_scores(programs: Programs, fit: _Fit) -> FloatMatrix:
    return reuse_array(CachedStage.FITS, fit.inputs, partial(_scores, programs, fit))


def _evaluation(
    programs: Programs,
    manifest: SplitManifest,
    provider: RotationLab,
    scores: Mapping[ComparisonRule, FloatVector],
) -> FitEvaluation:
    test = manifest.roles[SplitRole.TEST]
    lengths = programs.lengths[programs.rows_of(test)]
    calibration = programs.lengths[programs.rows_of(manifest.roles[SplitRole.CALIBRATION])]
    benign = np.array([name in programs.benign for name in test], dtype=np.bool_)
    windows = lengths.sum(dtype=np.int64).item()
    benign_runs = ItemCount(benign.sum(dtype=np.int64).item())
    positive_runs = ItemCount(len(test) - benign_runs)
    smallest = min(calibration.size, benign_runs, positive_runs)
    return FitEvaluation(
        provider=provider,
        calibration_runs=ItemCount(calibration.size),
        benign_runs=benign_runs,
        positive_runs=positive_runs,
        supported=Switch(smallest >= study_config().evaluation.support_minimum),
        metrics={
            rule: fit_metrics(
                values[:windows],
                lengths,
                benign,
                calibration_thresholds(values[windows:], calibration),
            )
            for rule, values in scores.items()
        },
    )


def _evaluate_rotations(
    programs: Programs,
    splits: SplitReport,
    plan: _Plan,
    matrices: Mapping[FileDigest, FloatMatrix],
) -> tuple[FitEvaluation, ...]:
    manifests: dict[Rotation, SplitManifest] = {
        manifest.rotation: manifest for manifest in splits.manifests
    }
    results: list[FitEvaluation] = []
    for rotation, manifest in manifests.items():
        providers = [provider for provider in plan.fits if provider.rotation == rotation]
        shared = shared_ensemble(
            {lab: matrices[plan.fits[lab][ComparisonRule.FEDCUEGUARD]] for lab in providers}
        )
        for provider in providers:
            scores = {rule: matrices[key][0] for rule, key in plan.fits[provider].items()}
            scores[ComparisonRule.SHARED_ENSEMBLE] = shared
            results.append(_evaluation(programs, manifest, provider, scores))
    return tuple(results)


def _report_rules(report: EvaluationReport) -> None:
    for rule, summary in report.rules.items():
        ranking = summary.means[OperatingPoint.RANKING]
        fields: LogFields = {
            LogField.RULE: rule,
            LogField.MEAN_COVERAGE: ranking[Metric.MATCHED_COVERAGE],
            LogField.WEAKEST_COVERAGE: summary.weakest_provider_coverage,
        }
        marginal = summary.means[OperatingPoint.MARGINAL]
        if Metric.COVERAGE in marginal:
            calibrated: LogFields = {
                LogField.CALIBRATED_COVERAGE: marginal[Metric.COVERAGE],
                LogField.FALSE_ALERTS: marginal[Metric.FALSE_ALERTS],
            }
            fields = {**fields, **calibrated}
        emit(LogLevel.INFO, LogEvent.RULE_SUMMARY, fields)


@stage
def evaluate_detectors(
    programs: Programs, splits: SplitReport, teaching: TeachingReport
) -> EvaluationReport:
    plan = _plan(programs, splits, teaching)
    matrices = in_parallel(
        partial(_cached_scores, programs),
        list(plan.unique.values()),
        OperationName(CachedStage.FITS),
    )
    found = dict(zip(plan.unique, matrices, strict=True))
    report = summarize(_evaluate_rotations(programs, splits, plan, found))
    _report_rules(report)
    emit(
        LogLevel.INFO,
        LogEvent.DETECTORS_EVALUATED,
        {
            LogField.TOTAL: ItemCount(len(report.results)),
            LogField.SUPPORTED: report.supported_fits,
        },
    )
    return report
