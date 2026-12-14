"""The document schema of the checking aid, and the functions that bring the values on a document to one form.

Every reader (the PO PDF reader, the parser, the LLM reader, the cart reader) produces a Document and every
later step reads one. A DocValue keeps the text as printed beside the normalised value, so that a flag can
always show what the document says. A value that is not on the document, or that could not be read as a
value, has value None: a missing value is missing, not zero.

The normal forms of DocValue.value:
    numbers      plain decimal strings with a point and no thousands mark: "1234.50", "12.5"
    price basis  "1", "100" or "1000" (any whole number above zero is kept as it is)
    unit         "pc", "m", "kg" or "l"; any other unit as its lower-cased text
    dates        "2026-11-16"; a week "2026-W47"; a range "2026-11-16/2026-11-20"
    currency     the ISO code: "EUR", "USD" or "GBP"
A pack size (PackSize, on DocLine.pack) is not a value of a line: its count is a whole number above zero ("25"), its pack unit "box" or
"pack", and its unit the unit of what a pack holds ("pc").

Each normaliser is a pure function. It returns None for a text it cannot read, so that a reader can keep
the text and mark the value uncertain. Where a text has two possible readings, a stated rule settles it: a
number such as "1.234" (see normalize_number) and a date such as "03/04/2026", read day first (see normalize_date).
"""
import re
import unicodedata
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class SourceRef(BaseModel):
    page: int                     # 1-based
    line: int                     # the line of the page the text was found on
    text: str                     # the exact text found there


class BasisDoubt(BaseModel):
    """Another price basis that the document gives for a confirmation line than the one the line keeps (aid/readers/price_basis.py): the
    basis its own line amount proves ("amount"), or the basis the aid reads in the title of the price column ("title"). The line's basis
    is then in doubt: it is marked uncertain, so that its price is not compared, and the price goes to the buyer."""
    basis: str                    # the other basis, in normal form ("100")
    by: Literal["amount", "title"]
    text: str | None = None       # the amount or the title as printed
    source: SourceRef | None = None


class DocValue(BaseModel):
    value: str | None = None      # normalised form (see the module docstring); None = missing
    text: str | None = None       # the original text on the document
    source: SourceRef | None = None
    uncertain: bool = False
    # Where a confirmation line's price basis came from when the line itself did not state it (aid/readers/price_basis.py): "title" (the
    # title of the price column, or words for the whole document), "amount" (the line's own amount proves it) or "assumed" (per one unit,
    # as the aid found none on the line, in a title or in the line amount). A quantity, a unit or a price that a pack size converted
    # (aid/readers/pack_size.py) has the origin "pack": its value is the converted one, and its text and source are those of the value
    # as printed. A unit price that a line total proves (aid/proven_amounts.py) has the origin "amount" as well, with the total as its
    # text and its row as its source, and a quantity or a unit that the aid gives a transport charge from its order line the origin
    # "assumed". None for a basis stated on the line and for every other value. Left out of the JSON while None, so that a record
    # without it stays byte for byte as it was.
    origin: Literal["title", "amount", "assumed", "pack"] | None = Field(default=None, exclude_if=lambda value: value is None)
    # Another basis the document gives for the line (BasisDoubt); left out of the JSON while None.
    doubt: BasisDoubt | None = Field(default=None, exclude_if=lambda value: value is None)

    @property
    def missing(self) -> bool:
        """True when there is no normalised value: not on the document, or not readable as a value."""
        return self.value is None


class PackSize(BaseModel):
    """The pack size of a confirmation line: how many pieces one pack holds, as the document prints it ("1 BOX = 25 PCS", "doos à 25 st",
    "VE 25 Stk"), found and proven by aid/readers/pack_size.py. A line stated in packs converts to the unit of its purchase order line
    by it before the comparison; a pack size in doubt converts nothing."""
    count: str                    # the pieces in one pack: a whole number above zero in normal form ("25")
    pack_unit: str                # the pack in its normal form: "box" (box, doos, karton, carton) or "pack" (pack, pak, Packung, VE)
    unit: str                     # what the pack holds, as normalize_unit gives it: "pc"
    text: str                     # the pack size as printed ("1 BOX = 25 PCS")
    source: SourceRef | None = None     # the page and the text line it is printed on, with that line's text
    doubt: str | None = None      # why the pack size is not to be relied on, in words (two sizes for one article, an amount that
                                  # disagrees, no text that proves it); None when nothing speaks against it


