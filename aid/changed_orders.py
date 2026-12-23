"""The orders that changed after a supplier confirmed them, and the e-mail that asks the supplier for a new confirmation. It does not
import the page library, and nothing here sends a message or writes into a case or the store: the one file it writes is the buyer's notes
(aid/order_reads.py). The reads of the store and the cases, with their cache, are those of aid/unconfirmed.py (aid/order_reads.py).

The need. A supplier confirms version 1 of an order; the buyer then raises a line in Exact and version 2 reaches the aid. Nothing says so:
the case stays closed, and the buyer can believe that the new quantity is confirmed. changed_orders lists these orders.

What is listed. An order is listed when the print the store holds of it as it stands (as_it_stands of aid/po_store.py: its latest PDF
version, or its latest look from an export when that was filed later) differs, in what a supplier confirms, from the version that its
newest confirmation was compared with, and no later confirmation was compared with the newest print.
- The newest confirmation is the newest case that confirms the order (order_reads.confirmations: no cart, no try-out, none without an
  order, none that was replaced) and whose result says which version it selected (steps/08_result.json, as _selected_version of
  aid/review/app.py reads it), whatever its status. A case that failed before it selected a version compared nothing, and the case before
  it is taken. The version it was compared with is the one that step 01 of the case holds (steps/01_po_versions.json), so that an order
  that was compared with a look and later got its PDF with the same values has no change: the comparison is of values, never of numbers.
- Any case that was run after the newest print was filed and selected the print's own version number, when the print is a PDF version,
  was compared with that print, also when a later case quotes an older version; and a print with the same sha256 as the compared one is the same file.
  Neither is read any further.
  The time of the run is that of step 01 of the case and not of its result, which a close and a filed reply write again.
- A change is, line by line (lines are paired by line id and item code; what is left over is paired by an item code that is on one line
  of each print), a difference in the quantity, the unit, the net unit price in the terms of its price basis (a line without a basis counts
  per one; two prints with another basis are compared per one) or the delivery date, in normal form, so that 12.5 and 12.50 are one price;
  and a line that only one print has (field "line_added" or "line_removed"). A line that a newer look from an export does not hold may be
  delivered (an export holds the open lines), so it is "line_gone" and no removal; one that a newer PDF does not hold is removed.
  A line whose value is missing in one print and not in
  the other is a change, unless one of the two prints is a look from an export (the export may have no such column): there a missing
  value is no change, on whichever side the look stands. A week or a range and a day that lies inside it are one date (date_matches of
  aid/comparison.py, either way round). Lines of one article that are left over are paired in the order of the prints when both sides
  hold as many, those with equal values first.
- A change that the aid prepared from a confirmation is no change to report: the print then only shows what the supplier confirmed. The
  rows of <cases_root>/prepared/prepared_changes.csv (aid/execution/by_hand.py: the list "In Exact invoeren", which the buyer ticks off)
  of every confirmation case of the order tell, since an order that is confirmed in parts has several: those of the kinds price, delivery
  date and quantity of a line, and the new line of a standard charge (po_line_add).
  A difference of a line is explained when the new print shows the value that the newest row of that line and field asks for, as
  by_hand's own test of a value seen in a print judges it (_shows: a price equal as a number at the decimals of the row, at least two,
  per the line's own basis; a date within the row's; a quantity equal as a number). After a put-back (rule "undo") the newest value of
  before it explains too, as a print of before the put-back shows it. A row names its line by the line id of the print its case was
  compared with; a case that numbers its lines otherwise is matched by an article that is on one line of each.
  A new line is explained by a prepared new line when it shows that charge (shows_charge of aid/charges.py: its words and its amount,
  with the quantity 1 or none), one row for one line; the same charge asked by two cases is one row. A unit change, a line taken out and
  any other new line are never explained.
- What the supplier wrote himself is no change to report either. The newest print shows what a confirmation states: the values, the extra
  lines and the missing lines that the case's comparison found (its steps 02, 04 and 05; they are read only when a change is left after the
  prepared rows). A quantity, unit, price (per one unit) or delivery date is explained when the new print shows the value the confirmation
  states for that line, by the same tests as a prepared row; of several confirmations of the order the newest one that names the line
  counts. An added line is explained by an extra line of a confirmation with the same article code (without a code on both sides the same
  description), the same quantity and unit, and the same price when both name one, one extra line for one added line. A line taken out is
  explained when the compared confirmation did not hold it and no other confirmation of the order that was compared with the same print
  matched it. A confirmation whose reading or pairing was in doubt (a guessed order, an uncertain pair, lines left out, a scan that cannot
  be trusted, a doubt of the safe mode) explains nothing.
- An order the buyer noted as "seen" (mark_seen) at the version and print that stand is not listed again; a next version is. The note is
  taken back with mark_back.
The order of the list: the newest print first (the time it was filed), then the number. ChangedOrders also counts the orders left out by
"seen" notes and the folders and files that could not be read, which are passed over (nothing raises for one bad folder), and holds in
`noted` the orders left out by "seen" notes themselves, in the same order, so that the page can offer each a way back (mark_back).

The e-mail. update_request gives the subject, the text and the mailto link of an e-mail in "nl", "en" or "de" that says each change in one
plain sentence (aid/unconfirmed.py, CHANGE_TEXTS) and asks for a new confirmation; the mailto is None without an address that
the settings accept. A line that is only gone from an export is left out of it, and an order with nothing else has no e-mail (None): it
is only something to look at. The caller chooses the language.
"""
import csv
import json
import os
import threading
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import NamedTuple

