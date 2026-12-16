from functools import partial

from fedcueguard.config import (
    CueRules,
    DataContract,
    DevelopmentTables,
    PermutationRules,
    study_config,
)
from fedcueguard.core.sender import SenderResult, screen_sender
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Architecture,
    CachedStage,
    FileDigest,
    FrozenRecord,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    PermutationStatus,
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


def _screen_all(programs: Programs, splits: SplitReport) -> SenderReport:
    results: list[SenderResult] = []
    for manifest in splits.manifests:
        for lab in Architecture:
            if lab is manifest.rotation.recipient:
                continue
            rows = programs.rows_of(manifest.roles[lab])
            sender = RotationLab(rotation=manifest.rotation, lab=lab)
            results.append(screen_sender(programs.cues[rows], programs.hosts[rows], sender))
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