class DocLine(BaseModel):
    line_id: str
    item_code: DocValue = Field(default_factory=DocValue)
    description: DocValue = Field(default_factory=DocValue)
    quantity: DocValue = Field(default_factory=DocValue)
    unit: DocValue = Field(default_factory=DocValue)
    unit_price: DocValue = Field(default_factory=DocValue)
    price_basis: DocValue = Field(default_factory=DocValue)
    discount_pct: DocValue = Field(default_factory=DocValue)
    net_price: DocValue = Field(default_factory=DocValue)
    delivery_date: DocValue = Field(default_factory=DocValue)
    # The pack size of a confirmation line (PackSize): its own, the document's for its pack unit, or none. Left out of the JSON while None,
    # so that a record without it stays byte for byte as it was. It is no DocValue: code that walks the values of a line takes the
    # fields whose annotation is DocValue.
    pack: PackSize | None = Field(default=None, exclude_if=lambda value: value is None)


class Document(BaseModel):
    kind: Literal["po", "confirmation", "cart"]
    po_reference: DocValue = Field(default_factory=DocValue)
    version_hint: DocValue = Field(default_factory=DocValue)
    supplier: DocValue = Field(default_factory=DocValue)
    document_date: DocValue = Field(default_factory=DocValue)
    currency: DocValue = Field(default_factory=DocValue)
    incoterm: DocValue = Field(default_factory=DocValue)
    capture_date: DocValue = Field(default_factory=DocValue)
    lines: list[DocLine] = Field(default_factory=list)
    source_file: str = ""
    pages: int = 0
    reader: str = ""


# --- numbers, price basis, unit, currency ---

# The different spaces and apostrophes (no-break, thin, narrow, typographic) read as one space and one apostrophe.
_SPACES = str.maketrans({"\u00a0": " ", "\u2009": " ", "\u202f": " ", "\u2019": "'"})

# One number in a text: digits, thousands marks (the same one each time: ".", ",", a space or an apostrophe,
# only before exactly three digits) and an optional decimal part. It must not be part of a longer run of
# digits and marks, so that "12.34.56" holds no number at all instead of "12.34".
_NUMBER_BODY = (
    r"(?P<int>[1-9][0-9]{0,2}(?P<group>[.,' ])[0-9]{3}(?:(?P=group)[0-9]{3})*|[0-9]+)"
    r"(?P<frac>[.,][0-9]+)?"
    r"(?![0-9]|[.,][0-9])")
_NUMBER = re.compile(r"(?<![0-9.,])" + _NUMBER_BODY)

# The words that put a price "per" something (English, Dutch, German). Each counts only as a whole word.
_PER_WORDS = ("per", "pro", "je", "p.", "à", "für", "voor", "for", "zu", "bei")
# Where a price basis stands: a number right after one of them or after a "/" ("per 100", "für 100 Stück", "/100 st") ...
_AFTER_PER = re.compile(r"(?:\b(?:" + "|".join(map(re.escape, _PER_WORDS)) + r")|/)\s*" + _NUMBER_BODY, re.IGNORECASE)
# ... or a number alone in the text, with at most one word (a unit) behind it ("100", "100 st"). It is matched
# against the stripped text, which keeps the pattern linear on long runs of spaces.
_ALONE = re.compile(_NUMBER_BODY + r"(?:\s*(?P<unit>[^\W\d_]+))?\.?")
_CURRENCY_MARK = re.compile(r"[€$£]|(?<![a-z])(?:eur|euros?|usd|gbp)(?![a-z])", re.IGNORECASE)
_MINUS_BEFORE = re.compile(r"(?<!\w)[-\u2212](?:[€$£]\s*)?$")     # "-12,50", "-€ 12,50", "€ -12,50", but not "KM-12"

_CURRENCIES = {"€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR", "$": "USD", "usd": "USD", "£": "GBP", "gbp": "GBP"}

_UNITS = {
    "pc": ("st", "stk", "stck", "stuk", "stuks", "pcs", "pc", "ea", "each", "piece", "pieces", "stück", "stueck"),
    "m": ("m", "mtr", "meter", "meters", "metre", "metres"),
    "kg": ("kg", "kilogram", "kilo", "kilos"),
    "l": ("l", "ltr", "liter", "liters", "litre", "litres"),
}
_UNIT_ALIASES = {alias: unit for unit, aliases in _UNITS.items() for alias in aliases}
_PER_ONE = set(_UNIT_ALIASES) | {"each", "ea", "unit", "einheit", "eenheid", "eenh", "einh"}    # words that make a price "per one"
_PER_ONE |= {"stückpreis", "stuksprijs", "stukprijs", "eenheidsprijs", "einzelpreis", "einheitspreis"}    # and the price of one piece
_PER_ONE |= {"me"}                                  # "ME", Mengeneinheit: the unit, as German titles a price per unit ("Preis/ME")


