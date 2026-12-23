"""The columns of a table on a confirmation: its heading, the column a word stands in, and what a row prints under each column. The proof of the safe
mode (aid/readers/row_proof.py) asks it, so that a position number, an ordered quantity or a line total proves nothing that is asked of another column.

A heading is a line that names at least three kinds of column, one of them a quantity, a price, an amount or a date; its titles are the runs of words
that stand close together. It may run over two lines: a second line that only adds to the titles above it ("Prijs" over "per 100") is joined with them,
else it is a second tier, which a row of two lines uses line by line. A heading drawn as one string has no places and gives no columns. The heading of a
row is the last one above it on its page, else the last one of an earlier page.

The column of a word is the one whose left edge, right edge or middle lies nearest to that of the word, within REACH points. A title says its kind in
Dutch, German or English; "asked" titles (Besteld, Gewenst, Order qty) are told apart from "confirmed" ones (Bevestigd, Liefermenge); a price title may
name the number of units its price is for ("per 100") and whether it is the net or the gross price.

What it cannot tell: a heading whose words it does not know, a heading drawn as one string, a table without any heading, and a title that stands far from
the values under it."""
import re
from decimal import Decimal, InvalidOperation
from typing import NamedTuple

from aid.readers.pdf_text import TextLine, TextWord
from aid.schema import normalize_number

REACH = 40.0                    # points between an edge or the middle of a word and that of the title over it
JOIN = 5.0                      # words of one title stand closer together than this

# The words of a title, by kind; the first kind that fits a word counts for the title, in this order.
_KINDS = (
    ("code", r"artikelnr|artikelnummer|artikelcode|art\.?-?nr|bestelnr|bestelnummer|bestelcode|sachnummer|teilenummer|sku"),
    ("tax", r"btw|mwst|ust|vat|tax"),
    ("discount", r"\w*korting|kort|krt|\w*rabatt|rab|discount|disc|toeslag|zuschlag|surcharge|aufschlag|%|(?:k|kort|rab)\d%?"),
    ("amount", r"(?:regel|netto|line|net)?-?(?:bedrag|totaal|betrag|amount|total)|regelwaarde|gesamt\w*|waarde|wert|value|summe"),
    ("price", r"(?:stuks?|eenheids?|netto|bruto|brutto|einzel|st[üu]ck|e-?|vk-?|unit|lijst|liste|list|catalogus)?-?(?:prijs|preis|price)|tarief|netto|net"),
    ("date", r"lever(?:datum|tijd|week|ing)|afleverdatum|verzenddatum|datum|date|liefer(?:termin|datum|woche|zeit|ung)|termin|woche|week|delivery|eta|"
             r"dispatch"),
    ("quantity", r"aantal|aant|hoeveelheid|hoev|qty|quantity|menge|anzahl|quant|bestelaantal|bestellmenge|liefermenge|leveraantal|leverhoeveelheid"),
    ("per", r"per|pe|je|preiseinheit|prijseenheid|p/e|ppe|pro|price-?base"),
    ("unit", r"eenheid|eenh|ehd|eh|me|einheit|einh|unit|uom|vpe|um"),
    ("code", r"artikel|art|item|code|material\w*|part"),
    ("description", r"omschrijving|omschr|benaming|bezeichnung|beschreibung|description|product|produkt|naam|name|goods"),
    ("position", r"pos|positie|position|regel|nr|no|line|lijn|rgl|lfd|#"),
)
_KINDS = tuple((kind, re.compile(r"(?i)^(?:" + words + r")$")) for kind, words in _KINDS)
# Kinds of two words that are two titles however close they stand; "Unit price" and "Delivery date" are one title.
_APART = frozenset(frozenset(pair) for pair in (("discount", "amount"), ("amount", "date"), ("price", "date"), ("quantity", "price"), ("quantity", "unit"),
                                                ("discount", "date"), ("quantity", "discount"), ("price", "discount"), ("unit", "amount"),
                                                ("quantity", "amount"), ("quantity", "date")))
