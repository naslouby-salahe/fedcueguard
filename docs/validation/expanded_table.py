"""Check exact split and repeat pairing before summarizing both neural schedules."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from docs.validation.final_table import summarize

OUT = Path("outputs")
TRANSFER = "--transfer" in sys.argv
NESTED = OUT / "nested.json" if TRANSFER else Path("results/final/nested.json")
NEURAL = Path("results/expanded") if TRANSFER else OUT
COUNT = 400


def load_reference() -> dict:
    references = {}
    for x in json.loads(NESTED.read_text()):
        if x["case"] == "scarce":
            continue
        full = max(v["cal"] for v in x["outer"])
        for v in x["outer"]:
            if v["method"] != "guarded-residual" or v["cal"] != full or v["repeat"]:
                continue
            if v["mode"] not in ("clean", "iid10"):
                continue
            key = ("excluded" if x["case"] == "excluded" else v["mode"], x["recipient"], x["seed"])
            if key in references:
                raise ValueError("Duplicate compact result")
            references[key] = v
    return references


def write(rows: list, filename: str) -> None:
    with (OUT / filename).open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=list(dict.fromkeys(k for r in rows for k in r)),
            lineterminator=chr(10),
        )
        writer.writeheader()
        writer.writerows(rows)


def compare() -> None:
    ref = load_reference()
    expected = {
        (*key, method, r)
        for key in ref
        for method in ("fedavg", "fedprox", "fedmd", "sentinel")
        for r in (10, 50)
    }
    groups = defaultdict(list)
    for (case, domain, _), v in ref.items():
        wire = sum(v[k] for k in ("upload", "masks", "control", "donor"))
        groups[case, "compact", 0, "guarded"].append(
            (domain, [v["coverage"], v["fpr"], 0, 0, wire, v["release"]])
        )
    for schedule in ("expanded", "minibatch"):
        records = json.loads((NEURAL / f"{schedule}.json").read_text())
        keys = {(v["case"], v["recipient"], v["seed"], v["method"], v["round"]) for v in records}
        if keys != expected or len(records) != COUNT or len(keys) != COUNT:
            raise ValueError("Unmatched runs")
        for v in records:
            case, domain = v["case"], v["recipient"]
            base = ref[case, domain, v["seed"]]
            if base["donor"] != v["donor"]:
                raise ValueError("Donor exchange mismatch")
            c, f = v["coverage"], v["fpr"]
            data = [
                c,
                f,
                c - base["coverage"],
                f - base["fpr"],
                v["wire"] + v["donor"],
                v["release"],
            ]
            groups[case, schedule, v["round"], v["method"]].append((domain, data))
    rows = []
    for key in sorted(groups):
        row = summarize(groups[key], key)
        row["schedule"] = row.pop("mode")
        row["round"] = row.pop("calibration")
        rows.append(row)
    write(rows, "matched.csv")


def breadth() -> None:
    groups = defaultdict(list)
    for v in json.loads((OUT / "breadth.json").read_text()):
        for score in ("prefix", "window"):
            key = (v["family"], v["mode"], v["method"], score)
            groups[key].append(v)
    rows = []
    for (family, mode, method, score), records in sorted(groups.items()):
        a = np.array([[v[score][m] for m in ("coverage", "fpr", "hit")] for v in records])
        rows.append(
            {
                "population": family,
                "mode": mode,
                "method": method,
                "score": score,
                "rotations": len({(v["seed"], v["recipient"]) for v in records}),
                "min_positive": min(v["positive"] for v in records),
                "min_negative": min(v["negative"] for v in records),
                "guard_acceptance": np.mean([v["accepted"] for v in records]),
                "coverage": a[:, 0].mean(),
                "fpr": a[:, 1].mean(),
                "hit": a[:, 2].mean(),
                "min_coverage": a[:, 0].min(),
                "max_fpr": a[:, 1].max(),
            }
        )
    write(rows, "breadth.csv")


if __name__ == "__main__":
    breadth()
    compare()