from aid.charges import charge_key, norm_code, shows_charge
from aid.comparison import date_matches, net_unit_price
from aid.execution.by_hand import ADD_KIND, FOLDER, LINE_KINDS, _asked, _fields, _lines, _row, _shows
from aid.execution.writer import PREPARED_FILE, UNDO_RULE_ID
from aid.order_reads import (CACHED_ROOTS, RESULT, STEP_01, STEP_02, CaseRef, Order, append_note, compared_print, compared_versions, confirmations, notes,
                             print_of, printed_day, result_of, stored_orders)
from aid.schema import DocLine
from aid.settings import Settings
from aid.unconfirmed import LANGUAGES, Reminder, change_request, sentence

KIND_OF = {"quantity": "po_line_quantity", "price": "po_line_price", "delivery_date": "po_line_date"}      # what by_hand's rows call a field
LOOK = "export:"                                 # how a look from an export names its reader (aid/po_store.py, from_export)
# The rules of a review action of the whole case (or of a value) that say the reading or the pairing was in doubt: a guessed order (G01), lines
# left out (I01), a scan that cannot be trusted (C01 to C05), several orders (M01) and the safe mode's (S01 to S08).
_DOUBT_RULES = frozenset(("G01", "I01", "C01", "C02", "C03", "C04", "C05", "M01", "S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08"))
_PRICE_PLACES = 6                                # the decimals a price is compared at, per one unit
_PREPARED: dict[Path, tuple[tuple, dict]] = {}   # by cases root: the size and time of prepared_changes.csv, its rows by case
_CHANGES: dict[Path, dict[str, tuple[tuple, list, date | None]]] = {}     # by cases root, by PO number: what the changes were told by, the changes and the day
_LOCK = threading.Lock()


class LineChange(NamedTuple):
    """One change of an order, in normal form (see the module docstring)."""
    line: str                                    # the line id of the new print, else of the old one
    item_code: str | None
    field: str                                   # "quantity", "unit", "price", "delivery_date", "line_added", "line_removed" or "line_gone"
    old: str | None                              # None for a value that is missing and for an added line; for a removed or a gone line what it held
    new: str | None                              # for an added line what it holds
    basis: str | None = None                     # for a price: the price basis it is stated per
    facts: tuple | None = None                   # for an added, removed or gone line: its (quantity, unit, price, delivery date) in normal form


class ChangedOrder(NamedTuple):
    """An order that changed after its newest confirmation was compared (see the module docstring)."""
    po_number: str
    supplier: str | None
    case_id: str                                 # of the newest confirmation
    compared_version: int
    compared_day: date                           # the day the case was opened
    version: int                                 # of the newest print
    day: date                                    # the day the store filed it
    print_id: str | None                         # the sha256 of the file it was read from; given back to mark_seen
    changes: list[LineChange]
    address: str | None                          # the supplier's address in supplier_emails
    confirmed_day: date | None = None            # the date the confirmation prints (step 02 of its case); None when it prints none
    export: bool = False                         # whether the newest print is a look from an export
    older: bool = False                          # the confirmation came after the newest print was filed: it was for an older version


class ChangedOrders(NamedTuple):
    """What changed_orders gives: the orders, newest change first, and the counts the page says beside them."""
    orders: list[ChangedOrder]
    seen: int                                    # orders left out because the buyer saw their change
    skipped: int                                 # folders and files that could not be read
    noted: tuple[ChangedOrder, ...] = ()         # the orders of `seen` themselves, in the order of the list, so that each has a way back


