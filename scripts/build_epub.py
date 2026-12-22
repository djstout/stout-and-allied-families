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
    # Missing names batch (PDF 428, 433, 439, 448, 468, 654, 692)
    (428, 'E 8-64-171 #E 7-64-2251\n\nm 1/23/1916 w Edna Murphy 1899—', 'E 8-64-171 #E 7-64-2251\n\nCHARLES VINCENT STOUT 1888—\n\nm 1/23/1916 w Edna Murphy 1899—'),
    (428, 'E 8-64-202 #E 7-64-3212\n\nm 9/25/1910 w Alma Johnston 1885— + Wood co., W.Va.\n\nFarmer at Long Bottom, O.\n\nc. Orville\n\nNorton\n\nEdytha\n\nE 9-64-205\n\nE 9-64-206\n\nE 9-64-206.5', 'E 8-64-202 #E 7-64-3212\n\nGUSTINE SPENCER STOUT 1875—\n\nm 9/25/1910 w Alma Johnston 1885— + Wood co., W.Va.\n\nFarmer at Long Bottom, O.\n\nc. Orville E 9-64-205\n\nNorton E 9-64-206\n\nEdytha E 9-64-206.5'),
    (428, 'm 4/8/1909 w Ethel M. Parker 1887—\n\nChester Meigs co. Ohio\n\n✠ Chester, Meigs co., Ohio', 'm 4/8/1909 w Ethel M. Parker 1887—\n\n+ Chester, Meigs co., Ohio'),
    (433, '☆15 December 1933 at Nelsonville, O.\n\nc. Nora May 1874—1896 unmarried Charles Leslie 1880— E 9-64-423\n\nE 8-64-287 #E 7-64-6122\n\nm 12/24/1879', '✠15 December 1933 at Nelsonville, O.\n\nc. Nora May 1874—1896 unmarried\n\nCharles Leslie 1880— E 9-64-423\n\nE 8-64-287 #E 7-64-6122\n\nEDWARD M. STOUT 1857—\n\nm 12/24/1879'),
    (439, 'c. Gardner S.  \nGeraldine  \nWalter  \nE 10-11-065  \nE 10-11-065.5  \nE 10-11-066  \n  \nE 9-11-063  \nERNEST J. STOUT 1891—  \nm  \nw Bessie Russell  \n☆2 March 1891 in Yamhill co., Ore.  \nc. Virginia Mae 1916—  \nFrances Ellen 1918—  \nJanet  \nHelen  \nE 10-11-068.5  \nE 10-11-068.6  \nE 10-11-068.7  \nE 10-11-068.8  \n  \nE 9-11-101  \nWESLEY B. STOUT  \nm  \n1888 w Mary E. Lord  \n  \nc. Richard Weslord  \nE 10-11-101  \n  \nE 9-12-071  \nISAAC ROSS STOUT 1884—  \nm 9/1/1909  \n☆16 March 1884 at Alledonia, Belmont co., O. Attended Mt. Wilson College and University of Louisville. Teacher Louisville and later in Newark, N. J., schools. 1938 Lived Bloomfield, N. J.  \nc. Harriet Elizabeth 1910—  \nE 10-12-070.5  \n  \nE 9-21-022  \nJOSEPH SUYDAM STOUT 1846—1904  \nm  \n1868 w Julia Frances Purdy 300 1846—1922  \n+ St. Pauls Ch., New York City  \n☆27 December 1846 in New York City. Broker and banker. President, Shoe & Leather Bank, later merged with Chase National. Founder brokerage firm of Stout & Co. Director N.Y. Gas Co., American Banknote Co.; trustee Wesleyan University and Brooklyn Hospital. ☆New York City. △Wood-lawn Cemetery.  \n  \nc. Newton Ewell 1869—1925  \nJoseph Suydam, Jr. 1875—1922  \nAndrew Varick 1872—  \nArthur Purdy 1885—  \nE 10-21-021  \nE 10-21-022  \nE 10-21-023  \nE 10-21-024', 'c. Gardner S. E 10-11-065\n\nGeraldine E 10-11-065.5\n\nWalter E 10-11-066\n\nE 9-11-063 #E 8-11-071\n\nERNEST J. STOUT 1891—\n\nm w Bessie Russell\n\n☆2 March 1891 in Yamhill co., Ore.\n\nc. Virginia Mae 1916— E 10-11-068.5\n\nFrances Ellen 1918— E 10-11-068.6\n\nJanet E 10-11-068.7\n\nHelen E 10-11-068.8\n\nE 9-11-101 #E 8-11-221\n\nWESLEY B. STOUT\n\nm 1888 w Mary E. Lord\n\nc. Richard Weslord E 10-11-101\n\nE 9-12-071 #E 8-12-071\n\nISAAC ROSS STOUT 1884—\n\nm 9/1/1909 w Maude Lewis 1884— + Le Mars, Iowa\n\n☆16 March 1884 at Alledonia, Belmont co., O. Attended Mt. Wilson College and University of Louisville. Teacher Louisville and later in Newark, N. J., schools. 1938 Lived Bloomfield, N. J.\n\nc. Harriet Elizabeth 1910— E 10-12-070.5\n\nE 9-21-022 #E 8-21-001\n\nJOSEPH SUYDAM STOUT 1846—1904\n\nm 1868 w Julia Frances Purdy $ ^{300} $ 1846—1922\n\n+ St. Pauls Ch., New York City\n\n☆27 December 1846 in New York City. Broker and banker. President, Shoe & Leather Bank, later merged with Chase National. Founder brokerage firm of Stout & Co. Director N.Y. Gas Co., American Banknote Co.; trustee Wesleyan University and Brooklyn Hospital. ✠New York City. △Wood-lawn Cemetery.\n\nc. Newton Ewell 1869—1925 E 10-21-021\n\nJoseph Suydam, Jr. 1875—1922 E 10-21-022\n\nAndrew Varick 1872— E 10-21-023\n\nArthur Purdy 1885— E 10-21-024'),     # OCR dropped all 4 parent codes, Maude Lewis, and stacked children codes
    (448, 'E 9-41-169-5\n\n4E 8-41-212\n\nE 9-41-162.5 #E 8-41-212', 'E 9-41-162.5 #E 8-41-212'),     # ghost duplicate of Sylvia Stout's header
    (468, '### JOHN W. STOUT 1872—1932\n\nJOHN W. STOCK 1872—1932\n\nm 8/25/1895 w Thaddie York 1870—1923\n\n+ Randolph co., N. C.\n\nm 8/25/1923 w Phaddle York 1876—1923\n\n+ Randolph co., N. C.', '### JOHN W. STOUT 1872—1932\n\nm 8/25/1895 w Thaddie York 1870—1923\n\n+ Randolph co., N. C.'),     # duplicate heading and garbled duplicate first marriage
    (468, 'Arnie Newton 1899—\n\nMontie 1901—\n\nEarl R.\n\nWade Theodore 1912—\n\nm 5/17/1934 w Mozelle Brown 1914—\n\nE 10-41-361\n\nE 10-41-361.5\n\nE 10-41-362\n\nE 10-41-363\n\nE 9-41-394\n\nE 8-41-345\n\nJOEL WILEY STOUT 1883—1933\n\nm W. M. E.\n\n☆7 April 1883. ✠22 August 1933. △Parks Cross Roads Cemetery, Randolph co., N. C.\n\nc. child 1913—di\n\nE 9-41-396\n\n#E 8-41-345\n\n## E 9-41-396 ED STOUT\n\n## m w', 'Arnie Newton 1899— E 10-41-361\n\nMontie 1901— E 10-41-361.5\n\nEarl R. E 10-41-362\n\nWade Theodore 1912— E 10-41-363\n\nm 5/17/1934 w Mozelle Brown 1914— + Randolph co., N. C.\n\nE 9-41-394 #E 8-41-345\n\nJOEL WILEY STOUT 1883—1933\n\nm w M____ E. ____\n\n☆7 April 1883. ✠22 August 1933. △Parks Cross Roads Cemetery, Randolph co., N. C.\n\nc. child 1913—di\n\nE 9-41-396 #E 8-41-345\n\nED STOUT\n\nm w'),
    (654, '### G 6-11-43O.6', '### G 6-11-430.6'),
    (654, 'c Pearl\n\nm\n\nHazel\n\nm\n\nm\n\nm\n\nm\n\nh Samuel Young\n\nh Earnest Justice 1886-1919\n\nh ........... Bruney (sep)\n\nh Frank Harvey\n\nBernice 1897-1924\n\nno issue\n\nBessie 1897-1927\n\nm 1922 h Clarence Valentine 1898-\n\nBessie\n\nm h Otis Stein', 'c Pearl\n\nm h Samuel Young\n\nHazel\n\nm h Earnest Justice 1886-1919\n\nm h ........... Bruney (sep)\n\nm h Frank Harvey\n\nBernice 1897-1924 no issue\n\nm 1922 h Clarence Valentine 1898-\n\nBessie\n\nm h Otis Stein'),     # OCR scrambled Pearl/Hazel husbands and hallucinated Bessie 1897-1927
    (692, 'c Charles Wilson 1925-\n\nCarolyn 1929-\n\nDonald Ray 1934-\n\nG 8-11-525\n\nG 8-11-525.5\n\nG 8-11-526\n\n#G 6-11-531\n\n\n\nG 7-11-5310.5    #G 6-11-531\n\n## Anna Elsie Stout 1900-1945\n\nAnita Lisle Stout 1905-1945', 'c Charles Wilson 1925- G 8-11-525\n\nCarolyn 1929- G 8-11-525.5\n\nDonald Ray 1934- G 8-11-526\n\nG 7-11-5310.5 #G 6-11-531\n\n## Anna Elsie Stout 1900-1945'),     # stray #G 6-11-531 and garbled duplicate heading
    (692, 'G 7-II-53II\n\n#G 6-11-531', 'G 7-11-5311 #G 6-11-531'),
    # Years-that-differ batch (PDF 58, 214, 406, 504, 667, 772)
    (58, "<tr><td style='text-align: center; word-wrap: break-word;'>c.</td><td style='text-align: center; word-wrap: break-word;'>Margaret 1758—1850</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-10.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>m 11/21/1777 h Peter La Tourette</td><td style='text-align: center; word-wrap: break-word;'>+ Hunterdon c</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>James 1758—1815</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-1</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Catrena 1768—</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-11.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Garret 1769—1836</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-1</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Elizabeth 1772—</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-12</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>m 7/12/1795 h Peter Bennet</td><td style='text-align: center; word-wrap: break-word;'>+ Somerset c</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Benjamin 1775—</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-1</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>John Vroom 1779—1859</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-1</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Peter 1781—1872</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-1</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Janettje 1782—1857</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-15</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>m h Jesse Jannings</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Brachje 1787—1864</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-15</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>m h Stephen Van Allen</td><td style='text-align: center; word-wrap: break-word;'>Fonda, N.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Cornelius 1790—di</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Ritcherd 1792—1819</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Cornelius 1793—1867</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-</td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>c.</td><td style='text-align: center; word-wrap: break-word;'>Margaret 1758—1850</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-10.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>m 11/21/1777 h Peter La Tourette</td><td style='text-align: center; word-wrap: break-word;'>+ Hunterdon co.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>James 1758—1815</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-11</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Catrena 1768—</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-11.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Garret 1769—1836</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-12</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Elizabeth 1772—</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-12.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>m 7/12/1795 h Peter Bennet</td><td style='text-align: center; word-wrap: break-word;'>+ Somerset co.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Benjamin 1775—</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-13</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>John Vroom 1779—1859</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-14</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Peter 1781—1872</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-15</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Janettje 1782—1857</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-15.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>m h Jesse Jannings</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Brachje 1787—1864</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-15.6</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>m h Stephen Van Allen</td><td style='text-align: center; word-wrap: break-word;'>Fonda, N. Y.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Cornelius 1790—di</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Ritcherd 1792—1819</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-16</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Cornelius 1793—1867</td><td style='text-align: center; word-wrap: break-word;'>E 5-32-17</td></tr>"),     # right margin clipped in binding; digits confirmed from entries on pp. 57-59
    (58, '1787 Received $1500 i father&#x27;s will. See Lib. 29, p 249, N. J. wills. ✠ 30 April 1825', '1787 Received $1500 in father&#x27;s will. See Lib. 29, p 249, N. J. wills. ✠ 30 April 1827'),     # right margin clipped in binding
    (214, 'Wilbur Zimmer 1869—1928 E 8-12-071', 'Wilbur Zimran 1860—1938 E 8-12-071'),
    (406, 'Henry Isaiah 1883—\n\nJoseph Duerson 1886—1944\n\nMary Letitia 1887—1943\n\nRebecca Jane 1893—1906\n\nE 9-62-221\n\nE 9-62-222\n\nE 9-62-222.5', 'Henry Isaiah 1883— E 9-62-221\n\nJoseph Duerson 1886—1944 E 9-62-222\n\nMary Letitia 1887—1943 E 9-62-222.5\n\nRebecca Jane 1893—1906'),     # stacked codes shifted onto wrong children
    (504, 'm 9/17/1893 w Sarah Catherine Baker 1877—1926\n\nDenver, Col.\n\nDenver, Col.\n\nm · · · 1929 w Jenny V. White-Mahaffy 1877—\n\nLos Angeles, Calif.\n\nLos Angeles, Calif.\n\nLos Angeles, Calif.', 'm 9/17/1893 w Sarah Catherine Baker 1877—1926 Denver, Col.\n\nm 1929 w Jenny V. White-Mahaffy 1877— Los Angeles, Calif.'),     # duplicated place lines
    (667, 'c Raymond Ford 1897-\n\nDelta Bell 1900-\n\nFreda 1905-1938\n\nDora 1893-1894\n\nG 7-12-5231\n\nG 7-12-5231.5\n\nG 7-12-5231.6', 'c Raymond Ford 1897- G 7-12-5231\n\nDelta Bell 1900- G 7-12-5231.5\n\nFreda 1905-1938 G 7-12-5231.6\n\nDora 1893-1894'),     # stacked codes shifted onto wrong children
    (772, "## William Henry Stoudt 1826-1917\n\n## w Sabina Euret 1825—1904\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>W Sabina Euret 1825-1904</td>", "## William Henry Stoudt 1826-1917\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>w Sabina Euret 1825-1904</td>"),     # duplicate wife line
    (772, 'Northampton co., Pa. ✈ 13 January 1917.', 'Northampton co., Pa. ✠ 13 January 1917.'),
    (384, 'c. Ward Guy 1902—Thomas Lionel, Jr.\n\n+ Johnson co., Ill.\n\nE 9-54-255\n\nE 9-54-256\n\n## E 8-54-111\n\n#E 7-54-4383\n\n(JAMES) CLAUDE STOUT 1883—m 9/22/1902 w Della Dean 1885—', 'c. Ward Guy 1902— E 9-54-255\n\nThomas Lionel, Jr. E 9-54-256\n\n## E 8-54-111 #E 7-54-4383\n\n(JAMES) CLAUDE STOUT 1883—\n\nm 9/22/1902 w Della Dean 1885— + Johnson co., Ill.'),     # OCR merged two children and merged heading with marriage
    # Names-that-differ batch (gutter-clipped codes, shifted/stacked children, OCR typos)
    (42, "Seymour ca1712—</td><td style='text-align: center; word-wrap: break-word;'>E 4-25-</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Rebecca</td><td style='text-align: center; word-wrap: break-word;'>E 4-25-2</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Elizabeth</td><td style='text-align: center; word-wrap: break-word;'>E 4-25-2</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Mary</td><td style='text-align: center; word-wrap: break-word;'>E 4-25-2</td></tr>", "Seymour ca1712—</td><td style='text-align: center; word-wrap: break-word;'>E 4-25-2</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Rebecca</td><td style='text-align: center; word-wrap: break-word;'>E 4-25-2.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Elizabeth</td><td style='text-align: center; word-wrap: break-word;'>E 4-25-2.6</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Mary</td><td style='text-align: center; word-wrap: break-word;'>E 4-25-2.7</td></tr>"),     # right margin clipped in binding
    (46, 'c. Johnathan 1715—1811 E 4-52-\n\n. Johnathan 1715—1811 E 4-52-\n\nHezekiah no issu\n\nm w Smith\n\nm w Sorter (Both widows\n\n1773 Settled in Monongahela Valley, (W.) Va.\n\nBenjamin 1736—1788 E 4-52-\n\nNathaniel E 4-52-\n\nEzekiel —1795 E 4-52-\n\nHosea E 4-52-\n\nMary —1764 E 4-52-5.\n\nHannah E 4-52-5.\n\nm h David Ollivent (Olliphant)\n\nSarah E 4-52-5.', 'c. Johnathan 1715—1811 E 4-52-1\n\nHezekiah no issue\n\nm w Smith\n\nm w Sorter (Both widows)\n\n1773 Settled in Monongahela Valley, (W.) Va.\n\nBenjamin 1736—1788 E 4-52-2\n\nNathaniel E 4-52-3\n\nEzekiel —1795 E 4-52-4\n\nHosea E 4-52-5\n\nMary —1764 E 4-52-5.5\n\nHannah E 4-52-5.6\n\nm h David Ollivent (Olliphant)\n\nSarah E 4-52-5.7'),     # right margin clipped in binding; duplicate Johnathan line
    (48, 'c. Johnathan 1727—1798</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-</td></tr><tr><td colspan="2">Andrew 1728—1807</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-</td></tr><tr><td colspan="2">Hannah 1730—</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-2.</td></tr><tr><td colspan="2">James</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-</td></tr><tr><td colspan="2">Mary 1749—1834</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-3.</td></tr><tr><td style=\'text-align: center; word-wrap: break-word;\'>m</td><td style=\'text-align: center; word-wrap: break-word;\'>1770 h David Hunt</td><td style=\'text-align: center; word-wrap: break-word;\'></td></tr><tr><td style=\'text-align: center; word-wrap: break-word;\'>m</td><td style=\'text-align: center; word-wrap: break-word;\'>h John Chamberlain</td><td style=\'text-align: center; word-wrap: break-word;\'></td></tr><tr><td colspan="2">David</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-</td></tr><tr><td colspan="2">Elizabeth</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-4.</td></tr><tr><td colspan="2">Anna</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-4.</td></tr><tr><td style=\'text-align: center; word-wrap: break-word;\'>m</td><td style=\'text-align: center; word-wrap: break-word;\'>h Timothy Merrill</td><td style=\'text-align: center; word-wrap: break-word;\'></td></tr><tr><td colspan="2">Sarah</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-4.</td></tr>', 'c. Johnathan 1727—1798</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-1</td></tr><tr><td colspan="2">Andrew 1728—1807</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-2</td></tr><tr><td colspan="2">Hannah 1730—</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-2.5</td></tr><tr><td colspan="2">James</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-3</td></tr><tr><td colspan="2">Mary 1749—1834</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-3.5</td></tr><tr><td style=\'text-align: center; word-wrap: break-word;\'>m</td><td style=\'text-align: center; word-wrap: break-word;\'>1770 h David Hunt</td><td style=\'text-align: center; word-wrap: break-word;\'></td></tr><tr><td style=\'text-align: center; word-wrap: break-word;\'>m</td><td style=\'text-align: center; word-wrap: break-word;\'>h John Chamberlain</td><td style=\'text-align: center; word-wrap: break-word;\'></td></tr><tr><td colspan="2">David</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-4</td></tr><tr><td colspan="2">Elizabeth</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-4.5</td></tr><tr><td colspan="2">Anna</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-4.6</td></tr><tr><td style=\'text-align: center; word-wrap: break-word;\'>m</td><td style=\'text-align: center; word-wrap: break-word;\'>h Timothy Merrill</td><td style=\'text-align: center; word-wrap: break-word;\'></td></tr><tr><td colspan="2">Sarah</td><td style=\'text-align: center; word-wrap: break-word;\'>E 4-55-4.7</td></tr>'),     # right margin clipped in binding
    (52, "<tr><td style='text-align: center; word-wrap: break-word;'>c. Benjamin</td><td style='text-align: center; word-wrap: break-word;'>—1806</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 4-73-</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Mary</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 4-73-1.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Jacob</td><td style='text-align: center; word-wrap: break-word;'>—1810</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 4-73-</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Rebecca</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 4-73-2.</td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>c. Benjamin</td><td style='text-align: center; word-wrap: break-word;'>—1806</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 4-73-1</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Mary</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 4-73-1.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Jacob</td><td style='text-align: center; word-wrap: break-word;'>—1810</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 4-73-2</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Rebecca</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 4-73-2.5</td></tr>"),     # right margin clipped in binding
    (56, 'c. David ca1720—1764 E 5-21-2\n\nE 4-22-1 #E 3-2\n\n## WILLEM STOUT 1707—\n\nc. Benjamin 1745—1821 E 5-22-1\n\nE 4-24-1 #E 3-2\n\nJAMES STOUT —1760\n\nJames Bicei 1765\n\nm w\n\nLived at Shrewsbury, N. J. Will proved 31 January 1760: Li G, p 215, Monmouth co., N. J. wills. Son John, exec.\n\nc. John 1735—1791 E 5-24-\n\nMary no surviving iss\n\nm h Thomas Potter⁴⁰ —1782\n\nLived Dover Twp., Monmouth co., N. J.\n\nPenelope E 5-24-11\n\ndaughter E 5-24-11', 'c. David ca1720—1764 E 5-21-21\n\nE 4-22-1 #E 3-22\n\n## WILLEM STOUT 1707—\n\nc. Benjamin 1745—1821 E 5-22-11\n\nE 4-24-1 #E 3-24\n\nJAMES STOUT —1760\n\nm w\n\nLived at Shrewsbury, N. J. Will proved 31 January 1760: Lib. G, p 215, Monmouth co., N. J. wills. Son John, exec.\n\nc. John 1735—1791 E 5-24-11\n\nMary no surviving issue\n\nm h Thomas Potter⁴⁰ —1782\n\nLived Dover Twp., Monmouth co., N. J.\n\nPenelope E 5-24-11.5\n\ndaughter E 5-24-11.6'),     # right margin clipped in binding; garbled duplicate line "James Bicei 1765"
    (73, 'E 4-61-5\n\nE 3-61\n\n## OBEDIAH STOUT', 'E 4-61-5 #E 3-61\n\n## OBEDIAH STOUT'),     # dropped # before E 3-61
    (102, 'Will am 1792—\n\nCornelia\n\nm\n\nW ________ Parke\n\nE 6-52-225\n\nE 6-52-225.5\n\nh Abraham Dereman\n\nVienna, N. J.\n\nE 5-52-23 #E 4-52-2\n\n## HEZEKIAH STOUT\n\nREZERMAN STOCK\n\nin 10/29/1789', 'William 1792— E 6-52-225\n\nCornelia E 6-52-225.5\n\nm h Abraham Dereman Vienna, N. J.\n\nE 5-52-23 #E 4-52-2\n\n## HEZEKIAH STOUT\n\nm 10/29/1789'),     # OCR split "William", stacked codes, duplicated heading as "REZERMAN STOCK"
    (105, "<tr><td style='text-align: center; word-wrap: break-word;'>1. George</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-55-251</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>w. Emma</td><td style='text-align: center; word-wrap: break-word;'>unmarried</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>John R.</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-53-233</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Sutphin</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-53-234</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Samuel</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-53-234.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Mary</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-53-234.5</td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>c. George</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-53-231</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>w Emma</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>John R.</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>unmarried</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Sutphin</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-53-233</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Samuel</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-53-234</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Mary</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-53-234.5</td></tr>"),     # right column shifted one row up; E 6-53-231 misread as E 6-55-251
    (140, '<tr><td colspan="2">Lived Springfield, O. Husband from Devonshire, Eng.</td><td rowspan="3">E 7-32-1123</td></tr><tr><td colspan="2">John 1829—1913</td></tr><tr><td colspan="2">Margaret 1832—di</td></tr>', '<tr><td colspan="2">Lived Springfield, O. Husband from Devonshire, Eng.</td><td></td></tr><tr><td colspan="2">John 1829—1913</td><td>E 7-32-1123</td></tr><tr><td colspan="2">Margaret 1832—di</td><td></td></tr>'),     # rowspan shifted John's code onto Rachel's bio note
    (165, 'E 6-53-233 #E 5-53-23\n\n## SUTPHIN STOUT\n\nc. John Webster 1851—1904 E 7-53-2331\n\nE 6-53-234\n\n#E 5-53-23\n\n## SAMUÉL STOUT', 'E 6-53-233 #E 5-53-23\n\n## SUTPHIN STOUT\n\nm w Margaret Sinclair\n\nc. John Webster 1851—1904 E 7-53-2331\n\nE 6-53-234 #E 5-53-23\n\n## SAMUEL STOUT'),
    (165, 'c. Kate Annetta 1866—di William Harvey 1869— E 7-53-2411', 'c. Kate Annetta 1866—di\n\nWilliam Harvey 1869— E 7-53-2411'),
    (178, 'E 6-55-325.3 #E 5-55-32\n\nNACMI STOUT\n\nm h Amos Gibbons\n\nm h Amos Gibbons', 'E 6-55-325.3 #E 5-55-32\n\nNAOMI STOUT\n\nm h Amos Gibbons'),
    (181, 'c. Francis (Frank)\n\nJacob B.\n\nDavid Wilmot\n\nm 1865 h Amos Sargeánt 1842—\n\nReginald Merville\n\nE 7-56-1611\n\nunmarried\n\nE 7-56-1612\n\nE 7-56-1612.5\n\nTroy, Pa.\n\nE 7-56-1613\n\nE 7-56-1613.5\n\n\n\nE 7-56-1613.5\n\nLucinda Marie', 'c. Francis (Frank) E 7-56-1611\n\nJacob B. unmarried\n\nDavid Wilmot E 7-56-1612\n\nMelissa Jane —ca1870 E 7-56-1612.5\n\nm 1865 h Amos Sargeant 1842— Troy, Pa.\n\nReginald Merville E 7-56-1613\n\nLucinda Marie E 7-56-1613.5'),     # OCR dropped Melissa Jane and stacked codes
    (183, 'Lafayette 1860—1936\n\nLedran 1864—di\n\nRochéord, Mich.\n\nE 7-56-2171', 'Lafayette 1860—1936 E 7-56-2171\n\nLedran 1864—di'),     # garbled duplicate "+ Rockford, Mich."
    (186, 'c. Elisha Pinckney 1834—\n\nMelanchthon E 7-61-5151', 'c. Elisha Pinckney 1834— E 7-61-5151\n\nMelanchthon E 7-61-5151.5'),
    (190, 'Clement&#x27;a 1810—1891', 'Clementia 1810—1891'),     # broken 'i' in print
    (221, 'JCSEPH STOUT 1818—1903\n\nm 1847 w Catherine Fowler —1848\n\nn: 1851 w Adelia E. Fowler —1853', 'JOSEPH STOUT 1818—1903\n\nm 1847 w Catherine Fowler —1848\n\nm 1851 w Adelia E. Fowler —1853'),
    (223, 'Cornelins 1875— E 8-32-423\n\nCorneliers 1875— E 3-32-423', 'Cornelius 1875— E 8-32-423'),     # garbled duplicate line
    (266, 'c. Henry Clay 1835—1906\n\nJefferson M. 1841—1863\n\nJohnathan G. 1845—di\n\nE 8-55-001\n\nunmarried', 'c. Henry Clay 1835—1906 E 8-55-001\n\nJefferson M. 1841—1863 unmarried\n\nJohnathan G. 1845—di'),
    (275, 'c. George Perry 1849—1927\n\nGertrude Ellen E 8-55-301\n\nE 8-55-301.5', 'c. George Perry 1849—1927 E 8-55-301\n\nGertrude Ellen E 8-55-301.5'),
    (303, 'Eliab L. 1847—\n\nE 8-62-451', 'Elijah L. 1847— E 8-62-451'),
    (344, 'c. Cora 1902—di Lulu 1906—\n\nE 9-41-200.5', 'c. Cora 1902—di\n\nLulu 1906— E 9-41-200.5'),
    (411, 'Léroy 1902—', 'Leroy 1902—'),     # ink speck above e
    (412, 'c. Elmer 1887—\n\nFrank\n\nE 9-62-373\n\nno issue\n\nm w Dorothy\n\nMail carrier, Cuyahoga Falls, O.\n\nJ. Chester 1887—1924\n\nE 9-62-374', 'c. Elmer 1887— E 9-62-373\n\nFrank no issue\n\nm w Dorothy\n\nMail carrier, Cuyahoga Falls, O.\n\nJ. Chester 1887—1924 E 9-62-374'),
    (551, 'c. Mary 1907—\n\nRebecca Wetherill\n\nMargaret\n\nB 6-33-120.5\n\nB-6-33-120.6\n\nB 6-33-120.7', 'c. Mary 1907— B 6-33-120.5\n\nRebecca Wetherill B 6-33-120.6\n\nMargaret B 6-33-120.7'),
    (633, '★10 March 1865 in Ashland co., O. 1886> Campbell co., S.D. Schoolteacher\n\nFauntleroy “Leroy” 1889-\n\nOdelphia Georgia Mae 1890-\n\nm 1915 h Edward Rießz\n\nSidney Clyde 1892-1893\n\nLloyd Valentine 1894-1918\n\nm 1918 w Gladys Stuart\n\n✠Ft. Dodge, in service.\n\nArthur Garland 1900-1906\n\nNorabelle Ada Glendora 1903-\n\nm 1929 h Bernard Kane\n\nNorman Stanley 1906-\n\nG 6-15-741\n\nG 6-15-741.5\n\nAmery, Wis.\n\nprob. no issue\n\nG 6-15-742.5\n\n>Portland, Ore.\n\nG 6-15-743', '★10 March 1865 in Ashland co., O. 1886> Campbell co., S.D. Schoolteacher and later rancher, with 1300 acres. Violinist.\n\nc Fauntleroy “Leroy” 1889- G 6-15-741\n\nOdelphia Georgia Mae 1890- G 6-15-741.5\n\nm 1915 h Edward Rietz Amery, Wis.\n\nSidney Clyde 1892-1893\n\nLloyd Valentine 1894-1918 prob. no issue\n\nm 1918 w Gladys Stuart\n\n✠Ft. Dodge, in service.\n\nArthur Garland 1900-1906\n\nNorabelle Ada Glendora 1903- G 6-15-742.5\n\nm 1929 h Bernard Kane >Portland, Ore.\n\nNorman Stanley 1906- G 6-15-743'),
    (644, 'c Lottie G 6-55-160.5\n\nWarren Oswaldt 1887-\n\nGeorge Benneville 1897-1918\n\nSallie Ella 1900-\n\nG 6-55-161\n\nprob. unmarried\n\nG 6-55-162.5', 'c Lottie G 6-55-160.5\n\nm h Wellington Lerch -1920\n\nWarren Oswaldt 1887- G 6-55-161\n\nGeorge Benneville 1897-1918 prob. unmarried\n\nSallie Ella 1900- G 6-55-162.5'),
    (770, "<tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h ......</td><td style='text-align: center; word-wrap: break-word;'>Root</td><td style='text-align: center; word-wrap: break-word;'>no issue</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Benjamin</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>K 5-12-33</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Solomon</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>K 5-12-34</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Samuel</td><td style='text-align: center; word-wrap: break-word;'>-1925</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>K 5-12-34.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Susan</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h ......</td><td style='text-align: center; word-wrap: break-word;'>Root</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Benjamin</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>no issue</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Solomon</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>K 5-12-33</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Samuel</td><td style='text-align: center; word-wrap: break-word;'>-1925</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>K 5-12-34</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Susan</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>K 5-12-34.5</td></tr>"),     # right column shifted one row up
    (777, '# Christian Stoutt 1847-1879\n\n3\n\nw Elizabeth A. Neelley', '# Christian Stoutt 1847-1879\n\nm w Elizabeth A. Neelley'),
    # Codes-that-dont-fit & missing-parent-codes batch (verified against scan & Apple Vision OCR)
    (42, "<td style='text-align: center; word-wrap: break-word;'>E 2-25.6</td><td style='text-align: center; word-wrap: break-word;'>#E 2-</td></tr><tr><td colspan=\"2\">REBECCA STOUT</td>", "<td style='text-align: center; word-wrap: break-word;'>E 3-25.6</td><td style='text-align: center; word-wrap: break-word;'>#E 2-2</td></tr><tr><td colspan=\"2\">REBECCA STOUT</td>"),
    (65, 'E 4-52-5.7 — — #E 3-52', 'E 4-52-5.7 #E 3-52'),
    (111, 'Catherine Van Dyke 1792—1816 E 6-56-112.5\n\nm 9/24/1811 h William Lytle (Little)\n\nCatherine Van Dyke 1792—1816 E 6-55-112.5\n\nm 9/24/1811 h William Lytle (Little)\n\n+ Somerset co., N. J.\n\nProbably others\n\nProbably others', 'Catherine Van Dyke 1792—1816 E 6-56-112.5\n\nm 9/24/1811 h William Lytle (Little) + Somerset co., N. J.\n\nProbably others'),     # duplicate lines
    (138, ': Benjamin F. 1837—1863\n\nE 7-31-21.12', 'Benjamin F. 1837—1863 E 7-31-2112'),
    (168, 'Martha A. 1865—\n\nMartha A. 1865— E 7-54-4584.\n\nm 12/15/1889 h G........ W. Walker 1858—\n\nE 7-54-4384.8', 'Martha A. 1865— E 7-54-4384.8\n\nm 12/15/1889 h G........ W. Walker 1858—'),
    (169, 'Sarah Ann —1872 E 7-55-1131.5\n\nSarah Ann —1872 E 7-55-1151.9', 'Sarah Ann —1872 E 7-55-1131.5'),
    (169, 'E 7-55-1133\n\nE 7-55-1122-5\n\nE 7-55-1133.5\n\nRachel J. E 7-55-1133.5', 'E 7-55-1133\n\nRachel J. E 7-55-1133.5'),
    (202, 'E 7-64-1110.5\n\n+ Harrison co.\n\nE 7-34-1111', 'E 7-64-1110.5\n\n+ Harrison co.\n\nE 7-64-1111'),
    (203, 'c. Adelia F. 1851— E 7-34-1121.8', 'c. Adelia F. 1851— E 7-64-1121.8'),
    (257, 'Eliza Frances 1844— E 8-52-081.6\n\nm 8/7/1872 b John M. Dixon +Jefferson co.\n\nEniza Frances 1844— E 8-32-031.0\n\nm 8/7/1872 h John M. Dixon +Jefferson co.\n\nHezekiah 1846—1864\n\nHezekian 1816—1851', 'Eliza Frances 1844— E 8-52-081.6\n\nm 8/7/1872 h John M. Dixon +Jefferson co.\n\nHezekiah 1846—1864'),
    (269, '## E 7-55-1234 #E 6-53-123', '## E 7-55-1234 #E 6-55-123'),
    (282, 'c. Frank 1867—di\n\n2. Frank 1807—di Olive M. 1869— E 8-56-120.5\n\n3. G. 42/1800. b. Jacob Krump 1869.\n\nOlive M. 1869— E 8-50-120.5', 'c. Frank 1867—di\n\nOlive M. 1869— E 8-56-120.5'),
    (303, 'John Sylvester 1841—1923\n\nE 8-52-431', 'John Sylvester 1841—1923 E 8-62-431'),
    (354, 'Fred J. 1883—\n\nF 9-41-451\n\nFred J. 1883— E 9-41-451', 'Fred J. 1883— E 9-41-451'),
    (355, 'E 8-41-394\n\nTHOMAS STOUT 1865—\n\nm w Nina Harvey\n\n☆24 September 1865.\n\n#E 7-41-2324', 'E 8-41-394 #E 7-41-2324\n\nTHOMAS STOUT 1865—\n\nm w Nina Harvey\n\n☆24 September 1865.'),
    (355, 'E 8-41-422.5\n\nLUZENA MIRIUM STOUT 1863—1912\n\nm 12/8/1890 h James M. Scotten 1868—\n\n#E 7-41-2335', 'E 8-41-422.5 #E 7-41-2335\n\nLUZENA MIRIUM STOUT 1863—1912\n\nm 12/8/1890 h James M. Scotten 1868—'),
    (391, 'E 8-55-072 #E 7-56-1433\n\n## ROBERT LEE STOUT 1867—', 'E 8-56-072 #E 7-56-1433\n\n## ROBERT LEE STOUT 1867—'),
    (532, 'E 10-62-486 #E 9-62-466\n\nE 10-62-480\n\n#E 9-62-460\n\nEDWARD ANDREW STOUT 1901—', 'E 10-62-486 #E 9-62-466\n\nEDWARD ANDREW STOUT 1901—'),
    (552, 'E 6-12-213 #E 5-12-21\n\n## CHARLES ALTHOUSE STOUT 1875—\n\n☆28 July 1875 at Rockhill, Bucks co., Pa. Pharmicist at Phil-\n\nadopted, 74.', 'E 6-12-213 #E 5-12-21\n\n## CHARLES ALTHOUSE STOUT 1875—\n\nm 6/14/1904 w Alice B. Krewson\n\n☆28 July 1875 at Rockhill, Bucks co., Pa. Pharmicist at Philadelphia, Pa.'),
    (578, 'c Benneville 1816-1898\n\nMargaret 1818-di\n\nGeorge 1820-\n\nRebecca 1822-\n\nm\n\nh Isaac Huy\n\nJacob 1824-1862\n\nDaniel 1825-\n\nJoel 1827-1882\n\nG 4-55-1\n\nG 4-55-2\n\nG 4-55-2.5\n\nG 4-55-3\n\nG 4-55-4\n\nG 4-55-5\n\n## G 3-21\n\n## John Jacob Stoudt 1776-', 'c Benneville 1816-1898 G 4-55-1\n\nMargaret 1818-di\n\nGeorge 1820- G 4-55-2\n\nRebecca 1822- G 4-55-2.5\n\nm h Isaac Huy\n\nJacob 1824-1862 G 4-55-3\n\nDaniel 1825- G 4-55-4\n\nJoel 1827-1882 G 4-55-5\n\nG 3-21 #G 2-1\n\n## John Jacob Stoudt 1776-'),
    (627, '<td colspan="2">G 5-13-12</td><td style=\'text-align: center; word-wrap: break-word;\'>#G 4-13--1</td>', '<td colspan="2">G 5-13-12</td><td style=\'text-align: center; word-wrap: break-word;\'>#G 4-13-1</td>'),
    (633, 'c Edna Grace 1888- G 6-15-710.3\n\nEdna Grate 1866-\n\nBertha Mae 1890-\n\nm 1907 h Andrew Loyal Lash\n\nBessie Belle 1892-\n\nm 1919 h George M. Roseborough\n\nEstella Janet 1894-\n\nm 1919 h Vaughn P. Stahl\n\nC 6-15-710.5\n\nG 6-15-710.4\n\nNew London, O.\n\nG 6-15-710.5\n\nAshland, O.\n\nG 6-15-710.6\n\nCambridge, O.', 'c Edna Grace 1888- G 6-15-710.3\n\nBertha Mae 1890- G 6-15-710.4\n\nm 1907 h Andrew Loyal Lash New London, O.\n\nBessie Belle 1892- G 6-15-710.5\n\nm 1919 h George M. Roseborough Ashland, O.\n\nEstella Janet 1894- G 6-15-710.6\n\nm 1919 h Vaughn P. Stahl Cambridge, O.'),
    (638, 'Catherine 1861- G 6-21-1255\n\nCatherine 1861- G 6-21-125.5', 'Catherine 1861- G 6-21-125.5'),
    (656, 'c Ollie 1878- cf G 5-11-45-5\n\nc Ollie 1878-', 'c Ollie 1878- cf G 5-11-45.5'),
    (690, 'c Lloyd\n\nG 8-11-511\n\nG 7-11-5210.5\n\nBertha Blanche Stout 1880-\n\nm 1/23/1902 h Lewis Franklin Crites 1875—\n\n#G 6-11-521', 'c Lloyd G 8-11-511\n\nG 7-11-5210.5 #G 6-11-521\n\nBertha Blanche Stout 1880-\n\nm 1/23/1902 h Lewis Franklin Crites 1875—'),
    (720, 'IVo # IIIIn', 'IVo # IIIn'),
    (789, 'K 6-21-326\n\n#K 5-21-326', 'K 6-21-326 #K 5-21-32'),
    (811, 'H 6-13-12! #H 5-13-12\n\n### Sylvester C. Stout 1847-\n\nm    w Amanda Stout 1848—    #H 4-16-6\n\n★2 April 1847 at Camp Hill, Springfield Tup. Montgomery co., Pa. Station\n\nagent and postmaster at Glenside, Pa.\n\nagent and postmaster at Glenside, Pa.\n\nc C. Francis 1870- H 7-13-1211\n\nIII\n\nW Linhan Witwel', 'H 6-13-121 #H 5-13-12\n\n### Sylvester C. Stout 1847-\n\nm w Amanda Stout 1848— #H 4-16-6\n\n★2 April 1847 at Camp Hill, Springfield Twp., Montgomery co., Pa. Station agent and postmaster at Glenside, Pa.\n\nc C. Francis 1870- H 7-13-1211\n\nm w Lillian Witwer'),
    (831, 'Q 7-51-4311 ≠Q 6-51-431', 'Q 7-51-4311 #Q 6-51-431'),
    (831, 'c Barbara Jean 1936-\n\n+Kiowa co., Okla.\n\nQ 8-51-415.5\n\nQ 7-51-4413\n\n## Allen Stout 1913-\n\nm 12/15 \'1941 w Edna Phelps\n\n★21 October 1913 at Knoxville, Tenn.\n\nc Phillip 1944-\n\n☐ 8-51-431', 'c Barbara Jean 1936- Q 8-51-415.5\n\nQ 7-51-4413 #Q 6-51-441\n\n## Allen Stout 1913-\n\nm 12/15/1941 w Edna Phelps\n\n★21 October 1913 at Knoxville, Tenn.\n\nc Phillip 1944- Q 8-51-431'),
    # Dropped page / dropped lines & last differing name (PDF 58, 503, 553, 600, 693)
    (58, '46. Daughter Laurence and Margaret Cyſert.', '46. Daughter Laurence and Margaret Cyfert.'),
    (503, 'E 9-62-435 #E 8-62-413\n\n## CLARENCE VAN DYKE STOUT 1888—\n\nCLARENCE VAN DYKE STOUT 1888—\n\nm 10/12/1910 w Ruby A. Owen 1887— + Vechdale, Ky.\n\n☆28 March 1888 at Normandy, Ky. Merchant. Hobby: autos.\n\nWife was postmistress.\n\nE 9-62-436\n\n#E 8-62-413\n\nm 12/20/1917 w Maggie Belle Shindler +Spencer co., Ky.\n\n☆9 July 1890.\n\nc. Peter David 1918— E 10-62-451\n\nCharles Harold 1921— E 10-62-452\n\nE 9-62-436.6 #E 8-62-413\n\nGRACE LETHIA STOCK 1905—\n\nm 6/20/1925 h E. B. Jewell 1902—\n\n+ Louisville, Ky.\n\n☆25 June 1905 at Normandy, Ky. Lives on the homestead at Normandy, where she was born.\n\nc. Betty Carolyn 1935—\n\nE 9-62-452\n\n#E 8-62-431\n\nGEORGE M. STOUT 1864—\n\nm w\n\n☆12 June 1864.\n\nc. George Robert\n\nm\n\n1932 w Beatrice Perkins\n\nE 10-62-471\n\nE 10-62-472\n\nFreeport, Ill.', 'E 9-62-435 #E 8-62-413\n\n## CLARENCE VAN DYKE STOUT 1888—\n\nm 10/12/1910 w Ruby A. Owen 1887— + Veechdale, Ky.\n\n☆28 March 1888 at Normandy, Ky. Merchant. Hobby: autos.\n\nWife was postmistress.\n\nE 9-62-436 #E 8-62-413\n\nLEVI EGGEN STOUT 1890—\n\nm 12/20/1917 w Maggie Belle Shindler +Spencer co., Ky.\n\n☆9 July 1890.\n\nc. Peter David 1918— E 10-62-451\n\nCharles Harold 1921— E 10-62-452\n\nE 9-62-436.6 #E 8-62-413\n\nGRACE LETITIA STOUT 1905—\n\nm 6/20/1925 h E. B. Jewell 1902— + Louisville, Ky.\n\n☆25 June 1905 at Normandy, Ky. Lives on the homestead at Normandy, where she was born.\n\nc. Betty Carolyn 1935—\n\nE 9-62-452 #E 8-62-431\n\nGEORGE M. STOUT 1864—\n\nm w\n\n☆12 June 1864.\n\nc. George E 10-62-471\n\nRobert E 10-62-472\n\nm 1932 w Beatrice Perkins Freeport, Ill.'),     # dropped Levi Eggen heading, misread Grace Letitia Stout, merged George & Robert
    (553, 'm ca1769 h Jacob Spinner\n\nAcquired the family homestead.', 'm ca1769 h Jacob Spinner\n\nAcquired the family homestead.\n\n363. Daughter Samuel Althouse.\n\n364. Daughter Abraham Shearer.\n\n365. Daughter John Walter of Easton, Pa.'),     # OCR dropped bottom footnotes on p. 519
    (600, '★14 January 1824. Lived Kutztown, Pa.\n\n\n<table border=1 style=\'margin: auto; word-wrap: break-word;\'><tr><td colspan="3">★14 January 1824. Lived Kulztown, Pa.</td></tr>', '<table border=1 style=\'margin: auto; word-wrap: break-word;\'><tr><td colspan="3">★14 January 1824. Lived Kutztown, Pa.</td></tr>'),
    (600, '## Joe! Stoudt 1827-1882\n\n## m 1851 w Eliza Rickenbach\n\nc Cyrus G 5-55-51\n\nIra G 5-55-52\n\nDaniel G 5-55-53\n\nSarah G 5-55-53.5\n\nm\n\nh Frank Rothmel\n\nWalnutown, Pa.\n\nHarriet\n\nG 5-55-53.6', '## Joel Stoudt 1827-1882\n\n## m 1851 w Eliza Rickenbach\n\nc Cyrus G 5-55-51\n\nIra G 5-55-52\n\nDaniel G 5-55-53\n\nSarah G 5-55-53.5\n\nm h Frank Rothmel Walnutown, Pa.\n\nHarriet G 5-55-53.6\n\nm h Amos S. Weidenhammer\n\nRebecca G 5-55-53.7\n\nm h S. W. Kline'),     # OCR misread Joel as Joe! and dropped Harriet's marriage and Rebecca
    (693, '## STOUT AND ALLIED FAMILIES\n\nG 8-11-531\n\n---', '## STOUT AND ALLIED FAMILIES\n\n★8 November 1902.\n\nc Roy Franklin 1931- G 8-11-531\n\nClay Dean 1933- G 8-11-532\n\nDewayne 1934- G 8-11-533\n\nRonald Erwin 1939- G 8-11-534\n\nRose Marie 1936-1940\n\nGwendolyn Sue 1940- G 8-11-534.6\n\nPatricia Kay 1942- G 8-11-534.7\n\nG 7-11-5312 #G 6-11-531\n\n## Harry Lester Stout 1904-\n\nm 4/14/1929 w Mae King\n\n★16 December 1904.\n\nc Willie Lester 1930- G 8-11-537\n\nBobbie Joe 1931- G 8-11-538\n\nImogene 1935- G 8-11-538.5\n\nG 7-11-5313.5 #G 6-11-531\n\n## Edith Adella Stout 1908-\n\nm 4/25/1936 h Paul Gunia\n\n★27 August 1908.\n\nc Charles Franklin 1937-\n\nPauline Ann 1939-\n\nEarl George 1941-\n\nRobert Edward 1944-\n\nG 7-11-5314 #G 6-11-531\n\n## Leonard Franklin Stout 1911-\n\nm 10/30/1944 w Mary Alice Barnett\n\n★28 February 1911.\n\nc Patsy Ann 1947- G 8-11-540.5\n\nG 7-11-5314.5 #G 6-11-531\n\n## Agnes Irene Stout 1915-\n\nm 1/16/1933 h William Thomas Kincannon\n\n---'),     # OCR dropped the entire printed page 659 except one code
    # Dropped people, spouses, and index digits found via index cross-check
    (40, 'Mary E 4-11-2.0\n\nWilliam', 'Mary E 4-11-2.6\n\nm h James Grover\n\nWilliam'),
    (55, "## E 4-21-1\n\n#E 3-21\n\n## JOHN STOUT 1693-\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>New York City</td></tr>", "## E 4-21-1 #E 3-21\n\n## JOHN STOUT 1693—\n\nm 6/24/1714 w Abigail Bill $ ^{36} $ 1695— + Dutch Ref. Church, New York City\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>"),
    (76, "<tr><td style='text-align: center; word-wrap: break-word;'>m 8/1/1784 w Mary Van Dyke</td><td style='text-align: center; word-wrap: break-word;'></td></tr></table>\n\n## Ann\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>Johnathan 1771—1841</td>", "<tr><td style='text-align: center; word-wrap: break-word;'>m 8/1/1784 w Mary Van Dyke</td><td style='text-align: center; word-wrap: break-word;'>+ Culpepper co., Va.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Ann</td><td style='text-align: center; word-wrap: break-word;'>E 5-62-62.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m h Ephraim Hart</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Mary</td><td style='text-align: center; word-wrap: break-word;'>E 5-62-62.6</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m h Garret Van Dyke</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Johnathan 1771—1841</td>"),
    (142, 'm 1811 W. Heich Vannortwick\n\nRichard J. 1855—1883 E 7-32-1612', 'm 1871 w Helen VanNortwick\n\nRichard J. 1855—1883 E 7-32-1612\n\nm 1882 w Laura S. Lenox'),
    (162, 'Emzey E 7-52-2311.6\n\nm h Phillip Rutherford\n\nNancy E 7-52-2312.5', 'Emzey E 7-52-2311.6\n\nm h Phillip Rutherford\n\nSylvester E 7-52-2312\n\nNancy E 7-52-2312.5'),
    (169, 'm 3/28/1840 h Morriss H. Hughes\n\n+ Fountain co., Ind.\n\nElijah 1824— E 7-55-1115\n\nPountain 65, Ind.\n\nElijah 1824— E 7-55-1115', 'm 3/28/1840 h Morriss H. Hughs + Fountain co., Ind.\n\nElijah 1824— E 7-55-1115'),
    (251, 'Anna E 8-51-061.6\n\nAnna E 8-51-061.6\n\nm h George T. Morris\n\nHenrietta\n\nE 8-51-061.7', 'Anna E 8-51-061.6\n\nm h George T. Morris\n\nHenrietta E 8-51-061.7\n\nm h Oscar S. Hurley'),
    (258, 'Irene 1883— E 8-52-110.3\n\nIrene 1883— E 8-52-110.3\n\nm h Hasley M. Chedister —1936\n\nDorothy 1895—1940\n\nE 8-52-110.4\n\nin Euerſt. Brown', 'Irene 1883— E 8-52-110.3\n\nm h Hasley M. Chedister —1936\n\nDorothy 1895—1940 E 8-52-110.4\n\nm h Everett Brown'),
    (297, 'm w Sully Williams', 'm w Sally Williams'),
    (314, '22 June 1922 in Harrison co.\n\nGuy 1874— E 8-64-122\n\nGuy 1874—\n\nE 8-64-122', '✠22 June 1922 in Harrison co.\n\nc. Washington G. 1872— E 8-64-121\n\nGuy 1874— E 8-64-122'),
    (315, 'Okay Harold 1880—\n\nm 12/23/1906 w Sarah H. Maize 1882—\n\nE 8-64-152', 'Okey Harold 1880— E 8-64-152\n\nm 12/23/1906 w Sarah H. Maize 1882—'),
    (337, 'c. Amanda 1880— E 9-41-110.5\n\nLewis Wilson 1882— E 9-41-111', 'c. Amanda 1880— E 9-41-110.5\n\nm 8/22/1898 h Arthur Cody Smith\n\nLewis Wilson 1882— E 9-41-111\n\nm 6/18/1913 w Charlotte Hansen'),
    (363, 'c. Ethel 1882— E 9-41-675.5\n\nStuart Merlin 1893— E 9-41-676', 'c. Ethel 1882— E 9-41-675.5\n\nAngela May 1891—1892\n\nStuart Merlin 1893— E 9-41-676'),
    (370, "☆Near Phillippi, Barbour co., W. Va. Vallejo, Calif.\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>William Martinez</td><td style='text-align: center; word-wrap: break-word;'>1859—</td><td style='text-align: center; word-wrap: break-word;'>E 9-51-266</td></tr>", "☆Near Phillippi, Barbour co., W. Va. ✠Vallejo, Calif.\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>c. Henson Leonard</td><td style='text-align: center; word-wrap: break-word;'>1857—1914</td><td style='text-align: center; word-wrap: break-word;'>E 9-51-265</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>William Martiney</td><td style='text-align: center; word-wrap: break-word;'>1859—</td><td style='text-align: center; word-wrap: break-word;'>E 9-51-266</td></tr>"),
    (379, 'c. Angie E 9-52-200.5\n\nHelen E 9-52-200.6', 'c. Angie E 9-52-200.5\n\nm h M. L. Mich\n\nHelen E 9-52-200.6'),
    (392, 'Lulu E 9-56-100.6\n\nDavid E 9-56-101', 'Lulu E 9-56-100.6\n\nm h ____ Robinson\n\nDavid E 9-56-101'),
    (437, 'Irene\n\nE 9-64-516.5\n\nGranville A. Farmer E 9-64-517', 'Irene E 9-64-516.5\n\nm h ____ Turner\n\nGranville E 9-64-517'),
    (457, 'in W Fonda Pedderison\n\nAsel Walter 1919— E 10-41-272\n\nGordon 1921—\n\nW Ruth Henderson E 10-41-273', 'm w Fonda Pedderson\n\nAsel Walter 1919— E 10-41-272\n\nm w Ruth Henderson\n\nGordon 1921— E 10-41-273\n\nm w Donna Crawford (remote cousin)'),
    (552, '## SOLON LYCURGUS STOUT 1885—\n\n☆15 September 1885 in Easton', '## SOLON LYCURGUS STOUT 1885—\n\nm 10/26/1907 w Amanda Beck\n\n☆15 September 1885 in Easton'),
    (577, 'Catherine 1811- G 4-32-1.5\n\nPolly G 4-32-1.6', "Catherine 1811- G 4-32-1.5\n\nm h Daniel Reeser 1808-1888 ★Berks co., Pa.\n\nReceived Heidelberg farm in father's will.\n\nPolly G 4-32-1.6"),
    (645, 'Matilda G 6-61-122.5\n\nRosia M. G 6-61-122.6', 'Matilda G 6-61-122.5\n\nm h John Riegel\n\nRosia M. G 6-61-122.6'),
    (655, 'm 1/2 1906 w Pearl Solst $ ^{393} $ 1883-', 'm 1/2/1906 w Pearl Solt $ ^{393} $ 1883-'),
    (711, 'c Marvin Eugene 1942-\n\nG 9-11-481\n\nG 8-11-483 #G 7-11-4215', 'c Marvin Eugene 1942- G 9-11-481\n\nNOTE: Warren Samuel Stout (E 8-11-482) ★1921 ✠1923\n\nG 8-11-483 #G 7-11-4215'),
    (742, 'c Lillian J 7-11-3140.1\n\nm h Harry W. Ritter Soudertown\n\nSallie J 7-11-3140.3\n\nEllen 1880-p1926 J 7-11-3140.4\n\nAmanda 1882-p1926 J 7-11-3140.5\n\nJ 6-11-341 #J 5-11-34\n\n## Joshua Stout 1854-\n\nc Charles 1877- J 7-11-3411\n\nJoshua J 7-11-3412\n\ndaughter J 7-11-3412.5\n\ndaughter J 7-11-3412.6\n\ndaughter J 7-11-3412.7\n\nWilliam J 7-11-3413\n\nr Kingston. Had daughter, Jeannette.\n\nm h Howard Drasher', 'c Lillian J 7-11-3140.1\n\nm h Willis D. Smith\n\nAnnie J 7-11-3140.2\n\nm h Harry W. Ritter Soudertown\n\nSallie J 7-11-3140.3\n\nm h Jesse W. Slotter\n\nEllen 1880-p1926 J 7-11-3140.4\n\nm h J. E. Frederick\n\nAmanda 1882-p1926 J 7-11-3140.5\n\nm h William W. Weirbach\n\nJ 6-11-341 #J 5-11-34\n\n## Joshua Stout 1854-\n\n★27 April 1854. 1924 Lived in Dorrance, Pa.\n\nc Charles 1877- J 7-11-3411\n\nJoshua J 7-11-3412\n\ndaughter J 7-11-3412.5\n\nm h Forest Eroh\n\ndaughter J 7-11-3412.6\n\nm h Peter Schneer\n\ndaughter J 7-11-3412.7\n\nm h William Stein\n\nWilliam J 7-11-3413\n\nr Kingston. Had daughter, Jeannette.\n\ndaughter J 7-11-3413.5\n\nm h Howard Drasher'),     # OCR dropped 7 marriages and 2 children on p. 708
    (747, 'Clyde J 7-14-6221\n\nMiriam J 7-14-6222.5', 'Clyde J 7-14-6221\n\nAbner 1893-dy\n\nMiriam J 7-14-6222.5\n\nm h Warren Dech'),
    (765, 'c Henrietta 1819- K 4-21-0.5\n\nAaron 1821-1891 K 4-21-1\n\nElizabeth 1823-1912 K 4-21-1.5\n\nm 3/30/1848 h Joseph Seyfried\n\nCharles 1828- K 4-21-3', 'c Henrietta 1819- K 4-21-0.5\n\nm h G. Lewis Plattenburger 1809-\n\nAaron 1821-1891 K 4-21-1\n\nElizabeth 1823-1912 K 4-21-1.5\n\nm 3/30/1848 h Joseph Seyfried\n\nAnna Maria 1824- K 4-21-1.6\n\nWilliam Henry 1826-1917 K 4-21-2\n\nCharles 1828- K 4-21-3'),
    (781, 'm 1925 h Simon Kreider\n\nHenry Stanley 1895- K 6-21-411', 'm 1925 h Simon Kreider\n\nCora Y. 1893-1898\n\nHenry Stanley 1895- K 6-21-411'),
    (790, '### Clarence G. Stout 1892-\n\nc Ruth K 7-21-4230.5', '### Clarence G. Stout 1892-\n\nm w Bertha Huff\n\n★21 December 1892. r Philippsburg, N.Y.\n\nc Ruth K 7-21-4230.5'),
    (829, 'c Dorothea Bernice 1920- Q 7-51-4530.5', 'c Dorotha Bernice 1920- Q 7-51-4530.5'),
    (886, '— Philippine 693', '— Philippine 692'),
    (919, "<td style='text-align: center; word-wrap: break-word;'>207, 419</td><td style='text-align: center; word-wrap: break-word;'>— (Obediah)</td>", "<td style='text-align: center; word-wrap: break-word;'>307, 419</td><td style='text-align: center; word-wrap: break-word;'>— (Obediah)</td>"),
    # Dropped bottom footnotes restored from 1951 scan (found via index cross-check)
    (35, '2. Recorded in First Town Book of Middletown.\n\n---', '1. See Thomas H. Street\'s "Story of Penelope Stout."\n\n2. Recorded in First Town Book of Middletown.\n\n---'),
    (83, '80. Received 300 acres in Harrison co., (W.) Va. and 154 acres in Hardwick Twp., Sussex co., N. J. jointly\n\n---', '80. Received 300 acres in Harrison co., (W.) Va. and 154 acres in Hardwick Twp., Sussex co., N. J. jointly\n\n81. Mentioned in Uncle David\'s will. N. J. wills, file 2227J.\n\n83. Sister-in-law.\n\n84. Widow of George Griffin; she remarried, thirdly, Jabez Jenkins.\n\n85. Widow of David Leech.\n\n86. Widow of James Jones\n\n87. Widow of John Tilton.\n\n88. "History of Delaware"—Scharf (1888), p 1034.\n\n---'),
    (145, '? Amassa 1799— E 7-41-2112\n\n---', '? Amassa 1799— E 7-41-2112\n\n156. Dau. Stephen and Annie Hobson.\n\n157. Dau. Thomas and Laura Barnes.\n\n158. Dau. John and Rachel Moon.\n\n159. Remarried Elizabeth Dix and had four more children: Nathan, Washington, Abigail and Zachariah.\n\n---'),
    (181, 'm 1915 h N...... F. Schmidt\n\n---', 'm 1915 h N...... F. Schmidt\n\n172. Will: Lib. 28, p 503, N. J. wills.\n\n173. Dau. William Randolph and Mary E. (Harris) Hicks. Remarried 31 October 1843, Newton Alexander.\n\n---'),
    (196, 'm 1824 h William Fox Shamokin, Pa.\n\n---', 'm 1824 h William Fox Shamokin, Pa.\n\n177. Widow of Hiram Cave.\n\n---'),
    (221, 'Charles Chapin 1871— E 8-32-107\n\n---', 'Charles Chapin 1871— E 8-32-107\n\n190. Dau. Hendrick and Mary (Henry) Cortelyou.\n\n191. Dau. Benjamin F. and Eleanor (vanFleet) Phillips.\n\n192. Dau. Ezra P. and Margaret K. (McGuire) Soule\n\n---'),
    (241, '199. Dau. John B. and Rebecca (Davis) Conklin.\n\n---', '195. Dau. John and Margaret (Osburn) Sheridan; grand-dau. Thomas and Elizabeth (Stout) Osburn, E 5-41-24.5, q.v.\n\n196. Dau. Robert and Anna Howell.\n\n197. Dau. Solomon and Hannah Allen.\n\n198. Dau. Peter and Abigail Lorrance.\n\n199. Dau. John B. and Rebecca (Davis) Conklin.\n\n---'),
    (251, 'Angeline 1847—1914 E 8-51-103.5\n\n---', 'Angeline 1847—1914 E 8-51-103.5\n\n205. Dau. Jacob and Hannah (Rondebus) Stern\n\n206. Dau. Garret and Rebecca (Lippincott) White; widow Chas. Packer.\n\n207. Dau. Albert and Susan Amanda (Throckmorton) Wardell.\n\n---'),
    (263, 'E 8-53-103\n\nE 8-53-104\n\n---', 'E 8-53-103\n\nE 8-53-104\n\n208. Mentioned in Philander K.\'s will as deceased brothers.\n\n209. Brothers say second name was "Phillip."\n\n210. Removed to Milton, Wisconsin.\n\n---'),
    (279, '☆18 March 1828 in Woodford co., Ky.\n\n---', '☆18 March 1828 in Woodford co., Ky.\n\n214. Dau. Joshua and Elizabeth (Bevis) Davis.\n\n215. Left husband and remarried a Mr. Givens.\n\n---'),
    (282, 'E 8-56-122.5\n\nE 8-56-123\n\n---', 'E 8-56-122.5\n\nE 8-56-123\n\n218. Dau. Frederick and Lurana (Wheelock) Benham of Genesee co., N. Y.\n\n219. Dau. Cyrus F. and Elizabeth (Fortner) Coon; had daughters: Nellie Preston (married Owen Lowden) and Vina Preston by former marriage.\n\n220. Dau. Addison and Mary (Scovell) Butler of N. Y., residing Courtland.\n\n221. Dau. Hugh and Margaret (Kulp) Rice of Canada; residing Courtland.\n\n---'),
    (308, 'George Hance 1858— unmarried\n\n---', 'George Hance 1858— unmarried\n\n235. Dau. Daniel and Elizabeth (Martin) Sears.\n\n236. Dau. Noah and Susan (Blackwell) Titus; granddaughter Johnson and Anne (Stout) Titus (#E 5-55-20.4.)\n\n---'),
    (315, 'Etta\n\nm h Davis\n\n---', 'Etta\n\nm h Davis\n\n237. Dau. George and Sarah Green.\n\n238. Dau. James Thomas and Olive (Stump) Waldo.\n\n---'),
    (329, '243. Dau. Joseph and Annie (Frary) Hanks of Vermont.', '242. Dau. Johnson and Millicent (Ford) Simpers\n\n243. Dau. Joseph and Annie (Frary) Hanks of Vermont.'),
    (369, '263. Dau. of William and Mahala Martinez.', '263. Dau. of William and Mahala Martiney.'),
    (395, 'c. Rev. Lynn B. 1898— E 9-56-155\n\nTwo others.\n\n---', "c. Rev. Lynn B. 1898— E 9-56-155\n\nTwo others.\n\n275. Dau. Caleb and Euphemia Heath of Mill Creek, Mich.\n\n276. Dau. William and Margaret (Carroll) O'Brien, Alpine Twp., Kent co.\n\n277. Dau. Michael and Elizabeth (Hemple) Fisher of Canada; residing in Nelson Twp., Kent co., Mich.\n\n---"),
    (397, '☆ Kalamazoo. Lived Grand Rapids.\n\n---', '☆ Kalamazoo. Lived Grand Rapids.\n\n280. Dau. Charles and Rena (Phelps) Eldred of Courtland, Mich. She remarried, 15 March 1916, George Roseboom of Grand Rapids.\n\n281. Dau. Farquhar and Erma (Robinson) MacKercher of Cedar Springs. Remarried 28 February 1920, Clare R. Austin of Cedar Springs.\n\n282. Dau. Frank and Harriet (Reed) Richards.\n\n283. Dau. Martin and Minnie (Stein) Gerlock\n\n---'),
    (452, 'c. Donald Dewey 1922—\n\nE 10-41-221\n\n---', 'c. Donald Dewey 1922— E 10-41-221\n\n307. Dau. of Carrie Johnson by previous marriage; adopted.\n\n308. Widow with son, Frankie Fisher, who goes by name of Stout.\n\n309. Dau. Byron Harvey and Mary Eliza (Tracey) Allred.\n\n---'),
    (466, 'Merchant at Siler City, N. C. Attended Shiloh Acad-\n\n---', 'Merchant at Siler City, N. C. Attended Shiloh Acad-\n\n315. Descendant of Brigham Young and Lydia Knight.\n\n316. Dau. C. H. and Sarah (McBride) Johnson.\n\n317. Dau. Robert and Sarah (Griffin) Bowman.\n\n---'),
    (479, 'WILLIAM PATTERSON STOUT\n\nWILLIAM PATTERSON STOUT\n\nm w Mary Elizabeth Brakey\n\nc. Henry Elbert 1873— E 10-51-201\n\n---', 'WILLIAM PATTERSON STOUT\n\nm w Mary Elizabeth Brakey\n\nc. Henry Elbert 1873— E 10-51-201\n\n318. Dau. Martin and Josephine (Taylor) Dailey.\n\n319. Dau. Noah and ____ (Newlin) Limeberry.\n\n320. Dau. Milton and Hattie (Fisher) Lindley; remarried, 26 November 1924, William Pipher 1903—\n\n321. Dau. Milton G. and Alice J. (Beerup) Cornell.\n\n---'),
    (498, 'c. Leroy 1925— E 10-62-335\n\nPattie Ary 1927\n\nc. Leroy 1925— E 10-62-335\n\nBetty Ann 1927—di\n\n---', 'c. Leroy 1925— E 10-62-335\n\nBetty Ann 1927—di\n\n328. Dau. James M. and Jane (Haisley) Colvin.\n\n---'),
    (502, '☆31 May 1899. Had family. Miller, Versailles, Ky.\n\n---', '☆31 May 1899. Had family. Miller, Versailles, Ky.\n\n329. Dau. Joseph and Mary E. (Molton) Buell, remarried, 7 November 1907, Claude Grover Todd 1884—, in Clay co., Ind.\n\n330. Dau. Leslie and Iona (Organ) Jenkins.\n\n---'),
    (510, 'c. Paul\n\nRalph\n\nElizabeth\n\n---', 'c. Paul\n\nRalph\n\nElizabeth\n\n334. Daughter Edward and Gertrude (Wright) Burnside.\n\n335. Daughter J. E. and Mollie (Biggs) White.\n\n---'),
    (518, 'Edith Louise 1935— E 11-41-201.5\n\n---', 'Edith Louise 1935— E 11-41-201.5\n\n342. Daughter Brazil and Wilhelmina Luker of Samaria, Idaho.\n\n---'),
    (535, 'm 1934 h Lloyd Hofner + Cincinnati, O.\n\nc. Ennis\n\n---', 'm 1934 h Lloyd Hofner + Cincinnati, O.\n\nc. Ennis\n\n346. Daughter R. H. and Juliette (Buck) Carleton, New York City.\n\n---'),
    (664, 'George Albert 1920-\n\nm 2/23/1940 w Irene Sills\n\n---', 'George Albert 1920-\n\nm 2/23/1940 w Irene Sills\n\n408. Daughter Joseph and Mary (Callahan) Kammer.\n\n---'),
    (669, "★13 December 1897 in Jay co., Ind. &gt;Winchester, Ind.</td><td style='text-align: center; word-wrap: break-word;'></td></tr></table>\n\n---", "★13 December 1897 in Jay co., Ind. &gt;Winchester, Ind.</td><td style='text-align: center; word-wrap: break-word;'></td></tr></table>\n\n405. Daughter William H. and Margaret Howe\n\n---"),
    (707, 'David Michaels 1943- G 9-11-352\n\n---', 'David Michaels 1943- G 9-11-352\n\n420. Daughter Joseph and Mary (Yoder) DeLong\n\n421. Daughter Frank and Nellie Eipper of Springfield, O.\n\n422. Daughter George and Rose (Welker) Koehler\n\n423. Age as in marriage record\n\n---'),
    (747, 'J 7-14-6320.5\n\nm h .......... Carpenter\n\n---', 'J 7-14-6320.5\n\nm h .......... Carpenter\n\n445. Daughter Monroe and Margaret (Bradford) Crouthmel of Montgomery co., Pa.\n\n---'),
    (759, '451. Daughter John Keuchlin', '450. Pa. Archives v 26, pp 26, 165, Series III\n\n451. Daughter John Keuchlin'),
    (759, '452. Daughter Theobald and Veronica Hahn\n\n---', '452. Daughter Theobald and Veronica Hahn\n\n453. Daughter Daniel and Sophie (Happelson) Zinginger\n\n---'),
    (767, 'Eliza Jane $ ^{456} $\n\nm h Joseph Hyre\n\n---', 'Eliza Jane $ ^{456} $\n\nm h Joseph Hyre\n\n454. Daughter Gottlieb and Anna Maria (Ronnig) Bauer\n\n455. Daughter George and Elizabeth (Handschuh) Doffert\n\n456. Nicknamed "Pet". Disliked her name and substituted "Lyda" in family Bible. Issue: Virgil, David Roman, Emma Jane, Eliza Ann and Mary Eliza who was mother of Mrs. Samuel G. Raber, Youngstown, O., who supplied some of these data.\n\n---'),
    # Dropped / merged / duplicated person headings and adjacent dropped lines (scan-verified)
    (47, '### c. Mary\n\nE 3-65\n\nMary E 65\n\nJoseph', 'c. Mary E 3-65\n\nJoseph'),
    (66, 'E 4-53-2\n\n#E 3-53\n\nm 10/11/1762 w Sarah Stout58 #E 3-31', 'E 4-53-2\n\n#E 3-53\n\nZEBULON STOUT\n\nm 10/11/1762 w Sarah Stout $ ^{58} $ #E 3-31\n\nm w Elizabeth Demott-Sutphen'),
    (67, 'E 4-53-2.4\n\n#E 3-53\n\nm 3/14/1770 h Francis Carbines', 'E 4-53-2.4\n\n#E 3-53\n\nMARY STOUT\n\nm 3/14/1770 h Francis Carbines'),
    (77, 'E 4-63-2 #E 3-63\n\nm w Charity Stout', 'E 4-63-2 #E 3-63\n\nNATHANIEL STOUT, SR. —1798\n\nm w Charity Stout'),
    (92, 'E 5-32-12 #E 4-32-1\n\nm          w Jane Wyckoff', 'E 5-32-12 #E 4-32-1\n\nGARRET STOUT 1769—1836\n\nm          w Jane Wyckoff'),
    (112, 'E 5-56-14 #E 4-56-1\n\nm 1782 w Rachel Stout', 'E 5-56-14 #E 4-56-1\n\nJOHNATHAN STOUT 1764—1819\n\nm 1782 w Rachel Stout'),
    (124, 'E 5-62-64 #E 4-62-6\n\nm 10/11/1792 w Jane (Jennie) Waters', 'E 5-62-64 #E 4-62-6\n\nAARON STOUT\n\nm 10/11/1792 w Jane (Jennie) Waters'),
    (126, 'E 5-64-30.5 #E 4-64-3\n\nm 1799 h Nicholas Reasoner', 'E 5-64-30.5 #E 4-64-3\n\nMARY STOUT 1772—1803\n\nm 1799 h Nicholas Reasoner'),
    (134, "E 6-12-715 #E 5-12-71\n\nm 11/17/1822 w Isabell Curt's", "E 6-12-715 #E 5-12-71\n\nDAVID STOUT 1796—1855\n\nm 11/17/1822 w Isabell Curt's"),
    (186, 'E 6-61-515 #E 5-61-51\n\nm 6/15/1821 w Mary Waite', 'E 6-61-515 #E 5-61-51\n\nWILLIAM STOUT 1806—1859\n\nm 6/15/1821 w Mary Waite'),
    (200, 'E 6-63-321\n\n#E 5-63-32\n\nm    w Jane Caldleugh', 'E 6-63-321\n\n#E 5-63-32\n\nZEBULON BARTON STOUT 1793—\n\nm    w Jane Caldleugh'),
    (203, 'E 6-64-222 #E 5-64-22\n\nm 9/6/1833 w Celia Bassel', 'E 6-64-222 #E 5-64-22\n\nJAMES M. STOUT 1809—1879\n\nm 9/6/1833 w Celia Bassel'),
    (315, 't Harrison co. W. Va.\n\n1881—\n\n+ Harrison co., W. Va.\n\nE 7-64-3210.5\n\n#E 6-64-321\n\nE 7-64-3210.3\n\n#E 6-64-321\n\nMARY PRISCILLA STOUT', '+ Harrison co., W. Va.\n\nE 7-64-3210.5\n\n#E 6-64-321\n\nMARY PRISCILLA STOUT'),
    (363, 'E 8-41-522 #E 7-41-2465\n\nm 11/26/1881 w Mary Frances', 'E 8-41-522 #E 7-41-2465\n\nCHARLES L. STOUT\n\nm 11/26/1881 w Mary Frances'),
    (366, 'MELVINA STOUTH Lybran Sill', 'MELVINA STOUT\n\nm h Lybran Sill'),
    (371, "<tr><td style='text-align: center; word-wrap: break-word;'>E 8-51-254</td><td style='text-align: center; word-wrap: break-word;'>#E 7-51-4121</td></tr></table>", "<tr><td style='text-align: center; word-wrap: break-word;'>E 8-51-254</td><td style='text-align: center; word-wrap: break-word;'>#E 7-51-4121</td></tr></table>\n\nRUSSELL STOUT"),
    (385, 'E 8-55-055 #E 7-55-1132\n\nm 12/27/1903 w Kathron Hamilton', 'E 8-55-055 #E 7-55-1132\n\nALBERT W. STOUT 1872—\n\nm 12/27/1903 w Kathron Hamilton'),
    (389, 'E 8-55-196 #E 7-55-2113\n\nm 7/5/1899 w Katherine B. Heisel', 'E 8-55-196 #E 7-55-2113\n\nGEORGE W. STOUT 1874—1937\n\nm 7/5/1899 w Katherine B. Heisel'),
    (394, 'E 8-56-113 #E 7-56-2131\n\nm 10/13/1908 w Lulu Fonger', 'E 8-56-113 #E 7-56-2131\n\nROY STOUT 1884—\n\nm 10/13/1908 w Lulu Fonger'),
    (400, 'E 8-62-101 #E 7-62-1321\n\nm w Sarah Ann 1826—1864', 'E 8-62-101 #E 7-62-1321\n\nLEVI STOUT 1833—1872\n\nm w Sarah Ann 1826—1864'),
    (421, 'c. MarshallLetitia', "c. Marshall</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Letitia"),
    (421, 'E 8-62-552.6 #E 7-62-4311\n\nm h Marshall Skinner', 'E 8-62-552.6 #E 7-62-4311\n\nALLIE STOUT\n\nm h Marshall Skinner'),
    (438, 'E 9-11-061 #E 8-11-071\n\nm 7/19/1911 w Alice Humphrey', 'E 9-11-061 #E 8-11-071\n\nCLARENCE C. STOUT 1882—\n\nm 7/19/1911 w Alice Humphrey'),
    (438, 'E 9-11-062 #E 8-11-071\n\nm          w Nellie Shepard', 'E 9-11-062 #E 8-11-071\n\nWILLIAM T. STOUT 1886—\n\nm          w Nellie Shepard'),
    (442, 'E 9-32-401 #E 8-32-401\n\nm 12/27/1930 w Margaret Morris 1908— (div 1944)', 'E 9-32-401 #E 8-32-401\n\nGEORGE COLTON STOUT 1907—\n\nm 12/27/1930 w Margaret Morris 1908— (div 1944) +Baton Rouge, La.'),
    (460, 'E 9-41-201.5 #E 8-41-218\n\nm 6/21/1927 h Zealot A. Millett', 'E 9-41-201.5 #E 8-41-218\n\nVERNONA STOUT 1909—\n\nm 6/21/1927 h Zealot A. Millett'),
    (484, 'REV. CLARENCE RACINE STOUT 1873—m 6/15/1904 w Alice Greenwood 1876—', 'REV. CLARENCE RACINE STOUT 1873—\n\nm 6/15/1904 w Alice Greenwood 1876—'),
    (485, '## E 9-55-051 #E 8-55-032\n\nm 10/26/1910 w Anna May Carter', '## E 9-55-051 #E 8-55-032\n\nCLINTON BOWLBY STOUT 1889—\n\nm 10/26/1910 w Anna May Carter'),
    (505, 'E 9-62-510.5 #E 8-62-513\n\nm h Joseph R. Burroughs', 'E 9-62-510.5 #E 8-62-513\n\nHATTIE S. STOUT 1867—1940\n\nm h Joseph R. Burroughs'),
    (511, 'E 9-64-213 #E 8-64-211\n\nm 5/2/1927 w Verca C. Torrence 1907— + Meigs co., O.\n\nc. Glen', 'E 9-64-213 #E 8-64-211\n\nFLOYD C. STOUT 1904—\n\nm 5/2/1927 w Verca C. Torrence 1907— + Meigs co., O.\n\n☆25 May 1904 at Long Bottom, Ohio.\n\nc. Glen'),
    (511, 'E 9-64-214 #E 8-64-211\n\nc. Daniel E 10-64-155', 'E 9-64-214 #E 8-64-211\n\nEARL S. STOUT 1915—\n\nm 1/15/1938 w Ellen Titus\n\n☆11 August 1915 at Coolville, O.\n\nc. Daniel E 10-64-155'),
    (511, 'E 9-64-215\n\n#E 8-64-212\n\nm 1931 w Carrie A. Baker', 'E 9-64-215\n\n#E 8-64-212\n\nRALPH PLUMLEY STOUT 1900—\n\nm 1931 w Carrie A. Baker'),
    (511, 'E 9-64-217 #E 8-64-212\n\nm 6/4/1929 w Lucille Forsythe', 'E 9-64-217 #E 8-64-212\n\nELMER CARROLL STOUT 1905—\n\nm 6/4/1929 w Lucille Forsythe'),
    (512, 'E 9-64-405 #E 8-64-274\n\nm 12/14/1929 w Margaret Calef', 'E 9-64-405 #E 8-64-274\n\nWILLIAM HOBART STOUT 1896—\n\nm 12/14/1929 w Margaret Calef'),
    (521, 'E 10-41-473 #E 9-41-341\n\nm 8/8/1906 w Irma Jane Ortwein', 'E 10-41-473 #E 9-41-341\n\nRAYMOND B. STOUT 1879—\n\nm 8/8/1906 w Irma Jane Ortwein'),
    (532, 'E 10-62-551\n\n#E 9-62-506\n\nm w .................... Anzalone', 'E 10-62-551\n\n#E 9-62-506\n\nEARL R. STOUT 1903—\n\nm w .................... Anzalone'),
    (541, 'VIe #Va\n\nm 11/13/1710 w Anna Katharina Sontag', 'VIe #Va\n\nHANS NICKEL STAUDT 1684—\n\nm 11/13/1710 w Anna Katharina Sontag'),
    (547, 'B 4-12-2 #B 3-12\n\nm 11/13/1834 w Catharina Kratz362', 'B 4-12-2 #B 3-12\n\nENOS STOUT 1813—1886\n\nm 11/13/1834 w Catharina Kratz $ ^{362} $'),
    (549, 'B 5-11-31 #B 4-11-3\n\nPresident judge of Bucks co., Pa.', 'B 5-11-31 #B 4-11-3\n\nMAHLON HEDMAN STOUT 1853—\n\nm w\n\nPresident judge of Bucks co., Pa.'),
    (605, 'G 5-11-13 #G 4-11-1\n\n\n<table', 'G 5-11-13 #G 4-11-1\n\nJohn Stout —1934\n\n<table'),
    (629, "<tr><td style='text-align: center; word-wrap: break-word;'>G 5-13-61</td><td style='text-align: center; word-wrap: break-word;'>#G 4-13-6</td></tr></table>", "<tr><td style='text-align: center; word-wrap: break-word;'>G 5-13-61</td><td style='text-align: center; word-wrap: break-word;'>#G 4-13-6</td></tr></table>\n\nEdward Henderson Stout"),
    (629, "<tr><td style='text-align: center; word-wrap: break-word;'>G 5-13-63</td><td style='text-align: center; word-wrap: break-word;'>#G 4-13-6</td></tr></table>", "<tr><td style='text-align: center; word-wrap: break-word;'>G 5-13-63</td><td style='text-align: center; word-wrap: break-word;'>#G 4-13-6</td></tr></table>\n\nWilliam Henry Stout\n\nm w Mary McCoy"),
    (675, 'G 6-24-282 #G 5-24-28\n\nm 9/6/1884 w Mary Tester\n\n✠23 November 1859 in ✠Berks co., Pa.', 'G 6-24-282 #G 5-24-28\n\nJames Richard Stoudt 1859-1886\n\nm 9/6/1884 w Mary Tester +Berks co., Pa.\n\n★23 November 1859 in Berks co., Pa.'),
    (677, 'G 6-55-124 #G 5-55-12\n\n## m 1912 w Lina Haven', 'G 6-55-124 #G 5-55-12\n\nBenneville Stoudt 1890-\n\nm 1912 w Lina Haven'),
    (710, "<tr><td style='text-align: center; word-wrap: break-word;'>Agnes Stout 1914-m</td><td style='text-align: center; word-wrap: break-word;'>1940 h William Ramey</td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>Agnes Stout 1914-</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m 1940 h William Ramey</td><td style='text-align: center; word-wrap: break-word;'></td></tr>"),
    (733, "<tr><td style='text-align: center; word-wrap: break-word;'>Peter Staudt 1789-m 3/15/1810 w Mary Geres</td><td style='text-align: center; word-wrap: break-word;'>+Tohiken Ref. Ch.</td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>Peter Staudt 1789-</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m 3/15/1810 w Mary Geres</td><td style='text-align: center; word-wrap: break-word;'>+Tohiken Ref. Ch.</td></tr>"),
    (804, 'H 4-16-4\n\n4H 3 16\n\nH 4-16-4    #H 3-16\n\n## Maleachi Stout\n\n## m w Mary Jane Haupt\n\nw Viliary June 1837', 'H 4-16-4    #H 3-16\n\n## Maleachi Stout\n\n## m w Mary Jane Haupt'),
    # Swallowed/misread parent headers, gutter-clipped parent refs, and table shifts (scan-verified)
    (42, "<tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 4-24-</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>E 3-25</td><td style='text-align: center; word-wrap: break-word;'>#E 2-</td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 4-24-1</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>E 3-25</td><td style='text-align: center; word-wrap: break-word;'>#E 2-2</td></tr>"),
    (42, "<tr><td style='text-align: center; word-wrap: break-word;'>c. David</td><td style='text-align: center; word-wrap: break-word;'>E 4-25-</td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>c. David</td><td style='text-align: center; word-wrap: break-word;'>E 4-25-1</td></tr>"),
    (42, "<tr><td style='text-align: center; word-wrap: break-word;'>E 3-25.5</td><td style='text-align: center; word-wrap: break-word;'>#E 2-</td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>E 3-25.5</td><td style='text-align: center; word-wrap: break-word;'>#E 2-2</td></tr>"),
    (52, 'E 4-11-0.5\n\nESTHER STOUT 1699—p1750\n\n#E 3-1\n\nm 1716', 'E 4-11-0.5\n\n#E 3-11\n\nESTHER STOUT 1699—p1750\n\nm 1716'),
    (76, '## "OHNATHAN STOUT 1723—', '## JOHNATHAN STOUT 1723—'),
    (90, '## JOHN STOUT 1768—1830\n\n## m 11/12/1799 w Sarah Hart $ ^{98} $\n\nin 1171271705 W. Sarah Hart', 'E 5-31-11 #E 4-31-1\n\n## JOHN STOUT 1768—1830\n\nm 11/12/1799 w Sarah Hart $ ^{98} $'),
    (90, "<tr><td style='text-align: center; word-wrap: break-word;'>c. Levi —di Rebecca</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-31-111.5</td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>c. Levi —di</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Rebecca</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 6-31-111.5</td></tr>"),
    (106, "Will&#x27;am</td><td style='text-align: center; word-wrap: break-word;'>E 6-54-434", "William</td><td style='text-align: center; word-wrap: break-word;'>E 6-54-434"),
    (184, "<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td colspan=\"2\">E 6-56-251 AZARIAH STOUT</td><td style='text-align: center; word-wrap: break-word;'>#E 5-56-25</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>w</td><td style='text-align: center; word-wrap: break-word;'>Bessom</td></tr><tr><td colspan=\"2\">c. Andrew J. 1845—1907 Kate D.</td><td style='text-align: center; word-wrap: break-word;'>E 7-56-2511 E 7-56-2511.5</td></tr></table>", 'E 6-56-251 #E 5-56-25\n\nAZARIAH STOUT\n\nm w .................... Bessom\n\nc. Andrew J. 1845—1907 E 7-56-2511\n\nKate D. E 7-56-2511.5'),
    (364, "<tr><td style='text-align: center; word-wrap: break-word;'>E 8-41-532</td><td style='text-align: center; word-wrap: break-word;'>#E 7-41-2467</td></tr></table>", '</table>'),
    (546, "<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td colspan=\"2\">JACOB STOUT 1778—1833</td></tr>", "B 3-31 #B 2-3\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td colspan=\"2\">JACOB STOUT 1778—1833</td></tr>"),
    (595, '>G 4-21-I</td>', '>G 4-21-1</td>'),
    (599, "<tr><td style='text-align: center; word-wrap: break-word;'>G</td><td style='text-align: center; word-wrap: break-word;'>4-55-3</td><td style='text-align: center; word-wrap: break-word;'>‡G 3-55</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Jacob</td><td style='text-align: center; word-wrap: break-word;'>Staudt 1824-1862</td><td style='text-align: center; word-wrap: break-word;'></td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>G 4-55-3</td><td style='text-align: center; word-wrap: break-word;'>#G 3-55</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td colspan=\"3\">Jacob Staudt 1824-1862</td></tr>"),
    (643, 'Benneville 1890- G 6-55-124\n\nLewis Benneville Stoudt 1854-1913', 'Benneville 1890- G 6-55-124\n\nG 5-55-13 #G 4-55-1\n\nLewis Benneville Stoudt 1854-1913'),
    (643, 'G 5-55-15\n\nEdwin Benneville Stoudt 1860-', 'G 5-55-15 #G 4-55-1\n\nEdwin Benneville Stoudt 1860-'),
    (717, ">III n</td><td style='text-align: center; word-wrap: break-word;'># IIb</td></tr></table>\n\n## Johannes Staud 1602-1663\n\nm 9/18 '1632", ">IIIn</td><td style='text-align: center; word-wrap: break-word;'># IIb</td></tr></table>\n\n## Johannes Staud 1602-1663\n\nm 4/29/1623 w Susanne Veickart —1631 +Meisenheim\n\nm 9/18/1632"),
    (717, "<tr><td style='text-align: center; word-wrap: break-word;'>Anna Katharina 1639-1650-16</td><td style='text-align: center; word-wrap: break-word;'></td></tr></table>\n\n## Illo\n\n## Hans Nikolaus Staud 1605-1670", "<tr><td style='text-align: center; word-wrap: break-word;'>Anna Katharina 1639-</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Hans Michael 1650-</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Johann David 1653-1698</td><td style='text-align: center; word-wrap: break-word;'>IVn</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Johannes 1656-</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m 7/18/1682 w Maria Margarete Victor</td><td style='text-align: center; word-wrap: break-word;'>+Meisenheim</td></tr><tr><td colspan=\"2\">Weaver</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Anna Elisabeth</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m 9/19/1678 h Johann Jacob Fritsch</td><td style='text-align: center; word-wrap: break-word;'></td></tr></table>\n\nIIIo #IIb\n\n## Hans Nikolaus Staud 1605-1670"),
    (722, 'Vlc\n# Va\nJohannes Staudt 1657-p1715\nm w Catharina ......\nTanner and farmer at Ober-Bosenbach.\nc Jo. Daniel 1692-\nVild\nJohann Heinrich 1693-1759\nVlle\nJohann Nickel 1695-p1741\nVllf\nVln\n# Vn', 'VIc\n#Va\nJohannes Staudt 1657-p1715\nm w Catharina ......\nTanner and farmer at Ober-Bosenbach.\nc Jo. Daniel 1692- VIId\nJohann Heinrich 1693-1759 VIIe\nJohann Nickel 1695-p1741 VIIf\nVIn\n#Vn'),
    (758, 'c Johann Peter 1712-1795 K I\n\n## KI\n\n#K 0', 'c Johann Peter 1712-1795 K 1\n\n## K 1\n\n#K 0'),
    (799, '## \u041d 3-12', 'H 3-12 #H 2-1'),
    (809, "## c Clara\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h George Lenhart</td><td style='text-align: center; word-wrap: break-word;'>H 6-16-410.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Harvey</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Moorestown, N.Y.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Jennie</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>H 6-16-411</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h Albert Ely</td><td style='text-align: center; word-wrap: break-word;'>H 6-16-411.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Anna</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Ambler</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h Harry Harmer</td><td style='text-align: center; word-wrap: break-word;'>H 6-16-411.6</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Charles M. 1879-</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>Norristown</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>H 6-16-412</td></tr></table>", "<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>c Clara</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>H 6-16-410.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h George Lenhart</td><td style='text-align: center; word-wrap: break-word;'>Moorestown, N.Y.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Harvey</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>H 6-16-411</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Jennie</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>H 6-16-411.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h Albert Ely</td><td style='text-align: center; word-wrap: break-word;'>Ambler</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Anna</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>H 6-16-411.6</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h Harry Harmer</td><td style='text-align: center; word-wrap: break-word;'>Norristown</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Charles M. 1879-</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>H 6-16-412</td></tr></table>"),
    (816, 'm w .......... Ott\n\nm                    w ........ Ot  \n9/18/1773 Arrived at Philadelphia. Settled in Lancaster co., Pa.  \nc Daniel 1763-                                                                 Q 2-1  \nQ 2  \n(Godfrey) Daniel Stout -1770', 'm w .......... Ott\n\n9/18/1773 Arrived at Philadelphia. Settled in Lancaster co., Pa.\n\nc Daniel 1763- Q 2-1\n\n## Q 2\n\n## (Godfrey) Daniel Stout -1770'),
    (820, 'Q 4-77-3 #0 3-77', 'Q 4-77-3 #Q 3-77'),
    # Final scan-verified German Ancestry Roman-numeral OCR fixes & Cortelyou typo
    (222, 'Ellen Certelyou', 'Ellen Cortelyou'),
    (716, '## Diebold "Theobald" Staudt cal51O-pl593', 'I\n\n## Diebold "Theobald" Staudt cal51O-pl593'),
    (716, 'c Hanns 1545-\n\nIla\n\nJohannes 1560-p1639\n\nIIb\n\nlla # I', 'c Hanns 1545- IIa\n\nJohannes 1560-p1639 IIb\n\nIIa # I'),
    (716, 'c Johannes 1602-1663\n\nIlln\n\nHans Nikolaus 1605-1670\n\nIllo', 'c Johannes 1602-1663 IIIn\n\nHans Nikolaus 1605-1670 IIIo'),
    (721, '? Christian 1653-1727\n\nVla\n\nJohann Michael 1655-p1711\n\nVlb\n\nJohannes 1657-p1715\n\nVlc', '? Christian 1653-1727 VIa\n\nJohann Michael 1655-p1711 VIb\n\nJohannes 1657-p1715 VIc'),
    (721, '>Vln</td>', '>VIn</td>'),
    (721, '>Vlo</td>', '>VIo</td>'),
    (721, ">Via</td><td style='text-align: center; word-wrap: break-word;'># Va</td></tr></table>\n\n## Christian Staudt 1653-1727\n\n############ m ca1689 w Maria Salome .......... 1666—1724", ">VIa</td><td style='text-align: center; word-wrap: break-word;'># Va</td></tr></table>\n\n## Christian Staudt 1653-1727"),
    (721, 'Vib # Va', 'VIb # Va'),
    (721, 'Johann Michael Staudt 1655-pl711', 'Johann Michael Staudt 1655-p1711'),
    (722, 'c Aina Eva 1695-', 'c Anna Eva 1695-'),
    (722, 'VIn\n#Vn\nJohann Nikolaus “Nickel” Staudt', 'VIn\n#Vn\n## Johann Nikolaus “Nickel” Staudt'),
    # parent refs read above their own code lines: the scan prints each on the code's line
    (843, '#S 4-11-1\n\nS 5-11-10.2\n\n', 'S 5-11-10.2 #S 4-11-1\n\n'),
    (843, '#S 4-11-2\n\nS 5-11-20.5\n\n', 'S 5-11-20.5 #S 4-11-2\n\n'),
    # the German Ancestry headings that also carry the J numbering, and J 2-2's dropped parent ref
    (724, 'VILD (J I) # ViC', 'VIId (J 1) # VIc'),
    (726, 'VIIo (J 2)\n\n# VIo\n\n## Johann Adam Staudt 1731-1800', 'VIIo (J 2) # VIo\n\n## Johann Adam Staudt 1731-1800'),
    (726, 'c Ludwig Daniel® 1754-1820\n\nJohann Michael 1755-1763\n\nCatharina Elizabeth 1758-\n\nCaroline Luise 1759-\n\nChristine Dorothea 1763-1765\n\nJ 2-2\n\nJ 2-2.5\n\nJ 2-2.6',
     'c Ludwig Daniel® 1754-1820 J 2-2\n\nJohann Michael 1755-1763\n\nCatharina Elizabeth 1758- J 2-2.5\n\nCaroline Luise 1759- J 2-2.6\n\nChristine Dorothea 1763-1765'),
    (728, '## J 2-2\n\n## Ludwig Daniel Staudt', 'J 2-2 # VIIo (J 2)\n\n## Ludwig Daniel Staudt'),
    (209, 'Jacob Philemon 1860—1916 E 7-65-1223', 'Joab Philemon 1860—1916 E 7-65-1223'),     # a worn "o"; his own entry (p. 225) and the index say Joab
    # index numbers whose last digit the scan cuts off, or half cuts off, at the gutter: the name is on just one page
    # with those first digits
    (874, ">Martensen</td><td style='text-align: center; word-wrap: break-word;'>301<", ">Martensen</td><td style='text-align: center; word-wrap: break-word;'>303<"),
    (878, ">Reister</td><td style='text-align: center; word-wrap: break-word;'>352<", ">Reister</td><td style='text-align: center; word-wrap: break-word;'>355<"),
    (870, ">Kefauver</td><td style='text-align: center; word-wrap: break-word;'>570<", ">Kefauver</td><td style='text-align: center; word-wrap: break-word;'>576<"),
    (872, ">Leoper</td><td style='text-align: center; word-wrap: break-word;'>630<", ">Leoper</td><td style='text-align: center; word-wrap: break-word;'>636<"),
    (878, ">Resh</td><td style='text-align: center; word-wrap: break-word;'>690<", ">Resh</td><td style='text-align: center; word-wrap: break-word;'>699<"),
    (878, ">Renfro</td><td style='text-align: center; word-wrap: break-word;'>352n, 790<", ">Renfro</td><td style='text-align: center; word-wrap: break-word;'>352n, 799<"),
    (886, ">Steinbauer</td><td style='text-align: center; word-wrap: break-word;'>803<", ">Steinbauer</td><td style='text-align: center; word-wrap: break-word;'>802<"),
    (870, ">Keifer</td><td style='text-align: center; word-wrap: break-word;'>100<", ">Keifer</td><td style='text-align: center; word-wrap: break-word;'>106<"),
    (862, ">Fausnaugh</td><td style='text-align: center; word-wrap: break-word;'>579, 583, 613<", ">Fausnaugh</td><td style='text-align: center; word-wrap: break-word;'>579, 583, 615<"),
    (864, ">Goforth</td><td style='text-align: center; word-wrap: break-word;'>111<", ">Goforth</td><td style='text-align: center; word-wrap: break-word;'>114<"),
    (864, ">Glover</td><td style='text-align: center; word-wrap: break-word;'>259<", ">Glover</td><td style='text-align: center; word-wrap: break-word;'>252<"),
    (864, ">Goble</td><td style='text-align: center; word-wrap: break-word;'>260<", ">Goble</td><td style='text-align: center; word-wrap: break-word;'>266<"),
    (864, ">Gode</td><td style='text-align: center; word-wrap: break-word;'>341<", ">Gode</td><td style='text-align: center; word-wrap: break-word;'>343<"),
    (864, ">Godfrey</td><td style='text-align: center; word-wrap: break-word;'>129, 661<", ">Godfrey</td><td style='text-align: center; word-wrap: break-word;'>129, 667<"),
    (884, ">— Inez 804<", ">— Inez 805<"),
    # the same, found column by column on the index pages whose right-hand column runs into the gutter (PDF 862-886);
    # each checked on the scan, and the name is on just one page that fits the digits still visible
    (862, "Farris</td><td style='text-align: center; word-wrap: break-word;'>232, 79", "Farris</td><td style='text-align: center; word-wrap: break-word;'>232, 792"),
    (862, "Featherstone</td><td style='text-align: center; word-wrap: break-word;'>350, 39", "Featherstone</td><td style='text-align: center; word-wrap: break-word;'>350, 395"),
    (862, "Fegely</td><td style='text-align: center; word-wrap: break-word;'>70", "Fegely</td><td style='text-align: center; word-wrap: break-word;'>701"),
    (862, "Fegleman</td><td style='text-align: center; word-wrap: break-word;'>43", "Fegleman</td><td style='text-align: center; word-wrap: break-word;'>435"),
    (862, "Feldhoff</td><td style='text-align: center; word-wrap: break-word;'>542, 60", "Feldhoff</td><td style='text-align: center; word-wrap: break-word;'>542, 604"),
    (862, "Felsinger</td><td style='text-align: center; word-wrap: break-word;'>63", "Felsinger</td><td style='text-align: center; word-wrap: break-word;'>634"),
    (862, "Fensterwald</td><td style='text-align: center; word-wrap: break-word;'>28", "Fensterwald</td><td style='text-align: center; word-wrap: break-word;'>285"),
    (862, "Fernsell</td><td style='text-align: center; word-wrap: break-word;'>74", "Fernsell</td><td style='text-align: center; word-wrap: break-word;'>740"),
    (864, "Gittings</td><td style='text-align: center; word-wrap: break-word;'>49", "Gittings</td><td style='text-align: center; word-wrap: break-word;'>491"),
    (864, "Gogel</td><td style='text-align: center; word-wrap: break-word;'>74", "Gogel</td><td style='text-align: center; word-wrap: break-word;'>747"),
    (864, "Gohmoyer</td><td style='text-align: center; word-wrap: break-word;'>60", "Gohmoyer</td><td style='text-align: center; word-wrap: break-word;'>605"),
    (864, "Gohnaur</td><td style='text-align: center; word-wrap: break-word;'>22", "Gohnaur</td><td style='text-align: center; word-wrap: break-word;'>225"),
    (866, "Hatfield</td><td style='text-align: center; word-wrap: break-word;'>57", "Hatfield</td><td style='text-align: center; word-wrap: break-word;'>577"),
    (866, "Hathorne</td><td style='text-align: center; word-wrap: break-word;'>17", "Hathorne</td><td style='text-align: center; word-wrap: break-word;'>174"),
    (866, "Hatt</td><td style='text-align: center; word-wrap: break-word;'>8", "Hatt</td><td style='text-align: center; word-wrap: break-word;'>87"),
    (866, "Hattaway</td><td style='text-align: center; word-wrap: break-word;'>47", "Hattaway</td><td style='text-align: center; word-wrap: break-word;'>475"),
    (866, "Haupt</td><td style='text-align: center; word-wrap: break-word;'>77", "Haupt</td><td style='text-align: center; word-wrap: break-word;'>770"),
    (866, "Hauser</td><td style='text-align: center; word-wrap: break-word;'>71", "Hauser</td><td style='text-align: center; word-wrap: break-word;'>719"),
    (866, "Hausman</td><td style='text-align: center; word-wrap: break-word;'>69", "Hausman</td><td style='text-align: center; word-wrap: break-word;'>697"),
    (866, "Haveraneck</td><td style='text-align: center; word-wrap: break-word;'>49", "Haveraneck</td><td style='text-align: center; word-wrap: break-word;'>492"),
    (868, "Houston</td><td style='text-align: center; word-wrap: break-word;'>44", "Houston</td><td style='text-align: center; word-wrap: break-word;'>447"),
    (868, "— Joab</td><td style='text-align: center; word-wrap: break-word;'>73", "— Joab</td><td style='text-align: center; word-wrap: break-word;'>75"),
    (868, ">— John</td><td style='text-align: center; word-wrap: break-word;'>3<", ">— John</td><td style='text-align: center; word-wrap: break-word;'>36<"),
    (868, ">— Wm</td><td style='text-align: center; word-wrap: break-word;'>7<", ">— Wm</td><td style='text-align: center; word-wrap: break-word;'>77<"),
    (870, "Kehl</td><td style='text-align: center; word-wrap: break-word;'>51", "Kehl</td><td style='text-align: center; word-wrap: break-word;'>511"),
    (870, "Keirns</td><td style='text-align: center; word-wrap: break-word;'>62", "Keirns</td><td style='text-align: center; word-wrap: break-word;'>622"),
    (872, "Lester</td><td style='text-align: center; word-wrap: break-word;'>461", "Lester</td><td style='text-align: center; word-wrap: break-word;'>468"),
    (872, "Letts</td><td style='text-align: center; word-wrap: break-word;'>5", "Letts</td><td style='text-align: center; word-wrap: break-word;'>57"),
    (874, "Marshburn</td><td style='text-align: center; word-wrap: break-word;'>20", "Marshburn</td><td style='text-align: center; word-wrap: break-word;'>201"),
    (876, "— Bonnie</td><td style='text-align: center; word-wrap: break-word;'>662", "— Bonnie</td><td style='text-align: center; word-wrap: break-word;'>665"),
    (876, ">— Elizabeth</td><td style='text-align: center; word-wrap: break-word;'>5<", ">— Elizabeth</td><td style='text-align: center; word-wrap: break-word;'>55<"),
    (876, ">— George</td><td style='text-align: center; word-wrap: break-word;'>21<", ">— George</td><td style='text-align: center; word-wrap: break-word;'>217<"),
    (876, "— Henry</td><td style='text-align: center; word-wrap: break-word;'>12", "— Henry</td><td style='text-align: center; word-wrap: break-word;'>121"),
    (876, "— Johnathan</td><td style='text-align: center; word-wrap: break-word;'>21", "— Johnathan</td><td style='text-align: center; word-wrap: break-word;'>214"),
    (876, "— Margaret</td><td style='text-align: center; word-wrap: break-word;'>40", "— Margaret</td><td style='text-align: center; word-wrap: break-word;'>408"),
    (876, "— Mary</td><td style='text-align: center; word-wrap: break-word;'>305, 327, 33", "— Mary</td><td style='text-align: center; word-wrap: break-word;'>305, 327, 330"),
    (876, "— Sarah</td><td style='text-align: center; word-wrap: break-word;'>37", "— Sarah</td><td style='text-align: center; word-wrap: break-word;'>372"),
    (876, "Morrison</td><td style='text-align: center; word-wrap: break-word;'>39, 185, 22", "Morrison</td><td style='text-align: center; word-wrap: break-word;'>39, 185, 224"),
    (876, "Morrow</td><td style='text-align: center; word-wrap: break-word;'>11", "Morrow</td><td style='text-align: center; word-wrap: break-word;'>117"),
    (876, "Morsey</td><td style='text-align: center; word-wrap: break-word;'>37", "Morsey</td><td style='text-align: center; word-wrap: break-word;'>372"),
    (876, "Morton</td><td style='text-align: center; word-wrap: break-word;'>50", "Morton</td><td style='text-align: center; word-wrap: break-word;'>501"),
    (876, "Moseley</td><td style='text-align: center; word-wrap: break-word;'>4", "Moseley</td><td style='text-align: center; word-wrap: break-word;'>47"),
    (876, "Mosely</td><td style='text-align: center; word-wrap: break-word;'>79", "Mosely</td><td style='text-align: center; word-wrap: break-word;'>794"),
    (876, "Moss</td><td style='text-align: center; word-wrap: break-word;'>66", "Moss</td><td style='text-align: center; word-wrap: break-word;'>669"),
    (878, "Reveson</td><td style='text-align: center; word-wrap: break-word;'>46", "Reveson</td><td style='text-align: center; word-wrap: break-word;'>467"),
    (878, "Reyh</td><td style='text-align: center; word-wrap: break-word;'>45", "Reyh</td><td style='text-align: center; word-wrap: break-word;'>452"),
    (878, "Reynolds</td><td style='text-align: center; word-wrap: break-word;'>97, 98, 12", "Reynolds</td><td style='text-align: center; word-wrap: break-word;'>97, 98, 125"),
    (878, "Rice</td><td style='text-align: center; word-wrap: break-word;'>248, 63", "Rice</td><td style='text-align: center; word-wrap: break-word;'>248, 632"),
    (878, "— Blanche</td><td style='text-align: center; word-wrap: break-word;'>46", "— Blanche</td><td style='text-align: center; word-wrap: break-word;'>467"),
    (878, ">— Helen</td><td style='text-align: center; word-wrap: break-word;'>62<", ">— Helen</td><td style='text-align: center; word-wrap: break-word;'>624<"),
    (882, "— Kate</td><td style='text-align: center; word-wrap: break-word;'>593, 79", "— Kate</td><td style='text-align: center; word-wrap: break-word;'>593, 792"),
    (882, "— Laah</td><td style='text-align: center; word-wrap: break-word;'>65", "— Laah</td><td style='text-align: center; word-wrap: break-word;'>650"),
    (882, "— Lawrence</td><td style='text-align: center; word-wrap: break-word;'>67", "— Lawrence</td><td style='text-align: center; word-wrap: break-word;'>673"),
    (882, "— Lizzie</td><td style='text-align: center; word-wrap: break-word;'>75", "— Lizzie</td><td style='text-align: center; word-wrap: break-word;'>755"),
    (882, "— Lula</td><td style='text-align: center; word-wrap: break-word;'>46", "— Lula</td><td style='text-align: center; word-wrap: break-word;'>468"),
    (882, ">— Peter</td><td style='text-align: center; word-wrap: break-word;'>3<", ">— Peter</td><td style='text-align: center; word-wrap: break-word;'>37<"),
    (882, "— Phoebe</td><td style='text-align: center; word-wrap: break-word;'>22", "— Phoebe</td><td style='text-align: center; word-wrap: break-word;'>221"),
    (882, "— Ross</td><td style='text-align: center; word-wrap: break-word;'>46", "— Ross</td><td style='text-align: center; word-wrap: break-word;'>464"),
    (882, "— Sarah</td><td style='text-align: center; word-wrap: break-word;'>79, 40", "— Sarah</td><td style='text-align: center; word-wrap: break-word;'>79, 401"),
    (882, "— Walter</td><td style='text-align: center; word-wrap: break-word;'>40", "— Walter</td><td style='text-align: center; word-wrap: break-word;'>408"),
    (882, ">— Wm</td><td style='text-align: center; word-wrap: break-word;'>6<", ">— Wm</td><td style='text-align: center; word-wrap: break-word;'>60<"),
    (882, "— Willis</td><td style='text-align: center; word-wrap: break-word;'>70", "— Willis</td><td style='text-align: center; word-wrap: break-word;'>708"),
    (882, "Smock</td><td style='text-align: center; word-wrap: break-word;'>155, 25", "Smock</td><td style='text-align: center; word-wrap: break-word;'>155, 256"),
    (882, "Snavely</td><td style='text-align: center; word-wrap: break-word;'>11", "Snavely</td><td style='text-align: center; word-wrap: break-word;'>119"),
    (882, "Snead</td><td style='text-align: center; word-wrap: break-word;'>47", "Snead</td><td style='text-align: center; word-wrap: break-word;'>474"),
    (882, "Snider</td><td style='text-align: center; word-wrap: break-word;'>63", "Snider</td><td style='text-align: center; word-wrap: break-word;'>630"),
    (882, "Sniff</td><td style='text-align: center; word-wrap: break-word;'>7", "Sniff</td><td style='text-align: center; word-wrap: break-word;'>79"),
    (882, "Snotherly</td><td style='text-align: center; word-wrap: break-word;'>11", "Snotherly</td><td style='text-align: center; word-wrap: break-word;'>119"),
    (882, "Snow</td><td style='text-align: center; word-wrap: break-word;'>41", "Snow</td><td style='text-align: center; word-wrap: break-word;'>413"),
    (882, "Snowden</td><td style='text-align: center; word-wrap: break-word;'>125, 220, 34", "Snowden</td><td style='text-align: center; word-wrap: break-word;'>125, 220, 342"),
    (882, "Snyder</td><td style='text-align: center; word-wrap: break-word;'>709, 73", "Snyder</td><td style='text-align: center; word-wrap: break-word;'>709, 739"),
    (882, "— Floyd</td><td style='text-align: center; word-wrap: break-word;'>33<", "— Floyd</td><td style='text-align: center; word-wrap: break-word;'>333<"),
    (882, "— Clark</td><td style='text-align: center; word-wrap: break-word;'>59", "— Clark</td><td style='text-align: center; word-wrap: break-word;'>593"),
    (882, "— George</td><td style='text-align: center; word-wrap: break-word;'>537, 62", "— George</td><td style='text-align: center; word-wrap: break-word;'>537, 624"),
    (882, "— James</td><td style='text-align: center; word-wrap: break-word;'>39", "— James</td><td style='text-align: center; word-wrap: break-word;'>399"),
    (882, "— Janet</td><td style='text-align: center; word-wrap: break-word;'>24", "— Janet</td><td style='text-align: center; word-wrap: break-word;'>244"),
    (882, "— Robert</td><td style='text-align: center; word-wrap: break-word;'>25", "— Robert</td><td style='text-align: center; word-wrap: break-word;'>253"),
    (882, "— Theresa</td><td style='text-align: center; word-wrap: break-word;'>46", "— Theresa</td><td style='text-align: center; word-wrap: break-word;'>468"),
    (882, "Solder</td><td style='text-align: center; word-wrap: break-word;'>53", "Solder</td><td style='text-align: center; word-wrap: break-word;'>537"),
    (882, "Sollers</td><td style='text-align: center; word-wrap: break-word;'>46", "Sollers</td><td style='text-align: center; word-wrap: break-word;'>464"),
    (886, "Steffen</td><td style='text-align: center; word-wrap: break-word;'>49", "Steffen</td><td style='text-align: center; word-wrap: break-word;'>491"),
    (886, "Stevens</td><td style='text-align: center; word-wrap: break-word;'>75", "Stevens</td><td style='text-align: center; word-wrap: break-word;'>750"),
    (886, "— Frances</td><td style='text-align: center; word-wrap: break-word;'>76", "— Frances</td><td style='text-align: center; word-wrap: break-word;'>761"),
    (886, "— May</td><td style='text-align: center; word-wrap: break-word;'>63", "— May</td><td style='text-align: center; word-wrap: break-word;'>631"),
    (886, "Stevenson</td><td style='text-align: center; word-wrap: break-word;'>337, 57", "Stevenson</td><td style='text-align: center; word-wrap: break-word;'>337, 571"),
    (866, ">Haven(s)</td><td style='text-align: center; word-wrap: break-word;'>57,216,64<", ">Haven(s)</td><td style='text-align: center; word-wrap: break-word;'>57,216,643<"),
    # read from the half-digit left at the gutter, where the name is on more than one page of that ten
    (864, ">Glenn</td><td style='text-align: center; word-wrap: break-word;'>211, 304, 790<", ">Glenn</td><td style='text-align: center; word-wrap: break-word;'>211, 304, 796<"),
    (868, ">— Elijah</td><td style='text-align: center; word-wrap: break-word;'>71<", ">— Elijah</td><td style='text-align: center; word-wrap: break-word;'>70<"),
    (874, ">Martin</td><td style='text-align: center; word-wrap: break-word;'>52, 298, 361<", ">Martin</td><td style='text-align: center; word-wrap: break-word;'>52, 298, 362<"),
    (878, ">Rhodes</td><td style='text-align: center; word-wrap: break-word;'>62<", ">Rhodes</td><td style='text-align: center; word-wrap: break-word;'>651<"),
    (884, 'Wilhelm 507, 530<', 'Wilhelm 507, 536<'),
    (882, "— Susannah</td><td style='text-align: center; word-wrap: break-word;'>18<", "— Susannah</td><td style='text-align: center; word-wrap: break-word;'>181<"),
    (882, "Snodgrass</td><td style='text-align: center; word-wrap: break-word;'>39, 19<", "Snodgrass</td><td style='text-align: center; word-wrap: break-word;'>39, 191<"),
    (862, "74, 325, 34<", "74, 325, 348<"),
    (876, "100, 386, 62<", "100, 386, 621<"),
    (882, "— Amanda</td><td style='text-align: center; word-wrap: break-word;'>74<", "— Amanda</td><td style='text-align: center; word-wrap: break-word;'>743<"),
    (144, ">Pr&#x27;scilla<", ">Priscilla<"),     # a worn "i"
    (729, 'c John 1790-1835\n\nSamuel 1792-1822\n\nCharles (Carl) 1795-1796\n\nWilliam 1797-1810\n\nDrowned in Schuylkill River\n\nJ 3-24\n\nJ 3-25\n\n',
     'c John 1790-1835 J 3-24\n\nSamuel 1792-1822 J 3-25\n\nCharles (Carl) 1795-1796\n\nWilliam 1797-1810\n\nDrowned in Schuylkill River\n\n'),
    (86, 'in 1627 A ...... Martin', 'm 1827 h ...... Martin'),   # Leah's second marriage; the scan's two other readings agree
    # found by comparing the OCR with the scan's text layer and Apple Vision (scripts/read_scan.py)
    (332, 'c. Helen Ruth 1908— E 9-32-420.5\n\nMildred Elaine 1910— E 9-32-420.6\n\nin 1757 1931 — Jésuse Ayres\n\nIla Winifred 1913— E 9-32-420.7\n\nAlice Estelle 1915— E 9-32-420.8', 'c. Helen Ruth 1908— E 9-32-420.5\n\nm 9/14/1929 h William R. Bertelson\n\nMildred Elaine 1910— E 9-32-420.6\n\nm 7/9/1931 h Jesse Ayres\n\nIla Winifred 1913— E 9-32-420.7\n\nm 12/27/1930 h George Smith\n\nAlice Estelle 1915— E 9-32-420.8'),   # dropped and garbled marriages of Helen Ruth, Mildred Elaine and Ila Winifred
    (332, '+ Polk co. Ia.\n\nMar 17, 1871–1919 W. Ruth E. Martin 1899— +Polk Co., Ia.\n\n? James Van Doren 1910— E 9–32–444\n\n2/4/1925\n\n', '+ Polk co. Ia.\n\n? James Van Doren 1910— E 9-32-444\n\n'),   # a garbled duplicate of Fred's marriage and a stray date the scan doesn't print
    (270, "c. Calvin</td><td style='text-align: center; word-wrap: break-word;'>E 8-55-133<", "c. Calvin</td><td style='text-align: center; word-wrap: break-word;'>E 8-55-131<"),   # Calvin's code; William P. is E 8-55-133
    (198, 'h Bodine Burney 1821—1883', 'h Bodine Burney 1821—1833'),   # as printed, though he would have died at 12
    (295, 'Clifford James E 8-62-287\n\nMary Ann 1872—\n\n', 'Clifford James E 8-62-287\n\nMary Ann 1872— E 8-62-287.5\n\n'),   # Mary Ann's code, dropped
    (681, "m 12/24 '1907 h Carl Bochard", 'm 12/24/1937 h Carl Bochard'),   # the third digit is a 3
    (180, 'Samuel Holmes 1869—1886', 'Samuel Holmes 1809—1886'),   # his father E 6-56-121 died in 1849
    (485, '### MILTON ELIJAH STOUT, JR. 1892—\n\nMILTON-ELISHAN STOCK, Oct. 1892\n\n', '### MILTON ELIJAH STOUT, JR. 1892—\n\n'),   # the OCR's garbled duplicate of the heading
    (54, '### E 4-11-3.5\n\n## ELIZABETH STOUT', '### E 4-11-3.5 #E 3-11\n\n## ELIZABETH STOUT'),   # Elizabeth's parent code, dropped
    (64, 'c. Prudence m 1808 h Abraham Van Horn', 'c. Prudence E 5-52-40.5\n\nm 1808 h Abraham Van Horn'),   # Prudence's code, dropped
    (72, "## FREEGIFT STOUT II 1724—1798\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>", "## FREEGIFT STOUT II 1724—1798\n\nm w Elizabeth Stout #E 3-55\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>"),   # his marriage, dropped
    (76, "Rachel Anna</td><td style='text-align: center; word-wrap: break-word;'>E 5-62-63.5</td></tr></table>", "Rachel Anna</td><td style='text-align: center; word-wrap: break-word;'>E 5-62-63.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m 12/10/1791 h Peter Van Dyke</td><td style='text-align: center; word-wrap: break-word;'></td></tr></table>"),   # Rachel Anna's marriage, dropped
    (86, '### c. Peter 1767—1835\n\nJohnathan E 6-11-232', 'c. Peter 1767—1835 E 6-11-231\n\nJohnathan E 6-11-232'),   # Peter's code, dropped
    (88, 'c. Abigail\n\nm 6/20/1758 h John Agnew', 'c. Abigail E 6-21-110.5\n\nm 6/20/1758 h John Agnew'),   # Abigail's code, dropped
    (89, 'Will proved 19 September\n\nc. Harmon 1745—1803\n\nMargaret\n\nm\n\nh John Grigg\n\n+ Richmond Parish\n\nE 6-21-211.5\n\nPriscilla\n\nm\n\nh Thomas Bayeux\n\n+ Richmond Parish\n\n', 'Will proved 19 September 1764: Lib. 12, p 20, N. J. wills.\n\nc. Harmon 1745—1803 E 6-21-211\n\nMargaret E 6-21-211.5\n\nm h John Grigg + Richmond Parish\n\nPriscilla E 6-21-211.6\n\nm h Thomas Bayeux + Richmond Parish\n\n'),   # the codes of Harmon and Priscilla and the end of the will line, dropped
    (109, "daughter in father's will.\n\nBetsy E 6-55-210.6", "daughter in father's will.\n\nc. Anne E 6-55-210.5\n\nBetsy E 6-55-210.6"),   # Anne, dropped
    (133, 'Nancy Ann E 7-11-2121.2\n\nRachel E 7-11-2121.3', 'Susan M. E 7-11-2121.1\n\nNancy Ann E 7-11-2121.2\n\nm 3/31/1802 h Michael Forman\n\nRachel E 7-11-2121.3'),   # Susan M. and Nancy Ann's marriage, dropped
    (136, "<td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>w Mary</td><td style='text-align: center; word-wrap: break-word;'>1772—</td></tr></table>\n\nm h Lewis\n\n", "<td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>w Mary</td><td style='text-align: center; word-wrap: break-word;'>1772—</td></tr></table>\n\n☆6 August 1768, probably in Hunterdon co., N. J. ✠4 February 1831. The following issue by Bible records; see also NY Gen. & Biog. Recs. 54-65.\n\nc. Mary 1789—1824 E 7-22-1110.5\n\nm h ...... Lewis\n\n"),   # William's notes and his daughter Mary, dropped
    (145, '## E 6-41-142\n\n## WILLIAM STOUT\n\n## E 6-41-211\n\n', '## E 6-41-142 #E 5-41-14\n\n## WILLIAM STOUT\n\nProbably lived in Moravian Falls, Wilkes co., N. C.\n\nc. Johnathan E 7-41-1421\n\n## E 6-41-211 #E 5-41-21\n\n'),   # William's notes and son, and the parent codes, dropped
    (156, "<tr><td style='text-align: center; word-wrap: break-word;'>Alice A.</td><td style='text-align: center; word-wrap: break-word;'>m 8/1/1853 h Ralph Hageman</td>", "<tr><td style='text-align: center; word-wrap: break-word;'>Alice A.</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 7-51-1142.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>m 8/1/1853 h Ralph Hageman</td>"),   # Alice A.'s code, dropped
    (160, '# RICHARD STOUT OF NEW JERSEY\n\nLemuel E. 1829—1915', '# RICHARD STOUT OF NEW JERSEY\n\nc. James Pinnell 1819—1903 E 7-52-1213\n\nRheuhama E 7-52-1213.5\n\nEdward E 7-52-1214\n\nLemuel E. 1829—1915'),   # the first three children, dropped
    (168, '## WILLIAM STOUT\n\nRemoved to Alden', '## WILLIAM STOUT\n\nm 4/2/1845 w Cese Moore + Fleming co., Ky.\n\nRemoved to Alden'),   # his marriage, dropped
    (168, "## SHIPMAN STOUT\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>", "## SHIPMAN STOUT\n\nm 6/25/1855 w Aletha E. Moore\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>"),   # his marriage, dropped
    (169, 'c. Mary 1810—1841\n\nm 1829 h Jacob W. Blue', 'c. Mary 1810—1841 E 7-55-1110.5\n\nm 1829 h Jacob W. Blue'),   # Mary's code, dropped
    (173, 'c. Phoebe E. 1842—1895\n\nm 5/15/1877 h Judson E. Dils\n\nMaria Louisa 1845—1883\n\nm 4/13/1879 h Nathaniel Gapen\n\nCharles Wiley 1848—1903\n\nIda R. 1851—1929\n\nson —di Margaret\n\nm 4/26/1878 h Stephen Gapen\n\nE 7-55-1340.5\n\n+ Decatur co.\n\nE 7-55-1340.6\n\n+ Decatur co.\n\nE 7-55-1341\n\nunmarried\n\nE 7-55-1341.5\n\n+ Decatur co.\n\n## E 6-55-141\n\n### HENRY W. STOUT 1807—\n\nHENRY W. STOUT 1807—\n\n', 'c. Phoebe E. 1842—1895 E 7-55-1340.5\n\nm 5/15/1877 h Judson E. Dils + Decatur co.\n\nMaria Louisa 1845—1883 E 7-55-1340.6\n\nm 4/13/1879 h Nathaniel Gapen + Decatur co.\n\nCharles Wiley 1848—1903 E 7-55-1341\n\nIda R. 1851—1929 unmarried\n\nson —di\n\nMargaret E 7-55-1341.5\n\nm 4/26/1878 h Stephen Gapen + Decatur co.\n\n## E 6-55-141 #E 5-55-14\n\n### HENRY W. STOUT 1807—\n\n'),   # the codes split from the children's lines, and Henry's parent code
    (177, '## E 6-55-325\n\n<div style="text-align: center;">ABRAHAM L. STOUT</div>', '## E 6-55-325 #E 5-55-32\n\n<div style="text-align: center;">ABRAHAM L. STOUT</div>'),   # parent code, dropped
    (177, "<tr><td style='text-align: center; word-wrap: break-word;'>c. Norman</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Jesse</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Jared</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Albert</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Hannah</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Clarissa</td><td style='text-align: center; word-wrap: break-word;'></td></tr>", "<tr><td style='text-align: center; word-wrap: break-word;'>c. Norman</td><td style='text-align: center; word-wrap: break-word;'>E 7-55-3251</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Jesse</td><td style='text-align: center; word-wrap: break-word;'>E 7-55-3252</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Jared</td><td style='text-align: center; word-wrap: break-word;'>E 7-55-3253</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Albert</td><td style='text-align: center; word-wrap: break-word;'>E 7-55-3254</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Hannah</td><td style='text-align: center; word-wrap: break-word;'>E 7-55-3254.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Clarissa</td><td style='text-align: center; word-wrap: break-word;'>E 7-55-3254.6</td></tr>"),   # the children's codes, dropped
    (180, 'c. John 1821—1883 E 7-56-1431\n\nRobert Hicks', 'c. John 1821—1883 E 7-56-1431\n\nWilliam 1824— E 7-56-1432\n\nRobert Hicks'),   # William, dropped
    (189, 'm 3/25/1837 w Sarah Wyckoff\n\nEsther 1812—\n\nRachel Stout 1819—\n\nm 10/30/1842 h Judge Levi T. Atchley Amos 1821—\n\nm 2/ /1851 w Theresa Reading\n\nJohn N. 1824—\n\nm\n\nw Emma Fisher', 'm 3/25/1837 w Sarah Wyckoff\n\nWilliam 1817—\n\nm 10/15/1842 w Matilda Hunt\n\nEsther 1812— unmarried\n\nRachel Stout 1819—\n\nm 10/30/1842 h Judge Levi T. Atchley\n\nAmos 1821—\n\nm 2/ /1851 w Theresa Reading\n\nJohn N. 1824—\n\nm w Emma Fisher'),   # William and his marriage, dropped
    (190, 'E 6-62-143\n\nSIMSON STOUT', 'E 6-62-143 #E 5-62-14\n\nSIMSON STOUT'),   # parent code, dropped
    (195, 'Sally E 7-62-3214.5\n\nMary Jane E 7-62-3214.6\n\nJoseph E 7-62-3215', 'Sally E 7-62-3214.5\n\nm 12/18/1834 h Edward Boston\n\nMary Jane E 7-62-3214.6\n\nm 7/11/1842 h Jesse M. Boston\n\nJoseph E 7-62-3215'),   # the daughters' marriages, dropped
    (225, "#### c. Amanda M. 1844—\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h</td><td style='text-align: center; word-wrap: break-word;'>W. R. Elliott</td><td style='text-align: center; word-wrap: break-word;'>E 8-41-041</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>William A. 1848—</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td></tr>", "c. Amanda M. 1844— E 8-41-040.5\n\nm 10/2/1864 h Jacob H. Goodman + Morgan co., Ind.\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h</td><td style='text-align: center; word-wrap: break-word;'>W. R. Elliott</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>William A. 1848—</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>E 8-41-041</td></tr>"),   # Amanda's code and first marriage, dropped; William's code was on her line
    (228, "MARY STOUT 1808—1835\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>E 7-41-2121.6", "MARY STOUT 1808—1835\n\nm h William Stubbs\n\nm 6/13/1834 h Adam Reynard, Jr.\n\nc. Isaiah\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>E 7-41-2121.6"),   # her marriages and son, dropped
    (234, 'c. Anne 1826— E 8-41-251.5\n\nm h William Beckford\n\nm\n\nPhoebe 1829—\n\nm\n\nm\n\nElizabeth 1831—\n\nm 10/10/1850\n\nEliza Jane 1833—\n\nm 5/27/1859\n\nSarah 1835—\n\nm\n\nh\n\nWilliam Beckford\n\nE 8-41-251.6\n\nh Coombs Branson\n\nh ...... Jarrett\n\nE 8-41-251.7\n\n+ Grant co., Ind. no issue\n\nh Thomas Mills\n\n+ Grant co., Ind. E 8-41-251.8\n\nh Nathan Arnold\n\nGeorge 1839—1928\n\nThomas J. 1856—\n\nAngeline 1858—\n\nm 6/22/1876\n\nh Harrison Pegau\n\nE 8-41-252\n\nE 8-41-253\n\nE 8-41-253.5\n\n+ Grant co., Ind.\n\n## E 7-41-2212\n\n', 'c. Anne 1826— E 8-41-251.5\n\nm h William Beckford\n\nPhoebe 1829— E 8-41-251.6\n\nm h Coombs Branson\n\nm h ...... Jarrett\n\nElizabeth 1831— E 8-41-251.7\n\nm 10/10/1850 h Albert Cottrell + Grant co., Ind.\n\nEliza Jane 1833— no issue\n\nm 5/27/1859 h Thomas Mills + Grant co., Ind.\n\nSarah 1835— E 8-41-251.8\n\nm h Nathan Arnold\n\nGeorge 1839—1928 E 8-41-252\n\nThomas J. 1856— E 8-41-253\n\nAngeline 1858— E 8-41-253.5\n\nm 6/22/1876 h Harrison Pegau + Grant co., Ind.\n\n## E 7-41-2212 #E 6-41-221\n\n'),   # the children's lines, split from their codes and marriages; Stephen's parent code
    (234, '### E 7-41-2220.5\n\n## ANN STOUT', '### E 7-41-2220.5 #E 6-41-222\n\n## ANN STOUT'),   # parent code, dropped
    (239, '### c. Robert R\n\nm 1/8/1871 h Solomon Varner\n\nRoxannah V. 1851—\n\nCottonwood Falls E 8-41-375.7\n\n+ Cottonwood Falls, Kansas\n\nPhoebe Jane', 'c. Robert R. E 8-41-375\n\nSarah Ann E 8-41-375.5\n\nm h Edward Oldberry\n\nAmanda Ellen 1849— E 8-41-375.6\n\nm 1/8/1871 h Solomon Varner + Cottonwood Falls\n\nRoxannah V. 1851— E 8-41-375.7\n\nm 2/12/1871 h W. J. Hunt + Cottonwood Falls\n\nDavid A. 1852— E 8-41-376\n\nm 12/1/1878 w Flora Bond 1858—\n\n+ Cottonwood Falls, Kansas\n\nPhoebe Jane'),   # Sarah Ann, Amanda Ellen, David A. and two marriages, dropped
    (252, "c. Clarissa 1817—1861. E 8 51 200 5\n\nc. Clarissa 1817—1861\n\n\n\nE 8-51-200.5\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>m 4/5/1841</td><td style='text-align: center; word-wrap: break-word;'>h Eber Taylor 1811—1861</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>+ Van Buren co., Iowa</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Emily 1818—</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>St. Ledger 1821—1895</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Elizabeth 1823—</td><td style='text-align: center; word-wrap: break-word;'></td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m 12/6/1838</td><td style='text-align: center; word-wrap: break-word;'>h William Crawford</td></tr></table>\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>+ Van Buren co., Iowa</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Milton", "c. Clarissa 1817—1861 E 8-51-200.5\n\nm 4/5/1841 h Eber Taylor 1811—1861 + Van Buren co., Iowa\n\nEmily 1818— E 8-51-200.6\n\nSt. Ledger 1821—1895 E 8-51-201\n\nElizabeth 1823— E 8-51-201.5\n\nm 12/6/1838 h William Crawford + Van Buren co., Iowa\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>Milton"),   # the codes of Emily, St. Ledger and Elizabeth, dropped
    (260, 'DANIEL J. STOUT 1820—\n\nSarah E. E 8-52-200.6\n\nm b Jacob Price\n\nAmanda E 8-52-200.7\n\nm h George Davis\n\nFletcher\n\nunmarried\n\nLived at Shock P. O., W. Va.\n\nAda L.\n\nE 8-52-201.5\n\nm b A. C. Stump\n\nArlinam\n\nE 8-52-201.6\n\nh E. M. Rifle', 'DANIEL J. STOUT 1820—\n\nm w Catherine Wilson\n\nc. Mary E. E 8-52-200.5\n\nm h Daniel Shower\n\nSarah E. E 8-52-200.6\n\nm h Jacob Prine\n\nAmanda E 8-52-200.7\n\nm h George Davis\n\nFletcher unmarried\n\nLived at Shock P. O., W. Va.\n\nAda L. E 8-52-201.5\n\nm h A. G. Stump\n\nArlina E 8-52-201.6\n\nm h E. M. Riffle'),   # his marriage and daughter Mary E., dropped; names misread
    (265, '## E 7-54-4341\n\n## WILLIAM THOMAS STOUT 1851—1934\n\n## m 3/16/1916 w Alice May Kendall-Ford\n\n✠ Douglas, Ariz.\n\n', '## E 7-54-4341 #E 6-54-434\n\n## WILLIAM THOMAS STOUT 1851—1934\n\nm 12/19/1872 w Laura Bell Styles —1904 + Mason co., Ky.\n\nm 3/16/1916 w Alice May Kendall-Ford + Douglas, Ariz.\n\n'),   # his first marriage and parent code, dropped
    (265, '## E 7 54-4361\n\n## WILLIAM MOORE STOUT', '## E 7-54-4361 #E 6-54-436\n\n## WILLIAM MOORE STOUT'),   # parent code, dropped
    (275, "E 7-55-2242\n\n#E '6-55-224", 'E 7-55-2242 #E 6-55-224'),   # parent code misread
    (293, "Robert West 1829—di\n\nMary Willis 1832—1920\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>", "Robert West 1829—di\n\nElizabeth Carter 1830—1857 unmarried\n\nMary Willis 1832—1920 E 8-62-230.5\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>"),   # Elizabeth Carter and Mary Willis's code, dropped
    (316, "<td style='text-align: center; word-wrap: break-word;'>m 11/19/1923 h (John) Edward White</td><td style='text-align: center; word-wrap: break-word;'>1856—</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>+ Meigs co., O.</td></tr></table>", "<td style='text-align: center; word-wrap: break-word;'>m 11/19/1923 h (John) Edward White</td><td style='text-align: center; word-wrap: break-word;'>1856—</td></tr><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>+ Meigs co., O.</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Elbert Steadman</td><td style='text-align: center; word-wrap: break-word;'>E 8-64-201</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Gustine Spencer 1875—</td><td style='text-align: center; word-wrap: break-word;'>E 8-64-202</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Abner Chase 1877—1909</td><td style='text-align: center; word-wrap: break-word;'>E 8-64-203</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>Elmer Myron —di</td><td style='text-align: center; word-wrap: break-word;'></td></tr></table>"),   # the last four children, dropped
    (320, 'c. Della Moyella 1868—1895\n\nm-10/5/1892 h Alfred F. Humphrey\n\nE 8-64-300.5\n\n+ Athens co.\n\nEmerson 1872—\n\nElmont Dean 1875—\n\nMyrta Jeanette 1879—1910\n\n) Elma 1882— E 8-64-302.5\n\n) Albert 1882—di Alden 1883—1884', 'c. Della Moyella 1868—1895 E 8-64-300.5\n\nm 10/5/1892 h Alfred F. Humphrey + Athens co.\n\nEmerson 1872— E 8-64-301\n\nElmont Dean 1875— E 8-64-302\n\nMyrta Jeanette 1879—1910 E 8-64-214\n\n) Elma 1882— E 8-64-302.5\n\n) Albert 1882—di\n\nAlden 1883—1884'),   # the children's codes, dropped; Myrta's E 8-64-214 is as printed
    (321, 'E 7-64-7320.5\n\nCAROLINE', 'E 7-64-7320.5 #E 6-64-732\n\nCAROLINE'),   # parent code, dropped
    (327, 'Stella Augusta 1872—\n\nm 9/1/1891', 'Stella Augusta 1872— E 9-21-031.8\n\nm 9/1/1891'),   # Stella's code, dropped
    (333, 'E 8-41-075\n\nRAYMOND V. STOUT 1874—1943', 'E 8-41-075 #E 7-41-1272\n\nRAYMOND V. STOUT 1874—1943'),   # parent code, which the OCR put after his daughter
    (333, 'c. Thelma M. 1905—\n\n#E 7-41-1272\n\nE 9-41-0305\n\n', 'c. Thelma M. 1905— E 9-41-030.5\n\n'),   # Thelma's code
    (348, 'c. Enoch A. 1879—\n\nm 9/10/1904', 'c. Enoch A. 1879— E 9-41-301\n\nm 9/10/1904'),   # Enoch's code, dropped
    (357, 'Walter Everett 1909—\n\nm\n\nw Ina Freeman', 'Walter Everett 1909— E 9-41-532\n\nm w Ina Freeman'),   # Walter's code, dropped
    (364, 'Lena Mary Tott E 5 11 000.0', 'Lena Mary 1894— E 9-41-686.5'),   # garbled
    (372, 'c. Thomas Barnet 1879—\n\nAllen Abia 1882—\n\nWilliam Kennett 1885—\n\nunmarried\n\n\n\nunmarried\n\n', 'c. Thomas Barnet 1879— E 9-52-041\n\nAllen Abia 1882— unmarried\n\nWilliam Kennett 1885— unmarried\n\n'),   # Thomas's code, dropped
    (374, 'Hursey $ ^{265} $ 1877— + Harrison co. c. Glenn Dennis 1898— E 9-52-092\n\n+ Harrison co., W. Va.\n\nRoy L.', 'Hursey $ ^{265} $ 1877— + Harrison co.\n\nc. Glenn Dennis 1898— E 9-52-092\n\nm 5/21/1920 w Iva Dale Turner 1899— + Harrison co., W. Va.\n\nRoy L.'),   # Glenn's marriage, dropped
    (374, 'c. Alexander 1902— E 9-52-1\n\nm 5/16/1929 w Sue Caroline Shuttleworth 1905--.', 'c. Alexander 1902— E 9-52-101\n\nm 5/16/1929 w Sue Caroline Shuttleworth 1905—'),   # Alexander's code, cut short
    (391, 'c. Catherine Tannehill 1912—\n\nm 1933', 'c. Catherine Tannehill 1912— E 9-56-020.5\n\nm 1933'),   # Catherine's code, dropped
    (408, 'Alma 1884—\n\nFreda', 'Alma 1884— E 9-62-291.6\n\nFreda'),   # Alma's code, dropped
    (420, 'c. Burd Helen 1875—1876\n\nHelen May 1877—1900\n\nAlexander Miller III 1879—\n\nEugenie Hay 1882—1937\n\nm 9/ /1918 h Floyd Dewey Winton\n\nE 9-62-550.5\n\nE 9-62-551\n\nE 9-62-551.5\n\nRalph Simpson 1884—\n\n', 'c. Burd Helen 1875—1876\n\nHelen May 1877—1900 E 9-62-550.5\n\nAlexander Miller III 1879— E 9-62-551\n\nEugenie Hay 1882—1937 E 9-62-551.5\n\nm 9/ /1918 h Floyd Dewey Winton + Colorado Springs, Col.\n\nRalph Simpson 1884— E 9-62-552\n\n'),   # the codes split from the children's lines; Ralph's, dropped
    (421, '### ALBERT L. STOUT 1862—\n\n✠ Wapeno co., Iowa\n\n☆Probably', '### ALBERT L. STOUT 1862—\n\nm 12/25/1884 w Elizabeth N. Hoffman 1864— + Jefferson co., Iowa\n\nm 11/5/1913 w Ida Hudson-Phelps $ ^{290} $ 1864— + Douglas co., Neb.\n\nm 8/8/1916 w Harriet E. Fiedler-Walker $ ^{291} $ 1858— + Wapello co., Iowa\n\n☆Probably'),   # his three marriages, dropped (notes 290 and 291 are at the foot of p. 388)
    (429, 'Lula Bell 1908— no issue\n\nPerie', 'Lula Bell 1908— no issue\n\nm 5/12/1934 h Carl Dugan\n\nPerie'),   # Lula Bell's marriage, dropped
    (432, 'm 2/29/1932 h Herbert G. Moore 1899—\n\nLos Angeles Calif\n\nE 8-64-274', 'm 2/29/1932 h Herbert G. Moore 1899— + Los Angeles, Calif.\n\nForrest E 9-64-402\n\nMary E 9-64-402.5\n\nE 8-64-274'),   # Forrest and Mary, dropped
    (449, 'É 10-41-185.5', 'E 10-41-185.5'),   # misread letter
    (459, '## EMERALD ERWIN STOUT 1905—\n\n### + St. George, Utah', '## EMERALD ERWIN STOUT 1905—\n\nm 4/18/1930 w Roma Miles Wallace 1912— + St. George, Utah'),   # his marriage, dropped
    (473, "c. Dessie 1891— E 10-41-660.5\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>+ Orange co., Ind.</td></tr>", "c. Dessie 1891— E 10-41-660.5\n\nm 5/21/1916 h J. Bert Hawkins 1895— + Orange co., Ind.\n\n(Aina) Vivian 1892— E 10-41-660.6\n\nm 10/5/1916 h Frank Stoup 1895— + Orange co., Ind.\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>"),   # Dessie's marriage and her sister Vivian, dropped
    (477, "WILLIAM EARL STOUT\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>", "WILLIAM EARL STOUT\n\nm 2/6/1904 w Bertha J. Floyd + Howard co., Ind.\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>"),   # his marriage, dropped
    (481, 'Calore Clifford 1913— E 10-52-041.6\n\nMary Helen 1916— E 10-52-041.7\n\nMary Helen 1916— E 10-52-041.7\n\n', 'Calore Clifford 1913— E 10-52-041.6\n\nm 6/2/1940 h Glenn C. Wonsettler\n\nMary Helen 1916— E 10-52-041.7\n\n'),   # Calore's marriage, dropped
    (491, 'C. Shirley Scan 1927— E 10-61-050.6', 'c. Shirley Jean 1927— E 10-61-050.5'),   # garbled
    (501, 'c. Alice E 10-62-404.5\n\nm\n\nAlbert L.\n\nGertrude\n\nh\n\nMallory\n\nE 10-62-405\n\nE 10-62-405\n\nGertrude E 10-62-405.5\n\nm b Pitman\n\nm h - - -\n\nLeonard', 'c. Alice E 10-62-404.5\n\nm h ...... Mallory\n\nAlbert L. E 10-62-405\n\nGertrude E 10-62-405.5\n\nm h ...... Pitman\n\nAdeline E 10-62-405.6\n\nm h ...... Jones\n\nLee E 10-62-406\n\nLeonard'),   # Adeline and Lee, dropped
    (517, "m 7/3/1918 w Susie Evelyn Branton 1899—\n\nson 1922— E 11-41-022\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>+ Iredell co., N. C.</td></tr>", "m 7/3/1918 w Susie Evelyn Branton 1899— + Iredell co., N. C.\n\nLived Iredell co., N. C.\n\nc. William Harlee 1919— E 11-41-021\n\nson 1922— E 11-41-022\n\nIda Mae Lois 1924— E 11-41-022.5\n\nm 7/26/1946 h Neal Monroe Speaks 1917— + Iredell co., N. C.\n\n<table border=1 style='margin: auto; word-wrap: break-word;'>"),   # William Harlee and Ida Mae Lois, dropped
    (517, '## GARLAND EDWARD STOUT 1912—\n\nc. George', '## GARLAND EDWARD STOUT 1912—\n\nm 3/24/1938 w Hattie Mae Benfield 1919— + Iredell co., N. C.\n\nLived in Iredell co., N. C.\n\nc. George'),   # his marriage, dropped
    (523, '### REV. CHARLES LAURENCE STOUT 1914—\n\nc. Evangeline 1941—\n\nCharles L., Jr. 1943—\n\nJames Wray 1945—\n\nE 11-41-550.5\n\nE 11-41-551\n\nE 11-41-552\n\n', '### REV. CHARLES LAURENCE STOUT 1914—\n\nm 12/24/1938 w Minnie Ruth Morgan 1919—\n\n☆16 May 1914.\n\nc. Evangeline 1941— E 11-41-550.5\n\nCharles L., Jr. 1943— E 11-41-551\n\nJames Wray 1945— E 11-41-552\n\n'),   # his marriage and birth, dropped; the children's codes
    (529, '## EARL DENT STOUT 1909—\n\n☆16', '## EARL DENT STOUT 1909—\n\nm 7/27/1931 w Wanda Catherine Dennis\n\n☆16'),   # his marriage, dropped
    (548, "child —di</td><td style='text-align: center; word-wrap: break-word;'></td></tr></table>\n\n## B 4-33-1", "child —di</td><td style='text-align: center; word-wrap: break-word;'></td></tr></table>\n\n## B 4-33-1 #B 3-33"),   # parent code, dropped
    (582, 'Lucenda 1835-1862 no issue\n\nJohn 1840', 'Lucenda 1835-1862 no issue\n\nDavid 1837-1924 G 5-11-53\n\nJohn 1840'),   # David, dropped
    (591, "Diehl Duey</td><td style='text-align: center; word-wrap: break-word;'>+Philadelphia</td></tr></table>\n\nW. Marguerite D'Erl. Duty\n\nPhiladelphia\n\n★10 February 1820 at Muhlenburg, Pa. 1880 Was paymaster for Phila. & Reading RR. ✚12 September 1894.\n\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h Samuel R. Kerper", "Diehl Duey</td><td style='text-align: center; word-wrap: break-word;'>+Philadelphia</td></tr></table>\n\n★10 February 1820 at Muhlenburg, Pa. 1880 Was paymaster for Phila. & Reading RR. ✚12 September 1894.\n\n<table border=1 style='margin: auto; word-wrap: break-word;'><tr><td style='text-align: center; word-wrap: break-word;'>c Emily Diehl</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>G 5-13-60.5</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>m</td><td style='text-align: center; word-wrap: break-word;'>h Samuel R. Kerper"),   # Emily Diehl, dropped; a garbled duplicate of the marriage line
    (597, '## G 4-24-3\n\n## George Stoudt 1816-1882\n\n## m          w Hannah Barrel\n\n★2 October 1816 in Berks co., Pa. ✠5 April 1882.\n\n## c Rebecca\n\n', '## G 4-24-3 #G 3-24\n\n## George Stoudt 1816-1882\n\nm w Hannah Barrel\n\n★2 October 1816 in Berks co., Pa. ✠5 April 1882.\n\nc Rebecca G 5-24-30.5\n\n'),   # parent code and Rebecca's code, dropped
    (597, 'G 4-24-4\n\n## Isaac Stoudt', 'G 4-24-4 #G 3-24\n\n## Isaac Stoudt'),   # parent code, dropped
    (644, '## George Benneville Stoudt 1864-\n\nP. Pottinosa, Pa.\n\nc Lottie', '## George Benneville Stoudt 1864-\n\nm 3/22/1884 w Josephine W. Oswaldt 1863—\n\nr Fleetwood, Pa.\n\nc Lottie'),   # his marriage, dropped; the residence garbled
    (675, 'c Harry Richard 1885-\n\n☑Berks co., Pa.\n\n✠7-24-2821', 'c Harry Richard 1885- G 7-24-2821'),   # code garbled; a stray line
    (696, 'G 7-II-5710.5    #G 6-11-571', 'G 7-11-5710.5 #G 6-11-571'),   # misread digits
    (697, 'Jack Gilbert 1942- G 8-11-57\n\n', 'Jack Gilbert 1942- G 8-11-575\n\n'),   # code cut short
    (707, 'G 8-II-301.5\n\nPatricia Louise Stout 1924-\n\nm 8/31/1947 h Donald N. Hawk 1921—\n\n★26 October 1924 at Hamilton, O. 1947 >Elyria, O. c David Allen 1950-\n\n#G 7-11-3212\n\n\n\n+Hamilton', 'G 8-11-301.5 #G 7-11-3212\n\nPatricia Louise Stout 1924-\n\nm 8/31/1947 h Donald N. Hawk 1921— +Hamilton\n\n★26 October 1924 at Hamilton, O. 1947 >Elyria, O.\n\nc David Allen 1950-'),   # code misread; the parent code and place out of line
    (770, "<td style='text-align: center; word-wrap: break-word;'>K 4-13-1</td><td style='text-align: center; word-wrap: break-word;'></td><td style='text-align: center; word-wrap: break-word;'>4V 3 13</td></tr></table>\n\n## K 4-13-1\n\n", '</table>\n\n## K 4-13-1 #K 3-13\n\n'),   # the heading line, garbled into the table; parent code
    (802, "<td style='text-align: center; word-wrap: break-word;'>Maria</td><td style='text-align: center; word-wrap: break-word;'>H 4-16-6.6</td></tr><tr><td style='text-align: center; word-wrap: break-word;'>H 4-11-5</td><td style='text-align: center; word-wrap: break-word;'>H 4-16-6.5</td></tr></table>\n\n## H 4-11-5\n\n", "<td style='text-align: center; word-wrap: break-word;'>Maria</td><td style='text-align: center; word-wrap: break-word;'>H 4-16-6.6</td></tr></table>\n\n## H 4-11-5 #H 3-11\n\n"),   # the heading line, garbled into the table; parent code
    (770, '<tr></table>\n\n## K 4-13-1 #K 3-13', '</table>\n\n## K 4-13-1 #K 3-13'),   # an empty row left by the fix above
    (162, 'm 4/2/1867 w Mary Ann Wolfe', 'm 4/2/1807 w Mary Ann Wolfe'),   # the third digit is a 0, as both other readings have it; he was born 1788
    (460, 'm 1/30/1939 w Nell Sylvester', 'm 1/30/1930 w Nell Sylvester'),   # misread digit
    (270, "<td style='text-align: center; word-wrap: break-word;'>m 2/16/1881 h George P. Williard</td>", "<td style='text-align: center; word-wrap: break-word;'>m 2/16/1831 h George P. Williard</td>"),   # as printed; see book-errors.md
]


