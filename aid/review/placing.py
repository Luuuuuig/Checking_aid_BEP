"""The order beside a document left to the buyer, and placing it (package P31, section 6.5 of its design; Task 7 of its plan, with
the plan's amendment 5). It does not import the page library, so that it is tested on its own (aid/tests/test_placing.py).

A document the intake could not place opens no case: the scan of the watched folder writes a review item for it (aid/sources/
mailbox.py), which aid/review/status.py reads as a LookItem and the tab "Beoordelen" shows with the document alone. This module tells
the page which purchase order the document most likely belongs to, so that the order stands beside it, and opens a case for it once
the buyer has chosen the order.

The text and the sender. The caller reads the document and gives what it says. `text` is what a PO number or an item code may stand
in: the text of the first page as _first_page_text of aid/sources/mailbox.py reads it, which is "" for a scan (the page gives it the text of
its searchable copy, with scan_reading on: "The searchable copy of a scan left to the buyer" below), and the text of the e-mail the document
came in, as the intake joins them for a number (email_text gives the e-mail's). `sender` is the address a reply to that e-mail goes to, in lower
case (item_sender: none for an e-mail of the aid's own side, which the buyer forwarded), or None for a document that did not come in an
e-mail. A document without text, as a scan is with scan_reading off, is still given orders by its sender.

likely_orders gives at most MOST orders, best first, each once, as a Likely (the PO number, why it is likely and a count). Only the
purchase orders that the store holds count (PoStore.as_they_stand: each as it stands, a PDF version or a look from an export):
- "number": the order's number stands in the text as a token of its own, as held_numbers of the intake takes a number (at least
  HELD_CHARS characters, no letter, digit or underscore touching it, and not joined to one by a mark such as a hyphen or a point),
  but, unlike the intake's rule for a scan, with no item code of the order needed beside it: this is a suggestion that the buyer
  looks at, and the intake's rule is what keeps an automatic placing from resting on a number that one misread digit made. The count
  is how many of the order's item codes stand in the text as well, and the orders with the most come first;
- "codes": no number of the order stands in the text, but some of its item codes do, each as a word of its own. The count is how many,
  and the order with the most of its codes comes first, then the one with the largest share of its codes;
- "sender": the open orders of the supplier that the sender's address names (sender_supplier) that the text does not point to. An
  order is open until a case has closed it (closed_orders): the supplier's confirmation of it was handled. When the text gives its
  total and the number of its lines (page_figures), the orders are ranked by how close their total and their number of lines are,
  so that the order a confirmation without an item code on the page belongs to comes first (amendment 5); the count is how many of
  those two figures agree (the number of lines exactly, the total within TOTAL_NEAR), 0, 1 or 2. Where the text gives no figure the
  newest filed order comes first. The text of a first page is all that is read, so a document of several pages shows fewer lines
  than it has, and an order with more lines than the page shows counts as farther off, like one with fewer.

The supplier of a sender. sender_supplier gives the supplier whose address in the settings (supplier_emails) is the sender's, compared
without regard to case; else, when the aid kept the sender with its cases (the setting sender_as_supplier_address of package P26,
case.json's sender), the one supplier of the cases kept for that address. An address that earlier cases tie to two suppliers, an
address no supplier has and no address name none. The settings come first, as the address of a question to a supplier does
(supplier_address of aid/pipeline.py).

doubts tells what the buyer should look at once he has chosen an order for the document, each as a Doubt of a kind, never a refusal:
"order" when the text names another purchase order than the one chosen (a number the pattern of the settings finds in it, or one the
store holds that stands in it as a token), "sender" when the supplier that the sender names is another than the order's, and
"document" when the text names the supplier of another order of the store, and not the chosen order's, other than the one the
sender's doubt already named. An order that the store does not hold has no doubt.

place_case does the same for a case that was opened without a PO number (package P31, Task 12a, row 1.9): a confirmation whose PO
number the scan could not find, which waits in review with no version chosen. The page shows beside its document the order that is
likely first, as it does beside a document left to the buyer, with the same field and the same button; the text it gives likely_orders
is that of the first page of the case's first input file (the searchable copy for a scan), and the sender is the address the case kept.
The press opens a new case for the same input files with the order the buyer chose, found by "buyer" and with the case's sender,
as the runner does when it links such a case to an order that came in (aid/runner.py, _recheck_waiting), and finishes the old case as
replaced by it (finish_replaced of aid/review/close.py), so that the list offers the new case and no longer the old one. The case is
opened first and the old case finished after it, so that a failure to finish leaves a case and no lost document: the next press for the
same order finds the case again and only finishes the old one. A failed case that was opened without a PO number
(failed_unplaced: nothing done on it and not noted as handled; the second reader's finding 2) is placed the same way. A case with a PO number, and one on
which something was done (a decision, a message, a close: checked_again of aid/review/close.py is None), is not placed.

place_item opens the case: a confirmation for the item's document, kept under its own name, with the order the buyer chose and
case.json's po_found_by "buyer" (BUYER), so that, as for any order the aid did not find by the number recognition, the whole case
goes to the buyer: the pipeline compares and routes it as any case whose order it guessed (aid/pipeline.py, _guessed) and leaves out
the one rule G01 only, so that nothing is written or asked without his decision; the runner reads the case at its next pass. With
the setting sender_as_supplier_address the page gives the sender of the item's e-mail (item_sender), which the case keeps as the
case of a scanned e-mail keeps it (P26), so that a question goes to the address the confirmation came from, as it does for a case
that place_case opens. The
case is opened first and the item marked handled after it (the same line that "Als afgehandeld noteren" writes, handled_mark of
aid/review/status.py), so that a failure to write the mark leaves a case and no lost document: a second press for the same order finds
the case again, by the document's sha256, and only marks the item. The caller gives the document as a file (the page gives a copy of
it under the name it had, written for the purpose into a folder that goes again), and place_item refuses a file whose bytes are not
those the scan noted for the item, an item that is handled already, an item no line gives, and an order that cannot be the name of
a folder, writing nothing.
When the setting scan_reading is on, the case of a scan should hold its searchable copy as well, as the intake makes it (Task 4):
place_item opens the case with the files it is given, in their order, so the caller that has the copy gives [copy, original].

The searchable copy of a scan left to the buyer (package P31, Task 8, the open hook of Task 7). The review page reads the text of a document
left to the buyer for likely_orders, and a scan has no text layer: with scan_reading on it reads the document through its searchable copy
(aid/readers/ocr_text.py), as the intake does, and the press of "Als bevestiging bij deze inkooporder openen" gives place_item [copy, original] so
that the case reads the copy as the cases of Task 4 do. ItemCopies makes the copy once for each document, by its sha256 and name, in a folder of its own under
<cases root>/tmp/work (OCR takes seconds a page, and the page asks for the text of the same document with every move of its field), keeps the
newest KEPT_COPIES of them, and removes them when it is closed (the page closes its copies at the end of the process, without waiting for a reading
that is still going on) and when it is made to forget them. The runner empties that work folder when it starts, so a copy whose files are gone is made again. A document with no picture page (a PDF with
text on every page) gets no copy: it is read as before. A failure of the OCR, the models missing from its package or a picture that cannot be
read, is the caller's to handle: the page shows no text then, as for a file it cannot read, and refuses the press in words, since a case opened on
the original alone would read a scan with no check of what it reads.

option_label and option_reason put an order and its reason in words in the language of the strings the page gives them
(aid/review/i18n.py, "place_*"): the choice of the field is short, "Inkooporder 250101 (S01)", and the whole reason stands in a block of its
own under the field, "Inkooporder 250101 (S01): 3 van de 3 artikelcodes staan op het document", one line to each order, which wraps
(reason_text says the reason alone). held says whether the store holds an order.
"""
import atexit
import hashlib
import json
import re
import shutil
import tempfile
import threading
from collections import OrderedDict
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from decimal import Decimal
from email import policy
from email.parser import BytesParser
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from aid.pipeline import PLACED_BY_BUYER
from aid.case import TEMPORARY, WORK, Case, find_cases_by_hash, sha256_file
from aid.messaging import _append_line           # a line appended in one write, a line a crash cut off ended first
from aid.po_store import PoStore, PoVersion, _item_codes
from aid.readers import ocr_text
from aid.readers.po_export import is_folder_name
from aid.settings import is_own_address
from aid.sources.mailbox import (HELD_CHARS, _body_text, _copy_name, _fold, _has_word, _sent_by, _stands_apart, find_po_numbers, open_free, reply_address,
                                 sender_of)

