"""Build the searchable results table from published aggregate and per-fit evidence."""

import csv
import json
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from statistics import fmean

from docs.validation.followup import N_EXTERNAL, ROOT, write
from docs.validation.frontier import comparisons

RESULTS = ROOT.parent
CURRENT = RESULTS / "current"
COVERAGE = 80
LIMIT = 5
ROTATION_TOLERANCE = 0.00001


def read(name: str) -> dict:
    return json.loads((CURRENT / f"{name}.json").read_text())


def table(path: Path) -> list[dict]:
    with path.open() as f:
        return list(csv.DictReader(f))


def rate(coverage: float | None, fpr: float | None, worst: float | None) -> str:
    if coverage is None or fpr is None:
        return "Unrated"
    if coverage < COVERAGE or fpr > LIMIT or (worst is not None and worst > LIMIT):
        return "Weak"
    return "Strong" if worst is not None else "Mean only"


def pct(value: float | None) -> float | None:
    return None if value is None else 100 * value


def number(value: str) -> float | None:
    return None if value in {"n/a", "", "nan"} else float(value)


def row(study: str, variant: str, **values: float | str | None) -> dict:
    minimum = values.get("min_coverage")
    if minimum is not None and minimum < COVERAGE:
        values["detail"] = ("Minimum below 80%. " + str(values.get("detail", ""))).strip()
    return {
        "study": study,
        "variant": variant,
        "rating": rate(values.get("coverage"), values.get("fpr"), values.get("worst_fpr")),
        **values,
    }


def robustness() -> None:
    groups = defaultdict(list)
    for r in json.loads((ROOT / "robust.json").read_text())["rows"]:
        key = tuple(r[k] for k in ("dataset", "schedule", "target", "personalized", "method"))
        for policy, metrics in r["metrics"].items():
            groups[(*key, policy)].append(metrics)
    write(
        "robust.csv",
        ["dataset", "schedule", "target", "personalized", "method", "policy"],
        groups,
        N_EXTERNAL,
    )


def subgroups() -> None:
    groups = defaultdict(list)
    families = defaultdict(list)
    for r in json.loads((ROOT / "sequence.json").read_text())["rows"]:
        for rule, metrics in r["metrics"].items():
            groups[r["dataset"], r["schedule"], r["target"], rule].append(metrics)
        if r["dataset"] == "cic_iot_diad_2024":
            for bucket, coverage in r["families"].items():
                families[r["schedule"], "changes", bucket].append(
                    {"coverage": coverage, "fpr": r["metrics"]["local"]["fpr"]}
                )
    for r in json.loads((ROOT / "families.json").read_text())["rows"]:
        features = "full" if r["ports"] else "no ports"
        for bucket, coverage in {**r["families"], "all": r["coverage"]}.items():
            families[r["schedule"], features, bucket].append(
                {"coverage": coverage, "fpr": r["fpr"]}
            )
    stress = defaultdict(list)
    for r in json.loads((ROOT / "stability.json").read_text())["rows"]:
        for rule, metrics in r["metrics"].items():
            stress[r["dataset"], r["schedule"], r["target"], r["method"], rule].append(metrics)
    write(
        "stability.csv", ["dataset", "schedule", "target", "method", "policy"], stress, N_EXTERNAL
    )
    write("sequence.csv", ["dataset", "schedule", "target", "policy"], groups, N_EXTERNAL)
    write("families.csv", ["schedule", "features", "bucket"], families, N_EXTERNAL)


