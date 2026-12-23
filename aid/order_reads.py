"""What aid/unconfirmed.py and aid/changed_orders.py read of the PO store, of the case folders and of the buyer's notes, in one place so
that both read each file the same way and keep one cache; and the orders that a document names that is no case of theirs (named_elsewhere).
It does not import the page library, and it writes only the buyer's notes (append_note). Nothing here writes into a case or the store.

The orders. stored_orders gives each order of the store as it stands (a PDF version, or a look from an export when that is newer;
as_it_stands of aid/po_store.py), read from its po.json files alone and kept by their sizes and times, so that a second call reads
only what changed: Order holds what the two modules need of it (its supplier, the date it was sent, the day of its first filing, its
earliest delivery date, and which print it stands as: its folder, its version number as the store gives it, its sha256 and the time it
was filed). The date an order was sent (Order.printed) is the earliest date that a PDF version of it prints, whatever print stands now,
so an order that nobody confirmed since 2 November and was printed again on 21 December waits since 2 November; an order none of whose PDF
versions prints a date has none, and the day the store first filed it (Order.filed) stands in its place.
print_of reads the whole print when a module needs its lines.

The cases. confirmations gives, for each PO number, the case folders of the kind confirmation that name it, oldest first (CaseRef): a case
counts unless it is a cart, names no order, was replaced by another (capture.json holds replaced_by, or steps/09_close.json holds a
replacement), or is a try-out's. A try-out is told by is_tryout of aid/tryout_mark.py, which reads the first page with a PDF library, about
10 ms for a made-up page, too slow for three thousand cases: a document is looked at that way only when its file name says "proef" (the aid
names a try-out "PROEF orderbevestiging <PO> <time>.pdf"), or its first or last 32 KB hold "try-out" (the title the aid gives the PDF of a
try-out) or FIRST_ROW, or it is a page saved as HTML. A try-out that was renamed and saved again by another program, which leaves neither
mark, counts as a confirmation. A case is kept by the sizes and times of its case.json, capture.json, steps/09_close.json and first input
file. result_of reads the result of one case, and compared_versions the sha256 of each version that step 01 of a case holds (nothing
else of step 01 is kept, as a step 01 holds the whole PO of each version); compared_print reads the version itself again, when the changes
must be told anew; printed_day reads the date the confirmation prints (step 02). All are kept by the size and time of their file.

Orders named on another document (named_elsewhere). A document of more than one order is a case of one of them at most. The others are
named by the step 02_several_orders.json of that case (other_orders of aid/linked.py, written only with several_orders_to_buyer on), or,
when the scan could not tell which order the document confirms and left it to the buyer ("more than one PO number"), by the document
itself: its file in processed/ of the watched folder (found as the page finds it: the name or with _2, _3 and so on before the
extension, the bytes with the sha256 of its line) and the text of its e-mail are read for numbers, once per file. A scan has no text to
read there, and a document that names two orders on different pages while the setting is off becomes a case of one of them, with no note
of the other: neither is known here, since no other document is read for it.

The notes. <cases_root>/unconfirmed_marks.jsonl holds the buyer's notes, one JSON line each, appended in one write (append_note), as the
review page appends the marks of review_items_handled.jsonl. A line that cannot be read, one of a kind that is not known, and one whose
time cannot be read are passed over; a file that cannot be opened (held by another program) is Notes.unread, which the callers count.
notes gives them as they stand:
    {"what": "asked", "po": "250106", "at": "2026-12-22T09:30:00"}       the buyer asked the supplier for the confirmation
    {"what": "not_needed", "po": ..., "at": ...}                          no confirmation is expected for the order
    {"what": "back", "po": ..., "at": ...}                                takes the order's last "not_needed" back (also "of": "not_needed")
    {"what": "all_until", "day": "2026-12-22", "at": ...}                 every order sent on or before that day is known
    {"what": "back", "of": "all_until", "at": ...}                        takes the last "all_until" away (the one before it counts again)
    {"what": "seen", "po": ..., "version": 2, "print": "<sha256>", "at": ...}   the buyer saw what changed in the order at that version
    {"what": "back", "of": "seen", "po": ..., "at": ...}                  takes the order's last "seen" back
The last line about an order counts in each chain: "not_needed" with "back", "asked" alone, "seen" with "back of seen" (a stack: back takes
the last seen away), and the last "all_until" (also a stack: "back of all_until" takes the last away and the one before it counts again).

A folder that cannot be read is never cached, so that a momentary failure (a file another program holds) is not remembered, and is counted.
"""
import hashlib
import io
import json
import os
import re
import threading
from datetime import date, datetime
from email import policy
from email.parser import BytesParser
from pathlib import Path
from typing import NamedTuple

