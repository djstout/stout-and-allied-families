#!/usr/bin/env python3
"""Export the family as GEDCOM 5.5.1, for genealogy programs (Ancestry, FamilySearch, MyHeritage, Gramps, …).

    python3 scripts/export_gedcom.py      # reads the built EPUB, writes build/Stout & Allied Families.ged

What goes in, from each person card (see scripts/people.py):
- the person, with name, the book's code (REFN), sex, birth, death and burial (date and place where the book gives
  them), the card's text as a note, and a citation of the book page and PDF page
- each marriage as a family, with date and place
- the children: linked to their own record if they have a card, otherwise a record of their own from the list

Sex comes from the book's w (wife) / h (husband) where a marriage says; otherwise from the book's numbering, where
daughters' codes are decimals (E 3-21.5) and sons' are whole numbers. When a person married more than once the book
doesn't say which marriage each child came from, so the children go in a family with that parent alone.
The text comes from an OCR: treat the file as a finding aid, and check facts against the scan.
"""
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from people import canonical, read_epub, split_place, years  # noqa: E402
from reader_aids import child_surname, spouse_name  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EPUB = ROOT / "build" / "Stout & Allied Families.epub"
OUT = ROOT / "build" / "Stout & Allied Families.ged"

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
GED_MONTH = ["", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def ged_date(s):
    """'16 January 1870' / '8/14/1804' / 'ca1712' / 'before 1750' / '1870' -> a GEDCOM date, or ''."""
    s = (s or "").strip()
    pre = ""
    if re.match(r'^(?:ca\.?|c\.|abt\.?|about)\s*', s, re.I):
        pre, s = "ABT ", re.sub(r'^(?:ca\.?|c\.|abt\.?|about)\s*', '', s, flags=re.I)
    elif re.match(r'^(?:before|p)\s*\d', s, re.I):
        pre, s = "BEF ", re.sub(r'^(?:before|p)\s*', '', s, flags=re.I)
    elif re.match(r'^(?:after|a)\s*\d', s, re.I):
        pre, s = "AFT ", re.sub(r'^(?:after|a)\s*', '', s, flags=re.I)
    m = re.match(r'^(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?\s+(\d{4})', s)
    if m and m.group(2).lower() in MONTHS:
        return f"{pre}{int(m.group(1))} {GED_MONTH[MONTHS[m.group(2).lower()]]} {m.group(3)}"
    m = re.match(r'^([A-Za-z]{3})[a-z]*\.?\s+(\d{4})', s)
    if m and m.group(1).lower() in MONTHS:
        return f"{pre}{GED_MONTH[MONTHS[m.group(1).lower()]]} {m.group(2)}"
    m = re.match(r'^(\d{1,2})/(\d{1,2})/(\d{4})', s)           # the book writes month/day/year
    if m and 1 <= int(m.group(1)) <= 12 and 1 <= int(m.group(2)) <= 31:
        return f"{pre}{int(m.group(2))} {GED_MONTH[int(m.group(1))]} {m.group(3)}"
    m = re.match(r'^(?:\d{1,2}/,?\s*/)?(\d{4})\??', s)
    if m and 1500 < int(m.group(1)) < 1960:
        return f"{pre}{m.group(1)}"
    return ""


def life_events(dates):
    """'1747–1837', 'd. 1729', 'c. 1712–', '1699–before 1750' -> (birth date, death date)."""
    d = (dates or "").replace("—", "–")
    if d.startswith("d."):
        return "", ged_date(d[2:])
    if "–" in d:
        b, e = d.split("–", 1)
        return ged_date(b), ged_date(e)
    return ged_date(d), ""


def sex_of(code, marriages):
    roles = {r for r, _ in marriages if r}
    if roles == {"w"}:
        return "M"        # he married a wife
    if roles == {"h"}:
        return "F"
    m = re.match(r'^[A-Z]\s*(\d+)-[\d.-]+$', (code or "").strip())
    if m and int(m.group(1)) >= 2 and not code.strip().endswith((".", "-")):
        return "F" if re.search(r'\.\d+$', code.strip()) else "M"
    return "U"


class Gedcom:
    def __init__(self):
        self.lines, self.n_indi, self.n_fam = [], 0, 0

    def add(self, *lines):
        self.lines.extend(lines)

    def text(self, level, tag, value):
        """A long value as one line plus CONC continuations (GEDCOM 5.5.1 lines are at most 255 characters)."""
        value = re.sub(r'\s+', ' ', value or "").strip()
        if not value:
            return
        def split(v):
            # break mid-word: a space at either side of a CONC break can be lost by the importing program
            cut = min(200, len(v))
            while 0 < cut < len(v) and (v[cut - 1] == " " or v[cut] == " "):
                cut -= 1
            return (v[:cut], v[cut:]) if cut > 0 else (v[:200], v[200:])
        first, rest = split(value)
        self.add(f"{level} {tag} {first}")
        while rest:
            part, rest = split(rest)
            self.add(f"{level + 1} CONC {part}")

    def indi_id(self):
        self.n_indi += 1
        return f"@I{self.n_indi}@"

    def fam_id(self):
        self.n_fam += 1
        return f"@F{self.n_fam}@"


def clean_words(s):
    """Name words without OCR debris: footnote numbers ("Stout209"), years, stray marks ("®", "[", "#E")."""
    out = []
    for w in re.sub(r'[/@®™*†✗✠★Δ\[\]{}]', ' ', s or "").split():
        if w.startswith("#") or re.fullmatch(r'[\d.,;:—–-]+', w):
            continue
        w = re.sub(r'(?<=[A-Za-z])\d+$', '', w).strip(",;:")
        if w:
            out.append(w)
    return out


def is_name(words):
    """At least one real word of two or more letters ("W", "(—)" and codes aren't names)."""
    return any(re.fullmatch(r"\(?[A-Z][A-Za-z'’.-]+\)?", w) and len(w.strip("().")) >= 2 for w in words)


def name_line(given, surname):
    g, s_ = clean_words(given), clean_words(surname)
    if not s_ and len(g) > 1 and not g[-1].startswith("("):
        s_ = [g.pop()]                          # "Haplan Stovet 1798": the surname was taken from the year
    return f"{' '.join(g)} /{' '.join(s_)}/".strip()


def gen_of(code):
    m = re.match(r'^[A-Z]\s*(\d+)-', (code or "").strip())
    return int(m.group(1)) if m else None


def main():
    book = read_epub(EPUB)
    g = Gedcom()
    now = datetime.datetime.now(datetime.timezone.utc)
    g.add("0 HEAD", "1 SOUR StoutAlliedFamiliesAnamnesisEdition", "2 NAME Stout & Allied Families, Anamnesis Edition",
          f"1 DATE {now.day} {GED_MONTH[now.month]} {now.year}", "1 GEDC", "2 VERS 5.5.1", "2 FORM LINEAGE-LINKED",
          "1 CHAR UTF-8", "1 LANG English")
    g.text(1, "NOTE", "Exported from the Anamnesis Edition of Stout & Allied Families, Volume One (1951), by Herald F. "
           "Stout. The text comes from an AI OCR of the scan and contains misreadings: check facts against the book "
           "(the citations give the book page and the PDF page of the scan).")

    records = []          # INDI and FAM lines, written after we know every id
    indi = {}             # canonical code -> id, for people with cards
    fams = []             # (id, husband id, wife id, children ids, marriage text, place)
    people_lines = {}     # id -> list of lines

    def cite(lines, level, page, extra=""):
        if page:
            lines.append(f"{level} SOUR @S1@")
            lines.append(f"{level + 1} PAGE p. {page} (PDF page {page + 34}){extra}")

    def event(lines, tag, date, place, page):
        if not (date or place):
            return
        lines.append(f"1 {tag}")
        if date:
            lines.append(f"2 DATE {date}")
        if place:
            lines.append(f"2 PLAC {place}")

    # 1. everyone with a card. A person whose entry the OCR split into two cards (same code, same first name) is
    #    one record; cards with the same code but different names are different people with a misread code.
    by_key = {}
    cards_by_code = {}         # canonical code -> [(id, card)]
    for p in book.people:
        key = (canonical(p.code), (p.given or "").split(" ")[0].lower())
        if p.code and key in by_key:
            i = by_key[key]
            records.append((i, p))
            cards_by_code.setdefault(canonical(p.code), []).append((i, p))
            people_lines[i].append(f"1 NOTE The book continues this entry on p. {p.page}." if p.page else "1 NOTE The book continues this entry.")
            continue
        i = g.indi_id()
        by_key[key] = i
        indi.setdefault(canonical(p.code), i)
        cards_by_code.setdefault(canonical(p.code), []).append((i, p))
        lines = [f"0 {i} INDI"]
        if p.name and is_name(clean_words(p.given)):
            lines.append(f"1 NAME {name_line(p.given, p.surname)}")
        else:
            lines.append(f"1 NAME /{' '.join(clean_words(p.surname)) or 'Stout'}/")
        lines.append(f"1 SEX {sex_of(p.code, p.marriages)}")
        lines += [f"1 REFN {p.code}", "2 TYPE Stout & Allied Families code"]
        bdate, ddate = life_events(p.dates)
        born_date, born_place = split_place(p.born) if p.born else ("", "")
        died_date, died_place = split_place(p.died) if p.died else ("", "")
        _, buried_place = split_place(p.buried) if p.buried else ("", "")
        event(lines, "BIRT", ged_date(born_date) or bdate, born_place, p.page)
        event(lines, "DEAT", ged_date(died_date) or ddate, died_place, p.page)
        event(lines, "BURI", "", buried_place, p.page)
        if p.revolutionary:
            lines += ["1 EVEN Revolutionary War service", "2 TYPE Military"]
        people_lines[i] = lines
        records.append((i, p))

    def child_record(given, surname, dates, marriages, code, parent):
        i = g.indi_id()
        lines = [f"0 {i} INDI", f"1 NAME {name_line(given, surname)}", f"1 SEX {sex_of(code, marriages)}"]
        if code:
            lines += [f"1 REFN {code}", "2 TYPE Stout & Allied Families code"]
        b, d = dates
        if b:
            lines += ["1 BIRT", f"2 DATE {b}"]
        if d:
            lines += ["1 DEAT", f"2 DATE {d}"]
        lines_note = f"Listed as a child of {parent.name or parent.code} ({parent.code})."
        people_lines[i] = lines + [f"1 NOTE {lines_note}"]
        cite(people_lines[i], 1, parent.page)
        return i

    def spouse_record(text_, role, page):
        """The spouse in a marriage line; their sex is the opposite of the role's person."""
        words = clean_words(spouse_name(text_) or "")
        if not is_name(words):
            return None
        nm = " ".join(words)
        i = g.indi_id()
        lines = [f"0 {i} INDI", f"1 NAME {name_line(' '.join(words[:-1]), words[-1]) if len(words) > 1 else name_line(nm, '')}",
                 f"1 SEX {'F' if role == 'w' else 'M' if role == 'h' else 'U'}"]
        b, d = years(re.sub(r'^[\d/ca.?, ]*\d{4},?\s*', '', text_))     # their own years, after the marriage date
        if b:
            lines += ["1 BIRT", f"2 DATE {b}"]
        if d:
            lines += ["1 DEAT", f"2 DATE {d}"]
        people_lines[i] = lines
        cite(people_lines[i], 1, page)
        return i

    def marriage_family(person_id, person_sex, role, text_, extra_place, page, children=()):
        spouse = spouse_record(text_, role, page)
        if not spouse and not children:
            return None            # nobody to put in it: the marriage text stays in the person's note
        f = g.fam_id()
        lines = [f"0 {f} FAM"]
        me_husband = role == "w" or (role == "" and person_sex == "M")
        if me_husband:
            lines.append(f"1 HUSB {person_id}")
            if spouse:
                lines.append(f"1 WIFE {spouse}")
        else:
            lines.append(f"1 WIFE {person_id}")
            if spouse:
                lines.append(f"1 HUSB {spouse}")
        for c in children:
            lines.append(f"1 CHIL {c}")
        date = ged_date(text_)
        place = ""
        m_at = re.search(r'—\s*at\s+([^()]+?)\s*(?:\(|$)', text_)
        if m_at:
            place = m_at.group(1).strip(" ,;")
            if re.search(r'(?:\b[A-Z]|\b(?:co|Twp|Pa|Va|Del|Ky|Ind|Ill|Md|Tenn|Mich|Wis|Mo|Kans|Neb|Cal|Calif|Tex|Okla|Ore|Wash|Minn|Ala|Miss|Ark|Fla|Ga|Conn|Mass))$', place):
                place += "."          # "Marion co., Ind" -> "Marion co., Ind."
        elif extra_place:
            place = split_place(extra_place)[1]
        lines.append("1 MARR" if (date or place) else "1 MARR Y")
        if date:
            lines.append(f"2 DATE {date}")
        if place:
            lines.append(f"2 PLAC {place}")
        cite(lines, 2, page)
        fams.append((f, lines, person_id, spouse, list(children)))
        return f

    # 2. families: marriages and children
    claimed = set()            # card people already placed as someone's child: each has one set of parents

    def card_child(code, parent_codes, parent_gen):
        """The card a listed child's code points to, if it's really this parent's child. A misread code can point
        to someone else's card: then the child gets a record of their own from the list."""
        for cid, q in cards_by_code.get(canonical(code), []):
            # the card names another parent who has an entry of their own: a misread code in this list
            if q.parent and canonical(q.parent) not in parent_codes and canonical(q.parent) in cards_by_code:
                continue
            gq = gen_of(q.code)
            if parent_gen and gq and gq != parent_gen + 1:
                continue
            return cid
        return None

    groups = {}
    for i, p in records:
        groups.setdefault(i, []).append(p)
    for i, cards in groups.items():
        p = cards[0]
        codes = {canonical(c.code) for c in cards}
        marriages, seen_m = [], set()
        for c in cards:
            for n, (role, t) in enumerate(c.marriages):
                if t not in seen_m:
                    seen_m.add(t)
                    marriages.append((role, t, c.married_at[n] if n < len(c.married_at) else "", c.page))
        sex = sex_of(p.code, [(r, t) for r, t, _, _ in marriages])
        kids = []

        def add_kid(k):
            if k not in kids:
                kids.append(k)
        for card in cards:
            sur = child_surname(card)
            for c in card.children:
                cid = card_child(c.code, codes, gen_of(p.code)) if c.code else None
                if cid:
                    if cid not in claimed and cid != i:
                        claimed.add(cid)
                        add_kid(cid)
                    continue
                if not c.given or not is_name(clean_words(c.given)):
                    continue
                b, d = c.years
                status = (c.status or "").lower()
                cid = child_record(c.given, sur, (ged_date(str(b)) if b else "", ged_date(str(d)) if d else ""),
                                   c.marriages, c.code, card)
                if "died young" in status or "died in infancy" in status:
                    people_lines[cid] += ["1 DEAT Y", f"2 NOTE {c.status}"]
                add_kid(cid)
                for role, t in c.marriages:
                    marriage_family(cid, sex_of(c.code, c.marriages), role, t, "", card.page)
        # children whose card names this person as parent but who aren't in the list
        for j, q in records:
            gq, gp = gen_of(q.code), gen_of(p.code)
            if (q.parent and canonical(q.parent) in codes and j not in claimed and j != i
                    and not (gq and gp and gq != gp + 1)):
                claimed.add(j)
                add_kid(j)
        if len(marriages) == 1:
            role, t, at, page = marriages[0]
            if marriage_family(i, sex, role, t, at, page, kids) is None and kids:
                marriages = []         # fall through to a one-parent family
        else:
            for role, t, at, page in marriages:
                marriage_family(i, sex, role, t, at, page)
        if kids and len(marriages) != 1:
            f = g.fam_id()
            lines = [f"0 {f} FAM", f"1 {'WIFE' if sex == 'F' else 'HUSB'} {i}"] + [f"1 CHIL {k}" for k in kids]
            lines.append("1 NOTE The book doesn't say which marriage these children came from." if marriages else
                         "1 NOTE The book doesn't name the other parent.")
            fams.append((f, lines, i, None, kids))

    # 3. card text and citations
    for i, p in records:
        lines = people_lines[i]
        note = " ".join(x for x in [f"Married: {'; '.join(t for _, t in p.marriages)}." if p.marriages else "", p.bio] if x)
        if note:
            tmp = Gedcom()
            tmp.text(1, "NOTE", note)
            lines += tmp.lines
        cite(lines, 1, p.page, f", entry {p.code}")

    # family links on the people
    famc, fams_of = {}, {}
    for f, lines, a, b, kids in fams:
        for x in (a, b):
            if x:
                fams_of.setdefault(x, []).append(f)
        for k in kids:
            famc.setdefault(k, []).append(f)
    for i, lines in people_lines.items():
        g.add(*lines)
        for f in famc.get(i, []):
            g.add(f"1 FAMC {f}")
        for f in fams_of.get(i, []):
            g.add(f"1 FAMS {f}")
    for f, lines, *_ in fams:
        g.add(*lines)
    g.add("0 @S1@ SOUR", "1 AUTH Herald F. Stout", "1 TITL Stout & Allied Families, Volume One",
          "1 PUBL Dover, Ohio: The Eagle Press, 1951",
          "1 NOTE Scan: Internet Archive, stoutalliedfamil00stou (Allen County Public Library Genealogy Center).",
          "0 TRLR")

    problems = validate(g.lines)
    OUT.write_text("\n".join(g.lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {g.n_indi:,} people, {g.n_fam:,} families, {len(g.lines):,} lines")
    sexes = {s: sum(1 for l in g.lines if l == f"1 SEX {s}") for s in "MFU"}
    print(f"  sex: {sexes['M']:,} male, {sexes['F']:,} female, {sexes['U']:,} unknown")
    print(f"  births with a date: {sum(1 for k, l in enumerate(g.lines) if l == '1 BIRT' and g.lines[k + 1].startswith('2 DATE')):,}, "
          f"with a place: {sum(1 for l in g.lines if l.startswith('2 PLAC')):,} places in all")
    if problems:
        print("  PROBLEMS:", *problems[:10], sep="\n    ")
        sys.exit(1)


def validate(lines):
    """Levels step by at most one, every pointer is defined, lines fit GEDCOM's 255 characters."""
    problems, defined, used, prev = [], set(), set(), -1
    for n, l in enumerate(lines, 1):
        m = re.match(r'^(\d+) (?:(@[^@]+@) )?(\S+)(?: (.*))?$', l)
        if not m:
            problems.append(f"line {n}: malformed: {l[:60]}")
            continue
        level = int(m.group(1))
        if level > prev + 1:
            problems.append(f"line {n}: level jumps from {prev} to {level}")
        prev = level
        if m.group(2):
            defined.add(m.group(2))
        if m.group(4) and re.fullmatch(r'@[^@]+@', m.group(4)):
            used.add(m.group(4))
        if len(l) > 255:
            problems.append(f"line {n}: {len(l)} characters")
    problems += [f"undefined pointer {p}" for p in sorted(used - defined)]
    return problems


if __name__ == "__main__":
    main()
