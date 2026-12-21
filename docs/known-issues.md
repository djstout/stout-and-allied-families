# Known issues

What the edition still gets wrong, and why. Most of it comes from the OCR, and only the printed page can settle
it. `proofreading/worklist.md` lists every case the build can detect, each with its PDF page. Working through it is
described in [proofreading.md](proofreading.md).

## Misread names, years and codes

The worklist started at 784 items and is now down to **185**, with 295 scan-verified OCR fixes in `PROOFREADING`
(`scripts/build_epub.py`) and 80 confirmed 1951 book print mistakes recorded in `proofreading/book-errors.md`:

- **0** missing names, **0** garbled names, **0** impossible dates, **0** children born too early or too late, **0**
  years or names differing between parent lists and entries, and **0** children out of birth order.
- **17** codes that don't fit the parent's (all printed that way in the 1951 book: cross-references or author
  numbering jumps).
- **15** parent codes that match no entry (compound/alias references such as `VIa and A` or `VIId (J 1)`, plus
  children whose parent's own code is a confirmed 1951 print typo like `E 6-56-16`, `J 6-13-611`, or `K 5-11-23`).
- **153** index page numbers whose name doesn't appear on that page (almost entirely off-by-one or misprinted page
  numbers in the 1951 indexes themselves).

## Names taken from the parent's list

When the OCR drops a person's heading, `reader_aids.py` can infer the card's name from the parent's list of children
plus the parent's surname (or the husband's for a daughter's line). After proofreading against the scan, **0 cards**
currently rely on inferred names and **0** are unnamed across all 2,623 person cards — every entry carries its printed
heading.

## Lines the OCR dropped or invented

The OCR occasionally dropped a line, a footnote, or even a full page (printed p. 659 / PDF 693) or invented stray
text. Cross-checking the indexes and an Apple Vision second-pass OCR against the scan caught and restored p. 659, 31
pages of dropped bottom footnotes, and dozens of dropped marriages, spouses and children, though rare unindexed
omissions could still exist.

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
