"""DIAD ARP horizons, completion order, mixed streams, file endings, and compact summary."""

import contextlib
import csv
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from docs.validation.checkpoint import BENIGN, HEAD, TAIL, WIDTH, read
from docs.validation.robust import join
from docs.validation.shift import POINT, verify
from docs.validation.signatures import FIELDS, PAIRS, SIZE, codes, weights
from docs.validation.specialist import NAME
from docs.validation.transfer_stress import report

from fedcueguard.datasets.external.cohorts.diad import _numeric_positions
from fedcueguard.datasets.external.loader import _load_cache, load_external_dataset
from fedcueguard.datasets.external.parsing import sanitize_episode
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.learning.ferns import quantize
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.learning.stream_calibration import (
    AccumulatorSpec,
    default_accumulator_spec,
    resettable_stream_scores,
)
from fedcueguard.types import ExternalDataset, ItemCount

ROOT = Path("outputs/chronology")
RECORDINGS = 6
LIMIT = 60000
CAL_SAMPLE = 15000
MARGIN = 0.07
CLIP_LO = -2.0
CLIP_HI = 4.0
K_SLOW = ItemCount(12)
SEC_PER_HOUR = 3600.0
MIXED_PREFIX = 256
MIXED_TRIALS = 40
PKT_CHUNK = 50000
CONFLICT_CUT = 2
CAL_MIN = 59
ORIG_SITES = 4


def ensure_caches() -> dict[str, object]:
    """Build start-time and verified microsecond completion-time caches for all 6 DIAD files."""
    ROOT.mkdir(parents=True, exist_ok=True)
    flow_root = next(Path("data/shared/CIC_IoT_DIAD_2024").glob("Anomaly*"))
    paths = sorted(flow_root.glob("Spoofing/ARP*/*.csv")) + sorted(flow_root.glob("Benign/*.csv"))
    if len(paths) != RECORDINGS:
        raise ValueError("Expected two ARP and four benign recordings")
    meta: list[dict[str, object]] = []
    for i, path in enumerate(paths):
        with path.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        marker = ROOT / f"source_{i}.txt"
        need = (
            "--recompute" in sys.argv
            or not marker.exists()
            or marker.read_text() != digest
            or any(
                not (ROOT / f"{part}{i}.npy").exists() for part in ("", "ts_", "comp_", "comp_ts_")
            )
        )
        starts: list[float] = []
        ends: list[float] = []
        durs: list[float] = []
        rows: list[list[float]] = []
        with path.open() as f:
            reader = csv.reader(f)
            header = next(reader)
            pos = _numeric_positions(header)
            ts_i = header.index("Timestamp")
            dur_i = header.index("Flow Duration")
            for row in reader:
                if len(row) != len(header):
                    continue
                t0 = (
                    datetime.strptime(row[ts_i], "%d/%m/%Y %I:%M:%S %p")
                    .replace(tzinfo=UTC)
                    .timestamp()
                )
                dur_us = float(row[dur_i])
                starts.append(t0)
                ends.append(t0 + max(0.0, dur_us / 1e6))
                durs.append(dur_us)
                if need:
                    rows.append([float(row[k]) for k in pos])
        st_arr = np.array(starts, dtype=np.float64)
        en_arr = np.array(ends, dtype=np.float64)
        if need:
            mat = sanitize_episode(rows)
            ord_s = np.argsort(st_arr, kind="stable")
            ord_c = np.argsort(en_arr, kind="stable")
            np.save(ROOT / f"{i}.npy", mat[ord_s])
            np.save(ROOT / f"ts_{i}.npy", st_arr[ord_s])
            np.save(ROOT / f"comp_{i}.npy", mat[ord_c])
            np.save(ROOT / f"comp_ts_{i}.npy", en_arr[ord_c])
            marker.write_text(digest)
        meta.append(
            {
                "file": path.name,
                "sha256": digest,
                "flows": len(starts),
                "span_hours": float((st_arr.max() - st_arr.min()) / SEC_PER_HOUR),
                "duration_max_us": float(np.max(durs)),
                "duration_p50_us": float(np.median(durs)),
                "start_backsteps": int((np.diff(st_arr) < 0).sum()),
                "completion_backsteps": int((np.diff(en_arr) < 0).sum()),
            }
        )
    return {
        "duration_unit": "microseconds (max 120,000,000 us = 120 s CICFlowMeter timeout)",
        "files": meta,
    }