def changed_orders(store, cases_root: Path, settings: Settings, today: date) -> ChangedOrders:
    """The orders of the store whose newest print differs from the one their newest confirmation was compared with (see the module
    docstring). `today` is unused today and kept for the page's one call; a store or a cases root that is not there gives nothing."""
    cases_root = Path(cases_root)
    refs, bad_cases = confirmations(cases_root)
    orders, bad_orders = stored_orders(Path(store.root))
    marks = notes(cases_root)
    skipped, seen, found, noted = bad_cases + bad_orders + marks.unread, 0, [], []
    rows, stamp = None, None
    memo = _CHANGES.setdefault(cases_root.absolute(), {})
    kept: dict = {}
    for order in orders:
        cases = refs.get(order.po_number)
        if not cases:
            continue
        try:
            compared = _compared(cases_root, order, cases)
            if compared is None:
                continue
            case, version = compared
            if rows is None:
                rows, unread, stamp = _prepared(cases_root)
                skipped += unread
            key = (order.path, order.filed_ns, order.sha256, case.case_id, version, _stamp(cases_root, case.case_id),
                   _stamp(cases_root, case.case_id, STEP_02), stamp,
                   tuple((ref.case_id, _stamp(cases_root, ref.case_id, RESULT)) for ref in cases))
            hit = memo.get(order.po_number)
            if hit is not None and hit[0] == key:
                changes, confirmed = hit[1], hit[2]
            else:
                old = compared_print(cases_root, case.case_id, version)
                if old is None:
                    raise ValueError(f"step 01 of {case.case_id} cannot be read")
                new, lines = print_of(order), old.document.lines
                asked, added = _asked_by(cases_root, rows, cases, lines)
                changes = _unexplained(old, new, asked, added)
                if changes:                  # only now are the cases' own readings looked at
                    changes = _unexplained(old, new, asked, added, _stated_by(cases_root, cases, case.case_id, version, lines))
                confirmed = printed_day(cases_root, case.case_id) if changes else None
            kept[order.po_number] = (key, changes, confirmed)
        except Exception:                        # a file that cannot be read, or goes meanwhile: passed over, and counted
            skipped += 1
            continue
        if not changes:
            continue
        listed = (order.filed_ns, ChangedOrder(
            order.po_number, order.supplier, case.case_id, version, case.opened.date(), order.version,
            datetime.fromtimestamp(order.filed_ns / 1e9).date(), order.sha256, changes,
            (settings.supplier_emails.get(order.supplier) or "").strip() or None if order.supplier is not None else None, confirmed,
            order.stands.startswith("e"), case.opened.timestamp() > order.filed_ns / 1e9))
        if marks.has_seen(order.po_number, order.version, order.sha256):
            seen += 1
            noted.append(listed)
            continue
        found.append(listed)
    with _LOCK:
        _CHANGES[cases_root.absolute()] = kept
        while len(_CHANGES) > CACHED_ROOTS:
            _CHANGES.pop(next(iter(_CHANGES)))
    found.sort(key=lambda item: (-item[0], len(item[1].po_number), item[1].po_number))
    noted.sort(key=lambda item: (-item[0], len(item[1].po_number), item[1].po_number))
    return ChangedOrders([order for _, order in found], seen, skipped, tuple(order for _, order in noted))


def _stamp(cases_root: Path, case_id: str, step: str = STEP_01) -> tuple | None:
    """The size and time of step 01 of the case, which the compared version is read from (or of the step named)."""
    try:
        held = os.stat(cases_root / case_id / step)
    except OSError:
        return None
    return held.st_size, held.st_mtime_ns


def _compared(cases_root: Path, order: Order, cases: list[CaseRef]):
    """(the newest case that selected a version, and that version) for the order, or None when the order's newest print is what a
    confirmation was compared with (see the module docstring) or no case selected a version. Any case that was run after the newest print
    was filed and was compared with it ends the change, also when a later case quotes an older version. Raises for a step 01 that holds
    no such version."""
    chosen = None
    for case in reversed(cases):
        result = result_of(cases_root, case.case_id)
        if result is None or result.version is None:
            continue
        step = _stamp(cases_root, case.case_id)
        if chosen is None:
            chosen = (case, result.version)
        if step is None or step[1] < order.filed_ns:         # run before the print was filed: it, and every case before it, saw an older print
            break
        if order.stands.startswith("v") and result.version == order.version:
            return None
        if order.sha256 is not None and compared_versions(cases_root, case.case_id).get(result.version) == order.sha256:
            return None
    if chosen is None:
        return None
    case, version = chosen
    shas = compared_versions(cases_root, case.case_id)
    if version not in shas:
        raise ValueError(f"step 01 of {case.case_id} holds no version {version}")
    return None if order.sha256 is not None and shas[version] == order.sha256 else chosen


