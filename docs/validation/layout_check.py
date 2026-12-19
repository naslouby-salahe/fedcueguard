"""Check weight sensitivity on ten additional layouts using the same development programs."""

import json
from pathlib import Path

from docs.validation.mechanism import source_arms
from docs.validation.residual_host import score_record

from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import histogram_model
from fedcueguard.experiment.compact import layout_data, rotation_context
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import passed_senders, rotation_support
from fedcueguard.protocol.detector import detector_scores, encode_detector
from fedcueguard.types import Repetition, Switch

METHODS = (
    "count",
    "residual",
    "linear",
    "entropy_proxy",
    "quartic",
    "source_labels_residual",
    "traffic_residual",
)


def main() -> None:
    verify_development_data()
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)
    rows = []
    for i, m in enumerate(splits.manifests):
        if not rotation_support(programs, m).supported:
            continue
        ctx = rotation_context(programs, m, frozenset(passed_senders(screen, m.rotation)))
        targets, arms = source_arms(ctx, programs, m, i)
        for layout in range(15, 25):
            data = layout_data(ctx, Repetition(layout))
            for name in METHODS:
                fit = histogram_model(data, arms[name], Switch(1))
                meta = {
                    "seed": int(m.rotation.seed),
                    "recipient": str(m.rotation.recipient),
                    "layout": layout,
                    "method": name,
                    "upload_bytes": fit.upload,
                    "donor_bytes": 0
                    if name.startswith(("traffic", "source_labels"))
                    else sum(t.donor_bytes for t in targets),
                }
                rows.append(
                    score_record(
                        ctx,
                        detector_scores(fit.detector, ctx.held.windows),
                        meta,
                        [bytes(encode_detector(fit.detector))],
                    )
                )
    Path("outputs/layout_check.json").write_text(json.dumps(rows, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
