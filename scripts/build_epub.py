#!/usr/bin/env python3
"""Build the modernized Kindle & Mobile Reader's Edition EPUB3 of
'Stout & Allied Families' (Vol. 1, 1951) by Capt. Herald F. Stout, USN.

Usage:
    python3 scripts/build_epub.py

Reads the OCR text in original/ and the artwork in artwork/, writes build/Stout & Allied Families.epub.
See docs/how-the-build-works.md.
"""

import os
import re
import html
import uuid
import datetime
import zipfile
import struct
import textwrap
from pathlib import Path
from html.parser import HTMLParser
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))   # the sibling modules, however the script is run
from reader_aids import add_reader_aids, people_index_files

ROOT = Path(__file__).resolve().parent.parent
RAW_MD = ROOT / "original" / "Stout & Allied Families, Vol. 1 (1951) - OCR.md"
COVER_SRC = ROOT / "artwork" / "cover.jpg"
IMG_DIR = ROOT / "artwork" / "illustrations"
OUT_EPUB = ROOT / "build" / "Stout & Allied Families.epub"

# The OCR text holds 52 images, numbered in order of appearance (0-51). These 20 are kept as illustrations:
# number -> (caption, file in artwork/illustrations/). The rest are drop caps and printer's ornaments.
ILLUSTRATIONS = {
    12: ('Hunterdon County, New Jersey, in the Year 1739', "intro-hunterdon-county-nj-1739.jpg"),
    13: ('Hunterdon County, New Jersey, in the Year 1776', "intro-hunterdon-county-nj-1776.jpg"),
    16: ('German Ancestry in the Palatinate to Bavaria', "p503-german-ancestry-palatinate-to-bavaria.jpg"),
    22: ('Families Around Stoutsville and Amanda Township, Ohio (Map 1)', "p552-stoutsville-and-amanda-township-ohio-map-1.jpg"),
    23: ('Circleville and Washington Township, Pickaway County, Ohio (Map 2)', "p553-circleville-and-washington-township-ohio-map-2.jpg"),
    25: ('Plat of Stoutsville, Clear Creek Township, Ohio (ca. 1850)', "p568-plat-of-stoutsville-ohio-ca-1850.jpg"),
    26: ('Dutch Hollow Church and Cemetery & Stout Cemetery (1825), Pickaway County, Ohio', "p569-dutch-hollow-church-and-stout-cemetery-ohio.jpg"),
    27: ('Northern Northampton County, Pennsylvania', "p601-northern-northampton-county-pa.jpg"),
    28: ('German Regional Coats of Arms (Nürnberg, Hessen, Ostfranken, Rheinfranken)', "p623-german-regional-coats-of-arms.jpg"),
    29: ('Old Stout Cemetery, Pickaway County, Ohio', "p661-old-stout-cemetery-pickaway-county-ohio.jpg",
         "See diagram on page 569 and table on page 570."),
    30: ('Mr. and Mrs. Percy Ray Stout and Family', "p672-percy-ray-stout-and-family.jpg",
         "Front row, left to right: Mr. and Mrs. Percy Ray Stout (p 645), Mrs. Simon S. Stout, Mrs. Louis A. Stout, "
         "Simon S. Stout (p 657); back row: Mr. and Mrs. Guy B. Stout (p 614), Louis A. Stout (p 628)."),
    31: ('Dr. John Joseph Stoudt', "p679-dr-john-joseph-stoudt.jpg"),
    33: ('View of the Town of Stout, Iowa', "p684-town-of-stout-iowa.jpg", "See page 189."),
    35: ('The Staudt Family Ensign', "p721-staudt-family-ensign.jpg"),
    38: ('The Old Stoutt Homestead, near Strasburg, Ohio', "p727-old-stoutt-homestead-strasburg-ohio.jpg",
         "Built by Christian Stoutt about 1820. Frame house on Pennsylvania style. Located on old Bolivar Road "
         "about one-half mile south of Strasburg, O."),
    39: ('Canal Dover and Vicinity, Tuscarawas County, Ohio', "p730-canal-dover-and-vicinity-ohio.jpg"),
    40: ('Children of Jefferson Stoutt', "p754-children-of-jefferson-stoutt.jpg",
         "Ed, Ev, Grover, Belle, Lloyd. K 5-11-24, pp 749–51."),
    41: ('The Finley Arms', "p758-finley-arms.jpg"),
    42: ('Herald F. Stout Family', "p760-herald-f-stout-family.jpg", "K 7-11-2431"),
    44: ('Historic Stout Homestead', "p767-historic-stout-homestead.jpg"),
}
# (caption, file[, the caption printed in the book, shown under ours])
KEEP_IDS = {k: v[0] for k, v in ILLUSTRATIONS.items()}

# Text the OCR read off the pictures themselves (map labels, a coat of arms' names, captions printed under photos):
# {PDF page: [lines]}. It's taken out of the running text; the picture shows it, and printed captions worth keeping
# are the third item in ILLUSTRATIONS. Each line must be on the page as many times as it's listed, or the build stops.
PICTURE_TEXT = {
    26: ["HUNTERDON COUNTY", "NEW JERSEY", "IN THE YEAR 1739"],
    27: ["HUNTERDON COUNTY", "NEW JERSEY", "IN THE YEAR 1776."],
    602: ["# PLAT OF STOUTSVILLE", "LAID OUT BY BENJAMIN STOUT", "~about 1850~", "Jno. Stout's 4th Addition",
          "tion CLEAR CREEK TOWNSHIP Benj. Stout's", "Jno. Stout's Original Plat", "3rd Add.",
          "FIRST HOUSE, Lots 10 and 11", "FIRST MILL, Lot 68 0 1 2 3 4 5 10", "FIRST P. O., Lot 69",
          "SCALE of FEET in HUNDREDS"],
    603: ["DUTCH HOLLOW", "CHURCH", "and", "42", "15 14 13 12 11 10 9 8", "□ □ □ □ □ □ □ □ □",
          "26 25 24 23 22 21 20 19 18 17 16", "□ □ □ □ □ □ □ □ □ □ □ □", "5-6-7", "STOUT", "CEMETERY", "CEMETERY",
          "WASHINGTON TWP.",
          "PICKAWAY COUNTY", "OHIO", "1825", "BUILT BY", "36 □ 37 GEO. STOUT", "Sandstone wall from \"Devil's Backbone\"",
          "IRON GATE"],
    634: ["READING", "ensylvania, and", "vicinity", "Stoucks"],
    635: ["Northern", "NORTHAMPTON COUNTY", "Pennsylvania"],
    657: ["II. Westfranken. XI. Bayern", "VI. Oberfachsen.", "Nürnberg.", "VII. Heſſen.", "Bayreuth.", "Bayreuth.",
          "H.S.", "I. Ostfranken,",
          "IV.", "Theinfranken.", "Speyer.", "Worms"],
    695: ["OLD STOUT CEMETERY, PICKAWAY CO., OHIO", "See diagram on page 569 and table on page 570."],
    706: ['<div style="text-align: center;">Front row, left to right: Mr. and Mrs. Percy Ray Stout (p 645), Mrs. Simon '
          'S. Stout, Mrs. Louis A. Stout, Simon S. Stout (p 657); back row: Mr. and Mrs. Guy B. Stout (p 614), Louis A. '
          'Stout (p 628).</div>'],
    713: ["### Dr. John Joseph Stoudt"],
    718: ['<div style="text-align: center;">View of town of Stout, Iowa (See page 189)</div>'],
    755: ["The Staudt Family Ensign"],
    761: ["## The Old Stoutt Homestead", "Built by Christian Stoutt about 1820", "Frame house on Pennsylvania style",
          "Located on old Bolivar Road about", "one-half mile south of Strasburg, O."],
    764: ["CANAL DOVER", "and vicinity", "TUSCARAWAS COUNTY", "OHIO", "(All Military Land Grant)"],
    788: ["pp 749-51 Ed, Ev Grover Belle Lloyd", "Children of Jefferson Stoutt - K 5-11-24"],
    792: ["THE FINLEY ARMS"],
    794: ['<div style="text-align: center;">Herald F. Stout family - K 7-11-2431</div>'],
}

# Corrections confirmed against the scan (see docs/proofreading.md): (PDF page, OCR text, what the scan says).
# Each OCR text must appear exactly once in the OCR file, or the build stops.
PROOFREADING = [
    (38, "E 2-4.5 #E 1\n\nm 2/2/1675 h John Pike", "E 2-4.5 #E 1\n\nSARAH STOUT 1656—\n\nm 2/2/1675 h John Pike"),
    (58, "James 1758—1815</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-1</td>", "James 1758—1815</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-11</td>"),
    (58, "Catrena 1768—</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-11.</td>", "Catrena 1768—</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-11.5</td>"),
    (121, "E 5-62-33\n\nm    w Sarah Shreve", "E 5-62-33 #E 4-62-3\n\nTIMOTHY STOUT —1831 (R)\n\nm    w Sarah Shreve"),
    (121, "John Reed Ives 1976 E 6-62-333.5\n\n", ""),     # not in the scan: invented by the OCR
    (511, "PERIE L. STOCKY 1011", "PERIE E. STOUT 1911—"),
    (63, "ANDRÉW SMITH", "ANDREW SMITH"),
    (89, 'E 5-22-11 #E 4-22-1\n\nm 12/1/1765', 'E 5-22-11 #E 4-22-1\n\nBENJAMIN STOUT 1745—1821\n\nm 12/1/1765'),
    (116, 'E 5-61-51\n\n#E 4-61-5\n\n', 'E 5-61-51\n\n#E 4-61-5\n\nWILLIAM STOUT\n\n'),
    (122, "<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>DAVID STOUT, JR.</td><td style='text-align: center; word-wrap: break-word;'>—1787</td></tr></table>", 'DAVID STOUT, JR. —1787\n\nm w Sarah Aker $ ^{131} $'),
    (132, 'E 6-11-1325 #E5-11-13\n\n', ''),     # not in the scan: a misreading of the E 6-11-133.5 line below it
    (182, '## E 6-56-166 RICHARD STOUT\n\nE 6-56-166\n\n#E 5-56-16', 'E 6-56-166 #E 5-56-16\n\nRICHARD STOUT'),
    (262, 'L__________ RAYMOND STOUT 1885—', 'L____ RAYMOND STOUT 1885—'),
    (281, 'URIAS STOUT —1906\n\n# RICHARD STOUT OF NEW JERSEY\n\nE 7-56-2121\n\n#E 6-56-212\n\n', '# RICHARD STOUT OF NEW JERSEY\n\nE 7-56-2121\n\n#E 6-56-212\n\nURIAS STOUT —1906\n\n'),
    (319, 'CHARLES STOUT 1827—cal 1898', 'CHARLES STOUT 1827—ca1898'),
    (327, 'Dr. John Benjamin 1877—1934\n\nE 8-21-032\n\n', 'Dr. John Benjamin 1877—1934 E 8-21-032\n\n'),
    (519, 'WENDELL, H. STOUT, 1915—', 'WENDELL H. STOUT 1915—'),
    (526, 'GEORGE STEWART STOUT, 1913', 'GEORGE STEWART STOUT 1913—'),
    (530, 'BURHL, H. STOUT 315 1886—', 'BURHL H. STOUT 1886—'),     # footnote 315 is on the name; a heading can't carry it
    (206, '</table>\n\nE 6-64-324\n\n', '</table>\n\nE 6-64-324 #E 5-64-32\n\nBENJAMIN F. STOUT 1824—1905\n\nm 9/30/1845 w Sarah Stansbury 1827—1911 + Meigs co.\n\n☆5 April 1824 in Maryland. Settled near Middleport, Ohio, where he was a farmer. Later to ✠Rutland, Meigs co., Ohio. ✠20 November 1905.\n\n'),     # heading, marriage and notes missing from the OCR
    (206, '## E 6-64-611\n\nE 6-64-612\n\nABNER STOUT 1794—1870', 'E 6-64-611 #E 5-64-61\n\nGEORGE STOUT 1792—1875\n\nm 3/28/1820 w Eliza Buzzard 1797—1869 + Athens co.\n\n☆17 March 1792 near Trenton, N. J. 1806 Removed to Meigs co., O. Farmer. 1825 To ✠Athens co., O. ✠21 April 1875; Δ Orange Cemetery.\n\nc. Cyrenus 1821—1898 E 7-64-6111\n\nCharles 1827—1898? E 7-64-6112\n\nFanny 1831— E 7-64-6112.5\n\nm 3/18/1855 h Sardine Hecox + Athens co., O.\n\nE 6-64-612 #E 5-64-61\n\nABNER STOUT 1794—1870'),     # George's whole entry is missing from the OCR
    (345, 'E 8-41-220.5 #E 7-41-2151\n\n', 'E 8-41-220.5 #E 7-41-2151\n\nJANE STOUT 1823—1910\n\n'),
    (477, '## E 9-41-691\n\n(ELSWORTH, ELZA) LAFAYETTE STOUT 1877-m 3/17/1905 w Maud Mattocks (Mattox)', 'E 9-41-691 #E 8-41-531\n\n(ELSWORTH, ELZA) LAFAYETTE STOUT 1877—\n\nm 3/17/1905 w Maud Mattocks (Mattox) + Orange co., Ind.\n\nm 5/19/1914 w Edna Dailey $ ^{318} $ 1898— + Orange co., Ind.\n\n☆24 November 1877.\n\nc. Orville E. E 10-41-751\n\nm w Helen Johnson'),     # second marriage, birth and child missing from the OCR
    (513, 'E 9-64-425\n\nE 8-64-287\n\n### EMMET H. STOUT', 'E 9-64-425 #E 8-64-287\n\nEMMET H. STOUT'),
    (519, 'ARNIE NEWTON STOCK 1899—m 12/24/1922 w Flossie Brady 1900—+ Randolph co.', 'ARNIE NEWTON STOUT 1899—\n\nm 12/24/1922 w Flossie Brady 1900— + Randolph co.'),
    (506, 'E 9-62-552\n\n#E 8-62-522\n\nm 3/17/1911', 'E 9-62-552\n\n#E 8-62-522\n\nRALPH SIMPSON STOUT 1884—\n\nm 3/17/1911'),
    (563, 'F 3-21 #F 2-2\n\n', 'F 3-21 #F 2-2\n\nDANIEL STOUDT 1785—1855\n\n'),
    (565, '<div style="text-align: center;">FRANKLIN STOUDT 1838-1927</div>', 'FRANKLIN STOUDT 1838—1927'),
    (584, 'Jacob Allen 1863-1941 G 5-12-44\nG 4-12-5\n46 3 12\n\n', 'Jacob Allen 1863-1941 G 5-12-44\n\n'),     # a stray copy of the next code, and page-scan noise
    (707, 'c Catherine L. $ ^{423} $ 1924-\n\nm 3/16/1946 h Jean Loucher 1923-\n\nRita Louise 1927-\n\nm 6/15/1946 h John Price 1924-\n\n+Franklin co., O.\n\n\n\nG 8-11-431\n\nG 9-11-610.5\n\n+Franklin co., O.\n\nG 9-11-610.6\n\n+Franklin co., O.\n\n#G 7-11-4171\n\n', 'c Catherine L. $ ^{423} $ 1924- G 9-11-610.5\n\nm 3/16/1946 h Jean Loucher 1923- +Franklin co., O.\n\nRita Louise 1927- G 9-11-610.6\n\nm 6/15/1946 h John Price 1924- +Franklin co., O.\n\nG 8-11-431 #G 7-11-4171\n\n'),     # the OCR moved the codes and places out of their lines
    (714, 'c Jerry Allen 1943-\n\nG 9-21-177.5', 'c Jerry Allen 1943- G 10-21-181\n\nG 9-21-177.5'),
    (714, 'Terri Sue 1949-\n\nG 10-21-181\n\n#G 8-21-172\n\n', 'Terri Sue 1949-\n\n'),     # Jerry Allen's code and a stray parent code, read again after the entry
    (825, 'in 1876 w Markia Eretella Hollis 1867-1869.', 'm 1878 w Martha Loretta Norris 1857—1931'),
    (833, 'c Linda Lou\n\n#Q 6-51-461\n\n', 'c Linda Lou\n\n'),     # a stray copy of the next entry's parent code
    (838, 'Monica\n\nS 2-15\n\n', 'Monica\n\n'),     # not in the scan
    (223, 'E 7-32-1432 #E 6-32-143\n\nm 1880 w Jossie Elouise Soule', 'E 7-32-1432 #E 6-32-143\n\nCORNELIUS STOUT 1849—\n\nm 1880 w Jessie Elouise Soule'),
    (527, '### E 10-52-254.6\n\n#E 9-52-286\n\n##### )RUTHANNA STOUT a. k. a. )CHARLOTTE ANN HUDSON 1923—', 'E 10-52-254.6 #E 9-52-286\n\nRUTHANNA STOUT, A. K. A. CHARLOTTE ANN HUDSON 1923—'),     # the book prints a stray ) before each name
    (539, "<tr><td style='text-align: center; word-wrap: break-word;'>IVa</td><td style='text-align: center; word-wrap: break-word;'>#IIIa</td></tr></table>\n\n", "<tr><td style='text-align: center; word-wrap: break-word;'>IVa</td><td style='text-align: center; word-wrap: break-word;'>#IIIa</td></tr></table>\n\nTHEOBALD STAUDT 1616—1688\n\n"),
    (53, '## [OHNATHAN STOUT 1704-1775', '## JOHNATHAN STOUT 1704—1775'),     # the J is lost in the binding
    (142, 'HAPLAN STOVET 1798 1950', 'HARLAN STOUT 1792—1859'),
    (200, 'LESSE LEE STOUT 1805 1874', 'JESSE LEE STOUT 1805—1874'),
    (255, '## THOMAS PAINE REYNOLDS STOUT209 1816-1902', '## THOMAS PAINE REYNOLDS STOUT 1816—1902'),     # footnote 209 is on the name; a heading can't carry it
    (260, '## E 7-52-2321\n\n## #E 6-52-232\n\n### DANIEL J. STOUT', 'E 7-52-2321 #E 6-52-232\n\nDANIEL J. STOUT'),
    (356, '## CHARLES THOMAS STOUT 1876— m 12/25/1898', '## CHARLES THOMAS STOUT 1876—\n\nm 12/25/1898'),
    (397, '## STOUT 1861—1917', '## ____ STOUT 1861—1917'),     # the book leaves the first name blank
    (452, '## (COMMODORE) DEWEY STOUT 1898— m 6/22/1921 w Mary Viola Allred309 1904—', '## (COMMODORE) DEWEY STOUT 1898—\n\nm 6/22/1921 w Mary Viola Allred $ ^{309} $ 1904—'),
    (453, '## EMERALD WYCLIFFE STOUT 1889— m 9/1/1915', '## EMERALD WYCLIFFE STOUT 1889—\n\nm 9/1/1915'),
    (627, '(Charles) Robert Stout cal860-1899', '(Charles) Robert Stout ca1860-1899'),
    (683, '### Ruth E. Stout 1911m h Clyde Warren', '### Ruth E. Stout 1911-\n\nm h Clyde Warren'),
    (689, '## Mary Stout 1894m h Leonard Coffland', '## Mary Stout 1894-\n\nm h Leonard Coffland'),
    (708, '## Lillie Marie Stout 1917m h Joseph', '## Lillie Marie Stout 1917-\n\nm h Joseph'),
    (710, '## Willard Stout 1919m 1940 w Esther Manheavers', '## Willard Stout 1919-\n\nm 1940 w Esther Manheavers'),
    (719, '## IVn\n\n# IIN\n\n## Hans Nickel Staud', 'IVn # IIIn\n\n## Hans Nickel Staud'),
    (723, 'Johann Adam 1731-1800\n\n{ Johann Mathias 1738-di\n\n{ Johann Daniel 1738-\n\nJuliane Elisabeth 1742-\n\nVIIo\n\n## Vlla\n\n# VIa', 'Johann Adam 1731-1800 VIIo\n\n{ Johann Mathias 1738-di\n\n{ Johann Daniel 1738-\n\nJuliane Elisabeth 1742-\n\nVIIa # VIa'),     # VIIo is Johann Adam's code, printed beside him
    (205, 'ABNER STOUT 1325—', 'ABNER STOUT 1825—'),
    (292, 'c. Charles 1847—1851\n\nc. Charles 1817—1851\n\n', 'c. Charles 1847—1851\n\n'),     # the OCR read the line twice
    (219, 'CHARLES STOUT 1815—1839', 'CHARLES STOUT 1815—1889'),
    (385, 'E 8-55-012\n\n#E 7-55-1113\n\nm w Manilla McMillan —1893\n\nEldor. Jana\n\nEldora, Iowa\n\nLidora, Iowa\n\n', 'E 8-55-012\n\n#E 7-55-1113\n\nJOHNATHAN MADISON STOUT 1846—\n\nm w Manilla McMillan —1893 Eldora, Iowa\n\n'),     # heading missing; the place read three times
    (385, 'Cora Adell 1873—\n\nm\n\nh J. Wakefield Roberts\n\nE 9-55-021.6\n\nSpencer', 'Cora Adell 1873— E 9-55-021.6\n\nm h J. Wakefield Roberts Spencer'),
    (122, 'John Wilson 1799—1861', 'John Wilson 1790—1861'),
    (153, 'Hannah 1896—1872', 'Hannah 1806—1872'),
    (179, "c. James Howell 1850—1936\n\nLewis A. 1853—1916\n\nE 7-55-3451\n\nno issue\n\nm 7/28/1905 w Julie D'Auteroche Dix-Jones\n\nMary R. 1855—1936\n\nE 7-55-3452.5\n\n", "c. James Howell 1850—1936 E 7-55-3451\n\nLewis A. 1853—1916 no issue\n\nm 7/28/1905 w Julie D'Auteroche Dix-Jones\n\nMary R. 1855—1936 E 7-55-3452.5\n\n"),     # the OCR moved the codes off their lines
    (223, 'c. Henry I. 1271—1915 E 8-32-401', 'c. Henry Field 1871—1945 E 8-32-401'),
    (375, 'CHARLES EDWARD STOUT 1807—', 'CHARLES EDWARD STOUT 1867—'),
    (615, 'Samuel Dunkle 1858-1943\n\nWillison Dunkle 1861-1911\n\nGeorge A. 1863-\n\nAmos E. 1866-1949\n\nAmanda P. 1870-1928\n\nm\n\nh Emanuel F. Hall 1858-1938 (bro-in-law)\n\nSarah 1854-1860\n\nno surviving issue\n\nG 6-11-421\n\nG 6-11-422\n\nG 6-11-423\n\nG 6-11-424\n\nG 6-11-424.5\n\n', 'Samuel Dunkle 1858-1943 G 6-11-421\n\nWillison Dunkle 1861-1911 G 6-11-422\n\nGeorge A. 1863- G 6-11-423\n\nAmos E. 1866-1949 G 6-11-424\n\nAmanda P. 1870-1928 G 6-11-424.5\n\nm h Emanuel F. Hall 1858-1938 (bro-in-law)\n\nSarah 1854-1860\n\n'),     # the OCR moved the codes off their lines; "no surviving issue" belongs to the first child
    (778, "<td style='text-align: center; word-wrap: break-word;'>c Mary 1864-1876</td><td style='text-align: center; word-wrap: break-word;'>K 6-12-210.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Rebecca 1866-</td><td style='text-align: center; word-wrap: break-word;'>no issue</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>William 1868-1896</td><td style='text-align: center; word-wrap: break-word;'></td>", "<td style='text-align: center; word-wrap: break-word;'>c Mary 1864-1876</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Rebecca 1866-</td><td style='text-align: center; word-wrap: break-word;'>K 6-12-210.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>William 1868-1896</td><td style='text-align: center; word-wrap: break-word;'>no issue</td>"),     # each code read one line too high
]

