from dataclasses import dataclass
from pathlib import Path
from statistics import fmean

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.sender import SenderResult, screen_sender
from fedcueguard.datasets.cohort import load_cohort
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport, build_components, split_programs
from fedcueguard.evaluation.studies.extensions.replicate import ReplicateReport, ReplicateRow
from fedcueguard.experiment.compact import (
    CrossSiteCompactSpec,
    cross_site_compact_scores,
    donor_variant,
    fit_proxies,
    layout_data,
    rotation_context,
)
from fedcueguard.experiment.screen import SenderReport, screen_senders
from fedcueguard.experiment.support import (
    measure_panels,
    passed_senders,
    rotation_support,
)
from fedcueguard.protocol.donor import DonorField, proxy_groups
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Accounting,
    Architecture,
    ByteCount,
    CycleCount,
    ExternalModelName,
    FileName,
    ItemCount,
    Metric,
    OperatingPoint,
    Panels,
    PermutationStatus,
    Repetition,
    ReplicateMode,
    Rotation,
    RotationLab,
    Share,
    SplitRole,
    UploadPrecision,
    VariantLabel,
)


@dataclass(frozen=True, slots=True)
class _ReplicateSpec:
    label: VariantLabel
    cycles: CycleCount
    precision: UploadPrecision
    accounting: Accounting


@dataclass(frozen=True, slots=True)
class _ReplicateObs:
    matched: Share
    tail: Share
    fpr: Share
    det_bytes: ByteCount
    upload_bytes: ByteCount


def _or_zero(value: Share | None) -> Share:
    return Share(0.0) if value is None else value


def _cohort_splits_and_screen(programs: Programs) -> tuple[SplitReport, SenderReport]:
    components = build_components(programs)
    seed = study_config().edge.rotations[0].seed
    manifests = tuple(
        split_programs(programs, components, Rotation(seed=seed, recipient=recipient))
        for recipient in Architecture
    )
    results: list[SenderResult] = []
    for manifest in manifests:
        for lab in Architecture:
            if lab is manifest.rotation.recipient:
                continue
            rows = programs.rows_of(manifest.roles[lab])
            sender = RotationLab(rotation=manifest.rotation, lab=lab)
            results.append(screen_sender(programs.cues[rows], programs.hosts[rows], sender))
    passed_count = ItemCount(sum(1 for res in results if res.status is PermutationStatus.PASSED))
    return SplitReport(components=ItemCount(len(components)), manifests=manifests), SenderReport(
        passed=passed_count, results=tuple(results)
    )


def _specs() -> tuple[_ReplicateSpec, ...]:
    rules = study_config()
    return (
        _ReplicateSpec(
            VariantLabel(ExternalModelName.COMPACT_THREE_CYCLE_FLOAT32),
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            Accounting.EXPOSURE,
        ),
        _ReplicateSpec(
            VariantLabel(ExternalModelName.COMPACT_TWO_CYCLE_UINT8),
            rules.edge.secondary_cycles,
            UploadPrecision.UINT8,
            Accounting.EXPOSURE,
        ),
        _ReplicateSpec(
            VariantLabel(ExternalModelName.COMPACT_THREE_CYCLE_WINDOW),
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            Accounting.WINDOW,
        ),
    )


