"""Exploratory recipe replication on CICIoMT2024 ARP and UNSW-IoT-Attack-Flows."""

import csv
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
from docs.validation.bindings import BLOCK, MINUTES, minutes
from docs.validation.bindings import MARGIN as UNSW_MARGIN
from docs.validation.bindings import WIDTH as UNSW_WIDTH
from docs.validation.continuous import evaluate
from docs.validation.shift import POINT
from docs.validation.transfer_stress import report

from fedcueguard.config import study_config
from fedcueguard.datasets.external.ciciomt import build_ciciomt
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.learning.stream_calibration import (
    AccumulatorSpec,
    default_accumulator_spec,
    resettable_stream_scores,
)
from fedcueguard.types import EvidenceHorizon, HorizonLimit, ItemCount, ScoreValue, Share

SHARED = Path("data/shared")
IOMT_ROOT = SHARED / "CICIoMT2024/WiFI_and_MQTT/attacks/CSV"
UNSW_ROOT = SHARED / "UNSW-IoT-Attack-Flows/flowdata/flowdata"

# Record the recipe explicitly. The same test files were used in the earlier external study.
RECIPE = {
    "model": "HistGradientBoostingClassifier",
    "max_iter": 200,
    "max_leaf_nodes": 63,
    "learning_rate": 0.08,
    "l2_regularization": 1.0,
    "max_features": 0.75,
    "train_limit": 60000,
    "cal_sample_limit": 15000,
    "clip": [-2.0, 4.0],
    "k_slow": 12,
    "margin": 0.07,
    "accumulator": {
        "k_slow": 12.0,
        "alpha_fast": 1.0 / 12.0,
        "reset_up": 0.25,
        "reset_down": -0.35,
        "floor_fast": -1.0,
        "horizon_cap": 128.0,
        "reset_seed_steps": 4.0,
        "fast_penalty": 0.45,
    },
    "descriptive_pass_rule": (
        "Strong rating (coverage >= 80%, FPR <= 5%) on horizons 64 and 128; "
        "mixed-stream onset hit rate >= 80% for resettable_fs vs unreset prefix."
    ),
}

EXCLUSIONS_AND_OVERLAP = {
    "CIC_IOT_Dataset2023": (
        "Excluded as non-independent: 2 MITM-ArpSpoofing and 4 Benign_Final CSVs are "
        "re-extracted from the same underlying 2022 CIC IoT lab captures as CIC_IoT_DIAD_2024."
    ),
    "cic_ynu_iotmal_2026_sealed": (
        "Excluded: already examined in docs/FOLLOWUP.md; kept distinct."
    ),
    "paired_host_traffic_audit": (
        "Audited all 16 local datasets under data/shared/. Beyond cic_ynu_iotmal_2026 and "
        "TON-IoT (already examined; Processed_Linux_dataset lacks flow-level pairing to "
        "Processed_Network_dataset), SELENE contains Android 10/14 malware-only fidelity runs "
        "without a benign population, and all other corpora lack paired host + network traces. "
        "No genuinely fresh paired host+traffic confirmation set is available locally."
    ),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_iomt_csv(path: Path) -> np.ndarray:
    rows: list[list[float]] = []
    with path.open() as f:
        reader = csv.reader(f)
        header = next(reader)
        width = len(header)
        for raw in reader:
            if len(raw) != width:
                continue
            vals = [float(v) for v in raw]
            rows.append(vals)
    arr = np.asarray(rows, dtype=np.float64)
    return np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)


