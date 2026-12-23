"""Several documents about one order (package P32; the settings linked_confirmations and several_orders_to_buyer of aid/settings.py).

Both settings are off by default, and with both off nothing here is called: every file, record, question and result is what it was.

The documents of a reply (linked_confirmations, point a). An e-mail that answers a question of the aid, and is a real reply, gives
its attachments to the normal intake as well (aid/sources/mailbox.py): the same classing, the same duplicate check, the same placing.
Only a document classed as a confirmation opens a case; any other attachment (a picture of a signature, a terms PDF, a purchase
order, a spreadsheet) is left alone and leaves no line for the buyer: no review item and no entry in the list of skipped items (quiet).
The case it opens records the case it answers (case.json "answers"). A confirmation that names no order is placed on the order of that
case, marked as a guess (FOUND_ANSWERED), so that the case goes to the buyer.

The newest confirmation counts (linked_confirmations, point b; follow, called by the runner after the new cases ran). A case that ran
and holds every order line that an earlier confirmation case of the same order held, with a whole reading, replaces that case when it is
waiting or in review with no decision of the buyer left to carry out (finish_replaced of aid/review/close.py). The open changes that the
newer confirmation no longer asks leave the list "In Exact invoeren" (withdraw of aid/execution/by_hand.py, called by the pipeline).

A confirmation that is older than one handled already (point b, older). Which of two confirmations is the newer is told by the date each
prints, when both print one and the dates differ; else by arrival. A confirmation whose printed date is before that of another handled
confirmation of the same order (not replaced, no try-out, not another run of the same document) takes nobody's place, prepares nothing
and asks nothing: its whole case goes to the buyer (rule D01 of aid/pipeline.py, step 02_older.json). When it holds the same values as
the newer one there is nothing to decide, and follow finishes it as replaced by the newer one.

No question twice and no line asked that another document confirms (points c and d; thin, called by the pipeline). Of the questions of a
case, an item that another open case of the same order (waiting or in review, not replaced, of the same PO version) asked already, with
the same line, field and values, is not sent: its point goes to the buyer with the case and the day it was asked. A "missing
line" that another case of the same order (not replaced, of the same version) matched is dropped. When nothing is left, no message
leaves, and when the lines of all documents together cover the order, step 06_linked.json says "the other lines stand on the
confirmation of case <id>".

A document of more than one order (setting several_orders_to_buyer; other_orders, called by the pipeline): rule M01, step
02_several_orders.json.

A fault in what is read of another case never stops a run: that case is passed over, so that the question is asked as it was.
"""
import json
import os
import re
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from aid.case import Case, load_case
from aid.messaging import doubtful_sends, unfinished_sends
from aid.safe_mode import S02, S03, S04, S05, S06
from aid.tryout_mark import tryout_case

if TYPE_CHECKING:
    from aid.pipeline import CaseResult

FOUND_ANSWERED = "the order of the case answered"       # case.json's po_found_by of a confirmation in a reply that names no order
REPLY_OUTCOMES = {"case": "reply_case", "guess": "reply_guess"}       # the outcomes of the intake line of a case opened from a reply
_QUIET_CLASSES = ("packing_slip", "invoice", "quotation", "other")
_UNSUPPORTED = "unsupported file type"
_NO_TEXT = "no text layer; class unknown"
_SMALL_PICTURE = "picture too small to be a page"      # SMALL_PICTURE of aid/sources/mailbox.py


def quiet(reason: str) -> bool:
    """Whether a document of a reply that is skipped for this reason leaves no line for the buyer: a duplicate, a file of a type that
    is not read, a picture too small to be a page, a document of another class, and a document nobody could class."""
    return reason in ("duplicate", _NO_TEXT, _SMALL_PICTURE) or reason in _QUIET_CLASSES or reason.startswith(_UNSUPPORTED)


def opened_outcome(answers: str | None, outcome: str) -> str:
    """The outcome of the intake line of a case opened from a document: `outcome` ("case" or "guess"), or that of a reply
    (REPLY_OUTCOMES) when the document came in an e-mail that answers the case `answers`."""
    return outcome if answers is None else REPLY_OUTCOMES[outcome]


def answered_order(cases_root: Path, case_id: str) -> str | None:
    """The PO number of the case `case_id`, None when it has none or cannot be read."""
    try:
        return load_case(cases_root, case_id).po_number
    except (OSError, ValueError):
        return None


ASKED_BEFORE = "already asked in case "                   # the reason of a point that stands in the place of a question asked already
ANSWERED_BEFORE = "asked and answered in case "            # the same, when the supplier answered that question in that case
ENTERED_GONE = "entered charge not confirmed: "               # the reason of a charge entered in Exact that the newer document does not name
PARTS = "parts of one line with case "                    # the reason of a smaller quantity that another document completes
TODO = "linked.todo"                                       # in a case folder: what the runner still has to do for it (todo)
OLDER = "older than a confirmation handled already: "      # the reason of rule D01
SEVERAL = "document names more than one order: "           # the reason of rule M01
OLDER_RULE, SEVERAL_RULE = "D01", "M01"                    # the pipeline's own rules of those two reasons: one REVIEW action for the whole case
OLDER_STEP, SEVERAL_STEP, LINKED_STEP = "02_older.json", "02_several_orders.json", "06_linked.json"
SETTING = "linked_confirmations"
_WHOLE_RULES = ("G01", "I01", "C01", "C02", "C03", "C04", "C05", "L01", SEVERAL_RULE, OLDER_RULE,
                S02, S03, S04, S05, S06)                   # the rules that take a whole case (the last five of the safe mode): its reading is not whole
