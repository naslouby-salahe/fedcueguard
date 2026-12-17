from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.sender import screen_sender
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport, build_components
from fedcueguard.evaluation.studies.extensions.generalization import (
    ClusterFoldRow,
    FamilyLeaveOutRow,
    FaultModeRow,
    GeneralizationReport,
)
from fedcueguard.experiment.compact import (
    CompactContext,
    donor_variant,
    fit_proxies,
    layout_data,
    rotation_context,
)
from fedcueguard.experiment.screen import SenderReport, site_cue
from fedcueguard.experiment.support import HeldOut, Sites, passed_senders, rotation_support
from fedcueguard.protocol.donor import DonorField, SiteView, proxy_groups, ungated_groups
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    CorruptionKind,
    DropoutRate,
    FamilyLabel,
    FloatMatrix,
    FoldIndex,
    ItemCount,
    Metric,
    OperatingPoint,
    Panels,
    PermutationStatus,
    Repetition,
    Rotation,
    RotationLab,
    Seed,
    Share,
    Switch,
    TrafficFamily,
)


@dataclass(frozen=True, slots=True)
class _SubsetSplit:
    recipient: Architecture
    train_indices: tuple[tuple[ItemCount, ...], ...]
    cal_indices: tuple[ItemCount, ...]
    test_indices: tuple[ItemCount, ...]


@dataclass(frozen=True, slots=True)
class _SubsetMetrics:
    supported: Switch
    matched_coverage: Share
    tail_coverage: Share
    false_alerts: Share


@dataclass(frozen=True, slots=True)
class _FaultModeSpec:
    kind: CorruptionKind
    rate: DropoutRate


def _or_zero(value: Share | None) -> Share:
    return Share(0.0) if value is None else value


def _zero_metrics() -> _SubsetMetrics:
    zero = Share(0.0)
    return _SubsetMetrics(Switch(0), zero, zero, zero)


def _build_sites(
    programs: Programs,
    peers: Sequence[Architecture],
    train_indices: tuple[tuple[ItemCount, ...], ...],
) -> Sites:
    views: list[SiteView] = []
    panels: list[Panels] = []
    for lab, row_items in zip(peers, train_indices, strict=True):
        rows = np.array(row_items, dtype=np.intp)
        cue = site_cue(programs, rows)
        hosts = programs.hosts[rows]
        views.append(SiteView(lab, cue, hosts, fixed_point_moment(cue, hosts)))
        panels.append(programs.panels_of(rows))
    return Sites(tuple(views), tuple(panels))


def _evaluate_subset(programs: Programs, split: _SubsetSplit) -> _SubsetMetrics:
    if (
        not split.cal_indices
        or not split.test_indices
        or any(not rows for rows in split.train_indices)
    ):
        return _zero_metrics()
    peers = [lab for lab in Architecture if lab is not split.recipient]
    sites = _build_sites(programs, peers, split.train_indices)
    test_panel = programs.panels_of(np.array(split.test_indices, dtype=np.intp))
    cal_panel = programs.panels_of(np.array(split.cal_indices, dtype=np.intp))
    benign = np.array(
        [programs.hashes[idx] in programs.benign for idx in split.test_indices], dtype=np.bool_
    )
    if not np.any(benign) or np.all(benign):
        return _zero_metrics()
    held = HeldOut(
        np.concatenate([test_panel.windows, cal_panel.windows]),
        test_panel.lengths,
        cal_panel.lengths,
        benign,
        None,
    )
    seed = Seed(study_config().calibration_curve.seed)
    context = CompactContext(
        Rotation(seed=seed, recipient=split.recipient), sites, held, frozenset(peers)
    )
    field = DonorField(sites.views, frozenset(peers), context.rotation)
    proxies = proxy_groups(field, donor_variant(), sites.panels)
    repetition = Repetition(study_config().compact.first_layout)
    fitted = fit_proxies(
        context, layout_data(context, repetition), proxies, donor_variant().accounting
    )
    matched = fitted.fit.metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]
    tail = fitted.fit.metrics[OperatingPoint.POPULATION_TAIL][Metric.COVERAGE]
    fpr = fitted.fit.metrics[OperatingPoint.POPULATION_TAIL][Metric.FALSE_ALERTS]
    benign_count = benign.sum(dtype=np.int64).item()
    supported = Switch(
        min(len(split.cal_indices), benign_count, benign.size - benign_count)
        >= study_config().evaluation.support_minimum
    )
    return _SubsetMetrics(
        supported=supported,
        matched_coverage=_or_zero(matched),
        tail_coverage=_or_zero(tail),
        false_alerts=_or_zero(fpr),
    )