# --- the changes ---

class _Asked(NamedTuple):
    """A prepared row, as the changes are explained by it."""
    at: str                                      # its timestamp, and its number in the file: the order of the rows
    number: int
    case_id: str
    version: int | None                          # of the print its case was compared with
    line_id: str | None                          # in that print; for a new line the number of a further charge of its kind, or none
    kind: str
    value: str                                   # the value asked; for a new line its amount
    description: str | None                      # of a new line
    undo: bool                                   # a put-back


class _Price(NamedTuple):
    per_one: Decimal | None
    own: Decimal | None                          # the net price per the line's own basis (per one for a line without a basis)
    basis: str


def _unexplained(old, new, asked: dict, added: list[tuple[str, str]], stated: "_Stated | None" = None) -> list[LineChange]:
    """The changes between two prints (PoVersion) that nothing explains: a row of `asked` (the values by (line id of the old print,
    kind)), a prepared new line of `added` ((description, amount), each for one line) or what the confirmations state (`stated`)."""
    found = []
    lenient = old.document.reader.startswith(LOOK) or new.document.reader.startswith(LOOK)
    gone = "line_gone" if new.document.reader.startswith(LOOK) else "line_removed"
    added, stated = list(added), stated or _Stated({}, [], set())
    extras = list(stated.extras)
    for before, after in _pairs(old.document.lines, new.document.lines):
        if after is None:
            if before.line_id in stated.missing:
                continue
            found.append(LineChange(before.line_id, before.item_code.value, gone, _describe(before), None, None, _facts(before)))
            continue
        if before is None:
            charge = next((one for one in added if shows_charge(after, *one)), None)
            extra = next((line for line in extras if _is_extra(line, after)), None)
            if extra is not None:                  # a prepared new line and the extra line it was made from are one line
                extras.remove(extra)
            if charge is not None:
                added.remove(charge)
            if charge is not None or extra is not None:
                continue
            found.append(LineChange(after.line_id, after.item_code.value, "line_added", None, _describe(after), None, _facts(after)))
            continue
        found += [change for change in _line_changes(before, after, lenient)
                  if not _explained(change, before, after, asked) and not _written(change, before, after, stated)]
    return found


def _pairs(old: list[DocLine], new: list[DocLine]) -> list[tuple[DocLine | None, DocLine | None]]:
    """The lines of the two prints in pairs, by line id and item code; the lines left over are paired by an item code that stands on one
    line of each side; the lines left over of one article are paired when both sides hold as many of them, those with equal values first
    and the rest in the order of the prints; the rest are taken out (old alone) or added (new alone), in the order of the prints."""
    pairs: dict[int, DocLine | None] = {}
    free = list(range(len(new)))
    for n, line in enumerate(old):
        match = next((m for m in free if (new[m].line_id, new[m].item_code.value) == (line.line_id, line.item_code.value)), None)
        if match is not None:
            free.remove(match)
            pairs[n] = new[match]
    left = [n for n in range(len(old)) if n not in pairs]
    for n in left:
        code = old[n].item_code.value
        same_old = [m for m in left if old[m].item_code.value == code]
        same_new = [m for m in free if new[m].item_code.value == code]
        if code is not None and len(same_old) == 1 and len(same_new) == 1:
            pairs[n] = new[same_new[0]]
            free.remove(same_new[0])
    for code in dict.fromkeys(old[n].item_code.value for n in left if n not in pairs and old[n].item_code.value is not None):
        mine = [n for n in left if n not in pairs and old[n].item_code.value == code]
        theirs = [m for m in free if new[m].item_code.value == code]
        if len(mine) != len(theirs):
            continue
        for n in list(mine):                                 # the lines with equal values first
            match = next((m for m in theirs if _values(old[n]) == _values(new[m])), None)
            if match is not None:
                pairs[n] = new[match]
                free.remove(match)
                theirs.remove(match)
                mine.remove(n)
        for n, m in zip(mine, theirs):                       # the rest in the order of the prints
            pairs[n] = new[m]
            free.remove(m)
    return [(line, pairs.get(n)) for n, line in enumerate(old)] + [(None, new[m]) for m in free]