# The Reader's Edition: its number (raise it for each release) and who prepared it
EDITION, EDITION_YEAR, EDITOR = "1.5", "2026", "Daniel Stout II"
REPO = "https://github.com/djstout/stout-and-allied-families"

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
CAPS_NAME = r'^(?!\(R\)\s*$)[A-ZÀ-ÖØ-Þ(](?:[A-ZÀ-ÖØ-Þ.,\s“”"\'()_—-]|(?<=\s)(?:Mc|Mac|De|Du|La|Le|Van)(?=[A-Z])|<sup>[^<]+</sup>){2,}(?:(?:ca|p|a)?[\d—–-]+\??\.?\s*)*(?:\(R\))?\s*$'
# ... or in ordinary case, as the later chapters print them: "Chester W. Stout 1903-", "Mary Ellen Stout 1920-".
# Only taken as a heading right after an entry's code, before the entry has a name.
TITLE_NAME = (r"^(?:(?:\(?[A-Z][a-zà-ÿ'’]+\.?\)?|[A-Z]\([a-z]+\)|[A-Z]\.)\s+){1,5}(?:Mc|Mac|De|Van\s)?[A-Z][a-zà-ÿ'’]+(?:-[A-Z][a-z]+)?"
              r"(?:,?\s+(?:Jr|Sr)\.?|\s+I{2,3})?(?:\s*\(R\))?\s*(?:(?:ca|p|a)?[\d—–-]+\??\.?\s*)*(?:\(R\))?\s*$")