def development() -> Iterator[dict]:
    rotations = defaultdict(list)
    for sample in table(RESULTS / "rotation_metrics.csv"):
        if sample["supported"] == "1" and sample["population_tail_coverage"] != "n/a":
            rotations[sample["study"], sample["variant"]].append(sample)
    for r in table(RESULTS / "variant_means.csv"):
        samples = rotations[r["study"], r["variant"]]
        coverage = [float(x["population_tail_coverage"]) for x in samples]
        rates = [float(x["population_tail_false_alerts"]) for x in samples]
        for data, key in (
            (coverage, "population_tail_coverage"),
            (rates, "population_tail_false_alerts"),
        ):
            if not data or abs(fmean(data) - float(r[key])) > ROTATION_TOLERANCE:
                raise ValueError(f"Rotation means disagree for {r['variant']}")
        yield row(
            r["study"],
            r["variant"],
            coverage=number(r["population_tail_coverage"]),
            fpr=number(r["population_tail_false_alerts"]),
            matched=number(r["ranking_matched_coverage"]),
            n=len(samples),
            min_coverage=min(coverage),
            worst_fpr=max(rates),
            over_5=sum(rate > LIMIT for rate in rates),
            detail="Extrema across supported rotation averages.",
        )

    for study in ("profiles", "replicate", "perturbations", "calibration_curve"):
        for r in read(study)["rows"]:
            name = " ".join(
                str(r[k])
                for k in ("label", "variant", "epsilon", "denoise", "sample_count")
                if k in r
            )
            yield row(
                study,
                name,
                coverage=pct(r["tail_coverage"]),
                fpr=pct(r.get("false_alerts", r.get("tail_false_alerts"))),
                matched=pct(r.get("matched_coverage")),
                **spread(r.get("fits", []), "false_alerts"),
            )

    for r in read("drift")["policy_rows"]:
        yield row(
            "drift",
            f"{r['policy']} {r['parameter']}",
            coverage=r["coverage"],
            fpr=r["false_alerts"],
        )

    for r in read("drift")["dedup_rows"]:
        yield row(
            "deduplication",
            r["mode"],
            coverage=pct(r["tail_coverage"]),
            fpr=pct(r["tail_false_alerts"]),
        )


def controls() -> Iterator[dict]:
    data = read("controls")
    for r in data["faults"]:
        v = r["means"]["population_tail"]
        yield row(
            "fault", str(r["variant"]), coverage=pct(v["coverage"]), fpr=pct(v["false_alerts"])
        )

    for r in data["guards"]:
        for name, a in r["arms"].items():
            v = a["population_tail"]
            yield row(
                "guard",
                r["fault"] + " " + name,
                coverage=pct(v["coverage"]),
                fpr=pct(v["false_alerts"]),
            )

    for panel, source, mode, n, matched in data["sensitivity"]:
        yield row("sensitivity", f"{panel} {source} {mode}", n=n, matched=number(matched))
    for study in ("lofo_rows", "cluster_rows", "fault_rows"):
        for r in read("generalization")[study]:
            name = " ".join(
                str(r[k])
                for k in ("family", "fold", "recipient", "kind", "rate", "corrupted")
                if k in r
            )
            yield row(
                study,
                name,
                coverage=pct(r.get("tail_coverage", r.get("screened_coverage"))),
                fpr=pct(r.get("false_alerts")),
                matched=pct(r.get("matched_coverage")),
                detail="unsupported" if r.get("supported") == 0 else "",
            )


def spread(rows: list[dict], key: str) -> dict:
    fpr = [r[key] for r in rows if r[key] is not None]
    return {"worst_fpr": pct(max(fpr)), "over_5": sum(100 * x > LIMIT for x in fpr)} if fpr else {}