_ASKED = re.compile(r"(?i)^(?:gewenst\w*|gevraagd\w*|besteld\w*|bestelaantal|bestellt\w*|bestellmenge|gew[üu]nscht\w*|wunsch\w*|requested|ordered|uw|"
                    r"ihre|your|oud\w*|old|alte?r?|order)$")
_CONFIRMED = re.compile(r"(?i)^(?:bevestigd\w*|bevestiging|confirmed|conf|best[äa]tigt\w*|ons|onze|unsere?|liefermenge|leveraantal|leverhoeveelheid|"
                        r"leverbaar|leveren|geliefert|shipped|neue?r?|neu|new|nieuwe?)$")
_NET = re.compile(r"(?i)^(?:netto|net)")
_GROSS = re.compile(r"(?i)^(?:bruto|brutto|gross|list|lijst|liste|catalogus)")
_EXTENDED = re.compile(r"(?i)\bext(?:ended|\.)?\s*(?:price|prijs|preis)")          # the price of the whole line: an amount
_BARE_NET = re.compile(r"(?i)^net(?:to)?\.?$")                 # alone it heads the net price beside a gross one, else the amount of the line
_PACKED_PER = re.compile(r"(?i)^(?:per|je|pro)\s+(?:pak|pack|doos|box|karton|carton|rol|bundel|zak|bag|verp\w*|ve|vpe)\.?$")      # how many in a pack: no price basis
_WEEK_TITLE = re.compile(r"(?i)week|woche|(?<!\w)(?:wk|kw|cw)(?!\w)")
_WITHOUT_TAX = re.compile(r"(?i)\(?(?:excl|exkl|ex|exclusief|excluding|ohne|zzgl|without|zonder|net\s+of)\.?\s*(?:btw|vat|mwst|ust|tax)\.?\)?")      # "Unit Price Excl. VAT"
_ONE_LINE = re.compile(r"(?i)\s+(?:(?:van\s+)?deze|dieser|this|for\s+this)\s+(?:regel|positie|position|line|item)\s*$")      # "Termin dieser Position"
_BASIS = re.compile(r"(?i)(?:/|\bper|\bje|\bpro)\s*(1\.?000|100|10|1)(?!\d)")


class Title(NamedTuple):
    """One title of a heading: its kind (None when it only says asked or confirmed), its edges and what else it says."""
    kind: str | None
    x0: float
    x1: float
    text: str
    asked: bool = False
    confirmed: bool = False
    net: bool = False
    gross: bool = False
    basis: Decimal | None = None


class Heading(NamedTuple):
    """The heading of a table: its page, the lines it stands on, and its titles by tier."""
    page: int
    lines: tuple[int, ...]
    tiers: tuple[tuple[Title, ...], ...]

    def titles(self) -> list[Title]:
        return [title for tier in self.tiers for title in tier]


class Cell(NamedTuple):
    """One word of a row and the title over it: None when the word stands under no title, or on a line that is no line of the table."""
    text: str
    title: Title | None
    page: int
    line: int
    at: int
    word: TextWord

    @property
    def kind(self) -> str | None:
        return self.title.kind if self.title is not None else None


def _kind(word: str) -> str | None:
    for part in (word, *word.split("/")):
        for kind, words in _KINDS:
            if words.match(part.strip(".:()[]*")):
                return kind
    return None


def _title(words: list[TextWord]) -> Title | None:
    """The title that these words make, or None when they name nothing known."""
    text = " ".join(word.text for word in words)
    text = " ".join(_WITHOUT_TAX.sub(" ", text).split()) or text
    texts = text.split()
    bare = [one.strip(".:()[]*") for one in texts]
    found = [_kind(one) for one in texts]
    order = [kind for kind, _ in _KINDS]
    known = [kind for kind in found if kind is not None]
    kind = min(known, key=order.index) if known else None
    if kind == "per" and "price" in known:
        kind = "price"
    asked = any(_ASKED.match(one) for one in bare) and kind not in ("code", "description", "position")
    confirmed = any(_CONFIRMED.match(one) for one in bare)
    if kind is None and not (asked or confirmed):
        return None
    if _EXTENDED.search(text):
        kind = "amount"
    if _PACKED_PER.match(text):
        kind = "pack"
    basis = _BASIS.search(text)
    return Title(kind, words[0].x0, words[-1].x1, text, asked, confirmed, kind == "price" and any(_NET.match(one) for one in bare),
                 kind == "price" and any(_GROSS.match(one) for one in bare),
                 Decimal(basis[1].replace(".", "")) if basis and kind == "price" else None)


