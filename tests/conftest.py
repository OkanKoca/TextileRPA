import os
from uuid import uuid4

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg import sql


@pytest.fixture(scope="session")
def application():
    if os.environ.get("PGDATABASE") != "textile_test":
        pytest.fail("Testleri Docker Compose test profiliyle çalıştırın.")
    name = "textile_test_" + uuid4().hex
    with psycopg.connect(dbname="postgres", autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        os.environ["PGDATABASE"] = name
        try:
            from simulation.db import engine
            command.upgrade(Config("alembic.ini"), "head")
            from simulation.app import app
            yield app
        finally:
            engine.dispose()
            os.environ["PGDATABASE"] = "textile_test"
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


@pytest.fixture
def client(application):
    from simulation import demo
    from simulation.db import Session

    with TestClient(application) as browser:
        with Session.begin() as db:
            demo.reset(db, *demo.current(db, locked=True))
        yield browser
