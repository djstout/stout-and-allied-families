#!/usr/bin/env python3
"""Find likely OCR errors by checking the book against its own rules, and write a proofreading worklist.

    python3 scripts/find_ocr_errors.py        # reads the built EPUB, writes proofreading/worklist.md

Each item gives the PDF page to look at in original/…scan.pdf. When the scan confirms a mistake, add a targeted
correction to build_epub.py (see docs/proofreading.md) and rebuild; the item disappears from the next worklist.
"""
import html
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from people import PAGE_OFFSET, canonical, read_epub, text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EPUB = ROOT / "build" / "Stout & Allied Families.epub"
OUT = ROOT / "proofreading" / "worklist.md"
BOOK_ERRORS = ROOT / "proofreading" / "book-errors.md"     # checked, and wrong in the book itself: not listed again


def code_parts(code):
    """'E 6-41-345' -> ('E', 6, '41345', False); decimals (daughters' lines) flagged."""
    m = re.match(r'^([A-Z])\s*(\d+)(?:-([\d.-]*))?$', code.strip())
    if not m:
        return None
    digits = (m.group(3) or "")
    return m.group(1), int(m.group(2)), re.sub(r'[^\d]', '', digits.split(".")[0]), "." in digits


def code_problem(child, parent):
    """Why a child's code can't be this parent's child's code, or ''."""
    c, p = code_parts(child), code_parts(parent)
    if not c or not p:
        return ""
    if c[0] != p[0]:
        return f"branch letter {c[0]} under a {p[0]} parent"
    if c[1] != p[1] + 1:
        return f"generation {c[1]} under a generation-{p[1]} parent"
    if p[3]:
        return ""                    # a daughter's line: the book numbers her children freely
    if c[1] <= 7:
        if c[2][:-1] != p[2]:
            return f"should extend the parent's number ({parent} → {parent}x)"
    elif c[2][:2] != p[2][:2]:
        return f"family number {c[2][:2]} under parent's {p[2][:2]}"
    return ""


TITLES = {"rev", "dr", "capt", "col", "gen", "judge", "maj", "lt", "mr", "mrs", "sgt", "jr", "sr", "stout"}


def name_words(name):
    """The words of a name that identify the person: titles dropped, alternatives in brackets included."""
    return {w for w in re.findall(r"[a-z]+", name.lower()) if w not in TITLES and len(w) > 1}


def one_digit_apart(a, b):
    a, b = str(a), str(b)
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1


def pdf(page):
    return page + PAGE_OFFSET if page else "?"


