"""Group new transfer, comparator and replay experiments with their own denominators."""

import json
from collections import defaultdict
from collections.abc import Iterator
from statistics import fmean

from docs.validation.followup import ROOT, aggregate


def grouped(name: str, fields: str) -> Iterator:
    data = json.loads((ROOT / f"{name}.json").read_text())
    groups = defaultdict(list)
    for r in data["rows"] if isinstance(data, dict) else data:
        key = " ".join(f"{key}={r[key]}" for key in fields.split())
        groups[key].append(r)
    yield from groups.items()


def training() -> Iterator:
    for name in ("challengers", "budget_controls"):
        for key, g in grouped(name, "supervision method round"):
            size = 30 if "privileged" in key else 15
            stats = aggregate(g, size)
            release = fmean(r["release"] for r in g)
            traffic = fmean(r["communication"] + r["extra_donor"] for r in g)
            stats.update(
                matched=100 * fmean(r["matched"] for r in g),
                detail=f"Mean training {traffic:.1f} B. Release {release:.1f} B. See limits.",
            )
            yield name, key, stats
    for key, g in grouped("weight_study", "method"):
        stats = aggregate(g, 60)
        stats["detail"] = f"Mean source effective sample fraction {fmean(r['ess'] for r in g):.3f}."
        yield "weight_study", key, stats
    for key, g in grouped("proxy_guard", "mode noise method"):
        yield "proxy_guard", key, aggregate(g, 45 if g[0]["noise"] else 15)


def transfer() -> Iterator:
    for name, fields in (("feng_shift", "reference method"), ("feng_compact", "view method")):
        for key, g in grouped(name, fields):
            stats = aggregate([{"coverage": r["hit"], "fpr": r["fpr"]} for r in g], 8)
            stats["detail"] = "Complete 30-second episode hit. Exploratory."
            yield name, key, stats
    for name in ("family_transfer", "support_control"):
        yield from holdouts(name)


def holdouts(name: str) -> Iterator:
    for key, g in grouped(name, "family recipient method cal"):
        if all(r["threshold"] is None for r in g):
            yield (
                name,
                key,
                {"n": len(g), "detail": "Abstained. Insufficient benign calibration."},
            )
        else:
            stats = aggregate(g, 5)
            stats["detail"] = (
                f"{g[0]['test_neg']} benign and {g[0]['test_pos']} attack groups. Reused splits."
            )
            yield name, key, stats


def replay() -> Iterator:
    for key, g in grouped("long_replay", "policy width"):
        for mode, hours in (("DIAD", True), ("IoMT", False)):
            rows = [r for r in g if bool(r["hours"]) == hours]
            n = sum(r["n"] for r in rows)
            hits = sum(r["hits"] for r in rows)
            lost = sum(r["lost"] for r in rows)
            suffix = sum(r["suffix"] for r in rows)
            rate = fmean(r["background"] / (r["hours"] or 1) for r in rows)
            unit = "starts/h" if hours else "starts"
            detail = f"New onsets {hits}/{n}. Lost {lost}. Tail {suffix}. BG {rate:.3f} {unit}."
            yield (
                "long_replay",
                f"{mode} {key}",
                {
                    "n": n,
                    "coverage": 100 * sum(r["active"] for r in rows) / (n * rows[0]["width"]),
                    "detail": detail,
                },
            )


def priority_checks() -> Iterator:
    for key, g in grouped("applicability", "method"):
        count = sum(r["allowed"] for r in g)
        best = max(r["mean_hit"] for r in g)
        detail = f"Accepted {count}/{len(g)} targets. Highest inner mean hit {best:.2%}."
        yield "applicability", key, {"n": len(g), "detail": detail}
    yield from training()
    yield from transfer()
    yield from replay()
