"""Group repeated fits without treating a shared attack family as a separate fit."""

import json
from collections import defaultdict
from collections.abc import Iterator
from statistics import fmean, median

from docs.validation.followup import ALERT_LIMIT, ROOT, aggregate
from docs.validation.priority_table import priority_checks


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
    yield from residual_and_deployment()
    yield from paired_prefix()
    yield from diad_and_confirmation()
    yield from stream_diagnostics()
    yield from submission_checks()
    yield from priority_checks()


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


def residual_and_deployment() -> Iterator[tuple[str, str, dict]]:
    rh = json.loads((ROOT / "residual_host.json").read_text())
    groups = defaultdict(list)
    for r in rh["rows"]:
        groups[r["block"], r["mode"], r["method"]].append(r)
    for (block, mode, method), group in sorted(groups.items()):
        stats = aggregate(group, 15)
        stats["matched"] = 100 * fmean(r["matched"] for r in group)
        stats["detail"] = f"wire {fmean(r['wire_bytes'] for r in group):.0f} B"
        if group[0].get("centralized"):
            stats["detail"] += ". Centralized ridge fit"
        else:
            stats["detail"] += f". Mean training {fmean(map(training_bytes, group)):.0f} B"
        yield f"residual_host {block}", f"{mode} {method}", stats
    noisy = defaultdict(list)
    for r in rh["noisy_revisit"]:
        noisy[r["method"], r["epsilon"]].append(r)
    for (method, eps), group in sorted(noisy.items()):
        yield "noisy_revisit", f"{method} eps={eps}", aggregate(group, 75)
    dep = json.loads((ROOT / "deployment.json").read_text())
    b_grp = defaultdict(list)
    for r in dep["bench"]:
        b_grp[r["model"]].append(r)
    for model, group in sorted(b_grp.items()):
        if any(r["mismatches"] or r["fallback_mismatches"] for r in group):
            raise ValueError("Stream replay failed")
        stats = aggregate(group, 15)
        stats["detail"] = (
            f"wire {fmean(r['wire_bytes'] for r in group):.0f} B, "
            f"ram {fmean(r['ram_bytes'] for r in group):.0f} B, "
            f"median of pass medians {median(r['med_ns'] for r in group):.1f} ns"
        )
        yield "C stream parity", model, stats


def diad_and_confirmation() -> Iterator[tuple[str, str, dict]]:
    da = json.loads((ROOT / "diad_arp.json").read_text())
    h_grp = defaultdict(list)
    for r in da["horizons"]:
        h_grp[r["mode"], r["accumulator"], r["width"]].append(r)
    for (mode, acc, width), group in sorted(h_grp.items()):
        stats = aggregate(group, 8)
        stats["detail"] = (
            f"hit {100 * fmean(r['episode_hit_rate'] for r in group):.1f}%, "
            f"ttf {fmean(r['median_ttf_flows'] for r in group):.1f}f, "
            f"fph {fmean(r['false_alerts_per_hour'] for r in group):.1f}/h"
        )
        yield "DIAD ARP horizons", f"{mode} {acc} w{width}", stats
    for pen in (0.0, 0.25):
        sub = [r for r in da["original_panel_crossfit"] if r["penalty"] == pen]
        yield "DIAD panel crossfit", f"pen={pen} overall", aggregate(sub, 4)
        for fam in ("arp", "recon", "other_attack"):
            fsub = [{"coverage": r["families"][fam], "fpr": r["fpr"]} for r in sub]
            yield "DIAD panel crossfit", f"pen={pen} {fam}", aggregate(fsub, 4)
    c_grp = defaultdict(list)
    for r in da["compact_summary"]:
        c_grp[r["width"]].append(r)
    for width, group in sorted(c_grp.items()):
        stats = aggregate(group, 8)
        stats["detail"] = f"wire {fmean(r['wire_bytes'] for r in group):.0f} B"
        yield "DIAD compact summary", f"w{width}", stats
    cf = json.loads((ROOT / "confirmation.json").read_text())
    for r in cf["ciciomt_2024_arp"]["horizons"]:
        yield (
            "CICIoMT ARP refit",
            f"{r['mode']} {r['accumulator']} w{r['width']}",
            aggregate([r], 1),
        )
    u_grp = defaultdict(list)
    for r in cf["unsw_arp_sensor"]:
        u_grp[r["method"]].append({"coverage": r["full_coverage"], "fpr": r["fpr"]})
    for method, group in sorted(u_grp.items()):
        yield "UNSW ARP replay", method, aggregate(group, 10)