_HANDLED = ("closed", "waiting", "review")
_IDENTIFYING = ("quantity", "unit", "unit_price", "price_basis", "discount_pct", "net_price", "delivery_date")
_AMOUNT = re.compile(r"\d[\d.,]*\d|\d")


class Sibling(NamedTuple):
    """Another case of the same order as it stands: the case, its saved result and the time it was opened."""
    case: Case
    result: "CaseResult"
    opened: datetime


def _opened(case: Case) -> datetime:
    """When the case was opened, with a zone (a time without one is local time)."""
    when = datetime.fromisoformat(json.loads((case.root / "case.json").read_text(encoding="utf-8"))["opened_at"])
    return when.astimezone() if when.utcoffset() is None else when


def siblings(root: Path, case: Case, gone: Callable[[Case], bool] | None = None) -> list[Sibling]:
    """The other cases of the order of `case` that can count: confirmations of the same PO number with a saved result, not replaced, no
    try-out, no case of the capture server, in the order they were opened. A folder that cannot be read is passed over, and so is a case
    that `gone` names (Deps.unreadable: it cannot be read in part, and nothing counts as asked or confirmed by it, nor is it replaced)."""
    from aid.pipeline import CaseResult
    from aid.review.close import replaced
    found = []
    if case.po_number is None:
        return found
    for path in sorted(Path(root).iterdir()) if Path(root).is_dir() else []:
        # a case folder is named <PO number>_<time> (open_case), so only those of this order are looked at: no other folder is opened
        if path.name == case.case_id or not path.name.startswith(f"{case.po_number}_") or not (path / "steps" / "08_result.json").is_file():
            continue
        try:
            other = load_case(root, path.name)
            if other.po_number != case.po_number or other.kind != "confirmation" or (path / "capture.json").exists():
                continue
            if replaced(other) or tryout_case(other) or (gone is not None and gone(other)):
                continue
            result = CaseResult.model_validate_json((path / "steps" / "08_result.json").read_text(encoding="utf-8"))
            found.append(Sibling(other, result, _opened(other)))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(found, key=lambda one: (one.opened, one.case.case_id))


PASS_SPAN = timedelta(minutes=5)       # how long after this case a case without a result still counts as one of the same pass (waiting)


def superseded(root: Path, case: Case, settings, version: int | None, lines: set[str] | None = None) -> set[str]:
    """The ids of the earlier confirmation cases of this order that `case` takes the place of, for the rows of the standard charges (aid/charges.py):
    a case opened on the same files (the same document checked again), and with the setting linked_confirmations on a case compared with the same
    version whose matched order lines `case` holds all of (`lines`, by default those of its step 04_match; an empty set takes no place but by the
    files). Two confirmations for parts of an order take no place of each other. A case that cannot be read is passed over."""
    found: set[str] = set()
    if case.po_number is None:
        return found
    try:
        mine, opened = _digests(case), _opened(case)
    except (OSError, ValueError, KeyError, TypeError):
        return found
    if lines is None:
        lines = matched_lines(case)
    for path in sorted(Path(root).iterdir()) if Path(root).is_dir() else []:
        if path.name == case.case_id or not path.name.startswith(f"{case.po_number}_") or not (path / "case.json").is_file():
            continue
        try:
            other = load_case(root, path.name)
            if other.po_number != case.po_number or other.kind != "confirmation" or (path / "capture.json").exists():
                continue
            if tryout_case(other) != tryout_case(case) or _opened(other) >= opened:
                continue
            if _digests(other) == mine:
                found.add(other.case_id)
            elif settings.linked_confirmations and lines:
                before = matched_lines(other)
                result = json.loads((path / "steps" / "08_result.json").read_text(encoding="utf-8"))
                if before and before <= lines and result["version"]["version"] == version and not parts(case, other):
                    found.add(other.case_id)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return found


def waiting(root: Path, case: Case) -> list[Case]:
    """The other cases of the order that were opened after `case`, within PASS_SPAN, and have no result yet: the cases of the same pass
    that run after it (the runner runs the cases without a result in the order of their ids). A folder opened before `case` is never
    counted: it runs before it, or it was left by an earlier pass, and must not hold a question back for ever. No try-out, no capture
    case, nothing whose case.json cannot be read."""
    found = []
    if case.po_number is None:
        return found
    try:
        mine = _opened(case)
    except (OSError, ValueError, KeyError, TypeError):
        return found
    for path in sorted(Path(root).iterdir()) if Path(root).is_dir() else []:
        if path.name == case.case_id or not path.name.startswith(f"{case.po_number}_") or (path / "steps" / "08_result.json").exists():
            continue
        try:
            other = load_case(root, path.name)
            if (other.po_number == case.po_number and other.kind == "confirmation" and not (path / "capture.json").exists()
                    and timedelta(0) < _opened(other) - mine <= PASS_SPAN and not tryout_case(other)):
                found.append(other)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return found


