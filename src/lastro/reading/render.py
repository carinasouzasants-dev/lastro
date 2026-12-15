import io

import pypdfium2 as pdfium


def render_page_image(data: bytes, page: int, *, scale: float):
    doc = pdfium.PdfDocument(data)
    try:
        if not 0 <= page < len(doc):
            raise IndexError(f"página {page} não existe")
        return doc[page].render(scale=scale).to_pil()
    finally:
        doc.close()


def render_page_png(data: bytes, page: int, *, scale: float = 2.0) -> bytes:
    out = io.BytesIO()
    render_page_image(data, page, scale=scale).convert("RGB").save(out, "PNG")
    return out.getvalue()


def page_count(data: bytes) -> int:
    doc = pdfium.PdfDocument(data)
    try:
        return len(doc)
    finally:
        doc.close()
