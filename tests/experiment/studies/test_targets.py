import numpy as np
import pytest

from fedcueguard.core.cue import mean_ranks, standardize
from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.partition import gap_cut, peer_agreement
from fedcueguard.experiment.studies.targets import site_target
from fedcueguard.experiment.support import Sites
from fedcueguard.learning.forest import cross_fitted_scores
from fedcueguard.protocol.donor import SiteView
from fedcueguard.types import (
    Architecture,
    FloatVector,
    Panels,
    Rotation,
    RotationLab,
    Seed,
    SiteIndex,
    TeachingRule,
)

ROTATION = Rotation(seed=Seed(41), recipient=Architecture.ARM)
LABS = (Architecture.MIPS, Architecture.MIPSEL, Architecture.X86)


def _sites() -> Sites:
    views: list[SiteView] = []
    for seed, (lab, size) in enumerate(zip(LABS, (60, 90, 70), strict=True)):
        generator = np.random.default_rng(seed)
        hosts = generator.integers(0, 2, size=(size, 5)).astype(np.float64)
        cue = 4 * hosts[:, 0] + hosts[:, 1] + generator.random(size)
        views.append(SiteView(lab, cue, hosts, fixed_point_moment(cue, hosts)))
    panels = tuple(Panels(np.zeros((2, 1)), np.array([1, 1])) for _ in views)
    return Sites(tuple(views), panels, tuple(np.zeros((1, 1)) for _ in views))


def _mixed(cue: FloatVector, field: FloatVector) -> FloatVector:
    return standardize(standardize(standardize(cue)) + standardize(field))


def _projection(sites: Sites, own: int, other: int) -> np.ndarray:
    return sites.views[own].hosts.astype(np.int64) @ sites.views[other].moment


@pytest.mark.parametrize("own", [0, 1, 2])
def test_each_teaching_rule_is_the_cue_mixed_with_the_field_it_names(own: int) -> None:
    sites = _sites()
    cue = sites.views[own].cue
    others = [index for index in range(3) if index != own]
    first, second = (_projection(sites, own, index) for index in others)
    largest = max(others, key=lambda index: len(sites.views[index].cue))
    teacher = cross_fitted_scores(
        sites.views[own].hosts,
        standardize(cue),
        RotationLab(rotation=ROTATION, lab=LABS[own]),
    )
    local = _projection(sites, own, own)
    expected = {
        TeachingRule.CUE: standardize(standardize(cue)),
        TeachingRule.RANKS: standardize(mean_ranks(cue)),
        TeachingRule.LOCAL: _mixed(cue, gap_cut(local)),
        TeachingRule.PEER: _mixed(cue, gap_cut(first + second)),
        TeachingRule.LARGEST: _mixed(cue, gap_cut(_projection(sites, own, largest))),
        TeachingRule.DISTILL: _mixed(cue, teacher),
        TeachingRule.INTERSECT: _mixed(cue, peer_agreement(first, second)),
        TeachingRule.SOFT: _mixed(cue, (first + second).astype(np.float64)),
        TeachingRule.SOFT_LOCAL: _mixed(cue, local.astype(np.float64)),
    }
    for rule, target in expected.items():
        np.testing.assert_allclose(
            site_target(sites, SiteIndex(own), rule, ROTATION), target, atol=1e-12
        )
