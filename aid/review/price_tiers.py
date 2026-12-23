"""Which price of a price list applies to the buyer, for a list with more than one: a column for each customer level (Brons, Zilver, Goud),
a column for each quantity (1-9, 10-99, 100+), or a row for each quantity. The buyer chooses, on the tab "Prijslijst"; this module finds
what there is to choose and says how far each choice lies from the prices in Exact. A list with one price column has nothing to choose
(aid/tests/test_price_tiers.py; docs/superpowers/specs/2026-12-22-price-columns-and-scans-design.md).

A list as a table (Grid). A spreadsheet is the table that pricelist_page.list_table reads. A PDF is read here as a table too (pdf_grid): the
words of a line closer than TITLE_GAP points are one cell; a line with the title of an item code and two titles more is a row of titles; a
cell of a row under it belongs to the title it stands under or nearest to, and to none when two titles are as near. Titles over two lines
are joined ("Brons / Prijs"), and a title that stands more than once is numbered ("Prijs (2)").

Which columns are prices (price_titles). Nine of ten filled cells of the column are an amount (half of them under a title that says price), and

- its title says a price (Prijs, Nettoprijs, Price 2027) or a quantity (1-9, 10+, vanaf 100), or
- its title names a customer level (Zilver, Dealer, Klant A) or nothing known, and its amounts keep one ratio to those of another price
  column, or to the prices in Exact: a weight or a size does not.

A title that names a weight, a size, a day, a surcharge, a discount, a change or an old price is never one. One that names a pack or a number of pieces
is one when it gives a quantity and its amounts lie at or under those of a price column. What is left is asked about only when it can be the
buyer's price (_to_choose): no gross price beside a net one, no price with tax beside one without, and no price per box beside one per piece. A
gross price beside levels alone (Brutoprijs, Zilver) is one of the choices.

How far each lies (columns, quantities): the middle of the differences, in per cent, between its amounts and the prices in Exact, over the
articles that Exact holds; a price per 100 is taken per piece. The nearest is marked for the buyer and never chosen: after a large price rise
or with a new customer level the nearest one can be the wrong one.
"""
import re
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal as D
from functools import lru_cache
from pathlib import Path
from statistics import median
from typing import NamedTuple

from aid.review import list_reading, list_scan, pdf_columns

QUANTITIES_SHOWN = 12                            # the quantities a question offers; the field "Prijs bij aantal" takes any other
ROWS_JUDGED = 2000                               # the rows of a list by which its columns are judged
_JOIN = " / "                                    # between a title and the one above it, as pricelist_page joins them


class Row(NamedTuple):
    """A row of a list with an item code: the code, the cells by the place of their title, the page of a PDF or the row of the file, the
    whole line of a PDF, the places of the titles under which two amounts stand or one that may belong to another title, and whether a line without
    an item code under the article holds a price that can be a second one of it."""
    code: str
    cells: dict
    place: str
    line: str = ""
    unclear: frozenset = frozenset()
    more: bool = False


class Table(NamedTuple):
    """A table of a PDF: its titles, its rows, the text above its titles, how many of its columns of numbers have no title, how many of its lines hold a
    price and no item code, whether other titles under it end it, of which the rows are not read, and its first rows that carry on the article of the
    page before. `ends` is what a page that goes on without titles is known by: the row of titles and where the amounts of the table stand. `code` is where
    the title of the item codes begins."""
    titles: list
    rows: list
    lead: str
    page: int
    untitled: int = 0
    left: int = 0
    cut: bool = False
    first: tuple = ()
    ends: tuple = ()
    code: float = 0.0


class Grid(NamedTuple):
    """A list as one table: the titles, and the rows with their cells by title."""
    titles: list
    rows: list


class Offered(NamedTuple):
    """A price the buyer can choose: the title of a column or a quantity, the articles compared with Exact, and the middle difference with
    Exact in per cent (None when no article of it is in Exact), the `currency` of prices that are not compared because Exact has another, and
    how many of the prices are `equal` to those of Exact."""
    name: str
    known: int
    middle: D | None
    currency: str = ""
    equal: int = 0


class Asked(NamedTuple):
    """What a list leaves to the buyer: its price columns (when more than one), and the quantities of its rows with the title of the column
    they stand in (when an article has a row for each quantity). Empty for nothing to choose. `only` is the title of the one price column of a
    list that has one, and `untitled` how many columns of numbers of a PDF have no title and so are no choice."""
    columns: tuple = ()
    quantity_title: str = ""
    quantities: tuple = ()
    only: str = ""
    untitled: int = 0


class ColumnAsked(ValueError):
    """A list has more than one price column and the buyer chose none: `titles` are theirs."""

    def __init__(self, titles):
        super().__init__("more than one price column")
        self.titles = list(titles)


# --- what a title says ---

_VAT = r"(?:btw|b\.t\.w\.?|vat|mwst|ust|tax)"
_PRICE = re.compile(rf"prij[sz]|price|preis|prix|precio|tarie?f|netto|\bnet\b|bruto|brutto|\bgross\b|€|\b(?:eur|usd|gbp|chf)\b|\b(?:excl|exkl|zzgl|ohne|zonder)\w*\.?\s*{_VAT}", re.I)
_TAXED = re.compile(rf"\b(?:incl|inkl|inc|met|mit|with)\w*\.?\s*(?:\d+(?:[.,]\d+)?\s*%\s*)?{_VAT}|^\W*(?:\w+\W+){{0,2}}(?:incl|inkl|inclusief|inklusive|including)\W*$", re.I)
_UNTAXED = re.compile(rf"\b(?:excl|exkl|ex|zonder|ohne|without|zzgl)\w*\.?\s*(?:\d+(?:[.,]\d+)?\s*%\s*)?{_VAT}", re.I)
# what a price is with or without, until when it holds, whose it is and for how many years: a title says no other thing with these
_ASIDE = re.compile(
    r"\b(?:excl|exkl|incl|inkl|zonder|ohne|without|zzgl|plus)\w*\.?\s+(?:toeslag|surcharge|zuschlag|bijdrage|statiegeld|deposit|pfand|vervoer|transport|vracht|verzend|freight|shipping|fracht)\w*"
    r"|(?<=\S)\s+\(?(?:met\s+)?(?:geldig|valid|gültig|ingang)\b.*$|\b(?:klant|customer|kunden?|debiteur)\w*?\s*-?\s*(?:nummer|number|nr|no|code)\b\.?"
    r"|(?<=\S)\s+\d+\s*(?:jaar|jaren|years?|jahre?)\b", re.I)
_GROSS = re.compile(r"\bbruto\b|\bbrutto\b|\bgross\b", re.I)
# a title with one of these is never a price, whatever stands under it: a change, an old price, a discount, a code, a day, a surcharge, a basis
_NO_PRICE = re.compile(
    r"stijging|verschil|wijziging|verhoging|increase|difference|\bchange\b|änderung|erhöhung|\boude?\b|vorige?|voorgaande|previous|\bold\b|\balte?r?\b|bisher"
    r"|\blast\s+year|vorjahr|(?:prijs|preis|price)s?\s*[-/]?\s*(?:categorie|kategorie|category|jaar\b|jahr\b|year\b)|preiseinheit|prijseenheid|price\s?units?$|\bkg\b.*netto|netto\s*[-/(]*kg"
    r"|korting|rabatt?\b|discount|remise|nachlass|\bcode|code\b|nummer|number|\bnr\b|\bno\b|datum|\bdate\b|geldig|valid|gültig|ingang|toeslag|surcharge"
    r"|zuschlag|bijdrage|statiegeld|deposit|pfand|vervoer|transport|vracht|verzend|freight|shipping|fracht|marge|margin|\bper$|^basis$|(?:prijs|price|preis)\s*basis|\btota+l|\bsub\s?tota+l|douane|customs|zoll|statist"
    r"|taric|intrastat|\bhs\b|goederen|gewicht|weight|percent|procent|prozent", re.I)