def _fit_ciciomt_modes(
    x_src: np.ndarray,
    y_src: np.ndarray,
    splits: tuple[np.ndarray, np.ndarray, np.ndarray],
    rng: np.random.Generator,
) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]:
    from sklearn.ensemble import HistGradientBoostingClassifier

    x_pos_te, x_neg_te, x_cal = splits
    x_all_te = np.vstack((x_pos_te, x_neg_te, x_cal))
    src_preds = []
    for seed in range(5):
        clf = HistGradientBoostingClassifier(
            max_iter=RECIPE["max_iter"],
            max_leaf_nodes=RECIPE["max_leaf_nodes"],
            learning_rate=RECIPE["learning_rate"],
            l2_regularization=RECIPE["l2_regularization"],
            class_weight="balanced",
            early_stopping=False,
            random_state=seed,
            max_features=RECIPE["max_features"],
        )
        clf.fit(x_src, y_src)
        src_preds.append(clf.decision_function(x_all_te))
    p_src, n_src, c_src = np.split(
        np.mean(src_preds, axis=0), [len(x_pos_te), len(x_all_te) - len(x_cal)]
    )

    folds = np.array_split(np.arange(len(x_cal)), 4)
    c_cf = np.zeros(len(x_cal), dtype=np.float64)
    te_cf_list: list[np.ndarray] = []
    x_te_only = np.vstack((x_pos_te, x_neg_te))
    cal_lim = int(RECIPE["cal_sample_limit"])
    for f_idx in range(4):
        tr_idx = np.concatenate([folds[k] for k in range(4) if k != f_idx])
        va_idx = folds[f_idx]
        cal_sub = x_cal[tr_idx]
        if len(cal_sub) > cal_lim:
            cal_sub = cal_sub[rng.choice(len(cal_sub), cal_lim, replace=False)]
        x_tr = np.vstack((x_src, cal_sub))
        y_tr = np.concatenate((y_src, np.zeros(len(cal_sub), dtype=bool)))
        sw = np.ones(len(y_tr), dtype=np.float64)
        sw[y_tr] = len(y_tr) / (2.0 * y_tr.sum())
        sw[~y_tr] = len(y_tr) / (2.0 * (~y_tr).sum())
        sw[len(y_src) :] *= 2.0
        f_cal, f_te = [], []
        for seed in (0, 1):
            clf = HistGradientBoostingClassifier(
                max_iter=RECIPE["max_iter"],
                max_leaf_nodes=RECIPE["max_leaf_nodes"],
                learning_rate=RECIPE["learning_rate"],
                l2_regularization=RECIPE["l2_regularization"],
                early_stopping=False,
                random_state=100 * f_idx + seed,
                max_features=RECIPE["max_features"],
            )
            clf.fit(x_tr, y_tr, sample_weight=sw)
            f_cal.append(clf.decision_function(x_cal[va_idx]))
            f_te.append(clf.decision_function(x_te_only))
        c_cf[va_idx] = np.mean(f_cal, axis=0)
        te_cf_list.append(np.mean(f_te, axis=0))
    p_cf, n_cf = np.split(np.mean(te_cf_list, axis=0), [len(x_pos_te)])
    return {"source_only": (p_src, n_src, c_src), "crossfit_adapted": (p_cf, n_cf, c_cf)}