def _lofo_split(programs: Programs, family: FamilyLabel, recipient: Architecture) -> _SubsetSplit:
    peers = [lab for lab in Architecture if lab is not recipient]
    train_indices = tuple(
        tuple(
            ItemCount(idx)
            for idx in range(len(programs.hashes))
            if programs.architectures[idx] is lab and programs.families[idx] != family
        )
        for lab in peers
    )
    rec_benign = [
        ItemCount(idx)
        for idx in range(len(programs.hashes))
        if programs.architectures[idx] is recipient and programs.hashes[idx] in programs.benign
    ]
    mid = len(rec_benign) // 2
    cal_indices = tuple(rec_benign[:mid])
    rec_mal = [
        ItemCount(idx)
        for idx in range(len(programs.hashes))
        if programs.architectures[idx] is recipient and programs.families[idx] == family
    ]
    return _SubsetSplit(recipient, train_indices, cal_indices, (*rec_benign[mid:], *rec_mal))


def _lofo_rows(programs: Programs) -> tuple[FamilyLeaveOutRow, ...]:
    families = sorted({fam for fam in programs.families if fam != TrafficFamily.BENIGN})
    rows: list[FamilyLeaveOutRow] = []
    for family in families:
        for recipient in Architecture:
            result = _evaluate_subset(programs, _lofo_split(programs, family, recipient))
            rows.append(
                FamilyLeaveOutRow(
                    family=family,
                    recipient=recipient,
                    supported=result.supported,
                    matched_coverage=result.matched_coverage,
                    tail_coverage=result.tail_coverage,
                    false_alerts=result.false_alerts,
                )
            )
    return tuple(rows)


def _fold_train_indices(
    programs: Programs, fold_of: Sequence[FoldIndex], fold: FoldIndex, lab: Architecture
) -> tuple[ItemCount, ...]:
    return tuple(
        ItemCount(idx)
        for idx in range(len(programs.hashes))
        if fold_of[idx] != fold and programs.architectures[idx] is lab
    )


def _cluster_split(
    programs: Programs, fold_of: Sequence[FoldIndex], fold: FoldIndex, recipient: Architecture
) -> _SubsetSplit:
    peers = [lab for lab in Architecture if lab is not recipient]
    train_indices = tuple(_fold_train_indices(programs, fold_of, fold, lab) for lab in peers)
    held_ben = [
        ItemCount(idx)
        for idx in range(len(programs.hashes))
        if fold_of[idx] == fold
        and programs.architectures[idx] is recipient
        and programs.hashes[idx] in programs.benign
    ]
    mid = len(held_ben) // 2
    held_mal = [
        ItemCount(idx)
        for idx in range(len(programs.hashes))
        if fold_of[idx] == fold
        and programs.architectures[idx] is recipient
        and programs.hashes[idx] not in programs.benign
    ]
    return _SubsetSplit(
        recipient, train_indices, tuple(held_ben[:mid]), (*held_ben[mid:], *held_mal)
    )


def _cluster_rows(programs: Programs) -> tuple[ClusterFoldRow, ...]:
    components = build_components(programs)
    folds = study_config().generalization.cluster_folds
    fold_of = [FoldIndex(0) for _ in programs.hashes]
    for comp_idx, group in enumerate(components):
        assigned = FoldIndex(comp_idx % folds)
        for prog_idx in group:
            fold_of[prog_idx] = assigned
    rows: list[ClusterFoldRow] = []
    for fold_num in range(folds):
        fold = FoldIndex(fold_num)
        for recipient in Architecture:
            result = _evaluate_subset(programs, _cluster_split(programs, fold_of, fold, recipient))
            rows.append(
                ClusterFoldRow(
                    fold=fold,
                    recipient=recipient,
                    supported=result.supported,
                    matched_coverage=result.matched_coverage,
                    tail_coverage=result.tail_coverage,
                    false_alerts=result.false_alerts,
                )
            )
    return tuple(rows)