def _titles(words: list[TextWord]) -> list[Title]:
    """The titles of one line: the runs of words that stand close together, each read as one title. A run that names nothing known is a title of its
    own, of kind "other", so that what stands under it is not taken for the column beside it."""
    runs: list[list[TextWord]] = []
    spread = any(word.x0 - before.x1 > 2 * JOIN for before, word in zip(words, words[1:]))     # not a heading drawn as one string
    for word in words:
        again = runs and any(word.text.casefold() == one.text.casefold() for one in runs[-1])       # "Qty ordered Qty confirmed": two titles
        if runs and not again and word.x0 - runs[-1][-1].x1 <= JOIN and not (spread and frozenset((_kind(runs[-1][-1].text), _kind(word.text))) in _APART):
            runs[-1].append(word)
        else:
            runs.append([word])
    return [_title(run) or Title("other", run[0].x0, run[-1].x1, " ".join(word.text for word in run)) for run in runs]


def _value_like(words: list[TextWord]) -> bool:
    """Whether a line holds a number that no heading holds: then it is a row or a sentence."""
    return any(re.search(r"\d", word.text) and not re.fullmatch(r"(?:[^\d\s]*/)?\(?(?:/|per)?\s*(?:1\.?000|100|10|1)\)?|[^\W\d_]{1,4}[1-3]%?", word.text)
               for word in words)


def _places(a: float, b: float, c: float, d: float) -> float:
    return min(abs(a - c), abs(b - d), abs((a + b) / 2 - (c + d) / 2))


class Columns:
    """The headings of a document, from its text lines and their words by (page, line)."""

    def __init__(self, text: list[TextLine], words: dict[tuple[int, int], list[TextWord]]):
        self.words = words
        self.headings: list[Heading] = []
        lines = [one for one in text if words.get((one.page, one.line))]
        found = {}
        for one in lines:
            held = words[(one.page, one.line)]
            titles = [] if _value_like(held) else _titles(held)
            if any(title.kind != "other" for title in titles):
                found[(one.page, one.line)] = titles
        used: set[tuple[int, int]] = set()
        for number, one in enumerate(lines):
            key = (one.page, one.line)
            if key in used or key not in found or not found[key]:
                continue
            tiers, keys = [found[key]], [key]
            after = lines[number + 1] if number + 1 < len(lines) else None
            if after is not None and after.page == one.page and after.top - one.top <= 20 and (more := found.get((after.page, after.line))):
                tiers.append(more)
                keys.append((after.page, after.line))
            kinds = {title.kind or ("asked" if title.asked else "confirmed") for tier in tiers for title in tier} - {"other"}
            if len(kinds) < 3 or not kinds & {"quantity", "price", "amount", "date"}:
                continue
            used.update(keys)
            self.headings.append(Heading(one.page, tuple(line for _, line in keys), _only_asked(_net_titles(_joined(tiers)))))

    def heading(self, page: int, line: int) -> Heading | None:
        """The heading over the line: the last one above it on its page, else the last one of an earlier page; None without one."""
        above = [one for one in self.headings if (one.page, one.lines[0]) <= (page, line)]
        return above[-1] if above else None

    def cells(self, lines: list[TextLine]) -> list[Cell]:
        """The words of these lines, each with the title over it. A line is a line of the table when at least two of its words stand under a title, and
        none of them is a label that ends in a colon; the words of any other line stand under none."""
        found = []
        for one in lines:
            words = self.words.get((one.page, one.line), [])
            heading = self.heading(one.page, one.line)
            titles: list[Title | None] = [None] * len(words)
            if heading is not None and one.line not in heading.lines:
                tier = min(heading.tiers, key=lambda tier: sum(min(_places(word.x0, word.x1, t.x0, t.x1) for t in tier) for word in words))
                for at, word in enumerate(words):
                    nearest = min(tier, key=lambda t: _places(word.x0, word.x1, t.x0, t.x1))
                    if _places(word.x0, word.x1, nearest.x0, nearest.x1) <= REACH:
                        titles[at] = nearest
                under = sum(1 for word in words if any(abs(word.x0 - t.x0) <= 8 or abs(word.x1 - t.x1) <= 8 for t in tier))
                if under < 2 and not (under and len(words) <= 2) or any(word.text.endswith(":") for word in words):
                    titles = [None] * len(words)
            found += [Cell(word.text, titles[at], one.page, one.line, at, word) for at, word in enumerate(words)]
        return found


