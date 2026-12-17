from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.cue import extract_cue_mode
from fedcueguard.core.partition import program_means, traffic_groups
from fedcueguard.datasets.external.loader import load_external_dataset
from fedcueguard.datasets.external.parsing import slice_site_panels
from fedcueguard.evaluation.studies.extensions.external import ExternalModelRow, ExternalReport
from fedcueguard.experiment.compact import (
    CrossSiteCompactSpec,
    cross_site_compact_scores,
)
from fedcueguard.experiment.studies.forests import (
    CrossSiteForestSpec,
    cross_site_forest_scores,
)
from fedcueguard.experiment.support import measure_panels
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


def _train_panel_refs(
    train_sites: Sequence[ExternalSite],
) -> tuple[list[Panels], list[np.ndarray]]:
    train_panels = [site.panels for site in train_sites]
    ref_cap = study_config().external.reference_cap
    ben_refs = [
        program_means(site.panels)[
            [i for i, bucket in enumerate(site.buckets) if bucket is TrafficBucket.BENIGN][:ref_cap]
        ]
        for site in train_sites
    ]
    return train_panels, ben_refs


def _build_loso_site(cohort: ExternalCohort, rec_pos: ItemCount) -> _LosoSiteData:
    recipient = cohort.sites[rec_pos]
    benign_idx = [
        ItemCount(i) for i, b in enumerate(recipient.buckets) if b is TrafficBucket.BENIGN
    ]
    attack_idx = [
        ItemCount(i) for i, b in enumerate(recipient.buckets) if b is not TrafficBucket.BENIGN
    ]
    mid = max(1, len(benign_idx) // 2)
    cal_panel = slice_site_panels(recipient, benign_idx[:mid])
    test_idx = sorted([*benign_idx[mid:], *attack_idx])
    test_panel = slice_site_panels(recipient, test_idx)
    test_ben: BoolVector = np.array(
        [recipient.buckets[i] is TrafficBucket.BENIGN for i in test_idx], dtype=np.bool_
    )
    train_sites = [site for idx, site in enumerate(cohort.sites) if idx != rec_pos]
    train_panels, ben_refs = _train_panel_refs(train_sites)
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


def _build_ciciomt_site(cohort: ExternalCohort, cal_panel: Panels) -> _LosoSiteData:
    test_site = cohort.sites[0]
    train_panels, ben_refs = _train_panel_refs(cohort.sites[1:])
    test_ben: BoolVector = np.array(
        [bucket is TrafficBucket.BENIGN for bucket in test_site.buckets], dtype=np.bool_
    )
    return _LosoSiteData(
        cohort=cohort,
        train_panels=train_panels,
        ben_refs=ben_refs,
        test_panel=test_site.panels,
        cal_panel=cal_panel,
        all_windows=np.vstack([test_site.panels.windows, cal_panel.windows]),
        test_ben=test_ben,
        seed=Seed(study_config().edge.rotations[0].seed),
        rec_arch=Architecture.X86,
    )


def _eval_site_data(loso: _LosoSiteData, store: dict[_ExternalKey, list[FitMetrics]]) -> None:
    for cue_mode in CueMode:
        cols = _cue_columns(loso.cohort, cue_mode)
        groups = [
            traffic_groups(extract_cue_mode(program_means(panel), bref, cue_mode, cols))
            for panel, bref in zip(loso.train_panels, loso.ben_refs, strict=True)
        ]
        for cfg in _cross_site_models():
            _record_metrics(
                store, cue_mode, cfg.model, _score_loso_model(loso, cue_mode, groups, cfg)
            )


@step
def evaluate_external(dataset: ExternalDataset) -> ExternalReport:
    cohort = load_external_dataset(dataset)
    store: dict[_ExternalKey, list[FitMetrics]] = {}
    if dataset is ExternalDataset.CICIOMT_2024:
        if cohort.calibration is not None and len(cohort.sites) > 1:
            _eval_site_data(_build_ciciomt_site(cohort, cohort.calibration), store)
        return ExternalReport(
            dataset=dataset,
            site_count=ItemCount(len(cohort.sites)),
            rows=_aggregate_rows(dataset, store),
        )
    for pos in range(len(cohort.sites)):
        _eval_site_data(_build_loso_site(cohort, ItemCount(pos)), store)
    return ExternalReport(
        dataset=dataset,
        site_count=ItemCount(len(cohort.sites)),
        rows=_aggregate_rows(dataset, store),
    )