def jpeg_size(path):
    """(width, height) of a JPEG, read from its frame header."""
    data = Path(path).read_bytes()
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    raise ValueError(f"no JPEG frame header in {path}")


# A person's heading in capitals: "JOHN STOUT 1747—1837 (R)", "ANDRÉW SMITH —1794", "(WILLIAM) GASTON STOUT"
CAPS_NAME = r'^(?!\(R\)\s*$)[A-ZÀ-ÖØ-Þ(](?:[A-ZÀ-ÖØ-Þ.,\s“”"\'()_—-]|(?<=\s)(?:Mc|Mac|De|Du|La|Le|Van)(?=[A-Z])){2,}(?:(?:ca|p|a)?[\d—–-]+\??\.?\s*)*(?:\(R\))?\s*$'
# ... or in ordinary case, as the later chapters print them: "Chester W. Stout 1903-", "Mary Ellen Stout 1920-".
# Only taken as a heading right after an entry's code, before the entry has a name.
TITLE_NAME = (r"^(?:(?:\(?[A-Z][a-zà-ÿ'’]+\)?|[A-Z]\([a-z]+\)|[A-Z]\.)\s+){1,5}(?:Mc|Mac|De|Van\s)?[A-Z][a-zà-ÿ'’]+(?:-[A-Z][a-z]+)?"
              r"(?:,?\s+(?:Jr|Sr)\.?|\s+I{2,3})?(?:\s*\(R\))?\s*(?:(?:ca|p|a)?[\d—–-]+\??\.?\s*)*(?:\(R\))?\s*$")

PAGE_OFFSET = 34  # Verified constant offset: scan_page = orig_book_page + 34

RUNNING_HEADER_PATTERNS = [
    re.compile(r'^#{1,3}\s*RICH\s*ARD\s+STOUT\s+OF\.?\s+NEW\s+JERSEY\.?\s*$', re.I),
    re.compile(r'^#{1,3}\s*STOUT\s+AND\s+ALLIED\s+FAMILIES\s*$', re.I),
    re.compile(r'^#{1,3}\s*JOHANN\s+MICHAEL\s+ST[AO]UDT\s*$', re.I),
    re.compile(r'^#{1,3}\s*JOHANN\s+PETER\s+ST[AO]?U[DT]T?\s*$', re.I),
    re.compile(r'^#{1,3}\s*JOHANNES\s+ST[AO]UDT\s*$', re.I),
    re.compile(r'^#\s+JOHANN\s+JACOB\s+STAUDT\s*$'),   # page header (all caps, one #); the chapter title is mixed case
    re.compile(r'^#{1,3}\s*DANIEL\s+STOUT\s*$'),   # capitals only: "## Daniel Stout" is a person
    re.compile(r'^#{1,3}\s*NICHOLAS\s+STAUDT\s*$'),   # capitals only: "## Nicholas Staudt" is a person
    re.compile(r'^#{1,3}\s*JOHN\s+STAUDT\s*$'),   # capitals only: "## John Staudt" is a person
    re.compile(r'^#{1,3}\s*INDEX\s*$', re.I),
    re.compile(r'^#{1,3}\s*STOUT\s+INDEX\s*$', re.I),
    re.compile(r'^<div[^>]*>\s*STOUT\s+INDEX\s*</div>\s*$', re.I),
    re.compile(r'^<div[^>]*>\s*INDEX\s*</div>\s*$', re.I),
    re.compile(r'^-{3,}\s*$'),
    re.compile(r'^-\s*[ivxlcdm\d]+\s*-\s*$', re.I),
    re.compile(r'^DD\s+DEDD\s*$'),
]

OCR_GEN_ID_FIXES = {
    "GI": "G 1", "HI": "H 1", "KO": "K 0", "QI": "Q 1",
    "SI": "S 1", "UI": "U 1", "B1": "B 1", "D1": "D 1",
    "E1": "E 1", "F1": "F 1", "E0": "E 0", "C1": "C 1",
}

GEN_ID_CORE = r'(?:[A-Z]\s*\d+(?:[-.]\d+)*|[IVX]{1,4}[a-z]?|[A-Z]\s*0)'
# 1) Bare ID line: "E 2-3", "## E 2-3", "<div ...>E 2-2</div>"
GEN_ID_PAT = re.compile(rf'^(?:(?:#{{1,3}}\s+)|<div[^>]*>\s*)?({GEN_ID_CORE}|GI|HI|KO|QI|SI|UI)\s*(?:</div>)?\s*$')
# 2) Same-line ID + #Parent: "E 3-11 #E 2-1", "## E 2-4 #E 1"
GEN_AND_PARENT_PAT = re.compile(rf'^(?:(?:#{{1,3}}\s+)|<div[^>]*>\s*)?({GEN_ID_CORE})\s+#\s*({GEN_ID_CORE}(?:\s*(?:and\s+\(?[A-Z]\)?|\([^)]+\))?)?)\s*(?:</div>)?\s*$')
# 3) Same-line ID + Person Name: "## E 4-55-4 DAVID STOUT", "### E 4-51-3.6 ANNE STOUT"
GEN_AND_NAME_PAT = re.compile(rf'^(?:#{{1,3}}\s+)({GEN_ID_CORE})\s+([A-Z][A-Za-z.\s“”"\'()-]+(?:\d{{4}}.*)?)\s*$')
# 4) Parent ref line: "#E 1", "#VIa and A"
PARENT_REF_PAT = re.compile(rf'^#\s*({GEN_ID_CORE}(?:\s*(?:and\s+\(?[A-Z]\)?|\([^)]+\))?)?)\s*$')
# 5) 1-row 2-cell header table: <table><tr><td>E 2-1</td><td>#E 1</td></tr></table>
HEADER_TABLE_PAT = re.compile(
    rf'^<table[^>]*>\s*<tr[^>]*>\s*<td[^>]*>\s*({GEN_ID_CORE})\s*</td>\s*<td[^>]*>\s*(#?\s*{GEN_ID_CORE}[^<]*)\s*</td>\s*</tr>\s*</table>\s*$'
)
# a child given on its own line: name, optional dates, then a generation code (the OCR sometimes cuts its last digits)
CHILD_LINE_PAT = re.compile(r'^(?:[ct]\.\s+|\)\s*)?(?:[A-Z][a-z]+|son|daughter)(?:\s*(?:\$\s*\^\{\d+\}\s*\$|<sup>\d+</sup>))?(?:\s+(?:\([^)]*\)|[A-Z][a-z.]+))*(?:\s+(?:bpt\.?\s+)?[\d/]*\d{4}\s*[—–-]?\s*(?:\d{4})?|\s+[—–-]\s*\d{4})?\s+[A-Z]\s*\d+(?:[-.]\d*)+\.?$')
REF_CODE_CELL_PAT = re.compile(r'^(?:#?\s*[A-Z]\s*\d+(?:[-.]\d*)*\.?|unmarried|d\.?\s*[iy]\.?|no\s+issue|sp|dy|di|kia|\?)\s*$', re.I)

KEEP_UPPER = {"II", "III", "IV", "VI", "VII", "VIII", "USN", "USA", "USMC", "MD", "DD", "LLD", "PHD", "B.A.", "M.A."}
KEEP_LOWER = {"the", "of", "van", "von", "de", "der", "la", "le", "and", "or", "in", "at"}


def canonical_id(raw_id):
    s = raw_id.strip().rstrip(".")
    s = OCR_GEN_ID_FIXES.get(s, s)
    s = s.lstrip("#").strip()
    s = re.sub(r'\s+', '', s)
    s = re.sub(r'[^A-Za-z0-9._-]', '', s)
    return s


def pretty_id(raw_id):
    s = raw_id.strip().rstrip(".")
    s = OCR_GEN_ID_FIXES.get(s, s)
    s = s.lstrip("#").strip()
    s = re.sub(r'^([A-Z])(\d)', r'\1 \2', s)
    return s


def clean_dot_leaders(s):
    s = re.sub(r'_{4,}', '—', s)
    s = re.sub(r'-{5,}', '—', s)
    s = re.sub(r'\.{4,}', '—', s)
    s = re.sub(r'(?:\.\s+){3,}\.?', '—', s)
    return s


