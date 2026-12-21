# Known issues

These are the problems the build doesn't fix, mostly because only the printed page can settle them. To resolve
one, look up the page in the scan PDF (PDF page = printed page + 34) and add a targeted correction (see
[how-the-build-works.md](how-the-build-works.md#making-changes)).

## 25 people whose two codes disagree

For some people, the small box above the entry gives one code and the heading another. For example, the box says
E 9-52-065 and the heading says E 8-52-035. Either could be the typo, in the book or in the OCR. The link goes to the
box's code, so it lands on an empty card directly above the person. List them with
`python3 scripts/check_epub.py --show empty_cards`.

## 145 parent links that go nowhere

About 6% of the `↑ Parent` codes (145 of 2,390) don't match any entry. Either the parent's heading is garbled in
the OCR, or the parent is outside this volume. The most-referenced missing ones are E 8-41-214 and E 7-41-2143.
They're shown as plain text.

## Child codes the OCR cut short

Some child codes lost their last digits (`E 4-52-`, `E 4-52-5.`). They're shown as printed but not linked,
because a guess could link to the wrong person.

## Single misreadings

- **"2 Stephen"** (child of John Stout, E 5-12-71, PDF page 87): the "2" is probably a misread "?" (contested) or a
  stray mark.
- **Names with OCR noise**, such as "[Ohnathan Stout" for Johnathan, or "Eionah (Helena)".

## Index accuracy

The index page numbers come from the OCR of a dense, multi-column index. In a sample of 300 links, the name was on
the linked page in about 77% of cases. Most of the rest were a "— Henry" continuation entry, where the surname
isn't repeated on the page, rather than a wrong page. A handful of OCR'd page numbers are simply wrong digits.

## Copyright

The book was published in 1951. A US book from that year is public domain only if the copyright wasn't renewed in
1978–79. Check before sharing the edition outside the family.