if TYPE_CHECKING:
    from aid.review.status import LookItem

MOST = 10                                        # the most orders likely_orders gives
KEPT_COPIES = 6                                  # the most searchable copies of scans that ItemCopies keeps
CLOSE_WAIT = 2.0                                 # seconds ItemCopies.close waits for a reading in another thread before it removes the copies all the same
PLAIN_KNOWN = 1000                               # the most documents ItemCopies remembers as needing no copy
BUYER = PLACED_BY_BUYER                          # case.json's po_found_by of a case the buyer placed: no guess (aid/pipeline.py)
WHY = ("number", "codes", "sender")              # why an order is likely, best first
TOTAL_NEAR = Decimal("0.01")                     # a total within this share of the order's total agrees with it
CLOSED = ("closed_itself", "closed_by_you")      # the states of a case (STATES of aid/review/status.py) that closed its order
EVER = 365 * 100                                 # the days case_lines looks back: every case there is
MIN_SUPPLIER_CHARS = 3                           # the fewest characters of a supplier's name that is looked for in a document's text
# The words that name a total, a line that holds one of them with no word of VAT_WORDS (or with a word of NET_WORDS) and none of
# GROSS_WORDS gives the amount of the page's total; compared as whole words, in lower case and without accents.
TOTAL_WORDS = ("totaal", "total", "totaalbedrag", "gesamt", "gesamtbetrag", "gesamtsumme", "summe", "endsumme", "orderwaarde",
               "nettowaarde", "nettobetrag")