def stream_diagnostics() -> Iterator[tuple[str, str, dict]]:
    dep = json.loads((ROOT / "deployment.json").read_text())
    groups = defaultdict(list)
    for r in dep["missed_resets"]:
        name = f"{r['model']} cap={r['limit']} missed={100 * r['miss_rate']:g}%"
        groups["Missed resets", name].append(r)
    for r in dep["dropped_windows"]:
        name = f"{r['model']} drop={100 * r['drop_rate']:g}%"
        groups["Window loss", name].append(r)
    for (study, name), fits in groups.items():
        stats = aggregate(fits, 15)
        if study == "Window loss":
            stats["detail"] = (
                f"Full coverage {100 * fmean(r['original_coverage'] for r in fits):.2f}%. "
                f"Empty episodes {sum(r['empty_episodes'] for r in fits)}"
            )
        yield study, name, stats

    yield from stream_onsets()


def stream_onsets() -> Iterator[tuple[str, str, dict]]:
    elapsed = defaultdict(list)
    for r in json.loads((ROOT / "diad_arp.json").read_text())["elapsed_time"]:
        elapsed[r["mode"], r["accumulator"], r["window_sec"]].append(r)
    for (mode, acc, sec), fits in sorted(elapsed.items()):
        yield "DIAD elapsed", f"{mode} {acc} {sec:g}s", aggregate(fits, 6)

    mixed = defaultdict(list)
    for r in json.loads((ROOT / "continuous.json").read_text())["rows"]:
        mixed[r["mode"], r["policy"], r["width"]].append(r)
    for (mode, policy, width), fits in sorted(mixed.items()):
        trials = sum(r["trials"] for r in fits)
        hits = sum(r["new_onsets"] for r in fits)
        yield (
            "DIAD synthetic onset",
            f"{mode} {policy} w{width}",
            {
                "n": len(fits),
                "coverage": 100 * fmean(r["coverage"] for r in fits),
                "detail": (
                    f"New hits {hits}/{trials}. FPH mean {fmean(r['fph'] for r in fits):.2f}, "
                    f"worst {max(r['fph'] for r in fits):.2f}. "
                    f"Prefixes with alerts {sum(r['prefix_alerts'] for r in fits)}/{trials}. "
                    f"Clean hits {sum(r['clean_hits'] for r in fits)}/"
                    f"{sum(r['clean_trials'] for r in fits)}"
                ),
            },
        )
    cf = json.loads((ROOT / "confirmation.json").read_text())["ciciomt_2024_arp"]
    for r in cf["continuous"]:
        yield (
            "CICIoMT synthetic onset",
            f"{r['mode']} {r['policy']} w{r['width']}",
            {
                "n": r["trials"],
                "coverage": 100 * r["coverage"],
                "detail": (
                    f"New hits {r['new_onsets']}/{r['trials']}. "
                    f"Background starts {r['background_starts']}/{r['background_flows']} flows. "
                    f"Prefixes with alerts {r['prefix_alerts']}. "
                    f"Clean hits {r['clean_hits']}/{r['clean_trials']}"
                ),
            },
        )
    report = json.loads((ROOT / "prefix_report.json").read_text())
    for profile in ("residual", "traffic-soft"):
        fits = [r for r in report["fits"] if r["profile"] == profile]
        window = [r["window_metrics"]["population_tail"] for r in fits]
        yield (
            "Boundary-free detector",
            profile + "-window",
            aggregate([{"coverage": m["coverage"], "fpr": m["false_alerts"]} for m in window], 15),
        )
        metrics = [r["resettable_metrics"]["population_tail"] for r in fits]
        yield (
            "Compact resettable diagnostic",
            profile,
            aggregate([{"coverage": m["coverage"], "fpr": m["false_alerts"]} for m in metrics], 15),
        )


def training_bytes(r: dict) -> int:
    return r["upload_bytes"] + r["mask_bytes"] + r["teacher_delivery_bytes"] + r["donor_bytes"]


