from pathlib import Path

import typer

from fedcueguard.config import runtime_settings, study_config
from fedcueguard.datasets.prepare import prepare_parquet, prepare_tables
from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.pipeline import (
    compact_study,
    cost_study,
    doctor_study,
    enrichment_study,
    evaluate_study,
    exchange_study,
    screen_study,
    split_study,
    subset_study,
    teach_study,
    uncertainty_study,
)
from fedcueguard.experiment.studies.reports import (
    attribution_study,
    budget_study,
    fault_study,
    federated_study,
    forest_study,
    guard_study,
    sensitivity_study,
)
from fedcueguard.reporting.release import ReleasePlan, export_edge, predict_windows, release_model
from fedcueguard.reporting.results import (
    baseline_study,
    extension_study,
    program_study,
    publish_results,
    residual_study,
    write_results,
)
from fedcueguard.runtime.accelerator import verify_cuda
from fedcueguard.runtime.logs import configure_logging, prune_run_logs, stage, timed_run
from fedcueguard.runtime.provenance import record_run
from fedcueguard.runtime.resources import monitored_resources
from fedcueguard.runtime.reuse import source_snapshot
from fedcueguard.types import (
    Architecture,
    ExtensionStudy,
    ExtensionTarget,
    ExternalDataset,
    FedCueGuardError,
    LogVerbosity,
    PublicationScope,
    ReleaseFormat,
    Repetition,
    Rotation,
    Seed,
)


@stage
def read_configuration() -> None:
    _ = runtime_settings()
    _ = study_config()


def prepare_run(context: typer.Context, verbosity: LogVerbosity = LogVerbosity.INFO) -> None:
    configure_logging(verbosity)
    read_configuration()
    prune_run_logs()
    context.with_resource(source_snapshot(record_run()))
    context.with_resource(monitored_resources())
    context.with_resource(timed_run())


app = typer.Typer(add_completion=False, no_args_is_help=True, callback=prepare_run)


@stage
def doctor() -> None:
    verify_cuda()
    doctor_study()


@stage
def parquet() -> None:
    prepare_parquet()
    _ = verify_development_data()


@stage
def prepare() -> None:
    prepare_tables()
    _ = verify_development_data()


@stage
def sensitivity() -> None:
    _ = verify_development_data()
    programs = load_programs()
    sensitivity_study(programs, reproduce_splits(programs))


@stage
def splits() -> None:
    split_study()


@stage
def screen() -> None:
    _ = verify_development_data()
    programs = load_programs()
    screen_study(programs, reproduce_splits(programs))


@stage
def teach() -> None:
    _ = verify_development_data()
    programs = load_programs()
    _ = teach_study(programs, reproduce_splits(programs))


@stage
def evaluate() -> None:
    _ = verify_development_data()
    programs = load_programs()
    evaluate_study(programs, reproduce_splits(programs))


@stage
def exchange() -> None:
    _ = verify_development_data()
    programs = load_programs()
    exchange_study(programs, reproduce_splits(programs))


@stage
def compact() -> None:
    _ = verify_development_data()
    programs = load_programs()
    compact_study(programs, reproduce_splits(programs))


@stage
def forests() -> None:
    _ = verify_development_data()
    programs = load_programs()
    forest_study(programs, reproduce_splits(programs))


@stage
def budget() -> None:
    _ = verify_development_data()
    programs = load_programs()
    budget_study(programs, reproduce_splits(programs))


@stage
def attribution() -> None:
    _ = verify_development_data()
    programs = load_programs()
    attribution_study(programs, reproduce_splits(programs))


@stage
def faults() -> None:
    _ = verify_development_data()
    programs = load_programs()
    fault_study(programs, reproduce_splits(programs))


@stage
def uncertainty() -> None:
    _ = verify_development_data()
    programs = load_programs()
    uncertainty_study(programs, reproduce_splits(programs))


@stage
def enrichment() -> None:
    _ = verify_development_data()
    programs = load_programs()
    enrichment_study(programs, reproduce_splits(programs))


@stage
def diagnostics() -> None:
    _ = verify_development_data()
    programs = load_programs()
    write_results(programs, reproduce_splits(programs))


@stage
def costs() -> None:
    _ = verify_development_data()
    programs = load_programs()
    cost_study(programs, reproduce_splits(programs))


