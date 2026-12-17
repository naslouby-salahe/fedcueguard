from dataclasses import dataclass
from pathlib import Path
from statistics import fmean, median

from fedcueguard.config import study_config
from fedcueguard.core.sender import SenderResult, screen_sender
from fedcueguard.datasets.cohort import load_cohort
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport, build_components, split_programs
from fedcueguard.evaluation.compact import LayoutFit
from fedcueguard.evaluation.metrics import available_mean
from fedcueguard.evaluation.studies.extensions.replicate import ReplicateReport, ReplicateRow
from fedcueguard.experiment.compact import (
    CrossSiteCompactSpec,
    donor_variant,
    replicated_fit,
    rotation_context,
)
from fedcueguard.experiment.screen import SenderReport, screen_senders
from fedcueguard.experiment.support import (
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
    PermutationStatus,
    Repetition,
    ReplicateMode,
    Rotation,
    RotationLab,
    UploadPrecision,
    VariantLabel,
)


@dataclass(frozen=True, slots=True)
class _ReplicateSpec:
    label: VariantLabel
    cycles: CycleCount
    precision: UploadPrecision
    accounting: Accounting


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
) -> list[LayoutFit]:
    passed = frozenset(passed_senders(screen, manifest.rotation))
    context = rotation_context(programs, manifest, passed)
    variant = donor_variant()
    proxies = proxy_groups(
        DonorField(context.sites.views, passed, manifest.rotation), variant, context.sites.panels
    )
    rules = study_config().compact
    profile = CrossSiteCompactSpec(
        manifest.rotation.seed, spec.cycles, spec.precision, spec.accounting
    )
    return [
        replicated_fit(context, proxies, profile, Repetition(rules.first_layout + i))
        for i in range(rules.layouts)
    ]


def _mean_replicate_row(
    programs: Programs, valid: list[SplitManifest], screen: SenderReport, spec: _ReplicateSpec
) -> ReplicateRow:
    fits = [fit for m in valid for fit in _evaluate_manifest(programs, m, screen, spec)]
    return _summarize(spec, ItemCount(len(valid)), fits)


def _size(fits: list[LayoutFit]) -> ByteCount | None:
    return ByteCount(round(median(f.detector_bytes for f in fits))) if fits else None


def _summarize(spec: _ReplicateSpec, count: ItemCount, fits: list[LayoutFit]) -> ReplicateRow:
    tail = [f.metrics[OperatingPoint.POPULATION_TAIL] for f in fits]
    coverage = [t[Metric.COVERAGE] for t in tail]
    return ReplicateRow(
        variant=spec.label,
        supported_fits=count,
        evaluated_rotations=count,
        layouts_evaluated=ItemCount(len(fits)),
        strict_fits=ItemCount(len(coverage) - coverage.count(None)),
        matched_coverage=available_mean(
            [f.metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE] for f in fits]
        ),
        tail_coverage=available_mean(coverage),
        false_alerts=available_mean([t[Metric.FALSE_ALERTS] for t in tail]),
        detector_bytes=_size(fits),
        upload_bytes=ByteCount(round(fmean(f.upload_bytes for f in fits))) if fits else None,
        training_bytes=ByteCount(
            round(fmean(f.upload_bytes + f.donor_bytes + f.mask_bytes for f in fits))
        )
        if fits
        else None,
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
