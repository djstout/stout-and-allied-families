# The GEDCOM export

`build/Stout & Allied Families.ged` is the family in GEDCOM 5.5.1, the format genealogy programs import (Ancestry,
FamilySearch, MyHeritage, Gramps, RootsMagic, Family Tree Maker, …).

```sh
python3 scripts/build_epub.py       # the export reads the built EPUB
python3 scripts/export_gedcom.py    # writes build/Stout & Allied Families.ged
```

## What's in it

13,247 people and 6,191 families (6,821 births with a date, 2,781 places):

- **Everyone with a card**, with:
  - their name and the book's code (as `REFN`, so you can find them in the book);
  - their sex, and birth, death and burial dates and places, where the book gives them;
  - a Revolutionary War event if marked `(R)`;
  - the card's text as a note;
  - a citation: *Stout & Allied Families*, page and PDF page.
- **Every child listed** in a card who has no card of their own, with their years and their own marriages.
- **Every spouse** the book names, with their years where given.
- **Families** for each marriage, with the date and place.

## How it decides things

- **Sex.** It comes from the book's `w` (wife) / `h` (husband) where a marriage line gives it. Otherwise it follows
  the book's numbering: daughters' codes are decimals (E 3-21.5), sons' are whole numbers. 1,058 people stay unknown
  (6,364 male, 5,751 female).
- **Which marriage the children belong to.** When a person married once, the children go in that family. When they
  married more than once, the book doesn't say, so the children go in a family with that parent alone, with a note.
- **Surnames.** Children of a Stout take the family name. Children of a daughter's line take her husband's surname
  when the book names exactly one husband.
- **Dates** are converted from the book's forms: `8/14/1804` (month/day/year) → `14 AUG 1804`, `ca1712` →
  `ABT 1712`, `p1750` → `BEF 1750`.
- **Places.** The book runs the place straight into the biography, so the export takes the place up to the first
  state or country ("Hopewell, N. J."). When it can't tell where the place ends, it leaves the place out; the full
  text is still in the note.

- **Misread codes.** A code in a children's list can be misread so it points to somebody else's entry. A child is
  linked to the entry with that code only if the entry is one generation down and doesn't name a different parent
  who has an entry of their own; otherwise the child gets a record of their own from the list. Each person is a
  child in one family at most.
- **Entries split across two cards** (same code, same first name) are one person.
- **Names** lose OCR debris: footnote numbers stuck to them ("Stout209"), years, stray marks. A spouse line without
  a readable name makes no spouse and no empty family; the marriage stays in the note.

## Use it carefully

The text comes from an AI OCR, so the file carries its misreadings (see
[known-issues.md](known-issues.md) and `proofreading/worklist.md`). Treat it as a finding aid: check a fact
against the scan, using the page in each citation, before relying on it. Don't merge it into a shared tree, such as
FamilySearch's, without checking.

## Checking the file

The export checks its own structure: levels nest properly, every `@pointer@` is defined, and no line is over 255
characters. It stops if anything's wrong. For an independent check, the `python-gedcom` library reads it in strict
mode:

```sh
python3 -m venv /tmp/gedenv && /tmp/gedenv/bin/pip install python-gedcom
/tmp/gedenv/bin/python -c "from gedcom.parser import Parser; p = Parser(); p.parse_file('build/Stout & Allied Families.ged', strict=True); print(len(p.get_root_child_elements()), 'records')"
```
