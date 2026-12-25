"""Safe file storage for uploads.

Files are written under UPLOAD_DIR/<user_id>/<random uuid>.<ext>. The user's
original filename is never used as a path, which rules out path traversal.
"""

import shutil
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.errors import FileValidationError

ALLOWED_EXTENSIONS = {".csv": "csv", ".xlsx": "xlsx"}
CHUNK = 1024 * 1024


def detect_file_type(filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext == ".xls":
        raise FileValidationError("Old .xls workbooks aren't supported. Save the file as .xlsx or .csv and upload again.")
    if ext not in ALLOWED_EXTENSIONS:
        raise FileValidationError("Unsupported file type. Upload a .csv or .xlsx file.")
    return ALLOWED_EXTENSIONS[ext]


def safe_display_name(filename: str) -> str:
    name = Path(filename or "dataset").name
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    return name[:255] or "dataset"


def _root() -> Path:
    root = Path(get_settings().upload_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def resolve_storage_path(relative: str) -> Path:
    root = _root()
    path = (root / relative).resolve()
    if root not in path.parents:
        raise FileValidationError("Invalid storage path.")
    return path


async def save_upload(upload: UploadFile, user_id: int, file_type: str) -> tuple[str, int]:
    """Stream the upload to disk, enforcing the size limit. Returns (relative path, size)."""
    settings = get_settings()
    user_dir = _root() / str(int(user_id))
    user_dir.mkdir(parents=True, exist_ok=True)
    relative = f"{int(user_id)}/{uuid.uuid4().hex}.{file_type}"
    target = resolve_storage_path(relative)

    size = 0
    first_chunk = b""
    try:
        with target.open("wb") as out:
            while True:
                chunk = await upload.read(CHUNK)
                if not chunk:
                    break
                if not first_chunk:
                    first_chunk = chunk[:8192]
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise FileValidationError(
                        f"The file is larger than the {settings.max_upload_mb} MB limit. "
                        "Split it into smaller files or remove unused columns and try again."
                    )
                out.write(chunk)
    except Exception:
        target.unlink(missing_ok=True)
        raise

    if size == 0:
        target.unlink(missing_ok=True)
        raise FileValidationError("The file is empty.")

    if file_type == "xlsx" and not first_chunk.startswith(b"PK\x03\x04"):
        target.unlink(missing_ok=True)
        raise FileValidationError("This doesn't look like a valid .xlsx workbook. It may be corrupt or renamed.")
    if file_type == "csv" and b"\x00" in first_chunk:
        target.unlink(missing_ok=True)
        raise FileValidationError("This file contains binary data and can't be read as CSV.")
    return relative, size


def write_csv_copy(df, user_id: int) -> tuple[str, int]:
    relative = f"{int(user_id)}/{uuid.uuid4().hex}.csv"
    target = resolve_storage_path(relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(target, index=False)
    return relative, target.stat().st_size


def delete_file(relative: str) -> None:
    try:
        resolve_storage_path(relative).unlink(missing_ok=True)
    except FileValidationError:
        pass


def delete_user_dir(user_id: int) -> None:
    shutil.rmtree(_root() / str(int(user_id)), ignore_errors=True)
