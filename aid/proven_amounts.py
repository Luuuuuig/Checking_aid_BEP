"""A price proven by its line total, and a transport charge.

The 100 made-up cases built for the evaluation were read through on 7 December 2026, and what the aid still handed to the buyer was
listed. Two of the causes can be taken away without a change to a frozen file, each by a check of a sum before the frozen comparison
(aid/comparison.py), as the pack size of aid/readers/pack_size.py and the combined lines of aid/combined_lines.py are: the model gives
the values with the order in hand, code checks that the numbers stand on the page and that the sums fit, and the buyer's tolerances
decide. Both are behind the setting proven_by_amounts (aid/settings.py), off by default, and aid/pipeline.py calls them after the lines
are matched and before they are compared ("A price proven by its line total, and a transport charge" there). Neither reads for the
model, and neither ever makes a difference a match: the comparison, run as it is, finds what it finds on the document they give.

A line that prints a line total and no unit price. The comparison leaves such a line's price uncompared, "total only", for a line that
prints an amount that is not its quantity or its discount, and the case goes to the buyer, though the price may be the order's to the cent.
prove_by_total(doc, po, match, text) looks at each line of a matched or a split pair that the comparison would call so (it states no price,
nothing its price rests on is marked unreadable, the order line states a price, and its text or the text line of one of its values prints an
amount) and gives it the unit price of its order line when all of these hold:
- the line states no discount (the total may be before or after it, which the step cannot tell), a quantity above zero that is not marked
  unreadable, the unit of its order line, and either no price basis or the one the order line states (the comparison reads an order line
  that states none as per one: compared_po of aid/pipeline.py gives the order as it reads it);
- the order's price times the quantity, divided by the price basis, is above zero, and the total can tell the order's price from any
  price that the comparison would find different. The supplier rounds its total to the cent, so a total allows every price per basis
  from half a cent below the total to half a cent above it, divided by the quantity and multiplied by the basis (a total of 167,40 for 6
  pieces: from 27,8992 up to but not including 27,9008). The comparison finds a price the same as the order's when both round to the
  same price at the precision it reads the order's price at (the decimals the order prints, at least two: 27,90 is every price from
  27,895 up to but not including 27,905). The step gives the order's price only when every price the total allows is one the comparison
  finds the same, so that no price it would flag is ever taken for the order's through the rounding of a total: 6 pieces at 27,90 pass,
  and 10 pieces at 45,00 per 100 do not (a total of 4,50 allows every price from 44,95 up to 45,05, and 45,04 is a difference of
  four cents per 100 that the comparison flags). The price is the order's net price as the comparison reads it (its net price, else its
  unit price less its discount);
- the total stands on the line's own row of the document: the row is the text line of the document that holds what the quantity's source
  quotes (the page and the line number the model gave only choose between two lines that hold it), and the quantity's own text stands
  there. On a searchable copy of a scan (aid/readers/ocr_text.py) that row must also have been read by text recognition at a confidence of
  at least MIN_CONFIDENCE, as the proof of a value of a scan is: a row read at less proves no total. A document without text lines, such
  as a picture without a copy, proves none;
- one of the amounts printed on that row, with two decimals as the comparison reads an amount and not the quantity or a percentage or
  after a minus sign, is the order's price times the quantity divided by the basis, rounded half up to the cent: exactly, to the cent. A
  total one cent beside it proves nothing.
The line is then given, in a new line (the document it is given is not changed), the unit price of its order line, as the comparison
reads that line's price, per the order's price basis, with the text of the total as its text, the row as its source and the origin
"amount" (DocValue.origin, as a basis that its line amount proves has), and the price basis of the order with the same origin when the
line states none. The comparison compares that price as any price and finds it the same, and the line's quantity, unit and date stay
what the document printed, so a quantity or a date that differs is a difference as ever. When a line is not given the price it keeps its
"total only" for the buyer; the record says why in words and holds the amounts printed on its row beside the order's price times the
quantity, and the pipeline shows those two on the review item (unproven_values), so that the buyer sees a total of 167,41 against
6 x 27.90 = 167.40 without a page of its own for it. The order's price is the only price the step ever gives, so no price that differs from
it is ever made a match.

A transport charge. A supplier prints its freight as a row of its own below the table, with a position, a few words and an amount, and no
quantity and no unit, while the buyer has put it on the order as a free-text line (the item code of the buyer's ERP for a free-text
line, FREE_TEXT_CODES) of quantity 1. Once the lines are paired, the comparison reads such a charge as a line with a quantity and a unit
missing on the document, an item for the supplier's question, and its price as "unknown unit conversion". settle_transport(doc, po,
match) gives a document line the quantity and the unit of its order line, with the origin "assumed" (the word the schema has for a value
that the aid supplies because the document states none), when all of these hold:
- the pair is a matched pair of one document line and one order line, as the matching gives it, whatever its basis (the step reads the
  pair; it pairs nothing: a charge that the matching leaves unpaired is not its to settle; one that the decider paired with the order's
  free-text line after the matching, aid/own_words.py, is a pair of basis "model" among the pairs it is given), and the item code of
  the order line is a free-text code;
- the order line names transport in its description (names_transport: transport, vracht, fracht, freight, carriage, verzend, versand,
  shipping, bezorg), so that a free-text line for something else is left alone, whatever the document line says (a free-text line
  "Montage" paired with a document row "Transportkosten" is not given a quantity and a unit);
- the document line states no quantity and no unit (nothing, not even a text, and nothing marked unreadable), and states a price that is
  not marked unreadable, the order line states one, and the quantity of the order line is 1 and neither it nor its unit is marked
  unreadable. An order line of two is not guessed to be confirmed twice: the charge goes to the buyer as it does without the step.
The charge's price is then compared as any price: the same, or a flag with both prices. Its date is not given: a charge that prints none
stays a point for the buyer, as the routing treats a date missing on the document, and one that prints its date is compared on it.

The records. prove_by_total gives one Total for each line it looked at and settle_transport one Charge for each charge it looked at,
whether it gave anything or not, so that the case folder says why a line was left to the buyer (aid/pipeline.py writes both as step
05_amounts, only when it has something to say). The order's price is recorded as the comparison reads it, and the arithmetic with exact
numbers: nothing is ever rounded but the sum, to the cent, as the supplier rounds its total.

Known limits. The first check reads the amounts of one text row: a total on a second row of a wrapped line, a total that a supplier prints
once for several lines and a line combined by combined_lines (the printed total is that of the sum, not of the part) are left to the buyer. A
line in packs (aid/readers/pack_size.py) is proven only after its pack size has converted it, so that its quantity and unit are the order's:
the pipeline gives this step the document as the conversion gives it. A line that prints no unit is left to the buyer when the order states
one. On a scan the total is read by text recognition: the model's own reading of it is only the quote of the row, which the proof of a value
of a scan matches against the OCR line (the prompt asks for the whole row) and then replaces by the copy's own text as the source, so a digit
that OCR misreads at a confidence of MIN_CONFIDENCE or more into exactly the order's sum, on a quote that left the total out, would be taken
for the total. FREE_TEXT_CODES (the constant of aid/own_words.py, which the pairing of lines in the supplier's own words uses as well) and
TRANSPORT_WORDS name the made-up and the buyer's own words (the made-up orders of the run print the free-text line "Transportkosten" under the
code INK); a free-text line for transport under another code, or in other words, is not settled until they name it, and a free-text line for
something else whose words begin like those of a transport ("Transportband op maat") is taken for a transport line, which only gives it the
quantity and the unit of an order line of one: its price is still compared.
"""
import re
import unicodedata
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from math import floor
from pathlib import Path

