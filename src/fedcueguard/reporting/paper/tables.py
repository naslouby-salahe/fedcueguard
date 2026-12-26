from pathlib import Path

import duckdb
from matplotlib.figure import Figure
from pydantic import TypeAdapter

from fedcueguard.reporting.paper.catalog import Appearance, Tabulation, destination
from fedcueguard.runtime.storage import write_text
from fedcueguard.types import (
    Alignment,
    Coordinate,
    DataIntegrityError,
    ExportDate,
    Extension,
    Ink,
    ItemCount,
    LabelWeight,
    PaperLabel,
    PaperRow,
    TableFormat,
    TableText,
)


def _escaped(cell: PaperLabel) -> TableText:
    if cell.startswith(TableFormat.EMPHASIS):
        value = _escaped(PaperLabel(cell.removeprefix(TableFormat.EMPHASIS)))
        return TableText(r"\textbf{" + value + "}")
    special = frozenset("_%&$#")
    return TableText("".join(f"\\{c}" if c in special else c for c in cell))


def _tex(t: Tabulation, rows: list[PaperRow]) -> TableText:
    spec = "l" * t.left + "r" * (len(t.headings) - t.left)
    lines = [r"\begin{tabular}{@{}" + spec + r"@{}}", r"\toprule"]
    for i, row in enumerate([tuple(t.headings), *rows]):
        if i == 1:
            lines.append(r"\midrule")
        elif t.group and (i - 1) % t.group == 0:
            lines.append(r"\addlinespace")
        lines.append(" & ".join(_escaped(c) for c in row) + r" \\")
    lines.extend([r"\bottomrule", r"\end{tabular}", ""])
    return TableText("\n".join(lines))


def _widths(t: Tabulation, rows: list[PaperRow], style: Appearance) -> list[Coordinate]:
    return [
        Coordinate(
            max(len(heading) + 1, *(len(row[i]) for row in rows)) * style.cell_width + style.padding
        )
        for i, heading in enumerate(t.headings)
    ]


def _separator(i: ItemCount, t: Tabulation) -> Ink | None:
    if i == 1:
        return Ink.GREY
    if t.group and i > 1 and (i - 1) % t.group == 0:
        return Ink.GRID
    return None


def _preview(path: Path, t: Tabulation, rows: list[PaperRow], style: Appearance) -> None:
    widths = _widths(t, rows, style)
    width = max(sum(widths), len(t.title) * style.title_size / 2, len(t.note) * style.note_size / 2)
    spread = (width - sum(widths)) / (len(widths) - 1)
    step = style.row_height
    height = step * (len(rows) + style.table_margin)
    fig = Figure(figsize=(width / style.inset, height / style.inset))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, width)
    ax.set_ylim(0, height)
    ax.set_axis_off()
    ax.text(0, height - step, t.title, fontsize=style.title_size, weight=LabelWeight.BOLD)
    ax.plot([0, width], [height - step * style.rule_offset] * 2, color=Ink.BLACK, lw=1)
    for i, row in enumerate([tuple(t.headings), *rows]):
        y = height - step * (i + 2)
        if separator := _separator(ItemCount(i), t):
            ax.plot(
                [0, width],
                [y + step / 2] * 2,
                color=separator,
                lw=style.line_width,
            )
        start = 0
        for j, (cell, length) in enumerate(zip(row, widths, strict=True)):
            left = j < t.left
            ax.text(
                start if left else start + length,
                y,
                cell.removeprefix(TableFormat.EMPHASIS),
                ha=Alignment.LEFT if left else Alignment.RIGHT,
                va=Alignment.CENTER,
                fontsize=style.text_size,
                weight=LabelWeight.BOLD
                if not i or cell.startswith(TableFormat.EMPHASIS)
                else LabelWeight.REGULAR,
            )
            start += length + spread
    ax.plot([0, width], [step * style.rule_offset] * 2, color=Ink.BLACK, lw=1)
    ax.text(0, step / 2, t.note, fontsize=style.note_size, color=Ink.GREY)
    fig.savefig(path.with_suffix(Extension.PDF), metadata={ExportDate.PDF: None})
    fig.clear()


def render(db: duckdb.DuckDBPyConnection, t: Tabulation, root: Path, style: Appearance) -> None:
    path = destination(root, t)
    db.table(t.source).write_csv(
        path.with_suffix(Extension.CSV).as_posix(), header=True, na_rep=TableFormat.NOT_AVAILABLE
    )
    if t.summary:
        rows = TypeAdapter(list[PaperRow]).validate_python(db.table(t.summary).fetchall())
        if not rows or not all(len(row) == len(t.headings) for row in rows):
            raise DataIntegrityError(f"Invalid rows for {t.name}")
        write_text(path.with_suffix(Extension.TEX), _tex(t, rows))
        _preview(path, t, rows, style)
