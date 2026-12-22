#!/usr/bin/env python3
"""Make two independent readings of the scan, to check the OCR against.

    python3 scripts/read_scan.py              # every page that has no reading yet
    python3 scripts/read_scan.py 120 450-460  # these PDF pages (again)

For each PDF page it writes
    proofreading/readings/textlayer/NNN.txt   the text layer the scan PDF carries (pdftotext)
    proofreading/readings/vision/NNN.txt      Apple Vision's reading of the page image, at 300 dpi

scripts/compare_readings.py sets them against the OCR the edition is built from. A word all three readings agree on
is almost certainly what the page prints; where the OCR stands alone, look at the scan.

Needs poppler (pdftotext, pdftoppm: `brew install poppler`) and, for the Vision reading, macOS with Xcode's
command-line tools: the helper scripts/tools/vision_ocr.swift is compiled on first use.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN = ROOT / "original" / "Stout & Allied Families, Vol. 1 (1951) - scan.pdf"
OUT = ROOT / "proofreading" / "readings"
HELPER_SRC = ROOT / "scripts" / "tools" / "vision_ocr.swift"


def page_count():
    info = subprocess.run(["pdfinfo", str(SCAN)], capture_output=True, text=True, check=True).stdout
    return int(next(l.split()[-1] for l in info.splitlines() if l.startswith("Pages:")))


def parse_pages(args, last):
    if not args:
        return list(range(1, last + 1))
    pages = []
    for a in args:
        lo, _, hi = a.partition("-")
        pages += range(int(lo), int(hi or lo) + 1)
    return pages


def vision_helper(tmp):
    exe = Path(tmp) / "vision_ocr"
    subprocess.run(["swiftc", "-O", str(HELPER_SRC), "-o", str(exe)], check=True)
    return exe


def main():
    last = page_count()
    pages = parse_pages(sys.argv[1:], last)
    redo = bool(sys.argv[1:])
    for kind in ("textlayer", "vision"):
        (OUT / kind).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        exe = None
        for n, p in enumerate(pages, 1):
            tl, vi = OUT / "textlayer" / f"{p:03d}.txt", OUT / "vision" / f"{p:03d}.txt"
            if redo or not tl.exists():
                text = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), "-layout", str(SCAN), "-"],
                                      capture_output=True, text=True, check=True).stdout
                tl.write_text(text, encoding="utf-8")
            if redo or not vi.exists():
                exe = exe or vision_helper(tmp)
                png = Path(tmp) / "page"
                subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", "300", "-png", "-singlefile",
                                str(SCAN), str(png)], check=True)
                out = subprocess.run([str(exe), f"{png}.png"], capture_output=True, text=True, check=True).stdout
                vi.write_text("\n".join(out.splitlines()[1:]) + "\n", encoding="utf-8")   # drop the "== file" line
            if n % 50 == 0 or n == len(pages):
                print(f"{n}/{len(pages)} pages", flush=True)


if __name__ == "__main__":
    main()