GROSS_WORDS = ("incl", "inclusief", "inkl", "inklusive", "brutto", "gross", "including")
VAT_WORDS = ("btw", "vat", "mwst", "ust", "tax", "steuer", "belasting")
NET_WORDS = ("excl", "exclusief", "exkl", "exklusive", "excluding", "zonder", "net", "netto", "ex")
_AMOUNT = re.compile(r"(?<![\w.,])\d[\d.,]*[.,]\d{2}(?!\d|[.,]\d)")      # an amount with two decimals: 1.234,50  1,234.50  250,00
_POSITION = re.compile(r"\s*(\d{1,3})[.)]?\s+\S")                          # the start of a row of the table: its position, then a word


class Likely(NamedTuple):
    """An order that a document may belong to (see the module docstring)."""
    po_number: str
    why: str                                     # "number", "codes" or "sender"
    count: int                                   # item codes of the order on the page ("number", "codes"); figures that agree ("sender")


class Figures(NamedTuple):
    """What a first page says of the whole order: its total and the number of its lines, None for what it does not give."""
    total: Decimal | None
    lines: int | None


class Doubt(NamedTuple):
    """Something to look at before an order is chosen for a document (see doubts)."""
    kind: str                                    # "order", "sender" or "document"
    names: tuple[str, ...]                       # the orders the document names, or the suppliers the sender or the document names
    supplier: str | None                         # the supplier of the order chosen


# --- which orders a document is likely to belong to ---

def likely_orders(cases_root: Path, store: PoStore, item: "LookItem | None", text: str, sender: str | None,
                  supplier_emails: Mapping[str, str] | None = None) -> list[Likely]:
    """The orders the document of `item` may belong to, at most MOST, best first, each once, by the text of its first page and of its
    e-mail and the address of its sender (see the module docstring). `item` is the document the list is for, or None for the document
    of a case opened without a PO number (place_case); the list rests on what the caller read of it, so the item itself is not read
    here. supplier_emails is the setting of that name, the address of each
    supplier, which names the supplier of the sender; without it only the addresses that earlier cases kept name one."""
    standing = _standing(store)
    page = _fold(text)
    codes = {version.po_number: _on_page(page, version) for version in standing}
    found: list[Likely] = []
    taken: set[str] = set()
    named = [version for version in standing if len(version.po_number) >= HELD_CHARS and _stands_apart(page, _fold(version.po_number))]
    for version in sorted(named, key=lambda version: (-codes[version.po_number][0], _order(version))):
        found.append(Likely(version.po_number, "number", codes[version.po_number][0]))
        taken.add(version.po_number)
    coded = [version for version in standing if version.po_number not in taken and codes[version.po_number][0] > 0]
    for version in sorted(coded, key=lambda version: (-codes[version.po_number][0], -_share(*codes[version.po_number]), _order(version))):
        found.append(Likely(version.po_number, "codes", codes[version.po_number][0]))
        taken.add(version.po_number)
    supplier = sender_supplier(cases_root, sender, supplier_emails)
    if supplier is not None:
        figures = page_figures(text)
        skipped = closed_orders(cases_root) | taken
        opened = [version for version in standing if version.supplier == supplier and version.po_number not in skipped]
        for version in sorted(opened, key=lambda version: (_gap(figures, version), -_filed(store, version.po_number), _order(version))):
            found.append(Likely(version.po_number, "sender", _agreeing(figures, version)))
    return found[:MOST]


def _standing(store: PoStore) -> list[PoVersion]:
    """Each order of the store as it stands, in the order of its numbers; [] for a store that cannot be read."""
    try:
        return list(store.as_they_stand())
    except (OSError, ValueError):
        return []


def _order(version: PoVersion) -> tuple[int, str]:
    """The place of an order among others of the same standing: as the store gives its orders, the shorter number first and then by
    its text."""
    return len(version.po_number), version.po_number


