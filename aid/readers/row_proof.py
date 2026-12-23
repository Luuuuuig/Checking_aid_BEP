"""The proof of the safe mode (the setting safety_mode): for each value of a line of the answer of the check, whether the aid finds it printed on the
line's own row of the confirmation. aid/readers/order_check.py builds a Proof for one answer (check_document with safe=True) and asks it for each
quantity, price, delivery date and unit of a line and for the currency and the delivery terms of the head. It only ever marks a value uncertain.

The principles, which every rule of the mode is held against:
1. What the answer claims is no evidence. A pack size, a number of units a price is for, a discount, a price out of a total and a printed text each
   count only where the confirmation prints them in a place that says what they are: the pack size beside the quantity or the unit, or in a column of
   its own; the number of units of a price in the row beside the price, in a column, in the title of the price or in a sentence about all prices; a
   discount on the row or in a discount column; a price out of a total only when the row prints no price of one unit.
2. What the aid cannot read proves nothing: a printed date, number or unit that it cannot read leaves the value unproven.
3. Two different values of one kind on a row, and no title or word that says which counts, prove neither; of the prices the sum of the row decides.
4. A fault of the mode itself never fails a case and never closes one (Guarded below, and aid/pipeline.py).
5. Sentences are judged by classes of words, not by phrases (aid/readers/row_sentences.py).
6. A reason is true: when the aid does not know, it says that it cannot judge.
It also names the rows of the confirmation that no entry read (Proof.unread, rule S06).

The row of an entry is the text line the answer quotes (the page's own search, else the consecutive lines that together hold a quote the model joined
from two or three rows). Its block is the row, the text lines of the same visual row (the same top, which a text layer gives as separate lines), up to
three lines under it that are no row of another entry and are not parted from the row by a vertical gap clearly larger than the distance between the
lines of the table, and, for a table whose columns run over two pages, the rows of the other pages that carry the entry's item code, or, without
one, its position number. The block under the last row of a page is never longer than the longest block of the other rows. A leading position
number that is the order line's number is blanked, so that it is not taken for a quantity.

A text stands on the block when its words stand there, or when the number or the date the aid reads from it equals one there ("EUR 12.50" for "12,50",
an ISO date for "16-11-2026"). Item codes, dates and percentages are no numbers; a quantity is the number that a unit follows when the row has one;
a price is no whole number that a unit follows. A delivery date may also stand on a line of the head that names a delivery and asks nothing
("Gewenste leverdatum" is what was asked, no promise), when the row itself prints no date.

When the header line of the table or the row names a value that was asked or ordered (gewenst, besteld, oude prijs, requested, ordered, old price) and
the row holds two or more different values of the kind, the value is proven only when it stands under a heading that names the confirmed value
(bevestigd, confirmed, nieuwe): by the place of the words, which the caller gives; else it is "more than one value on the row". A header without
such a word changes nothing.

A price is not proven either when its row (its own text lines, never the block under it) prints a percentage that is no tax and no payment discount
(a percentage with BTW, VAT, MwSt, USt, tax or Skonto before it is none) and the header line of the table or the row names a discount, or prints a
price per 10, 100 or 1000, and the answer names neither. The unit of a line is read from the row: the order's own unit stands when the quantity is
followed by it or when it stands anywhere on the row; another unit that follows the quantity replaces it; "none printed" only when another entry of
the answer prints a unit beside its quantity and this row prints none. A document without a text layer proves nothing; its values are left as
the answer gives them, since the pipeline gives that case one point of its own (rule S05), which holds it, so that only a real difference adds a point.

What it cannot tell. The place of a heading needs the words of the text layer with their places; a heading drawn as one string is no place. A tax
rate (21, 9, 19, 7, 6 or 0 percent) under a header that names both a discount and a tax is taken as tax. A date of two or more words in a column of
a table with an asked column is "more than one value" even when it is right. A column that is not headed by a word for the confirmed value but is
the confirmed one, in a table that also has an asked column, is "more than one value".
"""
import re
import unicodedata
from datetime import date
from decimal import Decimal
from statistics import median

from pydantic import BaseModel

from aid.readers.order_check import (_CODE_TOKEN, _NO_SPACE_NUM, CheckLine, CheckValue, Unproven, _decimal, _entry_number, _find_po_line, _fits, _percent,
                                     _printed,
                                     _stands_in)
from aid.readers.pdf_text import TextLine, TextWord, _squash
from aid.readers.row_columns import _WEEK_TITLE, Columned, Columns, add_labelled, columned, confirmed, labelled, price_line, solve
from aid.readers.row_sentences import (Known, a_charge, a_term, about_the_order, changes_the_line, extra_with_amount, judge, named_lines, quoted,
                                       sentences)
from aid.schema import _MONTHS, _SPACES, DocLine, DocValue, SourceRef, normalize_currency, normalize_date, normalize_number, normalize_unit

_DATE_LIKE = re.compile(r"\d{1,4}[-./]\d{1,2}[-./]\d{1,4}|(?<![\d.,])\d{1,2}-\d{4}(?![\d.,])")
_EXTRA_UNITS = frozenset({"box", "boxes", "doos", "dozen", "pallet", "pak", "set", "rol", "roll", "ctn", "carton", "uur", "uren", "hrs", "hours", "stuks"})
_DELIVERY_WORDS = re.compile(r"(?i)lever|deliver|liefer|termin|bezorg|afleve|verzend|ship|dispatch|ready|\bwk\b|week|\bkw\b|\beta\b")
_HEAD_DELIVERY = re.compile(r"(?i)(?<![^\W_])(?:leverdatum|levertijd|levering|leverweek|afleverdatum|verzenddatum|liefertermin|lieferdatum|lieferung|"
                            r"lieferwoche|verzending|versand|(?:shipment|d[ei]spatch)(?:\s+date)?|delivery(?!\s+(?:terms|address|conditions))(?:\s+date)?|ship(?:ping)?\s+date|eta)(?![^\W_])")
_OTHER_LABEL = re.compile(r"(?i)(?:datum|date)(?![^\W_])")
_OWN_DATE = re.compile(r"(?i)^\s*(?:(?:order|document|druk|print)\s*-?\s*)?(?:datum|date)\b")
_DISCOUNT_WORDS = re.compile(r"(?i)\b(rabatt|korting|discount|remise)\b")
_TAX_WORDS = re.compile(r"(?i)\b(btw|vat|mwst|ust|tax)\b")
_TAX_LEFT = re.compile(r"(?i)(btw|vat|mwst|ust\.?|tax|skonto|korting bij betaling|cash discount)\W*$")
_TAX_RATES = frozenset({Decimal(n) for n in (0, 6, 7, 9, 19, 21)})
_PER_PRINTED = re.compile(r"(?i)(?:/|\bper\b|\bpro\b)\s*(?:10|100|1000)\b")
_PERCENT = re.compile(r"(?<![\d.,])\d+(?:[.,]\d+)?\s*%")
_ASKED = re.compile(r"(?i)\b(gewenst\w*|gevraagd\w*|aangevraagd\w*|besteld\w*|wunschtermin|(?:uw|your|ihr\w*)\s+(?:\w+\s+)?(?:leverdatum|levertijd|leverweek|delivery\s+date|liefertermin|lieferdatum)|oude\s+prijs|gew[üu]nscht\w*|wunsch\w*|bestellt\w*|alter\s+preis|"
                    r"requested|ordered|old\s+price)\b")
_ASKED_WORD = re.compile(r"(?i)^(gewenst\w*|gevraagd\w*|besteld\w*|oude|oud|gew[üu]nscht\w*|wunsch\w*|bestellt\w*|alter|alte|requested|ordered|old|asked)\W*$")
_CONFIRMED_WORD = re.compile(r"(?i)^(bevestigd\w*|best[äa]tigt\w*|confirmed|leveren|geliefert|shipped|nieuwe|nieuw|neue|neuer|neu|new|bevestiging)\W*$")
_KNOWN_UNITS = frozenset({"pc", "m", "kg", "l"})
# The unit codes of an electronic order (UN/ECE): pieces, metres, kilograms, litres.
_UNIT_CODES = {"h87": "pc", "c62": "pc", "pce": "pc", "mtr": "m", "kgm": "kg", "ltr": "l"}
# Words for a packing: right behind a quantity, in the column of units or in the title of the quantity they make it another unit than the order's.
_PACKING = (r"(?:box(?:es)?|doos|dozen|doosjes?|karton(?:s|nen)?|cartons?|ctns?|pallets?|rol(?:len|le)?|rolls?|sets?|satz|s[äa]tze|paar|pairs?|bundels?|"
            r"bund|bundles?|zak(?:ken)?|bags?|pak(?:ken|jes?)?|packs?|packung(?:en)?|pakket(?:ten)?|paket[e]?|ve|vpe|colli|kratt?(?:en)?|emmers?|blik(?:ken)?|"
            r"bus(?:sen)?|vaten|vat|haspels?|reels?|coils?|packages?|verpakking(?:en)?|gebinde)")
_PIECE = r"(?:stuks?|st|stk|st[üu]ck|pcs|pc|pieces|ea|x)"
_PACK_PRINTED = tuple(re.compile(r"(?i)" + one) for one in (                   # where a pack size stands: the number is group 1
    r"(?<![^\W\d_])" + _PACKING + r"\b\W{0,2}(?:(?:[àa]|x|of|van|zu|mit|met|[àa]\s+je|zu\s+je|with|@|=|:)\s*)(\d+)(?![.,]?\d)",
    r"(?<![^\W\d_])(?:ve|vpe|verpakkingseenheid|inhoud|pack\s*size)\b\W{0,3}(\d+)(?![.,]?\d)",
    r"(?<![\w.,])(\d+)\s*" + _PIECE + r"?\s*(?:/|\bper\b|\bje\b|\bpro\b|\bin\s+(?:een|one|a|einem|einer)\b|\bp/)\s*" + _PACKING + r"(?![^\W\d_])",
    r"(?<![^\W\d_])" + _PACKING + r"\b[^\d\n]{0,12}?(?<![\d.,])(\d+)\s*" + _PIECE + r"(?![^\W\d_])",
    r"(?:verpakt|verpackt|packed|geleverd|supplied)\b[^\d\n]{0,20}?(?:per|je|pro|zu|of|in)\s*(\d+)(?![.,]?\d)",
))
_BEHIND_QUANTITY = r"\s*(?:" + _PACKING + r"\s*)?(?:x|×|[àa])\s*(\d+)(?![.,]?\d)"
_PACK_TITLE = re.compile(r"(?i)\b(?:vpe|ve|verpakk\w*|inhoud|pack\w*|per\s+(?:doos|box|pak|karton|carton|rol|bundel|zak|bag|verp\w*)|st(?:uks)?\s*/\s*\w+|pcs\s*/\s*\w+)\b")
_ALL_PACKED = re.compile(r"(?i)(?<!\w)(?:aantal(?:len)?|hoeveelhe(?:id|den)|quantit(?:y|ies)|mengen?|menge)(?!\w)\W+(?:\w+\W+){0,4}?"
                         r"(?:in|zijn|are|is|sind|je|per|as)\W+" + _PACKING + r"(?![^\W\d_])")
# The number of units a price is for, printed beside it or said of all prices.
_BASIS_PRINTED = re.compile(r"(?i)(?:/|\bper\b|\bpro\b|\bje\b|\bp\s*/)\s*(1\.000|1,000|1000|100|10)(?!\d|[.,]\d)(?!\s*(?:mm|cm)\b)|(‰)")
_PRICED = re.compile(r"(?i)(?:€|\$|£|(?<!\w)(?:eur|usd|gbp|chf)(?!\w))\s*\d[\d.,]*")       # an amount of money behind its currency
_ALL_PRICES = re.compile(r"(?i)\b(?:prijzen|alle\s+prijzen|preise|alle\s+preise|prices|all\s+prices|prijs\s*:|preis\s*:|price\s*:)")
_DATE_SAID = re.compile(r"(?i)(?<![\w.,/-])(?:\d{1,2}[-./]\d{1,2}[-./](?:\d{4}|\d\d)|\d{4}-\d\d-\d\d|"
                        r"\d{1,2}[\s-]+(?:jan|feb|maa?rt|m[äa]r|apr|mei|mai|may|jun|jul|aug|sep|okt|oct|nov|dec|dez)[^\W\d_]*\.?(?:[\s-]+(?:\d{4}|\d\d))?|"
                        r"\d{1,2}\.\d{1,2}\.)(?![\w/-])|(?<!\w)(?:week|wk|kw|cw)\.?\s*-?\s*\d{1,2}(?:\s*[/-]\s*\d{4})?(?!\w|[.,]\d)|(?<![\w.,])\d{1,2}\.\s*kw(?!\w)")
