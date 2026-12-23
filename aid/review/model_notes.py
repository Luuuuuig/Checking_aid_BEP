"""What the AI service wrote in the check with the order in hand, for the review page (point 3 of the facts round).

The check (aid/readers/order_check.py) keeps, in step 02_order_check, the service's free answer and, for each line, a one-sentence note of
what it paired by meaning, converted, worked out or doubted. Until now the page showed none of it. This module reads the step and cleans
the words for display: control and invisible characters (Cc, Cf and the line and paragraph separators) are dropped, spaces collapse, a note
is cut at 300 characters and the free answer at 2000, with " ...". The words are never changed otherwise: they stay in the language the
service wrote (English), and the page escapes them, shows no link and no Markdown, and marks them as the words of the AI service, not
checked. They never change a point, a button, a state, a digest or an e-mail.

amounts_not_in_comparison tells which amounts with two decimals in the words are neither in the order, nor in the values of the form and of
the comparison, nor the difference, sum or product of two of those; the page shows one line when there is one. It is made to give no
false alarm: percentages, dates, article codes, a line total, the total of the document and numbers written with a point or a comma
are all known, and a doubt is no alarm."""
import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from itertools import combinations_with_replacement
from typing import NamedTuple

from aid.case import Case
from aid.review.facts_data import CaseData, decimal
from aid.schema import DocLine, DocValue, normalize_number

NOTE_LIMIT, FREE_LIMIT = 300, 2000
_ENTRY = re.compile(r"^(?:(?:po\s+)?line|regel|pos(?:ition)?\.?|item|nr\.?|no\.?|#)?\s*0*(\d+)$", re.IGNORECASE)
_AMOUNT = re.compile(r"(?<!version\s)(?<!rev\s)(?<![\w.,\-/#])(?:[€$£]\s?|(?:EUR|USD|GBP)\s?)?(\d+(?:[.,' ]\d{3})*[.,]\d{2})(?![\d]|[.,]\d|\s?(?:%|percent|procent|per cent)|[\w\-])", re.IGNORECASE)
_CENT = Decimal("0.01")


class Words(NamedTuple):
    """The words of the AI service for a case: the free answer, and the note of each line by the number the page names it by."""
    free: str
    notes: dict[str, str]                        # "po:<line>" by the order line, "doc:<n>" by the n-th line of the document -> its note
    free_words: int


def clean(text: object, limit: int) -> str:
    """A text of the service made fit to show: invisible and control characters dropped (a line break becomes a space), spaces collapsed,
    cut at `limit` characters with " ...". A text that is not text gives ""."""
    if not isinstance(text, str):
        return ""
    kept = "".join(" " if ch in "\n\r\t\u2028\u2029" else ch for ch in text if ch in "\n\r\t\u2028\u2029" or unicodedata.category(ch) not in ("Cc", "Cf"))
    kept = " ".join(kept.split())
    return kept if len(kept) <= limit else kept[:limit].rstrip() + " ..."


def read_words(case: Case) -> Words | None:
    """The free answer and the notes of the check of the case; None when the step is missing, was not used, cannot be read, or holds no
    note and no free answer (so that no empty heading shows without an AI service). A note of an entry is that of its order line (the
    numbering of check_document: "1", "Line 1", "Regel 1", "01"), and every entry that is not "missing" is also the document line of its place (check_document numbers them so)."""
    try:
        step = case.read_step("order_check")
    except (OSError, ValueError):
        return None
    if not isinstance(step, dict) or step.get("used") is not True:
        return None
    free = clean(step.get("free_answer"), FREE_LIMIT)
    notes: dict[str, str] = {}
    answer = step.get("answer")
    lines = answer.get("lines") if isinstance(answer, dict) else None
    document_line = 0
    for entry in lines if isinstance(lines, list) else []:
        if not isinstance(entry, dict):
            continue
        status, note = entry.get("status"), clean(entry.get("note"), NOTE_LIMIT)
        if status != "missing":
            document_line += 1
        if note and status != "missing":
            notes.setdefault(f"doc:{document_line}", note)
        found = _ENTRY.match(str(entry.get("po_line") or "").strip()) if status != "extra" else None
        if note and found:
            notes.setdefault(f"po:{found[1]}", note)
    if not free and not notes:
        return None
    return Words(free, notes, len(free.split()))


