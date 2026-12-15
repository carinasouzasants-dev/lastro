from datetime import date
from decimal import Decimal

import pytest

from lastro.nfe.parse import InvalidNFe, looks_like_nfe, parse_nfe_xml
from tests.factories import build_nfe_xml

BILLION_LAUGHS = b"""<?xml version="1.0"?>
<!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">
<!ENTITY lol3 "&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;">]><lolz>&lol3;</lolz>"""
XXE = b"<?xml version='1.0'?><!DOCTYPE x [<!ENTITY e SYSTEM 'file:///etc/passwd'>]><x>&e;</x>"


def test_le_campos_da_nota():
    n = parse_nfe_xml(build_nfe_xml())
    assert n.valor_total == Decimal("38920.50") and isinstance(n.valor_total, Decimal)
    assert n.valor_produtos == Decimal("38920.50")
    assert (n.numero, n.serie, n.vencimento, n.emissao) == (118204, 1, date(2027, 1, 14), date(2026, 12, 11))
    assert (n.emitente_cnpj, n.destinatario_cnpj) == ("09182736000100", "18473629000114")
    assert n.emitente_nome == "Metalúrgica Vale Norte Ltda"
    assert n.itens[0].quantidade == Decimal("100.0000") and n.itens[0].valor_total == Decimal("38920.50")
    assert len(n.chave) == 44


def test_aceita_nfe_sem_envelope_de_protocolo():
    assert parse_nfe_xml(build_nfe_xml(com_proc=False)).numero == 118204


def test_sem_duplicata_vencimento_vazio():
    assert parse_nfe_xml(build_nfe_xml(vencimento=None)).vencimento is None


def test_varios_itens():
    xml = build_nfe_xml(valor_total="150.00", itens=[("A", "1", "100", "100.00"), ("B", "2", "25", "50.00")])
    assert [i.descricao for i in parse_nfe_xml(xml).itens] == ["A", "B"]


def test_reconhece_nfe():
    assert looks_like_nfe(build_nfe_xml())
    assert not looks_like_nfe(b"<?xml version='1.0'?><pedido/>")
    assert not looks_like_nfe(b"%PDF-1.7")
    assert not looks_like_nfe(XXE)


@pytest.mark.parametrize(("ruim", "trecho"), [
    (XXE, "não é permitido"),
    (BILLION_LAUGHS, "não é permitido"),
    (b"<nfeProc><NFe>", "XML malformado"),
    (b"<?xml version='1.0'?><pedido/>", "não é uma NF-e"),
    (build_nfe_xml(omitir=("vNF",)), "valor total"),
    (build_nfe_xml(omitir=("nNF",)), "número"),
    (build_nfe_xml(omitir=("dest",)), "destinatário"),
    (build_nfe_xml(valor_total="abc", valor_produtos="100.00", itens=[("A", "1", "100", "100.00")]), "valor total"),
])
def test_xml_problematico_vira_erro_legivel(ruim, trecho):
    with pytest.raises(InvalidNFe, match=trecho):
        parse_nfe_xml(ruim)
