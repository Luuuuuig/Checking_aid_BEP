"""What a price list says about itself outside its five columns, for the tab "Prijslijst": the days of the list as a whole (above its
titles, in the price column's title or above the table of a PDF) and the titles of a column with a first or a last day.

The rule of this module and of who calls it: a price that may be wrong is not offered. What is found here counts for every row that
says nothing itself, the note names it with the place where it stands, and the buyer can set it right under "Meer keuzes". A date
counts only beside a word that says it is a day of the prices; the day of a letter or of printing counts for nothing."""
import os
import re
import zipfile
from calendar import monthrange
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from aid.schema import normalize_date

FROM_TITLES = frozenset(("geldigvanaf validfrom ingangsdatum ingaande ingaandeper geldigper geldigvan perdatum prijsperdatum gültigab gueltigab "
                         "gültigvon gueltigvon effective effectivedate effectivefrom startdate startdatum validasof").split())
TO_TITLES = frozenset(("geldigtot validto geldigtm geldigtotenmet einddatum vervaldatum gültigbis gueltigbis validuntil validthrough enddate "
                       "expiry expirydate").split())
_MONTH = (r"(?:januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december|january|february|march|may|june|july|"
          r"august|october|januar|februar|märz|mai|dezember|jan|feb|mrt|mar|apr|jun|jul|aug|sept|sep|okt|oct|nov|dec|dez)\b\.?")
_DATE = re.compile(rf"(?<![\d./-])(?:(?P<full>\d{{1,2}}[-./]\d{{1,2}}[-./](?:\d{{4}}|\d{{2}})(?![\d./-]*\d)|\d{{4}}-\d{{2}}-\d{{2}}"
                   rf"|\d{{1,2}}\.?[\s-]+{_MONTH}[\s-]+\d{{4}})|(?P<month>{_MONTH}\s+20\d\d)|(?P<year>20\d\d)(?![\d./-]*\d))", re.I)
_END = r"(?:t/m|tot(?:\s+en\s+met)?|bis(?:\s+zum)?|until|through|expir\w*(?:\s+date)?|einddatum|vervaldatum|vervalt\s+op)"
_START = (r"(?:geldig(?:\s+(?:vanaf|van|per|op))?|ingaande(?:\s+per)?|ingaand|ingangsdatum|per|vanaf|startdatum|start\s+date|valid(?:\s+(?:from|as\s+of))?|"
          r"effective(?:\s+(?:date|from|as\s+of))?|gültig(?:\s+(?:ab|von))?|gueltig(?:\s+(?:ab|von))?|ab|from)")
_BEFORE = re.compile(rf"(?<![^\W\d_])(?:(?P<end>{_END})|(?P<start>{_START}))[\s:]*(?:(?:de|den|the|dem)\s+)?$", re.I)


def _iso(found: re.Match, today: date) -> str | None:
    """The day a match of _DATE names, "2027-01-01": a month without a day is its first day, a year alone 1 January."""
    if found["year"]:
        return f"{found['year']}-01-01"
    text = found["full"] or "1 " + found["month"]
    value = normalize_date(text.replace("/", "-"), today) or normalize_date(re.sub(r"(?<=\d)\.(?=\s)|(?<=[a-z])\.", "", text), today)
    return value if value and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else None


def without_days(text: str) -> str:
    """`text` without its dates and without a year, a month or a day after "per": none of them is a quantity ("Prijs per 2027")."""
    return _DATE.sub(" ", text or "")


def latest_day(text: str) -> str:
    """The latest day, month or year that a text names, as a day; "" for none."""
    return max(filter(None, (_iso(found, date.today()) for found in _DATE.finditer(text or ""))), default="")


def _whole_period(found: re.Match, day: str, word: str) -> str:
    """The last day of the month or the year that `found` names without a day, for a price that holds up to and including it ("t/m december 2027"); "tot
    2028" ends where 2028 begins."""
    if found["full"] or word.strip().casefold() == "tot":
        return day
    year, month = int(day[:4]), 12 if found["year"] else int(day[5:7])
    return date(year, month, monthrange(year, month)[1]).isoformat()


