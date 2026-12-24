from pathlib import Path

import duckdb

from fedcueguard.paths import publication_file, publication_path
from fedcueguard.runtime.logs import step
from fedcueguard.runtime.storage import read_record
from fedcueguard.types import (
    AxisScale,
    Coordinate,
    DataIntegrityError,
    DirectoryName,
    Element,
    FileName,
    FrozenRecord,
    Geometry,
    Ink,
    ItemCount,
    PaperFile,
    PaperLabel,
    PublicationArea,
    Query,
    Share,
    Switch,
    TextEncoding,
)


class Stroke(FrozenRecord):
    kind: Element
    x: Coordinate
    y: Coordinate
    end: Coordinate
    top: Coordinate
    label: PaperLabel
    ink: Ink
    size: Coordinate
    bold: Switch


class Panel(FrozenRecord):
    title: PaperLabel
    xlabel: PaperLabel
    ylabel: PaperLabel
    query: Query
    geometry: Geometry
    scale: AxisScale
    labels_query: Query | None
    positions: list[Coordinate] | None
    observed_ticks: Switch
    categories: list[PaperLabel]
    xticks: list[PaperLabel]
    zero_x: Switch
    zero_y: Switch
    legend: ItemCount
    strokes: list[Stroke]


class Chart(FrozenRecord):
    area: PublicationArea
    name: FileName
    caption: PaperLabel
    width: Coordinate
    height: Coordinate
    panels: list[Panel]


class Tabulation(FrozenRecord):
    area: PublicationArea
    name: FileName
    title: PaperLabel
    export: Query
    summary: Query
    headings: list[PaperLabel]
    note: PaperLabel
    group: ItemCount
    left: ItemCount


class Appearance(FrozenRecord):
    inks: list[PaperLabel]
    markers: list[PaperLabel]
    marker_area: Coordinate
    dot_alpha: Share
    legend_y: Coordinate
    line_width: Coordinate
    gap: Coordinate
    text_size: Coordinate
    row_height: Coordinate
    padding: Coordinate
    note_size: Coordinate
    title_size: Coordinate
    cell_width: Coordinate
    table_margin: Coordinate
    rule_offset: Coordinate
    outline: list[PaperLabel]
    identities: dict[PaperLabel, ItemCount]
    line_patterns: list[PaperLabel]
    marker_limit: ItemCount
    inset: Coordinate


class Library(FrozenRecord):
    figures: list[Chart]
    tables: list[Tabulation]
    style: Appearance


def library() -> Library:
    return read_record(publication_file(PaperFile.CATALOG), Library)


@step
def destination(root: Path, item: Chart | Tabulation) -> Path:
    folder = DirectoryName.FIGURES if isinstance(item, Chart) else DirectoryName.TABLES
    path = publication_path(root, folder, item.area, item.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@step
def statement(db: duckdb.DuckDBPyConnection, source: PaperFile) -> None:
    try:
        db.execute(publication_file(source).read_text(encoding=TextEncoding.UTF8))
    except duckdb.Error as error:
        raise DataIntegrityError(f"Invalid evidence in {source}: {error}") from error
