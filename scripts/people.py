"""Read the people out of the edition's rendered chapters.

The build renders each person as a card (see docs/how-the-build-works.md). This module turns those cards back into
records, for the people index and ancestry lines (build_epub.py), the proofreading worklist (find_ocr_errors.py)
and the GEDCOM export (export_gedcom.py).

    from people import read_epub, read_chapters
    book = read_epub("build/Stout & Allied Families.epub")
    for p in book.people: print(p.code, p.name, p.born_year, p.page)
"""
import html
import re
import zipfile
from dataclasses import dataclass, field

PAGE_OFFSET = 34   # PDF page = printed page + 34

# A place in the book ends with a state or country ("Hopewell, N. J.", "Harrison co., W. Va.", "Germany")
STATES = [
    "N. J.", "N. Y.", "N. C.", "S. C.", "W. Va.", "N. H.", "R. I.", "D. C.", "N. M.", "N. Dak.", "S. Dak.",
    "Va.", "Pa.", "Del.", "Md.", "Ky.", "Tenn.", "Ohio", "O.", "Ind.", "Ill.", "Mich.", "Wis.", "Iowa", "Ia.", "Mo.",
    "Kans.", "Kan.", "Kansas", "Neb.", "Nebr.", "Nebraska", "Cal.", "Calif.", "California", "Ore.", "Oregon", "Wash.",
    "Tex.", "Texas", "Okla.", "Oklahoma", "Colo.", "Colorado", "Utah", "Idaho", "Mont.", "Montana", "Wyo.", "Nev.",
    "Ariz.", "Arizona", "Minn.", "Minnesota", "Ala.", "Alabama", "Miss.", "Mississippi", "La.", "Louisiana", "Ark.",
    "Arkansas", "Fla.", "Florida", "Ga.", "Georgia", "Conn.", "Mass.", "Vt.", "Me.", "Maine",
    "New Jersey", "New York", "North Carolina", "South Carolina", "West Virginia", "Virginia", "Pennsylvania",
    "Delaware", "Maryland", "Kentucky", "Tennessee", "Indiana", "Illinois", "Michigan", "Wisconsin", "Missouri",
    "Washington, D. C.", "Long Island", "Staten Island", "New York City", "Philadelphia", "NYC",
    "England", "Germany", "Holland", "Ireland", "Scotland", "Wales", "France", "Switzerland", "Canada", "Ont.",
    "Ontario", "Bavaria", "Palatinate",
]
STATE_PAT = re.compile(r'(?<![A-Za-z])(?:' + "|".join(re.escape(x) for x in sorted(STATES, key=len, reverse=True)) + r')(?![A-Za-z])')
MONTHS = r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?'
DATE_PAT = re.compile(rf'^(?:(?:abt\.?|ca\.?|c\.)\s*)?(?:\d{{1,2}}\s+{MONTHS}\s+\d{{4}}|{MONTHS}\s+\d{{4}}|\d{{1,2}}/\d{{1,2}}/\d{{4}}|\d{{4}})')


def text(s):
    """Plain text of an HTML fragment (footnote numbers dropped)."""
    s = re.sub(r'<sup>.*?</sup>', '', s)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def years(s):
    """(born, died) from "(1747–1837)", "(d. 1729)", "1766–1844", "ca1712–", "—1795"."""
    s = s.replace("—", "–")
    born = died = None
    m = re.search(r'(?:ca\.?\s*|c\.\s*)?(\d{4})\s*–\s*(?:(?:before|after|p|a)\s*)?(\d{4})?', s)
    if m:
        born = int(m.group(1))
        died = int(m.group(2)) if m.group(2) else None
    m_d = re.search(r'(?:\bd\.\s*|–\s*)(\d{4})', s)
    if died is None and m_d and (born is None or int(m_d.group(1)) != born):
        died = int(m_d.group(1))
    return born, died


def split_place(s):
    """'7 April 1770 at Middletown, N. J. Pvt in …' -> ('7 April 1770', 'Middletown, N. J.').
    The book runs the place straight into the biography, so the place ends at the first state or country it names.
    Without one, only a short place standing alone counts ("Freehold."); otherwise the place is left out."""
    s = s.strip()
    date = ""
    m = DATE_PAT.match(s)
    if m:
        date = m.group(0)
        s = s[m.end():]
    s = re.sub(r'^[\s,;.]*(?:(?:at|in|near)\s+)?', '', s)
    st = STATE_PAT.search(s[:90])
    if st:
        place = s[:st.end()]
        # the place starts after the last full stop that ends a sentence, not an abbreviation ("co.", "N.")
        if re.search(r'\d{4}|\b(?:Removed|Lived|Moved|Settled|Served|Married)\b', place):
            return date, ""
    else:
        m_alone = re.match(r'^([A-Z][A-Za-z\'’ .,-]{2,40}?)\.?\s*$', s)
        if not m_alone:
            return date, ""
        place = m_alone.group(1)
    # start after the last sentence before it ("Had family. Miller, Versailles, Ky." -> "Miller, Versailles, Ky.")
    for m_end in reversed(list(re.finditer(r'(?<=[a-z]{3})\.\s+(?=[A-Z])', place))):
        place = place[m_end.end():]
        break
    if " at " in place:                       # "In service with Co. K, 71st OVI, at Nashville, Tenn."
        place = place.rsplit(" at ", 1)[1]
    place = place.strip(" ,;")
    if re.search(r'\b(?:co|Twp)$', place):
        place += "."
    if not re.match(r"^[A-Z]", place) or re.search(r':|\bLib\b|\bp \d', place):
        return date, ""
    return date, place


