from collections.abc import Sequence
from statistics import fmean, median

from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ByteCount,
    DurationSeconds,
    FrozenRecord,
    Gibibytes,
    ItemCount,
    Measurement,
    Microseconds,
    Rotation,
    Switch,
)


class LayoutCost(FrozenRecord):
    detector_bytes: ByteCount
    upload_bytes: ByteCount
    donor_bytes: ByteCount
    mask_bytes: ByteCount
    training_bytes: ByteCount
    decoded_bytes: ByteCount
    window_microseconds: Microseconds
    fit_seconds: DurationSeconds


class RotationCosts(FrozenRecord):
    rotation: Rotation
    supported: Switch
    protocol_seconds: DurationSeconds
    layouts: tuple[LayoutCost, ...]


class Spread(FrozenRecord):
    smallest: Measurement
    median: Measurement
    mean: Measurement
    largest: Measurement


class CostReport(FrozenRecord):
    supported_fits: ItemCount
    detector_bytes: Spread
    upload_bytes: Spread
    decoded_bytes: Spread
    window_microseconds: Spread
    fit_seconds: Spread
    protocol_seconds: Spread
    peak_memory: Gibibytes
    results: tuple[RotationCosts, ...]


def _spread(values: Sequence[Measurement]) -> Spread:
    return Spread(
        smallest=min(values),
        median=Measurement(median(values)),
        mean=Measurement(fmean(values)),
        largest=max(values),
    )


@step
def summarize_costs(results: tuple[RotationCosts, ...], peak: Gibibytes) -> CostReport:
    supported = [result for result in results if result.supported]
    layouts = [layout for result in supported for layout in result.layouts]
    return CostReport(
        supported_fits=ItemCount(len(supported)),
        detector_bytes=_spread([Measurement(layout.detector_bytes) for layout in layouts]),
        upload_bytes=_spread([Measurement(layout.upload_bytes) for layout in layouts]),
        decoded_bytes=_spread([Measurement(layout.decoded_bytes) for layout in layouts]),
        window_microseconds=_spread(
            [Measurement(layout.window_microseconds) for layout in layouts]
        ),
        fit_seconds=_spread([Measurement(layout.fit_seconds) for layout in layouts]),
        protocol_seconds=_spread([Measurement(result.protocol_seconds) for result in supported]),
        peak_memory=peak,
        results=results,
    )
