"""Two order lines confirmed as one line (the setting combined_lines of aid/settings.py). The step was decided on 7 December 2026, the
second day of the evaluation run, and is off by default.

A supplier may "verdichten": confirm the order lines 1 and 2 of one article on one line of its confirmation, with the sum of their
quantities. The frozen matching (aid/matching.py, rule 1) pairs a document line with an order line of an article that stands on several
order lines only when the quantity of the document line stands on no other of those order lines, so a line with the sum of two of them is
one uncertain pair with both, the comparison leaves all its fields uncompared, "match uncertain", and the case goes to the buyer, though
the article, the unit and the price all agree. aid/matching.py and aid/comparison.py were frozen for the evaluation run and were not to
change before its records were locked, so the line is made one the matching can pair, before it: the order lines of the article are its
own, each with the quantity that it has, and the line is split into one part for each of them.

split_combined(doc, po) gives the confirmation with each such line split, and a record of each split (Combined). It splits a line only
when all of these hold, and otherwise leaves the document as it is (the very object), so that the line goes to the matching as it did and
its case goes to the buyer as it does without the step:
- the document is a confirmation (a cart is the buyer's own list, whose lines no supplier combines);
- an article, a code as the matching reads it (norm_code of aid/matching.py: the value of the item code, else its text, without case and
  punctuation), stands on two or more lines of the purchase order, and on exactly one line of the document: no other line of the document
  has the code as its own, or holds it, as a whole word, in its item code (the matching would read the line as claiming the article, as it
  reads a merged line "KM-1 / KM-2", or a line "KM-1 alt"), and the line's own code is the code and is not marked uncertain;
- the quantity of the document line is a number, is not marked uncertain, and is exactly the sum of the quantities of all the order lines
  of the article, each of which states a quantity above zero that is not marked uncertain: a part of the quantity, more than the sum, or
  the sum of some of the order lines only is not a combination, and the step does not guess which order line is short;
- the unit of the document line, which is not marked uncertain, is the unit of every one of those order lines (a line and an order that
  both state none are in the same unit, as the comparison reads them);
- every one of those order lines states a price that is not marked uncertain, and it is the same price: the net price the comparison reads
  (its net price, else its unit price less its discount) is the same number on all of them, and so is the price basis, an order line that
  states none being per one, as the comparison of a confirmation reads it (compared_po of aid/pipeline.py); order lines at different
  prices, or at the same price per 1 and per 100, are not combined.
The delivery day is no condition: each part keeps the day of the line and is compared with the day of its own order line, so that a day
that suits one order line and is too late for another is a difference on that other order line only. Nor is the description.

The parts. A part is the document line as the reader gave it, a new line, with two values changed: its id and its quantity. The id is the
id of the line, a full stop and the number of the part ("1.1", "1.2"), numbered in the order of the order lines; a line of the document
that has such an id keeps it, and the part takes the first of the ids with a prime added that no line has. The quantity is the quantity
of the order line the part answers, in the unit of the line, with the text and the source of the quantity the document printed, so that
the proof of the value and the marks on the review page work as for the line itself: what is printed is the sum, the value is the part. Every
other value of the line, with its text, its source, its mark of doubt and its origin, is kept, and so is its pack size. The price of
each part is compared with its own order line as any price is, so that a price that differs from both order lines is a difference on
each of them, and the quantity, which is that of the order line, is always the same.

The record. Combined names the line (its id, its code and its unit as the reader gave them, the quantity it states, the sum) and its
parts: each with its id in the split document, the order line it answers and its quantity. aid/pipeline.py writes the records as step
04_combined, only when a line was split, so that the case folder explains the ids of the parts in the steps after it, and the review
page says of each: "regel 1 en 2 samen bevestigd op één regel".

The pairs. match_parts(doc, po, combined, decider) gives the pairs of the split document: each part is paired with the order line it
answers, as one pair of the basis "code" and the confidence 1.0, which is how rule 1 pairs a line with an order line by the quantity (one
document line, one order line, kind "matched"), and the frozen matching pairs the lines left, the lines of the document that are no part
and the order lines that no part answers. The step pairs the parts itself, and does not leave them to the matching, because rule 1 pairs
by a quantity on no other of the lines: two order lines of 15 and a line of 30 give two parts of 15, which it cannot tell apart, and it
would leave both uncertain and ask the decider about each. Parts of one article are the same in everything but the order line they answer
and the delivery day, which is compared with the day of that order line, so a pairing in the order of the order lines can change no
finding but the line a flag names. With different quantities the pairs are the very pairs that rule 1 makes. The pairs by code stand in
the order of their first order line, as the matching lists them, the parts among those the matching made itself. The decider is asked
nothing about a part, and the order lines of the parts are not candidates of any other line: they are paired already.

Known limits. The step reads the document as the reader gave it: a combined line stated in packs (boxes) is converted to the order's
unit by the pack size only after the matching (aid/readers/pack_size.py, the setting pack_size_conversion), so its unit is not the order's
and it is not split. Lines of a confirmation that confirm only some of the order lines of an article, and a confirmation that states one
article on two lines of which one is combined, stay with the buyer. A supplier that combines lines of different prices and states the
average has a line the step does not split.
"""
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel

