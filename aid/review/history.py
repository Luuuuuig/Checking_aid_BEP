"""The facts of a case that the figures of the tab "Overzicht" count (aid/review/activity.py, supplier_figures.py and habits.py), read
once for each case and kept while the files they were read from did not change. It does not import the page library, and it reads the
files of the cases and writes nothing.

history gives a Facts for each case that counts, oldest first (by the time it was opened, then its id), the changes entered in Exact,
and how many case folders and files could not be read. A case counts when it is a confirmation that the review page lists
(status.case_lines of aid/review/status.py with all the days, which leaves out a case finished as replaced or marked as replaced by the
capture server) and its document is no try-out's (aid/order_reads.py tells it, as it does for the list of orders without a
confirmation); a cart and a try-out never count. A confirmation that names no order counts. Facts holds:
- its state (one of STATES of status.py, as the page counts it: the runner's own notes decide "copilot_wait" and "reading" each time)
  and, for a failed case, why it failed (REASONS);
- compared, whether its result holds the findings of a comparison; its reasons: the first line of the reason of each review item
  of its result that is not settled, each once; and what it differs from the order in: the price, the date, the quantity (a unit
  counts with it) and the lines, told from the flags of the comparison whose detail says a difference (a value missing on the document
  is none, and neither is the Incoterm);
- dates: for each line of the order whose delivery date was compared, how many days later than asked the confirmed date is, 0 when
  it is not later: a day counts as itself, a week as its Friday and a range as its last day (date_span of aid/comparison.py, as the
  routing counts a date), the document's against the order's;
- its questions (messages/sent.jsonl, the templates of QUESTIONS: a reminder and a request to the approver are none) with the time
  each was sent, and the time of the first answer filed for it under replies/, from the list "answers" of audit.json: the message
  that an answer names is the question, or a reminder, which answers the questions it reminds of (SentRecord.reminds); a bounce, an
  automatic message and a message of the aid's own side are no answer. audit.json is read only for a case that asked a question;
- the prices it took over (Price): each write of the kind po_line_price that is made or prepared, by the rule of the run or by the
  buyer's decision (an undo entry and an entry that failed are none, and an article's price is another price), as step 08 and the
  closes of step 09 hold it (one entry in both counts once), less each entry that an undo record of step 09 undid and each entry whose
  last mark on the list "In Exact invoeren" is "dropped" (Niet invoeren: the price was not taken over after all); with the quantity, the
  price basis and the currency of the PO line it changed, as step 01 holds the order as the case compared it (none, or a basis of 1 and
  no currency, for what step 01 does not say);
- dropped, whether a price of the case was left out for that mark, or whether the marks could not be read while the case took a price over:
  a takeover that may not count, so that no rule is suggested from it (habits.py);
- the decisions the buyer carried out (Decision), one for each kind of point of its result (a reason and a field): the choice of the
  points when they were all decided the same way, "mixed" when not (a "confirm" with the article's price too is another decision than
  one without), whether every point has a value of the order and none on the document, and the largest price difference of the points in percent of the
  order's price; a kind with a point not decided yet has none; the time of the last close; and whether an undo is recorded.

The entered changes (Entered) are the entries of <cases_root>/prepared whose last mark in marks.jsonl is "entered" (a later "reopened"
takes the marks away, as by_hand of aid/execution does, and a link of a put-back is no mark), with the time of that mark and who made
it, and the case of the entry from prepared_changes.csv. An entry of a case that does not count (a try-out, a cart, a replaced case) is
left out; an entry of a price list counts, since the case id of a price list names no folder and so no case that could be left out.

The cache. The facts of a case are kept with the size and the modification time of the files they are read from (_WATCHED, and the
case's document), and read again only when one of them changed; the entered changes and the dropped entries are kept the same way by the
two files of the prepared folder, and the dropped entries are taken out of the facts after the cache of the cases, since the marks are no
file of a case folder. The cache keeps the last CACHED_ROOTS cases roots, as aid/order_reads.py does. A folder or a file that cannot be read
is counted in `skipped` and never kept, so that a moment's failure (a file another program holds) is not remembered. So is a case that the
case list leaves out because its case.json or its result cannot be read (as after a power cut), unless it is a cart or a try-out by what
can be read of it, which never counts. Each period and each supplier's figures carry that number, and the HTML and the files of the two
say it under their table (skipped_sentence).
"""
import json
import os
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import NamedTuple