from aid.case import _read_meta
from aid.comparison import date_span
from aid.messaging import _append_line
from aid.po_store import PoVersion
from aid.review.app import CAPTURE_FILE
from aid.review.close import CLOSE_NAME, CLOSE_STEP, REPLACED
from aid.tryout_mark import FIRST_ROW, PAGES, is_tryout

MARKS_FILE = "unconfirmed_marks.jsonl"           # in the cases root: the buyer's notes (module docstring)
NOTES = ("asked", "not_needed", "back", "all_until", "seen")
CACHED_ROOTS = 8                                 # the stores and the cases roots whose reads the cache keeps
HEAD_TAIL = 32 * 1024                            # the bytes of a document's start and end that are looked at for the marks of a try-out
TRYOUT_MARKS = (b"try-out", FIRST_ROW.encode("utf-8"), FIRST_ROW.encode("latin-1", "ignore"))
RESULT = "steps/08_result.json"
STEP_01 = "steps/01_po_versions.json"
STEP_02 = "steps/02_read_document.json"
STEP_SEVERAL = "steps/02_several_orders.json"   # the other orders that a case's document names (other_orders of aid/linked.py)
LEFT_FILES = 256                                 # the documents left to the buyer whose numbers the cache keeps
ALL_DAYS = 10 ** 4                               # the days of review_items: every document there is
_FOLDER = re.compile(r"[ve](?:0|[1-9][0-9]*)")   # the folder of a version of an order ("v2") or of a look from an export ("e1")
_CLOSE = f"steps/{CLOSE_STEP:02d}_{CLOSE_NAME}.json"
_LOCK = threading.Lock()                         # the review page reads in threads of its own


class Order(NamedTuple):
    """What is read of an order as it stands."""
    po_number: str
    supplier: str | None
    printed: date | None                         # the date it was sent: the earliest date a PDF version prints (module docstring)
    filed: date                                  # the day of the earliest po.json: the first filing of the order
    first_delivery: date | None                  # the earliest delivery date of its lines, each by its last day
    delivery_text: str | None                    # that delivery date as the line prints it in normal form: a day, a week or a range
    stands: str                                  # the folder of the print the order stands as: "v2", "e1"
    version: int                                 # its version number as the store gives it (a look has the latest PDF version's, else 1)
    sha256: str | None                           # of the file the print was read from
    filed_ns: int                                # the modification time of its po.json, in nanoseconds
    path: Path                                   # its po.json


class CaseRef(NamedTuple):
    """A case that confirms an order."""
    case_id: str
    opened: datetime                             # of its case.json; the time in its name when that cannot be read
    also: tuple[str, ...] = ()                   # the other orders that its document names (step 02_several_orders.json)


class Named(NamedTuple):
    """Where a document that is no case of an order names that order (see the module docstring)."""
    where: str                                   # "case", "waiting" (left to the buyer) or "looked" (left to him and marked handled)
    po_number: str | None = None                 # for "case": the order of the case, and the day the case was opened
    day: date | None = None


class CaseResult(NamedTuple):
    """What the result of a case says of the comparison: its status and the version it selected (None for none)."""
    status: str
    version: int | None


_ORDERS: dict[Path, dict[str, tuple[tuple, Order | None]]] = {}      # by store root, by order folder: the po.json files' stats, the read
_CASES: dict[Path, dict[str, tuple[tuple, str | None, str | None, datetime, tuple[str, ...]]]] = {}   # by cases root, by folder: stats,
                                                                                                    # PO number, file, opening, others named
_LEFT: dict[tuple[str, str, str], tuple[str, ...]] = {}     # by the file, its sha256 and the PO pattern: the numbers it names
_ITEMS: dict[Path, tuple[tuple, list]] = {}                  # by cases root: the stats of the two files of the items left to him, the items
_RESULTS: dict[Path, dict[str, tuple[tuple, CaseResult | None]]] = {}
_STEPS: dict[Path, dict[str, tuple[tuple, dict[int, str | None]]]] = {}


# --- the orders ---

