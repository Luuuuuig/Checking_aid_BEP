"""A price list on paper: a PDF whose pages are pictures, or a photo or scan as PNG, JPEG or TIFF (aid/tests/test_list_scan.py;
docs/superpowers/specs/2026-12-22-price-columns-and-scans-design.md).

"Bekijken" makes the searchable copy of the list with the text recognition on this PC (make; aid/readers/ocr_text.py), and from then on
everything that reads the list reads that copy (readable): the price columns, the rows, the days and the currency above the table. Nothing is
read when a file is only chosen, as a page takes seconds. The list goes to no service.

Every picture page is read twice, at two resolutions. A row counts as read only when both readings hold its code on that page with the same
numbers, quantities and currency beside it (doubt); every other row is one for the buyer to check, and is never offered for the list "In Exact invoeren". So is a row on
a line that the text recognition was unsure of (MIN_CONFIDENCE of aid/readers/ocr_text.py), a row with fewer decimals than the prices of the list have, of
which the end can be hidden on the paper (_shortened), and an article beside a damaged code (_damaged). When the readings do not say the same about all
prices, such as the currency above the table, no price is offered (around). A page with a text of its own is read as before, once.

A list that cannot be read as a scan (Refused) has a sentence that says what to do: scan_reading is off, the text recognition is not on this PC, it
has more picture pages than are read, or the reading failed. A PDF that has pages with a text too is then read by those pages, as before.
"""
import math
import re
import threading
from collections import Counter, OrderedDict
from datetime import date
from functools import lru_cache
from pathlib import Path
from statistics import median
from typing import NamedTuple

from aid.readers import ocr_text
from aid.review import list_reading

SUFFIXES = tuple(sorted(ocr_text.PICTURE_SUFFIXES))      # the pictures that a price list may be
SECOND_DPI = 150                                 # the resolution of the second reading; the first is DPI of aid/readers/ocr_text.py
SECOND = ".second.pdf"                            # the end of its name, behind the whole name of the first
LONG_SIDE = 842                                  # of an A4 page, in points: the size at which the pages of a picture file are taken
WIDEST = 1300                                    # a page of a PDF with a longer side was made of a picture of which each pixel is a point
KEPT = 4                                         # the lists whose copies are kept while the page runs

_LOCK = threading.Lock()
_COPIES = None                                   # ItemCopies of aid/review/placing.py, made at the first scan
_MADE: "OrderedDict[tuple, Scan]" = OrderedDict()        # (path, its state) -> its copies
_NUMBER = re.compile(r"[\d.,]*\d[\d.,]*")


class Scan(NamedTuple):
    """The two readings of a list, each a PDF with the picture of a page and its text under it, and the pages that are pictures."""
    copy: Path
    second: Path
    pages: tuple[int, ...]


class Refused(ValueError):
    """A list that is a scan and cannot be read: `reason` is "off", "missing", "pages" (then `pages` says how many) or "failed"."""

    def __init__(self, reason: str, pages: int = 0):
        super().__init__(reason)
        self.reason, self.pages = reason, pages


def picture(path) -> bool:
    """Whether the file is a picture by its name."""
    return bool(path) and Path(path).suffix.lower() in SUFFIXES


def _key(path: Path) -> tuple:
    return (str(path), *list_reading.file_state(path))


@lru_cache(maxsize=8)
def _picture_pages(path: str, state: tuple) -> tuple[int, ...]:
    return tuple(ocr_text.picture_pages(Path(path)))


def picture_pages(path: Path) -> tuple[int, ...]:
    """The pages of the list that are pictures, found once for one state of the file; () for a spreadsheet, and for a file that is gone."""
    path = Path(path)
    if path.suffix.lower() != ".pdf" and not picture(path):
        return ()
    try:
        return _picture_pages(str(path), list_reading.file_state(path))
    except OSError:
        return ()


def made(path: Path) -> Scan | None:
    """The copies of the list, when they were made for the file as it is now and are still there."""
    try:
        scan = _MADE.get(_key(Path(path)))
    except OSError:
        return None
    return scan if scan is not None and scan.copy.is_file() and scan.second.is_file() else None


