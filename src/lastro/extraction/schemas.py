from pydantic import BaseModel, Field


class Campo(BaseModel):
    valor: str | None = Field(description="O valor como aparece no documento, ou null se não aparece.")
    trecho: str | None = Field(description="O pedaço do documento de onde o valor saiu, copiado exatamente.")


class NFeExtraction(BaseModel):
    chave: Campo
    numero: Campo
    serie: Campo
    emissao: Campo
    emitente_nome: Campo
    emitente_cnpj: Campo
    destinatario_cnpj: Campo
    valor_produtos: Campo
    valor_total: Campo
    vencimento: Campo


class NFSeExtraction(BaseModel):
    numero: Campo
    emissao: Campo
    emitente_nome: Campo
    emitente_cnpj: Campo
    destinatario_cnpj: Campo
    codigo_servico: Campo
    valor_servico: Campo
    iss_retido: Campo
    irrf: Campo
    pis: Campo
    cofins: Campo
    csll: Campo
    inss: Campo
    valor_liquido: Campo
    vencimento: Campo


class Classificacao(BaseModel):
    tipo: str = Field(description="Um de: nfe_pdf, nfse, boleto, fatura, outro.")


# Como cada campo é normalizado e procurado na página.
KINDS: dict[str, str] = {
    "chave": "key", "numero": "digits", "serie": "digits", "emissao": "date", "vencimento": "date",
    "emitente_nome": "text", "emitente_cnpj": "cnpj", "destinatario_cnpj": "cnpj", "codigo_servico": "text",
    "valor_produtos": "money", "valor_total": "money", "valor_servico": "money", "iss_retido": "money",
    "irrf": "money", "pis": "money", "cofins": "money", "csll": "money", "inss": "money", "valor_liquido": "money",
}

LABELS: dict[str, str] = {
    "chave": "chave de acesso", "numero": "número", "serie": "série", "emissao": "data de emissão",
    "vencimento": "vencimento", "emitente_nome": "emitente", "emitente_cnpj": "CNPJ do emitente",
    "destinatario_cnpj": "CNPJ do destinatário", "codigo_servico": "código do serviço",
    "valor_produtos": "valor dos produtos", "valor_total": "valor total", "valor_servico": "valor do serviço",
    "iss_retido": "ISS retido", "irrf": "IRRF", "pis": "PIS", "cofins": "COFINS", "csll": "CSLL", "inss": "INSS",
    "valor_liquido": "valor líquido",
}
