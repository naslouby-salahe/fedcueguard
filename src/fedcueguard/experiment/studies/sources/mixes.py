from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest
from fedcueguard.experiment.compact import CompactContext
from fedcueguard.experiment.screen import site_cue
from fedcueguard.protocol.donor import SiteView
from fedcueguard.types import (
    Architecture,
    BoolVector,
    DataIntegrityError,
    FloatVector,
    IntVector,
    ItemCount,
    RotationLab,
    Seed,
    Switch,
)


@dataclass(frozen=True, slots=True)
class Study:
    context: CompactContext
    programs: Programs


@dataclass(frozen=True, slots=True)
class Provider:
    view: SiteView
    rows: IntVector
    positive: BoolVector
    donor: SiteView
    passes: Switch


@dataclass(frozen=True, slots=True)
class Sample:
    view: SiteView
    truth: FloatVector
    rows: IntVector


@dataclass(frozen=True, slots=True)
class Mix:
    positives: ItemCount
    draw: ItemCount


def chosen_programs(
    positive: BoolVector, negatives: ItemCount, positives: ItemCount, stream: Sequence[Seed]
) -> IntVector:
    benign_rows = np.flatnonzero(~positive)
    positive_rows = np.flatnonzero(positive)
    if benign_rows.size < negatives or positive_rows.size < positives:
        raise DataIntegrityError("A source holds too few programs of one class for this mix")
    generator = np.random.default_rng(stream)
    return np.sort(
        np.concatenate(
            [
                generator.permutation(benign_rows)[:negatives],
                generator.permutation(positive_rows)[:positives],
            ]
        )
    )


def site_providers(
    programs: Programs, manifest: SplitManifest, context: CompactContext
) -> list[Provider]:
    return [
        Provider(
            view=view,
            rows=programs.rows_of(manifest.roles[view.lab]),
            positive=np.array(
                [name not in programs.benign for name in manifest.roles[view.lab]], dtype=np.bool_
            ),
            donor=donor,
            passes=Switch(donor.lab in context.passed),
        )
        for view in context.sites.views
        if view.lab is not Architecture.ARM
        for donor in [
            max(
                (other for other in context.sites.views if other.lab is not view.lab),
                key=lambda other: other.cue.size,
            )
        ]
    ]


def stream(lab: RotationLab, draw: ItemCount) -> list[Seed]:
    return [
        lab.rotation.seed,
        Seed(lab.recipient_position()),
        Seed(lab.lab_position()),
        study_config().enrichment.stream,
        Seed(draw),
    ]


def draw_sample(study: Study, provider: Provider, lab: RotationLab, mix: Mix) -> Sample:
    negatives = ItemCount(study_config().enrichment.programs - mix.positives)
    chosen = chosen_programs(provider.positive, negatives, mix.positives, stream(lab, mix.draw))
    rows = provider.rows[chosen]
    cue, hosts = site_cue(study.programs, rows), study.programs.hosts[rows]
    return Sample(
        SiteView(provider.view.lab, cue, hosts, fixed_point_moment(cue, hosts)),
        provider.positive[chosen].astype(np.float64),
        rows,
    )
