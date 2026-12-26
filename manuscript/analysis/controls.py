# Replay the study internals directly to verify published estimates.
# ruff: noqa: SLF001, PLR2004, S101
import csv
import dataclasses as dc
from pathlib import Path

from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.adaptive import programs as m
from fedcueguard.types import GroupRule

p = load_programs()
s = reproduce_splits(p)
with Path("results/tables/performance/program_fits.csv").open() as source:
    reference = {
        (r["rotation"], r["method"]): r["sha256"]
        for r in csv.DictReader(source)
        if r["case"] == "standard" and r["fault"] == "clean"
    }
splits = {
    (a.case, a.manifest.rotation.recipient, a.manifest.rotation.seed): a.manifest
    for a in m.program_splits(p, s)
}
with Path("manuscript/evidence/proxy_agreement.csv").open("w") as out:
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        [
            "case",
            "rotation",
            "grouping",
            "source",
            "count",
            "proxy",
            "malware",
            "true_positive",
        ]
    )
    for a in m.program_contexts(p, s):
        ctx = a.context
        panels = ctx.sites.panels
        k = f"{ctx.rotation.recipient.value}-{ctx.rotation.seed}"
        man = splits[a.case, ctx.rotation.recipient, ctx.rotation.seed]
        for arm, variant in [
            ("peer", m.donor_variant()),
            (
                "local",
                m.donor_variant().model_copy(update={"rule": GroupRule.LOCAL_HOST, "donors": 0}),
            ),
        ]:
            proxies = m.proxy_groups(
                m.DonorField(ctx.sites.views, ctx.passed, ctx.rotation), variant, panels
            )
            for site, proxy in zip(ctx.sites.views, proxies, strict=True):
                names = man.roles[site.lab]
                y = [str(p.families[p.positions[n]]).lower() != "benign" for n in names]
                g = proxy.groups > 0.5
                w.writerow(
                    [
                        a.case.value,
                        k,
                        arm,
                        site.lab.value,
                        len(g),
                        sum(g),
                        sum(y),
                        sum(b and h for b, h in zip(y, g, strict=True)),
                    ]
                )
with Path("manuscript/evidence/clean_controls.csv").open("w") as out:
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        [
            "rotation",
            "partition",
            "accepted",
            "decision",
            "method",
            "statistics",
            "coverage",
            "fpr",
            "any_hit",
            "sha256",
        ]
    )
    for a in m.program_contexts(p, s):
        if a.case != m.ProgramCase.STANDARD:
            continue
        ctx = a.context
        panels = ctx.sites.panels
        k = f"{ctx.rotation.recipient.value}-{ctx.rotation.seed}"
        layout = m.training_layout(panels, ctx.rotation.seed, m.study_config().compact.first_layout)
        for arm, variant in [
            ("peer", m.donor_variant()),
            (
                "local",
                m.donor_variant().model_copy(update={"rule": GroupRule.LOCAL_HOST, "donors": 0}),
            ),
            ("cue", m.prefix_variant(m.ReleaseFormat.TRAFFIC_SOFT)),
        ]:
            proxies = m.proxy_groups(
                m.DonorField(ctx.sites.views, ctx.passed, ctx.rotation), variant, panels
            )
            trial = m.ProgramTrial(a.index, next(m.conditions(a.case)), ctx, proxies)
            obs = m._targets(trial)
            for method in [m.ProgramMethod.PLAIN, m.ProgramMethod.GUARDED]:
                for stat in (
                    ["mixed", "share", "seen"]
                    if arm == "peer" and method == m.ProgramMethod.GUARDED
                    else ["mixed"]
                ):
                    data = layout
                    if stat != "mixed":
                        data = dc.replace(
                            layout,
                            coverage=tuple(
                                dc.replace(v, seen=v.share)
                                if stat == "share"
                                else dc.replace(v, share=v.seen)
                                for v in layout.coverage
                            ),
                        )
                    model = m.histogram_model(data, obs.arms[method], 1)
                    f = m._score(
                        trial,
                        m._Candidate(
                            m.ProgramMethod.PLAIN,
                            model.detector,
                            model.upload,
                            m.Training(
                                decision=obs.decision,
                                flips=obs.flips,
                                masks=0,
                                donor=0,
                                upload=model.upload,
                                control=0,
                            ),
                        ),
                    )
                    if (
                        arm != "local"
                        and stat == "mixed"
                        and (arm == "peer" or method == m.ProgramMethod.PLAIN)
                    ):
                        assert (
                            reference[k, method.value if arm == "peer" else "traffic"]
                            == f.detector_sha256
                        )
                    w.writerow(
                        [
                            k,
                            arm,
                            sum(v.accepted for v in proxies),
                            obs.decision.mode.value,
                            method.value,
                            stat,
                            f.coverage,
                            f.fpr,
                            f.any_hit,
                            f.detector_sha256,
                        ]
                    )
cfg = m.study_config()
m.study_config = lambda: cfg.model_copy(
    update={
        "generalization": cfg.generalization.model_copy(update={"flip_rates": (0.01, 0.02, 0.05)})
    }
)
with Path("manuscript/evidence/low_noise.csv").open("w") as out:
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        [
            "recipient",
            "seed",
            "fault",
            "rate",
            "repeat",
            "method",
            "decision",
            "min_gap",
            "median_gap",
            "median_ordinary",
            "coverage",
            "fpr",
            "any_hit",
            "sha256",
            "min_ordinary",
        ]
    )
    for a in m.program_contexts(p, s):
        if a.case != m.ProgramCase.STANDARD:
            continue
        ctx = a.context
        for f in m._rotation(ctx, a.index, a.case):
            c = f.condition
            if not c.rate or f.method == m.ProgramMethod.TRAFFIC:
                continue
            d = f.training.decision
            z = sorted(q.weighted for q in d.sites)
            o = sorted(q.ordinary for q in d.sites)
            w.writerow(
                [
                    ctx.rotation.recipient.value,
                    ctx.rotation.seed,
                    c.fault.value,
                    c.rate,
                    c.repeat,
                    f.method.value,
                    d.mode.value,
                    z[0],
                    z[1],
                    o[1],
                    f.coverage,
                    f.fpr,
                    f.any_hit,
                    f.detector_sha256,
                    o[0],
                ]
            )
