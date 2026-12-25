"""Load a stored sheet as a typed DataFrame, with a small in-memory cache."""

import threading
from collections import OrderedDict

import pandas as pd

from app.models import Dataset, DatasetSheet
from app.services.spreadsheet.inference import coerce_frame
from app.services.spreadsheet.parser import read_sheet
from app.services.spreadsheet.profiler import specs_from_schema
from app.services.storage import resolve_storage_path

_CACHE_SIZE = 8
_cache: "OrderedDict[tuple, tuple[pd.DataFrame, pd.DataFrame]]" = OrderedDict()
_lock = threading.Lock()


def load_frames(dataset: Dataset, sheet: DatasetSheet) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (raw string frame, typed frame). Callers must not mutate them."""
    path = resolve_storage_path(dataset.storage_path)
    key = (dataset.id, sheet.id, path.stat().st_mtime_ns)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    raw = read_sheet(path, dataset.file_type, sheet.sheet_name, sheet.sheet_index).frame
    typed = coerce_frame(raw, specs_from_schema(sheet.schema_metadata))
    with _lock:
        _cache[key] = (raw, typed)
        while len(_cache) > _CACHE_SIZE:
            _cache.popitem(last=False)
    return raw, typed


def load_typed(dataset: Dataset, sheet: DatasetSheet) -> pd.DataFrame:
    return load_frames(dataset, sheet)[1]


def evict_dataset(dataset_id: int) -> None:
    with _lock:
        for key in [k for k in _cache if k[0] == dataset_id]:
            _cache.pop(key, None)