def _only_asked(tiers: tuple[tuple[Title, ...], ...]) -> tuple[tuple[Title, ...], ...]:
    """The tiers with an ordered quantity ("Order quantity") read as the quantity when the table has no other: what is confirmed is what was ordered."""
    counts = [title for tier in tiers for title in tier if title.kind == "quantity" or title.kind is None]
    if len(counts) != 1 or not counts[0].asked or counts[0].confirmed or counts[0].kind is None:
        return tiers
    return tuple(tuple(title._replace(asked=False) if title is counts[0] else title for title in tier) for tier in tiers)


def _net_titles(tiers: tuple[tuple[Title, ...], ...]) -> tuple[tuple[Title, ...], ...]:
    """The tiers with each bare "Netto" read: the net price in a table with a gross price or a discount, else the amount of the line."""
    titles = [title for tier in tiers for title in tier]
    priced = any(title.kind == "discount" or title.gross for title in titles)
    return tuple(tuple(title if not _BARE_NET.match(title.text) else title._replace(kind="price", net=True) if priced else title._replace(kind="amount", net=False)
                       for title in tier) for tier in tiers)


_NUMBER = re.compile(r"^\(?(?:EUR|USD|GBP|€|\$|£)?-?\d[\d.,']*(?:-|%|EUR|€)?\)?[.,;:]?$", re.IGNORECASE)


def number_of(word: str, comma: bool | None) -> Decimal | None:
    """The number that a word of a row is, with a currency sign or a percent sign at it; None for a word that is no number."""
    if not _NUMBER.match(word):
        return None
    found = normalize_number(re.sub(r"(?i)eur|usd|gbp|[€$£%()]", "", word).strip(".,;:-"), comma)
    try:
        return Decimal(found) if found is not None else None
    except InvalidOperation:
        return None


class Value(NamedTuple):
    """A value that a row prints under a title: a number, or a date as the aid reads it."""
    value: object
    title: Title


class Columned(NamedTuple):
    """What the lines of a row print under each kind of column. `asked` values are kept apart: they say what was ordered, not what is confirmed."""
    quantity: list[Value]
    price: list[Value]
    per: list[Value]
    discount: list[Value]
    amount: list[Value]
    date: list[Value]
    unit: list[Value]
    under: list[tuple[object, Title]]             # every number and date under any title, asked ones too


def columned(cells: list[Cell], comma: bool | None, read_date) -> Columned:
    """The values of the cells by the kind of their title. A title that only says confirmed takes the kind of what stands under it: a date is a date,
    a number a quantity."""
    found = Columned([], [], [], [], [], [], [], [])
    for at, cell in enumerate(cells):
        title = cell.title
        if title is None:
            continue
        number, day = number_of(cell.text, comma), None
        if title.kind in ("date", None):
            for stop in range(at, min(at + 4, len(cells))):                     # "week 47", "16 November 2026"
                part = cells[at:stop + 1]
                if any(one.title != title or one.line != cell.line or one.page != cell.page for one in part):
                    break
                if (day := read_date(" ".join(one.text for one in part).strip(".,;:()"))) is not None:
                    break
            if day is None and _WEEK_TITLE.search(title.text) and re.fullmatch(r"\d{1,2}", cell.text):          # a bare "47" under "Week"
                day = read_date(f"week {cell.text}")
        if day is not None or number is not None:
            found.under.append((day if day is not None else number, title))
        if title.asked:
            continue
        if day is not None:
            found.date.append(Value(day, title))
        elif title.kind == "unit" and number is None:
            found.unit.append(Value(cell.text.strip(".,;:"), title))
        elif number is not None:
            kind = title.kind if title.kind is not None else "quantity"
            if kind in ("quantity", "price", "per", "discount", "amount"):
                getattr(found, kind).append(Value(number, title))
    return found


