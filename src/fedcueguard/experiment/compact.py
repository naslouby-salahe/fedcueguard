from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial

import numpy as np

from fedcueguard.config import (
    CompactRules,
    CueRules,
    DataContract,
    DevelopmentTables,
    ForestRules,
    PermutationRules,
    TeacherRules,
    study_config,
)
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.compact import (
    CompactReport,
    LayoutFit,
    RotationCompact,
    VariantFit,
    summarize_compact,
)
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import (
    HeldOut,
    Sites,
    held_out,
    measure,
    rotation_support,
    training_sites,
)
from fedcueguard.learning.ferns import (
    Coverage,
    active_columns,
    cell_ids,
    cyclic_layout,
    evidence_weights,
    histogram,
    project,
    quantize,
    run_cells,
    score_windows,
    window_histogram,
)
from fedcueguard.protocol.detector import (
    Detector,
    aggregate_uploads,
    decode_detector,
    detector_scores,
    encode_detector,
    encode_upload,
)
from fedcueguard.protocol.donor import DonorField, Proxy, proxy_groups
from fedcueguard.runtime.logs import emit, stage, step
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Accounting,
    Architecture,
    ByteCount,
    CachedStage,
    CompactVariant,
    DataIntegrityError,
    FileDigest,
    FloatVector,
    FrozenRecord,
    GroupRule,
    IntMatrix,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    OperatingPoint,
    OperationName,
    PermutationStatus,
    Repetition,
    Rotation,
    SciencePackage,
)


class _CompactInputs(FrozenRecord):
    code: FileDigest | None
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    sender: PermutationRules
    receiver: PermutationRules
    teacher: TeacherRules
    forest: ForestRules
    compact: CompactRules
    support_minimum: ItemCount
    manifest: FileDigest
    passed: tuple[Architecture, ...]


@dataclass(frozen=True, slots=True)
class _Rotation:
    rotation: Rotation
    sites: Sites
    held: HeldOut
    passed: frozenset[Architecture]


@dataclass(frozen=True, slots=True)
class _Layout:
    layout: IntMatrix
    coverage: tuple[Coverage, ...]
    scored: IntMatrix


@dataclass(frozen=True, slots=True)
class _Fitted:
    fit: LayoutFit
    detector: Detector
    scores: FloatVector


def _proxies(context: _Rotation, variant: CompactVariant) -> tuple[Proxy, ...]:
    field = DonorField(context.sites.views, context.passed, context.rotation)
    return proxy_groups(field, variant, context.sites.means)


def _layout(context: _Rotation, repetition: Repetition) -> _Layout:
    windows = [panel.windows for panel in context.sites.panels]
    layout = cyclic_layout(active_columns(windows), context.rotation.seed, repetition)
    coverage = tuple(
        run_cells(cell_ids(project(panel.windows, layout)), panel.lengths)
        for panel in context.sites.panels
    )
    return _Layout(layout, coverage, cell_ids(project(context.held.windows, layout)))


def _evidence(
    data: _Layout, groups: Sequence[FloatVector], accounting: Accounting
) -> tuple[FloatVector, ByteCount]:
    summarize = window_histogram if accounting is Accounting.WINDOW else histogram
    uploads = [
        encode_upload(summarize(coverage, found))
        for coverage, found in zip(data.coverage, groups, strict=True)
    ]
    cells = ItemCount(len(data.coverage[0].share.T))
    cost = ByteCount(sum(len(upload) for upload in uploads))
    if accounting is Accounting.VOTE:
        votes = [evidence_weights(aggregate_uploads([upload], cells)) for upload in uploads]
        return np.mean(votes, axis=0), cost
    return evidence_weights(aggregate_uploads(uploads, cells)), cost


def _verified(detector: Detector, held: HeldOut, scores: FloatVector) -> None:
    decoded = decode_detector(encode_detector(detector))
    replay = detector_scores(decoded, held.windows)
    if decoded.threshold != detector.threshold or not np.array_equal(replay, scores):
        raise DataIntegrityError("The serialized detector does not reproduce its scores")


