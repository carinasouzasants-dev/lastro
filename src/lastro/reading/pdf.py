import io
from collections.abc import Callable

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException

from lastro.reading.model import Page, PdfDoc, ReadError, Word

__all__ = ["ReadError", "read_pdf"]

MIN_WORDS_WITH_TEXT = 5
OcrFn = Callable[[bytes, int], Page]


def _default_ocr() -> OcrFn:
    from lastro.reading.ocr import ocr_page

    return ocr_page


_DEFAULT = object()


def read_pdf(data: bytes, *, max_pages: int = 20, ocr: OcrFn | None | object = _DEFAULT) -> PdfDoc:
    ocr_fn: OcrFn | None = _default_ocr() if ocr is _DEFAULT else ocr  # type: ignore[assignment]
    try:
        pdf = pdfplumber.open(io.BytesIO(data))
    except PdfminerException as e:
        if isinstance(e.args[0] if e.args else None, PDFPasswordIncorrect):
            raise ReadError("PDF protegido por senha.") from e
        raise ReadError("O arquivo parece PDF, mas não foi possível abrir.") from e
    except Exception as e:
        raise ReadError("O arquivo parece PDF, mas não foi possível abrir.") from e
    with pdf:
        try:
            n = len(pdf.pages)
        except Exception as e:
            raise ReadError("O arquivo parece PDF, mas não foi possível abrir.") from e
        if n > max_pages:
            raise ReadError(f"PDF com mais de {max_pages} páginas.")
        pages: list[Page] = []
        for i, p in enumerate(pdf.pages):
            w, h = float(p.width), float(p.height)
            words = [Word(x["text"], x["x0"] / w, x["top"] / h, x["x1"] / w, x["bottom"] / h)
                     for x in p.extract_words(keep_blank_chars=False, use_text_flow=False)]
            if len(words) < MIN_WORDS_WITH_TEXT and ocr_fn is not None:
                pages.append(ocr_fn(data, i))
            else:
                pages.append(Page(number=i, width=w, height=h, words=words, ocr=False))
    return PdfDoc(pages)
