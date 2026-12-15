"""Dados de demonstração: usuários (e, a partir da Tarefa 7, fornecedores no ERP simulado)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from lastro.auth.passwords import hash_password
from lastro.models import Role, User

DEMO_PASSWORD = "demo1234"
DEMO_USERS = [
    ("marina@lastro.dev", "Marina Lopes", Role.analista),
    ("paulo@lastro.dev", "Paulo Ramos", Role.aprovador),
    ("admin@lastro.dev", "Administração", Role.admin),
]


def seed_users(session: Session) -> None:
    existing = set(session.scalars(select(User.email)))
    for email, name, role in DEMO_USERS:
        if email not in existing:
            session.add(User(email=email, name=name, role=role, password_hash=hash_password(DEMO_PASSWORD)))
    session.flush()