def _text_of(case: Case) -> str:
    """The text of the case's document, folded as the scan folds the text it looks for words in; "" when it cannot be read."""
    from aid.readers.pdf_text import extract_lines
    from aid.sources.mailbox import _fold
    try:
        return _fold("\n".join(line.text for line in extract_lines(case.input_files[0])))
    except Exception:
        return ""


def matched_lines(case: Case) -> set[str]:
    """The PO lines that the comparison of the case matched: those of the pairs of its step 04_match; empty without a version."""
    try:
        return {line for pair in case.read_step("match")["pairs"] for line in pair["po_line_ids"]}
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def printed_date(case: Case) -> date | None:
    """The date the case's confirmation prints (step 02_read_document), None when it prints none or none that can be read."""
    try:
        return date.fromisoformat(case.read_step("read_document")["document_date"]["value"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _amounts(case: Case, code: str) -> tuple[str, ...]:
    """The numbers printed on the rows of the document that hold the item code as a word (the line total stands among them, which the
    reading keeps no value of), sorted; () when the document cannot be read."""
    from aid.readers.pdf_text import extract_lines
    from aid.sources.mailbox import _fold, _has_word
    try:
        rows = [line.text for line in extract_lines(case.input_files[0]) if _has_word(_fold(line.text), _fold(code))]
        return tuple(sorted(number for row in rows for number in _AMOUNT.findall(row)))
    except Exception:
        return ()


def values_of(case: Case) -> list[tuple] | None:
    """The values of the lines of the case's reading (item code, quantity, unit, price, basis, discount, net price, delivery date) and the
    numbers printed on the line's rows (the line total among them), sorted; None when the reading cannot be read."""
    try:
        lines = case.read_step("read_document")["lines"]
        return sorted((str(line["item_code"]["value"]).upper(), *(str(line[name]["value"]) for name in _IDENTIFYING),
                       _amounts(case, str(line["item_code"]["value"] or ""))) for line in lines)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def whole_reading(result: "CaseResult") -> bool:
    """Whether the reading of a case is whole: no rule took the whole case (a guessed order, lines left out, a scan that stops, is read
    badly, misses its total, cannot be turned upright or whose picture no AI service saw, a list that could not be read, more than one order, an
    older confirmation, one that the safe mode holds back whole)."""
    return result.version is not None and result.findings is not None and not any(action.rule_id in _WHOLE_RULES for action in result.actions)


def _remove(path: Path) -> None:
    """Remove a step file that an earlier attempt of the case left."""
    path.unlink(missing_ok=True)


def older(run, doc) -> tuple[str, date, date, Sibling, bool] | None:
    """The newest handled confirmation of the order whose printed date is after that of this one and that shares at least one matched
    order line with it (of the same PO version; an order confirmed in two parts is no older version of the same thing): (the reason of
    rule D01, this date, the other date, that case, whether the two hold the same values), None when this one prints no date, no other
    case prints a later one, they share no line, or anything cannot be read.
    It is called after the lines are matched (step 04). Step 02_older.json is written, and recorded in the audit, when there is one; a step file that an earlier
    attempt left is removed when there is none."""
    path = run.case.root / "steps" / OLDER_STEP
    try:
        mine = date.fromisoformat(doc.document_date.value)
        digests, lines = _digests(run.case), matched_lines(run.case)
        version = run.version.version if run.version is not None else None
        newer = [one for one in siblings(Path(run.settings.cases_root), run.case, run.deps.unreadable) if one.result.status in _HANDLED
                 and not (digests & _digests(one.case)) and (day := printed_date(one.case)) is not None and day > mine
                 and one.result.version is not None and one.result.version.version == version and lines & matched_lines(one.case)
                 and whole_reading(one.result) and not parts(run.case, one.case)]
        if not newer:
            raise LookupError
        best = max(newer, key=lambda one: (printed_date(one.case), one.opened))
        theirs = values_of(best.case)
        same = theirs is not None and theirs == values_of(run.case)
        other = printed_date(best.case)
        reason = f"{OLDER}{mine.isoformat()} before {other.isoformat()} in case {best.case.case_id}"
        payload = {"date": mine.isoformat(), "other_date": other.isoformat(), "other_case": best.case.case_id, "same_values": same}
        run.case.write_step(2, "older", payload)
        run.audit.step("older", payload, 0.0)
        return reason, mine, other, best, same
    except (LookupError, ValueError, TypeError, AttributeError, OSError, KeyError):
        _remove(path)
        return None


def _short(case: Case) -> dict[str, tuple[Decimal, Decimal]]:
    """The order lines that the case's comparison (step 05_compare) found confirmed for less than ordered: line id -> (the document's
    quantity, the order's); empty when the step cannot be read."""
    found = {}
    try:
        for flag in case.read_step("compare")["flags"]:
            if flag["field"] == "quantity" and len(flag["po_line_ids"]) == 1:
                mine, ordered = Decimal(flag["doc_value"]["value"]), Decimal(flag["po_value"]["value"])
                if mine < ordered:
                    found[flag["po_line_ids"][0]] = (mine, ordered)
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError):
        return {}
    return found


def parts(case: Case, other: Case) -> dict[str, tuple[Decimal, Decimal, Decimal]]:
    """The order lines that the two cases hold in parts: confirmed for less than ordered in both, the two quantities together no more
    than ordered, and the two readings not the same values (the same confirmation again is no second part): line id -> (the quantity of
    `case`, of `other`, of the order). Parts are no correction of each other."""
    mine, theirs = _short(case), _short(other)
    found = {line: (mine[line][0], theirs[line][0], mine[line][1]) for line in mine.keys() & theirs.keys()
             if mine[line][0] + theirs[line][0] <= mine[line][1]}
    if not found:
        return {}
    values = values_of(case)
    return {} if values is not None and values == values_of(other) else found


def part_lines(run) -> set[str]:
    """The order lines that the case that is running holds in parts with another case of the order (parts)."""
    try:
        return {line for one in siblings(Path(run.settings.cases_root), run.case, run.deps.unreadable) for line in parts(run.case, one.case)}
    except OSError:
        return set()


def may_have_left(other: "Sibling") -> bool:
    """Whether a message of the case may have left and nobody has said yet whether it did."""
    from aid.pipeline import MAY_HAVE_LEFT
    return bool(unfinished_sends(other.case)) or any((item.announced or item.reason == MAY_HAVE_LEFT) and not item.settled
                                                     for item in other.result.review_items)


def others_open(root: Path, case: Case, version: int | None, gone: Callable[[Case], bool] | None = None,
                but: Callable[["Sibling"], bool] | None = None) -> list[str]:
    """The ids of the other cases of the order that are still open (waiting or in review, not replaced) on the same PO version, or on a
    version nobody can tell; without those that `but` names."""
    return [one.case.case_id for one in siblings(root, case, gone) if one.result.status in ("waiting", "review")
            and (one.result.version is None or one.result.version.version == version) and not (but is not None and but(one))]


def overtaken(root: Path, case: Case, gone: Callable[[Case], bool] | None = None) -> dict[str, tuple[str, str, str]]:
    """The points of a case that is not closed whose line a newer whole confirmation of the order, handled since, names with another value
    (the latest such case): item id -> (that case, the field, its value). Only price, delivery date and quantity of one order line, and no
    quantity of a line that the two hold in parts; empty when the case cannot be read."""
    from aid.pipeline import CaseResult
    found: dict[str, tuple[str, str, str]] = {}
    try:
        result = CaseResult.model_validate_json((case.root / "steps" / "08_result.json").read_text(encoding="utf-8"))
        if result.status == "closed" or result.findings is None or result.version is None:
            return found
        flags = {flag.flag_id: flag for flag in result.findings.flags}
        mine, opened = printed_date(case), _opened(case)
        for one in siblings(root, case, gone):
            day, findings = printed_date(one.case), one.result.findings
            if (one.opened <= opened or one.result.status not in _HANDLED or not whole_reading(one.result)
                    or one.result.version.version != result.version.version or (mine is not None and day is not None and day < mine)):
                continue
            split, confirmed = parts(case, one.case), matched_lines(one.case)
            for item in result.review_items:
                flag = flags.get(item.finding_id)
                if (item.settled or flag is None or flag.field not in ("price", "delivery_date", "quantity") or len(flag.po_line_ids) != 1
                        or flag.doc_value is None or flag.po_value is None):
                    continue
                line = flag.po_line_ids[0]
                if flag.field == "quantity" and line in split:
                    continue
                named = [other.doc_value for other in findings.flags if other.field == flag.field and other.po_line_ids == [line]]
                if named:
                    theirs = named[0].value if named[0] is not None and not named[0].uncertain else None
                elif line in confirmed and not any(other.field == flag.field and line in other.po_line_ids for other in findings.uncompared):
                    theirs = flag.po_value.value      # compared and no difference: it names the order's value
                else:
                    continue
                if theirs is not None and theirs != flag.doc_value.value:
                    found[item.item_id] = (one.case.case_id, flag.field, theirs)
                else:
                    found.pop(item.item_id, None)     # the latest names the buyer's value again
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}
    return found


