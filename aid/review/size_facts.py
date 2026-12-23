"""The size of a difference, as one line on a point of the review page (point 1 of the facts round), and the exact price a supplier prints.

A price: the difference in money per price basis and in percent of the order's price, the difference on the line, and which limit it
passes, with the limits the run was made with (aid/review/facts_data.py). A price that the document prints per 100, or with a discount, or
that the comparison rounded, also says what is printed. A delivery date: the days later or earlier, and by how many days it passes the last
day the aid takes over by itself (the order's day plus the lead time of the supplier plus the margin; a date is compared on the last day it
covers). A quantity: the difference. Everything is made with Decimal and compared exactly, with the same multiplied-out tests as the
routing; nothing is asked of a model and nothing is written. exact_doc_price is also what the close writes on "Overnemen" when the
comparison's rounded price is not the price the document states (aid/review/close.py); the comparison itself is called and not changed.
A range of days is written with "t/m" ("to"), never with a slash."""
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple

from aid.comparison import Flag, _net, date_span
from aid.review.facts_data import CaseData, decimal, first_line, percent, shown, unit_word, whole
from aid.schema import DocLine

_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_WEEK = re.compile(r"\d{4}-W\d{2}")


class Size(NamedTuple):
    """What a point says of the size of its difference: one line, the lines for the fold, and the value the supplier states when the
    comparison rounded it (None when the rounded one is right)."""
    line: str
    fold: list[str]
    doc_value: str | None


def exact_doc_price(po_line: DocLine | None, doc_line: DocLine | None) -> Decimal | None:
    """The document line's net price per the PO line's price basis, not rounded (the comparison rounds it to the cents of the order);
    the net price as it stands when the order line states no basis. None when either line is missing, the document states no price, or
    exactly one of the lines states a basis (the comparison does not compare such a price either)."""
    if po_line is None or doc_line is None:
        return None
    net, basis, own = _net(doc_line), po_line.price_basis.value, doc_line.price_basis.value
    basis = "1" if basis is None and own is not None else basis             # as the comparison reads a confirmation (compared_po)
    if net is None or (basis is None) != (own is None):
        return None
    return net if basis is None else net * Decimal(basis) / Decimal(own)


def stands_for(exact: Decimal, flag: Flag) -> bool:
    """Whether an exact price is the price the flag shows: rounded half up to the decimals of the flag's values, two at least, it is the
    flag's document value. A price of another line, or of a box where the flag compared a piece, never is."""
    shown_value = decimal(flag.doc_value.value) if flag.doc_value is not None else None
    if shown_value is None:
        return False
    places = max(2, *(-value.as_tuple().exponent for value in (shown_value, decimal(flag.po_value.value) if flag.po_value else None)
                      if value is not None))
    return exact.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP) == shown_value


def plain(amount: Decimal) -> str:
    """A price as the aid writes it in a record: a plain decimal, at least two decimals, no trailing zeros beyond them."""
    amount = amount.normalize()
    return format(amount if -amount.as_tuple().exponent >= 2 else amount.quantize(Decimal("0.01")), "f")


def exact_price_text(flag: Flag, po_line: DocLine | None, doc_line: DocLine | None) -> str | None:
    """The price to write when it is not the flag's own: the exact price of the document line (exact_doc_price) when it is not equal to
    the rounded price of the flag but stands for it (stands_for), in the normal form of a record; None otherwise, and the flag's own
    value is then written."""
    exact = exact_doc_price(po_line, doc_line)
    rounded = decimal(flag.doc_value.value) if flag.doc_value is not None else None
    if exact is None or rounded is None or exact == rounded or not stands_for(exact, flag):
        return None
    return plain(exact)


def exact_price_of(data: CaseData, flag: Flag) -> str | None:
    """exact_price_text of a flag from the lines that the comparison used: the order line, and the document line as the case's steps
    of the combined lines and the pack sizes gave it (CaseData.compared)."""
    if len(flag.po_line_ids) != 1 or len(flag.doc_line_ids) != 1:
        return None
    return exact_price_text(flag, data.po_lines.get(flag.po_line_ids[0]), data.compared.get(flag.doc_line_ids[0]))


