def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok", "queue": "ok"}


def test_empresa_da_instalacao(client):
    assert client.get("/api/empresa").json() == {"nome": "Grupo Andrade Distribuição S.A.",
                                                 "cnpj": "18473629000114", "versao": "0.1.0"}


def test_interface_servida_com_fallback(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from lastro.api import main

    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>lastro</html>")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    monkeypatch.setattr(main, "WEB_DIST", tmp_path)
    with TestClient(main.create_app()) as c:
        assert c.get("/").text == "<html>lastro</html>"
        assert c.get("/documentos/abc").text == "<html>lastro</html>"
        assert c.get("/favicon.svg").text == "<svg/>"
        assert c.get("/../../etc/passwd").text == "<html>lastro</html>"
        assert c.get("/api/rota-que-nao-existe").status_code == 404
