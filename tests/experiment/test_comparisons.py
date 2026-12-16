import numpy as np
import pytest

from fedcueguard.core.cue import mean_ranks
from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.partition import gap_cut
from fedcueguard.core.receiver import receive
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.comparisons import rule_targets, traffic_indicators
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.teach import ProviderTeaching, teach_providers
from fedcueguard.types import Architecture, ComparisonRule, TargetSource
from tests.support.tables import write_reproducible_tables, z_scores


def test_traffic_indicators_are_presence_then_three_within_lab_quartiles() -> None:
    means = np.arange(5, dtype=np.float64).reshape(-1, 1)
    assert traffic_indicators(means).tolist() == [
        [0, 0, 0, 0],
        [1, 0, 0, 0],
        [1, 1, 0, 0],
        [1, 1, 1, 0],
        [1, 1, 1, 1],
    ]


def test_each_rule_changes_only_where_the_peer_evidence_comes_from() -> None:
    _ = write_reproducible_tables()
    programs = load_programs()
    splits = reproduce_splits(programs)
    teaching = teach_providers(programs, splits, screen_senders(programs, splits))
    manifest, taught = splits.manifests[0], teaching.results[0]
    others = tuple(lab for lab in manifest.roles if isinstance(lab, Architecture))
    others = tuple(lab for lab in others if lab is not taught.provider.lab)
    item = ProviderTeaching(provider=taught.provider, peers=others, outcome=taught.outcome)
    targets = rule_targets(programs, manifest, item).targets
    members = {lab: programs.rows_of(manifest.roles.get(lab, ())) for lab in Architecture}
    own = members[item.provider.lab]
    cue, hosts = programs.cues[own], programs.hosts[own]
    assert targets[ComparisonRule.FEDCUEGUARD] == item.outcome.target
    assert np.array(targets[ComparisonRule.LOCAL_RANKS]) == pytest.approx(
        z_scores(mean_ranks(z_scores(cue)))
    )
    groups = gap_cut(hosts.astype(np.int64) @ fixed_point_moment(cue, hosts))
    assert np.array(targets[ComparisonRule.LOCAL_GROUPING]) == pytest.approx(
        z_scores(z_scores(groups) + z_scores(cue))
    )
    largest = max(item.peers, key=lambda lab: members[lab].size)
    moment = fixed_point_moment(programs.cues[members[largest]], programs.hosts[members[largest]])
    expected = receive(cue, hosts, [moment], item.provider).target
    assert targets[ComparisonRule.LARGEST_PEER] == expected
    views = {
        lab: traffic_indicators(
            programs.panels_of(rows).windows.reshape(len(rows), 2, -1).mean(axis=1)
        )
        for lab, rows in members.items()
        if len(rows)
    }
    moments = [fixed_point_moment(programs.cues[members[lab]], views[lab]) for lab in item.peers]
    summarized = receive(cue, views[item.provider.lab], moments, item.provider)
    assert summarized.source is TargetSource.PARTITION
    assert targets[ComparisonRule.TRAFFIC_SUMMARIES] == summarized.target
    assert set(targets) == set(ComparisonRule) - {ComparisonRule.SHARED_ENSEMBLE}
