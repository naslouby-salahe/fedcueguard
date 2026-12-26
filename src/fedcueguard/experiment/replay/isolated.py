from pathlib import Path

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import load_programs
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import histogram_model, source_probability
from fedcueguard.experiment.adaptive.programs import replay_score
from fedcueguard.experiment.compact import training_layout
from fedcueguard.experiment.replay.controls import control_trial, standard_contexts
from fedcueguard.experiment.replay.records import evidence_writer
from fedcueguard.learning.adaptive_ferns import masses_from_groups
from fedcueguard.learning.residual import decide, guarded_masses
from fedcueguard.runtime.logs import stage
from fedcueguard.types import (
    ControlPartition,
    EvidenceFile,
    FitColumn,
    IsolatedWeight,
    ItemCount,
    Switch,
)


@stage
def replay(root: Path) -> None:
    programs = load_programs()
    splits = reproduce_splits(programs)
    with evidence_writer(root, EvidenceFile.ISOLATED_LABS) as writer:
        writer.writerow(
            (
                FitColumn.ROTATION,
                "source",
                "programs",
                FitColumn.METHOD,
                "decision",
                "coverage",
                "fpr",
                "any_hit",
                FitColumn.THRESHOLD,
                "detector_sha256",
            )
        )
        for setup in standard_contexts(programs, splits):
            trial = control_trial(setup, ControlPartition.LOCAL)
            rotation = setup.context.rotation
            sites = setup.context.sites
            sources = zip(sites.views, sites.panels, trial.proxies, strict=True)
            for index, (site, panel, proxy) in enumerate(sources):
                layout = training_layout(
                    [panel], rotation.seed, study_config().compact.first_layout
                )
                groups = proxy.groups
                probability = source_probability(panel, groups, rotation.seed, ItemCount(index))
                pairs = [(groups, probability)]
                decision = decide(pairs)
                for method, targets in (
                    (IsolatedWeight.PLAIN, [masses_from_groups(groups)]),
                    (IsolatedWeight.GUARDED, guarded_masses(pairs, decision)),
                ):
                    model = histogram_model(layout, targets, Switch(1))
                    fit = replay_score(trial, model, decision, (ItemCount(0),))
                    writer.writerow(
                        (
                            f"{rotation.recipient}-{rotation.seed}",
                            site.lab,
                            len(groups),
                            method,
                            decision.mode,
                            fit.coverage,
                            fit.fpr,
                            fit.any_hit,
                            fit.evidence.threshold,
                            fit.detector_sha256,
                        )
                    )
