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
