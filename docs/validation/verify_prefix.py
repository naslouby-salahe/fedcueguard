"""Validate reproducibility and release parity before copying results from outputs."""

import hashlib
import json
from pathlib import Path

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.adaptive.residual_fit import release_compact_profile
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import held_out, measure, rotation_support
from fedcueguard.protocol.detector import encode_detector
from fedcueguard.protocol.request import Request, predict
from fedcueguard.types import OperatingPoint, PrefixPlan, ReleaseFormat

OUTPUT = Path("outputs")
METHODS = {
    "residual": ("donor_resid_cnt", "donor_1_resid_cnt"),
    "traffic-soft": ("traffic_base_distill_soft", "traffic_soft"),
}


def read(name: str) -> dict:
    return json.loads((OUTPUT / name).read_text())


def check_fit(cli: dict, research: dict, deployment: dict, digest: str) -> None:
    measured = cli["fit"]
    metrics = measured["metrics"]["population_tail"]
    values = {
        "coverage": metrics["coverage"],
        "fpr": metrics["false_alerts"],
        "detector_sha256": digest,
        "wire_bytes": measured["detector_bytes"],
        "donor_bytes": measured["donor_bytes"],
        "upload_bytes": measured["upload_bytes"],
        "mask_bytes": measured["mask_bytes"],
        "teacher_delivery_bytes": cli["teacher_delivery_bytes"],
    }
    if cli["threshold"] != research["threshold"]:
        raise ValueError("Different operating points")
    for key, expected in values.items():
        if research[key] != expected or deployment[key] != expected:
            raise ValueError((cli["rotation"], cli["profile"], key, expected, research[key]))
    if deployment["mismatches"] or deployment["fallback_mismatches"]:
        raise ValueError("Edge parity failure")


def main() -> None:
    verify_development_data()
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)
    report = read("reports/residual.json")
    study = read("residual_host.json")
    if study["folds"] != report["folds"] or study["folds"] != study_config().compact.teacher_folds:
        raise ValueError("Different cross-fitting configuration")
    cli = {
        (r["rotation"]["seed"], r["rotation"]["recipient"], r["profile"]): r for r in report["fits"]
    }
    if not cli or len(cli) != len(report["fits"]):
        raise ValueError("Missing or repeated CLI results")
    rows = {
        (r["seed"], r["recipient"], r["method"]): r
        for r in study["rows"]
        if r["mode"] == "single1" and r["block"] == "block1"
    }
    edge = {(r["seed"], r["recipient"], r["model"]): r for r in read("deployment.json")["bench"]}
    for m in splits.manifests:
        if not rotation_support(programs, m).supported:
            continue
        key = (m.rotation.seed, str(m.rotation.recipient))
        for name, (method, model) in METHODS.items():
            plan = PrefixPlan(m.rotation, study_config().compact.first_layout, ReleaseFormat(name))
            released = release_compact_profile(programs, m, screen, plan)
            digest = hashlib.sha256(encode_detector(released.detector)).hexdigest()
            fit = cli.pop((*key, name))
            if fit["layout"] != plan.layout or fit["threshold"] != released.detector.threshold:
                raise ValueError("Release layout or threshold mismatch")
            check_fit(fit, rows[*key, method], edge[*key, model], digest)
            instant = ReleaseFormat(name + "-window")
            window_plan = PrefixPlan(m.rotation, plan.layout, instant)
            window = release_compact_profile(programs, m, screen, window_plan)
            if window.detector.threshold != fit["window_threshold"]:
                raise ValueError("Raw calibration mismatch")
            held = held_out(programs, m)
            request = Request(
                study_config().contract.network_columns, held.windows.astype(np.float32)
            )
            predicted = predict(window.detector, request, profile=instant)
            scores, _ = measure(held, predicted.scores)
            if scores[OperatingPoint.POPULATION_TAIL] != fit["window_metrics"]["population_tail"]:
                raise ValueError("Raw release metrics mismatch")
    if cli:
        raise ValueError("Unexpected CLI results")
    print(f"Verified {len(report['fits'])} paired releases and C99 records")


if __name__ == "__main__":
    main()