from aid.case import _read_meta, names_a_folder
from aid.comparison import date_span
from aid.execution import by_hand
from aid.execution.writer import PREPARED_FILE
from aid.messaging import MESSAGES, QUESTIONS, REMINDER, REPLIES, SENT_FILE
from aid.order_reads import RESULT, STEP_01, _keep, _tryout
from aid.review import status
from aid.review.app import CAPTURE_FILE
from aid.review.close import CLOSE_NAME, CLOSE_STEP

DAYS = 10 ** 4                                   # the days of case_lines: every case there is
CATEGORIES = ("price", "date", "quantity", "lines")      # what a confirmation can differ from its order in
_CLOSE = f"steps/{CLOSE_STEP:02d}_{CLOSE_NAME}.json"
_SENT = f"{MESSAGES}/{SENT_FILE}"
_WATCHED = ("case.json", CAPTURE_FILE, RESULT, _CLOSE, STEP_01, _SENT, "audit.json")     # the files of a case that its facts are read from
_WRITTEN = ("prepared", "done")                  # the status of a write that changed, or prepared a change of, the order's price


class Question(NamedTuple):
    """A question to the supplier and the time of its first answer (None while it has none), both in the local time of this PC."""
    message_id: str
    sent: datetime
    answered: datetime | None


class Price(NamedTuple):
    """A price taken over: the PO line's price changed from `old` to `new`, both per `basis` pieces, in the currency of the order."""
    entry_id: str
    line: str                                    # the line of the order
    old: Decimal
    new: Decimal
    at: datetime                                 # the time of the entry
    quantity: Decimal | None                     # the quantity of the line, None when step 01 does not say
    basis: Decimal                               # the price basis of the line, 1 when it states none
    currency: str | None                         # the currency of the order, None when step 01 does not say


class Decision(NamedTuple):
    """The buyer's decision on the points of one kind (a reason and a field) of a case (see the module docstring)."""
    reason: str
    field: str | None
    choice: str                                  # "confirm", "keep", "ask", "unresolved", or "mixed"
    article: bool                                # every point also took the article's price over
    missing: bool                                # every point has a value of the order and none on the document
    difference: Decimal | None                   # the largest price difference of the points, in percent of the order's price


class Facts(NamedTuple):
    """A case that counts (see the module docstring)."""
    case_id: str
    po_number: str | None
    supplier: str | None
    opened: datetime
    state: str
    fail: str | None
    compared: bool
    reasons: tuple[str, ...]
    differences: tuple[str, ...]
    dates: tuple[tuple[str, int], ...]
    questions: tuple[Question, ...]
    prices: tuple[Price, ...]
    decisions: tuple[Decision, ...]
    closed: datetime | None
    undone: bool
    dropped: bool = False


class Entered(NamedTuple):
    """A change that the buyer entered in Exact: its entry, the case that asked it (None when the file does not say), the time of the
    mark and who made it."""
    entry_id: str
    case_id: str | None
    at: datetime
    by: str | None


class History(NamedTuple):
    """What history gives: the cases oldest first, the entered changes oldest first, and the folders and files that could not be read."""
    cases: list[Facts]
    entered: list[Entered]
    skipped: int


def skipped_sentence(count: int, strings: dict[str, str]) -> str:
    """The sentence under a table of the figures about what could not be read and is not counted (History.skipped), in the words of
    `strings`; "" when all could be."""
    if not count:
        return ""
    return strings["figures_skipped_one"] if count == 1 else strings["figures_skipped_many"].format(n=count)


class _Read(NamedTuple):
    """What the files of a case say, as the cache keeps it: the fields of Facts that no state of the case list decides."""
    compared: bool
    reasons: tuple[str, ...]
    differences: tuple[str, ...]
    dates: tuple[tuple[str, int], ...]
    questions: tuple[Question, ...]
    prices: tuple[Price, ...]
    decisions: tuple[Decision, ...]
    closed: datetime | None
    undone: bool


_CACHE: dict[Path, dict[str, tuple[tuple, str | None, _Read | None]]] = {}     # by cases root, by folder: stats, first file, the read
_PREPARED: dict[Path, tuple[tuple, list[Entered], frozenset[str]]] = {}         # by cases root: the stats of the two files, entries, dropped