_REDUCED = re.compile(r"\b(?:na|after|nach|met|incl\w*|inkl\w*|less|minus)\s+(?:korting|rabatt?|discount)|(?:korting|discount|rabatt?)(?:s|ed)?\s*(?:prijs|price|preis)", re.I)
# neither is one with these, when it does not say price as well
_OTHER = re.compile(
    rf"\bkg\b|gram|lengte|length|länge|breedte|width|breite|hoogte|height|höhe|diepte|depth|tiefe|dikte|diameter|diam\b|\bmaat\b|\bsize\b|größe|[ø⌀]"
    rf"|\b(?:dn|ah|mah|mm|cm|m|m2|m²|m3|m³|nm|hz|kva|w|watt|kw|volt|v|bar|pn|lm|lumen|kelvin|rpm)\b|\bean\b|gtin|barcode|\bjaar\b|\byear\b|\bjahr\b|\bweek\b|\bwoche\b"
    rf"|voorraad|stock|\blager|levertijd|lead\s?time|lieferzeit|dagen|\bdays\b|\btage\b|{_VAT}|belasting|pagina|\bpage\b|seite|\bland\b|country|origin|oorsprong"
    rf"|omschrijving|description|bezeichnung|vermogen|druk|temperatuur|eenheid|einheit|\bunit\b", re.I)
# a title that names pieces or a pack is one of these, unless it gives a number (Volume 10) or its amounts lie at or under those of a price column
_PIECES = re.compile(
    r"aantal|hoeveelheid|quantity|\bqty\b|menge|stuks|pieces|stück|\bmoq\b|minim|afname|inhoud|content|volume|\bliter\b|verpak|pack|\bvpe\b", re.I)
_PACK = re.compile(
    r"\bper\s*(?:\d|honderd|hundred|duizend|doos|box|karton|verpakking|pak\b|pallet|set\b|rol\b|zak\b|vpe\b)|/\s*(?:\d|doos|box|karton|pallet|vpe\b)|doos|\bbox\b|karton|carton|pallet"
    r"|verpak|\bpack|\bvpe\b|%\s*st|\b100\s*st", re.I)
_LEVEL = re.compile(
    r"brons|bronze|zilver|silver|silber|goud|\bgold\b|platin|diamant|diamond|premium|standaard|standard|staffel|niveau|\blevel\b|\btier\b|klasse|\bclass\b"
    r"|categorie|category|dealer|partner|member|\blid\b|leden|klant|customer|kunde|contract|abonn", re.I)
_START = (r"(?:(?:aantal|quantity|menge|volume|afname|staffel|qty)\s*)?(?:vanaf|v\.?\s?a\.?|ab|from|bij|t/m|tot|bis|up\s+to|staffel|aantal|quantity|menge|volume"
          r"|afname|qty|>=?|≥|<=?|≤)\s*")
_MORE = r"(?:\+|(?:en|of|und|oder|and|or)\s+(?:meer|mehr|more|up))"
_RANGE = rf"(?:(?:-|\u2013|t/m|tot|bis|to)\s*\d[\d.,]*|{_MORE})"
_PIECE = r"(?:st(?:uks?|k|ück|ueck)?\.?|pcs\.?|pieces|x)"
_BULK = r"(?:m|mtr\.?|meters?|metres?|kg|kilo|l|ltr\.?|liters?|litres?|rol(?:len)?|rolls?|dozen|doos|box(?:es)?|paar|pairs?|sets?)"
# "10", "vanaf 10 st", "10-99", "100+"; in metres or kilos only with a word or a range: "6 m" alone is a length
_QUANTITY = re.compile(rf"(?:{_START})?\d[\d.]*\s*{_RANGE}?\s*{_PIECE}?|{_START}\d[\d.]*\s*{_RANGE}?\s*{_BULK}|\d[\d.]*\s*{_RANGE}\s*{_BULK}", re.I)
_AMOUNT = re.compile(r"[€$£¥]?\s*\d[\d.,]*[.,]\d{2}")      # a cell that is an amount, which no title is
_MANY = r"(?:aantal(?:len)?|hoeveelheid|quantity|qty\.?|menge|afname|stuks|st\.?|stück|stueck|pieces|pcs\.?|units)"
_FROM = r"(?:vanaf|van|v\.?a\.?|from|ab)"
_QUANTITY_COLUMN = re.compile(
    rf"(?:min(?:imum)?\.?\s*|bestel\s*|order\s*|staffel\s*|mindest|abnahme|break\s*|bij\s+)?{_MANY}(?:\s*\(?{_FROM}\)?)?(?:\s*\(?{_MANY}\)?)?"
    rf"|{_FROM}(?:\s*\(?{_MANY}\)?)?|staffel|moq|staffel\s*vanaf|min(?:imum)?\.?\s*(?:order|afname)|(?:price|quantity|qty)\s*breaks?", re.I)


def _plain(title: str) -> str:
    """The title without a percentage that is said with a name ("Zilver (20%)", "Goud -28%") and without what it says beside the price (_ASIDE):
    "Uw prijs excl. toeslag", "Prijs geldig vanaf 1 oktober", "Prijs klantnummer 10234", "Contract 3 jaar"."""
    return _ASIDE.sub(" ", re.sub(r"\(?\s*[-\u2013+]?\s*\d[\d.,]*\s*%\s*\)?", " ", title or "")).strip()


def says_quantity(title: str) -> bool:
    """Whether a title is a quantity, or ends on one under another title ("Aantal / 10-99")."""
    return bool(_QUANTITY.fullmatch((title or "").split(_JOIN)[-1].strip()))


def quantity_column(title: str) -> bool:
    """Whether a title is that of a column with the quantity from which a row holds ("Aantal", "Vanaf aantal", "MOQ")."""
    return bool(_QUANTITY_COLUMN.fullmatch((title or "").strip()))


def says_price(title: str) -> bool:
    """Whether a column title says that the column holds a price, or prices from a quantity."""
    plain = _plain(title)
    if says_quantity(title):
        return not re.search(r"korting|rabatt?|discount|%", title, re.I)
    return bool(_PRICE.search(plain)) and not re.search(r"groep|group|gruppe", plain, re.I) and (not _NO_PRICE.search(plain) or bool(_REDUCED.search(plain)))


def says_other(title: str) -> bool:
    """Whether a column title names something that is no price, whatever its cells hold."""
    plain = _plain(title)
    if says_price(title):
        return False
    pieces = _PIECES.search(plain) and not re.search(r"\d", plain)
    return not plain or bool(_OTHER.search(plain) or pieces or _NO_PRICE.search(plain) and not _REDUCED.search(plain))


def taxed(text: str) -> bool:
    """Whether a title or a line says that prices are with tax, and not that they are without."""
    return bool(_TAXED.search(text or "")) and not _UNTAXED.search(text or "")


def says_level(title: str) -> bool:
    """Whether a title names a customer level or a quantity, so what a buyer can be."""
    return says_quantity(title) or bool(_LEVEL.search(_plain(title)))


def without_quantity(title: str) -> str:
    """A price title without the quantity from which it holds: "Staffelprijzen / 10 st" says ten pieces and no price per ten."""
    if not says_quantity(title):
        return title
    return re.sub(r"\bstaffel\w*", " ", _JOIN.join(title.split(_JOIN)[:-1]), flags=re.I)


def gross(title: str) -> bool:
    """Whether a price title is that of a list price: retail (price_review), or a title with the word gross."""
    from aid.review.price_review import retail

    return retail(title) or bool(_GROSS.search(title or ""))


# --- the words of a PDF, and its tables ---

_PLAIN = {0x2010: "-", 0x2011: "-", 0x202F: " ", 0x2009: " ", 0xA0: " "}       # a hyphen that does not break, and narrow spaces in a number


