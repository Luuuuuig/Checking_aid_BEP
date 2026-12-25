"""What the case list of the tab "Beoordelen" and its start page tell of a case besides its state, read from its folder on this PC:
the kind of each open point, the changes that the assistant prepared or made for Exact, and the questions it asked. Nothing here writes
a file or needs the page library. aid/review/start_page.py puts it in words.

The page draws the list and the start page again every half minute, so what was read of a case is kept with the size and the time of
its files (_stats of aid/review/status.py), and read again only when one of them changed."""
import threading
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from aid.case import load_case
from aid.execution.writer import WriteLog
from aid.messaging import QUESTIONS
from aid.pipeline import ANSWERED, BOUNCED, SENT, UNADDRESSED, UNSENT, CaseResult, ReviewItem
from aid.review import status as aid_status
from aid.review.app import _saved_result
from aid.review.points import points_of

CHANGES = {"po_line_price": "price", "po_line_date": "delivery_date", "po_line_quantity": "quantity",
           "article_price": "article_price", "po_line_add": "po_line_add"}     # the writes that change a value in Exact, each with the word for that value
_ABOUT = {"charge": ("standard charge",), "older": ("older than ",), "message": ("message ",), "order": ("no version", "PO ", "document names ", "order lines "),
          "sentence": ("sentence addressed", "the AI service asks", "the document says", "a sentence on the line"),
          "reading": ("reading incomplete", "scan ", "row of the confirmation", "row not found", "printed value", "lines do not add up", "value ", "document has no text",
                      "the values could not be checked")}               # what a reason without a field is about, by its first words (point_word)
KEPT = 2000                                      # the case folders whose facts are kept


class Change(NamedTuple):
    """A value that the assistant changed in Exact, or prepared for the list In Exact invoeren."""
    kind: str                                    # a key of CHANGES
    where: str                                   # the line of the order, the article of an article price, or the description of a line that is added
    old: str | None                              # None when the write names no earlier value
    new: str | None


class Asked(NamedTuple):
    """One thing that a question to the supplier asks about."""
    field: str
    line: str                                    # the line of the order; "" when the order has none
    other: str                                   # the line of the supplier's document; "" when the document has none
    old: str                                     # the value of the order, and of the supplier; "" when there is none
    new: str


class Facts(NamedTuple):
    """What a row tells of a case besides its state (facts_of)."""
    kind: str                                    # "confirmation" or "cart"
    differs: bool = False                        # the comparison found a difference, or something it could not compare
    changes: tuple[Change, ...] = ()
    asked: tuple[Asked, ...] = ()                # what the questions of the run and of the closes ask, each thing once
    sent_at: datetime | None = None              # when the last of those questions left, in the local time of this PC; None for none
    points: tuple[str, ...] = ()                 # the word of each open point (point_word), in the order of the panel


_FACTS: dict[Path, tuple[tuple | None, Facts]] = {}
_LOCK = threading.Lock()                         # the page reads in threads of its own


def facts_of(cases_root: Path, case_id: str) -> Facts | None:
    """The facts of a case; None for one without a result, and for one that cannot be read at this moment."""
    folder = Path(cases_root).absolute() / case_id
    stats = aid_status._stats(folder)
    kept = _FACTS.get(folder)
    if kept is not None and kept[0] == stats:
        return kept[1]
    try:
        case = load_case(cases_root, case_id)
        facts = _facts(case.kind, _saved_result(case), WriteLog(case.root).entries())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    with _LOCK:
        _FACTS[folder] = (stats, facts)
        while len(_FACTS) > KEPT:
            _FACTS.pop(next(iter(_FACTS)))
    return facts


def _facts(kind: str, result: CaseResult, entries: list) -> Facts:
    """The facts of a case by its result and its write log. A write that failed or was undone is no change."""
    undone = {entry.undo_of for entry in entries if entry.undo_of is not None and entry.status != "failed"}
    changes = tuple(Change(entry.op.kind, (entry.op.description if entry.op.kind == "po_line_add" else entry.op.line_id or entry.op.article_code) or "",
                           entry.op.old_value, entry.op.new_value)
                    for entry in entries if entry.op.kind in CHANGES and entry.status != "failed" and entry.undo_of is None
                    and entry.entry_id not in undone)
    asked: dict[tuple, Asked] = {}
    sent = []
    for message in result.messages:
        if message.get("template") not in QUESTIONS:
            continue
        for item in message.get("items") or []:
            about = Asked(*(str(item.get(name) or "") for name in ("field", "po_line_ids", "doc_line_ids", "po_value", "doc_value")))
            asked[about[:3]] = about                                 # asked again: the values of the last question
        if message.get("status") == SENT:
            sent.append(aid_status._time(message.get("sent_at") or message.get("timestamp")))
    found = result.findings
    items = {item.item_id: item for item in result.review_items}
    return Facts(kind, bool(found and (found.flags or found.uncompared)), changes, tuple(asked.values()),
                 max((moment for moment in sent if moment is not None), default=None),
                 tuple(point_word(items[group.item_ids[0]]) for group in points_of(result)))


def point_word(item: ReviewItem) -> str:
    """The kind of an open point, for one word in the list ("start_open:<kind>"): the field it is about, else what its reason is
    about, and "other" for a reason without a word of its own."""
    reason = item.reason or ""
    if reason == "match uncertain":
        return "line_presence"
    if item.field is not None:
        return item.field
    if reason == ANSWERED:
        return "answer"
    if reason == BOUNCED or reason.startswith("no answer in"):
        return "no_answer"
    if reason in (UNSENT, UNADDRESSED):
        return "message"
    return next((kind for kind, starts in _ABOUT.items() if reason.startswith(starts)), "other")
