from pathlib import Path

import duckdb
from matplotlib.figure import Figure
from pydantic import TypeAdapter

from fedcueguard.paths import publication_file, study_figure
from fedcueguard.runtime.logs import stage
from fedcueguard.runtime.storage import read_record
from fedcueguard.types import (
    BaselineMethod,
    CommunicationRow,
    Coordinate,
    DataIntegrityError,
    ExportDate,
    FrozenRecord,
    ItemCount,
    LineStyle,
    PairedGainRow,
    PaperFile,
    PaperLabel,
    ProgramMethod,
    ProxyFault,
    StudyFigure,
    Unit,
    VotePlotRow,
)


class StudyStyle(FrozenRecord):
    colors: list[PaperLabel]
    markers: list[PaperLabel]
    patterns: list[PaperLabel]
    gains_size: tuple[Coordinate, Coordinate]
    votes_size: tuple[Coordinate, Coordinate]
    communication_size: tuple[Coordinate, Coordinate]
    zero_color: PaperLabel
    zero_width: Coordinate
    dot_area: Coordinate
    label_size: Coordinate
    vote_ticks: list[ItemCount]
    votes_bottom: Coordinate
    communication_bottom: Coordinate
    communication_gap: Coordinate


def _save(fig: Figure, dest: Path) -> None:
    fig.savefig(dest, metadata={ExportDate.PDF: None})
    fig.clear()


def _paired(rows: list[PairedGainRow], style: StudyStyle) -> Figure:
    labels = ("(a) Local host", "(b) Peer guidance", "(c) Weighting", "(d) Mixed counts")
    fig = Figure(figsize=style.gains_size, layout="constrained")
    axes = fig.subplots(ncols=len(labels), sharey=True)
    y = range(len(rows))
    names = {"mips": "MIPS", "mipsel": "MIPSel", "x86": "x86"}
    rotations = (row[0].rsplit("-", 1) for row in rows)
    axes[0].set_yticks(y, [f"{names.get(arch, arch)} {seed}" for arch, seed in rotations])
    axes[0].invert_yaxis()
    gains = ([row[1:][index] for row in rows] for index in range(len(labels)))
    for i, (ax, label, values) in enumerate(zip(axes, labels, gains, strict=True)):
        x = [v * Unit.PERCENT for v in values]
        ax.axvline(0, color=style.zero_color, lw=style.zero_width)
        ax.hlines(y, 0, x, color=style.colors[i], lw=1)
        ax.scatter(x, y, color=style.colors[i], s=style.dot_area)
        ax.set_title(label)
        ax.xaxis.grid()
    fig.supxlabel("Coverage difference (percentage points)", fontsize=style.label_size)
    return fig


def _votes(rows: list[VotePlotRow], style: StudyStyle) -> Figure:
    totals = {total for _, _, total, *_ in rows}
    if not style.vote_ticks or totals != {style.vote_ticks[-1]}:
        raise DataIntegrityError("Vote axis does not match the observed trial counts")
    fig = Figure(figsize=style.votes_size)
    faults = (ProxyFault.INDEPENDENT, ProxyFault.CLUSTERED)
    axes = fig.subplots(ncols=len(faults), sharey=True)
    labels = ("Full vote", "Majority only", "Veto only", "Ordinary gap")
    for ax, fault, label in zip(axes, faults, ("(a) Independent", "(b) Block"), strict=True):
        selected = [row for row in rows if row[0] == fault]
        x = range(len(selected))
        counts = zip(*(values for _, _, _, *values in selected), strict=True)
        for i, (y, name) in enumerate(zip(counts, labels, strict=True)):
            ax.plot(
                x,
                y,
                marker=style.markers[i],
                color=style.colors[i],
                label=name,
                linestyle=style.patterns[i],
                markerfacecolor=LineStyle.NO_LINE if i else style.colors[i],
            )
        ax.set_xticks(x, [f"{row[1]:.0%}" for row in selected])
        ax.set_title(label)
        ax.set_xlabel("Proxy flip rate")
        ax.set_yticks(style.vote_ticks)
        ax.yaxis.grid()
    axes[0].set_ylabel(f"Acceptances in {style.vote_ticks[-1]} trials")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncols=len(labels))
    fig.subplots_adjust(bottom=style.votes_bottom)
    return fig


def _communication(rows: list[CommunicationRow], style: StudyStyle) -> Figure:
    fig = Figure(figsize=style.communication_size)
    cost, risk = fig.subplots(ncols=2)
    methods = (
        ProgramMethod.GUARDED,
        BaselineMethod.FOREST,
        BaselineMethod.AVG,
        BaselineMethod.PROX,
        BaselineMethod.DISTILL,
        BaselineMethod.MENTOR,
    )
    labels = ("FedCueGuard", "Forest", "FedAvg", "FedProx", "FedMD", "Sentinel")
    for i, (method, label) in enumerate(zip(methods, labels, strict=True)):
        points = [row for row in rows if row[0] == method]
        if not points:
            raise DataIntegrityError(f"No communication checkpoints for {method}")
        x = [kb for _, _, kb, _, _ in points]
        y = [coverage * Unit.PERCENT for _, _, _, coverage, _ in points]
        cost.semilogx(x, y, marker=style.markers[i], color=style.colors[i], label=label)
        risk.plot(
            [points[-1][-1] * Unit.PERCENT], [y[-1]], marker=style.markers[i], color=style.colors[i]
        )
    cost.set_title("(a) Training communication")
    cost.set_xlabel("Cumulative exchange (kB, log scale)")
    risk.set_title("(b) Final models")
    risk.set_xlabel("False positive rate (%)")
    for ax in (cost, risk):
        ax.set_ylabel("Coverage (%)")
        ax.grid()
    fig.legend(*cost.get_legend_handles_labels(), loc="lower center", ncols=len(labels))
    fig.subplots_adjust(bottom=style.communication_bottom, wspace=style.communication_gap)
    return fig


@stage
def draw(root: Path, db: duckdb.DuckDBPyConnection) -> None:
    style = read_record(publication_file(PaperFile.STUDY), StudyStyle)
    paired = study_figure(root, StudyFigure.PAIRED_GAINS)
    votes = study_figure(root, StudyFigure.VOTE_SENSITIVITY)
    costs = study_figure(root, StudyFigure.COMMUNICATION_PERFORMANCE)
    gains = TypeAdapter(list[PairedGainRow]).validate_python(db.table(paired.stem).fetchall())
    trials = TypeAdapter(list[VotePlotRow]).validate_python(
        db.table(votes.stem)
        .project("fault, rate, trials, full_vote, majority, veto, ordinary_vote")
        .fetchall()
    )
    checkpoints = TypeAdapter(list[CommunicationRow]).validate_python(
        db.table(costs.stem).fetchall()
    )
    _save(_paired(gains, style), paired)
    _save(_votes(trials, style), votes)
    _save(_communication(checkpoints, style), costs)
