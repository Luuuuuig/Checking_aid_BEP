"""What the order and the supplier say of a value that could not be compared, side by side, and why it could not (Pair): "Order 4,80 per m ·
Leverancier 4,80 per st", under "De eenheid verschilt: m op de order, st bij de leverancier."

The comparison gives such a value a reason and no values (Uncompared of aid/comparison.py), so its point said "Prijs, regel 1" and four choices
only. The values stand in the records of the case all the same: the lines of the version of the order that the run chose, with the values entered
in Exact that took the place of its own, and the lines of the supplier as they were read. pairs_of puts the two beside each other for the page.

- Nothing is computed, converted or rounded, and no line is looked for: a pair names the lines that its finding names, as the matching paired
  them. Two order lines stand together only where the finding itself names both (a line that the supplier merged).
- A value is said as its document gives it, with what the two have to be read by: a quantity with its unit; a price per its unit, or per so
  many of it, where the documents differ in that or where it is not one; and the currency where that is what differs.
- A side that states no value says so ("geen prijs per stuk"), and so does a value that was not read with certainty; the line of the document
  as it is printed then stands under it, since a guess beside the other value would look like one that was read.
- A line is marked and quoted only where a value that is certain, or text recognition, says it is printed. The place that the reading of a scan
  gives for a value it was not sure of is a guess.

The items of a line that could not be paired (the reason "match uncertain") have no pair: their point shows its two candidate lines."""
from collections.abc import Callable, Mapping, Sequence
from html import escape
from typing import Literal

from pydantic import BaseModel

from aid.comparison import Uncompared
from aid.pipeline import CaseResult
from aid.review.i18n import STRINGS
from aid.review.line_facts import Sum
from aid.review.row_notes import FIELD_VALUES, UNPAIRED, UNVERIFIED, RowNotes
from aid.routing import findings_by_id
from aid.schema import DocLine, DocValue, Document, SourceRef

_LINE_VALUES = tuple(name for name, field in DocLine.model_fields.items() if field.annotation is DocValue)
_CURRENCY = ("different currency", "currency missing")


class Stated(BaseModel):
    """A value as one line of a document states it, with what has to stand beside it (the module docstring)."""
    value: str | None                            # in normal form, else as printed; None for a line without one beside a line that has one
    discount: str | None = None                  # the percentage off a price that the line does not state net
    currency: str | None = None
    basis: str | None = None                     # a price is per so many of its unit
    unit: str | None = None


class Side(BaseModel):
    """What one of the two documents says of the value."""
    said: Literal["given", "none", "unsure"]     # it states the value, it does not, or it was not read with certainty
    values: list[Stated] = []                    # one for each of its lines, where it is given
    pieces: bool = False                         # its lines are counted in pieces: "geen prijs per stuk"
    quotes: list[SourceRef] = []                 # the lines as printed, where the value alone would not do
    lines: list[SourceRef] = []                  # the lines as printed that the page marks


class Pair(BaseModel):
    """The two sides of a value that could not be compared, and the cause where the case holds it."""
    field: str
    order: Side
    supplier: Side
    cause: Literal["", "unit", "no_unit", "merged"] = ""
    units: list[str] = []                        # of the cause "unit": the order's and the supplier's
    order_lines: list[str] = []                  # of the cause "merged"
    clear: bool = True                           # the two sides show by themselves why they were not compared


def pairs_of(result: CaseResult, order: Document | None, reading: Document | None, entered: Mapping[tuple[str, str], str], notes: RowNotes,
             cart: bool) -> dict[str, Pair]:
    """The pair of each value of the case that could not be compared, by the id of its row on the page: the id of each review item that names
    the finding, and the finding's own. `order` is the version that the run chose and `entered` the values of Exact that took the place of its
    own, by line and field; `reading` is the supplier's document as it was read. None for a review item that shows values of its own, and none
    at all without one of the two documents."""
    if result.findings is None or order is None or reading is None:
        return {}
    pairs = {}
    for finding_id, finding in findings_by_id(result.findings).items():
        if isinstance(finding, Uncompared) and (pair := _pair(finding, order, reading, entered, notes, cart)) is not None:
            named = [item for item in result.review_items if item.finding_id == finding_id]
            pairs |= {item.item_id: pair for item in named if item.po_value is None and item.doc_value is None}
            pairs |= {} if named else {finding_id: pair}
    return pairs