def latest_sent(order: Order) -> date:
    """The latest day on which the order can have been sent, which the buyer's day of the old orders is held against: the day it prints;
    for an order that prints none, the day it was first filed, or its first delivery when that is earlier (an order is sent before it is
    delivered)."""
    if order.printed is not None:
        return order.printed
    return min(order.filed, order.first_delivery) if order.first_delivery is not None else order.filed


def stored_orders(root: Path) -> tuple[list[Order], int]:
    """The orders of the store as they stand, in the order of the numbers (the shorter number first, then by its text), and how many
    folders could not be read. A folder that holds no version and no look is no order and is not counted; a store that is not there
    holds none."""
    root = Path(root)
    known = _ORDERS.get(root.absolute(), {})
    seen: dict[str, tuple[tuple, Order | None]] = {}
    orders, bad = [], 0
    try:
        folders = sorted((e.name for e in os.scandir(root) if not e.name.startswith(".") and e.is_dir()), key=lambda n: (len(n), n))
    except OSError:
        folders = []
    for name in folders:
        try:
            entries = _entries(root / name)
            if not entries:
                continue
            stats = tuple(entries.values())
            hit = known.get(name)
            order = hit[1] if hit is not None and hit[0] == stats else _read_order(root / name, entries)
        except Exception:                        # a folder that goes or breaks meanwhile: passed over, and read again next time
            bad += 1
            continue
        seen[name] = (stats, order)
        orders.append(order)
    _keep(_ORDERS, root.absolute(), seen)
    return orders, bad


def print_of(order: Order) -> PoVersion:
    """The print the order stands as, read whole (a PoVersion, as the store would give it but for a look's version number and supplier,
    which are those of Order). Raises when its po.json cannot be read."""
    version = PoVersion.model_validate_json(order.path.read_bytes())
    return version.model_copy(update={"version": order.version, "supplier": order.supplier})


def _entries(folder: Path) -> dict[str, tuple]:
    """The versions and looks of the order folder that hold a po.json, each as its folder name with the po.json's name, size and time."""
    found = {}
    for entry in os.scandir(folder):
        if _FOLDER.fullmatch(entry.name) and entry.is_dir():
            try:
                held = os.stat(os.path.join(entry.path, "po.json"))
            except FileNotFoundError:
                continue
            found[entry.name] = (entry.name, held.st_size, held.st_mtime_ns)
    return dict(sorted(found.items()))


def _read_order(folder: Path, entries: dict[str, tuple]) -> Order:
    """The order as it stands (the latest PDF version, or the latest look when it was filed after the latest version or the order has
    no version, as PoStore.as_it_stands has it) from its po.json: raises for a file that cannot be read."""
    versions = sorted((int(name[1:]), name) for name in entries if name[0] == "v")
    looks = sorted((int(name[1:]), name) for name in entries if name[0] == "e")
    version = versions[-1][1] if versions else None
    look = looks[-1][1] if looks else None
    stands = look if look is not None and (version is None or entries[look][2] > entries[version][2]) else version
    data = _json(folder / stands / "po.json")
    supplier = _text(data.get("supplier"))
    if supplier is None and stands == look and version is not None:
        supplier = _text(_json(folder / version / "po.json").get("supplier"))
    printed = _earliest_printed(folder, versions, data if stands == version else None)
    number = versions[-1][0] if stands == look and versions else (1 if stands == look else int(stands[1:]))
    sha = data.get("sha256")
    filed = datetime.fromtimestamp(min(entry[2] for entry in entries.values()) / 1e9).date()
    first = _first_delivery(data["document"]["lines"])
    return Order(folder.name, supplier, printed, filed, first[0] if first else None, first[1] if first else None, stands, number,
                 sha if isinstance(sha, str) else None, entries[stands][2], folder / stands / "po.json")


def _earliest_printed(folder: Path, versions: list[tuple[int, str]], standing: dict | None) -> date | None:
    """The earliest date that a PDF version of the order prints (its version_date), None when none prints one that reads. `standing` is
    the po.json already read of the version the order stands as, when it is a version."""
    days = []
    for _, name in versions:
        data = standing if standing is not None and name == f"v{versions[-1][0]}" else _json(folder / name / "po.json")
        if isinstance(data.get("version_date"), str):
            try:
                days.append(date.fromisoformat(data["version_date"]))
            except ValueError:
                continue
    return min(days, default=None)