def days_in(text: str, today: date) -> tuple[str | None, str | None]:
    """(the first day, the last day) that a line says the prices hold, each None when it says none: a date right after a word that
    says so."""
    first = last = None
    for found in _DATE.finditer(text or ""):
        word = _BEFORE.search(text[:found.start()])
        day = _iso(found, today) if word else None
        if day and word["end"]:
            last = last or _whole_period(found, day, word["end"])
        elif day:
            first = first or day
    return first, last


def title_days(title: str, today: date) -> tuple[str | None, str | None]:
    """(the first day, the last day) that the title of the price column names: a date after such a word. Of dates without a word two are the first and the
    last day, and one is the first day when it is still to come, as is 1 January of a later year ("Prijs 2027"): the day of today's prices says
    nothing."""
    title = (title or "").replace(" / ", " ")            # a title over two rows ("Prijs geldig vanaf / 01-01-2027")
    first, last = days_in(title, today)
    loose = [(found, day) for found in _DATE.finditer(title) if not _BEFORE.search(title[:found.start()]) and (day := _iso(found, today))]
    if first is None and loose:
        days = sorted(day for _, day in loose)
        if last is None and len(days) > 1 and not any(found["year"] for found, _ in loose):
            return days[0], days[-1]
        first = days[-1] if days[-1] > today.isoformat() else None
    return first, last


# --- what a list says outside its rows ---

class Line(NamedTuple):
    """A line of a list that is no row of its table. `place` says where it stands: the row of the file counted from 1, 0 above the table of a PDF, -1 under
    it or between its rows, or (the name of another sheet,). `between` is true for one with rows of the table above and under it, `before` for one above an
    earlier table on the same sheet."""
    place: int | tuple
    text: str
    between: bool = False
    before: bool = False


_OF_LIST = re.compile(r"prij|price|preis|geldig|valid|gültig|gueltig|lijst|\blist\b|liste|tarie?f", re.I)


def _of_all(line: str) -> bool:
    """Whether a line under the titles can say something of all prices of the list: "Nieuw in ons assortiment vanaf 1 maart" does not."""
    return bool(_OF_LIST.search(line) or _DISCOUNT.search(line) and _PERCENT.search(line))


def list_lines(path: Path, options) -> list[Line]:
    """What a list says outside the rows of its table, wherever that stands: above it, right under its titles, between its rows, under it, and on a visible
    sheet that holds no table (a cover sheet); what stands above an earlier table on the sheet comes last. Under the titles a row counts that holds a
    text of more than one word and at most one cell beside it. [] for a file that cannot be read."""
    from aid.review import list_scan
    from aid.review import price_review as review

    try:
        if review.pdf(path):
            return list(_pdf_lines(str(list_scan.readable(path)), file_state(list_scan.readable(path))))
        return list(_sheet_lines(str(path), options.sheet if options else None, options.header_row if options else None, file_state(path)))
    except Exception:
        return []


@lru_cache(maxsize=8)
def _pdf_lines(path: str, state: tuple) -> tuple:
    import pdfplumber

    from aid.review import price_review as review
    from aid.review.price_tiers import statements

    out = []
    with pdfplumber.open(path) as book:
        lines = (book.pages[0].extract_text() or "").split("\n")
    for line in lines[:40]:
        if {review.key(word) for word in line.split()} & review.CODE:
            break
        out.append(Line(0, line))
    above, inside = {line.text for line in out}, set(statements(Path(path), between=True, wanted=_of_all))
    return (*out, *(Line(-1, line, line in inside) for line in statements(Path(path), wanted=_of_all) if line not in above))


