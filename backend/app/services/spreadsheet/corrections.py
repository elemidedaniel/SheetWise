"""Apply user-approved corrections to a copy of the raw data."""

import pandas as pd

from app.core.errors import AppError
from app.schemas.dataset import CorrectionAction


def apply_corrections(raw: pd.DataFrame, actions: list[CorrectionAction]) -> tuple[pd.DataFrame, list[str]]:
    df = raw.copy()
    log: list[str] = []
    for act in actions:
        if act.action == "remove_duplicates":
            before = len(df)
            df = df.drop_duplicates(keep="first").reset_index(drop=True)
            log.append(f"Removed {before - len(df):,} duplicate rows.")
        elif act.action == "trim_whitespace":
            cols = act.columns or ([act.column] if act.column else list(df.columns))
            changed = 0
            for col in cols:
                _require(df, col)
                s = df[col]
                trimmed = s.map(lambda v: " ".join(v.split()) if isinstance(v, str) else v)
                changed += int(((s != trimmed) & s.notna()).sum())
                df[col] = trimmed
            log.append(f"Trimmed extra spaces in {changed:,} values.")
        elif act.action == "normalize_categories":
            if not act.column or not act.mapping:
                raise AppError("Merging labels needs a column and a mapping.")
            _require(df, act.column)
            s = df[act.column]
            new = s.map(lambda v: act.mapping.get(v, v) if isinstance(v, str) else v)
            changed = int(((s != new) & s.notna()).sum())
            df[act.column] = new
            log.append(f"Merged label variants in '{act.column}' ({changed:,} values changed).")
        elif act.action == "drop_empty_columns":
            cols = act.columns or [c for c in df.columns if df[c].isna().all()]
            cols = [c for c in cols if c in df.columns and df[c].isna().all()]
            df = df.drop(columns=cols)
            log.append(f"Dropped {len(cols)} empty column{'s' if len(cols) != 1 else ''}.")
        elif act.action == "drop_missing_rows":
            cols = act.columns or ([act.column] if act.column else [])
            if not cols:
                raise AppError("Dropping rows needs at least one column.")
            for col in cols:
                _require(df, col)
            before = len(df)
            df = df.dropna(subset=cols).reset_index(drop=True)
            log.append(f"Dropped {before - len(df):,} rows with missing values in {', '.join(cols)}.")
    if df.empty or len(df.columns) == 0:
        raise AppError("These corrections would leave no data. Nothing was saved.")
    return df, log


def _require(df: pd.DataFrame, col: str) -> None:
    if col not in df.columns:
        raise AppError(f"Column '{col}' doesn't exist in this sheet.")
