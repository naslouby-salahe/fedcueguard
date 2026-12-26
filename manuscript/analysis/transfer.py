# Replay the study internals directly to verify published estimates.
# ruff: noqa: SLF001, PLR2004, S101
"""Replay frozen detectors. Keep complementary data outside training and calibration."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import patch

import numpy as np
from cohort import complementary, first_rows, positions

from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.adaptive import comparison as c
from fedcueguard.experiment.adaptive import programs as m
from fedcueguard.learning.baselines import forest
from fedcueguard.types import PoolDecision

if TYPE_CHECKING:
    from _csv import Writer

dest = Path("manuscript/evidence")


def report(  # noqa: PLR0913, PLR0917
    writer: Writer,
    key: str,
    method: str,
    group: str,
    scores: np.ndarray,
    lens: np.ndarray,
    families: np.ndarray,
    threshold: float,
    mask: np.ndarray,
) -> None:
    hits = np.add.reduceat(
        m.prefix_running_mean(scores, lens, 0) > threshold, np.cumsum(lens) - lens
    )
    pos = (families != "Benign") & mask
    neg = (families == "Benign") & mask
    tail = pos & (families != "Mirai")
    writer.writerow(
        [
            key,
            method,
            group,
            threshold,
            pos.sum(),
            neg.sum(),
            tail.sum(),
            np.sum(hits[pos] > 0),
            np.sum(hits[neg] > 0),
            np.sum(hits[tail] > 0),
            np.mean(hits[pos] / lens[pos]) if pos.any() else "",
        ]
    )


def main() -> None:  # noqa: C901, PLR0915
    import torch

    torch.set_num_threads(1)
    p = load_programs()
    splits = reproduce_splits(p)
    extra = dict(complementary(p))
    pos = positions(p)
    first = dict(first_rows(p))
    with Path("results/tables/performance/baseline_fits.csv").open() as f:
        base = {
            r["rotation"]: r
            for r in csv.DictReader(f)
            if r["case"] == "clean" and r["method"] == "forest"
        }
    with Path("results/tables/performance/program_fits.csv").open() as f:
        expected = {
            (r["case"], r["rotation"], r["method"]): r
            for r in csv.DictReader(f)
            if r["fault"] == "clean"
        }
    with (
        (dest / "transfer.csv").open("w") as out,
        (dest / "small_forests.csv").open("w") as fout,
        (dest / "uncapped.csv").open("w") as uout,
    ):
        writer, fw, uw = [csv.writer(x, lineterminator="\n") for x in (out, fout, uout)]
        writer.writerow(
            [
                "rotation",
                "method",
                "group",
                "threshold",
                "malware",
                "benign",
                "other",
                "detected",
                "alerts",
                "other_detected",
                "coverage",
            ]
        )
        fw.writerow(
            [
                "rotation",
                "case",
                "trees",
                "depth",
                "bytes",
                "coverage",
                "fpr",
                "detected",
                "alerts",
                "threshold",
            ]
        )
        uw.writerow(
            [
                "rotation",
                "case",
                "decision",
                "uncapped_digest",
                "coverage",
                "fpr",
                "any_hit",
            ]
        )
        for a in m.program_contexts(p, splits):
            ctx = a.context
            arch = ctx.rotation.recipient.value
            key = f"{arch}-{ctx.rotation.seed}"
            panels = ctx.sites.panels
            proxies = m.proxy_groups(
                m.DonorField(ctx.sites.views, ctx.passed, ctx.rotation), m.donor_variant(), panels
            )
            trial = m.ProgramTrial(a.index, next(m.conditions(a.case)), ctx, proxies)
            obs = m._targets(trial)
            layout = m.training_layout(
                panels, ctx.rotation.seed, m.study_config().compact.first_layout
            )
            for method in [m.ProgramMethod.GUARDED, m.ProgramMethod.PLAIN, m.ProgramMethod.TRAFFIC]:
                selected = (
                    m.ProgramMethod.PLAIN
                    if method == m.ProgramMethod.GUARDED
                    and obs.decision.mode != PoolDecision.ACCEPT
                    else method
                )
                model = m.histogram_model(layout, obs.arms[selected], 1)
                fit = m._score(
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
                ref = expected[a.case.value, key, selected.value]
                assert fit.detector_sha256 == ref["sha256"]
                if method == m.ProgramMethod.GUARDED:
                    uw.writerow(
                        [
                            key,
                            a.case.value,
                            obs.decision.mode.value,
                            fit.detector_sha256,
                            fit.coverage,
                            fit.fpr,
                            fit.any_hit,
                        ]
                    )
                if a.case != m.ProgramCase.STANDARD:
                    continue
                threshold = fit.evidence.threshold
                windows, lens, fam, near = extra[arch]
                scores = m.detector_scores(model.detector, windows)
                for group, mask in [("all", np.ones(len(lens), bool)), ("below99", near < 0.99)]:
                    report(writer, key, method.value, group, scores, lens, fam, threshold, mask)
                n = ctx.held.lengths
                order = np.concatenate(
                    [
                        np.argsort(pos[name]) + start
                        for name, start in zip(a.cohort.names, np.cumsum(n) - n, strict=True)
                    ]
                )
                raw_scores = m.detector_scores(model.detector, ctx.held.windows[: sum(n)])
                report(
                    writer,
                    key,
                    method.value,
                    "file",
                    raw_scores[order],
                    n,
                    np.array(a.cohort.families),
                    threshold,
                    np.ones(len(n), bool),
                )
                initial = np.vstack([first[name] for name in a.cohort.names]).astype(float)
                assert len(initial) == sum(n)
                report(
                    writer,
                    key,
                    method.value,
                    "first",
                    m.detector_scores(model.detector, initial),
                    n,
                    np.array(a.cohort.families),
                    threshold,
                    np.ones(len(n), bool),
                )
            if a.case == m.ProgramCase.SCARCE:
                continue
            cases = (
                [c.ComparisonCase.EXCLUDED]
                if a.case == m.ProgramCase.EXCLUDED
                else [c.ComparisonCase.CLEAN, c.ComparisonCase.CORRUPTED]
            )
            for case in cases:
                job = c._Job(a, case)
                samples = c._samples(job).samples
                held = ctx.held
                cfg = m.study_config()
                if case == c.ComparisonCase.CLEAN:
                    windows, lens, fam, near = extra[arch]
                    pred = forest.local_forests(
                        samples,
                        c.features(np.vstack([held.windows, windows])),
                        cfg.baselines.seed + a.index,
                    )
                    threshold = float(base[key]["threshold"])
                    check = m.prefix_running_mean(
                        pred.scores[: len(held.windows)],
                        np.concatenate([held.lengths, held.calibration]),
                        0,
                    )
                    _, cuts = m.measure(held, check)
                    np.testing.assert_allclose(
                        cuts[m.OperatingPoint.POPULATION_TAIL], threshold, rtol=1e-10
                    )
                    for group, mask in [
                        ("all", np.ones(len(lens), bool)),
                        ("below99", near < 0.99),
                    ]:
                        report(
                            writer,
                            key,
                            "forest",
                            group,
                            pred.scores[len(held.windows) :],
                            lens,
                            fam,
                            threshold,
                            mask,
                        )
                for trees, depth in [(1, 2), (3, 1)]:
                    rules = cfg.baselines.model_copy(update={"trees": trees, "depth": depth})
                    with patch.object(
                        forest,
                        "study_config",
                        return_value=cfg.model_copy(update={"baselines": rules}),
                    ):
                        pred = forest.local_forests(
                            samples, c.features(held.windows), cfg.baselines.seed + a.index
                        )
                    metrics = c._statistics(job, pred)
                    n = held.lengths
                    hits = (
                        np.maximum.reduceat(
                            m.prefix_running_mean(pred.scores[: sum(n)], n, 0), np.cumsum(n) - n
                        )
                        > metrics.threshold
                    )
                    fw.writerow(
                        [
                            key,
                            case.value,
                            trees,
                            depth,
                            pred.release,
                            metrics.coverage,
                            metrics.fpr,
                            hits[~held.benign].sum(),
                            hits[held.benign].sum(),
                            metrics.threshold,
                        ]
                    )


if __name__ == "__main__":
    main()
