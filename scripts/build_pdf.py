#!/usr/bin/env python3
"""Typeset the Reader's Edition as a PDF: a 6 × 9 inch book with page numbers, running heads, a contents page with
page numbers, and every family-tree and index link working inside the PDF.

    python3 scripts/build_pdf.py      # reads the built EPUB, writes build/Stout & Allied Families.pdf

Needs WeasyPrint (brew install weasyprint). It reads the EPUB rather than the OCR, so the PDF always matches the
EPUB: run scripts/build_epub.py first.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EPUB = ROOT / "build" / "Stout & Allied Families.epub"
OUT = ROOT / "build" / "Stout & Allied Families.pdf"

PRINT_CSS = """
@page {
  size: 6in 9in;
  margin: 0.75in 0.6in 0.8in 0.6in;
  @top-center {
    content: string(chapter);
    font-size: 7.5pt; letter-spacing: 0.12em; text-transform: uppercase; color: #8b6324;
  }
  @bottom-center { content: counter(page); font-size: 9pt; }
}
@page cover { margin: 0; @top-center { content: none } @bottom-center { content: none } }
@page front { @top-center { content: none } @bottom-center { content: none } }
@page :blank { @top-center { content: none } @bottom-center { content: none } }

html { font-family: "Iowan Old Style", "Palatino", "Georgia", serif; font-size: 10pt; }
body { padding: 0; }
section.chapter { page-break-before: always; }
section.cover-page { page: cover; }
section.front { page: front; }
.chapter-header { page-break-before: avoid; margin-top: 0.4in; }
.chapter-header h1 { string-set: chapter content(); bookmark-level: 1; }
h2, h3, h4 { bookmark-level: none; }
.title-page { margin-top: 1.6in; }

.cover-page img { display: block; width: 6in; height: 9in; object-fit: cover; }

/* the contents gets page numbers */
.toc-list a::after { content: leader('.') " " target-counter(attr(href), page); }
.toc-list a { text-decoration: none; }
.toc-list li { list-style: none; }

