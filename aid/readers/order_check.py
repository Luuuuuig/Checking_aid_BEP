"""The check with the order in hand: a supplier's confirmation checked against the purchase order by a language model, in two
requests, and turned into the Document and the pairs that the comparison compares.

Why. The reader of aid/readers/supplier_llm.py lets the model copy a confirmation into fixed fields, and the aid then works out what
the copy means: the date, the price unit, the pack, which lines belong together. In the first ten cases of the evaluation run that
were handled with the aid, seven faults came up, six of them in those rules of the aid and not in what the model read; and one
confirmation, read twice within two hours, came back once with the buyer's article codes and once with the supplier's, since a
model that does not see the order cannot know which code is the buyer's. On 7 December 2026 the owner decided to turn the reading
around: the model gets the order and the task, does the check as a buyer would, and the aid's rules decide on its result.

Two requests, in this order, as the owner set it on 7 December 2026: first the model answers freely, then the aid works on its
answer.
1. The question (question_request). The model gets the order, the confirmation and one sentence, "Can you do the PO and order
   confirmation check for me?", and answers in its own words. The system prompt is aid/readers/prompts/check_order.md, two lines
   that name its part and no rule. The user text holds the sentence and the purchase order as a table: its number, its version,
   its currency, its delivery terms and its lines, as the store holds them. The document is the confirmation, a PDF. No form is
   asked: the schema holds one field, `answer`, for the model's own text.
2. The form (form_request). The aid cannot work on a free text, so a second request gives the model its own answer and asks it to
   put the result into the form of check_schema(), changing nothing of it; the confirmation goes along again, so that the model
   can copy the printed texts. The system prompt is aid/readers/prompts/check_form.md.
The first line of each prompt names its version, and VERSION the version of the check as a whole. Since v2 the form keeps `unsure`
for a line whose pairing is in doubt: in a test with a model on 7 December 2026, a remark of the supplier, another wording and a
week in place of a day made whole confirmations unsure, line by line. Such a doubt now goes into the note of the line.

The answer (Check). For each order line the model gives what the supplier confirms in the terms of that line: the quantity in the
line's unit, the net price per the line's price unit, the delivery date as a date, a week or a range, each as a value in normal
form with the printed text it was read from; the net amount of the line where the confirmation prints one; the line of the
confirmation it read them from; whether the line is confirmed or missing; and whether it is unsure. The model converts packs and
price units, takes discounts off, pairs a line in the supplier's own words, and divides a combined line over its order lines.

What the aid makes of it (check_document). One document line for each entry that is confirmed or extra, numbered from 1 in the
order of the answer, and the pairs as the model gave them: an order line with one entry is a matched pair, with several a split
pair, of basis "model"; an order line the model marks missing, or gives no entry for, is unanswered; an entry without an order
line, or with one the order does not hold, is an extra line. A line that the model marks unsure is an uncertain pair, which the
comparison leaves to the buyer. Each document line carries the order line's unit and price basis, since the model reports in
those terms. Where the model reports a price in the confirmation's own basis or for one unit instead of the order line's price
basis (in either direction: 1, 10, 100 or 1000), `_in_order_terms` puts it in the order's terms at full precision from the printed
price, using the printed line total when present to settle the printed basis and pack pricing without hiding real price differences.
A printed ISO week or date range stays a week or range when the model picks a day inside it. The delivery terms are the value of the
answer, with its printed text as the source. The comparison (aid/comparison.py) then compares the pairs as any other, and the routing
applies the buyer's tolerances: the aid handles what lies within them and the buyer gets the rest.

The checks, which are off (CHECKS). The owner saw the five checks below on 7 December 2026 and decided to drop them all: the
model's answer goes to the aid's rules as it is, and nothing in the aid catches a slip of the model. With CHECKS off, a value is
uncertain only when it is no number or no date in normal form, and a line goes to the buyer only by the model's own `unsure` or
by the buyer's tolerances. The checks stay in this module behind that switch, with their tests. They bind the model to nothing:
it reads and pairs as it sees fit. They only ask that its result agrees with what the
confirmation prints, since a model that sees the order may lean towards it (in a trial on the unseen set, an answer that gave
each order line the order's own values, with the right printed texts, hid 32 real differences from the first two checks alone).
1. Printed. On a PDF with a text layer, the printed text of a value must stand on the confirmation, white space and case aside;
   a value whose printed text stands nowhere, or that has none, is uncertain, and so is a value that is no number or no date in
   normal form. A scan has no text layer, so this check passes there.
2. The quantity. When the aid can read the printed quantity as a number, the value must be that number times the pieces in one
   unit of the supplier (`pieces_per_unit`, 1 when not given). Entries that quote the same line of the confirmation, a line the
   supplier combined from several order lines, must add up to it together.
3. The price. When the aid can read the printed price, the value must be that price less the discount, divided by the number of
   units it is for (`printed_price_per`, or else 1, 10, 100 or 1000) and by the pieces in one unit, times the price basis of the
   order line, to half a unit of the value's last decimal; or the line's printed net amount must confirm it. A price worked out of a line total (`price_from_total`) must be that total divided by the
   quantity, times the basis. And where the answer gives the line's printed net amount, the quantity times the price must be
   that amount, to half a cent for each unit priced.
4. The date. When the aid can read the printed date itself (normalize_date), the value must be what it reads, or a day that
   lies in the week or the range it reads; the line then takes the aid's own reading, so that a printed week stays a week.
A value that fails a check is uncertain: it is not compared and goes to the buyer. A printed text that the aid cannot read as a
number or a date passes checks 2 to 4, so a way of printing that the aid does not know is no obstacle.

The safe mode (the setting safety_mode, passed as `safe` from the runner through order_checker and check_confirmation to check_document; never a
global). With it on, a value that the answer relies on counts only when the aid finds it printed on the line's own row of the confirmation: the
row the answer quotes, the text lines of the same visual row, up to three lines under it that are no row of another entry, and, for a table
whose columns run over two pages, the rows of other pages that carry the entry's item code. A text stands there when its words stand there, or
when the number or the date the aid reads from it equals one on the row ("EUR 12.50" for "12,50", an ISO date for "16-11-2026"); a leading
position number, a number that is the quantity (for a price), a percentage and a date are no candidates for what they are not. A delivery date
may also stand on a line of the head that names a delivery, when the row prints no date. Beside it the checks 2 to 4 above hold, with two
relaxations (a charge row that prints no quantity: the order's one; one printed quantity for several entries that share a row), a price whose
row prints a discount or a price per 10, 100 or 1000 that the answer does not name is unproven, a currency that contradicts its own printed text
is uncertain, the unit of a line is the one its row prints after the quantity (pc, m, kg, l), and a document without a text layer proves nothing.
The mode only ever makes a value uncertain, never certain: every value it marks is listed (Unproven: the line, the field, the printed text and why),
and a line of the answer whose item code and quote stand nowhere on the page is listed too, for the pipeline (aid/pipeline.py, rules S01 to S05).

A request that fails, an answer of the form that does not follow the schema and one without lines raise ReaderError, with the
response when one came. The pipeline (aid/pipeline.py) then reads the confirmation as before, so that no case stops on the check.
"""
import json
import re
import unicodedata
from collections.abc import Callable
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field, ValidationError

