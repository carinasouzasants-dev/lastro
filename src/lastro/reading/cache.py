"""Guarda as palavras lidas de cada PDF em disco, para não repetir o OCR a cada etapa ou reprocessamento."""

import json
import os
import tempfile
from dataclasses import asdict

from lastro.config import get_settings
from lastro.reading.model import Page, PdfDoc, Word
from lastro.reading.pdf import read_pdf
from lastro.storage import read_original


def load_pdf(sha256: str, storage_path: str) -> PdfDoc:
    path = get_settings().upload_dir / "cache" / f"{sha256}.json"
    if path.exists():
        raw = json.loads(path.read_text())
        return PdfDoc([Page(number=p["number"], width=p["width"], height=p["height"], ocr=p["ocr"],
                            words=[Word(**w) for w in p["words"]]) for p in raw])
    doc = read_pdf(read_original(storage_path))
    path.parent.mkdir(parents=True, exist_ok=True)
    # Arquivo temporário próprio de quem escreve: dois leitores ao mesmo tempo não pisam um no outro.
    with tempfile.NamedTemporaryFile("w", dir=path.parent, suffix=".tmp", delete=False) as tmp:
        tmp.write(json.dumps([asdict(p) for p in doc.pages]))
    os.replace(tmp.name, path)
    return doc
