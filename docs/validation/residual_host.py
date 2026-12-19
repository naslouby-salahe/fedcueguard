"""Cross-modal residual host supervision, host-view disagreement, and single-detector parity."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from docs.validation.bundle import COUNT, pack, replay
from docs.validation.context import novelty, prefix, provider, reference_indices, summarize
from docs.validation.noisy import direction, distance, local, moments

from fedcueguard.config import study_config
from fedcueguard.core.moments import PerturbationSpec, gaussian_sigma
from fedcueguard.core.partition import (
    above_mean_groups,
    above_median_groups,
    gap_cut,
    traffic_groups,
)
from fedcueguard.datasets.external.loader import _load_cache, load_external_dataset
from fedcueguard.datasets.programs import Programs, load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitManifest, reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import (
    histogram_model,
    soft_masses,
    source_probability,
)
from fedcueguard.experiment.compact import (
    CompactContext,
    LayoutData,
    _proxies,
    donor_variant,
    layout_data,
    rotation_context,
    support_bytes,
)
from fedcueguard.experiment.screen import SenderReport, screen_senders
from fedcueguard.experiment.support import measure, passed_senders, rotation_support
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.learning.ferns import (
    cell_ids,
    project,
    quantize,
    score_windows,
)
from fedcueguard.learning.residual import (
    prefix_running_mean,
    residual_masses,
)
from fedcueguard.protocol.detector import (
    Detector,
    decode_detector,
    detector_scores,
    encode_detector,
)
from fedcueguard.types import (
    ExternalDataset,
    ItemCount,
    L2Sensitivity,
    Metric,
    OperatingPoint,
    Repetition,
    ScoreValue,
    Switch,
    TrafficBucket,
)

DISTILL_DAMP = 2.0


@dataclass(frozen=True, slots=True)
class SiteTargets:
    groups: dict[str, np.ndarray]
    probs: dict[str, np.ndarray]
    donor_bytes: int


def match_count(scores: np.ndarray, count: int) -> np.ndarray:
    order = np.argsort(-scores, kind="stable")
    out = np.zeros(len(scores), dtype=float)
    out[order[:count]] = 1.0
    return out


def site_targets(ctx: CompactContext, seed_base: int) -> list[SiteTargets]:
    from scipy.stats import rankdata

    rng = np.random.default_rng(seed_base)
    teachers = _proxies(ctx, donor_variant())
    out: list[SiteTargets] = []
    for idx, (site, tea, panel) in enumerate(
        zip(ctx.sites.views, teachers, ctx.sites.panels, strict=True)
    ):
        g_donor = tea.groups.copy()
        t_rank = rankdata(site.cue) / len(site.cue)
        g_oracle = match_count(t_rank, int(g_donor.sum()))
        g_traf = traffic_groups(site.cue)
        g_mean = above_mean_groups(site.cue)
        g_med = above_median_groups(site.cue)
        g_q30 = match_count(t_rank, round(0.3 * len(t_rank)))
        g_shuf = rng.permutation(g_donor)
        g_local_h = gap_cut(site.hosts.astype(np.int64) @ site.moment)
        # Disagreement resolution between independent host views (peer donor vs local host)
        g_views = np.where(g_donor == g_local_h, g_donor, 0.5 * (g_donor + g_local_h))
        g_map = {
            "donor": g_donor,
            "oracle_size": g_oracle,
            "traffic": g_traf,
            "mean": g_mean,
            "median": g_med,
            "traffic_top_0.3": g_q30,
            "shuffled_size": g_shuf,
            "local_host": g_local_h,
            "host_views": g_views,
        }
        p_map = {
            name: source_probability(panel, g_map[name], ctx.rotation.seed, ItemCount(idx))
            for name in ("donor", "oracle_size", "traffic", "mean", "shuffled_size")
        }
        p_map["host_views"] = p_map["donor"]
        out.append(SiteTargets(g_map, p_map, int(tea.payload)))
    return out


def weights_for(target: SiteTargets, spec: str) -> EpisodeMasses:
    if spec.endswith("_resid"):
        key = spec[: -len("_resid")]
        return residual_masses(target.groups[key], target.probs[key])
    g = target.groups[spec]
    return EpisodeMasses(positive=g, negative=1.0 - g)


def fit_layout(
    data: LayoutData, targets: list[SiteTargets], spec: str, pool: str
) -> tuple[Detector, bytes, int]:
    model = histogram_model(
        data, [weights_for(tgt, spec) for tgt in targets], Switch(pool == "count")
    )
    return model.detector, bytes(encode_detector(model.detector)), model.upload


def distill_ridge(
    ctx: CompactContext, student: LayoutData, teachers: list[Detector]
) -> tuple[Detector, bytes, int]:
    from scipy.sparse import csr_matrix
    from scipy.sparse.linalg import lsqr

    src_x = np.vstack([pan.windows for pan in ctx.sites.panels])
    y_tea = np.mean([detector_scores(m, src_x) for m in teachers], axis=0)
    ids = cell_ids(project(src_x, student.layout))
    n_win, n_grp = ids.shape
    rows = np.repeat(np.arange(n_win), n_grp)
    vals = np.full(ids.size, 1.0 / n_grp, dtype=np.float64)
    mat = csr_matrix((vals, (rows, ids.ravel())), shape=(n_win, int(student.coverage[0].cells)))
    sol = lsqr(mat, y_tea, damp=DISTILL_DAMP, iter_lim=60)[0]
    blob = encode_detector(Detector(student.layout, quantize(sol), None))
    return decode_detector(blob), bytes(blob), 0


def distill_soft(
    ctx: CompactContext, student: LayoutData, teachers: list[Detector]
) -> tuple[Detector, bytes, int]:
    targets = [soft_masses(panel, teachers) for panel in ctx.sites.panels]
    model = histogram_model(student, targets, Switch(1))
    return model.detector, bytes(encode_detector(model.detector)), model.upload


def score_record(
    ctx: CompactContext,
    raw_scores: np.ndarray,
    meta: dict[str, object],
    blobs: list[bytes],
) -> dict[str, object]:
    lens = np.r_[ctx.held.lengths, ctx.held.calibration]
    pref = prefix_running_mean(raw_scores, lens, ItemCount(0))
    metrics, cuts = measure(ctx.held, pref)
    tail = metrics[OperatingPoint.POPULATION_TAIL]
    thr = float(cuts[OperatingPoint.POPULATION_TAIL])
    checked = 0
    bundle_bytes = 0
    if len(blobs) == COUNT:
        payload = pack(blobs, thr)
        if not np.array_equal(replay(payload, ctx.held.windows, lens), pref > thr):
            raise ValueError("Five-detector bundle replay mismatch")
        bundle_bytes = len(payload)
        checked = len(pref)
    elif len(blobs) == 1:
        raw = decode_detector(blobs[0])
        payload = encode_detector(Detector(raw.layout, raw.levels, ScoreValue(thr)))
        dec = decode_detector(payload)
        if dec.threshold != thr:
            raise ValueError("Threshold replay mismatch")
        if not np.array_equal(
            prefix_running_mean(detector_scores(dec, ctx.held.windows), lens, ItemCount(0)) > thr,
            pref > thr,
        ):
            raise ValueError("Single-detector replay mismatch")
        bundle_bytes = len(payload)
        checked = len(pref)
    else:
        raise ValueError("Expected single detector or complete bundle")
    test_len = int(ctx.held.lengths.sum())
    alert_rate = float((pref[:test_len] > thr).mean())
    return {
        "mask_bytes": int(support_bytes(ctx.sites.panels)),
        "teacher_delivery_bytes": 0,
        "threshold": thr,
        "detector_sha256": hashlib.sha256(payload).hexdigest(),
        **meta,
        "coverage": float(tail[Metric.COVERAGE]),
        "fpr": float(tail[Metric.FALSE_ALERTS]),
        "matched": float(metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]),
        "alert_rate": alert_rate,
        "wire_bytes": bundle_bytes,
        "alerts_checked": checked,
    }


def evaluate_block(
    programs: Programs, manifests: tuple[SplitManifest, ...], screen: SenderReport, offset: int
) -> list[dict[str, object]]:
    rules = study_config()
    block = "block1" if offset == 0 else "block2"
    specs = [
        ("donor_base", "donor", "equal"),
        ("oracle_size_base", "oracle_size", "equal"),
        ("traffic_base", "traffic", "equal"),
        ("mean_base", "mean", "equal"),
        ("median_base", "median", "equal"),
        ("traffic_top_0.3", "traffic_top_0.3", "equal"),
        ("shuffled_size", "shuffled_size", "equal"),
        ("local_host_base", "local_host", "equal"),
        ("host_views_base", "host_views", "equal"),
        ("donor_resid", "donor_resid", "equal"),
        ("oracle_resid", "oracle_size_resid", "equal"),
        ("traffic_resid", "traffic_resid", "equal"),
        ("mean_resid", "mean_resid", "equal"),
        ("shuffled_resid", "shuffled_size_resid", "equal"),
        ("host_views_resid", "host_views_resid", "equal"),
        ("donor_resid_cnt", "donor_resid", "count"),
        ("oracle_resid_cnt", "oracle_size_resid", "count"),
        ("traffic_resid_cnt", "traffic_resid", "count"),
        ("mean_resid_cnt", "mean_resid", "count"),
        ("host_views_resid_cnt", "host_views_resid", "count"),
    ]
    rows: list[dict[str, object]] = []
    for i, m in enumerate(manifests):
        if not rotation_support(programs, m).supported:
            continue
        ctx = rotation_context(programs, m, frozenset(passed_senders(screen, m.rotation)))
        targets = site_targets(ctx, 1701 + i)
        donor_cost = sum(t.donor_bytes for t in targets)
        datas = [
            layout_data(ctx, Repetition(rules.compact.first_layout + step + offset))
            for step in range(5)
        ]
        fitted: dict[str, tuple[list[Detector], list[bytes], int]] = {}
        for label, spec, pool in specs:
            models, blobs, up_total = [], [], 0
            for d in datas:
                mod, blob, up = fit_layout(d, targets, spec, pool)
                models.append(mod)
                blobs.append(blob)
                if len(models) == 1:
                    first_upload = up
                up_total += up
            fitted[label] = (models, blobs, up_total)
            scores = np.mean([detector_scores(mod, ctx.held.windows) for mod in models], axis=0)
            uses_donor = label.startswith(("donor", "host_views", "oracle", "shuffled"))
            base_meta = {
                "block": block,
                "recipient": str(m.rotation.recipient),
                "seed": int(m.rotation.seed),
                "method": label,
                "mode": "bundle5",
                "upload_bytes": up_total,
                "donor_bytes": donor_cost if uses_donor else 0,
            }
            rows.append(score_record(ctx, scores, base_meta, blobs))
            if label in {
                "donor_base",
                "donor_resid_cnt",
                "oracle_resid_cnt",
                "traffic_base",
                "traffic_resid_cnt",
                "mean_base",
                "host_views_resid_cnt",
            }:
                s_score = detector_scores(models[0], ctx.held.windows)
                s_meta = {
                    **base_meta,
                    "mode": "single1",
                    "upload_bytes": first_upload,
                }
                rows.append(score_record(ctx, s_score, s_meta, [blobs[0]]))
        # Distillation comparisons for donor_resid_cnt and traffic_base on layout 0
        for src_label in ("donor_resid_cnt", "oracle_resid_cnt", "traffic_base"):
            t_models = fitted[src_label][0]
            for d_name, fn in (("distill_ridge", distill_ridge), ("distill_soft", distill_soft)):
                st_mod, st_blob, student_upload = fn(ctx, datas[0], t_models)
                d_meta = {
                    "block": block,
                    "recipient": str(m.rotation.recipient),
                    "seed": int(m.rotation.seed),
                    "method": f"{src_label}_{d_name}",
                    "mode": "single1",
                    "upload_bytes": fitted[src_label][2] + student_upload,
                    "teacher_delivery_bytes": sum(map(len, fitted[src_label][1])) * len(targets)
                    if student_upload
                    else 0,
                    "centralized": not student_upload,
                    "donor_bytes": donor_cost if not src_label.startswith("traffic") else 0,
                }
                rows.append(
                    score_record(ctx, detector_scores(st_mod, ctx.held.windows), d_meta, [st_blob])
                )
    return rows


def ton_modality_audit() -> list[dict[str, object]]:
    from sklearn.metrics import roc_auc_score

    cohort = _load_cache(Path("outputs/cache/ton_iot.npz"), ExternalDataset("ton_iot"))
    rows: list[dict[str, object]] = []
    for j, site in enumerate(cohort.sites):
        for sched in ("early", "spread"):
            pr = provider(site, j, sched)
            ids = reference_indices(site, sched)
            keep = np.ones(len(site.buckets), dtype=bool)
            keep[ids[::4]] = False
            known = np.isin(np.flatnonzero(keep), ids)
            true_atk = np.array([b is not TrafficBucket.BENIGN for b in site.buckets])[keep]
            unk_y = true_atk[~known]
            data = summarize(pr.panel)
            scaled = data / (data[known].std(axis=0) + 0.1)
            if site.hosts is None:
                raise ValueError("Missing TON host matrix")
            h_nov = novelty(site.hosts[keep], known)
            t_nov = novelty(scaled, known)
            rows.append(
                {
                    "site": j,
                    "schedule": sched,
                    "unknown_episodes": len(unk_y),
                    "attack_fraction": float(unk_y.mean()),
                    "host_source_auc": float(roc_auc_score(unk_y, h_nov)),
                    "traffic_source_auc": float(roc_auc_score(unk_y, t_nov)),
                }
            )
    return rows


def noisy_revisit(
    programs: Programs, manifests: tuple[SplitManifest, ...], screen: SenderReport
) -> list[dict[str, object]]:
    rules = study_config()
    rows: list[dict[str, object]] = []
    for i, m in enumerate(manifests):
        if not rotation_support(programs, m).supported:
            continue
        ctx = rotation_context(programs, m, frozenset(passed_senders(screen, m.rotation)))
        data = layout_data(ctx, Repetition(rules.compact.first_layout))
        _, ref = local(programs, m, data)
        dist = distance(ctx.held.windows, ref)
        lens = np.r_[ctx.held.lengths, ctx.held.calibration]
        kstep = np.arange(1, len(dist) + 1) - np.repeat(lens.cumsum() - lens, lens)
        g_traf = [traffic_groups(v.cue) for v in ctx.sites.views]
        for eps in rules.perturbations.epsilons:
            spec = PerturbationSpec(eps, rules.perturbations.delta, Switch(0))
            scale = gaussian_sigma(L2Sensitivity(2.0), eps, spec.delta)
            for rep in range(5):
                rng = np.random.default_rng([2411, i, rep])
                noise = rng.normal(0, scale, data.coverage[0].cells)
                g_host = moments(ctx, spec, np.random.default_rng([2412, i, rep]))
                for name, wvec in (
                    ("host_orig", direction(data, g_host) + noise),
                    ("traffic_orig", direction(data, g_traf) + noise),
                    ("host_bal", balanced_direction(data, g_host) + noise),
                    ("traffic_bal", balanced_direction(data, g_traf) + noise),
                ):
                    z = score_windows(data.scored, quantize(wvec).values())
                    mixed = (
                        prefix(dist + np.tanh(z / max(float(np.std(wvec)), 1e-9)), lens)
                        * kstep
                        / (kstep + 3)
                    )
                    tail = measure(ctx.held, mixed)[0][OperatingPoint.POPULATION_TAIL]
                    rows.append(
                        {
                            "recipient": str(m.rotation.recipient),
                            "seed": int(m.rotation.seed),
                            "repeat": rep,
                            "epsilon": float(eps),
                            "method": name,
                            "coverage": float(tail[Metric.COVERAGE]),
                            "fpr": float(tail[Metric.FALSE_ALERTS]),
                        }
                    )
    return rows


def balanced_direction(data: LayoutData, groups: list[np.ndarray]) -> np.ndarray:
    total = np.zeros(data.coverage[0].cells, dtype=float)
    for cov, g in zip(data.coverage, groups, strict=True):
        centered = cov.share - cov.share.mean(0)
        unit = centered / np.maximum(np.linalg.norm(centered, axis=1, keepdims=True), 1e-9)
        total[cov.occupied] += (2.0 * g - 1.0) @ unit
    return total


def main() -> None:
    verify_development_data()
    load_external_dataset(ExternalDataset.TON_IOT)
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)
    rows = [
        *evaluate_block(programs, splits.manifests, screen, 0),
        *evaluate_block(programs, splits.manifests, screen, 5),
    ]
    payload = {
        "folds": study_config().compact.teacher_folds,
        "simulation_seeds": "2411 histogram, 2412 donor, each paired by manifest index and repeat",
        "seed_rule": "rotation seed + zero-based source position for all cross-fitted arms",
        "upload_precision": str(study_config().compact.upload_precision),
        "rows": rows,
        "ton_modality_audit": ton_modality_audit(),
        "noisy_revisit": noisy_revisit(programs, splits.manifests, screen),
    }
    Path("outputs/residual_host.json").write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n"
    )
    print(f"Wrote outputs/residual_host.json ({len(rows)} compact rows)")


if __name__ == "__main__":
    main()
