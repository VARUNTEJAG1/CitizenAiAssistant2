import pytest

from app.core.config import Settings
from app.rag import ingest_samples
from app.rag.store import reset_all
from sqlalchemy import text
from app.core.db import engine


@pytest.mark.parametrize("given", ["postgres://u:p@h:5432/d", "postgresql://u:p@h:5432/d", "postgresql+psycopg://u:p@h:5432/d"])
def test_database_urls_from_hosting_providers_are_accepted(given):
    s = Settings(database_url=given, jwt_secret="x")
    assert s.database_url == "postgresql+psycopg://u:p@h:5432/d"


def test_one_service_serves_the_web_app_and_the_api(client):
    home = client.get("/")
    assert home.status_code == 200 and "web app shell" in home.text and home.headers["content-type"].startswith("text/html")
    assert "web app shell" in client.get("/apply/income_certificate").text  # a page reloaded in the browser
    assert "console.log" in client.get("/assets/app.js").text
    assert client.get("/api/health").json() == {"status": "ok"}
    miss = client.get("/api/does-not-exist")
    assert miss.status_code == 404 and miss.headers["content-type"].startswith("application/json")
    assert client.get("/docs").status_code == 200  # API docs still reachable


def test_path_traversal_cannot_read_files_outside_the_web_folder(client):
    r = client.get("/..%2f..%2fetc/passwd")
    assert "root:" not in r.text


def test_tracking_router_returns_status_and_blocks_other_users(client, make_citizen):
    from tests.helpers import submit_application
    h1, _ = make_citizen("a@example.com")
    h2, _ = make_citizen("b@example.com")
    app = submit_application(client, h1)
    ok = client.get(f"/api/tracking/{app['reference_number']}", headers=h1).json()
    assert ok["status"] == "submitted" and ok["events"][0]["status"] == "submitted"
    assert client.get(f"/api/tracking/{app['reference_number']}", headers=h2).status_code == 404


def test_search_index_is_rebuilt_when_only_the_vector_files_were_lost():
    ingest_samples.ensure_samples()
    def n():
        with engine.connect() as c:  # always closed, so it never holds a lock into the next test
            return c.execute(text("select count(*) from knowledge_documents")).scalar()
    assert n() == 6
    reset_all()  # simulates a restart on a host with no persistent disk
    ingest_samples.ensure_samples()
    assert n() == 6
    from app.rag.embeddings import get_embedder
    from app.rag.store import get_collection
    assert get_collection(get_embedder()).count() > 0
    ingest_samples.ensure_samples()  # a second call changes nothing
    assert n() == 6
