# How the build works

`scripts/build_epub.py` reads `original/Stout & Allied Families, Vol. 1 (1951) - OCR.md` (the AI OCR of the scan,
made with ScanRead.AI) and the files in
`artwork/`, and writes `build/Stout & Allied Families.epub`. It uses only the Python standard library and runs in
about a second. It never modifies its inputs.

The notation it decodes is described in [the-books-notation.md](the-books-notation.md).

## The files

| File | What it does |
|---|---|
| `scripts/build_epub.py` | the build: OCR text in, EPUB out |
| `scripts/people.py` | reads the person cards back out of the rendered chapters, as records |
| `scripts/reader_aids.py` | names for headless cards, ancestry lines, the Index of People (called by the build) |
| `scripts/check_epub.py` | checks a built EPUB (see [checking-the-book.md](checking-the-book.md)) |
| `scripts/find_ocr_errors.py` | the proofreading worklist (see [proofreading.md](proofreading.md)) |
| `scripts/export_gedcom.py` | the GEDCOM file (see [gedcom.md](gedcom.md)) |
| `scripts/build_pdf.py` | the PDF: joins the EPUB's chapters into one document, keeps the links working inside it, and typesets it with WeasyPrint at 6 × 9 inches, with running heads, page numbers, a contents page with page numbers, and the indexes in two columns |

## The steps

0. **Proofreading corrections.** Each entry in `PROOFREADING` replaces one exact piece of OCR text with what the
   scan says. Then lines the OCR repeated (identical to the line before) are dropped.

1. **Images → placeholders.** Each of the 52 `<img>` tags becomes `__IMG_00__` … `__IMG_51__`, numbered in
   order. The build stops if there aren't exactly 52, because the numbering would shift. `ILLUSTRATIONS` at the top
   of the script lists the 20 kept, with their caption, file and, if the book prints one under the picture, that
   caption too. The others are removed. Text the OCR read off the pictures themselves (map labels, the names on the
   coats of arms, printed captions) is listed in `PICTURE_TEXT` by PDF page and taken out of the running text.

   Each picture is drawn with its captions as one SVG graphic, so a reader never splits the picture across pages or
   leaves its caption on the next one, and the graphic scales to fit the screen. A picture printed in the middle of
   a family entry goes after the entry (or before the next section heading), so the entry stays whole; a sentence
   it cut in two ("1926 Graduate (BSc) US" | picture | "Naval Academy") is joined again. In the prose chapters a
   picture that lands mid-paragraph goes after the paragraph.