def clean_inline(s):
    s = re.sub(r'\$\s*\^\s*\{([^}]+)\}\s*\$', r'<sup>\1</sup>', s)
    s = re.sub(r'\$\s*\^\s*([0-9a-zA-Z*†]+)\s*\$', r'<sup>\1</sup>', s)
    s = re.sub(r'\$\s*\\(?:triangle|Delta)\s*\$', 'Δ', s)
    s = re.sub(r'\$\s*\\star\s*\$', '★', s)
    s = re.sub(r'\$\s*\\times\s*\$', '×', s)
    s = re.sub(r'\$\s*\\frac\{(\d+)\}\{(\d+)\}\s*\$', r'\1/\2', s)
    s = re.sub(r'^#{1,6}\s*$', '', s)
    s = re.sub(r'\s*®', ' (R)', s)       # the book's circled R (Revolutionary War), as the OCR writes it elsewhere
    s = re.sub(r'^#{4,}\s*', '', s)
    if '<table' not in s and '<tr' not in s:
        s = clean_dot_leaders(s)
        s = re.sub(r'[ \t]{2,}', ' ', s)
        s = re.sub(r'^m\s+\.\s+', 'm. ', s)
    return s.strip()


def escape_preserving_tags(s):
    tokens = []
    def protect(m):
        tokens.append(m.group(0))
        return f"\x00TAG{len(tokens)-1}\x00"
    s = re.sub(r'</?(?:sup|sub|strong|em|b|i|span|a)(?:\s+(?:class|href|id)="[^"]*")*>|<br\s*/?>', protect, s)
    s = html.escape(s, quote=False)
    for i, tok in enumerate(tokens):
        s = s.replace(f"\x00TAG{i}\x00", tok)
    return s


def smart_title_case_name(name):
    letters = [c for c in name if c.isalpha()]
    if not letters or sum(1 for c in letters if c.isupper()) / len(letters) < 0.72:
        return name
    def fix_word(m):
        w = m.group(0)
        uw, lw = w.upper(), w.lower()
        if uw in KEEP_UPPER:
            return uw
        if lw in KEEP_LOWER:
            return lw
        if re.match(r'^(?:De|Du|La|Le|Mac|Van)[A-Z]{2,}$', w):         # "DeWITT" -> DeWitt
            pre = len(re.match(r'^[A-Z][a-z]+', w).group(0))
            return w[:pre] + w[pre] + w[pre + 1:].lower()
        if lw.startswith("mc") and len(w) > 3:
            return "Mc" + w[2].upper() + w[3:].lower()
        if lw.startswith("o'") and len(w) > 2:
            return "O'" + w[2].upper() + w[3:].lower()
        return w[0].upper() + w[1:].lower()
    res = re.sub(r"[A-Za-z']+", fix_word, name)
    if res and res[0].islower():
        res = res[0].upper() + res[1:]
    return res


def normalize_dates(s):
    s = re.sub(r'\bca\.?\s*(\d{4})\b', r'c. \1', s)
    s = re.sub(r'[—–-]\s*p(\d{4})\b', r'–before \1', s)
    s = re.sub(r'\bp(\d{4})\b', r'before \1', s)
    s = re.sub(r'[—–-]\s*a(\d{4})\b', r'–after \1', s)
    s = re.sub(r'(\d{4})\s*[—-]\s*(\d{4})', r'\1–\2', s)
    s = re.sub(r'(\d{4})\s*[—-](?=\s|$|\)|,)', r'\1–', s)
    s = re.sub(r'(?<!\d)[—–-]\s*(\d{4})\b', r'd. \1', s)
    s = re.sub(r'[—–-]\s*dy\b', ' (died young)', s)
    s = re.sub(r'[—–-]\s*di\b', ' (died in infancy)', s)
    s = re.sub(r'\bkia\b', 'killed in action', s)
    s = re.sub(r'\(sep\)', '(separated)', s)
    s = re.sub(r'\(div\)', '(divorced)', s)
    return s


def format_person_heading(raw_line):
    s = raw_line.strip()
    has_rev = bool(re.search(r'\(R\)', s))
    s = re.sub(r'\s*\(R\)\s*', ' ', s).strip()
    # "1747—1837", "1805---", "1812?—", "1798—1841.", "ca1712—", "—1729", or a lone "1876"
    m_dt = re.search(r'\s+((?:ca\.?\s*|p|a)?\d{3,4}\??[.\d]?\s*(?:[—–-]+\s*(?:(?:ca\.?\s*|p|a)?\d{3,4}\??|dy|di)?)?|[—–-]+\s*(?:ca\.?\s*|p|a)?\d{4}\??)\.?\s*$', s)
    dates_str = ""
    if m_dt:
        raw_dates = re.sub(r'[—–-]+', '—', m_dt.group(1).strip())
        if re.fullmatch(r'(?:ca\.?\s*|p|a)?\d{4}\??', raw_dates):
            raw_dates += "—"          # a lone year is a birth year whose dash the OCR lost
        dates_str = normalize_dates(raw_dates).replace("?—", "?–").replace("—c.", "–c.")
        name_part = s[:m_dt.start()].strip()
    else:
        name_part = s
    name_clean = smart_title_case_name(name_part).replace(", A. K. A. ", ", a.k.a. ")
    parts_html = [escape_preserving_tags(name_clean)]
    if dates_str:
        parts_html.append(f' <span class="life-dates">({html.escape(dates_str)})</span>')
    if has_rev:
        parts_html.append(' <span class="rev-badge">Revolutionary War</span>')
    return f'<h2 class="person-name">{"".join(parts_html)}</h2>'


def format_bio_inline_text(s):
    s = escape_preserving_tags(normalize_dates(s.strip()))
    s = re.sub(r'(?:^|\s)[★☆]\s*', lambda m: (' ' if m.group(0).startswith(' ') else '') + '<span class="field-label">Born:</span> ', s)
    s = re.sub(r'(?:^|\s)✠\s*', lambda m: (' ' if m.group(0).startswith(' ') else '') + '<span class="field-label">Died:</span> ', s)
    s = re.sub(r'(?:^|\s)[Δ△]\s*', lambda m: (' ' if m.group(0).startswith(' ') else '') + '<span class="field-label">Buried:</span> ', s)
    return s


def format_bio_paragraph(s):
    s = format_bio_inline_text(s)
    s = re.sub(r'^bpt\.?\s+', '<span class="field-label">Baptized:</span> ', s, flags=re.I)
    s = re.sub(r'^\+\s+', '<span class="field-label">Married at:</span> ', s)
    s = re.sub(r'^r\s+(?=[A-Z])', '<span class="field-label">Resided:</span> ', s)
    return f'<p class="bio">{s}</p>'


def spouse_item_class(shorthand):
    """'child-spouse-item', plus spouse-wife / spouse-husband from the book's w / h, for the GEDCOM export."""
    m = re.match(r'^(?:m\.?(?:\s+[^\swh][^\s]*)?\s+)?(w|h)\b', shorthand.strip())
    return "child-spouse-item" + ({"w": " spouse-wife", "h": " spouse-husband"}[m.group(1)] if m else "")


def format_marriage_and_maybe_bio(s):
    s = normalize_dates(s.strip())
    bio_rest = ""
    m_split = re.search(r'(\.\s+)(?=(?:Held|Lived|Born|Settled|Removed|Moved|Served|Farmer|Merchant|Doctor|Minister|Lawyer|Teacher|Will\b|1[5-9]\d\d\b|★|☆|✠|Δ))', s)
    if m_split and m_split.start() > 12:
        bio_rest = s[m_split.end():].strip()
        s = s[:m_split.start()+1].strip()

    # Strip leading "m." or "m . " cleanly (fixes "Married: . 1645")
    m_mar = re.match(r'^m(?:\s*\.)?\s*(?:([^\swh.][^\s]*(?:\s+\d{4})?)\s+)?(?:(w|h)\b\.?\s*)?(.*)$', s)
    if m_mar:
        date_part = (m_mar.group(1) or "").strip()
        rest = (m_mar.group(3) or "").strip()
        rest = re.sub(r'\s*\+\s*', ' — at ', rest)
        if date_part and not re.match(r'^(?:w|h)$', date_part):
            body = f"{date_part}, {rest}" if rest else date_part
        else:
            body = rest
        # keep the book's w (wife) / h (husband) as a class, for the GEDCOM export: readers don't show it
        cls = {"w": "marriage spouse-wife", "h": "marriage spouse-husband"}.get(m_mar.group(2) or "", "marriage")
        if body:
            mar_html = f'<p class="{cls}"><span class="field-label">Married:</span> {escape_preserving_tags(body)}</p>'
        else:   # the source gives no spouse here (often an OCR column split: the names are nearby)
            mar_html = f'<p class="{cls}"><span class="field-label">Married</span></p>'
    else:
        mar_html = f'<p class="marriage">{escape_preserving_tags(s)}</p>'

    if bio_rest:
        return mar_html + "\n" + format_bio_paragraph(bio_rest)
    return mar_html


class SimpleTableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self._row = None
        self._cell = None
        self._cell_attrs = {}

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t == "tr":
            self._row = []
        elif t in ("td", "th") and self._row is not None:
            self._cell = []
            self._cell_attrs = dict(attrs)
        elif self._cell is not None and t in ("sup", "sub", "strong", "em", "b", "i"):
            self._cell.append(f"<{t}>")
        elif self._cell is not None and t == "br":
            self._cell.append(" ")

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("td", "th") and self._cell is not None:
            txt = re.sub(r'\s+', ' ', "".join(self._cell).strip())
            colspan = int(self._cell_attrs.get("colspan", 1) or 1)
            self._row.append((txt, colspan))
            self._cell = None
        elif t == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None
        elif self._cell is not None and t in ("sup", "sub", "strong", "em", "b", "i"):
            self._cell.append(f"</{t}>")

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def parse_table_rows(tbl_html):
    t = re.sub(r'\$\s*\^\s*\{([^}]+)\}\s*\$', r'<sup>\1</sup>', tbl_html)
    t = re.sub(r'\$\s*\^\s*([0-9a-zA-Z*†]+)\s*\$', r'<sup>\1</sup>', t)
    t = re.sub(r'\$\s*\\(?:triangle|Delta)\s*\$', 'Δ', t)
    p = SimpleTableParser()
    p.feed(t)
    return p.rows


def split_leading_header_from_table(tbl_html):
    """If a multi-row OCR table begins with <tr><td>E 2-2</td><td>#E 1</td></tr>, extract that header!"""
    rows = parse_table_rows(tbl_html)
    if not rows or len(rows) < 2:
        return None, tbl_html
    first = [txt.strip() for txt, _ in rows[0] if txt.strip()]
    if len(first) == 2 and re.fullmatch(GEN_ID_CORE, first[0]) and re.match(rf'^#?\s*{GEN_ID_CORE}', first[1]):
        gid = pretty_id(first[0])
        pref = first[1].lstrip("#").strip()
        # Strip the first <tr>...</tr> from tbl_html
        rest = re.sub(r'<tr[^>]*>.*?</tr>', '', tbl_html, count=1, flags=re.S)
        return f"__ENTRY_HDR__|{gid}|{pref}", rest
    return None, tbl_html


ENTRY_NAME_CELL_PAT = re.compile(r"^[A-Z][A-Z.'\s“”\"()-]{3,}(?:\s+[\d—–-].*)?$")


def split_entry_table(tbl_html):
    """The OCR sometimes swallowed whole entries into one table: a [code | #parent] row, the NAME row, marriages,
    notes, then the children. Return the lines those entries would have been, or None if there are none."""
    rows = [[(t.strip(), cs) for t, cs in r] for r in parse_table_rows(tbl_html)]
    cells = [[t for t, _ in r if t] for r in rows]

    def is_hdr(i):
        c = cells[i]
        return (len(c) >= 2 and re.fullmatch(GEN_ID_CORE, c[0]) and re.match(r'^#', c[1])
                and i + 1 < len(cells) and cells[i+1] and ENTRY_NAME_CELL_PAT.match(cells[i+1][0]))

    def as_table(rs):
        body = "".join("<tr>" + "".join(f'<td colspan="{cs}">{escape_preserving_tags(t)}</td>' for t, cs in r) + "</tr>"
                       for r in rs)
        return f"<table>{body}</table>" if rs else None

    # a leading [code | #parent] row was already taken off by the preprocessor; then the table starts with the NAME
    if tbl_html.startswith("<table><tr><td colspan"):
        return None
    starts = [i for i in range(len(cells)) if is_hdr(i)]
    lead_name = bool(cells) and len(cells[0]) <= 2 and ENTRY_NAME_CELL_PAT.match(cells[0][0]) and not re.match(r'^c\.?\s', cells[0][0])
    if not starts and not lead_name:
        return None
    out = []
    bounds = ([-1] if lead_name else []) + starts + [len(rows)]
    if not lead_name and starts[0] > 0:
        out.append(as_table(rows[:starts[0]]))   # the end of the previous person's children
    for a, b in zip(bounds, bounds[1:]):
        k = a
        if a >= 0:
            out.append(f"__ENTRY_HDR__|{pretty_id(cells[a][0])}|{cells[a][1].lstrip('#').strip()}")
        k = a + 1
        out.append("__PERSON__|" + " ".join(cells[k]))
        k += 1
        while k < b and not re.match(r'^(?:c\.?|t\.)\s', cells[k][0] if cells[k] else "") and not CHILD_LINE_PAT.match(" ".join(cells[k])):
            if cells[k]:
                out.append(" ".join(cells[k]))
            k += 1
        if k < b:
            out.append(as_table(rows[k:b]))
    return [x for x in out if x]


def gen_number(code):
    m = re.match(r'^[A-Z]\s*(\d+)', code.strip())
    return int(m.group(1)) if m else None


def mark_child_codes(lines):
    """A real entry starts with a code and then a #parent reference or the person's name. A code with neither is a
    child's code from a children table the OCR broke into separate lines (name, code, name, code, …): mark it
    __CHILDCODE__ so it goes into the Children list instead of opening an empty card."""
    def next_item(i):
        j = i + 1
        while j < len(lines) and (not lines[j] or lines[j].startswith("__ORIG_PAGE__")):
            j += 1
        return j, (lines[j] if j < len(lines) else "")

    def is_name(x):
        return bool(x and (
            (re.match(r'^#{1,3}\s', x) and not PARENT_REF_PAT.match(x))
            or re.match(CAPS_NAME, x)
            or (x.startswith("<table") and split_entry_table(x))))

    def implied_parent(gid):
        """In generations 2-7 the parent's code is the child's minus its last digit: E 5-62-33 -> E 4-62-3."""
        m = re.match(r'^([A-Z])\s*(\d+)-([\d-]+)$', gid.strip())
        if not m or not 2 <= int(m.group(2)) <= 7:
            return ""
        rest = m.group(3)[:-1].rstrip("-")
        return f"{m.group(1)} {int(m.group(2)) - 1}" + (f"-{rest}" if rest else "")

    out, skip = [], set()
    card_gen = None          # generation of the card we're in
    for i, s in enumerate(lines):
        if i in skip:
            continue
        if s.startswith("__ENTRY_HDR__|"):
            _, gid, pref = s.split("|", 2)
            g = gen_number(gid)
            if not pref and card_gen and g and g <= card_gen:
                # same generation as the card we're in (or older): the next entry, whose heading and #parent the
                # OCR dropped, not a child of this one
                out.append(f"__ENTRY_HDR__|{gid}|{implied_parent(gid)}")
                card_gen = g
                continue
            if not pref:
                j, nxt = next_item(i)
                if nxt.startswith("__ENTRY_HDR__|"):
                    _, gid2, pref2 = nxt.split("|", 2)
                    k, after = next_item(j)
                    # "H 7-13-1122.5" / "H 6-13-112" / NAME: the second code is the parent (its "#" was lost)
                    if not pref2 and gen_number(gid2) and gen_number(gid) == gen_number(gid2) + 1 and is_name(after):
                        out.append(f"__ENTRY_HDR__|{gid}|{gid2}")
                        skip.add(j)
                        card_gen = gen_number(gid)
                        continue
                if not is_name(nxt):
                    out.append(f"__CHILDCODE__|{gid}")
                    continue
            card_gen = g
        out.append(s)
    return out


