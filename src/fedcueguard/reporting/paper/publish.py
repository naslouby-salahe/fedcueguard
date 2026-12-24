import tempfile
from pathlib import Path

import duckdb
import matplotlib.style

from fedcueguard.paths import publication_file, published_root, reserved_copy
from fedcueguard.reporting.paper.catalog import library
from fedcueguard.reporting.paper.database import inputs, prepare
from fedcueguard.reporting.paper.figures import draw
from fedcueguard.reporting.paper.tables import render
from fedcueguard.runtime.logs import stage
from fedcueguard.types import (
    DataIntegrityError,
    ExternalDataset,
    FileDigest,
    FileName,
    PaperFile,
    PublicationArea,
    Switch,
)


def _has_external(sources: dict[FileName, FileDigest]) -> Switch:
    return Switch(any(d in name for d in ExternalDataset for name in sources))


@stage
def _build(root: Path, db: duckdb.DuckDBPyConnection) -> None:
    sources = prepare(db)
    catalog = library()
    external = _has_external(sources)
    for chart in catalog.figures:
        if chart.area is PublicationArea.TRANSFER and not external:
            continue
        draw(db, chart, root, catalog.style)
    for table in catalog.tables:
        if table.area is PublicationArea.TRANSFER and not external:
            continue
        render(db, table, root, catalog.style)
    if sources != inputs():
        raise DataIntegrityError("Publication inputs changed while rendering")


@stage
def publish() -> None:
    target = published_root()
    with (
        tempfile.TemporaryDirectory(dir=target.parent) as working,
        duckdb.connect() as db,
        matplotlib.style.context(publication_file(PaperFile.STYLE)),
    ):
        staging = Path(working) / target.name
        _build(staging, db)
        saved = reserved_copy(Path(working))
        if target.exists():
            target.rename(saved)
        try:
            staging.rename(target)
        except OSError:
            if saved.exists():
                saved.rename(target)
            raise
