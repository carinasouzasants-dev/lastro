from lastro.extraction.schemas import NFeExtraction, NFSeExtraction

NFSE_OK = {
    "numero": "4821", "emissao": "11/12/2026", "emitente_nome": "CONTABILIDADE RIBEIRO & SÁ LTDA",
    "emitente_cnpj": "27.361.584/0001-87", "destinatario_cnpj": "18.473.629/0001-14", "codigo_servico": "17.19",
    "valor_servico": "R$ 4.180,00", "iss_retido": "R$ 83,60", "irrf": "R$ 62,70", "pis": "R$ 0,00",
    "cofins": "R$ 0,00", "csll": "R$ 0,00", "inss": "R$ 0,00", "valor_liquido": "R$ 4.033,70",
    "vencimento": "10/01/2027",
}
DANFE_OK = {
    "chave": "4326 1209 1827 3600 0100 5500 1000 1183 0111 2345 6786", "numero": "118.301", "serie": "1",
    "emissao": "12/12/2026", "emitente_nome": "METALÚRGICA VALE NORTE LTDA", "emitente_cnpj": "09.182.736/0001-00",
    "destinatario_cnpj": "18.473.629/0001-14", "valor_produtos": "R$ 36.400,00", "valor_total": "R$ 36.400,00",
    "vencimento": "15/01/2027",
}


def responder(values: dict):
    def answer(prompt, schema):
        names = (NFSeExtraction if schema is NFSeExtraction else NFeExtraction).model_fields
        return {n: {"valor": values.get(n), "trecho": values.get(n)} for n in names}
    return answer


