import numpy as np
import pytest

from fedcueguard.core.moments import fixed_point_moment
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
from fedcueguard.protocol.donor import (
    DonorField,
    ProxyGroups,
    SiteView,
    guarded_group,
    proxy_groups,
    ungated_groups,
)
from fedcueguard.types import (
    Accounting,
    Architecture,
    CompactVariant,
    FloatMatrix,
    FloatVector,
    GroupRule,
    ItemCount,
    Membership,
    Panels,
    Rotation,
    Seed,
    Switch,
    TargetSource,
)

ROTATION = Rotation(seed=Seed(41), recipient=Architecture.ARM)
LABS = (Architecture.MIPS, Architecture.MIPSEL, Architecture.X86)


def _lab(programs: int, strength: float, seed: int) -> tuple[FloatVector, FloatMatrix]:
    generator = np.random.default_rng(seed)
    hosts = generator.integers(0, 2, size=(programs, 4)).astype(np.float64)
    return strength * hosts[:, 0] + generator.random(programs), hosts


def _views(sizes: tuple[int, int, int], strength: float = 5.0) -> list[SiteView]:
    views: list[SiteView] = []
    for seed, (lab, size) in enumerate(zip(LABS, sizes, strict=True)):
        cue, hosts = _lab(size, strength, seed)
        views.append(SiteView(lab, cue, hosts, fixed_point_moment(cue, hosts)))
    return views


def guarded_groups(
    views: list[SiteView], passed: frozenset[Architecture], rotation: Rotation, count: ItemCount
) -> list[ProxyGroups]:
    field = DonorField(views, passed, rotation)
    return [guarded_group(site, field, count) for site in views]


def test_a_site_takes_the_largest_other_site_that_passed_its_own_check() -> None:
    views = _views((60, 70, 90))
    found = guarded_groups(views, frozenset(LABS), ROTATION, ItemCount(1))
    assert [item.decision.donors for item in found] == [
        (Architecture.X86,),
        (Architecture.X86,),
        (Architecture.MIPSEL,),
    ]
    assert all(item.decision.source is TargetSource.PARTITION for item in found)
    assert all(item.payload > 0 for item in found)
    np.testing.assert_array_equal(found[0].groups, views[0].hosts[:, 0])


def test_two_donors_are_used_in_order_of_size() -> None:
    found = guarded_groups(_views((60, 70, 90)), frozenset(LABS), ROTATION, ItemCount(2))
    assert found[0].decision.donors == (Architecture.X86, Architecture.MIPSEL)
    assert found[0].payload > 0


def test_a_site_that_failed_its_own_check_gets_no_donor_and_uses_its_traffic() -> None:
    views = _views((60, 70, 90))
    passed = frozenset({Architecture.MIPSEL, Architecture.X86})
    found = guarded_groups(views, passed, ROTATION, ItemCount(1))
    assert found[0].decision.donors == ()
    assert found[0].decision.source is TargetSource.NO_PEER
    np.testing.assert_array_equal(found[0].groups, traffic_groups(views[0].cue))
    assert found[1].decision.donors == (Architecture.X86,)


def test_a_donor_that_the_local_traffic_does_not_support_is_rejected() -> None:
    views = _views((60, 70, 90), strength=0.0)
    found = guarded_groups(views, frozenset(LABS), ROTATION, ItemCount(1))
    assert all(item.decision.source is TargetSource.REJECTED for item in found)
    np.testing.assert_array_equal(found[0].groups, traffic_groups(views[0].cue))


def _variant(rule: GroupRule, donors: int = 0) -> CompactVariant:
    return CompactVariant(rule=rule, accounting=Accounting.EXPOSURE, donors=ItemCount(donors))


def _panels(views: list[SiteView]) -> list[Panels]:
    return [
        Panels(
            np.stack([view.cue - view.cue.mean(), view.cue**2], axis=1),
            np.ones(len(view.cue), dtype=np.int64),
        )
        for view in views
    ]


def test_the_donor_variant_reports_which_sites_took_a_supported_donor() -> None:
    views = _views((60, 70, 90))
    field = DonorField(views, frozenset({Architecture.MIPSEL, Architecture.X86}), ROTATION)
    found = proxy_groups(field, _variant(GroupRule.DONOR, 1), _panels(views))
    assert [item.accepted for item in found] == [0, 1, 1]
    np.testing.assert_array_equal(found[0].groups, traffic_groups(views[0].cue))


def _alone(rule: GroupRule, view: SiteView, panel: Panels) -> FloatVector:
    match rule:
        case GroupRule.LOCAL_HOST:
            return gap_cut(view.hosts.astype(np.int64) @ view.moment)
        case GroupRule.TWO_MEANS:
            return traffic_groups(view.cue)
        case GroupRule.ABOVE_MEAN:
            return above_mean_groups(view.cue)
        case GroupRule.BINARY_KMEANS:
            return kmeans_groups(program_means(presence(panel)), view.cue, ROTATION.seed)
        case GroupRule.CONTINUOUS_KMEANS:
            return kmeans_groups(program_means(signed_log(panel)), view.cue, ROTATION.seed)
        case _:
            return above_median_groups(view.cue)