def quantity_of(data: CaseData, line_id: str) -> Decimal | None:
    """The quantity of a PO line as the routing takes it: the value of its quantity match, else the PO value of its quantity flag."""
    if data.findings is None:
        return None
    for match in data.findings.matches:
        if match.field == "quantity" and match.po_line_ids == [line_id]:
            return decimal(match.value)
    for flag in data.findings.flags:
        if flag.field == "quantity" and flag.po_line_ids == [line_id] and flag.po_value is not None:
            return decimal(flag.po_value.value)
    return None


def day_words(value: str, language: str) -> str:
    """A day as dd-mm-yyyy, a range as "dd-mm-yyyy t/m dd-mm-yyyy" ("to" in English), a week by its name and its days as the point and
    the list write it; anything else as it is."""
    if _WEEK.fullmatch(value):
        from aid.review.hand_list import _day_or_week          # imported here: hand_list imports the close, which imports this module
        return _day_or_week(value, language)
    parts = value.split("/")
    if all(_DAY.fullmatch(part) for part in parts):
        days = ["-".join(reversed(part.split("-"))) for part in parts]
        return days[0] if len(days) == 1 else f"{days[0]} {'t/m' if language == 'nl' else 'to'} {days[1]}"
    return value


def size_of(data: CaseData, item_id: str, strings: dict[str, str], language: str) -> Size | None:
    """The size of the difference of a review item, in the language; None for an item that is no price, delivery date or quantity flag
    with both values. Any fault of the numbers gives None: a point then says nothing of it."""
    found = data.items.get(item_id)
    flag = found[1] if found else None
    if not isinstance(flag, Flag) or flag.po_value is None or flag.doc_value is None:
        return None
    try:
        if flag.field == "price":
            return _price(data, flag, strings, language)
        if flag.field == "delivery_date":
            return _date(data, flag, strings, language)
        if flag.field == "quantity":
            return _quantity(data, flag, strings, language)
    except (ArithmeticError, ValueError, KeyError):
        return None
    return None


def _price(data: CaseData, flag: Flag, strings: dict[str, str], language: str) -> Size | None:
    po_line, doc_line = first_line(flag.po_line_ids, data.po_lines), first_line(flag.doc_line_ids, data.doc_lines)
    po, doc = decimal(flag.po_value.value), decimal(flag.doc_value.value)
    if po is None or doc is None:
        return None
    exact = exact_doc_price(po_line, data.compared.get(flag.doc_line_ids[0])) if len(flag.doc_line_ids) == 1 else None
    exact = exact if exact is not None and stands_for(exact, flag) else doc
    basis = Decimal(po_line.price_basis.value) if po_line is not None and po_line.price_basis.value else Decimal(1)
    unit = unit_word(po_line, strings) or strings["size_unit"]
    per = unit if basis == 1 else f"{whole(basis, language)} {unit}"
    diff = exact - po
    pct = abs(diff) * 100 / po if po else None
    quantity = quantity_of(data, flag.po_line_ids[0]) if len(flag.po_line_ids) == 1 else None
    line_diff = abs(diff) * abs(quantity) / basis if quantity is not None else None
    word = strings["size_higher"] if diff > 0 else strings["size_lower"]
    head = strings["size_price"].format(diff=shown(abs(diff), language, None), dir=word, per=per, pct=percent(pct, language) if pct is not None else "-")
    head = head.replace(" (-)", "")
    if line_diff is not None:
        head += strings["size_line"].format(n=shown(line_diff, language))
    limits, fold = data.limits, []
    over_pct = limits.price_pct is not None and abs(diff) * 100 > po * limits.price_pct
    over_abs = line_diff is not None and limits.price_abs is not None and abs(diff) * abs(quantity) > limits.price_abs * basis
    pct_text = strings["size_limit_pct"].format(n=whole(limits.price_pct, language)) if limits.price_pct is not None else ""
    abs_text = strings["size_limit_abs"].format(n=shown(limits.price_abs, language)) if limits.price_abs is not None else ""
    if pct_text and abs_text:
        over = [text for text, flagged in ((pct_text, over_pct), (abs_text, over_abs)) if flagged]
        if len(over) == 2:
            head += "; " + strings["size_limit_two"].format(a=pct_text, b=abs_text)
        elif over:
            head += "; " + strings["size_limit_one"].format(a=over[0])
        else:
            head += "; " + strings["size_limit_none"].format(a=pct_text, b=abs_text)
        fold.append(strings["size_limits_fold"].format(
            a=pct_text, ra=strings["size_over" if over_pct else "size_not_over"], b=abs_text, rb=strings["size_over" if over_abs else "size_not_over"]))
    sentences = _printed(po_line, doc_line, exact, doc, strings, language)
    shown_doc = shown(exact, language, None) if exact != doc else None
    return Size(" ".join([*sentences, head + "."]) if sentences else head + ".", fold, shown_doc)