def scanned(path: Path) -> bool:
    """Whether what is read of the file comes from the text recognition: a scan whose copies were made, or one of those copies."""
    return made(path) is not None or any(Path(path) in (scan.copy, scan.second) for scan in _MADE.values())


def read_pages(path: Path) -> tuple[int, ...]:
    """The pages of the list, or of one of its copies, whose text comes from the text recognition; () for any other file. The other pages of
    such a list hold printed text."""
    scan = made(path) or next((scan for scan in _MADE.values() if Path(path) in (scan.copy, scan.second)), None)
    return () if scan is None else tuple(scan.pages)


def readable(path: Path) -> Path:
    """The file whose text is that of the list: the searchable copy of a scan once it was made, else the list itself."""
    scan = made(path)
    return Path(path) if scan is None else scan.copy


def pages(path: Path) -> int:
    """The number of pages of a list on paper or a PDF; that of its picture pages for a picture file."""
    import pypdfium2 as pdfium

    if picture(path):
        return len(picture_pages(path))
    book = pdfium.PdfDocument(str(path))
    try:
        return len(book)
    finally:
        book.close()


def wanted(path: Path, settings) -> None:
    """Raises Refused when the list is on paper alone and its pages will not be read: the setting is off, the text recognition is missing, or there
    are too many. Of a PDF that has a page of text the other pages are read."""
    found = picture_pages(path)
    if not found or pages(path) > len(found):
        return
    if settings is None or not ocr_text.reads_scans(settings):
        raise Refused("missing" if settings is not None and settings.scan_reading else "off")
    if len(found) > ocr_text.MAX_PICTURE_PAGES:
        raise Refused("pages", len(found))


def make(path: Path, settings, cases_root: Path) -> Scan | None:
    """Reads the picture pages of the list twice and keeps both copies; None for a list without a picture page, and for a PDF that is read by its
    other pages because its picture pages cannot be. Raises Refused for a list of pictures alone that cannot be read. A second call for the same
    file gives the copies of the first."""
    global _COPIES
    path = Path(path)
    found = picture_pages(path)
    if not found:
        if picture(path):                        # a picture by its name that no program can open
            raise Refused("failed")
        return None
    with _LOCK:
        if not (reads := settings is not None and ocr_text.reads_scans(settings)):
            _MADE.pop(_key(path), None)          # read before the setting was turned off
        elif (scan := made(path)) is not None:
            return scan
        wanted(path, settings)
        try:
            if not reads or len(found) > ocr_text.MAX_PICTURE_PAGES:
                return None                      # a PDF that is read by its pages with text
            try:
                if _COPIES is None:
                    from aid.review.placing import ItemCopies

                    _COPIES = ItemCopies(keep=KEPT)
                kept = _COPIES.of(cases_root, path.name, path.read_bytes())
                second = kept.copy.with_name(kept.copy.name + SECOND)
                if not second.is_file():
                    ocr_text.searchable_copy(kept.original, second, SECOND_DPI)
            except Exception as error:
                raise Refused("failed") from error
        except Refused:
            if pages(path) > len(found):
                return None
            raise
        scan = _MADE[_key(path)] = Scan(kept.copy, second, found)
        while len(_MADE) > KEPT:
            _MADE.popitem(last=False)
        return scan


# --- titles on a scan ---

_DUTCH = ("prijs", "nettoprijs", "stukprijs", "artikelnummer", "artikel", "artikelcode")
LEVELS = ("Brons", "Bronze", "Zilver", "Silver", "Silber", "Platina", "Standaard", "Standard", "Dealer", "Partner")
NO_TITLES = {"grijs", "prime"}                   # words of their own that are one letter away from a title
OTHERS = ("Korting", "Rabatt", "Discount", "Staffel", "Aantal", "Quantity", "Menge", "Omschrijving", "Voorraad", "Valuta")
_CODE = re.compile(r"(?=.*\d)(?=.*[A-Za-z])[\w./-]{4,}|.*\d{5,}.*")      # what no title is: an item code
_GLUED = re.compile(r"[^\W\d_]{2,}(\d[\d.,]*)")
_AMOUNT = re.compile(r"[\d.,]*\d[.,]\d{2}")
_MARK = re.compile(r"[\d.,/+<>=\u2265\u2264-]*\d[\d.,/+<>=\u2265\u2264-]*")      # digits and signs: 10+, 1-9, 01-07-2027