/* person cards and figures keep together where they can */
.person-card { page-break-inside: auto; }
.card-top, .figure { page-break-inside: avoid; }
.pdf-figure { page-break-inside: avoid; text-align: center; margin: 0.8em 0; }
.pdf-figure img { max-width: 100%; max-height: 6.3in; }
.pdf-figure .figcaption { margin: 0.35em 0 0 0; text-align: center; text-indent: 0; font-style: italic; }
.pdf-figure .fignote { margin: 0.2em 0 0 0; text-align: center; text-indent: 0; font-size: 0.85em; opacity: 0.8; }
a { color: #1f4b82; text-decoration: none; }

/* the running head reads the whole title: keep the dash between its two parts in the text, out of sight */
.chapter-header h1 .title-sep { display: inline; font-size: 0; }

/* indexes: compact, in two columns (the EPUB spaces entries out for tapping) */
section.cont { page-break-before: auto; }
.idx-block { column-count: 2; column-gap: 0.22in; margin: 0.2em 0 0.6em 0; }
p.idx-entry {
  margin: 0; padding: 0 0 0.12em 0.9em; text-indent: -0.9em;
  border: none; line-height: 1.25; font-size: 7.8pt; page-break-inside: avoid;
}
p.idx-letter-heading { font-size: 10pt; margin: 0.8em 0 0.3em 0; column-span: all; }
span.people-code { font-size: 0.85em; }
.az-bar { font-size: 8pt; line-height: 1.6; }
"""


def body_of(x):
    return x[x.index(">", x.index("<body")) + 1:x.rindex("</body>")]


def svg_figure_to_html(m):
    """The EPUB draws each picture and its captions as one SVG so e-readers keep them on one page. WeasyPrint
    doesn't draw images inside SVG, and keeps an ordinary figure together anyway: use a plain picture and captions."""
    svg = m.group(1)
    src = re.search(r'xlink:href="([^"]+)"', svg).group(1)
    alt = re.search(r'aria-label="([^"]*)"', svg).group(1)

    def lines(cls):
        t = re.search(rf'<text class="{cls}"[^>]*>(.*?)</text>', svg, re.S)
        return " ".join(re.findall(r'<tspan[^>]*>(.*?)</tspan>', t.group(1))) if t else ""
    cap, note = lines("figcaption-svg"), lines("fignote-svg")
    return (f'<div class="figure pdf-figure"><img src="{src}" alt="{alt}"/>'
            f'<p class="figcaption">{cap}</p>' + (f'<p class="fignote">{note}</p>' if note else "") + "</div>")


def main():
    if not shutil.which("weasyprint"):
        sys.exit("WeasyPrint isn't installed: brew install weasyprint")
    work = Path(tempfile.mkdtemp(prefix="stout-pdf-"))
    with zipfile.ZipFile(EPUB) as z:
        z.extractall(work)
    oebps = work / "OEBPS"
    opf = (oebps / "content.opf").read_text(encoding="utf-8")
    items = dict(re.findall(r'<item id="([^"]+)" href="([^"]+)"', opf))
    files = [items[i] for i in re.findall(r'<itemref idref="([^"]+)"', opf)]

    def stem(f):
        return Path(f).stem

    def fix_links(x, here):
        # ids are only unique within a chapter file: prefix them with the file's name
        x = re.sub(r'\sid="([^"]+)"', lambda m: f' id="{here}--{m.group(1)}"', x)

        def href(m):
            target = m.group(1)
            if re.match(r'^[a-z]+:', target):
                return m.group(0)
            f, _, frag = target.partition("#")
            f = stem(f) if f else here
            return f'href="#{f}--{frag}"' if frag else f'href="#{f}"'
        return re.sub(r'(?<![:\w])href="([^"]+)"', href, x)

    sections = []
    for f in files:
        x = (oebps / f).read_text(encoding="utf-8")
        here = stem(f)
        if here == "cover":
            sections.append('<section class="cover-page" id="cover"><img src="images/cover.jpg" alt="Cover"/></section>')
            continue
        b = re.sub(r'<div class="figure"[^>]*>(<svg.*?</svg>)</div>', svg_figure_to_html, body_of(x), flags=re.S)
        b = fix_links(b, here)
        if here == "ch01b_toc":
            b = b.replace("Interactive Reader&#x2019;s Edition", "Reader&#x2019;s Edition")
            b = re.sub(r'<div class="readers-note">.*?</div>',
                       '<div class="readers-note"><p class="first-para"><strong>Using this edition:</strong> Click any '
                       'chapter below, any <strong>Child (→)</strong> or <strong>Parent (↑)</strong> code in a family '
                       'entry to move up and down the Stout family tree, or any page number in the Indexes.</p></div>',
                       b, flags=re.S)
        b = re.sub(r'\bTap (any|a)\b', r'Click \1', b).replace(" tap any ", " click any ")
        if here.startswith("ch32_people_"):
            # one A–Z bar at the start of the Index of People is enough on paper; the sub-range bars go
            bars = re.findall(r'<div class="az-bar">.*?</div>', b, flags=re.S)
            for n, bar in enumerate(bars):
                if here != "ch32_people_a" or n > 0:
                    b = b.replace(bar, "", 1)
        cls = ("chapter front" if here == "ch01_title" else
               "chapter cont" if here.startswith("ch32_people_") and here != "ch32_people_a" else "chapter")
        sections.append(f'<section class="{cls}" id="{here}">{b}</section>')

    css = (oebps / "styles" / "book.css").read_text(encoding="utf-8")
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>Stout &amp; Allied Families</title>
<meta name="author" content="Herald F. Stout"/>
<meta name="description" content="Volume One (1951), Reader's Edition"/>
<style>{css}</style><style>{PRINT_CSS}</style></head>
<body>
{chr(10).join(sections)}
</body></html>"""
    src = oebps / "book.html"
    src.write_text(doc, encoding="utf-8")
    OUT.unlink(missing_ok=True)
    subprocess.run(["weasyprint", "--quiet", "--optimize-images", str(src), str(OUT)],
                   check=True)
    shutil.rmtree(work)
    info = subprocess.run(["pdfinfo", str(OUT)], capture_output=True, text=True).stdout if shutil.which("pdfinfo") else ""
    pages = re.search(r'Pages:\s+(\d+)', info)
    print(f"Wrote {OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e6:.1f} MB" + (f", {int(pages.group(1)):,} pages" if pages else ""))


if __name__ == "__main__":
    main()