# The words or the arrow that say which of two dates counts: the one behind.
_NOW_DATE = re.compile(r"(?i)->|→|=>|»|(?<!\w)(?:nu|now|jetzt|neu|nieuwe?\s+(?:datum|leverdatum)|new\s+date|wordt)(?!\w)")
_TOTAL_LINE = re.compile(r"(?i)^\W*(?:untaxed\s+(?:amount|total)|(?:goods|merchandise|goederen|waren)\s*-?\s*(?:total|totaal|value|waarde|wert)|netto\s*(?:bedrag|waarde)|nettowaarde|orderbedrag|orderwaarde|totale|auftragswert|rechnungsbetrag|net\s+(?:value|amount)|sub\s*-?\s*totaal|subtotaal|subtotal|zwischensumme|totaal|total|totaalbedrag|gesamt\w*|summe|grand\s+total|endbetrag|"
                         r"btw|vat|mwst|ust|zzgl|te\s+betalen)\b")                             # a line of totals belongs to no row
_PIECES = re.compile(r"(?i)(?<![\w.,])\d+\s*(?:stuks?|st|pcs|pieces|stk|stück)(?![\w])|\b(?:schema|schedule|lieferplan)\b")
_NUMBERED = re.compile(r"(?i)\b(?:line|regel|pos(?:ition|itie)?|item|lijn)\.?\s*\d{1,4}\b")        # "Line 1" of a sentence
_WEIGHT = re.compile(r"(?i)(?<!\w)(?:netto\s*|net\s+|gross\s+|bruto\s*)?(?:gewicht|weight)\s*:?\s*[\d.,]+\s*(?:kg|g|lbs?)\b")      # a property of the article
_CURRENCIES_ON_PAGE = {"EUR": re.compile(r"\beur\b|\beuros?\b|\u20ac"), "USD": re.compile(r"\busd\b|\$"), "GBP": re.compile(r"\bgbp\b|\u00a3")}
# A date that says when the order was placed, which is no date of a delivery.
_ORDERED_ON = re.compile(r"(?i)(?:(?<!\w)(?:order|bestelling|opdracht|bestellung|auftrag|inkooporder)(?:\W+[\w./-]*\d{4,})?\W+(?:van|dated|of|vom)|d\.d\.)"
                         r"\s+(?:\d{1,2}[-./]\d{1,2}[-./]\d{2,4}|\d{1,2}\.?\s+[^\W\d_]{3,}(?:\s+\d{4})?)")
COLUMN_REACH = 45.0                              # points between the middle of a value and the middle of the heading above it


# What a method of the proof gives when it fails: the value it was asked about as it came (its place among the arguments), or nothing.
_AS_IT_CAME = {"quantity": 3, "price": 3, "delivery": 3, "unit": 2, "head": 1, "mark": 0}


def guarded(faults: list[str], on_page, check, comma: bool | None, words: dict | None) -> "Guarded | None":
    """A Proof of which no method can stop the check: a fault is noted in `faults` and the value it was asked about stays as it came, since a fault
    holds the whole case by itself (rule S05, aid/pipeline.py). None, with the fault noted, when the proof cannot be made at all."""
    try:
        return Guarded(Proof(on_page, check, comma, words), faults, on_page)
    except Exception as error:
        faults.append(f"proof: {type(error).__name__}: {error}")
        return None


class Guarded:
    def __init__(self, proof: "Proof", faults: list[str], on_page):
        self._proof, self._faults, self._on_page = proof, faults, on_page

    def __getattr__(self, name):
        found = getattr(self._proof, name)
        if not callable(found):
            return found

        def call(*args, **kwargs):
            try:
                return found(*args, **kwargs)
            except Exception as error:
                self._faults.append(f"{name}: {type(error).__name__}: {error}")
                if name in _AS_IT_CAME:
                    return args[_AS_IT_CAME[name]]
                return {"source": lambda: self._on_page.row(args[0]), "quoted": lambda: True, "unread": list, "changed": list}.get(name, lambda: None)()
        return call


class Held(BaseModel):
    """What the proof looks at for one entry: the text lines of its row, of its block and of its companion rows, `text` of all of them and `own` of the row
    alone (its own lines and those of the same visual row), the leading position number blanked."""
    lines: list[TextLine]
    own_lines: list[TextLine]
    text: str
    own: str


