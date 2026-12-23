"""The safe mode on the reading path: the proof of the check with the order in hand (aid/readers/row_proof.py), held against the Document that the
LLM reader made (aid/readers/supplier_llm.py).

The reading path checks that a value stands on the line it cites, not that it stands in the right field, that no line was left out, or that a sentence
changes a line. prove() turns the Document into the entries the proof takes: one for each document line, quoting the text line that most of its
values cite, with the order line that the matching paired it with, and one "missing" entry for each order line that no document line was paired
with. It gives back the Document with each value that is not proven marked uncertain (rule S01), and what the other rules of aid/safe_mode.py need:
the lines that stand nowhere on the page (S03), the rows that no line read (S06), the lines a sentence changes (S08) and whether the document has no
text to hold anything against (S05). This path has no note of the service, so rule S07 has nothing to work with.

Not judged: a value that a pack size converted or that a line amount proved (its origin says so), a line that was split over several order lines, and
the searchable copy of a scan, whose values the text recognition proves already; no rows of such a copy are looked at either, since recognised text
gives too many rows that look unread."""
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

from aid.matching import MatchResult
from aid.readers.notes import _terms_pages
from aid.readers.ocr_text import ocr_record
from aid.readers.order_check import Check, CheckLine, CheckValue, _Pages, _decimal
from aid.readers.pdf_text import extract_rows
from aid.readers.row_proof import Proof
from aid.schema import DocLine, DocValue, Document, SourceRef

_QUOTED = ("item_code", "quantity", "unit_price", "net_price", "delivery_date", "description")
_DERIVED = ("pack", "amount", "assumed")           # origins of a value that was not read as printed
_NONE = CheckValue(value=None, printed=None)


def prove(doc: Document, po: Document, match: MatchResult, path: Path, judged: set[str]) -> tuple[Document, dict]:
    """`doc` with the values that are not proven marked uncertain, and the record of the safe mode: "unproven", "not_printed", "unread_rows",
    "changed_rows", "answer_lines" and "no_text", as the check with the order in hand records them. `po` is the order as the case compares it,
    `match` the pairs, `path` the case's document and `judged` the ids of the lines as the reader gave them (a line split after the reading is none)."""
    record = {"unproven": [], "not_printed": [], "unread_rows": [], "changed_rows": [], "answer_lines": [], "no_text": False}
    pdf = Path(path).suffix.lower() == ".pdf"
    if pdf and ocr_record(Path(path)) is not None:
        return doc, record                                              # the searchable copy of a scan: its own proof stands
    rows = extract_rows(path) if pdf else []
    if not rows:
        record["no_text"] = True
        return doc, record
    text = [one.line for one in rows]
    on_page = _Pages(text)
    lines = {(one.page, one.line): one.text for one in text}
    po_lines = {line.line_id: line for line in po.lines}
    paired = {doc_id: pair.po_line_ids[0] for pair in [*match.pairs, *match.uncertain] for doc_id in pair.doc_line_ids}
    entries = {line.line_id: _entry(line, paired.get(line.line_id), lines) for line in doc.lines if line.line_id in judged}
    answered = {po_id for pair in [*match.pairs, *match.uncertain] for po_id in pair.po_line_ids}
    missing = [_missing(line) for line in po.lines if line.line_id not in answered]
    comma = _comma(doc)
    proof = Proof(on_page, Check.model_construct(lines=[*entries.values(), *missing]), comma, {(one.line.page, one.line.line): one.words for one in rows})
    day = doc.document_date.value
    proven, confirmed = [], []
    for line in doc.lines:
        entry = entries.get(line.line_id)
        if entry is None:
            proven.append(line)
            continue
        ordered = po_lines.get(entry.po_line or "")
        source = proof.source(entry)
        code = (entry.item_code or "").strip()
        if ordered is None and not proof.quoted(entry) and not (code and code.casefold() in on_page.words):
            record["not_printed"].append(line.line_id)
        if ordered is not None:
            confirmed.append((line.line_id, entry, ordered, source))
            record["answer_lines"].append({"doc_id": line.line_id, "status": "confirmed", "note": None})
            line = _judged(proof, line, entry, ordered, source, comma, day)
        proven.append(line)
    terms = _terms_pages(text, proof.keys)
    record["unread_rows"] = proof.unread(po.lines, terms, day)
    record["changed_rows"] = proof.changed(confirmed, terms, day)
    head = {}
    for field in ("currency", "incoterm"):
        found = getattr(doc, field)
        if found.value is not None and found.origin not in _DERIVED:
            head[field] = proof.head(field, found, CheckValue(value=found.value, printed=found.text), found.value)
    record["unproven"] = [one.model_dump(mode="json") for one in proof.unproven]
    return doc.model_copy(update={"lines": proven, **head}), record