from pydantic import BaseModel

from aid.comparison import _AMOUNT, _decimals, _net, _price_values, _printed_price, _prints_an_amount
from aid.matching import MatchResult, norm_code
from aid.matching import _text as _printed_text
from aid.own_words import FREE_TEXT_CODES      # the item code of a free-text line of the buyer's ERP: the constant of own_words, the one source
from aid.readers.ocr_text import MIN_CONFIDENCE, ocr_record
from aid.readers.pdf_text import TextLine, _squash, extract_lines
from aid.schema import DocLine, DocValue, Document, SourceRef, normalize_number

_FREE_TEXT = frozenset(norm_code(code) for code in FREE_TEXT_CODES)      # those codes as norm_code gives a printed item code
# The beginnings of the words (folded: no case) that name a transport in Dutch, German and English: a word that begins with one of them
# does ("Transportkosten", "Vracht en verpakking", "Fracht und Verpackung", "Carriage", "Verzendkosten", "Versandkosten", "Shipping").
TRANSPORT_WORDS = ("transport", "vracht", "fracht", "freight", "carriage", "verzend", "versand", "shipping", "bezorg")
SANE_DIGITS = 60                            # a number of more digits is none: no document prints one, and the sums would only be slow
_MINUS_BEFORE = re.compile(r"(?:^|\s)[-\u2212]\s*$")      # " -167,40": a minus sign (also U+2212), not the hyphen of a code
_PERCENT_AFTER = re.compile(r"\s*%")                        # "5,00 %": a percentage is no amount of money


