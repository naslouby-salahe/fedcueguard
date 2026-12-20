"""Separate the effect of pooling, confidence, proxy quality and source labels."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from docs.validation.residual_host import score_record, site_targets

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs, load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitManifest, reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import histogram_model, source_probability
from fedcueguard.experiment.compact import CompactContext, layout_data, rotation_context
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import passed_senders, rotation_support
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.protocol.detector import detector_scores, encode_detector
from fedcueguard.types import ItemCount, Repetition, Switch


def weighted(g: np.ndarray, p: np.ndarray, floor: float, power: int) -> tuple[EpisodeMasses, float]:
    w = floor + np.abs(g - p) ** power
    return EpisodeMasses(g * w, (1 - g) * w), float(w.mean() ** 2 / np.mean(w**2))


TOLERANCE = 0.03


def robust(g: np.ndarray, p: np.ndarray, local: np.ndarray) -> dict:
    delta = np.mean(g != local)
    clipped = np.minimum(0.1 + np.square(g - p), 0.25)
    plain = EpisodeMasses(g, 1 - g)
    original = weighted(g, p, 0.1, 2)[0]
    return {
        "capped": EpisodeMasses(g * clipped, (1 - g) * clipped),
        "guard": plain if delta > TOLERANCE else original,
        "local_guard": EpisodeMasses(local, 1 - local) if delta > TOLERANCE else original,
    }


def perturb(ctx: CompactContext, m: SplitManifest, i: int, programs: Programs) -> tuple:
    arms = defaultdict(list)
    diagnostics = defaultdict(list)
    for j, (t, panel, v) in enumerate(
        zip(site_targets(ctx, 1701 + i), ctx.sites.panels, ctx.sites.views, strict=True)
    ):
        original = t.groups["donor"]
        y = np.array([h not in programs.benign for h in m.roles[v.lab]])
        u = np.random.default_rng([206, i, j]).random(len(y))
        for rate in (0, 0.01, 0.05, 0.1, 0.2, 0.4):
            g = np.where(u < rate, 1 - original, original)
            prob = (
                source_probability(panel, g, m.rotation.seed, ItemCount(j))
                if rate
                else t.probs["donor"]
            )
            settings = (
                [(0.1, 2), (1.0, 0)]
                if rate
                else [
                    (f, b) for f in (0, 0.001, 0.01, 0.03, 0.05, 0.1, 0.2, 0.3, 1.0) for b in (1, 2)
                ]
                + [(1.0, 0)]
            )
            for name, mass in robust(g, prob, t.groups["local_host"]).items():
                key = f"noise{rate}_{name}"
                arms[key].append(mass)
                w = mass.positive + mass.negative
                labels = mass.positive > 0
                diagnostics[key].append(
                    [
                        w.mean() ** 2 / np.mean(w**2),
                        float(np.mean(labels != y)),
                        float(w[labels != y].sum() / w.sum()),
                    ]
                )
            for floor, b in settings:
                key = f"noise{rate}_floor{floor}_p{b}"
                mass, ess = weighted(g, prob, floor, b) if b else (EpisodeMasses(g, 1 - g), 1.0)
                arms[key].append(mass)
                w = mass.positive + mass.negative
                diagnostics[key].append(
                    [ess, float(np.mean(g != y)), float(w[g != y].sum() / w.sum())]
                )
    return arms, diagnostics


def main() -> None:
    verify_development_data()
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)
    rows = []
    for i, m in enumerate(splits.manifests):
        if not rotation_support(programs, m).supported:
            continue
        ctx = rotation_context(programs, m, frozenset(passed_senders(screen, m.rotation)))
        arms, diag = perturb(ctx, m, i, programs)
        for block in range(4):
            data = layout_data(ctx, Repetition(study_config().compact.first_layout + 5 * block))
            for name, masses in arms.items():
                fit = histogram_model(data, masses, Switch(1))
                ess, wrong, share = np.mean(diag[name], 0)
                meta = {
                    "method": name,
                    "block": block + 1,
                    "seed": int(m.rotation.seed),
                    "recipient": str(m.rotation.recipient),
                    "ess": ess,
                    "wrong": wrong,
                    "share": share,
                    "upload_bytes": fit.upload,
                    "donor_bytes": 0,
                }
                row = score_record(
                    ctx,
                    detector_scores(fit.detector, ctx.held.windows),
                    meta,
                    [bytes(encode_detector(fit.detector))],
                )
                rows.append(
                    {
                        k: row[k]
                        for k in (
                            *list(meta)[:-2],
                            "coverage",
                            "fpr",
                            "threshold",
                            "detector_sha256",
                        )
                    }
                )
    Path("outputs/weight_study.json").write_text(json.dumps(rows, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
