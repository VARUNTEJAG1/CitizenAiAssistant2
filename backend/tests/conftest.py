import os
import subprocess
import sys
import tempfile
from pathlib import Path

TEST_DB = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://citizen:citizen@localhost:5432/citizen_assistant_test")
os.environ["DATABASE_URL"] = TEST_DB
os.environ["JWT_SECRET"] = "test-secret"
os.environ["OTP_DEV_ECHO"] = "true"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="uploads_")
os.environ["MAX_UPLOAD_MB"] = "1"
os.environ["CHROMA_DIR"] = tempfile.mkdtemp(prefix="chroma_")
_web = Path(tempfile.mkdtemp(prefix="web_"))
(_web / "assets").mkdir()
(_web / "index.html").write_text("<html><body>web app shell</body></html>")
(_web / "assets" / "app.js").write_text("console.log('app')")
os.environ["STATIC_DIR"] = str(_web)
os.environ["AUTH_MODE"] = "otp"
os.environ["REQUIRE_DOCUMENTS"] = "true"
os.environ["AUTO_LOAD_SAMPLES"] = "false"
os.environ["SEED_ADMIN_PASSWORD"] = "Admin-Test-123"
os.environ["WEBHOOK_SECRET"] = "test-webhook-secret"
os.environ["EMBEDDING_PROVIDER"] = "hashing"
os.environ["LLM_PROVIDER"] = "extractive"
os.environ.pop("GEMINI_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def migrated():
    # Running the real migrations proves they work, including the audit trigger.
    subprocess.run([sys.executable, "-m", "alembic", "downgrade", "base"], cwd=BACKEND, check=True)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True)
    from app.agents.graph import get_graph
    get_graph()  # creates checkpoint tables before any test session is open (see app.main lifespan)


@pytest.fixture(autouse=True)
def clean_db(migrated):
    from app.core.db import engine
    with engine.begin() as c:
        names = c.execute(text(
            "select tablename from pg_tables where schemaname='public' and tablename not in ('alembic_version', 'checkpoint_migrations')")).scalars()
        c.execute(text("TRUNCATE " + ", ".join(names) + " RESTART IDENTITY CASCADE"))
    from app.rag.store import reset_all
    reset_all()
    from app.seed import run
    run()


@pytest.fixture
def client():
    from app.main import app
    return TestClient(app)


def _login(client, identifier):
    code = client.post("/api/auth/request-otp", json={"identifier": identifier}).json()["dev_otp"]
    r = client.post("/api/auth/verify-otp", json={"identifier": identifier, "code": code})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def make_citizen(client):
    def _make(email="citizen@example.com", name="Test Citizen"):
        r = client.post("/api/auth/register", json={"full_name": name, "email": email})
        assert r.status_code == 201, r.text
        data = client.post("/api/auth/verify-otp", json={"identifier": email, "code": r.json()["dev_otp"]}).json()
        return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]
    return _make


@pytest.fixture
def admin_headers(client):
    data = _login(client, "admin@example.gov")
    return {"Authorization": f"Bearer {data['access_token']}"}