def _on_page(page: str, version: PoVersion) -> tuple[int, int]:
    """How many of the item codes of the order stand on the folded text as words of their own, and how many codes it has."""
    codes = {code for code in _item_codes(version.document) if code.strip()}
    return (sum(1 for code in codes if _has_word(page, _fold(code))) if page else 0), len(codes)


def _share(count: int, total: int) -> float:
    return count / total if total else 0.0


def _filed(store: PoStore, po_number: str) -> float:
    """When the order as it stands was filed, as a number for sorting; 0 for one that cannot be told."""
    try:
        filed = store.filed_last(po_number)
    except (OSError, ValueError):
        return 0.0
    return filed.timestamp() if filed is not None else 0.0


def held(store: PoStore, po_number: str | None) -> bool:
    """Whether the store holds the order: a PDF version or a look of it. False for a number that cannot be the name of a folder."""
    if not is_folder_name(po_number):
        return False
    try:
        return store.as_it_stands(po_number) is not None
    except (OSError, ValueError):
        return False


# --- the supplier of a sender, and the open orders ---

def sender_supplier(cases_root: Path, sender: str | None, supplier_emails: Mapping[str, str] | None = None) -> str | None:
    """The supplier the sender's address names, as the module docstring says: the supplier whose address in `supplier_emails` it is
    (without regard to case), else the one supplier of the cases under `cases_root` that kept it as their sender; None for no
    address, for one no supplier has, and for one that earlier cases tie to two suppliers."""
    if not sender or not sender.strip():
        return None
    address = sender.strip().lower()
    for supplier, entry in (supplier_emails or {}).items():
        if entry.strip().lower() == address:
            return supplier
    suppliers = _kept_for(Path(cases_root), address)
    return next(iter(suppliers)) if len(suppliers) == 1 else None


def _kept_for(root: Path, address: str) -> set[str]:
    """The suppliers of the cases under the cases root whose case.json kept `address` as the sender, by the supplier of their saved
    result; a case without a result or a supplier, and a folder that cannot be read, name none."""
    found: set[str] = set()
    try:
        folders = [path for path in root.iterdir() if path.is_dir() and not path.name.startswith(".")]
    except OSError:
        return found
    for folder in folders:
        try:
            kept = json.loads((folder / "case.json").read_bytes()).get("sender")
            if not isinstance(kept, str) or kept.strip().lower() != address:
                continue
            supplier = json.loads((folder / "steps" / "08_result.json").read_bytes()).get("supplier")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(supplier, str) and supplier:
            found.add(supplier)
    return found


def closed_orders(cases_root: Path) -> set[str]:
    """The PO numbers of the cases under the cases root that are closed, by the buyer or by the aid itself (CLOSED), whatever their
    age: the orders whose confirmation was handled, which are no open orders. A case in review, failed or waiting leaves its order
    open, and so does one finished as replaced. An empty set for a cases root that is not there."""
    # Imported here and not at the top: aid.review.status imports aid.review.app, which imports the page at its end, and the page
    # imports this module, so that a top-level import would stop this module from importing on its own.
    from aid.review import status as aid_status
    try:
        lines = aid_status.case_lines(Path(cases_root), datetime.now(), days=EVER)
    except (OSError, ValueError, OverflowError):
        return set()
    return {line.po_number for line in lines if line.state in CLOSED and line.po_number}


# --- the figures of a page ---

def page_figures(text: str) -> Figures:
    """The total and the number of lines that the text of a first page gives, None for what it does not give. The total is the
    amount (two decimals, a decimal comma or a point) on a line that holds a word of TOTAL_WORDS: not on a line that holds a word of
    GROSS_WORDS or one of VAT_WORDS without a word of NET_WORDS, and the smallest of them when there are several, as an order's total
    is without VAT. The lines are the rows that count 1, 2, 3, ... as their position, in the order of the page, each with an amount
    in it (a row that stands out of that order is not counted)."""
    totals: list[Decimal] = []
    expected = 1
    for row in text.splitlines():
        folded = _fold(row)
        if any(_has_word(folded, word) for word in TOTAL_WORDS) and not any(_has_word(folded, word) for word in GROSS_WORDS):
            vat = any(_has_word(folded, word) for word in VAT_WORDS)
            if not vat or any(_has_word(folded, word) for word in NET_WORDS):
                amounts = _AMOUNT.findall(row)
                if amounts:
                    totals.append(_amount(amounts[-1]))
        place = _POSITION.match(row)
        if place is not None and int(place.group(1)) == expected and _AMOUNT.search(row) is not None:
            expected += 1
    return Figures(min(totals) if totals else None, expected - 1 or None)


