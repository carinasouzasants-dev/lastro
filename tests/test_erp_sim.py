from decimal import Decimal

import pytest

from lastro.erp_sim.client import ErpClient, ErpRejected, ErpUnavailable, PayableIn


@pytest.fixture
def erp(client, db_session):
    from lastro.seed import seed_erp

    seed_erp(db_session)
    return ErpClient(client, "http://testserver/erp")


@pytest.fixture
def payable_body():
    return {"supplier_cnpj": "09182736000100", "document_number": "118204", "amount": "38920.50",
            "due_date": "2027-01-14", "issued_at": "2026-12-11"}


def test_mesma_chave_nao_duplica_lancamento(client, erp, payable_body):
    h = {"Idempotency-Key": "doc-1"}
    a = client.post("/erp/payables", json=payable_body, headers=h)
    b = client.post("/erp/payables", json=payable_body, headers=h)
    assert (a.status_code, b.status_code) == (201, 200)
    assert a.json()["id"] == b.json()["id"]
    assert len(client.get("/erp/payables").json()) == 1


def test_mesma_chave_conteudo_diferente_e_conflito(client, erp, payable_body):
    h = {"Idempotency-Key": "doc-1"}
    client.post("/erp/payables", json=payable_body, headers=h)
    r = client.post("/erp/payables", json={**payable_body, "amount": "1.00"}, headers=h)
    assert r.status_code == 409


def test_sem_chave_e_recusado(client, erp, payable_body):
    assert client.post("/erp/payables", json=payable_body).status_code == 422


def test_fornecedor_desconhecido_e_recusado(client, erp, payable_body):
    r = client.post("/erp/payables", json={**payable_body, "supplier_cnpj": "27361584000188"},
                    headers={"Idempotency-Key": "x"})
    assert r.status_code == 422


def test_valor_volta_exato(erp):
    out = erp.post_payable(PayableIn(supplier_cnpj="09182736000100", document_number="1",
                                     amount=Decimal("0.10") + Decimal("0.20"), due_date=None, issued_at=None), "k")
    assert out.amount == Decimal("0.30")


def test_fornecedores_do_seed(erp):
    assert erp.get_supplier("09.182.736/0001-00").name == "Metalúrgica Vale Norte Ltda"
    assert erp.get_supplier("70912835000101").active is False      # Limpa Bem, inativo
    assert erp.get_supplier("27361584000187") is not None             # Ribeiro & Sá
    assert erp.get_supplier("11222333000181") is None                 # não cadastrado


def test_cliente_traduz_503_em_indisponivel(erp, monkeypatch):
    monkeypatch.setenv("ERP_FAIL_NEXT", "1")
    with pytest.raises(ErpUnavailable):
        erp.post_payable(PayableIn(supplier_cnpj="09182736000100", document_number="2", amount=Decimal(1),
                                   due_date=None, issued_at=None), "doc-2")
    out = erp.post_payable(PayableIn(supplier_cnpj="09182736000100", document_number="2", amount=Decimal(1),
                                     due_date=None, issued_at=None), "doc-2")
    assert out.document_number == "2"


def test_cliente_traduz_4xx_em_recusado(erp):
    with pytest.raises(ErpRejected):
        erp.post_payable(PayableIn(supplier_cnpj="11222333000181", document_number="3", amount=Decimal(1),
                                   due_date=None, issued_at=None), "doc-3")


def test_cliente_traduz_erro_de_rede(monkeypatch):
    import httpx2

    def boom(request):
        raise httpx2.ConnectError("sem rede", request=request)

    c = ErpClient(httpx2.Client(transport=httpx2.MockTransport(boom)), "http://erp")
    with pytest.raises(ErpUnavailable):
        c.get_supplier("09182736000100")