def _judged(proof: Proof, line: DocLine, entry: CheckLine, ordered: DocLine, source: SourceRef | None, comma: bool | None, day: str | None) -> DocLine:
    """A paired line with its quantity, price and delivery date judged by the proof."""
    held = proof.held(entry, source)
    update = {}
    counted = _decimal(line.quantity.value) if line.quantity.value else None
    if line.quantity.origin not in _DERIVED:
        update["quantity"] = proof.quantity(line.line_id, entry, ordered, line.quantity, source, held, counted, Decimal(1), comma)
    field = "net_price" if line.net_price.value is not None else "unit_price"
    price = getattr(line, field)
    if price.origin not in _DERIVED and line.quantity.origin != "pack" and entry.unit_price.value is not None:
        basis = line.price_basis.value or "1"
        found = proof.price(line.line_id, entry, ordered, price.model_copy(update={"value": entry.unit_price.value}), source, held, counted, basis,
                            Decimal(1), comma, DocValue(), line.quantity)
        if found.uncertain and not price.uncertain:
            update[field] = price.model_copy(update={"uncertain": True})
    if line.delivery_date.origin not in _DERIVED:
        update["delivery_date"] = proof.delivery(line.line_id, entry, ordered, line.delivery_date, source, held, day)
    return line.model_copy(update=update)


def _entry(line: DocLine, po_line: str | None, lines: dict[tuple[int, int], str]) -> CheckLine:
    """The entry of a document line: what the check with the order in hand would answer for it, with the values as this path read them."""
    cited = Counter((value.source.page, value.source.line) for name in _QUOTED
                    if (value := getattr(line, name)).source is not None and (value.source.page, value.source.line) in lines)
    at = cited.most_common(1)[0][0] if cited else None
    price, shown = line.net_price if line.net_price.value is not None else line.unit_price, None
    value = price.value
    if line.net_price.value is None and value is not None and line.discount_pct.value is not None:       # a gross price and its discount
        value = format((Decimal(value) * (1 - abs(Decimal(line.discount_pct.value)) / 100)).quantize(Decimal("0.0001")).normalize(), "f")
    shown = price.text
    basis = line.price_basis.value if line.price_basis.value not in (None, "1") else None
    return CheckLine.model_construct(
        po_line=po_line, status="confirmed" if po_line is not None else "extra", confirmation_text=lines[at] if at else None, page=at[0] if at else None,
        item_code=line.item_code.text or line.item_code.value, description=line.description.text or line.description.value,
        quantity=CheckValue(value=line.quantity.value, printed=line.quantity.text), pieces_per_unit=None, unit_price=CheckValue(value=value, printed=shown),
        discount_pct=line.discount_pct.value, printed_price_per=basis, price_from_total=False, line_total=_NONE,
        delivery_date=CheckValue(value=line.delivery_date.value, printed=line.delivery_date.text), unsure=False, note=None)


def _missing(line: DocLine) -> CheckLine:
    """The entry of an order line that no document line answers, so that a row with its item code counts as that line's."""
    return CheckLine.model_construct(
        po_line=line.line_id, status="missing", confirmation_text=None, page=None, item_code=line.item_code.value, description=line.description.value,
        quantity=_NONE, pieces_per_unit=None, unit_price=_NONE, discount_pct=None, printed_price_per=None, price_from_total=False, line_total=_NONE,
        delivery_date=_NONE, unsure=False, note=None)


def _comma(doc: Document) -> bool | None:
    """Whether the document writes its decimals with a comma, by the texts of its prices; None when they do not say."""
    texts = [value.text for line in doc.lines for value in (line.unit_price, line.net_price) if value.text]
    comma = sum(bool(re.search(r"\d,\d{1,4}(?!\d)", text)) for text in texts)
    point = sum(bool(re.search(r"\d\.\d{1,2}(?!\d)", text)) for text in texts)
    return None if comma == point else comma > point
