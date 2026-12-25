"""Column type inference and coercion.

Raw sheets arrive as strings. We decide a logical type for each column
(number, date, boolean, category, text, empty) and record how to convert it,
so the same conversion can be replayed whenever the file is loaded.
"""

import re
import warnings

import numpy as np
import pandas as pd

NUMERIC_THRESHOLD = 0.95
DATE_THRESHOLD = 0.9
_CURRENCY_RE = re.compile(r"[\s,$€£₦¥]")
_ACCOUNTING_NEG_RE = re.compile(r"^\((.*)\)$")
_DATE_HINT_RE = re.compile(r"[-/.:]|[A-Za-z]{3}")
_BOOL_TRUE = {"true", "yes", "y", "t"}
_BOOL_FALSE = {"false", "no", "n", "f"}

DATE_FORMATS = [
    ("ISO8601", None),
    ("%d/%m/%Y", "day-first"),
    ("%m/%d/%Y", "month-first"),
    ("%d-%m-%Y", "day-first"),
    ("%m-%d-%Y", "month-first"),
    ("%Y/%m/%d", None),
    ("%d.%m.%Y", "day-first"),
    ("%d %b %Y", None),
    ("%b %d, %Y", None),
    ("%d %B %Y", None),
    ("%B %d, %Y", None),
    ("%Y-%m", None),
    ("%b %Y", None),
    ("%d/%m/%y", "day-first"),
    ("%m/%d/%y", "month-first"),
]


def clean_numeric_strings(values: pd.Series) -> pd.Series:
    s = values.astype("object").map(lambda v: v if isinstance(v, str) else (None if pd.isna(v) else str(v)))
    s = s.map(lambda v: v.strip() if isinstance(v, str) else v)
    s = s.map(lambda v: ("-" + _ACCOUNTING_NEG_RE.match(v).group(1)) if isinstance(v, str) and _ACCOUNTING_NEG_RE.match(v) else v)
    s = s.map(lambda v: _CURRENCY_RE.sub("", v) if isinstance(v, str) else v)
    s = s.map(lambda v: v[:-1] if isinstance(v, str) and v.endswith("%") else v)
    return s


def to_number(values: pd.Series) -> pd.Series:
    return pd.to_numeric(clean_numeric_strings(values), errors="coerce").astype("float64")


def _parse_dates(values: pd.Series, fmt: str) -> pd.Series:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if fmt == "mixed":
            return pd.to_datetime(values, errors="coerce", format="mixed")
        return pd.to_datetime(values, errors="coerce", format=fmt)


def to_date(values: pd.Series, fmt: str) -> pd.Series:
    parsed = _parse_dates(values.astype("object"), fmt)
    if getattr(parsed.dt, "tz", None) is not None:
        parsed = parsed.dt.tz_localize(None)
    return parsed.astype("datetime64[ns]")


def _best_date_format(non_null: pd.Series) -> tuple[str | None, float, bool]:
    """Return (format, success ratio, ambiguous)."""
    sample = non_null if len(non_null) <= 5000 else non_null.sample(5000, random_state=0)
    scores = []
    for fmt, order in DATE_FORMATS:
        ratio = float(_parse_dates(sample, fmt).notna().mean())
        scores.append((ratio, fmt, order))
    scores.sort(key=lambda t: t[0], reverse=True)
    best_ratio, best_fmt, best_order = scores[0]
    ambiguous = False
    if best_order:
        other = "month-first" if best_order == "day-first" else "day-first"
        for ratio, _fmt, order in scores[1:]:
            if order == other and abs(ratio - best_ratio) < 1e-9:
                ambiguous = True
                # Both readings work for every value. Prefer day-first, used in most of the world.
                if best_order == "month-first":
                    best_fmt = _fmt
                break
    if best_ratio < DATE_THRESHOLD:
        mixed_ratio = float(_parse_dates(sample, "mixed").notna().mean())
        if mixed_ratio > best_ratio:
            return "mixed", mixed_ratio, False
    return best_fmt, best_ratio, ambiguous


_ID_NAME_RE = re.compile(r"(^|[_\s-])(id|code|no|number|ref|key|sku)$|^id$", re.I)


def infer_column(series: pd.Series, name: str = "") -> dict:
    """Infer the logical type of a raw string column. Returns a spec dict."""
    non_null = series.dropna()
    non_null = non_null[non_null.astype(str).str.strip() != ""]
    n = len(non_null)
    if n == 0:
        return {"dtype": "empty"}

    as_str = non_null.astype(str).str.strip()

    # Numbers (allowing currency symbols, thousands separators, percentages)
    plain_numeric = pd.to_numeric(as_str, errors="coerce")
    plain_ratio = float(plain_numeric.notna().mean())
    cleaned_numeric = pd.to_numeric(clean_numeric_strings(as_str), errors="coerce")
    cleaned_ratio = float(cleaned_numeric.notna().mean())
    lowered = set(as_str.str.lower().unique()[:20])
    looks_bool = len(lowered) <= 4 and lowered <= (_BOOL_TRUE | _BOOL_FALSE | {"0", "1"}) and bool(lowered & (_BOOL_TRUE | _BOOL_FALSE))
    if looks_bool:
        return {"dtype": "boolean"}
    if cleaned_ratio >= NUMERIC_THRESHOLD:
        values = cleaned_numeric.dropna()
        is_int = bool(np.all(np.mod(values, 1) == 0)) if len(values) else False
        identifier = bool(is_int and _ID_NAME_RE.search(name or "") and values.nunique() >= 0.95 * len(values))
        return {
            "identifier": identifier,
            "dtype": "number",
            "formatted_numbers": cleaned_ratio > plain_ratio + 1e-9,
            "invalid_count": int(n - cleaned_numeric.notna().sum()),
            "is_integer": is_int,
        }

    # Dates
    hint_ratio = float(as_str.str.contains(_DATE_HINT_RE).mean())
    if hint_ratio >= DATE_THRESHOLD:
        fmt, ratio, ambiguous = _best_date_format(as_str)
        if fmt and ratio >= DATE_THRESHOLD:
            parsed = to_date(as_str, fmt)
            return {
                "dtype": "date",
                "date_format": fmt,
                "ambiguous_format": ambiguous,
                "invalid_count": int(parsed.isna().sum()),
            }

    # Category vs free text
    unique = int(as_str.nunique())
    if unique <= 50 or unique / n <= 0.5:
        return {"dtype": "category", "invalid_count": 0}
    return {"dtype": "text", "invalid_count": 0}


def coerce_column(series: pd.Series, spec: dict) -> pd.Series:
    dtype = spec.get("dtype")
    if dtype == "number":
        return to_number(series)
    if dtype == "date":
        return to_date(series, spec.get("date_format") or "mixed")
    if dtype == "boolean":
        def _b(v):
            if v is None or (not isinstance(v, str) and pd.isna(v)):
                return pd.NA
            s = str(v).strip().lower()
            if s in _BOOL_TRUE or s == "1":
                return True
            if s in _BOOL_FALSE or s == "0":
                return False
            return pd.NA
        return series.map(_b).astype("boolean")
    if dtype == "empty":
        return pd.Series([np.nan] * len(series), index=series.index, dtype="float64")
    # category / text keep the raw strings (we never silently alter values)
    return series.astype("object").where(series.notna(), None)


def coerce_frame(raw: pd.DataFrame, specs: dict[str, dict]) -> pd.DataFrame:
    data = {}
    for col in raw.columns:
        data[col] = coerce_column(raw[col], specs.get(col, {"dtype": "text"}))
    return pd.DataFrame(data, index=raw.index)