def confirmed(values: list[Value], price: bool = False) -> tuple[set, bool]:
    """The values that the confirmation confirms, of those under the columns of one kind, and whether two columns give different ones and no title says
    which is confirmed. A confirmed title goes before the others; a net price before any other price, and any price before a gross one."""
    marks = [lambda title: title.confirmed]
    if price:
        marks += [lambda title: title.net, lambda title: not title.gross]
    for mark in marks:
        if any(mark(one.title) for one in values):
            values = [one for one in values if mark(one.title)]
    found = {one.value for one in values}
    return found, len(found) > 1 and len({(one.title.x0, one.title.text) for one in values}) > 1


def solve(found: Columned, basis: Decimal | None) -> set[tuple[Decimal, Decimal]]:
    """The (quantity, net price of one unit) of the row's own numbers whose product is a printed amount, to half a cent: quantity x price / per x
    (1 - discount). `basis` is the number of units a price is for when a title or a column says it; else 1, 10, 100 and 1000 are tried."""
    pers = [basis] if basis else [Decimal(n) for n in (1, 10, 100, 1000)]
    rates = [one.value for one in found.discount if 0 < one.value < 100]
    discounts = [None, *set(rates)]
    if len(rates) == 2:                                     # two discounts, the second on what the first leaves
        discounts.append(100 - (100 - rates[0]) * (100 - rates[1]) / Decimal(100))
    good = set()
    for amount in {one.value for one in found.amount}:
        for quantity in {one.value for one in found.quantity}:
            for price in {one.value for one in found.price}:
                for per in pers:
                    for off in discounts:
                        net = price / per * (1 - (off or 0) / Decimal(100))
                        if amount and abs(quantity * net - amount) <= Decimal("0.0051"):
                            good.add((quantity, net.normalize()))
    return good


# A title of one line whose upper word is of another kind: "Unit" over "price", "Line" over "total".
_OVER = frozenset({("unit", "price"), ("position", "amount"), ("quantity", "unit")})


def _joined(tiers: list[list[Title]]) -> tuple[tuple[Title, ...], ...]:
    """The tiers of a heading; a second line that names no column of its own but adds to the titles above it is joined with them, also when a hyphen
    breaks the title ("Verzend-" over "datum")."""
    if len(tiers) == 1:
        return (tuple(tiers[0]),)
    top, under = list(tiers[0]), tiers[1]
    for title in under:
        at = next((n for n, above in enumerate(top) if title.x0 < above.x1 and above.x0 < title.x1), None)
        if at is None or (title.kind in ("quantity", "price", "date", "amount") and top[at].kind not in (None, "other", title.kind)
                          and (top[at].kind, title.kind) not in _OVER):
            return tuple(tuple(tier) for tier in tiers)
    for title in under:
        at = next(n for n, above in enumerate(top) if title.x0 < above.x1 and above.x0 < title.x1)
        above = top[at]
        text = above.text[:-1] + title.text if above.text.endswith("-") and title.text[:1].islower() else above.text + " " + title.text
        joined = _title([TextWord(text=word, x0=min(above.x0, title.x0), x1=max(above.x1, title.x1)) for word in text.split()])
        top[at] = joined if joined is not None else above
    return (tuple(top),)


# --- values behind their own label ---

