"""Settings and storage behaviour that only matters in production."""

from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.services import storage, supabase_storage
from tests.conftest import SMALL_CSV, upload_bytes

ROOT = Path(__file__).resolve().parents[2]


def test_neon_url_uses_psycopg3():
    s = Settings(database_url="postgresql://u:p@host/db?sslmode=require")
    assert s.database_url == "postgresql+psycopg://u:p@host/db?sslmode=require"


def test_vercel_requires_real_services(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite:///x.db")


def test_vercel_caps_uploads(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    s = Settings(database_url="postgresql://u:p@h/db", supabase_url="https://x.supabase.co",
                 supabase_service_role_key="sb_secret_x", max_upload_mb=25)
    assert s.max_upload_mb == 4 and s.environment == "production"


def test_root_requirements_match_backend():
    assert (ROOT / "requirements.txt").read_text() == (ROOT / "backend" / "requirements.txt").read_text()


@pytest.fixture
def bucket(monkeypatch):
    """An in-memory stand-in for the Supabase Storage HTTP API."""
    files: dict[str, bytes] = {}

    def fake(method, url, headers, timeout, content=None, json=None):
        path = url.split("/storage/v1/object/", 1)[1]
        assert headers["apikey"] == "sb_secret_test"
        assert headers["Authorization"] == "Bearer sb_secret_test"
        if method == "POST" and path == "list/uploads":
            names = [{"name": k.split("/", 1)[1]} for k in files if k.startswith(json["prefix"] + "/")]
            return httpx.Response(200, json=names)
        if method == "DELETE":
            for key in json["prefixes"]:
                files.pop(key, None)
            return httpx.Response(200, json=[])
        key = path.removeprefix("uploads/")
        if method == "POST":
            files[key] = content
            return httpx.Response(200, json={})
        if key in files:
            return httpx.Response(200, content=files[key])
        return httpx.Response(400, json={"error": "not_found"})

    monkeypatch.setattr(supabase_storage.httpx, "request", fake)
    monkeypatch.setattr(get_settings(), "supabase_url", "https://x.supabase.co")
    monkeypatch.setattr(get_settings(), "supabase_service_role_key", "sb_secret_test")
    return files


def _wipe_local_copies():
    for path in Path(get_settings().upload_dir).rglob("*.csv"):
        path.unlink()


def test_dataset_survives_losing_the_local_disk(client, auth, bucket):
    dataset = upload_bytes(client, auth, "small.csv", SMALL_CSV).json()
    assert len(bucket) == 1

    _wipe_local_copies()  # what a fresh serverless instance looks like
    preview = client.get(f"/api/datasets/{dataset['id']}/preview", headers=auth)
    assert preview.status_code == 200, preview.text
    assert preview.json()["total_rows"] == 7

    assert client.delete(f"/api/datasets/{dataset['id']}", headers=auth).status_code == 204
    assert bucket == {}


def test_deleting_an_account_removes_its_files(client, auth, bucket):
    upload_bytes(client, auth, "small.csv", SMALL_CSV)
    assert client.delete("/api/auth/me", headers=auth).status_code == 204
    assert bucket == {}
