import pytesseract
from PIL import ImageFilter

from lastro.reading.model import Page, Word
from lastro.reading.render import render_page_image

DPI = 300
MIN_CONFIDENCE = 60
MIN_HEIGHT = 0.004  # fração da altura da página; menor que isso é sujeira, não letra


def ocr_page(data: bytes, page: int) -> Page:
    # Filtro de mediana tira a "sujeira" típica de escaneamento antes do OCR.
    img = render_page_image(data, page, scale=DPI / 72).convert("L").filter(ImageFilter.MedianFilter(3))
    w, h = img.size
    d = pytesseract.image_to_data(img, lang="por", output_type=pytesseract.Output.DICT, config="--psm 3")
    words = []
    for text, conf, x, y, ww, hh in zip(d["text"], d["conf"], d["left"], d["top"], d["width"], d["height"],
                                        strict=True):
        text = text.strip()
        if not any(ch.isalnum() for ch in text) or float(conf) < MIN_CONFIDENCE or hh / h < MIN_HEIGHT:
            continue
        words.append(Word(text, x / w, y / h, (x + ww) / w, (y + hh) / h))
    return Page(number=page, width=w * 72 / DPI, height=h * 72 / DPI, words=words, ocr=True)
