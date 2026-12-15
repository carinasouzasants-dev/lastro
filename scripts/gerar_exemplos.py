"""Gera as NF-e de exemplo em examples/. Empresas e CNPJs são fictícios, com dígito verificador válido."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.factories import build_nfe_xml  # noqa: E402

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


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, data in EXEMPLOS.items():
        (OUT / name).write_bytes(data)
        print(f"examples/{name}")


if __name__ == "__main__":
    main()