def history(cases_root: Path, now: datetime | None = None) -> History:
    """The facts of the cases under cases_root and the changes entered in Exact (see the module docstring); `now` is the page's clock
    (it decides nothing: every case is looked at whatever its age). A cases root that is not there holds none."""
    root = Path(cases_root)
    lines = status.case_lines(root, now or datetime.now(), days=DAYS)
    known = _CACHE.get(root.absolute(), {})
    seen: dict[str, tuple[tuple, str | None, _Read | None]] = {}
    cases, skipped = [], 0
    for line in lines:
        folder = root / line.case_id
        try:
            hit = known.get(line.case_id)
            if hit is not None and hit[0] == _stats(folder, hit[1]):
                stats, first, read = hit
            else:
                first, read = _read(root, folder)
                stats = _stats(folder, first)
        except Exception:                        # torn, held by another program or gone meanwhile: passed over, read again next time
            skipped += 1
            continue
        seen[line.case_id] = (stats, first, read)
        if read is not None:
            cases.append(Facts(line.case_id, line.po_number, line.supplier, line.opened_at, line.state, line.reason, *read))
    _keep(_CACHE, root.absolute(), seen)
    skipped += _left_out(root, {line.case_id for line in lines})
    cases.sort(key=lambda facts: (facts.opened, facts.case_id))
    try:
        entered, dropped = _prepared(root)
    except OSError:                              # a file of the prepared folder that cannot be opened
        entered, dropped, skipped = [], None, skipped + 1
    cases = [_without_dropped(facts, dropped) for facts in cases]
    counted = {facts.case_id for facts in cases}
    return History(cases, [entry for entry in entered if _counts(root, entry.case_id, counted)], skipped)


def _without_dropped(facts: Facts, dropped: frozenset[str] | None) -> Facts:
    """The facts without the prices whose entry the buyer marked "Niet invoeren" (the entries of `dropped`), with `dropped` set when one
    went. With no marks read (None) the prices stay and a case that took one over is `dropped`, so that no rule comes from it."""
    if not facts.prices:
        return facts
    if dropped is None:
        return facts._replace(dropped=True)
    kept = tuple(price for price in facts.prices if price.entry_id not in dropped)
    return facts if len(kept) == len(facts.prices) else facts._replace(prices=kept, dropped=True)


# --- the cases that the case list leaves out ---

def _left_out(root: Path, listed: set[str]) -> int:
    """How many cases the case list leaves out because their case.json or their result cannot be read: the folders with a case.json that it
    neither lists nor holds as read (status._CACHE holds each read that did not fail, that of a case replaced by another too). A cart or a
    try-out by its case.json and its document is not counted, since it never counts."""
    read = status._CACHE.get(root.absolute(), {})
    try:
        names = [entry.name for entry in os.scandir(root) if not entry.name.startswith(".") and entry.is_dir()]
    except OSError:
        return 0
    count = 0
    for name in names:
        folder = root / name
        if name in listed or name in read or status._stats(folder) is None or status._read(root, folder) is not status._FAILED:
            continue
        try:
            meta = _read_meta(folder)
            if meta["kind"] != "confirmation" or _tryout(folder, meta["files"][0]["name"] if meta["files"] else None):
                continue
        except Exception:                        # its case.json or document cannot be read either: what it is cannot be told
            pass
        count += 1
    return count


# --- the files of a case ---

def _stats(folder: Path, first: str | None) -> tuple:
    """The size and the modification time of each file of _WATCHED in the folder (None for one that is not there), and of the case's
    first input file. The paths are joined as text: a Path for each of three thousand cases' eight files costs more than the stat does."""
    base = str(folder) + os.sep
    held = [status._stat(base + name) for name in _WATCHED]
    return (*held, status._stat(f"{base}input{os.sep}{first}") if first else None)


