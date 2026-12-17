from dataclasses import dataclass
from statistics import fmean

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.cue import extract_cue_mode
from fedcueguard.core.partition import program_means, traffic_groups
from fedcueguard.datasets.external.loader import load_external_dataset
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport
from fedcueguard.evaluation.studies.extensions.external import ExternalModelRow, ExternalReport
from fedcueguard.experiment.compact import (
    CrossSiteCompactSpec,
    cross_site_compact_scores,
    donor_variant,
    layout_data,
    rotation_context,
)
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.studies.forests import (
    CrossSiteForestSpec,
    cross_site_forest_scores,
    transfer_forest_scores,
)
from fedcueguard.experiment.support import measure_panels, passed_senders, rotation_support
from fedcueguard.protocol.donor import DonorField, proxy_groups
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Accounting,
    Architecture,
    BoolVector,
    ColumnIndex,
    CueMode,
    CycleCount,
    ExternalCohort,
    ExternalDataset,
    ExternalModelName,
    ExternalSite,
    FitMetrics,
    ItemCount,
    Metric,
    OperatingPoint,
    Panels,
    Repetition,
    Rotation,
    Seed,
    Share,
    TrafficBucket,
    UploadPrecision,
)


@dataclass(frozen=True, slots=True)
class _ModelConfig:
    model: ExternalModelName
    cycles: CycleCount
    precision: UploadPrecision
    accounting: Accounting | None


@dataclass(frozen=True, slots=True)
class _TransferCompact:
    model: ExternalModelName
    cycles: CycleCount
    precision: UploadPrecision


@dataclass(frozen=True, slots=True)
class _ExternalKey:
    cue: CueMode
    model: ExternalModelName


@dataclass(frozen=True, slots=True)
class _LosoSiteData:
    cohort: ExternalCohort
    train_panels: list[Panels]
    ben_refs: list[np.ndarray]
    test_panel: Panels
    cal_panel: Panels
    all_windows: np.ndarray
    test_ben: BoolVector
    seed: Seed
    rec_arch: Architecture


def _or_zero(value: Share | None) -> Share:
    return Share(0.0) if value is None else value


def _slice_panels(site: ExternalSite, indices: list[ItemCount]) -> Panels:
    starts = np.cumsum(site.panels.lengths) - site.panels.lengths
    slices = [
        site.panels.windows[starts.item(idx) : starts.item(idx) + site.panels.lengths.item(idx)]
        for idx in indices
    ]
    return Panels(np.vstack(slices), site.panels.lengths[indices])


def _cue_columns(cohort: ExternalCohort, mode: CueMode) -> tuple[ColumnIndex, ...]:
    if mode is CueMode.SINGLE_COLUMN:
        name = study_config().contract.network_columns[study_config().cue.column]
        idx = cohort.columns.index(name) if name in cohort.columns else 0
        return (ColumnIndex(idx),)
    found = [
        ColumnIndex(cohort.columns.index(col))
        for col in study_config().cue.columns
        if col in cohort.columns
    ]
    return tuple(found) if found else tuple(ColumnIndex(idx) for idx in range(len(cohort.columns)))


def _record_metrics(
    store: dict[_ExternalKey, list[FitMetrics]],
    cue: CueMode,
    model: ExternalModelName,
    metrics: FitMetrics,
) -> None:
    store.setdefault(_ExternalKey(cue, model), []).append(metrics)


def _aggregate_rows(
    dataset: ExternalDataset,
    store: dict[_ExternalKey, list[FitMetrics]],
) -> tuple[ExternalModelRow, ...]:
    rows: list[ExternalModelRow] = []
    for key, items in store.items():
        rows.append(
            ExternalModelRow(
                dataset=dataset,
                cue=key.cue,
                model=key.model,
                matched_coverage=Share(
                    fmean(
                        _or_zero(m[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]) for m in items
                    )
                ),
                roc_auc=Share(
                    fmean(_or_zero(m[OperatingPoint.RANKING][Metric.ROC_AUC]) for m in items)
                ),
                marginal_false_alerts=Share(
                    fmean(_or_zero(m[OperatingPoint.MARGINAL][Metric.FALSE_ALERTS]) for m in items)
                ),
                tail_false_alerts=Share(
                    fmean(
                        _or_zero(m[OperatingPoint.POPULATION_TAIL][Metric.FALSE_ALERTS])
                        for m in items
                    )
                ),
                tail_coverage=Share(
                    fmean(
                        _or_zero(m[OperatingPoint.POPULATION_TAIL][Metric.COVERAGE]) for m in items
                    )
                ),
                tail_any_hit=Share(
                    fmean(
                        _or_zero(m[OperatingPoint.POPULATION_TAIL][Metric.ANY_HIT]) for m in items
                    )
                ),
            )
        )
    return tuple(rows)