def takes_over(root: Path, case: Case, opened: datetime, version: int, lines: set[str], closed: bool, other: "Sibling") -> bool:
    """Whether the case (opened at `opened`, compared with `version`, holding the order lines `lines`, `closed` by itself) takes the place
    of the earlier case `other` with all it holds: `other` is waiting or in review with no decision to carry out, no answer unread and no
    message that may have left, its lines are all among `lines` and none of them in parts, and it was compared with the same version,
    or with an earlier one while the case closed by itself on the later."""
    from aid.pipeline import ANSWERED
    if other.opened >= opened or other.result.status not in ("waiting", "review") or other.result.version is None:
        return False
    theirs = other.result.version.version
    if theirs != version and not (closed and theirs < version):
        return False
    before = matched_lines(other.case)
    if not before or not before <= lines or parts(case, other.case):
        return False
    return not (_decision_pending(other.case) or may_have_left(other) or _unread_answers(root, other, ANSWERED, case))


def _digests(case: Case) -> set[str]:
    """The sha256 of the input files of the case, from its case.json."""
    try:
        return {entry["sha256"] for entry in json.loads((case.root / "case.json").read_text(encoding="utf-8"))["files"]}
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def other_orders(run) -> list[str]:
    """The numbers of other orders that the whole text layer of the case's document names (the PO number pattern of the settings), each
    only when the store holds that order and an item code of it stands on the document (_coded of aid/sources/mailbox.py); empty for a
    case without a PO number or a document without text. For a scan the document is its searchable copy, the first input file. Step
    02_several_orders.json is written, and recorded in the audit, when there are some; a step file that an earlier attempt left is removed
    when there are none."""
    from aid.readers.pdf_text import extract_lines
    from aid.sources.mailbox import _coded, _fold, find_po_numbers
    path = run.case.root / "steps" / SEVERAL_STEP
    found: list[str] = []
    try:
        if run.case.po_number is not None and run.case.input_files and run.case.input_files[0].suffix.lower() == ".pdf":
            text = "\n".join(line.text for line in extract_lines(run.case.input_files[0]))
            page = _fold(text)
            found = [number for number in find_po_numbers(text, run.settings.po_number_pattern)
                     if number != run.case.po_number and _coded(run.deps.store, number, page)]
    except Exception:
        found = []
    if found:
        payload = {"orders": found}
        run.case.write_step(2, "several_orders", payload)
        run.audit.step("several_orders", payload, 0.0)
    else:
        _remove(path)
    return found


