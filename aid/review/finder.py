"""The finder of cases: which cases of the cases root a text finds, whatever their age or state, and the list of them as the page shows
a list. It does not import the page library, and it writes nothing. The tab "Overzicht" of the review page calls find and html, and is_open
for a case that no search found; presses of a line open the case file (aid/review/dossier.py) or, for a case the page has open, the case itself.

What is looked for. The text is cut into words at its white space. A word counts when it is found in one of four things of the case,
and a case is found when every word is found somewhere in it (not all in one of the four): its order number (KINDS "po"), its supplier
as its result names it ("supplier"), the names of its input files ("file") and the item codes of the order and of the confirmation
("item"; the codes of every version of the order in steps/01_po_versions.json and of every line of the reading in
steps/02_read_document.json, as they are held and as they were printed). A word is found as a part of what it is looked for in, without
regard to case, accents, spaces or punctuation: both sides are reduced to their letters and digits first, so that "km 0701", "KM0701" and
"K.M/0701" find the code "KM-0701", and "muller" finds "Müller". A word is never found across two things (the end of a number and the start
of a supplier), the words "PO", "order", "inkooporder" and "purchase order" before a number of at least four digits are passed over,
and the id of a case, which holds the time it opened, is not looked in. A text with no word (empty, or only marks) gives
the newest cases of the period. Found.cases[i].matched says in which of the four the words of the text were found, in the order of KINDS.

The period. `days` is the number of days before `now` that a case may have come in (None for any time), as the page's own list counts them
(status.case_lines): a case that came at or after `now` minus `days` days. It counts for every case, a case still open on the page too.

The cases. A case is a folder of the cases root with a case.json. Its state is the one status.case_lines gives it, which this module
asks of that module and keeps no list of its own for: STATES of aid/review/status.py, so that a case is "Ter beoordeling", "Door u
afgesloten" and so on exactly as on the page. The page's list leaves out the cases that were replaced by another and the cases of
try-outs; here they are found and say what they are: a case finished as replaced (steps/09_close.json) or marked as replaced by the
capture server (capture.json) has the state REPLACED, the only state added, with the supplier its result names; a case made from a try-out
document has `tryout` (the cheap test of aid/order_reads.py: a file name with "proef" in it, or the mark of a try-out in the first or the
last 32 KB of the document, so that three thousand cases are not each read with a PDF library); a cart of the pre-check has `cart`, and is
found as any other case. `open` says that the page has the case open now, as its tab "Beoordelen" offers it (offered_cases and the failed
cases of aid/review/page.py): its result is in review (also while it waits for its PO) or failed and not noted as handled, or the case has a
write that was made in the system and is not undone.

What could not be read. A folder with a case.json that cannot be read as a case (a case.json or a result that is damaged, or held by another
program at that moment) is not in the list and is counted in Found.unread, as a folder whose step 01 or step 02 cannot be read is, for a
search that looks in item codes. A folder without a case.json is no case (open_case writes it last, so a case being made has none yet), is
not counted, and nor is a folder of the cases root that holds no cases (prepared, outbox). A case without a result yet is found, as
"reading" (or "copilot_wait"). Nothing here raises for a folder that cannot be read.

Quick with three thousand cases. Each case is read once and kept while its files do not change, as aid/review/status.py keeps its cases:
the state of every case comes from status.case_lines, whose cache the review page keeps warm with its own timer, so that this module adds
only what that module does not read: the names of the input files and the kind of the case (case.json), whether the case is a try-out,
whether it has a write to undo (write_log.jsonl) and, for a case that case_lines passes over, what its line would say. These are kept by
the size and the modification time of case.json and of the write log (for a case without a line, of the files status._stats lists). The
item codes are read only for a search with a word in it, and only for the cases of its period, from steps 01 and 02, and are kept by the
size and the modification time of those two files, so that a second search reads nothing. A step is not parsed whole, which three thousand
confirmations of forty lines make a matter of seconds: its text is scanned for the key item_code and each object after it is decoded alone,
so that the first search is several times quicker. A step that does not end in the brace of its object, or whose item code cannot be
decoded, is damaged. A folder that cannot be read is never kept, and a step that cannot be opened is read again at the next search. The cache
keeps the cases roots of the last CACHED_ROOTS calls, and of those only the folders still there.

The list as HTML. html gives a line that says how many cases there are, a table (aid/review/layout.py) with one line to press for each
case, whose row has data-case with the case id and whose first cell is a button with the same data-case, which is what a press reads, and
the lines under the table. The page's own words give the state, in colour and with its icon only where something is to be done. Every name
goes through html.escape, so that a supplier called "<b>x</b>" is text.
"""
import json
import os
import re
import threading
import unicodedata
from datetime import date, datetime, timedelta
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import NamedTuple

