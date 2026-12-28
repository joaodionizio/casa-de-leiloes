"""Build the review gallery and compact comparison PDF from Chromium captures.

Requires Pillow and ReportLab. Pass the capture output directory as argument.
"""
import json
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

root = Path(sys.argv[1])
items = json.loads((root / "manifesto.json").read_text())
if len(items) != 60:
    raise SystemExit(f"Expected 60 captures, got {len(items)}")

# The gallery is entirely local and can be opened without a server.
template = Path(__file__).with_name("gallery.html").read_text()
(root / "index.html").write_text(template.replace("__MANIFEST__", json.dumps(items, ensure_ascii=False)))

selected = [i for i in items if i["group"] == "desktop-claro"]
selected += [
    i for i in items if i["group"] == "mobile-escuro" and i["slug"] in
    {"vitrine", "sala-ao-vivo", "carteira", "login", "lance-incerto", "deposito-incerto"}
]
pdf = canvas.Canvas(str(root / "comparativo-atrio-fase-7.pdf"), pageCompression=1)
pdf.setTitle("ÁTRIO 2.0 | Comparativo visual da Fase 7")
ink, muted, accent = map(HexColor, ("#211b2b", "#60576a", "#7036d4"))
paper, line = map(HexColor, ("#f7f5fa", "#dcd5e4"))


def text(x, y, value, size=12, color=ink, font="Helvetica"):
    pdf.setFillColor(color)
    pdf.setFont(font, size)
    pdf.drawString(x, y, value)


def background(w, h):
    pdf.setPageSize((w, h))
    pdf.setFillColor(paper)
    pdf.rect(0, 0, w, h, stroke=0, fill=1)


background(1000, 700)
text(50, 630, "ÁTRIO  /  2.0", 18, accent, "Helvetica-Bold")
text(50, 550, "Comparativo visual", 40, ink, "Helvetica-Bold")
text(50, 510, "Fase 6.4 e refinamento da Fase 7", 20, muted)
pdf.setStrokeColor(line)
pdf.line(50, 480, 950, 480)
for n, line_text in enumerate([
    "15 telas e estados, capturados em Chromium.",
    "60 capturas: desktop e mobile, temas claro e escuro.",
    "As páginas seguintes mostram a primeira área visível de cada tela selecionada.",
    "A galeria HTML contém as imagens completas e todos os temas.",
    "Dados, API e WebSocket demonstrativos locais; obras dos protótipos do projeto.",
]):
    text(50, 440 - n * 31, line_text, 15, muted)
pdf.showPage()

for page, item in enumerate(selected, 2):
    mobile = item["width"] < 500
    w, h = (820, 850) if mobile else (1200, 620)
    background(w, h)
    text(24, h - 30, item["label"], 19, ink, "Helvetica-Bold")
    text(24, h - 49, f'{item["group"]} | Chromium | {page}/{len(selected) + 1}', 11, muted)
    panel_width = (w - 64) / 2
    for col, (key, label) in enumerate([("reference", "Fase 6.4"), ("file", "Fase 7")]):
        x = 24 + col * (panel_width + 16)
        text(x, h - 78, label, 14, accent, "Helvetica-Bold")
        with Image.open(root / item[key]) as image:
            tile = image.convert("RGB").crop((0, 0, image.width, min(image.height, item["height"])))
            data = BytesIO()
            tile.save(data, format="JPEG", quality=94, subsampling=0)
            data.seek(0)
            scale = min(panel_width / tile.width, (h - 125) / tile.height)
            iw, ih = tile.width * scale, tile.height * scale
            pdf.drawImage(ImageReader(data), x + (panel_width - iw) / 2, h - 92 - ih,
                          width=iw, height=ih)
    pdf.setStrokeColor(line)
    pdf.line(24, 24, w - 24, 24)
    text(24, 10, "ÁTRIO 2.0 | Revisão local | Capturas completas na galeria", 9, muted)
    pdf.showPage()
pdf.save()
print(f"PDF: {len(selected) + 1} páginas")
