# Proofreading against the scan

The OCR text has misreadings: years, names and codes. `scripts/find_ocr_errors.py` finds the likely ones by
checking the book against its own rules, and against two other readings of the scan. Then each item is checked
against the scan, and real mistakes are corrected in the build.

## 1. Make the worklist

```sh
python3 scripts/build_epub.py
python3 scripts/find_ocr_errors.py      # writes proofreading/worklist.md
```

What it checks:

| Section | The rule it relies on |
|---|---|
| Missing names | every entry has a heading; the OCR dropped some |
| Garbled names | names don't contain digits or brackets |
| Impossible dates | death after birth; under 106 years; born before 1951 |
| Children born too early or too late | a parent is at least 13 at a child's birth, and alive (or a year dead) |
| Years / names that differ between list and entry | a child's line in the parent's list matches the child's own entry |
| Children listed out of birth order | the book lists children oldest first |
| Codes that don't fit the parent's | in generations 2–7 a child's number extends the parent's (E 5-12-7 → E 6-12-71); later, the first two digits match |
| Parent codes that match no entry | every ↑ Parent should exist |
| Index page numbers that may be misread | an indexed name is on the page the index gives (under a surname heading, the first name near that surname) |
| Index page numbers that may be cut off | the same, where the name is on just one page that adds a digit (40 → 408) |
| Years and codes the scan reads differently | the scan's text layer and Apple Vision agree on a year or code one character from the edition's |
| Codes and dates the OCR may have dropped | every code and full date both readings have is somewhere on the edition's page |

The last two sections need the readings in `proofreading/readings/`, which are committed. To make them again, or for
pages added later:

```sh
python3 scripts/read_scan.py              # every page without a reading (about 10 s a page)
python3 scripts/read_scan.py 120 450-460  # these PDF pages again
```

`read_scan.py` needs poppler (`brew install poppler`) and, for the Vision reading, macOS with Xcode's command-line
tools; the helper `scripts/tools/vision_ocr.swift` is compiled on first use. The two readings make the same kind of
mistakes as any OCR, so an item where they agree is still only a place to look. Where the scan prints what the edition
has, list it in `proofreading/book-errors.md` as `Reading: <what the edition has>, p. <page>`; where the readings
have a code or date the edition rightly lacks, as `Reading: <what the readings have>, p. <page>`.

The worklist doesn't prove anything; it says where to look. Across proofreading passes so far, it has dropped from
784 items to none (503 scan-verified fixes in `PROOFREADING`, 101 dropped footnotes restored in `DROPPED_FOOTNOTES`,
and 245 confirmed 1951 book mistakes logged in `proofreading/book-errors.md`, which also lists 6 cut-off index
numbers that can't be settled).

## 2. Look at the scan

The worklist gives the **PDF page**. Open `original/Stout & Allied Families, Vol. 1 (1951) - scan.pdf` at that
page. Preview: ⌥⌘G and type the page number.

## 3. Record what you find

**If the OCR is wrong**, add a correction to `PROOFREADING` near the top of `scripts/build_epub.py`:

```python
PROOFREADING = [
    # (PDF page, OCR text, what the scan says)
    (511, "PERIE L. STOCKY 1011", "PERIE E. STOUT 1911—"),
    ...
]
```

The OCR text must appear exactly once in the OCR file; the build stops if it doesn't, so a correction can never
silently stop applying. Copy a few words around the mistake from the OCR file to make it unique. Write the
replacement the way the OCR would have written it correctly (ALL-CAPS headings in the earlier chapters or mixed-case
headings in the later German chapters, `—` dashes, `m` / `w` / `h` shorthand), so the build's rules handle it like
any other entry.

**If the OCR dropped a footnote** at the foot of a page, add its text to `DROPPED_FOOTNOTES` in the same file, under
the PDF page. The build puts it among the page's other footnotes in number order.

**If the book itself is wrong** (the scan prints the mistake), add it to `proofreading/book-errors.md`, and leave
the text as printed. An edition shouldn't silently rewrite its source. For an index number, write the entry as
`Index: <entry as the worklist names it>, p. <page>` in the "Index entries" table.

**Index numbers at the gutter.** On some index pages the scan cuts off the right-hand column, so the last digit of a
page number is missing or half there, and the OCR guessed it. When the name is on just one page with the visible
digits, correct the number to that page in `PROOFREADING`. The worklist lists these under "Index page numbers that
may be cut off" when the name is on just one page that adds a digit (40 → 408). It can't tell a cut number from a
complete one, so look at the scan: lay the line beside complete numbers in the same column. A cut number's digits sit
where the first digits of a longer number go and run into the shadow; a complete one ends at the margin. If it's
complete, the mistake is the book's: list it in book-errors.md. The cut-off columns (the right-hand column of the even
PDF pages 862–890) have also been checked entry by entry; on PDF 892–928 the column clears the gutter.

Then rebuild, run the checks, and make the worklist again. Fixed items disappear:

```sh
python3 scripts/build_epub.py && python3 scripts/check_epub.py && python3 scripts/find_ocr_errors.py
```

## Comparing lines side by side

`scripts/scan_lines.py` cuts lines out of a scan page at 300 dpi and stacks them, each at its place on the page,
under a faint grid. Name a word on each line, as the scan's text layer spells it:

```sh
python3 scripts/scan_lines.py 888 Lydia Lea Jane Katie --right 330 -o /tmp/lines.png
```

This is how to settle an index number at the gutter: set it against complete numbers in the same column (see
"Index numbers at the gutter" above). It needs poppler and Pillow (`pip install pillow`).

## Rendering pages from the command line

To look at many pages quickly, `pdftoppm` (from `brew install poppler`) renders single pages as images:

```sh
pdftoppm -f 511 -l 511 -r 110 -png "original/Stout & Allied Families, Vol. 1 (1951) - scan.pdf" /tmp/page
```
