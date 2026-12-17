from functools import partial

from fedcueguard.config import (
    CueRules,
    DataContract,
    DevelopmentTables,
    PermutationRules,
    PrivacyRules,
    TeacherRules,
    study_config,
)
from fedcueguard.core.moments import private_moment
from fedcueguard.core.receiver import ReceiverResult, receive
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import site_cue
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
    TargetSource,
)


class ProviderTeaching(FrozenRecord):
    provider: RotationLab
    peers: tuple[Architecture, ...]
    outcome: ReceiverResult


class TeachingReport(FrozenRecord):
    accepted: ItemCount
    fallbacks: ItemCount
    results: tuple[ProviderTeaching, ...]


class _TeachInputs(FrozenRecord):
    code: FileDigest | None
    splits: FileDigest
    screen: FileDigest
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    privacy: PrivacyRules
    receiver: PermutationRules
    teacher: TeacherRules


def _teach_rotation(
    programs: Programs, manifest: SplitManifest, passed: frozenset[RotationLab]
) -> list[ProviderTeaching]:
    trained = [lab for lab in Architecture if lab is not manifest.rotation.recipient]
    members = {lab: programs.rows_of(manifest.roles[lab]) for lab in trained}
    moments = {
        lab: private_moment(
            site_cue(programs, members[lab]),
            programs.hosts[members[lab]],
            RotationLab(rotation=manifest.rotation, lab=lab),
        )
        for lab in trained
        if RotationLab(rotation=manifest.rotation, lab=lab) in passed
    }
    results: list[ProviderTeaching] = []
    for lab in trained:
        provider = RotationLab(rotation=manifest.rotation, lab=lab)
        peers = tuple(peer for peer in moments if peer is not lab)
        outcome = receive(
            site_cue(programs, members[lab]),
            programs.hosts[members[lab]],
            [moments[peer] for peer in peers],
            provider,
        )
        results.append(ProviderTeaching(provider=provider, peers=peers, outcome=outcome))
    return results


def _teach_all(programs: Programs, splits: SplitReport, screen: SenderReport) -> TeachingReport:
    passed = frozenset(
        result.sender for result in screen.results if result.status is PermutationStatus.PASSED
    )
    results = [
        teaching
        for manifest in splits.manifests
        for teaching in _teach_rotation(programs, manifest, passed)
    ]
    accepted = ItemCount(sum(item.outcome.source is TargetSource.PARTITION for item in results))
    return TeachingReport(
        accepted=accepted,
        fallbacks=ItemCount(len(results) - accepted),
        results=tuple(results),
    )


@stage
def teach_providers(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> TeachingReport:
    config = study_config()
    inputs = _TeachInputs(
        code=code_fingerprint(
            (SciencePackage.DATASETS, SciencePackage.CORE, SciencePackage.EXPERIMENT)
        ),
        splits=fingerprint(splits),
        screen=fingerprint(screen),
        tables=config.tables,
        contract=config.contract,
        cue=config.cue,
        privacy=config.privacy,
        receiver=config.receiver,
        teacher=config.teacher,
    )
    compute = partial(_teach_all, programs, splits, screen)
    report = reuse(CachedStage.TEACHING, inputs, TeachingReport, compute)
    emit(
        LogLevel.INFO,
        LogEvent.TARGETS_BUILT,
        {
            LogField.TOTAL: ItemCount(len(report.results)),
            LogField.ACCEPTED: report.accepted,
            LogField.FALLBACKS: report.fallbacks,
        },
    )
    return report
