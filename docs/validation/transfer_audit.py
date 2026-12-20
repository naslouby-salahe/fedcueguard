"""Compare every nested decision and stress record against the frozen prior default."""

import json
from pathlib import Path

from docs.validation.final_table import summarize

OUT = Path("outputs")
OLD = Path("results")
ROTATIONS = 55
CHANGES = 2


def paired(folder: str, filename: str) -> zip:
    before = json.loads((OLD / folder / filename).read_text())
    after = json.loads((OUT / filename).read_text())
    return zip(before, after, strict=True)


def nested() -> dict:
    changed = []
    totals = {"inner": 0, "outer": 0, "rotations": 0}
    rows = []
    for old, new in paired("final", "nested.json"):
        if {**old, "outer": new["outer"]} != new:
            raise ValueError("Split or inner selection changed")
        totals["rotations"] += 1
        totals["inner"] += len(old["inner"])
        for a, b in zip(old["outer"], new["outer"], strict=True):
            totals["outer"] += 1
            if (
                old["case"] != "excluded"
                or a["method"] != "guarded-residual"
                or a["cal"] != max(v["cal"] for v in old["outer"])
            ):
                if a != b:
                    raise ValueError("Unrelated result changed")
                continue
            wire = sum(b[k] for k in ("upload", "control", "donor", "masks"))
            delta = b["coverage"] - a["coverage"]
            if {
                **a,
                "sha256": b["sha256"],
                "release": b["release"],
                "cut": b["cut"],
                "coverage": b["coverage"],
            } != b or delta < 0:
                raise ValueError("Transfer regression or changed costs")
            rows.append((old["recipient"], [b["coverage"], b["fpr"], delta, 0, wire, b["release"]]))
            if a != b:
                changed.append([old["recipient"], old["seed"], a, b])
    if totals["rotations"] != ROTATIONS or len(changed) != CHANGES:
        raise ValueError("Unexpected replay population")
    return {
        **totals,
        "changed": changed,
        "paired": summarize(rows, ("excluded", "clean", "full", "guarded")),
    }


def stress() -> dict:
    changed = []
    total = 0
    for a, b in paired("expanded", "breadth.json"):
        total += 1
        if a == b:
            continue
        if (a["family"], a["method"]) != ("Mirai", "guarded") or {
            **a,
            "prefix": b["prefix"],
            "window": b["window"],
            "release": b["release"],
        } != b:
            raise ValueError("Unrelated stress record changed")
        for score in ("prefix", "window"):
            if b[score]["coverage"] < a[score]["coverage"] or b[score]["fpr"] != a[score]["fpr"]:
                raise ValueError("Stress regression")
        changed.append([a["recipient"], a["seed"], a["layout"]])
    return {"total": total, "changed": changed}


if __name__ == "__main__":
    (OUT / "transfer_audit.json").write_text(
        json.dumps({"nested": nested(), "stress": stress()}, indent=2, allow_nan=False) + chr(10)
    )