def _values(line: DocLine) -> tuple:
    """What tells two lines of one article apart: the quantity and the price as numbers, the unit and the delivery date."""
    price = _price(line).per_one
    return _number(line.quantity.value), (line.unit.value or "").lower(), price, line.delivery_date.value


def _number(text: str | None) -> Decimal | None:
    try:
        number = Decimal(text) if text is not None else None
    except InvalidOperation:
        return None
    return number if number is not None and number.is_finite() else None


def _plain(number: Decimal) -> str:
    """A number in normal form without trailing zeros ("6", "12.5")."""
    text = format(number.normalize(), "f")
    return text


def _price(line: DocLine) -> _Price:
    """The line's net price per one unit (compared) and per its own basis (the line's basis is one when it states none)."""
    own = line if line.price_basis.value is not None else line.model_copy(update={"price_basis": line.price_basis.model_copy(update={"value": "1"})})
    return _Price(net_unit_price(own, "1", _PRICE_PLACES), net_unit_price(own, None, _PRICE_PLACES), own.price_basis.value)


def _money(price: Decimal) -> str:
    """A price without trailing zeros but with at least two decimals ("12.50", "12.375")."""
    text = format(price.normalize(), "f")
    return text if "." in text and len(text.partition(".")[2]) >= 2 else format(price, ".2f")


def _same_date(one: str | None, two: str | None) -> bool:
    """Whether two delivery dates in normal form are one date: equal, or a week or a range and a day inside it (date_matches of
    aid/comparison.py, either way round)."""
    if one == two:
        return True
    if one is None or two is None:
        return False
    try:
        return date_matches(one, two) or date_matches(two, one)
    except ValueError:
        return False


def _line_changes(before: DocLine, after: DocLine, lenient: bool = False) -> list[LineChange]:
    """The changes of the quantity, the unit, the price and the delivery date of a pair of lines, in that order. With `lenient` (one of
    the prints is a look from an export, which may have no such column) a value that is missing in one print and not in the other is no
    change."""
    line, code, found = after.line_id, after.item_code.value or before.item_code.value, []

    def missing(one, two) -> bool:
        return lenient and (one is None) != (two is None)
    one, two = _number(before.quantity.value), _number(after.quantity.value)
    if one != two and not missing(one, two):
        found.append(LineChange(line, code, "quantity", None if one is None else _plain(one), None if two is None else _plain(two)))
    if (before.unit.value or "").lower() != (after.unit.value or "").lower() and not missing(before.unit.value, after.unit.value):
        found.append(LineChange(line, code, "unit", before.unit.value, after.unit.value))
    old, new = _price(before), _price(after)
    if old.per_one != new.per_one and not missing(old.per_one, new.per_one):
        if old.basis == new.basis:
            found.append(LineChange(line, code, "price", None if old.own is None else _money(old.own), None if new.own is None else _money(new.own),
                                    new.basis))
        else:
            found.append(LineChange(line, code, "price", None if old.per_one is None else _money(old.per_one),
                                    None if new.per_one is None else _money(new.per_one), "1"))
    if not _same_date(before.delivery_date.value, after.delivery_date.value) and not missing(before.delivery_date.value, after.delivery_date.value):
        found.append(LineChange(line, code, "delivery_date", before.delivery_date.value, after.delivery_date.value))
    return found


def _facts(line: DocLine) -> tuple:
    """What an added or removed line holds, in normal form: its quantity, unit, price (per its own basis) and delivery date; None for each
    that it does not state."""
    quantity, price = _number(line.quantity.value), _price(line).own
    return (None if quantity is None else _plain(quantity), line.unit.value, None if price is None else _money(price), line.delivery_date.value)


def _describe(line: DocLine) -> str:
    """What an added or removed line holds, in normal form, as a text: the quantity and unit, the price and the delivery date."""
    quantity, unit, price, day = _facts(line)
    parts = [" ".join(part for part in (quantity, unit) if part), price, day]
    return ", ".join(part for part in parts if part) or "-"


# --- what the aid prepared ---

