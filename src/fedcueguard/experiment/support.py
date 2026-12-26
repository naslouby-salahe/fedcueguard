from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.moments import UploadCounts, private_moment, privatize_upload
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, deduplicate_runs
from fedcueguard.evaluation.metrics import fit_metrics
from fedcueguard.experiment.screen import SenderReport, site_cue
from fedcueguard.learning.calibration import pooled_calibration_thresholds, run_maxima
from fedcueguard.learning.ferns import (
    Coverage,
    Quantized,
    cell_ids,
    histogram,
    project,
    score_windows,
    window_histogram,
)
from fedcueguard.protocol.detector import encode_upload
from fedcueguard.protocol.donor import SiteView
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Accounting,
    Architecture,
    BoolVector,
    FitMetrics,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    IntMatrix,
    IntVector,
    ItemCount,
    Membership,
    Panels,
    PermutationStatus,
    ProgramHash,
    Rotation,
    RotationLab,
    SplitRole,
    Switch,
    Thresholds,
    UploadBytes,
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
    calibration = ItemCount(len(_calibration_names(programs, manifest)))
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
    adaptation: Panels | None


@step
def training_sites(programs: Programs, manifest: SplitManifest) -> Sites:
    labs = [lab for lab in Architecture if lab is not manifest.rotation.recipient]
    rows = [programs.rows_of(manifest.roles[lab]) for lab in labs]
    cues = [site_cue(programs, found) for found in rows]
    views = tuple(
        SiteView(
            lab,
            cue,
            programs.hosts[found],
            private_moment(
                cue,
                programs.hosts[found],
                RotationLab(rotation=manifest.rotation, lab=lab),
            ),
        )
        for lab, found, cue in zip(labs, rows, cues, strict=True)
    )
    return Sites(
        views,
        tuple(programs.panels_of(found) for found in rows),
    )


def _calibration_names(programs: Programs, manifest: SplitManifest) -> tuple[ProgramHash, ...]:
    names = manifest.roles[SplitRole.CALIBRATION]
    if study_config().calibration.deduplicate_components:
        names = deduplicate_runs(programs, names)
    return names


@step
def calibration_panels(programs: Programs, manifest: SplitManifest) -> Panels:
    return programs.panels_of(programs.rows_of(_calibration_names(programs, manifest)))


def adaptation_panels(programs: Programs, manifest: SplitManifest) -> Panels | None:
    if not study_config().compact.local_benign_weight:
        return None
    names = tuple(name for name in manifest.roles[SplitRole.ADAPT] if name in programs.benign)
    return programs.panels_of(programs.rows_of(names)) if names else None


@step
def held_out(programs: Programs, manifest: SplitManifest) -> HeldOut:
    test = programs.rows_of(manifest.roles[SplitRole.TEST])
    calibration = calibration_panels(programs, manifest)
    windows = np.concatenate([programs.panels_of(test).windows, calibration.windows])
    return HeldOut(
        windows,
        programs.lengths[test],
        calibration.lengths,
        benign_test_runs(programs, manifest),
        adaptation_panels(programs, manifest),
    )


@step
def site_upload(
    coverage: Coverage, groups: FloatVector, accounting: Accounting, provider: RotationLab
) -> UploadBytes:
    summarize = window_histogram if accounting is Accounting.WINDOW else histogram
    summary = summarize(coverage, groups)
    positive = ItemCount(np.greater(groups, Membership.UNDECIDED).sum(dtype=np.int64).item())
    negative = ItemCount(groups.size - positive)
    cap = ItemCount(
        1 if accounting is Accounting.WINDOW else study_config().contract.windows_per_program
    )
    counts = UploadCounts(
        positive=positive,
        negative=negative,
        groups=ItemCount(coverage.cells >> study_config().compact.cell_bits),
        window_cap=cap,
    )
    return encode_upload(privatize_upload(summary, counts, provider))


@step
def peer_proxy_maxima(
    panels: Sequence[Panels], groups: Sequence[FloatVector], layout: IntMatrix, levels: Quantized
) -> tuple[FloatVector, ...]:
    if not study_config().calibration.pool_peer_maxima:
        return ()
    weights = levels.values()
    collected: list[FloatVector] = []
    for panel, found in zip(panels, groups, strict=True):
        benign = found < Membership.UNDECIDED
        if np.any(benign):
            scores = score_windows(cell_ids(project(panel.windows, layout)), weights)
            collected.append(run_maxima(scores, panel.lengths)[benign])
    return tuple(collected)


@step
def measure(
    held: HeldOut, scores: FloatVector, peer_maxima: Sequence[FloatVector] = ()
) -> tuple[FitMetrics, Thresholds]:
    cut = held.lengths.sum(dtype=np.int64).item()
    thresholds = pooled_calibration_thresholds(
        run_maxima(scores[cut:], held.calibration), peer_maxima
    )
    return fit_metrics(scores[:cut], held.lengths, held.benign, thresholds), thresholds


@step
def measure_panels(
    test_panel: Panels, cal_panel: Panels, scores: FloatVector, benign: BoolVector
) -> FitMetrics:
    held = HeldOut(
        np.concatenate([test_panel.windows, cal_panel.windows]),
        test_panel.lengths,
        cal_panel.lengths,
        benign,
        None,
    )
    metrics, _ = measure(held, scores)
    return metrics
