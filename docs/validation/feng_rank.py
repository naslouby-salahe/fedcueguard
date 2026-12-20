"""Equal-device ridge sufficient statistics on reference-relative traffic features."""

import json
from pathlib import Path

import numpy as np
from docs.validation.crowdsensing import FILTERED
from docs.validation.feng_shift import DEVICES, evaluate, history, inputs, variants

N = 120


def device(d: int) -> dict:
    data = inputs(d)
    _, t, y = data
    q = variants(data, N)["rank"] - 0.5
    x = np.column_stack([q, np.abs(q)])
    views = {"instant": x, "multi": np.column_stack([x, history(x, t, 4), history(x, t, 16)])}
    result = {}
    for name, features in views.items():
        z = np.column_stack([features, np.ones(len(features))])
        normal = z[N:][y[N:] == 1]
        attack = z[N:][y[N:] > 1]
        gram = normal.T @ normal / len(normal) + attack.T @ attack / len(attack)
        result[name] = z, gram, attack.mean(0) - normal.mean(0), y
    return result


def main() -> None:
    if not FILTERED:
        raise ValueError("Use --filtered for matching packet and burst caches")
    sites = {d: device(d) for d in DEVICES}
    rows = []
    for d, views in sites.items():
        for name, (z, _, _, y) in views.items():
            train = [v[name] for k, v in sites.items() if k != d]
            gram = np.mean([v[1] for v in train], axis=0)
            rhs = np.mean([v[2] for v in train], axis=0)
            beta = np.linalg.solve(gram + 0.01 * np.eye(len(rhs)), rhs)
            rows.append(
                {"device": d, "view": name, "coefficients": len(beta), **evaluate(z @ beta, y, N)}
            )
    Path("outputs/feng_rank.json").write_text(json.dumps(rows, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
