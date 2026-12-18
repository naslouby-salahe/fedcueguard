from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.sender import screen_sender
from fedcueguard.experiment.adaptive.fit import external_adaptive_spec, fit_adaptive_model
from fedcueguard.experiment.compact import donor_variant
from fedcueguard.learning.adaptive_ferns import evaluate_oof_utility, reference_masses
from fedcueguard.learning.calibration import run_maxima
from fedcueguard.learning.stream_calibration import (
    ScoredRuns,
    StreamPolicySpec,
    evaluate_stream_policy,
)
from fedcueguard.protocol.detector import adaptive_detector_scores
from fedcueguard.protocol.donor import DonorField, SiteView, proxy_groups
from fedcueguard.types import (
    Architecture,
    BoolVector,
    CalibrationPolicy,
    DataIntegrityError,
    ExternalCohort,
    ExternalSite,
    FloatVector,
    ItemCount,
    Panels,
    PermutationStatus,
    Rotation,
    RotationLab,
    Seed,
    Share,
    Supervision,
    Switch,
    Unit,
)


@dataclass(frozen=True, slots=True)
class LosoSite:
    cohort: ExternalCohort
    train_sites: Sequence[ExternalSite]
    train_panels: list[Panels]
    ben_refs: list[np.ndarray]
    references: list[BoolVector]
    test_panel: Panels
    cal_panel: Panels
    all_windows: np.ndarray
    test_ben: BoolVector
    seed: Seed
    rec_arch: Architecture


@dataclass(frozen=True, slots=True)
class Transfer:
    groups: list[FloatVector]
    accepted: ItemCount
    cost: ItemCount


def host_groups(loso: LosoSite, cues: Sequence[FloatVector]) -> Transfer:
    rotation = Rotation(seed=loso.seed, recipient=loso.rec_arch)
    labs = [lab for lab in Architecture if lab is not loso.rec_arch]
    views: list[SiteView] = []
    for lab, site, cue in zip(labs, loso.train_sites, cues, strict=True):
        if site.hosts is None:
            raise DataIntegrityError("Paired host observations required")
        views.append(SiteView(lab, cue, site.hosts, fixed_point_moment(cue, site.hosts)))
    passed = frozenset(
        v.lab
        for v in views
        if screen_sender(v.cue, v.hosts, RotationLab(rotation=rotation, lab=v.lab)).status
        is PermutationStatus.PASSED
    )
    proxies = proxy_groups(
        DonorField(tuple(views), passed, rotation), donor_variant(), loso.train_panels
    )
    return Transfer(
        [p.groups for p in proxies],
        ItemCount(sum(p.accepted for p in proxies)),
        ItemCount(sum(p.payload for p in proxies)),
    )


def gated_groups(
    loso: LosoSite, host: list[FloatVector], traffic: list[FloatVector]
) -> list[FloatVector]:
    return [
        evaluate_oof_utility(panel, found, fallback, Seed(loso.seed + index))
        for index, (panel, found, fallback) in enumerate(
            zip(loso.train_panels, host, traffic, strict=True)
        )
    ]


@dataclass(frozen=True, slots=True)
class Scored:
    scores: FloatVector
    calibration: Panels


def adaptive_scores(
    loso: LosoSite, groups: list[FloatVector], boosted: Switch, supervision: Supervision
) -> Scored:
    adaptation = loso.cal_panel if supervision is Supervision.HOST else None
    spec = external_adaptive_spec(loso.seed, boosted)
    masses = [
        reference_masses(found, known) for found, known in zip(groups, loso.references, strict=True)
    ]
    fit = fit_adaptive_model(loso.train_panels, masses, spec, adaptation)
    calibration = fit.calibration or loso.cal_panel
    windows = np.vstack([loso.test_panel.windows, calibration.windows])
    return Scored(adaptive_detector_scores(fit.detector, windows), calibration)


def stream_outcome(loso: LosoSite, scored: Scored) -> tuple[Share, Share]:
    rules = study_config()
    spec = StreamPolicySpec(
        CalibrationPolicy.SLIDING_WINDOW,
        rules.external.stream_window,
        rules.drift.decay_factors[0],
        rules.calibration.aci_step,
    )
    cut = len(loso.test_panel.windows)
    outcome = evaluate_stream_policy(
        spec,
        run_maxima(scored.scores[cut:], scored.calibration.lengths),
        ScoredRuns(scored.scores[:cut], loso.test_panel.lengths),
        loso.test_ben,
    )
    return Share(outcome.false_alerts / Unit.PERCENT), Share(outcome.coverage / Unit.PERCENT)
