# The book's notation

What the codes, symbols and page numbers in the book and the OCR mean, and how the edition presents them.

## Generation codes

Every person has a code such as **E 6-41-345**. The book explains it in *Notes on Form of the Book*:

- **The letter** is the branch, named after its first ancestor in America. **E** is Richard Stout of New Jersey,
  the largest branch. The German lines use others (A, B, C, G, J, S and so on), and the European ancestry uses
  Roman numerals (`VIIc`).
- **The first number** is the generation: the immigrant is 1, his children 2, and so on.
- **The numbers after the dash** give birth order. E 6-41-345 is the fifth son of E 5-41-34, who is the fourth son
  of E 4-41-3, and so on back. From generation 8 onward only the first two digits are true sequence numbers. The
  rest are serial numbers, so people sharing the first part are a close family.
- **Daughters' lines** usually carry a decimal (E 3-21.5) and stop once their family is recorded. A woman who
  married a Stout takes her husband's number.

In the edition, the code is the badge at the top of each person card, and each card's anchor is built from the
code (`id-E6-41-345`). That's how `↑ Parent` links and the child codes find each other.

**Parent references.** A line like `#E 5-12-7` under a code is the parent's code ("#" = numeral of parent for
reference). The edition shows it as `↑ Parent: E 5-12-7`.

## Symbols and abbreviations

From the book's *Meaning of Symbols* page, with how the edition renders them:

| Book | Meaning | Edition |
|---|---|---|
| ★ | birth date and/or place | **Born:** |
| ✠ (also —YYYY after a name) | date and/or place of death | **Died:**, or "d. YYYY" |
| △ / Δ | burial place | **Buried:** |
| + | marriage place of record | "— at Place" |
| m | married (date) | **Married:** |
| w / h | wife / husband | the spouse's name after "Married" |
| c | children | the **Children** list |
| dy / di | died young / died in infancy | written out |
| kia | killed in action | written out |
| (R) | Revolutionary service | a "Revolutionary War" badge |
| (sep) / (div) | separated / divorced | kept as written |
| a / p / ca | after / prior / circa | kept as written (`ca1712`, `p1639`) |
| ? | contested but generally accepted | kept as written |
| ) | twins (a bracket joining two children) | dropped from the start of child lines |
| bpt | baptised | kept as written |
| r | resided | kept as written |

Someone married twice is printed as two `m` lines followed by the two spouses (`m` / `m` / `w First` / `w Second`).
The build pairs them in order.

## Page numbers

There are three numbering systems:

| | Example | Where it's used |
|---|---|---|
| **PDF page** | 47 | the scan PDF; the OCR marks each page `<!-- Page 47 -->` |
| **Printed page** | 13 | the number printed on the page; what the indexes refer to |
| **Book page in the edition** | `orig. p. 13` | marker in the text; index links land here |

The PDF page and the OCR's page marker are the same number. In the genealogy chapters,
**printed page = PDF page − 34** (`PAGE_OFFSET` in the build script). The front matter, introduction and
indexes have no printed page numbers used by the edition.

The illustration file names use the printed page they appear with (`p552-…` = PDF page 586). The two Hunterdon
County maps are in the introduction, before page 1, so they're named `intro-…`.

## The OCR file

`original/… - OCR.md` is the scan run through an AI OCR, unedited. Things to know when reading it:

- Each page starts with `<!-- Page N -->`, and pages are separated by `---`.
- Headings come out as `#`, `##`, `###`, but the level isn't reliable. The OCR guessed from type size.
- Many children lists and some whole entries came out as HTML `<table>`s, often split across rows or columns
  differently from the printed page.
- Images are `<img>` tags pointing at the OCR service's website. There are 52, numbered 0–51 in order of
  appearance. The build keeps 20 as illustrations (local copies in `artwork/illustrations/`). The rest are drop
  caps and ornaments, so the first letter they replace is restored in the text.
- Footnote numbers appear as `$ ^{95} $` (LaTeX-style superscripts).
- The page header ("RICHARD STOUT OF NEW JERSEY", "JOHANN JACOB STAUDT") repeats on many pages, sometimes with
  stray punctuation ("OF. NEW").
