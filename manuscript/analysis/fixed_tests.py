# Replay the study internals directly to verify published estimates.
# ruff: noqa: SLF001, PLR2004, S101
import csv
import json
from pathlib import Path

import numpy as np

from fedcueguard.experiment.studies.extensions import external as m
from fedcueguard.learning.calibration import calibration_thresholds
from fedcueguard.types import OperatingPoint

with Path("manuscript/evidence/fixed_tests.csv").open("w") as out:
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        [
            "dataset",
            "recipient",
            "columns",
            "varying",
            "unique_scores",
            "threshold",
            "distinct_cal_peaks",
            "tied_cal_peaks",
            "tied_attack_windows",
            "attack_windows",
            "coverage",
            "fpr",
        ]
    )
    for name in ["n_baiot", "hitl_iot", "cic_iot_diad_2024"]:
        cohort = m.load_external_dataset(m.ExternalDataset(name))
        report = json.loads((Path("outputs/reports") / name / "external.json").read_text())
        for i in range(4):
            x = m.build_loso_site(cohort, i)
            data = np.vstack([p.windows for p in x.train_panels])
            mode = m.CueMode.MULTICUE_MAXZ
            cols = m.cue_columns(cohort, mode)
            groups = [
                m.traffic_groups(m.extract_cue_mode(m.program_means(p), ref, mode, cols))
                for p, ref in zip(x.train_panels, x.ben_refs, strict=True)
            ]
            s = m._baseline_scores(x, groups, m._cross_site_models()[0]).scores
            n = sum(x.test_panel.lengths)
            cal = s[n:]
            lens = x.cal_panel.lengths
            t = calibration_thresholds(cal, lens)[OperatingPoint.POPULATION_TAIL]
            peaks = np.maximum.reduceat(cal, np.cumsum(lens) - lens)
            hits = s[:n][np.repeat(~x.test_ben, x.test_panel.lengths)]
            cov = np.mean(hits > t)
            fpr = np.mean(
                np.maximum.reduceat(s[:n], np.cumsum(x.test_panel.lengths) - x.test_panel.lengths)[
                    x.test_ben
                ]
                > t
            )
            z = next(
                y
                for y in report["splits"][i]["rows"]
                if y["cue"] == "multicue_maxz" and y["model"] == "compact_three_cycle_float32"
            )
            assert abs(z["tail_coverage"] - cov) < 1e-8
            assert abs(z["tail_false_alerts"] - fpr) < 1e-8
            w.writerow(
                [
                    name,
                    i,
                    data.shape[1],
                    sum(np.any(data > 0, axis=0) & ~np.all(data > 0, axis=0)),
                    len(np.unique(s)),
                    t,
                    len(np.unique(peaks)),
                    sum(peaks == t),
                    sum(hits == t),
                    len(hits),
                    cov,
                    fpr,
                ]
            )
