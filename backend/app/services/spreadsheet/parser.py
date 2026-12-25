"""Read CSV and XLSX files into raw string DataFrames with clean, unique headers."""

import csv
import io
import logging
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from app.core.config import get_settings
from app.core.errors import FileValidationError

logger = logging.getLogger("sheetwise.parser")

ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")


@dataclass
class RawSheet:
    name: str
    index: int
    frame: pd.DataFrame
    header_changes: list[dict] = field(default_factory=list)
    dropped_empty_rows: int = 0
    dropped_unnamed_empty_columns: int = 0


def list_sheet_names(path: Path, file_type: str) -> list[str]:
    if file_type == "csv":
        return ["Sheet1"]
    try:
        from openpyxl import load_workbook

        wb = load_workbook(path, read_only=True, data_only=True)
        names = list(wb.sheetnames)
        wb.close()
    except (zipfile.BadZipFile, KeyError, OSError, ValueError) as exc:
        logger.info("Invalid workbook: %s", exc.__class__.__name__)
        raise FileValidationError("This workbook can't be opened. It may be corrupt or password protected.") from exc
    except Exception as exc:  # openpyxl raises a wide range of errors on bad input
        logger.info("Workbook read failure: %s", exc.__class__.__name__)
        raise FileValidationError("This workbook can't be opened. It may be corrupt or password protected.") from exc
    if not names:
        raise FileValidationError("The workbook has no sheets.")
    return names


def _sniff_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _read_csv(path: Path, max_rows: int) -> pd.DataFrame:
    raw = path.read_bytes()
    text = None
    for enc in ENCODINGS:
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None or not text.strip():
        raise FileValidationError("The file is empty or uses an unreadable text encoding.")
    delimiter = _sniff_delimiter(text[:65536])
    try:
        df = pd.read_csv(
            io.StringIO(text),
            sep=delimiter,
            header=None,
            dtype=str,
            keep_default_na=False,
            na_values=[""],
            skip_blank_lines=True,
            nrows=max_rows + 2,  # header row + one extra row to detect oversize files
            on_bad_lines="error",
        )
    except pd.errors.EmptyDataError as exc:
        raise FileValidationError("The file is empty.") from exc
    except (pd.errors.ParserError, ValueError) as exc:
        raise FileValidationError(
            "The CSV file is malformed: some rows have a different number of fields than the header. "
            "Check for unquoted commas or broken lines."
        ) from exc
    return df


def _read_excel_sheet(path: Path, sheet_name: str, max_rows: int) -> pd.DataFrame:
    try:
        df = pd.read_excel(path, sheet_name=sheet_name, header=None, dtype=object, engine="openpyxl", nrows=max_rows + 2)
    except Exception as exc:
        logger.info("Excel sheet read failure: %s", exc.__class__.__name__)
        raise FileValidationError(f"Sheet '{sheet_name}' can't be read.") from exc
    # Represent every cell as a string (or NaN) so inference works the same way as for CSV.
    def _cell(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return pd.NA
        if isinstance(v, pd.Timestamp) or hasattr(v, "isoformat"):
            try:
                return pd.Timestamp(v).isoformat()
            except (ValueError, TypeError):
                return str(v)
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        s = str(v)
        return s if s.strip() != "" else pd.NA

    return df.map(_cell).astype("object")


def normalize_headers(values: list) -> tuple[list[str], list[dict]]:
    names: list[str] = []
    changes: list[dict] = []
    seen: dict[str, int] = {}
    for i, raw in enumerate(values):
        original = "" if raw is None or (isinstance(raw, float) and pd.isna(raw)) or raw is pd.NA else str(raw)
        name = " ".join(original.split())
        reason = None
        if not name:
            name = f"column_{i + 1}"
            reason = "empty header"
        name = name[:120]
        key = name.lower()
        if key in seen:
            seen[key] += 1
            new_name = f"{name}_{seen[key]}"
            while new_name.lower() in seen:
                seen[key] += 1
                new_name = f"{name}_{seen[key]}"
            name = new_name
            reason = "duplicate header"
            seen[name.lower()] = 1
        else:
            seen[key] = 1
        if reason or name != original:
            changes.append({"position": i + 1, "original": original, "new": name, "reason": reason or "whitespace removed"})
        names.append(name)
    return names, changes


def _finalize(df: pd.DataFrame, name: str, index: int) -> RawSheet:
    settings = get_settings()
    df = df.dropna(how="all")  # blank rows
    if df.empty:
        raise FileValidationError(f"Sheet '{name}' has no data.")
    header = df.iloc[0].tolist()
    body = df.iloc[1:].reset_index(drop=True)
    total_before = len(body)
    body = body.dropna(how="all")
    dropped_rows = total_before - len(body)

    # Remove trailing columns that have neither a header nor any values (common Excel artefact).
    keep = []
    dropped_cols = 0
    for pos, h in enumerate(header):
        header_blank = h is None or h is pd.NA or (isinstance(h, float) and pd.isna(h)) or str(h).strip() == ""
        if header_blank and body.iloc[:, pos].isna().all():
            dropped_cols += 1
            continue
        keep.append(pos)
    body = body.iloc[:, keep]
    header = [header[p] for p in keep]
    if not header:
        raise FileValidationError(f"Sheet '{name}' has no columns.")

    if len(body) > settings.max_rows:
        raise FileValidationError(
            f"Sheet '{name}' has more than {settings.max_rows:,} rows, which is over the current limit. "
            "SheetWise doesn't cut files short, so split the data into smaller files and upload them separately."
        )
    if len(header) > settings.max_columns:
        raise FileValidationError(
            f"Sheet '{name}' has {len(header)} columns. The limit is {settings.max_columns}."
        )
    if len(body) == 0:
        raise FileValidationError(f"Sheet '{name}' has a header row but no data rows.")

    names, changes = normalize_headers(header)
    body.columns = names
    body = body.reset_index(drop=True)
    return RawSheet(
        name=name, index=index, frame=body, header_changes=changes,
        dropped_empty_rows=dropped_rows, dropped_unnamed_empty_columns=dropped_cols,
    )


def read_sheet(path: Path, file_type: str, sheet_name: str, index: int = 0) -> RawSheet:
    settings = get_settings()
    if file_type == "csv":
        df = _read_csv(path, settings.max_rows)
    else:
        df = _read_excel_sheet(path, sheet_name, settings.max_rows)
    return _finalize(df, sheet_name, index)


def read_all_sheets(path: Path, file_type: str) -> tuple[list[RawSheet], list[dict]]:
    """Read every readable sheet. Returns (sheets, skipped) where skipped lists sheets with no data."""
    settings = get_settings()
    names = list_sheet_names(path, file_type)
    if len(names) > settings.max_sheets:
        raise FileValidationError(f"The workbook has {len(names)} sheets. The limit is {settings.max_sheets}.")
    sheets: list[RawSheet] = []
    skipped: list[dict] = []
    for i, name in enumerate(names):
        try:
            sheets.append(read_sheet(path, file_type, name, i))
        except FileValidationError as exc:
            if "more than" in exc.message or "columns. The limit" in exc.message or file_type == "csv":
                raise
            skipped.append({"sheet": name, "reason": exc.message})
    if not sheets:
        raise FileValidationError("None of the sheets in this workbook contain data.")
    return sheets, skipped
