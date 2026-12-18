"""Paired TON-IoT diagnostic. Run after the external CLI from the project root."""

import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.cue import extract_cue_mode
from fedcueguard.core.partition import program_means, traffic_groups
from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.adaptive.fit import external_adaptive_spec, fit_adaptive_model
from fedcueguard.experiment.adaptive.transfer import LosoSite, Scored, host_groups, stream_outcome
from fedcueguard.experiment.studies.extensions.external import build_loso_site, cue_columns
from fedcueguard.experiment.support import measure_panels
from fedcueguard.learning.adaptive_ferns import masses_from_groups, reference_masses
from fedcueguard.learning.calibration import run_maxima
from fedcueguard.learning.stream_calibration import (
    ScoredRuns,
    StreamPolicySpec,
    evaluate_stream_policy,
)
from fedcueguard.protocol.detector import adaptive_detector_scores, encode_adaptive_detector
from fedcueguard.runtime.reuse import fingerprint
from fedcueguard.types import (
    CalibrationPolicy,
    CueMode,
    ExternalDataset,
    FloatVector,
    ItemCount,
    Repetition,
    Share,
    Switch,
)

CACHE = Path("outputs/cache/ton_iot.npz")
CUE = CueMode.MULTICUE_MAXZ


def targets(site: LosoSite) -> dict[str, list[FloatVector]]:
    cols = cue_columns(site.cohort, CUE)
    cues = [
        extract_cue_mode(program_means(panel), ref, CUE, cols)
        for panel, ref in zip(site.train_panels, site.ben_refs, strict=True)
    ]
    traffic = [traffic_groups(cue) for cue in cues]
    host = host_groups(site, cues).groups
    consensus = [np.minimum(h, t) for h, t in zip(host, traffic, strict=True)]
    return {"traffic": traffic, "guarded": host, "agreement": consensus}


def evaluate(site: LosoSite, groups: list[FloatVector], layout: int, strategy: str) -> dict:
    spec = external_adaptive_spec(site.seed, Switch(1))
    wide = strategy != "reference"
    discovery = (
        replace(spec.discovery, max_tests=ItemCount(34), max_per_column=ItemCount(3))
        if wide
        else spec.discovery
    )
    spec = replace(spec, repetition=Repetition(layout), discovery=discovery)
    masses = [
        reference_masses(g, k) if strategy != "proxy-wide" else masses_from_groups(g)
        for g, k in zip(groups, site.references, strict=True)
    ]
    fit = fit_adaptive_model(site.train_panels, masses, spec, site.cal_panel)
    calibration = fit.calibration
    windows = np.vstack([site.test_panel.windows, calibration.windows])
    scores = adaptive_detector_scores(fit.detector, windows)
    metrics = measure_panels(site.test_panel, calibration, scores, site.test_ben)
    fpr, coverage = stream_outcome(site, Scored(scores, calibration))
    cut = len(site.test_panel.windows)
    rules = study_config()
    policy = StreamPolicySpec(
        CalibrationPolicy.ADAPTIVE_CONFORMAL,
        rules.calibration.aci_window,
        rules.drift.decay_factors[0],
        Share(0.02),
    )
    adaptive = evaluate_stream_policy(
        policy,
        run_maxima(scores[cut:], calibration.lengths),
        ScoredRuns(scores[:cut], site.test_panel.lengths),
        site.test_ben,
    )
    return {
        "aci": adaptive.coverage / 100,
        "aci_fpr": adaptive.false_alerts / 100,
        "layout": layout,
        "strategy": strategy,
        "calibration": len(calibration.lengths),
        "detector_bytes": len(encode_adaptive_detector(fit.detector, 3)),
        "matched": metrics["ranking"]["matched_coverage"],
        "strict": metrics["population_tail"]["coverage"],
        "fpr": metrics["population_tail"]["false_alerts"],
        "stream": coverage,
        "stream_fpr": fpr,
    }


def recipient(index: int) -> list[dict]:
    site = build_loso_site(_load_cache(CACHE, ExternalDataset.TON_IOT), ItemCount(index))
    start = study_config().compact.first_layout
    return [
        dict(recipient=index, group=name, **evaluate(site, groups, layout, strategy))
        for name, groups in targets(site).items()
        for strategy in ("reference", "reference-wide", "proxy-wide")
        for layout in range(start, start + study_config().compact.layouts)
    ]


if __name__ == "__main__":
    marker = json.loads(CACHE.with_suffix(".digests.json").read_text())
    if marker["archive"] != hashlib.sha256(CACHE.read_bytes()).hexdigest() or marker[
        "settings"
    ] != fingerprint(study_config()):
        raise ValueError("Rebuild the TON-IoT cohort with the external command")
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [row for block in pool.map(recipient, range(4)) for row in block]
    Path("outputs/paired.json").write_text(
        json.dumps({"cache": marker, "fits": rows}, indent=2) + "\n"
    )
