"""Assemble three independently captured snapshots into a local review package.

Requires Pillow and ReportLab. Each input is a capture.mjs output directory.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from io import BytesIO
from pathlib import Path

from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[2]


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for phase in ("64", "7", "8"):
        parser.add_argument("--phase" + phase, required=True, type=Path)
        parser.add_argument("--commit" + phase, required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    sources = {}
    entries = {}
    for phase in ("64", "7", "8"):
        folder = getattr(args, "phase" + phase)
        commit = git("rev-parse", getattr(args, "commit" + phase) + "^{commit}")
        sources[phase] = {"commit": commit, "tree": git("rev-parse", commit + "^{tree}")}
        manifest = json.loads((folder / "manifesto.json").read_text())
        if len(manifest) != 60:
            raise ValueError(f"Phase {phase}: expected 60 captures, got {len(manifest)}")
        for item in manifest:
            if item["sourceCommit"] != commit:
                raise ValueError(f"Unexpected source for {phase}: {item['sourceCommit']}")
            key = (item["group"], item["slug"])
            conditions = {k: item[k] for k in (
                "slug", "label", "group", "width", "height", "theme", "url",
                "fixtureVersion", "clock", "locale", "timezone", "reducedMotion", "deviceScaleFactor"
            )}
            entry = entries.setdefault(key, {**conditions, "captures": {}})
            if any(entry[k] != v for k, v in conditions.items()):
                raise ValueError(f"Capture conditions differ: {key}")
            source = folder / item["file"]
            relative = Path("captures") / phase / item["group"] / (item["slug"] + ".png")
            (out / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, out / relative)
            entry["captures"][phase] = {"file": str(relative), "commit": commit,
                                        "sha256": digest(out / relative)}
    items = list(entries.values())
    if len(items) != 60 or any(len(e["captures"]) != 3 for e in items):
        raise ValueError("Incomplete comparison")
    manifest = {"sources": sources, "captureScriptSha256": digest(ROOT / "scripts/visual/capture-snapshot.mjs"),
                "fixtureSha256": digest(ROOT / "frontend/e2e/support/mockApi.ts"), "entries": items}
    (out / "manifesto.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    template = (ROOT / "scripts/visual/gallery-phase8.html").read_text()
    (out / "index.html").write_text(template.replace("__DATA__", json.dumps(manifest, ensure_ascii=False)))

    selected = [e for e in items if e["group"] == "desktop-claro"]
    selected += [e for e in items if e["group"] == "mobile-escuro" and e["slug"] in {
        "vitrine", "sala-ao-vivo", "carteira", "login", "lance-incerto", "deposito-incerto"
    }]
    pdf = canvas.Canvas(str(out / "comparativo-atrio-fase-8.pdf"), pageCompression=1)
    pdf.setTitle("ÁTRIO 2.0 - Comparativo visual corrigido")
    ink, muted, accent, paper, line = map(HexColor, (
        "#211b2b", "#60576a", "#7036d4", "#f7f5fa", "#dcd5e4"
    ))

    def text(x, y, value, size=12, color=ink, font="Helvetica"):
        pdf.setFillColor(color)
        pdf.setFont(font, size)
        pdf.drawString(x, y, value)

    def background(w, h):
        pdf.setPageSize((w, h))
        pdf.setFillColor(paper)
        pdf.rect(0, 0, w, h, fill=1, stroke=0)

    background(1200, 700)
    text(40, 630, "ÁTRIO / 2.0", 18, accent, "Helvetica-Bold")
    text(40, 550, "Comparativo visual corrigido", 36, ink, "Helvetica-Bold")
    text(40, 508, "Fase 6.4, Fase 7 e acabamento da Fase 8", 20, muted)
    for i, phase in enumerate(("64", "7", "8")):
        text(40, 435 - i * 35, f"Fase {phase if phase != '64' else '6.4'}  |  {sources[phase]['commit']}", 14, ink)
    text(40, 285, "Recortes do viewport. A galeria contém as capturas completas e os quatro grupos.", 15, muted)
    text(40, 255, "Dados simulados locais, mesmo navegador, tema, viewport e estado por comparação.", 15, muted)
    pdf.showPage()
    for page, item in enumerate(selected, 2):
        mobile = item["width"] < 500
        w, h = (1000, 850) if mobile else (1500, 610)
        background(w, h)
        text(24, h - 30, item["label"], 20, ink, "Helvetica-Bold")
        text(24, h - 50, f'{item["group"]} | Chromium | {page}/{len(selected) + 1}', 11, muted)
        panel = (w - 80) / 3
        for col, (phase, label) in enumerate((("64", "Fase 6.4"), ("7", "Fase 7"), ("8", "Fase 8"))):
            x = 24 + col * (panel + 16)
            capture = item["captures"][phase]
            text(x, h - 76, label + " | " + capture["commit"][:12], 13, accent, "Helvetica-Bold")
            with Image.open(out / capture["file"]) as image:
                tile = image.convert("RGB").crop((0, 0, image.width, min(image.height, item["height"])))
                data = BytesIO()
                tile.save(data, format="JPEG", quality=94, subsampling=0)
                data.seek(0)
                scale = min(panel / tile.width, (h - 120) / tile.height)
                iw, ih = tile.width * scale, tile.height * scale
                pdf.drawImage(ImageReader(data), x + (panel - iw) / 2, h - 90 - ih, iw, ih)
        pdf.setStrokeColor(line)
        pdf.line(24, 24, w - 24, 24)
        text(24, 10, "ÁTRIO 2.0 | Revisão local | Capturas completas na galeria", 9, muted)
        pdf.showPage()
    pdf.save()
    print(f"{len(items)} comparações, {len(selected) + 1} páginas em {out}")


if __name__ == "__main__":
    main()