from aid.matching import MatchResult, Pair
from aid.readers.llm_client import LlmClient, LlmRequest, LlmResponse, ReaderError
from aid.readers.pdf_text import TextLine, TextWord, _squash, extract_rows, find_source, page_count
from aid.schema import (_AFTER_PER, _CURRENCY_MARK, _SPACES, DocLine, DocValue, Document, SourceRef, make_strict,
                        normalize_currency, normalize_date, normalize_number)

if TYPE_CHECKING:
    from aid.readers.row_proof import Proof

PROMPT = Path(__file__).resolve().parent / "prompts" / "check_order.md"          # the question: the model answers in its own words
FORM_PROMPT = Path(__file__).resolve().parent / "prompts" / "check_form.md"     # the form: its own answer, as data
VERSION = "v3"                                   # of the check: its two prompts and the reading of the answer
QUESTION = "Can you do the PO and order confirmation check for me?"
ORDER_TEXT = ("My purchase order {number}, version {version}. Currency: {currency}. Delivery terms: {incoterm}. "
              "The unit \"pc\" means pieces and \"m\" metres.\n\n{table}")
QUESTION_TEXT = QUESTION + "\n\n" + ORDER_TEXT + "\n\nThe supplier's order confirmation is the attached document."
FORM_TEXT = ORDER_TEXT + "\n\nThe check, in the checker's own words:\n\n{answer}"
FREE_SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"], "additionalProperties": False}
COLUMNS = (("Line", "line_id"), ("Item", "item_code"), ("Description", "description"), ("Quantity", "quantity"), ("Unit", "unit"),
           ("Price", "unit_price"), ("Price per", "price_basis"), ("Delivery date", "delivery_date"))
NO_LINES = "the answer of the check holds no line"
# The checks of the module docstring. Off since the owner's decision of 7 December 2026: the model's answer goes to the rules as
# it is. Only a value that is no number or no date stays uncertain, since nothing can be compared with it.
CHECKS = False
DECIMAL_COMMA = {"nl": True, "de": True, "en": False}        # how a confirmation in each language writes its decimals
HALF_CENT = Decimal("0.005")
_BASIS_CANDIDATES = (Decimal(1), Decimal(10), Decimal(100), Decimal(1000))
_PLACEHOLDERS = frozenset({"not stated", "not specified", "none", "n/a", "na", "unknown", "niet vermeld", "nicht angegeben", "-"})
_PO_LINE_PREFIX = re.compile(r"^(?:(?:po\s+)?line|regel|pos(?:ition)?\.?|item|nr\.?|no\.?|#)\s*", re.IGNORECASE)
_CODE_TOKEN = re.compile(r"(?i)(?<![0-9])(?!(?:eur|usd|gbp)\b)[a-z]+[-_][0-9a-z-]+")
_CURRENCY_GLUE = re.compile(r"(?i)(?<![a-z])(eur|usd|gbp)(?=[-\u22120-9])")
_NO_SPACE_NUM = re.compile(
    r"(?<![0-9.,A-Za-z])"
    r"(?P<sign>[-\u2212](?:[€$£]\s*)?)?"
    r"(?P<int>[1-9][0-9]{0,2}(?P<group>[.,'])[0-9]{3}(?:(?P=group)[0-9]{3})*|[0-9]+)"
    r"(?P<frac>[.,][0-9]+)?"
    r"(?![0-9]|[.,][0-9])"
)
_COMPOUND_SEP = re.compile(r"(?<=[0-9%])\s*(?:\+|/|[\-\u2212])\s*(?=[-\u2212+]?[0-9])")

Language = Literal["nl", "de", "en"]
Status = Literal["confirmed", "missing", "extra"]


# --- the answer ---
# The docstrings and field descriptions of these models are what the model sees in the schema.

class CheckValue(BaseModel):
    """One value: in normal form, and the text on the document it was read from."""
    value: str | None = Field(
        description='Normalized form: a plain decimal number ("1042.00"), an ISO date ("2027-02-03"), an ISO week ("2027-W05"), or a date range ("2027-02-03/2027-02-05"); null when not stated.')
    printed: str | None = Field(
        description="Text as printed on the confirmation; for a value that was converted or worked out, the printed number it starts from; null when not stated.")


class CheckLine(BaseModel):
    """What the supplier confirms for one line of the order, or one line of the confirmation that answers no line of the order."""
    po_line: str | None = Field(description="The number of the order line, copied exactly from the PO Line column; null for a line that answers none.")
    status: Status = Field(description='Line status: "confirmed", "missing", or "extra".')
    confirmation_text: str | None = Field(description="The line of the confirmation, as printed.")
    page: int | None = Field(description="The page that line stands on, the first page being 1.")
    item_code: str | None = Field(description="The item code as printed on the confirmation line; of two codes, the buyer's own.")
    description: str | None = Field(description="The description as printed on the confirmation line.")
    quantity: CheckValue = Field(description="Confirmed quantity in the unit of the order line.")
    pieces_per_unit: str | None = Field(description='How many of the order\'s units one unit of the supplier holds (a box of 10: "10"); null for one.')
    unit_price: CheckValue = Field(
        description="Net price per the order line's Price per, converted before rounding; printed is the price as the confirmation prints it.")
    discount_pct: str | None = Field(description="The discount in percent that the line prints, as a number; null for none.")
    printed_price_per: str | None = Field(
        description='The number of units the confirmation\'s printed price is for ("100"), from the confirmation line, header or note (never copied from the PO); null when it is for one unit.')
    price_from_total: bool = Field(description="True when the confirmation prints no unit price and printed of unit_price is the line total.")
    line_total: CheckValue = Field(description="The net amount of the line, when printed.")
    delivery_date: CheckValue = Field(description="Confirmed delivery date, keeping ISO week or date range when the confirmation states one.")
    unsure: bool = Field(description="True only when the check cannot tell which line of the confirmation answers the order line, or says nothing about the line.")
    note: str | None = Field(description="One-sentence note of what was paired by meaning, converted, worked out, or doubted.")


