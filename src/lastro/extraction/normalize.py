import re
from datetime import date
from decimal import Decimal, InvalidOperation


def money(raw: str | None) -> Decimal | None:
    """Valor em reais como aparece em documentos brasileiros. Negativo ou ilegível vira None."""
    if not raw:
        return None
    s = re.sub(r"[R$\s]", "", raw)
    if not re.fullmatch(r"\d[\d.,]*", s):
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")  # 4.180 = quatro mil cento e oitenta
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def br_date(raw: str | None) -> date | None:
    if not raw:
        return None
    s = raw.strip()
    m = re.fullmatch(r"(\d{2})[/\-.](\d{2})[/\-.](\d{4})", s)
    try:
        if m:
            return date(int(m[3]), int(m[2]), int(m[1]))
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s[:10]):
            return date.fromisoformat(s[:10])
    except ValueError:
        return None
    return None


def digits(raw: str | None) -> str:
    return re.sub(r"\D", "", raw or "")


def access_key(raw: str | None) -> str | None:
    d = digits(raw)
    return d if len(d) == 44 else None