@dataclass(frozen=True)
class DocumentText:
    """The text of a document as proof against: its text lines, numbered as every reader numbers them (extract_lines), and the confidence
    that text recognition read each row of a searchable copy at; a line of a PDF with text has none, and is exact."""
    lines: tuple[TextLine, ...] = ()
    confidence: Mapping[tuple[int, int], float] = field(default_factory=dict)


class Total(BaseModel):
    """A line that prints a line total and no unit price, as prove_by_total looked at it, and what it found."""
    line_id: str                            # the line of the confirmation
    po_line_id: str                         # the order line it answers
    quantity: str | None = None             # the quantity of the line, in normal form
    price: str                              # the order's price as the comparison reads it: the net price per its own basis
    basis: str                              # the price basis the sum was worked out with: the order's, else "1"
    expected: str | None = None             # the quantity times the price over the basis, to the cent, when it can be worked out
    printed: list[str] = []                 # the amounts printed on the line's own row, as printed
    given: bool                             # the line was given the order's price
    text: str | None = None                 # the amount printed that was the sum, as printed; when the line was given its price
    source: SourceRef | None = None         # the row of the line when it was found: its page, its line and its text
    why: str | None = None                  # why the line was not given its price, in words


class Charge(BaseModel):
    """A transport charge, as settle_transport looked at it, and what it found."""
    line_id: str                            # the charge, a line of the confirmation
    po_line_id: str                         # the free-text line of the order it is paired with
    item_code: str                          # the item code of that order line
    quantity: str | None = None             # the quantity the charge was given, that of the order line, when it was
    unit: str | None = None                 # and its unit
    given: bool
    why: str | None = None                  # why the charge was given nothing, in words


# --- the text of a document ---

def document_text(path: Path) -> DocumentText:
    """The text lines of the PDF at `path` and, for a searchable copy of a scan, the confidence of each row text recognition read
    (the record beside it, ocr_record). No text for what is no PDF, cannot be read, or is a copy whose record cannot be read: a copy
    whose record is lost must not pass for a PDF with a text layer that needs no confidence."""
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        return DocumentText()
    try:
        lines = tuple(extract_lines(path))
        record = ocr_record(path)
    except Exception:
        return DocumentText()
    return DocumentText(lines, {(one.page, one.line): one.confidence for one in record.lines} if record is not None else {})


# --- the first check: a price proven by its line total ---