def _amount(token: str) -> Decimal:
    """An amount as the text prints it with two decimals, a mark before them and any marks between its thousands, as a number."""
    return Decimal(f"{re.sub(r'[.,]', '', token[:-3])}.{token[-2:]}")


def _gap(figures: Figures, version: PoVersion) -> float:
    """How far the order is from the figures of the page: the mean of the share by which its total differs from the page's and the
    share by which its number of lines does, of those the page gives and the order has; 0.5 when the page gives figures and the order
    none to compare; 0 when the page gives none (so that the orders stand as they were filed)."""
    parts = []
    if figures.total is not None and version.total is not None:
        parts.append(_apart(figures.total, version.total))
    if figures.lines is not None:
        parts.append(_apart(Decimal(figures.lines), Decimal(len(version.document.lines))))
    if parts:
        return float(sum(parts) / len(parts))
    return 0.5 if figures.total is not None or figures.lines is not None else 0.0


def _apart(one: Decimal, other: Decimal) -> Decimal:
    """How far two figures are apart, as the share of the larger: 0 for the same, 1 for one that is 0."""
    largest = max(abs(one), abs(other))
    return abs(one - other) / largest if largest else Decimal(0)


def _agreeing(figures: Figures, version: PoVersion) -> int:
    """How many of the two figures of the page agree with the order's: its number of lines exactly, its total within TOTAL_NEAR."""
    lines = figures.lines is not None and figures.lines == len(version.document.lines)
    total = figures.total is not None and version.total is not None and version.total > 0 and abs(figures.total - version.total) <= version.total * TOTAL_NEAR
    return int(lines) + int(total)


# --- what to look at before an order is chosen ---

def doubts(cases_root: Path, store: PoStore, text: str, sender: str | None, po_number: str, pattern: str,
           supplier_emails: Mapping[str, str] | None = None) -> list[Doubt]:
    """What the buyer is to look at when he chooses the order `po_number` for a document with this text and sender, in this order:
    "order" for the numbers of other orders that the text names, "sender" for the supplier the sender names when it is not the
    order's, "document" for the suppliers of the store that the text names when the order's is not among them (and not the one the
    sender's doubt named). `pattern` is the PO number pattern of the settings. [] for an order the store does not hold; for an order
    that has no supplier only the doubt of the orders can be told."""
    if not held(store, po_number):
        return []
    chosen = store.as_it_stands(po_number)
    standing = _standing(store)
    found = []
    others = [number for number in _named_orders(standing, text, pattern) if number != po_number]
    if others:
        found.append(Doubt("order", tuple(others), chosen.supplier))
    if not chosen.supplier:
        return found
    said = None
    wanted = sender_supplier(cases_root, sender, supplier_emails)
    if wanted is not None and wanted != chosen.supplier:
        found.append(Doubt("sender", (wanted,), chosen.supplier))
        said = wanted
    page = _fold(text)
    named = sorted({version.supplier for version in standing
                    if version.supplier and len(version.supplier) >= MIN_SUPPLIER_CHARS and _has_word(page, _fold(version.supplier))})
    fresh = [name for name in named if name != said]
    if named and chosen.supplier not in named and fresh:
        found.append(Doubt("document", tuple(fresh), chosen.supplier))
    return found


def _named_orders(standing: list[PoVersion], text: str, pattern: str) -> list[str]:
    """The numbers of the orders that the text names: those the PO number pattern finds in it, in the order they stand, held or not,
    then those of the store that stand in it as a token of their own, in the store's order."""
    try:
        numbers = find_po_numbers(text, pattern)
    except re.error:
        numbers = []
    page = _fold(text)
    for version in standing:
        if len(version.po_number) >= HELD_CHARS and version.po_number not in numbers and _stands_apart(page, _fold(version.po_number)):
            numbers.append(version.po_number)
    return numbers


# --- the words ---

def reason_text(likely: Likely, strings: Mapping[str, str], total: int | None = None) -> str:
    """Why the order is likely, in words in the language of `strings` (STRINGS["nl"] or STRINGS["en"] of aid/review/i18n.py):
    "3 van de 3 artikelcodes staan op het document"; `total` is how many item codes the order has, for the reason "codes"."""
    if likely.why == "codes":
        return strings["place_why:codes"].format(count=likely.count, total=total if total is not None else "?")
    if likely.why == "number":
        return strings["place_why:number_codes"].format(count=likely.count) if likely.count else strings["place_why:number"]
    return strings[("place_why:sender", "place_why:sender_one", "place_why:sender_two")[min(max(likely.count, 0), 2)]]


