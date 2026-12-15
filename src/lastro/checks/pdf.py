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
    DocType.nfse: ["numero", "emissao", "emitente_cnpj", "destinatario_cnpj", "valor_servico", "valor_liquido"],
}
# O valor que vai para o ERP, e o rótulo que ele precisa ter ao lado no documento.
PAYABLE = {DocType.nfe_pdf: "valor_total", DocType.nfse: "valor_liquido"}
PAYABLE_LABELS = {
    DocType.nfe_pdf: ["valor total da nota", "v. total da nota", "total da nota"],
    DocType.nfse: ["valor liquido", "valor liquido da nota", "liquido a pagar"],
}
RETENCOES = ["iss_retido", "irrf", "pis", "cofins", "csll", "inss"]
OCR_REVIEW = "Documento escaneado: confira os valores com o PDF antes de aprovar."
# Bloqueios que a aprovação de uma pessoa resolve (ela conferiu o documento).
HUMAN_CONFIRMS = {"leitura_ocr"}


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


def _money(v: str | None):
    from decimal import Decimal, InvalidOperation

    try:
        return Decimal(v) if v else None
    except InvalidOperation:
        return None


def pdf_checks(doc_type: DocType, fields: dict[str, str], *, without_evidence: list[str], company_cnpj: str,
               supplier: Supplier | None, today: date, ocr: bool = False) -> list[CheckResult]:
    missing = [n for n in REQUIRED[doc_type] if not fields.get(n)]
    out = [check("campos_obrigatorios", not missing, "Todos os campos obrigatórios foram lidos.",
                 "Faltam campos: " + ", ".join(LABELS[n] for n in missing) + ".", missing)]
    out.append(check("evidencia", not without_evidence, "Cada valor foi achado no documento.",
                     "Não achei no documento: " + ", ".join(f"{LABELS[n]} ({display(n, fields[n])})"
                                                           for n in without_evidence) + ".",
                     without_evidence))
    amount = _money(fields.get(PAYABLE[doc_type]))
    if amount is not None:
        out.append(check("valor_positivo", amount > 0, "Valor a pagar maior que zero.",
                         "O valor a pagar precisa ser maior que zero.", [PAYABLE[doc_type]]))
    if doc_type == DocType.nfse and _money(fields.get("valor_servico")) is not None and amount is not None:
        from decimal import Decimal

        expected = _money(fields["valor_servico"]) - sum((_money(fields.get(r)) or Decimal(0) for r in RETENCOES),
                                                          Decimal(0))
        out.append(check("liquido_confere", abs(expected - amount) <= Decimal("0.01"),
                         "Valor líquido confere com serviço menos retenções.",
                         f"Valor líquido ({brl(amount)}) não confere com serviço menos retenções ({brl(expected)}).",
                         ["valor_liquido", "valor_servico", *RETENCOES]))
    if ocr:
        out.append(check("leitura_ocr", False, "", OCR_REVIEW, []))
    out += common_checks(emitente_cnpj=fields.get("emitente_cnpj"), destinatario_cnpj=fields.get("destinatario_cnpj"),
                         company_cnpj=company_cnpj, supplier=supplier)
    if doc_type == DocType.nfe_pdf and fields.get("chave"):
        out += key_checks(fields["chave"], emitente_cnpj=fields.get("emitente_cnpj", ""),
                          serie=_int(fields.get("serie")), numero=_int(fields.get("numero")))
    out.append(due_date_check(_d(fields.get("vencimento")), _d(fields.get("emissao")), today))
    return out