def normalize_number(text: str, decimal_comma: bool | None = None) -> str | None:
    """Return the number in text as a plain decimal string, or None when the text holds no number.

    "1.234,50" and "1,234.50" both give "1234.50", "12,5" gives "12.5", "€ 12,50" gives "12.50". The
    decimals stay as printed ("12.50" is not shortened to "12.5"). A currency sign or code and spaces
    around the number are ignored, a space or an apostrophe between groups of three digits is a thousands
    mark ("1 234,50", "1'234.50"), and a minus sign in front is kept ("-12,50" gives "-12.50"). When the
    text holds several numbers the first one is read: "€ 12,50 / 100 st" gives "12.50".

    Which mark is which:
    - A text with both marks takes the last one as the decimal mark.
    - A mark that repeats ("1.234.567", "1,234,567") is a thousands mark.
    - One "." or "," followed by exactly three digits and no other mark is ambiguous: "1.234" can be
      1234 or 1.234. It is read as a thousands mark only when the text also holds a currency sign or
      code ("€ 1.234" gives "1234"), and otherwise as a decimal mark ("1.234" gives "1.234").
    - Any other single "." or "," is a decimal mark ("12.5", "1234,5678", "0.123").
    A number that follows none of these rules ("1.234,56,7", "12.34.56") is not guessed at: None.

    decimal_comma is the convention of the document, which the reader knows from its layout or language.
    When it is given it settles the ambiguous case instead of the currency sign: True means "." is the
    thousands mark and "," the decimal mark ("1.000" gives "1000", "1,000" gives "1.000"), False the
    reverse ("1,000" gives "1000", "1.000" gives "1.000"). It changes nothing else. A mark that is not
    followed by exactly three digits is a decimal mark whatever the convention says, so a price with two
    decimals is the same under both values ("12,50" with False and "12.50" with True give "12.50"), and
    so is a text with both marks ("1.000,50" and "1,000.50" give "1000.50"). None, the default, leaves
    the case to the rule above.
    """
    text = text.translate(_SPACES)
    found = _NUMBER.search(text)
    if found is None:
        return None
    if decimal_comma is None:
        thousands_if_ambiguous = bool(_CURRENCY_MARK.search(text))
    else:
        thousands_if_ambiguous = found["group"] == ("." if decimal_comma else ",")
    value = _read_number(found, thousands_if_ambiguous)
    if value is not None and _MINUS_BEFORE.search(text[:found.start()]):
        value = "-" + value
    return value


def _read_number(found: re.Match[str], thousands_if_ambiguous: bool) -> str | None:
    """The plain decimal string of one match of a pattern built on _NUMBER_BODY, or None when its marks do not agree."""
    whole, mark, fraction = found["int"], found["group"], (found["frac"] or "")
    if mark is None:
        digits, decimals = whole, fraction[1:]
    else:
        if fraction[:1] == mark:                                  # "1.234.5": the decimal mark repeats the thousands mark
            return None
        thousands = mark in (" ", "'") or bool(fraction) or whole.count(mark) > 1 or thousands_if_ambiguous
        if thousands:
            digits, decimals = whole.replace(mark, ""), fraction[1:]
        else:                                                     # a single "." or ",": the decimal mark
            digits, decimals = whole.split(mark)
    return digits + ("." + decimals if decimals else "")


