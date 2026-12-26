"""Minimal client for the Supabase Storage REST API (server side only)."""

import logging

import httpx

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError

logger = logging.getLogger("sheetwise.storage")
_PAGE = 1000


def _headers() -> dict[str, str]:
    # Storage insists on an Authorization header. For sb_secret_ keys, which aren't JWTs,
    # Supabase accepts it only when it exactly matches the apikey header.
    key = get_settings().supabase_service_role_key.strip()
    return {"apikey": key, "Authorization": f"Bearer {key}"}


def _request(method: str, path: str, *, headers: dict | None = None, **kwargs) -> httpx.Response:
    url = f"{get_settings().supabase_url.strip().rstrip('/')}/storage/v1/{path}"
    try:
        response = httpx.request(method, url, headers={**_headers(), **(headers or {})}, timeout=30.0, **kwargs)
    except httpx.HTTPError as exc:
        logger.error("Supabase request failed: %s", exc)
        raise AppError("File storage is unreachable. Try again shortly.", code="storage_unavailable", status_code=503) from exc
    if response.is_success:
        return response
    # Supabase reports a missing object as 404, or as 400 with "not_found" in the body.
    if method == "GET" and (response.status_code == 404 or "not_found" in response.text):
        raise NotFoundError("The stored file for this dataset is missing. Upload it again.")
    logger.error("Supabase %s %s returned %s: %s", method, path, response.status_code, response.text[:300])
    raise AppError("File storage rejected the request.", code="storage_error", status_code=502)


def _object(relative: str) -> str:
    return f"object/{get_settings().supabase_bucket}/{relative}"


def upload(relative: str, content: bytes) -> None:
    _request("POST", _object(relative), content=content, headers={"Content-Type": "application/octet-stream"})


def download(relative: str) -> bytes:
    return _request("GET", _object(relative)).content


def delete(paths: list[str]) -> None:
    if paths:
        _request("DELETE", f"object/{get_settings().supabase_bucket}", json={"prefixes": paths})


def delete_folder(folder: str) -> None:
    while True:
        response = _request(
            "POST", f"object/list/{get_settings().supabase_bucket}", json={"prefix": folder, "limit": _PAGE}
        )
        names = [f"{folder}/{item['name']}" for item in response.json()]
        delete(names)
        if len(names) < _PAGE:
            return
