from functools import partial

import numpy as np

from fedcueguard.config import (
    CueRules,
    DataContract,
    DevelopmentTables,
    PrivacyRules,
    ProtocolRules,
    TeacherRules,
    study_config,
)
from fedcueguard.core.moments import private_moment
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.communication import ExchangeReport, FitExchange, summarize_exchanges
from fedcueguard.experiment.screen import site_cue
from fedcueguard.experiment.support import rotation_support
from fedcueguard.experiment.teach import ProviderTeaching, TeachingReport
from fedcueguard.protocol.session import midpoint_exchange, progressive_exchange
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Architecture,
    CachedStage,
    DataIntegrityError,
    ExchangePolicy,
    FileDigest,
    FrozenRecord,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    OperationName,
    RotationLab,
    SciencePackage,
    Switch,
)


class _ExchangeInputs(FrozenRecord):
    code: FileDigest | None
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    privacy: PrivacyRules
    teacher: TeacherRules
    protocol: ProtocolRules
    support_minimum: ItemCount
    manifest: FileDigest
    teaching: FileDigest


def _exchange(
    programs: Programs, manifest: SplitManifest, teaching: ProviderTeaching
) -> FitExchange:
    provider = teaching.provider
    members = {
        lab: programs.rows_of(manifest.roles[lab])
        for lab in Architecture
        if lab is not provider.rotation.recipient
    }
    moments = {
        peer: private_moment(
            site_cue(programs, members[peer]),
            programs.hosts[members[peer]],
            RotationLab(rotation=manifest.rotation, lab=peer),
        )
        for peer in teaching.peers
    }
    hosts = programs.hosts[members[provider.lab]]
    planned = ItemCount(len(members) - 1)
    config = study_config()
    found = {
        ExchangePolicy.PROGRESSIVE: progressive_exchange(hosts, moments, planned),
        ExchangePolicy.ONE_SHOT_FULL: midpoint_exchange(
            hosts, moments, planned, ItemCount(config.teacher.fraction_bits)
        ),
        ExchangePolicy.ONE_SHOT_SHORT: midpoint_exchange(
            hosts, moments, planned, ItemCount(config.protocol.short_planes)
        ),
    }
    reference = np.array(teaching.outcome.groups, dtype=np.float64)
    agrees = {
        policy: Switch(np.array_equal(exchange.groups, reference))
        for policy, exchange in found.items()
    }
    if not (agrees[ExchangePolicy.PROGRESSIVE] and agrees[ExchangePolicy.ONE_SHOT_FULL]):
        raise DataIntegrityError(f"An exact exchange changed the grouping of {provider}")
    return FitExchange(
        provider=provider,
        supported=rotation_support(programs, manifest).supported,
        payload={policy: exchange.payload for policy, exchange in found.items()},
        rounds={policy: exchange.rounds for policy, exchange in found.items()},
        agrees=agrees,
    )


def _cached_exchange(
    programs: Programs,
    manifests: dict[FileDigest, SplitManifest],
    teaching: ProviderTeaching,
) -> FitExchange:
    config = study_config()
    manifest = manifests[fingerprint(teaching.provider.rotation)]
    inputs = _ExchangeInputs(
        code=code_fingerprint(
            (
                SciencePackage.DATASETS,
                SciencePackage.CORE,
                SciencePackage.PROTOCOL,
                SciencePackage.EXPERIMENT,
            )
        ),
        tables=config.tables,
        contract=config.contract,
        cue=config.cue,
        privacy=config.privacy,
        teacher=config.teacher,
        protocol=config.protocol,
        support_minimum=ItemCount(config.evaluation.support_minimum),
        manifest=fingerprint(manifest),
        teaching=fingerprint(teaching),
    )
    compute = partial(_exchange, programs, manifest, teaching)
    return reuse(CachedStage.EXCHANGES, inputs, FitExchange, compute)


@stage
def run_exchanges(
    programs: Programs, splits: SplitReport, teaching: TeachingReport
) -> ExchangeReport:
    manifests = {fingerprint(manifest.rotation): manifest for manifest in splits.manifests}
    results = in_parallel(
        partial(_cached_exchange, programs, manifests),
        teaching.results,
        OperationName(CachedStage.EXCHANGES),
    )
    report = summarize_exchanges(results)
    for policy, summary in report.policies.items():
        emit(
            LogLevel.INFO,
            LogEvent.EXCHANGES_COMPLETED,
            {
                LogField.POLICY: policy,
                LogField.MEAN_BYTES: summary.mean_bytes,
                LogField.MEAN_ROUNDS: summary.mean_rounds,
            },
        )
    return report
