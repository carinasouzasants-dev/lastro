from datetime import date
from decimal import Decimal

from lastro.checks.access_key import is_valid_access_key, parse_access_key
from lastro.checks.cnpj import normalize_cnpj
from lastro.checks.common import common_checks, due_date_check
from lastro.checks.result import CheckResult, check
from lastro.erp_sim.client import Supplier
from lastro.fmt import brl
from lastro.nfe.parse import NFeData

__all__ = ["CheckResult", "check_nfe", "key_checks"]

TOLERANCIA_ITENS = Decimal("0.01")


def key_checks(chave: str | None, *, emitente_cnpj: str, serie: int | None, numero: int | None) -> list[CheckResult]:
    key_ok = bool(chave) and is_valid_access_key(chave)
    out = [check("chave_dv", key_ok, "Chave de acesso válida.", "Chave de acesso com dígito verificador inválido.",
                 ["chave"])]
    if key_ok:
        k = parse_access_key(chave)
        coherent = k.cnpj == normalize_cnpj(emitente_cnpj) and k.numero == numero and (serie is None or k.serie == serie)
        out.append(check("chave_coerente", coherent, "Chave de acesso confere com a nota.",
                         "Chave de acesso não corresponde ao número, à série ou ao emitente.",
                         ["chave", "numero", "serie", "emitente_cnpj"]))
    return out


def check_nfe(n: NFeData, *, company_cnpj: str, supplier: Supplier | None, today: date | None = None
              ) -> list[CheckResult]:
    today = today or date.today()
    out = common_checks(emitente_cnpj=n.emitente_cnpj, destinatario_cnpj=n.destinatario_cnpj,
                        company_cnpj=company_cnpj, supplier=supplier)
    out += key_checks(n.chave, emitente_cnpj=n.emitente_cnpj, serie=n.serie, numero=n.numero)
    if n.itens:
        soma = sum((i.valor_total for i in n.itens), Decimal(0))
        out.append(check("itens_somam", abs(soma - n.valor_produtos) <= TOLERANCIA_ITENS,
                         "Soma dos itens confere com o total dos produtos.",
                         f"Soma dos itens ({brl(soma)}) diferente do total dos produtos ({brl(n.valor_produtos)}).",
                         ["itens", "valor_produtos"]))
    out.append(due_date_check(n.vencimento, n.emissao, today))
    return out