def prove_by_total(doc: Document, po: Document, match: MatchResult, text: DocumentText | Path | None = None,
                   left: Collection[str] = ()) -> tuple[Document, list[Total]]:
    """The confirmation `doc` with the unit price of its order line given to each line whose line total proves it (see the module
    docstring), and the record of each line that was looked at, in the order of the pairs. `po` is the order as the comparison reads it
    (compared_po), `match` the pairs of the frozen matching, and `text` the text of the document: its path, which is read when a line
    first needs it, or the text itself; none gives no proof. `left` are the ids of lines the step leaves alone, the parts of a line that
    combined_lines split, whose printed total is that of all the parts. A document that is no confirmation, and one in which no line is
    given a price, come back as they are, the very object. Neither document is changed."""
    if doc.kind != "confirmation":
        return doc, []
    order = {line.line_id: line for line in po.lines}
    place = {line.line_id: number for number, line in enumerate(doc.lines)}         # the last line of an id, as the comparison takes it
    proof = _Text(text)
    given: dict[int, DocLine] = {}
    records: list[Total] = []
    for pair in match.pairs:
        if pair.kind not in ("matched", "split") or len(pair.po_line_ids) != 1 or pair.po_line_ids[0] not in order:
            continue
        for line_id in pair.doc_line_ids:
            if line_id in place and line_id not in left and (looked := _look(po, doc, order[pair.po_line_ids[0]], doc.lines[place[line_id]], proof)):
                records.append(looked[0])
                if looked[1] is not None:
                    given[place[line_id]] = looked[1]
    if not given:
        return doc, records
    return doc.model_copy(update={"lines": [given.get(number, line) for number, line in enumerate(doc.lines)]}), records


class _Text:
    """The text of the document, read when a line first needs it."""

    def __init__(self, source: DocumentText | Path | None):
        self.source, self.loaded = source, isinstance(source, DocumentText)

    @property
    def text(self) -> DocumentText:
        if not self.loaded:
            self.source, self.loaded = (document_text(self.source) if self.source is not None else DocumentText()), True
        return self.source


def _look(po: Document, doc: Document, order: DocLine, line: DocLine, proof: _Text) -> tuple[Total, DocLine | None] | None:
    """The record of a line the comparison would call "total only" and the line given the order's price when its total proves it, else
    None in its place; None for a line the comparison would not call "total only", which the step does not look at, and for a line whose
    values no sum can be worked out from (a number that is none: the comparison finds that, and raises as it does without this step)."""
    try:
        return _look_at(po, doc, order, line, proof)
    except (ArithmeticError, TypeError, ValueError):
        return None


def _look_at(po: Document, doc: Document, order: DocLine, line: DocLine, proof: _Text) -> tuple[Total, DocLine | None] | None:
    try:
        price, own = _net(order), _net(line)
        if price is None or own is not None or not _prints_an_amount(line):
            return None
    except (InvalidOperation, ValueError):                 # a value that is no number: the comparison raises for it, as it does without this step
        return None
    if any(value.uncertain for value in (doc.currency, po.currency, *_price_values(order), *_price_values(line))):
        return None                                        # "unreadable or unverified source" comes first in the comparison
    basis = order.price_basis.value                        # None for an order line that states none
    per = Decimal(1) if basis is None else _decimal(basis)
    if per is None or per <= 0 or not price.is_finite():
        return None
    quantity = _decimal(line.quantity.value)
    places = max(2, _decimals(_printed_price(order).value))            # the precision the comparison reads the order's price at
    record = Total(line_id=line.line_id, po_line_id=order.line_id, quantity=line.quantity.value, price=_plain(price, places), basis=basis or "1",
                   given=False)
    if (why := _before_the_sum(line, order, basis, quantity)) is not None:
        record.why = why
        return record, None
    cents = _cents(Fraction(quantity) * Fraction(price) / Fraction(per))
    record.expected = _money(cents)
    formula = _formula(record)
    allowed = _allowed(quantity, per, cents)
    same = _same_as(price, places)
    if cents <= 0:
        record.why = f"the order's price times the quantity, {formula}, is not above zero"
    elif allowed[0] < same[0] or allowed[1] > same[1]:
        record.why = (f"the total cannot tell the order's price, {record.price} per {record.basis}, from a price that the comparison finds "
                      f"different: at a quantity of {record.quantity} a total of {record.expected} allows every price from {_shown(allowed[0])} "
                      f"up to but not including {_shown(allowed[1])}, and the comparison finds the same as the order's every price from "
                      f"{_shown(same[0])} up to but not including {_shown(same[1])}")
    else:
        return _on_its_row(record, line, basis, formula, cents, proof.text)
    return record, None