def _item_key(item: dict) -> tuple:
    """What makes two questions the same thing: the line, the field and the two values. The template is none of it: the field says it, and
    with plain_messages one message holds the points of every kind under the template of its first."""
    return item.get("po_line_ids", ""), item.get("field", ""), item.get("po_value", ""), item.get("doc_value", "")


def thin(run, findings, actions: list) -> list:
    """The actions with the questions of the ASK actions made new (points c and d, see the module docstring): the items that another case
    asked already are a REVIEW action of the same rule (setting linked_confirmations) with the reason ASKED_BEFORE, the "missing line"
    items that another case matched are dropped, and an action left without items is gone. Step 06_linked.json is written, and recorded
    in the audit, when anything was dropped or held; a step file that an earlier attempt left is removed when not. Any fault gives the
    actions as they were."""
    from aid.messaging import QUESTIONS
    from aid.pipeline import MAY_HAVE_LEFT
    from aid.routing import Action, MessageSpec, _Rules
    path = run.case.root / "steps" / LINKED_STEP
    try:
        setting = any(op.kind == "set_status" for action in actions for op in action.ops)
        if not setting and not any(action.route == "ASK" and action.message is not None for action in actions):
            _remove(path)
            return actions
        version = run.version.version if run.version is not None else None
        mine = matched_lines(run.case)
        elsewhere: dict[str, str] = {}
        asked: dict[tuple, tuple[str, str, bool]] = {}
        shared: list[tuple[str, Case]] = []                              # the cases that hold a line in parts with this one
        for other in siblings(Path(run.settings.cases_root), run.case, run.deps.unreadable):
            doubtful = may_have_left(other)
            if doubtful:                                     # what may have left counts as asked
                for line in doubtful_sends(other.case).values():
                    for item in line.get("items", []):
                        asked.setdefault(_item_key(item), (other.case.case_id, str(line.get("at"))[:10], False))
                for message in other.result.messages:
                    if str(message.get("status", "")).endswith(f"({MAY_HAVE_LEFT})"):
                        for item in message.get("items", []):
                            asked.setdefault(_item_key(item), (other.case.case_id, str(message.get("timestamp"))[:10], False))
            if other.result.version is None or other.result.version.version != version:
                continue
            if other.result.status != "failed" and whole_reading(other.result):        # a guess confirms no line
                for line in matched_lines(other.case):
                    elsewhere.setdefault(line, other.case.case_id)
                shared.append((other.case.case_id, other.case))
            if other.result.status in ("waiting", "review"):
                answered = _answered(other)
                for message in other.result.messages:
                    if message.get("status") == "sent" and message.get("template") in QUESTIONS:
                        day = str(message.get("sent_at") or message.get("timestamp") or "")[:10]
                        for item in message.get("items", []):
                            asked.setdefault(_item_key(item), (other.case.case_id, day, answered))
                for entry in other.result.unsent:                                     # not sent yet, tried again at the next pass
                    for item in entry.items:
                        asked.setdefault(_item_key(item), (other.case.case_id, str(entry.at)[:10], answered))
        flags = {flag.flag_id: flag for flag in findings.flags}
        later = [(other.case_id, _text_of(other)) for other in waiting(Path(run.settings.cases_root), run.case)]   # not run yet: their lines count
        held_for: list[dict] = []
        out, dropped, held = [], [], []
        completed: dict[tuple, list[str]] = {}
        for action in actions:
            if action.route != "ASK" or action.message is None or len(action.message.items) != len(action.finding_ids):
                out.append(action)
                continue
            keep, keep_ids, points = [], [], {}
            for item, finding_id in zip(action.message.items, action.finding_ids):
                flag = flags.get(finding_id)
                if (action.message.template == "line_missing_extra" and flag is not None and flag.field == "line_presence"
                        and flag.detail == "missing line" and flag.po_line_ids and all(line in elsewhere for line in flag.po_line_ids)):
                    dropped += [{"line": line, "case": elsewhere[line]} for line in flag.po_line_ids]
                    continue
                if (action.message.template == "line_missing_extra" and flag is not None and flag.field == "line_presence"
                        and flag.detail == "missing line" and flag.po_line_ids and later):
                    waits = _stands_in(run, flag.po_line_ids, later)
                    if waits is not None:
                        held_for += [{"line": line, "case": waits} for line in flag.po_line_ids]
                        continue
                together = _completed(run.case, flag, shared)
                if together is not None:                       # with the other part the line is whole: nothing to ask the supplier
                    completed.setdefault(together, []).append(finding_id)
                    continue
                before = asked.get(_item_key(item))
                if before is not None:
                    points.setdefault(before, []).append(finding_id)
                    held.append({"finding": finding_id, "case": before[0], "day": before[1], "answered": before[2]})
                    continue
                keep.append(item)
                keep_ids.append(finding_id)
            if keep:
                out.append(action.model_copy(update={"finding_ids": keep_ids, "message": MessageSpec(template=action.message.template, items=keep)}))
            for (case_id, day, answered), ids in points.items():
                reason = f"{ANSWERED_BEFORE}{case_id}" if answered else f"{ASKED_BEFORE}{case_id} on {day}"
                out.append(Action(route="REVIEW", rule_id=action.rule_id, finding_ids=ids, reason=reason, setting=SETTING))
            for (case_id, theirs, total), ids in completed.items():
                reason = f"{PARTS}{case_id}|{_shown_number(theirs)}|{_shown_number(total)}"
                out.append(Action(route="REVIEW", rule_id=action.rule_id, finding_ids=ids, reason=reason, setting=SETTING))
            completed = {}
        changed = bool(dropped or held or held_for) or any(action.reason and action.reason.startswith(PARTS) for action in out)
        if changed:
            rest = [action for action in out if not (action.route == "AUTO" and action.rule_id == "R01")]
            out = rest + _Rules(findings, run.ctx, run.settings).case_operations(rest)      # R01 depends on the other actions: made again
        else:
            out = actions
        others = []
        if any(op.kind == "set_status" for action in out for op in action.ops) or held_for:
            opened = _opened(run.case)
            whole = run.version is not None and findings.version is not None
            others = others_open(Path(run.settings.cases_root), run.case, version, run.deps.unreadable,
                                 but=lambda one: whole and takes_over(Path(run.settings.cases_root), run.case, opened, version, mine, False, one))
        if others or held_for:
            out = [action if action.rule_id != "R01" else action.model_copy(update={"ops": [op for op in action.ops if op.kind != "set_status"]})
                   for action in out]
        if not changed and not others:
            _remove(path)
            return actions
        covered = dropped and set(run.po_lines) <= (mine | set(elsewhere))
        note = ("the other lines stand on the confirmation of case " + ", ".join(dict.fromkeys(entry["case"] for entry in dropped))
                if covered else None)
        payload = {"dropped": dropped, "asked_before": held, "covered": bool(covered), "note": note}
        if held_for:
            payload["held_for"] = held_for
        if others:
            payload["status_waits"] = others
        run.case.write_step(6, "linked", payload)
        run.audit.step("linked", payload, 0.0)
        return out
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        _remove(path)
        return actions


