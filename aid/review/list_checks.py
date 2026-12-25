"""The look at a price list as a whole, for the full comparison of the tab "Prijslijst" (aid/review/price_review.py, inspect_list).

Nothing here changes what can be ticked: list_warnings only says, in sentences above the table, what looks wrong about the list as a
whole, so that the buyer reads it before he approves. It says only what is there to say. The thresholds are the ones of the findings of
22 December 2026, guesses from made-up lists that the owner may tighten (all constants below):

    the wrong supplier: at least MIN_ROWS rows, and both the share of the rows that Exact knows for this supplier and the share of this
        supplier's articles that are on the list under HALF (a catalogue has a low first share and a high second one, a list of changes
        only the reverse: neither fires);
    the same file as before: the record holds a list of this supplier with the same digest;
    an older list: at least OLDER_MIN of the changes, and half of them, ask exactly the price that an earlier list of this supplier
        replaced;
    all prices moved the same way: at least SHIFT_MIN changes, SHIFT_SHARE or more in one direction, the middle change SHIFT_MEDIAN per
        cent or more;
    a column of a later year than the one compared, and a column that looks like a discount while none is applied.

Besides the warnings (counted, and the count is the line at the approval tick) two lines of information: which column was compared and
which other price or discount columns there are, and that the list looks like the supplier's whole range or a list of changes only.
Texts are in aid/review/i18n.py; each line knows the key of its text (Said), by which the page decides where it stands above the table and
what it offers to do. A fault in this module must never break the page: the caller shows no line then."""
import re
from datetime import date, datetime
from decimal import Decimal as D
from statistics import median
from typing import NamedTuple

from aid.review.i18n import STRINGS
from aid.review.list_reading import discount_title

MIN_ROWS = 10                    # fewer rows than this are never called the wrong supplier's list
HALF = D("0.5")
OLDER_MIN = 3                    # the changes that must ask an older price before the list is called an older one
SHIFT_MIN = 5                    # the changes needed before the list is called a shift of all prices
SHIFT_SHARE = D("0.8")           # the share of the changes that go the same way
SHIFT_MEDIAN = D("15")           # the middle change, in per cent
RANGE_SHARE = D("0.9")           # the share of the articles on a list, or of its rows known, that makes it a whole range or a list of changes
PRICE_WORDS = re.compile(r"price|prijs|preis|prix|netto|bruto|brutto|net\b|gross|incl\.? btw|tarief", re.I)
DISCOUNT_WORDS = re.compile(r"korting|rabat|discount|remise|kortings", re.I)
YEAR = re.compile(r"(?<!\d)(20\d\d)(?!\d)")


class Said(str):
    """A sentence above the comparison: its text, the key of that text, and what of it the page draws (short) where a press beside it, or
    another place of the page, says the rest."""
    key: str = ""
    short: str = ""


def said(key: str, text: str, short: str | None = None) -> Said:
    """A sentence with the key of its text; without `short` it is drawn whole, and "" is drawn nowhere."""
    line = Said(text)
    line.key, line.short = key, text if short is None else short
    return line


class Facts(NamedTuple):
    """What the look needs of a view, as plain values."""
    rows: int                                    # the rows of the list with an item code, each code once
    known: int                                   # of them, the rows that Exact knows for this supplier
    stored: int                                  # the articles Exact holds for this supplier
    digest: str                                  # of the list file
    earlier: list                                # the lines of the record of this supplier: (when, digest, how many price changes)
    asked_before: dict                           # article -> {the price an earlier list of this supplier replaced: the time of that list}
    changes: dict                                # article -> (the price now, the price on the list) of every price that can be ticked
    titles: list                                 # the titles of the list's columns; [] for a PDF
    price_title: str                             # the title of the column compared
    kept_title: str                              # the title kept for the supplier's price, "" for none
    discount_applied: bool                       # whether a discount column or a fixed discount is applied
    today: date
    discount_asked: bool = False                 # the note already asks what happens to a discount of the list
    discount_answer: str = ""                    # the sentence that says which answer about a discount counts
    discount_chosen: bool = False                # that answer was given to the question about it, which shows it
    quantity: str = ""                           # the quantity whose price is compared, on a list with a price for each quantity
    prices: list = []                            # the titles of the price columns of a list with more than one (aid/review/price_tiers.py)


def _pct(old: D, new: D) -> D:
    return (new - old) * 100 / old


