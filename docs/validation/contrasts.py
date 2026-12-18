"""Calculate paired sensitivity to the five development split seeds."""

import json
from pathlib import Path

import numpy as np

RESULTS = Path("results/current")
RANDOM_SEED = 9317
DRAWS = 10000


def contrasts(rows: list[dict]) -> list[dict]:
    base = rows[0]["fits"]
    keys = [(f["rotation"], f["layout"]) for f in base]
    seeds = sorted({rotation["seed"] for rotation, _ in keys})
    indices = np.random.default_rng(RANDOM_SEED).integers(len(seeds), size=(DRAWS, len(seeds)))
    summaries = []
    for row in rows[1:]:
        fits = row["fits"]
        if [(f["rotation"], f["layout"]) for f in fits] != keys:
            raise ValueError("Rotation or layout mismatch")
        for metric in ("matched", "strict", "false_alerts"):
            diff = np.array(
                [100 * (f[metric] - b[metric]) for f, b in zip(fits, base, strict=True)]
            )
            blocks = np.array([diff[[r["seed"] == s for r, _ in keys]].mean() for s in seeds])
            low, high = np.quantile(blocks[indices].mean(axis=1), [0.025, 0.975])
            summaries.append(
                {
                    "variant": row["variant"],
                    "metric": metric,
                    "mean_pp": float(diff.mean()),
                    "by_seed_pp": dict(zip(map(str, seeds), blocks.tolist(), strict=True)),
                    "resampled_pp": [float(low), float(high)],
                }
            )
    return summaries


if __name__ == "__main__":
    study = json.loads((RESULTS / "replicate.json").read_text())
    output = {
        "reference": study["rows"][0]["variant"],
        "random_seed": RANDOM_SEED,
        "draws": DRAWS,
        "contrasts": contrasts(study["rows"]),
    }
    (RESULTS / "paired_contrasts.json").write_text(json.dumps(output, indent=2) + "\n")