def _fit(
    context: _Rotation, data: _Layout, proxies: tuple[Proxy, ...], variant: CompactVariant
) -> _Fitted:
    weights, upload = _evidence(data, [proxy.groups for proxy in proxies], variant.accounting)
    levels = quantize(weights)
    scores = score_windows(data.scored, levels.values())
    metrics, thresholds = measure(context.held, scores)
    detector = Detector(data.layout, levels, thresholds[OperatingPoint.MARGINAL])
    fit = LayoutFit(
        metrics=metrics,
        detector_bytes=ByteCount(len(encode_detector(detector))),
        upload_bytes=upload,
    )
    return _Fitted(fit, detector, scores)


def _layout_fits(
    context: _Rotation, data: _Layout, proxies: dict[CompactVariant, tuple[Proxy, ...]]
) -> tuple[LayoutFit, ...]:
    found = [_fit(context, data, proxy, variant) for variant, proxy in proxies.items()]
    _verified(found[0].detector, context.held, found[0].scores)
    return tuple(item.fit for item in found)


def _rotation(
    programs: Programs, manifest: SplitManifest, passed: frozenset[Architecture]
) -> _Rotation:
    return _Rotation(
        manifest.rotation,
        training_sites(programs, manifest),
        held_out(programs, manifest),
        passed,
    )


def _rotation_fit(
    programs: Programs, manifest: SplitManifest, passed: frozenset[Architecture]
) -> RotationCompact:
    config = study_config()
    context = _rotation(programs, manifest, passed)
    proxies = {variant: _proxies(context, variant) for variant in config.compact.variants}
    first = config.compact.first_layout
    layouts = [
        _layout_fits(context, _layout(context, Repetition(first + step)), proxies)
        for step in range(config.compact.layouts)
    ]
    fits = tuple(
        VariantFit(variant=variant, layouts=tuple(layout[index] for layout in layouts))
        for index, variant in enumerate(config.compact.variants)
    )
    donor = next(variant for variant in config.compact.variants if variant.rule is GroupRule.DONOR)
    return RotationCompact(
        rotation=manifest.rotation,
        supported=rotation_support(programs, manifest).supported,
        donors_used=ItemCount(sum(proxy.accepted for proxy in proxies[donor])),
        fits=fits,
    )


def _passed(screen: SenderReport, rotation: Rotation) -> tuple[Architecture, ...]:
    return tuple(
        result.sender.lab
        for result in screen.results
        if result.sender.rotation == rotation and result.status is PermutationStatus.PASSED
    )


def _cached_rotation(
    programs: Programs, screen: SenderReport, manifest: SplitManifest
) -> RotationCompact:
    config = study_config()
    passed = _passed(screen, manifest.rotation)
    inputs = _CompactInputs(
        code=code_fingerprint(
            (
                SciencePackage.DATASETS,
                SciencePackage.CORE,
                SciencePackage.LEARNING,
                SciencePackage.PROTOCOL,
                SciencePackage.EXPERIMENT,
            )
        ),
        tables=config.tables,
        contract=config.contract,
        cue=config.cue,
        sender=config.sender,
        receiver=config.receiver,
        teacher=config.teacher,
        forest=config.forest,
        compact=config.compact,
        support_minimum=ItemCount(config.evaluation.support_minimum),
        manifest=fingerprint(manifest),
        passed=passed,
    )
    compute = partial(_rotation_fit, programs, manifest, frozenset(passed))
    return reuse(CachedStage.COMPACT, inputs, RotationCompact, compute)


@dataclass(frozen=True, slots=True)
class Released:
    detector: Detector
    calibration_runs: ItemCount


@step
def release_detector(
    programs: Programs, manifest: SplitManifest, screen: SenderReport, layout: Repetition
) -> Released:
    context = _rotation(programs, manifest, frozenset(_passed(screen, manifest.rotation)))
    variant = study_config().compact.released
    fitted = _fit(context, _layout(context, layout), _proxies(context, variant), variant)
    return Released(fitted.detector, ItemCount(len(context.held.calibration)))


@stage
def evaluate_compact(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> CompactReport:
    results = in_parallel(
        partial(_cached_rotation, programs, screen),
        splits.manifests,
        OperationName(CachedStage.COMPACT),
    )
    report = summarize_compact(results)
    emit(
        LogLevel.INFO,
        LogEvent.COMPACT_EVALUATED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.SUPPORTED: report.supported_fits},
    )
    return report
