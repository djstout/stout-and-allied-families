#!/usr/bin/env python3
"""Cut lines out of the scan and stack them, to compare them by eye.

    python3 scripts/scan_lines.py 888 Lydia Lea Jane Katie          # PDF page, then a word on each line
    python3 scripts/scan_lines.py 882 Snell Floyd --right 330       # only the last 330 pixels of each line
    python3 scripts/scan_lines.py 864 Golden --zoom 4 -o golden.png

Each line comes out at the same horizontal position as on the page, at 300 dpi, under a faint 25-pixel grid, so a
number can be set against the complete numbers above and below it. This is how to tell an index number the gutter
cut off from one printed complete: numbers are right-aligned, so a cut number's digits sit where the first digits
of a longer number go and run into the shadow, while a complete one ends at the margin (see docs/proofreading.md).

The image is written to scan-lines.png in the current folder unless -o names another. A word is looked up in the
scan's own text layer, so give it as that layer spells it; when it is on the page more than once, the first match
in the right-hand half of the page is used, else the first.

Needs poppler (pdftoppm, pdftotext: `brew install poppler`) and Pillow (`pip install pillow`).
"""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SCAN = ROOT / "original" / "Stout & Allied Families, Vol. 1 (1951) - scan.pdf"
DPI = 300


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("page", type=int, help="PDF page")
    ap.add_argument("words", nargs="+", help="a word on each line to cut out, as the scan's text layer has it")
    ap.add_argument("--right", type=int, default=0, help="keep only the last N pixels of each line")
    ap.add_argument("--zoom", type=int, default=2, help="enlarge by this factor (default 2)")
    ap.add_argument("-o", "--out", default="scan-lines.png")
    a = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "page"
        subprocess.run(["pdftoppm", "-f", str(a.page), "-l", str(a.page), "-r", str(DPI), "-png", "-singlefile",
                        str(SCAN), str(png)], check=True)
        bbox = subprocess.run(["pdftotext", "-f", str(a.page), "-l", str(a.page), "-bbox", str(SCAN), "-"],
                              capture_output=True, text=True, check=True).stdout
        img = Image.open(f"{png}.png").convert("RGB")
    w, h = map(float, re.search(r'<page width="([\d.]+)" height="([\d.]+)"', bbox).groups())
    sx, sy = img.width / w, img.height / h
    words = [(m.group(4), float(m.group(1)), float(m.group(2)), float(m.group(3))) for m in re.finditer(
        r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">([^<]*)<', bbox)]

    left = img.width - a.right if a.right else 0
    bands = []
    for word in a.words:
        found = [t for t in words if t[0] == word]
        if not found:
            print(f"not on PDF {a.page}: {word}")
            continue
        t = next((t for t in found if t[1] > w / 2), found[0])
        y0, y1 = int(t[2] * sy) - 8, int(t[3] * sy) + 8
        bands.append((word, img.crop((left, y0, img.width, y1))))
    if not bands:
        raise SystemExit("nothing to show")

    label = 160
    sheet = Image.new("RGB", (label + img.width - left, sum(b.height for _, b in bands)), "white")
    draw = ImageDraw.Draw(sheet)
    y = 0
    for word, band in bands:
        sheet.paste(band, (label, y))
        draw.text((4, y + band.height // 3), word, fill="red")
        y += band.height
    for x in range(label, sheet.width, 25):
        draw.line([(x, 0), (x, sheet.height)], fill=(255, 190, 190))
    sheet = sheet.resize((sheet.width * a.zoom, sheet.height * a.zoom))
    sheet.save(a.out)
    print(f"wrote {a.out}: {len(bands)} lines from PDF {a.page}")


if __name__ == "__main__":
    main()