def _completed(case: Case, flag, shared: list[tuple[str, Case]]) -> tuple[str, Decimal, Decimal] | None:
    """For the point of a smaller quantity: the case that holds the other part of the line when the two together are the order's
    quantity, as (its id, its quantity, the order's); None else."""
    if flag is None or flag.field != "quantity" or len(flag.po_line_ids) != 1:
        return None
    for case_id, other in shared:
        found = parts(case, other).get(flag.po_line_ids[0])
        if found is not None and found[0] + found[1] == found[2]:
            return case_id, found[1], found[2]
    return None


def _shown_number(value: Decimal) -> str:
    """A quantity without trailing zeros."""
    return f"{value:f}".rstrip("0").rstrip(".") if "." in f"{value:f}" else f"{value:f}"


def _answered(other: "Sibling") -> bool:
    """Whether the supplier answered in the other case: a reply is filed with it, or it holds an item "supplier answered" that is not
    settled."""
    from aid.pipeline import ANSWERED
    replies = other.case.root / "messages" / "replies"
    return (replies.is_dir() and any(replies.iterdir())) or any(item.reason == ANSWERED and not item.settled for item in other.result.review_items)


def record_taken(run) -> None:
    """Add the open changes that this case's run took off the list (run.taken) to step 06_linked.json, as "withdrawn", and to the audit;
    the file is made when thin wrote none."""
    if not run.taken:
        return
    path = run.case.root / "steps" / LINKED_STEP
    try:
        payload = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"dropped": [], "asked_before": [], "covered": False, "note": None}
    except (OSError, ValueError):
        payload = {"dropped": [], "asked_before": [], "covered": False, "note": None}
    payload["withdrawn"] = run.taken
    run.case.write_step(6, "linked", payload)
    run.audit.step("linked", payload, 0.0)


def names_the_order(store, order: str | None, text: str, pattern: str) -> bool:
    """Whether the text of a document of a reply names the answered order: its number as the PO number pattern finds it, or an item code
    of that order as a word of its own (_coded of aid/sources/mailbox.py). True when the answered case has no order to name."""
    from aid.sources.mailbox import _coded, _fold, find_po_numbers
    return order is None or order in find_po_numbers(text, pattern) or _coded(store, order, _fold(text))