def normalize_basis(text: str) -> str | None:
    """Return the price basis in text: the number of units a price is for, as "1", "100", "1000".

    A number is the basis only where a basis stands: right after "per", "pro", "je", "p.", "à", "für",
    "voor", "for", "zu" or "bei", or the sign "/" ("per 100", "für 100 Stück", "/100 st", "€ 12,50 / 100 st"),
    or alone in the text with at most one word, a unit, behind it ("100", "100 st"). Of several such numbers
    the last one counts. Any other number is a price, a minimum or part of a unit and is left alone:
    "€ 13 / stuk", "pro Stück ab 5 St." and "per m2" give "1", "per 100 m2" gives "100". A unit may be glued
    to the basis ("per 100m").

    Any whole number above zero is kept as it is ("per 10" gives "10"), and a thousands mark is read as
    such ("per 1.000" gives "1000"), because a basis is a whole number. A basis that is not a whole number
    above zero ("per 2,5", "per 0") gives None. A text without such a number but with a word for one piece
    or unit ("per stuk", "each", "pro Stück", "per m", the price column's titles "Prijs/eenh.", "Preis/Einh."
    and "Preis/ME") or for the price of one piece ("Stückpreis", "eenheidsprijs") gives "1". Anything else gives None.

    A date is never the basis: the dates of the text are left out before a basis is looked for (see
    _DATE_IN_TEXT), so "Prijzen per 100 stuks, levering per 15-12-2026" gives "100" and "per 15-12-2026"
    gives None, while a price before its basis is no date ("12.50/100" gives "100").
    """
    text = _DATE_IN_TEXT.sub(" ", unicodedata.normalize("NFC", text).translate(_SPACES))
    candidates = list(_AFTER_PER.finditer(text))
    if not candidates:
        alone = _ALONE.fullmatch(text.strip())
        if alone and (alone["unit"] is None or alone["unit"].lower() in _PER_ONE):
            candidates = [alone]
    if candidates:
        basis = _read_number(candidates[-1], thousands_if_ambiguous=True)
        if basis is None or not basis.isdigit():
            return None                                           # "per 2,5": a basis that is not a whole number
        return basis.lstrip("0") or None                          # no leading zeros, and "0" is no basis
    words = re.findall(r"[^\W\d_]+", text.lower())
    return "1" if any(word in _PER_ONE for word in words) else None


def normalize_unit(text: str) -> str | None:
    """Return the unit of measure in text.

    "pc" for st, stk, stck, stuk, stuks, pcs, pc, ea, each, piece(s) and Stück (also written Stueck); "m"
    for m, mtr, meter(s) and metre(s); "kg" for kg, kilogram and kilo(s); "l" for l, ltr, liter(s) and litre(s).
    Any other unit gives its lower-cased text ("Doos" gives "doos"). Case, a final full stop and the spaces around the
    text do not matter. A text with nothing in it gives None.
    """
    cleaned = " ".join(unicodedata.normalize("NFC", text).lower().split()).strip(" .")
    return _UNIT_ALIASES.get(cleaned, cleaned) or None


def normalize_currency(text: str) -> str | None:
    """Return the ISO code of the currency in text: "€", "EUR", "euro" and "euros" give "EUR"; "$" and "USD"
    give "USD"; "£" and "GBP" give "GBP". Case and a final full stop do not matter. Any other text gives
    None, so that a currency the aid does not know is never taken for another one."""
    return _CURRENCIES.get(" ".join(text.lower().split()).strip(" ."))


# --- dates ---

_DAY_FIRST = re.compile(r"(?P<d>[0-9]{1,2})(?P<s>[-./])(?P<m>[0-9]{1,2})(?P=s)(?P<y>[0-9]{4})")
_YEAR_FIRST = re.compile(r"(?P<y>[0-9]{4})(?P<s>[-./])(?P<m>[0-9]{1,2})(?P=s)(?P<d>[0-9]{1,2})")
_ANY_DATE = r"[0-9]{1,4}[-./][0-9]{1,2}[-./][0-9]{1,4}"
# The names of the months in Dutch, German and English with their usual short forms, in lower case and without a final full stop.
# No name stands for two months in these languages.
_MONTHS = {"jan": 1, "januari": 1, "januar": 1, "january": 1, "feb": 2, "febr": 2, "februari": 2, "februar": 2, "february": 2,
           "mrt": 3, "maart": 3, "mar": 3, "march": 3, "mrz": 3, "m\u00e4rz": 3, "maerz": 3, "apr": 4, "april": 4, "mei": 5, "may": 5, "mai": 5,
           "jun": 6, "juni": 6, "june": 6, "jul": 7, "juli": 7, "july": 7, "aug": 8, "augustus": 8, "august": 8,
           "sep": 9, "sept": 9, "september": 9, "okt": 10, "oct": 10, "oktober": 10, "october": 10, "nov": 11, "november": 11,
           "dec": 12, "dez": 12, "december": 12, "dezember": 12}
