"""The lines of a point that has no values of its own, and the sum that can be made of them (point 2 of the facts round).

A point of "total only", "unit conversion unknown", "merged line" and the other reasons that leave a value uncompared shows a label and nothing
else; what the two documents say of it stands in aid/review/pairs.py. This module gives the buyer the order's line and the supplier's line
(marked on the documents by aid/review/app.py, which asks marked_lines which lines), and, where a sum can be made, the sum, as a whole
sentence and in the few words of the point: a line that prints only a total (quantity times the order's price against the printed total), and
a merged line (the supplier's quantity times its price against the order lines added up). The arithmetic is Decimal and exact, without a
tolerance: equal says equal, and anything else says the difference. A line that cannot be found gives nothing, and so does a total on the
line that cannot be told from the other amounts on it. Nothing is asked of a model, and no sentence changes a route or a button. A match
that is uncertain is not handled here: the point of an unpaired line draws its candidate lines itself (aid/review/page.py)."""
import re
from decimal import Decimal
from html import escape
from typing import NamedTuple

from aid.comparison import Flag, Uncompared, _net
from aid.review.facts_data import CaseData, decimal, shown, whole
from aid.schema import DocLine, DocValue, normalize_number

_AMOUNT = re.compile(r"(?<![\d.,])\d+(?:[.,']\d{3})*[.,]\d{2}(?![\d.,])")     # an amount with two decimals, as the comparison finds it


class Sum(NamedTuple):
    """The sum of a point: the whole sentence, its few words, whether the two differ, and of a line that prints only a total the sum of the
    order, which stands beside those words."""
    sentence: str
    short: str
    differs: bool
    order: str = ""


class Lines(NamedTuple):
    """What a point says of its lines: the sum (None when none can be made) and the HTML of the two lines for the fold."""
    total: Sum | None
    html: str


def shows_lines(finding: Flag | Uncompared | None) -> bool:
    """Whether the point of this finding shows its lines: an uncompared item other than "match uncertain" (the block of the unpaired line
    draws those), and a flag whose document states no value."""
    if isinstance(finding, Uncompared):
        return finding.reason != "match uncertain" and bool(finding.po_line_ids or finding.doc_line_ids)
    return isinstance(finding, Flag) and finding.doc_value is None and bool(finding.po_line_ids) and finding.field != "line_presence"


def marked_lines(data: CaseData) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """For the marks on the documents: the first item of each document line and of each PO line of the points that show their lines
    (shows_lines), as (item id, line id), the supplier's lines first."""
    doc, po = {}, {}
    for item_id, (item, finding) in data.items.items():
        if not shows_lines(finding) or not isinstance(finding, Uncompared):      # a flag with a PO value is marked by its own source
            continue
        for line_id in finding.doc_line_ids:
            doc.setdefault(line_id, item_id)
        for line_id in finding.po_line_ids:
            po.setdefault(line_id, item_id)
    return [(item_id, line_id) for line_id, item_id in doc.items()], [(item_id, line_id) for line_id, item_id in po.items()]


def lines_of(data: CaseData, item_id: str, strings: dict[str, str], language: str) -> Lines | None:
    """The lines of a point and the sum of them, in the language; None for a point that shows none."""
    found = data.items.get(item_id)
    finding = found[1] if found else None
    if not shows_lines(finding):
        return None
    po = [data.po_lines[one] for one in finding.po_line_ids if one in data.po_lines]
    doc = [data.doc_lines[one] for one in finding.doc_line_ids if one in data.doc_lines]
    rows = "".join(f'<dt>{escape(strings[side])}</dt><dd>{line_html(line, strings)}</dd>' for side, lines in (("po_value", po), ("doc_value", doc))
                   for line in lines)
    html = f'<dl class="ia-p25-lines">{rows}</dl>' if rows else ""
    try:
        total = _sum(finding, po, doc, strings, language)
    except (ArithmeticError, ValueError):
        total = None
    return Lines(total, html) if html or total else None


def line_html(line: DocLine, strings: dict[str, str]) -> str:
    """A line as the lists of the point draw it: "regel 1: Terugslagklep DN20", then its item code, quantity and unit, price and
    discount as printed, each value in a span that does not break. Escaped."""
    def text(value: DocValue) -> str:
        return (value.text or value.value or "").strip()
    amount = " ".join(part for part in (text(line.quantity), text(line.unit)) if part)
    values = " · ".join(f'<span class="ia-p25-value">{escape(value)}</span>'
                        for value in (text(line.item_code), amount, text(line.unit_price), text(line.discount_pct)) if value)
    head = " ".join(part for part in (f"{strings['line_word']} {line.line_id}:", text(line.description)) if part)
    return escape(head) + ("<br>" if text(line.description) and values else " " if values else "") + values