def _explained(change: LineChange, before: DocLine, after: DocLine, asked: dict) -> bool:
    """Whether a row that a case of the order asked for the old line explains the change: the new line shows the value the row asks for."""
    kind = KIND_OF.get(change.field)
    if kind is None:
        return False
    for value in asked.get((before.line_id, kind), ()):
        if kind == "po_line_price":
            if any(v.uncertain for v in (after.unit_price, after.net_price, after.discount_pct, after.price_basis)):
                continue
            number = _number(value)
            places = max(2, max(-number.as_tuple().exponent, 0)) if number is not None else 2
            own = after if after.price_basis.value is not None else after.model_copy(
                update={"price_basis": after.price_basis.model_copy(update={"value": "1"})})
            shown = net_unit_price(own, None, places)
            if _shows(kind, format(shown, "f") if shown is not None else None, value):
                return True
        else:
            field = after.delivery_date if kind == "po_line_date" else after.quantity
            if not field.uncertain and _shows(kind, field.value, value):
                return True
    return False


def _asked_by(cases_root: Path, rows: dict, cases: list[CaseRef], old: list[DocLine]) -> tuple[dict, list[tuple[str, str]]]:
    """What the prepared rows of these cases ask of the lines `old` of the compared print: the values by (line id, kind), the newest
    value and, after a put-back, the newest one of before it; and the new lines, (description, amount), one for each charge."""
    asked: dict[tuple, dict[bool, str]] = {}
    added: dict[tuple, tuple[str, str]] = {}
    for row in sorted((row for ref in cases for row in rows.get(ref.case_id, ())), key=lambda row: (row.at, row.number)):
        if row.kind == ADD_KIND:
            added[(row.line_id, charge_key(row.description))] = (row.description, row.value)
            continue
        line_id = _line_named(cases_root, row, old)
        if line_id is None:
            continue
        values = asked.setdefault((line_id, row.kind), {})
        values[row.undo] = row.value
        if not row.undo:
            values.pop(True, None)                   # a value asked after the put-back replaces it too
    return {key: list(values.values()) for key, values in asked.items()}, list(added.values())


def _line_named(cases_root: Path, row: "_Asked", old: list[DocLine]) -> str | None:
    """The line id in the compared print of the line that the row names: the row's line id, unless the step 01 of its case says that
    line holds another article; then the one line of that article, when it is one line in both. None when there is none."""
    said = _asked(cases_root, row.case_id, row.version, row.line_id)
    code = said.code if said is not None else None
    numbered = next((line for line in old if line.line_id == row.line_id), None)
    if numbered is not None and (code is None or numbered.item_code.value in (None, code)):
        return numbered.line_id
    holding = [line for line in old if code is not None and line.item_code.value == code]
    return holding[0].line_id if len(holding) == 1 and not said.several else None


def _prepared(cases_root: Path) -> tuple[dict, int, tuple | None]:
    """The rows of prepared_changes.csv of a price, a delivery date or a quantity of a line and of a new line, as {case id: [_Asked]},
    read by the file's own rules (aid/execution/by_hand.py) but for the try-out test of its cases, and kept by the file's size and time;
    how many rows or files could not be read (the lines passed over, or 1 for a file that cannot be read at all), and the file's size
    and time. No file holds none."""
    path = cases_root / FOLDER / PREPARED_FILE
    try:
        held = os.stat(path)
    except FileNotFoundError:
        return {}, 0, None
    except OSError:
        return {}, 1, None
    stats = (held.st_size, held.st_mtime_ns)
    known = _PREPARED.get(cases_root.absolute())
    if known is not None and known[0] == stats:
        return known[1]["rows"], known[1]["bad"], stats
    rows: dict = {}
    bad = 0
    try:
        lines = _lines(path)
        header = _fields(lines[0]) if lines else None
        if header:
            header[0] = header[0].removeprefix("\ufeff")
        if lines and (not header or not {"entry_id", "case_id", "po_number", "version", "line_id", "article_code", "kind", "old_value", "new_value",
                                         "rule_id", "timestamp"} <= set(header)):
            return {}, 1, stats
        for number, line in enumerate(lines[1:]):
            fields = _fields(line)
            if fields == header:
                continue
            row = _row(dict(zip(header, fields))) if fields is not None and len(fields) == len(header) else None
            if row is None:
                bad += 1
            elif row.kind in (*LINE_KINDS, ADD_KIND) and row.new_value is not None:
                rows.setdefault(row.case_id, []).append(_Asked(row.timestamp, number, row.case_id, row.version, row.line_id, row.kind,
                                                               row.new_value, row.document, row.rule_id == UNDO_RULE_ID))
    except (OSError, csv.Error, UnicodeError):
        return {}, 1, stats
    with _LOCK:
        _PREPARED[cases_root.absolute()] = (stats, {"rows": rows, "bad": bad})
    return rows, bad, stats


# --- what the supplier wrote himself ---

