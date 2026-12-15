import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from lastro.db import Base


def _now() -> datetime:
    return datetime.now(UTC)


class Status(enum.StrEnum):
    RECEBIDO = "RECEBIDO"
    LIDO = "LIDO"
    CLASSIFICADO = "CLASSIFICADO"
    EXTRAIDO = "EXTRAIDO"
    VALIDADO = "VALIDADO"
    CONFERIDO = "CONFERIDO"
    EM_REVISAO = "EM_REVISAO"
    AGUARDANDO_APROVACAO = "AGUARDANDO_APROVACAO"
    PRONTO = "PRONTO"
    APROVADO = "APROVADO"
    LANCADO = "LANCADO"
    FALHOU = "FALHOU"
    DESCARTADO = "DESCARTADO"


class Role(enum.StrEnum):
    analista = "analista"
    aprovador = "aprovador"
    admin = "admin"


class DocType(enum.StrEnum):
    nfe_xml = "nfe_xml"
    pdf = "pdf"
    nfe_pdf = "nfe_pdf"
    nfse = "nfse"
    boleto = "boleto"
    fatura = "fatura"
    desconhecido = "desconhecido"


class Source(enum.StrEnum):
    upload = "upload"
    pasta = "pasta"
    email = "email"


class FieldSource(enum.StrEnum):
    xml = "xml"
    regra = "regra"
    modelo = "modelo"
    pessoa = "pessoa"


class ActorType(enum.StrEnum):
    usuario = "usuario"
    sistema = "sistema"


def _enum(e: type[enum.Enum], name: str) -> Enum:
    return Enum(e, name=name, native_enum=False, length=32, validate_strings=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[Role] = mapped_column(_enum(Role, "role"))
    password_hash: Mapped[str] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    size: Mapped[int] = mapped_column(BigInteger)
    storage_path: Mapped[str] = mapped_column(String(255))
    source: Mapped[Source] = mapped_column(_enum(Source, "source"))
    doc_type: Mapped[DocType | None] = mapped_column(_enum(DocType, "doc_type"), nullable=True)
    status: Mapped[Status] = mapped_column(_enum(Status, "status"), index=True)
    status_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    text_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Trava otimista: quem altera o documento com uma leitura velha recebe erro em vez de sobrescrever.
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")

    __mapper_args__ = {"version_id_col": version}  # noqa: RUF012


class ExtractedField(Base):
    __tablename__ = "extracted_fields"
    __table_args__ = (UniqueConstraint("document_id", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    value: Mapped[str] = mapped_column(Text)
    source: Mapped[FieldSource] = mapped_column(_enum(FieldSource, "field_source"))
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bbox: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(32), nullable=True)


class Check(Base):
    __tablename__ = "checks"
    __table_args__ = (UniqueConstraint("document_id", "code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(64))
    passed: Mapped[bool] = mapped_column(Boolean)
    blocking: Mapped[bool] = mapped_column(Boolean)
    message: Mapped[str] = mapped_column(Text)
    fields: Mapped[list] = mapped_column(JSON, default=list)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documents.id"), nullable=True, index=True)
    actor_type: Mapped[ActorType] = mapped_column(_enum(ActorType, "actor_type"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    event: Mapped[str] = mapped_column(String(64))
    from_status: Mapped[Status | None] = mapped_column(_enum(Status, "from_status"), nullable=True)
    to_status: Mapped[Status | None] = mapped_column(_enum(Status, "to_status"), nullable=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)


class LlmCall(Base):
    """Uma chamada ao modelo. Guarda custo e resultado; nunca o texto do documento."""

    __tablename__ = "llm_calls"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documents.id"), nullable=True, index=True)
    purpose: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(64))
    prompt_version: Mapped[str] = mapped_column(String(32))
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer)
    ok: Mapped[bool] = mapped_column(Boolean)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
