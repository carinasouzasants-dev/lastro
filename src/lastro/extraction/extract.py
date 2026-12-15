from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from lastro.extraction.normalize import access_key, br_date, digits, money
from lastro.extraction.prompts import PROMPT_VERSIONS, build_prompt
from lastro.extraction.schemas import KINDS, NFeExtraction, NFSeExtraction
from lastro.llm.provider import LlmProvider
from lastro.llm.recorder import call_llm
from lastro.models import DocType
from lastro.reading.model import PdfDoc

SCHEMAS = {DocType.nfe_pdf: NFeExtraction, DocType.nfse: NFSeExtraction}


@dataclass(frozen=True)
class ExtractedValue:
    name: str
    raw: str | None
    value: str | None
    quote: str | None
    kind: str


def normalize(kind: str, raw: str | None) -> str | None:
    if raw is None or not raw.strip():
        return None
    if kind == "money":
        v = money(raw)
        return str(v) if v is not None else None
    if kind == "date":
        d = br_date(raw)
        return d.isoformat() if d else None
    if kind == "cnpj":
        d = digits(raw)
        return d if len(d) == 14 else None
    if kind == "key":
        return access_key(raw)
    if kind == "digits":
        d = digits(raw)
        return d.lstrip("0") or d or None
    return " ".join(raw.split())


def extract_document(session: Session, provider: LlmProvider, *, document_id: UUID, doc_type: DocType,
                     pdf: PdfDoc) -> list[ExtractedValue]:
    schema = SCHEMAS[doc_type]
    result = call_llm(session, provider, prompt=build_prompt(doc_type, pdf.text()), schema=schema,
                      purpose="extracao", prompt_version=PROMPT_VERSIONS[doc_type], document_id=document_id)
    out = []
    for name in schema.model_fields:
        campo = result.data.get(name) or {}
        raw, quote = campo.get("valor"), campo.get("trecho")
        out.append(ExtractedValue(name=name, raw=raw, value=normalize(KINDS[name], raw), quote=quote,
                                  kind=KINDS[name]))
    return out