class Proof:
    """The proof of the safe mode for one answer (see the module docstring). It collects the values it marks uncertain (`unproven`) and the lines of the
    answer that the page does not hold (`fabricated`)."""

    def __init__(self, on_page, check, comma: bool | None, words: dict | None = None):
        self.page, self.comma, self.check = on_page, comma, check
        self.words: dict[tuple[int, int], list[TextWord]] = words or {}
        self.unproven: list[Unproven] = []
        on_page, check, words = _joined_thousands(on_page, check, words or {})
        self.page, self.check, self.words = on_page, check, words
        self._said: object = None                      # what the page itself says for the value being proven, when a column or the sum gives it
        self.fabricated: list[str] = []
        self.keys: set[tuple[int, int]] = set()
        self._rows: dict[int, SourceRef | None] = {}
        self._more: dict[int, list[TextLine]] = {}
        self._beside: bool | None = None
        self._shapes = {_shape(entry.item_code.strip()) for entry in check.lines if entry.item_code and entry.item_code.strip()}
        for entry in check.lines:
            if entry.status != "missing" and (found := self.source(entry)) is not None:
                self.keys.add((found.page, found.line))
                self.keys.update((one.page, one.line) for one in self._more.get(id(entry), []))
        self.outside = [one for one in on_page.text if (one.page, one.line) not in self.keys]
        self._tail = {(found.page, found.line): {(one.page, one.line) for one in self._more.get(id(entry), [])}          # the lines of a joined quote
                      for entry in check.lines if entry.status != "missing" and (found := self.source(entry)) is not None}
        self._pages = {number: [one for one in on_page.text if one.page == number] for number in on_page.pages}
        self._first = {number: next((n for n, one in enumerate(rows) if (one.page, one.line) in self.keys), None) for number, rows in self._pages.items()}
        self._pitch = {number: _pitch(rows) for number, rows in self._pages.items()}
        self._groups = self._group_dates()
        self._heads = self._row_heads()
        self._cap = self._caps()
        self.above = [one for number, rows in self._pages.items() if self._first[number] for one in rows[:self._first[number]]]  # above a first row
        self.columns = Columns(on_page.text, self.words)
        self._refuse_rows()

    # --- the row and its block ---

    def source(self, entry: CheckLine) -> SourceRef | None:
        """The row of an entry: the line the page's own search finds; else, for a quote the model joined from two or three rows, the first of the
        consecutive lines that together hold it: of the shortest such groups, the one that starts with the quote's first words."""
        if id(entry) in self._rows:
            return self._rows[id(entry)]
        found = self.page.source(entry.confirmation_text, entry.page)
        if found is None and self.page.text and entry.confirmation_text and (wanted := _squash(entry.confirmation_text)):
            start = _squash(" ".join(entry.confirmation_text.split()[:2]))
            pages = ([entry.page] if entry.page in self.page.pages else []) + [n for n in sorted(self.page.pages) if n != entry.page]
            for count in (2, 3):
                groups = []
                for number in pages:
                    rows = [one for one in self.page.text if one.page == number]
                    groups += [rows[at:at + count] for at in range(len(rows) - count + 1)
                               if wanted in _squash(" ".join(one.text for one in rows[at:at + count]))]
                if groups:
                    group = next((one for one in groups if start in _squash(one[0].text)), groups[0])
                    found = SourceRef(page=group[0].page, line=group[0].line, text=group[0].text)
                    self._more[id(entry)] = group[1:]
                    break
        found = found or self.page.row(entry)                 # else the one line that prints most of the entry's values
        self._rows[id(entry)] = found
        return found

    def quoted(self, entry: CheckLine) -> bool:
        """Whether the quoted text of an entry stands on the page, over one line or joined from several: a row found by values alone is no quote."""
        self.source(entry)
        return id(entry) in self._more or self.page.source(entry.confirmation_text, entry.page) is not None

    def _borrowed(self, entry: CheckLine, source: SourceRef) -> bool:
        """Whether a row that was found by the entry's values alone is that of another line: the page prints the entry's item code, and neither the row
        nor its block holds it."""
        code = (entry.item_code or "").strip()
        if not code or not _stands_in(code, self.page.words) or self.page.source(entry.confirmation_text, entry.page) is not None:
            return False
        if id(entry) in self._more:
            return False
        base = next((one for one in self._pages[source.page] if one.line == source.line), None)
        own, below = self._around(entry, base)
        return not _stands_in(code, " ".join(one.text for one in own + below))

    def _refuse_rows(self) -> None:
        """Takes the row from an entry that borrowed it from another line, and from entries of different order lines on one row that does not print the
        sum of their quantities."""
        self._shared: set[tuple[int, int]] = set()
        entries = [entry for entry in self.check.lines if entry.status != "missing"]
        refused = [entry for entry in entries if (found := self.source(entry)) is not None and self._borrowed(entry, found)]
        shared: dict[tuple[int, int], list[CheckLine]] = {}
        for entry in entries:
            if entry.status == "confirmed" and entry not in refused and (found := self.source(entry)) is not None:
                shared.setdefault((found.page, found.line), []).append(entry)
        for (page, line), held in shared.items():
            if len({(entry.po_line or "").strip() for entry in held}) < 2:
                continue
            codes = {(entry.item_code or "").strip() for entry in held}
            text = " ".join(one.text for one in self._pages[page] if one.line == line)
            if len(codes) > 1 and all(code and _stands_in(code, text) for code in codes):
                continue                                 # a row that names the codes of both lines, such as a set, is the row of both
            amounts = [_entry_number(entry.quantity, self.comma) for entry in held]
            if None in amounts or not {sum(amounts)} & self._readings_of(text):
                refused += held
                self._shared.add((page, line))           # the row is read, by entries it does not belong to
        for entry in refused:
            self._rows[id(entry)] = None
            self._more.pop(id(entry), None)

    def _readings_of(self, text: str) -> set[Decimal]:
        """The numbers that a text prints."""
        return {found for one in _NO_SPACE_NUM.finditer(text.translate(_SPACES))
                if (found := _decimal(normalize_number(one.group(), self.comma))) is not None}

    def _group_dates(self) -> dict[tuple[int, int], TextLine]:
        """For the rows of a table that is grouped by delivery time, the line above their group that holds nothing but that time ("Levering week 47:").
        Only where such a line stands right above the first row of the page and none follows the last one: else the line belongs to the row above it."""
        found = {}
        for number, rows in self._pages.items():
            keyed = [n for n, one in enumerate(rows) if (one.page, one.line) in self.keys]
            heads = [n for n, one in enumerate(rows) if (one.page, one.line) not in self.keys and _only_a_date(one.text)]
            if keyed and keyed[0] - 1 in heads and heads[-1] < keyed[-1]:
                for n in keyed:
                    found[(number, rows[n].line)] = rows[max(head for head in heads if head < n)]
        return found

    def _row_heads(self) -> dict[tuple[int, int], list[TextLine]]:
        """For a row that is quoted without its item code, the lines above it from the one that names the article: "1. Artikel 30.44.1188", its description
        and "30 Stk x 2,35 EUR = 70,50 EUR" are one row. At most six lines, none of them the row of an entry or a line of totals."""
        found = {}
        for entry in self.check.lines:
            code, source = (entry.item_code or "").strip(), self.source(entry) if entry.status != "missing" else None
            rows = self._pages.get(source.page, []) if source is not None else []
            at = next((n for n, one in enumerate(rows) if one.line == source.line), None) if source is not None else None
            if at is None or not code or _stands_in(code, rows[at].text):
                continue
            above = []
            for one in reversed(rows[max(0, at - 6):at]):
                if (one.page, one.line) in self.keys or _TOTAL_LINE.match(one.text):
                    break
                above.insert(0, one)
                if _stands_in(code, one.text):
                    before = rows[at - len(above) - 1] if at > len(above) else None       # the description on the line above the code
                    if before is not None and (before.page, before.line) not in self.keys and any(_stands_in(one, before.text) for one in [
                            (entry.description or "").strip()] if one):
                        above.insert(0, before)
                    found[(source.page, source.line)] = above
                    break
        return found

    def _below(self, base: TextLine) -> list[TextLine]:
        """The lines under a row that belong to it: none past the row of another entry, none past a row that no entry read, none past a line of totals or
        the line above a group of rows (_group_dates), none past a vertical gap clearly larger than the distance between the lines of the table (1.6
        times)."""
        groups = {(one.page, one.line) for one in self._groups.values()}
        groups |= {(one.page, one.line) for key, above in self._heads.items() if key != (base.page, base.line) for one in above}
        rows = self._pages[base.page]
        found, before = [], base
        priced = self._prices_itself(base)
        for one in rows[rows.index(base) + 1:]:
            if ((one.page, one.line) in self.keys and (one.page, one.line) not in self._tail.get((base.page, base.line), ()) or one.top - before.top > 1.6 * self._pitch[base.page] or _TOTAL_LINE.match(one.text)
                    or (one.page, one.line) in groups or self._another_row(one, base) or priced and self._prices_itself(one)):
                break
            priced = priced or self._prices_itself(one)
            found.append(one)
            before = one
        return found

    def _prices_itself(self, line: TextLine) -> bool:
        """Whether a line gives a quantity and a price or an amount behind their labels: a second one in a block is the row of another article."""
        kinds = {kind for kind, value in labelled(" ".join(line.text.translate(_SPACES).split()), self.comma, lambda text: None) if not value.title.asked}
        return "quantity" in kinds and bool(kinds & {"price", "amount"})

    def _another_row(self, line: TextLine, base: TextLine) -> bool:
        """Whether a line under a row is a row itself: it names another item code of the form of the entries' codes, and two of a quantity with a unit,
        a price and a date."""
        codes = {one for one in _CODE_TOKEN.findall(line.text) if _shape(one) in self._shapes and not _stands_in(one, base.text)}
        codes = {one for one in codes if not any(_stands_in(one, (entry.description or "")) for entry in self.check.lines)}
        if not codes:
            return False
        found = self._kinds(line.text, set(), None)
        return sum(1 for kind in ("quantity", "price", "date") if found[kind]) >= 2

    def _caps(self) -> dict[tuple[int, int], int]:
        """The length that the block under the last row of each page may have: that of the longest block under another row; none for a document with one
        row only, whose block the gap rule alone ends."""
        keyed = [one for rows in self._pages.values() for one in rows if (one.page, one.line) in self.keys]
        caps = {}
        for number, rows in self._pages.items():
            last = [one for one in rows if (one.page, one.line) in self.keys][-1:]
            others = [len(self._below(one)) for one in keyed if last and one is not last[0]]
            if last and others:
                caps[(last[0].page, last[0].line)] = max(others)
        return caps

    def _around(self, entry: CheckLine, base: TextLine) -> tuple[list[TextLine], list[TextLine]]:
        """The lines of the row of an entry (its quoted lines and those of the same visual row) and the lines of the block under it."""
        rows = self._pages[base.page]
        own = [base, *self._more.get(id(entry), [])]
        own += [one for one in rows if one not in own and (one.page, one.line) not in self.keys and abs(one.top - base.top) <= 3]
        below = [one for one in self._below(base) if one not in own]
        if (cap := self._cap.get((base.page, base.line))) is not None:
            while cap < len(below) and labelled(" ".join(below[cap].text.translate(_SPACES).split()), self.comma, lambda text: _read_date(text, None)):
                cap += 1                                  # "Confirmed quantity: 8 PC on 07.12.2026" under the last row is no footer
            below = below[:cap]
        return own, below

    def held(self, entry: CheckLine, source: SourceRef | None) -> Held | None:
        """The row of the entry with its block and its companion rows (see the module docstring). None without a row."""
        if source is None or not self.page.text:
            return None
        rows = self._pages.get(source.page, [])
        base = next((one for one in rows if one.line == source.line), None)
        if base is None:
            return None
        own, below = self._around(entry, base)
        first = base.text.split()
        lead = first[0] if first and first[0].isdigit() else None
        lines = own + below
        other = [one for one in self.page.text if one.page != source.page and (one.page, one.line) not in self.keys]
        companions = [one for one in other if entry.item_code and entry.item_code.strip() and _stands_in(entry.item_code, one.text)]
        if not companions and lead is not None:      # no code on the other page: the position number joins the rows
            companions = [one for one in other if one.text.split()[:1] == [lead] and len(one.text.split()) >= 2]
        lines += companions
        blanked = base
        if entry.po_line and len(first) >= 3 and first[0] == entry.po_line.strip() and not (
                _unit(first[1]) in _KNOWN_UNITS and _CODE_TOKEN.search(" ".join(first[1:3])) is None):      # "2 Stk x 56,80 EUR" begins with its quantity
            blanked = base.model_copy(update={"text": " ".join(first[1:])})
        swap = lambda group: [blanked if one is base else one for one in group]       # noqa: E731
        return Held(lines=swap(lines), own_lines=swap(own), text=" ".join(one.text for one in swap(lines)), own=" ".join(one.text for one in swap(own)))

    def header(self, source: SourceRef | None) -> list[TextLine]:
        """The lines of the header of the table: those of the heading that the columns are read from, else up to two lines above the first row of the page
        of `source`; for a page whose first line is a row, those above the first row of the document."""
        if source is None:
            return []
        if (heading := self.columns.heading(source.page, source.line)) is not None:
            return [one for one in self._pages[heading.page] if one.line in heading.lines]
        for number in (source.page, *sorted(self._pages)):
            at = self._first.get(number)
            if at:
                return self._pages[number][max(0, at - 2):at]
        return []

    # --- the sentences that change a line (rule S08) ---

    def changed(self, entries: list[tuple[str, CheckLine, DocLine, SourceRef | None]], terms: set[int], of_document: str | None) -> list[dict]:
        """The lines that a sentence of the confirmation says are not as ordered, or may say so, each as {"line": the document line, "sentence",
        "sure"}; `sure` when the sentence says it, False when the aid cannot judge it (aid/readers/row_sentences.py, judge). `entries` are (document
        line, entry, order line, row) of the lines the answer confirms. A sentence counts when it stands on the row or in the block under it, outside
        the description; elsewhere on the page when it also says that it is about the order, about all lines, a line by its number or an item code of
        the order, and is no term; an extra on the price with an amount under the table counts for every line. `terms` are the pages of general terms."""
        if not self.page.text:
            return []
        day = _day(of_document)
        headings = {(heading.page, line) for heading in self.columns.headings for line in heading.lines}
        found: dict[str, tuple[str, bool]] = {}
        # A sentence right above the table may be taken for a line of its titles ("Uw order is geannuleerd."): it is judged all the same.
        covered: set[tuple[int, int]] = headings - {(one.page, one.line) for one in self.page.text if about_the_order(one.text.translate(_SPACES))}
        leads: dict[str, list[str]] = {}
        codes: dict[str, list[str]] = {}
        known: dict[str, Known] = {}
        named_per: list[bool] = []

        def say(doc_id: str, sentence: str, sure: bool) -> None:
            if doc_id not in found or sure and not found[doc_id][1]:
                found[doc_id] = (sentence, sure)

        for doc_id, entry, ordered, source in entries:
            known[doc_id] = self._known(entry, ordered, of_document)
            for code in (entry.item_code, ordered.item_code.value):
                if code and code.strip():
                    codes.setdefault(_squash(code), []).append(doc_id)
            rows = self._pages.get(source.page, []) if source is not None else []
            base = next((one for one in rows if one.line == source.line), None) if source is not None else None
            if base is None:
                continue
            own = self._around(entry, base)[0]
            block = self._heads.get((base.page, base.line), []) + own + [one for one in self._below(base) if one not in own]
            last_row = all((one.page, one.line) not in self.keys for one in rows[rows.index(base) + 1:])
            covered.update((one.page, one.line) for one in block)
            for number in {(entry.po_line or "").strip(), *base.text.split()[:1]}:
                leads.setdefault(number.rstrip("."), []).append(doc_id)
            read = self._columned(entry, ordered, self.held(entry, source))
            names_per = bool((entry.printed_price_per or "").strip() or self._basis(read))
            named_per.append(names_per)
            texts = []
            for one in block:
                if (one.page, one.line) in headings:
                    continue
                text = " ".join(one.text.translate(_SPACES).split())
                if price_line(text, self.comma) or one not in own and last_row and not re.search(r"[^\W\d_]{2}", text.replace("EUR", "")):
                    continue                              # "Nettoprijs 4,10 EUR 1 ST 102,50"; a bare total under the last row
                if (told := self._said_to_count(text, day, entry.delivery_date.value)) is not None and _same_time(told, entry.delivery_date.value or ""):
                    text = _OLD_NEW.sub(" ", _DATE_SAID.sub(" ", text))       # "bisher 16.11. - neu 23.11.": the date that counts is the answer's
                if one is base or one in own:             # the row itself: its cells are values, only its words are a sentence
                    text = " ".join(word for word in _DATE_LIKE.sub(" ", _CODE_TOKEN.sub(" ", text)).split() if not re.search(r"\d|^\W+$", word))
                for wanted in self._descriptions(entry, ordered):
                    text = re.sub(r"\s+".join(re.escape(word) for word in wanted.split()), " ", text, flags=re.IGNORECASE)
                texts.append((one, " ".join(text.split())))
            for at, (one, text) in enumerate(texts):
                two = f"{text} {texts[at + 1][1]}" if at + 1 < len(texts) else text
                for sentence in sentences(text):
                    if (verdict := judge(sentence, known[doc_id], names_per)) is not None:
                        say(doc_id, sentence, verdict == "says")
                if one not in own and self._other_date(entry, one, text, day):
                    say(doc_id, text, False)
                if changes_the_line(two, names_per) and not changes_the_line(text, names_per) and not changes_the_line(texts[at + 1][1], names_per):
                    say(doc_id, quoted(two, names_per), True)
        everything = Known(frozenset().union(*(one.numbers for one in known.values())), frozenset().union(*(one.quantities for one in known.values())),
                           frozenset().union(*(one.dates for one in known.values())), self.comma, lambda text: _proof_date(text, day))
        covered |= {(one.page, one.line) for one in self._groups.values()}
        for one in self.page.text:
            key = (one.page, one.line)
            if key in covered or key in self.keys or one.page in terms:
                continue
            for sentence in sentences(" ".join(one.text.translate(_SPACES).split())):
                numbers = named_lines(sentence)
                named = [doc_id for number in numbers for doc_id in leads.get(number, [])]
                named += [doc_id for word in _CODE_TOKEN.findall(sentence) for doc_id in codes.get(_squash(word), [])]
                if not named and not numbers and about_the_order(sentence):
                    named = [doc_id for doc_id, *_ in entries]
                if named and not a_term(sentence) and (verdict := judge(_ORDERED_ON.sub(" ", sentence), everything, any(named_per))) is not None:
                    for doc_id in named:
                        say(doc_id, sentence, verdict == "says")
                elif not numbers and (extra_with_amount(sentence) and not a_term(sentence) or a_charge(sentence)):
                    for doc_id, *_ in entries:
                        say(doc_id, sentence, True)
        return [{"line": doc_id, "sentence": found[doc_id][0], "sure": found[doc_id][1]} for doc_id, *_ in entries if doc_id in found]

    def _known(self, entry: CheckLine, ordered: DocLine, of_document: str | None) -> Known:
        """The values of a line that a sentence may repeat: those of the answer, as given and as printed, and the date of the document."""
        day = _day(of_document)
        numbers, quantities = set(), set()
        for given in (entry.quantity, entry.unit_price, entry.line_total):
            read = self._readings(given.printed or "") | ({_decimal(given.value)} - {None} if given.value else set())
            numbers |= read
        quantities |= self._readings(entry.quantity.printed or "") | ({_decimal(entry.quantity.value)} - {None} if entry.quantity.value else set())
        if (rate := _percent(entry.discount_pct, self.comma)) is not None:
            numbers.add(abs(rate))
        printed = (entry.delivery_date.printed or "").strip()
        dates = {entry.delivery_date.value, of_document, _proof_date(printed, day, entry.delivery_date.value),
                 *(_proof_date(window, day) for window in _windows(printed))} - {None}
        return Known(frozenset(numbers), frozenset(quantities), frozenset(dates), self.comma, lambda text: _proof_date(text, day))

    def _first_row(self, page: int) -> int:
        """The number of the first line of a row on the page; beyond every line for a page without one."""
        return min((line for number, line in self.keys if number == page), default=10 ** 9)

    def _other_date(self, entry: CheckLine, line: TextLine, text: str, of_document: date | None) -> bool:
        """Whether a sentence under a row gives a second delivery date: a date that is not the entry's, in a sentence that names a delivery or a
        number of pieces and no date of the order."""
        if any(cell.title is not None for cell in self.columns.cells([line])) or _ASKED_WORD.search(text):
            return False
        wanted = {_read_date(window, of_document) for window in _windows(entry.delivery_date.printed or "")}
        dates = {_read_date(window, of_document) for window in _windows(text)} - {None, of_document}
        return bool(dates - wanted) and bool(dates & wanted or _DELIVERY_WORDS.search(text) or _PIECES.search(text))

    # --- the rows nobody read (rule S06) ---

    def unread(self, ordered: list[DocLine], terms: set[int], of_document: str | None) -> list[dict]:
        """The lines of the confirmation that look like a row and that no entry read, each as {"text", "missing"}; `missing` when its item code is that
        of an order line the answer calls missing. `terms` are the pages of general terms, `of_document` the date of the document. Read are the row of
        an entry, the lines of a joined quote, those of the same visual row and the block under it (and, over two pages, a row without a code whose
        position number a row of another page has). A line looks like a row when it holds three of the four kinds item code, quantity with a unit, price
        and date, counting only kinds that the rows read hold too. It does not count on a page of terms, or when an entry of the same item code was read
        and its values all agree with that entry's or with the order's line (a repeated overview, "your order" above "our confirmation").

        What it cannot see: a row in a table whose rows print fewer than three of the kinds; a row that prints fewer itself (freight without a code and
        a date); a row in the block under another row (tight under the only row of a table); a sentence that names no unit; a row that repeats another
        row of its code with that row's values."""
        if not self.page.text:
            return []
        of_order = {line.line_id: line for line in ordered}
        codes = {line.item_code.value for line in ordered if line.item_code.value}
        codes |= {entry.item_code.strip() for entry in self.check.lines if entry.item_code and entry.item_code.strip()}
        when = date.fromisoformat(of_document) if of_document else None
        entries, missing, read, bases, held_kinds = [], set(), set(self._shared), [], set()
        for entry in self.check.lines:
            of_line = _find_po_line(entry.po_line, of_order)
            code = (entry.item_code or "").strip() or (of_line.item_code.value if of_line is not None else None)
            if entry.status == "missing":
                missing.update({_squash(of_line.item_code.value)} if of_line is not None and of_line.item_code.value else ())
                continue
            source = self.source(entry)
            base = next((one for one in self._pages.get(source.page, []) if one.line == source.line), None) if source is not None else None
            if base is None:
                continue
            own, below = self._around(entry, base)
            entries.append((entry, _squash(code or "")))
            bases += own
            read.update((one.page, one.line) for one in own + below)
            held_kinds.update(kind for kind, found in self._kinds(" ".join(one.text for one in own + below), codes, when).items() if found)
        rows = []
        for line in self.page.text:
            if (line.page, line.line) in read or line.page in terms:
                continue
            found = self._kinds(line.text, codes, when)
            if sum(1 for kind, values in found.items() if values and kind in held_kinds) < 3 and not self._prices_itself(line):
                continue
            first = line.text.split()[:1]
            if not found["code"] and first and first[0].isdigit() and any(one.page != line.page and one.text.split()[:1] == first for one in bases):
                continue                                 # the other half of a row of a table over two pages
            of_line_codes = {_squash(code) for code in found["code"]}
            same = [entry for entry, code in entries if code and code in of_line_codes]
            values = [self._of_entry(entry, when) for entry in same]
            values += [self._of_order(one, when) for one in ordered if same and _squash(one.item_code.value or "") in of_line_codes]
            if any(_agrees(found, one) for one in values):
                continue
            rows.append({"text": line.text, "missing": bool(of_line_codes & missing)})
        return rows + self._unread_blocks([one for one in self.page.text if (one.page, one.line) not in read and one.page not in terms],
                                          codes, held_kinds, missing, when, {one["text"] for one in rows})

    def _unread_blocks(self, lines: list[TextLine], codes: set[str], held_kinds: set[str], missing: set[str], of_document: date | None,
                       seen: set[str]) -> list[dict]:
        """The blocks of lines that no entry read and that are a row over several lines: an item code of the form of the entries' codes that is none of
        theirs, with two of quantity, price and date in the lines that follow it closely. Named by its lines together, as one row."""
        found: list[dict] = []
        known = {_squash(code) for code in codes}
        for at, line in enumerate(lines):
            new = [code for code in _CODE_TOKEN.findall(line.text) if _shape(code) in self._shapes and _squash(code) not in known]
            if not new or line.text in seen:
                continue
            block = [line]
            for one in lines[at + 1:]:
                if one.page != line.page or one.line != block[-1].line + 1 or one.top - block[-1].top > 1.6 * self._pitch[line.page] \
                        or _TOTAL_LINE.match(one.text):
                    break
                block.append(one)
            kinds = self._kinds(" ".join(one.text for one in block), codes, of_document)
            if sum(1 for kind in ("quantity", "price", "date") if kinds[kind] and kind in held_kinds) >= 2:
                known.update(_squash(code) for code in new)
                found.append({"text": " ".join(one.text for one in block), "missing": bool({_squash(code) for code in new} & missing)})
        return found

    def _kinds(self, text: str, codes: set[str], of_document: date | None) -> dict[str, set]:
        """The item codes, quantities with a unit, prices (numbers with decimals that are no quantity and no percentage) and dates of a text. A number
        with decimals that a unit follows is a quantity only when no whole number with a unit stands on the line ("0,85 each" beside "20 pcs")."""
        _, info, _ = self._numbers("quantity", text)
        number = lambda found: _decimal(normalize_number(found.group(), self.comma))      # noqa: E731
        united = [one for one in info if one[1] and not one[2]]
        quantities = [one for one in united if not one[0]["frac"]] or united
        return {"code": {found for found in _CODE_TOKEN.findall(text) if any(c.isdigit() for c in found)} | {c for c in codes if _stands_in(c, text)},
                "quantity": {number(one[0]) for one in quantities} - {None},
                "price": {number(one[0]) for one in info if one[0]["frac"] and not one[2] and one not in quantities} - {None},
                "date": {found for window in _windows(text) if (found := _read_date(window.strip(".,;:()"), of_document))}}

    def _of_entry(self, entry: CheckLine, of_document: date | None) -> dict[str, set]:
        """The values of an entry, as its value and as its printed text reads."""
        found = {}
        for kind, given in (("quantity", entry.quantity), ("price", entry.unit_price)):
            found[kind] = ({_decimal(given.value) if given.value else None} | self._readings(given.printed or "")) - {None}
        given = entry.delivery_date
        found["date"] = {given.value, _read_date((given.printed or "").strip(), of_document)} - {None}
        return found

    def _of_order(self, line: DocLine, of_document: date | None) -> dict[str, set]:
        """The values of a line of the order."""
        return {"quantity": {_decimal(line.quantity.value) if line.quantity.value else None} - {None},
                "price": {_decimal(line.unit_price.value) if line.unit_price.value else None} - {None},
                "date": {line.delivery_date.value} - {None}}

    # --- the notes of the proof ---

    def record(self, line_id: str, entry: CheckLine | None, ordered: DocLine | None, field: str, printed: str | None, why: str) -> None:
        """Note a value that the mode marks uncertain."""
        self.unproven.append(Unproven(line_id=line_id, po_line=ordered.line_id if ordered is not None else None,
                                      item_code=(entry.item_code or None) if entry is not None else None, field=field, printed=printed, why=why))

    def mark(self, found: DocValue, why: str | None, line_id: str, entry: CheckLine | None, ordered: DocLine | None, field: str,
             printed: str | None) -> DocValue:
        """The value, uncertain and noted; on a document without text as it is, since that case is one point of its own (rule S05) and only a real
        difference adds to it."""
        if why is None or why == "no text layer":
            return found
        self.record(line_id, entry, ordered, field, printed, why)
        if why == "disagrees with the print":
            self._two_values(printed, found.value)
        return found.model_copy(update={"uncertain": True})

    def _two_values(self, claimed: str | None, taken: str | None) -> None:
        """Name a disagreement in the last record by both of its values: `printed` what the confirmation prints and `read` what the assistant took
        for it. The page's own value (self._said) is the print when the answer's text is another; else the answer's text is what is printed and its
        value is what was taken. One value only, when the two are the same number or date."""
        def norm(value):
            if isinstance(value, str):
                number = _decimal(value) if "-" in value[1:] else _decimal(normalize_number(value.strip(), self.comma))
                return number if number is not None else _read_date(value.strip(), None) or value.strip()
            return value.isoformat() if isinstance(value, date) else value

        def shown(value):
            if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                return f"{value[8:]}-{value[5:7]}-{value[:4]}"
            if isinstance(value, date):
                return value.strftime("%d-%m-%Y")
            if isinstance(value, Decimal):
                text = format(value, "f")
                return text.replace(".", ",") if self.comma else text
            return value

        said = self._said
        printed, other = (said, claimed) if said is not None and claimed and norm(claimed) != norm(said) else (claimed, taken)
        if printed and other and norm(printed) != norm(other):
            self.unproven[-1] = self.unproven[-1].model_copy(update={"printed": shown(printed), "read": shown(other)})

    def lacks(self, held: Held | None) -> str | None:
        """Why nothing can be proven at all: no text layer, or no row."""
        if not self.page.text:
            return "no text layer"
        return "no row" if held is None else None

    # --- numbers and dates ---

    def _numbers(self, kind: str, text: str, drop: str | None = None):
        """The cleaned text and the numbers of it that can be a quantity or a price: (match, unit follows, percent follows, whole number). The
        description of the line (`drop`) is no place for a quantity or a price: "slang, 10 m" holds a dimension."""
        text = text.translate(_SPACES)
        if drop and drop.strip():
            text = re.sub(r"\s+".join(re.escape(word) for word in drop.split()), lambda found: " " * len(found.group()), text, flags=re.IGNORECASE)
        clean = _DATE_LIKE.sub(lambda found: " " * len(found.group()), _CODE_TOKEN.sub(lambda found: " " * len(found.group()), text))
        info = []
        for found in _NO_SPACE_NUM.finditer(clean):
            after = clean[found.end():found.end() + 14]
            word = re.match(r"\s*([^\W\d_]+)", after)
            unit = bool(word and (normalize_unit(word.group(1)) in _KNOWN_UNITS or word.group(1).casefold() in _EXTRA_UNITS))
            info.append((found, unit, re.match(r"\s*%", after) is not None, not found["frac"] and not found["group"]))
        candidates = [one for one in info if not one[2]]
        if kind == "quantity":
            candidates = [one for one in candidates if one[1]] or candidates
        else:
            candidates = [one for one in candidates if not (one[1] and one[3])]
        return clean, info, candidates

    def number_on(self, kind: str, printed: str | None, text: str, drop: str | None = None) -> bool:
        """Whether the printed text of a quantity or a price stands on `text`: as words, or as the number the aid reads from it."""
        if not printed or not printed.strip():
            return False
        clean, info, candidates = self._numbers(kind, text, drop)
        blanked = list(clean)
        for one in info:
            if one not in candidates:
                blanked[one[0].start():one[0].end()] = " " * (one[0].end() - one[0].start())
        if _stands_in(printed, "".join(blanked)):
            return True
        return any(_decimal(normalize_number(one[0].group(), self.comma)) in self._readings(printed) for one in candidates)

    def _readings(self, printed: str) -> set:
        """The numbers a printed text can be read as, with either decimal mark ("12.50" for "12,50")."""
        return {_printed(printed, self.comma), _printed(printed, None if self.comma is None else not self.comma)} - {None}

    def date_on(self, printed: str | None, text: str, of_document: date | None) -> bool:
        """Whether the printed text of a date stands on `text`: as words, or as a date, week or range that the aid reads there as it reads the text."""
        if not printed or not printed.strip():
            return False
        if _stands_in(printed, text):
            return True
        shown = _read_date(printed.strip(), of_document)
        return shown is not None and any(_read_date(window, of_document) == shown for window in _windows(text))

    def _several(self, kind: str, entry: CheckLine, source: SourceRef | None, held: Held, of_document: date | None) -> bool:
        """Whether the row holds two or more different values of the kind while its header or its row names what was asked or ordered."""
        named = " ".join(one.text for one in self.header(source)) + " " + held.own
        if not _ASKED.search(named):
            return False
        if kind == "delivery_date":
            return len({found for window in _windows(held.own) if (found := _read_date(window, of_document))}) >= 2
        _, _, candidates = self._numbers(kind, held.own, entry.description)
        return len({_decimal(normalize_number(one[0].group(), self.comma)) for one in candidates}) >= 2

    def _confirmed(self, kind: str, printed: str | None, source: SourceRef | None, held: Held, of_document: date | None,
                   entry_description: str | None = None) -> bool:
        """Whether the printed text stands in a column whose heading names the confirmed value: a word of the row that reads as the printed text, whose
        nearest heading (or the one before it) is such a word and no word for what was asked. False without the places of the words."""
        heads = [word for one in self.header(source) for word in self.words.get((one.page, one.line), [])]
        if not heads or not printed:
            return False
        wanted = self._readings(printed) if kind != "delivery_date" else {_read_date(printed.strip(), of_document)} - {None}
        for one in held.own_lines:
            line_words = self.words.get((one.page, one.line), [])
            for at_word, word in enumerate(line_words):
                if _in_description(line_words, at_word, entry_description):
                    continue
                found = _read_date(word.text, of_document) if kind == "delivery_date" else _decimal(normalize_number(word.text.strip("%"), self.comma))
                if found not in wanted:
                    continue
                middle = (word.x0 + word.x1) / 2
                at = min(range(len(heads)), key=lambda n: abs((heads[n].x0 + heads[n].x1) / 2 - middle))
                if abs((heads[at].x0 + heads[at].x1) / 2 - middle) > COLUMN_REACH:
                    continue
                previous = [heads[at - 1].text] if at and heads[at].x0 - heads[at - 1].x1 <= 8 else []      # the words of one heading are close together
                near = [heads[at].text, *previous]
                if not any(_ASKED_WORD.match(text) for text in near) and any(_CONFIRMED_WORD.match(text) for text in near):
                    return True
        return False

    # --- the row read by its columns (aid/readers/row_columns.py) ---

    def _columned(self, entry: CheckLine, ordered: DocLine | None, held: Held, of_document: date | None = None) -> Columned:
        """What the lines of the row print under each column of its table; the words of the description of the line are no values."""
        cells = self.columns.cells(held.lines)
        words: dict[tuple[int, int], list[TextWord]] = {}
        for cell in cells:
            words.setdefault((cell.page, cell.line), []).append(cell.word)
        cells = [cell for cell in cells if not any(_in_description(words[(cell.page, cell.line)], cell.at, text)
                                                   for text in self._descriptions(entry, ordered))]
        read = lambda text: _read_date(text, of_document)      # noqa: E731
        found = columned(cells, self.comma, read)
        under = {(cell.page, cell.line) for cell in cells if cell.title is not None}
        for one in held.lines:
            if (one.page, one.line) not in under:              # no line of the table: its values stand behind their labels
                add_labelled(found, labelled(" ".join(one.text.translate(_SPACES).split()), self.comma, read))
        return found

    def _descriptions(self, entry: CheckLine, ordered: DocLine | None) -> list[str]:
        of_order = ordered.description.value or ordered.description.text if ordered is not None else None
        return [text for text in (entry.description, of_order) if text and text.strip()]

    def _basis(self, found: Columned) -> Decimal | None:
        """The number of units the price of the row is for, when a column of the row or the title over its price says it."""
        said = {one.value for one in found.per if one.value in (1, 10, 100, 1000)}
        said = said or {one.title.basis for one in found.price if one.title.basis}
        return said.pop() if len(said) == 1 else None

    def _summed(self, found: Columned) -> tuple[Decimal, Decimal] | None:
        """The quantity and the net unit price that the amount of the row proves; None without one combination that gives it."""
        good = solve(found, self._basis(found))
        return good.pop() if len(good) == 1 else None

    def _stands_wrong(self, readings: set, found: Columned, kinds: tuple) -> bool:
        """Whether the value stands on the row only under columns of another kind: then it is no value of the asked kind."""
        titles = [title for value, title in found.under if value in readings and title.kind != "other"]
        return bool(titles) and all(title.asked or title.kind not in (None, *kinds) for title in titles)

    def _refused(self, wanted: set, found: Columned, column: set, ambiguous: bool, kinds: tuple) -> str | None:
        """Why a value is not the one of its column, or None: it stands under no title of the confirmed values, or two titles give different values."""
        if wanted & column:
            return "more than one value on the row" if ambiguous else None
        other = any(value in wanted and (title.asked or title.kind in kinds) for value, title in found.under)
        return "more than one value on the row" if other else "not on the row"

    def _cleaned(self, entry: CheckLine, ordered: DocLine | None, held: Held) -> str:
        """The text of the row for a quantity when no heading says where one stands: without the descriptions, the position numbers, and the places that
        the price and the amount are read from."""
        lines = []
        for one in held.lines:
            text = _WEIGHT.sub(" ", _NUMBERED.sub(" ", one.text.translate(_SPACES)))
            for wanted in self._descriptions(entry, ordered):
                text = re.sub(r"\s+".join(re.escape(word) for word in wanted.split()), " ", text, flags=re.IGNORECASE)
            first = text.split()[:2]
            if len(first) == 2 and first[0].isdigit() and _CODE_TOKEN.match(first[1]):
                text = text.replace(first[0], " ", 1)
            lines.append(text)
        text = " ".join(lines)
        for printed in (entry.unit_price.printed, entry.line_total.printed):
            digits = re.findall(r"\d[\d.,']*\d|\d", printed or "")
            if len(digits) == 1 and (places := list(re.finditer(rf"(?<![\d.,]){re.escape(digits[0])}(?![\d]|[.,]\d)", text))):
                if digits[0] != (entry.quantity.printed or "").strip() or len(places) > 1:
                    text = text[:places[-1].start()] + " " + text[places[-1].end():]
        return text

    # --- the values of a line ---

    def quantity(self, line_id: str, entry: CheckLine, ordered: DocLine | None, found: DocValue, source: SourceRef | None, held: Held | None,
                 counted: Decimal | None, pieces: Decimal, comma: bool | None) -> DocValue:
        """The quantity of a line in the safe mode."""
        if ordered is None or entry.status != "confirmed" or found.value is None or found.uncertain:
            return found
        printed, self._said = entry.quantity.printed, None
        if (why := self.lacks(held)) is None:
            charge = found.value == "1" and ordered.quantity.value is not None and _decimal(ordered.quantity.value) == 1 and not self._whole_number(held.text)
            if charge:
                return found                          # a charge row that prints no quantity: the order's one piece
            read = self._columned(entry, ordered, held)
            column, ambiguous = confirmed(read.quantity)
            wanted = self._readings(printed or "")
            summed = self._summed(read)
            self._said = summed[0] if summed is not None else next(iter(column)) if len(column) == 1 else None
            if not wanted:
                why = "cannot read"
            elif summed is not None:
                told = {one.value for one in read.quantity if one.title.confirmed}       # "Confirmed quantity: 8 PC" beside an amount for the 12 ordered
                why = "disagrees with the print" if summed[0] not in wanted else "more than one value on the row" if told and summed[0] not in told else None
            elif column:
                why = self._refused(wanted, read, column, ambiguous, ("quantity",))
            elif self._stands_wrong(wanted, read, ("quantity", "unit")) or not self.number_on(
                    "quantity", printed, self._cleaned(entry, ordered, held) if not read.under else held.text, entry.description):
                why = "not on the row"
            elif self._several("quantity", entry, source, held, None) and not self._confirmed("quantity", printed, source, held, None, entry.description):
                why = "more than one value on the row"
            packed = None
            if why is None:
                own = {_decimal(found.value), counted} - {None}
                if not own & wanted:                    # another quantity than the printed one: only a printed pack size gives it
                    sizes = self._packs(entry, ordered, held, printed, read)
                    packed = next((size for size in sizes for one in wanted if one * size in own), None)
                    why = None if packed else "disagrees with the print"
                elif summed is not None and summed[0] not in own and not any(
                        summed[0] * size in own for size in self._packs(entry, ordered, held, printed, read)):
                    why = "disagrees with the print"          # "2,500" read as 2500 while the amount of the row is that of 2,5
            if why is None and packed is None:
                if self._other_unit(entry, ordered, held, printed, read):
                    why = "another unit"
                elif not any(one.title.confirmed for one in read.quantity) and summed is None and self._two_quantities(entry, ordered, held):
                    why = "more than one value on the row"
        return self.mark(found, why, line_id, entry, ordered, "quantity", printed)

    def _without_description(self, text: str, entry: CheckLine, ordered: DocLine | None) -> str:
        for wanted in self._descriptions(entry, ordered):
            text = re.sub(r"\s+".join(re.escape(word) for word in wanted.split()), " ", text, flags=re.IGNORECASE)
        return text

    def _packs(self, entry: CheckLine, ordered: DocLine | None, held: Held, printed: str | None, read: Columned) -> set[Decimal]:
        """The pack sizes that the confirmation prints for the row: beside the quantity or the unit, with a word for a packing, or in a column whose
        title names a packing. When the row counts in a packing ("4 doos") and prints no size, the one size that a line outside the rows gives for that
        same packing ("Verpakt per doos van 25 st.")."""
        text = held.text.translate(_SPACES)
        found = {one for pattern in _PACK_PRINTED for one in pattern.findall(text)}
        if printed and (digits := re.search(r"\d+", printed)):
            found |= set(re.findall(rf"(?i)(?<![\w.,]){digits.group()}{_BEHIND_QUANTITY}", self._without_description(text, entry, ordered)))
        if not found and (counted_in := _packing_words(self._without_description(held.own.translate(_SPACES), entry, ordered))):
            said = {one for line in self._outside_rows() if counted_in & _packing_words(line.text)
                    for pattern in _PACK_PRINTED for one in pattern.findall(line.text.translate(_SPACES))}
            found = said if len(said) == 1 else found
        sizes = {Decimal(one) for one in found}
        sizes |= {value for value, title in read.under if isinstance(value, Decimal) and _PACK_TITLE.search(title.text)}
        return {one for one in sizes if one > 1}

    def _other_unit(self, entry: CheckLine, ordered: DocLine, held: Held, printed: str | None, read: Columned) -> bool:
        """Whether the confirmation counts the quantity in another unit than the order: a word for a packing right behind the printed quantity, in
        the title of the quantity or in a sentence about all quantities, or a word in the column of units that the aid does not know."""
        order_word = (ordered.unit.text or ordered.unit.value or "").strip(" .").casefold()
        same = _packing_words(order_word)                      # "Rollen" for the order's "rol"
        units = {one.value.casefold() for one in read.unit if re.search(r"[^\W\d_]", one.value)}
        if any(_unit(one) not in _KNOWN_UNITS and one != order_word and not (same and _packing_words(one) == same) for one in units):
            return True
        said = set()
        if printed and printed.strip():
            text = self._without_description(held.own.translate(_SPACES), entry, ordered)
            said |= {found.casefold() for found in re.findall(rf"(?i)(?<![\w.,]){re.escape(printed.strip())}\s*({_PACKING})(?![\w/-])", text)}
        wanted = self._readings(printed or "")
        said |= {found.casefold() for value, title in read.under if value in wanted and not title.asked
                 for found in re.findall(rf"(?i)(?<![^\W\d_])({_PACKING})(?![^\W\d_])", title.text) if title.kind not in ("price", "amount")}
        if any(one != order_word and not (same and _packing_words(one) == same) for one in said):
            return True
        titles = {(heading.page, line) for heading in self.columns.headings for line in heading.lines}      # "Aantal" beside "per pak" is no sentence
        return any(_ALL_PACKED.search(one.text) for one in self._outside_rows() if (one.page, one.line) not in titles)

    def _two_quantities(self, entry: CheckLine, ordered: DocLine, held: Held) -> bool:
        """Whether the row itself prints two different numbers with a unit behind them; a price ("EUR 4,10 each"), a pack size and a number of units of a
        price are none."""
        text = self._without_description(held.own.translate(_SPACES), entry, ordered)
        text = _PRICED.sub(" ", _BASIS_PRINTED.sub(" ", text))
        for pattern in _PACK_PRINTED:
            text = pattern.sub(" ", text)
        text = re.sub(r"(?i)(?<![^\W\d_])(?:x|×|[àa]|van|of|zu|je|per|pro)\s*\d+", " ", text)
        _, info, _ = self._numbers("quantity", text)
        prices = self._readings(entry.unit_price.printed or "") | self._readings(entry.line_total.printed or "")
        numbers = {(_decimal(normalize_number(one[0].group(), self.comma)), one[3]) for one in info if one[1] and not one[2]}
        return len({number for number, whole in numbers if number is not None and (whole or number not in prices)}) >= 2

    def _whole_number(self, text: str) -> bool:
        """Whether a text holds a whole number that could be a quantity: no date, no item code, no percentage and no position number (a number in front
        of a word that is no unit)."""
        clean = _DATE_LIKE.sub(" ", _CODE_TOKEN.sub(" ", text.translate(_SPACES)))
        first = re.match(r"\s*\d+\s+([^\W\d_]+)", clean)
        if first and normalize_unit(first.group(1)) not in _KNOWN_UNITS and first.group(1).casefold() not in _EXTRA_UNITS:
            clean = clean[clean.index(first.group(0).split()[0]) + len(first.group(0).split()[0]):]
        return any(not found["frac"] and not found["group"] and not re.match(r"\s*%", clean[found.end():]) for found in _NO_SPACE_NUM.finditer(clean))

    def _discount_on(self, source: SourceRef | None, held: Held) -> bool:
        """Whether the row prints a percentage that is a discount (see the module docstring): in its own text lines, never in the block under it."""
        header = " ".join(one.text for one in self.header(source))
        if not _DISCOUNT_WORDS.search(header + " " + held.own):
            return False
        for found in _PERCENT.finditer(held.own):
            if _TAX_LEFT.search(held.own[max(0, found.start() - 25):found.start()]):
                continue
            rate = _decimal(normalize_number(found.group().strip(" %"), self.comma))
            if _TAX_WORDS.search(header) and rate in _TAX_RATES:
                continue
            return True
        return False

    def price(self, line_id: str, entry: CheckLine, ordered: DocLine | None, found: DocValue, source: SourceRef | None, held: Held | None,
              counted: Decimal | None, basis: str, pieces: Decimal, comma: bool | None, total: DocValue, quantity: DocValue) -> DocValue:
        """The price of a line in the safe mode."""
        if ordered is None or entry.status != "confirmed" or found.value is None or found.uncertain:
            return found
        printed, self._said = entry.unit_price.printed, None
        if (why := self.lacks(held)) is None:
            why = self._price_by_columns(entry, ordered, source, held, found, counted, basis, pieces, comma, total, quantity)
            if why is None and self._amount_against(entry, ordered, held):
                why = "disagrees with the print"
        return self.mark(found, why, line_id, entry, ordered, "price", printed)

    def _amount_against(self, entry: CheckLine, ordered: DocLine, held: Held) -> bool:
        """Whether the row prints a quantity, a price and one amount that no reading brings together: "2,500" at 4,25 per 100 is no 0,11 for 2500
        pieces. Read with the pack sizes, the discounts and the number of units the row or its titles print, each of 1, 10, 100 and 1000 without one, with and without
        tax, and as far off as a rounded price allows."""
        read = self._columned(entry, ordered, held)
        packs = self._packs(entry, ordered, held, entry.quantity.printed, read)
        amounts = {one.value for one in read.amount if one.value}
        if len(amounts) != 1 or not read.quantity or not read.price or any(one.title.basis or 0 for one in read.amount):
            return False
        amount, basis = amounts.pop(), self._basis(read)
        rates = [abs(one.value) for one in read.discount if 0 < abs(one.value) < 100]
        if not rates:                                          # a discount in words: "10% korting"
            rates = [rate for found in _PERCENT.finditer(held.text) if (rate := _decimal(normalize_number(found.group().rstrip("% "), self.comma))) and rate < 100]
        left = [Decimal(1), *(1 - rate / 100 for rate in rates)]
        if len(rates) >= 2:
            left.append(left[1] * left[2])
        counts = {one.value for one in read.quantity}
        for quantity in counts | {one * size for one in counts for size in packs}:
            for price in {one.value for one in read.price}:
                for per in [basis] if basis else [Decimal(n) for n in (1, 10, 100, 1000)]:
                    for factor in left:
                        for tax in (Decimal(1), *(1 + rate / 100 for rate in _TAX_RATES)):
                            if abs(quantity * price / per * factor * tax - abs(amount)) <= abs(quantity) / per * Decimal("0.0051") + Decimal("0.0051"):
                                return False
        return True

    def _price_by_columns(self, entry: CheckLine, ordered: DocLine, source: SourceRef | None, held: Held, found: DocValue, counted: Decimal | None,
                          basis: str, pieces: Decimal, comma: bool | None, total: DocValue, quantity: DocValue) -> str | None:
        """Why the price is not proven, or None: by the sum of the row, else under a column of a price, else by the text of the row."""
        printed, value = entry.unit_price.printed, _decimal(found.value)
        read = self._columned(entry, ordered, held)
        wanted = self._readings(printed or "")
        per_order = _decimal(basis) or Decimal(1)
        near = Decimal("0.000051") if value is None else max(Decimal(5).scaleb(min(value.as_tuple().exponent, -2) - 1), Decimal("0.000001"))
        summed = self._summed(read)
        if not wanted:
            return "cannot read"
        if summed is not None and value is not None and (pieces == 1 or pieces not in self._packs(entry, ordered, held, entry.quantity.printed, read)):
            self._said = (summed[1] * per_order).quantize(Decimal("0.01")) if (summed[1] * per_order).as_tuple().exponent >= -2 else summed[1] * per_order
            return None if abs(summed[1] * per_order - value) <= near else "disagrees with the print"
        column, ambiguous = confirmed(read.price, price=True)
        from_total = self._out_of_total(entry, held, read, wanted, value, counted, per_order, near)
        if from_total and read.amount:
            column, ambiguous = confirmed(read.amount)
        gross = {one.value for one in read.price if one.title.gross} & wanted
        if gross and (entry.discount_pct or "").strip():       # the answer gives the gross price and names the discount: the print must agree with both
            column, ambiguous = gross, False
            net_values = {one.value for one in read.price if one.title.net}
            said = self._basis(read) or Decimal(1)
            if net_values and value is not None and not any(abs(one / said * per_order - value) <= near for one in net_values):
                return "disagrees with the print"
        if column and len(column) == 1 and self._said is None:
            self._said = next(iter(column))
        if column:
            if why := self._refused(wanted, read, column, ambiguous, ("price",)):
                return why
        elif self._stands_wrong(wanted, read, ("price",)) and not from_total:
            return "not on the row"
        elif not self.number_on("price", printed, held.text, entry.description):
            return "not on the row"
        elif self._several("price", entry, source, held, None) and not self._confirmed("price", printed, source, held, None, entry.description):
            return "more than one value on the row"
        net = any(one.title.net and one.value in wanted for one in read.price)
        if not from_total and value is not None:
            if why := self._from_print(entry, ordered, held, read, wanted, value, per_order, pieces, near, net):
                return why
        if not _fits(counted, quantity, found, basis, total):
            return "disagrees with the print"
        if net or (entry.discount_pct or "").strip():
            discounted = False
        else:
            own = self._columned(entry, ordered, held.model_copy(update={"lines": held.own_lines}))
            if own.discount and not any(one.value for one in own.discount):       # 0,00 under Korting is none; a percentage elsewhere may be one
                rates = {_decimal(normalize_number(found.group().rstrip("% "), self.comma)) for found in _PERCENT.finditer(held.own)}
                discounted = bool(rates - _TAX_RATES - {None})
            else:
                discounted = any(one.value for one in own.discount) or self._discount_on(source, held)
        return "discount or per not named" if discounted else None

    def _out_of_total(self, entry: CheckLine, held: Held, read: Columned, wanted: set, value: Decimal | None, counted: Decimal | None,
                      per_order: Decimal, near: Decimal) -> bool:
        """Whether the price is the printed total of the row divided by its quantity: only when the row prints no price of one unit."""
        if value is None or not counted or read.price:
            return False
        if not any(abs(one / counted * per_order - value) <= near for one in wanted):
            return False
        if not entry.price_from_total and any(abs(one - value) <= near for one in wanted):
            return False
        _, info, _ = self._numbers("price", held.own, entry.description)
        others = {_decimal(normalize_number(one[0].group(), self.comma)) for one in info if one[0]["frac"] and not one[2] and not one[1]}
        return not others - wanted - {None, counted}

    def _from_print(self, entry: CheckLine, ordered: DocLine, held: Held, read: Columned, wanted: set, value: Decimal, per_order: Decimal,
                    pieces: Decimal, near: Decimal, net: bool) -> str | None:
        """Why the printed price does not give the answer's price with what the confirmation itself prints beside it, or None: its number of units,
        its discount and the pack size, each only where the confirmation prints it."""
        own = held.own.translate(_SPACES)
        bases = {Decimal(re.sub(r"[.,]", "", found[0]) if found[0] else "1000") for found in _BASIS_PRINTED.findall(self._without_description(own, entry, ordered))}
        bases |= {one.value for one in read.per if one.value in (1, 10, 100, 1000)} | {one.title.basis for one in read.price if one.title.basis}
        if not bases:
            bases = {Decimal(re.sub(r"[.,]", "", found[0]) if found[0] else "1000")
                     for one in self._outside_rows() if _ALL_PRICES.search(one.text) for found in _BASIS_PRINTED.findall(one.text.translate(_SPACES))}
        bases = bases or {Decimal(1), per_order}
        rates, factors = _rates(entry.discount_pct, self.comma), {Decimal(1)}
        if rates:
            printed_rates = {_decimal(normalize_number(found.group().strip(" %"), self.comma)) for found in _PERCENT.finditer(own)
                             if not _TAX_LEFT.search(own[max(0, found.start() - 25):found.start()])}
            printed_rates |= {one.value for one in read.discount}
            if all(abs(rate) in {abs(one) for one in printed_rates if one is not None} for rate in rates):
                factor = Decimal(1)
                for rate in rates:
                    factor *= 1 - rate / Decimal(100)
                factors = {factor}
                beside = {_decimal(normalize_number(found.group(), self.comma)) for found in _NO_SPACE_NUM.finditer(own)} - wanted - {None}
                if net or any(abs(gross * factor - one) <= Decimal("0.0051") for gross in beside for one in wanted):
                    factors.add(Decimal(1))                       # the answer gives the net price, and the gross one stands beside it
            elif not net:
                return "disagrees with the print"
        divisors = {Decimal(1)}
        if pieces > 1 and pieces in self._packs(entry, ordered, held, entry.quantity.printed, read):
            divisors.add(pieces)
        if any(abs(one * factor / base / divisor * per_order - value) <= near for one in wanted for factor in factors for base in bases
               for divisor in divisors):
            return None
        if bases - {Decimal(1)} and not (entry.printed_price_per or "").strip() and any(abs(one * factor * per_order - value) <= near for one in wanted for factor in factors):
            return "discount or per not named"                    # the row prints "/ 100 st" and the answer takes the price for one piece
        return "disagrees with the print"

    def _dates_of_the_document(self) -> set:
        """The dates that a line of the document gives as its own ("Datum: 21-10-2026")."""
        return {_read_date(window.strip(".,;:()"), None) for one in self.page.text if _OWN_DATE.match(one.text) for window in _windows(one.text)} - {None}

    def _outside_rows(self) -> list[TextLine]:
        """The lines that belong to the whole table: those above the first row of their page, and those after its last row."""
        found = []
        for number, rows in self._pages.items():
            keyed = [n for n, one in enumerate(rows) if (one.page, one.line) in self.keys]
            if keyed:
                found += rows[:keyed[0]] + [one for one in rows[keyed[-1] + 1:] if (one.page, one.line) not in self.keys]
        return found

    def delivery(self, line_id: str, entry: CheckLine, ordered: DocLine | None, found: DocValue, source: SourceRef | None, held: Held | None,
                 document_date: str | None) -> DocValue:
        """The delivery date of a line in the safe mode: on its row, or, when the row prints no date, on a line of the head that names a delivery and
        names no date that was asked."""
        if ordered is None or entry.status != "confirmed" or found.value is None:
            return found
        printed, self._said = entry.delivery_date.printed, None
        try:
            of_document = date.fromisoformat(document_date) if document_date else None
        except ValueError:
            of_document = None
        if (why := self.lacks(held)) is None:
            read = self._columned(entry, ordered, held, of_document)
            if re.fullmatch(r"\d{1,2}", (printed or "").strip()) and any(_WEEK_TITLE.search(one.title.text) for one in read.date):
                printed = f"week {printed.strip()}"            # the bare number under the title "Week"
            column, ambiguous = confirmed(read.date)
            self._said = next(iter(column)) if len(column) == 1 else None
            wanted = _proof_date((printed or "").strip(), of_document, found.value)
            several = {_read_date(window, of_document) for window in _windows(printed or "")} - {None}
            if wanted is None and len(several) >= 2 and _stands_in(printed, held.text):
                wanted = found.value                       # two dates in figures that make no range: the row must say which one counts
                wanted = wanted if wanted == self._said_to_count(held.own, of_document, found.value) else None
            told = self._said_to_count(held.own, of_document, wanted) if wanted is not None else None
            if wanted is None:
                why = "cannot read"
            elif wanted != found.value and not _same_time(wanted, found.value):
                why = "disagrees with the print"
            elif told is not None:                         # an arrow or "nu" says which of the row's dates counts
                why = None if _same_time(told, wanted) else "more than one value on the row"
            elif column and len(several) < 2:
                why = self._refused({wanted}, read, column, ambiguous, ("date",))
                if why == "not on the row" and self.date_on(printed, held.text, of_document) and not read.date:
                    why = None
            else:
                on_row = self.date_on(printed, held.text, of_document) and not self._stands_wrong({wanted}, read, ())
                group = self._groups.get((source.page, source.line)) if source is not None else None
                if group is not None and not on_row and not any(_read_date(window, of_document) for window in _windows(held.text)):
                    said = next(_DATE_SAID.finditer(group.text), None)
                    on_row = said is not None and (read_there := _proof_date(said.group(), of_document, wanted)) is not None and _same_time(read_there, wanted)
                in_head = not on_row and group is None and wanted != of_document and wanted not in self._dates_of_the_document() and not any(
                    _read_date(window, of_document) for window in _windows(held.text)) and self._head_date(wanted, of_document)
                if not (on_row or in_head):
                    why = "not on the row"
                elif on_row and self._several("delivery_date", entry, source, held, of_document) and not self._confirmed(
                        "delivery_date", printed, source, held, of_document, entry.description):
                    why = "more than one value on the row"
            if why is None and told is None and not any(one.title.confirmed for one in read.date) and not self._confirmed(
                    "delivery_date", printed, source, held, of_document, entry.description):
                other = {value for value, title in read.under if title.asked} | self._dates_of_the_document() | {of_document.isoformat() if of_document else None}
                if _two_times(self._without_description(held.own, entry, ordered), of_document, wanted, other):
                    why = "more than one value on the row"
            if why is None and found.uncertain:
                why = "disagrees with the print"
        if why is None:
            return found
        return self.mark(found, why, line_id, entry, ordered, "delivery_date", printed)

    def _said_to_count(self, text: str, of_document: date | None, answered: str | None) -> str | None:
        """The date that an arrow or a word such as "nu" says counts, of a row with two dates: the last one behind it; None without one."""
        for mark in reversed(list(_NOW_DATE.finditer(text))):
            behind = [_proof_date(found.group(), of_document, answered) for found in _DATE_SAID.finditer(text, mark.end())]
            if behind and behind[-1] and _DATE_SAID.search(text[:mark.start()]):
                return behind[-1]
        return None

    def _head_date(self, wanted: str, of_document: date | None) -> bool:
        """Whether the lines outside the rows give this date as the delivery date, and no other one: each promises and names a delivery."""
        given = []
        for text in [one.text for one in self._outside_rows()] + self._stacked():
            if named_lines(text) or not _promises(text):
                continue
            for word in _HEAD_DELIVERY.finditer(text):
                for found in _DATE_SAID.finditer(text, word.end()):
                    if not _OTHER_LABEL.search(text[word.end():found.start()]) and (read := _proof_date(found.group(), of_document, wanted)):
                        given.append(read)
        if not given:
            return any(not named_lines(one.text) and _promises(one.text) and _names_delivery(one.text, wanted, of_document) for one in self._outside_rows())
        return all(_same_time(one, wanted) for one in given)

    def _stacked(self) -> list[str]:
        """The labels of the head that stand above their values, each with its value ("Verwachte leverdatum: 16-11-2026"): a line of two or more labels
        that end in a colon and hold no number, and the line under it, whose words belong to the label that begins at or before them."""
        found, outside = [], self._outside_rows()
        for one, under in zip(outside, outside[1:]):
            words, values = (self.words.get((line.page, line.line), []) for line in (one, under))
            if under.page != one.page or sum(word.text.endswith(":") for word in words) < 2 or not words[-1].text.endswith(":") or any(
                    char.isdigit() for char in one.text) or not values or any(word.text.endswith(":") for word in values):
                continue
            labels: list[list[TextWord]] = [[]]
            for word in words:
                labels[-1].append(word)
                if word.text.endswith(":"):
                    labels.append([])
            labels = [label for label in labels if label]
            for at, label in enumerate(labels):
                end = labels[at + 1][0].x0 if at + 1 < len(labels) else float("inf")
                value = " ".join(word.text for word in values if label[0].x0 - 3 <= word.x0 < end - 3)
                found.append(" ".join(word.text for word in label) + " " + value)
        return found

    def _units_beside(self) -> bool:
        """Whether any entry of the answer prints a unit right after its quantity on its row."""
        if self._beside is None:
            self._beside = False
            for entry in self.check.lines:
                held = self.held(entry, self.source(entry)) if entry.status == "confirmed" else None
                if held is not None and self._after_quantity(entry, held):
                    self._beside = True
                    break
        return self._beside

    def _after_quantity(self, entry: CheckLine, held: Held) -> list[tuple[str, str]]:
        """The known units (as read, as printed) that follow an occurrence of the entry's printed quantity on its row."""
        shown = _printed(entry.quantity.printed, self.comma)
        if shown is None:
            return []
        text = held.text.translate(_SPACES)
        if entry.description and entry.description.strip():             # "Slang 10 m" holds a dimension, not the unit of a quantity of 10
            text = re.sub(r"\s+".join(re.escape(word) for word in entry.description.split()), " ", text, flags=re.IGNORECASE)
        text = re.sub(r"(?i)(?<![^\W\d_])(?:per|je|pro|p/|van|zu|of)\s+\d+(?=\s*[^\W\d_])", " ", text)     # "Verpakt per 10 stuks": a pack size
        clean = _DATE_LIKE.sub(lambda found: " " * len(found.group()), _CODE_TOKEN.sub(lambda found: " " * len(found.group()), text))
        units = []
        for found in _NO_SPACE_NUM.finditer(clean):
            if _decimal(normalize_number(found.group(), self.comma)) != shown:
                continue
            following = clean[found.end():].split()
            if following and normalize_unit(following[0].strip(".,;:")) in _KNOWN_UNITS:
                units.append((normalize_unit(following[0].strip(".,;:")), following[0].strip(".,;:")))
        return units

    def unit(self, entry: CheckLine, ordered: DocLine | None, unit: DocValue, source: SourceRef | None, held: Held | None, pieces: Decimal) -> DocValue:
        """The unit of a line as its row prints it (see the module docstring): the order's own unit stands when the quantity is followed by it or when it
        stands anywhere on the row; another unit after the quantity replaces it; none when another entry prints a unit beside its quantity and this
        row prints none. In every other case the order's unit stands."""
        if ordered is None or held is None or unit.value not in _KNOWN_UNITS or pieces != 1 or entry.status != "confirmed":
            return unit
        printed = [(_unit(one.value), one.value) for one in self._columned(entry, ordered, held).unit]
        if printed := [one for one in printed if one[0] in _KNOWN_UNITS]:      # a column of units says it
            if any(read == unit.value for read, _ in printed):
                return unit
            return DocValue(value=printed[0][0], text=printed[0][1], source=source)
        after = self._after_quantity(entry, held)
        if any(read == unit.value for read, _ in after):
            return unit
        row_units = {normalize_unit(word) for word in re.findall(r"[^\W\d_]+", self._cleaned(entry, ordered, held))} & _KNOWN_UNITS
        if unit.value in row_units:
            return unit
        if after:
            return DocValue(value=after[0][0], text=after[0][1], source=source)
        if _printed(entry.quantity.printed, self.comma) is None:       # a row that prints no quantity, a charge, has no place for a unit beside one
            return unit
        return DocValue() if self._units_beside() and not row_units else unit

    def head(self, field: str, found: DocValue, given: CheckValue, value: str | None) -> DocValue:
        """The currency or the delivery terms of the answer in the safe mode: uncertain when the page has no text, when a currency contradicts its own
        printed text, when the delivery terms are not what the print says, and when the text, or a currency that the page prints, stands nowhere on
        the page. The words are compared without punctuation: "DAP, Rotterdam" and "DAP (Rotterdam)" stand where "DAP Rotterdam" stands."""
        if found.uncertain or found.value is None:
            return found
        printed, self._said = given.printed if given.printed and given.printed.strip() else None, None
        why = None
        if not self.page.text:
            why = "no text layer"
        elif field == "currency":
            said = normalize_currency(printed) if printed else None
            if said is not None and said != value:
                why = "disagrees with the print"
            elif not (printed and _stands_in(printed, self.page.words)) and not (
                    value in _CURRENCIES_ON_PAGE and _CURRENCIES_ON_PAGE[value].search(self.page.words)):
                why = "not on the row"
        else:
            in_print = _words(printed or found.text)
            if not _words_in(found.text, self.page.words):
                why = "not on the row"
            elif printed and not set(_words(value)) <= set(in_print):
                why = "disagrees with the print"
        if why is None and self._another_one(field, value):
            why = "more than one value on the row"
        return self.mark(found, why, "", None, None, field, printed or found.text)

    def _another_one(self, field: str, value: str) -> bool:
        """Whether the page prints another currency, or other delivery terms, than the answer's, and none of these stands behind its own label."""
        codes, label = (_CURRENCY_CODES, _CURRENCY_LABEL) if field == "currency" else (_TERM_CODES, _TERM_LABEL)
        wanted = value if field == "currency" else next((one[0] for one in codes.finditer(value.upper())), None)
        if wanted is None:
            return False
        said, labelled = set(), set()
        for line in self.page.text:
            text = line.text.replace("\u20ac", " EUR ").replace("\u00a3", " GBP ").replace("US$", " USD ")
            said |= {one[0].upper() for one in codes.finditer(text)}
            for found in label.finditer(text):
                if (one := codes.match(text, found.end())) is not None:
                    labelled.add(one[0].upper())
        if labelled:
            return wanted not in labelled or len(labelled) > 1
        return bool(said - {wanted})


