"""Screen the richer supervised Feng controls on sources alone before outer evaluation."""

import json
from itertools import combinations
from pathlib import Path
from statistics import fmean

import numpy as np
from docs.validation.feng_shift import DEVICES, evaluate, inputs, variants

REFERENCE = 120
MIN_HIT = 0.8
MAX_ALERT = 0.05


def validate(data: dict, views: dict, name: str) -> dict:
    from sklearn.ensemble import HistGradientBoostingClassifier

    scores = {}
    for pair in combinations(DEVICES, 2):
        training = [i for i in DEVICES if i not in pair]
        x = np.vstack([views[i][name][REFERENCE:] for i in training])
        y = np.concatenate([data[i][-1][REFERENCE:] > 1 for i in training])
        model = HistGradientBoostingClassifier(
            max_iter=60,
            max_leaf_nodes=15,
            early_stopping=False,
            random_state=42,
            class_weight="balanced",
        )
        model.fit(x, y)
        for held, inner in (pair, pair[::-1]):
            score = model.predict_proba(views[inner][name])[:, 1]
            scores[held, inner] = evaluate(score, data[inner][-1], REFERENCE)
    return scores


def main() -> None:
    data = {d: inputs(d) for d in DEVICES}
    views = {d: variants(v, REFERENCE) for d, v in data.items()}
    rows = []
    for name in ("scaled", "context4", "context16"):
        candidates = validate(data, views, name)
        for outer in DEVICES:
            inner = {str(i): candidates[outer, i] for i in DEVICES if i != outer}
            hit = fmean(v["hit"] for v in inner.values())
            worst = max(v["fpr"] for v in inner.values())
            rows.append(
                {
                    "method": name,
                    "recipient": outer,
                    "inner": inner,
                    "mean_hit": hit,
                    "worst_fpr": worst,
                    "allowed": hit >= MIN_HIT and worst <= MAX_ALERT,
                }
            )
        print(name, flush=True)
    Path("outputs/applicability.json").write_text(
        json.dumps(rows, allow_nan=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