def _sum(finding: Flag | Uncompared, po: list[DocLine], doc: list[DocLine], strings: dict[str, str], language: str) -> Sum | None:
    reason = finding.reason if isinstance(finding, Uncompared) else ""
    if reason == "total only" and len(po) == 1 and len(doc) == 1:
        return _total_only(po[0], doc[0], strings, language)
    if reason == "merged line" and len(doc) == 1 and len(po) >= 2:
        return _merged(po, doc[0], strings, language)
    return None


def printed_amounts(line: DocLine) -> set[Decimal]:
    """The amounts with two decimals that the line prints, in the text of its values and on the text line they stand on, but its
    quantity and its discount (as the comparison looks for a total)."""
    values = [value for name, value in line if isinstance(value, DocValue)]
    texts = {text for value in values for text in (value.text, value.source.text if value.source else None) if text}
    own = {decimal(value.value) for value in (line.quantity, line.discount_pct) if value.value is not None}
    found = set()
    for text in texts:
        for hit in _AMOUNT.finditer(text):
            amount = decimal(normalize_number(hit.group()))
            if amount is not None and amount not in own:
                found.add(amount)
    return found


def _total(line: DocLine, quantity: Decimal | None = None) -> Decimal | None:
    """The amount of a line as its quantity and its net price give it, per its price basis."""
    net, basis = _net(line), decimal(line.price_basis.value) or Decimal(1)
    quantity = quantity if quantity is not None else decimal(line.quantity.value)
    return None if net is None or quantity is None else net * quantity / basis


def _total_only(po: DocLine, doc: DocLine, strings: dict[str, str], language: str) -> Sum | None:
    """The order's price times the supplier's quantity against the total the supplier's line prints."""
    quantity, net = decimal(doc.quantity.value) or decimal(po.quantity.value), _net(po)
    basis = decimal(po.price_basis.value) or Decimal(1)
    if quantity is None or net is None:
        return None
    expected = net * quantity / basis
    sum_text = f"{whole(quantity, language)} x {shown(net, language, None)} = {shown(expected, language)}"
    amounts = printed_amounts(doc)
    if expected in {amount.quantize(Decimal("0.01")) for amount in amounts}:
        return Sum(strings["lines_total_equal"].format(sum=sum_text), strings["sum_same"], False, sum_text)
    if len(amounts) == 1:
        printed = next(iter(amounts))
        said = {"printed": shown(printed, language), "diff": shown(abs(expected - printed), language)}
        return Sum(strings["lines_total_differs"].format(sum=sum_text, **said), strings["sum_differs"].format(**said), True, sum_text)
    return None


def _merged(po: list[DocLine], doc: DocLine, strings: dict[str, str], language: str) -> Sum | None:
    """The supplier's quantity times its price against the order lines it covers, each quantity times its price, added up."""
    mine, parts = _total(doc), [(one, _total(one)) for one in po]
    quantity, net = decimal(doc.quantity.value), _net(doc)
    if mine is None or quantity is None or net is None or any(total is None for _, total in parts):
        return None
    basis = decimal(doc.price_basis.value) or Decimal(1)
    theirs = sum(total for _, total in parts)
    left = f"{whole(quantity, language)} x {shown(net, language, None)}" + (f" / {whole(basis, language)}" if basis != 1 else "") + f" = {shown(mine, language)}"
    right = " + ".join(f"{whole(decimal(one.quantity.value), language)} x {shown(_net(one), language, None)}" for one, _ in parts) + f" = {shown(theirs, language)}"
    verdict = strings["lines_equal"] if mine == theirs else strings["lines_diff"].format(diff=shown(abs(mine - theirs), language))
    short = (strings["sum_lines_same"].format(total=shown(mine, language)) if mine == theirs else
             strings["sum_lines_differs"].format(diff=shown(abs(mine - theirs), language), doc=shown(mine, language), po=shown(theirs, language)))
    return Sum(strings["lines_merged"].format(doc=left, po=right, verdict=verdict), short, mine != theirs)