class Check(BaseModel):
    """The check of a confirmation against a purchase order: the header of the confirmation and its lines."""
    language: Language | None = Field(description='Document language ("nl", "de", or "en"); null when unknown.')
    po_reference: str | None = Field(description="The number of the buyer's order that the confirmation names.")
    supplier: str | None = Field(description="The supplier name as printed on the confirmation.")
    document_date: CheckValue = Field(description="The confirmation's document date.")
    currency: CheckValue = Field(description="The confirmation's currency.")
    incoterm: CheckValue = Field(description="The confirmed delivery terms (Incoterm).")
    lines: list[CheckLine] = Field(description="One entry per order line (confirmed or missing), plus extra confirmation lines.")


class Unproven(BaseModel):
    """A value of the answer that the safe mode could not find on the confirmation: the document line (empty for a value of the head), the order
    line, the item code, the field (quantity, price, delivery_date, currency or incoterm), the printed text the answer names and why."""
    line_id: str
    po_line: str | None = None
    item_code: str | None = None
    field: Literal["quantity", "price", "delivery_date", "currency", "incoterm"]
    printed: str | None = None
    why: Literal["no row", "not on the row", "disagrees with the print", "discount or per not named", "more than one value on the row", "no text layer",
                 "cannot read", "another unit"]
    read: str | None = Field(default=None, exclude_if=lambda value: value is None)   # with a disagreement: what the assistant took for `printed`


def check_schema() -> dict:
    """The JSON schema of the model's answer: Check made strict (every object closed, every property required). A new dict at
    each call."""
    schema = Check.model_json_schema()
    make_strict(schema)
    return schema


# --- the request ---

def question_request(path: Path, po: Document) -> LlmRequest:
    """The first request: the owner's one sentence, the purchase order `po` as a table and the confirmation at `path`, for an
    answer in the model's own words. Raises ReaderError for a file that is no PDF."""
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        raise ReaderError(f"{path.name}: the check with the order in hand takes a PDF")
    return LlmRequest(system=PROMPT.read_text(encoding="utf-8"), user_text=QUESTION_TEXT.format(**_order(po)), schema=dict(FREE_SCHEMA),
                      pdf=path.read_bytes())


def form_request(path: Path, po: Document, answer: str) -> LlmRequest:
    """The second request: the model's own `answer` to the question, with the order and the confirmation once more, to be put
    into the form of check_schema()."""
    path = Path(path)
    return LlmRequest(system=FORM_PROMPT.read_text(encoding="utf-8"), user_text=FORM_TEXT.format(answer=answer, **_order(po)),
                      schema=check_schema(), pdf=path.read_bytes())


def _order(po: Document) -> dict[str, str]:
    """The purchase order as the requests give it: its header values and its lines as a table of plain text, one row to a line."""
    rows = [" | ".join(title for title, _ in COLUMNS)]
    for line in po.lines:
        cells = [line.line_id if name == "line_id" else (_shown(getattr(line, name)) or ("1" if name == "price_basis" else "")) for _, name in COLUMNS]
        rows.append(" | ".join(cells))
    return {"number": _shown(po.po_reference) or "unknown", "version": _shown(po.version_hint) or "1",
            "currency": _shown(po.currency) or "not stated", "incoterm": _shown(po.incoterm) or "not stated", "table": "\n".join(rows)}


def _shown(value: DocValue) -> str | None:
    """A value of the order as the request gives it: its normal form, else its printed text."""
    return value.value if value.value is not None else value.text


# --- the check ---

def check_confirmation(path: Path, po: Document, client: LlmClient, safe: bool = False) -> tuple[Document, MatchResult, list[LlmResponse], dict]:
    """Check the confirmation at `path` against the purchase order `po` with the model behind `client`: the question, then the
    form. Returns the Document, the pairs, the two responses, and a record of the check: {"question": the text that went out,
    "free_answer": the model's answer in its own words, "answer": that answer in the form}. Raises ReaderError when a request
    fails, when the answer of the form does not follow the schema, and when it holds no line; the error carries the response of
    the request that failed, when one came."""
    path = Path(path)
    question = question_request(path, po)
    first = client.complete(question)
    free = _own_words(first.text)
    second = client.complete(form_request(path, po, free))
    try:
        check = Check.model_validate(json.loads(second.text))
    except (ValueError, ValidationError) as error:
        raise ReaderError(f"{path.name}: the answer of the check does not follow its form: {str(error)[:300]}", second) from error
    if not check.lines:
        raise ReaderError(f"{path.name}: {NO_LINES}", second)
    unproven: list[Unproven] = []
    not_printed: list[str] = []
    unread: list[dict] = []
    changed: list[dict] = []
    faults: list[str] = []
    rows = extract_rows(path)
    text = [one.line for one in rows]
    document, match = check_document(check, po, text, safe=safe, unproven=unproven, fabricated=not_printed, unread=unread, changed=changed, faults=faults, source_file=path.name,
                                     words={(one.line.page, one.line.line): one.words for one in rows}, pages=page_count(path),
                                     reader=f"check:{client.name}:{VERSION}")
    record = {"question": question.user_text, "free_answer": free, "answer": check.model_dump(mode="json")}
    if safe:
        record |= {"safety_mode": True, "unproven": [one.model_dump(mode="json") for one in unproven], "not_printed": not_printed, "unread_rows": unread,
                   "changed_rows": changed}
        if not text:
            record["no_text"] = True                 # a document without a text layer: one point of its own (rule S05)
        if faults:
            record["faults"] = faults                # a fault of the mode: one point for the whole case (rule S05)
    return document, match, [first, second], record


