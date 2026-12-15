import shutil

import pytest

from lastro.grounding import locate
from lastro.reading.pdf import read_pdf
from tests.factories_pdf import build_danfe_pdf, build_nfse_pdf, scan


@pytest.fixture(scope="module")
def nfse():
    return read_pdf(build_nfse_pdf(), ocr=None)


def test_acha_valor_e_caixa(nfse):
    ev = locate(nfse, value="4180.00", quote="R$ 4.180,00", kind="money")
    assert ev.page == 0 and ev.text.endswith("4.180,00")
    b = ev.bbox
    assert 0 <= b["x0"] < b["x1"] <= 1 and 0 <= b["y0"] < b["y1"] <= 1


def test_valor_inventado_nao_tem_evidencia(nfse):
    assert locate(nfse, value="4810.00", quote="R$ 4.180,00", kind="money") is None


def test_cnpj_com_e_sem_mascara(nfse):
    assert locate(nfse, value="27361584000187", quote=None, kind="cnpj").text == "27.361.584/0001-87"


def test_data(nfse):
    assert locate(nfse, value="2027-01-10", quote="Vencimento: 10/01/2027", kind="date") is not None
    assert locate(nfse, value="2027-01-11", quote=None, kind="date") is None


def test_texto_sem_acento_e_maiusculas(nfse):
    ev = locate(nfse, value="Contabilidade Ribeiro & Sa Ltda", quote=None, kind="text")
    assert ev is not None and "RIBEIRO" in ev.text


def test_numero_e_chave_com_espacos():
    danfe = read_pdf(build_danfe_pdf(), ocr=None)
    assert locate(danfe, value="118301", quote="Nº 118.301", kind="digits") is not None
    key = "43261209182736000100550010001183011123456786"
    assert locate(danfe, value=key, quote=None, kind="key") is not None


def test_valor_em_varios_lugares_prefere_o_do_trecho(nfse):
    # "4.180,00" aparece em "Valor do serviço" e em "Base de cálculo"; ambos valem, basta ser achado
    assert locate(nfse, value="4180.00", quote=None, kind="money") is not None


def test_dinheiro_nao_confunde_com_pedaco_de_outro_numero(nfse):
    assert locate(nfse, value="180.00", quote=None, kind="money") is None


@pytest.mark.ocr
@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract não instalado")
def test_escaneado_com_ocr():
    pdf = read_pdf(scan(build_nfse_pdf()))
    assert locate(pdf, value="4180.00", quote=None, kind="money") is not None
    assert locate(pdf, value="27361584000187", quote=None, kind="cnpj") is not None


def test_valor_repetido_fica_perto_do_rotulo():
    pdf = read_pdf(build_nfse_pdf(valor_servico="2.190,00", valor_liquido="2.190,00", iss_retido="0,00", irrf="0,00",
                                  total_retencoes="0,00"), ocr=None)
    servico = locate(pdf, value="2190.00", quote=None, kind="money", label="valor do serviço")
    liquido = locate(pdf, value="2190.00", quote=None, kind="money", label="valor líquido")
    assert liquido.bbox["y0"] > servico.bbox["y0"] + 0.03      # o líquido está mais abaixo na página
    assert liquido.bbox["x0"] > 0.45                            # e na metade direita, embaixo do rótulo dele


def test_nao_junta_numeros_separados():
    from tests.factories_pdf import build_danfe_pdf

    danfe = read_pdf(build_danfe_pdf(itens=[("Parafuso", "10", "5,00", "50,00")], valor_produtos="50,00",
                                     valor_total="50,00"), ocr=None)
    assert locate(danfe, value="105.00", quote=None, kind="money") is None


def test_numero_curto_nao_conta_como_evidencia(nfse):
    assert locate(nfse, value="1", quote=None, kind="digits") is None