_MONTH_NAME = "|".join(sorted(_MONTHS, key=len, reverse=True))
# A day with the name of its month: the day first ("3 Feb 2027", "3. Februar 2027", "3-Feb-2027", "03FEB2027", "3rd Feb 2027"), or
# the month first as English prints it ("Feb 3, 2027", "February 22nd 2027"). The year has four digits.
_DAY_MONTH_NAME = re.compile(rf"(?P<d>[0-9]{{1,2}})(?:st|nd|rd|th|\.)?[\s-]*(?P<m>{_MONTH_NAME})\.?,?[\s-]*(?P<y>[0-9]{{4}})", re.IGNORECASE)
_MONTH_NAME_DAY = re.compile(rf"(?P<m>{_MONTH_NAME})\.?\s*(?P<d>[0-9]{{1,2}})(?:st|nd|rd|th)?,?\s+(?P<y>[0-9]{{4}})", re.IGNORECASE)
# A day in figures with a year of two digits, day first: a year of this century ("03/02/27").
_DAY_FIRST_SHORT = re.compile(r"(?P<d>[0-9]{1,2})(?P<s>[-./])(?P<m>[0-9]{1,2})(?P=s)(?P<y>[0-9]{2})")
# The first day of a range that names its year once, at its end: a day and a month ("03.02.", "03-02").
_DAY_MONTH = re.compile(r"(?P<d>[0-9]{1,2})[-./](?P<m>[0-9]{1,2})[-./]?")
# What stands between the two days of a range: a hyphen, an en dash or a slash, or the words for it in Dutch, German and English.
_BETWEEN = r"\s*(?:[-\u2013/]|t/m|tot en met|tot|bis|to)\s*"
_WRAPPED_DAYS = 183                              # the longest range whose first day lies in the year before its last day
# The dates normalize_basis leaves out of a text before it looks for the basis: a day in the forms in figures with a year of four
# digits that normalize_date reads, day first or year first with the same mark twice ("15-12-2026", "1/1/2027", "2026-12-18"), and a month or a week
# with its year ("12/2026"). Not _ANY_DATE, which would take a price before its basis for a date ("12.50/100"), and a month only
# with a year from 1900 to 2099, so that "€ 13/1000 st" keeps its basis.
_DATE_IN_TEXT = re.compile(r"(?<![0-9.,/-])(?:[0-9]{1,2}(?P<s>[-./])[0-9]{1,2}(?P=s)[0-9]{4}|[0-9]{4}(?P<t>[-./])[0-9]{1,2}(?P=t)[0-9]{1,2}"
                           r"|[0-9]{1,2}/(?:19|20)[0-9]{2})(?![0-9/-])")
_RANGE = re.compile(rf"(?P<start>{_ANY_DATE}){_BETWEEN}(?P<end>{_ANY_DATE})", re.IGNORECASE)
_SHORT_RANGE = re.compile(rf"(?P<start>[0-9]{{1,2}}[-./][0-9]{{1,2}}[-./]?){_BETWEEN}(?P<end>{_ANY_DATE})", re.IGNORECASE)
_WEEK = re.compile(
    r"(?:(?P<year_before>[0-9]{4})\s*[-/ ]?\s*)?"
    r"(?:week|wk|kw|cw|w)[\s.:-]*(?P<week>[0-9]{1,2})"
    r"(?:\s*[-/ ]\s*(?P<year_after>[0-9]{4}))?", re.IGNORECASE)


def normalize_date(text: str, document_date: date | None) -> str | None:
    """Return the date in text as "2026-11-16", a week as "2026-W47", a range as "2026-11-16/2026-11-20".

    A date is day first with "-", "." or "/" ("16-11-2026", "16.11.2026") or year first ("2026-11-16"), with
    a four-digit year; a date that does not exist, or has a two-digit year, gives None. A date may also name
    its month, in Dutch, German or English, in full or in its usual short form, in any case: the day first
    ("3 Feb 2027", "3. Februar 2027", "3 februari 2027", "3-Feb-2027") or the month first ("Feb 3, 2027"),
    again with a four-digit year. A weekday before it, or a time after it, makes it no date. A date in
    figures, day first, may also have a year of two digits, which is a year of this century ("03/02/27").

    A range is two dates in figures joined by a hyphen, an en dash or a slash, or by "t/m", "tot en met",
    "tot", "bis" or "to", the first not after the second. Its first day may leave out the year
    ("03.02.-05.02.2027", "03-02 t/m 05-02-2027"): it then has the year of the last day, or the year
    before when it would else come after the last day and the range is then at most 183 days long. A range
    of dates that name their month is not read.

    A week is a number from 1 to 53 after "week", "wk", "KW", "CW" or "W" in any case, with or without a
    space, full stop or hyphen between ("week 47", "KW47"). A year can follow ("KW 47/2026") or lead
    ("2026-W47") and is then used as it stands. Without a year the week belongs to the year of
    document_date, or to the next year when the Monday of that week lies more than 182 days before
    document_date ("KW 1" on 28 December 2026 is "2027-W01"). A bare week number without a document_date
    gives None, because no year can be chosen. A week that does not exist in its year (week 53 of 2027)
    gives None.

    The normal forms themselves are read back unchanged, so a value can be normalised twice.
    """
    text = text.strip()
    single = _single_date(text)
    if single is not None:
        return single.isoformat()
    found = _RANGE.fullmatch(text)
    if found is not None:
        start, end = _single_date(found["start"]), _single_date(found["end"])
        return f"{start.isoformat()}/{end.isoformat()}" if start and end and start <= end else None
    found = _SHORT_RANGE.fullmatch(text)
    if found is not None:
        end = _single_date(found["end"])
        start = _first_day(found["start"], end) if end is not None else None
        return f"{start.isoformat()}/{end.isoformat()}" if start is not None else None
    return _normalize_week(text, document_date)