def main():
    book = read_epub(EPUB)
    items = defaultdict(list)    # section -> [(pdf page, row)]

    for p in book.people:
        who = f"{p.code} {p.name or '(no name)'}"
        # 1. names the OCR garbled or dropped
        if not p.name:
            items["Missing names"].append((pdf(p.page), f"{p.page}", p.code, "The heading (name and dates) is missing; the book prints one."))
        elif re.search(r'[\d#\[\]{}|]|^[a-z]', p.name) or len(p.name.split()) == 1:
            items["Garbled names"].append((pdf(p.page), f"{p.page}", who, "The name looks misread."))
        # 2. dates that can't be right
        b, d = p.born_year, p.died_year
        if b and d and d < b:
            items["Impossible dates"].append((pdf(p.page), f"{p.page}", who, f"Died ({d}) before born ({b})."))
        elif b and d and d - b > 105:
            items["Impossible dates"].append((pdf(p.page), f"{p.page}", who, f"Lived {d - b} years ({b}–{d})."))
        if b and b > 1951:
            items["Impossible dates"].append((pdf(p.page), f"{p.page}", who, f"Born {b}, after the book was published."))
        # 3. parent links
        parent = book.person(p.parent, p.file) if p.parent else None
        if p.parent and not parent:
            items["Parent codes that match no entry"].append((pdf(p.page), f"{p.page}", who, f"Parent {p.parent} has no entry."))
        if parent:
            prob = code_problem(p.code, parent.code)
            if prob:
                items["Codes that don't fit the parent's"].append((pdf(p.page), f"{p.page}", who, f"Parent {parent.code}: {prob}."))
            pb, pd = parent.born_year, parent.died_year
            if b and pb and b - pb < 13:
                items["Children born too early or too late"].append((pdf(p.page), f"{p.page}", who,
                    f"Born {b}, when the parent {parent.code} {parent.name} (born {pb}) was {b - pb}."))
            if b and pd and b > pd + 1:
                items["Children born too early or too late"].append((pdf(p.page), f"{p.page}", who,
                    f"Born {b}, after the parent {parent.code} {parent.name} died ({pd})."))
            # 4. the parent's list against the child's own entry
            listed = next((c for c in parent.children if canonical(c.code) == canonical(p.code)), None)
            if listed and p.name and code_parts(p.code):
                lg, cg = name_words(listed.given), name_words(p.name)
                if lg and cg and not (lg & cg) and not re.match(r'^(?:son|dau|\(?\w\.)', listed.given):
                    items["Names that differ between list and entry"].append((pdf(parent.page), f"{parent.page}", f"{p.code}",
                        f"Listed as \"{listed.given}\" under {parent.code}, but the entry (p. {p.page}) says \"{p.name}\"."))
                lb = listed.years[0]
                if lb and b and lb != b and one_digit_apart(lb, b):
                    items["Years that differ between list and entry"].append((pdf(parent.page), f"{parent.page}", f"{p.code} {p.name}",
                        f"Listed born {lb} under {parent.code}, but the entry (p. {p.page}) says {b}."))
        # 5. children listed out of birth order (a misread year), and children's codes that don't fit
        prev = None
        for c in p.children:
            cb = c.years[0]
            if prev and cb and prev[1] - cb > 15 and (one_digit_apart(cb, prev[1])):
                items["Children listed out of birth order"].append((pdf(p.page), f"{p.page}", who,
                    f"{c.given} ({cb}) is listed after {prev[0]} ({prev[1]}); one of the years may be misread."))
            if cb:
                prev = (c.given, cb)
            if c.code and not re.search(r'[-.]$', c.code):
                prob = code_problem(c.code, p.code)
                if prob and not book.person(c.code, p.file):
                    items["Codes that don't fit the parent's"].append((pdf(p.page), f"{p.page}", who,
                        f"Child {c.given} {c.code}: {prob}."))

    # 6. index page numbers: the name isn't on the linked page, but is on a page one digit away
    z = zipfile.ZipFile(EPUB)
    pages = {n: t.lower() for n, t in book.pages.items()}
    index_checked = index_suspect = 0
    # index entries checked against the scan and printed so: "Index: <entry>, p. <page>" in book-errors.md
    known_index = {(m.group(1), int(m.group(2))) for m in re.finditer(
        r'^\|[^|]*\|[^|]*\|\s*Index: (.+?), p\. (\d+)\s*\|', BOOK_ERRORS.read_text(encoding="utf-8"), re.M)} \
        if BOOK_ERRORS.exists() else set()
    for fn in ("OEBPS/ch30_index_general.xhtml", "OEBPS/ch31_index_stout.xhtml"):
        stout_index = "stout" in fn
        surname = ""
        for entry in re.findall(r'<p class="idx-entry"[^>]*>(.*?)</p>', z.read(fn).decode(), re.S):
            label = text(re.sub(r'<a [^>]*>.*?</a>', '', entry)).strip(" ,—–-")
            m_sur = re.match(r"^([A-Z][A-Za-z'’-]+),", label)
            if m_sur:
                surname = m_sur.group(1)
            m_given = re.match(r"^(?:[A-Z][A-Za-z'’-]+,\s*)?(?:\(cont\.\)\s*)?([A-Z][a-z]{2,})", label.lstrip("—–- "))
            # in the Stout index every page has "Stout": the given name is the useful test
            word = (m_given.group(1) if (stout_index or not m_sur) and m_given else surname).lower()
            if not word or len(word) < 3:
                continue
            # the index gives spellings together: "Sutphen (-in)" is Sutphen or Sutphin, "Munn(s)" Munn or Munns
            words = {word}
            m_var = re.match(r"^(?:Stout,\s*)?([A-Z][a-z]+)\s*\((-?)([a-z]+)\)", label)
            if m_var and m_var.group(1).lower() == word:
                suf = m_var.group(3)
                words.add(word[:-len(suf)] + suf if m_var.group(2) else word + suf)
            for pg in re.findall(r'href="ch\d+_[^"#]+\.xhtml#p(\d+)">(\d+)n?<', entry):
                linked, shown = int(pg[0]), int(pg[1])
                if linked != shown or shown not in pages:
                    continue           # a page with no anchor of its own (an illustration)
                index_checked += 1
                if any(w in pages[shown] for w in words):
                    continue
                if (html.unescape(label)[:40] or word.title(), shown) in known_index:
                    continue
                near = [q for q in pages if one_digit_apart(q, shown) and any(w in pages[q] for w in words)]
                # the scan cuts off the right-hand index column at the gutter: "40" may be 408 with its last digit lost
                longer = [q for q in range(shown * 10, shown * 10 + 10) if q in pages and any(w in pages[q] for w in words)]
                if len(near) == 1:
                    index_suspect += 1
                    q = near[0]
                    items["Index page numbers that may be misread"].append((pdf(shown), f"{shown}",
                        html.unescape(label)[:40] or word.title(), f"\"{word.title()}\" isn't on p. {shown} but is on p. {q} (PDF {pdf(q)}). "
                        f"Check the index (PDF {index_pdf_page(z, fn, entry)}) and p. {q}."))
                elif not near and len(longer) == 1:
                    index_suspect += 1
                    q = longer[0]
                    items["Index page numbers that may be cut off"].append((pdf(shown), f"{shown}",
                        html.unescape(label)[:40] or word.title(), f"\"{word.title()}\" isn't on p. {shown} but is on p. {q} (PDF {pdf(q)}). "
                        f"Check the index (PDF {index_pdf_page(z, fn, entry)}): is a last digit lost at the gutter?"))

    known = set(re.findall(r'^\|\s*\d+\s*\|\s*\d+\s*\|\s*([A-Z]+\s*[\d.-]+)', BOOK_ERRORS.read_text(encoding="utf-8"), re.M)) \
        if BOOK_ERRORS.exists() else set()
    for sec in items:
        items[sec] = [r for r in items[sec] if not any(r[2] == k or r[2].startswith(k + " ") for k in known)]
    write(items, len(book.people), index_checked, index_suspect)


