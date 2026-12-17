from statistics import median
from time import perf_counter

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.studies.costs import (
    CostReport,
    LayoutCost,
    RotationCosts,
    summarize_costs,
)
from fedcueguard.experiment.compact import (
    CompactContext,
    fit_proxies,
    layout_data,
    rotation_context,
)
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import HeldOut, passed_senders, rotation_support
from fedcueguard.protocol.detector import (
    Detector,
    decode_detector,
    detector_scores,
    encode_detector,
)
from fedcueguard.protocol.donor import DonorField, Proxy, proxy_groups
from fedcueguard.runtime.logs import emit, stage, step
from fedcueguard.runtime.resources import peak_memory
from fedcueguard.types import (
    ByteCount,
    DurationSeconds,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    Microseconds,
    Repetition,
    Unit,
    WireFormat,
)


@step
def window_time(detector: Detector, held: HeldOut) -> Microseconds:
    repeats = study_config().cost_repeats
    times: list[DurationSeconds] = []
    for _ in range(repeats):
        start = perf_counter()
        _ = detector_scores(detector, held.windows)
        times.append(DurationSeconds(perf_counter() - start))
    return Microseconds(median(times) * Unit.MICROSECONDS_PER_SECOND / len(held.windows))


def _decoded_bytes(detector: Detector) -> ByteCount:
    return ByteCount(
        detector.layout.size * np.dtype(WireFormat.COLUMN).itemsize
        + detector.levels.values().nbytes
        + np.dtype(WireFormat.THRESHOLD).itemsize
    )


def _layout_cost(
    context: CompactContext, proxies: tuple[Proxy, ...], repetition: Repetition
) -> LayoutCost:
    data = layout_data(context, repetition)
    start = perf_counter()
    fitted = fit_proxies(context, data, proxies, study_config().compact.released.accounting)
    seconds = DurationSeconds(perf_counter() - start)
    decoded = decode_detector(encode_detector(fitted.detector))
    return LayoutCost(
        detector_bytes=fitted.fit.detector_bytes,
        upload_bytes=fitted.fit.upload_bytes,
        mask_bytes=fitted.fit.mask_bytes,
        donor_bytes=fitted.fit.donor_bytes,
        training_bytes=ByteCount(
            fitted.fit.upload_bytes + fitted.fit.mask_bytes + fitted.fit.donor_bytes
        ),
        decoded_bytes=_decoded_bytes(decoded),
        window_microseconds=window_time(decoded, context.held),
        fit_seconds=seconds,
    )


def _rotation_costs(
    programs: Programs, screen: SenderReport, manifest: SplitManifest
) -> RotationCosts:
    supported = rotation_support(programs, manifest).supported
    if not supported:
        return RotationCosts(
            rotation=manifest.rotation,
            supported=supported,
            protocol_seconds=DurationSeconds(0),
            layouts=(),
        )
    rules = study_config().compact
    passed = frozenset(passed_senders(screen, manifest.rotation))
    context = rotation_context(programs, manifest, passed)
    field = DonorField(context.sites.views, passed, manifest.rotation)
    start = perf_counter()
    proxies = proxy_groups(field, rules.released, context.sites.panels)
    protocol = DurationSeconds(perf_counter() - start)
    return RotationCosts(
        rotation=manifest.rotation,
        supported=supported,
        protocol_seconds=protocol,
        layouts=tuple(
            _layout_cost(context, proxies, Repetition(rules.first_layout + step))
            for step in range(rules.layouts)
        ),
    )


@stage
def measure_costs(programs: Programs, splits: SplitReport, screen: SenderReport) -> CostReport:
    results = tuple(_rotation_costs(programs, screen, manifest) for manifest in splits.manifests)
    report = summarize_costs(results, peak_memory())
    emit(
        LogLevel.INFO,
        LogEvent.COSTS_MEASURED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.SUPPORTED: report.supported_fits},
    )
    return report