def option_label(store: PoStore, likely: Likely, strings: Mapping[str, str]) -> str:
    """The order as the field's choice names it, short: "Inkooporder 250101 (S01)", without the supplier's name for an order that has none.
    The reason of the order is no part of it (option_reason): a reason of a sentence was cut off by the field at 1366 pixels, where the
    buyer could not read it (the second reader's finding 9). Plain text, which the field shows as it is."""
    supplier = _standing_of(store, likely)[0]
    return strings["place_option" if supplier else "place_option_bare"].format(po=likely.po_number, supplier=supplier or "")


def option_reason(store: PoStore, likely: Likely, strings: Mapping[str, str]) -> str:
    """The order and why it is likely, as the line under the field says it: "Inkooporder 250101 (S01): 3 van de 3 artikelcodes staan op
    het document", the whole reason, which the page lets wrap. Plain text."""
    return strings["place_reason_line"].format(option=option_label(store, likely, strings), why=reason_text(likely, strings, _standing_of(store, likely)[1]))


def _standing_of(store: PoStore, likely: Likely) -> tuple[str | None, int | None]:
    """The supplier of the order as the store holds it now and how many item codes it has; None for what the store does not tell."""
    try:
        standing = store.as_it_stands(likely.po_number)
    except (OSError, ValueError):
        standing = None
    supplier = standing.supplier if standing is not None else None
    total = len({code for code in _item_codes(standing.document) if code.strip()}) if standing is not None else None
    return supplier, total


# --- the searchable copy of a scan left to the buyer ---

class ItemCopy(NamedTuple):
    """The searchable copy of the document of an item, beside the document as it came, in a folder of ItemCopies; the record of the copy stands
    beside the copy (ocr_record of aid/readers/ocr_text.py)."""
    copy: Path
    original: Path

    @property
    def files(self) -> list[Path]:
        """The files of the case a scan opens, in their order: the copy first, since every step reads the first file, then the document."""
        return [self.copy, self.original]


class ItemCopies:
    """The searchable copies that the review page has made of the scans left to the buyer (see the module docstring): one for each document, by
    the sha256 of its bytes, the file name it came under and the cases root it is made under, the newest KEPT_COPIES of them. of() makes a copy
    at its first call for a document and gives the same files afterwards, as long as they are there; the page's handlers run in threads, so one
    lock holds the making of a copy, and a second thread that asks for the same document waits for the first copy and takes it."""

    def __init__(self, keep: int = KEPT_COPIES):
        self._keep, self._lock, self._atexit = keep, threading.Lock(), False
        self._held: OrderedDict[tuple[str, str, str], tuple[Path, ItemCopy]] = OrderedDict()           # (cases root, sha256, name) -> (folder, copy)
        self._plain: set[tuple[str, str, str]] = set()                                                   # the documents found to need no copy

    def of(self, cases_root: Path, name: str, data: bytes) -> ItemCopy | None:
        """The copy of the document `data`, which came under the file name `name`, made under `cases_root`; None for a document with no picture page, which
        needs none (remembered, so that it is looked at once). Raises what the OCR raises (aid/readers/ocr_text.py searchable_copy); nothing is kept of a
        copy that failed."""
        key = (str(Path(cases_root)), hashlib.sha256(data).hexdigest(), Path(name).name)
        with self._lock:
            if key in self._plain:                                            # known to have no picture page: its bytes say so for good
                return None
            held = self._held.get(key)
            if held is not None and all(path.is_file() for path in (*held[1].files, held[1].copy.with_suffix(".ocr.json"))):
                self._held.move_to_end(key)
                return held[1]
            if held is not None:                                              # its files are gone: the runner emptied the work folder
                self._drop(key)
            work = Path(cases_root) / TEMPORARY / WORK
            before = [folder for folder in (work, work.parent, work.parent.parent) if not folder.exists()]       # the innermost first
            work.mkdir(parents=True, exist_ok=True)
            folder = Path(tempfile.mkdtemp(prefix="aid_review_copy_", dir=work))
            try:
                made = self._make(folder, name, data)
            except BaseException:
                self._remove(folder, before)
                raise
            if made is None:
                self._remove(folder, before)                                  # nothing to keep but the knowledge that the document needs no copy
                if len(self._plain) >= PLAIN_KNOWN:
                    self._plain.clear()
                self._plain.add(key)
                return None
            self._held[key] = (folder, made)
            if not self._atexit:
                atexit.register(self.close)
                self._atexit = True
            while len(self._held) > self._keep:
                self._drop(next(iter(self._held)))
            return made

    @staticmethod
    def _make(folder: Path, name: str, data: bytes) -> ItemCopy | None:
        """The document written into `folder` under its own name, and its copy beside it (the name the intake gives a copy, _copy_name), or None when the
        document has no picture page."""
        original = folder / Path(name).name
        original.write_bytes(data)
        if not ocr_text.picture_pages(original):
            return None
        copy = folder / _copy_name(original)
        ocr_text.searchable_copy(original, copy)
        return ItemCopy(copy, original)

    @staticmethod
    def _remove(folder: Path, made: list[Path]) -> None:
        """Remove a folder of a copy and, as work_copy_folder of aid/case.py does, the folders that were made for it (`made`, the innermost first) while
        they are empty, so that a document that needs no copy, or a copy that failed, leaves no folder of its own behind."""
        shutil.rmtree(folder, ignore_errors=True)
        for parent in made:
            try:
                parent.rmdir()
            except OSError:                       # not empty: another copy, the page's files, or a case
                break

    def _drop(self, key: tuple[str, str, str]) -> None:
        folder, _ = self._held.pop(key)
        shutil.rmtree(folder, ignore_errors=True)

    def forget(self) -> None:
        """Remove every copy this object holds."""
        with self._lock:
            for key in list(self._held):
                self._drop(key)

    def close(self) -> None:
        """What atexit calls, so that no folder of a copy is left behind when the page ends: every copy is removed as forget removes it, but the lock is
        waited for CLOSE_WAIT seconds only, since the thread of a handler that is still reading a picture when the process ends holds it for good, and the
        end of the process must never wait for it."""
        got = self._lock.acquire(timeout=CLOSE_WAIT)
        try:
            for key in list(self._held):
                self._drop(key)
        finally:
            if got:
                self._lock.release()


