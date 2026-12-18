"""Audit saved follow-ups and rebuild the per-setting tables without raw inputs."""

import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import fmean
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2] / "results/followup"
N_EXTERNAL = 20
N_TRANSFER = 75
N_REPLAY = 600
ROUNDING = 0.000051
ALERT_LIMIT = 0.05


def replay() -> int:
    rows = json.loads((ROOT / "transfer.json").read_text())
    with ZipFile(ROOT.parent / "studies.zip") as archive:
        text = archive.read("results/exp_6_sealed_arm_a.csv").decode()
    models = {"compact_3c_f32": "fixed", "compact_2c_u8": "small"}
    policies = {"frozen_dev_thr": "frozen", "sealed_benign_recal": "local"}
    lookup = {(r["model"], r["policy"], r["recipient"], r["seed"], r["layout"]): r for r in rows}
    checked = set()
    for old in csv.DictReader(text.splitlines()):
        if old["dev_supported"] != "1" or old["model"] not in models:
            continue
        key = (
            models[old["model"]],
            policies[old["cal_mode"]],
            old["recipient"],
            int(old["seed"]),
            int(old["layout"]),
        )
        group = {"all_sealed": "all", "dev_disjoint_sealed": "distant"}[old["stratum"]]
        for saved, current in (("tail_cov", "coverage"), ("tail_fpr", "fpr"), ("tail_any", "hit")):
            delta = abs(float(old[saved]) - 100 * lookup[key][group][current])
            if not delta <= ROUNDING:
                raise ValueError((key, group, saved, delta))
        checked.add((*key, group))
    if len(checked) != N_REPLAY:
        raise ValueError("Incomplete sealed replay")
    return len(checked)


def aggregate(rows: list[dict], size: int) -> dict:
    if len(rows) != size:
        raise ValueError("Incomplete group")
    fprs = [r["fpr"] for r in rows]
    coverage = [r["coverage"] for r in rows]
    if not all(0 <= x <= 1 for x in fprs + coverage):
        raise ValueError("Invalid metric")
    return {
        "n": size,
        "coverage": round(100 * fmean(coverage), 3),
        "min_coverage": round(100 * min(coverage), 3),
        "fpr": round(100 * fmean(fprs), 3),
        "worst_fpr": round(100 * max(fprs), 3),
        "over_5": sum(x > ALERT_LIMIT for x in fprs),
    }


def write(name: str, fields: list[str], groups: dict, size: int) -> None:
    table = [
        {**dict(zip(fields, key, strict=True)), **aggregate(block, size)}
        for key, block in sorted(groups.items())
    ]
    with (ROOT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)


def main() -> None:
    transfer = json.loads((ROOT / "transfer.json").read_text())
    print(replay(), "archived rows matched")
    sealed = defaultdict(list)
    external = defaultdict(list)
    for r in transfer:
        for group in ("all", "distant"):
            sealed[r["model"], r["policy"], group].append(r[group])
    for study in ("shift", "history"):
        for r in json.loads((ROOT / f"{study}.json").read_text())["rows"]:
            for rule, metrics in r["metrics"].items():
                external[r["dataset"], r["schedule"], r["target"], r["method"], rule].append(
                    metrics
                )
    write(
        "external.csv", ["dataset", "schedule", "target", "method", "policy"], external, N_EXTERNAL
    )
    write("sealed.csv", ["model", "policy", "subset"], sealed, N_TRANSFER)


if __name__ == "__main__":
    main()
