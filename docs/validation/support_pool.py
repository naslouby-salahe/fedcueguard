"""Source mass ablations on identical component splits and calibration runs."""

import json
from pathlib import Path

import numpy as np
from docs.validation.breadth import LAYOUTS, endpoints
from docs.validation.family_transfer import select
from docs.validation.support_control import matched_support

from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitReport, build_components, reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import histogram_model
from fedcueguard.experiment.compact import CompactContext, _proxies, donor_variant, panel_layout
from fedcueguard.experiment.screen import _screen_all
from fedcueguard.experiment.support import held_out, passed_senders, training_sites
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.learning.calibration import run_maxima
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.protocol.detector import detector_scores, encode_detector
from fedcueguard.types import ItemCount, Repetition, Switch


def evaluate(p: object, m: object, total: int, case: str) -> list:
    screen = _screen_all(p, SplitReport(components=ItemCount(total), manifests=(m,)))
    sites = training_sites(p, m)
    ctx = CompactContext(m.rotation, sites, None, frozenset(passed_senders(screen, m.rotation)))
    groups = [v.groups for v in _proxies(ctx, donor_variant())]
    held = held_out(p, m)
    rows = []
    for layout in LAYOUTS:
        data = panel_layout(sites.panels, sites.panels[0], m.rotation.seed, Repetition(layout))
        for pos, neg in ((0, 0), (0.5, 0), (0, 0.5), (0.5, 0.5), (1, 0), (1, 1)):
            masses = [
                EpisodeMasses(g / max(g.sum(), 1) ** pos, (1 - g) / max((1 - g).sum(), 1) ** neg)
                for g in groups
            ]
            model = histogram_model(data, masses, Switch(1))
            raw = detector_scores(model.detector, held.windows)
            pref = prefix_running_mean(raw, np.r_[held.lengths, held.calibration], ItemCount(0))
            maxima = run_maxima(pref[held.lengths.sum() :], held.calibration)
            scores = pref[: held.lengths.sum()][np.repeat(~held.benign, held.lengths)]
            rows.append(
                {
                    "case": case,
                    "recipient": str(m.rotation.recipient),
                    "seed": int(m.rotation.seed),
                    "layout": layout,
                    "powers": [pos, neg],
                    "positive": [float(g.sum()) for g in groups],
                    "total": [len(g) for g in groups],
                    "upload": model.upload,
                    "release": len(encode_detector(model.detector)),
                    "cal_top": np.sort(maxima)[-3:].tolist(),
                    "median": float(np.median(scores)),
                    **endpoints(held, raw),
                }
            )
    diagnostic = {}
    for v, g in zip(sites.views, groups, strict=True):
        truth = np.array([k not in p.benign for k in m.roles[v.lab]])
        diagnostic[str(v.lab)] = {
            "malicious": int(truth.sum()),
            "true_positive": int(g[truth].sum()),
        }
    return [{**row, "source_audit": diagnostic} for row in rows]


def main() -> None:
    verify_development_data()
    p = load_programs()
    groups = build_components(p)
    rows = []
    for m in reproduce_splits(p).manifests:
        excluded, _ = select(p, groups, m, "Mirai")
        for case, manifest in (
            ("excluded", excluded),
            ("scarce", matched_support(p, groups, m, excluded)),
        ):
            rows.extend(evaluate(p, manifest, len(groups), case))
    Path("outputs/support_pool.json").write_text(json.dumps(rows, allow_nan=False) + chr(10))


if __name__ == "__main__":
    main()