def _allowed(quantity: Decimal, per: Decimal, cents: int) -> tuple[Fraction, Fraction]:
    """The prices per `per` units that make a total of `cents` for `quantity` units when the total is rounded half up to the cent: the least
    price that does, and the least price that makes the next total, which is the end of the prices and no price of them."""
    return ((Fraction(cents, 100) - Fraction(1, 200)) * Fraction(per) / Fraction(quantity),
            (Fraction(cents, 100) + Fraction(1, 200)) * Fraction(per) / Fraction(quantity))


def _same_as(price: Decimal, places: int) -> tuple[Fraction, Fraction]:
    """The prices that the comparison finds the same as the order's: those that round half up, at `places` decimals, to the price the order's
    rounds to: the least of them, and the least price after them, which is the end of them and none of them."""
    scale = 10 ** places
    rounded = floor(Fraction(price) * scale + Fraction(1, 2))              # the order's price in units of the last place; it is above zero
    return Fraction(2 * rounded - 1, 2 * scale), Fraction(2 * rounded + 1, 2 * scale)


def _shown(price: Fraction) -> str:
    """A price as a decimal number for a sentence: up to six decimals, none that are zeros at the end beyond two."""
    text = f"{Decimal(price.numerator) / Decimal(price.denominator):.6f}".rstrip("0")
    whole, _, fraction = text.partition(".")
    return f"{whole}.{fraction.ljust(2, '0')}"


def _before_the_sum(line: DocLine, order: DocLine, basis: str | None, quantity: Decimal | None) -> str | None:
    """Why a line is left before any sum is worked out, in words; None when nothing speaks against it."""
    if _stated(line.discount_pct):
        return "the line states a discount, and a total may be before or after it"
    if line.quantity.uncertain:
        return "the quantity of the line is marked unreadable"
    if quantity is None:
        return "the line states no quantity" if line.quantity.value is None else "the quantity of the line is no number"
    if quantity <= 0:
        return "the quantity of the line is not above zero"
    if line.unit.value != order.unit.value:
        return f"the unit of the line, {_said(line.unit.value)}, is not the order's, {_said(order.unit.value)}"
    own = line.price_basis
    if own.doubt is not None:
        return "the price basis of the line is in doubt"
    if own.value is None and _stated(own):
        return "the line states a price basis that reads as none"
    if own.value is not None and own.value != basis:
        return f"the line states the price basis {own.value}, and the order {_said(basis)}"
    return None


def _on_its_row(record: Total, line: DocLine, basis: str | None, formula: str, cents: int,
                text: DocumentText) -> tuple[Total, DocLine | None]:
    """The line when its total stands on its own row of the text of the document and is the sum, with its record, else the record only.
    `basis` is the price basis the order line states, None when it states none."""
    if not text.lines:
        record.why = "the document has no text to prove the total against"
        return record, None
    row = _row_of(line, text)
    if row is None:
        record.why = "the row of the line cannot be found in the text of the document"
        return record, None
    record.source = SourceRef(page=row.page, line=row.line, text=row.text)
    kept = {value for one in (line.quantity, line.discount_pct) if (value := _decimal(one.value)) is not None}
    amounts = _amounts(row.text, kept)
    record.printed = [shown for shown, _ in amounts]
    if (sure := text.confidence.get((row.page, row.line))) is not None and sure < MIN_CONFIDENCE:
        record.why = f"the row of the line was read at a confidence of {sure:.2f}, below {MIN_CONFIDENCE:.2f}"
        return record, None
    found = next((shown for shown, value in amounts if value * 100 == cents), None)
    if found is None:
        record.why = (f"no amount is printed on the row of the line, and the order's price times the quantity is {formula}" if not amounts else
                      f"the amount printed on the row of the line, {record.printed[0]}, is not {formula}" if len(amounts) == 1 else
                      f"none of the amounts printed on the row of the line ({', '.join(record.printed)}) is {formula}")
        return record, None
    value = DocValue(value=record.price, text=found, source=record.source, origin="amount")
    changes = {"unit_price": value}
    if basis is not None and line.price_basis.value is None:        # the order's basis, with the origin the amount gives a basis it proves
        changes["price_basis"] = DocValue(value=basis, text=found, source=record.source, origin="amount")
    record.given, record.text = True, found
    return record, line.model_copy(deep=True, update=changes)