def index_pdf_page(z, fn, entry):
    return "pp. 890–928" if "stout" in fn else "pp. 851–889"


ORDER = [
    "Missing names", "Garbled names", "Impossible dates", "Children born too early or too late",
    "Years that differ between list and entry", "Names that differ between list and entry",
    "Children listed out of birth order", "Codes that don't fit the parent's", "Parent codes that match no entry",
    "Index page numbers that may be misread", "Index page numbers that may be cut off",
]
WHY = {
    "Missing names": "The OCR dropped the person's heading. The build shows the name from the parent's list where it can; these are the ones it couldn't.",
    "Garbled names": "Digits, brackets or a single word where a full name belongs.",
    "Impossible dates": "Usually one misread digit in a year.",
    "Children born too early or too late": "A child born when the parent was under 13, or after the parent died. Usually a misread year in one of the two entries — or the wrong parent code.",
    "Years that differ between list and entry": "The parent's list of children and the child's own entry give birth years one digit apart: one of them is misread.",
    "Names that differ between list and entry": "The parent's list and the child's entry disagree about the first name: a misread name, or a misread code linking the wrong person.",
    "Children listed out of birth order": "The book lists children oldest first, so a year far out of order is probably misread.",
    "Codes that don't fit the parent's": "In generations 2–7 a child's number extends the parent's (E 5-12-7 → E 6-12-71); after that, the first two digits match. A code that breaks this is often misread.",
    "Parent codes that match no entry": "The ↑ Parent link goes nowhere: the parent's code or heading is misread, or the parent is outside this volume.",
    "Index page numbers that may be misread": "The name isn't on the page the index gives in this edition, but is on a page one digit away. Either the index number is misread, or the OCR dropped the line with the name (as with Henrietta's marriage to Oscar S. Hurley, p. 217) and the other page is a coincidence. Only these clear cases are listed.",
    "Index page numbers that may be cut off": "The name isn't on the page the index gives, but is on just one page that adds a digit to it (40 → 408). On the even index pages the scan's right-hand column runs into the gutter, and a number can lose its last digit. Lay the line beside a complete number in the same column: a cut number's digits sit where the first digits of a longer one go, and run into the shadow. If the number is complete as printed, list it in book-errors.md.",
}


def write(items, n_people, index_checked, index_suspect):
    OUT.parent.mkdir(exist_ok=True)
    total = sum(len(v) for v in items.values())
    out = ["# Proofreading worklist", "",
           f"Generated by `scripts/find_ocr_errors.py` from the current build: {total} items to check against the scan, "
           f"from {n_people:,} person cards and {index_checked:,} index page links. "
           "Most are an OCR misreading; some are the book's own mistakes, which should stay as printed.", "",
           "**How to use it.** Open `original/…scan.pdf` at the PDF page. If the scan shows the OCR got it wrong, add a "
           "correction to `scripts/build_epub.py` (see [docs/proofreading.md](../docs/proofreading.md)), rebuild, and "
           "re-run this script: the item disappears. If the book itself is wrong, list it in `proofreading/book-errors.md` "
           "so it isn't checked again.", "",
           "| Section | Items |", "|---|---|"]
    for sec in ORDER:
        if items.get(sec):
            out.append(f"| [{sec}](#{re.sub(r'[^a-z0-9 -]', '', sec.lower()).replace(' ', '-')}) | {len(items[sec])} |")
    for sec in ORDER:
        rows = items.get(sec)
        if not rows:
            continue
        out += ["", f"## {sec}", "", WHY[sec], "", "| PDF page | Book page | Who | What to check |", "|---|---|---|---|"]
        seen = set()
        for pdfp, bookp, who, what in sorted(rows, key=lambda r: (r[0] if isinstance(r[0], int) else 9999, r[2])):
            if (pdfp, who, what) in seen:
                continue
            seen.add((pdfp, who, what))
            out.append(f"| {pdfp} | {bookp} | {who.replace('|', '/')} | {what.replace('|', '/')} |")
    OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {total} items")
    for sec in ORDER:
        if items.get(sec):
            print(f"  {len(items[sec]):5}  {sec}")


if __name__ == "__main__":
    main()
