from datetime import date
from decimal import Decimal


def brl(value: Decimal) -> str:
    q = f"{value.quantize(Decimal('0.01')):,.2f}"
    return "R$ " + q.replace(",", "X").replace(".", ",").replace("X", ".")


def br_date(d: date) -> str:
    return d.strftime("%d/%m/%Y")