def _row_of(line: DocLine, text: DocumentText) -> TextLine | None:
    """The text line of the document that is the line's own row: the line of the page its quantity cites that holds the text its source
    quotes, found by the quote because a model counts the lines of a page in its own way; of two lines that hold the quote, the one whose
    number the source gives. None when no line, or no one line, holds it, or when the quantity's own text does not stand on it as a
    whole word or number."""
    quantity = line.quantity
    if quantity.source is None or not (quote := _squash(quantity.source.text)):
        return None
    holding = [one for one in text.lines if one.page == quantity.source.page and quote in _squash(one.text)]
    if len(holding) > 1:
        holding = [one for one in holding if one.line == quantity.source.line]
    if len(holding) != 1 or (quantity.text and not _stands_alone(quantity.text, holding[0].text)):
        return None
    return holding[0]


def _stands_alone(text: str, row: str) -> bool:
    """Whether a text stands on a row as a whole word or a whole number, white space and case aside: "6" stands on "... DN25 6 st 167,40" and
    not on "... DN25 st 167,40", whose "167,40" holds a 6 that is no quantity."""
    wanted = " ".join(unicodedata.normalize("NFC", text).split()).casefold()
    line = " ".join(unicodedata.normalize("NFC", row).split()).casefold()
    return bool(wanted) and re.search(r"(?<![\w.,])" + re.escape(wanted) + r"(?![\w.,])", line) is not None


def _amounts(row: str, kept: set[Decimal]) -> list[tuple[str, Decimal]]:
    """The amounts of money printed on a row, as printed and as numbers, the way the comparison reads an amount (_AMOUNT: two decimals) but
    for the quantity and the discount, which are none (`kept`), a percentage, and an amount after a minus sign."""
    found = []
    for match in _AMOUNT.finditer(row):
        if _MINUS_BEFORE.search(row[:match.start()]) or _PERCENT_AFTER.match(row[match.end():]):
            continue
        if (value := _decimal(normalize_number(match.group()))) is not None and value not in kept:
            found.append((match.group(), value))
    return found


# --- the second check: a transport charge ---

def settle_transport(doc: Document, po: Document, match: MatchResult) -> tuple[Document, list[Charge]]:
    """The confirmation `doc` with each transport charge given the quantity and the unit of its order line (see the module docstring), and
    the record of each charge that was looked at, in the order of the pairs. `po` is the order as the comparison reads it and `match` the
    pairs of the frozen matching. A document that is no confirmation, and one in which no charge is given anything, come back as they are,
    the very object. Neither document is changed."""
    if doc.kind != "confirmation":
        return doc, []
    order = {line.line_id: line for line in po.lines}
    place = {line.line_id: number for number, line in enumerate(doc.lines)}         # the last line of an id, as the comparison takes it
    given: dict[int, DocLine] = {}
    records: list[Charge] = []
    for pair in match.pairs:
        if pair.kind != "matched" or len(pair.po_line_ids) != 1 or len(pair.doc_line_ids) != 1:
            continue
        if (found := order.get(pair.po_line_ids[0])) is None or pair.doc_line_ids[0] not in place:
            continue
        line = doc.lines[place[pair.doc_line_ids[0]]]
        if norm_code(_printed_text(found.item_code)) not in _FREE_TEXT:
            continue
        if not names_transport(_printed_text(found.description)):
            continue                                       # the order line itself names transport: a supplier's words never make it so
        if _stated(line.quantity) or _stated(line.unit) or _priced(line) is None or _priced(found) is None:
            continue
        if any(value.uncertain for value in (doc.currency, po.currency, *_price_values(found), *_price_values(line))):
            continue                                       # "unreadable or unverified source" comes first in the comparison
        record = Charge(line_id=line.line_id, po_line_id=found.line_id, item_code=_printed_text(found.item_code) or "", given=False)
        quantity = _decimal(found.quantity.value)
        if found.quantity.uncertain or found.unit.uncertain:
            record.why = "the quantity or the unit of the order line is marked unreadable"
        elif quantity != 1:
            record.why = (f"the order line states a quantity of {_said(found.quantity.value)}, not 1: the charge is not guessed to be "
                          "confirmed for all of it")
        else:
            record.given, record.quantity, record.unit = True, found.quantity.value, found.unit.value
            changes = {"quantity": DocValue(value=found.quantity.value, origin="assumed")}
            if found.unit.value is not None:
                changes["unit"] = DocValue(value=found.unit.value, origin="assumed")
            given[place[line.line_id]] = line.model_copy(deep=True, update=changes)
        records.append(record)
    if not given:
        return doc, records
    return doc.model_copy(update={"lines": [given.get(number, one) for number, one in enumerate(doc.lines)]}), records