@dataclass
class Child:
    name: str                      # as listed: "John 1766–1844"
    code: str = ""                 # "E 6-12-712", or "" if none given
    status: str = ""               # "died young", "unmarried", …
    marriages: list = field(default_factory=list)   # [(role, text)], role "w" (he married a wife), "h", or ""

    @property
    def given(self):
        name = re.sub(r'^[^A-Za-z(]+', '', self.name)     # a printed mark before the name ("2 Stephen", ") Twin")
        return re.sub(r'\s+(?:(?:c\.|ca\.?)\s*)?\d{4}.*$|\s+[—–-]\s*\d{4}.*$|\s+d\.\s*\d{4}.*$|\s+bpt.*$', '', name).strip()

    @property
    def years(self):
        return years(self.name)


@dataclass
class Person:
    file: str                      # "ch12_richard_gen5.xhtml"
    anchor: str                    # "id-E5-12-71" (every card has one; see add_card_anchors)
    code: str                      # "E 5-12-71"
    parent: str = ""               # "E 4-12-7"
    name: str = ""                 # "John Stout"
    dates: str = ""                # "1747–1837"
    revolutionary: bool = False
    page: int = 0                  # printed page the card starts on (0 if unknown)
    marriages: list = field(default_factory=list)   # [(role, text)]: role "w" = his wife, "h" = her husband
    married_at: list = field(default_factory=list)
    born: str = ""                 # the text after Born:, as in the book (place and biography run together)
    died: str = ""
    buried: str = ""
    bio: str = ""                  # all the card's paragraphs, as plain text
    children: list = field(default_factory=list)    # [Child]

    @property
    def href(self):
        return f"{self.file}#{self.anchor}"

    @property
    def born_year(self):
        return years(self.dates)[0]

    @property
    def died_year(self):
        return years(self.dates)[1]

    @property
    def surname(self):
        words = [w for w in re.sub(r',?\s+(?:Jr\.?|Sr\.?|II|III|IV)$', '', self.name).split() if w]
        return words[-1].strip(",") if len(words) > 1 else ""

    @property
    def given(self):
        n = re.sub(r',?\s+(?:Jr\.?|Sr\.?|II|III|IV)$', '', self.name).split()
        return " ".join(n[:-1]) if len(n) > 1 else (n[0] if n else "")

    @property
    def pdf_page(self):
        return self.page + PAGE_OFFSET if self.page else 0


@dataclass
class Book:
    people: list
    by_code: dict      # canonical code -> Person (the first card with that code)
    pages: dict        # printed page -> plain text of that page in the edition
    by_file_code: dict = field(default_factory=dict)   # (file, canonical code) -> Person

    def person(self, code, file=None):
        cid = canonical(code)
        if file and (file, cid) in self.by_file_code:
            return self.by_file_code[(file, cid)]
        return self.by_code.get(cid)


def canonical(code):
    """'E 5-12-71' and 'E5-12-71.' -> 'E5-12-71'; 'VIId (J 1)' -> 'VIId' (the bracketed second number is an alias)."""
    return re.sub(r'\s+', '', re.sub(r'\s*\([A-Z]\s*\d+\)\s*$', '', code or "")).rstrip(".-")


CARD_SPLIT = re.compile(r'<div class="person-card"( id="[^"]*")?>')


def add_card_anchors(fname, xhtml):
    """Give every person card an id; cards whose code was already used get 'card-<file>-<n>'."""
    n = 0
    def one(m):
        nonlocal n
        if m.group(1):
            return m.group(0)
        n += 1
        return f'<div class="person-card" id="card-{fname.split(".")[0]}-{n}">'
    return CARD_SPLIT.sub(one, xhtml)


