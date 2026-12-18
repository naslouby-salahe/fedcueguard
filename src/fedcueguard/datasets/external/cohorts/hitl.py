import csv
from collections.abc import Sequence

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.external.cohorts.episodes import require_attacks
from fedcueguard.datasets.external.parsing import parse_signed_float, sanitize_episode
from fedcueguard.paths import hitl_csv_file
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ColumnName,
    CsvToken,
    DataIntegrityError,
    ExternalCohort,
    ExternalDataset,
    ExternalSite,
    HitlFeature,
    HitlMetadata,
    Panels,
    TextEncoding,
    TrafficBucket,
)


def _site(rows: Sequence[dict[CsvToken, CsvToken]]) -> ExternalSite:
    labels = {
        HitlMetadata.BENIGN: TrafficBucket.BENIGN,
        HitlMetadata.ATTACK: TrafficBucket.OTHER_ATTACK,
    }
    if any(row[CsvToken(HitlMetadata.LABEL)] not in labels for row in rows):
        raise DataIntegrityError("Unexpected HITL class token")
    buckets = tuple(labels[HitlMetadata(row[CsvToken(HitlMetadata.LABEL)])] for row in rows)
    windows = sanitize_episode(
        [[parse_signed_float(row[CsvToken(col)]) for col in HitlFeature] for row in rows]
    )
    return ExternalSite(Panels(windows, np.ones(len(rows), dtype=np.int64)), buckets, None)


@step
def build_hitl() -> ExternalCohort:
    rules = study_config().external
    with hitl_csv_file().open(encoding=TextEncoding.UTF8, newline="") as stream:
        reader = csv.DictReader(stream)
        fields = [*HitlFeature, HitlMetadata.TIME, HitlMetadata.LABEL]
        if not set(fields).issubset(reader.fieldnames or ()):
            raise DataIntegrityError("Missing HITL flow fields")
        rows = [{CsvToken(key): CsvToken(row[key]) for key in fields} for row in reader]
    rows.sort(key=lambda row: row[CsvToken(HitlMetadata.TIME)])
    limit = rules.benign_cap * rules.windows_per_episode
    sites = tuple(
        _site([rows[idx.item()] for idx in part[:limit].flat])
        for part in np.array_split(np.arange(len(rows)), rules.site_count)
    )
    require_attacks(sites, ExternalDataset.HITL)
    return ExternalCohort(
        ExternalDataset.HITL, tuple(ColumnName(col) for col in HitlFeature), sites, None
    )
