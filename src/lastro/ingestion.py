import hashlib
import re
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath
from typing import Literal
from xml.etree.ElementTree import ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lastro.audit import record
from lastro.models import DocType, Document, Source, Status, User
from lastro.storage import save_original

MALFORMED = "XML malformado: o arquivo está incompleto ou com tags quebradas."


def sniff(data: bytes) -> Literal["pdf", "xml", "xml_malformado"] | None:
    if data.startswith(b"%PDF-"):
        return "pdf"
    head = data.lstrip(b"\xef\xbb\xbf").lstrip()
    if not head.startswith(b"<"):
        return None
    try:
        fromstring(head)
    except DefusedXmlException:
        # É XML, mas usa recursos proibidos. Entra, e o processamento recusa com o motivo.
        return "xml"
    except ParseError:
        # Começa como XML (declaração ou tag com nome), mas não fecha: é XML quebrado, não "outro tipo".
        return "xml_malformado" if re.match(rb"<(\?xml|[A-Za-z_])", head) else None
    return "xml"


def clean_filename(name: str) -> str:
    base = PureWindowsPath(PurePosixPath(name or "").name).name.strip()
    return (base or "arquivo")[:255]


@dataclass
class IngestResult:
    document: Document
    duplicate: bool


def ingest(session: Session, *, data: bytes, filename: str, source: Source, user: User | None) -> IngestResult:
    kind = sniff(data)
    if kind is None:
        raise ValueError("Não é PDF nem XML.")
    if kind == "xml_malformado":
        raise ValueError(MALFORMED)
    sha = hashlib.sha256(data).hexdigest()
    existing = session.scalars(select(Document).where(Document.sha256 == sha)).one_or_none()
    if existing is not None:
        record(session, event="duplicata_exata", document=existing, actor=user,
               data={"arquivo": clean_filename(filename), "origem": source.value})
        return IngestResult(existing, duplicate=True)
    path = save_original(data, sha)
    doc = Document(filename=clean_filename(filename), sha256=sha, size=len(data), storage_path=path, source=source,
                   doc_type=DocType.pdf if kind == "pdf" else None, status=Status.RECEBIDO,
                   uploaded_by_id=user.id if user else None)
    try:
        with session.begin_nested():
            session.add(doc)
            session.flush()
    except IntegrityError:
        # Mesmo arquivo chegando ao mesmo tempo por outro caminho.
        existing = session.scalars(select(Document).where(Document.sha256 == sha)).one()
        return IngestResult(existing, duplicate=True)
    record(session, event="recebido", document=doc, actor=user, to_status=Status.RECEBIDO,
           data={"origem": source.value, "tamanho": len(data)})
    return IngestResult(doc, duplicate=False)