def fit_pair(job: tuple[str, int, int]) -> tuple[str, int, int, np.ndarray, np.ndarray, np.ndarray]:
    from sklearn.ensemble import HistGradientBoostingClassifier

    mode, i, j = job
    pref = "comp_" if mode.startswith("comp_") else ""
    data = [np.load(ROOT / f"{pref}{idx}.npy", mmap_mode="r") for idx in range(6)]
    rng = np.random.default_rng(8501 + 10 * i + j)

    def samp(arr: np.ndarray) -> np.ndarray:
        n = min(LIMIT, len(arr))
        return np.asarray(arr[rng.choice(len(arr), n, replace=False)])

    pos_src = samp(data[1 - i])
    neg_srcs = [samp(data[k]) for k in range(2, 6) if k != j]
    x_src = np.vstack([pos_src, *neg_srcs])
    y_src = np.arange(len(x_src)) < len(pos_src)
    cut = len(data[j]) // 4
    x_pos, x_neg, x_cal = np.asarray(data[i]), np.asarray(data[j][cut:]), np.asarray(data[j][:cut])

    if "crossfit" in mode:
        folds = np.array_split(np.arange(len(x_cal)), 4)
        cal_sc = np.zeros(len(x_cal), dtype=np.float64)
        te_list: list[np.ndarray] = []
        x_te = np.vstack([x_pos, x_neg])
        for f_idx in range(4):
            tr_idx = np.concatenate([folds[k] for k in range(4) if k != f_idx])
            va_idx = folds[f_idx]
            cal_sub = x_cal[tr_idx]
            if len(cal_sub) > CAL_SAMPLE:
                cal_sub = cal_sub[rng.choice(len(cal_sub), CAL_SAMPLE, replace=False)]
            x_tr = np.vstack([x_src, cal_sub])
            y_tr = np.concatenate([y_src, np.zeros(len(cal_sub), dtype=bool)])
            sw = np.ones(len(y_tr), dtype=np.float64)
            sw[y_tr] = len(y_tr) / (2.0 * y_tr.sum())
            sw[~y_tr] = len(y_tr) / (2.0 * (~y_tr).sum())
            sw[len(y_src) :] *= 2.0
            f_cal, f_te = [], []
            for seed in (0, 1):
                clf = HistGradientBoostingClassifier(
                    max_iter=200,
                    max_leaf_nodes=63,
                    learning_rate=0.08,
                    l2_regularization=1.0,
                    early_stopping=False,
                    random_state=100 * f_idx + seed,
                    max_features=0.75,
                )
                clf.fit(x_tr, y_tr, sample_weight=sw)
                f_cal.append(clf.decision_function(x_cal[va_idx]))
                f_te.append(clf.decision_function(x_te))
            cal_sc[va_idx] = np.mean(f_cal, axis=0)
            te_list.append(np.mean(f_te, axis=0))
        pos_sc, neg_sc = np.split(np.mean(te_list, axis=0), [len(x_pos)])
    else:
        x_te = np.vstack([x_pos, x_neg, x_cal])
        preds = []
        for seed in range(5):
            clf = HistGradientBoostingClassifier(
                max_iter=200,
                max_leaf_nodes=63,
                learning_rate=0.08,
                l2_regularization=1.0,
                class_weight="balanced",
                early_stopping=False,
                random_state=seed,
                max_features=0.75,
            )
            clf.fit(x_src, y_src)
            preds.append(clf.decision_function(x_te))
        pos_sc, neg_sc, cal_sc = np.split(np.mean(preds, axis=0), [len(x_pos), len(x_te) - cut])
    return (
        mode,
        i,
        j,
        pos_sc.astype(np.float32),
        neg_sc.astype(np.float32),
        cal_sc.astype(np.float32),
    )