@lru_cache(maxsize=1)
def _titles() -> dict:
    """The titles that the tab knows for an item code, a price, a customer level and what else says how a price counts (OTHERS), of five letters or
    more, each with what it is a title of."""
    from aid.review.price_review import CODE, PRICE

    return {**{word.casefold(): word for word in OTHERS},
            **{word.casefold(): kind for kind, words in (("level", LEVELS), ("price", PRICE), ("code", CODE)) for word in words if len(word) >= 5}}


def _apart(one: str, other: str) -> int:
    """How many letters must be changed, added or left out to make one word the other."""
    row = list(range(len(other) + 1))
    for n, letter in enumerate(one, 1):
        before, row = row, [n]
        for m, sign in enumerate(other, 1):
            row.append(min(before[m] + 1, row[m - 1] + 1, before[m - 1] + (letter != sign)))
    return row[-1]


@lru_cache(maxsize=4096)
def title_of(word: str) -> str:
    """The known title that a word of a scan stands for: itself, or the title that one letter is wrong in (two in a title of twelve letters or
    more). Of several as near that all say the same thing, a Dutch one first ("Pris" is "Prijs" and not "Preis"); of several that do not, none."""
    read = word.casefold()
    if len(read) < 4 or not read.isalpha() or read in _titles() or read in NO_TITLES:
        return word
    near = {known: kind for known, kind in _titles().items()
            if abs(len(known) - len(read)) <= 2 and _apart(read, known) <= (2 if len(known) >= 12 else 1)}
    if len(set(near.values())) != 1 or "level" in near.values() and len(near) > 1:
        return word
    return min(near, key=lambda known: (known not in _DUTCH, _apart(read, known), known)).capitalize()


def _row_of_titles(words: list[str]) -> list[str] | None:
    """The words of a line with each title that one letter is wrong in as that title, when the line is a row of titles: two of its words are titles
    that the tab knows, and none is an item code or an amount. None for any other line: "grijs" in a description is no price."""
    from aid.review.price_review import CODE, PRICE, key

    if any(_CODE.fullmatch(word) or _AMOUNT.fullmatch(word) for word in words):
        return None
    said = [title_of(word) for word in words]
    return said if sum(word.casefold() in _titles() or key(word) in CODE | PRICE for word in said) >= 2 else None


def mended(copy: Path, pages: tuple) -> tuple:
    """The pages of a searchable copy (price_tiers.pdf_pages) as the printed page has them: its columns upright, the known titles with a letter read wrong
    as those titles, and a page of a picture file at the size of an A4 page, whatever its resolution: the distances that part two cells
    are those of a printed page. The copy puts the words of a crooked page in level rows, but each lower row stands further to one side: at 0.8
    degrees 11 points from the top of the page to its foot, more than the distance at which a code still counts as standing under its title. The
    slant is the one that the text recognition measured (OcrPage). A page with a text of its own stays as it is."""
    import pypdfium2 as pdfium

    record = ocr_text.ocr_record(copy)
    lean = {page.page: math.tan(math.radians(page.slant)) for page in (record.pages if record else ())}
    book = pdfium.PdfDocument(str(copy))
    try:
        sides = [max(page.get_size()) for page in book]
    finally:
        book.close()

    def page_of(number: int, width: float, lines: list) -> tuple:
        if number not in lean:
            return width, lines
        size = LONG_SIDE / sides[number - 1] if picture(record.original) or sides[number - 1] > WIDEST else 1.0
        out = []
        for line in lines:
            texts = _row_of_titles([word["text"] for word in line]) or [word["text"] for word in line]
            out.append([dict(word, text=text, x0=(word["x0"] + word["top"] * lean[number]) * size, x1=(word["x1"] + word["top"] * lean[number]) * size,
                             top=word["top"] * size, bottom=word["bottom"] * size) for word, text in zip(line, texts)])
        return width * size, out

    return tuple(page_of(number, width, lines) for number, (width, lines) in enumerate(pages, 1))


# --- the two readings beside each other ---