@lru_cache(maxsize=8)
def _sheet_lines(path: str, sheet: str | None, header_row: int | None, state: tuple) -> tuple:
    from aid.review import price_review as review
    from aid.review import pricelist_page as pp

    options = pp.ListOptions(sheet=sheet, header_row=header_row)
    table = [[cell.strip() for cell in cells if cell.strip()] for cells in pp.raw_table(Path(path), options)]
    filled = [number for number, cells in enumerate(table, 1) if cells]
    head = header_row or (filled[0] if filled else 0)
    rows = [number for number in filled if number > head and len(table[number - 1]) > 2]
    titled = [number for number in filled if number < head and len(cells := table[number - 1]) > 1
              and (cells == table[head - 1] or {review.key(cell) for cell in cells} & review.CODE)]          # the titles of an earlier table
    out = []
    for number in filled:
        cells = table[number - 1]
        line = " ".join(cells)
        if number < head:
            out.append(Line(number, line, before=bool(titled) and number < titled[-1]))
        elif number > head and len(cells) < 3 and " " in cells[0] and _of_all(line):
            out.append(Line(number, line, bool(rows) and rows[0] < number < rows[-1]))
    out += [Line((name,), line) for name, cells in pp.other_sheets(Path(path), options)
            for line in (" ".join(cell.strip() for cell in row if cell.strip()) for row in cells) if line and _of_all(line)]
    return tuple(sorted(out, key=lambda line: line.before))


def list_days(path: Path, options, price_title: str, today: date) -> tuple[tuple[str, int | str | tuple] | None, tuple[str, int | str | tuple] | None]:
    """The first and the last day the list as a whole says it holds, each (the day, where it stands: the place of a Line, or the price column's title) or
    None. What stands above an earlier table on the sheet comes last, and counts only when it does not contradict what stands nearer."""
    first, last = (day and (day, price_title) for day in title_days(price_title, today))
    for line in list_lines(path, options):
        start, end = days_in(line.text, today)
        if line.before and (start and last and start > last[0] or end and first and end < first[0]):
            continue
        first = first or ((start, line.place) if start else None)
        last = last or ((end, line.place) if end else None)
    return first, last


# --- what a workbook says besides its texts: merged cells, hidden rows and columns, the formats of its cells ---

class Marks(NamedTuple):
    """What a sheet of a workbook holds besides the texts of its cells; rows and columns are counted from 0."""
    merged: list                                 # (first row, last row, column) of each range that is merged over more than one row
    hidden_rows: set
    hidden_columns: set
    formats: dict                                # (row, column) -> the number format of a cell that holds a number


def file_state(path: Path) -> tuple:
    """What tells one state of a file from another: when it was changed, and its size."""
    found = os.stat(path)
    return found.st_mtime_ns, found.st_size


def sheet_marks(path: Path, sheet: str | None = None) -> Marks:
    """The Marks of the sheet of a workbook that the tab reads: the one named, else the one visible sheet that holds data. Empty for
    a file that is no workbook or cannot be read. Read once for one state of the file; a caller changes nothing in it."""
    try:
        return _marks(Path(path), sheet, file_state(path))
    except OSError:
        return Marks([], set(), set(), {})


@lru_cache(maxsize=1)
def _marks(path: Path, sheet: str | None, state: tuple) -> Marks:
    from openpyxl import load_workbook

    none = Marks([], set(), set(), {})
    if Path(path).suffix.lower() not in (".xlsx", ".xlsm"):
        return none
    try:
        with open(path, "rb") as source:
            book = load_workbook(source, data_only=True)
        if sheet in book.sheetnames:
            page = book[sheet]
        else:
            filled = [one for one in book.worksheets if one.sheet_state == "visible" and
                      any(cell.value not in (None, "") for row in one.iter_rows() for cell in row)]
            if len(filled) != 1:
                return none
            page = filled[0]
        merged = [(area.min_row - 1, area.max_row - 1, area.min_col - 1) for area in page.merged_cells.ranges if area.max_row > area.min_row]
        rows = {number - 1 for number, side in page.row_dimensions.items() if side.hidden}
        columns = {place - 1 for side in page.column_dimensions.values() if side.hidden and side.min
                   for place in range(side.min, (side.max or side.min) + 1)}
        formats = {(cell.row - 1, cell.column - 1): cell.number_format for row in page.iter_rows() for cell in row
                   if isinstance(cell.value, (int, float)) and cell.number_format != "General"}
        return Marks(merged, rows, columns, formats)
    except Exception:
        return none