def _corrupt_hosts(
    hosts: FloatMatrix, kind: CorruptionKind, rate: DropoutRate, rng: np.random.Generator
) -> FloatMatrix:
    match kind:
        case CorruptionKind.SHUFFLE:
            return rng.permutation(hosts)
        case CorruptionKind.SIGN_FLIP:
            return 1 - hosts
        case CorruptionKind.PARTIAL_SHUFFLE:
            cloned = hosts.copy()
            count = max(1, round(rate * len(cloned)))
            cloned[:count] = rng.permutation(cloned[:count])
            return cloned
        case CorruptionKind.MISSING_SYSCALLS:
            cloned = hosts.copy()
            cols = max(1, round(rate * len(cloned.T)))
            chosen = rng.choice(len(cloned.T), size=cols, replace=False)
            cloned[:, chosen] = 0
            return cloned


def _corrupted_site(
    view: SiteView, kind: CorruptionKind, rate: DropoutRate, seed: Seed
) -> SiteView:
    rng = np.random.default_rng(seed)
    hosts = _corrupt_hosts(view.hosts, kind, rate, rng)
    return SiteView(
        lab=view.lab, cue=view.cue, hosts=hosts, moment=fixed_point_moment(view.cue, hosts)
    )


def _fault_mode_row(
    programs: Programs,
    splits: SplitReport,
    screen: SenderReport,
    spec: _FaultModeSpec,
) -> FaultModeRow:
    variant = donor_variant()
    repetition = Repetition(study_config().compact.first_layout)
    ungated_vals: list[Share] = []
    screened_vals: list[Share] = []
    fallbacks = 0
    total = 0
    for manifest in splits.manifests:
        if not rotation_support(programs, manifest).supported:
            continue
        passed = frozenset(passed_senders(screen, manifest.rotation))
        context = rotation_context(programs, manifest, passed)
        data = layout_data(context, repetition)
        corrupted = _corrupted_site(
            context.sites.views[0], spec.kind, spec.rate, manifest.rotation.seed
        )
        views = (corrupted, *context.sites.views[1:])
        kept = frozenset(
            view.lab
            for view in views
            if screen_sender(
                view.cue, view.hosts, RotationLab(rotation=manifest.rotation, lab=view.lab)
            ).status
            is PermutationStatus.PASSED
        )
        ungated = ungated_groups(views, context.rotation)
        gated = proxy_groups(
            DonorField(views, kept, context.rotation), variant, context.sites.panels
        )
        u_cov = fit_proxies(context, data, ungated, variant.accounting).fit.metrics[
            OperatingPoint.RANKING
        ][Metric.MATCHED_COVERAGE]
        s_cov = fit_proxies(context, data, gated, variant.accounting).fit.metrics[
            OperatingPoint.RANKING
        ][Metric.MATCHED_COVERAGE]
        ungated_vals.append(Share(0.0) if u_cov is None else u_cov)
        screened_vals.append(Share(0.0) if s_cov is None else s_cov)
        fallbacks += sum(1 for item in gated if not item.accepted)
        total += len(gated)
    return FaultModeRow(
        kind=spec.kind,
        rate=spec.rate,
        corrupted=ItemCount(1),
        ungated_coverage=Share(fmean(ungated_vals)) if ungated_vals else Share(0.0),
        screened_coverage=Share(fmean(screened_vals)) if screened_vals else Share(0.0),
        fallback_rate=Share(fallbacks / max(1, total)),
    )


def _fault_mode_specs() -> tuple[_FaultModeSpec, ...]:
    rules = study_config().generalization
    specs: list[_FaultModeSpec] = [
        _FaultModeSpec(CorruptionKind.SHUFFLE, DropoutRate(1.0)),
        _FaultModeSpec(CorruptionKind.SIGN_FLIP, DropoutRate(1.0)),
    ]
    specs.extend(
        _FaultModeSpec(CorruptionKind.PARTIAL_SHUFFLE, rate) for rate in rules.partial_rates
    )
    specs.extend(
        _FaultModeSpec(CorruptionKind.MISSING_SYSCALLS, rate) for rate in rules.dropout_rates
    )
    return tuple(specs)


@step
def evaluate_generalization(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> GeneralizationReport:
    return GeneralizationReport(
        lofo_rows=_lofo_rows(programs),
        cluster_rows=_cluster_rows(programs),
        fault_rows=tuple(
            _fault_mode_row(programs, splits, screen, spec) for spec in _fault_mode_specs()
        ),
    )