def _eval_ciciomt_mode(
    mode: str, scores: tuple[np.ndarray, np.ndarray, np.ndarray]
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    p, n, c = scores
    clip_lo, clip_hi = RECIPE["clip"]
    margin = float(RECIPE["margin"])
    k_slow = ItemCount(int(RECIPE["k_slow"]))
    spec = default_accumulator_spec()
    if asdict(spec) != RECIPE["accumulator"]:
        raise ValueError("Accumulator differs from the recorded recipe")
    h_rows: list[dict[str, object]] = []
    m_rows: list[dict[str, object]] = []
    for w in (16, 64, 128):
        pw = p[: len(p) // w * w]
        nw = n[: len(n) // w * w]
        cw = c[: len(c) // w * w]
        labels = np.repeat(["arp", "benign"], [len(pw) // w, len(nw) // w])
        z = np.clip(np.concatenate((pw, nw, cw)), clip_lo, clip_hi).astype(np.float64)
        lens = np.full(len(z) // w, w, dtype=np.int64)
        for acc_name, sc in (
            ("prefix_k12", prefix_running_mean(z, lens, k_slow)),
            ("resettable_fs", resettable_stream_scores(z, spec, lens)),
        ):
            stats = report(sc, lens, labels, margin)
            h_rows.append(
                {
                    "mode": mode,
                    "accumulator": acc_name,
                    "width": w,
                    "attack_episodes": len(pw) // w,
                    "benign_episodes": len(nw) // w,
                    "cal_episodes": len(cw) // w,
                    **stats,
                }
            )
    cw64 = np.clip(c[: len(c) // 64 * 64], clip_lo, clip_hi).astype(np.float64)
    cal_rfs = resettable_stream_scores(cw64, spec, None)
    thr_rfs = float(calibration_threshold(cal_rfs.reshape(-1, 64).max(axis=1), POINT)) + margin
    lens64 = np.full(len(cw64) // 64, 64, dtype=np.int64)
    thr_run = (
        float(
            calibration_threshold(
                run_maxima(prefix_running_mean(cw64, lens64, k_slow), lens64), POINT
            )
        )
        + 0.05
    )
    for onset in (16, 64, 128):
        n_tr = min(30, len(p) // onset, len(n) // 512)
        r_hits, r_covs, r_ttfs, u_hits, u_covs = [], [], [], [], []
        pre, post, fresh, clean = [], [], [], []
        for t_idx in range(n_tr):
            b0 = t_idx * 512
            mix = np.clip(
                np.concatenate(
                    (
                        n[b0 : b0 + 256],
                        p[t_idx * onset : (t_idx + 1) * onset],
                        n[b0 + 256 : b0 + 512],
                    )
                ),
                clip_lo,
                clip_hi,
            ).astype(np.float64)
            sc_r = resettable_stream_scores(mix, spec, None)
            al = sc_r[256 : 256 + onset] > thr_rfs
            before = sc_r[:256] > thr_rfs
            pre.append(before.any())
            post.append((sc_r[256 + onset :] > thr_rfs).any())
            fresh.append((al & ~np.r_[before[-1], al[:-1]]).any())
            if not before.any():
                clean.append(al.any())
            r_hits.append(float(al.any()))
            r_covs.append(float(al.mean()))
            if al.any():
                r_ttfs.append(float(int(np.flatnonzero(al)[0]) + 1))
            sc_u = np.cumsum(mix) / (np.arange(1, len(mix) + 1) + k_slow)
            al_u = sc_u[256 : 256 + onset] > thr_run
            u_hits.append(float(al_u.any()))
            u_covs.append(float(al_u.mean()))
        m_rows.append(
            {
                "synthetic": True,
                "mode": mode,
                "onset_flows": onset,
                "trials": n_tr,
                "prefix_alerts": int(sum(pre)),
                "suffix_alerts": int(sum(post)),
                "new_onsets": int(sum(fresh)),
                "clean_trials": len(clean),
                "clean_hits": int(sum(clean)),
                "resettable_hit_rate": float(np.mean(r_hits)),
                "resettable_coverage": float(np.mean(r_covs)),
                "resettable_median_ttf_flows": float(np.median(r_ttfs)) if r_ttfs else float(onset),
                "unreset_prefix_hit_rate": float(np.mean(u_hits)),
                "unreset_prefix_coverage": float(np.mean(u_covs)),
            }
        )
    return h_rows, m_rows


def run_ciciomt_confirmation() -> dict[str, object]:
    files = {
        "arp_train": IOMT_ROOT / "train/ARP_Spoofing_train.pcap.csv",
        "benign_train": IOMT_ROOT / "train/Benign_train.pcap.csv",
        "arp_test": IOMT_ROOT / "test/ARP_Spoofing_test.pcap.csv",
        "benign_test": IOMT_ROOT / "test/Benign_test.pcap.csv",
    }
    manifest = {k: {"file": str(p), "sha256": sha256_file(p)} for k, p in files.items()}
    previous = build_ciciomt().sites[0]
    prior_arp = sum(bucket == "arp" for bucket in previous.buckets)
    prior_benign = sum(bucket == "benign" for bucket in previous.buckets)
    x_pos_tr = load_iomt_csv(files["arp_train"])
    x_neg_tr = load_iomt_csv(files["benign_train"])
    x_pos_te = load_iomt_csv(files["arp_test"])
    x_neg_te_all = load_iomt_csv(files["benign_test"])

    rng = np.random.default_rng(9101)
    lim = int(RECIPE["train_limit"])
    x_pos_s = x_pos_tr[rng.choice(len(x_pos_tr), min(lim, len(x_pos_tr)), replace=False)]
    x_neg_s = x_neg_tr[rng.choice(len(x_neg_tr), min(lim, len(x_neg_tr)), replace=False)]
    x_src = np.vstack((x_pos_s, x_neg_s))
    y_src = np.arange(len(x_src)) < len(x_pos_s)
    cut = len(x_neg_te_all) // 4
    x_cal, x_neg_te = x_neg_te_all[:cut], x_neg_te_all[cut:]
    fitted = _fit_ciciomt_modes(x_src, y_src, (x_pos_te, x_neg_te, x_cal), rng)
    np.savez(
        Path("outputs/iomt_scores.npz"),
        **{
            f"{mode}_{key}": v
            for mode, scores in fitted.items()
            for key, v in zip("pnc", scores, strict=True)
        },
    )
    horizon_rows: list[dict[str, object]] = []
    mixed_rows: list[dict[str, object]] = []
    stream_rows = []
    for mode, scores in fitted.items():
        hr, mr = _eval_ciciomt_mode(mode, scores)
        horizon_rows.extend(hr)
        mixed_rows.extend(mr)
        stream_rows.extend({"mode": mode, **r} for r in evaluate(scores, None, 30))
    return {
        "manifest": manifest,
        "prior_external_evaluation": {
            "arp_test_flows": prior_arp * study_config().external.windows_per_episode,
            "benign_test_flows": prior_benign * study_config().external.windows_per_episode,
            "source": "src/fedcueguard/datasets/external/ciciomt.py",
        },
        "counts": {
            "arp_train": len(x_pos_tr),
            "benign_train": len(x_neg_tr),
            "arp_test": len(x_pos_te),
            "benign_cal": len(x_cal),
            "benign_test": len(x_neg_te),
        },
        "horizons": horizon_rows,
        "synthetic_mixed_streams": mixed_rows,
        "continuous": stream_rows,
    }


def run_unsw_confirmation() -> list[dict[str, object]]:
    """Evaluate frozen resettable accumulator vs instantaneous threshold on UNSW ARP imbalance."""
    devices = sorted(UNSW_ROOT.glob("*_flowstats.csv"))
    # Short-horizon minute-scale spec (UNSW rows are 1-minute counters, attacks last ~5-15 min)
    unsw_spec = AccumulatorSpec(
        k_slow=EvidenceHorizon(1.0),
        alpha_fast=Share(0.5),
        reset_up=ScoreValue(0.5),
        reset_down=ScoreValue(-0.5),
        floor_fast=ScoreValue(-1.0),
        horizon_cap=HorizonLimit(10.0),
        reset_seed_steps=HorizonLimit(1.0),
        fast_penalty=EvidenceHorizon(0.0),
    )
    rows: list[dict[str, object]] = []
    for path in devices:
        ann = path.parents[2] / "annotations/annotations" / (path.name.split("_")[0] + ".csv")
        with ann.open() as f:
            attacks = [(float(v[0]), float(v[1]), v[-1].strip()) for v in csv.reader(f)]
        t, incoming, outgoing = minutes(path)
        imbalance = incoming - outgoing
        background = np.arange(len(t)) >= MINUTES
        segments: list[tuple[str, np.ndarray, np.ndarray]] = []
        for start, end, label in attacks:
            background &= (t < start - UNSW_MARGIN) | (t > end + UNSW_MARGIN)
            if label.startswith("ArpSpoof"):
                interior = (t >= start + UNSW_WIDTH) & (t < end - UNSW_WIDTH)
                segments.append((label, interior, (t >= start) & (t < end)))
        starts = np.arange(MINUTES, len(t) - BLOCK + 1, BLOCK)
        blocks = starts[:, None] + np.arange(BLOCK)
        blocks = blocks[
            background[blocks].all(1) & ((t[blocks[:, -1]] - t[blocks[:, 0]]) < UNSW_WIDTH * BLOCK)
        ]
        # Standardize imbalance using pre-attack calibration prefix only
        cal_raw = imbalance[:MINUTES]
        sd = max(float(np.std(cal_raw)), 1.0)
        z_std = np.clip((imbalance - float(np.mean(cal_raw))) / sd, -2.0, 10.0)
        acc_stream = resettable_stream_scores(z_std, unsw_spec, None)

        for method, series, floor in (
            ("instant_imbalance", imbalance, 0.0),
            ("resettable_imbalance", acc_stream, 0.0),
        ):
            peaks = series[:MINUTES].reshape(-1, BLOCK).max(1)
            thr = max(floor, float(calibration_threshold(peaks, POINT)))
            hits = series > thr
            bg_hours = float(len(blocks) * BLOCK) / 60.0
            bg_alerts = int(hits[blocks].any(1).sum())
            rows.append(
                {
                    "device": hashlib.sha256(path.name.encode()).hexdigest()[:10],
                    "method": method,
                    "fpr": float(hits[blocks].any(1).mean()),
                    "background_fph": float(bg_alerts / max(bg_hours, 1e-6)),
                    "full_coverage": float(np.mean([hits[full].mean() for _, _, full in segments])),
                    "interior_coverage": float(np.mean([hits[m].mean() for _, m, _ in segments])),
                    "events_hit": int(sum(bool(hits[full].any()) for _, _, full in segments)),
                    "events_total": len(segments),
                }
            )
    return rows


def main() -> None:
    payload = {
        "scope": "Previously evaluated files. Refit on labeled CICIoMT training examples.",
        "recipe": RECIPE,
        "exclusions_and_overlap": EXCLUSIONS_AND_OVERLAP,
        "ciciomt_2024_arp": run_ciciomt_confirmation(),
        "unsw_arp_sensor": run_unsw_confirmation(),
    }
    Path("outputs/confirmation.json").write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n"
    )
    print("Wrote outputs/confirmation.json")


if __name__ == "__main__":
    main()