def _stands_in(run, line_ids: list[str], later: list[tuple[str, str]]) -> str | None:
    """The id of the case, of those that run after this one, whose document holds all of these order lines, by the item code of each (or,
    without a code, its description) standing in its text as a word of its own; None when no one document does."""
    from aid.sources.mailbox import _fold, _has_word
    for case_id, text in later:
        found = True
        for line_id in line_ids:
            line = run.po_lines.get(line_id)
            word = _fold((line.item_code.value or line.description.value or "") if line is not None else "")
            found = found and bool(word) and bool(text) and _has_word(text, word)
        if found:
            return case_id
    return None


def _decision_pending(case: Case) -> bool:
    """Whether the buyer made a decision on the case that no close carried out yet (the last decision of an item that no close
    carried out as it stands); True when the decisions or the records cannot be read."""
    from aid.review.app import _decision_log
    from aid.review.close import _records, _same
    try:
        decisions, _, _ = _decision_log(case)
        done: dict[str, dict] = {}
        for record in _records(case):
            if record["action"] == "close":
                done |= record["carried_out"]
        return any(not _same(done.get(item_id), decision) for item_id, decision in decisions.items())
    except (OSError, ValueError, KeyError, TypeError):
        return True


def mark_todo(root: Path, case_id: str, follow: bool = True, by: str | None = None) -> None:
    """Note in the folder of the case what is left to do for it (the file TODO, JSON): `follow` that the cases it replaces are still to be
    looked for after its run, and `by` that it is to be finished as replaced by that case. Written before the work, removed when it is
    done (clear_todo), so that a pass that stopped in between is taken up by the next. Only with the setting linked_confirmations on."""
    path = Path(root) / case_id / TODO
    try:
        was = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, ValueError):
        was = {}
    _write = {"follow": bool(was.get("follow")) or follow, "by": by or was.get("by")}
    path.write_text(json.dumps(_write), encoding="utf-8")


def clear_todo(root: Path, case_id: str, follow: bool = False, by: bool = False) -> None:
    """Take `follow` and/or `by` out of the note of a case (mark_todo); the file goes when nothing is left in it."""
    path = Path(root) / case_id / TODO
    try:
        was = json.loads(path.read_text(encoding="utf-8"))
        left = {"follow": bool(was.get("follow")) and not follow, "by": None if by else was.get("by")}
        if left["follow"] or left["by"]:
            path.write_text(json.dumps(left), encoding="utf-8")
        else:
            path.unlink(missing_ok=True)
    except (OSError, ValueError):
        path.unlink(missing_ok=True)


def todo(root: Path) -> dict[str, dict]:
    """The cases that have something left to do (mark_todo), by id, with their note: one look at each folder of the cases root."""
    found: dict[str, dict] = {}
    try:
        entries = sorted(os.scandir(root), key=lambda entry: entry.name)
    except OSError:
        return found
    for entry in entries:
        path = os.path.join(entry.path, TODO)
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as f:
                    found[entry.name] = json.load(f)
            except (OSError, ValueError):
                found[entry.name] = {"follow": True, "by": None}
    return found


