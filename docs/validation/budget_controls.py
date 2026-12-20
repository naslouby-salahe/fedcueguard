"""Tiny FedAvg models and host-only boosted teachers with soft compact students."""

import json
from pathlib import Path

import numpy as np
from docs.validation.challengers import evaluate, features, federate
from docs.validation.residual_host import score_record, site_targets

from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import histogram_model
from fedcueguard.experiment.compact import CompactContext, layout_data, rotation_context
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import passed_senders, rotation_support
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.protocol.detector import detector_scores, encode_detector
from fedcueguard.types import Repetition, Switch


def teacher(ctx: CompactContext, labels: list, seed: int) -> list:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.model_selection import StratifiedKFold, cross_val_predict

    scores = []
    for j, (site, y) in enumerate(zip(ctx.sites.views, labels, strict=True)):
        model = HistGradientBoostingClassifier(
            max_iter=50,
            max_leaf_nodes=7,
            min_samples_leaf=5,
            class_weight="balanced",
            random_state=seed + j,
        )
        folds = StratifiedKFold(4, shuffle=True, random_state=seed + j)
        scores.append(
            cross_val_predict(model, site.hosts, y, cv=folds, method="predict_proba")[:, 1]
        )
    rows = []
    for frac in (0.5, 1.0):
        targets = [frac * p + (1 - frac) * g for p, g in zip(scores, labels, strict=True)]
        for block in (5, 10):
            data = layout_data(ctx, Repetition(block))
            fit = histogram_model(data, [EpisodeMasses(g, 1 - g) for g in targets], Switch(1))
            row = score_record(
                ctx,
                detector_scores(fit.detector, ctx.held.windows),
                {},
                [bytes(encode_detector(fit.detector))],
            )
            rows.append(
                {
                    "method": f"privileged{frac}",
                    "layout": block,
                    "round": 1,
                    "communication": fit.upload + row["mask_bytes"],
                    "release": row["wire_bytes"],
                    **{k: row[k] for k in ("coverage", "matched", "threshold", "fpr")},
                }
            )
    return rows


def compare(ctx: CompactContext, truth: list, seed: int) -> list:
    import torch

    targets = site_targets(ctx, seed)
    rows = []
    for label, ys in (("true", truth), ("proxy", [t.groups["donor"] for t in targets])):
        data = [
            (features(p.windows), torch.tensor(np.repeat(y, p.lengths), dtype=torch.long))
            for p, y in zip(ctx.sites.panels, ys, strict=True)
        ]
        tests = teacher(ctx, ys, seed)
        for name in ("tiny4", "tiny12"):
            for score, meta in federate(data, features(ctx.held.windows), name, seed):
                tests.append(evaluate(ctx, score, meta))
        rows.extend(
            {
                **r,
                "supervision": label,
                "extra_donor": sum(t.donor_bytes for t in targets) if label == "proxy" else 0,
            }
            for r in tests
        )
    return rows


def main() -> None:
    import torch

    torch.set_num_threads(1)
    verify_development_data()
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)
    rows = []
    for i, m in enumerate(splits.manifests):
        if not rotation_support(programs, m).supported:
            continue
        ctx = rotation_context(programs, m, frozenset(passed_senders(screen, m.rotation)))
        truth = [
            np.array([h not in programs.benign for h in m.roles[v.lab]]) for v in ctx.sites.views
        ]
        rows.extend(
            {"seed": int(m.rotation.seed), "recipient": str(m.rotation.recipient), **r}
            for r in compare(ctx, truth, 1701 + i)
        )
    Path("outputs/budget_controls.json").write_text(
        json.dumps(rows, allow_nan=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
