"""Group repeated fits without treating a shared attack family as a separate fit."""

import json
from collections import defaultdict
from collections.abc import Iterator
from statistics import fmean

from docs.validation.followup import ALERT_LIMIT, ROOT, aggregate


def comparisons() -> Iterator[tuple[str, str, dict]]:
    groups = defaultdict(list)
    for name, fields in (
        ("horizon", ("target", "method")),
        ("privileged", ("target", "epsilon")),
        ("replicate", ("target", "epsilon")),
        ("noisy", ("epsilon",)),
    ):
        data = json.loads((ROOT / f"{name}.json").read_text())
        for r in data["rows"] if name == "horizon" else data:
            for policy, value in r["metrics"].items():
                if (
                    name == "horizon"
                    and r["target"] == "transport"
                    and "permuted" not in policy
                    and r["repeat"]
                ):
                    continue
                variant = " ".join([*(str(r[f]) for f in fields), policy])
                groups[name, variant].append(value)
    for (name, variant), group in sorted(groups.items()):
        size = 75
        if name == "horizon":
            size = 4 if variant.startswith("transport ") and "permuted" not in variant else 20
        result = aggregate(group, size)
        if "hit" in group[0]:
            result["detail"] = f"Episode hits {100 * fmean(v['hit'] for v in group):.3f}%"
        yield name, variant, result
    yield from transfers()
    yield from bindings()
    yield from paired_controls()
    yield from holdouts()


def transfers() -> Iterator[tuple[str, str, dict]]:
    groups = defaultdict(list)
    for name in (
        "specialist",
        "ensemble",
        "crossfit",
        "transfer_stress",
        "consensus",
        "contrast",
        "signatures",
    ):
        for r in json.loads((ROOT / f"{name}.json").read_text())["rows"]:
            if name == "transfer_stress":
                variant = f"{r['dataset']} {r['target']} {r['model']} {r['method']}"
            else:
                variant = f"{r['model']} {r['method']} {r['margin']}"
            groups[name, variant].append(r)
    for (name, variant), group in sorted(groups.items()):
        n = {"specialist": 40, "consensus": 4}.get(name, 20)
        yield name, variant, aggregate(group, n)
        for family in sorted(set().union(*(r["families"] for r in group))):
            subset = [
                {"coverage": r["families"][family], "fpr": r["fpr"]}
                for r in group
                if family in r["families"]
            ]
            yield name + " family", variant + " " + family, aggregate(subset, len(subset))


def bindings() -> Iterator[tuple[str, str, dict]]:
    data = json.loads((ROOT / "bindings.json").read_text())
    attack = [r for r in data["packet"] if r["attack"]]
    benign = [r for r in data["packet"] if not r["attack"]]
    for size in ("1024", "4096", "16384"):
        pos = [100 * r["blocks"][size] for r in attack]
        neg = [100 * r["blocks"][size] for r in benign]
        yield (
            "DIAD packet blocks",
            size,
            {
                "n": len(pos) + len(neg),
                "coverage": fmean(pos),
                "min_coverage": min(pos),
                "fpr": fmean(neg),
                "worst_fpr": max(neg),
                "over_5": sum(x > 100 * ALERT_LIMIT for x in neg),
                "detail": f"{len(pos)} attack and {len(neg)} benign recording prefixes",
            },
        )
    groups = defaultdict(list)
    for r in data["device"]:
        for field in ("coverage", "full_coverage"):
            variant = f"{r['method']} floor {r['floor']} {field}"
            groups[variant].append(
                {"coverage": fmean(a[field] for a in r["attacks"]), "fpr": r["fpr"]}
            )
    for variant, group in sorted(groups.items()):
        yield "UNSW ARP minutes", variant, aggregate(group, 10)


def paired_controls() -> Iterator[tuple[str, str, dict]]:
    for name in ("swaps", "swaps_extra"):
        groups = defaultdict(dict)
        for r in json.loads((ROOT / f"{name}.json").read_text()):
            mode = "single" if isinstance(r["repeat"], int) else r["repeat"]
            key = (r["recipient"], r["seed"], r["repeat"])
            group = groups[mode, r["target"]]
            if key in group:
                raise ValueError("Duplicate paired fit")
            group[key] = r
        for (mode, target), data in sorted(groups.items()):
            base = groups[mode, "donor"]
            if base.keys() != data.keys():
                raise ValueError("Missing paired controls")
            stats = aggregate(list(data.values()), 75 if mode == "single" else 15)
            stats["matched"] = 100 * fmean(r["matched"] for r in data.values())
            delta = [base[key]["coverage"] - r["coverage"] for key, r in data.items()]
            stats["detail"] = (
                f"Donor minus row {100 * fmean(delta):+.3f} pp. "
                f"Donor wins/ties/losses {sum(d > 0 for d in delta)}/"
                f"{delta.count(0)}/{sum(d < 0 for d in delta)}"
            )
            yield name, f"{mode} {target}", stats


def holdouts() -> Iterator[tuple[str, str, dict]]:
    rows = json.loads((ROOT / "checkpoint.json").read_text())["rows"]
    yield "DIAD suffix", "original sites", aggregate(rows[:4], 4)
    yield "DIAD suffix", "recording split", aggregate(rows[4:], 2)
    groups = defaultdict(list)
    for r in json.loads((ROOT / "chronology.json").read_text())["rows"]:
        groups[r["width"], r["method"]].append(r)
    for (width, method), group in sorted(groups.items()):
        yield "DIAD timestamp ARP", f"{width} {method}", aggregate(group, 8)
