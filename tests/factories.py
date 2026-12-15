"""Geradores de dados de teste. Os dígitos verificadores são calculados aqui de novo, de propósito,
para que os testes não usem a função testada para montar o próprio gabarito."""


def make_access_key(cnpj: str, serie: int, numero: int, *, uf: str = "43", ano_mes: str = "2612",
                    modelo: str = "55", tipo_emissao: str = "1", codigo: str = "12345678") -> str:
    base = f"{uf}{ano_mes}{cnpj}{modelo}{serie:03d}{numero:09d}{tipo_emissao}{codigo}"
    assert len(base) == 43
    pesos = [2, 3, 4, 5, 6, 7, 8, 9]
    soma = sum(int(d) * pesos[i % 8] for i, d in enumerate(reversed(base)))
    dv = 11 - soma % 11
    return base + str(0 if dv >= 10 else dv)