def _cross_site_models() -> tuple[_ModelConfig, ...]:
    rules = study_config()
    return (
        _ModelConfig(
            ExternalModelName.COMPACT_THREE_CYCLE_FLOAT32,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            Accounting.EXPOSURE,
        ),
        _ModelConfig(
            ExternalModelName.COMPACT_TWO_CYCLE_UINT8,
            rules.edge.secondary_cycles,
            UploadPrecision.UINT8,
            Accounting.EXPOSURE,
        ),
        _ModelConfig(
            ExternalModelName.COMPACT_THREE_CYCLE_WINDOW,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            Accounting.WINDOW,
        ),
        _ModelConfig(
            ExternalModelName.FOREST_SMALL_PAIR,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            None,
        ),
        _ModelConfig(
            ExternalModelName.FOREST_FULL_DONOR,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            None,
        ),
    )


def _score_loso_model(
    loso: _LosoSiteData,
    cue_mode: CueMode,
    groups: list[np.ndarray],
    cfg: _ModelConfig,
) -> FitMetrics:
    if cfg.accounting is not None:
        spec = CrossSiteCompactSpec(loso.seed, cfg.cycles, cfg.precision, cfg.accounting)
        scores = cross_site_compact_scores(loso.train_panels, groups, loso.all_windows, spec)
    else:
        leaves = (
            study_config().profiles.small_leaves
            if cfg.model is ExternalModelName.FOREST_SMALL_PAIR
            else None
        )
        scores = cross_site_forest_scores(
            loso.train_panels,
            groups,
            loso.all_windows,
            CrossSiteForestSpec(Rotation(seed=loso.seed, recipient=loso.rec_arch), leaves),
        )
    _ = cue_mode
    return measure_panels(loso.test_panel, loso.cal_panel, scores, loso.test_ben)