from aid.case import _read_meta
from aid.execution.writer import LOG_FILE, WriteLog
from aid.order_reads import _tryout              # the try-out test that three thousand cases can afford (see the module docstring)
from aid.review import layout, status

KINDS = ("po", "supplier", "file", "item")      # what a word is looked for in: the four of the module docstring
LIMIT = 50                                       # the cases a search gives at most, unless it is given another limit
REPLACED = "replaced"                            # the state of a case that was replaced by another: the one state added to status.STATES
EVER = 36500                                     # the days that case_lines is asked for: no case is left out by its age there
STEP_01, STEP_02 = "steps/01_po_versions.json", "steps/02_read_document.json"
# The tone of each state, as the page's chips had it (aid/review/page.py, _TONE), for the state REPLACED a neutral one; the tests hold
# the keys equal to STATES and REPLACED.
TONE = {"review": "attention", "waiting_po": "waiting", "failed": "problem", "handled": "done", "copilot_wait": "waiting",
        "reading": "waiting", "waiting": "waiting", "closed_itself": "done", "closed_by_you": "done", REPLACED: "waiting"}
_OPEN = ("review", "waiting_po", "failed")       # the states of a case that the page has open
_WRITES_MADE = b'"status":"done"'               # how a write made in the system stands in a line of the write log (the entry's JSON)
_ITEM_CODE = re.compile(r'"item_code":\s*')      # the key of an item code in a step: the value after it is the DocValue of the line's code
_DECODER = json.JSONDecoder()
# a label that people put before an order number ("PO 2510102", "Inkooporder 2510102", the page's own): it says nothing of the case
_BEFORE_NUMBER = re.compile(r"(?i)\b(?:purchase\s+order|inkooporder|order|po)[\s.:#-]*(?=\d{4})")


class FoundCase(NamedTuple):
    """A case a search found (see the module docstring)."""
    case_id: str
    po_number: str | None
    supplier: str | None                         # as its result names it; None while it has none, and for a case finished as replaced
    file: str | None                             # the name of its first input file
    day: date                                    # the day it came, in the local time of this PC
    state: str                                   # one of STATES of aid/review/status.py, or REPLACED
    open: bool                                   # the page has it open now
    matched: tuple[str, ...]                     # the kinds of KINDS in which the words of the text were found; none for no words
    tryout: bool = False                         # it was made from a try-out document
    cart: bool = False                           # it is a cart of the pre-check


class Found(NamedTuple):
    """What find gives."""
    cases: list[FoundCase]                       # newest first, at most `limit`
    more: int                                    # how many cases more than `limit` matched
    unread: int                                  # how many folders could not be read


class _Meta(NamedTuple):
    """What is kept of a case folder besides its line (see the module docstring)."""
    files: tuple[str, ...]                       # the names of its input files, in case.json's order
    kind: str                                    # "confirmation" or "cart"
    tryout: bool
    undo: bool                                   # its write log holds a write made in the system that is not undone
    line: status.CaseLine | None                 # for a case that case_lines passes over (replaced): the line it would have; else None


class _Entry(NamedTuple):
    """A cached folder: the files its meta is told by, its meta, and its item codes with the files they were read from."""
    key: tuple
    meta: _Meta
    codes_key: tuple | None = None               # the sizes and times of steps 01 and 02 when the codes were read; None before they were
    codes: tuple[str, ...] | None = None         # the codes; None when a step was damaged then (codes_key is set all the same)


class _Case(NamedTuple):
    """A case as _cases lists it: its line (the page's, or the one made for a case replaced) and its cached folder."""
    line: status.CaseLine
    entry: _Entry


_FAULT = object()                                # the item codes of a case could not be read
_CACHE: dict[Path, dict[str, _Entry]] = {}       # by cases root, by folder name
_CACHE_LOCK = threading.Lock()                   # the review page reads in threads of its own


# --- the search ---