def _own_words(text: str) -> str:
    """The model's answer to the question: the field `answer` of its response, or the response as it is when it is no such JSON."""
    try:
        answer = json.loads(text)["answer"]
    except (ValueError, KeyError, TypeError):
        return text
    return answer if isinstance(answer, str) else text


def order_checker(client: LlmClient, safe: bool = False) -> Callable[[Path, Document], tuple[Document, MatchResult, list[LlmResponse], dict]]:
    """The checker of a run with a model, as Deps of aid/pipeline.py takes it: check_confirmation over the client, in the safe mode when `safe`."""
    return lambda path, po: check_confirmation(path, po, client, safe)


def check_document(check: Check, po: Document, text: list[TextLine], *, safe: bool = False, unproven: list[Unproven] | None = None,
                   fabricated: list[str] | None = None, words: dict[tuple[int, int], list[TextWord]] | None = None, unread: list[dict] | None = None,
                   faults: list | None = None, changed: list[dict] | None = None, **facts) -> tuple[Document, MatchResult]:
    """The Document and the pairs of an answer (see the module docstring). `text` are the text lines of the confirmation, none for a
    scan; `facts` are the source_file, pages and reader of the Document. With `safe` the safe mode of the module docstring is on: the values
    it marks uncertain are added to the list `unproven` when one is given, and the ids of the document lines whose item code and quote
    stand nowhere on the page to the list `fabricated`, the rows that no entry read to the list `unread` (Proof.unread), and the lines that a sentence
    changes to the list `changed` (Proof.changed).
    `words` are the words of each text line with their places, by (page, line), which the proof
    of the columns of a table needs (aid/readers/row_proof.py)."""
    on_page = _Pages(text)
    comma = DECIMAL_COMMA.get(check.language)
    proof = None
    if safe:
        from aid.readers.row_proof import guarded        # imported here: that module builds on this one
        proof = guarded(faults if faults is not None else [], on_page, check, comma, words)
    document_date = _date(check.document_date, None, on_page, header=True)
    header = {"po_reference": DocValue(value=check.po_reference.strip(), text=check.po_reference) if check.po_reference else DocValue(),
              "supplier": DocValue(value=check.supplier.strip(), text=check.supplier) if check.supplier else DocValue(),
              "document_date": document_date,
              "currency": _currency(check.currency, on_page, proof),
              "incoterm": _text_value(check.incoterm, on_page, proof)}
    po_lines = {line.line_id: line for line in po.lines}
    together: dict[str, Decimal] = {}                # the quantities of the entries that quote one line of the confirmation, added up
    for entry in check.lines:
        if entry.status == "confirmed" and entry.confirmation_text:
            number = _entry_number(entry.quantity, comma)
            if number is not None:
                quoted = _squash(entry.confirmation_text)
                together[quoted] = together.get(quoted, Decimal(0)) + number
    lines: list[DocLine] = []
    answers: dict[str, list[str]] = {}
    unsure: set[str] = set()
    extra: list[str] = []
    confirmed: list[tuple] = []                      # the safe mode: (document line, entry, order line, row), for the sentences of rule S08
    for entry in check.lines:
        ordered = _find_po_line(entry.po_line, po_lines)
        if entry.status == "missing" and ordered is not None:
            continue                                 # the order line stays unanswered
        if entry.status == "missing":
            continue                                 # a missing line of no order line: nothing to keep
        line_id = str(len(lines) + 1)
        source = proof.source(entry) if proof is not None else on_page.row(entry)
        whole = together.get(_squash(entry.confirmation_text or "")) if entry.status == "confirmed" else None
        lines.append(_line(line_id, entry, ordered, source, on_page, document_date.value, comma, whole, proof))
        if proof is not None and text and ordered is None and not proof.quoted(entry) and not (entry.item_code and _stands_in(entry.item_code, on_page.words)):
            proof.fabricated.append(line_id)
        if proof is not None and ordered is not None and entry.status == "confirmed":
            confirmed.append((line_id, entry, ordered, source))
        if ordered is None or entry.status == "extra":
            extra.append(line_id)
        else:
            answers.setdefault(ordered.line_id, []).append(line_id)
            if entry.unsure:
                unsure.add(ordered.line_id)
    if proof is not None and unread is not None:
        from aid.readers.notes import _terms_pages
        unread.extend(proof.unread(po.lines, _terms_pages(text, proof.keys), document_date.value))
    if proof is not None and changed is not None:
        from aid.readers.notes import _terms_pages
        changed.extend(proof.changed(confirmed, _terms_pages(text, proof.keys), document_date.value))
    pairs = [Pair(po_line_ids=[po_id], doc_line_ids=doc_ids, basis="model", confidence=1.0, kind="split" if len(doc_ids) > 1 else "matched")
             for po_id, doc_ids in answers.items()]
    match = MatchResult(pairs=[pair for pair in pairs if pair.po_line_ids[0] not in unsure],
                        unmatched_po=[line.line_id for line in po.lines if line.line_id not in answers], extra_doc=extra,
                        uncertain=[pair.model_copy(update={"confidence": 0.5}) for pair in pairs if pair.po_line_ids[0] in unsure])
    if proof is not None:
        if unproven is not None:
            unproven.extend(proof.unproven)
        if fabricated is not None:
            fabricated.extend(proof.fabricated)
    return Document(kind="confirmation", lines=lines, **header, **facts), match


def _find_po_line(raw: str | None, po_lines: dict[str, DocLine]) -> DocLine | None:
    """Look up an entry's `po_line` in `po_lines`: exact match first, then stripped of labels/punctuation ("Line 1",
    "Regel 1", "Pos. 1", "#1", "1.") or leading-zero integer equivalence ("01" -> "1") when unique."""
    key = (raw or "").strip()
    if not key:
        return None
    if key in po_lines:
        return po_lines[key]
    stripped = _PO_LINE_PREFIX.sub("", key).strip().rstrip(".:")
    if not stripped:
        return None
    if stripped in po_lines:
        return po_lines[stripped]
    if stripped.isdigit():
        target = int(stripped)
        matches = [line for line_id, line in po_lines.items()
                   if (norm := line_id.strip().rstrip(".")) and norm.isdigit() and int(norm) == target]
        if len(matches) == 1:
            return matches[0]
    fold = stripped.casefold()
    matches = [line for line_id, line in po_lines.items() if line_id.strip().rstrip(".").casefold() == fold]
    return matches[0] if len(matches) == 1 else None