# --- the e-mail of a document ---

def email_text(eml: Path) -> str:
    """The text of an e-mail as the intake reads it for a PO number (extract_eml of aid/sources/mailbox.py): its subject, then its
    body, a line to each line of text, without writing the attachments. "" for an e-mail that cannot be read."""
    try:
        message = BytesParser(policy=policy.default).parsebytes(Path(eml).read_bytes())
        subject = " ".join(str(message["subject"] or "").split())
        return "\n".join(part for part in (subject, _body_text(message)) if part)
    except (OSError, ValueError, LookupError, AttributeError, UnicodeError):
        return ""


def item_sender(eml: Path, own: Iterable[str | None], po_senders: Iterable[str] = ()) -> str | None:
    """The address a reply to the e-mail goes to, in lower case, as the intake keeps it for a case (the Reply-To address, else the
    From address), whatever the setting sender_as_supplier_address says; None when it is one address of the aid's own side (`own`:
    the buyer's, the aid's, the mailbox's: the buyer forwarded the e-mail) or of a sender of the PO e-mails (`po_senders`, addresses
    or domains), when it is no single address with nothing around it, and for an e-mail that cannot be read."""
    try:
        sender, address = sender_of(eml), reply_address(eml)
    except (OSError, AttributeError, ValueError, IndexError, LookupError):
        return None
    mine = {entry.strip().lower() for entry in own if entry and entry.strip()}
    if sender is None or address is None or {sender, address} & mine or not is_own_address(address):
        return None
    senders = list(po_senders)
    if senders and (_sent_by(sender, senders) or _sent_by(address, senders)):
        return None
    return address


# --- placing ---

def place_item(cases_root: Path, item: "LookItem", po_number: str, now: datetime, document: Path | list[Path],
               sender: str | None = None) -> str:
    """Open a case for the document of the item as a confirmation of the order `po_number`, found by the buyer (BUYER), and note the
    item handled at `now`; return the case id. `document` is the item's document as a file under the name it had (see the module
    docstring), or the files of the case in their order when there is more than one (the searchable copy of a scan first, then the
    original), of which one must be the document. Raises ValueError, writing nothing, for an item no line of review_items.jsonl
    gives, one that is handled already, files none of which has the bytes the scan noted for the item, and an order that cannot be
    the name of a folder; open_free's errors (FileNotFoundError, FileExistsError) and a failure to write the mark are not caught.
    The case keeps `sender` (the address a reply goes to) as case.json's sender. A
    case opened for the same document and the same order by an earlier press, which could not mark the item, is the case returned:
    no second case is opened."""
    from aid.review import status as aid_status     # here and not at the top, as closed_orders says
    root = Path(cases_root)
    files = [Path(document)] if isinstance(document, (str, Path)) else [Path(one) for one in document]
    current = aid_status.look_item(root, item.item_id)
    if current is None:
        raise ValueError("the item is not a document left to the buyer: no line of review_items.jsonl gives it")
    if current.handled_at is not None:
        raise ValueError("the document is noted as handled already, so it is not placed")
    if not is_folder_name(po_number):
        raise ValueError("the order cannot be the name of a folder, so no case can be opened for it")
    if current.sha256 is not None and current.sha256 not in {sha256_file(one) for one in files}:
        raise ValueError("the file given is not the document of the item: its bytes differ from those the scan noted")
    earlier = next((case for case in find_cases_by_hash(root, current.sha256)
                    if case.po_number == po_number and case.po_found_by == BUYER), None) if current.sha256 is not None else None
    case_id = earlier.case_id if earlier is not None else open_free(root, "confirmation", files, po_number, now, BUYER, sender).case_id
    _append_line(root / aid_status.HANDLED_ITEMS_FILE, json.dumps(aid_status.handled_mark(current, now), ensure_ascii=False))
    return case_id


