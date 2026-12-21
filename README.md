# Stout & Allied Families — Reader's Edition

A modernized, responsive EPUB3 edition of **Stout and Allied Families** (Volume One, 1951) by **Captain Herald F. Stout, United States Navy**, rebuilt from high-resolution AI OCR for comfortable reading on both **Kindle Colorsoft (KOReader)** and **mobile phones (Apple Books / KOReader / Moon+ / ReadEra)**.

## Features
- **Interactive Family Tree:** Tap any `↑ Parent` or `Child →` generation code inside a person card to walk up and down the lineage.
- **Clickable Table of Contents & Indexes:** In-book Contents page, KOReader/EPUB3 TOC drawer, A–Z jump bars, and 16,400+ live clickable index links mapped directly to original printed pages `p. 1`–`p. 813`.
- **Plain-English Entries:** Decodes 1951 genealogy shorthand (`★` → *Born*, `✠` → *Died*, `Δ` → *Buried*, `m w`/`m h` → *Married*, `dy`/`di` → *died young / in infancy*, `(R)` → *Revolutionary War* badge) and converts ALL-CAPS names to Title Case.
- **Responsive Phone & Kindle Layout:** Table-free reflowable person cards, touch-friendly link spacing, auto-hyphenation, native Day / Sepia / Dark-mode support, and zero hardcoded body font overrides.
- **Restored Illustrations & Custom Cover:** 20 historical maps, family photographs, and coats of arms bundled offline (with sideways scans rotated right-side-up), plus a custom archival navy-and-gold hardcover.

## Project Layout
```
Stout & Allied Families/
├── README.md
├── source/
│   ├── stoutalliedfamil00stou.md   # Raw AI OCR source
│   ├── cover.jpg                   # Custom archival navy & gold cover
│   └── images/                     # 20 restored upright maps, photos & arms
├── scripts/
│   └── build_epub.py               # Zero-dependency Python 3 EPUB3 builder
└── build/
    └── Stout and Allied Families.epub
```

## Building
Requires only Python 3 (standard library):

```sh
python3 scripts/build_epub.py
```

The compiled EPUB3 is written to `build/Stout and Allied Families.epub`.
