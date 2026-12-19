"""Exploratory end-of-episode controls on the independent sensing devices."""

import json
from pathlib import Path

import numpy as np
from docs.validation.crowdsensing import REF, TAG, arrays, result


def inputs(d: int) -> dict:
    x, h, y, _, _ = arrays(d)
    summary = x.sum(1)
    net = np.column_stack((summary, x.std(1), summary[:, 1:] / np.maximum(1, summary[:, 0:1])))
    out = {"y": y[REF:]}
    for name, v in (("packet", net), ("host", h)):
        ref = v[:REF][np.isfinite(v[:REF]).all(1)]
        med = np.median(ref, axis=0)
        scale = np.maximum(1e-5, np.percentile(ref, 75, axis=0) - np.percentile(ref, 25, axis=0))
        z = np.arcsinh((v - med) / scale)
        out[name] = z[REF:]
        out[name + "_reference"] = z[:REF][np.isfinite(z[:REF]).all(1)]
    return out


def evaluate(d: int, sites: dict, view: str) -> list:
    from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
    from sklearn.neighbors import NearestNeighbors

    held = sites[d]
    data = held[view]
    ref = held[view + "_reference"]
    train = [v for i, v in sites.items() if i != d]
    x = np.vstack([v[view] for v in train])
    label = np.concatenate([v["y"] > 1 for v in train])
    keep = np.isfinite(x).all(1)
    model = HistGradientBoostingClassifier(
        max_iter=100, class_weight="balanced", early_stopping=False, random_state=41
    )
    model.fit(x[keep], label[keep])
    usable = np.isfinite(data).all(1)
    valid = np.where(usable[:, None], data, 0.0)
    forest = IsolationForest(n_estimators=150, random_state=41).fit(ref)
    near = NearestNeighbors(n_neighbors=3).fit(ref)
    rows = []
    for method, z in [
        ("source_hgb", model.decision_function(valid)),
        ("isolation", -forest.score_samples(valid)),
        ("nearest", near.kneighbors(valid)[0].mean(1)),
        ("maximum", np.abs(valid).max(1)),
        ("mean", np.abs(valid).mean(1)),
    ]:
        # Complete episode score. Never emit a retroactive window decision.
        if not usable[:REF].all():
            continue
        row = result(
            d, view + "_" + method, np.repeat(z[usable, None], 6, axis=1), held["y"][usable]
        )
        row.pop("coverage")
        rows.append(row)
    return rows


def main() -> None:
    sites = {i: inputs(i) for i in range(1, 9)}
    rows = [r for view in ("packet", "host") for d in sites for r in evaluate(d, sites, view)]
    Path(f"outputs/external_controls{TAG}.json").write_text(
        json.dumps(rows, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