def _json(path: Path) -> dict:
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict):
        raise ValueError(f"{path.parent.parent.name}: {path.name} holds no object")
    return data


def _text(value) -> str | None:
    return value.strip() or None if isinstance(value, str) else None


def _first_delivery(lines: list) -> tuple[date, str] | None:
    """The earliest delivery date of the lines, each by its last day (a week or a range, aid.comparison.date_span), with the value as the
    line prints it; None when no line's date reads."""
    days = []
    for line in lines:
        value = line.get("delivery_date", {}).get("value") if isinstance(line, dict) else None
        if isinstance(value, str):
            try:
                days.append((date_span(value)[1], value))
            except ValueError:
                continue
    return min(days, default=None)


# --- the cases ---

def confirmations(root: Path) -> tuple[dict[str, list[CaseRef]], int]:
    """The cases that confirm an order (see the module docstring) by the PO number they name, each list oldest first (by the time of
    opening, then the case id), and how many case folders could not be read. A folder without a case.json is no case."""
    root = Path(root)
    known = _CASES.get(root.absolute(), {})
    seen: dict[str, tuple[tuple, str | None, str | None, datetime, tuple[str, ...]]] = {}
    found: dict[str, list[CaseRef]] = {}
    bad = 0
    try:
        folders = [e for e in os.scandir(root) if not e.name.startswith(".") and e.is_dir()]
    except OSError:
        folders = []
    for entry in folders:
        path = Path(entry.path)
        try:
            hit = known.get(entry.name)
            stats = _stats(path, hit[2] if hit is not None else None)
            if stats is None:
                continue
            if hit is not None and hit[0] == stats:
                number, first, opened, also = hit[1], hit[2], hit[3], hit[4]
            else:
                number, first, opened = _read_case(path)
                also = _also(path) if number is not None else ()
                stats = _stats(path, first)
        except Exception:                        # torn, held by another program or gone meanwhile: passed over, read again next time
            bad += 1
            continue
        if also is None:                         # the step of the other orders is held: the case counts, and is read again next time
            also = ()
        else:
            seen[entry.name] = (stats, number, first, opened, also)
        if number is not None:
            found.setdefault(number, []).append(CaseRef(entry.name, opened, also))
    _keep(_CASES, root.absolute(), seen)
    for refs in found.values():
        refs.sort(key=lambda ref: (ref.opened, ref.case_id))
    return found, bad


def _stats(folder: Path, first: str | None) -> tuple | None:
    """The size and time of the files a case's reading is told by (None for one that is not there); None for a folder without a
    case.json, which is no case."""
    found = []
    for name in ("case.json", CAPTURE_FILE, _CLOSE, f"input/{first}" if first else "", STEP_SEVERAL):
        try:
            held = os.stat(folder / name) if name else None
        except OSError:
            held = None
        found.append((held.st_size, held.st_mtime_ns) if held is not None else None)
    return tuple(found) if found[0] is not None else None


def _read_case(folder: Path) -> tuple[str | None, str | None, datetime]:
    """The PO number the case confirms (None for a case that confirms none: a cart, a case without a number, a replaced case, a
    try-out's), the name of its first input file and its time of opening; raises ValueError for a case.json that cannot be read."""
    meta = _read_meta(folder)
    files = meta["files"]
    first = files[0]["name"] if files and isinstance(files[0]["name"], str) else None
    try:
        opened = datetime.fromisoformat(meta["opened_at"])
    except (KeyError, TypeError, ValueError):
        try:                                     # a case.json without it: the time in the case's name, "<PO>_<YYYYmmddTHHMMSS>"
            opened = datetime.strptime(folder.name.rpartition("_")[2], "%Y%m%dT%H%M%S")
        except ValueError:
            opened = datetime.min
    opened = opened.astimezone().replace(tzinfo=None) if opened.tzinfo is not None else opened
    number = meta["po_number"]
    if meta["kind"] != "confirmation" or not isinstance(number, str) or not number or _replaced(folder) or _tryout(folder, first):
        return None, first, opened
    return number, first, opened


def _also(folder: Path) -> tuple[str, ...] | None:
    """The other orders that the case's document names (step 02_several_orders.json); () without the step, or with one that holds no
    list of numbers; None when the step cannot be opened, so that it is read again."""
    try:
        data = (folder / STEP_SEVERAL).read_bytes()
    except FileNotFoundError:
        return ()
    except OSError:
        return None
    try:
        return tuple(number for number in json.loads(data)["orders"] if isinstance(number, str))
    except (ValueError, KeyError, TypeError):
        return ()