PAGE_OFFSET = 34  # Verified constant offset: scan_page = orig_book_page + 34

RUNNING_HEADER_PATTERNS = [
    re.compile(r'^#{1,3}\s*RICH\s*ARD\s+STOUT\s+OF\.?\s+NEW\s+JERSEY\.?\s*$', re.I),
    re.compile(r'^#{1,3}\s*STOUT\s+AND\s+ALLIED\s+FAMILIES\s*$', re.I),
    re.compile(r'^#{1,3}\s*JOHANN\s+MICHAEL\s+ST[AO]UDT\s*$', re.I),
    re.compile(r'^#{1,3}\s*JOHANN\s+PETER\s+ST[AO]?U[DT]T?\s*$', re.I),
    re.compile(r'^#{1,3}\s*JOHANNES\s+ST[AO]UDT\s*$', re.I),
    re.compile(r'^#\s+JOHANN\s+JACOB\s+STAUDT\s*$'),   # page header (all caps, one #); the chapter title is mixed case
    re.compile(r'^#{1,3}\s*INDEX\s*$', re.I),
    re.compile(r'^#{1,3}\s*STOUT\s+INDEX\s*$', re.I),
    re.compile(r'^<div[^>]*>\s*STOUT\s+INDEX\s*</div>\s*$', re.I),
    re.compile(r'^<div[^>]*>\s*INDEX\s*</div>\s*$', re.I),
    re.compile(r'^-{3,}\s*$'),
    re.compile(r'^-\s*[ivxlcdm\d]+\s*-\s*$', re.I),
    re.compile(r'^DD\s+DEDD\s*$'),
]
# Running page headers that also appear mid-page as real person headings ("## DANIEL STOUT"): only strip at top of page.
TOP_OF_PAGE_HEADER_PATTERNS = [
    re.compile(r'^#{1,3}\s*DANIEL\s+STOUT\s*$'),
    re.compile(r'^#{1,3}\s*NICHOLAS\s+STAUDT\s*$'),
    re.compile(r'^#{1,3}\s*JOHN\s+STAUDT\s*$'),
]

