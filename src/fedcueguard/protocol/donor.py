from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.core.cue import standardize
from fedcueguard.core.partition import (
    above_mean_groups,
    above_median_groups,
    gap_cut,
    kmeans_groups,
    presence,
    program_means,
    signed_log,
    traffic_groups,
)
from fedcueguard.core.receiver import check_partition, receive
from fedcueguard.learning.forest import cross_fitted_scores
from fedcueguard.protocol.session import progressive_exchange
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    ByteCount,
    CompactVariant,
    DataIntegrityError,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    GroupRule,
    IntVector,
    ItemCount,
    Membership,
    Panels,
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
    payload: ByteCount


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


def _fallback_groups(cue: FloatVector) -> FloatVector:
    if not cue.size or not np.ptp(standardize(cue)):
        return np.full(cue.size, Membership.UNDECIDED, dtype=np.float64)
    return traffic_groups(cue)


@step
def guarded_group(site: SiteView, field: DonorField, count: ItemCount) -> ProxyGroups:
    donors = _donors(site, field, count)
    exchange = progressive_exchange(
        site.hosts, {donor.lab: donor.moment for donor in donors}, count
    )
    outcome = check_partition(
        site.cue,
        exchange.groups,
        RotationLab(rotation=field.rotation, lab=site.lab),
    )
    groups = np.array(outcome.groups, dtype=np.float64)
    if outcome.source is not TargetSource.PARTITION:
        groups = _fallback_groups(site.cue)
    decision = ProxyDecision(
        lab=site.lab, donors=tuple(donor.lab for donor in donors), source=outcome.source
    )
    return ProxyGroups(groups, decision, exchange.payload)


@dataclass(frozen=True, slots=True)
class Proxy:
    groups: FloatVector
    accepted: Switch
    payload: ByteCount


@step
def ungated_groups(views: Sequence[SiteView], rotation: Rotation) -> tuple[Proxy, ...]:
    field = DonorField(views, frozenset(view.lab for view in views), rotation)
    return tuple(
        Proxy(
            gap_cut(site.hosts.astype(np.int64) @ _donors(site, field, ItemCount(1))[0].moment),
            Switch(1),
            ByteCount(0),
        )
        for site in views
    )


def _teacher(site: SiteView, rule: GroupRule, panel: Panels, provider: RotationLab) -> FloatVector:
    features = site.hosts if rule is GroupRule.PRIVILEGED_TEACHER else program_means(panel)
    return cross_fitted_scores(features, standardize(site.cue), provider)


def _summarized(
    site: SiteView, rule: GroupRule, panel: Panels, provider: RotationLab
) -> FloatVector:
    shaped = presence(panel) if rule is GroupRule.BINARY_KMEANS else signed_log(panel)
    return kmeans_groups(program_means(shaped), site.cue, provider.rotation.seed)


def _alone(site: SiteView, rule: GroupRule, panel: Panels, provider: RotationLab) -> FloatVector:
    match rule:
        case GroupRule.LOCAL_HOST:
            return gap_cut(site.hosts.astype(np.int64) @ site.moment)
        case GroupRule.TWO_MEANS:
            return traffic_groups(site.cue)
        case GroupRule.ABOVE_MEAN:
            return above_mean_groups(site.cue)
        case GroupRule.ABOVE_MEDIAN:
            return above_median_groups(site.cue)
        case GroupRule.PRIVILEGED_TEACHER | GroupRule.TRAFFIC_TEACHER:
            return traffic_groups(_teacher(site, rule, panel, provider))
        case GroupRule.BINARY_KMEANS | GroupRule.CONTINUOUS_KMEANS:
            return _summarized(site, rule, panel, provider)
        case GroupRule.DONOR | GroupRule.ADAPTIVE_DONOR:
            raise DataIntegrityError("A donor rule needs the donor protocol")


def _local_checked(site: SiteView, rotation: Rotation) -> FloatVector:
    outcome = receive(
        site.cue,
        site.hosts,
        [site.moment],
        RotationLab(rotation=rotation, lab=site.lab),
    )
    if outcome.source is TargetSource.PARTITION:
        return np.array(outcome.groups, dtype=np.float64)
    return _fallback_groups(site.cue)


def _adaptive_proxy(site: SiteView, field: DonorField, count: ItemCount) -> Proxy:
    found = guarded_group(site, field, count)
    if (
        found.decision.source is TargetSource.PARTITION
        and found.groups.sum() * 2 > found.groups.size
    ):
        return Proxy(found.groups, Switch(1), found.payload)
    return Proxy(_local_checked(site, field.rotation), Switch(0), found.payload)


@step
def proxy_groups(
    field: DonorField, variant: CompactVariant, panels: Sequence[Panels]
) -> tuple[Proxy, ...]:
    if variant.rule is GroupRule.DONOR:
        found = [guarded_group(site, field, variant.donors) for site in field.views]
        return tuple(
            Proxy(item.groups, Switch(item.decision.source is TargetSource.PARTITION), item.payload)
            for item in found
        )
    if variant.rule is GroupRule.ADAPTIVE_DONOR:
        return tuple(_adaptive_proxy(site, field, variant.donors) for site in field.views)
    return tuple(
        Proxy(
            _alone(site, variant.rule, panel, RotationLab(rotation=field.rotation, lab=site.lab)),
            Switch(0),
            ByteCount(0),
        )
        for site, panel in zip(field.views, panels, strict=True)
    )
