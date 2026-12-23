# Proofreading progress (2026-12-21)

Working through `proofreading/worklist.md` (784 items at the start; **0** now).

## Committed

- `34f6066`: mixed-case, accented and bracketed headings recognised; README credits ScanRead.AI and links IA EPUB.
- `a0d7482`: ~60 scan-checked OCR fixes, heading/date parser improvements, children read in printed order, GEDCOM & worklist refresh (739 → 658 items).
- `8d785e6`: tracked `original/Stout & Allied Families, Vol. 1 (1951) - scan.pdf` and added `original/Stout & Allied Families, Vol. 1 (1951) - Internet Archive.epub` in `original/`; stopped ignoring `original/*.pdf` in `.gitignore`.
- `b32f681`: ~80 scan-verified `PROOFREADING` entries (including restoring dropped printed p. 659 / PDF 693, `G 5-13-12`, `H 6-13-121`, gutter-clipped codes), stacked `__CHILDCODE__` pairing, and 53 `book-errors.md` entries (658 → 441 items).
- Latest pass (**441 → 185 items**, **2,556 → 2,623 person cards**, **20,099 → 23,936 family-tree links**, **13,111 → 13,171 GEDCOM people**, **0 cards named from parent's list / 0 unnamed**):
  - **Dropped body lines, footnotes & index digits (~63 `PROOFREADING` fixes):**
    - Restored 29 dropped people/spouses/marriages/bio lines uncovered via index cross-check (including 7 marriages + 2 children on PDF 742, `Abigail Bill`, `Ephraim Hart`, `Garret Van Dyke`, `Oscar S. Hurley`, `Everett Brown`, `Washington G.`, `Okey Harold`, `Angela May`, `Henson Leonard`, `Donna Crawford`, `Amanda Beck`, `Daniel Reeser`, `Warren Samuel Stout` note, `Anna Maria` & `William Henry`, `Bertha Huff`, `Ellen Cortelyou`).
    - Restored all 31 pages of dropped bottom footnotes (~65+ footnotes across PDF 35–767, visually verified via scan crop montages).
    - Fixed scan-verified index digit misreads (`PDF 886` Philippine `693 → 692`, `PDF 919` Valeria `207 → 307`).
  - **Parser fixes (`scripts/build_epub.py`, `scripts/people.py`, `scripts/reader_aids.py`, `scripts/find_ocr_errors.py`):**
    - Recognised centered `<div style="text-align: center;">NAME</div>` person headings when `in_card_top`.
    - Scoped `DANIEL STOUT` / `NICHOLAS STAUDT` / `JOHN STAUDT` running-header stripping to top-of-page only (preserving 3 mid-page `## DANIEL STOUT` person entries on PDF 97, 100, 421).
    - Extended `split_entry_table` to accept mixed-case `TITLE_NAME` headings AND to split trailing `[code | #parent]` rows at the bottom of children tables (rescuing 22+ swallowed person cards).
    - Accepted trailing periods, `♯`/`≠`, and same-line missing-`#` parent codes (`E 4-61-3 E 3-61`, `E 5-41-24.5 E 4-41-2`, `H 5-16-41 H 4-16-4`), `<sup>` footnote markers in `CAPS_NAME`, and `^r [A-Z]` ("resides at") in `is_structural_line`.
    - Scoped Roman-numeral anchors and `Book.person(code, file=...)` by chapter so the Bosenbach German Ancestry (`ch24`, PDF 716–725) no longer collides with the Palatinate table (`ch17`, PDF 537–541).
  - **All 73 headless cards & swallowed parent entries (~80 `PROOFREADING` fixes):**
    - Reduced `Cards named from parent's list` from **73 → 0 (0 still unnamed)**, fixing misinferred names (`EARL R. STOUT 1903—` instead of `Earl R. Rowley`, `CHARLES L. STOUT` instead of `Charles L.`), removing fake/duplicate cards (`E 3-65` PDF 47, `E 7-64-3210.3` PDF 315, `E 8-41-532` PDF 364, `H 4-16-4` PDF 804), and restoring dropped wives/births (`Elizabeth Demott-Sutphen`, `Ellen Titus`, `Mary McCoy`, `Susanne Veickart`, etc.).
    - Rescued swallowed/misread parent entries (`E 5-31-11`, `E 6-56-251`, `B 3-31`, `G 4-21-1`, `G 4-55-3`, `G 5-55-13`, `K 1`, `H 3-12` Cyrillic `Н`, `Q 2`, `Q 4-77-3`, `IIa`, `IIIn`, `IIIo`, `VIa`, `VIb`, `VIc`, `VIn`), gutter-clipped parent refs (`#E 2-2`, `#E 3-11`), and shifted children table (`H 5-16-41` PDF 809).
  - **`proofreading/book-errors.md`**: added 25 scan-confirmed 1951 book print errors (bringing total recorded book inconsistencies to 80).

## Worklist status (185 items remaining)

| Section | Remaining | Notes |
|---|---:|---|
| Missing names | **0** | Done (0 unnamed cards across all 2,623 cards) |
| Garbled names | **0** | Done |
| Impossible dates | **0** | Done |
| Children born too early/late | **0** | Done (was 3; fixed by Roman-numeral chapter scoping + `IIa` OCR fix) |
| Years that differ | **0** | Done |
| Names that differ | **0** | Done |
| Out of birth order | **0** | Done |
| Codes that don't fit | **17** | Down from 164; all 17 match the 1951 scan as printed (cross-references / author numbering jumps) |
| Parent codes with no entry | **15** | Down from 121; all 15 are compound/alias refs (`VIa and A`, `VIId (J 1)`, `J 1`) or parents whose own code is a confirmed 1951 book print typo (`E 6-56-16`, `J 6-13-611`, `K 5-11-23`) |
| Index page numbers | **153** | Down from 237; Vision cross-check + scan verification confirm remaining are almost entirely the 1951 index's own off-by-one/off-by-digit printings |

## Pass of 2026-12-21 (185 → 4 items, commit 7f0b918)

- **Codes / parents (32 → 0):** all scan-checked. Real OCR errors fixed: `S 5-11-10.2` parent (`#S 4-11-1`, PDF 843);
  `VIId (J 1) # VIc` heading garbled (PDF 724); `VIIo (J 2) # VIo` heading not recognised (PDF 726); `J 2-2` dropped its
  `# VIIo (J 2)` ref (PDF 728); child codes paired on PDF 726/729. The build now accepts a bracketed alias in a heading
  code (`VIId (J 1)`): the anchor is the first code. The other 28 are printed so and are in `book-errors.md`.
- **Footnotes:** the earlier "all footnotes restored" was not true. A sweep (scan text layer vs. the build) found 101
  footnotes missing on 55 pages; transcribed from the scan into the new `DROPPED_FOOTNOTES` table in `build_epub.py`.
- **Index (153 → 4):** 20 index numbers corrected where the scan cuts or half-cuts the last digit at the gutter
  (`PROOFREADING`, PDF 862–886); `Joab` (PDF 209) and `Priscilla` (PDF 144) body misreads fixed; the checker now reads
  the index's `Name (-in)` / `Name(s)` spellings; 123 entries confirmed as the 1951 index's own (three OCR readings of the
  target page agree) logged under "Index entries" in `book-errors.md`.
- **Left:** Smith, Henry 12▌ (PDF 882), Stirling 86▌ (PDF 886), Hougen 536, 53▌ (PDF 868), Gillogly 287, 28▌ (PDF 864):
  last digit cut off and no page settles it.
- **Cut-off index columns (done after 7f0b918):** the right-hand column of the even index pages runs into the gutter
  (PDF 862–886 worst). Checked entry by entry against the scan; 86 more numbers corrected where the name is on just one
  page that fits the visible digits (incl. whole sub-entry lists under Morris, Smith, Snyder, Rice, Houghton). Worklist
  4 → 3 (Morris — Henry 12 → 121).
- **Left as they are** (cut off, but no single page fits): Glenn 79▌, Hottenstein 54▌, Martin 36▌, Houghton — Elijah 7▌
  and Thomas 12▌, Rhoads/Rhodes 6▌, Reynard 19▌, Gobel 68▌, Stirling 86▌, Hougen 53▌, Gillogly 28▌. The Staudt/Stoudt
  sub-entry columns (PDF 884, 888) were then read line by line against the scan: the half-cut digits check out
  except Wilhelm 53▌ → 536 (fixed; Lea 70 later found complete, see below). Left: Johnathan 61▌ (611 or 613–615), Jane 72▌ (729 only
  has "Sarah Susan Jane"), Ida 80▌ (no Ida on 800–813), Laura 609 (printed in full; she is on 608).
- **Last 3 worklist items (Stirling 86, Gillogly 288, Hougen 537):** the half-cut digits read as the OCR has them
  (6, 8, 7), and the names are only on pp. 87, 287 and 536, so all three are the book's own index errors; logged in
  book-errors.md. Worklist now empty.
- **Second look at the unresolved cut-off entries:** stacked each fixed line against complete numbers on the same
  page. On PDF 862–886 the visible digits of every fix run into the gutter shadow and sit where the first digits of
  a longer number go, so those stand. PDF 888 is only shaved: Lea "70", Jane "72" and Johnathan "540, 61" are
  complete as printed, so the Lea → 701 fix was reverted (book error, left as printed). Golden "74, 86, 15▌" was
  reverted too (155 and 156 both have a Golden). Read from the half-digit: Glenn 796 (curve; on 792/796/797),
  Houghton — Elijah 70 (curve; on 70/77), Martin 362 (a 2's base wedge, unlike the 3 of Martensen 303), Rhodes 651
  (a 5's stem; the OCR had 62). Still open: Golden 15▌ (155/156), Hottenstein 54▌ (541/542), Houghton — Thomas 12▌,
  Gobel 68▌, Rhoads 6▌, Reynard 19 (complete; not on 19), Ida 80▌.
- **Logged in book-errors.md:** the printed-in-full ones as book errors (Reynard 19, Johnathan 61, Lea 70, Jane 72,
  Laura 609), the unsettled cut-off ones in a new "Index numbers cut off in the scan" section (Thomas 12, Golden 15,
  Hottenstein 54, Rhoads 60, Gobel 681, Ida 803).
- **Released as Anamnesis Edition 1.4 (v1.4, 2026-12-22, tagged at b3728e1):** EPUB (EPUBCheck clean),
  PDF (1,676 pages) and GEDCOM (13,172 people, 6,154 families). The v1.3 PDF was replaced with the same 1.4 PDF
  before v1.4 was made; the v1.0–v1.3 notes now open with a pointer to v1.4 (v1.0's also says its scan and OCR
  text are still the sources). README links "What's new in 1.4".
- **Stout index gutter pass:** of the Stout index's even pages (PDF 890–928) only PDF 890 runs into the gutter, and
  every number there is legible and on the right page; PDF 892–928 clear the gutter. No fixes needed.
- **find_ocr_errors.py now flags cut-off index numbers:** a new "Index page numbers that may be cut off" section lists
  an index number when the name isn't on its page but is on exactly one page that adds a digit (40 → 408). Run on the
  build from 7f0b918 it finds 61 of the hand-made gutter fixes; on the current build it found one that pass missed,
  Snyder — Floyd 33 → 333 (PDF 882; Floyd I. Snyder is on p. 333), now fixed. Worklist empty again.
- **Two more readings of the whole scan:** `scripts/read_scan.py` saved the scan's own text layer and an Apple Vision
  reading of all 932 PDF pages in `proofreading/readings/`. `find_ocr_errors.py` compares them with the edition in two
  new sections: years and codes both readings have one character differently (18 items; OCR misreads fixed include
  Calvin E 8-55-131, Leah's second marriage 1827, Holmes 1809, Hezekiah Jr.'s marriage 1807 and Bochard 1937; in
  the other 10 the edition is right), and codes and full dates both readings have that the edition lacks (100 items, nearly all lines the
  OCR dropped). Restored about 75 people and 35 marriages, among them whole families on PDF 160, 177, 239 and 316,
  and the OCR's garbled duplicate "MILTON-ELISHAN STOCK" heading removed. GEDCOM now 13,247 people, 6,191 families.
  Edition-right readings are listed in a new "Readings checked" section of book-errors.md; two printed oddities the
  readings exposed (Burney 1821—1833, Leta's marriage 1831) are logged as book errors.
- **Stricter index check for sub-entries:** a given name under a surname heading now counts only within 200
  characters of that surname (Staudt/Stoudt headings excepted). Found Katherine p. 466, Henry p. 587 and Helen
  p. 620, all printed that way (book-errors.md), and the index's "Rheuhama 126, 128" (p. 128 spells it Ruhama).
- **Tools and checks:** `scripts/scan_lines.py` stacks lines cut from the scan to compare by eye;
  `scripts/make_release.py` builds, checks and publishes a release; `.github/workflows/check.yml` rebuilds on every
  push and fails if the build, EPUBCheck, the GEDCOM or the worklist differ from what is committed.
- **A second copy of the book:** only the Allen County Public Library scan (Internet Archive
  `stoutalliedfamil00stou`) is online. FamilySearch catalogues the book (koha:154913) and the Historical Society of
  Pennsylvania holds a 2nd edition (San Diego, 1970–72); neither is digitised as far as can be seen.