@lru_cache(maxsize=4)
def _pages(path: str, state: tuple, scanned: tuple = ()) -> tuple:
    """(the width, the lines as words from left to right) of each page of a PDF, read once for one state of the file; `scanned` are the pages with the
    words of the text recognition. On any other page the words stand as exactly as they were printed (pdf_columns.spaced)."""
    import pdfplumber

    from aid.review.price_review import PDF_BYTES, PDF_PAGES, PdfLimits

    out = []
    if not 0 < Path(path).stat().st_size <= PDF_BYTES:
        raise PdfLimits
    with pdfplumber.open(path) as book:
        if not 1 <= len(book.pages) <= PDF_PAGES:
            raise PdfLimits
        for number, page in enumerate(book.pages, 1):
            lines, printed = [], number not in scanned
            words = pdf_columns.spaced(page.extract_words(x_tolerance_ratio=0.15)) if printed else page.extract_words()
            for w in words if printed else ():
                w["text"] = w["text"].translate(_PLAIN)
            for w in sorted(words, key=lambda w: w["top"]):
                if not lines or w["top"] - lines[-1][0]["top"] > 3:
                    lines.append([])
                lines[-1].append(w)
            out.append((page.width, [sorted(row, key=lambda w: w["x0"]) for row in lines]))
    return tuple(out)


def pdf_pages(path: Path) -> tuple:
    """The pages of a PDF as their width and their lines of words; a caller changes nothing in them. A scan is read by its searchable copy
    once that was made (list_scan). Raises PdfLimits (price_review) for a PDF of more pages or bytes than the tab reads."""
    if list_scan.scanned(path):
        copy = list_scan.readable(path)
        return _scanned(str(copy), list_reading.file_state(copy), list_scan.read_pages(path))
    return _pages(str(path), list_reading.file_state(path))


def copy_pages(copy: Path, scanned: tuple) -> tuple:
    """The pages of a searchable copy as pdf_pages gives them, each word of the pages `scanned` as the text recognition read it."""
    return _pages(str(copy), list_reading.file_state(copy), scanned)


@lru_cache(maxsize=4)
def _scanned(path: str, state: tuple, pages: tuple) -> tuple:
    return list_scan.mended(Path(path), _pages(path, state, pages))


def _overlap(one: dict, other: dict) -> float:
    return min(one["x1"], other["x1"]) - max(one["x0"], other["x0"])


def _head(row: list, above: list = (), below: list = ()) -> list[dict]:
    """The titles of a line as cells (pdf_columns.cells); a title of an item code that stands close to the title before or behind it, in a line of
    three cells or more, is a cell of its own. A title broken with a hyphen at the end of its line ("Artikel-" over "nummer") is whole."""
    from aid.review.price_review import CODE, key

    head = pdf_columns.cells(row)
    for step, cells in ((-1, pdf_columns.cells(above) if above else []), (1, pdf_columns.cells(below) if below else [])):
        for n, cell in enumerate(head):
            other = next((one for one in cells if _overlap(one, cell) > 0), None)
            first, last = (other, cell) if step < 0 else (cell, other)
            if other is not None and first["text"].endswith("-") and key(whole_ := first["text"][:-1] + last["text"]) in CODE:
                head[n] = dict(cell, text=whole_)
    if len(head) < 3 or any(key(cell["text"]) in CODE for cell in head):
        return head
    for place, cell in enumerate(head):
        words = cell["words"]
        runs = [(b - a, a, b) for a in range(len(words)) for b in range(a + 1, len(words) + 1) if key(" ".join(w["text"] for w in words[a:b])) in CODE]
        if runs:
            _, a, b = max(runs)
            return [*head[:place], *(pdf_columns.joined(part) for part in (words[:a], words[a:b], words[b:]) if part), *head[place + 1:]]
    return head


def _below(cells: list, code: dict, over: list) -> bool:
    """Whether the cells of a line under a row of titles are titles too: two or more, none under the title of the item code, and no amounts. Whole numbers
    are quantities when they rise and stand under prices."""
    from aid.review.price_review import amount

    if len(cells) < 2 or any(_overlap(cell, code) > 0 or re.search(r"\d[.,]\d{2}(?!\d)", cell["text"]) for cell in cells):
        return False
    numbers = [amount(cell["text"]) for cell in cells]
    if all(number is None for number in numbers):
        return True
    return (None not in numbers and all(cell["text"].isdigit() for cell in cells) and numbers == sorted(set(numbers))
            and all(any(_overlap(cell, one) > 0 and (says_price(one["text"]) or quantity_column(one["text"])) for one in over) for cell in cells))


def _group(title: str) -> bool:
    """Whether a title can stand over the columns to its right as well: one of prices, levels or quantities."""
    return says_price(title) or bool(_LEVEL.search(_plain(title))) or quantity_column(title)


def _titled(lines: list, j: int, code: dict, head: list) -> tuple[list, int]:
    """The titles of the row of titles `head` (line j) with what stands over or under them, up to three lines, and the lines that the titles take below
    it. A title of a lower line belongs to the one that it stands under, else to one of a line above the row ("Bruto" over "prijs", with the other titles
    between them in height), else to a title of prices or quantities at its left, which stands over all the columns that follow it."""
    above, below = [], []
    for step, found in ((-1, above), (1, below)):
        n = j + step
        while 0 <= n < len(lines) and len(found) < 3 and abs(lines[n][0]["top"] - lines[n - step][0]["top"]) < 24:
            cells = pdf_columns.cells(lines[n])
            if step > 0 and not _below(cells, code, [*head, *(cell for row in found for cell in row)]):
                break
            found.append(cells)
            n += step
    span = lambda one: one.get("span", one)      # noqa: E731
    titles = list(head)
    for cells in below:
        joined, taken = [], {}
        for cell in cells:
            under = max((one for one in titles if _overlap(cell, span(one)) > 0), key=lambda one: _overlap(cell, span(one)), default=None)
            if under is None:
                over = max((one for row in above[:1] for one in row if _overlap(cell, one) > 0 and _overlap(one, code) <= 0), key=lambda one: _overlap(cell, one),
                           default=None)
                if over is not None:
                    cell = dict(cell, text=over["text"] + _JOIN + cell["text"])
                else:
                    under = next((one for one in reversed(titles) if one["x0"] <= cell["x0"] and one is not code and _group(one["text"].split(_JOIN)[0])), None)
            if under is not None:
                taken.setdefault(id(under), []).append(len(joined))
                cell = dict(cell, text=under["text"] + _JOIN + cell["text"], over=under)
            joined.append(cell)
        for places in taken.values():
            if len(places) == 1:                 # one title over two lines: the next line can stand under either of them
                one = joined[places[0]]
                both = span(one["over"])
                joined[places[0]] = dict(one, span=dict(x0=min(one["x0"], both["x0"]), x1=max(one["x1"], both["x1"])))
        titles = sorted([*(one for one in titles if id(one) not in taken), *joined], key=lambda one: one["x0"])
    for row in above:
        counts = Counter(one["text"].casefold() for one in titles)
        if max(counts.values()) == 1:
            break
        titles = [dict(one, text=max(over, key=lambda cell: _overlap(cell, one))["text"] + _JOIN + one["text"])
                  if one is not code and counts[one["text"].casefold()] > 1 and (over := [cell for cell in row if _overlap(cell, one) > 0]) else one
                  for one in titles]
    return titles, len(below)


def _numbered(titles: list) -> list:
    """The texts of the titles, each once: one that stands more often gets its number from the second on."""
    seen, out = Counter(), []
    for title in titles:
        seen[title.casefold()] += 1
        n = seen[title.casefold()]
        out.append(title if n == 1 else f"{title} ({n})")
    return out


def _blocks(head: list) -> list[tuple[float, float]]:
    """The parts of the page, as (from, to), that the tables of one row of titles take: more than one when a title of an item code stands there
    again with a price behind each, as in a list of two tables side by side."""
    codes = [head[place] for place in _code_places(head)]
    edges = [*(cell["x0"] - 12 for cell in codes[1:]), float("inf")]
    if all(any(says_price(cell["text"]) for cell in head if code["x0"] < cell["x0"] < to) for code, to in zip(codes, edges)):
        return list(zip([float("-inf"), *edges], edges))
    return [(float("-inf"), float("inf"))]


def _code_places(head: list) -> list[int]:
    from aid.review.price_review import code_titles

    return code_titles([cell["text"] for cell in head])