def load_or_fit_scores(
    *, recompute: bool
) -> dict[tuple[str, int, int], tuple[np.ndarray, np.ndarray, np.ndarray]]:
    cache_path = ROOT / "diad_hgb_scores.npz"
    modes = ("src_hgb", "crossfit_hgb", "comp_src_hgb", "comp_crossfit_hgb")
    marker = cache_path.with_suffix(".inputs")
    inputs = hashlib.sha256(Path(__file__).read_bytes())
    for idx in range(6):
        inputs.update((ROOT / f"source_{idx}.txt").read_bytes())
    if (
        cache_path.exists()
        and not recompute
        and marker.exists()
        and marker.read_text() == inputs.hexdigest()
    ):
        npz = np.load(cache_path)
        return {
            (m, i, j): (npz[f"{m}_{i}_{j}_p"], npz[f"{m}_{i}_{j}_n"], npz[f"{m}_{i}_{j}_c"])
            for m in modes
            for i in range(2)
            for j in range(2, 6)
        }
    jobs = [(m, i, j) for m in modes for i in range(2) for j in range(2, 6)]
    with ProcessPoolExecutor(max_workers=8) as pool:
        outputs = list(pool.map(fit_pair, jobs))
    cache = {(m, i, j): (p, n, c) for m, i, j, p, n, c in outputs}
    np.savez(
        cache_path,
        **{
            f"{m}_{i}_{j}_{k}": v
            for (m, i, j), (p, n, c) in cache.items()
            for k, v in (("p", p), ("n", n), ("c", c))
        },
    )
    marker.write_text(inputs.hexdigest())
    return cache


def time_slices(ts: np.ndarray, window_sec: float) -> np.ndarray:
    """Partition a sorted timestamp array into non-empty consecutive elapsed-time episodes."""
    if not len(ts):
        return np.empty(0, dtype=np.int64)
    buckets = np.floor((ts - ts[0]) / window_sec).astype(np.int64)
    _, counts = np.unique(buckets, return_counts=True)
    return counts[counts > 0].astype(np.int64)


