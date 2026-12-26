# Replay the study internals directly to verify published estimates.
# ruff: noqa: SLF001
import csv
from pathlib import Path

from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.adaptive import programs as m
from fedcueguard.types import GroupRule

p = load_programs()
s = reproduce_splits(p)
with Path("manuscript/evidence/isolated_labs.csv").open("w") as out:
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        [
            "rotation",
            "source",
            "programs",
            "method",
            "decision",
            "coverage",
            "fpr",
            "any_hit",
            "threshold",
            "detector_sha256",
        ]
    )
    for a in m.program_contexts(p, s):
        if a.case != m.ProgramCase.STANDARD:
            continue
        ctx = a.context
        panels = ctx.sites.panels
        k = f"{ctx.rotation.recipient.value}-{ctx.rotation.seed}"
        variant = m.donor_variant().model_copy(update={"rule": GroupRule.LOCAL_HOST, "donors": 0})
        proxies = m.proxy_groups(
            m.DonorField(ctx.sites.views, ctx.passed, ctx.rotation), variant, panels
        )
        trial = m.ProgramTrial(a.index, next(m.conditions(a.case)), ctx, proxies)
        for j, (site, panel, proxy) in enumerate(
            zip(ctx.sites.views, panels, proxies, strict=True)
        ):
            layout = m.training_layout(
                [panel], ctx.rotation.seed, m.study_config().compact.first_layout
            )
            g = proxy.groups
            pairs = [(g, m.source_probability(panel, g, ctx.rotation.seed, j))]
            dec = m.decide(pairs)
            for method, targets in [
                ("plain", [m.masses_from_groups(g)]),
                ("guarded", m.guarded_masses(pairs, dec)),
            ]:
                model = m.histogram_model(layout, targets, 1)
                f = m._score(
                    trial,
                    m._Candidate(
                        m.ProgramMethod.PLAIN,
                        model.detector,
                        model.upload,
                        m.Training(
                            decision=dec,
                            flips=(0,),
                            masks=0,
                            donor=0,
                            upload=model.upload,
                            control=0,
                        ),
                    ),
                )
                w.writerow(
                    [
                        k,
                        site.lab.value,
                        len(g),
                        method,
                        dec.mode.value,
                        f.coverage,
                        f.fpr,
                        f.any_hit,
                        f.evidence.threshold,
                        f.detector_sha256,
                    ]
                )