from aid.comparison import _net
from aid.decider import Decider
from aid.matching import MatchResult, Pair, _printed, _text, _whole_word, match_lines, norm_code
from aid.schema import DocLine, DocValue, Document


class Part(BaseModel):
    """One part of a document line that was split: its id in the split document, the order line it answers and its quantity, which is
    that order line's."""
    line_id: str
    po_line_id: str
    quantity: str


class Combined(BaseModel):
    """One document line that was split (see the module docstring): the line as the reader gave it (its id, its item code as the matching
    reads it and its unit), the quantity it states, which is the sum of the quantities of its parts, and the parts, in the order of the
    order lines."""
    line_id: str
    item_code: str
    quantity: str
    unit: str | None
    parts: list[Part]

    @property
    def po_line_ids(self) -> list[str]:
        """The order lines the line was confirmed for, in the order of the order."""
        return [part.po_line_id for part in self.parts]


def split_combined(doc: Document, po: Document) -> tuple[Document, list[Combined]]:
    """The confirmation `doc` with each line that states the sum of the quantities of several lines of `po` for one article split into
    one part for each of them, and the record of each split, in the order of the lines of the document. The document comes back as it
    is, the very object, with no record, when nothing is split (see the module docstring for when a line is)."""
    if doc.kind != "confirmation":
        return doc, []
    groups: dict[str, list[DocLine]] = {}
    for order_line in po.lines:
        if code := norm_code(_text(order_line.item_code)):
            groups.setdefault(code, []).append(order_line)
    parts_of: dict[int, tuple[list[DocLine], Combined]] = {}                   # a line of the document, by its place -> its parts, its record
    taken = {line.line_id for line in doc.lines}
    for code, order_lines in groups.items():
        if len(order_lines) < 2:
            continue
        found = _lines_with(doc.lines, code, order_lines)
        if len(found) != 1:
            continue
        place, line = found[0], doc.lines[found[0]]
        if norm_code(_text(line.item_code)) == code and not line.item_code.uncertain and _fits(line, order_lines):
            parts_of[place] = _split(line, order_lines, taken)
    if not parts_of:
        return doc, []
    lines = [part for place, line in enumerate(doc.lines) for part in (parts_of[place][0] if place in parts_of else [line])]
    return doc.model_copy(update={"lines": lines}), [parts_of[place][1] for place in sorted(parts_of)]