class _Stated(NamedTuple):
    """What the confirmations of an order state, told by the lines of the compared print."""
    values: dict                                 # (line id, field) -> [(value, the price basis of the line it is told per)]
    extras: list[DocLine]                        # the lines of the confirmations that the order did not have
    missing: set[str]                            # the lines that the compared confirmation did not hold and no other one matched


class _Confirmation(NamedTuple):
    """What one case's comparison found (steps 01, 02, 04 and 05)."""
    doubt: bool                                  # its reading or pairing was in doubt: it explains nothing
    version: int                                 # of the print it was compared with
    sha256: str | None                           # of that print
    lines: list[DocLine]                         # of that print
    named: set[str]                              # the lines of it that the confirmation was paired with
    values: dict                                 # (line id, field) -> [value] as the confirmation states it
    missing: set[str]                            # the lines of it that the confirmation did not hold
    extras: list[DocLine]                        # the confirmation's lines that the print did not have


def _confirmation(cases_root: Path, case_id: str) -> _Confirmation | None:
    """What the comparison of the case found; None for a case that compared nothing or whose files cannot be read (it explains nothing)."""
    result = result_of(cases_root, case_id)
    if result is None or result.version is None:
        return None
    old = compared_print(cases_root, case_id, result.version)
    if old is None:
        return None
    try:
        steps = cases_root / case_id / "steps"
        read = lambda name: json.loads((steps / name).read_bytes())      # noqa: E731 - four files read alike
        match, found = read("04_match.json"), read("05_compare.json")
        actions = read("06_route.json")["actions"]
        doubt = bool(match["uncertain"]) or any(action["route"] == "REVIEW" and action["rule_id"] in _DOUBT_RULES for action in actions)
        named = {line_id for pair in match["pairs"] + match["uncertain"] for line_id in pair["po_line_ids"]}
        values: dict = {}
        missing: set[str] = set()
        extra_ids: set[str] = set()
        for flag in found["flags"]:
            if flag["field"] == "line_presence":
                missing.update(flag["po_line_ids"] if flag["detail"] == "missing line" else ())
                extra_ids.update(flag["doc_line_ids"] if flag["detail"] == "extra line" else ())
            elif flag["doc_value"] is not None and flag["doc_value"]["value"] is not None and len(flag["po_line_ids"]) == 1:
                values.setdefault((flag["po_line_ids"][0], flag["field"]), []).append(flag["doc_value"]["value"])
        for agreed in found["matches"]:
            if agreed["field"] != "line_presence" and len(agreed["po_line_ids"]) == 1:
                values.setdefault((agreed["po_line_ids"][0], agreed["field"]), []).append(agreed["value"])
        extras = []
        if extra_ids:
            extras = [DocLine.model_validate(line) for line in read("02_read_document.json")["lines"] if line["line_id"] in extra_ids]
        return _Confirmation(doubt, result.version, old.sha256, old.document.lines, named, values, missing, extras)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _stated_by(cases_root: Path, cases: list[CaseRef], compared: str, version: int, old: list[DocLine]) -> _Stated:
    """What the confirmations of the order state of the lines `old` of the compared print: for each line the values of the newest case that
    names it, each extra line once by the newest case that holds it, and the lines the compared case did not hold that no case of the same
    print matched. A case in doubt states nothing."""
    values: dict = {}
    taken: set[str] = set()
    extras: list[DocLine] = []
    held: set = set()
    missing: set[str] = set()
    read = {ref.case_id: _confirmation(cases_root, ref.case_id) for ref in cases}
    own = read.get(compared)
    for ref in reversed(cases):
        one = read[ref.case_id]
        if one is None or one.doubt:
            continue
        basis = {line.line_id: line.price_basis.value for line in one.lines}
        here = {line.line_id: _same_line(line, old) for line in one.lines}
        for (line_id, field), stated in one.values.items():
            line = here.get(line_id)
            if line is not None and line not in taken:
                values.setdefault((line, field), []).extend((value, basis[line_id]) for value in stated)
        taken.update(here[line_id] for line_id in one.named if here.get(line_id) is not None)
        keys = {_known(line) for line in extras}                       # of newer cases
        extras += [line for line in one.extras if _known(line) not in keys]
    if own is not None and not own.doubt:
        for other in read.values():
            if other is not None and other is not own and _same_print(other, own):
                held.update(_same_line(line, old) for line in other.lines if line.line_id in other.named)
        missing = {_same_line(line, old) for line in own.lines if line.line_id in own.missing} - held - {None}
    return _Stated(values, extras, missing)