def benchmarks() -> Iterator[dict]:
    for file in [*sorted(CURRENT.glob("*.json")), ROOT / "diad_replay.json"]:
        data = json.loads(file.read_text())
        if "dataset" not in data:
            continue
        for r in data["rows"]:
            name = " ".join(r[k] for k in ("model", "cue", "supervision"))
            sites = [
                v
                for split in data["splits"]
                for v in split["rows"]
                if all(v[k] == r[k] for k in ("model", "cue", "supervision"))
            ]
            yield row(
                file.stem,
                name,
                coverage=pct(r["tail_coverage"]),
                fpr=pct(r["tail_false_alerts"]),
                matched=pct(r["matched_coverage"]),
                n=r["tail_sites"],
                **spread(sites, "tail_false_alerts"),
            )

            if r["stream_coverage"] is not None:
                yield row(
                    file.stem,
                    name + " stream",
                    coverage=pct(r["stream_coverage"]),
                    fpr=pct(r["stream_false_alerts"]),
                    **spread(sites, "stream_false_alerts"),
                )

    groups = defaultdict(list)
    for r in read("ton_paired")["fits"]:
        groups[r["group"], r["strategy"]].append(r)
    for (group, strategy), fits in sorted(groups.items()):
        for metric, fpr in (("strict", "fpr"), ("stream", "stream_fpr"), ("aci", "aci_fpr")):
            yield row(
                "TON paired",
                f"{group} {strategy} {metric}",
                coverage=pct(fmean(r[metric] for r in fits)),
                fpr=pct(fmean(r[fpr] for r in fits)),
                worst_fpr=pct(max(r[fpr] for r in fits)),
                n=len(fits),
            )


def followups() -> Iterator[dict]:
    for study in ("external", "sealed", "robust", "sequence", "families", "stability"):
        for r in table(ROOT / f"{study}.csv"):
            name = " ".join(
                v
                for k, v in r.items()
                if k
                in {
                    "schedule",
                    "target",
                    "method",
                    "model",
                    "policy",
                    "subset",
                    "features",
                    "bucket",
                }
            )
            if "personalized" in r:
                name += " personalized" if r["personalized"] == "True" else " source-only"
            yield row(
                (study + " " + r.get("dataset", "")).strip(),
                name,
                n=r["n"],
                coverage=float(r["coverage"]),
                fpr=float(r["fpr"]),
                worst_fpr=float(r["worst_fpr"]),
                min_coverage=float(r["min_coverage"]),
                over_5=r["over_5"],
            )


def diagnostics() -> Iterator[dict]:
    for key, value in read("controls")["exchange"].items():
        yield row("exchange", key, detail=json.dumps(value))
    yield row("teaching", "source checks", detail=json.dumps(read("controls")["teaching"]))
    for name in ("contrasts", "uncertainty_intervals", "costs", "compact_intervals"):
        for r in table(RESULTS / f"{name}.csv"):
            label = next(iter(r.values()))
            if name in ("uncertainty_intervals", "compact_intervals"):
                label += " " + (r.get("contrast") or r["comparator"])
            yield row(name, label, detail=json.dumps(r))
    for r in read("paired_contrasts")["contrasts"]:
        yield row("paired contrasts", r["variant"] + " " + r["metric"], detail=json.dumps(r))
    for r in read("profiles")["contrasts"]:
        yield row("profile contrasts", r["comparator"], detail=json.dumps(r))
    for line in (CURRENT / "edge.txt").read_text().splitlines():
        yield row("edge verification", line.split(":")[0], detail=line)


def main() -> None:
    robustness()
    subgroups()
    rows = [*development(), *controls(), *benchmarks(), *followups(), *diagnostics()]
    rows.extend(row(name, variant, **values) for name, variant, values in comparisons())
    if len({(r["study"], r["variant"]) for r in rows}) != len(rows):
        raise ValueError("Duplicate scorecard key")
    with (RESULTS / "scorecard.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "study",
                "variant",
                "rating",
                "n",
                "coverage",
                "fpr",
                "min_coverage",
                "worst_fpr",
                "over_5",
                "matched",
                "detail",
            ],
            lineterminator="\n",
        )
        writer.writeheader()
        for item in rows:
            writer.writerow(
                {k: round(v, 5) if isinstance(v, float) else v for k, v in item.items()}
            )
    template = Path(__file__).with_name("scorecard.html").read_text()
    payload = json.dumps(rows, allow_nan=False).replace("<", "\\u003c")
    (RESULTS / "scorecard.html").write_text(template.replace("/*ROWS*/", payload))
    print(len(rows), "comparisons")


if __name__ == "__main__":
    main()
