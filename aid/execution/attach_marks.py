"""The marks of the two steps that every closed case ends with in Exact, attaching its confirmation and setting its status to Bevestigd
(the switch hand_helpers, aid/review/order_blocks.py shows them as steps of an order's block).

The ticks go to <cases_root>/prepared/attach_marks.jsonl, appended and never rewritten, under the lock of the marks of the changes
(aid/execution/by_hand.py), and read with the tolerant line reader of that module: a line that cannot be read is passed over and
counted. A line is {"entry_id": ..., "mark": "done" or "reopened", "at": ..., "by": "buyer"}. A step is keyed by the entry id of a
prepared row: "attach" by the row that attaches the file (attach_document), "status" by the newest row that sets the status to
Bevestigd (set_status). So a status row that a close prepares days after the run is a new step, open, beside an attach that was
ticked. The last mark of an entry counts; "reopened" takes a "done" away.

marks.jsonl, prepared_changes.csv and everything the comparison reads stay as they are: nothing here is read by a case, so a wrong
tick only hides a to-do, unlike the tick of a change. An id that is no row of an attach or a status of the folder gets no line.
"""
import json
from datetime import datetime
from pathlib import Path

from aid.execution.by_hand import _LOCK, _append, _lines, prepared_rows

FILE = "attach_marks.jsonl"                      # <cases_root>/prepared/attach_marks.jsonl, beside marks.jsonl
STEPS = ("attach", "status")                     # the two kinds of step, as the first part of the value of a tick box
_ROWS = ("attach_document", "set_status")        # the prepared rows that a step is keyed by
_MARKS = ("done", "reopened")


def value(step: str, entry_id: str) -> str:
    """The value of a step's tick box in the page's group: "attach:<entry id>" or "status:<entry id>"."""
    return f"{step}:{entry_id}"


def parse(text: str) -> tuple[str, str] | None:
    """The kind of step and the entry id of a value of value(); None for any other text (the value of a change, or nothing)."""
    step, _, entry_id = (text or "").partition(":")
    return (step, entry_id) if step in STEPS and entry_id else None


def read(prepared: Path) -> tuple[dict[str, str], int]:
    """The ticked steps of the folder as {entry id: the time of its mark "done"}, the last mark of an entry counting, and the number of
    lines passed over (not JSON, not an object, no entry id or time, a mark that is neither done nor reopened). A file that is not
    there holds none."""
    found: dict[str, str] = {}
    passed = 0
    for line in _lines(Path(prepared) / FILE):
        try:
            record = json.loads(line.decode("utf-8"))
            entry_id, what, at, by = (record.get(key) for key in ("entry_id", "mark", "at", "by"))
            if not (isinstance(entry_id, str) and entry_id and what in _MARKS and isinstance(at, str) and (by is None or isinstance(by, str))):
                raise ValueError("no mark")
            datetime.fromisoformat(at)
        except (ValueError, AttributeError):
            passed += 1
            continue
        if what == "done":
            found[entry_id] = at
        else:
            found.pop(entry_id, None)
    return found, passed


def done(prepared: Path) -> dict[str, str]:
    """The ticked steps, as read() gives them, without the count of lines passed over."""
    return read(prepared)[0]


def mark_done(prepared: Path, ids: list[str], now: datetime, by: str = "buyer") -> int:
    """Tick the steps of these entry ids, each once: one line each, all in one write, and the number written. An id that is no row of an
    attach or a status of the folder, and one that is ticked already, gets no line."""
    return len(tick(prepared, ids, now, by))


def tick(prepared: Path, ids: list[str], now: datetime, by: str = "buyer") -> list[str]:
    """mark_done() that gives the entry ids it wrote a line for."""
    return _write(prepared, ids, now, by, "done")


def reopen(prepared: Path, ids: list[str], now: datetime, by: str = "buyer") -> int:
    """Take the tick of these steps back: a line "reopened" for each that is ticked, and the number written; none for a step that is
    not ticked."""
    return len(_write(prepared, ids, now, by, "reopened"))


def _write(prepared: Path, ids: list[str], now: datetime, by: str, what: str) -> list[str]:
    """The lines of `what` for the ids that it changes, checked and written under the lock of the marks of the changes."""
    prepared = Path(prepared)
    with _LOCK:
        known = {row.entry_id for row in prepared_rows(prepared, _ROWS)}
        held = done(prepared)
        wanted = [entry_id for entry_id in dict.fromkeys(ids) if entry_id in known and (entry_id in held) == (what == "reopened")]
        if wanted:
            _append(prepared / FILE, [json.dumps({"entry_id": entry_id, "mark": what, "at": now.isoformat(), "by": by}, ensure_ascii=False)
                                      for entry_id in wanted])
        return wanted