def is_structural_line(s, mode):
    if not s:
        return True
    if s.startswith(("<table", "<div", "__IMG_", "__ENTRY_HDR__", "__ORIG_PAGE__", '<p class="idx-letter')):
        return True
    if re.match(r'^#{1,3}\s+', s):
        return True
    if mode == "genealogy":
        if PARENT_REF_PAT.match(s) or GEN_ID_PAT.match(s) or GEN_AND_PARENT_PAT.match(s) or GEN_AND_NAME_PAT.match(s):
            return True
        if CHILD_LINE_PAT.match(s):
            return True
        if re.match(r'^(?:m\.?\b|w\b|h\b|c\.?\s|★|☆|\+|Δ|✠|\d{1,3}\.\s+[A-Z])', s):
            return True
        if re.match(CAPS_NAME, s) and len(s) < 75:
            return True
    if mode == "prose":
        if re.match(r'^(?:\([a-z]\)|[A-Z]\.\s)', s):
            return True
    return False


def should_join_lines(prev, curr, mode):
    if not prev or not curr:
        return False
    if prev.startswith(("<table", "<div", "__IMG_", "__ENTRY_HDR__", "__ORIG_PAGE__", "#")) or curr.startswith(("<table", "<div", "__IMG_", "__ENTRY_HDR__", "__ORIG_PAGE__", "#")):
        return False
    if re.search(r'[A-Za-z]{2,}-$', prev) and not prev.endswith(("—", "--")) and curr[0].islower():
        if not is_structural_line(curr, mode):
            return True
    if is_structural_line(prev, mode) or is_structural_line(curr, mode):
        return False
    if curr[0].islower() or curr[0] in ",.;:)]":
        return True
    if not re.search(r'[.!?:;”"\')]$', prev):
        if len(prev) >= 34 or prev.endswith(","):
            return True
        if re.search(r'\b(?:the|a|an|of|to|in|for|by|with|and|or|at|from|as|are|is|was|were|due|his|her|their|our|that|which|who|where|when|this|these|those)$', prev, re.I):
            return True
    if mode == "genealogy":
        if re.match(r'^(?:1[5-9]\d\d\b|Will\b|Born\b|Lived\b|Settled\b|Married\b|Buried\b|Pensioned\b|Served\b|Farmer|Merchant|Doctor|Minister|Lawyer|Teacher|Carpenter|Removed\b|Moved\b|Died\b|He\b|She\b|They\b|His\b|Her\b|In\s+1\d\d\d\b|At\s+)', curr):
            if len(prev) >= 35 or re.match(r'^(?:1[5-9]\d\d\b|Ran\b|Born\b|Lived\b|Settled\b|Marriage\b|★|☆)', prev):
                return True
        if len(prev) >= 42 and not re.match(r'^(?:Only\s+one|Children|Note:)', curr):
            return True
    return False


def join_wrapped_text(prev, curr):
    if re.search(r'[A-Za-z]{2,}-$', prev) and not prev.endswith(("—", "--")) and curr and curr[0].islower():
        return prev[:-1] + curr
    return prev + " " + curr