def _entry_number(given: CheckValue, comma: bool | None) -> Decimal | None:
    """Numeric value of a CheckValue, falling back to `printed` only when `value` is None or blank."""
    if given.value is None or not given.value.strip():
        return _printed(given.printed, comma)
    return _decimal(_decimal_text(given.value, comma))


def _line(line_id: str, entry: CheckLine, ordered: DocLine | None, source: SourceRef | None, on_page: "_Pages",
          document_date: str | None, comma: bool | None, whole: Decimal | None, proof: "Proof | None" = None) -> DocLine:
    """The document line of an entry: its values in the terms of the order line `ordered` (None for an extra line), each with the
    line of the confirmation as its source, and uncertain by the checks of the module docstring. `comma` says how the confirmation
    writes its decimals, and `whole` is the quantity of all the entries that quote this entry's line of the confirmation. With `proof`
    (the safe mode) a value is also uncertain unless it is found on its own row, and the unit is the one the row prints."""
    quantity = _number(entry.quantity, source, on_page, comma)
    price = _number(entry.unit_price, source, on_page, comma)
    basis = (ordered.price_basis.value if ordered is not None else None) or "1"
    total = _number(entry.line_total, source, on_page, comma)
    pieces = _whole(entry.pieces_per_unit) or Decimal(1)
    counted = whole if whole is not None else _decimal(quantity.value)
    price = _in_order_terms(entry, price, counted, basis, pieces, comma, total)
    if CHECKS and not _quantity_agrees(counted, entry.quantity.printed, pieces, comma, entry.confirmation_text):
        quantity = quantity.model_copy(update={"uncertain": True})
    if CHECKS and (not _price_agrees(entry, price, counted, basis, pieces, comma, total) or not _fits(counted, quantity, price, basis, total)):
        price = price.model_copy(update={"uncertain": True})
    delivery = _date(entry.delivery_date, source, on_page, document_date, safe=proof is not None)
    unit = DocValue(value=ordered.unit.value) if ordered is not None and ordered.unit.value else DocValue()
    if proof is not None:
        held = proof.held(entry, source)
        quantity = proof.quantity(line_id, entry, ordered, quantity, source, held, counted, pieces, comma)
        price = proof.price(line_id, entry, ordered, price, source, held, counted, basis, pieces, comma, total, quantity)
        delivery = proof.delivery(line_id, entry, ordered, delivery, source, held, document_date)
        unit = proof.unit(entry, ordered, unit, source, held, pieces)
    return DocLine(line_id=line_id, item_code=_plain(entry.item_code, source, on_page),
                   description=_plain(entry.description, source, on_page), quantity=quantity, unit=unit,
                   unit_price=price, price_basis=DocValue(value=basis) if price.value is not None else DocValue(), delivery_date=delivery)


def _format_price(amount: Decimal) -> str:
    """A converted price as a plain decimal string: at least two decimals, up to six for non-terminating quotients,
    without pointless trailing zeros beyond the cent."""
    exp = amount.as_tuple().exponent
    if isinstance(exp, int) and -exp > 6:
        amount = amount.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    trimmed = amount.normalize()
    if trimmed == 0:
        return "0.00"
    exp = trimmed.as_tuple().exponent
    if isinstance(exp, int) and -exp < 2:
        trimmed = trimmed.quantize(Decimal("0.01"))
    return format(trimmed, "f")


def _pair_matches_total(net_printed: Decimal, per_printed: Decimal, div: Decimal, counted: Decimal,
                        total_dec: Decimal, discounted: bool) -> bool:
    """Whether `counted` order units at `net_printed / per_printed / div` per unit agree with `total_dec` within half a cent
    (allowing supplier rounding of a discounted net price to 2, 3 or 4 decimals before multiplying)."""
    nets = {net_printed}
    if discounted:
        nets |= {net_printed.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP) for places in (2, 3, 4)}
    return any(abs(net / per_printed / div * counted - total_dec) <= HALF_CENT + Decimal("0.000000001") for net in nets)