def _lines(copy: Path, pages: tuple) -> dict:
    """What stands beside each word of the lines of a copy: (page, word) -> for each line with that word (its numbers, what was printed, the currencies it names
    but for the euro). A number is an amount, or a mark of digits and signs, such as a quantity (10+, 1-9) or a day."""
    from aid.review.price_review import CUR, amount
    from aid.review.price_tiers import copy_pages

    def number_of(text: str):
        """What a printed number says: its amount, or its text when it is none (1.250 may be 1250 or 1,25); None for a word."""
        bare = CUR.sub("", text).strip("%*").replace("\u2013", "-")
        if glued := _GLUED.fullmatch(bare):      # "buis1200" in the one reading and "buis 1200" in the other say the same
            bare = glued[1]
        if not _NUMBER.fullmatch(bare):
            return bare if _MARK.fullmatch(bare) else None
        value = amount(bare)
        return bare if value is None else value

    found: dict = {}
    for number, (_, lines) in enumerate(copy_pages(copy, pages), 1):
        for line in lines:
            words = [(word["text"], number_of(word["text"])) for word in line]
            money = frozenset(sign.upper() for text, _ in words for sign in CUR.findall(text)) - {"EUR", "\u20ac"}
            for place, (word, _) in enumerate(words):
                if any(sign.isalnum() for sign in word):
                    beside = [pair for n, pair in enumerate(words) if n != place and pair[1] is not None]
                    found.setdefault((number, word), []).append(([value for _, value in beside], [text for text, _ in beside], money))
    return found


@lru_cache(maxsize=KEPT)
def _compared(copy: str, second: str, pages: tuple, state: tuple) -> tuple[dict, dict, frozenset]:
    record = ocr_text.ocr_record(Path(copy))
    unsure = frozenset((line.page, word) for line in (record.lines if record else ()) if line.confidence < ocr_text.MIN_CONFIDENCE
                       for word in line.text.split())
    return _lines(Path(copy), pages), _lines(Path(second), pages), unsure


def _both(scan: Scan) -> tuple[dict, dict, frozenset]:
    return _compared(str(scan.copy), str(scan.second), tuple(scan.pages), (list_reading.file_state(scan.copy), list_reading.file_state(scan.second)))


def doubt(scan: Scan, page: int, code: str) -> tuple[str, str] | None:
    """Why the row of `code` on `page` is not sure: ("differs", the two numbers read, or "" when the second reading does not hold the code), ("unsure", "")
    for a line that the text recognition was unsure of, or None. None for a page with a text of its own. A code of several words is as sure as
    each of them."""
    if page not in scan.pages:
        return None
    first, second, unsure = _both(scan)
    for word in code.split():
        one, other = first.get((page, word), []), second.get((page, word), [])
        if [(values, money) for values, _, money in one] != [(values, money) for values, _, money in other]:
            pairs = [(a, b) for (values, shown, _), (others, printed, _) in zip(one, other) if len(values) == len(others)
                     for x, y, a, b in zip(values, others, shown, printed) if x != y]
            return "differs", f"{pairs[0][0]} / {pairs[0][1]}" if pairs else ""
        if not one or (page, word) in unsure:
            return "unsure", ""
    return None


def second_only(scan: Scan, codes) -> bool:
    """Whether one of the codes of an article that the first reading does not hold stands in the second: the list may name it after all."""
    first, second, _ = _both(scan)
    wanted = {code.casefold() for code in codes if code}
    return any(word.casefold() in wanted for _, word in second.keys() - first.keys())


def titles_differ(scan: Scan) -> tuple[str, str] | None:
    """The first row of titles that the two readings do not read alike, as both read it (the second "" when nothing there is like it), or None. A title
    that both readings know as the same one is alike, whatever letter was wrong."""
    from aid.review.price_tiers import copy_pages

    def plain(words: list) -> str:
        return re.sub(r"\W", "", "".join(words)).casefold()

    second = copy_pages(scan.second, tuple(scan.pages))
    for number, (_, lines) in enumerate(copy_pages(scan.copy, tuple(scan.pages)), 1):
        if number not in scan.pages:
            continue
        others = [[word["text"] for word in line] for line in second[number - 1][1]] if number <= len(second) else []
        same = {plain(_row_of_titles(words) or words) for words in others}
        for line in lines:
            words = _row_of_titles([word["text"] for word in line])
            if words and plain(words) not in same:
                near = max(others, key=lambda other: len(set(other) & set(words)), default=[])
                return " ".join(words), " ".join(near) if set(near) & set(words) else ""
    return None


