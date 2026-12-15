from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import httpx2

from lastro.checks.cnpj import normalize_cnpj


class ErpUnavailable(Exception):
    """Falha temporária: rede, tempo esgotado ou erro 5xx. Vale tentar de novo."""


class ErpRejected(Exception):
    """O ERP recusou o pedido (4xx). Tentar de novo não resolve."""


@dataclass(frozen=True)
class Supplier:
    cnpj: str
    name: str
    active: bool


@dataclass(frozen=True)
class PayableIn:
    supplier_cnpj: str
    document_number: str
    amount: Decimal
    due_date: date | None
    issued_at: date | None


@dataclass(frozen=True)
class PayableOut(PayableIn):
    id: int


class ErpClient:
    def __init__(self, http: httpx2.Client, base_url: str) -> None:
        # O tempo limite fica no próprio http client (ver make_erp_client).
        self.http = http
        self.base_url = base_url.rstrip("/")

    def _send(self, method: str, path: str, **kw) -> httpx2.Response:
        try:
            r = self.http.request(method, f"{self.base_url}{path}", **kw)
        except httpx2.HTTPError as e:
            raise ErpUnavailable(f"ERP inacessível: {e.__class__.__name__}") from e
        if r.status_code >= 500:
            raise ErpUnavailable(f"ERP respondeu {r.status_code}")
        return r

    def get_supplier(self, cnpj: str) -> Supplier | None:
        r = self._send("GET", f"/suppliers/{normalize_cnpj(cnpj)}")
        if r.status_code == 404:
            return None
        if r.status_code >= 400:
            raise ErpRejected(_detail(r))
        d = r.json()
        return Supplier(cnpj=d["cnpj"], name=d["name"], active=d["active"])

    def post_payable(self, p: PayableIn, idempotency_key: str) -> PayableOut:
        body = {"supplier_cnpj": p.supplier_cnpj, "document_number": p.document_number, "amount": str(p.amount),
                "due_date": p.due_date.isoformat() if p.due_date else None,
                "issued_at": p.issued_at.isoformat() if p.issued_at else None}
        r = self._send("POST", "/payables", json=body, headers={"Idempotency-Key": idempotency_key})
        if r.status_code >= 400:
            raise ErpRejected(_detail(r))
        d = r.json()
        return PayableOut(id=d["id"], supplier_cnpj=d["supplier_cnpj"], document_number=d["document_number"],
                          amount=Decimal(str(d["amount"])),
                          due_date=date.fromisoformat(d["due_date"]) if d["due_date"] else None,
                          issued_at=date.fromisoformat(d["issued_at"]) if d["issued_at"] else None)


def _detail(r: httpx2.Response) -> str:
    try:
        detail = r.json().get("detail")
    except ValueError:
        detail = None
    return detail if isinstance(detail, str) else f"ERP recusou o pedido ({r.status_code})."


def make_erp_client(base_url: str) -> ErpClient:
    return ErpClient(httpx2.Client(timeout=10.0), base_url)