def match_parts(doc: Document, po: Document, combined: list[Combined], decider: Decider) -> MatchResult:
    """The pairs of the lines of `doc`, a document split by split_combined, with the lines of `po` (see "The pairs" in the module
    docstring): each part with the order line it answers, then the frozen matching of the lines left. Without a record this is
    match_lines. A ValueError names a part whose line or order line the documents do not hold."""
    if not combined:
        return match_lines(doc, po, decider)
    parts = [part for record in combined for part in record.parts]
    held_doc, held_po = {line.line_id for line in doc.lines}, {line.line_id for line in po.lines}
    for part in parts:
        if part.line_id not in held_doc or part.po_line_id not in held_po:
            raise ValueError(f"the part {part.line_id} answers order line {part.po_line_id}, which the documents do not both hold")
    answered, answering = {part.po_line_id for part in parts}, {part.line_id for part in parts}
    left = match_lines(doc.model_copy(update={"lines": [line for line in doc.lines if line.line_id not in answering]}),
                       po.model_copy(update={"lines": [line for line in po.lines if line.line_id not in answered]}), decider)
    made = [Pair(po_line_ids=[part.po_line_id], doc_line_ids=[part.line_id], basis="code", confidence=1.0, kind="matched") for part in parts]
    place = {line.line_id: number for number, line in enumerate(po.lines)}
    by_code = [pair for pair in left.pairs if pair.basis == "code"]
    others = [pair for pair in left.pairs if pair.basis != "code"]
    return left.model_copy(update={"pairs": sorted(by_code + made, key=lambda pair: place[pair.po_line_ids[0]]) + others})


def _lines_with(lines: list[DocLine], code: str, order_lines: list[DocLine]) -> list[int]:
    """The places of the lines of the document that claim the article in their item code, as the matching reads a claim: the code is the
    line's own, or one of the codes the order prints for the article stands in the item code as a whole word."""
    words = [_whole_word(printed) for order_line in order_lines if (printed := _printed(order_line.item_code))]
    return [place for place, line in enumerate(lines)
            if norm_code(_text(line.item_code)) == code or any(word.search(_printed(line.item_code) or "") for word in words)]


def _fits(line: DocLine, order_lines: list[DocLine]) -> bool:
    """Whether the document line states the sum of the quantities of the order lines, in the unit of them all, which all have the same
    price per the same price basis: the conditions of the module docstring that look at quantities, units and prices."""
    if any(value.uncertain for value in (line.quantity, line.unit)):
        return False
    read = [(one.quantity, one.unit, one.unit_price, one.net_price, one.discount_pct, one.price_basis) for one in order_lines]
    if any(value.uncertain for values in read for value in values):
        return False
    try:
        total, quantities = _number(line.quantity), [_number(one.quantity) for one in order_lines]
        prices = {(_net(one), one.price_basis.value or "1") for one in order_lines}
    except InvalidOperation:                                                   # a value that is no number in normal form: not guessed at
        return False
    if total is None or None in quantities or any(quantity <= 0 for quantity in quantities) or sum(quantities) != total:
        return False
    if {one.unit.value for one in order_lines} != {line.unit.value}:
        return False
    return len(prices) == 1 and next(iter(prices))[0] is not None


def _number(value: DocValue) -> Decimal | None:
    """The value as a finite number; None when it has none. InvalidOperation for a value that is no number in normal form."""
    if value.value is None:
        return None
    number = Decimal(value.value)
    return number if number.is_finite() else None


def _split(line: DocLine, order_lines: list[DocLine], taken: set[str]) -> tuple[list[DocLine], Combined]:
    """The parts of a line, one for each order line, in the order of the order lines, and the record. `taken` holds the ids of the lines
    of the document and the parts made so far, and gets the ids of these parts."""
    parts, record = [], []
    for number, order_line in enumerate(order_lines, 1):
        part_id = f"{line.line_id}.{number}"
        while part_id in taken:
            part_id += "'"
        taken.add(part_id)
        source = line.quantity.source.model_copy() if line.quantity.source is not None else None
        quantity = DocValue(value=order_line.quantity.value, text=line.quantity.text, source=source)
        parts.append(line.model_copy(deep=True, update={"line_id": part_id, "quantity": quantity}))
        record.append(Part(line_id=part_id, po_line_id=order_line.line_id, quantity=order_line.quantity.value))
    return parts, Combined(line_id=line.line_id, item_code=_text(line.item_code) or "", quantity=line.quantity.value, unit=line.unit.value,
                           parts=record)