def _same_print(one: _Confirmation, two: _Confirmation) -> bool:
    return one.sha256 == two.sha256 if one.sha256 is not None and two.sha256 is not None else one.version == two.version


def _same_line(line: DocLine, old: list[DocLine]) -> str | None:
    """The line id in the compared print of a line of another case's print (or of the same): by its line id when the article agrees or is
    unknown, else by an article that is on one line there."""
    code = line.item_code.value
    numbered = next((other for other in old if other.line_id == line.line_id), None)
    if numbered is not None and (code is None or numbered.item_code.value in (None, code)):
        return numbered.line_id
    holding = [other for other in old if code is not None and other.item_code.value == code]
    return holding[0].line_id if len(holding) == 1 else None


def _known(line: DocLine) -> tuple:
    """What an extra line is known by: its article code, else its description without case and extra spaces."""
    code = norm_code(line.item_code.value)
    return ("code", code) if code else ("words", " ".join((line.description.value or "").split()).casefold())


def _is_extra(stated: DocLine, added: DocLine) -> bool:
    """Whether an added line of the order is the extra line of a confirmation: the same article code (without a code on both sides the same
    description), the same quantity and unit, and the same price per one unit when both name one."""
    one, two = _known(stated), _known(added)
    if one != two or not one[1] or _number(stated.quantity.value) != _number(added.quantity.value):
        return False
    if stated.unit.value and added.unit.value and stated.unit.value.lower() != added.unit.value.lower():
        return False
    first, second = _price(stated).per_one, _price(added).per_one
    return first is None or second is None or first == second


def _written(change: LineChange, before: DocLine, after: DocLine, stated: _Stated) -> bool:
    """Whether the new line shows the value that a confirmation states for the changed field."""
    for value, basis in stated.values.get((before.line_id, change.field), ()):
        if change.field == "delivery_date":
            if _same_date(after.delivery_date.value, value):
                return True
        elif change.field == "unit":
            if (after.unit.value or "").lower() == value.lower():
                return True
        elif change.field == "quantity":
            if _shows("po_line_quantity", after.quantity.value, value):
                return True
        elif change.field == "price" and (number := _number(value)) is not None:
            own = after if after.price_basis.value is not None else after.model_copy(
                update={"price_basis": after.price_basis.model_copy(update={"value": "1"})})
            shown = net_unit_price(own, basis or "1", max(2, -number.as_tuple().exponent))
            if _shows("po_line_price", None if shown is None else format(shown, "f"), value):
                return True
    return False


# --- the notes and the e-mail ---

def mark_seen(cases_root: Path, order: ChangedOrder, at: datetime) -> None:
    """Note that the buyer saw the changes of the order at its version and print: a line of unconfirmed_marks.jsonl in the cases root.
    The order is not listed again until a next version (or another print) shows up; mark_back takes the note back."""
    line = {"what": "seen", "po": order.po_number, "version": order.version, "at": at.isoformat(timespec="seconds")}
    append_note(cases_root, [line | ({"print": order.print_id} if order.print_id else {})])


def mark_back(cases_root: Path, po_number: str, at: datetime) -> None:
    """Take back the last "seen" note of the order (a line "back" of "seen"); it changes nothing when there is none."""
    if not isinstance(po_number, str) or not po_number.strip():
        raise ValueError("a note names a PO number that is not empty")
    append_note(cases_root, [{"what": "back", "of": "seen", "po": po_number, "at": at.isoformat(timespec="seconds")}])


def update_request(order: ChangedOrder, settings: Settings, language: str) -> Reminder | None:
    """The e-mail to the supplier of the order that says each change in one plain sentence and asks for a new confirmation, in "nl",
    "en" or "de" (ValueError for another); mailto opens it in the buyer's own mail program, None without an address the settings accept.
    Lines that are gone from an export are not in it; None when nothing else changed, as there is nothing to ask."""
    if language not in LANGUAGES:
        raise ValueError(f"unknown language {language!r}, expected one of {LANGUAGES}")
    sentences = []
    for change in order.changes:
        if change.field == "line_gone":
            continue
        where = change.line if not change.item_code else f"{change.line} ({change.item_code})"
        sentences.append(sentence(language, change.field, where, change.old, change.new, change.basis, change.facts))
    if not sentences:
        return None
    version = order.compared_version if order.export else order.version      # an export is no version of the PDF: none is named
    return change_request(order.po_number, order.confirmed_day, version, order.compared_version, sentences, order.address, settings, language,
                          order.older, order.export)