_ASKED = re.compile(r"aanvraag|request|anfrage|overleg|\bn\.?\s?t\.?\s?b\b|\btbd\b", re.I)


def _other_titles(row: list, head: list) -> bool:
    """Whether a line inside a table is a row of other titles, of which none names an item code: three cells or more without a digit, one of which says a
    price. A row that repeats the titles of the table is none."""
    cells = pdf_columns.cells(row)
    return (len(cells) >= 3 and not any(re.search(r"\d", cell["text"]) for cell in cells)
            and any(says_price(cell["text"]) and not _ASKED.search(cell["text"]) for cell in cells)
            and bool({cell["text"].casefold() for cell in cells} - {cell["text"].casefold() for cell in head}))


def pdf_tables(path: Path) -> list[Table]:
    """The tables of a PDF whose row of titles names an item code and at least two titles more."""
    tables, pictures = [], list_scan.read_pages(path)
    for number, (width, lines) in enumerate(pdf_pages(path), 1):
        printed = number not in pictures         # on a scanned page a row without an item code can be one whose code was not read
        texts = [" ".join(w["text"] for w in row) for row in lines]
        heads = []
        for j, row in enumerate(lines):
            if any(_AMOUNT.fullmatch(cell["text"]) for cell in pdf_columns.cells(row)):
                continue                         # a row of the table, whatever its words say ("Dop grijs voor art. 1200")
            head = _head(row, *(lines[n] if 0 <= n < len(lines) and abs(lines[n][0]["top"] - row[0]["top"]) < 24 else [] for n in (j - 1, j + 1)))
            if _code_places(head) and (len(head) >= 3 or len(head) == 2 and j + 1 < len(lines) and len(pdf_columns.cells(lines[j + 1])) >= 2):
                heads.append((j, head))
        if printed and number - 1 not in pictures and tables and tables[-1].page == number - 1 and tables[-1].ends:       # titles that a spreadsheet prints on the first page alone
            table = _goes_on(tables[-1], lines[: heads[0][0]] if heads else lines, texts, width, number)
            if table is not None:
                tables.append(table)
                if table.first:
                    tables[-2:] = _carried_on(tables[-2], tables[-1])
            elif _begins_without_code(lines[: heads[0][0]] if heads else lines, tables[-1], width):
                tables[-1] = tables[-1]._replace(rows=[row._replace(more=row.more or row.code == tables[-1].rows[-1].code) for row in tables[-1].rows])
        for k, (j, head) in enumerate(heads):
            end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
            cut = next((n for n in range(j + 3, end) if _other_titles(lines[n], head)), None)
            blocks = _blocks(head)
            for start, stop in blocks:
                part = lines if len(blocks) == 1 else [[w for w in row if start <= w["x0"] < stop] for row in lines]
                own = [cell for cell in head if start <= cell["x0"] < stop]
                table = _table(part, texts, j, end if cut is None else cut, own, width, number, printed)
                if table is not None:
                    tables.append(table._replace(cut=cut is not None, ends=(k + 1 == len(heads) and cut is None and len(blocks) == 1) and table.ends))
                    if table.first:
                        tables[-2:] = _carried_on(tables[-2] if len(tables) > 1 else None, tables[-1])
    return [table for table in tables if table.rows]


def _goes_on(before: Table, lines: list, texts: list, width: float, number: int) -> Table | None:
    """The rows at the top of a page without titles as rows of the table of the page before (`before`), when it is that table that goes on: its columns end
    or begin at the same places. None when that is not so."""
    head, edges = before.ends
    if any(_other_titles(row, head) for row in lines[:3]):
        return None
    amounts = [w for row in lines for w in row if _AMOUNT.fullmatch(w["text"])]
    same = sum(any(abs(w[side] - edge) <= 2 for side, edge in edges) for w in amounts)
    if not amounts or same * 10 < len(amounts) * 9:
        return None
    table = _table(lines, texts, -1, len(lines), head, width, number, True)
    if table is None or table.untitled > before.untitled or table.titles != before.titles or any(row.unclear for row in table.rows):
        return None
    return table._replace(lead=before.lead)


def _begins_without_code(lines: list, before: Table, width: float) -> bool:
    """Whether the first line with an amount on a page that could not be read as the rest of a table (`before`) has no item code: it can be a price of the
    last article of that table."""
    code = next(cell for place, cell in enumerate(before.ends[0]) if place in _code_places(before.ends[0]))
    first = next((row for row in lines if any(_AMOUNT.fullmatch(w["text"]) for w in row)), None)
    return first is not None and not any(code_begins(w, code["x0"], width) for w in first)


def _carried_on(before: Table | None, table: Table) -> list[Table]:
    """A table whose first rows have a price and no item code, and the one before it: rows with a higher quantity than the last one of the page before
    belong to its article. When that cannot be, or the quantities are not in order, that article has a price more than was read."""
    both = [*([before] if before is not None else []), table]
    if before is None or before.page != table.page - 1 or before.titles != table.titles or not before.rows:
        return [*both[:-1], table._replace(first=(), left=table.left + len(table.first))]
    last = before.rows[-1]
    column = next((place for place, title in enumerate(table.titles) if quantity_column(title)), None)
    asked, kept = whole(last.cells.get(column, "")) if column is not None else None, []
    code = next(place for place in range(len(table.titles)) if place in _code_places([dict(text=title) for title in table.titles]))
    for row in table.first:
        now = whole(row.cells.get(column, "")) if column is not None else None
        if now is None or asked is None or now <= asked:
            rows = [row._replace(more=True) if row.code == last.code else row for row in before.rows]
            kept = [row._replace(more=True) for row in kept]
            before = before._replace(rows=rows)
            break
        kept.append(row._replace(code=last.code, cells={**row.cells, code: last.code}))
        asked = now
    return [before, table._replace(rows=[*kept, *table.rows], first=())]


_IDENT = re.compile(r"[*\u2020\u2021]*(\w[\w./+-]*?)(?:\*+|[\u2020\u2021]+|\(\d\))?")          # an item code, with a mark that refers to a note under the table
_ODD_IDENT = re.compile(r"(\w[^\s,;:!?€$£]*)")                                              # one with another sign in it ("A004#4")
_SCANNED_IDENT = re.compile(r"(\w[\w./+-]*)")
_NEW = {"nieuw", "new", "neu"}
_NO_ROW = {"total", "totaal", "page", "pagina", "subtotal", "subtotaal"}


def code_begins(word: dict, start: float, width: float) -> bool:
    """Whether a word stands where the codes under a title that begins at `start` do, on a page of `width`."""
    return abs(word["x0"] - start) <= max(8, width * 0.012)


def _of_code(words: list) -> bool:
    """Whether the words behind an item code look like the rest of it and not like a description: one or two, each with a digit or of at most three
    capitals ("2RS", "ZZ", "RVS A4")."""
    return len(words) <= 2 and all(re.search(r"\d", w["text"]) or re.fullmatch(r"[A-Z]{1,3}", w["text"]) for w in words)


