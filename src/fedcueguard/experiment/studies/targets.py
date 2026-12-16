import numpy as np

from fedcueguard.core.cue import mean_ranks, standardize
from fedcueguard.core.partition import gap_cut, peer_agreement
from fedcueguard.experiment.support import Sites
from fedcueguard.learning.forest import cross_fitted_scores
from fedcueguard.protocol.donor import SiteView
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    DataIntegrityError,
    FloatVector,
    IntVector,
    Rotation,
    RotationLab,
    SiteIndex,
    TeachingRule,
)


def _mixed(cue: FloatVector, field: FloatVector) -> FloatVector:
    return standardize(standardize(standardize(cue)) + standardize(field))


def _project(view: SiteView, source: SiteView) -> IntVector:
    return view.hosts.astype(np.int64) @ source.moment


def _peers(sites: Sites, index: SiteIndex) -> list[SiteView]:
    return [view for position, view in enumerate(sites.views) if position != index]


def _field(sites: Sites, index: SiteIndex, rule: TeachingRule, rotation: Rotation) -> FloatVector:
    view = sites.views[index]
    first, second = (_project(view, peer) for peer in _peers(sites, index))
    local = _project(view, view)
    match rule:
        case TeachingRule.LOCAL:
            field = gap_cut(local)
        case TeachingRule.PEER:
            field = gap_cut(first + second)
        case TeachingRule.LARGEST:
            peers = _peers(sites, index)
            largest = max(range(len(peers)), key=lambda position: len(peers[position].cue))
            field = gap_cut((first, second)[largest])
        case TeachingRule.DISTILL:
            provider = RotationLab(rotation=rotation, lab=view.lab)
            field = cross_fitted_scores(view.hosts, standardize(view.cue), provider)
        case TeachingRule.INTERSECT:
            field = peer_agreement(first, second)
        case TeachingRule.SOFT:
            field = (first + second).astype(np.float64)
        case TeachingRule.SOFT_LOCAL:
            field = local.astype(np.float64)
        case TeachingRule.CUE | TeachingRule.RANKS:
            raise DataIntegrityError(f"The {rule} target has no host field to mix in")
    return field


@step
def site_target(
    sites: Sites, index: SiteIndex, rule: TeachingRule, rotation: Rotation
) -> FloatVector:
    cue = sites.views[index].cue
    match rule:
        case TeachingRule.CUE:
            return standardize(standardize(cue))
        case TeachingRule.RANKS:
            return standardize(mean_ranks(cue))
        case _:
            return _mixed(cue, _field(sites, index, rule, rotation))
