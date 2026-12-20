"""Paired source controls and scalar-state replay for the fixed Feng endpoint model."""

import json
from pathlib import Path

import numpy as np
from docs.validation.crowdsensing import FILTERED, arrays, deviation
from docs.validation.feng_memory import assess, memory
from docs.validation.feng_rank import N, device
from docs.validation.feng_shift import DEVICES, inputs, variants

from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.partition import gap_cut, traffic_groups

SPAN = 24
FLOOR = 0.25


def site(d: int) -> dict:
    data = inputs(d)
    _, t, y = data
    q = variants(data, N)["rank"] - 0.5
    x = np.column_stack([q, np.abs(q)])
    x -= x[:N].mean(0)
    z = memory(x, t, SPAN)
    _, h, labels, _, _ = arrays(d)
    if not np.array_equal(labels, y):
        raise ValueError("Host alignment failed")
    use = np.isfinite(h).all(1) & (np.arange(len(h)) >= N)
    dev = deviation(h[use], h[:N][np.isfinite(h[:N]).all(1)])
    bits = np.column_stack([dev > v for v in (0.5, 1, 2, 4, 8)]).astype(np.int64)
    cue = np.abs(z[use]).mean(1)
    return {
        "x": x,
        "t": t,
        "z": z,
        "y": y,
        "use": use,
        "bits": bits,
        "cue": cue,
        "moment": fixed_point_moment(cue, bits.astype(float)),
    }


def statistics(source: dict, other: dict, method: str) -> tuple:
    use = source["use"]
    if method == "label":
        z = source["z"][N:]
        g = (source["y"][N:] > 1).astype(float)
    else:
        z = source["z"][use]
        g = gap_cut(source["bits"] @ other["moment"])
        cue = source["cue"]
        if method == "traffic" or not np.ptp(g) or np.dot(g - g.mean(), cue) <= 0:
            g = traffic_groups(cue)
    a, b = z[g == 1], z[g == 0]
    return a.T @ a / len(a) + b.T @ b / len(b), a.mean(0) - b.mean(0)


def predict(train: list, test: dict, method: str) -> dict:
    grams = []
    rhs = []
    for v in train:
        other = max((s for s in train if s is not v), key=lambda s: len(s["cue"]))
        gram, delta = statistics(v, other, method)
        grams.append(gram)
        rhs.append(delta)
    beta = np.linalg.solve(np.mean(grams, 0) + 0.01 * np.eye(len(rhs[0])), np.mean(rhs, 0))
    packed = beta.astype("<f4").tobytes()
    weights = np.frombuffer(packed, dtype="<f4")
    projected = test["x"] @ weights
    score = memory(projected[:, None], test["t"], SPAN).ravel()
    expected = test["z"] @ weights
    np.testing.assert_allclose(score, expected, atol=1e-12, rtol=1e-12)
    result = assess(score, test["y"], FLOOR)
    if not np.array_equal(
        score > result["cut"], expected > assess(expected, test["y"], FLOOR)["cut"]
    ):
        raise ValueError("Scalar replay disagrees")
    return {
        "forward": forward(score, test, FLOOR),
        "method": method,
        "weights_bytes": len(packed),
        "epochs": len(score),
        **result,
    }


def forward(score: np.ndarray, test: dict, floor: float | None) -> dict:
    t = test["t"]
    after = t > t[: 2 * N].max()
    mask = (np.arange(len(t)) < 2 * N) | after
    return assess(score[mask], test["y"][mask], floor)


def main() -> None:
    if not FILTERED:
        raise ValueError("Use --filtered")
    sites = {d: site(d) for d in DEVICES}
    baseline = {d: device(d)["multi"] for d in DEVICES}
    rows = []
    for d, test in sites.items():
        train = [v for k, v in sites.items() if k != d]
        sources = [v for k, v in baseline.items() if k != d]
        gram = np.mean([v[1] for v in sources], axis=0)
        rhs = np.mean([v[2] for v in sources], axis=0)
        beta = np.linalg.solve(gram + 0.01 * np.eye(len(rhs)), rhs)
        score = baseline[d][0] @ beta
        rows.append(
            {
                "device": d,
                "method": "multi",
                "forward": forward(score, test, None),
                **assess(score, test["y"], None),
            }
        )
        rows.extend(
            {"device": d, **predict(train, test, method)} for method in ("label", "peer", "traffic")
        )
    Path("outputs/feng_replay.json").write_text(
        json.dumps(rows, allow_nan=False, indent=2) + chr(10)
    )


if __name__ == "__main__":
    main()