# Bottom-of-page footnotes the OCR dropped, transcribed from the scan: {PDF page: ["N. text", ...]}. The build puts each
# among the page's other footnotes in number order, and stops if the page already has that number.
DROPPED_FOOTNOTES = {
    42: ["9. Remarried 1700, Andrew Norwood; third, Benjamin Balgrove."],
    48: ["19. Will 30 April 1777: Lib. 18, p 292, Somerset co., N. J. wills. Mentions all living children.",
         "20. Widow of Wessel Jacobsen Tenbroeck.",
         "23. Will proved 19 April 1773: Lib. 16, p 174, Hunterdon co., N. J. wills."],
    63: ["49. Will 15 April 1806: File 1307R, Hillsborough Twp., Somerset co., N. J.",
         "50. Had two children, Samuel and Amy by marriage to Amy Dougherty.",
         "51. Royal descent from William the Conqueror.",
         "52. Named in administration of brother, St. Ledger’s will.",
         "53. Widow with sons: Joseph, Jesse, Sacket and Nathaniel Moore. This Nathaniel is listed as her son in Johnathan Smith’s will but not in hers. Lib. 40, p 99, file 2034J, N. J. wills. He is probably the one of E 5-56-23.6."],
    66: ["57. Dau. Charles Sexton of Hopewell, N. J."],
    78: ["74. Killed by Indians."],
    98: ["102. Dau. John and Anna Noblitt."],
    102: ["111. See also E 5-52-30.5", "112. Child of John Hart, the Signer."],
    110: ["115. Married secondly, Mary Salter. See also Johnathan Hunt, Sr., will 26 October 1795: Lib. 36, p 142, Hunterdon co., N. J. wills."],
    118: ["126. Previously married Mary Higgins and had sons: Elisha and John.",
          "127. Will 31 December 1825: Book 3, p 335, Harrison co., W. Va. Bequeathed land to brothers on Elk Creek."],
    126: ["128. Uncle of Wilson Marshal who discovered gold in California.",
          "129. Dau. of John Hide and ...... Runyon, Western Precinct, Somerset co., N. J.",
          "130. Not named in will."],
    128: ["131. Remarried p1791, Joshua Higgins.",
          "133. Dau. Timothy and Keziah (Sexton) Brush; see Lib. 40, p 197, Hunterdon co., N. J. wills."],
    138: ["144. Alice’s mother was Elizabeth Coward who married William Williams and secondly, Thomas Laird. Alice herself had a son, John Lloyd, by a first husband of that name."],
    141: ["145. Dau. Andrew and Effee (Ten Eyck) Varick, hatter, NYC.",
          "146. Died in West Indies; buried Trinity Churchyard, New York City.",
          "147. Baptised Trinity Parish, New York City.",
          "148. Cf. will of Peter Worrall, Lib. 27, p 256, Burlington co., N. J. wills. Dau. David and Hannah (Cox?) Hall."],
    143: ["149. Dau. Elnathan and Mary (Runkle) Moore.", "150. Dau. Arnold and Ann (Wetherel) Farmer.",
          "151. No male issue.", "152. Dau. Simon and Johannah (Byce) Suydam.", "153. Dau. Joseph and Mary Leonard.",
          "154. Dau. Daniel and Pleasant (Chauncey) Smith.", "155. Dau. Tilghman Smith."],
    173: ["163. Listed in 1850 census as Caroline but married under name of Frances.",
          "164. Cf will of Coonrod Pickel: Lib. 39, p 306, Hunterdon co., N. J. wills."],
    177: ["166. Dau. Aariah Davis."],
    187: ["175. Dau. Abraham and Margaret (Vandebargh) Deforest.", "176. Unmarried 1850 Census."],
    215: ["183. Dau. George and Abigail Applegate; previously married 20 March 1825, John Garrison Murphy."],
    216: ["184. Two children: Susan Ann and Merrick Tennant Conover by former marriage.",
          "185. Buried Greenwood Cemetery, Brooklyn, N. Y.", "186. Buried Trinity Churchyard, New York City."],
    218: ["187. Buried St. John’s Churchyard, New York City.",
          "188. He remarried twice: Elizabeth Cowgill and Sarah T. Wright.",
          "189. Dau. John and Anna (Voorhees) VanZandt."],
    244: ["200. Dau. Jesse and Mary Cox.", "201. Dau. Thomas and Rosanna Macon.",
          "202. Dau. George W. and Mary Ann (Stout) Wright.", "203. Dau. Isaiah and Malinda Macon.",
          "204. Buried Stout Family plot, Denton, N. C."],
    281: ["216. Dau. William D. and Sarah Nicholson. Died in Nelson Twp.",
          "217. Dau. Samuel and Rebecca (Stanley) Medler of Canada. Resided in Nelson Twp., Kent co., Mich."],
    296: ["226. Buried Hydeburg Methodist Cemetery, 2 miles west of Hannibal, Mo."],
    325: ["239. Dianna in 1850 census.", "240. Dau. Henry and Mary (Ashmore) Jones.",
          "241. She married 14 January 1927, Robert H. Saxton 1903—"],
    344: ["249. Dau. John and Clarinda (Phillips) Langston of Alpine, Utah. Died at Hurricane; buried Rockville, Utah.",
          "251. Dau. William J. and Polly Ann (Parsley) Sherrell.", "252. Dau. Isaiah and Henrietta (Janes) Cox.",
          "253. Dau. James P. and Mary (Richards) Terry."],
    353: ["258. Dau. Alexander and Elizabeth Russell. Father was a miller."],
    386: ["268. Dau. Robert W. and Mary E. (Renfro) Fitch",
          "269. Remarried 12 December 1908, James G. Davis 1872— , in Decatur co., Ind."],
    396: ["278. Dau. James and Jane (Davis) Van Wormer. △Courtland Cemetery.",
          "279. Dau. Charles Basford of Cedar Springs, Mich."],
    379: ["267. Dau. Moses and Rebecca Crawford of Carey, O."],
    406: ["285. Dau. Joseph and Amanda (Mitchell) Simpson; descendant of Joseph Simpson 1730—1798 (R); cf. DAR Lineage Book 127/238. Pvt 9th Va Regiment in Revolution."],
    415: ["287. Daughter Joseph R. and Mattie A. (White) Hill of Waterford, Ky."],
    422: ["290. Daughter Samuel and Clara Hudson.", "291. Daughter Dr. George W. and Mary M. (Branson) Fiedler."],
    426: ["292. Remarried 6 January 1938, Monzel Vertis Anderson 1914— , in Harrison co., W. Va."],
    439: ["300. Dau. Dr. A. S. and Anne S. (Martindale) Purdy."],
    457: ["313. Dau. Joseph Henry and Charlotte (Reed) Earl.", "314. Dau. Theodore and Josephine (Thurston) Martineau."],
    483: ["322. Dau. William and Lillie (Rule) Bell."],
    486: ["323. Dau. Henry and Emma E. (Eicher) Timmerman; remarried, 26 February 1927, Willard H. Stamper, in Dayton, O."],
    490: ["325. Dau. Ray P. and Nora E. (Buskirk) Thompson.",
          "326. Dau. George and Nellie (Grant) Hanna of Solon Twp., Kent co., Michigan."],
    494: ["327. Dau. John and Ella Zimmers."],
    506: ["331. Dau. Frank J. and Emma (Lindsay) Eckert.",
          "332. Dau. Joseph W. and Udoxa (Brown) See; remarried, 5 September 1929, Walter J. Hoopes 1871— , of Iowa, in Orange co., Calif."],
    513: ["337. Daughter George and Alice Hollet."],
    516: ["340. Daughter Bayard and Ella M. (Babcock) Dominick. Father was banker in New York City."],
    526: ["343. Daughter James and Harriet (Miller) Newkirk.", "344. Daughter Arthur and Martha (Clashman) Phillips."],
    530: ["345. Burhl was originally named for his uncle, James Finley Stout, but changed his name because he didn’t get something or other that his uncle had promised him. His mother-in-law married his father; see E 9-62-282."],
    538: ["347. Daughter Adam Simons of Huffler."],
    541: ["355. Daughter Hans Jacob Sontag, juror of General Court at Kussel and Nieder-Selchenbach.",
          "356. Daughter Johann Nickel Britzius, Juror of Court of Justice at Achtelsbach."],
    570: ["367. Tombstone, in German, reads: Here rests the body of a brother of the church, named Michael Staudt, born 1712. Left his widow, 6 sons and 4 daughters. Died the 13th of May 1776, aged 63 years, 5 months."],
    571: ["368. Tombstone: Hier ruhet Johannes Staut, er war geboren den 6 Juni 1737 und starb den 13 October 1801, Alt 64 Jahren, 4 Mon., 7 Tagen."],
    584: ["372. Daughter John and Rachel Mowery"],
    643: ["390. Daughter William and Elizabeth (Kauffman) Hawkins"],
    671: ["406. Daughter Jacob Field of Bluffton"],
    687: ["414. Son Isaac and Rose (Kellstadt) Dunkel; cf G 5-11-41.6", "415. Daughter Leroy and Mary Mae (Broadus) Martin"],
    703: ["419. Daughter Frank and Mary (Buzner) Payne"],
    726: ["434. Daughter John Peter and Anna Catharina (Edinger) Walther", "435. Daughter Johann Philipp Hezel of Worstatt"],
    786: ["460. Remarried Urban F. Lorentz, Carey, O."],
}


