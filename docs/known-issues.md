# Known issues

What the edition still gets wrong, and why. Most of it comes from the OCR, and only the printed page can settle
it. `proofreading/worklist.md` lists every case the build can detect, each with its PDF page. Working through it is
described in [proofreading.md](proofreading.md).

## Misread names, years and codes

The worklist has about 780 items: about 100 missing names, about 160 codes that don't fit the parent's, about 120
parent codes with no entry, about 230 doubtful index numbers, and others. These are leads, not confirmed errors.
In a sample of eight checked against the scan, five were OCR errors, one was the book's own mistake, and two
needed more context. The confirmed ones are fixed in `PROOFREADING` in `scripts/build_epub.py`.

## Names taken from the parent's list

When the OCR dropped a person's heading, the build names the card from the parent's list of children, plus the
parent's surname, or the husband's for a daughter's line (about 170 cards). The printed heading may give more,
such as a middle name or a death year. The rest, about 100, still have no name and are in the worklist.

## Lines the OCR dropped or invented

Occasionally the OCR left out a line (Henrietta Stout's marriage to Oscar S. Hurley, p. 217) or invented one ("John
Reed Ives 1976", p. 87). Nothing can detect these reliably. The index check catches some dropped names, because the
index says a name is on a page where the text no longer has it.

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
1978–79 renewals for Herald F. Stout's 1951 *Stout and Allied Families*. This indicates the 1951 Volume One is in the
US public domain (Herald F. Stout's later 1970 second edition and 1972 Volume Two would need separate verification if
ever incorporated; not formal legal advice).