def _single_date(text: str) -> date | None:
    text = unicodedata.normalize("NFC", text)                     # the a umlaut of a German March, composed
    for pattern in (_DAY_FIRST, _YEAR_FIRST, _DAY_FIRST_SHORT, _DAY_MONTH_NAME, _MONTH_NAME_DAY):
        found = pattern.fullmatch(text)
        if found is not None:
            month, year = found["m"], int(found["y"])
            try:
                return date(year + 2000 if pattern is _DAY_FIRST_SHORT else year,
                            int(month) if month.isdigit() else _MONTHS[month.lower()], int(found["d"]))
            except ValueError:                                    # "31.02.2026", "31 Feb 2027"
                return None
    return None


def _first_day(text: str, last: date) -> date | None:
    """The first day of a range that names its year once: the day and month of `text` in the year of `last`, the last day, or in
    the year before when it would else come after `last` and the range is then at most _WRAPPED_DAYS long; None for a day that
    does not exist and for a longer range."""
    found = _DAY_MONTH.fullmatch(text)
    if found is None:
        return None
    for year in (last.year, last.year - 1):
        try:
            first = date(year, int(found["m"]), int(found["d"]))
        except ValueError:                                        # "31.02.", or 29 February in a year without it
            continue
        if first <= last and (year == last.year or (last - first).days <= _WRAPPED_DAYS):
            return first
    return None


def _monday(year: int, week: int) -> date | None:
    """The Monday of ISO week `week` of `year`, or None when that week does not exist."""
    try:
        return date.fromisocalendar(year, week, 1)
    except ValueError:
        return None


def _normalize_week(text: str, document_date: date | None) -> str | None:
    found = _WEEK.fullmatch(text)
    if found is None or (found["year_before"] and found["year_after"]):
        return None
    week = int(found["week"])
    given_year = found["year_before"] or found["year_after"]
    if given_year:
        year = int(given_year)
    elif document_date is None:
        return None
    else:
        year = document_date.year
        monday = _monday(year, week)
        if monday is not None and document_date.toordinal() - monday.toordinal() > 182:
            year += 1
    return f"{year:04d}-W{week:02d}" if _monday(year, week) is not None else None


# --- the schema for the AI ---

def document_schema() -> dict:
    """The JSON schema of Document for the AI's structured output: Document.model_json_schema() made
    strict. Every object has "additionalProperties": false and lists every property in "required", so a
    value that is not on the document is written as null and never left out. The defaults are removed,
    because with every property required they say nothing. A new dict is returned at each call."""
    schema = Document.model_json_schema()
    make_strict(schema)
    return schema


def make_strict(schema: dict) -> None:
    """Make one JSON schema and every schema inside it strict, in place. It follows the keywords
    pydantic writes (properties, $defs, anyOf, allOf, oneOf, items) and not the names of the properties,
    so that a field called "default" or "type" cannot be mistaken for a keyword."""
    schema.pop("default", None)
    properties = schema.get("properties", {})
    if schema.get("type") == "object":
        schema["additionalProperties"] = False
        schema["required"] = list(properties)
    inner = [*properties.values(), *schema.get("$defs", {}).values(),
             *schema.get("anyOf", []), *schema.get("allOf", []), *schema.get("oneOf", [])]
    if isinstance(schema.get("items"), dict):
        inner.append(schema["items"])
    for child in inner:
        make_strict(child)