def _pair(finding: Uncompared, order: Document, reading: Document, entered: Mapping[tuple[str, str], str], notes: RowNotes, cart: bool) -> Pair | None:
    if finding.reason == UNPAIRED:
        return None
    if finding.field == "required_info":
        return Pair(field=finding.field, order=_side([(None, order.incoterm, {})], finding), supplier=_side([(None, reading.incoterm, {})], finding, notes),
                    clear=order.incoterm.uncertain or reading.incoterm.uncertain)
    if finding.field not in FIELD_VALUES:
        return None
    ours = [line for line_id in finding.po_line_ids for line in order.lines if line.line_id == line_id]
    theirs = [line for line_id in finding.doc_line_ids if (line := notes.line(line_id)) is not None]
    if len(ours) < len(finding.po_line_ids) or len(theirs) < len(finding.doc_line_ids) or not ours or not theirs:
        return None                              # a record lacks a line: half of what the finding is about would look like the whole
    units = [[_sure(line.unit) for line in side] for side in (ours, theirs)]
    # the comparison reads a line of the order that states no price basis per one, and a cart as it stands (compared_po of aid/pipeline.py)
    bases = [[_sure(line.price_basis) or (None if cart else "1") for line in ours],
             [_sure(line.price_basis) if line.price_basis.doubt is None else None for line in theirs]]
    priced = all(_text(getattr(line, _name(line, "price"))) for line in theirs)          # beside no price at all, the unit of the other says nothing
    per = priced and (set(units[0]) != set(units[1]) or set(bases[0]) != set(bases[1]) or not set(bases[0]) <= {"1", None})
    money = [_sure(document.currency) if finding.reason in _CURRENCY else None for document in (order, reading)]
    sides = []
    for number, lines in enumerate((ours, theirs)):
        read = []
        for line, unit, basis in zip(lines, units[number], bases[number]):
            name = _name(line, finding.field)
            value, more = getattr(line, name), {}
            if number == 0 and (line.line_id, finding.field) in entered:
                value = DocValue(value=entered[line.line_id, finding.field])          # what Exact holds took the place of the printed value
            elif finding.field == "price" and name == "unit_price":
                more = {"discount": _sure(line.discount_pct)}
                value = value.model_copy(update={"uncertain": value.uncertain or line.discount_pct.uncertain})
            if finding.field == "price":
                more |= {"currency": money[number], **({"basis": basis, "unit": unit} if per and basis is not None else {})}
            elif finding.field == "quantity":
                more = {"unit": unit}
            read.append((line, value, more))
        sides.append(_side(read, finding, notes if number else None))
    ordered, stated = (set(side) for side in units)
    cause, named = "", []
    if finding.reason == "merged line" and len(ours) > 1:
        cause = "merged"
    elif finding.reason == "unknown unit conversion" and len(ordered) == len(stated) == 1 and None not in ordered:
        cause, named = ("no_unit", []) if None in stated else ("unit", [*ordered, *stated])
    return Pair(field=finding.field, order=sides[0], supplier=sides[1], cause=cause, units=named, order_lines=finding.po_line_ids,
                clear=finding.reason != UNVERIFIED or "unsure" in (sides[0].said, sides[1].said))


def _side(read: Sequence[tuple[DocLine | None, DocValue, dict]], finding: Uncompared, notes: RowNotes | None = None) -> Side:
    """One side from what each of its lines states: the line (None for a value of the whole document), the value, and what stands beside it.
    `notes` are those of the supplier's reading, which know what text recognition refused."""
    lines, values = [line for line, _, _ in read if line is not None], [value for _, value, _ in read]
    said = "unsure" if any(value.uncertain for value in values) else "given" if any(map(_text, values)) else "none"
    printed = [_printed(line, value, _name(line, finding.field) if line is not None else "", notes) for line, value, _ in read]
    found = list({(one.page, one.line): one for one in printed if one is not None}.values())
    doubted = finding.reason == UNVERIFIED and any(getattr(line, name).uncertain for line in lines for name in FIELD_VALUES[finding.field])
    return Side(said=said, values=[Stated(value=_text(value), **more) for _, value, more in read] if said == "given" else [],
                pieces=bool(lines) and all(line.unit.value == "pc" for line in lines), quotes=found if said != "given" or doubted else [], lines=found)


def _name(line: DocLine, field: str) -> str:
    """The value of a line that a field is about: of a price the net price where the line states one."""
    return field if field != "price" else "net_price" if line.net_price.value is not None else "unit_price"


def _text(value: DocValue) -> str | None:
    return value.value if value.value is not None else (value.text or "").strip() or None


def _sure(value: DocValue) -> str | None:
    return None if value.uncertain else value.value


def _printed(line: DocLine | None, value: DocValue, name: str, notes: RowNotes | None) -> SourceRef | None:
    """Where the line is printed that states the value, or should: by the value itself, else by the item code, the description or another
    value of its line (the module docstring says which place is no guess); None where no value of the line says it."""
    scan = notes is not None and bool(notes.ocr)
    if value.source is not None and not (scan and value.uncertain):
        return value.source
    for one in dict.fromkeys((name, *_LINE_VALUES)) if line is not None else ():
        if notes is not None and (refused := notes.refused(line.line_id, one)) is not None:
            return refused.source
        read = getattr(line, one)
        if read.source is not None and not (scan and read.uncertain):
            return read.source
    return None