def _printed(po_line: DocLine | None, doc_line: DocLine | None, exact: Decimal, doc: Decimal, strings: dict[str, str], language: str) -> list[str]:
    """What the document prints of the price when it is not what the point shows: a price per other units, a discount, or a price the
    comparison rounded, with the exact price."""
    if doc_line is None or po_line is None:
        return []
    own, basis = doc_line.price_basis.value, po_line.price_basis.value or ("1" if doc_line.price_basis.value is not None else None)
    discount = doc_line.discount_pct.value
    per_other = own is not None and basis is not None and Decimal(own) != Decimal(basis)
    if not (per_other or discount or exact != doc):
        return []
    printed = doc_line.net_price if doc_line.net_price.value is not None else doc_line.unit_price
    text = decimal(printed.value)
    parts = shown(text, language, None) if text is not None else (printed.text or "")
    if per_other:
        parts += strings["size_printed_basis"].format(n=whole(Decimal(own), language), unit=unit_word(doc_line, strings) or strings["size_unit"])
    if discount:
        parts += strings["size_printed_disc"].format(n=whole(abs(Decimal(discount)), language))
    out = [strings["size_printed"].format(printed=parts)]
    if per_other or exact != doc:
        per = (whole(Decimal(basis), language) + " ") if basis and Decimal(basis) != 1 else ""
        rounded = strings["size_exact_rounded"].format(n=shown(doc, language, None)) if exact != doc else ""
        out.append(strings["size_exact"].format(per=per + (unit_word(po_line, strings) or strings["size_unit"]), exact=shown(exact, language, None), rounded=rounded))
    return out


def _date(data: CaseData, flag: Flag, strings: dict[str, str], language: str) -> Size | None:
    line_id = flag.po_line_ids[0] if len(flag.po_line_ids) == 1 else None
    po_text = (data.context.po_date.get(line_id) if data.context is not None and line_id else None) or flag.po_value.value
    po_day, doc_day = date_span(po_text)[1], date_span(flag.doc_value.value)[1]
    days = (doc_day - po_day).days
    if days == 0:
        return None
    count = strings["day_one"] if abs(days) == 1 else strings["day_many"].format(n=abs(days))
    line = strings["size_date_later" if days > 0 else "size_date_earlier"].format(n=count)
    limits = data.limits
    if days > 0 and limits.lead_time_days is not None and limits.tolerance_days is not None:
        last = date.fromordinal(po_day.toordinal() + limits.lead_time_days + limits.tolerance_days)
        over = (doc_day - last).days
        stamp = last.strftime("%d-%m-%Y")
        if over > 0:
            line += "; " + strings["size_date_over"].format(n=strings["day_one"] if over == 1 else strings["day_many"].format(n=over), limit=stamp)
        else:
            line += "; " + strings["size_date_within"].format(limit=stamp)
    return Size(line + ".", [], None)


def _quantity(data: CaseData, flag: Flag, strings: dict[str, str], language: str) -> Size | None:
    po, doc = decimal(flag.po_value.value), decimal(flag.doc_value.value)
    if po is None or doc is None or po == doc:
        return None
    unit = unit_word(first_line(flag.po_line_ids, data.po_lines), strings)
    key = "size_qty_more" if doc > po else "size_qty_less"
    return Size(strings[key].format(n=whole(abs(doc - po), language), unit=(" " + unit) if unit else "") + ".", [], None)
