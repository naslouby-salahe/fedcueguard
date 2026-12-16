import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.cue import mean_ranks, standardize
from fedcueguard.core.partition import gap_cut, peer_agreement
from fedcueguard.learning.forest import cross_fitted_scores
from fedcueguard.protocol.donor import DonorField, SiteView, guarded_group
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    DataIntegrityError,
    FloatVector,
    IntVector,
    RotationLab,
    SiteIndex,
    TeachingRule,
)


def _mixed(cue: FloatVector, field: FloatVector) -> FloatVector:
    return standardize(standardize(standardize(cue)) + standardize(field))


def _project(view: SiteView, source: SiteView) -> IntVector:
    return view.hosts.astype(np.int64) @ source.moment


def _peers(field: DonorField, index: SiteIndex) -> list[SiteView]:
    return [view for position, view in enumerate(field.views) if position != index]


def _largest(peers: list[SiteView], projections: tuple[IntVector, IntVector]) -> IntVector:
    sizes = [len(peer.cue) for peer in peers]
    return projections[sizes.index(max(sizes))]


def _own(field: DonorField, index: SiteIndex, rule: TeachingRule) -> FloatVector:
    view = field.views[index]
    local = _project(view, view)
    match rule:
        case TeachingRule.LOCAL:
            groups = gap_cut(local)
        case TeachingRule.SOFT_LOCAL:
            groups = local.astype(np.float64)
        case TeachingRule.DISTILL:
            provider = RotationLab(rotation=field.rotation, lab=view.lab)
            groups = cross_fitted_scores(view.hosts, standardize(view.cue), provider)
        case _:
            groups = guarded_group(view, field, study_config().budget.donors).groups
    return groups


def _paired(field: DonorField, index: SiteIndex, rule: TeachingRule) -> FloatVector:
    first, second = (_project(field.views[index], peer) for peer in _peers(field, index))
    match rule:
        case TeachingRule.PEER:
            groups = gap_cut(first + second)
        case TeachingRule.LARGEST:
            groups = gap_cut(_largest(_peers(field, index), (first, second)))
        case TeachingRule.INTERSECT:
            groups = peer_agreement(first, second)
        case _:
            groups = (first + second).astype(np.float64)
    return groups


def _field(field: DonorField, index: SiteIndex, rule: TeachingRule) -> FloatVector:
    match rule:
        case TeachingRule.PEER | TeachingRule.LARGEST | TeachingRule.INTERSECT | TeachingRule.SOFT:
            return _paired(field, index, rule)
        case TeachingRule.CUE | TeachingRule.RANKS | TeachingRule.HYBRID:
            raise DataIntegrityError(f"The {rule} target has no host field to mix in")
        case _:
            return _own(field, index, rule)


@step
def cue_target(cue: FloatVector, rule: TeachingRule) -> FloatVector:
    match rule:
        case TeachingRule.RANKS:
            target = standardize(mean_ranks(cue))
        case TeachingRule.HYBRID:
            target = _mixed(cue, mean_ranks(cue))
        case _:
            target = standardize(standardize(cue))
    return target


@step
def site_target(field: DonorField, index: SiteIndex, rule: TeachingRule) -> FloatVector:
    cue = field.views[index].cue
    match rule:
        case TeachingRule.CUE | TeachingRule.RANKS | TeachingRule.HYBRID:
            return cue_target(cue, rule)
        case TeachingRule.PAIR:
            return standardize(_field(field, index, rule))
        case _:
            return _mixed(cue, _field(field, index, rule))