def read_chapters(chapters):
    """chapters: {file name: xhtml} for the genealogy chapters, in reading order. Cards must have ids."""
    people, pages = [], {}
    for fname, xhtml in chapters.items():
        body = xhtml.split("<body>", 1)[-1]
        # page text, for the index check
        marks = list(re.finditer(r'<p id="p(\d+)" class="orig-page"[^>]*>', body))
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
            pages[int(m.group(1))] = pages.get(int(m.group(1)), "") + " " + text(body[m.end():end])
        # a picture can sit after the entry it was printed in: its caption belongs to the page it's printed on
        for f in re.finditer(r'<div class="figure" data-page="(\d+)">(.*?)</svg></div>', body, re.S):
            pages[int(f.group(1))] = pages.get(int(f.group(1)), "") + " " + text(f.group(2))
        starts = [m for m in CARD_SPLIT.finditer(body)]
        for i, m in enumerate(starts):
            end = starts[i + 1].start() if i + 1 < len(starts) else len(body)
            chunk = body[m.start():end]
            before = [pm for pm in marks if pm.start() < m.start()]
            # the card starts on the page of the last page marker before it (or the first one, early in a chapter)
            page = int(before[-1].group(1)) if before else (int(marks[0].group(1)) if marks else 0)
            people.append(parse_card(fname, chunk, page))
    by_code, by_file_code = {}, {}
    for p in people:
        cid = canonical(p.code)
        by_code.setdefault(cid, p)
        by_file_code.setdefault((p.file, cid), p)
    return Book(people, by_code, pages, by_file_code)


def read_epub(path):
    z = zipfile.ZipFile(path)
    chapters = {n.split("/")[-1]: z.read(n).decode("utf-8") for n in z.namelist()
                if re.search(r'/ch\d+_.*\.xhtml$', n) and 'class="person-card"' in z.read(n).decode("utf-8")}
    return read_chapters(chapters)


def parse_card(fname, chunk, page):
    anchor = re.match(r'<div class="person-card" id="([^"]+)"', chunk)
    p = Person(file=fname, anchor=anchor.group(1) if anchor else "", code="", page=page)
    m = re.search(r'<span class="gen-badge">(.*?)</span>', chunk)
    p.code = text(m.group(1)) if m else ""
    m = re.search(r'↑ Parent: ([^<]*)<', chunk)
    p.parent = m.group(1).strip() if m else ""
    m = re.search(r'<h2 class="person-name">(.*?)</h2>', chunk, re.S)
    if m:
        h = m.group(1)
        d = re.search(r'<span class="life-dates">\((.*?)\)</span>', h)
        p.dates = html.unescape(d.group(1)) if d else ""
        p.revolutionary = 'rev-badge' in h
        p.name = text(re.sub(r'<span class="(?:life-dates|rev-badge)">.*?</span>', '', h))

    # the card's own paragraphs (not the children list)
    own = re.sub(r'<div class="children-box">.*?</div>', '', chunk, flags=re.S)
    for cls, body in re.findall(r'<p class="(marriage[^"]*)">(.*?)</p>', own, re.S):
        role = "w" if "spouse-wife" in cls else "h" if "spouse-husband" in cls else ""
        p.marriages.append((role, text(re.sub(r'<span class="field-label">Married:?</span>', '', body))))
    paras = re.findall(r'<p class="(?:bio|footnote)">(.*?)</p>', own, re.S)
    p.bio = " ".join(text(x) for x in paras)
    for para in paras:
        parts = re.split(r'<span class="field-label">([^<]*?):?</span>', para)
        for label, val in zip(parts[1::2], parts[2::2]):
            val = text(val)
            if label == "Born" and not p.born:
                p.born = val
            elif label == "Died" and not p.died:
                p.died = val
            elif label == "Buried" and not p.buried:
                p.buried = val
            elif label == "Married at":
                p.married_at.append(val)

    # children lists and lone "Child:" lines, in the order the card prints them
    for box, single in re.findall(r'<div class="children-box">(.*?)</div>|<p class="single-child"><span class="field-label">Child:</span>(.*?)</p>',
                                  chunk, re.S):
        if single:
            code = re.search(r'<a class="tree-link"[^>]*>([^<]*?)\s*→?</a>|<span class="child-ref-plain">([^<]*)</span>', single)
            t = text(re.sub(r'<span class="child-ref-(?:wrap|plain)">.*?</span>(?:</span>)?', '', single, flags=re.S))
            st = re.search(r'\((died young|died in infancy|unmarried|killed in action)\)', t)
            p.children.append(Child(re.sub(r'\s*\((?:died young|died in infancy|unmarried|killed in action)\)', '', t),
                                    (code.group(1) or code.group(2) or "").replace("→", "").strip() if code else "",
                                    st.group(1) if st else ""))
            continue
        for cls, li in re.findall(r'<li class="([^"]*)">(.*?)</li>', box, re.S):
            if cls == "child-item":
                nm = re.search(r'<span class="child-name">(.*?)</span>', li, re.S)
                code = re.search(r'<a class="tree-link"[^>]*>([^<]*?)\s*→?</a>|<span class="child-ref-plain">([^<]*)</span>', li)
                st = re.search(r'<span class="child-status">\s*(?:—\s*)?\(?([^<)]*)\)?</span>', li)
                p.children.append(Child(text(nm.group(1)) if nm else "",
                                        (code.group(1) or code.group(2) or "").replace("→", "").strip() if code else "",
                                        st.group(1).strip() if st else ""))
            elif cls.startswith("child-spouse-item") and p.children:
                role = "w" if "spouse-wife" in cls else "h" if "spouse-husband" in cls else ""
                p.children[-1].marriages.append((role, re.sub(r'^Married\s*', '', text(li))))
    return p
