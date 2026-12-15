"""Validações dos documentos lidos de PDF pelo modelo."""

from datetime import date

from lastro.checks.cnpj import format_cnpj
from lastro.checks.common import common_checks, due_date_check
from lastro.checks.nfe import key_checks
from lastro.checks.result import CheckResult, check
from lastro.erp_sim.client import Supplier
from lastro.extraction.schemas import KINDS, LABELS
from lastro.fmt import br_date, brl
from lastro.models import DocType

REQUIRED = {
    DocType.nfe_pdf: ["chave", "numero", "emissao", "emitente_cnpj", "destinatario_cnpj", "valor_total"],
    DocType.nfse: ["numero", "emissao", "emitente_cnpj", "destinatario_cnpj", "valor_servico"],
}


def display(name: str, value: str) -> str:
    kind = KINDS.get(name, "text")
    try:
        if kind == "money":
            from decimal import Decimal

            return brl(Decimal(value))
        if kind == "date":
            return br_date(date.fromisoformat(value))
        if kind == "cnpj":
            return format_cnpj(value)
    except (ValueError, ArithmeticError):
        pass
    return value


def _d(v: str | None) -> date | None:
    try:
        return date.fromisoformat(v) if v else None
    except ValueError:
        return None


def _int(v: str | None) -> int | None:
    return int(v) if v and v.isdigit() else None


def pdf_checks(doc_type: DocType, fields: dict[str, str], *, without_evidence: list[str], company_cnpj: str,
               supplier: Supplier | None, today: date) -> list[CheckResult]:
    missing = [n for n in REQUIRED[doc_type] if not fields.get(n)]
    out = [check("campos_obrigatorios", not missing, "Todos os campos obrigatórios foram lidos.",
                 "Faltam campos: " + ", ".join(LABELS[n] for n in missing) + ".", missing)]
    out.append(check("evidencia", not without_evidence, "Cada valor foi achado no documento.",
                     "Não achei no documento: " + ", ".join(f"{LABELS[n]} ({display(n, fields[n])})"
                                                           for n in without_evidence) + ".",
                     without_evidence))
    out += common_checks(emitente_cnpj=fields.get("emitente_cnpj"), destinatario_cnpj=fields.get("destinatario_cnpj"),
                         company_cnpj=company_cnpj, supplier=supplier)
    if doc_type == DocType.nfe_pdf and fields.get("chave"):
        out += key_checks(fields["chave"], emitente_cnpj=fields.get("emitente_cnpj", ""),
                          serie=_int(fields.get("serie")), numero=_int(fields.get("numero")))
    out.append(due_date_check(_d(fields.get("vencimento")), _d(fields.get("emissao")), today))
    return out