def _in_order_terms(entry: CheckLine, price: DocValue, counted: Decimal | None, basis: str, pieces: Decimal,
                    comma: bool | None, total: DocValue | None = None) -> DocValue:
    """The price of an entry in the terms of the order's price basis (`per_order`), in all directions (1 <-> 10 <-> 100 <-> 1000)
    and at full precision from the printed price. Uses `line_total` when present to verify or establish the printed basis and
    box/piece pricing, handles omitted or confused `printed_price_per` and explicit or implicit `price_from_total`, and never
    converts when the given value already fits a valid order-terms interpretation or when evidence is absent or ambiguous."""
    value = _decimal(price.value)
    shown = _printed(entry.unit_price.printed, comma)
    per_order = _decimal(basis) or Decimal(1)
    if value is None or shown is None or shown <= 0 or per_order <= 0 or pieces <= 0:
        return price
    near = _near(value)
    total_dec = _decimal(total.value) if total is not None and not total.uncertain else None

    # 1. Explicit price_from_total: printed price is the line total.
    if entry.price_from_total:
        if not counted or counted <= 0:
            return price
        one = shown / counted
        target = one * per_order
        if abs(target - value) <= near:
            return price
        if abs(one - value) <= near or abs(shown - value) <= near:
            return price.model_copy(update={"value": _format_price(target)})
        return price

    factor = _net_factor(entry.discount_pct, comma)
    net_printed = shown * factor
    if net_printed <= 0:
        return price
    named = _whole(entry.printed_price_per)
    piece_divs = (Decimal(1), pieces) if pieces > 1 else (Decimal(1),)

    # 2A. line_total is present and positive: let arithmetic prove `one` (net price per 1 order unit).
    if total_dec is not None and total_dec > 0 and counted is not None and counted > 0:
        candidate_pers = tuple(dict.fromkeys(([named] if named else []) + list(_BASIS_CANDIDATES)))
        proven_ones = {
            net_printed / per_printed / div
            for per_printed in candidate_pers
            for div in piece_divs
            if _pair_matches_total(net_printed, per_printed, div, counted, total_dec, factor != 1)
        }
        if len(proven_ones) == 1:
            [one] = list(proven_ones)
            target = one * per_order
            if abs(target - value) <= near:
                return price
            unconverted = {one, net_printed}
            if pieces > 1:
                unconverted.add(net_printed / pieces)
            if named:
                unconverted.add(net_printed / named)
            if any(abs(cand - value) <= near for cand in unconverted):
                return price.model_copy(update={"value": _format_price(target)})
            return price
        # Implicit price_from_total: shown equals line_total (and no unit-price hypothesis matched total_dec).
        if not proven_ones and counted > 1 and abs(shown - total_dec) <= HALF_CENT + Decimal("0.000000001"):
            one = shown / counted
            target = one * per_order
            if abs(target - value) > near and abs(one - value) <= near:
                return price.model_copy(update={"value": _format_price(target)})
            return price

    # 2B-1. Explicit printed_price_per without a unique line_total proof.
    if named is not None:
        hyps = [net_printed / named / div for div in piece_divs]
        if any(abs(one * per_order - value) <= near for one in hyps):
            return price
        matched: set[Decimal] = set()
        for one in hyps:
            unconverted = {one}
            if named != per_order:
                unconverted.add(net_printed)
                if pieces > 1:
                    unconverted.add(net_printed / pieces)
            if any(abs(cand - value) <= near for cand in unconverted):
                matched.add(one)
        if len(matched) == 1:
            [one] = list(matched)
            return price.model_copy(update={"value": _format_price(one * per_order)})
        return price

    # 2B-2. Omitted printed_price_per (null means per 1 by schema convention, or omitted column header basis).
    unit_hyps = [net_printed / div for div in piece_divs]
    if any(abs(one * per_order - value) <= near for one in unit_hyps):
        return price
    if per_order != 1:
        matched_unit = {one for one in unit_hyps if abs(one - value) <= near}
        if len(matched_unit) == 1:
            [one] = list(matched_unit)
            return price.model_copy(update={"value": _format_price(one * per_order)})
        # Check omitted header bases (10, 100, 1000) when per-1 did not explain value.
        other_hyps = {net_printed / per_printed / div for per_printed in _BASIS_CANDIDATES[1:] for div in piece_divs}
        if any(abs(one * per_order - value) <= near for one in other_hyps):
            return price
        matched_other = {one for one in other_hyps if abs(one - value) <= near}
        if len(matched_other) == 1:
            [one] = list(matched_other)
            return price.model_copy(update={"value": _format_price(one * per_order)})
        # Implicit price_from_total when line_total was absent and shown == counted * value.
        if total_dec is None and counted is not None and counted > 1:
            one = shown / counted
            target = one * per_order
            if abs(target - value) > near and abs(one - value) <= near:
                return price.model_copy(update={"value": _format_price(target)})
    return price


def _near(value: Decimal) -> Decimal:
    """Half a unit of the last significant decimal place of a value (at least two decimals, so integers like "1" do not
    accept a 0.5 swing): how far a sum may lie from it and still give it when rounded."""
    trimmed = value.normalize()
    exp = trimmed.as_tuple().exponent
    places = max(-exp, 2) if isinstance(exp, int) else 2
    return Decimal(5).scaleb(-places - 1) + Decimal("0.000000001")


def _quantity_agrees(counted: Decimal | None, printed: str | None, pieces: Decimal, comma: bool | None, quoted: str | None) -> bool:
    """Check 2 of the module docstring: the quantity counted for a line of the confirmation is its printed quantity times the
    pieces in one unit; or, when the answer names no such number, times a whole number that the quoted line prints (a pack size
    the model used and did not name). True when the aid cannot read the printed quantity, or when no quantity is given."""
    shown = _printed(printed, comma)
    if counted is None or shown is None:
        return True
    if counted == shown * pieces:
        return True
    if shown == 0 or pieces != 1:
        return False
    times = counted / shown
    return times == times.to_integral_value() and times > 1 and re.search(rf"(?<![\w.,]){int(times)}(?![.,]?\d|[^\W_])", quoted or "") is not None


def _price_agrees(entry: CheckLine, price: DocValue, counted: Decimal | None, basis: str, pieces: Decimal, comma: bool | None,
                  total: DocValue) -> bool:
    """Check 3 of the module docstring: the price is what the confirmation prints. It agrees when the printed price, less the
    discount, divided by the number of units it is for and by the pieces in one unit (or per piece), times the price basis of the
    order line, gives it; that number of units is the one the answer names, or else 1, 10, 100 or 1000, since a model may convert
    a price per 1,000 and not name the 1,000 in a form the aid reads. It also agrees when the printed net amount of the line
    confirms it: the quantity times the price is that amount. True when the aid cannot read the printed price, when no price is
    given, and for a price out of a total whose quantity is not given."""
    value = _decimal(price.value)
    shown = _printed(entry.unit_price.printed, comma)
    per_order = _decimal(basis) or Decimal(1)
    if value is None or shown is None:
        return True
    near = _near(value)
    amount = _decimal(total.value) if not total.uncertain else None
    if amount is not None and counted:                         # the line's own printed amount settles it
        units = counted / per_order
        if abs(units * value - amount) <= HALF_CENT * max(Decimal(1), abs(units)) + HALF_CENT:
            return True
    if entry.price_from_total:
        return not counted or abs(shown / counted * per_order - value) <= near
    factor = _net_factor(entry.discount_pct, comma)
    named = _whole(entry.printed_price_per)
    piece_divs = (Decimal(1), pieces) if pieces > 1 else (Decimal(1),)
    for per_printed in ([named] if named else []) + list(_BASIS_CANDIDATES):
        for div in piece_divs:
            if per_printed and div and abs(shown * factor / per_printed / div * per_order - value) <= near:
                return True
    return False