def _build_loso_site(cohort: ExternalCohort, rec_pos: ItemCount) -> _LosoSiteData:
    recipient = cohort.sites[rec_pos]
    benign_idx = [
        ItemCount(i) for i, b in enumerate(recipient.buckets) if b is TrafficBucket.BENIGN
    ]
    attack_idx = [
        ItemCount(i) for i, b in enumerate(recipient.buckets) if b is not TrafficBucket.BENIGN
    ]
    mid = max(1, len(benign_idx) // 2)
    cal_panel = _slice_panels(recipient, benign_idx[:mid])
    test_idx = sorted([*benign_idx[mid:], *attack_idx])
    test_panel = _slice_panels(recipient, test_idx)
    test_ben: BoolVector = np.array(
        [recipient.buckets[i] is TrafficBucket.BENIGN for i in test_idx], dtype=np.bool_
    )
    train_sites = [site for idx, site in enumerate(cohort.sites) if idx != rec_pos]
    train_panels = [site.panels for site in train_sites]
    ref_cap = study_config().external.reference_cap
    ben_refs = [
        program_means(site.panels)[
            [i for i, bucket in enumerate(site.buckets) if bucket is TrafficBucket.BENIGN][:ref_cap]
        ]
        for site in train_sites
    ]
    return _LosoSiteData(
        cohort=cohort,
        train_panels=train_panels,
        ben_refs=ben_refs,
        test_panel=test_panel,
        cal_panel=cal_panel,
        all_windows=np.vstack([test_panel.windows, cal_panel.windows]),
        test_ben=test_ben,
        seed=Seed(study_config().edge.rotations[0].seed + rec_pos),
        rec_arch=list(Architecture)[rec_pos % len(Architecture)],
    )


def _eval_loso_site(
    cohort: ExternalCohort,
    rec_pos: ItemCount,
    store: dict[_ExternalKey, list[FitMetrics]],
) -> None:
    loso = _build_loso_site(cohort, rec_pos)
    for cue_mode in CueMode:
        cols = _cue_columns(cohort, cue_mode)
        groups = [
            traffic_groups(extract_cue_mode(program_means(panel), bref, cue_mode, cols))
            for panel, bref in zip(loso.train_panels, loso.ben_refs, strict=True)
        ]
        for cfg in _cross_site_models():
            _record_metrics(
                store, cue_mode, cfg.model, _score_loso_model(loso, cue_mode, groups, cfg)
            )


def _eval_ciciomt_transfer(
    programs: Programs, splits: SplitReport, screen: SenderReport, cohort: ExternalCohort
) -> ExternalReport:
    cal_panel = cohort.calibration
    if cal_panel is None or not cohort.sites:
        return ExternalReport(
            dataset=cohort.dataset, site_count=ItemCount(len(cohort.sites)), rows=()
        )
    test_site = cohort.sites[0]
    test_ben: BoolVector = np.array(
        [bucket is TrafficBucket.BENIGN for bucket in test_site.buckets], dtype=np.bool_
    )
    all_windows = np.vstack([test_site.panels.windows, cal_panel.windows])
    store: dict[_ExternalKey, list[FitMetrics]] = {}
    compact_specs = (
        _TransferCompact(
            ExternalModelName.COMPACT_THREE_CYCLE_FLOAT32,
            study_config().compact.cycles,
            UploadPrecision.FLOAT32,
        ),
        _TransferCompact(
            ExternalModelName.COMPACT_TWO_CYCLE_UINT8,
            study_config().edge.secondary_cycles,
            UploadPrecision.UINT8,
        ),
    )
    for manifest in splits.manifests:
        if not rotation_support(programs, manifest).supported:
            continue
        passed = frozenset(passed_senders(screen, manifest.rotation))
        context = rotation_context(programs, manifest, passed)
        field = DonorField(context.sites.views, passed, manifest.rotation)
        proxies = proxy_groups(field, donor_variant(), context.sites.panels)
        groups = [proxy.groups for proxy in proxies]
        train_panels = list(context.sites.panels)
        _ = layout_data(context, Repetition(study_config().compact.first_layout))
        for item in compact_specs:
            spec = CrossSiteCompactSpec(
                manifest.rotation.seed, item.cycles, item.precision, Accounting.EXPOSURE
            )
            scores = cross_site_compact_scores(train_panels, groups, all_windows, spec)
            _record_metrics(
                store,
                CueMode.MULTICUE_MAXZ,
                item.model,
                measure_panels(test_site.panels, cal_panel, scores, test_ben),
            )
        f_scores = transfer_forest_scores(context.sites, field, all_windows, None)
        _record_metrics(
            store,
            CueMode.MULTICUE_MAXZ,
            ExternalModelName.FOREST_FULL_DONOR,
            measure_panels(test_site.panels, cal_panel, f_scores, test_ben),
        )
    return ExternalReport(
        dataset=cohort.dataset,
        site_count=ItemCount(len(cohort.sites)),
        rows=_aggregate_rows(cohort.dataset, store),
    )


@step
def evaluate_external(
    programs: Programs, splits: SplitReport, screen: SenderReport, dataset: ExternalDataset
) -> ExternalReport:
    cohort = load_external_dataset(dataset)
    if dataset is ExternalDataset.CICIOMT_2024:
        return _eval_ciciomt_transfer(programs, splits, screen, cohort)
    store: dict[_ExternalKey, list[FitMetrics]] = {}
    for pos in range(len(cohort.sites)):
        _eval_loso_site(cohort, ItemCount(pos), store)
    return ExternalReport(
        dataset=dataset,
        site_count=ItemCount(len(cohort.sites)),
        rows=_aggregate_rows(dataset, store),
    )
