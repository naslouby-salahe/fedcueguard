from functools import partial

import numpy as np
from numpy.typing import NDArray

from fedcueguard.config import (
    CueRules,
    DataContract,
    DevelopmentTables,
    PermutationRules,
    study_config,
)
from fedcueguard.core.cue import extract_cue
from fedcueguard.core.sender import SenderResult, screen_sender
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport, build_components, split_programs
from fedcueguard.runtime.logs import emit, stage, step
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Architecture,
    CachedStage,
    CueMode,
    DataIntegrityError,
    FileDigest,
    FloatVector,
    FrozenRecord,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    PermutationStatus,
    Rotation,
    RotationLab,
    SciencePackage,
)


class SenderReport(FrozenRecord):
    passed: ItemCount
    results: tuple[SenderResult, ...]


class _ScreenInputs(FrozenRecord):
    code: FileDigest | None
    splits: FileDigest
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    rules: PermutationRules


@step
def site_cue(programs: Programs, rows: NDArray[np.intp]) -> FloatVector:
    if study_config().cue.mode is CueMode.SINGLE_COLUMN:
        return programs.cues[rows]
    benign = np.array(
        [index for index in rows.flat if programs.hashes[index] in programs.benign],
        dtype=np.intp,
    )
    if not benign.size:
        raise DataIntegrityError("A reference cue requires trusted benign source runs")
    reference = programs.mean_windows_of(benign)
    return extract_cue(programs.mean_windows_of(rows), reference)


def _screen_all(programs: Programs, splits: SplitReport) -> SenderReport:
    results: list[SenderResult] = []
    for manifest in splits.manifests:
        for lab in Architecture:
            if lab is manifest.rotation.recipient:
                continue
            rows = programs.rows_of(manifest.roles[lab])
            sender = RotationLab(rotation=manifest.rotation, lab=lab)
            results.append(screen_sender(site_cue(programs, rows), programs.hosts[rows], sender))
    passed = ItemCount(sum(result.status is PermutationStatus.PASSED for result in results))
    return SenderReport(passed=passed, results=tuple(results))


@stage
def screen_senders(programs: Programs, splits: SplitReport) -> SenderReport:
    config = study_config()
    inputs = _ScreenInputs(
        code=code_fingerprint(
            (SciencePackage.DATASETS, SciencePackage.CORE, SciencePackage.EXPERIMENT)
        ),
        splits=fingerprint(splits),
        tables=config.tables,
        contract=config.contract,
        cue=config.cue,
        rules=config.sender,
    )
    compute = partial(_screen_all, programs, splits)
    report = reuse(CachedStage.SENDERS, inputs, SenderReport, compute)
    emit(
        LogLevel.INFO,
        LogEvent.SENDERS_SCREENED,
        {LogField.TOTAL: ItemCount(len(report.results)), LogField.PASSED: report.passed},
    )
    return report


def cohort_splits_and_screen(programs: Programs) -> tuple[SplitReport, SenderReport]:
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