def _printed(text: str | None, comma: bool | None = None) -> Decimal | None:
    """A printed number as the aid reads it, with the decimal mark of the confirmation's language ("1.500" is 1500 in a Dutch
    confirmation); ignores item codes ("KM-7004") and basis prefixes ("per 100: 34,75"), and never merges space-separated
    numbers ("100 250,00" is not 100250). None for no unambiguous number."""
    if not text or not text.strip():
        return None
    work = _CURRENCY_GLUE.sub(r"\1 ", text.translate(_SPACES).strip())
    work = _CODE_TOKEN.sub(" ", work)
    without_per = _AFTER_PER.sub(" ", work)
    if without_per != work:
        if not _NO_SPACE_NUM.search(without_per):
            return None
        work = without_per
    matches = list(_NO_SPACE_NUM.finditer(work))
    if not matches:
        return None
    if len(matches) == 1:
        return _decimal(normalize_number(work, comma))
    marked = [match for match in matches if match["frac"] or match["group"]]
    if len(marked) != 1:
        return None
    token = marked[0].group()
    if comma is None and _CURRENCY_MARK.search(work):
        token = "EUR " + token
    return _decimal(normalize_number(token, comma))


def _whole(text: str | None) -> Decimal | None:
    """A positive whole number that the answer names for a count of units, in normal form or as printed ("1000", "1,000",
    "100.00", "per 1.000", "1 BOX = 10 PCS"): its integer Decimal; None for none, zero, negative, or non-integral values."""
    if not text or not text.strip():
        return None
    part = text.rsplit("=", 1)[-1] if "=" in text else text
    after = list(_AFTER_PER.finditer(part))
    raw = normalize_number("€ " + (after[-1].group() if after else part))
    number = _decimal(raw)
    if number is None or number <= 0 or number != number.to_integral_value():
        return None
    return number.to_integral_value()


def _percent_part(text: str, comma: bool | None) -> Decimal | None:
    cleaned = text.strip().replace("%", "").strip()
    if not cleaned:
        return None
    plain = _decimal(cleaned)
    return plain if plain is not None else _printed(cleaned, comma)


def _percent(text: str | None, comma: bool | None = None) -> Decimal | None:
    """An effective discount in percent that the answer names: positive for discounts ("10%", "-10%", "12,5 %"), negative for
    a surcharge ("+5%" -> -5), and sequential for compound discounts ("10% + 5%" -> 14.5). None for none or unreadable."""
    if not text or not text.strip():
        return None
    raw = text.translate(_SPACES).strip()
    parts = _COMPOUND_SEP.split(raw)
    if len(parts) == 1:
        surcharge = raw.startswith("+")
        val = _percent_part(raw, comma)
        if val is None:
            return None
        mag = abs(val)
        return -mag if surcharge else mag
    factor = Decimal(1)
    for part in parts:
        surcharge = part.strip().startswith("+")
        val = _percent_part(part, comma)
        if val is None:
            return None
        mag = abs(val)
        factor *= (1 + mag / 100) if surcharge else (1 - mag / 100)
    effective = (Decimal(1) - factor) * 100
    return Decimal(format(effective.normalize(), "f")) if effective != 0 else Decimal(0)


def _net_factor(text: str | None, comma: bool | None = None) -> Decimal:
    """Net price multiplier from `discount_pct`: "10%" or "-10%" -> 0.90, "+5%" -> 1.05, "10% + 5%" -> 0.855, None -> 1."""
    pct = _percent(text, comma)
    return Decimal(1) - pct / 100 if pct is not None else Decimal(1)


class _Pages:
    """The text lines of the confirmation, to find a quoted line and to tell whether a printed text stands on it."""

    def __init__(self, text: list[TextLine]):
        self.text = text
        self.pages = {line.page for line in text}
        self.words = " ".join(" ".join(unicodedata.normalize("NFC", line.text).split()).casefold() for line in text)

    def source(self, quoted: str | None, page: int | None) -> SourceRef | None:
        """The text line that holds the quoted line: on the page given first, then on any page; None when none holds it, and on
        a scan."""
        if not quoted or not self.text:
            return None
        pages = ([page] if page in self.pages else []) + [number for number in sorted(self.pages) if number != page]
        for number in pages:
            if (found := find_source(self.text, number, quoted)) is not None:
                return SourceRef(page=found.page, line=found.line, text=found.text)
        return None

    def row(self, entry: "CheckLine") -> SourceRef | None:
        """The text line of the confirmation that an entry was read from, for the mark on the page: the line that holds its
        quoted text; else, when the model's quote is not on the page letter for letter, the one line that prints the most of the
        entry's own texts (its item code, and the printed texts of its quantity, price, amount and date) as words of their own,
        at least two of them, and more than any other line (preferring `entry.page` on a tie across pages). None when no line
        is found so, and on a scan."""
        found = self.source(entry.confirmation_text, entry.page)
        if found is not None or not self.text:
            return found
        texts = [text for text in (entry.item_code, entry.quantity.printed, entry.unit_price.printed, entry.line_total.printed,
                                   entry.delivery_date.printed) if text and text.strip()]
        scores = [(sum(_stands_in(text, line.text) for text in texts), line) for line in self.text]
        best = max((score for score, _ in scores), default=0)
        lines = [line for score, line in scores if score == best]
        if best < 2:
            return None
        if len(lines) > 1 and entry.page is not None:
            on_page = [line for line in lines if line.page == entry.page]
            if len(on_page) == 1:
                lines = on_page
        if len(lines) != 1:
            return None
        return SourceRef(page=lines[0].page, line=lines[0].line, text=lines[0].text)

    def stands(self, printed: str | None) -> bool:
        """Whether the printed text of a value stands on the confirmation, on any page: its words in their order, with any white
        space between them and without regard to case, as words of their own (no letter or digit right before or after, and a
        number not as a part of a longer number). On a scan nothing can be told, so it does; a value without a printed text does
        not."""
        if not self.text or not CHECKS:
            return True
        return _stands_in(printed, self.words)


def _stands_in(printed: str | None, text: str) -> bool:
    """Whether a printed text stands in `text`: its words in their order, with any white space between them and without regard to
    case, as words of their own (no letter or digit right before or after, and a number not as a part of a longer number)."""
    parts = unicodedata.normalize("NFC", printed or "").casefold().split()
    if not parts:
        return False
    before = r"(?<![\w.,])" if parts[0][0].isdigit() else r"(?<![^\W_])"
    after = r"(?![.,]?\d|[^\W_])" if parts[-1][-1].isdigit() else r"(?![^\W_])"
    held = " ".join(unicodedata.normalize("NFC", text).split()).casefold()
    return re.search(before + r"\s*".join(re.escape(part) for part in parts) + after, held) is not None