def amounts_in(text: str) -> list[Decimal]:
    """The amounts with two decimals that stand in a text, as numbers: not a percentage, a date, an article code or a number with more
    decimals; written with a point or a comma, with or without a thousands mark."""
    found = []
    for hit in _AMOUNT.finditer(text):
        raw = hit.group(1).replace(" ", "")
        number = decimal(normalize_number(raw))
        if number is not None:
            found.append(number)
    return found


def _money(line: DocLine) -> set[Decimal]:
    """The amounts of a line: its prices, as normal form and as printed (not its quantity, basis, discount, date or code)."""
    out = set()
    for value in (line.unit_price, line.net_price):
        for text in (value.value, value.text):
            if text is not None and (number := decimal(normalize_number(text))) is not None:
                out.add(number)
    return out


def _known(data: CaseData, form: list[dict]) -> tuple[set[Decimal], set[Decimal]]:
    """The amounts the comparison and the form know, and the quantities: the prices of the order and of the reading, the values of the
    findings of the price, the prices and amounts of the form, the total of each line (quantity times net price per basis) and the
    total of each document. Quantities are kept apart, so that a sum with a quantity or a basis of one never explains an amount."""
    known: set[Decimal] = set()
    quantities: set[Decimal] = set()
    totals = []
    for lines in (data.po_lines.values(), data.doc_lines.values()):
        total = Decimal(0)
        for line in lines:
            known |= _money(line)
            net, quantity, basis = _net_of(line), decimal(line.quantity.value), decimal(line.price_basis.value) or Decimal(1)
            if quantity is not None:
                quantities.add(quantity)
            if net is not None and quantity is not None:
                known.add(net * quantity / basis)
                total += net * quantity / basis
        totals.append(total)
    known |= set(totals)
    if data.findings is not None:
        for item in [*data.findings.flags, *data.findings.matches]:
            if item.field != "price":
                continue
            for value in ([item.po_value, item.doc_value] if hasattr(item, "po_value") else []):
                known |= _values_of(value)
            if hasattr(item, "value"):
                known |= _text_numbers(item.value)
    for entry in form:
        for key in ("unit_price", "line_total"):
            part = entry.get(key)
            if isinstance(part, dict):
                known |= _text_numbers(part.get("value")) | _text_numbers(part.get("printed"))
    return known, quantities


def _net_of(line: DocLine) -> Decimal | None:
    from aid.comparison import _net
    return _net(line)


def _values_of(value: DocValue | None) -> set[Decimal]:
    return set() if value is None else _text_numbers(value.value) | _text_numbers(value.text)


def _text_numbers(text: object) -> set[Decimal]:
    """The numbers of a value or of a text as printed: the whole text as a number, and each number inside it."""
    if not isinstance(text, str):
        return set()
    out = {number for hit in re.findall(r"\d+(?:[.,' ]\d{3})*(?:[.,]\d+)?", text) if (number := decimal(normalize_number(hit))) is not None}
    return out


def amounts_not_in_comparison(data: CaseData, words: list[str], form: list[dict] | None = None) -> list[Decimal]:
    """The amounts with two decimals in the words that are neither a value the order, the form or the comparison holds, nor the
    difference, the sum or the product of two such values (nor the total of a line or of a document); in the order they stand, each
    once. A derived amount counts when it equals the amount or, rounded half up to the cent, equals it."""
    base, quantities = _known(data, form or [])
    derived = set(base)
    for one, other in combinations_with_replacement(sorted(base), 2):
        derived |= {one + other, abs(one - other), one * other}
    derived |= {one * other for one in base for other in quantities}
    rounded = {value.quantize(_CENT, ROUND_HALF_UP) for value in derived}
    out: list[Decimal] = []
    for text in words:
        for amount in amounts_in(text):
            if amount not in derived and amount not in rounded and amount not in out:
                out.append(amount)
    return out


def form_of(case: Case) -> list[dict]:
    """The lines of the form of the check, as the step holds them; none when it cannot be read."""
    try:
        lines = case.read_step("order_check")["answer"]["lines"]
        return [line for line in lines if isinstance(line, dict)]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def note_of(words: Words | None, po_line_ids: list[str], doc_line_ids: list[str]) -> str:
    """The note of the AI service about a point: that of the document line of its finding, else that of its order line; "" for none."""
    if words is None:
        return ""
    keys = [f"doc:{int(one)}" for one in doc_line_ids if one.isdecimal()] + [f"po:{int(one)}" for one in po_line_ids if one.isdecimal()]
    return next((words.notes[key] for key in keys if key in words.notes), "")
