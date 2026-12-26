import tempfile
from pathlib import Path

import duckdb
import matplotlib.style

from fedcueguard.paths import publication_file, published_root, reserved_copy
from fedcueguard.reporting.paper.catalog import library
from fedcueguard.reporting.paper.database import inputs, prepare
from fedcueguard.reporting.paper.figures import draw
from fedcueguard.reporting.paper.study import replay_study
from fedcueguard.reporting.paper.tables import render
from fedcueguard.runtime.logs import stage
from fedcueguard.types import (
    DataIntegrityError,
    DirectoryName,
    ExternalDataset,
    FileDigest,
    FileName,
    PaperFile,
    PublicationArea,
    PublicationScope,
    Switch,
)


def _has_external(sources: dict[FileName, FileDigest]) -> Switch:
    return Switch(any(d in name for d in ExternalDataset for name in sources))


@stage
def _build(
    root: Path,
    db: duckdb.DuckDBPyConnection,
    scope: PublicationScope,
) -> None:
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
    if scope is PublicationScope.FULL:
        replay_study(root, db, external)
    if sources != inputs():
        raise DataIntegrityError("Publication inputs changed while rendering")


@stage
def publish(scope: PublicationScope) -> None:
    target = published_root()
    if scope is PublicationScope.REPORTS and (target / DirectoryName.EVIDENCE).exists():
        raise DataIntegrityError("Use make results to rebuild the full study with its evidence")
    with (
        tempfile.TemporaryDirectory(dir=target.parent) as working,
        duckdb.connect() as db,
        matplotlib.style.context(publication_file(PaperFile.STYLE)),
    ):
        staging = Path(working) / target.name
        _build(staging, db, scope)
        saved = reserved_copy(Path(working))
        if target.exists():
            target.rename(saved)
        try:
            staging.rename(target)
        except OSError:
            if saved.exists():
                saved.rename(target)
            raise