def build():
    raw = RAW_MD.read_text(encoding="utf-8")
    for pdf_page, wrong, right in PROOFREADING:
        n = raw.count(wrong)
        if n != 1:
            raise SystemExit(f"PROOFREADING (PDF page {pdf_page}): the OCR text appears {n} times, not once: {wrong[:60]!r}")
        raw = raw.replace(wrong, right)

    def drop_picture_text(m):
        page, body = int(m.group(1)), m.group(2)
        if page not in PICTURE_TEXT:
            return m.group(0)
        lines = body.split("\n")
        listed = PICTURE_TEXT[page]
        for gone in dict.fromkeys(listed):
            hits = [i for i, l in enumerate(lines) if l.strip() == gone]
            if len(hits) != listed.count(gone):
                raise SystemExit(f"PICTURE_TEXT (PDF page {page}): {gone!r} is on the page {len(hits)} times, "
                                 f"not {listed.count(gone)}")
            lines = [l for l in lines if l.strip() != gone]
        return f"<!-- Page {page} -->" + "\n".join(lines)
    raw = re.sub(r'<!-- Page (\d+) -->(.*?)(?=<!-- Page \d+ -->|\Z)', drop_picture_text, raw, flags=re.S)

    img_idx = 0
    def img_placeholder(m):
        nonlocal img_idx
        tok = f"__IMG_{img_idx:02d}__"
        img_idx += 1
        return tok

    raw = re.sub(
        r'<div[^>]*>\s*<img\b[^>]*src="[^"]+"[^>]*>\s*</div>|<img\b[^>]*src="[^"]+"[^>]*>',
        img_placeholder,
        raw
    )
    assert img_idx == 52, f"Expected 52 images, got {img_idx}"

    # Drop caps & targeted OCR corrections
    raw = raw.replace("__IMG_03__", "")
    raw = raw.replace(
        "O MY WIFE— WHO HAS PUT UP WITH ME AND MY PURSUIT OF GENEALOGY FOR OVER TWEN-OUR YEARS.",
        "To my wife—who has put up with me and my pursuit of genealogy for over twenty-four years."
    )
    raw = re.sub(r'__IMG_05__\s*WHILE\b', 'While', raw)
    raw = re.sub(r'__IMG_07__\s*HIS BOOK', 'This book', raw)
    raw = re.sub(r'__IMG_08__\s*ENEALOGY Has', 'Genealogy has', raw)
    raw = re.sub(r'__IMG_09__\s*I S T O R Y Tells', 'History tells', raw)
    raw = re.sub(r'__IMG_10__\s*RIGINALLY,\s*Most', 'Originally, most', raw)
    raw = re.sub(r'__IMG_11__\s*HUNTERDON Is', 'Hunterdon is', raw)
    raw = re.sub(r'__IMG_14__\s*HILE There', 'While there', raw)
    raw = re.sub(r'__IMG_15__\s*NOW ALL MEN', 'Know all men', raw)
    raw = raw.replace("__IMG_34__", "#")
    raw = raw.replace("__IMG_50__", 'B')
    raw = raw.replace("__IMG_51__", '<p class="idx-letter-heading">S</p>')

    raw = raw.replace("Richard and Penelope Princin) Stout.\n\n(Van Princeton) Stout.",
                      "Richard and Penelope (van Princin / Van Princeton) Stout.")
    raw = raw.replace("cal51O-pl593", "ca1510–p1593")
    raw = raw.replace("-pl805", "–p1805")
    raw = raw.replace("S H O U T", "STOUT")
    raw = raw.replace("THE EAGLE PRESS\n\nDover . . . . . Ohio", "The Eagle Press, Dover, Ohio")

    for idx in range(52):
        if idx not in KEEP_IDS:
            raw = raw.replace(f"__IMG_{idx:02d}__", "")

    # The AI OCR sometimes repeats a line ("Abia E 6-62-333.5" twice; the scan prints it once): drop exact repeats
    deduped, last = [], None
    for line in raw.split("\n"):
        st = line.strip()
        if st and st == last and not st.startswith(("<", "---", "#")):
            continue
        deduped.append(line)
        if st:
            last = st
    raw = "\n".join(deduped)

    parts = re.split(r'<!-- Page (\d+) -->', raw)
    pages = {int(parts[i]): parts[i+1].strip() for i in range(1, len(parts), 2)}

    if 537 in pages:
        pages[537] = re.sub(r'^#\s*German Ancestry\s*\n+IN THE\s*\n+PALATINATE TO BAVARIA\s*', '', pages[537], flags=re.I)
    if 815 in pages:
        pages[815] = re.sub(r'^(?:DD DEDD\s*\n+)?#\s*The STOUTS\s*\n+of the\s*\n+SHENANDOAH\s*', '', pages[815], flags=re.I)
    if 20 in pages:
        pages[20] = re.sub(r'^#\s*PREREVOLUTION GERMAN IMMIGRANTS\s*\n+#\s*at Philadelphia\s*', '## Pre-Revolutionary German Immigrants at Philadelphia\n\n', pages[20], flags=re.I)
    if 21 in pages:
        pages[21] = re.sub(r'^#\s*NATURALIZATIONS\s*\n+#\s*Philadelphia\s*\n+1740—1770\s*', '## Naturalizations at Philadelphia (1740–1770)\n\n', pages[21], flags=re.I)
    if 553 in pages:
        pages[553] = re.sub(r'^##\s*SECTION C JOHN GEORGE STAUDT\s*\n+', '', pages[553], flags=re.I)
        pages[553] = re.sub(r'^##\s*C 1 #VIa and A JOHANN GEORGE STAUDT 1713—1788', '## C 1\n\n#VIa and A\n\n## JOHANN GEORGE STAUDT 1713—1788', pages[553])

    stout_idx_start = 890
    for p in range(852, 929):
        if p in pages and "STOUT INDEX" in pages[p]:
            stout_idx_start = p
            break

    chapter_specs = [
        ("ch03_notes.xhtml", "Notes on Form of the Book", None, [13], "prose", "Introductory"),
        ("ch04_preface.xhtml", "Preface", None, list(range(14, 17)), "prose", "Introductory"),
        ("ch05_introduction.xhtml", "Introduction", None, list(range(17, 20)), "prose", "Introductory"),
        ("ch06_german_immigrants.xhtml", "Pre-Revolutionary German Immigrants & Naturalizations", "Philadelphia, 1739–1770", [20, 21], "prose", "Introductory"),
        ("ch07_professions.xhtml", "Analysis of Professions", None, [23, 24], "prose", "Introductory"),
        ("ch08_hunterdon.xhtml", "Hunterdon County, New Jersey", "With 1739 & 1776 Maps and Notes on Other States", list(range(25, 30)), "prose", "Introductory"),
        ("ch09_penelope.xhtml", "The Story of Penelope Stout", None, [31, 32], "prose", "Introductory"),
        ("ch10_will.xhtml", "Will of Richard Stout", None, [34], "prose", "Introductory"),
        ("ch11_richard_gen1_4.xhtml", "Richard Stout of New Jersey — Generations 1–4", "Origins in England & Early New Jersey (Orig. pp. 1–49)", list(range(35, 84)), "genealogy", "English Line"),
        ("ch12_richard_gen5.xhtml", "Richard Stout of New Jersey — Generation 5", "Orig. pp. 50–95", list(range(84, 130)), "genealogy", "English Line"),
        ("ch13_richard_gen6.xhtml", "Richard Stout of New Jersey — Generation 6", "Orig. pp. 96–176", list(range(130, 211)), "genealogy", "English Line"),
        ("ch14_richard_gen7.xhtml", "Richard Stout of New Jersey — Generation 7", "Orig. pp. 177–292", list(range(211, 327)), "genealogy", "English Line"),
        ("ch15_richard_gen8.xhtml", "Richard Stout of New Jersey — Generation 8", "Orig. pp. 293–403", list(range(327, 438)), "genealogy", "English Line"),
        ("ch16_richard_gen9_11.xhtml", "Richard Stout of New Jersey — Generations 9–11", "Orig. pp. 404–501", list(range(438, 536)), "genealogy", "English Line"),
        ("ch17_german_ancestry.xhtml", "German Ancestry in the Palatinate to Bavaria", None, list(range(537, 542)), "genealogy", "German & Allied Lines"),
        ("ch18_johann_jacob.xhtml", "Johann Jacob Staudt of Bucks County, Pa.", None, list(range(544, 553)), "genealogy", "German & Allied Lines"),
        ("ch19_john_george.xhtml", "John George Staudt", None, [553], "genealogy", "German & Allied Lines"),
        ("ch20_johann_mathias.xhtml", "Johann Mathias Staudt of Berks County, Pa.", "Bern and Heidelberg Townships", list(range(556, 561)), "genealogy", "German & Allied Lines"),
        ("ch21_johannes_stoudt.xhtml", "Johannes Stoudt of Schuylkill County, Pa.", "1702–1773", list(range(562, 569)), "genealogy", "German & Allied Lines"),
        ("ch22_johann_michael_1.xhtml", "Johann Michael Staudt of Berks County, Pa. — Part I", "1712–1776 (with Stoutsville & Pickaway Co. Maps)", list(range(570, 645)), "genealogy", "German & Allied Lines"),
        ("ch23_johann_michael_2.xhtml", "Johann Michael Staudt of Berks County, Pa. — Part II", "Continued (with Photos & German Regional Arms)", list(range(645, 715)), "genealogy", "German & Allied Lines"),
        ("ch24_peter_staudt.xhtml", "Peter Staudt of Bucks County & Ludwig Daniel Staudt", "Including Bosenbach German Ancestry", list(range(716, 756)), "genealogy", "German & Allied Lines"),
        ("ch25_johann_peter_northampton.xhtml", "Johann Peter Staut (Stout) of Northampton County, Pa.", "With Canal Dover Map, Finley Arms & Family Photos", list(range(758, 797)), "genealogy", "German & Allied Lines"),
        ("ch26_johann_peter_phila.xhtml", "Johann Peter Staudt of Philadelphia County, Pa.", "Northern Liberties, 1699–1777", list(range(798, 814)), "genealogy", "German & Allied Lines"),
        ("ch27_shenandoah.xhtml", "The Stouts of the Shenandoah", None, list(range(815, 834)), "genealogy", "German & Allied Lines"),
        ("ch28_nicholas_staudt.xhtml", "Nicholas Staudt of Ohio", "1809–1881", list(range(836, 844)), "genealogy", "German & Allied Lines"),
        ("ch29_john_staudt.xhtml", "John Staudt of Northampton County, Pa.", None, list(range(846, 848)), "genealogy", "German & Allied Lines"),
        ("ch30_index_general.xhtml", "General Index (Allied Families)", "Tap any page number to jump directly to that page", list(range(851, stout_idx_start)), "index", "Indexes"),
        ("ch31_index_stout.xhtml", "Stout Index", "Tap any page number to jump directly to that page", list(range(stout_idx_start, 929)), "index", "Indexes"),
    ]

    # Map every original book page 1..813 -> target href
    book_page_href = {}
    for fname, title, sub, pnums, mode, _ in chapter_specs:
        if mode == "genealogy":
            for sp in pnums:
                bp = sp - PAGE_OFFSET
                if 1 <= bp <= 813 and sp in pages and pages[sp].strip():
                    book_page_href[bp] = f"{fname}#p{bp}"

    for bp in range(1, 814):
        if bp not in book_page_href:
            for nxt in range(bp + 1, 815):
                if nxt in book_page_href:
                    book_page_href[bp] = book_page_href[nxt]
                    break
            if bp not in book_page_href:
                for prv in range(bp - 1, 0, -1):
                    if prv in book_page_href:
                        book_page_href[bp] = book_page_href[prv]
                        break

    def preprocess_chapter_lines(page_nums, mode):
        lines = []
        for p in page_nums:
            if p not in pages or not pages[p].strip():
                continue
            if mode == "genealogy":
                bp = p - PAGE_OFFSET
                if 1 <= bp <= 813:
                    lines.append(f"__ORIG_PAGE__|{bp}")
            for raw_line in pages[p].splitlines():
                s = raw_line.strip()
                if not s:
                    continue
                if any(pat.match(s) for pat in RUNNING_HEADER_PATTERNS):
                    continue
                if re.match(r'^\d{1,3}$', s) and mode != "index":
                    continue
                s = clean_inline(s)
                if not s:
                    continue
                lines.append(s)

        norm = []
        i = 0
        while i < len(lines):
            s = lines[i]
            if mode == "genealogy":
                # Merge split marriage lines (`m`/`iii`/`n` + `w`/`h`): a run of k marriage marks, then the
                # spouses in the same order
                mark_pat = r'^(?:m\.?|iii|n)(?:\s+[\d/ca.?-]+)?$'
                if re.match(mark_pat, s):
                    j = i
                    while j < len(lines) and re.match(mark_pat, lines[j]):
                        j += 1
                    k = j
                    while k < len(lines) and re.match(r'^(?:w|h)\b\s*\S', lines[k]):
                        k += 1
                    marks, spouses = lines[i:j], lines[j:k]
                    if spouses:
                        for n_, sp in enumerate(spouses):
                            mk = re.sub(r'^(?:iii|n)\b', 'm', marks[n_]) if n_ < len(marks) else "m"
                            norm.append(mk + " " + sp)
                        for extra in marks[len(spouses):]:
                            norm.append(re.sub(r'^(?:iii|n)\b', 'm', extra))
                        i = k
                        continue
                # a spouse with no marriage mark before it (the OCR dropped the "m")
                if re.match(r'^(?:w|h)\s+[A-Z]', s):
                    norm.append("m " + s)
                    i += 1
                    continue
                # Same-line "E 3-11 #E 2-1"
                m_gp = GEN_AND_PARENT_PAT.match(s)
                if m_gp:
                    gid = pretty_id(m_gp.group(1))
                    pref = m_gp.group(2).strip().lstrip("#").strip()
                    norm.append(f"__ENTRY_HDR__|{gid}|{pref}")
                    i += 1
                    continue
                # Same-line "## E 4-55-4 DAVID STOUT"
                m_gn = GEN_AND_NAME_PAT.match(s)
                if m_gn:
                    gid = pretty_id(m_gn.group(1))
                    pname = m_gn.group(2).strip()
                    norm.append(f"__ENTRY_HDR__|{gid}|")
                    norm.append(f"## {pname}")
                    i += 1
                    continue
                # 1-row 2-cell header table OR multi-row table starting with ID + #Parent
                if s.startswith("<table"):
                    m_ht = HEADER_TABLE_PAT.match(s)
                    if m_ht:
                        gid = pretty_id(m_ht.group(1))
                        pref = m_ht.group(2).strip().lstrip("#").strip()
                        norm.append(f"__ENTRY_HDR__|{gid}|{pref}")
                        i += 1
                        continue
                    hdr_tok, rest_tbl = split_leading_header_from_table(s)
                    if hdr_tok:
                        norm.append(hdr_tok)
                        norm.append(rest_tbl)
                        i += 1
                        continue
            norm.append(s)
            i += 1

        paired = []
        i = 0
        while i < len(norm):
            s = norm[i]
            if mode == "genealogy" and not PARENT_REF_PAT.match(s) and not s.startswith("__ENTRY_HDR__"):
                m_gid = GEN_ID_PAT.match(s)
                if m_gid:
                    gid = pretty_id(m_gid.group(1))
                    if i + 1 < len(norm) and PARENT_REF_PAT.match(norm[i+1]):
                        pref = PARENT_REF_PAT.match(norm[i+1]).group(1).strip()
                        paired.append(f"__ENTRY_HDR__|{gid}|{pref}")
                        i += 2
                        continue
                    if i + 2 < len(norm) and PARENT_REF_PAT.match(norm[i+2]) and not GEN_ID_PAT.match(norm[i+1]) and not norm[i+1].startswith(("__ORIG_PAGE__", "__ENTRY_HDR__")):
                        pref = PARENT_REF_PAT.match(norm[i+2]).group(1).strip()
                        paired.append(f"__ENTRY_HDR__|{gid}|{pref}")
                        paired.append(norm[i+1])
                        i += 3
                        continue
                    paired.append(f"__ENTRY_HDR__|{gid}|")
                    i += 1
                    continue
            paired.append(s)
            i += 1

        reflowed = []
        for s in paired:
            if reflowed and should_join_lines(reflowed[-1], s, mode):
                reflowed[-1] = join_wrapped_text(reflowed[-1], s)
            else:
                reflowed.append(s)
        return reflowed

    # PASS 1: Preprocess all chapters & collect ALL unique family-tree anchors
    preprocessed = {}
    gen_id_href = {}
    used_xml_ids = {}

    for fname, title, sub, pnums, mode, grp in chapter_specs:
        lines = preprocess_chapter_lines(pnums, mode)
        if mode == "genealogy":
            lines = mark_child_codes(lines)
        preprocessed[fname] = lines
        used_xml_ids[fname] = set()
        if mode == "genealogy":
            hdrs = []
            for s in lines:   # entries the OCR swallowed into a table count too
                hdrs.extend(x for x in (split_entry_table(s) or []) if x.startswith("__ENTRY_HDR__|")) if s.startswith("<table") else hdrs.append(s)
            for s in hdrs:
                if s.startswith("__ENTRY_HDR__|"):
                    _, gid, _ = s.split("|", 2)
                    cid = canonical_id(gid)
                    if cid and cid not in gen_id_href:
                        xml_id = f"id-{cid}"
                        if xml_id not in used_xml_ids[fname]:
                            gen_id_href[cid] = f"{fname}#{xml_id}"
                            used_xml_ids[fname].add(xml_id)

    tree_link_count = 0
    index_link_count = 0

    def resolve_tree_link(ref_text, label_prefix="", label_suffix=""):
        nonlocal tree_link_count
        raw_ref = ref_text.strip().lstrip("#").strip().rstrip(".")
        m = re.match(r'^([A-Z]\s*\d+(?:[-.]\d+)*|[IVX]{1,4}[a-z]?|[A-Z]\s*0)', raw_ref)
        if not m:
            return None
        cid = canonical_id(m.group(1))
        href = gen_id_href.get(cid)
        if not href and "." in cid:
            href = gen_id_href.get(cid.replace(".", "-", 1))
        if href:
            tree_link_count += 1
            disp = pretty_id(m.group(1))
            return f'<a class="tree-link" href="{href}">{html.escape(label_prefix + disp + label_suffix)}</a>'
        return None

    def linkify_page_numbers(text):
        nonlocal index_link_count
        escaped = html.escape(text, quote=False)
        def repl(m):
            nonlocal index_link_count
            num = int(m.group(1))
            suffix = m.group(2) or ""
            if 1 <= num <= 813 and num in book_page_href:
                index_link_count += 1
                return f'<a class="idx-link" href="{book_page_href[num]}">{num}{suffix}</a>'
            return m.group(0)
        return re.sub(r'(?<![0-9A-Za-z])(\d{1,3})(n)?(?![0-9A-Za-z])', repl, escaped)

    def format_single_child_line(s):
        clean = re.sub(r'^c\.?\s+', '', s.strip())
        m_ref = re.search(r'\s+([A-Z]\s*\d+(?:[-.]\d+)*\.?)\s*$', clean)
        ref_html = ""
        if m_ref:
            ref = m_ref.group(1)
            clean = clean[:m_ref.start()].strip()
            lnk = resolve_tree_link(ref, "", " →")
            ref_html = f' <span class="child-ref-wrap">{lnk}</span>' if lnk else f' <span class="child-ref-plain">{html.escape(pretty_id(ref))}</span>'
        clean = normalize_dates(clean)
        return f'<p class="single-child"><span class="field-label">Child:</span> {escape_preserving_tags(clean)}{ref_html}</p>'

    def render_children_card(tbl_html):
        rows = parse_table_rows(tbl_html)
        if not rows:
            return ""
        items_html = []
        has_real_child = False
        is_continuation = False

        for row in rows:
            non_empty = [clean_dot_leaders(txt) for txt, _ in row if txt.strip()]
            if not non_empty:
                continue
            joined_all = " ".join(non_empty).strip()
            if re.match(r'^Children\s*\(continued\):?$', joined_all, re.I):
                is_continuation = True
                continue

            if (len(non_empty) == 1 and re.fullmatch(r'#?[A-Z]\s*\d+(?:[-.]\d*)+\.?', non_empty[0])
                    and items_html and items_html[-1].startswith('  <li class="child-item">') and "child-ref" not in items_html[-1]
                    and "child-status" not in items_html[-1]):
                code = non_empty[0]
                lnk = None if re.search(r'[-.]$', code) else resolve_tree_link(code, "", " →")
                ref = (f' <span class="child-ref-wrap">{lnk}</span>' if lnk else
                       f' <span class="child-ref-plain">{html.escape(pretty_id(code))}</span>')
                items_html[-1] = items_html[-1][:-len("</li>")] + ref + "</li>"
                continue

            if len(non_empty) == 1:
                txt = non_empty[0]
                if re.match(r'^(?:m\.?\b|w\b|h\b)', txt):
                    if re.match(r'^(?:w|h)\s', txt):
                        txt = "m " + txt
                    sp_clean = re.sub(r'^m(?:\s*\.)?\s*(?:([^\swh.][^\s]*)\s+)?(?:w|h)\b\.?\s*',
                                      lambda m: f"Married {m.group(1)}, " if m.group(1) else "Married ",
                                      normalize_dates(txt))
                    sp_clean = re.sub(r'\s*\+\s*', ' — at ', sp_clean)
                    items_html.append(f'  <li class="{spouse_item_class(txt)}">{escape_preserving_tags(sp_clean)}</li>')
                elif re.match(r'^[ct]\.?\s+[A-Z]', txt) and len(txt) < 60:   # "c. Oliver Perry": a lone child
                    has_real_child = True
                    nm = normalize_dates(re.sub(r'^[ct]\.?\s+', '', txt))
                    items_html.append(f'  <li class="child-item"><span class="child-name">{escape_preserving_tags(nm)}</span></li>')
                else:
                    items_html.append(f'  <li class="child-note-item">{format_bio_inline_text(txt)}</li>')
                continue

            if (len(non_empty) >= 2 and re.match(r'^m\.?(?:\s+[\d/ca.?-]+)?$', non_empty[0])
                    and re.match(r'^(?:w|h)\b', non_empty[1])):
                mar = normalize_dates(non_empty[0] + " " + non_empty[1])
                mar = re.sub(r'^m(?:\s*\.)?\s*(?:([^\swh.][^\s]*)\s+)?(?:w|h)\b\.?\s*',
                             lambda m: f"Married {m.group(1)}, " if m.group(1) else "Married ", mar)
                extra = ""
                for cell in non_empty[2:]:
                    c = cell.strip()
                    lnk = resolve_tree_link(c, "", " →") if re.match(r'^#?[A-Z]\s*\d', c) else None
                    if lnk:
                        extra += f' <span class="child-ref-wrap">{lnk}</span>'
                    elif c.startswith("+"):
                        mar += " — at " + c.lstrip("+ ").strip()
                    else:
                        extra += f' <span class="child-status">({html.escape(normalize_dates(c))})</span>'
                items_html.append(f'  <li class="{spouse_item_class(non_empty[1])}">{escape_preserving_tags(mar)}{extra}</li>')
                continue

            last = non_empty[-1]
            if REF_CODE_CELL_PAT.match(last) or re.match(r'^#?[A-Z]\s*\d', last):
                left = " ".join(non_empty[:-1])
                right = last
            elif len(non_empty) == 2:
                left, right = non_empty[0], non_empty[1]
            else:
                if len(last) <= 16:
                    left = " ".join(non_empty[:-1])
                    right = last
                else:
                    left = " ".join(non_empty)
                    right = ""

            if right and re.fullmatch(r'(?:ca?\.?\s*)?\d{4}\s*[—–-]\s*(?:\d{4})?|[—–-]\s*(?:p|a|ca)?\s*\d{4}', right.strip()):
                left, right = f"{left} {right}", ""   # a date that the OCR put in the code column
            left = re.sub(r'\s{2,}', ' ', left).strip()
            left_clean = re.sub(r'^(?:c\.|t\.)\s+', '', left)
            left_clean = re.sub(r'^c\s+(?=[A-Z])', '', left_clean)
            left_clean = normalize_dates(left_clean)

            if re.match(r'^(?:m\.?\b|w\b|h\b)', left_clean):
                sp_clean = re.sub(r'^m(?:\s*\.)?\s*(?:([^\swh.][^\s]*)\s+)?(?:w|h)\b\.?\s*',
                                  lambda m: f"Married {m.group(1)}, " if m.group(1) else "Married ",
                                  left_clean)
                sp_clean = re.sub(r'\s*\+\s*', ' — at ', sp_clean)
                ref_html = ""
                if right:
                    lnk = resolve_tree_link(right, "", " →")
                    ref_html = f' <span class="child-ref-wrap">{lnk}</span>' if lnk else f' <span class="child-status">({html.escape(normalize_dates(right))})</span>'
                items_html.append(f'  <li class="{spouse_item_class(left_clean)}">{escape_preserving_tags(sp_clean)}{ref_html}</li>')
                continue

            has_real_child = True
            right_html = ""
            if right:
                r_low = re.sub(r'^[—–-]\s*', '', right.strip()).lower().rstrip(".")   # "—dy" is "dy"
                m_dc = re.fullmatch(r'[—–-]\s*(\d{4})\s+([A-Z]\s*\d+(?:[-.]\d+)+)', right.strip())
                if m_dc:   # "—1900 E 7-41-2433": a death year, then the code
                    left_clean += f" d. {m_dc.group(1)}"
                    right = r_low = m_dc.group(2)
                if r_low in ("dy", "d.y"):
                    right_html = ' <span class="child-status">— died young</span>'
                elif r_low in ("di", "d.i"):
                    right_html = ' <span class="child-status">— died in infancy</span>'
                elif r_low == "unmarried":
                    right_html = ' <span class="child-status">— unmarried</span>'
                elif r_low == "kia":
                    right_html = ' <span class="child-status">— killed in action</span>'
                else:
                    lnk = resolve_tree_link(right, "", " →")
                    if lnk:
                        right_html = f' <span class="child-ref-wrap">{lnk}</span>'
                    else:
                        right_html = f' <span class="child-ref-plain">{html.escape(pretty_id(right))}</span>'

            items_html.append(f'  <li class="child-item"><span class="child-name">{escape_preserving_tags(left_clean)}</span>{right_html}</li>')

        if not items_html:
            return ""
        lbl = "Children (continued)" if is_continuation else ("Children" if has_real_child else "Family")
        return f'<div class="children-box">\n<p class="children-label">{lbl}</p>\n<ul class="children-list">\n' + "\n".join(items_html) + '\n</ul>\n</div>'

    def render_index_table(tbl_html, seen_letters):
        rows = parse_table_rows(tbl_html)
        if not rows:
            return ""
        max_cols = max(sum(cs for _, cs in r) for r in rows)

        def make_letter_id(ch):
            ch = ch.upper()
            if ch not in seen_letters:
                seen_letters.add(ch)
                return f' id="idx-{ch}"'
            return ""

        if max_cols <= 2:
            out_lines = []
            for row in rows:
                cells = [clean_dot_leaders(txt) for txt, _ in row]
                if len(cells) == 1:
                    txt = cells[0].strip()
                    if txt == "Ⅶ":
                        txt = "M"
                    if re.fullmatch(r'[A-Z]', txt):
                        out_lines.append(f'<p class="idx-letter-heading"{make_letter_id(txt)}>{txt}</p>')
                    elif txt:
                        out_lines.append(f'<p class="idx-entry">{linkify_page_numbers(txt)}</p>')
                elif len(cells) >= 2:
                    name_c, pg_c = cells[0].strip(), cells[1].strip()
                    m_l = re.match(r'^([A-Z])[a-z]', name_c)
                    pid = make_letter_id(m_l.group(1)) if (m_l and m_l.group(1) not in seen_letters) else ""
                    sep = " — " if (name_c and pg_c) else ""
                    out_lines.append(f'<p class="idx-entry"{pid}><span class="idx-name">{linkify_page_numbers(name_c)}</span>{sep}<span class="idx-pgs">{linkify_page_numbers(pg_c)}</span></p>')
            return '<div class="idx-block">\n' + "\n".join(out_lines) + '\n</div>'

        grid = []
        for row in rows:
            expanded = []
            for txt, cs in row:
                expanded.append(clean_dot_leaders(txt))
                for _ in range(cs - 1):
                    expanded.append("")
            while len(expanded) < max_cols:
                expanded.append("")
            grid.append(expanded)

        # 1) in each row, a name whose pages the OCR put in the next cell gets them back ("— Patricia" | "806")
        pages_only = r'[\d,\s n—–-]+'
        for r in grid:
            for c in range(max_cols - 1):
                a, b = r[c].strip(), r[c+1].strip()
                if a and b and re.search(r'[A-Za-z]', a) and not re.search(r'\d', a) and re.fullmatch(pages_only, b):
                    r[c], r[c+1] = f"{a} {b}", ""
        # 2) the columns read top to bottom, as printed; a cell of only pages continues the entry above it
        entries = []
        for c in range(max_cols):
            for r in grid:
                val = r[c].strip()
                if val:
                    entries.append(val)

        merged = []
        for e in entries:
            if e == "Ⅶ":
                merged.append("__LETTER__M")
                continue
            if re.fullmatch(r'[A-Z]', e):
                merged.append(f"__LETTER__{e}")
                continue
            if merged and not merged[-1].startswith("__LETTER__") and re.match(r'^\d[\d,\s n-]*$', e):
                merged[-1] = merged[-1] + ", " + e
            else:
                merged.append(e)

        out_lines = []
        for m in merged:
            if m.startswith("__LETTER__"):
                ch = m[10:]
                out_lines.append(f'<p class="idx-letter-heading"{make_letter_id(ch)}>{html.escape(ch)}</p>')
            else:
                m_g = re.match(r'^(?:—\s*)?([A-Z])[a-z.]', m)
                pid = make_letter_id(m_g.group(1)) if (m_g and m_g.group(1) not in seen_letters and m != "STOUT") else ""
                out_lines.append(f'<p class="idx-entry"{pid}>{linkify_page_numbers(m)}</p>')
        return '<div class="idx-block">\n' + "\n".join(out_lines) + '\n</div>'

    def render_prose_table(tbl_html):
        rows = parse_table_rows(tbl_html)
        if not rows:
            return ""
        # Shorten verbose period column headers on the Professions table so it fits narrow phone screens!
        compact_hdrs = {
            "Pre-Revolutionary Period": "Pre-Rev.",
            "Revolutionary Period": "Rev.",
            "Post-Revolutionary Period": "Post-Rev.",
            "19th Century": "19th c.",
            "20th Century": "20th c.",
        }
        out = []
        for i, row in enumerate(rows):
            tag = "th" if i == 0 else "td"
            cells = []
            for txt, cs in row:
                label = clean_dot_leaders(txt)
                if i == 0:
                    label = compact_hdrs.get(label, label)
                cells.append(f'<{tag}' + (f' colspan="{cs}"' if cs > 1 else '') + f'>{escape_preserving_tags(label)}</{tag}>')
            out.append(f'<tr>{"".join(cells)}</tr>')
        return '<table class="prose-table">\n' + "\n".join(out) + '\n</table>'

    def render_figure(idx):
        """The picture and its caption drawn as one SVG graphic. Readers never split a single graphic across pages,
        so the caption always sits under its picture, and the graphic scales to fit the screen (see the CSS)."""
        cap = KEEP_IDS[idx]
        note = ILLUSTRATIONS[idx][2] if len(ILLUSTRATIONS[idx]) > 2 else ""
        w, h = jpeg_size(IMG_DIR / ILLUSTRATIONS[idx][1])
        fs = round(w * 0.036)                                   # caption size, relative to the picture's width
        lines = textwrap.wrap(cap, max(20, int(w / (fs * 0.5))))
        lh = round(fs * 1.3)
        top = h + round(fs * 0.6)
        y = top
        text = ""
        for t in lines:
            y += lh
            text += f'<tspan x="{w // 2}" y="{y - round(fs * 0.3)}">{html.escape(t)}</tspan>'
        note_svg = ""
        if note:
            nfs = round(fs * 0.82)
            nlh = round(nfs * 1.3)
            y += round(nfs * 0.4)
            for t in textwrap.wrap(note, max(24, int(w / (nfs * 0.5)))):
                y += nlh
                note_svg += f'<tspan x="{w // 2}" y="{y - round(nfs * 0.3)}">{html.escape(t)}</tspan>'
            note_svg = (f'<text class="fignote-svg" text-anchor="middle" font-size="{nfs}" '
                        f'fill="currentColor">{note_svg}</text>')
        H = y + round(fs * 0.3)
        alt = cap + (f". {note}" if note else "")
        printed = re.match(r'p(\d+)-', ILLUSTRATIONS[idx][1])      # the book page it's printed on ("p672-…")
        page_attr = f' data-page="{printed.group(1)}"' if printed else ""
        return (f'<div class="figure"{page_attr}><svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'class="figure-svg" role="img" aria-label="{html.escape(alt)}" viewBox="0 0 {w} {H}" '
                f'preserveAspectRatio="xMidYMid meet" width="100%">'
                f'<title>{html.escape(alt)}</title>'
                f'<image width="{w}" height="{h}" xlink:href="images/img_{idx:02d}.jpg"/>'
                f'<text class="figcaption-svg" text-anchor="middle" font-size="{fs}" font-style="italic" '
                f'fill="currentColor">{text}</text>{note_svg}</svg></div>')

    PART_LABELS = {"Introductory": "Introductory", "English Line": "The English Line",
                   "German & Allied Lines": "German &amp; Allied Lines", "Indexes": "Indexes"}

    def rejoin_around_figures(blocks):
        """An illustration printed on its own page lands mid-sentence ("the township of Hope-" [maps] "well from
        Hunterdon County"). Join the two halves of the paragraph and put the illustrations after it."""
        out, i = [], 0
        para = re.compile(r'^<p class="(?:prose|first-para)">(.*)</p>$', re.S)
        while i < len(blocks):
            b = blocks[i]
            m = para.match(b or "")
            j = i + 1
            between = []
            while j < len(blocks) and (blocks[j] or "").startswith(('<div class="figure"', '<p id="p')):
                between.append(blocks[j])
                j += 1
            nxt = para.match(blocks[j] or "") if j < len(blocks) else None
            if (m and between and any(x.startswith('<div class="figure"') for x in between) and nxt
                    and not re.search(r'[.!?:;”"’)]\s*$', m.group(1)) and re.match(r'^[a-z]', nxt.group(1))):
                first, second = m.group(1), nxt.group(1)
                joined = first[:-1] + second if first.endswith("-") else first + " " + second
                out.append(b[:b.index(">") + 1] + joined + "</p>")
                out.extend(between)
                i = j + 1
                continue
            out.append(b)
            i += 1
        return out

    def rejoin_cut_bios(blocks):
        """Join a biography paragraph that a picture cut mid-sentence to the paragraph that continues it."""
        out, i = [], 0
        while i < len(blocks):
            b = blocks[i] or ""
            if b.startswith('<p class="bio" data-cut="1">'):
                b = '<p class="bio">' + b[len('<p class="bio" data-cut="1">'):]
                j = i + 1
                while j < len(blocks) and (blocks[j] or "").startswith('<p id="p'):
                    j += 1
                nxt = blocks[j] if j < len(blocks) else ""
                if (nxt.startswith('<p class="bio">') and not re.search(r'[.!?:;”"’)]\s*</p>$', b)):
                    out.append(b[:-len("</p>")] + " " + nxt[len('<p class="bio">'):])
                    out.extend(blocks[i + 1:j])          # the page markers that were between them
                    i = j + 1
                    continue
            out.append(b)
            i += 1
        return out

    def render_chapter(fname, chapter_title, subtitle, mode, reflowed):
        blocks = []
        if chapter_title:
            sub_html = f'<p class="chapter-subtitle">{html.escape(subtitle)}</p>' if subtitle else ''
            part = PART_LABELS.get(next((c[5] for c in chapter_specs if c[0] == fname), ""), "")
            kicker = f'<p class="chapter-kicker">{part}</p>' if part else ''
            if " — " in chapter_title:          # "Richard Stout of New Jersey — Generation 5": the line above, the part big
                lead, main = chapter_title.split(" — ", 1)
                h1 = (f'<h1><span class="title-lead">{html.escape(lead)}</span>'
                      f'<span class="title-sep"> — </span><span class="title-main">{html.escape(main)}</span></h1>')
            else:
                h1 = f'<h1>{html.escape(chapter_title)}</h1>'
            blocks.append(f'<div class="chapter-header">{kicker}{h1}{sub_html}</div>')

        idx_bar_pos = None
        seen_letters = set()
        if mode == "index":
            idx_bar_pos = len(blocks)
            blocks.append("__AZ_BAR__")

        emitted_ids = set()
        first_checked = False
        first_prose_p = True
        in_person_card = False
        in_card_top = False
        card_start, card_ids = -1, ("", "")

        def close_card_top():
            nonlocal in_card_top
            if in_card_top:
                blocks.append('</div>')
                in_card_top = False

        pending_figures = []

        def close_card():
            nonlocal in_person_card
            close_card_top()
            if in_person_card:
                blocks.append('</div>')
                in_person_card = False
            blocks.extend(pending_figures)
            pending_figures.clear()

        queue, qi = list(reflowed), 0
        while qi < len(queue):
            s = queue[qi]
            qi += 1
            if not s:
                continue

            # a picture waiting for its entry to end goes in before a new section ("# Stout Graveyard …")
            if pending_figures and s.startswith("#") and not in_card_top:
                close_card()

            if s.startswith("__PERSON__|"):
                blocks.append(format_person_heading(s.split("|", 1)[1]))
                close_card_top()
                continue

            if mode == "genealogy" and s.startswith("<table"):
                parts = split_entry_table(s)
                if parts:
                    queue[qi:qi] = parts
                    continue

            if s.startswith("__ORIG_PAGE__|"):
                close_card_top()
                bp = s.split("|", 1)[1]
                # a print page break: "go to page" in readers uses the page list built from these (nav.xhtml)
                blocks.append(f'<p id="p{bp}" class="orig-page" epub:type="pagebreak" role="doc-pagebreak" '
                              f'aria-label="{bp}">orig. p. {bp} · scan p. {int(bp) + PAGE_OFFSET}</p>')
                continue

            if s.startswith("__CHILDCODE__|"):
                code = s.split("|", 1)[1]
                lnk = None if re.search(r'[-.]$', code) else resolve_tree_link(code, "", " →")
                ref = (f' <span class="child-ref-wrap">{lnk}</span>' if lnk else
                       f' <span class="child-ref-plain">{html.escape(pretty_id(code))}</span>')
                name = ""
                prev = blocks[-1] if blocks else ""
                m_prev = (re.fullmatch(r'<p class="bio">(.*)</p>', prev, re.S)
                          or re.fullmatch(r'<p class="single-child"><span class="field-label">Child:</span> (.*)</p>', prev, re.S))
                if m_prev and "child-ref" not in prev and len(m_prev.group(1)) < 70 \
                        and re.match(r'^(?:[A-Z][a-z]|son\b|dau|daughter\b|\(?[A-Z]\.)', m_prev.group(1)) \
                        and not re.search(r'\.\s+[A-Z][a-z]+\s', m_prev.group(1)):
                    name = m_prev.group(1)
                    blocks.pop()
                blocks.append(f'__CHILD__  <li class="child-item"><span class="child-name">{name}</span>{ref}</li>')
                continue

            if s.startswith("__ENTRY_HDR__|"):
                _, gid, pref = s.split("|", 2)
                cid = canonical_id(gid)
                # the book often prints a person's code twice (a small box, then the heading): if the card the first
                # copy opened is still empty, this one replaces it, keeping its anchor and parent link
                if in_person_card and in_card_top and len(blocks) == card_start + 3:
                    prev_gid, prev_pref = card_ids
                    prev_cid = canonical_id(prev_gid)
                    if prev_cid == cid or not cid:
                        del blocks[card_start:]
                        in_person_card = in_card_top = False
                        emitted_ids.discard(f"id-{prev_cid}")
                        gid, cid, pref = (gid if cid else prev_gid), (cid or prev_cid), (pref or prev_pref)
                close_card()
                card_start = len(blocks)
                card_ids = (gid, pref)
                id_attr = ""
                if cid and f"id-{cid}" not in emitted_ids and gen_id_href.get(cid) == f"{fname}#id-{cid}":
                    id_attr = f' id="id-{cid}"'
                    emitted_ids.add(f"id-{cid}")

                pref_html = ""
                if pref:
                    lnk = resolve_tree_link(pref, "↑ Parent: ", "")
                    if lnk:
                        pref_html = f' <span class="parent-wrap">{lnk}</span>'
                    else:
                        pref_html = f' <span class="parent-plain">↑ Parent: {html.escape(pretty_id(pref))}</span>'

                blocks.append(f'<div class="person-card"{id_attr}>')
                blocks.append('<div class="card-top">')
                blocks.append(f'<div class="card-meta"><span class="gen-badge">{html.escape(gid)}</span>{pref_html}</div>')
                in_person_card = True
                in_card_top = True
                continue

            m_img = re.fullmatch(r'__IMG_(\d{2})__', s)
            if m_img:
                idx = int(m_img.group(1))
                if idx in KEEP_IDS:
                    if in_person_card:
                        # a picture printed in the middle of an entry goes after the entry, which stays whole;
                        # the paragraph it cut ("1926 Graduate (BSc) US" | picture | "Naval Academy") is rejoined
                        pending_figures.append(render_figure(idx))
                        for k in range(len(blocks) - 1, -1, -1):
                            if blocks[k].startswith('<p class="bio">'):
                                blocks[k] = '<p class="bio" data-cut="1">' + blocks[k][len('<p class="bio">'):]
                                break
                            if not blocks[k].startswith('<p id="p'):
                                break
                    else:
                        close_card()
                        blocks.append(render_figure(idx))
                continue

            if "__IMG_" in s:
                s = re.sub(r'__IMG_(\d{2})__', lambda m: render_figure(int(m.group(1))) if int(m.group(1)) in KEEP_IDS else "", s)

            if s.startswith("<table"):
                if mode == "index":
                    blocks.append(render_index_table(s, seen_letters))
                elif mode == "prose":
                    blocks.append(render_prose_table(s))
                else:
                    blocks.append(render_children_card(s))
                continue

            if s.startswith('<div class="figure"'):
                close_card()
                blocks.append(s)
                continue

            if s.startswith('<p class="idx-letter-heading"'):
                m_l = re.search(r'>([A-Z])<', s)
                if m_l and m_l.group(1) not in seen_letters:
                    ch = m_l.group(1)
                    seen_letters.add(ch)
                    blocks.append(f'<p class="idx-letter-heading" id="idx-{ch}">{ch}</p>')
                else:
                    blocks.append(s)
                continue

            m_div = re.fullmatch(r'<div[^>]*>(.*)</div>', s)
            if m_div:
                inner = m_div.group(1).strip()
                if inner and mode == "genealogy" and re.match(r'^m\.?\s', inner):
                    close_card_top()
                    blocks.append(format_marriage_and_maybe_bio(inner))
                elif inner:
                    blocks.append(f'<p class="caption">{escape_preserving_tags(inner)}</p>')
                continue

            plain = re.sub(r'^#{1,3}\s*', '', s).strip()
            if not first_checked:
                first_checked = True
                if plain.lower() == (chapter_title or "").lower():
                    continue

            if mode == "genealogy":
                m_pr = PARENT_REF_PAT.match(s)
                if m_pr:
                    pref = m_pr.group(1).strip()
                    lnk = resolve_tree_link(pref, "↑ Parent: ", "")
                    blocks.append(f'<p class="parent-ref-line">{lnk if lnk else "↑ Parent: " + html.escape(pretty_id(pref))}</p>')
                    continue

            m_h = re.match(r'^(#{1,3})\s+(.+)$', s)
            if m_h:
                lvl = len(m_h.group(1))
                htxt = m_h.group(2).strip()
                if mode == "genealogy":
                    if re.match(r'^m\.?\b', htxt):
                        close_card_top()
                        blocks.append(format_marriage_and_maybe_bio(htxt))
                    elif re.match(r'^c\.?\s', htxt):
                        close_card_top()
                        blocks.append(format_single_child_line(htxt))
                    else:
                        blocks.append(format_person_heading(htxt))
                        close_card_top()
                else:
                    tag = "h2" if lvl <= 2 else "h3"
                    blocks.append(f'<{tag}>{escape_preserving_tags(htxt)}</{tag}>')
                    first_prose_p = True
                continue

            if mode == "genealogy":
                if (re.match(CAPS_NAME, s) and len(s) < 75 and not s.startswith(("THE ", "ONLY ", "NOTE"))) \
                        or (in_card_top and re.match(TITLE_NAME, s) and len(s) < 75):
                    blocks.append(format_person_heading(s))
                    close_card_top()
                    continue
                close_card_top()
                if re.match(r'^\d{1,3}\.\s+[A-Z]', s):
                    blocks.append(f'<p class="footnote">{escape_preserving_tags(normalize_dates(s))}</p>')
                    continue
                if re.match(r'^m\.?\b', s):
                    blocks.append(format_marriage_and_maybe_bio(s))
                    continue
                m_ch = CHILD_LINE_PAT.match(s) and re.match(r'^(?:[ct]\.\s+|\)\s*)?(.*?)\s+([A-Z]\s*\d+(?:[-.]\d*)+\.?)$', s)
                if m_ch:   # a child on a line of its own (a children table the OCR split up)
                    name = normalize_dates(m_ch.group(1))
                    code = m_ch.group(2)
                    # a code the OCR cut short ("E 4-52-", "E 4-52-5.") would link to the wrong person
                    lnk = None if re.search(r'[-.]$', code) else resolve_tree_link(code, "", " →")
                    ref = (f' <span class="child-ref-wrap">{lnk}</span>' if lnk else
                           f' <span class="child-ref-plain">{html.escape(pretty_id(m_ch.group(2)))}</span>')
                    blocks.append(f'__CHILD__  <li class="child-item"><span class="child-name">{escape_preserving_tags(name)}</span>{ref}</li>')
                    continue
                if re.match(r'^c\.?\s+', s):
                    blocks.append(format_single_child_line(s))
                    continue
                blocks.append(format_bio_paragraph(s))
            elif mode == "index":
                blocks.append(f'<p class="idx-note">{escape_preserving_tags(s)}</p>')
            else:
                cls = ' class="first-para"' if first_prose_p else ' class="prose"'
                first_prose_p = False
                blocks.append(f'<p{cls}>{escape_preserving_tags(s)}</p>')

        close_card()

        # gather runs of loose child lines into one Children list; a marriage between two of them is that child's
        grouped, run = [], []
        def flush():
            while run and not run[-1].startswith("__CHILD__"):
                tail = run.pop()   # a marriage after the last child belongs to the parent, as before
                grouped_tail.insert(0, tail)
            if run:
                def as_item(b):
                    role = re.match(r'<p class="marriage(?: spouse-(wife|husband))?">', b).group(1)
                    body = re.sub(r'^<p class="[^"]*">|</p>$', '', b)
                    body = re.sub(r'<span class="field-label">Married:?</span>\s*', 'Married ', body)
                    cls = "child-spouse-item" + (f" spouse-{role}" if role else "")
                    return f'  <li class="{cls}">{body}</li>'
                items = [b[len("__CHILD__"):] if b.startswith("__CHILD__") else as_item(b) for b in run]
                grouped.append('<div class="children-box">\n<p class="children-label">Children</p>\n<ul class="children-list">\n'
                               + "\n".join(items) + '\n</ul>\n</div>')
            run.clear()
        for b in blocks:
            grouped_tail = []
            if b.startswith("__CHILD__"):
                run.append(b)
            elif run and b.startswith('<p class="marriage') and b.count('<p') == 1:
                run.append(b)
            else:
                flush()
                grouped.extend(grouped_tail)
                grouped.append(b)
        grouped_tail = []
        flush()
        grouped.extend(grouped_tail)
        blocks = grouped

        if idx_bar_pos is not None:
            if seen_letters:
                letters_sorted = sorted(seen_letters)
                links = " ".join(f'<a href="#idx-{ch}">{ch}</a>' for ch in letters_sorted)
                blocks[idx_bar_pos] = f'<div class="az-bar">{links}</div>'
            else:
                blocks[idx_bar_pos] = ""

        if mode == "prose":
            blocks = rejoin_around_figures(blocks)
        blocks = rejoin_cut_bios(blocks)
        body_html = "\n".join(b for b in blocks if b)
        return f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head>
  <meta charset="utf-8"/>
  <title>{html.escape(chapter_title or "Stout & Allied Families")}</title>
  <link rel="stylesheet" type="text/css" href="styles/book.css"/>