2. **Targeted corrections.** A short list of fixes for specific OCR mistakes: drop-cap words the OCR split ("HIS
   BOOK" → "This book"), the dedication, a few garbled dates, and chapter title pages. Search for
   `Drop caps & targeted OCR corrections`.

3. **Pages → chapters.** The text is split at the `<!-- Page N -->` markers. `chapter_specs` maps PDF pages to the
   31 chapter files, and gives each one a mode:
   - `prose`: the introductory chapters. Paragraphs and tables stay much as printed.
   - `genealogy`: the family chapters, rendered as person cards.
   - `index`: the two indexes, rendered as entries with page links.

4. **Line clean-up** (`preprocess_chapter_lines`), for each chapter:
   - Running page headers are dropped (`RUNNING_HEADER_PATTERNS`).
   - Lines the OCR broke mid-sentence are joined back up. `is_structural_line` decides which lines must stay on
     their own: codes, headings, marriages, child lines, and so on.
   - Every way the OCR wrote a person's code (`E 2-3`, `## E 2-4 #E 1`, a one-row table, and others) becomes one
     `__ENTRY_HDR__|code|parent` marker.
   - Marriage marks are joined to their spouses, in order (`m` / `m` / `w A` / `w B` → `m w A`, `m w B`). A spouse
     line with no `m` before it is treated as a marriage too.
   - Each original page gets a `__ORIG_PAGE__|n` marker, which becomes the `orig. p. n` anchor.

   - **Entry or child code?** (`mark_child_codes`) A code with no `#parent` and no name after it is usually a
     child's code from a children table the OCR broke into lines. It's marked `__CHILDCODE__` and joins the child
     named on the line before. The exception is a code of the same generation as the card it's in: that's the next
     entry, whose heading the OCR dropped. Its parent is then worked out from the code (E 5-62-33 → E 4-62-3).

5. **Anchors.** Before rendering anything, every code in every chapter is registered in `gen_id_href`. This
   includes entries hidden inside tables (`split_entry_table`), so a link from any chapter can reach any person.
   If a code appears twice, the first one wins.

6. **Rendering** (`render_chapter`). In genealogy chapters:
   - Each `__ENTRY_HDR__` opens a **person card**: code badge, `↑ Parent` link, then the name heading. If the book
     prints a code twice (a small box, then the heading), the second replaces the empty card the first opened.
   - `m …` lines become **Married:** lines (`format_marriage_and_maybe_bio`).
   - Children come from tables (`render_children_card`) or from lines of their own (`CHILD_LINE_PAT`). Runs of them
     are gathered into one **Children** list. A child's code becomes a link if that child has an entry. A code the
     OCR cut short (`E 4-52-`) is shown but not linked, so it can't point at the wrong person.
   - A table holding whole entries (code row, NAME row, marriages, notes, children) is split back into entries by
     `split_entry_table`.
   - Other lines become paragraphs, with the symbols written out (`format_bio_paragraph`).

   In the indexes (`render_index_table`), the OCR'd table columns are read top to bottom, as printed. A cell holding
   only page numbers is joined to the name beside it or above it. Then every page number becomes a link to its
   `orig. p.` anchor (`linkify_page_numbers`). A page with no anchor of its own (a full-page illustration) links to
   the next page that has one.

7. **Reader aids** (`reader_aids.py`). The rendered chapters are read back into person records (`people.py`), then:
   - a card with no heading is named from its parent's list of children;
   - each card gets a **Line:** of its ancestors, each one a link;
   - the **Index of People** is generated: everyone with a card, every child in a list, and every spouse. It's
     split into files of about 800 entries, so e-readers stay quick.

   The book's `w` (wife) and `h` (husband) are kept as `spouse-wife` / `spouse-husband` classes in the HTML. Readers
   don't show them, but the records, and the GEDCOM export, use them.

8. **Packaging.** Each `orig. p.` marker is a print page break (`epub:type="pagebreak"`), and `nav.xhtml` lists
   them as a page list, so "go to page" in readers uses the 1951 page numbers. The package metadata includes
   accessibility information (`schema:accessMode`, features, hazards, summary). The cover, title page, contents, the
   symbol guide, the stylesheet, `nav.xhtml`, `toc.ncx` and
   `content.opf` are generated, and everything is zipped with `mimetype` first and uncompressed, as EPUB requires.

## Making changes

Always rebuild and run the checker afterwards (see [checking-the-book.md](checking-the-book.md)):

```sh
python3 scripts/build_epub.py && python3 scripts/check_epub.py
```

**Fix an OCR mistake in the text.** Add a `raw = raw.replace("wrong", "right")` line to the targeted corrections
in step 2. Make the "wrong" text long enough to be unique. Don't edit the file in `original/`.

**Fix a mistake that happens in many places.** Find the rule responsible in the steps above, and change the rule
rather than adding dozens of one-off replacements. Then compare the full text before and after (see the checking
doc) to make sure nothing else changed.

**Change or add an illustration.**
1. Put the image in `artwork/illustrations/`, named `p<printed page>-<short-description>.jpg`.
2. Edit its entry in `ILLUSTRATIONS`. The number is the image's position among the OCR's 52 `<img>` tags.
3. If the OCR turned words on the picture into text, list those lines under the PDF page in `PICTURE_TEXT`. A line
   the page has twice is listed twice.

**Move a chapter boundary or rename a chapter.** Edit `chapter_specs`. The page lists are PDF page numbers.

**Change the look.** The stylesheet is generated inside the script; search for `Responsive Stylesheet`. Keep fonts
unset on `body`, so the reader's font choice wins, and test both light and dark modes.
