from lastro.classification import classify
from lastro.models import DocType
from lastro.reading.model import Page, PdfDoc, Word
from lastro.reading.pdf import read_pdf
from tests.factories_pdf import build_danfe_pdf, build_nfse_pdf


def _doc(*lines: str) -> PdfDoc:
    words = [Word(t, 0.1 * j, 0.05 * i, 0.1 * j + 0.05, 0.05 * i + 0.02)
             for i, line in enumerate(lines) for j, t in enumerate(line.split())]
    return PdfDoc([Page(0, 595, 842, words)])


def test_danfe_por_regra():
    assert classify(read_pdf(build_danfe_pdf(), ocr=None), llm=None) == (DocType.nfe_pdf, "regra")


def test_nfse_por_regra():
    assert classify(read_pdf(build_nfse_pdf(), ocr=None), llm=None) == (DocType.nfse, "regra")


def test_boleto_pela_linha_digitavel():
    doc = _doc("Banco Exemplo", "34191.79001 01043.510047 91020.150008 1 10450000241530", "Vencimento 20/12/2026")
    assert classify(doc, llm=None) == (DocType.boleto, "regra")


def test_fatura():
    assert classify(_doc("Conecta Telecom", "FATURA DE SERVIÇOS", "Vencimento: 22/12/2026"), llm=None) == (
        DocType.fatura, "regra")


def test_sem_pista_pergunta_ao_modelo():
    asked = []

    def llm(text):
        asked.append(text)
        return "nfse"

    assert classify(_doc("Recibo de prestação", "Total 100,00"), llm=llm) == (DocType.nfse, "modelo")
    assert "Recibo" in asked[0]


def test_modelo_diz_outro():
    assert classify(_doc("Cardápio do restaurante"), llm=lambda t: "outro") == (DocType.desconhecido, "modelo")


def test_sem_pista_e_sem_modelo():
    assert classify(_doc("Cardápio do restaurante"), llm=None) == (DocType.desconhecido, "regra")