def _eval_mixed_pair(
    scores: tuple[np.ndarray, np.ndarray, np.ndarray],
    timestamps: tuple[np.ndarray, np.ndarray, float],
    meta: tuple[str, int, int],
    spec: AccumulatorSpec,
) -> list[dict[str, object]]:
    p, n, c = scores
    ts_arp, _, ben_hours = timestamps
    mode, i, j = meta
    cw64 = np.clip(c[: len(c) // 64 * 64], CLIP_LO, CLIP_HI).astype(np.float64)
    cal_rfs = resettable_stream_scores(cw64, spec, None)
    thr_rfs = float(calibration_threshold(cal_rfs.reshape(-1, 64).max(axis=1), POINT)) + MARGIN
    ben_rfs = resettable_stream_scores(np.clip(n, CLIP_LO, CLIP_HI).astype(np.float64), spec, None)
    al_b = ben_rfs > thr_rfs
    fph_rfs = float(np.sum(al_b & ~np.r_[False, al_b[:-1]]) / ben_hours)
    lens64 = np.full(len(cw64) // 64, 64, dtype=np.int64)
    cal_run = run_maxima(prefix_running_mean(cw64, lens64, K_SLOW), lens64)
    thr_run = float(calibration_threshold(cal_run, POINT)) + 0.05
    out: list[dict[str, object]] = []
    for onset in (16, 64, 128):
        n_tr = min(MIXED_TRIALS, len(p) // onset, len(n) // (2 * MIXED_PREFIX))
        rfs_hits, rfs_covs, rfs_ttfs, rfs_secs = [], [], [], []
        run_hits, run_covs = [], []
        pre, post, fresh, clean = [], [], [], []
        for t_idx in range(n_tr):
            b0 = t_idx * 2 * MIXED_PREFIX
            mix = np.clip(
                np.concatenate(
                    (
                        n[b0 : b0 + MIXED_PREFIX],
                        p[t_idx * onset : (t_idx + 1) * onset],
                        n[b0 + MIXED_PREFIX : b0 + 2 * MIXED_PREFIX],
                    )
                ),
                CLIP_LO,
                CLIP_HI,
            ).astype(np.float64)
            a_ts = ts_arp[t_idx * onset : (t_idx + 1) * onset]
            sc_rfs = resettable_stream_scores(mix, spec, None)
            al = sc_rfs[MIXED_PREFIX : MIXED_PREFIX + onset] > thr_rfs
            before = sc_rfs[:MIXED_PREFIX] > thr_rfs
            pre.append(before.any())
            post.append((sc_rfs[MIXED_PREFIX + onset :] > thr_rfs).any())
            fresh.append((al & ~np.r_[before[-1], al[:-1]]).any())
            if not before.any():
                clean.append(al.any())
            rfs_hits.append(float(al.any()))
            rfs_covs.append(float(al.mean()))
            if al.any():
                k0 = int(np.flatnonzero(al)[0])
                rfs_ttfs.append(float(k0 + 1))
                rfs_secs.append(max(0.0, float(a_ts[k0] - a_ts[0])))
            sc_run = np.cumsum(mix) / (np.arange(1, len(mix) + 1) + K_SLOW)
            al_r = sc_run[MIXED_PREFIX : MIXED_PREFIX + onset] > thr_run
            run_hits.append(float(al_r.any()))
            run_covs.append(float(al_r.mean()))
        out.append(
            {
                "synthetic": True,
                "mode": mode,
                "onset_flows": onset,
                "arp_file": i,
                "benign_file": j,
                "trials": n_tr,
                "prefix_alerts": int(sum(pre)),
                "suffix_alerts": int(sum(post)),
                "new_onsets": int(sum(fresh)),
                "clean_trials": len(clean),
                "clean_hits": int(sum(clean)),
                "resettable_hit_rate": float(np.mean(rfs_hits)),
                "resettable_coverage": float(np.mean(rfs_covs)),
                "resettable_median_ttf_flows": float(np.median(rfs_ttfs))
                if rfs_ttfs
                else float(onset),
                "resettable_median_ttf_sec": float(np.median(rfs_secs)) if rfs_secs else 0.0,
                "resettable_fph": fph_rfs,
                "unreset_prefix_hit_rate": float(np.mean(run_hits)),
                "unreset_prefix_coverage": float(np.mean(run_covs)),
            }
        )
    return out


def eval_horizons(
    cache: dict[tuple[str, int, int], tuple[np.ndarray, np.ndarray, np.ndarray]],
) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    spec = default_accumulator_spec()
    horizon_rows: list[dict[str, object]] = []
    time_rows: list[dict[str, object]] = []
    mixed_rows: list[dict[str, object]] = []
    for (mode, i, j), (p, n, c) in sorted(cache.items()):
        ts_pref = "comp_ts_" if mode.startswith("comp_") else "ts_"
        ts_arp = np.load(ROOT / f"{ts_pref}{i}.npy")
        ts_ben = np.load(ROOT / f"{ts_pref}{j}.npy")
        cut = len(ts_ben) // 4
        ben_hours = max(float((ts_ben[-1] - ts_ben[cut]) / SEC_PER_HOUR), 1e-6)

        # Fixed flow horizons (16, 64, 128) at equal benign exposure (multiple of 128)
        n_eq = n[: len(n) // 128 * 128]
        c_eq = c[: len(c) // 128 * 128]
        for w in (16, 64, 128):
            pw = p[: len(p) // w * w]
            nw = n_eq[: len(n_eq) // w * w]
            cw = c_eq[: len(c_eq) // w * w]
            labels = np.repeat(["arp", "benign"], [len(pw) // w, len(nw) // w])
            z = np.clip(np.concatenate((pw, nw, cw)), CLIP_LO, CLIP_HI).astype(np.float64)
            lens = np.full(len(z) // w, w, dtype=np.int64)
            for acc_name, sc in (
                ("prefix_k12", prefix_running_mean(z, lens, K_SLOW)),
                ("resettable_fs", resettable_stream_scores(z, spec, lens)),
            ):
                stats = report(sc, lens, labels, MARGIN)
                peaks = run_maxima(sc, lens)
                thr = float(calibration_threshold(peaks[len(labels) :], POINT)) + MARGIN
                al_pos = (sc[: len(pw)] > thr).reshape(-1, w)
                hits = al_pos.any(axis=1)
                first_idx = np.argmax(al_pos[hits], axis=1) if hits.any() else np.array([w])
                al_ben = (sc[len(pw) : len(pw) + len(nw)] > thr).reshape(-1, w).any(axis=1)
                horizon_rows.append(
                    {
                        "mode": mode,
                        "accumulator": acc_name,
                        "width": w,
                        "arp_file": i,
                        "benign_file": j,
                        "attack_episodes": len(pw) // w,
                        "benign_episodes": len(nw) // w,
                        "cal_episodes": len(cw) // w,
                        "equal_benign_flows": len(nw),
                        "episode_hit_rate": float(hits.mean()),
                        "median_ttf_flows": float(np.median(first_idx + 1)),
                        "false_alerts_per_hour": float(al_ben.sum() / ben_hours),
                        **stats,
                    }
                )

        for sec in (60.0, 180.0):
            l_p = time_slices(ts_arp[: len(p)], sec)
            l_n = time_slices(ts_ben[cut : cut + len(n)], sec)
            l_c = time_slices(ts_ben[: len(c)], sec)
            if len(l_c) < CAL_MIN or not len(l_p) or not len(l_n):
                continue
            z = np.clip(
                np.concatenate((p[: int(l_p.sum())], n[: int(l_n.sum())], c[: int(l_c.sum())])),
                CLIP_LO,
                CLIP_HI,
            ).astype(np.float64)
            lens = np.concatenate((l_p, l_n, l_c))
            labels = np.repeat(["arp", "benign"], [len(l_p), len(l_n)])
            for acc_name, sc in (
                ("prefix_k12", prefix_running_mean(z, lens, K_SLOW)),
                ("resettable_fs", resettable_stream_scores(z, spec, lens)),
            ):
                stats = report(sc, lens, labels, MARGIN)
                time_rows.append(
                    {
                        "mode": mode,
                        "accumulator": acc_name,
                        "window_sec": sec,
                        "arp_file": i,
                        "benign_file": j,
                        "attack_episodes": len(l_p),
                        "benign_episodes": len(l_n),
                        "cal_episodes": len(l_c),
                        **stats,
                    }
                )

        mixed_rows.extend(
            _eval_mixed_pair((p, n, c), (ts_arp, ts_ben, ben_hours), (mode, i, j), spec)
        )
    return horizon_rows, time_rows, mixed_rows


def file_endings_retest() -> list[dict[str, object]]:
    """Re-test file endings (last 2,560 rows) with timestamp-ordered cross-fitted adaptation."""
    from sklearn.ensemble import HistGradientBoostingClassifier

    c = _load_cache(Path(f"outputs/cache/{NAME}.npz"), ExternalDataset(NAME))
    root = next(Path("data/shared/CIC_IoT_DIAD_2024").glob("Anomaly*"))
    benign = [read(f, c.columns) for f in sorted(root.glob("Benign/*.csv"))]
    attack = [read(f, c.columns) for f in sorted(root.glob("Spoofing/ARP*/*.csv"))]
    rows: list[dict[str, object]] = []
    for idx in range(2):
        x_src = np.vstack([attack[1 - idx][:HEAD], *(v[:BENIGN] for v in benign[1 - idx :: 2])])
        y_src = np.arange(len(x_src)) < HEAD
        held = benign[idx::2]
        x_cal = np.vstack([v[:BENIGN] for v in held])
        test = [attack[idx][-TAIL:], *(v[-TAIL:] for v in held)]
        x_te = np.vstack(test)
        labels = np.repeat(["arp", "benign", "benign"], TAIL // WIDTH)
        lens = np.full((len(x_te) + len(x_cal)) // WIDTH, WIDTH, dtype=np.int64)

        # Compare source-only vs 4-fold cross-fitted recipient adaptation on file heads -> endings
        for variant in ("source_only", "crossfit_adapted"):
            if variant == "source_only":
                clf = HistGradientBoostingClassifier(
                    max_iter=200,
                    max_leaf_nodes=63,
                    learning_rate=0.08,
                    l2_regularization=1.0,
                    class_weight="balanced",
                    early_stopping=False,
                    random_state=idx,
                    max_features=0.75,
                )
                clf.fit(x_src, y_src)
                sc_all = np.clip(clf.decision_function(np.vstack([x_te, x_cal])), CLIP_LO, CLIP_HI)
            else:
                folds = np.array_split(np.arange(len(x_cal)), 4)
                cal_sc = np.zeros(len(x_cal), dtype=np.float64)
                te_sc = []
                for f_idx in range(4):
                    tr_i = np.concatenate([folds[k] for k in range(4) if k != f_idx])
                    va_i = folds[f_idx]
                    x_tr = np.vstack([x_src, x_cal[tr_i]])
                    y_tr = np.concatenate([y_src, np.zeros(len(tr_i), dtype=bool)])
                    sw = np.ones(len(y_tr), dtype=np.float64)
                    sw[y_tr] = len(y_tr) / (2.0 * y_tr.sum())
                    sw[~y_tr] = len(y_tr) / (2.0 * (~y_tr).sum())
                    sw[len(y_src) :] *= 2.0
                    clf = HistGradientBoostingClassifier(
                        max_iter=200,
                        max_leaf_nodes=63,
                        learning_rate=0.08,
                        l2_regularization=1.0,
                        early_stopping=False,
                        random_state=100 * f_idx + idx,
                        max_features=0.75,
                    )
                    clf.fit(x_tr, y_tr, sample_weight=sw)
                    cal_sc[va_i] = clf.decision_function(x_cal[va_i])
                    te_sc.append(clf.decision_function(x_te))
                sc_all = np.clip(np.concatenate((np.mean(te_sc, axis=0), cal_sc)), CLIP_LO, CLIP_HI)
            stats = report(prefix_running_mean(sc_all, lens, K_SLOW), lens, labels, MARGIN)
            rows.append({"split": idx, "variant": variant, **stats})
    return rows


def original_panel_families() -> list[dict[str, object]]:
    """Cross-fitted dual-channel HGB on the 4-recipient panel (ARP + Recon + Other)."""
    from sklearn.ensemble import HistGradientBoostingClassifier

    c = _load_cache(Path(f"outputs/cache/{NAME}.npz"), ExternalDataset(NAME))
    rows: list[dict[str, object]] = []
    for j, site in enumerate(c.sites):
        rec = build_loso_site(c, ItemCount(j))
        panel = join([rec.test_panel, rec.cal_panel])
        peers = [s for i, s in enumerate(c.sites) if i != j]
        x_src = np.vstack([s.panels.windows for s in peers])
        y_src = np.concatenate(
            [np.repeat([k.value for k in s.buckets], s.panels.lengths) for s in peers]
        )
        labels = np.array([k.value for k in site.buckets])
        b = labels == "benign"
        labels = labels[~b | (b.cumsum() > len(rec.cal_panel.lengths))]
        x_cal = rec.cal_panel.windows
        x_te = rec.test_panel.windows
        folds = np.array_split(np.arange(len(x_cal)), 4)

        channel_scores: list[np.ndarray] = []
        for is_arp in (True, False):
            atk = (y_src == "arp") if is_arp else (y_src != "benign")
            keep = atk | (y_src == "benign")
            cal_sc = np.zeros(len(x_cal), dtype=np.float64)
            te_sc = []
            for f_idx in range(4):
                tr_i = np.concatenate([folds[k] for k in range(4) if k != f_idx])
                va_i = folds[f_idx]
                x_tr = np.vstack([x_src[keep], x_cal[tr_i]])
                y_tr = np.concatenate([atk[keep], np.zeros(len(tr_i), dtype=bool)])
                clf = HistGradientBoostingClassifier(
                    max_iter=200,
                    max_leaf_nodes=63,
                    learning_rate=0.08,
                    l2_regularization=1.0,
                    class_weight="balanced",
                    early_stopping=False,
                    random_state=200 + 10 * j + f_idx,
                    max_features=0.75,
                )
                clf.fit(x_tr, y_tr)
                cal_sc[va_i] = clf.decision_function(x_cal[va_i])
                te_sc.append(clf.decision_function(x_te))
            channel_scores.append(
                np.clip(np.concatenate((np.mean(te_sc, axis=0), cal_sc)), CLIP_LO, CLIP_HI)
            )

        arp_sc = prefix_running_mean(channel_scores[0], panel.lengths, K_SLOW)
        broad_sc = prefix_running_mean(channel_scores[1], panel.lengths, K_SLOW)
        for penalty in (0.0, 0.25):
            joint = np.maximum(arp_sc, broad_sc - penalty)
            stats = report(joint, panel.lengths, labels, 0.05)
            rows.append({"recipient": j, "penalty": penalty, **stats})
    return rows


def compact_diad_summary() -> list[dict[str, object]]:
    """Compact quantized additive histogram summary vs boosted teacher on DIAD ARP."""
    data = [np.load(ROOT / f"comp_{idx}.npy", mmap_mode="r") for idx in range(6)]
    rows: list[dict[str, object]] = []
    n_tables = len(FIELDS) + len(PAIRS)
    for i in range(2):
        for j in range(2, 6):
            rng = np.random.default_rng(7701 + 10 * i + j)
            pos_src = np.asarray(
                data[1 - i][
                    rng.choice(len(data[1 - i]), min(LIMIT, len(data[1 - i])), replace=False)
                ]
            )
            neg_src = np.vstack(
                [
                    np.asarray(
                        data[k][rng.choice(len(data[k]), min(LIMIT, len(data[k])), replace=False)]
                    )
                    for k in range(2, 6)
                    if k != j
                ]
            )
            c_pos = codes(pos_src, 127)
            c_neg = codes(neg_src, 127)
            h_neg = np.bincount(c_neg.ravel(), minlength=n_tables * SIZE)
            h_pos = np.bincount(c_pos.ravel(), minlength=n_tables * SIZE)
            h = np.stack([h_neg, h_pos, h_pos])
            w_float = weights(h)[0]
            q = quantize(w_float)
            w_q = q.values()
            # Compact wire size: bitmap + nonzero int8 codes + 4B float32 scale
            nonzero = int(np.count_nonzero(q.codes))
            wire_bytes = 4 + (len(q.codes) + 7) // 8 + nonzero

            cut = len(data[j]) // 4
            p_sc = w_q[codes(np.asarray(data[i]), 127)].mean(axis=1)
            n_sc = w_q[codes(np.asarray(data[j][cut:]), 127)].mean(axis=1)
            c_sc = w_q[codes(np.asarray(data[j][:cut]), 127)].mean(axis=1)
            for w in (16, 64, 128):
                pw = p_sc[: len(p_sc) // w * w]
                nw = n_sc[: len(n_sc) // w * w]
                cw = c_sc[: len(c_sc) // w * w]
                labels = np.repeat(["arp", "benign"], [len(pw) // w, len(nw) // w])
                z = np.clip(np.concatenate((pw, nw, cw)), CLIP_LO, CLIP_HI).astype(np.float64)
                lens = np.full(len(z) // w, w, dtype=np.int64)
                stats = report(prefix_running_mean(z, lens, K_SLOW), lens, labels, 0.05)
                rows.append(
                    {
                        "arp_file": i,
                        "benign_file": j,
                        "width": w,
                        "wire_bytes": wire_bytes,
                        "nonzero_cells": nonzero,
                        **stats,
                    }
                )
    return rows


def packet_audit() -> list[dict[str, object]]:
    """Audit full paired DIAD packet CSVs for timestamps and IP-MAC conflict persistence."""
    pkt_root = next(Path("data/shared/CIC_IoT_DIAD_2024").glob("Device*"))
    targets = [
        "Spoofing/MITM-ArpSpoofing/MITM-ArpSpoofing.csv",
        "Spoofing/MITM-ArpSpoofing/MITM-ArpSpoofing1.csv",
        "BenignTraffic/BenignTraffic3.csv",
    ]
    rows: list[dict[str, object]] = []
    for rel in targets:
        fp = pkt_root / rel
        with fp.open() as f:
            reader = csv.reader(f)
            hdr = next(reader)
            has_wall = any("timestamp" in h.lower() for h in hdr)
            dt_i = hdr.index("time_since_previously_displayed_frame")
            owners: dict[str, set[str]] = {}
            changed: set[str] = set()
            chunks_pos = 0
            chunks_tot = 0
            cum_dt = 0.0
            n = 0
            for row in reader:
                n += 1
                with contextlib.suppress(ValueError):
                    cum_dt += float(row[dt_i])
                for ip, mac in ((row[3], row[1]), (row[4], row[2])):
                    if (
                        ip.startswith("192.168.")
                        and not ip.endswith(".255")
                        and mac not in ("", "ff:ff:ff:ff:ff:ff", "00:00:00:00:00:00", "none")
                    ):
                        owners.setdefault(ip, set()).add(mac)
                        if len(owners[ip]) > 1:
                            changed.add(ip)
                if n % PKT_CHUNK == 0:
                    chunks_tot += 1
                    chunks_pos += int(len(changed) >= CONFLICT_CUT)
                    owners.clear()
                    changed.clear()
            if n % PKT_CHUNK != 0:
                chunks_tot += 1
                chunks_pos += int(len(changed) >= CONFLICT_CUT)
        rows.append(
            {
                "file": fp.name,
                "attack": "ArpSpoofing" in fp.name,
                "has_wall_clock_timestamp": has_wall,
                "total_packets": n,
                "elapsed_seconds": float(cum_dt),
                "chunks_50k_total": chunks_tot,
                "chunks_50k_with_ge2_conflicts": chunks_pos,
            }
        )
    return rows


def main() -> None:
    recompute = "--recompute" in sys.argv
    load_external_dataset(ExternalDataset(NAME))
    flow_meta = ensure_caches()
    cache = load_or_fit_scores(recompute=recompute)
    horizons, elapsed_time, mixed = eval_horizons(cache)
    payload = {
        "cache": verify(NAME),
        "flow_metadata": flow_meta,
        "horizons": horizons,
        "elapsed_time": elapsed_time,
        "synthetic_mixed_streams": mixed,
        "file_endings": file_endings_retest(),
        "original_panel_crossfit": original_panel_families(),
        "compact_summary": compact_diad_summary(),
        "packet_audit": packet_audit(),
    }
    Path("outputs/diad_arp.json").write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    print(
        f"Wrote outputs/diad_arp.json ({len(horizons)} horizon, {len(mixed)} mixed, "
        f"{len(payload['compact_summary'])} compact rows)"
    )


if __name__ == "__main__":
    main()