def _replaced(folder: Path) -> bool:
    """Whether the case was replaced by another: its capture.json holds replaced_by, or its close records hold a replacement
    (marked_replaced and replaced of aid/review)."""
    for name in (CAPTURE_FILE, _CLOSE):
        try:
            data = json.loads((folder / name).read_bytes())
        except (OSError, ValueError):
            continue
        if name == CAPTURE_FILE and isinstance(data, dict) and data.get("replaced_by") is not None:
            return True
        records = data.get("records") if isinstance(data, dict) else None
        if name == _CLOSE and isinstance(records, list) and any(isinstance(r, dict) and r.get("action") == REPLACED for r in records):
            return True
    return False


def _tryout(folder: Path, first: str | None) -> bool:
    """Whether the case's document is a try-out's: is_tryout of aid/tryout_mark.py, asked only for a document that may be one (see
    the module docstring). A document that cannot be read counts as a supplier's."""
    if first is None:
        return False
    path = folder / "input" / first
    suffix = path.suffix.lower()
    if suffix in PAGES:
        return is_tryout(path)
    if suffix != ".pdf":
        return False
    try:
        if "proef" not in first.lower() and not _marked(path):
            return False
    except OSError:                              # gone, a folder, or held by another program: no try-out, as a document that cannot be read
        return False
    return is_tryout(path)


def _marked(path: Path) -> bool:
    """Whether the first or the last HEAD_TAIL bytes of the file hold a mark of a try-out."""
    with open(path, "rb") as f:
        head = f.read(HEAD_TAIL)
        size = f.seek(0, os.SEEK_END)
        tail = b""
        if size > HEAD_TAIL:
            f.seek(max(HEAD_TAIL, size - HEAD_TAIL))
            tail = f.read()
    return any(mark in head or mark in tail for mark in TRYOUT_MARKS)


def named_elsewhere(cases_root: Path, confirmed: dict[str, list[CaseRef]], watched: Path, pattern: str, now: datetime) -> dict[str, Named]:
    """For each PO number that a document names that is no case of that order: where (module docstring). `confirmed` is what
    confirmations gave, `watched` the watched folder and `pattern` the PO number pattern of the settings. A document that waits for the
    buyer comes first, then the newest case, then a document that he marked handled."""
    found: dict[str, tuple[tuple[int, datetime], Named]] = {}

    def keep(number: str, rank: int, when: datetime, named: Named) -> None:
        if number not in found or (rank, when) > found[number][0]:
            found[number] = ((rank, when), named)

    for po_number, refs in confirmed.items():
        for ref in refs:
            for number in ref.also:
                keep(number, 1, ref.opened, Named("case", po_number, ref.opened.date()))
    for item in _left_items(Path(cases_root), now):
        if item.reason == "many":
            for number in _left_numbers(Path(watched), item.file, item.sha256, pattern):
                keep(number, 2 if item.state == "look" else 0, item.time, Named("waiting" if item.state == "look" else "looked"))
    return {number: named for number, (_, named) in found.items()}


def _left_items(root: Path, now: datetime) -> list:
    """The documents left to the buyer under the cases root, waiting or handled, as review_items of aid/review/status.py gives them; read
    again only when review_items.jsonl or review_items_handled.jsonl changed."""
    from aid.review import status                # here: status imports the scan, which the two modules do not need otherwise
    stats: list[tuple[int, int] | None] = []
    for name in (status.REVIEW_ITEMS_FILE, status.HANDLED_ITEMS_FILE):
        try:
            found = os.stat(root / name)
            stats.append((found.st_size, found.st_mtime_ns))
        except FileNotFoundError:
            stats.append(None)
        except OSError:                          # held by another program: nothing is kept
            return status.review_items(root, now, days=ALL_DAYS)
    key, kept = root.absolute(), tuple(stats)
    if key in _ITEMS and _ITEMS[key][0] == kept:
        return _ITEMS[key][1]
    items = status.review_items(root, now, days=ALL_DAYS)
    with _LOCK:
        _ITEMS[key] = (kept, items)
        while len(_ITEMS) > CACHED_ROOTS:
            _ITEMS.pop(next(iter(_ITEMS)))
    return items


