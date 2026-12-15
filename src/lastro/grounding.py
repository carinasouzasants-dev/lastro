"""Procura cada valor extraído nas palavras da página. Valor que não está no documento não tem evidência,
mesmo que o modelo diga de onde tirou."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from lastro.classification import fold
from lastro.extraction.normalize import br_date, digits, money
from lastro.reading.model import PdfDoc, Word

Kind = Literal["money", "date", "cnpj", "digits", "key", "text"]
MAX_WINDOW = 12


@dataclass(frozen=True)
class Evidence:
    page: int
    bbox: dict[str, float]
    text: str


def _norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", fold(s)).strip()


_CURRENCY = {"R$", "R$:", "RS"}


def _one_number(text: str) -> bool:
    """Um valor é um número só: "R$ 4.180,00" vale, "10 5,00" (dois números lado a lado) não."""
    numeric = [t for t in text.split() if any(c.isdigit() for c in t)]
    others = [t for t in text.split() if not any(c.isdigit() for c in t)]
    return len(numeric) == 1 and all(t.upper() in _CURRENCY for t in others)


def _matcher(kind: str, value: str):
    if kind == "money":
        target = Decimal(value)
        return lambda t: _one_number(t) and money(t) == target
    if kind == "date":
        target_d = date.fromisoformat(value)
        return lambda t: _one_number(t) and br_date(t) == target_d
    if kind == "key":  # a chave de acesso costuma vir em grupos de 4 dígitos
        return lambda t: digits(t) == value and bool(re.fullmatch(r"[\d\s./\-]+", t))
    if kind == "cnpj":
        return lambda t: _one_number(t) and digits(t) == value and bool(re.fullmatch(r"[\d./\-]+", t))
    if kind == "digits":
        v = value.lstrip("0")
        if len(v) < 3:  # "1" ou "12" aparecem em qualquer página; não servem de evidência
            return lambda t: False
        return lambda t: _one_number(t) and bool(re.fullmatch(r"[\d./\-]+", t)) and digits(t).lstrip("0") == v
    target_t = _norm_text(value)
    return lambda t: _norm_text(t) == target_t


def _union(words: list[Word]) -> dict[str, float]:
    return {"x0": min(w.x0 for w in words), "y0": min(w.y0 for w in words),
            "x1": max(w.x1 for w in words), "y1": max(w.y1 for w in words)}


def _label_boxes(pdf: PdfDoc, label: str) -> list[tuple[int, dict[str, float]]]:
    target = _norm_text(label)
    n = len(target.split())
    out = []
    for page in pdf.pages:
        for line in page.word_lines():
            for i in range(len(line) - n + 1):
                if _norm_text(" ".join(w.text for w in line[i:i + n])) == target:
                    out.append((page.number, _union(line[i:i + n])))
    return out


def _distance(ev: Evidence, labels: list[tuple[int, dict[str, float]]]) -> float:
    """Quão longe o valor está do rótulo mais próximo: rótulo logo acima ou à esquerda é o normal num formulário."""
    best = float("inf")
    for page, b in labels:
        if page != ev.page:
            continue
        dy = ev.bbox["y0"] - b["y0"]
        dx = abs(ev.bbox["x0"] - b["x0"])
        if dy < -0.005:  # valor acima do rótulo: improvável
            dy = abs(dy) * 5
        best = min(best, dy + dx)
    return best


def locate(pdf: PdfDoc, *, value: str, quote: str | None, kind: Kind,
           label: str | list[str] | None = None) -> Evidence | None:
    match = _matcher(kind, value)
    folded_quote = _norm_text(quote) if quote else None
    for size in range(1, MAX_WINDOW + 1):
        found: list[tuple[Evidence, str]] = []
        for page in pdf.pages:
            for line in page.word_lines():
                line_text = _norm_text(" ".join(w.text for w in line))
                for i in range(len(line) - size + 1):
                    window = line[i:i + size]
                    text = " ".join(w.text for w in window)
                    if match(text):
                        found.append((Evidence(page.number, _union(window), text), line_text))
        if found:
            hints = [label] if isinstance(label, str) else (label or [])
            labels = [b for h in hints for b in _label_boxes(pdf, h)] if len(found) > 1 else []
            if labels:
                return min(found, key=lambda f: _distance(f[0], labels))[0]
            if folded_quote:
                for ev, line_text in found:
                    if folded_quote in line_text or line_text in folded_quote:
                        return ev
            return found[0][0]
    return None


def near_label(pdf: PdfDoc, ev: Evidence, labels: list[str], max_distance: float = 0.12) -> bool:
    """O valor está logo abaixo ou ao lado de um dos rótulos? Usado para o valor que vai ser pago."""
    boxes = [b for lab in labels for b in _label_boxes(pdf, lab)]
    return _distance(ev, boxes) <= max_distance