def _agrees(found: dict[str, set], values: dict[str, set]) -> bool:
    """Whether the quantity, the price and the dates that a line prints all agree with `values`: one of its quantities and one of its prices (a line
    total is a price too), and every date it prints."""
    return all(not found[kind] or found[kind] & values[kind] for kind in ("quantity", "price")) and found["date"] <= values["date"]


def _in_description(words: list[TextWord], at: int, description: str | None) -> bool:
    """Whether the word at place `at` of a line is part of the description of the line (a run of words that spells it): a dimension is no value."""
    wanted = (description or "").split()
    if not wanted:
        return False
    texts = [word.text for word in words]
    return any(texts[start:start + len(wanted)] == wanted and start <= at < start + len(wanted) for start in range(len(texts)))


def _names_delivery(text: str, wanted: date, of_document: date | None) -> bool:
    """Whether a line outside the rows gives this date as the delivery date: a whole word for the delivery date stands before it with no other label
    between them."""
    for word in _HEAD_DELIVERY.finditer(text):
        rest = text[word.end():]
        for window in _windows(rest):
            if _read_date(window.strip(".,;:()"), of_document) == wanted and (at := rest.find(window)) >= 0:
                if not _OTHER_LABEL.search(rest[:at]):
                    return True
    return False


def _promises(text: str) -> bool:
    """Whether a line of the head can hold a delivery date the supplier promises: it names no date that was asked ("Gewenste leverdatum"), or it also
    says that the supplier confirms ("Bevestigd op") and does not say that it does not ("nog niet bevestigd", "not yet confirmed")."""
    if not _ASKED.search(text):
        return True
    return bool(re.search(r"(?i)\b(bevestigd|best[äa]tigt|confirmed)\b", text)) and not re.search(r"(?i)\b(niet|nicht|not|kein\w*|geen)\b", text)