def _read(root: Path, folder: Path) -> tuple[str | None, _Read | None]:
    """The name of the case's first input file and what its files say; None for a case that does not count: a cart, or one whose
    document is a try-out's. Raises ValueError for a case.json that cannot be read, and the OSError of a file that cannot be opened."""
    meta = _read_meta(folder)
    first = meta["files"][0]["name"] if meta["files"] and isinstance(meta["files"][0]["name"], str) else None
    if meta["kind"] != "confirmation" or _tryout(folder, first):
        return first, None
    result = status._object(folder / RESULT)
    records = status._object(folder / _CLOSE).get("records")
    records = [record for record in records if isinstance(record, dict)] if isinstance(records, list) else []
    items = [item for item in result.get("review_items") or [] if isinstance(item, dict)]
    findings = result.get("findings") if isinstance(result.get("findings"), dict) else None
    questions = _questions(folder)
    undone = {record.get("entry_id") for record in records if record.get("action") == "undo"}
    decisions, closed = _decisions(items, records)
    return first, _Read(findings is not None, _reasons(items), _differences(findings), _dates(findings), questions,
                        _prices(folder, result, records, undone), decisions, closed, bool(undone))


def _reasons(items: list[dict]) -> tuple[str, ...]:
    """The first line of the reason of each item that is not settled, each once, in the order of the items."""
    found = (_first_line(item.get("reason")) for item in items if not item.get("settled"))
    return tuple(dict.fromkeys(reason for reason in found if reason))


def _first_line(text) -> str:
    """The first line of a reason, as the page labels it (a reason may go on with the words of a write that failed)."""
    return next(iter(text.splitlines()), "").strip() if isinstance(text, str) else ""


def _differences(findings: dict | None) -> tuple[str, ...]:
    """What the flags say the confirmation differs from the order in (CATEGORIES, in their order)."""
    kinds = {("price", "different"): "price", ("delivery_date", "later"): "date", ("delivery_date", "earlier"): "date",
             ("quantity", "different"): "quantity", ("unit", "different"): "quantity", ("line_presence", "missing line"): "lines",
             ("line_presence", "extra line"): "lines"}
    found = {kinds.get((flag.get("field"), flag.get("detail"))) for flag in (findings or {}).get("flags") or [] if isinstance(flag, dict)}
    return tuple(category for category in CATEGORIES if category in found)


def _dates(findings: dict | None) -> tuple[tuple[str, int], ...]:
    """For each line of the order whose delivery date was compared, the days that the document's date is later than the order's (0 when
    it is not later): the flags first, the largest of them for a line that has several, then the lines on which the dates matched."""
    found: dict[str, int] = {}
    for flag in (findings or {}).get("flags") or []:
        if not isinstance(flag, dict) or flag.get("field") != "delivery_date" or not flag.get("po_line_ids"):
            continue
        asked, confirmed = _text(flag.get("po_value")), _text(flag.get("doc_value"))
        try:
            days = (date_span(confirmed)[1] - date_span(asked)[1]).days
        except (TypeError, ValueError):             # a date that cannot be read, or none on the document: it says nothing
            continue
        line = str(flag["po_line_ids"][0])
        found[line] = max(found.get(line, 0), days, 0)
    for match in (findings or {}).get("matches") or []:
        if isinstance(match, dict) and match.get("field") == "delivery_date":
            for line in match.get("po_line_ids") or []:
                found.setdefault(str(line), 0)
    return tuple(found.items())


def _text(value) -> str | None:
    """The normal form of the value of a flag (a DocValue as JSON), None for a value that is missing."""
    found = value.get("value") if isinstance(value, dict) else None
    return found if isinstance(found, str) else None


def _questions(folder: Path) -> tuple[Question, ...]:
    """The questions of messages/sent.jsonl with the time of the first answer of each (see the module docstring)."""
    sent = status._lines(folder / _SENT)
    asked = [(record["message_id"], when) for record in sent if record.get("template") in QUESTIONS and isinstance(record.get("message_id"), str)
             and (when := _time(record.get("sent_at"))) is not None]
    if not asked:
        return ()
    reminders = {record["message_id"]: [name for name in record.get("reminds") or [] if isinstance(name, str)] for record in sent
                 if record.get("template") == REMINDER and isinstance(record.get("message_id"), str)}
    first: dict[str, datetime] = {}
    for message_id, at in _answers(folder):
        for question in reminders.get(message_id, [message_id]):      # an answer to a reminder answers what the reminder is about
            first[question] = min(at, first.get(question, at))
    return tuple(Question(message_id, when, first.get(message_id)) for message_id, when in asked)


