# Checking the book

Run this after every change to the build:

```sh
python3 scripts/build_epub.py
python3 scripts/check_epub.py
```

`check_epub.py` exits with an error if the EPUB is broken, meaning a file isn't valid XML or a link or image points
nowhere. It also counts the known OCR problems the build is meant to fix.

## Expected numbers

As of December 2026:

```
mimetype first and stored : yes
XML errors                : 0
broken internal links     : 0
person cards              : 2564
family-tree links         : 19586
index page links          : 16451
known problems left:
  married_unknown           : 0
  raw_spouse                : 0
  raw_marriage_in_children  : 0
  flattened_children        : 0
  running_header            : 0
  index_merged              : 0
  empty_cards               : 0
```

The family-tree links include the ancestry lines (each card links to every ancestor).

What each problem means:

| Name | What it catches |
|---|---|
| `married_unknown` | "Married: (unknown)" where the book gives a spouse nearby |
| `raw_spouse` | a spouse left as shorthand: "w Elizabeth Curtis" |
| `raw_marriage_in_children` | shorthand inside a children list: "m (h Hugh Burdge)" |
| `flattened_children` | a children list run together into one paragraph |
| `running_header` | a page header in the middle of the text |
| `index_merged` | two index entries on one line |
| `empty_cards` | a link target with nothing in it; the person is in the card below |

To see examples of one, use `--show`:

```sh
python3 scripts/check_epub.py --show empty_cards
```

## Checking that a change didn't lose text

The counts above won't notice if a rule quietly drops words. Before a larger change, keep a copy of the current
EPUB. Afterwards, compare the words in the two builds:

```sh
cp "build/Stout and Allied Families.epub" /tmp/before.epub
# … change and rebuild …
python3 - <<'EOF'
import zipfile, re, html
from collections import Counter
def words(p):
    z = zipfile.ZipFile(p); c = Counter()
    for n in z.namelist():
        if "/ch" in n:
            t = html.unescape(re.sub(r'<[^>]+>', ' ', z.read(n).decode()))
            c.update(re.findall(r"[A-Za-z][A-Za-z'’.-]+|\d+", t))
    return c
a, b = words("/tmp/before.epub"), words("build/Stout and Allied Families.epub")
print("lost:  ", sorted(((w, a[w] - b[w]) for w in a if a[w] > b[w]), key=lambda x: -x[1])[:30])
print("gained:", sorted(((w, b[w] - a[w]) for w in b if b[w] > a[w]), key=lambda x: -x[1])[:30])
EOF
```

Every word in "lost" should be one you meant to remove.

## In a reader

The checker can't judge layout. After a visible change, open the EPUB in at least one reader (Apple Books on a
Mac is quickest), and check:
- a person card from the Richard Stout chapters (E 5-12-71, John Stout, shows two marriages);
- an index page (tap a page number, then go back);
- an illustration;
- dark mode.

## EPUBCheck

`check_epub.py` doesn't replace the official validator, [EPUBCheck](https://www.w3.org/publishing/epubcheck/).
Run that too before sharing the book. On a Mac, `brew install epubcheck` installs it along with Java. Then:

```sh
epubcheck "build/Stout and Allied Families.epub"
```

Expected result (EPUBCheck 5.4.0, December 2026): `No errors or warnings detected.`
