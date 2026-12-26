from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport
from fedcueguard.evaluation.reweighting import reweighted_coverage
from fedcueguard.experiment.compact import (
    CompactContext,
    fit_proxies,
    layout_data,
    rotation_context,
)
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.studies.uncertainty import component_labels
from fedcueguard.experiment.support import passed_senders, rotation_support
from fedcueguard.protocol.donor import DonorField, proxy_groups
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.types import (
    Accounting,
    BoolVector,
    CompactVariant,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    GroupRule,
    IntVector,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    Repetition,
    Rotation,
    Share,
    SplitRole,
    Switch,
)


class Estimate(FrozenRecord):
    variant: CompactVariant
    observed: Share
    draws: tuple[Share, ...]


class PanelResult(FrozenRecord):
    rotation: Rotation
    supported: Switch
    benign: ItemCount
    positive: ItemCount
    estimates: tuple[Estimate, ...]


class SensitivityReport(FrozenRecord):
    all: tuple[PanelResult, ...]
    unused: tuple[PanelResult, ...]


@dataclass(frozen=True, slots=True)
class _Panel:
    benign: BoolVector
    lengths: IntVector
    windows: BoolVector
    weights: FloatMatrix


def _scores(context: CompactContext) -> dict[CompactVariant, list[FloatVector]]:
    rules = study_config().compact
    field = DonorField(context.sites.views, context.passed, context.rotation)
    selected = (
        rules.released,
        CompactVariant(
            rule=GroupRule.LOCAL_HOST, accounting=Accounting.EXPOSURE, donors=ItemCount(0)
        ),
        CompactVariant(
            rule=GroupRule.DONOR, accounting=Accounting.WINDOW, donors=rules.released.donors
        ),
    )
    groups = {variant: proxy_groups(field, variant, context.sites.panels) for variant in selected}
    scores: dict[CompactVariant, list[FloatVector]] = {variant: [] for variant in groups}
    for offset in range(rules.layouts):
        data = layout_data(context, Repetition(rules.first_layout + offset))
        for variant, proxies in groups.items():
            fitted = fit_proxies(context, data, proxies, variant.accounting)
            scores[variant].append(fitted.scores)
    return scores


def _estimate(panel: _Panel, variant: CompactVariant, scores: list[FloatVector]) -> Estimate:
    draws = np.stack(
        [
            reweighted_coverage(
                values[: panel.windows.size][panel.windows],
                panel.lengths,
                panel.benign,
                panel.weights,
            )
            for values in scores
        ]
    ).mean(axis=0)
    return Estimate(
        variant=variant,
        observed=Share(draws.item(0)),
        draws=tuple(Share(value.item()) for value in draws[1:].flat),
    )


def _panel_result(
    context: CompactContext,
    scores: dict[CompactVariant, list[FloatVector]],
    weights: FloatMatrix,
    keep: BoolVector,
) -> PanelResult:
    held = context.held
    panel = _Panel(
        held.benign[keep], held.lengths[keep], np.repeat(keep, held.lengths), weights[:, keep]
    )
    benign = ItemCount(panel.benign.sum(dtype=np.int64).item())
    positive = ItemCount(panel.benign.size - benign)
    supported = Switch(
        min(benign, positive, held.calibration.size) >= study_config().evaluation.support_minimum
    )
    estimates = (
        tuple(_estimate(panel, variant, values) for variant, values in scores.items())
        if supported
        else ()
    )
    return PanelResult(
        rotation=context.rotation,
        supported=supported,
        benign=benign,
        positive=positive,
        estimates=estimates,
    )


@stage
def sensitivity_report(programs: Programs, splits: SplitReport) -> SensitivityReport:
    rules = study_config().uncertainty
    screen = screen_senders(programs, splits)
    owner = component_labels(programs)
    adapted = np.concatenate(
        [owner[programs.rows_of(m.roles[SplitRole.ADAPT])] for m in splits.manifests]
    )
    samples = np.random.default_rng(rules.seed).exponential(size=(rules.draws, splits.components))
    full: list[PanelResult] = []
    unused: list[PanelResult] = []
    for manifest in splits.manifests:
        passed = frozenset(passed_senders(screen, manifest.rotation))
        context = rotation_context(programs, manifest, passed)
        labels = owner[programs.rows_of(manifest.roles[SplitRole.TEST])]
        weights = np.vstack([np.ones(labels.size), samples[:, labels]])
        scores = _scores(context) if rotation_support(programs, manifest).supported else {}
        full.append(_panel_result(context, scores, weights, np.ones(labels.size, dtype=np.bool_)))
        unused.append(_panel_result(context, scores, weights, ~np.isin(labels, adapted)))
    emit(
        LogLevel.INFO,
        LogEvent.SENSITIVITY_EVALUATED,
        {LogField.DRAWS: rules.draws, LogField.TOTAL: ItemCount(len(full))},
    )
    return SensitivityReport(all=tuple(full), unused=tuple(unused))