def _answers(folder: Path) -> list[tuple[str, datetime]]:
    """The message that each answer filed under replies/ names and the time it was filed, from the list "answers" of audit.json; none
    for a record that cannot be read or holds no list. The record is large, so it is parsed only when it holds the list at all."""
    try:
        data = (folder / "audit.json").read_bytes()
    except OSError:
        return []
    if b'"answers"' not in data:
        return []
    try:
        record = json.loads(data)
    except ValueError:
        return []
    entries = record.get("answers") if isinstance(record, dict) else None
    return [(entry["message_id"], at) for entry in (entries if isinstance(entries, list) else []) if isinstance(entry, dict)
            and entry.get("filed_under") == REPLIES and isinstance(entry.get("message_id"), str) and (at := _time(entry.get("at"))) is not None]


def _prices(folder: Path, result: dict, records: list[dict], undone: set) -> tuple[Price, ...]:
    """The prices taken over (see the module docstring): the entries of the result and of the closes, each once, that wrote a price and
    were not undone; step 01 is read only when there is one."""
    entries: dict[str, dict] = {}
    for found in (result.get("write_entries") or [], *(record.get("write_entries") or [] for record in records if record.get("action") == "close")):
        for entry in found:
            if isinstance(entry, dict) and isinstance(entry.get("entry_id"), str):
                entries.setdefault(entry["entry_id"], entry)
    taken = []
    for entry_id, entry in entries.items():
        op = entry.get("op") if isinstance(entry.get("op"), dict) else {}
        old, new, at = _number(op.get("old_value")), _number(op.get("new_value")), _time(entry.get("timestamp"))
        if (op.get("kind") != "po_line_price" or entry.get("status") not in _WRITTEN or entry.get("undo_of") is not None
                or entry.get("rule_id") == "undo" or entry_id in undone or old is None or new is None or at is None
                or not isinstance(op.get("line_id"), str)):
            continue
        taken.append((entry_id, op, old, new, at))
    if not taken:
        return ()
    ordered = _order(folder, result)
    prices = []
    for entry_id, op, old, new, at in taken:
        currency, lines = ordered.get(op.get("version"), ordered.get(None, (None, {})))
        quantity, basis = lines.get(op["line_id"], (None, Decimal(1)))
        prices.append(Price(entry_id, op["line_id"], old, new, at, quantity, basis, currency))
    return tuple(prices)


def _order(folder: Path, result: dict) -> dict:
    """The order as the case compared it, from step 01: for each version, its currency and, for each line, the quantity and the price
    basis (None for a quantity that is no number above zero, 1 for a basis the line states none of); under the key None the version the
    result selected, else the last."""
    versions = status._object(folder / STEP_01).get("versions")
    found, last = {}, None
    for version in versions if isinstance(versions, list) else []:
        document = version.get("document") if isinstance(version, dict) else None
        if not isinstance(document, dict):
            continue
        currency = _text(document.get("currency"))
        lines = {}
        for line in document.get("lines") or []:
            if isinstance(line, dict) and isinstance(line.get("line_id"), str):
                quantity, basis = _number(_text(line.get("quantity"))), _number(_text(line.get("price_basis")))
                lines[line["line_id"]] = (quantity if quantity is not None and quantity > 0 else None, basis if basis is not None and basis > 0 else Decimal(1))
        last = found[version.get("version")] = (currency, lines)
    chosen = result.get("version") if isinstance(result.get("version"), dict) else {}
    found[None] = found.get(chosen.get("version"), last)
    return found if found[None] is not None else {}


def _decisions(items: list[dict], records: list[dict]) -> tuple[tuple[Decision, ...], datetime | None]:
    """The decisions carried out, one for each kind of point of the items (see the module docstring), and the time of the last close."""
    carried: dict[str, dict] = {}
    closed = None
    for record in records:
        if record.get("action") == "close":
            carried.update({name: choice for name, choice in (record.get("carried_out") or {}).items() if isinstance(choice, dict)})
            if (at := _time(record.get("at"))) is not None and (closed is None or at > closed):
                closed = at
    kinds: dict[tuple[str, str | None], list[dict]] = {}
    for item in items:
        if not item.get("settled") and _first_line(item.get("reason")):
            kinds.setdefault((_first_line(item["reason"]), item.get("field") if isinstance(item.get("field"), str) else None), []).append(item)
    decisions = []
    for (reason, field), points in kinds.items():
        chosen = [carried.get(point.get("item_id")) for point in points]
        if any(choice is None for choice in chosen):          # a point still waits for the buyer
            continue
        ways = {(choice.get("decision"), bool(choice.get("article_update"))) for choice in chosen}
        decisions.append(Decision(reason, field, next(iter(ways))[0] if len(ways) == 1 else "mixed",
                                  all(bool(choice.get("article_update")) for choice in chosen),
                                  all(_text(point.get("po_value")) is not None and _text(point.get("doc_value")) is None for point in points),
                                  _largest(points) if field == "price" else None))
    return tuple(decisions), closed


