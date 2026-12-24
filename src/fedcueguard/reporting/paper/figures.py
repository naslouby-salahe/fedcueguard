import csv
import json
from io import StringIO

import vl_convert

from fedcueguard.experiment.adaptive.programs import ProgramReport
from fedcueguard.paths import figure_path
from fedcueguard.runtime.logs import stage, step
from fedcueguard.runtime.storage import write_bytes
from fedcueguard.types import (
    DataIntegrityError,
    Figure,
    FigureBytes,
    FigureFormat,
    TableText,
    TextEncoding,
)


@step
def _plot(figure: Figure, values: TableText) -> TableText:
    template = figure_path(figure, FigureFormat.SPEC).read_text(encoding=TextEncoding.UTF8)
    if template.count('"$observations"') != 1:
        raise DataIntegrityError(f"Expected one observation array for {figure}")
    spec = template.replace('"$observations"', values)
    return TableText(vl_convert.vegalite_to_svg(spec, allowed_base_urls=[]))


@step
def _export(figure: Figure, svg: TableText) -> None:
    vector = FigureBytes(vl_convert.svg_to_pdf(svg))
    preview = FigureBytes(vl_convert.svg_to_png(svg, scale=2))
    write_bytes(figure_path(figure, FigureFormat.PRINT), vector)
    write_bytes(figure_path(figure, FigureFormat.PREVIEW), preview)


@stage
def draw_figures(report: ProgramReport, baselines: TableText) -> None:
    controls = list(csv.DictReader(StringIO(baselines)))
    if not report.fits or not controls:
        raise DataIntegrityError("The paper requires program fits and matched neural controls")
    fits = TableText("[" + ",".join(row.model_dump_json() for row in report.fits) + "]")
    diagram = figure_path(Figure.METHOD, FigureFormat.SOURCE).read_text(encoding=TextEncoding.UTF8)
    _export(Figure.METHOD, TableText(diagram))
    for figure in (Figure.GAINS, Figure.FAULTS, Figure.ORDER):
        _export(figure, _plot(figure, fits))
    _export(Figure.BASELINES, _plot(Figure.BASELINES, TableText(json.dumps(controls))))