def _shape(code: str) -> str:
    """The form of an item code: its letters as A, its digits as 9."""
    return re.sub(r"\d", "9", re.sub(r"[^\W\d_]", "A", code))


def _words(text: str | None) -> list[str]:
    """The words of a text without punctuation, in the composed form and without case."""
    return re.findall(r"\w+", unicodedata.normalize("NFC", text or "").casefold())


def _words_in(text: str | None, page_words: str) -> bool:
    """Whether the words of `text` stand in a row in `page_words` (the words of the page, any punctuation between them)."""
    wanted = _words(text)
    pattern = r"(?<!\w)" + r"\W+".join(re.escape(word) for word in wanted) + r"(?!\w)"
    return bool(wanted) and re.search(pattern, unicodedata.normalize("NFC", page_words).casefold()) is not None


def _pitch(rows: list[TextLine]) -> float:
    """The usual distance between two lines of a page: the median of the distances between lines that follow each other."""
    gaps = [after.top - before.top for before, after in zip(rows, rows[1:]) if after.top > before.top]
    return float(median(gaps)) if gaps else 12.0


def _windows(text: str):
    """The runs of up to five words of a text."""
    words = text.split()
    for start in range(len(words)):
        for stop in range(start + 1, min(start + 6, len(words) + 1)):
            yield " ".join(words[start:stop])