def _largest(points: list[dict]) -> Decimal | None:
    """The largest difference of the prices of the points, in percent of the order's price; None when no point has two prices."""
    found = []
    for point in points:
        asked, confirmed = _number(_text(point.get("po_value"))), _number(_text(point.get("doc_value")))
        if asked is not None and confirmed is not None and asked > 0:
            found.append(abs(confirmed - asked) / asked * 100)
    return max(found, default=None)


# --- the changes entered in Exact, and the entries the buyer dropped ---

def _prepared(root: Path) -> tuple[list[Entered], frozenset[str]]:
    """The changes entered in Exact (see the module docstring), oldest first, and the entries whose last mark is "dropped"; the files
    are read again only when one of them changed."""
    prepared = root / by_hand.FOLDER
    marks, rows = prepared / by_hand.MARKS_FILE, prepared / PREPARED_FILE
    stats = (status._stat(marks), status._stat(rows))
    hit = _PREPARED.get(root.absolute())
    if hit is not None and hit[0] == stats:
        return hit[1], hit[2]
    last = _last_marks(marks)
    entered = _read_entered(last, rows)
    dropped = frozenset(entry_id for entry_id, line in last.items() if line.what == "dropped")
    _keep(_PREPARED, root.absolute(), (stats, entered, dropped))
    return entered, dropped


def _last_marks(marks: Path) -> dict[str, by_hand.MarkLine]:
    """The last mark of each entry of marks.jsonl, an entry whose last mark is "reopened" having none; a link of a put-back is no mark."""
    last: dict[str, by_hand.MarkLine] = {}
    for line in by_hand.mark_lines(marks)[0]:
        if line.what == by_hand.PUTS_BACK:
            continue
        if line.what == "reopened":              # takes the entry's marks away
            last.pop(line.entry_id, None)
        else:
            last[line.entry_id] = line
    return last


def _read_entered(last: dict[str, by_hand.MarkLine], rows: Path) -> list[Entered]:
    """The entries whose last mark is "entered", with the case of each from prepared_changes.csv, oldest first."""
    entered = {entry_id: line for entry_id, line in last.items() if line.what == "entered"}
    cases = _cases_of(rows, set(entered)) if entered else {}
    found = [Entered(entry_id, cases.get(entry_id), at, line.by) for entry_id, line in entered.items() if (at := _time(line.at)) is not None]
    return sorted(found, key=lambda entry: (entry.at, entry.entry_id))


def _cases_of(rows: Path, wanted: set[str]) -> dict[str, str]:
    """The case of each wanted entry, from the rows of prepared_changes.csv that can be read (a line that cannot is passed over)."""
    lines = by_hand._lines(rows)
    header = by_hand._fields(lines[0]) if lines else None
    if not header:
        return {}
    header[0] = header[0].removeprefix("\ufeff")
    if "entry_id" not in header or "case_id" not in header:
        return {}
    where, case = header.index("entry_id"), header.index("case_id")
    found = {}
    for line in lines[1:]:
        fields = by_hand._fields(line)
        if fields is not None and len(fields) == len(header) and fields[where] in wanted:
            found[fields[where]] = fields[case]
    return found


def _counts(root: Path, case_id: str | None, counted: set[str]) -> bool:
    """Whether an entry counts: its case counts, or it has none that is a folder (a price list's case id names no folder)."""
    if not case_id or case_id in counted:
        return True
    return not (names_a_folder(case_id) and (root / case_id / "case.json").is_file())


# --- numbers and times ---

def _number(text) -> Decimal | None:
    """A number in normal form as a Decimal; None for what is none."""
    try:
        return Decimal(text) if isinstance(text, str) and Decimal(text).is_finite() else None
    except InvalidOperation:
        return None


def _time(text) -> datetime | None:
    """A time that the aid wrote, in the local time of this PC (a time without a zone is local already); None for what is no time."""
    if not isinstance(text, str):
        return None
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    return moment.astimezone().replace(tzinfo=None) if moment.utcoffset() is not None else moment