def _left_numbers(watched: Path, file: str, sha256: str | None, pattern: str) -> tuple[str, ...]:
    """The PO numbers that a document left to the buyer and its e-mail name, read once for a file with a sha256 (_read_left)."""
    key = (file, sha256, pattern)
    if sha256 is not None and key in _LEFT:
        return _LEFT[key]
    numbers = _read_left(watched, file, sha256, pattern)
    if numbers is None:
        return ()
    if sha256 is not None:
        with _LOCK:
            _LEFT[key] = numbers
            while len(_LEFT) > LEFT_FILES:
                _LEFT.pop(next(iter(_LEFT)))
    return numbers


def _read_left(watched: Path, file: str, sha256: str | None, pattern: str) -> tuple[str, ...] | None:
    """The PO numbers in the text of the document left to the buyer and, for an attachment, in the subject and body of its e-mail, from
    its file in processed/ (module docstring); None when it is not there or cannot be read. The body of an e-mail written as a PDF
    ("<e-mail>.body.pdf", which no file holds) is read from the e-mail."""
    from aid.readers.pdf_text import extract_rows
    from aid.sources.mailbox import PROCESSED_FOLDER, attachment_of, body_of, find_po_numbers
    email, slash, attachment = file.partition("/")
    name = Path(email if slash else file)
    wanted = re.compile(rf"{re.escape(name.stem)}(?:_(?:[2-9]|[1-9][0-9]+))?{re.escape(name.suffix)}")
    try:
        candidates = sorted(path for path in (Path(watched) / PROCESSED_FOLDER).iterdir() if wanted.fullmatch(path.name))
    except OSError:
        return None
    for path in candidates:
        try:
            data = attachment_of(path, attachment) if slash else path.read_bytes()
            written_body = data is None and attachment == f"{name.stem}.body.pdf"
            if (data is None and not written_body) or (not written_body and sha256 is not None and hashlib.sha256(data).hexdigest() != sha256):
                continue
            if sha256 is None and len(candidates) > 1:           # an old line without a hash: which of them it was cannot be told
                return None
            text = []
            if slash:
                message = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
                text += [str(message["subject"] or ""), body_of(path)]
            if data is not None and data.startswith(b"%PDF"):
                text += [row.line.text for row in extract_rows(io.BytesIO(data))]
        except Exception:                        # an e-mail or a PDF that cannot be read says nothing
            continue
        return tuple(find_po_numbers("\n".join(text), pattern))
    return None


def result_of(cases_root: Path, case_id: str) -> CaseResult | None:
    """The status and the selected version of the case's result (steps/08_result.json), kept by the file's size and time; None for a
    case without a result, or one that cannot be read."""
    path = Path(cases_root) / case_id / RESULT
    try:
        held = os.stat(path)
        stats = (held.st_size, held.st_mtime_ns)
        known = _RESULTS.get(Path(cases_root).absolute(), {}).get(case_id)
        if known is not None and known[0] == stats:
            return known[1]
        data = json.loads(path.read_bytes())
        choice = data.get("version")
        number = choice.get("version") if isinstance(choice, dict) else None
        found = CaseResult(str(data["status"]), number if isinstance(number, int) and not isinstance(number, bool) else None)
    except Exception:                            # no result yet, or a file that is being written
        return None
    with _LOCK:
        _RESULTS.setdefault(Path(cases_root).absolute(), {})[case_id] = (stats, found)
        _trim(_RESULTS)
    return found


def compared_versions(cases_root: Path, case_id: str) -> dict[int, str | None]:
    """The versions that step 01 of the case holds, each with the sha256 of the file it was read from (None when it holds none), kept by
    the size and time of step 01; nothing else of the step is kept. Raises when step 01 cannot be read."""
    path = Path(cases_root) / case_id / STEP_01
    held = os.stat(path)
    stats = (held.st_size, held.st_mtime_ns)
    known = _STEPS.get(Path(cases_root).absolute(), {}).get(case_id)
    if known is not None and known[0] == stats:
        return known[1]
    data = {entry["version"]: entry.get("sha256") if isinstance(entry.get("sha256"), str) else None
            for entry in json.loads(path.read_bytes())["versions"]}
    with _LOCK:
        _STEPS.setdefault(Path(cases_root).absolute(), {})[case_id] = (stats, data)
        _trim(_STEPS)
    return data


