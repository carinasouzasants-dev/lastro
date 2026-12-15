from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from lastro.checks.nfe import check_nfe
from lastro.erp_sim.client import Supplier
from lastro.nfe.parse import parse_nfe_xml
from lastro.pipeline.decision import decide
from tests.factories import build_nfe_xml, make_access_key

EMPRESA = "18473629000114"
HOJE = date(2026, 12, 15)
ATIVO = Supplier("09182736000100", "Metalúrgica Vale Norte Ltda", True)
INATIVO = Supplier("09182736000100", "Metalúrgica Vale Norte Ltda", False)


@pytest.fixture
def nota_ok():
    return parse_nfe_xml(build_nfe_xml())


def _by_code(checks):
    return {c.code: c for c in checks}


def test_nota_correta_passa_tudo(nota_ok):
    checks = check_nfe(nota_ok, company_cnpj=EMPRESA, supplier=ATIVO, today=HOJE)
    assert [c.code for c in checks if c.blocking and not c.passed] == []
    assert decide(checks).launch is True


@pytest.mark.parametrize(("nota_kw", "supplier", "codigo", "mensagem"), [
    ({"destinatario_cnpj": "27361584000187"}, ATIVO, "destinatario_empresa",
     "A nota é para outra empresa (27.361.584/0001-87)."),
    ({}, None, "fornecedor_cadastrado", "Fornecedor sem cadastro no ERP."),
    ({}, INATIVO, "fornecedor_ativo", "Fornecedor inativo no ERP."),
    ({"chave": make_access_key("09182736000100", 1, 118204)[:43] + "9"}, ATIVO, "chave_dv",
     "Chave de acesso com dígito verificador inválido."),
    ({"chave": make_access_key("09182736000100", 1, 999)}, ATIVO, "chave_coerente",
     "Chave de acesso não corresponde ao número, à série ou ao emitente."),
    ({"valor_produtos": "38920.50", "itens": [("A", "1", "38000", "38000.00")]}, ATIVO, "itens_somam",
     "Soma dos itens (R$ 38.000,00) diferente do total dos produtos (R$ 38.920,50)."),
    ({"destinatario_cnpj": "18473629000115"}, ATIVO, "cnpj_destinatario", "CNPJ do destinatário inválido."),
])
def test_cada_problema_bloqueia_com_mensagem(nota_kw, supplier, codigo, mensagem):
    nota = parse_nfe_xml(build_nfe_xml(**nota_kw))
    c = _by_code(check_nfe(nota, company_cnpj=EMPRESA, supplier=supplier, today=HOJE))[codigo]
    assert (c.passed, c.blocking, c.message) == (False, True, mensagem)
    d = decide(list(_by_code(check_nfe(nota, company_cnpj=EMPRESA, supplier=supplier, today=HOJE)).values()))
    assert d.launch is False and mensagem in d.reasons


def test_emitente_com_cnpj_invalido(nota_ok):
    nota = replace(nota_ok, emitente_cnpj="09182736000101")
    c = _by_code(check_nfe(nota, company_cnpj=EMPRESA, supplier=ATIVO, today=HOJE))["cnpj_emitente"]
    assert (c.passed, c.message) == (False, "CNPJ do emitente inválido.")


def test_diferenca_de_um_centavo_passa(nota_ok):
    nota = replace(nota_ok, valor_produtos=nota_ok.valor_produtos + Decimal("0.01"))
    assert _by_code(check_nfe(nota, company_cnpj=EMPRESA, supplier=ATIVO, today=HOJE))["itens_somam"].passed


def test_vencimento_passado_so_avisa(nota_ok):
    nota = replace(nota_ok, vencimento=date(2026, 12, 1))
    checks = check_nfe(nota, company_cnpj=EMPRESA, supplier=ATIVO, today=HOJE)
    c = _by_code(checks)["vencimento_futuro"]
    assert (c.passed, c.blocking, c.message) == (False, False, "Vencimento já passou (01/12/2026).")
    assert decide(checks).launch is True


def test_sem_vencimento_avisa(nota_ok):
    c = _by_code(check_nfe(replace(nota_ok, vencimento=None), company_cnpj=EMPRESA, supplier=ATIVO,
                           today=HOJE))["vencimento_futuro"]
    assert (c.passed, c.blocking, c.message) == (False, False, "A nota não traz vencimento.")


def test_motivos_seguem_ordem_fixa():
    nota = parse_nfe_xml(build_nfe_xml(destinatario_cnpj="27361584000187"))
    d = decide(check_nfe(nota, company_cnpj=EMPRESA, supplier=None, today=HOJE))
    assert d.reasons == ["A nota é para outra empresa (27.361.584/0001-87).", "Fornecedor sem cadastro no ERP."]
