"""Base de test dédiée `jobhunter_test` sur le PostgreSQL local (docker compose)."""

import os

BASE_URL = os.environ.get(
    "TEST_DATABASE_ADMIN_URL", "postgresql+psycopg://jobhunter:jobhunter@127.0.0.1:5433/jobhunter"
)
TEST_URL = BASE_URL.rsplit("/", 1)[0] + "/jobhunter_test"
os.environ["DATABASE_URL"] = TEST_URL  # avant tout import de jobhunter

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from jobhunter.api.main import app  # noqa: E402
from jobhunter.core.db import engine  # noqa: E402


@pytest.fixture(scope="session")
def database():
    admin = create_engine(BASE_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text("DROP DATABASE IF EXISTS jobhunter_test WITH (FORCE)"))
        conn.execute(text("CREATE DATABASE jobhunter_test"))
    admin.dispose()
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(os.path.dirname(__file__), "..", "alembic"))
    command.upgrade(cfg, "head")
    yield
    engine.dispose()


@pytest.fixture
def client(database):
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE job_offer, dedup_group, pipeline_run CASCADE"))
    return TestClient(app)
