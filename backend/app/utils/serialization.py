"""Turn pandas/numpy values into plain JSON-safe Python values."""

import math
from datetime import date, datetime
from decimal import Decimal

import numpy as np
import pandas as pd


def to_jsonable(value):
    if value is None:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating, Decimal)):
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 6)
    if isinstance(value, pd.Timestamp):
        if pd.isna(value):
            return None
        if value.hour == 0 and value.minute == 0 and value.second == 0 and value.microsecond == 0:
            return value.strftime("%Y-%m-%d")
        return value.isoformat()
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, pd.Period):
        return str(value)
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, np.ndarray, pd.Series)):
        return [to_jsonable(v) for v in list(value)]
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return str(value)


def frame_to_rows(df: pd.DataFrame) -> list[list]:
    return [[to_jsonable(v) for v in row] for row in df.itertuples(index=False, name=None)]