def _number(given: CheckValue, source: SourceRef | None, on_page: _Pages, comma: bool | None = None) -> DocValue:
    """A quantity, a price or an amount: its value as a plain decimal string; falls back to `printed` when `value` is None;
    uncertain when it is no number or when its printed text does not stand on the page. A value the answer does not give is no
    value."""
    if given.value is None and given.printed is None:
        return DocValue()
    if given.value is None or not given.value.strip():
        parsed = _printed(given.printed, comma)
        value = format(parsed, "f") if parsed is not None else None
    else:
        value = _decimal_text(given.value, comma)
    return DocValue(value=value, text=given.printed, source=source, uncertain=value is None or not on_page.stands(given.printed))


def _date(given: CheckValue, source: SourceRef | None, on_page: _Pages, document_date: str | None = None, header: bool = False,
          safe: bool = False) -> DocValue:
    """A date, a week or a range in normal form; uncertain when it is none of them, and with the checks on also when its printed
    text does not stand on the confirmation or the aid reads the printed text itself as another date (check 4 of the module
    docstring). Restores a printed week or date range when the given value is a day inside it, even with CHECKS off, and falls
    back to `printed` when `value` is None. Its source is the line of its entry; the date of the document (`header`) is looked
    up by its own printed text."""
    if given.value is None and given.printed is None:
        return DocValue()
    of_document = None
    if document_date is not None:
        try:
            of_document = date.fromisoformat(document_date)
        except ValueError:                           # a week or a range as the date of the document: no day to count from
            of_document = None
    shown = normalize_date(given.printed.strip(), of_document) if given.printed else None
    if given.value is None or not given.value.strip():
        value = shown
    else:
        value = normalize_date(given.value.strip(), of_document)
    found = source if source is not None or not header else on_page.source(given.printed, None)
    agrees = not (CHECKS or safe) or shown is None or _same_days(value, shown)
    if shown is not None and _same_days(value, shown) and (CHECKS or safe or "-W" in shown or "/" in shown):
        value = shown                                # what the confirmation prints, as the aid reads it: a week or range stays one
    return DocValue(value=value, text=given.printed, source=found, uncertain=value is None or not agrees or not on_page.stands(given.printed))


def _same_days(value: str | None, shown: str) -> bool:
    """Whether the date the answer gives agrees with the printed date as the aid reads it: the same date, week or range, or a
    day that lies in the printed week or range."""
    if value is None:
        return False
    if value == shown:
        return True
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return False
    if "/" in shown:
        first, last = (date.fromisoformat(part) for part in shown.split("/"))
        return first <= day <= last
    if "-W" in shown:
        year, week = shown.split("-W")
        return day.isocalendar()[:2] == (int(year), int(week))
    return False


def _currency(given: CheckValue, on_page: _Pages, proof: "Proof | None" = None) -> DocValue:
    """The currency of the answer; with the safe mode (`proof`) also uncertain when it contradicts its own printed text, and when the printed
    text, or a currency the page prints, is nowhere on the page."""
    if given.value is None and given.printed is None:
        return DocValue()
    if (not given.printed or not given.printed.strip()) and (given.value or "").strip().casefold() in _PLACEHOLDERS:
        return DocValue()
    value = normalize_currency(given.value or given.printed or "")
    found = DocValue(value=value, text=given.printed, source=on_page.source(given.printed, None),
                     uncertain=value is None or not on_page.stands(given.printed))
    return proof.head("currency", found, given, value) if proof is not None else found


def _text_value(given: CheckValue, on_page: _Pages, proof: "Proof | None" = None) -> DocValue:
    """The delivery terms: the value the answer gives, with its printed text as the text and the source ("CPT Breda" out of
    "Leveringsvoorwaarde: CPT Breda"). Ignores placeholder echoes like "not stated" when `printed` is None. With the checks on,
    a value that is no part of its own printed text gives way to that text. An answer with one of the two gives that one."""
    if (not given.printed or not given.printed.strip()) and (given.value or "").strip().casefold() in _PLACEHOLDERS:
        return DocValue()
    text = given.printed or given.value
    if not text or not text.strip():
        return DocValue()
    value = given.value if given.value and given.value.strip() else text
    if CHECKS and given.printed and not _stands_in(value, given.printed):
        value = text
    found = DocValue(value=value.strip(), text=text, source=on_page.source(text, None), uncertain=not on_page.stands(text))
    return proof.head("incoterm", found, given, value) if proof is not None else found


def _plain(text: str | None, source: SourceRef | None, on_page: _Pages) -> DocValue:
    """An item code or a description as printed; left out when it does not stand on the page, since nothing is compared with it."""
    if not text or not text.strip() or not on_page.stands(text):
        return DocValue()
    return DocValue(value=text.strip(), text=text, source=source)


def _decimal(text: str | None) -> Decimal | None:
    """A finite number in normal form as a Decimal; None for no text and for a text that is no finite number."""
    if text is None or not text.strip():
        return None
    try:
        number = Decimal(text.strip())
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def _decimal_text(text: str | None, comma: bool | None = None) -> str | None:
    """A finite number of the answer as a plain decimal string; None when it is no finite number."""
    if text is None or not text.strip():
        return None
    number = _decimal(text)
    if number is not None:
        return format(number, "f")
    normalized = normalize_number(text, comma)
    if normalized is None:
        return None
    parsed = _decimal(normalized)
    return format(parsed, "f") if parsed is not None else None


def _fits(counted: Decimal | None, quantity: DocValue, price: DocValue, basis: str, total: DocValue) -> bool:
    """Whether the counted quantity for the confirmation line times the price divided by the basis is the line's printed amount,
    to half a cent for each unit priced; True when one of them is missing or uncertain, since then nothing can be told."""
    if counted is None or any(value.value is None or value.uncertain for value in (quantity, price, total)):
        return True
    try:
        units = counted / Decimal(basis)
        amount = units * Decimal(price.value)
        expected = Decimal(total.value)
    except (InvalidOperation, ZeroDivisionError):
        return True
    return abs(amount - expected) <= HALF_CENT * max(Decimal(1), abs(units)) + HALF_CENT
