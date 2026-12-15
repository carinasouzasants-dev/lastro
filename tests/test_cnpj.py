import pytest

from lastro.checks.cnpj import format_cnpj, is_valid_cnpj, normalize_cnpj


@pytest.mark.parametrize("cnpj", ["18.473.629/0001-14", "27361584000187", "09.182.736/0001-00", "55017392000193"])
def test_cnpj_valido(cnpj):
    assert is_valid_cnpj(cnpj)


@pytest.mark.parametrize("cnpj", ["18.473.629/0001-15", "11111111111111", "00000000000000", "123", "",
                                  "18473629000114x", "184736290001145"])
def test_cnpj_invalido(cnpj):
    assert not is_valid_cnpj(cnpj)


def test_normaliza_e_formata():
    assert normalize_cnpj(" 18.473.629/0001-14 ") == "18473629000114"
    assert format_cnpj("18473629000114") == "18.473.629/0001-14"
