import pytest

from lastro.reading.model import Page, Word
from lastro.reading.pdf import ReadError, read_pdf
from tests.factories_pdf import blank_pdf, build_nfse_pdf, locked_pdf


def test_le_palavras_com_posicao():
    doc = read_pdf(build_nfse_pdf(numero="4821", valor_servico="4.180,00"), ocr=None)
    p = doc.pages[0]
    assert not p.ocr and "4.180,00" in [w.text for w in p.words]
    w = next(w for w in p.words if w.text == "4.180,00")
    assert 0 <= w.x0 < w.x1 <= 1 and 0 <= w.y0 < w.y1 <= 1


def test_linhas_em_ordem_de_leitura():
    lines = read_pdf(build_nfse_pdf(), ocr=None).pages[0].lines()
    prest = next(i for i, l in enumerate(lines) if "PRESTADOR" in l)
    tom = next(i for i, l in enumerate(lines) if "TOMADOR" in l)
    assert prest < tom
    assert any(l.startswith("CNPJ: 27.361.584/0001-87") for l in lines)


def test_texto_junta_paginas():
    doc = read_pdf(build_nfse_pdf(), ocr=None)
    assert "--- página 1 ---" in doc.text() and "4.180,00" in doc.text()


def test_limite_de_paginas():
    with pytest.raises(ReadError, match="PDF com mais de 20 páginas."):
        read_pdf(blank_pdf(pages=21), ocr=None)


def test_pdf_corrompido():
    with pytest.raises(ReadError, match="não foi possível abrir"):
        read_pdf(b"%PDF-1.4\nlixo", ocr=None)


def test_pdf_com_senha():
    with pytest.raises(ReadError, match="PDF protegido por senha."):
        read_pdf(locked_pdf(), ocr=None)


def test_pagina_sem_texto_chama_ocr():
    called = []

    def fake_ocr(data, n):
        called.append(n)
        return Page(number=n, width=1, height=1, words=[Word("NFS-e", 0.1, 0.1, 0.2, 0.12)], ocr=True)

    doc = read_pdf(blank_pdf(pages=2), ocr=fake_ocr)
    assert called == [0, 1] and doc.pages[1].ocr and doc.pages[1].words[0].text == "NFS-e"


def test_pagina_sem_texto_e_sem_ocr_fica_vazia():
    assert read_pdf(blank_pdf(), ocr=None).pages[0].words == []


def test_cache_aguenta_dois_escritores(tmp_path, monkeypatch):
    import threading

    from lastro.config import get_settings
    from lastro.reading import cache
    from tests.factories_pdf import build_nfse_pdf as b

    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)
    (tmp_path / "ab").mkdir()
    (tmp_path / "ab" / "x.bin").write_bytes(b())
    monkeypatch.setattr(cache, "read_pdf", lambda data: read_pdf(data, ocr=None))
    errors = []

    def go():
        try:
            cache.load_pdf("ab" + "0" * 62, "ab/x.bin")
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=go) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
