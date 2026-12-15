from sqlalchemy import select

from lastro.models import User


def test_login_certo_abre_sessao(client, seeded_users):
    r = client.post("/api/auth/login", json={"email": "marina@lastro.dev", "password": "demo1234"})
    assert r.status_code == 200 and r.json()["role"] == "analista"
    assert client.get("/api/auth/me").json()["name"] == "Marina Lopes"


def test_cookie_e_httponly(client, seeded_users):
    r = client.post("/api/auth/login", json={"email": "marina@lastro.dev", "password": "demo1234"})
    cookie = r.headers["set-cookie"].lower()
    assert "lastro_sessao=" in cookie and "httponly" in cookie and "samesite=lax" in cookie


def test_login_errado_nao_diz_qual_campo_errou(client, seeded_users):
    a = client.post("/api/auth/login", json={"email": "marina@lastro.dev", "password": "x"})
    b = client.post("/api/auth/login", json={"email": "ninguem@lastro.dev", "password": "x"})
    assert a.status_code == b.status_code == 401
    assert a.json()["detail"] == b.json()["detail"] == "E-mail ou senha incorretos."


def test_email_sem_diferenca_de_maiusculas(client, seeded_users):
    r = client.post("/api/auth/login", json={"email": " Marina@Lastro.dev ", "password": "demo1234"})
    assert r.status_code == 200


def test_sem_sessao_nao_entra(client):
    r = client.get("/api/auth/me")
    assert r.status_code == 401 and r.json()["detail"] == "Entre para continuar."


def test_cookie_adulterado_e_recusado(client):
    client.cookies.set("lastro_sessao", "abc.def")
    assert client.get("/api/auth/me").status_code == 401


def test_usuario_inativo_perde_acesso(login_as, db_session):
    c = login_as("analista")
    db_session.scalars(select(User).where(User.email == "marina@lastro.dev")).one().active = False
    db_session.flush()
    assert c.get("/api/auth/me").status_code == 401


def test_logout_encerra(login_as):
    c = login_as("analista")
    assert c.post("/api/auth/logout").status_code == 204
    assert c.get("/api/auth/me").status_code == 401


def test_papel_insuficiente(login_as):
    r = login_as("analista").get("/api/_teste/so-admin")
    assert r.status_code == 403 and r.json()["detail"] == "Seu perfil não tem acesso a esta ação."


def test_papel_certo(login_as):
    assert login_as("admin").get("/api/_teste/so-admin").status_code == 200


def test_senha_nao_fica_em_texto(db_session, seeded_users):
    u = db_session.scalars(select(User).where(User.email == "marina@lastro.dev")).one()
    assert "demo1234" not in u.password_hash and u.password_hash.startswith("$argon2")


def test_seed_nao_duplica(db_session, seeded_users):
    from lastro.seed import seed_users

    seed_users(db_session)
    assert len(db_session.scalars(select(User)).all()) == 3
