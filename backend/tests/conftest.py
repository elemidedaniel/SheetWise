import io
import os
import shutil
import tempfile
from pathlib import Path

import pytest

# Configure an isolated environment before the app is imported.
_TMP = Path(tempfile.mkdtemp(prefix="sheetwise-tests-"))
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_TMP / 'test.db'}"
os.environ["UPLOAD_DIR"] = str(_TMP / "uploads")
os.environ["GROQ_API_KEY"] = ""
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-1234567890"
os.environ["RATE_LIMIT_AI_PER_MINUTE"] = "1000"
os.environ["RATE_LIMIT_UPLOAD_PER_MINUTE"] = "1000"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.core.database import Base, engine  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.main import app  # noqa: E402
from app.services.ai.factory import set_provider_override  # noqa: E402

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "sample_data"


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.reset()
    set_provider_override(None)
    yield
    set_provider_override(None)


@pytest.fixture(scope="session", autouse=True)
def _cleanup():
    yield
    shutil.rmtree(_TMP, ignore_errors=True)


@pytest.fixture
def client():
    return TestClient(app)


def register(client, email="ada@example.com", password="secret123", name="Ada Lovelace"):
    r = client.post("/api/auth/register", json={"email": email, "password": password, "full_name": name})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return register(client)


def upload_bytes(client, headers, name: str, content: bytes, mime="text/csv"):
    return client.post("/api/datasets", headers=headers, files={"file": (name, io.BytesIO(content), mime)})


@pytest.fixture
def sales_dataset(client, auth):
    content = (SAMPLE_DIR / "retail_sales.csv").read_bytes()
    r = upload_bytes(client, auth, "retail_sales.csv", content)
    assert r.status_code == 201, r.text
    return r.json()


SMALL_CSV = (
    "date,region,product,sales,profit\n"
    "2025-01-05,North,Pen,100,20\n"
    "2025-01-20,south,Pen,50,10\n"
    "2025-02-03,South,Desk,300,90\n"
    "2025-02-14,North,Desk,200,40\n"
    "2025-03-01,North,Pen,150,30\n"
    "2025-03-09,East,Lamp,,5\n"
    "2025-03-09,East,Lamp,,5\n"
).encode()


@pytest.fixture
def small_dataset(client, auth):
    r = upload_bytes(client, auth, "small.csv", SMALL_CSV)
    assert r.status_code == 201, r.text
    return r.json()