def find(cases_root: Path, text: str, days: int | None, now: datetime, limit: int = LIMIT) -> Found:
    """The cases of the cases root that the text finds, newest first, at most `limit` of them, with how many more there are and how many
    folders could not be read (see the module docstring). `days` is the period (None for any time), `now` the time of the page's clock."""
    root = Path(cases_root)
    words = _words(text)
    since = status._local(now) - timedelta(days=min(days, EVER)) if days is not None else None
    cases, unread = _cases(root, now)
    hits = []
    for case in cases:
        if since is not None and case.line.opened_at < since:
            continue
        matched: tuple[str, ...] | None = ()
        if words:
            codes = _codes(root, case)
            if codes is _FAULT:                  # the codes of this case could not be looked in: counted, and its other parts still are
                unread += 1
                codes = ()
            matched = _matched(words, case, codes)
        if matched is not None:
            hits.append((case, matched))
    limit = max(limit, 0)
    return Found([_found(case, matched) for case, matched in hits[:limit]], max(len(hits) - limit, 0), unread)


def is_open(cases_root: Path, case_id: str) -> bool:
    """Whether the page has the case with this id open now, as FoundCase.open says it of a case that a search found, by the files of that
    case alone; not for a folder that is not there or cannot be read, nor for a case that was replaced."""
    state = status.case_states(cases_root, [case_id]).get(case_id)
    return state in _OPEN or (state is not None and _undoable(Path(cases_root) / case_id))


def _found(case: _Case, matched: tuple[str, ...]) -> FoundCase:
    """The case as a search gives it: it is open on the page while its state is one the page lists (a case that was replaced is never)."""
    line, meta = case.line, case.entry.meta
    opened = line.state in _OPEN or (meta.undo and line.state != REPLACED)
    return FoundCase(line.case_id, line.po_number, line.supplier, meta.files[0] if meta.files else None, line.opened_at.date(), line.state, opened,
                     matched, meta.tryout, meta.kind == "cart")


def _matched(words: list[str], case: _Case, codes: tuple[str, ...]) -> tuple[str, ...] | None:
    """The kinds in which the words are found, in the order of KINDS, or None when a word is found in none of them."""
    line = case.line
    parts = {"po": [_norm(line.po_number or "")], "supplier": [_norm(line.supplier or "")], "file": [_norm(name) for name in case.entry.meta.files],
             "item": list(codes)}
    found: set[str] = set()
    for word in words:
        where = {kind for kind, texts in parts.items() if any(word in text for text in texts if text)}
        if not where:
            return None
        found |= where
    return tuple(kind for kind in KINDS if kind in found)


def _words(text: str) -> list[str]:
    """The words of the text, each reduced to its letters and digits (_norm); a word that holds none is no word, and nor is a label
    before an order number (_BEFORE_NUMBER)."""
    return list(dict.fromkeys(word for part in _BEFORE_NUMBER.sub("", text or "").split() if (word := _norm(part))))


@lru_cache(maxsize=1 << 15)
def _norm(text: str) -> str:
    """The text without case, accents, spaces and punctuation: its letters and digits, folded ("K.M/0701" is "km0701", "Müller" is
    "muller"). The same suppliers and files come again at every search, so the answers are kept."""
    return "".join(char for char in unicodedata.normalize("NFKD", text).casefold() if char.isalnum())


# --- the cases ---

def _cases(root: Path, now: datetime) -> tuple[list[_Case], int]:
    """Every case of the cases root newest first (by its time of opening, then the later id first, as status.case_lines orders them), and
    how many folders could not be read."""
    lines = {line.case_id: line for line in status.case_lines(root, now, days=EVER)}
    known = _CACHE.get(root.absolute(), {})
    seen: dict[str, _Entry] = {}
    found: list[_Case] = []
    unread = 0
    base = os.fspath(root)
    try:
        names = sorted(entry.name for entry in os.scandir(root) if not entry.name.startswith(".") and entry.is_dir())
    except OSError:
        names = []
    for name in names:
        line = lines.get(name)
        key = _key(os.path.join(base, name), line is None)
        if key is None:                          # no case.json: no case
            continue
        hit = known.get(name)
        if hit is not None and hit.key == key:
            entry = hit
        else:
            meta = _read(root, root / name, line)
            if meta is None:                     # a folder that cannot be read: counted, and read again next time
                unread += 1
                continue
            entry = _Entry(key, meta)
        seen[name] = entry
        found.append(_Case(entry.meta.line or line, entry))
    with _CACHE_LOCK:
        _CACHE.pop(root.absolute(), None)
        _CACHE[root.absolute()] = seen
        while len(_CACHE) > status.CACHED_ROOTS:
            _CACHE.pop(next(iter(_CACHE)))
    found.sort(key=lambda case: (case.line.opened_at, case.line.case_id), reverse=True)
    return found, unread