_CURRENCY_CODES = re.compile(r"(?<![A-Za-z])(?:EUR|USD|GBP|CHF|SEK|NOK|DKK|PLN|CZK|JPY|CNY)(?![A-Za-z])")
_CURRENCY_LABEL = re.compile(r"(?i)(?<![^\W\d_])(?:[^\W\d_]*valuta|currency|[^\W\d_]*w[\u00e4a]hrung|(?:prijzen|bedragen|prices|amounts|preise|betr[\u00e4a]ge)\s+in)(?![^\W\d_])\s*[:=]?\s*")
_TERM_CODES = re.compile(r"(?<![A-Za-z])(?:EXW|FCA|CPT|CIP|DAP|DPU|DDP|FAS|FOB|CFR|CIF)(?![A-Za-z])")
_TERM_LABEL = re.compile(r"(?i)(?<![^\W\d_])(?:levering(?:svoorwaarden|sconditie|sbeding)?|delivery\s+terms?|terms\s+of\s+delivery|liefer(?:bedingung(?:en)?|kondition(?:en)?)|"
                         r"incoterms?(?:\s*\d{4})?)(?![^\W\d_])\s*[:=]?\s*(?:(?:geschiedt|is|zijn|erfolgt|is\s+made|are)\s+)?")


_SPACED = re.compile(r"(?<![\d.,])\d{1,3}(?: \d{3})+[.,]\d\d(?!\d)")


