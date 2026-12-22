# Known issues

What the edition still gets wrong, and why. Most of it comes from the OCR, and only the printed page can settle
it. `proofreading/worklist.md` lists every case the build can detect, each with its PDF page. Working through it is
described in [proofreading.md](proofreading.md).

## Misread names, years and codes

The worklist started at 784 items and is now down to **none**: 503 scan-verified OCR fixes in `PROOFREADING`
(`scripts/build_epub.py`), 101 dropped footnotes restored in `DROPPED_FOOTNOTES`, and 245 confirmed 1951 book
mistakes recorded in `proofreading/book-errors.md` (110 in entries and codes, 135 in the index), which the edition
keeps as printed. The checks cover missing and garbled names, impossible dates, children born too early or too late,
lists that disagree with entries, codes that don't fit, index page numbers, and every code and full date the scan's
two other readings agree on.

## Names taken from the parent's list

When the OCR drops a person's heading, `reader_aids.py` can infer the card's name from the parent's list of children
plus the parent's surname (or the husband's for a daughter's line). After proofreading against the scan, **0 cards**
currently rely on inferred names and **0** are unnamed across all 2,628 person cards — every entry carries its printed
heading.

## Lines the OCR dropped or invented

The OCR occasionally dropped a line, a footnote, or even a full page (printed p. 659 / PDF 693) or invented stray
text. Cross-checking the indexes and an Apple Vision second-pass OCR against the scan caught and restored p. 659, 31
pages of dropped bottom footnotes, and dozens of dropped marriages, spouses and children. Comparing the edition with
two other readings of the scan (its text layer and Apple Vision, `scripts/read_scan.py`) then found about 100 more:
every code or full date both readings have that the edition didn't, which restored about 75 people and 35
marriages. A dropped line with no code or date, such as a note, could still be missing.

## Repeated lines

The OCR sometimes repeated a line. The build drops a line that exactly repeats the one before it (about 150). In
the two cases checked against the scan, the book prints the line once. Two consecutive children with the same
name and dates would also be merged, but that's very unlikely in this book.

## Child codes cut short

Some child codes lost their last digits (`E 4-52-`). They're shown as printed but not linked, because a guess could
link to the wrong person.

## People outside this volume

Some `↑ Parent` codes refer to people who aren't in Volume One. Those stay as plain text, and appear in the
worklist with the misread ones.

## Single misreadings noticed so far

- "2 Stephen" (PDF 87) and "2 Susannah" (PDF 38): the "2" is printed in the book. It may be a mark (possibly "?",
  contested) rather than OCR noise.

## Copyright

Checked 20 Dec 2026: Volume One (1951) has no copyright notice in the scanned front matter (PDF pp. 5–9; Internet
Archive metadata also notes `No copyright page`), and searches of both the US Copyright Office Public Records System
(`publicrecords.copyright.gov`) and the Stanford Copyright Renewal Database returned zero original registrations or
1978–79 renewals for Herald F. Stout's 1951 *Stout & Allied Families*. This indicates the 1951 Volume One is in the
US public domain (Herald F. Stout's later 1970 second edition and 1972 Volume Two would need separate verification if
ever incorporated; not formal legal advice).
