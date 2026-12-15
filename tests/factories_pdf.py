"""PDFs de teste: DANFE e NFS-e com empresas fictícias, no layout das telas de referência."""

import io

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

W, H = A4
M = 40


def _box(c, x, y, w, h, label, value, size=10, bold=False):
    c.rect(x, y - h, w, h)
    c.setFont("Helvetica", 6.5)
    c.drawString(x + 5, y - 10, label.upper())
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    for i, line in enumerate(str(value).split("\n")):
        c.drawString(x + 5, y - 23 - i * (size + 3), line)


NFSE_PADRAO = {
    "municipio": "PREFEITURA MUNICIPAL DE CANOAS", "numero": "4821", "emissao": "11/12/2026",
    "prestador": "CONTABILIDADE RIBEIRO & SÁ LTDA", "prestador_cnpj": "27.361.584/0001-87",
    "tomador": "GRUPO ANDRADE DISTRIBUIÇÃO S.A.", "tomador_cnpj": "18.473.629/0001-14",
    "discriminacao": "Serviços de assessoria contábil e fiscal, competência novembro/2026.\nPedido de compra: PC-2026-0912",
    "vencimento": "10/01/2027", "codigo_servico": "17.19", "valor_servico": "4.180,00", "aliquota": "2,00%",
    "iss_retido": "83,60", "irrf": "62,70", "pis": "0,00", "cofins": "0,00", "csll": "0,00", "inss": "0,00",
    "total_retencoes": "146,30", "valor_liquido": "4.033,70", "texto_extra": "",
}


def build_nfse_pdf(**kw) -> bytes:
    d = {**NFSE_PADRAO, **kw}
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = H - M
    c.rect(M, y - 60, W - 2 * M - 150, 60)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + 8, y - 18, d["municipio"])
    c.setFont("Helvetica", 9)
    c.drawString(M + 8, y - 32, "Secretaria Municipal da Fazenda")
    c.setFont("Helvetica-Bold", 9)
    c.drawString(M + 8, y - 46, "NOTA FISCAL DE SERVIÇOS ELETRÔNICA - NFS-e")
    _box(c, W - M - 150, y, 150, 30, "Número da nota", d["numero"], 12, True)
    _box(c, W - M - 150, y - 30, 150, 30, "Data de emissão", d["emissao"])
    y -= 70
    _box(c, M, y, W - 2 * M, 50, "Prestador de serviços", f"{d['prestador']}\nCNPJ: {d['prestador_cnpj']}")
    y -= 50
    _box(c, M, y, W - 2 * M, 50, "Tomador de serviços", f"{d['tomador']}\nCNPJ: {d['tomador_cnpj']}")
    y -= 50
    disc = d["discriminacao"] + f"\nVencimento: {d['vencimento']}" + (f"\n{d['texto_extra']}" if d["texto_extra"] else "")
    _box(c, M, y, W - 2 * M, 95, "Discriminação dos serviços", disc, 9)
    y -= 95
    _box(c, M, y, W - 2 * M, 32, "Código do serviço", f"{d['codigo_servico']} - Contabilidade, inclusive serviços técnicos e auxiliares", 9)
    y -= 32
    cw = (W - 2 * M) / 4
    for i, (lab, key) in enumerate([("Valor do serviço", "valor_servico"), ("Base de cálculo", "valor_servico"),
                                    ("Alíquota ISS", "aliquota"), ("ISS retido", "iss_retido")]):
        val = d[key] if key == "aliquota" else f"R$ {d[key]}"
        _box(c, M + i * cw, y, cw, 34, lab, val)
    y -= 34
    for i, (lab, key) in enumerate([("PIS", "pis"), ("COFINS", "cofins"), ("IRRF", "irrf"), ("CSLL", "csll")]):
        _box(c, M + i * cw, y, cw, 34, lab, f"R$ {d[key]}")
    y -= 34
    _box(c, M, y, cw * 2, 34, "Total de retenções", f"R$ {d['total_retencoes']}")
    _box(c, M + 2 * cw, y, cw * 2, 34, "Valor líquido", f"R$ {d['valor_liquido']}", bold=True)
    c.setFont("Helvetica", 7)
    c.drawString(M, y - 50, "Documento fictício, gerado para demonstração.")
    c.showPage()
    c.save()
    return buf.getvalue()


