import numpy as np

from fedcueguard.learning.ferns import cyclic_layout, quantize
from fedcueguard.protocol.detector import Detector
from fedcueguard.protocol.release import ReleaseContext
from fedcueguard.types import (
    Accounting,
    Architecture,
    CompactVariant,
    FileDigest,
    GroupRule,
    ItemCount,
    Repetition,
    Rotation,
    ScoreValue,
    Seed,
)
from tests.support.tables import population, settings, unknown_manifests, write_tables

CALIBRATION = FileDigest("ab" * 32)


def use_schema(width: int) -> None:
    programs = population()
    columns = tuple(f"f{index}" for index in range(width))
    write_tables(programs, settings(programs, unknown_manifests(), {"network_columns": columns}))


def sample_detector(threshold: ScoreValue | None, width: int = 7) -> Detector:
    layout = cyclic_layout(np.arange(width), Seed(41), Repetition(5))
    weights = np.random.default_rng(4).normal(size=len(layout.T) * 64)
    weights[np.random.default_rng(5).random(len(weights)) < 0.7] = 0
    return Detector(layout, quantize(weights), threshold)


def release_context(runs: int = 90) -> ReleaseContext:
    return ReleaseContext(
        rotation=Rotation(seed=Seed(41), recipient=Architecture.ARM),
        layout=Repetition(5),
        variant=CompactVariant(
            rule=GroupRule.DONOR, accounting=Accounting.EXPOSURE, donors=ItemCount(1)
        ),
        feedback_sha256=None,
        calibration_sha256=CALIBRATION,
        calibration_runs=ItemCount(runs),
    )
