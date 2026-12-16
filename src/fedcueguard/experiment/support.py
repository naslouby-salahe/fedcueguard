from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest
from fedcueguard.evaluation.metrics import fit_metrics
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.learning.calibration import calibration_thresholds
from fedcueguard.protocol.donor import SiteView
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    BoolVector,
    FitMetrics,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    IntVector,
    ItemCount,
    Panels,
    PermutationStatus,
    Rotation,
    SplitRole,
    Switch,
    Thresholds,
)


class RotationSupport(FrozenRecord):
    calibration_runs: ItemCount
    benign_runs: ItemCount
    positive_runs: ItemCount
    supported: Switch


def passed_senders(screen: SenderReport, rotation: Rotation) -> tuple[Architecture, ...]:
    return tuple(
        result.sender.lab
        for result in screen.results
        if result.sender.rotation == rotation and result.status is PermutationStatus.PASSED
    )


def benign_test_runs(programs: Programs, manifest: SplitManifest) -> BoolVector:
    names = manifest.roles[SplitRole.TEST]
    return np.array([name in programs.benign for name in names], dtype=np.bool_)


@step
def rotation_support(programs: Programs, manifest: SplitManifest) -> RotationSupport:
    benign = benign_test_runs(programs, manifest)
    calibration = ItemCount(len(manifest.roles[SplitRole.CALIBRATION]))
    benign_runs = ItemCount(benign.sum(dtype=np.int64).item())
    positive_runs = ItemCount(benign.size - benign_runs)
    smallest = min(calibration, benign_runs, positive_runs)
    return RotationSupport(
        calibration_runs=calibration,
        benign_runs=benign_runs,
        positive_runs=positive_runs,
        supported=Switch(smallest >= study_config().evaluation.support_minimum),
    )


@dataclass(frozen=True, slots=True)
class Sites:
    views: tuple[SiteView, ...]
    panels: tuple[Panels, ...]


@dataclass(frozen=True, slots=True)
class HeldOut:
    windows: FloatMatrix
    lengths: IntVector
    calibration: IntVector
    benign: BoolVector


@step
def training_sites(programs: Programs, manifest: SplitManifest) -> Sites:
    labs = [lab for lab in Architecture if lab is not manifest.rotation.recipient]
    rows = [programs.rows_of(manifest.roles[lab]) for lab in labs]
    views = tuple(
        SiteView(
            lab,
            programs.cues[found],
            programs.hosts[found],
            fixed_point_moment(programs.cues[found], programs.hosts[found]),
        )
        for lab, found in zip(labs, rows, strict=True)
    )
    return Sites(
        views,
        tuple(programs.panels_of(found) for found in rows),
    )


@step
def held_out(programs: Programs, manifest: SplitManifest) -> HeldOut:
    test = programs.rows_of(manifest.roles[SplitRole.TEST])
    calibration = programs.rows_of(manifest.roles[SplitRole.CALIBRATION])
    windows = np.concatenate(
        [programs.panels_of(test).windows, programs.panels_of(calibration).windows]
    )
    return HeldOut(
        windows,
        programs.lengths[test],
        programs.lengths[calibration],
        benign_test_runs(programs, manifest),
    )


@step
def measure(held: HeldOut, scores: FloatVector) -> tuple[FitMetrics, Thresholds]:
    cut = held.lengths.sum(dtype=np.int64).item()
    thresholds = calibration_thresholds(scores[cut:], held.calibration)
    return fit_metrics(scores[:cut], held.lengths, held.benign, thresholds), thresholds