def _idents(rows: list, titles: list, code: dict, width: float, printed: bool) -> list[tuple[str, list]]:
    """Of each line (its item code, the words that say it), ("", []) for a line without one. The code stands under the beginning of its title; in a text PDF
    also at one other place between the titles beside it, such as numbers at the right of their column. There the words that follow the code at the
    distance of a space belong to it ("6204 2RS"), unless the column holds the descriptions as well: most rows have such words, no text stands in a
    column beside them, and they do not look like the rest of a code (_of_code)."""
    def ident(word: dict) -> str:
        text = word["text"].replace("\u2013", "-") if printed else word["text"]
        found = (_IDENT if printed else _SCANNED_IDENT).fullmatch(text) or printed and re.search(r"\d", text) and _ODD_IDENT.fullmatch(text)
        return found[1] if found else ""

    found = [next((w for w in row if code_begins(w, code["x0"], width) and ident(w)), None) for row in rows]
    place = next(n for n, one in enumerate(titles) if one is code)
    start = titles[place - 1]["x1"] if place else float("-inf")
    stop = titles[place + 1]["x0"] if place + 1 < len(titles) else float("inf")
    priced = [n for n, row in enumerate(rows) if any(_AMOUNT.fullmatch(w["text"]) for w in row)]
    if printed and sum(found[n] is not None for n in priced) * 10 < len(priced) * 9:
        inside = [[w for w in row if start < w["x0"] < stop and ident(w)] for row in rows]
        firsts = [w for n in priced if (w := next((w for w in inside[n] if re.search(r"\d", w["text"])), None)) is not None]
        for edge in (lambda w: w["x1"], lambda w: w["x0"], lambda w: (w["x0"] + w["x1"]) / 2):
            middle = median(map(edge, firsts)) if firsts else 0
            near = sum(abs(edge(w) - middle) <= 3 for w in firsts)
            if near > sum(found[n] is not None for n in priced) and near * 10 >= len(firsts) * 8:
                found = [next((w for w in row if abs(edge(w) - middle) <= 3), None) for row in inside]
                break
    out, more = [], []
    for row, word in zip(rows, found):
        cell = next((cell["words"] for cell in pdf_columns.cells(row) if any(w is word for w in cell["words"])), []) if word is not None else []
        cell = cell[next((n for n, w in enumerate(cell) if w is word), 0):]
        rest = [w for w in cell[1:] if w["x0"] < stop]
        if word is not None and word["text"].casefold().strip("!:") in _NEW and rest and re.search(r"\d", rest[0]["text"]) and ident(rest[0]):
            out.append((ident(rest[0]), [word, rest[0]]))
            continue
        rest = [w for w in rest if re.search(r"\w", w["text"]) and w["text"].casefold().strip("!") not in _NEW and not re.fullmatch(r"\(\d\)", w["text"])]
        if len(rest) > 3 or not any(re.search(r"\d", w["text"]) for w in cell) or not any(_AMOUNT.match(w["text"]) for w in row):
            rest = []                            # a sentence, not a code of a few words
        out.append((ident(word), [word]) if word is not None else ("", []))
        more.append((len(out) - 1, rest) if rest else None)
    more = [one for one in more if one is not None]
    texts = sum(any(cell["x0"] >= stop - 2 and not pdf_columns.numeric(cell["text"]) for cell in pdf_columns.cells(row)) for (ident_, _), row in zip(out, rows) if ident_)
    coded = sum(1 for ident_, _ in out if ident_)
    if more and (len(more) * 2 < coded or texts * 2 > coded or sum(_of_code(rest) for _, rest in more) * 10 >= len(more) * 8):
        for n, rest in more:
            out[n] = (" ".join([out[n][0], *(w["text"] for w in rest)]), [*out[n][1], *rest])
    return out


def _table(lines: list, texts: list, j: int, end: int, head: list, width: float, number: int, printed: bool) -> Table | None:
    """The table under the row of titles `head` (line j) up to the line `end`; None without a row. In a text PDF (`printed`) a line without an item code that
    holds a price and a larger quantity than the row above it belongs to the article of that row, whatever else it says; one that holds a price in another
    way makes that article unsure (Row.more)."""
    from aid.review.price_review import amount, key

    codes = [head[place] for place in _code_places(head)]
    if not codes:
        return None
    if len(codes) > 1:                           # "Artikel" and "Artikelnummer": the one with codes under it
        def digits(code: dict) -> int:
            return sum(any(code_begins(w, code["x0"], width) and re.search(r"\d", w["text"]) and _IDENT.fullmatch(w["text"]) for w in row)
                       for row in lines[j + 1: end])
        codes = [max(codes, key=digits)]
    (code,) = codes
    titles, more = _titled(lines, j, code, head) if j >= 0 else (head, 0)
    code = next(one for one in titles if one is code or one["text"] == code["text"] and one["x0"] == code["x0"])
    block = [(row, text) for row, text in zip(lines[j + 1 + more: end], texts[j + 1 + more: end]) if row]
    ids, words, said, loose, down = [], [], [], set(), []
    for n, ((row, text), (ident, used)) in enumerate(zip(block, _idents([row for row, _ in block], titles, code, width, printed))):
        if key(ident) in _NO_ROW or ident and _code_places([dict(text=ident)]):
            continue
        if not ident:
            if not printed or key(row[0]["text"]) in _NO_ROW or not any(amount(cell["text"]) is not None or _AMOUNT.match(cell["text"]) for cell in pdf_columns.cells(row)):
                continue
            loose.add(len(ids))
        ids.append(ident)
        words.append([w for w in row if not any(w is one for one in used)])
        said.append(text)
        down.append(row[0]["top"] - block[n - 1][0][0]["top"] if n else 0)
    if not ids:
        return None
    laid = pdf_columns.lay(titles, next(place for place, one in enumerate(titles) if one is code), words)
    at = next(place for place, one in enumerate(laid.titles) if one is code)
    names = _numbered([title["text"] for title in laid.titles])
    rows = [Row(ident, {**cells, at: ident or cells.get(at, "")}, str(number), text, unclear) for ident, cells, text, unclear in zip(ids, laid.cells, said, laid.unclear)]
    rows, left, first = _under(rows, loose, names, at, down)
    edges = Counter((side, round(w[side])) for row, _ in block for w in row if _AMOUNT.fullmatch(w["text"]) for side in ("x0", "x1"))
    ends = (titles, [edge for edge, count in edges.items() if count >= 2 or len(rows) < 4])
    return Table(names, rows, " ".join(texts[:max(j, 0)]), number, laid.untitled, left, False, tuple(first), ends, code["x0"]) if rows or first else None


def _under(rows: list[Row], loose: set, titles: list, at: int, steps_down: list) -> tuple[list[Row], int, list[Row]]:
    """(the rows of a table, how many lines with a price stand away from any article, those before the first article). `loose` are the rows without an item code:
    one with a larger quantity than the row above it gets the code of that row (at the place `at`); any other with a price right under an article makes
    it unsure, and so do the lines under that one. `steps_down` is how far each row stands under the line above it."""
    from aid.review.price_review import amount

    steps = [place for place, title in enumerate(titles) if quantity_column(title)]
    prices = [place for place, title in enumerate(titles) if place not in steps and (says_price(title) or _LEVEL.search(_plain(title)))]
    held = [n for n in sorted(loose) if any(amount(_loose(rows[n].cells.get(place, ""))) is not None for place in prices)]
    counts = {place: sum(whole(rows[n].cells.get(place, "")) is not None for n in held) for place in steps}
    column = max(steps, key=lambda place: counts[place]) if steps else None
    thousands = comma_thousands(row.cells.get(column, "") for row in rows) if steps else False
    pitch = median(steps_down[1:]) if len(steps_down) > 1 else 0
    out, first, unsure, left, last, code, away = [], [], set(), 0, None, "", False
    for n, row in enumerate(rows):
        text = row.cells.get(column, "") if column is not None else ""
        asked = whole(text, thousands)
        if n not in loose:
            out.append(row)
            code, last, away = row.code, asked if text else 0, False
        elif n not in held:
            continue
        elif not code:
            first.append(row)
        elif asked is not None and last is not None and asked > last:
            out.append(row._replace(code=code, cells={**row.cells, at: code}))
            last = asked
        else:
            away = away or steps_down[n] > 2 * pitch
            if away:
                left += 1
            else:
                unsure.add(code)
            last = None
    return [row._replace(more=True) if row.code in unsure else row for row in out], left, first


def lines_left(path: Path) -> int:
    """How many lines of the pages with text of a PDF hold a price and no item code and stand away from the articles, so that they belong to none."""
    return sum(table.left for table in pdf_tables(path))


def nameless(path: Path, table: Table) -> bool:
    """Whether a table has a column without a title that can hold prices: on a scan any column of numbers, as its title can be one that was not read, in a
    text PDF one of amounts with cents."""
    if not table.untitled:
        return False
    if table.page in list_scan.read_pages(path):
        return True
    cents = re.compile(r"\d[.,]\d{2}(?!\d|\s?%)")
    return sum(len(cents.findall(row.line)) > sum(len(cents.findall(text)) for text in row.cells.values()) for row in table.rows) * 2 > len(table.rows)


