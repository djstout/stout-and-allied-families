# Stout & Allied Families — Reader's Edition

An EPUB3 edition of **Stout & Allied Families**, Volume One (1951), by Captain Herald F. Stout, United States
Navy. It's rebuilt from an AI OCR of the scanned book so it reads comfortably on a phone or an e-reader (Kindle
Colorsoft with KOReader, Apple Books, Moon+ Reader, ReadEra).

The finished book is **`build/Stout & Allied Families.epub`**. There's also a typeset PDF of it
(`build/Stout & Allied Families.pdf`, made by `scripts/build_pdf.py`; not kept in git) and a GEDCOM file.

## What the edition adds

- **A walkable family tree.** Every person has a card. Tap `↑ Parent` to go up a generation, a child's code
  (`E 6-12-712 →`) to go down, or any name in the card's **Line:** to jump to that ancestor.
- **An Index of People.** About 12,000 names, A to Z: everyone with a card, every child listed, and every spouse,
  each linking straight to the right card.
- **Live indexes.** Both indexes (General and Stout) have an A–Z bar, and each of their 16,451 page numbers jumps
  to that page of the original book. Each original page is marked `orig. p. 123` in the text.
- **Plain English.** The book's shorthand is written out: `★` Born, `✠` Died, `Δ` Buried, `m w` / `m h` Married,
  `dy` died young, `di` died in infancy, `(R)` Revolutionary War. ALL-CAPS names become normal headings.
- **Phone-friendly layout.** No wide tables, comfortable tap targets, and the reader's own font, day, sepia and dark
  modes are respected.
- **Print page numbers.** "Go to page" in Apple Books and KOReader uses the 1951 page numbers, and each page
  marker also gives the page of the scan (`orig. p. 24 · scan p. 58`).
- **A GEDCOM file** for genealogy programs: about 13,000 people and 6,000 families, each citing the book page
  (see [docs/gedcom.md](docs/gedcom.md)).
- **The illustrations** — 20 maps, photographs and coats of arms, upright, with captions — and a new cover.

## What's in the folder

```
Stout & Allied Families/
├── README.md                     this file
├── original/                     the book as received — never edited
│   ├── Stout & Allied Families, Vol. 1 (1951) - scan.pdf   the scanned book, 932 pages
│   └── Stout & Allied Families, Vol. 1 (1951) - OCR.md     the AI OCR of that scan, as it came out
├── artwork/
│   ├── cover.jpg                 the edition's cover
│   └── illustrations/            the 20 illustrations, named by book page (p503-…, p552-…)
├── scripts/
│   ├── build_epub.py             turns the OCR into the EPUB
│   ├── people.py                 reads the person cards back out as records
│   ├── reader_aids.py            ancestry lines and the Index of People
│   ├── export_gedcom.py          writes the GEDCOM file for genealogy programs
│   ├── build_pdf.py              typesets the EPUB as a 6 × 9 inch PDF (needs WeasyPrint)
│   ├── check_epub.py             checks the EPUB and counts known problems
│   └── find_ocr_errors.py        writes the proofreading worklist
├── proofreading/
│   ├── worklist.md               likely OCR errors to check against the scan
│   └── book-errors.md            mistakes in the book itself (kept as printed)
├── docs/
│   ├── how-the-build-works.md    the build, step by step, and how to change it
│   ├── the-books-notation.md     generation codes, symbols and page numbering
│   ├── checking-the-book.md      how to check a build, and the numbers to expect
│   ├── proofreading.md           checking the OCR against the scan, and recording fixes
│   ├── gedcom.md                 the GEDCOM export
│   └── known-issues.md           what's still imperfect, and why
└── build/
    ├── Stout & Allied Families.epub
    ├── Stout & Allied Families.ged
    └── Stout & Allied Families.pdf   (not in git: 23 MB; attached to the releases)
```

All the corrections live in `scripts/build_epub.py`. The files in `original/` stay exactly as they came, so the
edition can always be rebuilt from scratch and every change to the text can be traced.

## Building

Python 3 (tested with 3.15), nothing to install:

```sh
python3 scripts/build_epub.py     # about a second; writes build/Stout & Allied Families.epub
python3 scripts/check_epub.py     # should report 0 XML errors and 0 broken links
python3 scripts/export_gedcom.py  # the GEDCOM file
python3 scripts/build_pdf.py      # the PDF, about two minutes (brew install weasyprint)
python3 scripts/find_ocr_errors.py  # the proofreading worklist
epubcheck "build/Stout & Allied Families.epub"   # the official validator (brew install epubcheck)
```

## History

The folder is a git repository. The first commit is the edition as it was before the December 2026 clean-up.
The scanned PDF is listed in `.gitignore` because it's 60 MB and never changes, so keep a copy of it somewhere
else too.

## Copyright

Volume One (1951) was published without a copyright notice. The findings are in
[docs/known-issues.md](docs/known-issues.md#copyright). The
1970 second edition and the 1972 Volume Two are separate publications.

The scan comes from the Internet Archive (`stoutalliedfamil00stou`), digitized from the Allen County Public Library
Genealogy Center's copy.
