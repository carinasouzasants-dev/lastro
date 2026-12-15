from pydantic import BaseModel


class Accepted(BaseModel):
    id: str
    filename: str
    status: str
    duplicado: bool


class Refused(BaseModel):
    filename: str
    motivo: str


class UploadResult(BaseModel):
    aceitos: list[Accepted]
    recusados: list[Refused]


class DocumentRow(BaseModel):
    id: str
    filename: str
    recebido_em: str
    tipo: str | None
    fornecedor: str | None
    fornecedor_cnpj: str | None
    numero: str | None
    valor: str | None
    vencimento: str | None
    status: str
    pendencia: str | None


class DocumentList(BaseModel):
    itens: list[DocumentRow]
    total: int
    contagem: dict[str, int]


class FieldOut(BaseModel):
    nome: str
    valor: str
    origem: str
    tipo: str = "text"
    pagina: int | None = None
    caixa: dict | None = None
    evidencia: str | None = None
    obrigatorio: bool = False


class CheckOut(BaseModel):
    codigo: str
    passou: bool
    bloqueia: bool
    mensagem: str
    campos: list[str]


class EventOut(BaseModel):
    evento: str
    de: str | None
    para: str | None
    autor: str
    em: str
    dados: dict


class DocumentDetail(DocumentRow):
    paginas: int = 0
    tamanho: int
    origem: str
    campos: list[FieldOut]
    validacoes: list[CheckOut]
    historico: list[EventOut]


class DiscardIn(BaseModel):
    motivo: str


class FieldIn(BaseModel):
    valor: str
