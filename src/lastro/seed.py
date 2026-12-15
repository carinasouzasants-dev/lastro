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


DEMO_SUPPLIERS = [
    ("09182736000100", "Metalúrgica Vale Norte Ltda", True),
    ("27361584000187", "Contabilidade Ribeiro & Sá Ltda", True),
    ("55017392000193", "Transportes Pampa Sul Ltda", True),
    ("33819047000130", "Embalagens Serra Azul S.A.", True),
    ("46205718000115", "Conecta Telecom S.A.", True),
    ("70912835000101", "Limpa Bem Serviços Ltda", False),
    # Gráfica Ponto Certo fica de fora de propósito: é o "fornecedor sem cadastro" das demonstrações.
]


def seed_erp(session: Session) -> None:
    from lastro.erp_sim.models import ErpSupplier

    for cnpj, name, active in DEMO_SUPPLIERS:
        if session.get(ErpSupplier, cnpj) is None:
            session.add(ErpSupplier(cnpj=cnpj, name=name, active=active))
    session.flush()


def main() -> None:
    from lastro.db import SessionLocal

    with SessionLocal() as session:
        seed_users(session)
        seed_erp(session)
        session.commit()
    print("Dados de demonstração prontos: marina@lastro.dev, paulo@lastro.dev e admin@lastro.dev (senha demo1234).")


if __name__ == "__main__":
    main()
