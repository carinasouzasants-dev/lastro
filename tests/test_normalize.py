from datetime import date
from decimal import Decimal

import pytest

from lastro.extraction.normalize import access_key, br_date, digits, money


@pytest.mark.parametrize(("raw", "esperado"), [
    ("R$ 4.180,00", Decimal("4180.00")), ("4180,00", Decimal("4180.00")), ("4.180", Decimal(4180)),
    ("4180.00", Decimal("4180.00")), ("R$ 38.920,50", Decimal("38920.50")), ("0,30", Decimal("0.30")),
    ("1.234.567,89", Decimal("1234567.89")), ("R$ -", None), ("abc", None), ("", None), (None, None),
    ("-10,00", None),
])
def test_dinheiro(raw, esperado):
    assert money(raw) == esperado


@pytest.mark.parametrize(("raw", "esperado"), [
    ("10/01/2027", date(2027, 1, 10)), ("2027-01-10", date(2027, 1, 10)), ("10/01/27", None),
    ("31/02/2027", None), ("10-01-2027", date(2027, 1, 10)), (None, None),
])
def test_data(raw, esperado):
    assert br_date(raw) == esperado


def test_digitos_e_chave():
    assert digits("27.361.584/0001-87") == "27361584000187"
    k = "4326 1209 1827 3600 0100 5500 1000 1183 0112 3456 7808"
    assert access_key(k) == k.replace(" ", "")
    assert access_key("1234") is None
