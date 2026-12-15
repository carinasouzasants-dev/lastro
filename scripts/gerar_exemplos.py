"""Gera os documentos de exemplo em examples/ (NF-e em XML, NFS-e e DANFE em PDF) e o gabarito do modo demonstração.
Empresas e CNPJs são fictícios, com dígito verificador válido."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.factories import build_nfe_xml
from tests.factories_pdf import build_danfe_pdf, build_nfse_pdf, scan

OUT = Path(__file__).resolve().parents[1] / "examples"

EXEMPLOS = {
    "nfe_vale_norte_118204.xml": build_nfe_xml(
        numero=118204, valor_total="38920.50", vencimento="2027-01-14",
        itens=[("Chapa de aço SAE 1020 2mm", "100.0000", "312.4050", "31240.50"),
               ("Barra chata 1/4 x 2", "240.0000", "32.0000", "7680.00")]),
    "nfe_serra_azul_para_outra_empresa.xml": build_nfe_xml(
        emitente_cnpj="33819047000130", emitente_nome="Embalagens Serra Azul S.A.", numero=77510,
        destinatario_cnpj="27361584000187", valor_total="6204.00", vencimento="2027-01-05",
        itens=[("Caixa de papelão ondulado 40x30x20", "1200.0000", "5.1700", "6204.00")]),
    "nfe_grafica_ponto_certo_sem_cadastro.xml": build_nfe_xml(
        emitente_cnpj="11222333000181", emitente_nome="Gráfica Ponto Certo Ltda", numero=88412,
        valor_total="640.00", vencimento="2026-12-28",
        itens=[("Impressão de formulários", "2000.0000", "0.3200", "640.00")]),
}


NFSE_RIBEIRO = {
    "numero": "4821", "emissao": "11/12/2026", "emitente_nome": "CONTABILIDADE RIBEIRO & SÁ LTDA",
    "emitente_cnpj": "27.361.584/0001-87", "destinatario_cnpj": "18.473.629/0001-14", "codigo_servico": "17.19",
    "valor_servico": "R$ 4.180,00", "iss_retido": "R$ 83,60", "irrf": "R$ 62,70", "pis": "R$ 0,00",
    "cofins": "R$ 0,00", "csll": "R$ 0,00", "inss": "R$ 0,00", "valor_liquido": "R$ 4.033,70",
    "vencimento": "10/01/2027",
}
DANFE_VALE_NORTE = {
    "chave": "4326 1209 1827 3600 0100 5500 1000 1183 0111 2345 6786", "numero": "118.301", "serie": "1",
    "emissao": "12/12/2026", "emitente_nome": "METALÚRGICA VALE NORTE LTDA", "emitente_cnpj": "09.182.736/0001-00",
    "destinatario_cnpj": "18.473.629/0001-14", "valor_produtos": "R$ 36.400,00", "valor_total": "R$ 36.400,00",
    "vencimento": "15/01/2027",
}
CONECTA = {
    "municipio": "PREFEITURA MUNICIPAL DE PORTO ALEGRE", "numero": "7731", "emissao": "09/12/2026",
    "prestador": "CONECTA TELECOM S.A.", "prestador_cnpj": "46.205.718/0001-15",
    "discriminacao": "Link dedicado de internet 200 Mbps, competência novembro/2026.\nContrato 2024/031",
    "vencimento": "20/01/2027", "codigo_servico": "01.03", "valor_servico": "2.190,00", "aliquota": "0,00%",
    "iss_retido": "0,00", "irrf": "0,00", "total_retencoes": "0,00", "valor_liquido": "2.190,00",
}
# Resposta gravada do modelo para a NFS-e escaneada: com um dígito trocado de propósito (2.910 no lugar de 2.190),
# para a demonstração mostrar o que acontece quando o modelo erra.
CONECTA_MODELO = {
    "numero": "7731", "emissao": "09/12/2026", "emitente_nome": "CONECTA TELECOM S.A.",
    "emitente_cnpj": "46.205.718/0001-15", "destinatario_cnpj": "18.473.629/0001-14", "codigo_servico": "01.03",
    "valor_servico": "R$ 2.910,00", "iss_retido": "R$ 0,00", "irrf": "R$ 0,00", "valor_liquido": "R$ 2.190,00",
    "vencimento": "20/01/2027",
}

PDFS = {
    "nfse_ribeiro_sa_4821.pdf": (build_nfse_pdf(), ["27.361.584/0001-87"], NFSE_RIBEIRO),
    "danfe_vale_norte_118301.pdf": (build_danfe_pdf(), ["09.182.736/0001-00"], DANFE_VALE_NORTE),
    "nfse_escaneada_conecta_7731.pdf": (scan(build_nfse_pdf(**CONECTA)), ["46.205.718/0001-15"], CONECTA_MODELO),
}


def main() -> None:
    import json

    OUT.mkdir(exist_ok=True)
    for name, data in EXEMPLOS.items():
        (OUT / name).write_bytes(data)
        print(f"examples/{name}")
    gabarito = []
    for name, (data, markers, answer) in PDFS.items():
        (OUT / name).write_bytes(data)
        gabarito.append({"arquivo": name, "marcadores": markers, "resposta_do_modelo": answer})
        print(f"examples/{name}")
    (OUT / "gabarito.json").write_text(json.dumps(gabarito, ensure_ascii=False, indent=2) + "\n")
    print("examples/gabarito.json")


if __name__ == "__main__":
    main()
