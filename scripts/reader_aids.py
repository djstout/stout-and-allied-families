"""Reader aids added after the chapters are rendered (called by build_epub.py):

- names for cards whose heading the OCR dropped, taken from the parent's children list
- an ancestry line on every card ("Line: Richard › John › Peter"), each name a link
- the Index of People: everyone with a card, every child listed in a card, and every spouse, A to Z
"""
import html
import re

from people import Person, add_card_anchors, canonical, read_chapters, text, years

FEMALE_LINE = re.compile(r'\.\d+$')   # "E 3-21.5": a daughter's line


def spouse_name(marriage_text):
    """'8/14/1804, Peter Clayton — at Freehold' -> 'Peter Clayton'; '' if it doesn't look like a name."""
    t = re.sub(r'^[\d/ca.?, ]*\d{4},?\s*', '', marriage_text)            # the marriage date
    t = re.split(r'\s+—\s+at\b|\s+\(|\s+\d{4}|\s+[—–-]\s*\d|\s+of\s|\s+\+|;|\s+(?:sep|div)\b', t)[0]
    t = t.strip(" ,.—–-")
    words = t.split()
    if not (1 <= len(words) <= 5) or not all(re.match(r"^(?:[A-Z][A-Za-z'’.-]*|de|van|von|der|la|le|du|\(.*\))$", w) for w in words):
        return ""
    return t


def child_surname(parent: Person):
    """A Stout's children carry the family name. A daughter's line (a decimal code) carries her husband's, if the
    book names exactly one."""
    if FEMALE_LINE.search(parent.code.strip()):
        names = [spouse_name(t) for role, t in parent.marriages if role != "w"]
        names = [n for n in names if n]
        return names[0].split()[-1] if len(names) == 1 else ""
    return parent.surname


def card_slice(xhtml, anchor):
    """(start, end) of a card's markup."""
    start = xhtml.find(f'<div class="person-card" id="{anchor}">')
    nxt = xhtml.find('<div class="person-card"', start + 10)
    return start, (nxt if nxt != -1 else len(xhtml))


def add_reader_aids(chapters):
    """chapters: {file: xhtml} for the genealogy chapters, in reading order. Returns (chapters, index entries,
    report) where index entries are (sort key, html) pairs for the Index of People."""
    chapters = {f: add_card_anchors(f, x) for f, x in chapters.items()}
    book = read_chapters(chapters)
    report = {"named_from_parent": 0, "still_unnamed": 0, "ancestry_lines": 0}

    # 1. names for headless cards, from the parent's list of children
    for p in book.people:
        if p.name:
            continue
        parent = book.person(p.parent, p.file)
        entry = next((c for c in (parent.children if parent else []) if canonical(c.code) == canonical(p.code)), None)
        if not (entry and entry.given and re.match(r'^[A-Z]', entry.given)):
            report["still_unnamed"] += 1
            continue
        sur = child_surname(parent)
        p.name = f"{entry.given} {sur}".strip()
        b, d = entry.years
        p.dates = f"{b or ''}–{d or ''}" if (b or d) else ""
        dates_html = f' <span class="life-dates">({html.escape(p.dates)})</span>' if p.dates else ""
        x = chapters[p.file]
        s, e = card_slice(x, p.anchor)
        meta_end = x.find("</div>", x.find('<div class="card-meta">', s)) + len("</div>")
        chapters[p.file] = (x[:meta_end] + f'\n<h2 class="person-name">{html.escape(p.name)}{dates_html}</h2>'
                            + x[meta_end:])
        report["named_from_parent"] += 1

    # 2. ancestry lines
    for p in book.people:
        chain, seen, cur = [], {canonical(p.code)}, book.person(p.parent, p.file)
        while cur and canonical(cur.code) not in seen and len(chain) < 15:
            chain.append(cur)
            seen.add(canonical(cur.code))
            cur = book.person(cur.parent, cur.file)
        if len(chain) < 2:     # the parent link alone already says it
            continue
        top_has_more = bool(chain[-1].parent) and not cur
        links = [f'<a class="tree-link" href="{a.href}">{html.escape(first_name(a))}</a>' for a in reversed(chain)]
        line = ("… › " if top_has_more else "") + " › ".join(links)
        x = chapters[p.file]
        s, e = card_slice(x, p.anchor)
        h_end = x.find("</h2>", s, e)
        at = h_end + len("</h2>") if h_end != -1 else x.find("</div>", x.find('<div class="card-meta">', s)) + len("</div>")
        chapters[p.file] = x[:at] + f'\n<p class="ancestry"><span class="field-label">Line:</span> {line}</p>' + x[at:]
        report["ancestry_lines"] += 1

    # 3. the Index of People
    entries = []
    def add(name, dates, note, href, code=""):
        name = re.sub(r'(?:\s+[\d?—–.-]+)+$', '', name).strip()     # stray years after a garbled heading
        words = re.sub(r',?\s+(?:Jr\.?|Sr\.?|II|III|IV)$', '', name).split()
        if not words or re.search(r'[\d#]', name):
            return            # not a usable name (the proofreading worklist lists these)
        sur, given = (words[-1], " ".join(words[:-1])) if len(words) > 1 else (words[0], "")
        shown = f"{sur}, {given}" if given else sur
        key = (sort_key(sur), sort_key(given), dates)
        extra = f" ({html.escape(dates)})" if dates else ""
        code_html = f' <span class="people-code">{html.escape(code)}</span>' if code else ""
        note_html = f' <span class="people-note">{html.escape(note)}</span>' if note else ""
        entries.append((key, f'<a href="{href}">{html.escape(shown)}{extra}</a>{code_html}{note_html}'))

    # children who have a card of their own, by parent, first name and birth year (to list them once)
    carded = {(canonical(p.parent), first_name(p), p.born_year) for p in book.people if p.name and p.parent}
    for p in book.people:
        if not p.name:
            continue
        add(p.name, p.dates, "", p.href, p.code)
        for role, t in p.marriages:
            sp = spouse_name(t)
            if sp and len(sp.split()) > 1:
                add(sp, "", f"{'wife' if role == 'w' else 'husband' if role == 'h' else 'spouse'} of {p.name}", p.href)
        sur = child_surname(p)
        for c in p.children:
            if c.code and book.person(c.code, p.file):
                continue        # has a card of their own, listed above
            given = c.given
            if (canonical(p.code), given.split()[0] if given else "", c.years[0]) in carded:
                continue        # the same child, whose card the list's code doesn't reach (a code cut short)
            if not given or not re.match(r'^[A-Z]', given) or given.lower() in ("son", "dau", "daughter"):
                continue
            b, d = c.years
            add(f"{given} {sur}".strip() if sur and not given.endswith(sur) else given,
                f"{b or ''}–{d or ''}" if (b or d) else "", f"child of {p.name}", p.href, c.code)
            for role, t in c.marriages:
                sp = spouse_name(t)
                if sp and len(sp.split()) > 1:
                    add(sp, "", f"{'wife' if role == 'w' else 'husband' if role == 'h' else 'spouse'} of {given} {sur}".strip(), p.href)
    entries.sort(key=lambda e: e[0])
    return chapters, entries, report


