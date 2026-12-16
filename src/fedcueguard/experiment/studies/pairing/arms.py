from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from fedcueguard.config import study_config
from fedcueguard.core.receiver import ReceiverResult, pooled_target, rank_target, receive
from fedcueguard.core.sender import screen_sender
from fedcueguard.protocol.donor import SiteView
from fedcueguard.protocol.session import progressive_exchange
from fedcueguard.types import (
    Architecture,
    ByteCount,
    GuardArm,
    GuardFault,
    ItemCount,
    PermutationStatus,
    Repetition,
    Rotation,
    RotationLab,
    Switch,
    TargetSource,
    TargetValue,
)


@dataclass(frozen=True, slots=True)
class GuardSetting:
    provider: SiteView
    peers: tuple[SiteView, SiteView]
    fault: GuardFault
    repetition: Repetition


@dataclass(frozen=True, slots=True)
class GuardArms:
    targets: Mapping[GuardArm, tuple[TargetValue, ...]]
    senders: tuple[SiteView, ...]
    source: TargetSource
    payload: ByteCount


def damaged_labs(setting: GuardSetting) -> frozenset[Architecture]:
    larger, smaller = setting.peers
    match setting.fault:
        case GuardFault.CLEAN:
            return frozenset()
        case GuardFault.LARGER:
            return frozenset({larger.lab})
        case GuardFault.SMALLER:
            return frozenset({smaller.lab})
        case GuardFault.BOTH:
            return frozenset({larger.lab, smaller.lab})
        case GuardFault.PROVIDER:
            return frozenset({setting.provider.lab})


def _passes(view: SiteView, rotation: Rotation) -> Switch:
    sender = RotationLab(rotation=rotation, lab=view.lab)
    return Switch(screen_sender(view.cue, view.hosts, sender).status is PermutationStatus.PASSED)


def _individual(
    outcomes: Sequence[ReceiverResult],
    targets: Sequence[tuple[TargetValue, ...]],
    rank: tuple[TargetValue, ...],
) -> tuple[TargetValue, ...]:
    limit = study_config().receiver.passing_rows
    larger, smaller, both = (item.qualifying_rows * len(outcomes) <= limit for item in outcomes)
    if larger and smaller and both:
        return targets[-1]
    if larger and not smaller:
        return targets[0]
    if smaller and not larger:
        return targets[1]
    return rank


def guard_arms(
    setting: GuardSetting, views: Mapping[Architecture, SiteView], rotation: Rotation
) -> GuardArms:
    provider = views[setting.provider.lab]
    peers = [views[peer.lab] for peer in setting.peers]
    lab = RotationLab(rotation=rotation, lab=provider.lab)
    cue, hosts = provider.cue, provider.hosts
    pools = [[peers[0].moment], [peers[1].moment], [peer.moment for peer in peers]]
    outcomes = [receive(cue, hosts, pool, lab) for pool in pools]
    senders = tuple(peer for peer in peers if _passes(peer, rotation))
    kept = [peer.moment for peer in senders]
    rank = rank_target(cue)
    dual = receive(cue, hosts, kept, lab)
    targets = {
        GuardArm.SUM: pooled_target(cue, hosts, pools[-1]),
        GuardArm.ONE: pooled_target(cue, hosts, pools[0]),
        GuardArm.SUM_TEST: outcomes[-1].target,
        GuardArm.ONE_TEST: outcomes[0].target,
        GuardArm.INDIVIDUAL_TEST: _individual(outcomes, [item.target for item in outcomes], rank),
        GuardArm.RANK: rank,
        GuardArm.SENDER_ONLY: pooled_target(cue, hosts, kept) if kept else rank,
        GuardArm.BOTH_CHECKS: dual.target,
    }
    exchange = progressive_exchange(
        hosts, {peer.lab: peer.moment for peer in senders}, ItemCount(len(setting.peers))
    )
    return GuardArms(targets, senders, dual.source, exchange.payload)
