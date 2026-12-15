import pytest

from lastro.checks.access_key import is_valid_access_key, parse_access_key
from tests.factories import make_access_key


@pytest.fixture
def chave_exemplo():
    return make_access_key("09182736000100", 1, 118204)


def test_chave_valida_e_partes(chave_exemplo):
    k = parse_access_key(chave_exemplo)
    assert is_valid_access_key(chave_exemplo)
    assert (k.cnpj, k.serie, k.numero, k.modelo, k.uf) == ("09182736000100", 1, 118204, "55", "43")


def test_chave_com_um_digito_trocado_e_invalida(chave_exemplo):
    trocada = chave_exemplo[:10] + str((int(chave_exemplo[10]) + 1) % 10) + chave_exemplo[11:]
    assert not is_valid_access_key(trocada)


@pytest.mark.parametrize("ruim", ["", "123", "a" * 44, "1" * 45])
def test_formato_errado_e_invalido(ruim):
    assert not is_valid_access_key(ruim)


def test_dv_que_daria_10_vira_zero():
    # procura uma chave cujo cálculo dá 10 ou 11, para cobrir a regra do zero
    for n in range(1, 500):
        k = make_access_key("09182736000100", 1, n)
        base = k[:43]
        soma = sum(int(d) * [2, 3, 4, 5, 6, 7, 8, 9][i % 8] for i, d in enumerate(reversed(base)))
        if 11 - soma % 11 >= 10:
            assert k[-1] == "0" and is_valid_access_key(k)
            return
    pytest.fail("nenhuma chave com DV 0 encontrada")
