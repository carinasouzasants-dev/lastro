from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from lastro.checks.access_key import is_valid_access_key, parse_access_key
from lastro.checks.cnpj import format_cnpj, is_valid_cnpj, normalize_cnpj
from lastro.erp_sim.client import Supplier
from lastro.fmt import br_date, brl
from lastro.nfe.parse import NFeData

TOLERANCIA_ITENS = Decimal("0.01")


@dataclass(frozen=True)
class CheckResult:
    code: str
    passed: bool
    blocking: bool
    message: str
    fields: list[str] = field(default_factory=list)


def _c(code: str, ok: bool, good: str, bad: str, fields: list[str], blocking: bool = True) -> CheckResult:
    return CheckResult(code, ok, blocking, good if ok else bad, fields)


def check_nfe(n: NFeData, *, company_cnpj: str, supplier: Supplier | None, today: date | None = None) -> list[CheckResult]:
    today = today or date.today()
    out = [
        _c("cnpj_emitente", is_valid_cnpj(n.emitente_cnpj), "CNPJ do emitente válido.",
           "CNPJ do emitente inválido.", ["emitente_cnpj"]),
        _c("cnpj_destinatario", is_valid_cnpj(n.destinatario_cnpj), "CNPJ do destinatário válido.",
           "CNPJ do destinatário inválido.", ["destinatario_cnpj"]),
    ]
    if is_valid_cnpj(n.destinatario_cnpj):
        out.append(_c("destinatario_empresa", normalize_cnpj(n.destinatario_cnpj) == normalize_cnpj(company_cnpj),
                      "A nota é para esta empresa.",
                      f"A nota é para outra empresa ({format_cnpj(n.destinatario_cnpj)}).", ["destinatario_cnpj"]))
    out.append(_c("fornecedor_cadastrado", supplier is not None, "Fornecedor cadastrado no ERP.",
                  "Fornecedor sem cadastro no ERP.", ["emitente_cnpj"]))
    if supplier is not None:
        out.append(_c("fornecedor_ativo", supplier.active, "Fornecedor ativo no ERP.",
                      "Fornecedor inativo no ERP.", ["emitente_cnpj"]))
    key_ok = is_valid_access_key(n.chave)
    out.append(_c("chave_dv", key_ok, "Chave de acesso válida.",
                  "Chave de acesso com dígito verificador inválido.", ["chave"]))
    if key_ok:
        k = parse_access_key(n.chave)
        coherent = (k.cnpj, k.serie, k.numero) == (normalize_cnpj(n.emitente_cnpj), n.serie, n.numero)
        out.append(_c("chave_coerente", coherent, "Chave de acesso confere com a nota.",
                      "Chave de acesso não corresponde ao número, à série ou ao emitente.",
                      ["chave", "numero", "serie", "emitente_cnpj"]))
    soma = sum((i.valor_total for i in n.itens), Decimal(0))
    out.append(_c("itens_somam", abs(soma - n.valor_produtos) <= TOLERANCIA_ITENS,
                  "Soma dos itens confere com o total dos produtos.",
                  f"Soma dos itens ({brl(soma)}) diferente do total dos produtos ({brl(n.valor_produtos)}).",
                  ["itens", "valor_produtos"]))
    if n.vencimento is None:
        out.append(CheckResult("vencimento_futuro", False, False, "A nota não traz vencimento.", ["vencimento"]))
    else:
        out.append(_c("vencimento_futuro", n.vencimento >= today and n.vencimento >= n.emissao,
                      f"Vencimento em {br_date(n.vencimento)}.",
                      f"Vencimento já passou ({br_date(n.vencimento)})." if n.vencimento < today
                      else f"Vencimento ({br_date(n.vencimento)}) antes da emissão.",
                      ["vencimento"], blocking=False))
    return out
