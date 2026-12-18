"""Exploratory Arm A transfer. No parameter estimation on sealed attacks."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs, load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitManifest, reproduce_splits
from fedcueguard.experiment.adaptive.fit import dev_adaptive_spec, release_adaptive_detector
from fedcueguard.experiment.compact import (
    CrossSiteCompactSpec,
    _cross_detector,
    donor_variant,
    release_detector,
)
from fedcueguard.experiment.screen import SenderReport, screen_senders
from fedcueguard.experiment.support import (
    calibration_panels,
    passed_senders,
    rotation_support,
    training_sites,
)
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.protocol.detector import adaptive_detector_scores, detector_scores
from fedcueguard.protocol.donor import DonorField, proxy_groups
from fedcueguard.types import Accounting, OperatingPoint, ReleaseFormat, Repetition, UploadPrecision

ROOT = Path("data/raw/cic_ynu_iotmal_2026")
TAIL = OperatingPoint.POPULATION_TAIL
DISTANCE_CUTOFF = 0.99
WIDTH = 16


def small_model(
    programs: Programs, split: SplitManifest, screen: SenderReport, layout: Repetition
) -> tuple:
    sites = training_sites(programs, split)
    rot = split.rotation
    passed = frozenset(passed_senders(screen, rot))
    groups = proxy_groups(DonorField(sites.views, passed, rot), donor_variant(), sites.panels)
    spec = CrossSiteCompactSpec(
        rot.seed, study_config().edge.secondary_cycles, UploadPrecision.UINT8, Accounting.EXPOSURE
    )
    detector, _ = _cross_detector(sites.panels, [g.groups for g in groups], spec, layout)
    cal = calibration_panels(programs, split)
    peaks = run_maxima(detector_scores(detector, cal.windows), cal.lengths)
    return detector, calibration_threshold(peaks, TAIL)


def inputs() -> tuple:
    with ZipFile("results/studies.zip") as z:
        meta = json.loads(z.read("results/exp_6_sealed_meta.json"))
    for key in ("sealed_per_binary", "sealed_windows16"):
        path = ROOT / f"{key}.npz"
        if hashlib.sha256(path.read_bytes()).hexdigest() != meta[f"{key}_sha256"]:
            raise ValueError("Sealed input differs from the archived digest")
    dev = np.load(ROOT / "dev_per_binary.npz")
    data = np.load(ROOT / "sealed_per_binary.npz")
    windows = np.load(ROOT / "sealed_windows16.npz")
    if np.intersect1d(data["md5"], dev["md5"]).size:
        raise ValueError("Program overlap")

    def unit(table: np.lib.npyio.NpzFile) -> np.ndarray:
        x = np.c_[table["X"], table["Hs"]]
        x = np.sign(x) * np.log1p(abs(x))
        return (
            x / (np.linalg.norm(x, axis=1, keepdims=True) + study_config().split.norm_floor)
        ).astype(np.float32)

    distant = (unit(data) @ unit(dev).T).max(1) < DISTANCE_CUTOFF
    if distant.sum() != meta["dev_disjoint_count"]:
        raise ValueError("Dissimilar support mismatch")
    owner = windows["who"]
    if not np.all(np.bincount(owner) == WIDTH):
        raise ValueError("Expected sixteen sampled windows per sealed program")
    return data, windows["W"][np.argsort(owner, kind="stable")].reshape(-1, 16, 39), distant, meta


def selection(data: np.lib.npyio.NpzFile, arch: str, distant: np.ndarray, meta: dict) -> tuple:
    idx = np.flatnonzero(data["arch"] == arch)
    names = data["md5"][idx]
    benign = data["family"][idx] == "Benign"
    ids = sorted(
        np.flatnonzero(benign),
        key=lambda i: hashlib.sha256(f"sealed_cal:{names[i]}".encode()).digest(),
    )
    cal = np.zeros_like(benign)
    cal[ids[: len(ids) // 2]] = True
    far = distant[idx]
    observed = [
        cal.sum(),
        (benign & ~cal).sum(),
        (~benign).sum(),
        (far & benign & ~cal).sum(),
        (far & ~benign).sum(),
    ]
    if observed != [
        meta["arm_a_arch_counts"][arch][k]
        for k in (
            "cal_benign",
            "test_benign",
            "test_positive",
            "disjoint_test_benign",
            "disjoint_test_positive",
        )
    ]:
        raise ValueError("Archived split mismatch")
    return idx, benign, cal, far


def panel_metrics(alerts: np.ndarray, benign: np.ndarray, keep: np.ndarray) -> dict:
    pos = alerts[keep & ~benign]
    return {
        "coverage": float(pos.mean()),
        "fpr": float(alerts[keep & benign].any(1).mean()),
        "hit": float(pos.any(1).mean()),
    }


def study() -> list[dict]:
    verify_development_data()
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)
    data, windows, distant, meta = inputs()
    rows = []
    for split in splits.manifests:
        rot = split.rotation
        idx, benign, cal, far = selection(data, rot.recipient, distant, meta)
        if not rotation_support(programs, split).supported:
            continue
        x = windows[idx].reshape(-1, 39).astype(np.float64)
        for offset in range(study_config().compact.layouts):
            layout = Repetition(study_config().compact.first_layout + offset)
            for model in (
                "fixed",
                "small",
                ReleaseFormat.LEAN,
                ReleaseFormat.LEAN_BOOSTED,
                ReleaseFormat.ADAPTIVE,
            ):
                if model == "small":
                    detector, frozen = small_model(programs, split, screen, layout)
                    scores = detector_scores(detector, x)
                elif model == "fixed":
                    trained = release_detector(programs, split, screen, layout)
                    frozen = trained.detector.threshold
                    scores = detector_scores(trained.detector, x)
                else:
                    spec = dev_adaptive_spec(rot.seed, layout, model)
                    trained = release_adaptive_detector(programs, split, screen, spec)
                    frozen = trained.detector.threshold
                    scores = adaptive_detector_scores(trained.detector, x)
                values = scores.reshape(-1, WIDTH)
                local = calibration_threshold(values[cal].max(1), TAIL)
                if frozen is None or local is None:
                    raise ValueError("Insufficient support")
                family = data["family"][idx]
                for policy, cut in (
                    ("frozen", frozen),
                    ("local", local),
                    ("midpoint", max(local, (local + frozen) / 2)),
                    ("anchored", max(local, (local + 3 * frozen) / 4)),
                ):
                    hits = values > cut
                    rare = (family != "Mirai") & ~benign
                    rows.append(
                        {
                            "recipient": rot.recipient,
                            "seed": rot.seed,
                            "layout": layout,
                            "model": model,
                            "policy": policy,
                            "all": panel_metrics(hits, benign, ~cal),
                            "distant": panel_metrics(hits, benign, ~cal & far),
                            "non_mirai": float(hits[rare].mean()) if rare.any() else None,
                            "non_mirai_n": int(rare.sum()),
                        }
                    )
    return rows


if __name__ == "__main__":
    Path("outputs/transfer_followup.json").write_text(
        json.dumps(study(), indent=2, allow_nan=False) + "\n"
    )