# --- the words ---

def cause_text(pair: Pair | None, language: str) -> str:
    """Why the two could not be compared, in one sentence, where the case holds the cause; "" where it does not."""
    if pair is None or not pair.cause:
        return ""
    strings = STRINGS[language]
    order, supplier = (_unit(unit, strings) for unit in pair.units) if pair.units else ("", "")
    return strings[f"cause:{pair.cause}"].format(order=order, supplier=supplier, lines=" ".join(_listed(pair.order_lines, strings)))


def side_text(pair: Pair, side: Side, language: str) -> str:
    """What one side says, in words: "4,80 per m", "24,00 en 7,50", "geen prijs per stuk"."""
    return " ".join(side_parts(pair, side, language))


def side_parts(pair: Pair, side: Side, language: str) -> list[str]:
    """The words of side_text, a part for each value of the side, between which a narrow place may break them: ["24,00 en", "7,50"]."""
    strings = STRINGS[language]
    if side.said == "unsure":
        return [strings["side_unsure"]]
    none = strings["side_none:price_pc" if pair.field == "price" and side.pieces else f"side_none:{pair.field}"]
    if side.said == "none":
        return [none]
    shown = [_stated(pair.field, one, language) or none for one in side.values]
    if pair.field not in ("price", "quantity"):              # two dates or units that are the same say one thing; two amounts are two
        shown = list(dict.fromkeys(shown))
    ends = {_unit(one.unit, strings) for one in side.values}
    if pair.field == "quantity" and len(ends) == 1 and (end := next(iter(ends))) and none not in shown:
        shown = [one.removesuffix(f" {end}") for one in shown[:-1]] + shown[-1:]      # "4 en 4 st"
    return _listed(shown, strings)


def _stated(field: str, one: Stated, language: str) -> str:
    from aid.review import page
    if one.value is None:
        return ""
    strings, text = STRINGS[language], page._formed(one.value, field, language)
    if one.discount is not None:
        text = strings["side_discount"].format(price=text, discount=page._formed(one.discount.lstrip("-"), "price", language))
    text = " ".join(filter(None, (text, one.currency)))
    unit = _unit(one.unit, strings)
    if field == "price":                         # "per" is the word of both languages
        per = " ".join(filter(None, (one.basis if one.basis != "1" else "", unit)))
        return f"{text} per {per}" if one.basis is not None and per else text
    return " ".join(filter(None, (text, unit)))


def _unit(unit: str | None, strings: Mapping[str, str]) -> str:
    return strings["unit:pc"] if unit == "pc" else unit or ""


def _listed(parts: Sequence[str], strings: Mapping[str, str]) -> list[str]:
    """The parts of a list in words, each with what stands behind it: ["1,", "2 en", "3"]."""
    *first, last = parts or [""]
    return [*(f"{one}," for one in first[:-1]), *(f"{one} {strings['combined_and']}" for one in first[-1:]), last]


def pair_html(pair: Pair, language: str, quote: Callable[[SourceRef], str], total: Sum | None = None) -> str:
    """The two sides in one line of a point, "Order 24,00 · Leverancier 31,50", and under it the lines as printed of a side that states no value
    or none that is certain, as `quote` draws them. A line of which the supplier prints only the total has its sum in their place, against that
    total: "Order 3 x 64,00 = 192,00 · gelijk aan het document" (`total`, aid/review/line_facts.py)."""
    strings = STRINGS[language]

    def drawn(key: str, side: Side) -> str:
        text = escape(side_text(pair, side, language))
        said = f'{escape(strings[key])}</span> <strong>{text}</strong>' if side.said == "given" else f'{escape(strings[key])}:</span> <em>{text}</em>'
        return f'<span class="ia-point-side"><span>{said}</span>'
    quotes = "".join(quote(source) for side in (pair.order, pair.supplier) for source in side.quotes)
    if total is not None and total.order:
        end = "strong" if total.differs else "em"
        sides = (f'<span class="ia-point-side"><span>{escape(strings["point_po"])}</span> <strong>{escape(total.order)}</strong></span> '
                 f'<span class="ia-point-side"><{end}>{escape(total.short)}</{end}></span>')
    else:
        sides = f'{drawn("point_po", pair.order)} {drawn("doc_value", pair.supplier)}'
    return (f'<p class="ia-point-pair">{sides}</p>'
            + (f'<p class="ia-point-quote">{quotes}</p>' if quotes else ""))