def first_name(p):
    words = [w for w in (p.name or "").split() if not re.match(r'^(?:Rev|Dr|Capt|Col|Gen|Judge|Maj|Lt|Mrs?)\.?$', w)]
    return words[0] if words else p.code


def sort_key(s):
    return re.sub(r'[^a-z ]', '', s.lower().replace("’", "'"))


def people_index_files(entries, page_wrapper, per_file=800):
    """Split the index by initial letter, and big letters (S is mostly Stouts) into files of about per_file
    entries, so e-readers stay quick. page_wrapper(title, body_html) -> xhtml. Returns [(file, title, xhtml)]."""
    by_letter = {}
    for key, h in entries:
        letter = (key[0][:1] or "?").upper()
        by_letter.setdefault(letter if letter.isalpha() else "#", []).append((key, h))
    letters = sorted(by_letter)

    def fname(L, n):
        base = "other" if L == "#" else L.lower()
        return f"ch32_people_{base}.xhtml" if n == 0 else f"ch32_people_{base}{n + 1}.xhtml"

    def label(key):
        sur, given = key[0], key[1]
        return (sur.title() + (", " + given.title() if given else ""))[:22]

    chunks = {L: [by_letter[L][i:i + per_file] for i in range(0, len(by_letter[L]), per_file)] for L in letters}
    bar = '<div class="az-bar">' + " ".join(f'<a href="{fname(L, 0)}">{L}</a>' for L in letters) + '</div>'
    files = []
    for L in letters:
        parts = chunks[L]
        sub = ""
        if len(parts) > 1:
            sub = '<div class="az-bar">' + " · ".join(
                f'<a href="{fname(L, n)}">{html.escape(label(part[0][0]))} – {html.escape(label(part[-1][0]))}</a>'
                for n, part in enumerate(parts)) + '</div>'
        for n, part in enumerate(parts):
            head = ""
            if not files:
                head = ('<div class="chapter-header"><h1>Index of People</h1><p class="chapter-subtitle">Everyone in '
                        'the family chapters — with a card of their own, listed as a child, or named as a spouse'
                        '</p></div>')
            heading = L if len(parts) == 1 else f"{L} ({label(part[0][0])} – {label(part[-1][0])})"
            body = (head + bar + sub + f'<p class="idx-letter-heading">{html.escape(heading)}</p>\n'
                    '<div class="idx-block">\n' + "\n".join(f'<p class="idx-entry">{h}</p>' for _, h in part)
                    + '\n</div>')
            files.append((fname(L, n), "Index of People" if not files else f"Index of People — {heading}",
                          page_wrapper("Index of People", body)))
    return files
