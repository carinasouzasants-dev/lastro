import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://lastro:lastro@localhost:5432/lastro_test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault("COMPANY_CNPJ", "18473629000114")
os.environ.setdefault("SECRET_KEY", "chave-de-teste")
os.environ.setdefault("ENV", "test")

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    from lastro.api.main import create_app

    with TestClient(create_app()) as c:
        yield c


@pytest.fixture(scope="session")
def _migrated():
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text

    from lastro.config import get_settings

    url = get_settings().database_url
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    engine.dispose()
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")


@pytest.fixture
def db_session(_migrated):
    from sqlalchemy.orm import Session

    from lastro.db import engine

    conn = engine.connect()
    outer = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False)
    yield session
    session.close()
    outer.rollback()
    conn.close()


@pytest.fixture
def make_document(db_session):
    import hashlib
    import uuid

    from lastro.models import Document, Source, Status

    def make(**kw):
        sha = kw.pop("sha256", None) or hashlib.sha256(uuid.uuid4().bytes).hexdigest()
        doc = Document(
            filename=kw.pop("filename", "nota.xml"),
            sha256=sha,
            size=kw.pop("size", 10),
            storage_path=kw.pop("storage_path", f"{sha[:2]}/{sha}.bin"),
            source=kw.pop("source", Source.upload),
            status=kw.pop("status", Status.RECEBIDO),
            **kw,
        )
        db_session.add(doc)
        db_session.flush()
        return doc

    return make


@pytest.fixture
def make_event(db_session):
    from lastro.models import ActorType, AuditEvent

    def make(**kw):
        ev = AuditEvent(actor_type=ActorType.sistema, event=kw.pop("event", "teste"), data={}, **kw)
        db_session.add(ev)
        db_session.flush()
        return ev

    return make
