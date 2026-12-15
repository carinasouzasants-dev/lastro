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


def build_nfe_xml(*, emitente_cnpj: str = "09182736000100", emitente_nome: str = "Metalúrgica Vale Norte Ltda",
                  destinatario_cnpj: str = "18473629000114", numero: int = 118204, serie: int = 1,
                  emissao: str = "2026-12-11T14:22:00-03:00", valor_produtos: str | None = None,
                  valor_total: str = "38920.50", vencimento: str | None = "2027-01-14",
                  itens: list[tuple[str, str, str, str]] | None = None, com_proc: bool = True,
                  chave: str | None = None, omitir: tuple[str, ...] = ()) -> bytes:
    itens = itens or [("Chapa de aço 2mm", "100.0000", "389.2050", valor_total)]
    valor_produtos = valor_produtos or valor_total
    chave = chave or make_access_key(emitente_cnpj, serie, numero)
    det = "".join(
        f'<det nItem="{i}"><prod><xProd>{d}</xProd><qCom>{q}</qCom><vUnCom>{u}</vUnCom><vProd>{t}</vProd></prod></det>'
        for i, (d, q, u, t) in enumerate(itens, 1))
    cobr = f"<cobr><dup><nDup>001</nDup><dVenc>{vencimento}</dVenc></dup></cobr>" if vencimento else ""
    parts = {
        "nNF": f"<nNF>{numero}</nNF>",
        "vNF": f"<vNF>{valor_total}</vNF>",
        "dest": f"<dest><CNPJ>{destinatario_cnpj}</CNPJ><xNome>Grupo Andrade</xNome></dest>",
    }
    for k in omitir:
        parts[k] = ""
    nfe = (
        f'<NFe xmlns="http://www.portalfiscal.inf.br/nfe"><infNFe Id="NFe{chave}" versao="4.00">'
        f"<ide><serie>{serie}</serie>{parts['nNF']}<dhEmi>{emissao}</dhEmi></ide>"
        f"<emit><CNPJ>{emitente_cnpj}</CNPJ><xNome>{emitente_nome}</xNome></emit>{parts['dest']}{det}"
        f"<total><ICMSTot><vProd>{valor_produtos}</vProd>{parts['vNF']}</ICMSTot></total>{cobr}"
        f"</infNFe></NFe>"
    )
    if com_proc:
        nfe = f'<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">{nfe}<protNFe/></nfeProc>'
    return ('<?xml version="1.0" encoding="UTF-8"?>' + nfe).encode()