def failed_unplaced(case: Case) -> bool:
    """Whether `case` is a failed case that the field may place (the second reader's finding 2): a confirmation opened without a PO
    number whose saved result is "failed", that the buyer has not noted as handled (status.HANDLED_FILE), that was not replaced and on
    which nothing was done (untouched of aid/review/close.py). Such a case shows its likely orders and the field as a waiting case
    without a number does, since the aid found no order for it either; a failed case with a PO number never does. A case whose result
    cannot be read is not placed."""
    from aid.review import status as aid_status         # here and not at the top, as closed_orders says
    from aid.review.app import _saved_result, marked_replaced
    from aid.review.close import untouched
    if case.po_number is not None or not untouched(case) or (case.root / aid_status.HANDLED_FILE).exists() or marked_replaced(case.root):
        return False
    try:
        return _saved_result(case).status == "failed"
    except (OSError, ValueError, KeyError, TypeError):
        return False


def place_case(cases_root: Path, case: Case, po_number: str, now: datetime, language: str) -> str:
    """Open a new case for the input files of `case`, which was opened without a PO number, as a confirmation of the order `po_number`,
    found by the buyer (BUYER) and with the sender `case` kept, and finish `case` as replaced by it at `now` (finish_replaced of
    aid/review/close.py, with its digest line in `language`); return the new case's id. The new case is opened at `now`, but never at or
    before the second `case` was opened in (_not_before), so that it is the later of the two. Raises ValueError, writing nothing, for a
    case that has a PO number, for one on which something was done (checked_again of aid/review/close.py gives None: a decision, a
    write, a message, a close or a replacement) and for an order that cannot be the name of a folder; open_free's errors and a failure to
    finish the old case are not caught. A case that an earlier press opened for the same document and the same order, found by the
    buyer and not itself replaced, is the case returned: no second case is opened, and the old case is finished."""
    from aid.review.close import checked_again, finish_replaced     # here and not at the top, as closed_orders says
    root = Path(cases_root)
    if case.po_number is not None:
        raise ValueError("the case has a PO number of its own, so it is not placed")
    if checked_again(case) is None and not failed_unplaced(case):
        raise ValueError("something was done on the case (a decision, a message, a close or a replacement), or it did not fail without "
                         "a PO number, so it is not placed")
    if not is_folder_name(po_number):
        raise ValueError("the order cannot be the name of a folder, so no case can be opened for it")
    earlier = _opened_by_an_earlier_press(root, case, po_number)
    case_id = earlier.case_id if earlier is not None else open_free(root, case.kind, case.input_files, po_number, _not_before(case, now), BUYER,
                                                                      case.sender).case_id
    finish_replaced(case, case_id, now, language)
    return case_id


def _opened_by_an_earlier_press(root: Path, case: Case, po_number: str) -> Case | None:
    """The case for the same input files as `case` (the same sha256 for each, in the same order) and the order `po_number` that the
    buyer placed and that has not been replaced itself, or None: what a press that failed after it opened its case left."""
    from aid.review.close import replaced
    if not case.input_files:
        return None
    digests = [sha256_file(one) for one in case.input_files]
    for other in find_cases_by_hash(root, digests[0]):
        if (other.case_id != case.case_id and other.po_number == po_number and other.po_found_by == BUYER and other.sender == case.sender
                and [sha256_file(one) for one in other.input_files] == digests and not replaced(other)):
            return other
    return None


def _not_before(case: Case, now: datetime) -> datetime:
    """When to open the case that replaces `case`: at `now`, but no earlier than one second after `case` was opened (by its case.json), so
    that the replacement is always the later case and has an id of its own, as the runner opens the case that replaces one (aid/runner.py,
    _not_before); `now` when the time `case` was opened cannot be read."""
    try:
        opened = datetime.fromisoformat(json.loads((case.root / "case.json").read_text(encoding="utf-8"))["opened_at"])
        if (opened.utcoffset() is None) != (now.utcoffset() is None):          # a time without a zone is local time
            gap = now.astimezone() - opened.astimezone()
        else:
            gap = now - opened
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return now
    return now if gap >= timedelta(seconds=1) else now + (timedelta(seconds=1) - gap)