DANFE_PADRAO = {
    "emitente": "METALÚRGICA VALE NORTE LTDA", "emitente_cnpj": "09.182.736/0001-00",
    "destinatario": "GRUPO ANDRADE DISTRIBUIÇÃO S.A.", "destinatario_cnpj": "18.473.629/0001-14",
    "numero": "118.301", "serie": "1", "emissao": "12/12/2026",
    "chave": "4326 1209 1827 3600 0100 5500 1000 1183 0112 3456 7808",
    "itens": [("Chapa de aço SAE 1020 3mm", "80", "402,50", "32.200,00"), ("Cantoneira 1 x 1/8", "150", "28,00", "4.200,00")],
    "valor_produtos": "36.400,00", "valor_total": "36.400,00", "vencimento": "15/01/2027", "texto_extra": "",
}


def build_danfe_pdf(**kw) -> bytes:
    d = {**DANFE_PADRAO, **kw}
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = H - M
    c.rect(M, y - 70, W - 2 * M, 70)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(M + 8, y - 22, "DANFE")
    c.setFont("Helvetica", 8)
    c.drawString(M + 8, y - 36, "DOCUMENTO AUXILIAR DA NOTA FISCAL ELETRÔNICA")
    c.setFont("Helvetica-Bold", 10)
    c.drawString(M + 8, y - 54, f"Nº {d['numero']}   SÉRIE {d['serie']}")
    c.setFont("Helvetica", 7)
    c.drawString(W / 2, y - 22, "CHAVE DE ACESSO")
    c.setFont("Helvetica", 9)
    c.drawString(W / 2, y - 36, d["chave"])
    y -= 70
    _box(c, M, y, W - 2 * M, 42, "Emitente", f"{d['emitente']}   CNPJ {d['emitente_cnpj']}")
    y -= 42
    half = (W - 2 * M) / 2
    _box(c, M, y, half, 42, "Destinatário / remetente", f"{d['destinatario']}\nCNPJ {d['destinatario_cnpj']}", 9)
    _box(c, M + half, y, half, 42, "Data de emissão", d["emissao"])
    y -= 42
    _box(c, M, y, W - 2 * M, 36, "Fatura / duplicata", f"Duplicata 001   Vencimento {d['vencimento']}   Valor R$ {d['valor_total']}", 9)
    y -= 36
    _box(c, M, y, half, 34, "Valor total dos produtos", f"R$ {d['valor_produtos']}")
    _box(c, M + half, y, half, 34, "Valor total da nota", f"R$ {d['valor_total']}", bold=True)
    y -= 44
    c.setFont("Helvetica-Bold", 7)
    c.drawString(M, y, "DADOS DOS PRODUTOS / SERVIÇOS")
    y -= 14
    c.setFont("Helvetica", 8)
    for desc, q, u, t in d["itens"]:
        c.drawString(M, y, desc)
        c.drawRightString(M + 330, y, q)
        c.drawRightString(M + 420, y, u)
        c.drawRightString(W - M, y, t)
        y -= 13
    if d["texto_extra"]:
        c.drawString(M, y - 10, d["texto_extra"])
    c.setFont("Helvetica", 7)
    c.drawString(M, M, "Documento fictício, gerado para demonstração.")
    c.showPage()
    c.save()
    return buf.getvalue()


def blank_pdf(pages: int = 1) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for _ in range(pages):
        c.showPage()
    c.save()
    return buf.getvalue()


def locked_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, encrypt="senha-secreta")
    c.drawString(100, 700, "Documento protegido")
    c.showPage()
    c.save()
    return buf.getvalue()


def scan(pdf: bytes, *, angle: float = 0.8, noise: float = 0.02, dpi: int = 150) -> bytes:
    """Imita um documento escaneado: rasteriza, gira um pouco, suja e salva como PDF só de imagem."""
    import random

    import pypdfium2 as pdfium
    from PIL import Image, ImageFilter

    rnd = random.Random(42)
    images = []
    for page in pdfium.PdfDocument(pdf):
        img = page.render(scale=dpi / 72).to_pil().convert("L")
        img = img.rotate(angle, expand=False, fillcolor=255, resample=Image.BICUBIC)
        px = img.load()
        w, h = img.size
        for _ in range(int(w * h * noise / 10)):
            px[rnd.randrange(w), rnd.randrange(h)] = rnd.choice((0, 180))
        images.append(img.filter(ImageFilter.SMOOTH))
    out = io.BytesIO()
    images[0].save(out, "PDF", resolution=dpi, save_all=True, append_images=images[1:])
    return out.getvalue()
