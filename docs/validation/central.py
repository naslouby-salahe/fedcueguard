"""Centralized, labeled source controls with the same held-out program calibration."""

import json
from pathlib import Path

import numpy as np

from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.compact import rotation_context
from fedcueguard.experiment.support import measure, rotation_support
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.types import ItemCount, Metric, OperatingPoint


def main() -> None:
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    verify_development_data()
    programs = load_programs()
    rows = []
    for m in reproduce_splits(programs).manifests:
        if not rotation_support(programs, m).supported:
            continue
        ctx = rotation_context(programs, m, frozenset())
        data = np.vstack([p.windows for p in ctx.sites.panels])
        y = np.concatenate(
            [
                np.repeat([h not in programs.benign for h in m.roles[v.lab]], p.lengths)
                for v, p in zip(ctx.sites.views, ctx.sites.panels, strict=True)
            ]
        )
        seed = int(m.rotation.seed)
        for name, model in [
            ("logistic", LogisticRegression(max_iter=1500, class_weight="balanced")),
            (
                "forest",
                RandomForestClassifier(
                    n_estimators=100, max_depth=12, class_weight="balanced", random_state=seed
                ),
            ),
            (
                "hgb",
                HistGradientBoostingClassifier(
                    max_iter=100,
                    max_leaf_nodes=31,
                    early_stopping=False,
                    class_weight="balanced",
                    random_state=seed,
                ),
            ),
        ]:
            x = data
            test = ctx.held.windows
            if name == "logistic":
                scale = StandardScaler()
                x = scale.fit_transform(np.sign(data) * np.log1p(np.abs(data)))
                test = scale.transform(np.sign(test) * np.log1p(np.abs(test)))
            model.fit(x, y)
            scores = model.predict_proba(test)[:, 1]
            metrics, cuts = measure(
                ctx.held,
                prefix_running_mean(
                    scores, np.r_[ctx.held.lengths, ctx.held.calibration], ItemCount(0)
                ),
            )
            point = OperatingPoint.POPULATION_TAIL
            record = {
                "coverage": float(metrics[point][Metric.COVERAGE]),
                "fpr": float(metrics[point][Metric.FALSE_ALERTS]),
                "threshold": float(cuts[point]),
                "matched": float(metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]),
            }
            rows.append(
                {
                    "seed": seed,
                    "recipient": str(m.rotation.recipient),
                    "method": name,
                    "training_windows": len(y),
                    **{k: record[k] for k in ("coverage", "fpr", "threshold", "matched")},
                }
            )
    Path("outputs/central.json").write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