OCR_GEN_ID_FIXES = {
    "GI": "G 1", "HI": "H 1", "KO": "K 0", "QI": "Q 1",
    "SI": "S 1", "UI": "U 1", "B1": "B 1", "D1": "D 1",
    "E1": "E 1", "F1": "F 1", "E0": "E 0", "C1": "C 1",
}

GEN_ID_CORE = r'(?:[A-Z]\s*\d+(?:[-.]\d+)*|[IVX]{1,4}[a-z]?|[A-Z]\s*0)'
# 1) Bare ID line: "E 2-3", "## E 2-3", "<div ...>E 2-2</div>", "E 5-64-61 ."
GEN_ID_PAT = re.compile(rf'^(?:(?:#{{1,3}}\s+)|<div[^>]*>\s*)?({GEN_ID_CORE}|GI|HI|KO|QI|SI|UI)(?:(?<=\d)\s*\.)?\s*(?:</div>)?\s*$')
# 2) Same-line ID + #Parent: "E 3-11 #E 2-1", "## E 2-4 #E 1", "E 7-51-1121. #E 6-51-112", "VIId (J 1) # VIc"
GEN_AND_PARENT_PAT = re.compile(rf'^(?:(?:#{{1,3}}\s+)|<div[^>]*>\s*)?({GEN_ID_CORE}(?:\s*\([A-Z]\s*\d+\))?)\s*\.?\s+#\s*({GEN_ID_CORE}(?:\s*(?:and\s+\(?[A-Z]\)?|\([^)]+\))?)?)\s*(?:</div>)?\s*$')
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
    s = re.sub(r'\s*\([A-Z]\s*\d+\)$', '', s)     # "VIId (J 1)": the second numbering is an alias, the first is the id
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
    s = re.sub(r'[♯≠](?=\s*[A-Z]\s*\d)', '#', s)   # OCR sharp/neq misread of "#" before a parent code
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
    res = re.sub(r"<[^>]+>|[A-Za-z']+", lambda m: m.group(0) if m.group(0).startswith("<") else fix_word(m), name)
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


