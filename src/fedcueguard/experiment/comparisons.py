from functools import partial

import numpy as np

from fedcueguard.config import (
    CueRules,
    DataContract,
    DevelopmentTables,
    PermutationRules,
    TeacherRules,
    study_config,
)
from fedcueguard.core.cue import standardize
from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.partition import gap_cut
from fedcueguard.core.receiver import receive
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest
from fedcueguard.experiment.screen import site_cue
from fedcueguard.experiment.teach import ProviderTeaching
from fedcueguard.runtime.logs import step
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Architecture,
    CachedStage,
    ComparisonRule,
    FileDigest,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    RotationLab,
    RuleTargets,
    SciencePackage,
    Share,
    TargetValue,
)


class ProviderTargets(FrozenRecord):
    provider: RotationLab
    targets: RuleTargets


class _TargetInputs(FrozenRecord):
    code: FileDigest | None
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    receiver: PermutationRules
    teacher: TeacherRules
    indicator_quantiles: tuple[Share, ...]
    manifest: FileDigest
    teaching: FileDigest


def traffic_indicators(means: FloatMatrix) -> FloatMatrix:
    levels = study_config().evaluation.indicator_quantiles
    thresholds: FloatMatrix = np.quantile(means, levels, axis=0)
    cuts = np.concatenate([np.zeros_like(thresholds[:1]), thresholds])
    return (means[:, np.newaxis, :] > cuts).reshape(len(means), -1).astype(np.float64)


def _local_grouping(cue: FloatVector, hosts: FloatMatrix) -> tuple[TargetValue, ...]:
    groups = gap_cut(hosts.astype(np.int64) @ fixed_point_moment(cue, hosts))
    target = standardize(standardize(groups) + standardize(standardize(cue)))
    return tuple(TargetValue(value.item()) for value in target.flat)


def _build(
    programs: Programs, manifest: SplitManifest, teaching: ProviderTeaching
) -> ProviderTargets:
    provider = teaching.provider
    members = {
        lab: programs.rows_of(manifest.roles[lab])
        for lab in Architecture
        if lab is not provider.rotation.recipient
    }
    cue = site_cue(programs, members[provider.lab])
    hosts = {lab: programs.hosts[rows] for lab, rows in members.items()}
    indicators = {
        lab: traffic_indicators(programs.mean_windows_of(rows)) for lab, rows in members.items()
    }

    def relayed(
        peers: tuple[Architecture, ...], views: dict[Architecture, FloatMatrix]
    ) -> tuple[TargetValue, ...]:
        moments = [
            fixed_point_moment(site_cue(programs, members[peer]), views[peer]) for peer in peers
        ]
        return receive(cue, views[provider.lab], moments, provider).target

    others = [lab for lab in members if lab is not provider.lab]
    largest = max(others, key=lambda lab: members[lab].size)
    targets: RuleTargets = {
        ComparisonRule.FEDCUEGUARD: teaching.outcome.target,
        ComparisonRule.LOCAL_GROUPING: _local_grouping(cue, hosts[provider.lab]),
        ComparisonRule.LARGEST_PEER: relayed(
            tuple(peer for peer in teaching.peers if peer is largest), hosts
        ),
        ComparisonRule.LOCAL_RANKS: relayed((), hosts),
        ComparisonRule.TRAFFIC_SUMMARIES: relayed(teaching.peers, indicators),
    }
    return ProviderTargets(provider=provider, targets=targets)


@step
def rule_targets(
    programs: Programs, manifest: SplitManifest, teaching: ProviderTeaching
) -> ProviderTargets:
    config = study_config()
    inputs = _TargetInputs(
        code=code_fingerprint(
            (SciencePackage.DATASETS, SciencePackage.CORE, SciencePackage.EXPERIMENT)
        ),
        tables=config.tables,
        contract=config.contract,
        cue=config.cue,
        receiver=config.receiver,
        teacher=config.teacher,
        indicator_quantiles=config.evaluation.indicator_quantiles,
        manifest=fingerprint(manifest),
        teaching=fingerprint(teaching),
    )
    compute = partial(_build, programs, manifest, teaching)
    return reuse(CachedStage.TARGETS, inputs, ProviderTargets, compute)