_PRICE = re.compile(r"\d[.,]\d{2}(?!\d)")


def _left_out(scan: Scan, items: list) -> list[tuple[str, str]]:
    """The lines of the scanned pages with a price table that hold an amount and are no row of the list as it was read (`items`), each as the codes of the
    rows above and below it ("" for none): an article whose code could not be read stands on such a line. An amount is one with cents anywhere
    on the line, or any number where the prices of the rows near it stand. A row is known by the code in the column of the codes: a description can
    name another article ("vervangt KM-0004")."""
    from aid.review.price_review import amount
    from aid.review.price_tiers import code_begins, pdf_pages, pdf_tables

    codes, places = {}, {}
    for item in items:
        if str(item[3]).isdigit():
            codes.setdefault(int(item[3]), {}).setdefault(item[0], set()).add(item[1])
    for table in pdf_tables(scan.copy):
        places.setdefault(table.page, set()).add(table.code)
    out = []
    for number, (wide, lines) in enumerate(pdf_pages(scan.copy), 1):
        if number not in scan.pages or number not in codes:
            continue
        rows_of = {code.split()[0]: code for code in sorted(codes[number], reverse=True)}

        def code_of(line: list) -> str:
            """The code of the row that a line is; of codes of two words the one that the line begins with."""
            for n, word in enumerate(line):
                if word["text"] in rows_of and any(code_begins(word, place, wide) for place in places.get(number, ())):
                    said = " ".join(other["text"] for other in line[n:]) + " "
                    return max((code for code in codes[number] if said.startswith(code + " ")), key=len, default=rows_of[word["text"]])
            return ""

        known, at = [code_of(line) for line in lines], []
        for line, code in zip(lines, known):
            at += [(word["x0"], word["x1"]) for word in line if code and (value := amount(word["text"])) is not None and value in codes[number][code]]
        rows = [n for n, code in enumerate(known) if code]
        high = median(b[0]["top"] - a[0]["top"] for a, b in zip([lines[n] for n in rows], [lines[n] for n in rows[1:]])) if len(rows) > 1 else 0
        for n, line in enumerate(lines):
            if known[n]:
                continue
            near = rows and lines[rows[0]][0]["top"] < line[0]["top"] < lines[rows[-1]][0]["top"] + 1.5 * high
            if any(_PRICE.search(word["text"]) for word in line) or near and any(
                    _NUMBER.fullmatch(word["text"]) and word["x0"] < end and word["x1"] > start for word in line for start, end in at):
                out.append((next((code for code in reversed(known[:n]) if code), ""), next((code for code in known[n + 1:] if code), "")))
    return out


def left_out(scan: Scan, items: list) -> int:
    """How many lines with an amount are no row of the list (_left_out)."""
    return len(_left_out(scan, items))


ABOUT = ("currency", "tax", "discount", "days", "basis")


@lru_cache(maxsize=2 * KEPT)
def _said(copy: str, state: tuple, today: date) -> tuple:
    """What one reading says of all the prices of the list outside the rows of its table, in the order of ABOUT: the currency (none for the euro),
    whether they are with tax, the discount, the first and the last day, and whether they are for more than one piece."""
    from aid.review.price_review import pdf_tier
    from aid.review.price_tiers import statements, taxed

    path, lines = Path(copy), statements(Path(copy))
    currency = list_reading.list_currency(path, None, "")[0]
    return ("" if currency == "EUR" else currency, any(map(taxed, lines)), list_reading.discount_line(path, None),
            tuple(found and found[0] for found in list_reading.list_days(path, None, "", today)), any(map(pdf_tier, lines)))


def around(path: Path, options=None) -> str:
    """Of what the two readings of a scan do not say the same (ABOUT), "" when they do or for a list that is no scan. A day or a discount about which
    the buyer said something (`options`) is not looked at."""
    scan = made(path)
    if scan is None:
        return ""
    one, other = (_said(str(copy), list_reading.file_state(copy), date.today()) for copy in (scan.copy, scan.second))
    typed = set()
    if options is not None:
        typed |= {"discount"} if options.discount_choice or options.discount_column or options.fixed_discount else set()
        typed |= {"days"} if options.list_from and options.list_to else set()
    return next((about for about, a, b in zip(ABOUT, one, other) if a != b and about not in typed), "")