def version_count(store_root: Path, po_number: str) -> int:
    """How many PDF versions the store holds of the order; 0 for an order it does not hold and for a folder that cannot be read."""
    try:
        return sum(1 for name in _entries(Path(store_root) / po_number) if name[0] == "v")
    except OSError:
        return 0


def compared_print(cases_root: Path, case_id: str, version: int) -> PoVersion | None:
    """The version of the PO that the case was compared with (the version its result selected), read from step 01 of the case; None when
    step 01 cannot be read as a list of versions or holds no such version. It is read again at each call: the caller keeps what it
    makes of it."""
    try:
        entries = json.loads((Path(cases_root) / case_id / STEP_01).read_bytes())["versions"]
        entry = next((e for e in entries if e["version"] == version), None)
        return PoVersion.model_validate(entry) if entry is not None else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def printed_day(cases_root: Path, case_id: str) -> date | None:
    """The date the case's confirmation prints (the document_date of step 02 of the case); None when it prints none or step 02 cannot be read."""
    try:
        value = json.loads((Path(cases_root) / case_id / STEP_02).read_bytes())["document_date"]["value"]
        return date.fromisoformat(value) if isinstance(value, str) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _keep(cache: dict, key: Path, seen: dict) -> None:
    """Keep what a call read under the key, the most recently used CACHED_ROOTS keys."""
    with _LOCK:
        cache.pop(key, None)
        cache[key] = seen
        while len(cache) > CACHED_ROOTS:
            cache.pop(next(iter(cache)))


def _trim(cache: dict) -> None:
    while len(cache) > CACHED_ROOTS:
        cache.pop(next(iter(cache)))


# --- the notes ---

class Notes(NamedTuple):
    """The buyer's notes as they stand (see the module docstring)."""
    not_needed: frozenset[str]
    asked: dict[str, date]
    until: date | None
    seen: dict[str, list[tuple[int | None, str | None]]]       # by PO number: the (version, print) of each seen note not taken back
    unread: bool = False                         # the file exists and could not be read (held by another program): no note counts then

    def unneeded(self, po_number: str) -> bool:
        return po_number in self.not_needed

    def known(self, sent: date) -> bool:
        return self.until is not None and sent <= self.until

    def has_seen(self, po_number: str, version: int, print_id: str | None) -> bool:
        """Whether the buyer saw the order's changes at this version (and this print, when the note names one)."""
        return any(v == version and (p is None or p == print_id) for v, p in self.seen.get(po_number, ()))


def append_note(cases_root: Path, lines: list[dict]) -> None:
    """Add the lines to MARKS_FILE in the cases root, in one write; the folder is made when it is not there."""
    _append_line(Path(cases_root) / MARKS_FILE, "\n".join(json.dumps(line, ensure_ascii=False) for line in lines))


def notes(cases_root: Path) -> Notes:
    """The notes of MARKS_FILE as they stand (see the module docstring); none for a file that is not there."""
    unread = False
    try:
        data = (Path(cases_root) / MARKS_FILE).read_bytes()
    except FileNotFoundError:
        data = b""
    except OSError:
        data, unread = b"", True
    needed: set[str] = set()
    asked: dict[str, date] = {}
    seen: dict[str, list[tuple[int | None, str | None]]] = {}
    untils: list[date] = []
    for raw in data.split(b"\n"):
        try:
            line = json.loads(raw)
            what, at = line["what"], datetime.fromisoformat(line["at"])
            if what == "all_until":
                untils.append(date.fromisoformat(line.get("day") or at.date().isoformat()))
                continue
            if what == "back" and line.get("of") == "all_until":
                if untils:
                    untils.pop()
                continue
            po = line["po"]
            if not isinstance(po, str) or what not in NOTES:
                continue
            version, print_id = line.get("version"), line.get("print")
            if what == "seen" and (not isinstance(version, int) or isinstance(version, bool)):
                continue
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if what == "back" and line.get("of") == "seen":
            if seen.get(po):
                seen[po].pop()
        elif what == "back":
            needed.discard(po)
        elif what == "not_needed":
            needed.add(po)
        elif what == "seen":
            seen.setdefault(po, []).append((version, print_id if isinstance(print_id, str) else None))
        else:
            asked[po] = at.date()
    return Notes(frozenset(needed), asked, untils[-1] if untils else None, seen, unread)
