import os
import platform
import time
import tracemalloc

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import HeldOut, passed_senders
from fedcueguard.learning.calibration import calibration_rank, run_maxima
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.protocol.detector import Detector, detector_scores
from fedcueguard.runtime.reuse import fingerprint
from fedcueguard.types import (
    Architecture,
    ByteCount,
    FileDigest,
    FloatVector,
    FrozenRecord,
    IntVector,
    ItemCount,
    Microseconds,
    OperatingPoint,
    PaperLabel,
    ScoreValue,
    Share,
    Switch,
    Unit,
    WireFormat,
)


class Replay(FrozenRecord):
    samples: ItemCount
    draws: ItemCount
    coverage: Share
    fpr: Share


class Timing(FrozenRecord):
    microseconds: Microseconds
    peak: ByteCount
    windows: ItemCount
    repeats: ItemCount
    columns: ByteCount
    bitmap: ByteCount
    codes: ByteCount


class Evidence(FrozenRecord):
    threshold: ScoreValue
    maximum: list[ScoreValue]
    first: list[ScoreValue]
    first_hit: list[ItemCount]
    hits: list[ItemCount]
    reverse_hits: list[ItemCount]
    any_hit: Share
    first_rate: Share
    calibration: list[ScoreValue]
    example: list[ScoreValue]
    replay: tuple[Replay, ...]


def _replay(h: HeldOut, scores: FloatVector, cal: FloatVector) -> tuple[Replay, ...]:
    rules = study_config().calibration_curve
    rng = np.random.default_rng(rules.seed)
    starts = np.cumsum(h.lengths) - h.lengths
    rows: list[Replay] = []
    for n in rules.sample_counts:
        rank = calibration_rank(ItemCount(n), OperatingPoint.POPULATION_TAIL)
        if rank is None or n > len(cal):
            continue
        cuts = np.array(
            [np.sort(rng.choice(cal, n, replace=False))[rank - 1] for _ in range(rules.draws)]
        )
        hits = np.add.reduceat(scores[:, None] > cuts, starts, axis=0)
        rows.append(
            Replay(
                samples=ItemCount(n),
                draws=ItemCount(rules.draws),
                coverage=Share((hits[~h.benign] / h.lengths[~h.benign, None]).mean().item()),
                fpr=Share((hits[h.benign] > 0).mean().item()),
            )
        )
    return tuple(rows)


def _scores(x: FloatVector) -> list[ScoreValue]:
    return [ScoreValue(v.item()) for v in x.flat]


def _counts(x: IntVector) -> list[ItemCount]:
    return [ItemCount(v.item()) for v in x.flat]


def observations(h: HeldOut, raw: FloatVector, threshold: ScoreValue, replay: Switch) -> Evidence:
    starts = np.cumsum(h.lengths) - h.lengths
    end = h.lengths.sum().item()
    scores = prefix_running_mean(raw[:end], h.lengths, ItemCount(0))
    reverse = np.repeat(2 * starts + h.lengths - 1, h.lengths) - np.arange(end)
    rev = prefix_running_mean(raw[reverse], h.lengths, ItemCount(0))
    cal = run_maxima(prefix_running_mean(raw[end:], h.calibration, ItemCount(0)), h.calibration)
    hits = np.add.reduceat(scores > threshold, starts)
    pos = np.arange(end) - np.repeat(starts, h.lengths) + 1
    return Evidence(
        threshold=threshold,
        maximum=_scores(run_maxima(scores, h.lengths)),
        first=_scores(scores[starts]),
        hits=_counts(hits),
        first_hit=_counts(
            np.where(
                hits > 0, np.minimum.reduceat(np.where(scores > threshold, pos, end + 1), starts), 0
            )
        ),
        reverse_hits=_counts(np.add.reduceat(rev > threshold, starts)),
        first_rate=Share((scores[starts][~h.benign] > threshold).mean().item()),
        any_hit=Share((hits[~h.benign] > 0).mean().item()),
        calibration=_scores(cal),
        example=_scores(scores[: h.lengths.item(0)]),
        replay=_replay(h, scores, cal) if replay else (),
    )


def benchmark(h: HeldOut, detector: Detector) -> Timing:
    x = h.windows[: h.lengths.sum()]
    repeats = study_config().calibration_curve.draws

    def score() -> FloatVector:
        return prefix_running_mean(detector_scores(detector, x), h.lengths, ItemCount(0))

    score()
    elapsed: list[Microseconds] = []
    for _ in range(repeats):
        start = time.perf_counter()
        score()
        elapsed.append(
            Microseconds((time.perf_counter() - start) * Unit.MICROSECONDS_PER_SECOND / len(x))
        )
    tracemalloc.start()
    try:
        score()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    codes = detector.levels.codes
    return Timing(
        microseconds=Microseconds(np.median(elapsed).item()),
        peak=ByteCount(peak),
        windows=ItemCount(len(x)),
        repeats=ItemCount(repeats),
        columns=ByteCount(len(detector.layout.T) * np.dtype(WireFormat.COLUMN).itemsize),
        bitmap=ByteCount(np.packbits(np.not_equal(codes, 0)).nbytes),
        codes=ByteCount(np.count_nonzero(codes).item()),
    )


def screened_sources(
    programs: Programs, manifest: SplitManifest, components: ItemCount
) -> frozenset[Architecture]:
    screen = screen_senders(programs, SplitReport(components=components, manifests=(manifest,)))
    return frozenset(passed_senders(screen, manifest.rotation))


class Host(FrozenRecord):
    machine: PaperLabel
    platform: PaperLabel
    processors: ItemCount
    python: PaperLabel
    numpy: PaperLabel
    study: FileDigest


def measurement_host() -> Host:
    return Host(
        machine=PaperLabel(platform.machine()),
        platform=PaperLabel(platform.platform()),
        processors=ItemCount(os.cpu_count() or 1),
        python=PaperLabel(platform.python_version()),
        numpy=PaperLabel(np.__version__),
        study=fingerprint(study_config()),
    )