def names_transport(text: str | None) -> bool:
    """Whether a text names a transport: one of its words begins with one of TRANSPORT_WORDS, in any case."""
    if not text:
        return False
    return any(word.startswith(TRANSPORT_WORDS) for word in re.findall(r"[^\W\d_]+", unicodedata.normalize("NFC", text).casefold()))


# --- what the buyer sees of a line that was not given its price ---

def unproven_values(total: Total) -> tuple[DocValue, DocValue] | None:
    """The values a review item shows for a line that kept "total only" (aid/pipeline.py gives them to its item): the order's price times
    the quantity ("6 x 27.90 = 167.40") as the order's value, and the amounts printed on the line's row as the document's, with the row as
    their source. None when the line was given its price, or when no amount stands on its row or the sum is not known."""
    if total.given or not total.printed or total.expected is None or total.source is None:
        return None
    return DocValue(text=_formula(total)), DocValue(text=" / ".join(total.printed), source=total.source)


# --- small helpers ---

def _formula(total: Total) -> str:
    """The sum of a record in words: "6 x 27.90 = 167.40", and "500 x 4.50 / 100 = 22.50" for a price per 100."""
    per = f" / {total.basis}" if total.basis != "1" else ""
    return f"{total.quantity} x {total.price}{per} = {total.expected}"


def _decimal(text: str | None) -> Decimal | None:
    """A number in normal form as a number; None for none, for a text that is no number and for a number too long to be a quantity or a
    price (SANE_DIGITS): such a value is a reader's error, which the comparison finds."""
    if text is None:
        return None
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    exponent, digits = value.as_tuple().exponent, value.as_tuple().digits
    if not value.is_finite() or not isinstance(exponent, int) or abs(exponent) > SANE_DIGITS or len(digits) > SANE_DIGITS:
        return None
    return value


def _priced(line: DocLine) -> Decimal | None:
    """The line's net price as the comparison counts it; None when it states no price, and for a price that is no number, which the
    comparison raises for as it does without this step."""
    try:
        return _net(line)
    except (InvalidOperation, ValueError):
        return None


def _stated(value: DocValue) -> bool:
    """Whether a value is stated: it has a value or a text, or the reader marked it unreadable."""
    return value.value is not None or bool(value.text and value.text.strip()) or value.uncertain


def _said(value: str | None) -> str:
    return "none" if value is None else value


def _plain(number: Decimal, places: int) -> str:
    """A number as a plain decimal string in the normal form of aid/schema.py with the zeros at its end left off but for the first `places`
    decimals, which it keeps: 8.747000 is "8.747", 9.000 is "9.00" for the cent. The number is the same."""
    whole, _, fraction = format(number, "f").partition(".")
    fraction = fraction.rstrip("0").ljust(places, "0")
    return f"{whole}.{fraction}" if fraction else whole


def _cents(amount: Fraction) -> int:
    """An amount of money in cents, rounded half up (half away from zero), as the comparison rounds a price."""
    cents = floor(abs(amount) * 100 + Fraction(1, 2))
    return -cents if amount < 0 else cents


def _money(cents: int) -> str:
    """An amount in cents as a plain decimal string with two decimals: 16740 is "167.40"."""
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100}.{abs(cents) % 100:02d}"