def follow(settings, root: Path, now: datetime, unlist: Callable[[str], None], relist: Callable[[str], None],
           note: Callable[[Case, str, str], None], taken: Callable[[Case, int], None],
           gone: Callable[[Case], bool] | None = None, deps=None) -> list[tuple[str, str]]:
    """Replace the cases that the cases that ran take the place of (see the module docstring), handing their open questions on
    (move_questions of aid/linked_follow.py), answer the missing lines of the others (answer_missing), and return (the case replaced, the case that
    replaced it). The cases to look at are those noted in their folder (todo): a case that ran and was not followed yet, and a case that is
    to be finished as replaced and whose record is still missing; a note is taken out when the work for its case is done, so that a pass
    that stopped, or a fault, leaves it for the next. Each case is finished as replaced (finish_replaced) as _recheck_waiting finishes
    one: `unlist` takes it out of the digest's list first, `relist` puts it back when it changed meanwhile, `note(old, by, outcome)`
    writes the line of the intake file ("replaced", or "older" for an older document that holds the same values), and `taken(case, n)`
    the line for the rows the case took off the list. A case with an answer that nobody read is left alone. A fault on one case is
    passed over and the others go on. No case that `gone` names is replaced (siblings)."""
    from aid.linked_follow import answer_missing, move_questions, name_unconfirmed
    from aid.pipeline import CaseResult
    from aid.review.app import _saved_result
    from aid.review.close import finish_replaced, replaced
    done: list[tuple[str, str]] = []

    def finish(old: Case, by: str, outcome: str = "replaced") -> bool:
        """Finish `old` as replaced by `by`, unless it was decided, closed or replaced meanwhile. The note says first what is to be done."""
        def free() -> bool:
            try:
                return not replaced(old) and _saved_result(old).status in ("waiting", "review") and not _decision_pending(old)
            except (OSError, ValueError, KeyError, TypeError):
                return False
        if not free():
            return False
        mark_todo(root, old.case_id, follow=False, by=by)
        if outcome == "replaced" and not handed_on(old, by):
            clear_todo(root, old.case_id, by=True)
            return False
        unlist(old.case_id)
        if not free():
            clear_todo(root, old.case_id, by=True)
            relist(old.case_id)
            return False
        finish_replaced(old, by, now, settings.language)
        note(old, by, outcome)
        done.append((old.case_id, by))
        clear_todo(root, old.case_id, by=True)
        return True
    def handed_on(old: Case, by: str) -> bool:
        """Move the open questions of `old` to the case `by`; False, with `old` left as it is, when a case cannot be read."""
        try:
            move_questions(root, settings, old, load_case(root, by), now)
        except (OSError, ValueError, KeyError, TypeError):
            return False
        return True
    marks = todo(root)
    for case_id, mark in marks.items():                          # a replacement whose record is missing is finished
        by = mark.get("by")
        if not by:
            continue
        try:
            old = load_case(root, case_id)
            if not replaced(old):
                if _saved_result(old).status in ("waiting", "review") and _decision_pending(old):      # the buyer decided on it since the stop
                    clear_todo(root, case_id, by=True)
                    continue
                if not handed_on(old, by):
                    continue
                unlist(case_id)
                finish_replaced(old, by, now, settings.language)
                note(old, by, "replaced")
                done.append((case_id, by))
            clear_todo(root, case_id, by=True)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    opened = {}
    for case_id, mark in marks.items():
        if mark.get("follow") and (root / case_id / "steps" / "08_result.json").is_file():
            try:
                case = load_case(root, case_id)
                opened[case_id] = (_opened(case), case)
            except (OSError, ValueError, KeyError, TypeError):
                continue
    for _, case_id in sorted((when, case_id) for case_id, (when, _) in opened.items()):
        case = opened[case_id][1]
        try:
            if case.kind != "confirmation" or case.po_number is None or tryout_case(case) or replaced(case):
                clear_todo(root, case_id, follow=True)
                continue
            result = CaseResult.model_validate_json((case.root / "steps" / "08_result.json").read_text(encoding="utf-8"))
            for why, count in _taken_counts(case):
                taken(case, count, why)
            if any(action.rule_id == OLDER_RULE for action in result.actions):         # older than one handled: replaced only when it holds the same values
                step = case.read_step("older")
                if step.get("same_values"):
                    finish(case, step["other_case"], "older")
                clear_todo(root, case_id, follow=True)
                continue
            version, lines = (result.version.version if result.version is not None else None), matched_lines(case)
            whole = result.status != "failed" and whole_reading(result)          # a case that failed replaces and confirms nothing
            opened_at, closed = opened[case_id][0], result.status == "closed"
            if whole and version is not None and lines:
                for other in siblings(root, case, gone):
                    if takes_over(root, case, opened_at, version, lines, closed, other):
                        finish(other.case, case_id)
                for other in siblings(root, case, gone):               # a part delivery answers what is asked about the other part
                    if (deps is None or other.opened >= opened_at or other.result.version is None or other.result.version.version != version
                            or _decision_pending(other.case) or may_have_left(other)):
                        continue
                    if answer_missing(deps, root, other.case, case_id, lines, now):
                        relist(other.case.case_id)
            others = siblings(root, case, gone)
            elsewhere = {line for one in others if one.result.status != "failed" and whole_reading(one.result) for line in matched_lines(one.case)}
            name_unconfirmed(root, case, [one.case for one in others], whole, elsewhere, settings.language)
            clear_todo(root, case_id, follow=True)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return done


def _taken_counts(case: Case) -> list[tuple[str, int]]:
    """How many rows the case took off the list and why ("same", "other" or "charge"), by its step 06_linked.json; none when it has none."""
    counts: dict[str, int] = {}
    try:
        for row in case.read_step("linked").get("withdrawn", []):
            counts[row.get("why", "same")] = counts.get(row.get("why", "same"), 0) + 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []
    return sorted(counts.items())


def _unread_answers(root: Path, other: Sibling, answered: str, running: Case | None = None) -> bool:
    """Whether the case holds a supplier's answer that nobody read: more open items "supplier answered" than cases that were opened from
    the documents of a reply to it (a confirmation in a reply is read as a case of its own, so its answer is read)."""
    open_items = sum(1 for item in other.result.review_items if item.reason == answered and not item.settled)
    read = sum(1 for one in siblings(root, other.case) if one.case.answers == other.case.case_id)
    if running is not None and running.answers == other.case.case_id and not (running.root / "steps" / "08_result.json").is_file():
        read += 1                                 # the case that is running now is read too
    return open_items > read


def newest(cases_root: Path, case: Case) -> Case:
    """The case an answer to a question of `case` is filed with: when the case was replaced (finish_replaced), the case that replaced it,
    and so on to the newest one that was not replaced; the case itself when it was not replaced or the chain cannot be followed."""
    from aid.review.close import REPLACED, _records
    seen = {case.case_id}
    try:
        while True:
            by = next((record["by"] for record in _records(case) if record.get("action") == REPLACED), None)
            if by is None or by in seen:
                return case
            seen.add(by)
            case = load_case(cases_root, by)
    except (OSError, ValueError, KeyError, TypeError):
        return case
