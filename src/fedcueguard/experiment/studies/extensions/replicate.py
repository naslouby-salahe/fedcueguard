from dataclasses import dataclass
from pathlib import Path
from statistics import fmean, median

from fedcueguard.config import study_config
from fedcueguard.datasets.cohort import load_cohort
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.compact import AdaptiveLayoutFit, LayoutFit
from fedcueguard.evaluation.metrics import available_mean
from fedcueguard.evaluation.studies.extensions.replicate import (
    ReplicateFit,
    ReplicateReport,
    ReplicateRow,
)
from fedcueguard.experiment.adaptive.fit import dev_adaptive_spec, replicated_adaptive_fit
from fedcueguard.experiment.compact import (
    CrossSiteCompactSpec,
    donor_variant,
    replicated_fit,
    rotation_context,
)
from fedcueguard.experiment.screen import SenderReport, cohort_splits_and_screen, screen_senders
from fedcueguard.experiment.support import (
    passed_senders,
    rotation_support,
)
from fedcueguard.protocol.donor import DonorField, proxy_groups
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Accounting,
    ByteCount,
    CycleCount,
    ExternalModelName,
    FileName,
    ItemCount,
    Metric,
    OperatingPoint,
    ReleaseFormat,
    Repetition,
    ReplicateMode,
    Rotation,
    UploadPrecision,
    VariantLabel,
)


@dataclass(frozen=True, slots=True)
class _ReplicateSpec:
    label: VariantLabel
    cycles: CycleCount
    precision: UploadPrecision
    accounting: Accounting
    profile: ReleaseFormat


def _specs() -> tuple[_ReplicateSpec, ...]:
    rules = study_config()
    return (
        _ReplicateSpec(
            VariantLabel(ExternalModelName.COMPACT_THREE_CYCLE_FLOAT32),
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            Accounting.EXPOSURE,
            ReleaseFormat.CYCLIC,
        ),
        _ReplicateSpec(
            VariantLabel(ExternalModelName.COMPACT_TWO_CYCLE_UINT8),
            rules.edge.secondary_cycles,
            UploadPrecision.UINT8,
            Accounting.EXPOSURE,
            ReleaseFormat.CYCLIC,
        ),
        _ReplicateSpec(
            VariantLabel(ExternalModelName.COMPACT_THREE_CYCLE_WINDOW),
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            Accounting.WINDOW,
            ReleaseFormat.CYCLIC,
        ),
        _ReplicateSpec(
            VariantLabel(ReleaseFormat.LEAN),
            rules.adaptive.base_cycles,
            rules.adaptive.upload_precision,
            Accounting.EXPOSURE,
            ReleaseFormat.LEAN,
        ),
        _ReplicateSpec(
            VariantLabel(ReleaseFormat.LEAN_BOOSTED),
            rules.compact.cycles,
            rules.adaptive.upload_precision,
            Accounting.EXPOSURE,
            ReleaseFormat.LEAN_BOOSTED,
        ),
        _ReplicateSpec(
            VariantLabel(ExternalModelName.COMPACT_ADAPTIVE_BOOSTED),
            rules.compact.cycles,
            rules.adaptive.upload_precision,
            Accounting.EXPOSURE,
            ReleaseFormat.ADAPTIVE,
        ),
    )


def _evaluate_manifest(
    programs: Programs, manifest: SplitManifest, screen: SenderReport, spec: _ReplicateSpec
) -> list[LayoutFit]:
    passed = frozenset(passed_senders(screen, manifest.rotation))
    context = rotation_context(programs, manifest, passed)
    variant = donor_variant()
    proxies = proxy_groups(
        DonorField(context.sites.views, passed, manifest.rotation), variant, context.sites.panels
    )
    rules = study_config().compact
    if spec.profile is not ReleaseFormat.CYCLIC:
        return [
            replicated_adaptive_fit(
                context,
                proxies,
                dev_adaptive_spec(
                    manifest.rotation.seed, Repetition(rules.first_layout + i), spec.profile
                ),
            )
            for i in range(rules.layouts)
        ]
    profile = CrossSiteCompactSpec(
        manifest.rotation.seed, spec.cycles, spec.precision, spec.accounting
    )
    return [
        replicated_fit(context, proxies, profile, Repetition(rules.first_layout + i))
        for i in range(rules.layouts)
    ]


def _detail(rotation: Rotation, layout: Repetition, fit: LayoutFit) -> ReplicateFit:
    tail = fit.metrics[OperatingPoint.POPULATION_TAIL]
    up = down = boost = ByteCount(0)
    if isinstance(fit, AdaptiveLayoutFit):
        up, down, boost = fit.discovery_up, fit.discovery_down, fit.boost_down
    return ReplicateFit(
        rotation=rotation,
        layout=layout,
        matched=fit.metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE],
        strict=tail[Metric.COVERAGE],
        false_alerts=tail[Metric.FALSE_ALERTS],
        detector_bytes=fit.detector_bytes,
        upload_bytes=fit.upload_bytes,
        donor_bytes=fit.donor_bytes,
        mask_bytes=fit.mask_bytes,
        discovery_up=up,
        discovery_down=down,
        boost_down=boost,
        training_bytes=ByteCount(
            fit.upload_bytes + fit.donor_bytes + fit.mask_bytes + up + down + boost
        ),
    )


def _mean_replicate_row(
    programs: Programs, valid: list[SplitManifest], screen: SenderReport, spec: _ReplicateSpec
) -> ReplicateRow:
    start = study_config().compact.first_layout
    fits = tuple(
        _detail(m.rotation, Repetition(start + i), fit)
        for m in valid
        for i, fit in enumerate(_evaluate_manifest(programs, m, screen, spec))
    )
    return _summary(spec, ItemCount(len(valid)), fits)


def _size(fits: tuple[ReplicateFit, ...]) -> ByteCount | None:
    return ByteCount(round(median(f.detector_bytes for f in fits))) if fits else None


def _summary(
    spec: _ReplicateSpec, count: ItemCount, fits: tuple[ReplicateFit, ...]
) -> ReplicateRow:
    return ReplicateRow(
        variant=spec.label,
        fits=fits,
        supported_fits=count,
        evaluated_rotations=count,
        layouts_evaluated=ItemCount(len(fits)),
        strict_fits=ItemCount(sum(f.strict is not None for f in fits)),
        matched_coverage=available_mean([f.matched for f in fits]),
        tail_coverage=available_mean([f.strict for f in fits]),
        false_alerts=available_mean([f.false_alerts for f in fits]),
        detector_bytes=_size(fits),
        upload_bytes=ByteCount(round(fmean(f.upload_bytes for f in fits))) if fits else None,
        training_bytes=ByteCount(round(fmean(f.training_bytes for f in fits))) if fits else None,
    )


def _rows_for_split(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> tuple[ReplicateRow, ...]:
    valid = [
        manifest for manifest in splits.manifests if rotation_support(programs, manifest).supported
    ]
    return tuple(_mean_replicate_row(programs, valid, screen, spec) for spec in _specs())


@step
def evaluate_replication(
    programs: Programs, splits: SplitReport, cohort_dir: Path | None
) -> ReplicateReport:
    if cohort_dir is not None:
        loaded = load_cohort(cohort_dir)
        cohort_splits, cohort_screen = cohort_splits_and_screen(loaded)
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
