import os
import tempfile
from pathlib import Path
import secrets
import pytest

test_url=os.environ.get('SMARTBIZ_TEST_DATABASE_URL')
if test_url and not test_url.endswith('/smartbiz_test'):
    raise RuntimeError('PostgreSQL tests require the isolated smartbiz_test database')
TEST_DIR = None if test_url else tempfile.TemporaryDirectory(prefix="smartbiz-tests-")
os.environ["DATABASE_URL"] = test_url or ("sqlite:///" + str(Path(TEST_DIR.name) / "test.db").replace("\\", "/"))
os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
os.environ["SEED_PASSWORD"] = secrets.token_urlsafe(18)
from backend.app.db import Base, engine
from backend.app.main import app
from database.seed import seed
from fastapi.testclient import TestClient
from alembic import command
from alembic.config import Config


@pytest.fixture(scope="session")
def client():
    command.upgrade(Config('backend/alembic.ini'), 'head')
    if test_url:
        # Only the explicitly isolated test database may be cleared.
        assert engine.url.database == 'smartbiz_test'
        with engine.begin() as connection:
            for table in reversed(Base.metadata.sorted_tables):
                connection.execute(table.delete())
    seed()
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if TEST_DIR is not None:
        TEST_DIR.cleanup()


@pytest.fixture(scope="session")
def auth(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "admin@nexora.demo", "password": os.environ["SEED_PASSWORD"]},
    )
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}