_LABEL = re.compile(r"([^\W\d_][^\W\d_./%()-]*\.?(?:\s+[^\W\d_][^\W\d_./%()-]*\.?|\s+(?:1\.?000|100|10)(?=\s*(?:[^\W\d_]+\s*)?:)){0,4})\s*:\s*(?=\S)")
_AMOUNT = r"(?:€|\$|£|EUR|USD|GBP|CHF)?\s*(\d[\d.,']*)\s*(?:€|\$|£|EUR|USD|GBP|CHF)?"
_FIRST = re.compile(_AMOUNT + r"(?![\w/-]*\d)", re.IGNORECASE)
# A price as some systems print it under the line: "Nettoprijs 4,10 EUR 1 ST 102,50", "Klantkorting 18- % 22,50-".
_PRICE_LINE = re.compile(r"^([^\W\d_][^\W\d_.-]*(?:\s+[^\W\d_][^\W\d_.-]*){0,2})\s+" + _AMOUNT + r"(?:\s*(?:/|per)?\s*(1\.?000|100|10|1)\s+[^\W\d_]{1,6})?(?:\s+" + _AMOUNT + r")?$",
                         re.IGNORECASE)
_RATE_LINE = re.compile(r"^([^\W\d_][^\W\d_.-]*(?:\s+[^\W\d_][^\W\d_.-]*){0,2})\s+-?(\d+(?:[.,]\d+)?)\s*-?\s*%(?:\s+-?[\d.,]+-?)?$")


def _named(label: str) -> Title | None:
    """The title that the last words of a label make: "st Ons aantal" ends in a title, what stands before it belongs to the value before."""
    words = _ONE_LINE.sub("", label).split()
    return _title([TextWord(text=word, x0=0.0, x1=0.0) for word in words[-3:]]) if words else None


def price_line(text: str, comma: bool | None) -> list[tuple[str, Value]]:
    """The price, its number of units and the amount, or the rate, of a line that holds nothing but one of them with its name; else nothing."""
    text = " ".join(text.split())
    if (rate := _RATE_LINE.match(text)) is not None and (title := _named(rate[1])) is not None and title.kind == "discount":
        return [("discount", Value(value, title))] if (value := number_of(rate[2], comma)) is not None else []
    if (found := _PRICE_LINE.match(text)) is None or (title := _named(found[1])) is None or title.kind not in ("price", "amount"):
        return []
    title = title._replace(kind="price")
    if title.net or title.gross or found[3]:
        title = title._replace(basis=Decimal(found[3].replace(".", "")) if found[3] else title.basis)
        values = [("price", Value(value, title))] if (value := number_of(found[2], comma)) is not None else []
        if values and found[4] and not title.gross and (amount := number_of(found[4], comma)) is not None:
            values.append(("amount", Value(amount, title._replace(kind="amount"))))
        return values
    return []


def labelled(text: str, comma: bool | None, read_date) -> list[tuple[str, Value]]:
    """The values of a line of labels ("Aantal: 10 Prijs per stuk: € 3,95 Totaal: € 39,50"), each with the title that its label is; those behind an
    asked label ("Uw aantal: 12") too, with that title. A line of prices without a colon is read by price_line."""
    found = price_line(text, comma)
    places = list(_LABEL.finditer(text))
    for at, label in enumerate(places):
        title = _named(label[1])
        if title is None or title.kind not in ("quantity", "price", "amount", "date", None):
            continue
        behind = text[label.end():places[at + 1].start() if at + 1 < len(places) else len(text)].strip()
        day = None
        if title.kind in ("date", None):
            words = behind.split()
            day = next((read for stop in range(min(4, len(words)), 0, -1) if (read := read_date(" ".join(words[:stop]).strip(".,;:()"))) is not None), None)
            if day is not None:
                found.append(("date", Value(day, title)))
        if day is None and title.kind in ("quantity", "price", "amount") and (first := _FIRST.match(behind)) and (number := number_of(first[1], comma)) is not None:
            found.append((title.kind, Value(number, title)))
    return found


def add_labelled(found: Columned, values: list[tuple[str, Value]]) -> None:
    """Puts the values of labelled lines with those of the columns, an asked one only among what stands on the row."""
    for kind, value in values:
        found.under.append((value.value, value.title._replace(kind=kind)))
        if not value.title.asked:
            getattr(found, kind).append(value)
