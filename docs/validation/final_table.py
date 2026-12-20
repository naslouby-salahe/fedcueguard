"""Paired architecture resampling with all seeds and perturbations kept together."""

import csv
import json
from collections import defaultdict
from itertools import product
from pathlib import Path

import numpy as np


def summarize(rows: list, keys: tuple) -> dict:
    a = np.array([row[1] for row in rows])
    domains = sorted({row[0] for row in rows})
    means = np.array([np.mean([v for d, v in rows if d == domain], axis=0) for domain in domains])
    bootstrap = means[np.array(list(product(range(len(domains)), repeat=len(domains))))].mean(1)
    lo, hi = np.percentile(bootstrap[:, 2:4], [2.5, 97.5], axis=0)
    avg = means.mean(0)
    return {
        **dict(zip(("case", "mode", "calibration", "method"), keys, strict=True)),
        "rows": len(rows),
        "domains": len(domains),
        "coverage": avg[0],
        "fpr": avg[1],
        "min_coverage": min(a[:, 0]),
        "max_fpr": max(a[:, 1]),
        "delta_coverage": avg[2],
        "low_cov": lo[0],
        "high_cov": hi[0],
        "delta_fpr": avg[3],
        "low_fpr": lo[1],
        "high_fpr": hi[1],
        "wire": avg[4],
        "release": avg[5],
        **{domain + "_coverage": v[0] for domain, v in zip(domains, means, strict=True)},
        **{domain + "_fpr": v[1] for domain, v in zip(domains, means, strict=True)},
    }


def verify(records: list) -> None:
    history = json.loads(Path("results/followup/proxy_guard.json").read_text())
    lookup = {
        (
            w["recipient"],
            w["seed"],
            w["mode"] + str(round(100 * w["noise"])) if w["noise"] else "clean",
            w["repeat"],
            w["method"],
        ): w
        for w in history
    }
    checked = set()
    for x in records:
        if x["case"] != "standard":
            continue
        full = max(v["cal"] for v in x["outer"])
        for v in x["outer"]:
            if v["method"] in ("plain", "guard", "residual") and v["cal"] == full:
                key = (x["recipient"], x["seed"], v["mode"], v["repeat"], v["method"])
                previous = lookup[key]
                if v["sha256"] != previous["detector_sha256"] or any(
                    v[k] != previous[k] for k in ("fpr", "coverage")
                ):
                    raise ValueError(f"Baseline drift at {key}")
                checked.add(key)
    expected = 585
    if len(checked) != expected:
        raise ValueError("Incomplete rotation matrix")


def main() -> None:
    records = json.loads(Path("outputs/nested.json").read_text())
    verify(records)
    groups = defaultdict(list)
    for x in records:
        full = max(r["cal"] for r in x["outer"])
        ref = {
            (r["mode"], r["repeat"], r["cal"]): r for r in x["outer"] if r["method"] == "residual"
        }
        for row in x["outer"]:
            base = ref[row["mode"], row["repeat"], row["cal"]]
            c, f = row["coverage"], row["fpr"]
            wire = row["masks"] + row["upload"] + row["donor"] + row["control"]
            values = [c, f, c - base["coverage"], f - base["fpr"], wire, row["release"]]
            methods = [row["method"]]
            if row["method"] == x["choice"]:
                methods.append("nested")
            for name in methods:
                for size, label in ((full, "full"), (59, "59")):
                    if row["cal"] == size:
                        groups[x["case"], row["mode"], label, name].append((x["recipient"], values))
    results = [summarize(groups[k], k) for k in sorted(groups)]
    with Path("outputs/final_table.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    main()