def as_shown(table: list[list[str]], marks: Marks) -> list[list[str]]:
    """The rows of a list below its titles as the sheet shows them: the value of a range merged over rows counts for each of its
    rows, and a hidden row is left empty (its place is kept, so that the rows keep their numbers)."""
    head = next((number for number, cells in enumerate(table) if any(cell.strip() for cell in cells)), None)
    if head is None or not (marks.merged or marks.hidden_rows):
        return table
    table = [list(cells) for cells in table]
    for first, last, column in marks.merged:
        if first <= head or first >= len(table) or column >= len(table[first]):
            continue
        for number in range(first + 1, min(last + 1, len(table))):
            table[number] += [""] * (column + 1 - len(table[number]))
            table[number][column] = table[number][column] or table[first][column]
    return [[] if number > head and number in marks.hidden_rows else cells for number, cells in enumerate(table)]


def hidden(path: Path, options) -> tuple[set, int]:
    """(the titles of the hidden columns, how many hidden rows below the titles hold data) of a spreadsheet list."""
    from aid.review import pricelist_page as pp

    marks = sheet_marks(path, options.sheet if options else None)
    if not (marks.hidden_rows or marks.hidden_columns):
        return set(), 0
    raw = pp.raw_table(path, options)
    head = (options.header_row - 1) if options and options.header_row else next(
        (number for number, cells in enumerate(raw) if any(cell.strip() for cell in cells)), 0)
    titles = {raw[head][place].strip() for place in marks.hidden_columns if head < len(raw) and place < len(raw[head])} - {""}
    return titles, sum(1 for number in marks.hidden_rows if head < number < len(raw) and any(cell.strip() for cell in raw[number]))


_SYMBOL = re.compile(r'\[\$([^\]-]*)[^\]]*\]|"([^"]*)"|\\(.)|\[[^\]]*\]|_.|\*.|([$£€¥])')


def format_currency(form: str) -> str:
    """The sign or code a number format shows with its numbers: [$USD], [$$-409], "$"#,##0.00 and £ #,##0 show one; [$-413] is only
    a language. Of several sections the first."""
    return " ".join(part for found in _SYMBOL.finditer((form or "").split(";")[0]) for part in found.groups() if part)


_PRICES = re.compile(r"prij|price|preis|valuta|currency|währung|waehrung|bedragen|amounts", re.I)
_AMOUNT = re.compile(r"(?:\b(?:EUR|USD|GBP|CHF)\b|[€$£])\s*\d[\d.,]*", re.I)


def speaks_of_prices(line: str) -> bool:
    """Whether a line of a list says something of its prices."""
    return bool(_PRICES.search(line or ""))


def list_currency(path: Path, options, price_title: str) -> tuple[str, str]:
    """The currency the list names for all its prices outside a currency column, as (a code, "?" for more than one or "" for none;
    the answers found, for the sentence): in the number formats of the price cells, in the price column's title, in a row of currencies under the
    titles and in a line above the titles that speaks of prices. A dollar sign alone is "$"."""
    from aid.review import price_review as review
    from aid.review import pricelist_page as pp

    lines = [line for line in list_lines(path, options) if _PRICES.search(line.text)]
    texts = [price_title, *(_AMOUNT.sub(" ", line.text) for line in lines if not line.between)]
    said = {review.currency(text) for text in texts} - {""}
    if other := {review.currency(_AMOUNT.sub(" ", line.text)) for line in lines if line.between} - {"", "?", "EUR"} - said:
        return "?", " / ".join(sorted(other))               # another currency from halfway the rows: of which rows is not certain
    if not review.pdf(path):
        marks = sheet_marks(path, options.sheet if options else None)
        head, place = pp.title_place(path, options, price_title)
        if head is not None:
            texts += [cells[place] for cells in pp.list_table(path, options)[head + 1: head + 3] if place < len(cells) and cells[place].strip()
                      and all(review.names_currency(cell) for cell in cells if cell.strip())]          # a row of currencies under the titles
            texts += sorted({format_currency(form) for (row, column), form in marks.formats.items()
                             if column == place and row > head and row not in marks.hidden_rows})
    answers = sorted({review.currency(text) for text in texts} - {""})
    if "$" in answers and set(answers) & {"USD", "AUD", "CAD", "NZD", "SGD", "HKD", "MXN"}:
        answers.remove("$")
    return (answers[0] if len(answers) == 1 else "?" if answers else ""), ", ".join(a for a in answers if a != "?")


def taxed_line(path: Path, options) -> bool:
    """Whether a line of the list outside its rows says that the prices are with tax."""
    from aid.review.price_tiers import taxed

    return any(speaks_of_prices(line.text) and taxed(line.text) for line in list_lines(path, options))