def _key(folder: str, passed_over: bool) -> tuple | None:
    """The size and the modification time of the files a folder's meta is told by: case.json and the write log, and for a case that
    status.case_lines passes over all of those that module lists (status._stats), which tell whether it was replaced. None for a folder
    without a case.json. The folder is a string: three thousand paths made with pathlib cost more than their stats."""
    if passed_over:
        return status._stats(Path(folder))
    first = _stat(os.path.join(folder, "case.json"))
    return None if first is None else (first, _stat(os.path.join(folder, LOG_FILE)))


def _stat(path: str) -> tuple[int, int] | None:
    """The size and the modification time in nanoseconds of the file, None for a file that is not there or cannot be looked at."""
    try:
        found = os.stat(path)
    except OSError:
        return None
    return found.st_size, found.st_mtime_ns


def _read(root: Path, path: Path, line: status.CaseLine | None) -> _Meta | None:
    """What is kept of the case folder (see the module docstring), or None for a folder that cannot be read. A folder that case_lines
    passed over (`line` is None) is a case that was replaced when status can read it at all (status._read gives None for it)."""
    try:
        meta = _read_meta(path)
        files = tuple(one["name"] for one in meta["files"] if isinstance(one["name"], str))
        kind = meta["kind"] if meta["kind"] in ("confirmation", "cart") else "confirmation"
        if line is None:
            if status._read(root, path) is not None:      # unreadable, or a case that could be read since: read again next time
                return None
            line = _replaced_line(path, meta)
        return _Meta(files, kind, _is_tryout(path, files), _undoable(path), line if line.state == REPLACED else None)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _replaced_line(path: Path, meta: dict) -> status.CaseLine:
    """The line of a case that was replaced by another, from its case.json and the supplier of its result (None for a result that cannot
    be read: a case finished as replaced has none)."""
    opened = status._local(datetime.fromisoformat(meta["opened_at"]))
    number = meta["po_number"] if isinstance(meta["po_number"], str) else None
    try:
        supplier = json.loads((path / "steps" / status.RESULT_FILE).read_bytes()).get("supplier")
    except (OSError, ValueError, AttributeError):
        supplier = None
    return status.CaseLine(path.name, number, supplier if isinstance(supplier, str) else None, opened, REPLACED, None)


def _is_tryout(path: Path, files: tuple[str, ...]) -> bool:
    """Whether the first input file is a try-out's, by the cheap test of aid/order_reads.py; a document that cannot be read is a supplier's."""
    try:
        return bool(files) and _tryout(path, files[0])
    except (OSError, ValueError):
        return False


def _undoable(path: Path) -> bool:
    """Whether the write log holds a write made in the system (status "done") that is no undo and is not undone, which the page offers
    to undo (_made_and_not_undone of aid/review/page.py); a log that cannot be read offers none. The log is read as entries only when it
    holds such a status at all."""
    try:
        data = (path / LOG_FILE).read_bytes()
        if _WRITES_MADE not in data:
            return False
        entries = WriteLog(path).entries()
    except (OSError, ValueError):
        return False
    undone = {entry.undo_of for entry in entries if entry.undo_of is not None and entry.status != "failed"}
    return any(entry.undo_of is None and entry.status == "done" and entry.entry_id not in undone for entry in entries)


# --- the item codes ---

def _codes(root: Path, case: _Case) -> tuple[str, ...] | object:
    """The item codes of the case, reduced as _norm reduces them, from its steps 01 and 02 (see the module docstring), kept by the sizes
    and times of those files; _FAULT when one of them cannot be read. A step that the case does not have holds none."""
    entry = case.entry
    folder = os.path.join(os.fspath(root), case.line.case_id)
    key = (_stat(os.path.join(folder, STEP_01)), _stat(os.path.join(folder, STEP_02)))
    if entry.codes_key == key:
        return _FAULT if entry.codes is None else entry.codes
    try:
        codes = _read_codes(Path(folder))
    except ValueError:                           # a damaged step stays so until it is written again: kept by its size and time
        codes = None
    except OSError:                              # held by another program for a moment: not kept
        return _FAULT
    with _CACHE_LOCK:
        held = _CACHE.get(root.absolute(), {})
        if held.get(case.line.case_id) is entry:
            held[case.line.case_id] = entry._replace(codes_key=key, codes=codes)
    return _FAULT if codes is None else codes


