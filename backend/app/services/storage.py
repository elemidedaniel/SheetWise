"""Safe file storage for uploads.

Files are stored as <user_id>/<random uuid>.<ext>. The user's original filename
is never used as a path, which rules out path traversal.

Without Supabase settings the files live under UPLOAD_DIR. With them, Supabase
Storage holds the permanent copy and UPLOAD_DIR is only a local cache, because
serverless instances don't keep their disk.
"""

import logging
import os
import shutil
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.errors import AppError, FileValidationError
from app.services import supabase_storage as remote

ALLOWED_EXTENSIONS = {".csv": "csv", ".xlsx": "xlsx"}
CHUNK = 1024 * 1024
logger = logging.getLogger("sheetwise.storage")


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


def _local_path(relative: str) -> Path:
    root = _root()
    path = (root / relative).resolve()
    if root not in path.parents:
        raise FileValidationError("Invalid storage path.")
    return path


def resolve_storage_path(relative: str) -> Path:
    """Local path of a stored file, fetching it from Supabase if this instance doesn't have it."""
    path = _local_path(relative)
    if get_settings().remote_storage and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.part")
        try:
            temp.write_bytes(remote.download(relative))
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
    return path


def _persist(relative: str, path: Path) -> None:
    if not get_settings().remote_storage:
        return
    try:
        remote.upload(relative, path.read_bytes())
    except AppError:
        path.unlink(missing_ok=True)
        raise


async def save_upload(upload: UploadFile, user_id: int, file_type: str) -> tuple[str, int]:
    """Stream the upload to disk, enforcing the size limit. Returns (relative path, size)."""
    settings = get_settings()
    user_dir = _root() / str(int(user_id))
    user_dir.mkdir(parents=True, exist_ok=True)
    relative = f"{int(user_id)}/{uuid.uuid4().hex}.{file_type}"
    target = _local_path(relative)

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
    _persist(relative, target)
    return relative, size


def write_csv_copy(df, user_id: int) -> tuple[str, int]:
    relative = f"{int(user_id)}/{uuid.uuid4().hex}.csv"
    target = _local_path(relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(target, index=False)
    size = target.stat().st_size
    _persist(relative, target)
    return relative, size


def delete_file(relative: str) -> None:
    try:
        _local_path(relative).unlink(missing_ok=True)
        if get_settings().remote_storage:
            remote.delete([relative])
    except FileValidationError:
        pass
    except AppError:
        # The database row is already gone; don't fail the request over a leftover object.
        logger.exception("Couldn't delete %s from Supabase", relative)


def delete_user_dir(user_id: int) -> None:
    shutil.rmtree(_root() / str(int(user_id)), ignore_errors=True)
    if get_settings().remote_storage:
        try:
            remote.delete_folder(str(int(user_id)))
        except AppError:
            logger.exception("Couldn't delete files for user %s from Supabase", user_id)
