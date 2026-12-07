import os
import tempfile
from pathlib import Path

_test_directory = tempfile.TemporaryDirectory(prefix="helpdesk-tests-")
os.environ["DATABASE_URL"] = "sqlite:///" + (Path(_test_directory.name) / "test.db").as_posix()
os.environ["JWT_SECRET"] = "test-secret-that-is-longer-than-thirty-two-characters"
os.environ["SEED_PASSWORD"] = "test-password"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def close_test_database():
    yield
    # Release pooled Windows file handles before TemporaryDirectory cleanup.
    engine.dispose()
    _test_directory.cleanup()


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
    Base.metadata.drop_all(bind=engine)
