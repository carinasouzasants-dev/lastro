import shutil

import pytest

from lastro.reading.pdf import read_pdf
from lastro.reading.render import render_page_png
from tests.factories_pdf import blank_pdf, build_nfse_pdf, scan

needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract não instalado")


@pytest.mark.ocr
@needs_tesseract
def test_ocr_le_documento_escaneado():
    doc = read_pdf(scan(build_nfse_pdf(numero="4821", valor_servico="4.180,00")))
    p = doc.pages[0]
    assert p.ocr is True
    texto = doc.text()
    assert "4821" in texto and "4.180,00" in texto and "27.361.584/0001-87" in texto
    w = next(w for w in p.words if w.text == "4.180,00")
    assert 0 <= w.x0 < w.x1 <= 1 and 0 <= w.y0 < w.y1 <= 1


@pytest.mark.ocr
@needs_tesseract
def test_pagina_em_branco_escaneada_nao_quebra():
    assert read_pdf(scan(blank_pdf())).pages[0].words == []


def test_render_gera_png():
    assert render_page_png(build_nfse_pdf(), 0)[:8] == b"\x89PNG\r\n\x1a\n"


def test_render_pagina_inexistente():
    with pytest.raises(IndexError):
        render_page_png(build_nfse_pdf(), 3)