def split_entry_table(tbl_html, in_card_top=False):
    """The OCR sometimes swallowed whole entries into one table: a [code | #parent] row, the NAME row, marriages,
    notes, then the children. Return the lines those entries would have been, or None if there are none."""
    rows = [[(t.strip(), cs) for t, cs in r] for r in parse_table_rows(tbl_html)]
    cells = [[t for t, _ in r if t] for r in rows]

    def is_name_row(c, allow_title=False):
        if not c or re.match(r'^(?:c|t|m|w|h)\.?\s', c[0]):
            return False
        if ENTRY_NAME_CELL_PAT.match(c[0]):
            return True
        if allow_title and len(c) <= 2:
            joined = " ".join(c)
            if len(joined) < 75 and re.match(TITLE_NAME, joined) and not CHILD_LINE_PAT.match(joined):
                return True
        return False

    def is_hdr(i):
        c = cells[i]
        if not (len(c) >= 2 and re.fullmatch(GEN_ID_CORE + r'\.?', c[0]) and re.match(r'^[#♯≠]\s*' + GEN_ID_CORE, c[1])):
            return False
        if i == len(cells) - 1:
            return len(c) == 2
        return is_name_row(cells[i+1], allow_title=True)

    def as_table(rs):
        body = "".join("<tr>" + "".join(f'<td colspan="{cs}">{escape_preserving_tags(t)}</td>' for t, cs in r) + "</tr>"
                       for r in rs)
        return f"<table>{body}</table>" if rs else None

    # a leading [code | #parent] row was already taken off by the preprocessor; then the table starts with the NAME
    if tbl_html.startswith("<table><tr><td colspan"):
        return None
    starts = [i for i in range(len(cells)) if is_hdr(i)]
    lead_name = bool(cells) and len(cells[0]) <= 2 and is_name_row(cells[0], allow_title=in_card_top)
    if not starts and not lead_name:
        return None
    out = []
    bounds = ([-1] if lead_name else []) + starts + [len(rows)]
    if not lead_name and starts[0] > 0:
        out.append(as_table(rows[:starts[0]]))   # the end of the previous person's children
    for a, b in zip(bounds, bounds[1:]):
        k = a
        if a >= 0:
            out.append(f"__ENTRY_HDR__|{pretty_id(cells[a][0])}|{cells[a][1].lstrip('#♯≠').strip()}")
        k = a + 1
        if k >= b:
            continue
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

    def is_name(x, allow_title=False):
        return bool(x and (
            (re.match(r'^#{1,3}\s', x) and not PARENT_REF_PAT.match(x))
            or re.match(CAPS_NAME, x)
            or (allow_title and re.match(TITLE_NAME, x))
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
            if not pref:
                j, nxt = next_item(i)
                if nxt.startswith("__ENTRY_HDR__|"):
                    _, gid2, pref2 = nxt.split("|", 2)
                    k, after = next_item(j)
                    # "H 7-13-1122.5" / "H 6-13-112" / NAME: the second code is the parent (its "#" was lost)
                    if not pref2 and gen_number(gid2) and gen_number(gid) == gen_number(gid2) + 1 and is_name(after, allow_title=True):
                        out.append(f"__ENTRY_HDR__|{gid}|{gid2}")
                        skip.add(j)
                        card_gen = gen_number(gid)
                        continue
            if not pref and card_gen and g and g <= card_gen:
                # same generation as the card we're in (or older): the next entry, whose heading and #parent the
                # OCR dropped, not a child of this one
                out.append(f"__ENTRY_HDR__|{gid}|{implied_parent(gid)}")
                card_gen = g
                continue
            if not pref:
                j, nxt = next_item(i)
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
        if re.match(r'^(?:m\.?\b|w\b|h\b|c\.?\s|r\s+[A-Z]|★|☆|\+|Δ|✠|\d{1,3}\.\s+[A-Z])', s):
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

    def add_dropped_footnotes(m):
        page, body = int(m.group(1)), m.group(2)
        if page not in DROPPED_FOOTNOTES:
            return m.group(0)
        paras = body.split("\n\n")
        for note in DROPPED_FOOTNOTES[page]:
            n = int(note.split(".", 1)[0])
            have = [(i, int(re.match(r'(\d+)\.', p.strip()).group(1))) for i, p in enumerate(paras)
                    if re.match(r'\d{1,3}\.\s', p.strip())]
            if any(k == n for _, k in have):
                raise SystemExit(f"DROPPED_FOOTNOTES (PDF page {page}): footnote {n} is already on the page")
            later = [i for i, k in have if k > n]
            if later:
                at = later[0]
            elif have:
                at = have[-1][0] + 1
            else:          # no footnotes left on the page: they go at its foot, before the closing rule
                at = len(paras)
                while at and paras[at - 1].strip() in ("", "---"):
                    at -= 1
            paras.insert(at, note)
        return f"<!-- Page {page} -->" + "\n\n".join(paras)
    raw = re.sub(r'<!-- Page (\d+) -->(.*?)(?=<!-- Page \d+ -->|\Z)', add_dropped_footnotes, raw, flags=re.S)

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
            at_page_top = True
            for raw_line in pages[p].splitlines():
                s = raw_line.strip()
                if not s:
                    continue
                if any(pat.match(s) for pat in RUNNING_HEADER_PATTERNS):
                    continue
                if at_page_top and any(pat.match(s) for pat in TOP_OF_PAGE_HEADER_PATTERNS):
                    continue
                if re.match(r'^\d{1,3}$', s) and mode != "index":
                    continue
                s = clean_inline(s)
                if not s:
                    continue
                at_page_top = False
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
                # Same-line "E 4-61-3 E 3-61" (missing "#" between child code and parent code)
                m_g2 = re.fullmatch(rf'(?:#{{1,3}}\s+)?({GEN_ID_CORE})\s+({GEN_ID_CORE})', s)
                if m_g2:
                    g1, g2 = pretty_id(m_g2.group(1)), pretty_id(m_g2.group(2))
                    if g1[0] == g2[0] and gen_number(g1) and gen_number(g2) and gen_number(g1) == gen_number(g2) + 1:
                        norm.append(f"__ENTRY_HDR__|{g1}|{g2}")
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
    chapter_gen_id_href = {}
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
                    if cid:
                        xml_id = f"id-{cid}"
                        if xml_id not in used_xml_ids[fname]:
                            href = f"{fname}#{xml_id}"
                            chapter_gen_id_href[(fname, cid)] = href
                            gen_id_href.setdefault(cid, href)
                            used_xml_ids[fname].add(xml_id)

    tree_link_count = 0
    index_link_count = 0
    current_fname = ""

    def resolve_tree_link(ref_text, label_prefix="", label_suffix=""):
        nonlocal tree_link_count
        raw_ref = ref_text.strip().lstrip("#").strip().rstrip(".")
        m = re.match(r'^([A-Z]\s*\d+(?:[-.]\d+)*|[IVX]{1,4}[a-z]?|[A-Z]\s*0)', raw_ref)
        if not m:
            return None
        cid = canonical_id(m.group(1))
        href = chapter_gen_id_href.get((current_fname, cid)) or gen_id_href.get(cid)
        if not href and "." in cid:
            alt = cid.replace(".", "-", 1)
            href = chapter_gen_id_href.get((current_fname, alt)) or gen_id_href.get(alt)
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
        nonlocal current_fname
        current_fname = fname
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
                parts = split_entry_table(s, in_card_top=in_card_top)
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
                # Gather any consecutive standalone child codes (when OCR read the names column, then the codes column).
                codes = [s.split("|", 1)[1]]
                while qi < len(queue) and queue[qi].startswith("__CHILDCODE__|"):
                    codes.append(queue[qi].split("|", 1)[1])
                    qi += 1

                def child_text(b):
                    m = (re.fullmatch(r'<p class="bio">(.*)</p>', b, re.S)
                         or re.fullmatch(r'<p class="single-child"><span class="field-label">Child:</span> (.*)</p>', b, re.S))
                    if not m or "child-ref" in b:
                        return None
                    t = m.group(1).strip()
                    if len(t) >= 70 or not re.match(r'^(?:\?\s+)?(?:\(?[A-Z][a-z]|son\b|dau|daughter\b|child\b|\(?[A-Z]\.)', t):
                        return None
                    if re.search(r'\.\s+[A-Z][a-z]+\s', t) or re.search(r'\bco\.|\bTwp\.|,\s*(?:[A-Z]\.\s*[A-Z]\.|Pa\.|Va\.|Ky\.|Mo\.|Ind\.|Ill\.|Neb\.|Kas\.|Ark\.|Mich\.|Ore\.|Calif\.|Fla\.|Okla\.|Wash\.|Col\.|Tex\.|Id\.|Ohio|Iowa|Utah|Texas|New York|San Antonio|Los Angeles)\b', t):
                        return None
                    if re.match(r'^(?:Lived|Removed|Buried|Born|Died|Drowned|Farmer|Merchant|Teacher|Physician|Lawyer|Grad|Attend|Served|Pvt|Sgt|Capt|Moved|To |In |At |Near |From |Of |Both |All |Wife |Husband |Two |Three |Four |Five |Six |Several |No |None |Unmarried|Children\b|San |Los |New |St\.|Mt\.|Ft\.)', t):
                        return None
                    return t

                def is_viable_for_code(t):
                    if re.search(r'\(died (?:young|in infancy)\)|\b(?:unmarried|no issue|killed in action|sp)\b', t, re.I):
                        return False
                    m_yr = re.search(r'(\d{4})[—–-](\d{4})', t)
                    if m_yr and int(m_yr.group(2)) - int(m_yr.group(1)) <= 12:
                        return False
                    return True

                def make_ref(code):
                    lnk = None if re.search(r'[-.]$', code) else resolve_tree_link(code, "", " →")
                    return (f' <span class="child-ref-wrap">{lnk}</span>' if lnk else
                            f' <span class="child-ref-plain">{html.escape(pretty_id(code))}</span>')

                # Scan backward through the contiguous child block (skipping marriages and short place notes).
                cands = []
                k = len(blocks) - 1
                while k >= 0:
                    bk = blocks[k]
                    if bk.startswith(('<div', '__CHILD__', '<p id="p', '<p class="footnote')):
                        break
                    t = child_text(bk)
                    if t is not None:
                        cands.append((k, t, bk.startswith('<p class="single-child">')))
                        if bk.startswith('<p class="single-child">'):
                            break
                    elif bk.startswith('<p class="marriage'):
                        pass
                    elif bk.startswith('<p class="bio">') and len(bk) < 60:
                        pass
                    else:
                        break
                    k -= 1
                cands.reverse()
                viable = [c for c in cands if is_viable_for_code(c[1])]

                targets = None
                if len(viable) == len(codes):
                    targets = viable
                elif len(codes) == 1 and len(cands) == 1:
                    targets = cands

                if targets:
                    code_by_idx = {targets[j][0]: codes[j] for j in range(len(codes))}
                    for idx_b, t, _ in cands:
                        ref = make_ref(code_by_idx[idx_b]) if idx_b in code_by_idx else ""
                        blocks[idx_b] = f'__CHILD__  <li class="child-item"><span class="child-name">{t}</span>{ref}</li>'
                else:
                    # Fallback: preserve existing single-item behavior if unambiguous, else emit unattached codes.
                    for code in codes:
                        name = ""
                        if len(codes) == 1 and blocks:
                            t = child_text(blocks[-1])
                            if t is not None:
                                name = t
                                blocks.pop()
                        blocks.append(f'__CHILD__  <li class="child-item"><span class="child-name">{name}</span>{make_ref(code)}</li>')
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
                if cid and f"id-{cid}" not in emitted_ids and chapter_gen_id_href.get((fname, cid)) == f"{fname}#id-{cid}":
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
                elif (inner and mode == "genealogy" and in_card_top and len(inner) < 75
                      and ((re.match(CAPS_NAME, inner) and not inner.startswith(("THE ", "ONLY ", "NOTE")))
                           or re.match(TITLE_NAME, inner))):
                    blocks.append(format_person_heading(inner))
                    close_card_top()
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
    <p class="colophon-small">Reader&#x2019;s Edition EDITION_NO · Prepared by EDITOR_NAME</p>
  </div>
</body>
</html>'''.replace("EDITION_NO", EDITION).replace("EDITOR_NAME", EDITOR)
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
        ("This Edition", [("ch33_about.xhtml", "About This Edition")]),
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

    # Which edition this is, who prepared it, and where to find the latest version
    about_body = (
        '<div class="chapter-header"><h1>About This Edition</h1></div>'
        f'<p class="first-para">Reader&#x2019;s Edition {EDITION}, {EDITION_YEAR}. Prepared by {EDITOR}.</p>'
        '<p>This Reader&#x2019;s Edition follows Volume One of <em>Stout &amp; Allied Families</em> by Captain Herald F. '
        'Stout, printed by The Eagle Press, Dover, Ohio, in 1951. The text was read from the Internet Archive&#x2019;s '
        'scan of the book and checked against further readings of the same scan; the person cards, family links and '
        'the Index of People are added to make the genealogy easier to follow.</p>'
        f'<p>The latest version, the scan it was made from and the scripts that build it are at '
        f'<a href="{REPO}">{REPO.removeprefix("https://")}</a>, where you can also report a mistake.</p>')
    chapters.append(("ch33_about.xhtml", "About This Edition", plain_page("About This Edition", about_body), True))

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
    <dc:contributor id="editor">{EDITOR}</dc:contributor>
    <meta refines="#editor" property="role" scheme="marc:relators">edt</meta>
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
