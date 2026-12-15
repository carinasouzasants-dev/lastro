from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from xml.etree.ElementTree import Element, ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring

NS = "{http://www.portalfiscal.inf.br/nfe}"


@dataclass(frozen=True)
class NFeItem:
    descricao: str
    quantidade: Decimal
    valor_unitario: Decimal
    valor_total: Decimal


@dataclass(frozen=True)
class NFeData:
    chave: str
    numero: int
    serie: int
    emissao: date
    emitente_cnpj: str
    emitente_nome: str
    destinatario_cnpj: str
    valor_produtos: Decimal
    valor_total: Decimal
    vencimento: date | None
    itens: list[NFeItem]


class InvalidNFe(Exception):
    pass


def _root(data: bytes) -> Element:
    try:
        return fromstring(data)
    except DefusedXmlException as e:
        raise InvalidNFe("Este XML usa recursos que não é permitido processar.") from e
    except ParseError as e:
        raise InvalidNFe("XML malformado: não foi possível ler o arquivo.") from e


def _inf(root: Element) -> Element | None:
    if root.tag == f"{NS}infNFe":
        return root
    return root.find(f".//{NS}infNFe")


def looks_like_nfe(data: bytes) -> bool:
    try:
        root = _root(data)
    except InvalidNFe:
        return False
    return root.tag in (f"{NS}nfeProc", f"{NS}NFe") and _inf(root) is not None


def _text(el: Element, path: str, nome: str, required: bool = True) -> str | None:
    found = el.find(_ns(path))
    value = found.text.strip() if found is not None and found.text else None
    if required and not value:
        raise InvalidNFe(f"A NF-e não tem {nome}.")
    return value


def _ns(path: str) -> str:
    return "/".join(f"{NS}{p}" for p in path.split("/"))


def _decimal(value: str, nome: str) -> Decimal:
    try:
        d = Decimal(value)
    except InvalidOperation as e:
        raise InvalidNFe(f"A NF-e tem {nome} inválido: {value!r}.") from e
    if not d.is_finite():
        raise InvalidNFe(f"A NF-e tem {nome} inválido: {value!r}.")
    return d


def _date(value: str, nome: str) -> date:
    try:
        return date.fromisoformat(value[:10])
    except ValueError as e:
        raise InvalidNFe(f"A NF-e tem {nome} inválida: {value!r}.") from e


def _int(value: str, nome: str) -> int:
    if not value.isdigit():
        raise InvalidNFe(f"A NF-e tem {nome} inválido: {value!r}.")
    return int(value)


def parse_nfe_xml(data: bytes) -> NFeData:
    root = _root(data)
    inf = _inf(root) if root.tag in (f"{NS}nfeProc", f"{NS}NFe") else None
    if inf is None:
        raise InvalidNFe("O arquivo é um XML, mas não é uma NF-e.")
    chave = (inf.get("Id") or "").removeprefix("NFe")
    if not chave:
        raise InvalidNFe("A NF-e não tem chave de acesso.")
    itens = []
    for prod in inf.findall(_ns("det/prod")):
        itens.append(NFeItem(
            descricao=_text(prod, "xProd", "descrição do item"),
            quantidade=_decimal(_text(prod, "qCom", "quantidade do item"), "quantidade do item"),
            valor_unitario=_decimal(_text(prod, "vUnCom", "valor unitário do item"), "valor unitário do item"),
            valor_total=_decimal(_text(prod, "vProd", "valor do item"), "valor do item"),
        ))
    venc = _text(inf, "cobr/dup/dVenc", "vencimento", required=False)
    return NFeData(
        chave=chave,
        numero=_int(_text(inf, "ide/nNF", "número"), "número"),
        serie=_int(_text(inf, "ide/serie", "série"), "série"),
        emissao=_date(_text(inf, "ide/dhEmi", "data de emissão"), "data de emissão"),
        emitente_cnpj=_text(inf, "emit/CNPJ", "CNPJ do emitente"),
        emitente_nome=_text(inf, "emit/xNome", "nome do emitente"),
        destinatario_cnpj=_text(inf, "dest/CNPJ", "CNPJ do destinatário"),
        valor_produtos=_decimal(_text(inf, "total/ICMSTot/vProd", "valor dos produtos"), "valor dos produtos"),
        valor_total=_decimal(_text(inf, "total/ICMSTot/vNF", "valor total"), "valor total"),
        vencimento=_date(venc, "data de vencimento") if venc else None,
        itens=itens,
    )
