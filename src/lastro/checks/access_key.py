from dataclasses import dataclass

_WEIGHTS = [2, 3, 4, 5, 6, 7, 8, 9]


@dataclass(frozen=True)
class AccessKey:
    uf: str
    ano_mes: str
    cnpj: str
    modelo: str
    serie: int
    numero: int
    tipo_emissao: str
    codigo: str
    dv: str


def _dv(base43: str) -> str:
    soma = sum(int(d) * _WEIGHTS[i % 8] for i, d in enumerate(reversed(base43)))
    dv = 11 - soma % 11
    return "0" if dv >= 10 else str(dv)


def is_valid_access_key(key: str) -> bool:
    return bool(key) and len(key) == 44 and key.isdigit() and key[-1] == _dv(key[:43])


def parse_access_key(key: str) -> AccessKey:
    if not (len(key) == 44 and key.isdigit()):
        raise ValueError("Chave de acesso deve ter 44 dígitos.")
    return AccessKey(uf=key[0:2], ano_mes=key[2:6], cnpj=key[6:20], modelo=key[20:22], serie=int(key[22:25]),
                     numero=int(key[25:34]), tipo_emissao=key[34], codigo=key[35:43], dv=key[43])