</head>
<body>
{body_html}
</body>
</html>'''

    def extract_body(xhtml_str):
        m = re.search(r'<body>(.*)</body>', xhtml_str, re.S)
        return m.group(1) if m else ""

    chapters = []

    # 0. Full-bleed SVG Cover
    cover_xhtml = '''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">
<head>
  <meta charset="utf-8"/>
  <title>Cover</title>
  <style type="text/css">
    @page { margin: 0; padding: 0; }
    html, body { margin: 0; padding: 0; height: 100%; width: 100%; background: #142238; }
    div { height: 100%; width: 100%; text-align: center; }
    svg { width: 100%; height: 100%; }
  </style>
</head>
<body>
  <div>
    <svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" width="100%" height="100%" viewBox="0 0 832 1248" preserveAspectRatio="xMidYMid meet">
      <image width="832" height="1248" xlink:href="images/cover.jpg"/>
    </svg>
  </div>
</body>
</html>'''
    chapters.append(("cover.xhtml", "Cover", cover_xhtml, False))

    # 1. Title Page
    title_xhtml = '''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">
<head>
  <meta charset="utf-8"/>
  <title>Stout &amp; Allied Families</title>
  <link rel="stylesheet" type="text/css" href="styles/book.css"/>
</head>
<body>
  <div class="title-page">
    <p class="edition-tag">Reader&#x2019;s Edition</p>
    <h1 class="book-title">STOUT</h1>
    <p class="book-subtitle">&amp; Allied Families</p>
    <p class="title-meta">Volume One · 1951</p>
    <hr class="ornament-rule"/>
    <p class="book-author">Herald F. Stout</p>
    <p class="book-author-sub">Captain, United States Navy</p>
    <p class="colophon-small">Originally printed by The Eagle Press, Dover, Ohio</p>
  </div>
</body>
</html>'''
    chapters.append(("ch01_title.xhtml", "Title Page", title_xhtml, True))

    # 1b. Clickable In-Book Contents
    toc_groups = [
        ("Front Matter &amp; Introductory", [
            ("ch02_front_matter.xhtml", "Dedication, Acknowledgment, Symbols &amp; Bibliography"),
        ] + [(fn, html.escape(t)) for fn, t, _, _, _, grp in chapter_specs if grp == "Introductory"]),
        ("The English Line (by Generation)", [(fn, html.escape(t)) for fn, t, _, _, _, grp in chapter_specs if grp == "English Line"]),
        ("German &amp; Allied Lines", [(fn, html.escape(t)) for fn, t, _, _, _, grp in chapter_specs if grp == "German & Allied Lines"]),
        ("Clickable Indexes", [(fn, html.escape(t)) for fn, t, _, _, _, grp in chapter_specs if grp == "Indexes"]
                              + [("ch32_people_a.xhtml", "Index of People")]),
    ]
    toc_body_parts = [
        '<div class="chapter-header"><h1>Contents</h1><p class="chapter-subtitle">Interactive Reader&#x2019;s Edition</p></div>',
        '<div class="readers-note"><p class="first-para"><strong>Navigating this edition:</strong> Tap any chapter below, tap any <strong>Child (→)</strong> or <strong>Parent (↑)</strong> code inside a family entry to walk up and down the Stout family tree, or tap any page number in the Indexes to jump directly to that page.</p></div>',
    ]
    for grp_title, grp_items in toc_groups:
        toc_body_parts.append(f'<h2 class="toc-group">{grp_title}</h2>')
        toc_body_parts.append('<ul class="toc-list">')
        for href, label in grp_items:
            toc_body_parts.append(f'  <li><a href="{href}">{label}</a></li>')
        toc_body_parts.append('</ul>')

    inbook_toc_xhtml = f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">
<head>
  <meta charset="utf-8"/>
  <title>Contents</title>
  <link rel="stylesheet" type="text/css" href="styles/book.css"/>
</head>
<body>
{chr(10).join(toc_body_parts)}
</body>
</html>'''
    chapters.append(("ch01b_toc.xhtml", "Contents", inbook_toc_xhtml, True))

    # 2. Front Matter (2-column phone-safe symbol guide!)
    ack_body = extract_body(render_chapter("ack", "Acknowledgment", None, "prose", preprocess_chapter_lines([8, 9], "prose")))
    bib_body = extract_body(render_chapter("bib", "Source Bibliography", None, "prose", preprocess_chapter_lines([12], "prose")))

    symbols_html = '''<div class="chapter-header"><h1>Guide to Original Abbreviations</h1><p class="chapter-subtitle">Expanded into plain English throughout this edition</p></div>
<table class="sym-table">
  <tr><td class="sym-key">c. / ca</td><td>circa (about)</td></tr>
  <tr><td class="sym-key">bpt</td><td>baptized</td></tr>
  <tr><td class="sym-key">before / p</td><td>prior to date</td></tr>
  <tr><td class="sym-key">after / a</td><td>after date</td></tr>
  <tr><td class="sym-key">dy / di</td><td>died young / died in infancy</td></tr>
  <tr><td class="sym-key">kia</td><td>killed in action</td></tr>
  <tr><td class="sym-key">(R)</td><td>Revolutionary War service</td></tr>
  <tr><td class="sym-key">Twp. / co.</td><td>township / county</td></tr>
  <tr><td class="sym-key">?</td><td>contested; generally accepted</td></tr>
</table>'''

    front_xhtml = f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">
<head>
  <meta charset="utf-8"/>
  <title>Front Matter</title>
  <link rel="stylesheet" type="text/css" href="styles/book.css"/>
</head>
<body>
  <div class="dedication">
    <h2>Dedication</h2>
    <p class="first-para"><em>To my wife—who has put up with me and my pursuit of genealogy for over twenty-four years.</em></p>
  </div>
  <hr class="section-rule"/>
  {ack_body}
  <hr class="section-rule"/>
  {symbols_html}
  <hr class="section-rule"/>
  {bib_body}
</body>
</html>'''
    chapters.append(("ch02_front_matter.xhtml", "Dedication, Symbols & Bibliography", front_xhtml, True))

    for fname, title, sub, pnums, mode, _ in chapter_specs:
        chapters.append((fname, title, render_chapter(fname, title, sub, mode, preprocessed[fname]), True))

    # Reader aids (scripts/reader_aids.py): names for headless cards, ancestry lines, the Index of People
    genealogy = {f: x for f, _, x, _ in chapters if any(f == c[0] and c[4] == "genealogy" for c in chapter_specs)}
    enriched, people_entries, aids_report = add_reader_aids(genealogy)
    chapters = [(f, t, enriched.get(f, x), toc) for f, t, x, toc in chapters]

    def plain_page(title, body):
        return f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">
<head>
  <meta charset="utf-8"/>
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" type="text/css" href="styles/book.css"/>
</head>
<body>
{body}
</body>
</html>'''
    people_files = people_index_files(people_entries, plain_page)
    assert people_files[0][0] == "ch32_people_a.xhtml", people_files[0][0]
    for i, (f, t, x) in enumerate(people_files):
        chapters.append((f, t, x, i == 0))

    # Phone + Kindle Colorsoft Responsive Stylesheet (Day, Sepia, and Dark-mode safe!)
    book_css = '''/* Responsive Kindle Colorsoft + Mobile Phone Stylesheet
   Inherits user font family & size; safe in Day, Sepia, and Dark modes. */
body {
  margin: 0;
  padding: 0 0.25em;
  line-height: 1.5;
  overflow-wrap: break-word;
  word-wrap: break-word;
}

a {
  color: #1f4b82;
  text-decoration: underline;
}

/* Title Page */
.title-page {
  text-align: center;
  text-indent: 0;
  margin: 10% 0 0 0;
  padding: 0;
}
.title-page p, .title-page h1 {
  text-align: center;
  text-indent: 0;
  margin-left: 0;
  margin-right: 0;
}
.edition-tag {
  font-size: 0.78em;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: #8b6324;
  margin: 0 0 1em 0;
  text-indent: 0;
  text-align: center;
  padding-left: 0.16em;
}
.book-title {
  font-size: 2.15em;
  letter-spacing: 0.1em;
  /* letter-spacing also follows the last letter: the same space before the first keeps the word centred */
  padding: 0 0 0 0.1em;
  color: #1f4b82;
  margin: 0 0 0.15em 0;
  font-weight: bold;
  text-align: center;
  text-indent: 0;
}
.book-subtitle {
  font-size: 1.3em;
  font-style: italic;
  margin: 0 0 0.8em 0;
  text-indent: 0;
  text-align: center;
}
.title-meta {
  font-size: 0.86em;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  opacity: 0.78;
  margin: 0.5em 0 1.2em 0;
  text-indent: 0;
  text-align: center;
  padding-left: 0.12em;
}
.ornament-rule {
  border: none;
  border-top: 2px solid #8b6324;
  width: 28%;
  margin: 1.2em auto;
}
.book-author {
  font-size: 1.18em;
  letter-spacing: 0.05em;
  font-weight: bold;
  color: #1f4b82;
  margin: 0.9em 0 0.2em 0;
  text-indent: 0;
  text-align: center;
}
.book-author-sub {
  font-size: 0.9em;
  font-style: italic;
  margin: 0 0 2em 0;
  text-indent: 0;
  text-align: center;
}
.colophon-small {
  font-size: 0.78em;
  opacity: 0.72;
  margin-top: 2.5em;
  text-indent: 0;
  text-align: center;
}

/* Reader's Note & In-Book TOC (thumb-friendly on phone screens!) */
.readers-note {
  border-left: 3px solid #8b6324;
  padding: 0.45em 0.85em;
  margin: 0.6em 0 1.1em 0;
  font-size: 0.9em;
}
.readers-note p {
  margin: 0;
  text-align: left;
  text-indent: 0;
}
h2.toc-group {
  font-size: 0.86em;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  color: #8b6324;
  margin: 1.1em 0 0.4em 0;
  border-bottom: 1px solid #c9bea8;
  padding-bottom: 0.2em;
}
ul.toc-list {
  list-style: none;
  margin: 0 0 0.7em 0;
  padding: 0;
  page-break-inside: auto;
}
ul.toc-list li {
  margin: 0.42em 0;
  padding: 0.08em 0;
  line-height: 1.35;
}
ul.toc-list a {
  color: #1f4b82;
  text-decoration: none;
}

.dedication {
  text-align: center;
  margin: 2em 0.8em;
}
.dedication h2 {
  color: #1f4b82;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  font-size: 0.92em;
}
.dedication p {
  text-align: center;
  text-indent: 0;
}

/* Chapter Openers: a part label, a large title between rules, the subtitle, and a fleuron */
.chapter-header {
  text-align: center;
  margin: 2.2em 0 1.8em 0;
  page-break-before: always;
  page-break-after: avoid;
}
.chapter-header::after {
  content: "❦";
  display: block;
  font-size: 1.3em;
  line-height: 1;
  color: #8b6324;
  margin-top: 0.55em;
}
.chapter-kicker {
  font-size: 0.74em;
  letter-spacing: 0.22em;
  text-transform: uppercase;
  color: #8b6324;
  margin: 0 0 0.9em 0;
  text-indent: 0;
  text-align: center;
}
.chapter-header h1 {
  font-size: 1.9em;
  line-height: 1.2;
  color: #1f4b82;
  margin: 0 0 0.45em 0;
  padding: 0.45em 0;
  border-top: 3px double #8b6324;
  border-bottom: 3px double #8b6324;
  font-weight: bold;
  letter-spacing: 0.02em;
  -webkit-hyphens: manual;
  hyphens: manual;
}
.chapter-header h1 .title-lead {
  display: block;
  font-size: 0.5em;
  font-weight: normal;
  font-variant: small-caps;
  letter-spacing: 0.1em;
  margin-bottom: 0.3em;
}
.chapter-header h1 .title-sep {
  display: none;
}
.chapter-header h1 .title-main {
  display: block;
}
.chapter-subtitle {
  font-size: 0.9em;
  font-style: italic;
  opacity: 0.8;
  margin: 0;
  text-align: center;
  text-indent: 0;
}

.section-rule {
  border: none;
  border-top: 1px solid #bdb7aa;
  width: 40%;
  margin: 1.6em auto;
}

h2 {
  font-size: 1.1em;
  color: #1f4b82;
  margin: 1.15em 0 0.35em 0;
  page-break-after: avoid;
}
h3 {
  font-size: 1em;
  margin: 0.85em 0 0.25em 0;
  page-break-after: avoid;
}

/* Book Prose (auto-hyphenated so narrow phone screens never get white rivers!) */
p.prose {
  margin: 0 0 0.32em 0;
  text-indent: 1.2em;
  text-align: left;
  -webkit-hyphens: auto;
  hyphens: auto;
  orphans: 2;
  widows: 2;
}
p.first-para {
  margin: 0 0 0.32em 0;
  text-indent: 0;
  text-align: left;
  -webkit-hyphens: auto;
  hyphens: auto;
  orphans: 2;
  widows: 2;
}

/* Subtle original-book page marker (target for index jumps) */
p.orig-page {
  font-size: 0.68em;
  opacity: 0.58;
  text-align: right;
  text-indent: 0;
  margin: 0.8em 0 0.1em 0;
  page-break-after: avoid;
}

/* Table-free Person Cards (scales fluidly from 360px phones to 7" Kindle!) */
.person-card {
  margin: 1.1em 0 1.35em 0;
  padding-top: 0.65em;
  border-top: 1px solid #b8c2cf;
}
.card-top {
  page-break-inside: avoid;
  break-inside: avoid;
  page-break-after: avoid;
  break-after: avoid;
}
.card-meta {
  margin: 0 0 0.25em 0;
  line-height: 1.6;
  page-break-after: avoid;
  break-after: avoid;
}
.gen-badge {
  font-weight: bold;
  font-size: 0.8em;
  letter-spacing: 0.04em;
  color: #ffffff;
  background-color: #1f4b82;
  padding: 0.14em 0.48em;
}
.parent-wrap, .parent-plain {
  font-size: 0.84em;
  margin-left: 0.55em;
}
.parent-plain { opacity: 0.72; }
.parent-ref-line {
  font-size: 0.84em;
  margin: 0.15em 0 0.25em 0;
  text-indent: 0;
}
a.tree-link {
  color: #1f4b82;
  text-decoration: none;
  font-weight: bold;
  padding: 0.08em 0.12em;
}
h2.person-name {
  font-size: 1.12em;
  font-weight: bold;
  color: #1f4b82;
  margin: 0.2em 0 0.3em 0;
  line-height: 1.28;
  page-break-after: avoid;
}
.life-dates {
  font-weight: normal;
  font-size: 0.88em;
  opacity: 0.78;
}
.rev-badge {
  font-size: 0.7em;
  font-weight: bold;
  letter-spacing: 0.04em;
  color: #8b6324;
  border: 1px solid #8b6324;
  padding: 0.05em 0.32em;
  margin-left: 0.25em;
}
.field-label {
  font-weight: bold;
}
p.marriage {
  margin: 0.2em 0 0.4em 0;
  text-indent: 0;
  text-align: left;
}
p.bio {
  margin: 0.25em 0 0.45em 0;
  text-indent: 0;
  text-align: left;
  -webkit-hyphens: auto;
  hyphens: auto;
  orphans: 2;
  widows: 2;
}
p.single-child {
  margin: 0.35em 0 0.45em 0;
  padding-left: 0.7em;
  border-left: 2px solid #9aa8ba;
  text-indent: 0;
  text-align: left;
}

/* Reflowable Children List */
.children-box {
  margin: 0.55em 0 0.65em 0;
  padding: 0.25em 0 0.25em 0.75em;
  border-left: 2px solid #9aa8ba;
}
p.children-label {
  font-size: 0.8em;
  font-weight: bold;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: #8b6324;
  margin: 0 0 0.3em 0;
  text-indent: 0;
  page-break-after: avoid;
}
ul.children-list {
  list-style: none;
  margin: 0;
  padding: 0;
}
li.child-item {
  margin: 0.35em 0;
  padding: 0;
  line-height: 1.48;
}
li.child-spouse-item {
  margin: 0.04em 0 0.32em 0.9em;
  font-size: 0.92em;
  font-style: italic;
  opacity: 0.85;
}
li.child-note-item {
  margin: 0.2em 0 0.25em 0.5em;
  font-size: 0.88em;
  opacity: 0.85;
}
.child-ref-wrap {
  font-size: 0.86em;
  margin-left: 0.35em;
  white-space: nowrap;
}
.child-ref-plain {
  font-size: 0.84em;
  opacity: 0.68;
  margin-left: 0.35em;
  white-space: nowrap;
}
.child-status {
  font-size: 0.88em;
  font-style: italic;
  opacity: 0.75;
}

p.footnote {
  font-size: 0.84em;
  opacity: 0.82;
  margin: 0.3em 0;
  padding-left: 0.7em;
  border-left: 2px solid #c9bea8;
  text-indent: 0;
  text-align: left;
}
sup {
  font-size: 0.72em;
  line-height: 0;
  vertical-align: super;
}

/* Compact phone-safe tables (used ONLY for Symbols & Analysis of Professions) */
table.sym-table, table.prose-table {
  width: 100%;
  border-collapse: collapse;
  margin: 0.5em 0 0.9em 0;
  font-size: 0.86em;
}
table.sym-table td, table.prose-table td, table.prose-table th {
  text-align: left;
  vertical-align: top;
  padding: 0.28em 0.25em;
  border-bottom: 1px solid #c8cdd4;
}
table.prose-table {
  font-size: 0.74em;
}
table.prose-table th {
  font-weight: bold;
  color: #1f4b82;
  border-bottom: 2px solid #1f4b82;
}
table.sym-table td.sym-key {
  font-weight: bold;
  color: #1f4b82;
  width: 28%;
}

/* Thumb-friendly Clickable Index & A-Z Jump Bar */
.az-bar {
  text-align: center;
  font-size: 0.95em;
  line-height: 2.1;
  margin: 0.4em 0 1em 0;
  padding: 0.45em 0.25em;
  border-top: 1px solid #b8c2cf;
  border-bottom: 1px solid #b8c2cf;
}
.az-bar a {
  color: #1f4b82;
  font-weight: bold;
  text-decoration: none;
  padding: 0.15em 0.32em;
  display: inline-block;
}
p.idx-note {
  font-size: 0.86em;
  font-style: italic;
  opacity: 0.8;
  margin: 0.4em 0 0.8em 0;
  text-indent: 0;
}
.idx-block { margin: 0.3em 0 0.8em 0; }
p.idx-entry {
  margin: 0.22em 0;
  padding: 0.1em 0 0.22em 0;
  border-bottom: 1px solid #d8dde4;
  font-size: 0.9em;
  line-height: 1.65;
  text-indent: 0;
  text-align: left;
}
p.idx-letter-heading {
  font-weight: bold;
  font-size: 1.2em;
  color: #1f4b82;
  margin: 0.95em 0 0.3em 0;
  padding-bottom: 0.15em;
  border-bottom: 2px solid #8b6324;
  text-indent: 0;
  page-break-after: avoid;
}
a.idx-link {
  color: #1f4b82;
  text-decoration: underline;
  padding: 0.08em 0.12em;
}

/* Illustrations & Maps */
div.figure {
  text-align: center;
  text-indent: 0;
  margin: 1.2em 0;
  page-break-inside: avoid;
  break-inside: avoid;
}
svg.figure-svg {
  /* one graphic: the picture with its caption under it. Readers keep a graphic on one page, scaled to fit. */
  display: block;
  width: 100%;
  height: auto;
  max-height: 85vh;
  margin: 0 auto;
}
text.figcaption-svg, text.fignote-svg {
  font-family: Georgia, "Iowan Old Style", Palatino, serif;
  opacity: 0.8;
}
p.ancestry {
  font-size: 0.82em;
  opacity: 0.85;
  text-indent: 0;
  margin: 0.15em 0 0.5em 0;
  line-height: 1.5;
}
p.ancestry a.tree-link {
  white-space: nowrap;
}
span.people-code {
  font-size: 0.8em;
  opacity: 0.7;
  white-space: nowrap;
}
span.people-note {
  font-size: 0.85em;
  font-style: italic;
  opacity: 0.75;
}
p.figcaption, p.caption {
  font-size: 0.84em;
  font-style: italic;
  opacity: 0.78;
  text-align: center;
  text-indent: 0;
  margin: 0.35em 0 0 0;
}
'''

    toc_entries = [(fname, title) for fname, title, _, in_toc in chapters if in_toc]
    nav_items = "\n".join(f'      <li><a href="{fname}">{html.escape(title)}</a></li>' for fname, title in toc_entries)
    # every printed page that has a marker of its own, in reading order
    page_targets = []
    for f, _, x, _ in chapters:
        page_targets += [(int(n), f) for n in re.findall(r'<p id="p(\d+)" class="orig-page"', x)]
    page_list_items = "\n".join(f'      <li><a href="{f}#p{n}">{n}</a></li>' for n, f in page_targets)
    nav_xhtml = f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">
<head>
  <meta charset="utf-8"/>
  <title>Table of Contents</title>
  <link rel="stylesheet" type="text/css" href="styles/book.css"/>
</head>
<body>
  <nav epub:type="toc" id="toc">
    <h1>Contents</h1>
    <ol>
{nav_items}
    </ol>
  </nav>
  <nav epub:type="page-list" id="page-list" hidden="hidden">
    <h2>Pages of the 1951 edition</h2>
    <ol>
{page_list_items}
    </ol>
  </nav>
</body>
</html>'''

    book_uid = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_DNS, "stout-and-allied-families-readers-edition-1951"))
    ncx_points = "\n".join(
        f'''    <navPoint id="navPoint-{i+1}" playOrder="{i+1}">
      <navLabel><text>{html.escape(title)}</text></navLabel>
      <content src="{fname}"/>
    </navPoint>'''
        for i, (fname, title) in enumerate(toc_entries)
    )
    toc_ncx = f'''<?xml version="1.0" encoding="utf-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
  <head>
    <meta name="dtb:uid" content="{book_uid}"/>
    <meta name="dtb:depth" content="1"/>
    <meta name="dtb:totalPageCount" content="0"/>
    <meta name="dtb:maxPageNumber" content="0"/>
  </head>
  <docTitle><text>Stout &amp; Allied Families</text></docTitle>
  <navMap>
{ncx_points}
  </navMap>
</ncx>'''

    manifest_items = [
        '    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
        '    <item id="css" href="styles/book.css" media-type="text/css"/>',
        '    <item id="cover-image" href="images/cover.jpg" media-type="image/jpeg" properties="cover-image"/>',
    ]
    for idx in sorted(KEEP_IDS):
        manifest_items.append(f'    <item id="img_{idx:02d}" href="images/img_{idx:02d}.jpg" media-type="image/jpeg"/>')

    spine_items = []
    for i, (fname, _, xhtml_text, _) in enumerate(chapters):
        cid = "cover" if fname == "cover.xhtml" else f"ch_{i:02d}"
        props = ' properties="svg"' if "<svg" in xhtml_text else ""   # the cover and the illustrations are SVG
        manifest_items.append(f'    <item id="{cid}" href="{fname}" media-type="application/xhtml+xml"{props}/>')
        spine_items.append(f'    <itemref idref="{cid}"/>')

    content_opf = f'''<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="BookId" xml:lang="en">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="BookId">{book_uid}</dc:identifier>
    <dc:title>Stout &amp; Allied Families</dc:title>
    <dc:creator id="creator">Herald F. Stout</dc:creator>
    <meta refines="#creator" property="role" scheme="marc:relators">aut</meta>
    <meta refines="#creator" property="file-as">Stout, Herald F.</meta>
    <dc:language>en</dc:language>
    <dc:date>1951</dc:date>
    <dc:publisher>The Eagle Press, Dover, Ohio (Reader&#x2019;s Edition)</dc:publisher>
    <dc:description>Volume One of Stout &amp; Allied Families by Captain Herald F. Stout, United States Navy (1951). Responsive Kindle &amp; Mobile Reader&#x2019;s Edition with decoded plain-English entries, table-free person cards, interactive Parent/Child family-tree links, clickable Table of Contents, linked Index, and restored upright maps and family photographs.</dc:description>
    <meta property="dcterms:modified">{datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}</meta>
    <dc:source>Stout &amp; Allied Families, Volume One. Dover, Ohio: The Eagle Press, 1951. Scan: Internet Archive, stoutalliedfamil00stou (Allen County Public Library Genealogy Center).</dc:source>
    <meta property="schema:accessMode">textual</meta>
    <meta property="schema:accessMode">visual</meta>
    <meta property="schema:accessModeSufficient">textual</meta>
    <meta property="schema:accessModeSufficient">textual,visual</meta>
    <meta property="schema:accessibilityFeature">tableOfContents</meta>
    <meta property="schema:accessibilityFeature">index</meta>
    <meta property="schema:accessibilityFeature">printPageNumbers</meta>
    <meta property="schema:accessibilityFeature">pageNavigation</meta>
    <meta property="schema:accessibilityFeature">structuralNavigation</meta>
    <meta property="schema:accessibilityFeature">alternativeText</meta>
    <meta property="schema:accessibilityFeature">readingOrder</meta>
    <meta property="schema:accessibilityFeature">displayTransformability</meta>
    <meta property="schema:accessibilityHazard">none</meta>
    <meta property="schema:accessibilitySummary">Reflowable text that follows the reader's font, size and colour settings. Headings mark every chapter and person; the contents, the book's two indexes and an Index of People link to the text; the printed page numbers of the 1951 edition are marked and listed for "go to page". The 20 illustrations (maps, photographs, coats of arms) have their captions as text alternatives; the maps' details are not described in text.</meta>
    <meta name="cover" content="cover-image"/>
  </metadata>
  <manifest>
{chr(10).join(manifest_items)}
  </manifest>
  <spine toc="ncx">
{chr(10).join(spine_items)}
  </spine>
  <guide>
    <reference type="cover" title="Cover" href="cover.xhtml"/>
    <reference type="toc" title="Contents" href="ch01b_toc.xhtml"/>
  </guide>
</package>'''

    container_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>'''

    OUT_EPUB.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT_EPUB, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", container_xml, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/content.opf", content_opf, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/nav.xhtml", nav_xhtml, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/toc.ncx", toc_ncx, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/styles/book.css", book_css, compress_type=zipfile.ZIP_DEFLATED)
        zf.write(COVER_SRC, "OEBPS/images/cover.jpg", compress_type=zipfile.ZIP_DEFLATED)
        for idx in sorted(KEEP_IDS):
            zf.write(IMG_DIR / ILLUSTRATIONS[idx][1], f"OEBPS/images/img_{idx:02d}.jpg", compress_type=zipfile.ZIP_DEFLATED)
        for fname, _, content, _ in chapters:
            zf.writestr(f"OEBPS/{fname}", content, compress_type=zipfile.ZIP_DEFLATED)

    print(f"Built {OUT_EPUB} ({OUT_EPUB.stat().st_size / 1024 / 1024:.2f} MB)")
    print(f"  Unique family-tree entry anchors : {len(gen_id_href):,}")
    print(f"  Interactive Parent/Child links   : {tree_link_count:,}")
    print(f"  Interactive Index page links     : {index_link_count:,}")
    print(f"  Cards named from parent's list   : {aids_report['named_from_parent']:,} ({aids_report['still_unnamed']} still unnamed)")
    print(f"  Ancestry lines                   : {aids_report['ancestry_lines']:,}")
    print(f"  Index of People entries          : {len(people_entries):,}")


if __name__ == "__main__":
    build()