@pytest.mark.parametrize(
    "rule",
    [
        GroupRule.LOCAL_HOST,
        GroupRule.TWO_MEANS,
        GroupRule.ABOVE_MEAN,
        GroupRule.ABOVE_MEDIAN,
        GroupRule.BINARY_KMEANS,
        GroupRule.CONTINUOUS_KMEANS,
    ],
)
def test_the_donor_free_rules_use_only_the_site_itself(rule: GroupRule) -> None:
    views = _views((60, 70, 90))
    field = DonorField(views, frozenset(LABS), ROTATION)
    panels = _panels(views)
    found = proxy_groups(field, _variant(rule), panels)
    for view, panel, item in zip(views, panels, found, strict=True):
        np.testing.assert_array_equal(item.groups, _alone(rule, view, panel))
        assert item.accepted == 0


@pytest.mark.parametrize("rule", [GroupRule.PRIVILEGED_TEACHER, GroupRule.TRAFFIC_TEACHER])
def test_a_teacher_rule_gives_binary_groups_of_the_site_size(rule: GroupRule) -> None:
    views = _views((60, 70, 90))
    field = DonorField(views, frozenset(LABS), ROTATION)
    for view, item in zip(views, proxy_groups(field, _variant(rule), _panels(views)), strict=True):
        assert item.groups.shape == view.cue.shape
        assert np.all(np.isin(item.groups, [0.0, 1.0]))


def test_the_ungated_rule_always_follows_the_largest_other_site_without_any_check() -> None:
    views = _views((60, 70, 90))
    found = ungated_groups(views, ROTATION)
    expected = [
        gap_cut(views[0].hosts.astype(np.int64) @ views[2].moment),
        gap_cut(views[1].hosts.astype(np.int64) @ views[2].moment),
        gap_cut(views[2].hosts.astype(np.int64) @ views[1].moment),
    ]
    for item, groups in zip(found, expected, strict=True):
        np.testing.assert_array_equal(item.groups, groups)
        assert item.accepted


def test_adaptive_donor_uses_external_cut_only_when_its_high_group_is_the_majority() -> None:
    generator = np.random.default_rng(11)
    # Site 0 has skewed positives (75% in col 0); sites 1 and 2 are balanced (50% in col 0)
    skewed_hosts = np.zeros((80, 4), dtype=np.float64)
    skewed_hosts[:60, 0] = 1.0
    skewed_hosts[:, 1] = generator.integers(0, 2, size=80)
    skewed_cue = 5.0 * skewed_hosts[:, 0] + generator.random(80)

    bal1_cue, bal1_hosts = _lab(90, 5.0, 1)
    bal2_cue, bal2_hosts = _lab(100, 5.0, 2)
    # Force balanced sites to have <= 50% in high group
    bal1_hosts[:50, 0] = 0.0
    bal1_hosts[50:, 0] = 1.0
    bal1_cue = 5.0 * bal1_hosts[:, 0] + generator.random(90)
    bal2_hosts[:55, 0] = 0.0
    bal2_hosts[55:, 0] = 1.0
    bal2_cue = 5.0 * bal2_hosts[:, 0] + generator.random(100)

    views = [
        SiteView(
            Architecture.MIPS,
            skewed_cue,
            skewed_hosts,
            fixed_point_moment(skewed_cue, skewed_hosts),
        ),
        SiteView(
            Architecture.MIPSEL, bal1_cue, bal1_hosts, fixed_point_moment(bal1_cue, bal1_hosts)
        ),
        SiteView(Architecture.X86, bal2_cue, bal2_hosts, fixed_point_moment(bal2_cue, bal2_hosts)),
    ]
    field = DonorField(views, frozenset(LABS), ROTATION)
    found = proxy_groups(field, _variant(GroupRule.ADAPTIVE_DONOR, 1), _panels(views))
    assert [item.accepted for item in found] == [Switch(1), Switch(0), Switch(0)]
    np.testing.assert_array_equal(found[0].groups, skewed_hosts[:, 0])
    np.testing.assert_array_equal(
        found[1].groups, gap_cut(bal1_hosts.astype(np.int64) @ views[1].moment)
    )
    np.testing.assert_array_equal(
        found[2].groups, gap_cut(bal2_hosts.astype(np.int64) @ views[2].moment)
    )


def test_constant_cue_fallback_returns_undecided_without_crashing() -> None:
    views = _views((60, 70, 90))
    flat_cue = np.ones_like(views[0].cue)
    flat_site = SiteView(
        views[0].lab, flat_cue, views[0].hosts, fixed_point_moment(flat_cue, views[0].hosts)
    )
    changed_views = [flat_site, views[1], views[2]]
    field = DonorField(changed_views, frozenset(), ROTATION)
    fallback = guarded_group(flat_site, field, ItemCount(1))
    assert fallback.decision.source is TargetSource.NO_PEER
    np.testing.assert_array_equal(
        fallback.groups, np.full(flat_cue.size, Membership.UNDECIDED, dtype=np.float64)
    )
    adaptive = proxy_groups(field, _variant(GroupRule.ADAPTIVE_DONOR, 1), _panels(changed_views))
    assert adaptive[0].accepted == 0
    np.testing.assert_array_equal(
        adaptive[0].groups, np.full(flat_cue.size, Membership.UNDECIDED, dtype=np.float64)
    )