def _joined_thousands(on_page, check, words: dict):
    """The page, the answer and the words with the thousands that are written with a space joined ("1 289,00"), when the answer itself prints a number
    so; else all three as they are."""
    fields = ("unit_price", "line_total")
    if not any(_SPACED.fullmatch((getattr(entry, name).printed or "").strip().translate(_SPACES)) for entry in check.lines for name in fields):
        return on_page, check, words
    join = lambda text: _SPACED.sub(lambda found: found.group().replace(" ", ""), text.translate(_SPACES)) if text else text     # noqa: E731
    lines = [entry.model_copy(update={"confirmation_text": join(entry.confirmation_text),
                                      **{name: getattr(entry, name).model_copy(update={"printed": join(getattr(entry, name).printed)}) for name in fields}})
             for entry in check.lines]
    merged = {}
    for key, held in words.items():
        found = []
        for word in held:
            before = found[-1] if found else None
            if before is not None and re.fullmatch(r"\d{1,3}", before.text) and re.match(r"\d{3}([.,]\d\d)?$", word.text) and word.x0 - before.x1 <= 3.5:
                found[-1] = before.model_copy(update={"text": before.text + word.text, "x1": word.x1})
            else:
                found.append(word)
        merged[key] = found
    text = [one.model_copy(update={"text": join(one.text)}) for one in on_page.text]
    return type(on_page)(text), check.model_copy(update={"lines": lines}), merged


