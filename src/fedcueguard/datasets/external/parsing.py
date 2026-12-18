import math
import re
from collections.abc import Sequence

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.types import (
    CsvToken,
    EpisodeIndex,
    EpisodeSeconds,
    ExternalSite,
    FloatMatrix,
    ItemCount,
    Measurement,
    Panels,
    SignedMeasurement,
)

_NUMERIC_PATTERN = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")


def parse_finite_float(token: CsvToken) -> Measurement:
    text = token.strip()
    if not text or not _NUMERIC_PATTERN.fullmatch(text):
        return Measurement(0.0)
    value = np.float64(text).item()
    return Measurement(value) if math.isfinite(value) else Measurement(0.0)


def parse_signed_float(token: CsvToken) -> SignedMeasurement:
    text = token.strip()
    if not text or not _NUMERIC_PATTERN.fullmatch(text):
        return SignedMeasurement(0.0)
    value = np.float64(text).item()
    return SignedMeasurement(value) if math.isfinite(value) else SignedMeasurement(0.0)


def parse_minute_epoch(token: CsvToken, seconds: EpisodeSeconds) -> EpisodeIndex | None:
    text = token.strip()
    if not text or not _NUMERIC_PATTERN.fullmatch(text):
        return None
    value = np.float64(text).item()
    if not math.isfinite(value):
        return None
    rounded = np.int64(value).item()
    if rounded < 0:
        return None
    return EpisodeIndex(rounded // seconds)


def sanitize_episode(rows: Sequence[Sequence[Measurement | SignedMeasurement]]) -> FloatMatrix:
    limit = study_config().external.max_window_value
    raw = np.nan_to_num(np.asarray(rows, dtype=np.float64), nan=0.0, posinf=limit, neginf=-limit)
    return raw.astype(np.float32).astype(np.float64)


def slice_site_panels(site: ExternalSite, indices: Sequence[ItemCount]) -> Panels:
    starts = np.cumsum(site.panels.lengths) - site.panels.lengths
    slices = [
        site.panels.windows[starts.item(idx) : starts.item(idx) + site.panels.lengths.item(idx)]
        for idx in indices
    ]
    return Panels(np.vstack(slices), site.panels.lengths[list(indices)])