def statements(path: Path, between: bool = False, wanted=None) -> list[str]:
    """The lines of a PDF that say something of its prices and are no row and no titles of a table: above it, between its rows and under it; with `between`
    only those with rows of that page above and under them. `wanted` tells other lines than those of prices."""
    from aid.review.price_review import CODE, key

    wanted = wanted or list_reading.speaks_of_prices
    read = {row.line for table in pdf_tables(path) for row in table.rows if re.search(r"\d", row.code.split()[0]) or re.search(r"\d[.,]\d{2}(?!\d)", row.line)}
    out = []
    for _, lines in pdf_pages(path):
        texts = [" ".join(word["text"] for word in row) for row in lines]
        rows = [n for n, text in enumerate(texts) if text in read]
        for n, (row, text) in enumerate(zip(lines, texts)):
            if between and not (rows and rows[0] < n < rows[-1]):
                continue
            if text not in read and wanted(text) and not any(key(cell["text"]) in CODE for cell in _head(row)):
                out.append(text)
    return out


@lru_cache(maxsize=4)
def _pdf_grid(path: str, state: tuple) -> Grid:
    titles, rows = {}, []
    for table in pdf_tables(Path(path)):
        places = [titles.setdefault(title.casefold(), (len(titles), title))[0] for title in table.titles]
        rows += [row._replace(cells={places[at]: cell for at, cell in row.cells.items()}, unclear=frozenset(places[at] for at in row.unclear))
                 for row in table.rows]
    return Grid([title for _, title in titles.values()], rows)


# --- a list as one table ---

@lru_cache(maxsize=4)
def _sheet_grid(path: str, options, code_title: str, state: tuple) -> Grid:
    from aid.review import pricelist_page as pp
    from aid.review.price_review import CODE, key

    table = pp.list_table(Path(path), options)
    at = next((n for n, cells in enumerate(table) if any(cell.strip() for cell in cells)), None)
    if at is None:
        return Grid([], [])
    head = [cell.strip() for cell in table[at]]
    wanted = [place for place, title in enumerate(head) if title and title.casefold() == code_title.strip().casefold()] if code_title.strip() else [
        place for place, title in enumerate(head) if key(title) in CODE]
    if len(wanted) != 1:
        return Grid([], [])
    unseen = list_reading.hidden(Path(path), options)[0]
    folded = [title.casefold() for title in head]           # a title that stands twice counts once: the tab refuses the list when it is chosen
    places = [place for place, title in enumerate(head) if title and folded.index(folded[place]) == place and title not in unseen]
    rows = [Row(cells[wanted[0]].strip(), {n: cells[place].strip() for n, place in enumerate(places) if place < len(cells) and cells[place].strip()},
                str(number)) for number, cells in enumerate(table[at + 1:], at + 2) if wanted[0] < len(cells) and cells[wanted[0]].strip()]
    return Grid([head[place] for place in places], rows)


def grid(path: Path, options=None, code_title: str = "") -> Grid:
    """The list as one table; empty for a list whose item code column is not known. Read once for one state of the file."""
    from aid.review.price_review import pdf

    path = Path(path)
    state = (list_reading.file_state(path), list_scan.made(path))
    if pdf(path):
        return _pdf_grid(str(path), state)
    if options is not None:                      # of the buyer's choices only these two say where the table stands
        options = type(options)(header_row=options.header_row, sheet=options.sheet)
    return _sheet_grid(str(path), options, code_title or "", state)


# --- which columns are prices ---

def _loose(text: str) -> str:
    """The cell without what may stand behind its amount: a star, ",-", "/st", "per stuk"."""
    return re.sub(r"(?:\s*(?:\*+|,\s?-+|,\u2013|/\s*[a-z]+\.?|per\s+[a-z]+\.?|st\.?|stuks?|pcs\.?|ex\w*\.?))+\s*$", "", text, flags=re.I)


def in_wholes(texts) -> bool:
    """Whether the amounts of a column are whole ones with a point for the thousands: 950 and 1.250 beside each other, and none with decimals."""
    from aid.review.price_review import bare

    texts = [bare(text).strip() for text in texts]
    return (sum(bool(re.fullmatch(r"\d{2,3}", x)) for x in texts) >= 3 and sum(bool(re.fullmatch(r"\d{1,3}\.\d{3}", x)) for x in texts) >= 2
            and not any(re.fullmatch(r"\d+\.\d{1,2}", x) for x in texts))


def _numbers(found: Grid, place: int) -> tuple[dict, int]:
    """(the amount of each row, by its number, of the column; how many of its cells are filled). An amount with a star or "/st" behind it counts here:
    this says what the column holds, not what a row costs."""
    from aid.review.price_review import amount

    texts = {number: text for number, row in enumerate(found.rows[:ROWS_JUDGED]) if pdf_columns.numeric(text := row.cells.get(place, ""))}
    wholes = in_wholes(texts.values())
    return {number: value for number, text in texts.items() if (value := amount(_loose(text), wholes)) is not None}, len(texts)