def _read_codes(folder: Path) -> tuple[str, ...]:
    """The item codes of steps 01 and 02 of the case folder, reduced and each once. The steps are not parsed whole, which three thousand
    confirmations of forty lines make a matter of seconds: the text is scanned for the key item_code and each object after it, one
    line's value and text, is decoded alone (several times faster). A step that does not end in the brace of its object (cut off), or one
    whose item code cannot be decoded, is damaged: ValueError. OSError for a step that cannot be opened."""
    found: list[str] = []
    for name in (STEP_01, STEP_02):
        try:
            text = (folder / name).read_bytes().decode("utf-8")
        except FileNotFoundError:
            continue
        if not text.rstrip().endswith("}"):
            raise ValueError(f"{name} is cut off")
        for hit in _ITEM_CODE.finditer(text):
            code, _ = _DECODER.raw_decode(text, hit.end())
            if isinstance(code, dict):
                found += [_norm(code[field]) for field in ("value", "text") if isinstance(code.get(field), str)]
    return tuple(code for code in dict.fromkeys(found) if code)


# --- the list as HTML ---

def html(found: Found, strings: dict[str, str], text: str = "") -> str:
    """The cases of `found` under the line that says how many there are, and with which `text`, one line to press for each: a row with
    data-case (the case id) whose first cell is a button with the same data-case that shows its order, its supplier, the day it came, its file
    and its state in the page's own words, with the marks of a try-out and a cart and, where it is not the order number alone, in which of
    the four a search found it; then a line for the cases left out over the limit, one for the folders that could not be read and one that
    says what is searched. Nothing found is one sentence. `strings` is STRINGS of a language. Every name goes through html.escape."""
    foot = f'<div class="ia-ov-foot">{_notes(found, strings)}<p class="ia-find-note">{escape(strings["find_looked"])}</p></div>'
    if not found.cases:
        return f'<p class="ia-state"><span>{escape(strings["find_none"])}</span></p>{foot}'
    number = len(found.cases) + found.more
    said = [strings["find_count_one" if number == 1 else "find_count_many"].format(n=number)]
    if words := " ".join(text.split()):
        said.append(strings["find_with"].format(text=words))
    heads = "".join(f'<th scope="col">{escape(strings[f"find_column:{column}"])}</th>' for column in ("order", "supplier", "day", "file", "state"))
    rows = "".join(_row(case, strings) for case in found.cases)
    return (f'<p class="ia-state"><span>{escape(" ".join(said))}.</span></p>'
            f'<div class="ia-ov-frame"><table class="ia-table ia-find" aria-label="{escape(strings["find_aria"])}">'
            f"<thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table></div>{foot}")


def _row(case: FoundCase, strings: dict[str, str]) -> str:
    """The row of a case (see html)."""
    number = case.po_number or strings["find_unknown_po"]
    marks = [strings["find_mark:tryout"]] * case.tryout + [strings["find_mark:cart"]] * case.cart
    words = "".join(f'<small class="ia-find-mark">{escape(mark)}</small>' for mark in marks)
    if set(case.matched) - {"po"}:
        where = ", ".join(strings[f"find_in:{kind}"] for kind in case.matched)
        words += f'<small class="ia-find-hit">{escape(strings["find_in"].format(where=where))}</small>'
    supplier = escape(case.supplier) if case.supplier else f'<span class="ia-ov-quiet">{escape(strings["overview_unknown"])}</span>'
    state = strings["find_state:replaced"] if case.state == REPLACED else strings.get(f"state:{case.state}", "")     # one it does not know: no word
    tone = TONE.get(case.state, "waiting")
    word = layout.word(tone if tone in ("attention", "problem") else "quiet", escape(state))
    named, name = escape(case.case_id), strings["find_order"].format(po=number)
    return (f'<tr class="is-press" data-case="{named}"><td class="ia-find-order"><button type="button" class="ia-ov-open" data-case="{named}" '
            f'aria-label="{escape(name)}">{escape(number)}</button></td><td>{supplier}</td><td class="ia-find-day">{case.day:%d-%m-%Y}</td>'
            f'<td>{escape(case.file or "")}{words}</td><td class="ia-find-state">{word}</td></tr>')


def _notes(found: Found, strings: dict[str, str]) -> str:
    """The lines under the list: the cases left out over the limit and, as a warning with its icon, the folders that could not be read."""
    notes = ""
    if found.more:
        said = strings["find_more_one"] if found.more == 1 else strings["find_more_many"].format(n=found.more)
        notes += f'<p class="ia-find-note">{escape(said)}</p>'
    if found.unread:
        said = strings["find_unread_one"] if found.unread == 1 else strings["find_unread_many"].format(n=found.unread)
        notes += f'<p class="ia-find-note tone-attention">{layout.ICONS["attention"]}<span>{escape(said)}</span></p>'
    return notes
