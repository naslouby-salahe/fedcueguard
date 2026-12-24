from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from pydantic import TypeAdapter

from fedcueguard.reporting.paper.catalog import Appearance, Chart, Panel, Stroke, destination
from fedcueguard.runtime.logs import stage
from fedcueguard.runtime.storage import write_text
from fedcueguard.types import (
    Alignment,
    ArrowOption,
    Coordinate,
    DataIntegrityError,
    Element,
    ExportDate,
    Extension,
    Geometry,
    Ink,
    ItemCount,
    LabelWeight,
    LineStyle,
    PaperLabel,
    PointRow,
    TableText,
    TextEncoding,
)


def _stroke(ax: Axes, s: Stroke) -> None:
    if s.kind is Element.TEXT:
        ax.text(
            s.x,
            s.y,
            s.label,
            color=s.ink,
            fontsize=s.size,
            ha=Alignment.CENTER,
            va=Alignment.CENTER,
            weight=LabelWeight.BOLD if s.bold else LabelWeight.REGULAR,
        )
    elif s.kind is Element.ARROW:
        ax.annotate(
            "",
            xy=(s.end, s.top),
            xytext=(s.x, s.y),
            arrowprops={ArrowOption.STYLE: "->", ArrowOption.WIDTH: s.size, ArrowOption.INK: s.ink},
        )
    elif s.kind is Element.DOT:
        ax.plot([s.x], [s.y], marker="o", color=s.ink, markersize=s.size)
    else:
        ax.plot([s.x, s.end], [s.y, s.top], color=s.ink, lw=s.size)


def _matrix(ax: Axes, panel: Panel, rows: list[PointRow], style: Appearance) -> None:
    matrix = np.full((len(panel.categories), len(panel.xticks)), np.nan)
    for x, y, series, tag in rows:
        matrix[round(y), round(x)] = TypeAdapter(Coordinate).validate_python(series)
        ax.text(x, y, tag, ha=Alignment.CENTER, va=Alignment.CENTER, fontsize=style.text_size)
    ax.imshow(
        matrix,
        aspect="auto",
        cmap="Blues",
        vmin=0,
        vmax=2 * max(1, *(TypeAdapter(Coordinate).validate_python(r) for _, _, r, _ in rows)),
    )
    ax.set_xticks(range(len(panel.xticks)), panel.xticks)
    ax.set_yticks(range(len(panel.categories)), panel.categories)
    ax.tick_params(length=0, pad=style.padding)


def _prepare(ax: Axes, panel: Panel, categories: list[PaperLabel]) -> None:
    ax.set_xlabel(panel.xlabel)
    ax.set_ylabel(panel.ylabel)
    ax.set_xscale(panel.scale)
    if panel.positions:
        ax.set_xticks(panel.positions)
    if panel.zero_x:
        ax.axvline(0, color=Ink.GREY, linestyle=LineStyle.DASH, lw=1)
    if panel.zero_y:
        ax.axhline(0, color=Ink.GREY, linestyle=LineStyle.DASH, lw=1)
    if categories:
        ax.set_yticks(range(len(categories)), categories)
        ax.set_ylim(len(categories) - 1 / 2, -1 / 2)
        ax.spines[Alignment.LEFT].set_visible(False)
        ax.tick_params(axis="y", length=0)
    if panel.xticks:
        ax.set_xticks(range(len(panel.xticks)), panel.xticks)
    ax.grid(axis="x" if categories else "both")


def _mark(ax: Axes, panel: Panel, values: list[PointRow], line: Line2D) -> None:
    xs = [x for x, _, _, _ in values]
    ys = [y for _, y, _, _ in values]
    if panel.geometry is Geometry.RANGE:
        for _, y, _, tag in values:
            low, high = tag.split("|")
            ax.plot(
                [
                    TypeAdapter(Coordinate).validate_python(low),
                    TypeAdapter(Coordinate).validate_python(high),
                ],
                [y, y],
                lw=1,
                color=line.get_color(),
            )
    if panel.geometry is Geometry.LINK:
        for x, y, _, tag in values:
            ax.plot(
                [x, TypeAdapter(Coordinate).validate_python(tag)],
                [y, y],
                lw=1,
                color=Ink.GREY,
                zorder=1,
            )
    line.set_data(xs, ys)
    ax.add_line(line)
    ax.autoscale_view()