def _day(moment: datetime) -> str:
    return f"{moment:%d-%m-%Y %H:%M}"


def list_warnings(facts: Facts, lang: str) -> tuple[list[str], int]:
    """(the lines to put above the table, in the order: the warnings, then the information; how many of them are warnings)."""
    strings = STRINGS[lang]

    def line_of(key: str, **values) -> Said:
        return said(key, strings[key].format(**values))

    warnings: list[str] = []
    info: list[str] = []
    f = facts
    known_of_rows = D(f.known) / D(f.rows) if f.rows else D(1)
    known_of_stored = D(f.known) / D(f.stored) if f.stored else D(1)
    if f.rows >= MIN_ROWS and known_of_rows < HALF and known_of_stored < HALF:
        warnings.append(line_of("pricelist_check_supplier",
            a=f.stored, k=f.known, p=round(known_of_stored * 100), r=f.rows, q=round(known_of_rows * 100)))
    elif f.rows >= MIN_ROWS and f.stored >= MIN_ROWS and known_of_stored >= RANGE_SHARE and known_of_rows < HALF:
        info.append(line_of("pricelist_check_range", k=f.rows - f.known))
    elif f.rows >= 5 and f.stored >= MIN_ROWS and known_of_rows >= RANGE_SHARE and known_of_stored < HALF:
        info.append(line_of("pricelist_check_changes_only"))
    for when, digest, count in f.earlier:
        if digest == f.digest:
            warnings.append(line_of("pricelist_check_same_file", when=_day(when), n=count))
            break
    asking = [(code, f.asked_before[code][new]) for code, (_, new) in f.changes.items() if new in f.asked_before.get(code, {})]
    if len(asking) >= OLDER_MIN and D(len(asking)) / D(len(f.changes)) >= HALF:
        latest = max(moment for _, moment in asking)
        warnings.append(line_of("pricelist_check_older", k=len(asking), m=len(f.changes), day=f"{latest:%d-%m-%Y}"))
    moves = [_pct(old, new) for old, new in f.changes.values() if old]
    if len(moves) >= SHIFT_MIN:
        up = sum(1 for m in moves if m > 0)
        down = sum(1 for m in moves if m < 0)
        way, count = ("up", up) if up >= down else ("down", down)
        middle = median(abs(m) for m in moves)
        if D(count) / D(len(moves)) >= SHIFT_SHARE and middle >= SHIFT_MEDIAN:
            warnings.append(line_of("pricelist_check_shift_" + way, k=count, m=len(moves),
                                    x=str(middle.quantize(D("0.1"))).replace(".", "," if lang == "nl" else ".")))
    if f.titles and f.price_title:
        others = [t for t in f.titles if t.strip().casefold() != f.price_title.strip().casefold()
                  and (t in f.prices or PRICE_WORDS.search(t) or DISCOUNT_WORDS.search(t))]
        line = strings["pricelist_check_column"].format(title=f.price_title)
        if f.kept_title and f.kept_title.strip().casefold() == f.price_title.strip().casefold():
            line += " " + strings["pricelist_check_kept"]
        line += " " + strings["pricelist_check_quantity"].format(n=f.quantity) if f.quantity else ""
        beside = ""                                  # the page draws this alone: the column stands in step 2, the quantity in its question
        # the question about the discount is asked or answered above, or the other columns are prices the buyer chose from: no question here
        if f.discount_asked or f.discount_answer or others and all(t in f.prices for t in others):
            prices = [] if f.discount_asked else [t for t in others if not discount_title(t)]
            if prices:
                line += " " + strings["pricelist_check_prices"].format(titles=", ".join(prices))
        elif others:
            beside = strings["pricelist_check_others"].format(titles=", ".join(others))
            line += " " + beside
        info.insert(0, said("pricelist_check_column", line, beside))
        mine = YEAR.search(f.price_title)
        year = int(mine[1]) if mine else f.today.year
        later = [t for t in others if (found := YEAR.search(t)) and int(found[1]) > year]
        if later:
            warnings.append(line_of("pricelist_check_later_year", title=later[0], chosen=f.price_title))
        elif not (f.discount_applied or f.discount_asked) and (looks := [t for t in others if DISCOUNT_WORDS.search(t)]):
            warnings.append(line_of("pricelist_check_discount", title=looks[0]))
    if f.discount_answer:
        info.append(said("pricelist_discount_done", f.discount_answer, "" if f.discount_chosen else None))
    return warnings + info, len(warnings)