def one_ratio(values: dict, others: dict, low: D = D("0.2"), high: D = D(5)) -> bool:
    """Whether two columns keep one ratio: of the rows that fill both (four at least), nine of ten lie within a factor 1.6 of each other,
    around a ratio between `low` and `high`."""
    ratios = sorted(values[number] / others[number] for number in values.keys() & others.keys() if others[number])
    if len(ratios) < 4:
        return False
    cut = len(ratios) // 20 + (len(ratios) >= 10)
    kept = ratios[cut: len(ratios) - cut]
    return kept[-1] <= kept[0] * D("1.6") and low <= kept[len(kept) // 2] <= high


def _beside(values: dict, others: dict) -> bool:
    """Whether the amounts of a customer level lie at or under the prices of nine of ten rows, and not under a fifth of them: a level whose discount
    differs by group of articles keeps no one ratio."""
    both = [values[number] / others[number] for number in values.keys() & others.keys() if others[number]]
    return len(both) >= 4 and sum(D("0.2") <= one <= D("1.05") for one in both) * 10 >= len(both) * 9 and any(
        value != value.to_integral_value() for value in values.values())


def _known(found: Grid, held) -> dict:
    """The price in Exact of each row of the list that Exact holds, by the number of the row."""
    return {} if held is None else {number: price for number, row in enumerate(found.rows) if (price := held(row.code)) is not None}


def _ratio(values: dict, others: dict) -> D | None:
    """The middle ratio of two columns over the rows that fill both; None without such a row."""
    ratios = [values[number] / others[number] for number in values.keys() & others.keys() if others[number]]
    return median(ratios) if ratios else None


def price_titles(found: Grid, taken=frozenset(), held=None) -> list[str]:
    """The titles of the price columns of a list, in the order of the list (see the module docstring). `taken` are titles that hold something
    else by the buyer's word; `held` gives the price in Exact of an item code, or None."""
    from aid.review.price_review import CODE, MONEY, key

    taken = {title.strip().casefold() for title in taken if title}
    sure, maybe = {}, {}
    for place, title in enumerate(found.titles):
        if title.casefold() in taken or key(title) in CODE | MONEY | list_reading.FROM_TITLES | list_reading.TO_TITLES or says_other(title):
            continue
        values, filled = _numbers(found, place)
        if not values or len(values) < filled * (D("0.5") if says_price(title) else D("0.9")):
            continue
        if says_price(title):
            if not (says_quantity(title) and len(values) >= 4 and len(set(values.values())) == 1):          # "Aantal 1" with 10 in every row, beside "Prijs 1"
                sure[place] = values
        elif len(values) < 4 or len(set(values.values())) > 1:            # ten in every row is a number of pieces
            maybe[place] = values
    exact = _known(found, held)
    around = [*sure.values(), *([exact] if exact else [])]
    level = {place for place in maybe if _LEVEL.search(found.titles[place])}
    decimals = {place: sum(value != value.to_integral_value() for value in values.values()) for place, values in {**sure, **maybe}.items()}

    def fits(place: int, values: dict) -> bool:
        """A column whose title says no price: one ratio with a price, or with another such column where a title names a level or nothing
        else says what the prices are; a level on a list of a few rows by its name alone. A title that names a pack or a number of pieces
        needs amounts at or under a price: a box of ten costs more. Whole numbers beside prices with decimals are a size."""
        if place not in level and not decimals[place] and any(decimals[other] * 2 > len(sure[other]) for other in sure):
            return False
        if _PACK.search(found.titles[place]) or _PIECES.search(found.titles[place]):
            return any(one_ratio(values, one, D("0.3"), D("1.1")) for one in around)
        return (any(one_ratio(values, one) for one in around) or place in level and (len(values) < 4 or any(_beside(values, one) for one in around))
                or any(other != place and (not around or {place, other} & level) and one_ratio(values, one) for other, one in maybe.items()))

    kept = {place: (sure | maybe)[place] for place in sorted({*sure, *(place for place, values in maybe.items() if fits(place, values))})}
    return [found.titles[place] for place in _to_choose(found.titles, kept)]


def _to_choose(titles: list, kept: dict) -> dict:
    """Of the price columns those that can be the buyer's price: without the prices with tax beside prices without, the gross ones beside a net or plain
    price, a price per pack or per hundred beside one per piece, and a column that says the same as the one before it."""
    def without(drop, stays) -> dict:
        left = {place: values for place, values in kept.items() if not drop(place)}
        return left if len(left) < len(kept) and any(stays(place) for place in left) else kept

    kept = without(lambda place: taxed(titles[place]), lambda place: True)
    kept = without(lambda place: gross(titles[place]),       # not beside "vanaf 10" alone: what is the price of one piece?
                   lambda place: says_price(titles[place]) and not (says_quantity(titles[place]) and (whole(titles[place].split(_JOIN)[-1]) or 1) > 1))
    singles = [values for place, values in kept.items() if not _PACK.search(titles[place])]
    kept = without(lambda place: _PACK.search(titles[place]) and any((ratio := _ratio(kept[place], one)) is not None and ratio > D("1.5") for one in singles),
                   lambda place: True)
    out: dict = {}
    for place, values in kept.items():
        named = _LEVEL.search(titles[place]) or says_quantity(titles[place])
        if named or not any(len(values.keys() & one.keys()) >= 4 and values.keys() <= one.keys() and all(values[n] == one[n] for n in values)
                            for one in out.values()):
            out[place] = values
    return out


def loose_percentages(path: Path) -> dict:
    """The percentages of a PDF that stand under no title, by (page, item code), when half of the rows of their table have one: a discount whose
    title is not there or could not be read."""
    out = {}
    for table in pdf_tables(path):
        if not table.untitled:
            continue
        found = {}
        for row in table.rows:
            beside = " ".join(row.cells.values())
            if len(shown := [one for one in re.findall(r"\d[\d.,]*\s?%", row.line) if one not in beside]) == 1:
                found[row.place, row.code] = shown[0]
        if len(found) * 2 >= len(table.rows):
            out |= found
    return out


def in_tables(tables: list[Table], titles: list[str]) -> list[list[str]]:
    """Of each table of a PDF the price columns among `titles` that it has and fills, in the order of `titles`. Two tables with one price column
    each, under different titles, leave nothing to choose."""
    out = []
    for table in tables:
        folded = [title.casefold() for title in table.titles]
        out.append([title for title in titles if title.casefold() in folded and any(row.cells.get(folded.index(title.casefold())) for row in table.rows)])
    return out


# --- how far each lies from Exact ---

def _middle(pairs: list) -> tuple[int, D | None, str, int]:
    """(how many articles, the middle of the differences in per cent with one decimal, no currency, how many are equal to one decimal) of (price of
    the list, price in Exact): what an Offered holds after its name."""
    def shown(move) -> D:
        return D(move).quantize(D("0.1"), rounding=ROUND_HALF_UP)

    moves = [(new - old) * 100 / old for new, old in pairs if old]
    return len(moves), shown(median(moves)) if moves else None, "", sum(not shown(move) for move in moves)


def _value(row: Row, places: list, basis: int | None, wholes: bool = False):
    """The amount of the row in the first of the columns that it fills, per piece when the row names a basis such as 100."""
    from aid.review.price_review import amount, whole_basis

    place = next((place for place in places if row.cells.get(place)), None)
    value = amount(_loose(row.cells[place]), wholes) if place is not None and place not in row.unclear else None
    per = whole_basis(row.cells.get(basis, "")) if value is not None and basis is not None else None
    return value / per if per else value


def _place(found: Grid, title: str) -> int | None:
    return next((place for place, one in enumerate(found.titles) if title and one.casefold() == title.strip().casefold()), None)


def columns(found: Grid, titles: list[str], held, basis_title: str = "", money=None) -> tuple:
    """The price columns as the question offers them (Offered), in the order of the list. `money` gives the currency of the prices under a title when it
    is another than that of Exact, else ""."""
    exact, basis = _known(found, held), _place(found, basis_title)
    out = []
    wholes = any(in_wholes(row.cells.get(_place(found, title), "") for row in found.rows) for title in titles)
    for title in titles:
        place = _place(found, title)
        if money is not None and (other := money(title)):
            out.append(Offered(title, 0, None, other))
            continue
        out.append(Offered(title, *_middle([(value, old) for number, old in exact.items()
                                            if (value := _value(found.rows[number], [place], basis, wholes)) is not None])))
    return tuple(out)


def quantity_title(found: Grid, taken=frozenset()) -> str:
    """The title of the column that gives an article a row for each quantity, "" for none: it says a quantity, its cells are whole numbers,
    and a fifth of the articles, or three, have rows with different quantities."""
    from aid.review.price_review import PACK_TITLES, key

    taken = {title.strip().casefold() for title in taken if title}
    for place, title in enumerate(found.titles):
        if title.casefold() in taken or key(title) in PACK_TITLES or not _QUANTITY_COLUMN.fullmatch(title.strip()):
            continue
        rows, thousands = defaultdict(set), comma_thousands(row.cells.get(place, "") for row in found.rows)
        for row in found.rows:
            if (number := whole(row.cells.get(place, ""), thousands)) is not None:
                rows[row.code.casefold()].add(number)
        several = sum(len(numbers) > 1 for numbers in rows.values())
        if several and (several >= 3 or several * 5 >= len(rows)):
            return title
    return ""


def whole(text: str, thousands: bool = False) -> int | None:
    """The whole number that a quantity cell starts at ("10", "vanaf 10", "10+", "100 en meer", "10 st", "10-99"), 1 for one that says only where it
    ends ("< 10", "t/m 9"); None for any other text. With `thousands` a comma stands for them: 1,000 is a thousand (comma_thousands)."""
    mark = "[., ]" if thousands else "[. ]"
    unit = rf"\s*(?:{_PIECE}|m|mtr\.?|meters?|kg)?\s*"
    if over := re.fullmatch(rf"\s*>\s*(\d+){unit}", text or "", re.I):
        return int(over[1]) + 1                      # "> 99" begins at 100
    if re.fullmatch(rf"\s*(?:<=?|≤|t/m|tot|bis|up\s+to|to|max\.?)\s*\d[\d.,]*{unit}", text or "", re.I):
        return 1
    found = re.fullmatch(rf"\s*(?:vanaf|v\.?a\.?|ab|from|>=?|≥)?\s*(\d{{1,3}}(?:{mark}\d{{3}})+|\d+)(?:[.,]0+)?\s*{_RANGE}?{unit}", text or "", re.I)
    return int(re.sub(r"[., ]", "", found[1])) if found else None


def wanted_quantity(text: str, thousands: bool = False) -> D | None:
    """The quantity that the buyer typed or chose, read as the cells of the column are: 1.000 is a thousand and 2,5 is two and a half. None for a
    text that is no quantity."""
    from aid.schema import normalize_number

    if (found := whole(text, thousands)) is not None:
        return D(found)
    loose = re.fullmatch(r"\s*(\d[\d.,\s]*?)\s*(?:[a-z]+\d?\.?)?\s*", text or "", re.I)
    found = normalize_number(loose[1]) if loose else None
    return None if found is None else D(found)


def comma_thousands(texts) -> bool:
    """Whether a column of quantities writes a thousand with a comma: 1,000 beside 100 or 500. When every one has three decimals (1,000 and 10,000) it
    is the way of Exact to write 1 and 10."""
    texts = [text.strip() for text in texts if text and text.strip()]
    return (any(re.search(r"(?<![\d.,])[1-9]\d{0,2}(?:,\d{3})+(?![\d.,])", text) for text in texts) and any("," not in text and re.search(r"\d", text) for text in texts)
            and not any(re.search(r",(?:\d{1,2}|\d{4,})(?!\d)", text) for text in texts))


def quantities(found: Grid, title: str, price_titles_: list[str], held, basis_title: str = "") -> tuple:
    """The quantities of the column `title` as the question offers them (Offered), from low to high, each with the price that holds at it:
    of each article the row with the largest quantity that is not above it, and the one row of an article that has one. More than
    QUANTITIES_SHOWN gives those that most articles have. `price_titles_` are the columns that the prices stand in."""
    at, basis = _place(found, title), _place(found, basis_title)
    prices = [place for one in price_titles_ if (place := _place(found, one)) is not None]
    if at is None or not prices:
        return ()
    exact, thousands = _known(found, held), comma_thousands(row.cells.get(at, "") for row in found.rows)
    of_code = Counter(row.code.casefold() for row in found.rows)
    counts, rows = Counter(), defaultdict(list)
    for number, row in enumerate(found.rows):
        said = row.cells.get(at, "").strip()         # of several rows the one without a quantity holds from the first piece
        if (from_ := whole(said, thousands) if said else 1 if of_code[row.code.casefold()] > 1 else None) is not None:
            counts[from_] += 1
            if number in exact and (value := _value(row, prices, basis)) is not None:
                rows[row.code.casefold()].append((from_, value, exact[number]))
    shown = sorted(number for number, _ in counts.most_common(QUANTITIES_SHOWN))
    return tuple(Offered(str(asked), *_middle([max(pool, key=lambda one: one[0])[1:] for group in rows.values()
                                              if (pool := [one for one in group if one[0] <= asked or len(group) == 1])])) for asked in shown)


def _past(offered: tuple) -> set:
    """The names of the choices that differ from another only in an earlier year or day ("Prijs 2025" beside "Prijs 2026"): Exact holds the prices of that
    time, so such a column always lies near and is never the one to choose."""
    days = {one.name: (list_reading.without_days(one.name).strip().casefold(), day) for one in offered if (day := list_reading.latest_day(one.name))}
    return {name for name, (text, day) in days.items() if any(text == other and day < later for other, later in days.values())}


def nearest(offered: tuple) -> str:
    """The name of the choice that lies nearest to Exact; "" when none is known, or two are as near. The column of an earlier year is none."""
    past = _past(offered)
    offered = tuple(one for one in offered if one.name not in past)
    ranked = sorted((abs(one.middle), one.name) for one in offered if one.middle is not None)
    if len(ranked) == 1 and any(one.currency for one in offered):
        return ""                                    # nothing to be nearer than: the others are in another currency
    return ranked[0][1] if ranked and (len(ranked) == 1 or ranked[0][0] < ranked[1][0]) else ""


def held_by(stored) -> object:
    """The price in Exact by an item code as a price list spells it: the Exact code, the internal code or the supplier's own. `stored` are the
    stored prices of the supplier (aid/pricelist.py); a code that two articles share gives None. None without stored prices."""
    if stored is None:
        return None
    alias = defaultdict(set)
    for code in stored.prices:
        for label in (code, *((stored.codes or {}).get(code) or ("", "", "", ""))[:2]):
            if label:
                alias[label.casefold()].add(code)

    def price(code: str):
        codes = alias.get(code.strip().casefold(), ())
        return D(stored.prices[next(iter(codes))]) if len(codes) == 1 else None

    return price


def other_currency(path: Path, options, stored):
    """A function that gives the currency of the prices under a title when the list names one and Exact has another for this supplier, else ""."""
    from aid.review.price_review import cell, currency, money_column, names_currency, pdf
    from aid.review.pricelist_page import list_table

    known = Counter(cc for codes in ((stored.codes or {}).values() if stored is not None else ()) if len(codes) > 2 and (cc := codes[2]))
    own = known.most_common(1)[0][0] if known else "EUR"

    def of(title: str) -> str:
        said = list_reading.list_currency(path, options, title)[0]
        if not pdf(path):
            table = list_table(path, options)
            place = money_column(table, title)
            cells = Counter(cc for row in table if place not in (None, -1) and (cc := names_currency(cell(row, place))))
            said = cells.most_common(1)[0][0] if cells else said
        elif not said:
            said = currency(title)
        return "" if said in ("", "?", own) or said == "$" and own == "USD" else "USD" if said == "$" else said

    return of


def asked(path: Path, options, chosen: dict, stored) -> Asked:
    """What the list leaves to the buyer (Asked): the price columns when there are more, and the one there is when a column without a title stands
    beside it (nameless). `chosen` holds what the buyer pointed out so far (item_code, price, basis, valid_from,
    valid_to; empty where nothing), `stored` the stored prices of the supplier or None. The quantities are asked once one price column is
    left: the only one, or the one chosen."""
    from aid.review.price_review import pdf

    path = Path(path)
    found = grid(path, options, chosen.get("item_code") or "")
    if not found.rows:
        return Asked()
    held = held_by(stored)
    taken = [chosen.get(column) or "" for column in ("item_code", "basis", "valid_from", "valid_to")]
    taken += [options.quantity_column, options.discount_column] if options is not None else []
    basis = chosen.get("basis") or ""
    titles, untitled, alone = price_titles(found, taken, held), 0, False
    several = titles
    if pdf(path):
        tables = pdf_tables(path)
        own = in_tables(tables, titles)
        several = [title for title in titles if any(title in one and len(one) > 1 for one in own)]
        untitled = sum(table.untitled for table, one in zip(tables, own) if one)
        if len(titles) == 1 and any(one and nameless(path, table) for table, one in zip(tables, own)) and not loose_percentages(path):
            alone = True
    money = other_currency(path, options, stored)
    offers = columns(found, titles if alone else several, held, basis, money) if alone or len(several) > 1 else ()
    prices = [chosen["price"]] if chosen.get("price") else [] if offers else titles
    title = quantity_title(found, taken[:4]) if prices else ""
    shown = quantities(found, title, prices, held, basis) if title else ()
    if shown and (other := money(prices[0])):
        shown = tuple(Offered(one.name, 0, None, other) for one in shown)
    return Asked(offers, title, shown, titles[0] if len(titles) == 1 else "", untitled)


def labels(offered: tuple, strings: dict, language: str, last: str = "", quantity: bool = False) -> list[tuple[str, str]]:
    """The choices of a question as the buyer reads them, with the title or the quantity behind each: how far it lies from Exact, the nearest
    marked, and the one chosen for the last list of this supplier (`last`)."""
    near, out = nearest(offered), []
    for one in offered:
        name = strings["pricelist_tier:from"].format(n=one.name) if quantity else one.name
        if one.currency or one.middle is None:
            kind = "currency" if one.currency else "empty" if any(other.known for other in offered) else "unknown"
        elif not one.middle:
            kind = "same" if one.equal == one.known else "same_most" if one.equal else "same_none"
        else:
            kind = "higher" if one.middle > 0 else "lower"
        text = strings[f"pricelist_tier:{kind}"].format(name=name, currency=one.currency, n=one.equal, all=one.known, p="" if one.middle is None else str(abs(one.middle)).replace(".", "," if language == "nl" else "."))
        marks = [strings["pricelist_tier:nearest"]] if one.name == near else []
        marks += [strings["pricelist_tier:last"]] if last and one.name.casefold() == last.strip().casefold() else []
        out.append((text + (f" ({', '.join(marks)})" if marks else ""), one.name))
    return out