def _evaluate_manifest(
    programs: Programs, manifest: SplitManifest, screen: SenderReport, spec: _ReplicateSpec
) -> _ReplicateObs:
    passed = frozenset(passed_senders(screen, manifest.rotation))
    context = rotation_context(programs, manifest, passed)
    variant = donor_variant()
    rep = Repetition(study_config().compact.first_layout)
    data = layout_data(context, rep)
    proxies = proxy_groups(
        DonorField(context.sites.views, passed, manifest.rotation), variant, context.sites.panels
    )
    fitted = fit_proxies(context, data, proxies, variant.accounting)
    rules = study_config().compact
    if (
        spec.cycles == rules.cycles
        and spec.precision is rules.upload_precision
        and spec.accounting is Accounting.EXPOSURE
    ):
        metrics = fitted.fit.metrics
        return _ReplicateObs(
            _or_zero(metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]),
            _or_zero(metrics[OperatingPoint.POPULATION_TAIL][Metric.COVERAGE]),
            _or_zero(metrics[OperatingPoint.POPULATION_TAIL][Metric.FALSE_ALERTS]),
            fitted.fit.detector_bytes,
            fitted.fit.upload_bytes,
        )
    scores = cross_site_compact_scores(
        context.sites.panels,
        [proxy.groups for proxy in proxies],
        context.held.windows,
        CrossSiteCompactSpec(manifest.rotation.seed, spec.cycles, spec.precision, spec.accounting),
    )
    cut = context.held.lengths.sum(dtype=np.int64).item()
    test_panel = Panels(context.held.windows[:cut], context.held.lengths)
    cal_panel = Panels(context.held.windows[cut:], context.held.calibration)
    metrics = measure_panels(test_panel, cal_panel, scores, context.held.benign)
    return _ReplicateObs(
        _or_zero(metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]),
        _or_zero(metrics[OperatingPoint.POPULATION_TAIL][Metric.COVERAGE]),
        _or_zero(metrics[OperatingPoint.POPULATION_TAIL][Metric.FALSE_ALERTS]),
        fitted.fit.detector_bytes,
        fitted.fit.upload_bytes,
    )


def _mean_replicate_row(
    programs: Programs,
    valid: list[SplitManifest],
    screen: SenderReport,
    spec: _ReplicateSpec,
) -> ReplicateRow:
    obs = [_evaluate_manifest(programs, manifest, screen, spec) for manifest in valid]
    supported = sum(1 for manifest in valid if rotation_support(programs, manifest).supported)
    if not obs:
        zero = Share(0.0)
        return ReplicateRow(
            variant=spec.label,
            supported_fits=ItemCount(supported),
            matched_coverage=zero,
            tail_coverage=zero,
            false_alerts=zero,
            detector_bytes=ByteCount(0),
            upload_bytes=ByteCount(0),
        )
    return ReplicateRow(
        variant=spec.label,
        supported_fits=ItemCount(supported),
        matched_coverage=Share(fmean(item.matched for item in obs)),
        tail_coverage=Share(fmean(item.tail for item in obs)),
        false_alerts=Share(fmean(item.fpr for item in obs)),
        detector_bytes=ByteCount(round(fmean(item.det_bytes for item in obs))),
        upload_bytes=ByteCount(round(fmean(item.upload_bytes for item in obs))),
    )


def _rows_for_split(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> tuple[ReplicateRow, ...]:
    valid = [
        manifest
        for manifest in splits.manifests
        if manifest.roles[SplitRole.CALIBRATION] and manifest.roles[SplitRole.TEST]
    ]
    return tuple(_mean_replicate_row(programs, valid, screen, spec) for spec in _specs())


@step
def evaluate_replication(
    programs: Programs, splits: SplitReport, cohort_dir: Path | None
) -> ReplicateReport:
    if cohort_dir is not None:
        loaded = load_cohort(cohort_dir)
        cohort_splits, cohort_screen = _cohort_splits_and_screen(loaded)
        rows = _rows_for_split(loaded, cohort_splits, cohort_screen)
        return ReplicateReport(
            mode=ReplicateMode.COHORT,
            target=FileName(cohort_dir.name),
            rotations=ItemCount(len(cohort_splits.manifests)),
            rows=rows,
        )
    screen = screen_senders(programs, splits)
    rows = _rows_for_split(programs, splits, screen)
    return ReplicateReport(
        mode=ReplicateMode.SPLIT_DEVELOPMENT,
        target=FileName(ReplicateMode.SPLIT_DEVELOPMENT),
        rotations=ItemCount(len(splits.manifests)),
        rows=rows,
    )