def paired_prefix() -> Iterator[tuple[str, str, dict]]:
    groups = defaultdict(dict)
    for r in json.loads((ROOT / "residual_host.json").read_text())["rows"]:
        key = r["recipient"], r["seed"], r["block"]
        method = r["mode"] + " " + r["method"]
        if key in groups[method]:
            raise ValueError(f"Duplicate prefix fit for {method}")
        groups[method][key] = r
    donor = groups["single1 donor_resid_cnt"]
    for method, fits in sorted(groups.items()):
        if fits.keys() != donor.keys():
            raise ValueError(f"Unpaired prefix fit for {method}")
        stats = aggregate(list(fits.values()), 30)
        delta = [donor[k]["coverage"] - v["coverage"] for k, v in fits.items()]
        stats["detail"] = (
            f"Single residual minus row {100 * fmean(delta):+.3f} pp. "
            f"Wins/ties/losses {sum(x > 0 for x in delta)}/{delta.count(0)}/"
            f"{sum(x < 0 for x in delta)}. Two blocks reuse 15 rotations."
        )
        yield "Paired prefix", method, stats


def submission_checks() -> Iterator[tuple[str, str, dict]]:
    intervals = {
        r["comparator"]: r
        for r in json.loads((ROOT / "uncertainty.json").read_text())
        if r["metric"] == "coverage"
    }
    for name, expected in (
        ("mechanism", 30),
        ("layout_check", 150),
        ("central", 15),
        ("crowdsensing", 8),
        ("crowdsensing_filtered", 8),
        ("external_controls", 8),
        ("external_controls_filtered", 8),
    ):
        source = json.loads((ROOT / f"{name}.json").read_text())
        groups = defaultdict(list)
        for r in source["rows"] if isinstance(source, dict) else source:
            groups[r["method"]].append(r)
        for method, group in groups.items():
            complete = name.startswith("external_controls")
            stats = aggregate(
                [
                    {"coverage": r["hit"] if complete else r["coverage"], "fpr": r["fpr"]}
                    for r in group
                ],
                expected,
            )
            if complete:
                stats["detail"] = (
                    "End-of-episode detection only. Host arms require recipient host data."
                )
            if name == "mechanism":
                r = intervals[method]
                low, high = r["interval"]
                stats["detail"] = (
                    f"Residual minus row {r['delta_pp']:+.3f} pp. "
                    f"Conditional component interval [{low:.3f}, {high:.3f}]."
                )
            yield name, method, stats
    yield from recovery_checks()


def recovery_checks() -> Iterator[tuple[str, str, dict]]:
    for name in ("recovery", "rearm", "accelerate", "paired_check"):
        groups = defaultdict(list)
        for r in json.loads((ROOT / f"{name}.json").read_text()):
            mode = r["site"].rsplit("_", 2)[0] if r["site"].startswith("comp_") else r["site"]
            policy = r["policy"] if "policy" in r else f"reset_{r['span']}"
            segment = r.get("segment", r.get("offset", 0))
            groups[mode, policy, r["width"], r.get("gap", 0), segment].append(r)
        for (mode, policy, width, gap, segment), group in groups.items():
            trials = sum(v.get("trials", v.get("n")) for v in group)
            hits = sum(v.get("hits", v.get("first")) for v in group)
            lost = sum(v["lost"] for v in group)
            suffix = sum(v.get("suffix_flows", v.get("suffix_alert_flows")) for v in group)
            reference = "fast" if name == "paired_check" else "restart"
            detail = (
                f"First hits {hits}/{trials}. Lost {lost} vs {reference}. "
                f"Benign alert flows {suffix} after first burst."
            )
            if gap:
                detail += (
                    f" Second hits {sum(v['second'] for v in group)}/{trials}. "
                    f"Lost {sum(v['lost_second'] for v in group)}."
                )
            bg = [v.get("background", v.get("background_starts")) for v in group]
            if group[0]["hours"] is not None:
                rate = fmean(b / v["hours"] for b, v in zip(bg, group, strict=True))
                detail += f" Mean {rate:.3f} starts/h."
            else:
                detail += f" Background starts {sum(bg)}."
            coverage = (
                100
                * sum(v.get("attack_flows", v.get("attack_alert_flows")) for v in group)
                / (width * trials)
            )
            yield (
                name,
                f"{mode} {policy} w{width} gap{gap} slice {segment}",
                {"coverage": coverage, "n": trials, "detail": detail},
            )
    for r in json.loads((ROOT / "arm_replay.json").read_text())["arm"]:
        if r["mismatches"]:
            raise ValueError("ARM parity")
        yield (
            "ARM emulation",
            r["cpu"] + " " + r["flag"],
            {
                "n": r["windows"],
                "detail": f"All flags match. Image {r['image_bytes']} B. "
                f"Observed stack writes {r['stack_touched']} B.",
            },
        )
