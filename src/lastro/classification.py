import re
import unicodedata
from collections.abc import Callable

from lastro.models import DocType
from lastro.reading.model import PdfDoc

_LLM_TYPES = {"nfe_pdf": DocType.nfe_pdf, "nfse": DocType.nfse, "boleto": DocType.boleto, "fatura": DocType.fatura}
_LINHA_DIGITAVEL = re.compile(r"(?:\d[\s.]?){47,48}")


def fold(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).upper()


def classify(doc: PdfDoc, *, llm: Callable[[str], str] | None) -> tuple[DocType, str]:
    text = doc.text()
    t = fold(text)
    if "DANFE" in t or "DOCUMENTO AUXILIAR DA NOTA FISCAL ELETRONICA" in t:
        return DocType.nfe_pdf, "regra"
    if "NFS-E" in t or "NOTA FISCAL DE SERVICO" in t:
        return DocType.nfse, "regra"
    if _LINHA_DIGITAVEL.search(text):
        return DocType.boleto, "regra"
    if "FATURA" in t and "VENCIMENTO" in t:
        return DocType.fatura, "regra"
    if llm is None:
        return DocType.desconhecido, "regra"
    return _LLM_TYPES.get(llm(text), DocType.desconhecido), "modelo"
