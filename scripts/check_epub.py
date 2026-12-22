#!/usr/bin/env python3
"""Check a built EPUB: that it is well-formed, that every internal link works, and how many of the known
OCR problems are left. Run it after every change to build_epub.py and compare with the numbers in
docs/checking-the-book.md.

Usage:
    python3 scripts/check_epub.py                      # checks build/Stout & Allied Families.epub
    python3 scripts/check_epub.py some.epub
    python3 scripts/check_epub.py --show raw_spouse    # also print examples of one problem
"""
import html
import posixpath
import re
import sys
import zipfile
from pathlib import Path
from xml.dom import minidom

DEFAULT = Path(__file__).resolve().parent.parent / "build" / "Stout & Allied Families.epub"


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def main():
    args = sys.argv[1:]
    show = None
    if "--show" in args:
        i = args.index("--show")
        show = args[i + 1]
        del args[i:i + 2]
    epub = Path(args[0]) if args else DEFAULT

    z = zipfile.ZipFile(epub)
    names = z.namelist()
    files = {n: z.read(n).decode("utf-8") for n in names if n.endswith((".xhtml", ".opf", ".ncx"))}
    chapters = "\n".join(t for n, t in files.items() if "/ch" in n)

    # 1. structure: the mimetype entry, XML, and every internal link and image
    ok_mimetype = names[0] == "mimetype" and z.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
    ids, xml_errors = {}, 0
    for n, t in files.items():
        try:
            d = minidom.parseString(t.encode())
            ids[n] = {e.getAttribute("id") for e in d.getElementsByTagName("*") if e.getAttribute("id")}
        except Exception as e:
            xml_errors += 1
            print(f"  XML error in {n}: {e}")
    broken = []
    for n, t in files.items():
        if not n.endswith(".xhtml"):
            continue
        for ref in re.findall(r'\b(?:href|src)="([^"]+)"', t):
            if ref == "https://github.com/djstout/stout-and-allied-families":
                continue                      # the one web link: the edition's home, on the About page
            if ref.startswith(("http:", "https:", "mailto:")):
                broken.append((n, ref))
                continue
            path, _, frag = ref.partition("#")
            target = posixpath.normpath(posixpath.join(posixpath.dirname(n), path)) if path else n
            if target not in names or (frag and frag not in ids.get(target, set())):
                broken.append((n, ref))

    # 2. known OCR problems (all should be 0, apart from the empty cards explained in docs/known-issues.md)
    paras = [p for _, p in re.findall(r'<(p|li)\b[^>]*>(.*?)</\1>', chapters, re.S)]
    bios = re.findall(r'<p class="bio">(.*?)</p>', chapters, re.S)
    index_entries = re.findall(r'<p class="idx-entry"[^>]*>(.*?)</p>', chapters, re.S)
    problems = {
        # "Married: (unknown)" where the book gives a spouse a line or two later
        "married_unknown": [p for p in paras if "Married:</span> (unknown)" in p],
        # spouse lines left as shorthand: "w Elizabeth Curtis"
        "raw_spouse": [p for p in paras if re.match(r'(?:w|h)\s+[A-Z]', text(p))],
        # shorthand marriages inside children lists: "m (h Hugh Burdge)"
        "raw_marriage_in_children": [p for p in paras if re.search(r'\bm\s*\(\s*(?:h|w)\b|^m\s+(?:h|w)\s', text(p))],
        # a children list run together into one paragraph (3+ generation codes)
        "flattened_children": [b for b in bios if len(re.findall(r'\b[A-Z] \d+(?:-\d+)+', text(b))) >= 3],
        # page headers that leaked into the text
        "running_header": [p for p in paras
                           if re.fullmatch(r'Richard Stout of\.? New Jersey\.?|Stout (?:and|&) Allied Families', text(p), re.I)],
        # two index entries on one line: "— Philipp 688 — — Susannah 697"
        "index_merged": [p for p in index_entries if re.search(r'\d\s*—\s*—', text(p))],
        # an anchored person card with nothing in it (the person is in the next card)
        "empty_cards": re.findall(r'<div class="person-card" id="([^"]+)">\s*<div class="card-top">\s*'
                                  r'<div class="card-meta">.*?</div>\s*</div>\s*</div>\s*<div class="person-card">',
                                  chapters),
    }

    cards = chapters.count('class="person-card"')
    tree = chapters.count('class="tree-link"')
    index = chapters.count('class="idx-link"')
    print(f"{epub.name}: {len(names)} files, {epub.stat().st_size / 1024 / 1024:.2f} MB")
    print(f"  mimetype first and stored : {'yes' if ok_mimetype else 'NO'}")
    print(f"  XML errors                : {xml_errors}")
    print(f"  broken internal links     : {len(broken)}")
    for n, ref in broken[:10]:
        print(f"      {n} -> {ref}")
    print(f"  person cards              : {cards}")
    print(f"  family-tree links         : {tree}")
    print(f"  index page links          : {index}")
    print("  known problems left:")
    for k, v in problems.items():
        print(f"    {k:<26}: {len(v)}")
    if show:
        if show not in problems:
            sys.exit(f"--show takes one of: {', '.join(problems)}")
        for p in problems[show][:20]:
            print("      ·", text(p)[:200])
    return 0 if (ok_mimetype and not xml_errors and not broken) else 1


if __name__ == "__main__":
    sys.exit(main())
