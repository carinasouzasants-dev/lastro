import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://lastro:lastro@localhost:5432/lastro_test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault("COMPANY_CNPJ", "18473629000114")
os.environ.setdefault("SECRET_KEY", "chave-de-teste")
os.environ.setdefault("ENV", "test")
os.environ.setdefault("UPLOAD_DIR", __import__("tempfile").mkdtemp(prefix="lastro-uploads-"))

from typing import Annotated

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient


@pytest.fixture
def app(db_session, fila):
    from lastro.api.documents import get_erp_client
    from lastro.api.main import create_app
    from lastro.auth.deps import require_role
    from lastro.db import get_session
    from lastro.models import Role, User
    from lastro.pipeline.queue import get_enqueuer

    application = create_app(serve_web=False)

    def _session():
        yield db_session

    application.dependency_overrides[get_session] = _session
    application.dependency_overrides[get_enqueuer] = lambda: fila

    def _erp():
        from lastro.erp_sim.client import ErpClient

        return ErpClient(TestClient(application), "http://testserver/erp")

    application.dependency_overrides[get_erp_client] = _erp

    @application.get("/api/_teste/so-admin")
    def so_admin(user: Annotated[User, Depends(require_role(Role.admin))]):
        return {"ok": True}

    return application


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def seeded_users(db_session):
    from lastro.seed import seed_users

    seed_users(db_session)


@pytest.fixture
def login_as(app, seeded_users):
    emails = {"analista": "marina@lastro.dev", "aprovador": "paulo@lastro.dev", "admin": "admin@lastro.dev"}
    clients = []

    def login(role: str) -> TestClient:
        c = TestClient(app)
        r = c.post("/api/auth/login", json={"email": emails[role], "password": "demo1234"})
        assert r.status_code == 200, r.text
        clients.append(c)
        return c

    yield login
    for c in clients:
        c.close()


@pytest.fixture
def analista(login_as):
    return login_as("analista")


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


class FakeQueue:
    def __init__(self):
        self.ids = []

    def enqueue_processing(self, document_id):
        self.ids.append(document_id)


@pytest.fixture
def fila():
    return FakeQueue()


@pytest.fixture
def nfe_xml():
    from tests.factories import build_nfe_xml

    return build_nfe_xml()


@pytest.fixture
def pdf_bytes():
    return b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@pytest.fixture
def erp(client, db_session):
    from lastro.erp_sim.client import ErpClient
    from lastro.seed import seed_erp

    seed_erp(db_session)
    return ErpClient(client, "http://testserver/erp")


@pytest.fixture
def proc(db_session, erp):
    from contextlib import nullcontext
    from datetime import date

    from lastro.pipeline.worker import Deps, process_document

    deps = Deps(session_factory=lambda: nullcontext(db_session), erp=erp, company_cnpj="18473629000114",
                today=date(2026, 12, 15))

    def run(doc_id):
        process_document(str(doc_id), deps=deps)
        db_session.expire_all()

    run.deps = deps
    return run


@pytest.fixture
def make_doc(db_session):
    def make(data: bytes, name="nota.xml"):
        from lastro.ingestion import ingest
        from lastro.models import Source

        doc = ingest(db_session, data=data, filename=name, source=Source.upload, user=None).document
        db_session.commit()
        return doc

    return make


@pytest.fixture
def erp_payables(client):
    return lambda: client.get("/erp/payables").json()




@pytest.fixture
def make_deps(db_session, erp):
    from contextlib import nullcontext
    from datetime import date

    from lastro.pipeline.worker import Deps

    def make(llm):
        return Deps(session_factory=lambda: nullcontext(db_session), erp=erp, company_cnpj="18473629000114",
                    today=date(2026, 12, 15), llm=llm)
    return make


@pytest.fixture
def run(db_session, make_deps):
    from lastro.pipeline.worker import process_document

    def go(doc_id, llm):
        try:
            process_document(str(doc_id), deps=make_deps(llm))
        finally:
            db_session.expire_all()
    return go