def _rates(text: str | None, comma: bool | None) -> list[Decimal]:
    """The percentages of a discount as the answer names it, a surcharge below zero; [] for none."""
    found = []
    for part in re.split(r"(?<=%)\s*\+|\+(?=\s*\d+\s*%\s*$)|/|\ben\b|\bthen\b", text or ""):
        if (rate := _percent(part.strip() or None, comma)) is not None and rate != 0:
            found.append(rate)
    return found


def _same_time(one: str, other: str) -> bool:
    """Whether two dates as the aid writes them are the same time: equal, or a week and a day of that week."""
    if one == other:
        return True
    week, day = (one, other) if "-W" in one else (other, one)
    given = _day(day)
    if "-W" not in week or given is None:
        return False
    return week == "{0}-W{1:02d}".format(*given.isocalendar()[:2])


_PLURAL = re.compile(r"(?:nen|ken|len|sen|zen|ten|jes|en|es|s)$")


def _unit(word: str) -> str | None:
    """The unit of a word, also of a code of an electronic order ("H87" for pieces, "MTR" for metres)."""
    found = normalize_unit(word)
    return _UNIT_CODES.get(found, found) if found else None


def _packing_words(text: str) -> set[str]:
    """The words for a packing in a text, without their plural endings ("dozen" and "doos" are one)."""
    found = {one.casefold() for one in re.findall(rf"(?i)(?<![^\W\d_])({_PACKING})(?![^\W\d_])", text)}
    return {"doos" if one in ("dozen", "doosje", "doosjes") else _PLURAL.sub("", one) if len(one) > 4 else one for one in found}


_OLD_NEW = re.compile(r"(?i)(?<!\w)(?:bisher|was|oude?|alte?r?|old|previously|voorheen|neue?r?|nu|nieuwe?|now|new|jetzt)(?!\w)|->|→")


def _only_a_date(text: str) -> bool:
    """Whether a line holds one delivery time with its label and nothing else ("Levering week 47:", "Liefertermin: 20.11.2026")."""
    text = text.translate(_SPACES)
    if len(_DATE_SAID.findall(text)) != 1 or not _HEAD_DELIVERY.search(text):
        return False
    return not re.search(r"\w", re.sub(r"(?i)(?<!\w)(?:datum|date|in|op|on|per|am|vanaf|ab)(?!\w)", " ", _HEAD_DELIVERY.sub(" ", _DATE_SAID.sub(" ", text))))


def _two_times(text: str, of_document: date | None, wanted: str | None, other: set) -> bool:
    """Whether a row prints a date or a week that is another time than the wanted one; a range and its own two days are one time."""
    if wanted is None:
        return False
    ends = wanted.split("/")
    found = {_proof_date(one.group(), of_document, ends[0]) for one in _DATE_SAID.finditer(text)} - {None} - other
    return any(not any(_same_time(one, end) for end in ends) for one in found)


def _day(text: str | None) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


_SHORT_YEAR_NAME = re.compile(r"(?i)^(\d{1,2})\.?[\s-]+([^\W\d_]{3,}\.?)[\s-]+(\d\d)$")
_NO_YEAR_NAME = re.compile(r"(?i)^(\d{1,2})\.?[\s-]+([^\W\d_]{3,}\.?)$")
_NO_YEAR = re.compile(r"^(\d{1,2})[./-](\d{1,2})\.$|^(\d{1,2})[./-](\d{1,2})\.?$")
_WEEK_AFTER = re.compile(r"(?i)^(\d{1,2})\.?\s*(?:kw|woche)$|^(?:woche|kalenderwoche)\s*(\d{1,2})$")


# The day of the week before a date, in three languages; per first two letters the days it may mean (bit 0 is Monday): "di" and "do" are Dutch,
# "mi" and "mo" German, "sa" and "so" German, "za" and "zo" Dutch.
_WEEKDAY = re.compile(r"(?i)(ma(?:andag)?|di(?:nsdag|enstag)?|wo(?:ensdag)?|do(?:nderdag|nnerstag)?|vr(?:ijdag)?|za(?:terdag)?|zo(?:ndag)?|mo(?:n(?:tag|day)?)?|mi(?:ttwoch)?|"
                      r"fr(?:i(?:day)?|eitag)?|sa(?:t(?:urday)?|mstag)?|so(?:nntag)?|tue(?:s(?:day)?)?|wed(?:nesday)?|thu(?:rs(?:day)?)?|sun(?:day)?)\.?,?\s+(?=\d)")
_WEEKDAYS = {"ma": 1, "mo": 1, "di": 2, "tu": 2, "wo": 4, "mi": 4, "we": 4, "do": 8, "th": 8, "vr": 16, "fr": 16, "za": 32, "sa": 32, "zo": 64, "so": 64, "su": 64}


def _proof_date(text: str, of_document: date | None, answered: str | None = None) -> str | None:
    """The date that the proof reads in a text: as normalize_date does, and also "4-Dec-26", "49. KW", "Woche 49" and a day without its year
    ("04.12.", "4 december"): a day without a year is read as the answer's date when its day and month are those and that date lies within a year of
    the document's, else as a date of the year of the document."""
    text = text.strip().strip(",;:()")
    if (named := _WEEKDAY.match(text)) is not None:                     # "vr 20-11-2026": the date behind the day, and none when the two disagree
        behind = _proof_date(text[named.end():], of_document, answered)
        day = _day(behind) if behind and len(behind) == 10 else None
        return behind if day is None or _WEEKDAYS[named[1].casefold()[:2]] >> day.weekday() & 1 else None
    if (found := _read_date(text, of_document) or _read_date(text.rstrip("."), of_document)) is not None:
        return found
    if (week := _WEEK_AFTER.match(text.rstrip("."))) is not None:
        return _read_date(f"week {week[1] or week[2]}", of_document)
    if (short := _SHORT_YEAR_NAME.match(text)) is not None:
        month = _MONTHS.get(short[2].rstrip(".").lower())
        try:
            return date(2000 + int(short[3]), month, int(short[1])).isoformat() if month else None
        except ValueError:
            return None
    if (named := _NO_YEAR_NAME.match(text)) is not None:
        day, month = int(named[1]), _MONTHS.get(named[2].rstrip(".").lower())
    elif (figures := _NO_YEAR.match(text)) is not None:
        day, month = int(figures[1] or figures[3]), int(figures[2] or figures[4])
    else:
        return None
    if not month:
        return None
    if answered and len(answered) == 10 and (given := _day(answered)) is not None and (given.day, given.month) == (day, month) \
            and (of_document is None or abs((given - of_document).days) <= 366):
        return answered
    try:
        return date((of_document or date.today()).year, month, day).isoformat()
    except ValueError:
        return None


def _read_date(text: str, of_document: date | None) -> str | None:
    """The date, week or range that the aid reads in a text, or None; a number such as "26-10-0417" is no date."""
    try:
        found = normalize_date(text, of_document)
    except (ValueError, OverflowError):
        return None
    return None if found is not None and found[:4].isdigit() and not 1990 <= int(found[:4]) <= 2100 else found