def rest_of(code: str, whole: str) -> bool:
    """Whether `code` can be what a mark left of the item code `whole`: its beginning or its end, one to three signs short."""
    code, whole = code.casefold(), whole.casefold()
    return 0 < len(whole) - len(code) <= 3 and (whole.startswith(code) or whole.endswith(code))


def _damaged(path: Path, scan: Scan, held, quantity: str) -> set:
    """The articles beside a row whose code can be a damaged one of theirs, in a list with a row for each quantity (the column `quantity`). Where the
    quantity goes up from one row to the next, the two rows are of one article: another code there that is a part of the other (rest_of), or that
    stands between two rows of one article, is a damaged one, whatever article Exact has by that code. Elsewhere it is one that Exact does not know
    (`held`), when both it and the article have fewer rows than the articles of the list usually have, or it stands between two rows of one article."""
    from aid.review.price_tiers import comma_thousands, pdf_tables, whole

    tables, out = [table for table in pdf_tables(path) if table.page in scan.pages], set()
    for table in tables:
        column = next((place for place, title in enumerate(table.titles) if title.casefold() == quantity.casefold()), None)
        if column is None:
            continue
        thousands = comma_thousands(row.cells.get(column, "") for row in table.rows)
        rows = [(row.code, whole(row.cells.get(column, ""), thousands)) for row in table.rows]
        for n, ((code, one), (other, more)) in enumerate(zip(rows, rows[1:])):
            if code != other and one is not None and more is not None and more > one and (
                    rest_of(code, other) or rest_of(other, code) or n + 2 < len(rows) and rows[n + 2][0] == code and (rows[n + 2][1] or 0) > more):
                out |= {code, other}
    if held is None:
        return out
    codes = [row.code for table in tables for row in table.rows]
    counts = Counter(codes)
    usual = Counter(counts.values()).most_common(1)[0][0] if counts else 0
    for n, code in enumerate(codes):
        if held(code) is not None or not code:
            continue
        near = [one for one in (codes[n - 1] if n else "", codes[n + 1] if n + 1 < len(codes) else "") if one and held(one) is not None]
        if len(near) == 2 and near[0] == near[1]:
            out.add(near[0])
        elif counts[code] < usual:
            out |= {one for one in near if counts[one] < usual}
    return out


def _shortened(items: list) -> set:
    """The places in `items` of the prices with fewer decimals than eight of ten prices of the list have, when that is two or more: the end of such a price
    can be hidden or worn on the paper, and both readings then read the same."""
    ends = {n: max(0, -item[1].as_tuple().exponent) for n, item in enumerate(items) if item[1] is not None and str(item[3]).isdigit()}
    usual, count = Counter(ends.values()).most_common(1)[0] if ends else (0, 0)
    return {n for n, end in ends.items() if end < usual} if usual >= 2 and count * 10 >= len(ends) * 8 else set()


def with_doubts(path: Path, items: list, options=None, held=None) -> list:
    """The rows of a list as readpdf (price_review) gives them, each row of a scan that is not sure marked with why ("_scan"). In a list with a row for
    each quantity the articles above and below a line that was left out are not sure either: it may hold the price that counts. Nor are those beside a
    damaged code (_damaged; `held` gives the price in Exact of an item code), and none is when the readings differ in the text around the table."""
    scan = made(path)
    if scan is None:
        return items
    by_quantity = bool(options is not None and options.quantity_column)
    beside = {code for pair in _left_out(scan, items) for code in pair} | _damaged(path, scan, held, options.quantity_column) if by_quantity else set()
    everywhere, short = around(path, options), _shortened(items)

    def why(n: int, item: tuple):
        if everywhere:
            return "around", ""
        return doubt(scan, int(item[3]), item[0]) or (("beside", "") if item[0] in beside else ("unsure", "") if n in short else None)
    return [(*item[:4], dict(item[4], _scan=found), item[5]) if (found := why(n, item)) else item for n, item in enumerate(items)]
