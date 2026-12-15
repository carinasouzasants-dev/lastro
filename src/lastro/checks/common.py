"""Validações que valem para qualquer tipo de documento."""

from datetime import date

from lastro.checks.cnpj import format_cnpj, is_valid_cnpj, normalize_cnpj
from lastro.checks.result import CheckResult, check
from lastro.erp_sim.client import Supplier
from lastro.fmt import br_date


def common_checks(*, emitente_cnpj: str | None, destinatario_cnpj: str | None, company_cnpj: str,
                  supplier: Supplier | None) -> list[CheckResult]:
    emit, dest = emitente_cnpj or "", destinatario_cnpj or ""
    out = [
        check("cnpj_emitente", is_valid_cnpj(emit), "CNPJ do emitente válido.", "CNPJ do emitente inválido.",
              ["emitente_cnpj"]),
        check("cnpj_destinatario", is_valid_cnpj(dest), "CNPJ do destinatário válido.",
              "CNPJ do destinatário inválido.", ["destinatario_cnpj"]),
    ]
    if is_valid_cnpj(dest):
        out.append(check("destinatario_empresa", normalize_cnpj(dest) == normalize_cnpj(company_cnpj),
                         "A nota é para esta empresa.", f"A nota é para outra empresa ({format_cnpj(dest)}).",
                         ["destinatario_cnpj"]))
    out.append(check("fornecedor_cadastrado", supplier is not None, "Fornecedor cadastrado no ERP.",
                     "Fornecedor sem cadastro no ERP.", ["emitente_cnpj"]))
    if supplier is not None:
        out.append(check("fornecedor_ativo", supplier.active, "Fornecedor ativo no ERP.", "Fornecedor inativo no ERP.",
                         ["emitente_cnpj"]))
    return out


def due_date_check(vencimento: date | None, emissao: date | None, today: date) -> CheckResult:
    if vencimento is None:
        return CheckResult("vencimento_futuro", False, False, "A nota não traz vencimento.", ["vencimento"])
    ok = vencimento >= today and (emissao is None or vencimento >= emissao)
    bad = (f"Vencimento já passou ({br_date(vencimento)})." if vencimento < today
           else f"Vencimento ({br_date(vencimento)}) antes da emissão.")
    return check("vencimento_futuro", ok, f"Vencimento em {br_date(vencimento)}.", bad, ["vencimento"], blocking=False)