def _line(geometry: Geometry, style: Appearance, name: PaperLabel, index: ItemCount) -> Line2D:
    i = style.identities.get(name, index)
    ink = style.inks[i % len(style.inks)]
    marker = style.markers[i % len(style.markers)]
    strip = geometry is Geometry.STRIP
    curve = geometry in (Geometry.LINE, Geometry.STEP)
    line = Line2D(
        [],
        [],
        label=name,
        color=ink,
        marker=marker,
        linestyle=style.line_patterns[i % len(style.line_patterns)] if curve else LineStyle.NO_LINE,
        alpha=style.dot_alpha if strip else 1,
        markersize=style.marker_area if strip else style.title_size / 2,
        markeredgewidth=style.line_width,
        markeredgecolor="white",
    )
    if geometry is Geometry.STEP:
        line.set_drawstyle("steps-post")
    if name in style.outline and (curve or geometry is Geometry.LINK):
        line.set_markersize(style.text_size if curve else style.title_size / 2 + 1)
        line.set_markerfacecolor("none")
        line.set_markeredgecolor(ink)
    return line


def _series(ax: Axes, panel: Panel, rows: list[PointRow], style: Appearance) -> None:
    if panel.observed_ticks:
        ax.set_xticks(sorted({row[0] for row in rows}))
    groups: dict[PaperLabel, list[PointRow]] = defaultdict(list)
    for row in rows:
        _, _, series, _ = row
        groups[series].append(row)
    for index, (name, values) in enumerate(groups.items()):
        line = _line(panel.geometry, style, name, ItemCount(index))
        if panel.geometry in (Geometry.LINE, Geometry.STEP) and len(values) > style.marker_limit:
            line.set_marker(LineStyle.NO_LINE)
        _mark(ax, panel, values, line)
    if panel.legend:
        ax.legend(loc="upper center", bbox_to_anchor=(1 / 2, style.legend_y), ncols=panel.legend)


def _panel(ax: Axes, panel: Panel, db: duckdb.DuckDBPyConnection, style: Appearance) -> None:
    ax.set_title(panel.title, loc=Alignment.LEFT)
    if panel.geometry is Geometry.DRAWING:
        ax.set_axis_off()
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        for stroke in panel.strokes:
            _stroke(ax, stroke)
        return
    if panel.source is None:
        raise DataIntegrityError(f"Missing data source for {panel.title}")
    rows = TypeAdapter(list[PointRow]).validate_python(db.table(panel.source).fetchall())
    if not rows:
        raise DataIntegrityError(f"No data for {panel.title} {panel.xlabel}")
    if panel.geometry is Geometry.MATRIX:
        _matrix(ax, panel, rows, style)
    else:
        labels = panel.categories
        if panel.labels:
            categories = TypeAdapter(list[tuple[PaperLabel]]).validate_python(
                db.table(panel.labels).fetchall()
            )
            labels = [label for (label,) in categories]
        _prepare(ax, panel, labels)
        _series(ax, panel, rows, style)


@stage
def draw(db: duckdb.DuckDBPyConnection, chart: Chart, root: Path, style: Appearance) -> None:
    path = destination(root, chart)
    for selected in (None, *chart.panels) if len(chart.panels) > 1 else (None,):
        panels = chart.panels if selected is None else [selected]
        width = chart.width * len(panels) / len(chart.panels)
        fig = Figure(figsize=(width, chart.height), layout="constrained")
        for i, panel in enumerate(panels):
            ax = fig.add_subplot(1, len(panels), i + 1)
            _panel(ax, panel, db, style)
        stem = (
            path
            if selected is None
            else path.with_name(f"{path.name}_{chart.panels.index(selected) + 1}")
        )
        for extension in (Extension.PDF, Extension.PNG, Extension.SVG):
            fig.savefig(
                stem.with_suffix(extension),
                metadata={ExportDate.PDF: None}
                if extension is Extension.PDF
                else {ExportDate.SVG: None},
            )
        svg = stem.with_suffix(Extension.SVG)
        source = svg.read_text(encoding=TextEncoding.UTF8)
        write_text(svg, TableText(source.replace(" \n", "\n")))
        fig.clear()
