from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.core.cue import standardize
from fedcueguard.core.partition import (
    above_mean_groups,
    above_median_groups,
    gap_cut,
    traffic_groups,
)
from fedcueguard.core.receiver import receive
from fedcueguard.learning.forest import cross_fitted_scores
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    CompactVariant,
    DataIntegrityError,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    GroupRule,
    IntVector,
    ItemCount,
    Rotation,
    RotationLab,
    Switch,
    TargetSource,
)


@dataclass(frozen=True, slots=True)
class SiteView:
    lab: Architecture
    cue: FloatVector
    hosts: FloatMatrix
    moment: IntVector


class ProxyDecision(FrozenRecord):
    lab: Architecture
    donors: tuple[Architecture, ...]
    source: TargetSource


@dataclass(frozen=True, slots=True)
class ProxyGroups:
    groups: FloatVector
    decision: ProxyDecision


@dataclass(frozen=True, slots=True)
class DonorField:
    views: Sequence[SiteView]
    passed: frozenset[Architecture]
    rotation: Rotation


def _donors(site: SiteView, field: DonorField, count: ItemCount) -> tuple[SiteView, ...]:
    if site.lab not in field.passed:
        return ()
    others = [view for view in field.views if view.lab in field.passed and view.lab is not site.lab]
    return tuple(sorted(others, key=lambda view: -view.cue.size)[:count])


@step
def guarded_group(site: SiteView, field: DonorField, count: ItemCount) -> ProxyGroups:
    donors = _donors(site, field, count)
    outcome = receive(
        site.cue,
        site.hosts,
        [donor.moment for donor in donors],
        RotationLab(rotation=field.rotation, lab=site.lab),
    )
    groups = np.array(outcome.groups, dtype=np.float64)
    if outcome.source is not TargetSource.PARTITION:
        groups = traffic_groups(site.cue)
    decision = ProxyDecision(
        lab=site.lab, donors=tuple(donor.lab for donor in donors), source=outcome.source
    )
    return ProxyGroups(groups, decision)


@dataclass(frozen=True, slots=True)
class Proxy:
    groups: FloatVector
    accepted: Switch


def _alone(
    site: SiteView, rule: GroupRule, means: FloatMatrix, provider: RotationLab
) -> FloatVector:
    match rule:
        case GroupRule.LOCAL_HOST:
            return gap_cut(site.hosts.astype(np.int64) @ site.moment)
        case GroupRule.TWO_MEANS:
            return traffic_groups(site.cue)
        case GroupRule.ABOVE_MEAN:
            return above_mean_groups(site.cue)
        case GroupRule.ABOVE_MEDIAN:
            return above_median_groups(site.cue)
        case GroupRule.PRIVILEGED_TEACHER:
            scores = cross_fitted_scores(site.hosts, standardize(site.cue), provider)
        case GroupRule.TRAFFIC_TEACHER:
            scores = cross_fitted_scores(means, standardize(site.cue), provider)
        case GroupRule.DONOR:
            raise DataIntegrityError("A donor rule needs the donor protocol")
    return traffic_groups(scores)


@step
def proxy_groups(
    field: DonorField, variant: CompactVariant, means: Sequence[FloatMatrix]
) -> tuple[Proxy, ...]:
    if variant.rule is GroupRule.DONOR:
        found = [guarded_group(site, field, variant.donors) for site in field.views]
        return tuple(
            Proxy(item.groups, Switch(item.decision.source is TargetSource.PARTITION))
            for item in found
        )
    return tuple(
        Proxy(
            _alone(site, variant.rule, mean, RotationLab(rotation=field.rotation, lab=site.lab)),
            Switch(0),
        )
        for site, mean in zip(field.views, means, strict=True)
    )