@stage
def subsets() -> None:
    _ = verify_development_data()
    programs = load_programs()
    subset_study(programs, reproduce_splits(programs))


@stage
def guards() -> None:
    _ = verify_development_data()
    programs = load_programs()
    guard_study(programs, reproduce_splits(programs))


@stage
def federated() -> None:
    _ = verify_development_data()
    programs = load_programs()
    federated_study(programs, reproduce_splits(programs))


@stage
def release(
    seed: Seed,
    recipient: Architecture,
    layout: Repetition | None = None,
    profile: ReleaseFormat = ReleaseFormat.GUARDED_RESIDUAL,
) -> None:
    _ = verify_development_data()
    programs = load_programs()
    chosen = study_config().compact.first_layout if layout is None else layout
    _ = release_model(
        programs,
        reproduce_splits(programs),
        Rotation(seed=seed, recipient=recipient),
        ReleasePlan(chosen, profile),
    )


@stage
def predict(directory: Path, request: Path, output: Path, feedback: Path | None = None) -> None:
    _ = predict_windows(directory, request, output, feedback)


@stage
def edge() -> None:
    _ = verify_development_data()
    programs = load_programs()
    _ = export_edge(programs, reproduce_splits(programs))


@stage
def profiles() -> None:
    _ = verify_development_data()
    programs = load_programs()
    target = ExtensionTarget(ExtensionStudy.PROFILES, None, None)
    extension_study(programs, reproduce_splits(programs), target)


@stage
def generalization() -> None:
    _ = verify_development_data()
    programs = load_programs()
    target = ExtensionTarget(ExtensionStudy.GENERALIZATION, None, None)
    extension_study(programs, reproduce_splits(programs), target)


@stage
def perturbations() -> None:
    _ = verify_development_data()
    programs = load_programs()
    target = ExtensionTarget(ExtensionStudy.PERTURBATIONS, None, None)
    extension_study(programs, reproduce_splits(programs), target)


@stage
def drift() -> None:
    _ = verify_development_data()
    programs = load_programs()
    target = ExtensionTarget(ExtensionStudy.DRIFT, None, None)
    extension_study(programs, reproduce_splits(programs), target)


@stage
def calibration() -> None:
    _ = verify_development_data()
    programs = load_programs()
    target = ExtensionTarget(ExtensionStudy.CALIBRATION, None, None)
    extension_study(programs, reproduce_splits(programs), target)


@stage
def external(dataset: ExternalDataset) -> None:
    _ = verify_development_data()
    programs = load_programs()
    target = ExtensionTarget(ExtensionStudy.EXTERNAL, dataset, None)
    extension_study(programs, reproduce_splits(programs), target)


@stage
def replicate(cohort: Path | None = None) -> None:
    _ = verify_development_data()
    programs = load_programs()
    target = ExtensionTarget(ExtensionStudy.REPLICATE, None, cohort)
    extension_study(programs, reproduce_splits(programs), target)


@stage
def results(scope: PublicationScope = PublicationScope.FULL) -> None:
    publish_results(scope)


@stage
def baselines() -> None:
    _ = verify_development_data()
    programs = load_programs()
    baseline_study(programs, reproduce_splits(programs))


@stage
def experiment() -> None:
    _ = verify_development_data()
    programs = load_programs()
    program_study(programs, reproduce_splits(programs))


@stage
def residual() -> None:
    _ = verify_development_data()
    programs = load_programs()
    residual_study(programs, reproduce_splits(programs))


for _command in (
    doctor,
    prepare,
    parquet,
    splits,
    sensitivity,
    screen,
    teach,
    evaluate,
    exchange,
    compact,
    forests,
    budget,
    attribution,
    federated,
    faults,
    subsets,
    enrichment,
    costs,
    results,
    guards,
    uncertainty,
    release,
    predict,
    edge,
    profiles,
    generalization,
    perturbations,
    drift,
    calibration,
    external,
    replicate,
    residual,
    experiment,
    baselines,
    diagnostics,
):
    app.command(
        hidden=_command
        not in (
            prepare,
            parquet,
            splits,
            release,
            predict,
            residual,
            experiment,
            baselines,
            forests,
            federated,
            generalization,
            external,
            results,
        )
    )(_command)


def main() -> None:
    try:
        app()
    except FedCueGuardError as error:
        raise SystemExit(f"{type(error).__name__}: {error}") from error
