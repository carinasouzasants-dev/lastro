import re

_W1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
_W2 = [6, *_W1]


def normalize_cnpj(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def _dv(digits: str, weights: list[int]) -> str:
    r = sum(int(d) * w for d, w in zip(digits, weights, strict=True)) % 11
    return "0" if r < 2 else str(11 - r)


def is_valid_cnpj(value: str) -> bool:
    if not value or re.search(r"[^\d./\-\s]", value):
        return False
    d = normalize_cnpj(value)
    if len(d) != 14 or d == d[0] * 14:
        return False
    first = _dv(d[:12], _W1)
    return d[12:] == first + _dv(d[:12] + first, _W2)


def format_cnpj(value: str) -> str:
    d = normalize_cnpj(value)
    if len(d) != 14:
        return value
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"