# --- a discount the list names and nobody took off yet ---

_DISCOUNT = re.compile(r"korting|rabat|discount|remise|nachlass|nachlaß", re.I)
_NO_DISCOUNT = re.compile(r"prij|price|preis|prix|groep|group|gruppe|code|klasse|class", re.I)
_PAYMENT = re.compile(r"betal|skonto|payment|dagen|days|tage|franco|bestelling|order|vanaf|\bab\b|from|kwantum|quantum|quantit|staffel|volume|menge|afname|abnahme"
                      r"|\bstuks?\b|stück|\bpcs\b|pieces", re.I)
_PERCENT = re.compile(r"(\d{1,2}(?:[.,]\d+)?)\s*%")


def discount_title(title: str) -> bool:
    """Whether a column title names a discount, and no price or group of discounts."""
    return bool(_DISCOUNT.search(title or "")) and not _NO_DISCOUNT.search(title or "")


def filled_discount(value: str) -> bool:
    """Whether a discount cell says a discount: anything but nothing, a dash or a zero."""
    return bool(re.sub(r"[0\s.,%\-–]", "", value or ""))


def discount_line(path: Path, options) -> str:
    """The percentage of a line outside the rows that gives a discount on the prices ("Op deze prijzen 8% korting"), "" for none. A
    discount for paying early, or from a quantity or an amount, is not one."""
    for line in (one.text for one in list_lines(path, options)):
        if _DISCOUNT.search(line) and not _PAYMENT.search(line) and (found := _PERCENT.search(line)):
            return found[1]
    return ""


# --- a price column that says net or new ---

_NET = re.compile(r"(?<![^\W\d_])(netto|net|nettoprijs|nettopreis|nieuwe?|new|neue[rn]?|neu|uw\s+prijs|your\s+price|ihr\s+preis|inkoop\w*)(?![^\W\d_])", re.I)
_PRICELIKE = re.compile(r"prij|price|preis|netto|\bnet\b|eur|€|inkoop", re.I)
_NOT_PRICE = re.compile(r"gewicht|weight|inhoud|content|datum|date|artikel|item|code|nummer|number", re.I)


def net_left(titles: list[str], chosen: str) -> bool:
    """Whether a price title that says net, your or new stands beside `chosen`, which says none of that: then no price is chosen by
    itself, never the other one."""
    def net(title: str) -> bool:
        return bool(_NET.search(title) and _PRICELIKE.search(title) and not _NOT_PRICE.search(title))

    return bool(chosen) and not net(chosen) and any(net(title) for title in titles if title != chosen)


# --- a price a formula gives with more decimals than its cell shows ---


def formula_places(path: Path, options, price_title: str) -> dict:
    """The rows (counted from 1) whose price cell holds a formula and shows a fixed number of decimals: row -> that number."""
    from openpyxl import load_workbook

    from aid.review import pricelist_page as pp

    if Path(path).suffix.lower() not in (".xlsx", ".xlsm") or not price_title:
        return {}
    sheet = options.sheet if options else None
    marks = sheet_marks(path, sheet)
    head, place = pp.title_place(path, options, price_title)
    if head is None or not marks.formats:
        return {}
    try:
        with zipfile.ZipFile(path) as parts:        # most lists hold no formula at all: no second read of the workbook for them
            if not any(b"<f" in parts.read(name) for name in parts.namelist() if name.startswith("xl/worksheets/sheet")):
                return {}
        with open(path, "rb") as source:
            book = load_workbook(source, data_only=False)
        page = book[sheet] if sheet in book.sheetnames else next(
            one for one in book.worksheets if one.sheet_state == "visible" and one.max_row > 1)
        found = {}
        for (row, column), form in marks.formats.items():
            if column != place or row <= head or not str(page.cell(row + 1, column + 1).value).startswith("="):
                continue
            plain = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.|_.|\*.', "", form.split(";")[0])
            if "%" not in plain and (shown := re.search(r"[0#](?:\.([0#]+))?(?![0#.,]*[0#])", plain)):
                found[row + 1] = len(shown[1] or "")
        return found
    except Exception:
        return {}
