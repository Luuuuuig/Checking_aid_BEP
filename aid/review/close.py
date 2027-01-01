"""The close of a case on the review page: close_case carries out the buyer's decisions (aid/review/app.py records them), and undo
reverses one write. The rules are in the docstring of close_case.

A case that waits for its PO (waiting_for_po) is one the runner checks again as a new case once its PO is filed (aid/runner.py,
_recheck_waiting); finish_replaced then finishes the old case, so that it leaves the review page and a decision recorded on it is
never carried out. Only a case with a PO number of its own, the one number of the PO number pattern, waits: cases_waiting_for_po
lists those, for the hint of the review tab and the count on the settings tab. A confirmation opened without a PO number waits for
nothing, as nothing the aid can promise ends its wait, and stays with the buyer, and so does a case whose PO number was the aid's
guess (case.json's po_found_by); the runner still links a case without a number when it can, and checks a guessed case again once
the version it quotes is filed (checked_again, cases_checked_again)."""
import csv
import json
import threading
from decimal import Decimal
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from aid import linked
from aid.durable import sync
from aid.audit import AUDIT_FILE
from aid.case import Case, load_case
from aid.comparison import Flag, Uncompared
from aid.charges import AT_CLOSE, CHECK, HELD, NOT_TAKEN, charge_checks, charge_flags, pairs_of, plan
from aid.execution.by_hand import FOLDER, KINDS, link_put_back
from aid.execution.ops import WriteOp
from aid.execution.writer import LOG_FILE, WriteLog, WriteLogEntry, WriterError, undo_entry
from aid.messaging import (MESSAGES, POINT_OTHER, QUESTIONS, REAPPROVAL, SENT_FILE, TEST_MODE, Message, NotOwnAddress, SentRecord, ai_text, own_text,
                           announcement, doubtful_sends, hand_over, left_as, may_have_sent, question_ends, record_as_sent, render_ask, render_reapproval,
                           send_again, sentences, settle_unfinished, unfinished_sends)
# BUYER_RULE: the rule id of the buyer's decisions, in the write log and the disposition log
from aid.pipeline import (BUYER_RULE, DISPOSITION_COLUMNS, DISPOSITION_FILE, LOOKS, MAY_HAVE_LEFT, NOT_APPLIED_LOOK, NOT_SENT, RESULT_FILE, SENDER_ADDRESS, SENT,
                          UNADDRESSED, UNROUTED_WORDS, UNSENT, CaseResult, Deps, ReviewItem, Status, asked_by_the_run, record_dispositions,
                          supplier_address, waits_for_po)
from aid.review.effects import WRITES, confirm_kind
from aid.review.facts_data import compared_lines
from aid.review.size_facts import exact_price_text
from aid.review.app import CAPTURE_FILE, DECISIONS_FILE, _context, _decision_log, _line, _reading, _saved_result, _selected_version, marked_replaced
from aid.routing import CONFIRMED, ORDERED, findings_by_id
from aid.safe_mode import invented_findings, names_another_order
from aid.schema import DocLine, Document
from aid.tryout_mark import TRYOUT_NOT_SENT, mark_for_sending, tryout_case, tryout_writer
# Private helpers of other modules, so that the close writes what they write in the same form: the case folder's JSON, a value as a
# question shows it, and the pipeline's names of a write, its waits, its re-approval items, its digest line and the source and note
# of a disposition row; and the reading of a messages/ folder, so that the questions of a case and those still out come from one
# read of it.
from aid.case import _write_json
from aid.messaging import _wait
from aid.messaging.working_days import wait_days
from aid.pipeline import _change, _digest_line, _note, _source, _waits_for_the_buyer, _write_name
from aid.routing import _shown

CLOSE_STEP, CLOSE_NAME = 9, "close"              # steps/09_close.json: the records of the closes, the undos and a replacement
REPLACED = "replaced"                            # the action of the record of a case finished as replaced (finish_replaced)
_WRITES = WRITES                                  # what "confirm" writes (aid/review/effects.py, which the page asks as well)
_QUESTIONS = {"quantity": "quantity_unit", "unit": "quantity_unit", "line_presence": "line_missing_extra", "required_info": "missing_info"}
ONE_MESSAGE = "*"                               # the key of the one group of questions of a close, whatever the templates of its points
_ASKED_OTHERWISE = POINT_OTHER                  # the question about a price, a delivery date or an uncompared item: one plain sentence a point
_DISPOSITIONS = {"keep": "accept the PO value", "confirm": "accept the supplier's value", "ask": "ask the supplier", "unresolved": "unresolved",
                 "sent": "message found in Sent items", "resend": "send the message again"}
_ACKNOWLEDGED = "accept"                         # "confirm" or "keep" on an item without a finding
# Why the close did not send a message, besides the kinds of a mailer's own error (MailerError.kind of aid/messaging: "sign_in", "store",
# "unreachable", "refused", "no_password"), of a mailer without a route ("no_mailbox", "settings") and of the guard of the test mode
# ("test_mode", NotOwnAddress): the case's document cannot be read, so that nobody can say whether it is a try-out. The record of the
# message keeps the kind as its "cause", by which the page says what to do (aid/review/page.py); its status reads "not sent (<the words
# of the cause>)".
NO_DOCUMENT = "document"
NO_ADDRESS = "no_address"                        # the cause of a question to a supplier without an address in the settings
_NOT_SENT_WORDS = UNROUTED_WORDS | {NO_DOCUMENT: "document cannot be read"}
MAYBE_SENT = f"not sent ({MAY_HAVE_LEFT})"        # the status of a message the close did not send for the same reason
MAY_HAVE_LEFT_CAUSE = "may_have_left"            # the cause of a message the close did not send because an earlier one was announced and has no outcome
_LOCKS: dict[str, threading.Lock] = {}           # one lock for each case folder: the review page works in threads of its own
_LOCKS_LOCK = threading.Lock()


def _lock_of(case: Case) -> threading.Lock:
    """The lock of the case's folder, made at first use: two closes of one case (a double click, two tabs of the browser, a close
    pressed while the first still runs) go one after the other, so that the second finds the question of the first out."""
    with _LOCKS_LOCK:
        return _LOCKS.setdefault(str(case.root.resolve()), threading.Lock())


def close_case(case: Case, deps: Deps) -> CaseResult:
    """Carry out the buyer's decisions on a case in review and return its result, which is also written back to steps/08_result.json.
    A case that is not in review, or has no result, is refused with ValueError, and so is a case of the capture server that is
    marked as replaced by another (marked_replaced of aid/review/app.py), whose finish may still be missing. The server marks
    from another process and without a lock, so the mark is looked at twice: before the close begins, and again right before the
    result is written back; a case marked meanwhile is refused in the same way and nothing of the close is written. A mark that
    comes after that second look finds the close's result and record written after the replacement's, and the server's next
    reading of the marked case finishes it again (aid/capture_server.py, _was_replaced).

    Each review item's last decision is carried out once: a later close skips an item whose same decision (for "confirm", with the
    same article_update) an earlier close carried out, and an undecided item waits. In the order of the items:
    - "confirm" on a flag of the price, the delivery date or the quantity of one PO line, whose document value is known, writes that
      value over the PO line's (po_line_price, po_line_date, po_line_quantity, old_value the PO's value); with article_update, a price
      also over the article's (article_price, old_value None) when the routing context knows the line's item code. Any other
      "confirm" (a unit, a line, the required information, an uncompared item, an item without a finding) writes nothing: the buyer
      handles it outside the aid.
    - "keep" and "unresolved" write and send nothing.
    - "ask" is a question to the supplier with the template of the field (quantity and unit quantity_unit, a line
      line_missing_extra, anything else missing_info), one message per template, rendered as the pipeline renders a question and sent
      through deps.mailer to the address the settings give the supplier; without a mailer it is recorded as "not sent (no mailer)".
      "ask" on the item of a bounce or a silence of a question the run asked itself (asked_by_the_run of aid/pipeline.py) sends that
      question again, its template and its items, gathered with the others of its template (ruling C4 of the clean-up of Task 44).
      A question can be asked again (below). "ask" on a cart is not sent, as decide refuses it.
    - An item that asks the buyer to look in Exact, because the write of a change was made and not verified or its outcome is not
      known (the reasons LOOKS of aid/pipeline.py; the item names the entry), is decided by what he saw there. "confirm": the
      change is in Exact and stays. The entry counts as made, so nothing is written or prepared for its operation, and the rest of
      the case goes on as after any settled item. "keep": the old value must stay. The entry is undone through the writer, as
      the review tab's undo does (undo; a put-back that the writer only prepared is linked on the list "In Exact invoeren", and
      one of a status or an attachment, which is a row of no list, keeps the case in review at this close, whose record names its
      kind under "put_back_by_hand" so that the page tells the buyer to put it back in Exact himself), and
      what waited behind the change is not carried out: the items "not applied: an earlier change waits for a look in Exact"
      write nothing whatever their decision, and the close attaches nothing and sets no status. "ask" is refused on such an item
      by decide.
    A case whose document names another order (rule S02 of aid/safe_mode.py) writes nothing: "confirm" writes nothing, and nothing is attached
    and no status is set; its questions and its closing go on as for any case.
    Every write goes through deps.writer (for a case made from a try-out through its prepared writer only, aid/tryout_mark.py) with
    the rule B01, the evidence naming the item, the decision and the finding, and is logged in the write log at once. An operation
    that the write log shows made already (not failed, not prepared after the write route failed, not undone; a change made and
    not verified, or not sure, counts as made) is not made again, so that two items
    on one finding write it once and a close after a stopped one repeats nothing. A write that raises WriterError, or comes back
    waiting for the buyer (failed, prepared after the write route failed, made and not verified, or with an outcome that is not
    known), stops the close:
    nothing after it is done, and the result's error names it as the pipeline does ("WriterError: <why> (write: rule B01, ...)").
    When the PO is above the authorization and the close changed a PO line, the approver is asked to approve it again for the
    changes of this close (render_reapproval, as the pipeline's R10 does), even when the close stopped after them. A change of the
    run that asked for a look in Exact is among them once the buyer chose "confirm" on its item: the run sent no request for it,
    and "keep" sends none.

    A message that is not sent. A question or a request that the mailer cannot send is recorded "not sent (<the class of the
    error>)", as the pipeline does, with the kind of its cause ("cause": the mailer's own, MailerError.kind of aid/messaging).
    Nothing is given to a mailer that has no route (the file mailer that mailer_of gives for want of a way to send, or the
    settings file that cannot be read: "not sent (no mailbox connected)" and the like), and nothing is sent about a case whose
    document cannot be read at that moment, since nobody can say then whether it is a try-out ("not sent (document cannot be
    read)"); neither is written as a file. In the test mode the guard of the mailer keeps back a question or a request whose To or Cc
    holds an address that is not one of the owner's own (NotOwnAddress of aid/messaging): it is recorded "not sent (test mode: not
    your own address)", with the cause "test_mode" and no error text, and nothing of it is sent or written; a request to the approver
    stopped so stays pending, and keeps the case in review at each close until its addresses are own addresses or the test mode is
    off. A question goes to the address supplier_address of aid/pipeline.py gives: the supplier's in the settings, else, with
    sender_as_supplier_address, the sender the case kept (P26), its record then holding "address_from": "sender". A supplier
    without either gives "not sent (no address for the supplier)", with the cause "no_address".
    In each case nothing is recorded as asked, the case stays in review, and it gets a review item without a finding, once: "message
    not sent", or "no address for the supplier"; a later failure of the same question gives that item the reason of the latest one
    (ruling C7 of the clean-up of Task 44). Step 09 keeps which item belongs to which message (the changes of a request under
    "reapproval_pending", the template of a question under "unsent_questions"), and the next close sends the message again (a request
    with the changes it makes itself). Once it is sent, that review item is settled without a decision of its own, and so is the item
    of a question when no item asks it any more (the buyer decided the item otherwise): the saved result marks it "settled", and the
    review page and the digest leave it out. A mailer that could not confirm the hand-over (HandOverUnconfirmed) leaves the message
    recorded as sent, with "unconfirmed" true and the id it carries, and in sent.jsonl: it counts as asked, the case waits, and
    nothing is sent a second time. Nothing about a case made from a try-out is sent (aid/tryout_mark.py): a question or a request of
    such a case is recorded "not sent (try-out document: nothing is sent)" without asking the mailer; the request counts as settled,
    and a question keeps the case in review, its item on "ask" not carried out (decide refuses "ask" on such a case, so only a
    decision written before that refusal comes here).

    A question and its item. The question about an item is the latest one sent that names the item: messages/sent.jsonl keeps
    the items a close's question is about ("item_ids"), so that this is known also after a close that was cut off before its
    record was saved (ruling C2 of the clean-up of Task 44), and the result's message records name them too. It is out while it
    waits for a reply of its own and no escalation covers it, or bounced and was not shown to the buyer yet (outstanding_questions
    of aid/messaging: a reply belongs to the question it names, so the reply to one question does not answer another). While its
    question is out, the item's "ask" stands: a later close leaves it, and "ask" chosen once more on it sends nothing new, also when
    no record of a close shows that it was asked. Once the question has ended (answered, bounced and shown, or without an answer
    in time) the "ask" is over and the item is undecided again, as the page shows it (standing_decisions). A decision made after
    that is a new one, also "ask" again: the close sends the question again, as a new question with a wait of its own. Which
    decision is new is told by its line in decisions.jsonl: each close keeps the number of the last line it read
    ("decisions_read"), and the end of a question keeps the number of the last line at that moment (question_ends of
    aid/messaging: a reply's entry in the audit record, an escalation's line). An "ask" recorded before the item's question ended
    is over with it, also one written while the question was out (a tick on the row, another choice and back; ruling C1 of the
    clean-up of Task 44).

    When every review item is decided "confirm" or "keep", nothing stopped or held the close and no question is open, the case
    closes: on a confirmation with a PO number the document is attached and the status set from Besteld to Bevestigd, as R01 makes
    them (each unless it was made already). A question is open when a question of messages/sent.jsonl that this close did not send
    itself (the run's, or an earlier close's) is still out, whether or not the result's messages hold its record (ruling C2 of the
    clean-up of Task 44: a run cut off behind its question): the supplier may still answer, so the PO is not confirmed, and none
    of the operations that the answer was to allow is made. The status is review when the
    close stopped, a message could not be sent, or an item is undecided (an "ask" that is over among them) or unresolved; else
    waiting when an item is on "ask" or a question is open (escalate_pending then ends its wait as it ends any other, and puts the
    case back in review); else closed. So a case waits only while a question of it is out. When a reply or a bounce filed with the
    case cannot be read at that moment, nobody can say which questions are out: the close then does nothing, the case stays in
    review, and its record says so ("unread_reply").

    The saved result keeps its review items (and gets the items of the messages not sent), the status, the new writes and messages,
    the error and its digest line. Before it is written back the saved result is read again, after the messages were sent and once
    more at the end, and the review items and the message records that another process added since the close began are kept (a
    reply that the runner filed while the close was sending): such an item is undecided, so the case stays in review. The error is
    None when nothing stopped: a close that completes clears it, also the run's error of a failed case that was escalated to
    review, which its audit record keeps. The close is recorded in steps/09_close.json and in the "close" list of the audit record
    (decisions, the items carried out, writes, messages, status, error and the write it stopped at), and in the disposition log:
    first a row per item carried out without a write ("accept the PO value (B01)" for keep, "accept the supplier's value (B01)" for
    confirm, "accept (B01)" for either on an item without a finding, "ask the supplier (B01)", "unresolved (B01)"), then the rows of
    the new writes as record_dispositions gives them ("Exact update executed (B01)", "prepared (B01)", "write failed (B01)"). The
    rows carry the evaluation's case id of the first row of an existing disposition log (the batch writes the id of cases.csv
    there), else the folder id; their note names the folder. The close's record in step 09 says whether a question kept the case
    waiting ("question_open"), which the page names by a fixed label."""
    with _lock_of(case):                         # a second close of the case waits here, and then finds the first one's result
        if not (case.root / "steps" / RESULT_FILE).exists():
            raise ValueError(f"case {case.case_id} has no result: it was not run")
        result = _saved_result(case)
        if result.status != "review":
            raise ValueError(f"case {case.case_id} is not in review: its status is {result.status}")
        if marked_replaced(case.root):
            raise ValueError(f"case {case.case_id} is not in review: another case replaced it")
        return _Close(case, deps, result).run()


def undo(case: Case, entry_id: str, deps: Deps, again: bool = False) -> WriteLogEntry | None:
    """Reverse one entry of the case's write log: undo_entry of aid/execution/writer.py through deps.writer at the clock's time, or for
    a case made from a try-out through the prepared writer only (tryout_writer of aid/tryout_mark.py), with again for an entry undone
    already that is to be undone once more (see undo_entry). An undo made is recorded in steps/09_close.json and in the audit record;
    one that undo_entry refuses (None) records nothing, and its WriterError propagates. On a case of the capture server that is
    marked as replaced by another (marked_replaced of aid/review/app.py) nothing is undone: None, before the writer is asked."""
    if marked_replaced(case.root):
        return None
    writer = tryout_writer(deps.writer, deps.settings) if tryout_case(case) else deps.writer
    made = undo_entry(case.root, entry_id, writer, deps.clock(), again=again)
    if made is not None:
        _add_record(case, {"action": "undo", "at": deps.clock().isoformat(), "entry_id": entry_id, "undo": made.model_dump(mode="json")})
    return made


# --- a case that waits for its PO, and its finish when it is checked again ---

def waiting_for_po(case: Case, result: CaseResult | None = None) -> str | None:
    """What the case waits for when it waits for its PO ("po" or "version <n>"), else None: a case with a PO number of its own, the
    one number of the PO number pattern, that the runner checks again (checked_again). A case opened without a PO number waits for
    nothing, and nor does a case whose PO number was the aid's guess (case.json's po_found_by): it is the buyer's. `result` is the
    case's saved result when the caller has read it already (aid/review/status.py), so that it is not read again."""
    return checked_again(case, result) if case.po_number is not None and case.po_found_by is None else None


def checked_again(case: Case, result: CaseResult | None = None) -> str | None:
    """What the saved result of the case waits for when the runner checks the case again, as waits_for_po of aid/pipeline.py gives it
    ("po" or "version <n>"), else None. That is a confirmation, with or without a PO number, whose saved result waits by waits_for_po
    and on which nothing was done: no line in its write log, no message sent (messages/sent.jsonl), no decision of the buyer
    (decisions.jsonl), no record in steps/09_close.json (a close, an undo, a replacement), and no case of the capture server
    (capture.json). A case whose result or whose records cannot be read is not checked again. `result` is the saved result when the
    caller has read it already; else it is read here."""
    if not untouched(case):
        return None
    try:
        return waits_for_po(result if result is not None else _saved_result(case))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def untouched(case: Case) -> bool:
    """Whether nothing was done on the case that the runner or the buyer would lose by checking it again, or by replacing it: it is a
    confirmation with no line in its write log, no message sent (messages/sent.jsonl), no decision of the buyer (decisions.jsonl), no
    record in steps/09_close.json (a close, an undo, a replacement) and no case of the capture server (capture.json). A case whose
    records cannot be read counts as one that was touched."""
    if case.kind != "confirmation" or (case.root / CAPTURE_FILE).exists() or (case.root / MESSAGES / SENT_FILE).exists() or may_have_sent(case):
        return False
    try:
        return not (_written(case.root / LOG_FILE) or _written(case.root / DECISIONS_FILE) or _records(case))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def cases_waiting_for_po(cases_root: Path) -> list[tuple[Case, str]]:
    """Each case under cases_root that waits for its PO (waiting_for_po), with what it waits for, in the order of the folders' names."""
    return [(case, waits) for case, waits in cases_checked_again(cases_root) if case.po_number is not None and case.po_found_by is None]


def cases_checked_again(cases_root: Path) -> list[tuple[Case, str]]:
    """Each case under cases_root that the runner checks again (checked_again), with what its result waits for, in the order of the
    folders' names. A folder whose name starts with a dot, or whose case.json cannot be read, is passed over."""
    root, found = Path(cases_root), []
    for path in sorted(root.iterdir()) if root.is_dir() else []:
        if path.name.startswith(".") or not (path / "steps" / RESULT_FILE).is_file():
            continue
        try:
            case = load_case(root, path.name)
        except (OSError, ValueError):
            continue
        if (waits := checked_again(case)) is not None:
            found.append((case, waits))
    return found


def replaced(case: Case) -> bool:
    """Whether the case was finished as replaced: its steps/09_close.json holds the record of a replacement (finish_replaced). A file
    of records that cannot be read counts as none."""
    try:
        return any(isinstance(record, dict) and record.get("action") == REPLACED for record in _records(case))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def finish_replaced(case: Case, by: str, now: datetime, language: str) -> None:
    """Finish a case that the runner checked again as the new case `by`: its saved result gets the status closed, no supplier and the
    digest line to match, in `language`, and keeps everything else; then the record {"action": "replaced", "at": now, "by": the new case
    id} is added to steps/09_close.json and to the audit record. So the review page no longer offers it, close_case refuses it (it is
    not in review) and a decision recorded on it is never carried out, and it counts toward no supplier's first cases (_closed_cases of
    aid/pipeline.py counts the closed cases of a supplier). The result is written first: when the record then cannot be added, the
    case is closed all the same. The runner takes the case out of the digest's list before it calls this (aid/runner.py)."""
    result = _saved_result(case)
    case.write_step(8, "result", result.model_copy(update={
        "status": "closed", "supplier": None,
        "digest_line": _digest_line(case.po_number, None, "closed", result.write_entries, language, case.kind)}))
    _add_record(case, {"action": REPLACED, "at": now.isoformat(), "by": by})


def _written(path: Path) -> bool:
    """Whether the file holds anything but white space."""
    return path.is_file() and bool(path.read_bytes().strip())


class _Waiting(Exception):
    """A write that came back waiting for the buyer; its text is why."""


class _Close:
    """One close of a case (see close_case). It keeps what it did, so that a close that stops is saved with it."""

    def __init__(self, case: Case, deps: Deps, result: CaseResult, rule: str = BUYER_RULE):
        self.case, self.deps, self.settings, self.result = case, deps, deps.settings, result
        self.rule = rule                          # the rule of the writes: the buyer's, or R01 for a case answered by another document
        self.writer = tryout_writer(deps.writer, deps.settings) if tryout_case(case) else deps.writer      # a try-out writes prepared only
        self.ctx = _context(case, result)
        self.decisions, self.lines, self.read = _decision_log(case)      # the last decisions, their line numbers, the last line read
        records = _records(case)
        self.done = {}                            # item -> the decision an earlier close carried out last
        self.asked = _asked_before(records)       # item -> the "ask" an earlier close dealt with last (_asked_before)
        self.pending: dict | None = None          # the request for re-approval not sent yet: its ops, findings, items and review item
        self.unsent: dict[str, str] = {}          # template -> the review item of a question of it that could not be sent yet
        self.settled: set[str] = set()            # the review items of messages sent since
        for record in records:
            if record["action"] == "close":
                self.done |= record["carried_out"]
                self.pending = record.get("reapproval_pending")
                self.unsent = dict(record.get("unsent_questions", {}))
                self.settled |= set(record.get("settled", []))
        self.settled_before = set(self.settled)
        self.new_items: list[ReviewItem] = []     # the review items of the messages not sent, added by this close
        self.added_items: list[ReviewItem] = []   # the review items another process added to the saved result since the close began
        self.added_messages: list[dict] = []      # the message records another process added since
        self.log = WriteLog(case.root)
        logged = self.log.entries()
        self.made = _made(logged)
        undone = {entry.undo_of for entry in logged if entry.undo_of is not None and entry.status != "failed"}
        # the entries that ask for a look in Exact and are not undone, by their id, and whether the buyer keeps the old value of one
        self.looks = {entry.entry_id: entry for entry in logged if entry.entry_id not in undone and _waits_for_the_buyer(entry) in LOOKS}
        self.kept = any(item.reason in LOOKS and self.decisions.get(item.item_id, {}).get("decision") == "keep" for item in result.review_items)
        self.by_id = findings_by_id(result.findings) if result.findings is not None else {}
        self.flags = {flag.flag_id: flag for flag in result.findings.flags} if result.findings is not None else {}
        version = _selected_version(case, result)
        self.po_lines: dict[str, DocLine] = {line.line_id: line for line in version.document.lines} if version is not None else {}
        self.causes: dict[str, str | None] = {}          # each extra line whose words say it is a charge -> why it is in doubt (None: it is not)
        self.charges = self.standard_charges(version)    # the extra lines that are standard charges (aid/charges.py): flag id -> (description, amount)
        self.verdicts = self.against_the_list()          # and what each is, given the changes of the list it meets: flag id -> charges.Met
        self.reopened = False                            # an item settled for the close could not be taken and is the buyer's point again
        self.po_currency = version.document.currency.value if version is not None else None
        reading = _reading(case)
        self.doc_lines: dict[str, DocLine] = {line.line_id: line for line in reading.lines} if reading is not None else {}
        self.compared = compared_lines(case, self.doc_lines)      # the lines the comparison used, for the exact price
        self.entries: list[WriteLogEntry] = []
        self.messages: list[dict] = []            # as the result keeps them
        self.recorded: list[dict] = []            # as the records keep them, with the error of a message not sent
        self.carried: dict[str, dict] = {}        # item -> its decision, carried out by this close
        self.rows: dict[str, dict] = {}           # item -> its row in the disposition log
        self.asks: dict[str, list[tuple[ReviewItem, Flag | Uncompared]]] = {}
        self.templates: dict[str, str] = {}       # the key of a group of questions -> the template of its message (the first asked)
        self.changes: list[tuple[WriteOp, dict]] = []     # the value writes made, with their evidence, for the re-approval
        self.error: str | None = None
        self.stop: dict | None = None
        self.by_hand: list[str] = []              # the kinds of the changes this close could not put back on a list ("keep" on a look)
        self.writing: WriteOp | None = None
        self.held = False                         # a message not sent, or a question that cannot be asked, keeps the case in review
        self.unread = False                       # a reply filed with the case cannot be read now: the close does nothing
        self.mark: bool | None = None             # the try-out mark of the document, judged when the first message is sent
        self.judged = False
        self.sent: list[SentRecord] = []         # the questions of the case (messages/sent.jsonl), in the order sent
        self.out: set[str] = set()                # the message ids of those that are still out
        self.ends: dict[str, int] = {}            # question -> the last line of decisions.jsonl when it ended (question_ends)
        self.open_question: str | None = None     # the message id of the latest question still out that this close did not send
        self.covered: list[tuple] = []            # the "ask" on points whose question another message asks already: (item, finding, decision)
        self.already_asked: list[str] = []        # the items of those for which nothing new was sent
        self.told: set[str] = set()               # the message ids this close learned to have left (settle_doubts)
        self.look()
        self.evaluation_id = _evaluation_id(case)    # the case id of the disposition log's first row, else None

    def against_the_list(self) -> dict:
        """plan of aid/charges.py for the standard charges of the case, those without a point of their own first, then those the buyer decided
        already, so that a row the case wrote earlier is taken by the line it was written for."""
        if not self.charges:
            return {}
        items = {item.finding_id: item for item in self.result.review_items if item.finding_id is not None}
        rank = lambda flag_id: 0 if flag_id not in items else 1 if items[flag_id].item_id in self.done else 2      # noqa: E731
        root = Path(self.settings.cases_root)
        return plan({flag_id: self.charges[flag_id] for flag_id in sorted(self.charges, key=rank)}, root / FOLDER, self.ctx.po_number,
                    self.case.case_id, pairs_of(root, self.case.case_id) or set(), self.settings.standard_charge_words, tryout_case(self.case),
                    linked.superseded(root, self.case, self.settings, self.result.version.version if self.result.version else None))

    def standard_charges(self, version) -> dict[str, tuple[str, str]]:
        """The extra lines of the case that are standard charges whatever their amount (charge_flags), with the setting standard_charges on, for a
        confirmation that is no try-out; none when the records cannot be read."""
        if self.case.kind != "confirmation" or not self.settings.standard_charges or self.result.findings is None or version is None:
            return {}
        try:
            document = Document.model_validate(self.case.read_step("read_document"))
            lines = {line.line_id: line for line in document.lines}
            self.causes = charge_checks(self.result.findings, lines, self.po_lines, self.settings, document.currency.value,
                                        version.document.currency.value)
            return charge_flags(self.result.findings, lines, self.po_lines, self.settings, document.currency.value, version.document.currency.value)
        except (OSError, ValueError, KeyError, TypeError):
            return {}

    def new_line(self, flag_id: str | None) -> tuple[str, str, str | None] | None:
        """The new line that taking over a standard charge adds: (its description, its amount, the number of its row when it is no first of its
        words on the order); None for a flag that is no standard charge, and for one with nothing to add: 0,00, held by the list already, or a
        list that cannot be read."""
        if flag_id not in self.charges:
            return None
        description, amount = self.charges[flag_id]
        met = self.verdicts[flag_id]
        return None if Decimal(amount) <= 0 or met.verdict in ("settled", "unknown") else (description, amount, met.line_id)

    def takes(self, flag_id: str | None) -> bool:
        """Whether the close takes a standard charge over without the buyer's decision on its item: the charge is new or held by the list already,
        no doubt about it (charge_checks) and no second charge for him to tell from the first (plan of aid/charges.py)."""
        return flag_id in self.charges and self.causes.get(flag_id) is None and self.verdicts[flag_id].verdict in ("new", "settled")

    def reopen_charges(self) -> None:
        """A charge that the run settled for the close and that cannot be taken now (another case added a line of its kind, the list cannot be
        read, the setting was switched off) is a point for the buyer again, with its choices: it is no longer settled and says why."""
        def reopened(item: ReviewItem) -> ReviewItem:
            if (not item.settled or not item.reason.startswith(AT_CLOSE) or item.item_id in self.settled or item.item_id in self.decisions
                    or self.takes(item.finding_id)):
                return item
            met, cause = self.verdicts.get(item.finding_id), self.causes.get(item.finding_id)
            if cause is not None:
                reason = f"{CHECK}: {cause}"
            elif met is not None and met.verdict == "held":
                reason = f"{HELD}: {met.change.new_value} | {met.change.description} | {met.other}"
            else:
                reason = f"{CHECK}: list" if met is not None else NOT_TAKEN
            self.reopened = True
            return item.model_copy(update={"settled": False, "reason": reason})
        self.result = self.result.model_copy(update={"review_items": [reopened(item) for item in self.result.review_items]})

    def run(self) -> CaseResult:
        try:
            if not self.unread:
                self.reopen_charges()
                self.doubt()
                self.settle_doubts()
                self.guarded(self.carry_out)
                self.reapproval()
                if self.error is None:
                    self.questions()
                    self.refresh()                # a reply filed while a message was sent: its item and its answer count
                    if self.closes():
                        self.guarded(self.closing_operations)
        except Exception as fault:                # a fault the close does not expect: what was done is saved, then it is raised
            self.error = self.error or f"{type(fault).__name__}: {fault}"
            try:
                self.save()
            except Exception as failure:
                raise failure from fault
            raise
        return self.save()

    def look(self) -> None:
        """Read the questions of the case and which of them are still out, from messages/sent.jsonl and what is filed with them
        (_questions), and when each that ended did. A reply or a bounce filed with the case that cannot be read at this moment
        leaves that unknown: the close then does nothing (unread), since it can neither confirm the order nor say that a question
        is open. The question that is open is the latest one out that this close did not send itself."""
        try:
            self.sent, self.out, self.ends = _questions(self.case, wait_days(self.settings))
        except OSError:
            self.out, self.unread, self.held = set(), True, True
        own = {message.get("message_id") for message in self.messages}
        self.open_question = next((question.message_id for question in reversed(self.sent)
                                   if question.message_id in self.out and question.message_id not in own), None)

    def refresh(self) -> None:
        """Read the saved result again and take what another process added to it since the close began: the review items (a reply
        that the runner filed while the close was sending, say) and the message records. The items this close added itself are
        numbered after them. Then the questions that are out are read again (look)."""
        try:
            saved = _saved_result(self.case)
        except (OSError, ValueError):             # not readable at this moment: the close goes on with what it read at its start
            saved = None
        if saved is not None:
            self.added_items = saved.review_items[len(self.result.review_items):]
            self.added_messages = saved.messages[len(self.result.messages):]
            first = len(self.result.review_items) + len(self.added_items) + 1
            renamed = {item.item_id: f"RI{first + number}" for number, item in enumerate(self.new_items)}
            if any(old != new for old, new in renamed.items()):
                self.new_items = [item.model_copy(update={"item_id": renamed[item.item_id]}) for item in self.new_items]
                self.unsent = {template: renamed.get(item_id, item_id) for template, item_id in self.unsent.items()}
                if self.pending is not None:
                    self.pending = self.pending | {"review_item": renamed.get(self.pending["review_item"], self.pending["review_item"])}
        if not self.unread:
            self.look()

    def guarded(self, step: Callable[[], None]) -> None:
        """Run a step; a write that raises WriterError or waits for the buyer stops the close."""
        try:
            step()
        except (WriterError, _Waiting) as stopped:
            waiting = isinstance(stopped, _Waiting)
            self.error = f"{'' if waiting else type(stopped).__name__ + ': '}{stopped} (write: {_write_name(BUYER_RULE, self.writing)})"
            self.stop = {"write": self.writing.model_dump(mode="json"), "message": str(stopped), "waiting": waiting}

    def carry_out(self) -> None:
        """The decided items in their order: their writes, their rows, and their questions gathered by template."""
        for item in self.result.review_items:
            if item.announced:                    # a message that may have left: settle_doubts carried the choice out
                continue
            decision = self.decisions.get(item.item_id)
            if decision is None and item.settled and self.takes(item.finding_id):     # no point of its own: taken over with the close
                decision = {"decision": "confirm", "article_update": False}
            if decision is None:
                continue
            finding = self.by_id.get(item.finding_id) if item.finding_id is not None else None
            if decision["decision"] == "ask":
                self.gather(item, finding, decision)
                continue
            if _same(self.done.get(item.item_id), decision):
                continue
            look = self.looks.get(item.entry_id) if item.reason in LOOKS else None      # the entry the buyer looked at in Exact
            if look is not None and decision["decision"] == "keep":
                self.put_back(look)
            behind = self.kept and item.reason.startswith(NOT_APPLIED_LOOK)           # it waited behind a change that is put back
            ops = self.ops(finding, decision) if decision["decision"] == "confirm" and not behind else []
            evidence = {"item_id": item.item_id, "decision": decision["decision"], "article_update": decision["article_update"],
                        "finding_ids": [item.finding_id] if item.finding_id else [],
                        "findings": [finding.model_dump(mode="json")] if finding is not None else []}
            written = [self.write(op, evidence) for op in ops]
            if look is not None and decision["decision"] == "confirm" and (look.op.kind in _WRITES.values() or look.op.kind == "article_price"):
                self.changes.append((look.op, evidence))                             # it stays: the approver is asked for it now
            if not any(written):                  # nothing to write, or every write made already (a second item on one finding)
                self.rows[item.item_id] = self.row(item, finding, decision["decision"])
            self.carried[item.item_id] = decision

    def gather(self, item: ReviewItem, finding: Flag | Uncompared | None, decision: dict) -> None:
        """The "ask" decision on an item: its question joins the questions gathered by template, unless an earlier close asked
        already (the choice stands while its question is out, and is over after), or the item cannot be asked."""
        if self.dealt_with(item.item_id):
            return
        asked = self.question_of(item, finding)
        if asked is None or self.case.kind == "cart":
            self.held = True                  # decide() refuses these; a hand-made line cannot be carried out either
        elif self.covered_only(item.item_id):
            self.covered.append((item, finding, decision))          # in a message only when one goes anyway (include_covered)
        elif self.own_question(item.item_id) in self.out:
            self.carried[item.item_id] = decision     # chosen once more while the question about the item is out: nothing new to ask
        else:
            self.add_ask(item, finding)

    def add_ask(self, item: ReviewItem, finding: Flag | Uncompared | None) -> None:
        """Put the question about the item with those gathered for its message."""
        template, question_items, finding_ids = self.question_of(item, finding)
        key = ONE_MESSAGE if self.settings.plain_messages else template      # one message for every kind of point, but for the form of before
        self.templates.setdefault(key, template)
        self.asks.setdefault(key, []).append((item, finding, question_items, finding_ids))

    @staticmethod
    def merged(asked: list) -> tuple[list[dict], list[str]]:
        """The items of the questions gathered for one template, each once, and the finding ids they cover."""
        items = list({json.dumps(item, sort_keys=True): item for _, _, question_items, _ in asked for item in question_items}.values())
        return items, list(dict.fromkeys(finding_id for *_, ids in asked for finding_id in ids))

    def question_of(self, item: ReviewItem, finding: Flag | Uncompared | None) -> tuple[str, list[dict], list[str]] | None:
        """What "ask" on the item asks: the template, the items and the finding ids of its question. For an item with a finding, the
        question about that finding; for the item of a bounce or a silence of a question the run asked itself, that question again
        (asked_by_the_run); None for any other item, about which nothing can be asked, a line that stands nowhere on the confirmation included."""
        if item.finding_id in invented_findings(self.case.root):
            return None
        if finding is not None:
            template = _ASKED_OTHERWISE if isinstance(finding, Uncompared) else _QUESTIONS.get(finding.field, _ASKED_OTHERWISE)
            return template, [self.question_item(finding, template)], [item.finding_id]
        record = asked_by_the_run(self.result, item)
        return (record["template"], list(record["items"]), list(record["finding_ids"])) if record is not None else None

    def question_item(self, finding: Flag | Uncompared, template: str) -> dict:
        """The item of the question about the finding: a question is made of every finding. But for the three tables of before it holds the
        facts that the sentence of the point needs (sentences.facts); where they give no clearer
        sentence (a reason no sentence says, a value that is not there), the item is of the kind "unclear", whose fixed sentence asks
        the supplier to confirm it, so that no row of dashes is sent and "Vragen" never ends in nothing."""
        item = _question_item(finding)
        if template != POINT_OTHER and not self.settings.plain_messages:
            return item
        if sentences.askable(finding):
            try:
                document = self.reading()
                item |= sentences.facts(finding, self.po_lines, self.compared, self.po_currency, document.currency.value)
            except Exception:                      # facts are a help: the sentence is then made from the routing's strings
                pass
            if sentences.sentence(item, "nl") is not None:
                return item
        return item | {"kind": "unclear"}

    def quoted_prices(self) -> dict[str, str]:
        """For the request to the approver: by line id the price the confirmation prints where it is not the price written
        (sentences.quoted_prices); nothing when it cannot be told."""
        try:
            return sentences.quoted_prices(self.by_id.values(), self.po_lines, self.compared, self.po_currency, self.reading().currency.value,
                                           self.settings.language)
        except Exception:                          # a help for the reader of the request only
            return {}

    def reading(self) -> Document:
        """The supplier's document as step 02 holds it."""
        return Document.model_validate(self.case.read_step("read_document"))

    def dealt_with(self, item_id: str) -> bool:
        """Whether the item's last decision is an "ask" that an earlier close dealt with, or that is over with the item's
        question (_dealt_with)."""
        own = self.own_question(item_id)
        ended = self.ends.get(own) if own is not None and own not in self.out else None
        return _dealt_with(self.decisions.get(item_id), self.lines.get(item_id), self.asked.get(item_id), ended)

    def own_question(self, item_id: str) -> str | None:
        """The message id of the latest question sent about the item, by sent.jsonl and by the message records of the result, of
        the closes and of this close (_own_question)."""
        messages = [*self.result.messages, *self.added_messages, *self.messages]
        return _own_question(self.sent, messages, item_id, _covered(self.result, messages))

    def covered_only(self, item_id: str) -> bool:
        """Whether no question was sent about the item itself and one that is out asks the same thing about its line."""
        messages = [*self.result.messages, *self.added_messages, *self.messages]
        return _own_question(self.sent, messages, item_id) is None and _covered(self.result, messages).get(item_id) in self.out

    def ops(self, finding: Flag | Uncompared | None, decision: dict) -> list[WriteOp]:
        """What "confirm" writes (see close_case)."""
        if names_another_order(self.result.actions):                             # the safe mode: nothing of another order's document
            return []
        if isinstance(finding, Flag) and finding.flag_id in self.charges:        # an extra line that is a standard charge: add the line
            added = self.new_line(finding.flag_id)
            if added is None:
                return []
            description, amount, row = added
            return [self.op("po_line_add", new_value=amount, description=description, quantity="1", **({"line_id": row} if row else {}))]
        kind = confirm_kind(finding)
        if kind is None:
            return []
        [line_id], new = finding.po_line_ids, finding.doc_value.value
        if kind == "po_line_price" and len(finding.doc_line_ids) == 1:           # the price the document states, when the comparison rounded it
            new = exact_price_text(finding, self.po_lines.get(line_id), self.compared.get(finding.doc_line_ids[0])) or new
        ops = [self.op(kind, line_id=line_id, old_value=finding.po_value.value if finding.po_value else None, new_value=new)]
        if kind == "po_line_price" and decision["article_update"] and (code := self.ctx.po_item_code.get(line_id)):
            ops.append(self.op("article_price", article_code=code, new_value=new))
        return ops

    def op(self, kind: str, **fields) -> WriteOp:
        return WriteOp(kind=kind, po_number=self.ctx.po_number, version=self.ctx.version, **fields)

    def put_back(self, entry: WriteLogEntry) -> None:
        """"keep" on the item of a change that asked for a look in Exact: undo the entry through the writer, as the review tab's
        undo does (undo), and link a put-back that the writer only prepared on the list "In Exact invoeren". A put-back that was
        only prepared for a status or a file is a row of no list: the buyer puts it back in Exact himself, so the close notes
        its kind (by_hand, which the page says with the sentence of the tab's undo) and the case stays in review this once. An
        entry undone already is left as it is; an undo that wrote nothing, or raises WriterError, stops the close."""
        self.writing = entry.op
        made = undo(self.case, entry.entry_id, self.deps)
        if made is not None and made.status == "failed":
            raise _Waiting(_waits_for_the_buyer(made))
        if made is not None and made.status == "prepared" and made.op.kind in KINDS:
            link_put_back(Path(self.settings.cases_root) / FOLDER, made.entry_id, entry.entry_id, self.deps.clock())
        elif made is not None and made.status == "prepared":
            self.by_hand.append(entry.op.kind)
            self.held = True

    def write(self, op: WriteOp, evidence: dict) -> bool:
        """Make the operation through the writer and log it, unless it was made already (False); a write that does not go through
        stops the close."""
        if _target(op) in self.made:
            return False
        self.writing = op
        entry = self.writer.apply(op, self.case.case_id, self.rule, evidence, self.deps.clock())
        self.entries.append(entry)                # kept before the log is written, so that no change is without a record
        self.log.append(entry)
        if (reason := _waits_for_the_buyer(entry)) is not None:
            raise _Waiting(reason)
        self.made.add(_target(op))
        if op.kind in _WRITES.values() or op.kind in ("article_price", "po_line_add"):
            self.changes.append((op, evidence))
        return True

    def row(self, item: ReviewItem, finding: Flag | Uncompared | None, decision: str) -> dict:
        """The disposition row of an item carried out without a write."""
        words = _ACKNOWLEDGED if item.finding_id is None and decision in ("confirm", "keep") else _DISPOSITIONS[decision]
        finding_ids = [item.finding_id] if item.finding_id else []
        return {"case_id": self.evaluation_id or self.result.case_id, "version_selected": self.result.version.version if self.result.version else None,
                "line_id": _line(finding) if finding is not None else "", "field": item.field or "", "decision": f"{words} ({BUYER_RULE})",
                "source": _source(self.flags, finding_ids, BUYER_RULE),
                "note": f"{_note(self.result.case_id, BUYER_RULE, finding_ids)}; item {item.item_id}"}

    def reapproval(self) -> None:
        """The request to approve the PO again for the changes of this close, with those of a request an earlier close could not
        send (see close_case)."""
        earlier = self.pending
        if not self.ctx.po_above_authorization or (earlier is None and not any(op.kind in (*_WRITES.values(), "po_line_add") for op, _ in self.changes)):
            return
        ops = [WriteOp.model_validate(op) for op in (earlier["ops"] if earlier else [])] + [op for op, _ in self.changes]
        finding_ids = list(dict.fromkeys([*(earlier["finding_ids"] if earlier else []),
                                          *(f for _, evidence in self.changes for f in evidence["finding_ids"])]))
        item_ids = list(dict.fromkeys([*(earlier["item_ids"] if earlier else []), *(evidence["item_id"] for _, evidence in self.changes)]))
        status = self.send(REAPPROVAL, [_change(op) for op in ops], finding_ids, item_ids, made=ops)
        if status == MAYBE_SENT:                  # the request may have left: it is not sent again, and the buyer looks in Sent items
            self.pending = None
            self.doubt_item()
            return
        if status in (SENT, NOT_SENT, TRYOUT_NOT_SENT):
            self.pending = None
            if earlier is not None:
                self.settled.add(earlier["review_item"])
            return
        self.pending = {"ops": [op.model_dump(mode="json") for op in ops], "finding_ids": finding_ids, "item_ids": item_ids,
                        "review_item": earlier["review_item"] if earlier else self.add_item(UNSENT)}

    def doubt(self) -> None:
        """A message of the case that was announced and has no outcome may have left: the buyer gets an item of its own for each,
        linked to its announcement, the announcement gets the outcome "unknown", and this close keeps the case in review."""
        if not unfinished_sends(self.case):
            return
        settle_unfinished(self.case, self.deps.clock())
        known = {item.announced for item in self.items()}
        for token in doubtful_sends(self.case):
            if token not in known:
                self.add_item(MAY_HAVE_LEFT, token)
        self.held = True

    def doubt_item(self) -> None:
        """The item of a message not sent because an earlier one may have left, for one from before that keeps no message."""
        if not any(item.announced for item in self.items() if item.item_id not in self.settled and not item.settled):
            self.add_item(MAY_HAVE_LEFT)

    def settle_doubts(self) -> None:
        """Carry out the buyer's choice on each message that may have left: "sent", it is in Sent items, records it as sent; "resend",
        it is not there, sends it once more. Neither confirms anything: a question so recorded or sent keeps the case open while it is
        out. An item whose message was recorded or sent again already is settled."""
        chosen = [(item, self.decisions[item.item_id]) for item in self.result.review_items
                  if item.announced and not item.settled and self.decisions.get(item.item_id, {}).get("decision") in ("sent", "resend")]
        for item, decision in chosen:
            left, line = left_as(self.case, item.announced), announcement(self.case, item.announced)
            if left is None and item.announced in doubtful_sends(self.case):
                left = (record_as_sent(self.case, item.announced, self.deps.clock()) if decision["decision"] == "sent"
                        else self.resend(item.announced, line))
                if left is None:                  # it could not be sent: the point stays open for a next close
                    continue
            if left is not None and line is not None:
                self.note_left(line, left)
            self.settled.add(item.item_id)
            self.carried[item.item_id] = decision
            self.rows[item.item_id] = self.row(item, None, decision["decision"])
        if chosen:
            self.look()

    def resend(self, token: str, line: dict) -> SentRecord | None:
        """Send the doubtful message of this token once more, as send() sends; None, with the case held and the reason recorded, when
        it cannot go."""
        template, items, item_ids = line["template"], line["items"], line.get("extra", {}).get("item_ids", [])
        finding_ids = self.findings_of(item_ids)
        if not self.judged:
            self.mark, self.judged = mark_for_sending(self.case), True
        mailer = self.deps.mailer
        route = mailer.current() if hasattr(mailer, "current") else mailer
        if self.mark or route is None:            # about a try-out nothing is sent, and without a mailer nothing can be
            self.held = True
            self.record(template, items, finding_ids, item_ids, TRYOUT_NOT_SENT if self.mark else NOT_SENT)
            return None
        if (cause := NO_DOCUMENT if self.mark is None else getattr(route, "unrouted", None)) is not None:
            self.unsent_for(template, items, finding_ids, item_ids, cause)
            return None
        try:
            return send_again(self.case, route, token, self.deps.clock()).record
        except NotOwnAddress:
            self.unsent_for(template, items, finding_ids, item_ids, TEST_MODE)
        except Exception as error:
            self.held = True
            self.record(template, items, finding_ids, item_ids, f"not sent ({type(error).__name__})",
                        error=f"{type(error).__name__}: {error}", cause=getattr(error, "kind", "refused"))
        return None

    def findings_of(self, item_ids: list[str]) -> list[str]:
        return list(dict.fromkeys(item.finding_id for item in self.items() if item.item_id in item_ids and item.finding_id))

    def note_left(self, line: dict, left: SentRecord) -> None:
        """Keep a question or a request that is now known to have left in the message records of the result, and hold the case open
        while the question is out."""
        template, item_ids = line["template"], line.get("extra", {}).get("item_ids", [])
        if template != REAPPROVAL and template not in QUESTIONS:
            return
        self.told.add(left.message_id)
        if any(message.get("message_id") == left.message_id for message in [*self.result.messages, *self.added_messages]):
            return
        self.record(template, line["items"], self.findings_of(item_ids), item_ids, SENT, message_id=left.message_id, to=left.to,
                    subject=left.subject, sent_at=left.sent_at, refused_cc=left.refused_cc,
                    **({"unconfirmed": True} if left.unconfirmed else {}), **({"changed_by_buyer": True} if left.changed_by_buyer else {}))
        kept, message = own_text.read(self.case), line.get("message", {})
        if left.changed_by_buyer and kept is not None and (kept["subject"], kept["body"]) == (message.get("subject"), message.get("body")):
            own_text.finish(self.case, left.message_id, True)          # the text that left: a later question starts from its own

    def waits_for_told(self) -> bool:
        """Whether a question that this close recorded or sent again from a doubtful message is still out."""
        return bool(self.told & self.out)

    def add_item(self, reason: str, announced: str | None = None) -> str:
        """Add the review item of a message that was not sent, without a finding, and return its id."""
        item_id = f"RI{len(self.items()) + 1}"
        self.new_items.append(ReviewItem(item_id=item_id, finding_id=None, reason=reason, field=None, po_value=None, doc_value=None,
                                         announced=announced))
        return item_id

    def questions(self) -> None:
        """The questions gathered, one message per template, its items each once; the items of a question sent, or recorded without
        a mailer, are carried out. A question that could not be sent leaves the review item of the run for it, once, with the
        reason of the latest failure ("message not sent", or "no address for the supplier"); when a later close sends a question of
        that template, or no item asks one any more (the buyer decided the item otherwise), the item is settled."""
        self.include_covered()
        for template in [template for template in self.unsent if template not in self.asks]:
            self.settled.add(self.unsent.pop(template))
        for key, asked in self.asks.items():
            template = self.templates.get(key, key)
            items, finding_ids = self.merged(asked)
            status = self.send(template, items, finding_ids, [item.item_id for item, *_ in asked])
            if status in (SENT, NOT_SENT):
                for item, finding, *_ in asked:
                    self.carried[item.item_id] = self.decisions[item.item_id]
                    self.rows[item.item_id] = self.row(item, finding, "ask")
                if key in self.unsent:
                    self.settled.add(self.unsent.pop(key))
            elif status == MAYBE_SENT:            # the question may have left: not asked again by itself, the buyer decides the items anew
                for item, *_ in asked:
                    self.carried[item.item_id] = self.decisions[item.item_id]
                self.doubt_item()
            elif status != TRYOUT_NOT_SENT:
                reason = UNADDRESSED if status == f"not sent ({UNADDRESSED})" else UNSENT
                if key in self.unsent:
                    self.relabel(self.unsent[key], reason)
                else:
                    self.unsent[key] = self.add_item(reason)

    def include_covered(self) -> None:
        """The points whose question is out already in another message: when this close sends a message for another point anyway, their
        question stands in it once more; else nothing is sent, the choice is kept and the case waits for the answer."""
        covered, self.covered = self.covered, []
        for item, finding, decision in covered:
            if self.asks:
                self.add_ask(item, finding)
            else:
                self.carried[item.item_id] = decision
                self.rows[item.item_id] = self.row(item, finding, "ask")
                self.already_asked.append(item.item_id)

    def relabel(self, item_id: str, reason: str) -> None:
        """Give the review item of a question not sent the reason of its latest failure."""
        def relabelled(items: list[ReviewItem]) -> list[ReviewItem]:
            return [item.model_copy(update={"reason": reason}) if item.item_id == item_id else item for item in items]
        self.result = self.result.model_copy(update={"review_items": relabelled(self.result.review_items)})
        self.added_items, self.new_items = relabelled(self.added_items), relabelled(self.new_items)

    def send(self, template: str, items: list[dict], finding_ids: list[str], item_ids: list[str], made: list[WriteOp] | None = None) -> str:
        """Send a message through the mailer and record it, as the pipeline does: a question to the supplier, or with the changes
        made the request to the approver. Returns its status; one that is not sent holds the case in review. Nothing is sent, and
        nothing written as a file, about a case made from a try-out, about a case whose document cannot be read at this moment
        (mark_for_sending of aid/tryout_mark.py: nobody can say then whether it is a try-out), or through a mailer that has no
        route (its `unrouted`: a file mailer given for want of a way to send, or the settings file that cannot be read). A mailer
        that could not confirm the hand-over (HandOverUnconfirmed) leaves the message recorded as sent, marked "unconfirmed"."""
        if not self.judged:
            self.mark, self.judged = mark_for_sending(self.case), True
        if self.mark:                             # nothing about a case made from a try-out is sent (aid/tryout_mark.py)
            if made is None:
                self.held = True
            return self.record(template, items, finding_ids, item_ids, TRYOUT_NOT_SENT)
        asked = set(item_ids)                     # an earlier message may have left: nothing is sent, and nothing twice about an item
        if unfinished_sends(self.case) or (made is None and any(asked & set(line.get("extra", {}).get("item_ids", []))
                                                               for line in doubtful_sends(self.case).values())):
            self.doubt()
            self.held = True
            return self.record(template, items, finding_ids, item_ids, MAYBE_SENT, cause=MAY_HAVE_LEFT_CAUSE)
        if self.deps.mailer is None:
            return self.record(template, items, finding_ids, item_ids, NOT_SENT)
        mailer = self.deps.mailer
        route = mailer.current() if hasattr(mailer, "current") else mailer     # the mailer of send_via "auto" judges once per message
        if (cause := NO_DOCUMENT if self.mark is None else getattr(route, "unrouted", None)) is not None:
            return self.unsent_for(template, items, finding_ids, item_ids, cause)
        address, from_sender = supplier_address(self.settings, self.ctx.supplier, self.case) if made is None else (None, False)
        ai, own = None, None                      # ai_messages: which text goes and why (ai_text.for_close), None while the setting is off; the buyer's text
        if made is not None:
            message = render_reapproval(made, self.ctx, self.settings, self.po_lines, self.po_currency,
                                        self.quoted_prices()).model_copy(update={"case_id": self.case.case_id})
        elif address is not None:
            lined = [self.with_po_line(item) for item in items]
            standard = render_ask(template, lined, self.case, self.ctx, self.settings, address)
            message, ai = ai_text.for_close(self.case, standard, lined, self.ctx.po_number, self.ctx.supplier,
                                            self.settings)     # ai_messages: what was shown
            own = own_text.chosen(self.case, standard, message)          # the text that the buyer wrote himself goes before both
            message = own.message
            if own.state == "own" and ai is not None:
                ai = {"source": "fixed", "why": "the buyer wrote the text himself"}
        else:
            self.held = True
            return self.record(template, items, finding_ids, item_ids, f"not sent ({UNADDRESSED})", cause=NO_ADDRESS)
        changed = {"changed_by_buyer": True} if own is not None and own.state == "own" else {}
        whence = (({"address_from": SENDER_ADDRESS} if from_sender else {}) | ({"ai_text": ai} if ai is not None else {})   # the sender's address
                  | changed)     # (P26), the text of the AI service and the text of the buyer, said so
        try:                     # through the route judged: a second look might give the file mailer of no route
            sent = hand_over(self.case, route, message, items, self.deps.clock(),
                             **({} if made is not None else {"item_ids": item_ids} | changed)).record
        except NotOwnAddress:                     # the test mode: an address of the message is none of the owner's own
            return self.unsent_for(template, items, finding_ids, item_ids, TEST_MODE, **whence)
        except Exception as error:                # whatever stops the mailer: not sent, the case stays in review, the next close sends it
            self.held = True
            return self.record(template, items, finding_ids, item_ids, f"not sent ({type(error).__name__})",
                               error=f"{type(error).__name__}: {error}", cause=getattr(error, "kind", "refused"), **whence)
        status = self.record(template, items, finding_ids, item_ids, SENT, message_id=sent.message_id, to=sent.to, subject=sent.subject,
                             sent_at=sent.sent_at, refused_cc=sent.refused_cc, **({"unconfirmed": True} if sent.unconfirmed else {}), **whence)
        if ai is not None and (ai["source"] == "ai" or changed):
            ai_text.mark_sent(self.case, sent.message_id)
        if own is not None and own.state != "none":
            own_text.finish(self.case, sent.message_id, bool(changed))
        return status

    def unsent_for(self, template: str, items: list[dict], finding_ids: list[str], item_ids: list[str], cause: str, **whence: str) -> str:
        """Record a message that the close did not give to the mailer, for this cause, and hold the case in review; `whence` says
        where its address came from, when it was the sender a case kept (P26)."""
        self.held = True
        return self.record(template, items, finding_ids, item_ids, f"not sent ({_NOT_SENT_WORDS.get(cause, cause)})", cause=cause, **whence)

    def record(self, template: str, items: list[dict], finding_ids: list[str], item_ids: list[str], status: str, error: str | None = None,
               **sent) -> str:
        record = {"rule_id": BUYER_RULE, "template": template, "items": items, "finding_ids": finding_ids, "item_ids": item_ids,
                  "status": status, "timestamp": self.deps.clock().isoformat()} | sent
        self.messages.append(record)
        self.recorded.append(record if error is None else record | {"error": error})
        return status

    def with_po_line(self, item: dict) -> dict:
        """An item of a question with its PO line ids, joined, and the item code and description of the first of them in the
        selected version; an item without a PO line there (an extra line) as it is."""
        line = self.po_lines.get(item["po_line_ids"].partition(", ")[0])
        if line is None:
            return item
        return item | {"line_id": item["po_line_ids"], "item_code": _shown(line.item_code), "description": _shown(line.description)}

    def items(self) -> list[ReviewItem]:
        return [*self.result.review_items, *self.added_items, *self.new_items]

    def latest(self, item: ReviewItem) -> str | None:
        """The decision that stands on the item: its last decision, unless that is an "ask" that is over (an earlier close dealt
        with it, or it was recorded before the question about the item ended, and that question is no longer out: the item is
        undecided again). A settled item (the item of a message sent since, or of a question no item asks any more) counts as
        acknowledged whatever was chosen on it, since the page no longer shows it."""
        if item.item_id in self.settled:
            return "confirm"
        if item.announced and not item.settled:   # open until settle_doubts carried the choice out
            return None
        decision = self.decisions.get(item.item_id, {}).get("decision")
        if decision is None and item.settled and (self.takes(item.finding_id) or self.settings.linked_confirmations):
            return "confirm"                      # a standard charge settled by the run, or a point another document settled: none of its own
        if decision == "ask" and item.item_id not in self.carried and self.dealt_with(item.item_id) and self.own_question(item.item_id) not in self.out:
            decision = None
        return decision

    def closes(self) -> bool:
        return not self.held and self.open_question is None and not self.waits_for_told() and all(self.latest(item) in ("confirm", "keep") for item in self.items())

    def closing_operations(self) -> None:
        """On a confirmation with a PO number, the document attached and the status set, as R01 makes them; neither when the
        buyer keeps the old value of a change that asked for a look in Exact, since they waited behind that change."""
        if self.case.kind != "confirmation" or not self.ctx.po_number or self.kept or names_another_order(self.result.actions):
            return
        evidence = {"decision": "close", "item_ids": [item.item_id for item in self.result.review_items], "finding_ids": []}
        self.write(self.op("attach_document", document=self.ctx.document_path), evidence)
        if self.settings.linked_confirmations and linked.others_open(Path(self.settings.cases_root), self.case,
                                                                     self.result.version.version if self.result.version else None):
            return                                # the status is set by the last case of the order only
        self.write(self.op("set_status", old_value=ORDERED, new_value=CONFIRMED), evidence)

    def status(self) -> Status:
        decided = [self.latest(item) for item in self.items()]
        if self.error is not None or self.held or any(decision in (None, "unresolved") for decision in decided):
            return "review"
        return "waiting" if "ask" in decided or self.open_question is not None or self.waits_for_told() else "closed"

    def save(self) -> CaseResult:
        """Write the result back, record the close in step 09 and the audit record, and append its disposition rows. The saved
        result is read once more first (refresh), so that what another process added while the close was at work is kept. Then,
        right before the write, the mark of a replacement is looked at again: a case that was marked as replaced since the close
        began is refused here, before anything is written (see close_case)."""
        self.refresh()
        if marked_replaced(self.case.root):
            raise ValueError(f"case {self.case.case_id} is not in review: another case replaced it")
        status = self.status()
        entries = [*self.result.write_entries, *self.entries]
        items = [item.model_copy(update={"settled": True}) if item.item_id in self.settled and not item.settled else item for item in self.items()]
        result = self.result.model_copy(update={
            "review_items": items, "status": status, "write_entries": entries,
            "messages": [*self.result.messages, *self.added_messages, *self.messages], "error": self.error,
            "digest_line": _digest_line(self.case.po_number, self.result.supplier, status, entries, self.settings.language,
                                       self.case.kind)})
        self.case.write_step(8, "result", result)
        _add_record(self.case, {"action": "close", "at": self.deps.clock().isoformat(), "decisions": self.decisions,
                                "carried_out": self.carried, "write_entries": [entry.model_dump(mode="json") for entry in self.entries],
                                "messages": self.recorded, "status": status, "error": self.error, "stop": self.stop,
                                **({"put_back_by_hand": self.by_hand} if self.by_hand else {}),
                                **({"charges_reopened": True} if self.reopened else {}),
                                **({"already_asked": self.already_asked} if self.already_asked else {}),
                                "reapproval_pending": self.pending, "settled": sorted(self.settled - self.settled_before),
                                "question_open": status == "waiting" and (self.open_question is not None or self.waits_for_told()),
                                "decisions_read": self.read, "unsent_questions": self.unsent, "unread_reply": self.unread})
        _append_rows(self.case, [self.rows[item.item_id] for item in self.result.review_items if item.item_id in self.rows])
        record_dispositions(self.case, self.result.model_copy(update={"write_entries": self.entries, "messages": []}),
                            case_id=self.evaluation_id)
        return result


def standing_decisions(case: Case, working_days: int) -> dict[str, dict]:
    """The decisions that stand on the review items of a case, by item id, as the page shows them: the last decision of each
    item (decisions.jsonl), without an "ask" that is over. An "ask" is over when a close dealt with it (it sent the question, or
    found one out already), or it was recorded before the item's question ended (ruling C1 of the clean-up of Task 44), and the
    question about the item is no longer out, with the wait of `working_days`: answered, bounced and shown to the buyer, or
    without an answer in time. The item then has no choice, and what the buyer chooses next is a new
    decision, also "ask" once more, which the next close sends as a new question. While the question is out the "ask" stands. A
    case whose records or messages cannot be read at this moment shows its last decisions as they are; a decisions file that
    cannot be read raises ValueError (_decisions of aid/review/app.py)."""
    decisions, lines, _ = _decision_log(case)
    try:
        asked, result = _asked_before(_records(case)), _saved_result(case)
        messages, covered = result.messages, _covered(result, result.messages)
        sent, out, ends = _questions(case, working_days)
    except (OSError, ValueError, KeyError, TypeError):
        return decisions
    standing = {}
    for item_id, decision in decisions.items():
        own = _own_question(sent, messages, item_id, covered)
        ended = ends.get(own) if own is not None and own not in out else None
        if not (_dealt_with(decision, lines.get(item_id), asked.get(item_id), ended) and own not in out):
            standing[item_id] = decision
    return standing


def _asked_before(records: list[dict]) -> dict[str, tuple[dict, int | None]]:
    """For each item, the "ask" that a close dealt with last, by the records of the closes: the decision as that close carried it
    out, and the number of the last line of decisions.jsonl that close had read ("decisions_read"; None for a record made before
    that number was kept)."""
    asked: dict[str, tuple[dict, int | None]] = {}
    for record in records:
        if record["action"] == "close":
            for item_id, decision in record["carried_out"].items():
                if decision["decision"] == "ask":
                    asked[item_id] = (decision, record.get("decisions_read"))
    return asked


def _dealt_with(decision: dict | None, line: int | None, asked: tuple[dict, int | None] | None, ended: int | None = None) -> bool:
    """Whether the last decision of an item, which stands on this line of decisions.jsonl, is an "ask" that is over with the
    item's question or that a close dealt with already. Over: the item's question has ended, and the decision was recorded before
    it did (`ended`, the number of the last line of decisions.jsonl when it ended; None while it is out, or when its end was not
    noted), also when it was written while that question was out (ruling C1 of the clean-up of Task 44). Dealt with
    (_asked_before): the decision was among the lines that close had read. A decision made after both is a new one, also when it
    is "ask" again. For a close that kept no line number, the decision is the one it carried out when the two are the same
    record."""
    if decision is None or decision["decision"] != "ask":
        return False
    if ended is not None and line is not None and line <= ended:
        return True
    if asked is None:
        return False
    carried, read = asked
    return line is not None and line <= read if read is not None else decision == carried


def _topic(kind: str, field: str) -> str:
    """What a question about a line asks: its unit, its quantity, whether it is there at all or the required information; "" for any
    other point (a price or a date the run does not ask about)."""
    if kind in ("unit_conversion", "unit_missing", "unit_different") or (not kind and field == "unit"):
        return "unit"
    if kind.startswith("quantity") or (not kind and field == "quantity"):
        return "quantity"
    return {"line_presence": "line", "required_info": "info"}.get(field, "")


def _covered(result: CaseResult, messages: list[dict]) -> dict[str, str]:
    """For each review item about a finding, the message id of the latest question sent that asks the same thing about the same line:
    the unit, the quantity, the line's presence or the required information. So a question of the run covers the buyer's point, and
    a price that cannot be converted asks what the unit question asked."""
    asked: dict[tuple[str, str], str] = {}
    for message in messages:
        if message.get("status") != SENT or message.get("template") not in QUESTIONS or not message.get("message_id"):
            continue
        for item in message.get("items") or []:
            line = str(item.get("po_line_ids") or item.get("doc_line_ids") or "")
            if line and (topic := _topic(sentences.kind_of(item), str(item.get("field") or ""))):
                asked[topic, line] = message["message_id"]
    if not asked or result.findings is None:
        return {}
    findings, found = findings_by_id(result.findings), {}
    for item in result.review_items:
        finding = findings.get(item.finding_id) if item.finding_id is not None else None
        if finding is None:
            continue
        kind = "unit_conversion" if getattr(finding, "reason", None) == "unknown unit conversion" else ""
        if not kind and not isinstance(finding, Flag):
            continue
        line = ", ".join(finding.po_line_ids) or ", ".join(finding.doc_line_ids)
        if (name := asked.get((_topic(kind, finding.field), line))) is not None:
            found[item.item_id] = name
    return found


def _own_question(questions: list[SentRecord], messages: list[dict], item_id: str, covered: dict[str, str] | None = None) -> str | None:
    """The message id of the latest question sent about the item, in the order of sent.jsonl: by the lines of sent.jsonl, whose
    lines of a close's question name the items it is about, and by the message records of a result ("item_ids", which a close
    writes too; the questions of the run are about no review item), a record whose question sent.jsonl does not hold coming after
    the others. When none was sent about the item itself, the question that asks the same thing about its line (`covered`, _covered);
    else None."""
    named = [message.get("message_id") for message in messages
             if message.get("status") == SENT and message.get("template") in QUESTIONS and item_id in message.get("item_ids", [])]
    order = [question.message_id for question in questions]
    about = {question.message_id for question in questions if item_id in question.item_ids} | set(named)
    asked = [message_id for message_id in [*order, *(name for name in named if name not in set(order))] if message_id in about]
    return asked[-1] if asked else (covered or {}).get(item_id)


def _same(earlier: dict | None, now: dict) -> bool:
    """Whether an earlier close carried out this decision: the same decision and, for "confirm", the same article_update."""
    if earlier is None or earlier["decision"] != now["decision"]:
        return False
    return now["decision"] != "confirm" or earlier["article_update"] == now["article_update"]


def _target(op: WriteOp) -> tuple:
    """What an operation changes, and to what."""
    return op.kind, op.po_number, op.version, op.line_id, op.article_code, op.new_value, op.document, op.description


def _made(entries: list[WriteLogEntry]) -> set[tuple]:
    """The operations of the write log that are made: not an undo, not failed or prepared after the write route failed, not
    undone. A change made and not verified, or whose outcome is not known, counts as made: the system may hold it, so no close
    writes or prepares it again."""
    undone = {entry.undo_of for entry in entries if entry.undo_of is not None and entry.status != "failed"}
    return {_target(entry.op) for entry in entries
            if entry.undo_of is None and entry.entry_id not in undone and _waits_for_the_buyer(entry) in (None, *LOOKS)}


def _questions(case: Case, working_days: int) -> tuple[list[SentRecord], set[str], dict[str, int]]:
    """The questions of the case (messages/sent.jsonl, in the order sent), the message ids of those still out with the wait of
    `working_days` (those that wait for a reply of their own and that no escalation covers, and those that bounced and were not
    shown to the buyer yet, since the next pass still brings them to him: outstanding_questions of aid/messaging), and for each
    that ended the last line of decisions.jsonl at its end (question_ends). Nothing for a case that sent nothing. A reply or a
    bounce filed with the case that cannot be read at this moment raises OSError."""
    folder = case.root / MESSAGES
    if not (folder / SENT_FILE).exists():
        return [], set(), {}
    wait = _wait(folder, working_days)
    return wait.questions, {question.message_id for question in (*wait.open(), *wait.bounced())}, question_ends(folder)


def _evaluation_id(case: Case) -> str | None:
    """The case id of the first data row of the case's disposition log, which the batch writes with the evaluation's id; None
    without the file or without a row."""
    path = case.root / DISPOSITION_FILE
    if not path.exists():
        return None
    with open(path, encoding="utf-8", newline="") as f:
        first = next(csv.DictReader(f), None)
    return (first or {}).get("case_id") or None


class Outgoing(NamedTuple):
    """A message that a close would send now (outgoing_messages): the message, the review items it is about, its supplier."""
    message: Message
    item_ids: list[str]
    supplier: str
    items: list[dict] = []                       # the items of the question as the sentences get them, for the facts of ai_messages
    po_number: str = ""


class ChargesNow(NamedTuple):
    """What closing a case now does with its standard charges (aid/charges.py), for the page to say before the close."""
    added: dict[str, tuple[str, str]]             # the flags on which "confirm" adds a new line: flag id -> (its description, its amount)
    at_close: bool                                # one is taken over with the close without a point of its own (a case that came to the buyer whole)


def charges_now(case: Case, deps: Deps) -> ChargesNow:
    """What closing the case now does with its standard charges, by the code of the close itself (_Close.new_line, _Close.takes); none with
    the setting standard_charges off, and none when the case's files cannot be read."""
    if not deps.settings.standard_charges:
        return ChargesNow({}, False)
    try:
        result = _saved_result(case)
        close = _Close(case, deps, result)
        added = {flag_id: line[:2] for flag_id in close.charges if (line := close.new_line(flag_id)) is not None}
        return ChargesNow(added, any(item.settled and item.finding_id in added and close.takes(item.finding_id)
                                     and close.decisions.get(item.item_id, {}).get("decision", "confirm") == "confirm" for item in result.review_items))
    except Exception:                              # what the page says is only a help: a fault says nothing of a charge
        return ChargesNow({}, False)


class AskNow(NamedTuple):
    """About which points a close now would make a question (ask_now), by the code that sends them."""
    askable: frozenset[str] | None               # the review items on which "ask" makes a question; None when it cannot be told
    out: dict[str, str]                          # item id -> the day (dd-mm-yyyy) its own question went, while it is out
    covered: frozenset[str] = frozenset()        # of those, the items asked by another message about the same thing and line


def ask_now(case: Case, deps: Deps) -> AskNow:
    """What "Vragen" on each point of the case would come to at a close now: whether a question is made of it (_Close.question_of, the
    one function the close and the page both use), and the points whose own question is out, about which no second message goes."""
    try:
        close = _Close(case, deps, _saved_result(case))
        if close.unread:
            return AskNow(None, {})
        askable, out, covered = set(), {}, set()
        sent_on = {question.message_id: question.sent_at for question in close.sent}
        for item in close.result.review_items:
            if close.question_of(item, close.by_id.get(item.finding_id) if item.finding_id is not None else None) is not None:
                askable.add(item.item_id)
            if (own := close.own_question(item.item_id)) in close.out:
                out[item.item_id] = "-".join(reversed(sent_on.get(own, "")[:10].split("-")))
                if close.covered_only(item.item_id):
                    covered.add(item.item_id)
        return AskNow(frozenset(askable), {item_id: day for item_id, day in out.items() if day}, frozenset(covered))
    except Exception:                              # what the page offers then is judged by the finding's reason alone (can_ask)
        return AskNow(None, {})


def outgoing_messages(case: Case, deps: Deps) -> list[Outgoing]:
    """The questions that closing the case would send now, made by the code that sends them (the same gathering of the buyer's "ask"
    decisions, the same address and the same render), but sent and written nowhere: one message for each template, or the one
    message for all points; a point whose question is out already has none. Empty when nothing is asked, when the case's files cannot
    be read, and for a supplier without an address."""
    try:
        result = _saved_result(case)
        close = _Close(case, deps, result)
        if close.unread:
            return []
        for item in result.review_items:
            decision = close.decisions.get(item.item_id)
            if decision is not None and decision["decision"] == "ask":
                close.gather(item, close.by_id.get(item.finding_id) if item.finding_id is not None else None, decision)
        close.include_covered()
        found = []
        for key, asked in close.asks.items():
            template = close.templates.get(key, key)
            items, _ = close.merged(asked)
            address, _ = supplier_address(close.settings, close.ctx.supplier, case)
            if address is not None:
                message = render_ask(template, [close.with_po_line(item) for item in items], case, close.ctx, close.settings, address)
                found.append(Outgoing(message, [item.item_id for item, *_ in asked], close.ctx.supplier,
                                       [close.with_po_line(item) for item in items], close.ctx.po_number))
        return found
    except Exception:                              # a preview is only a help: a fault shows nothing
        return []


def _question_item(finding: Flag | Uncompared) -> dict[str, str]:
    """The item of a question about a finding in plain strings, as the routing gives them; an uncompared item has no values."""
    flag = finding if isinstance(finding, Flag) else None
    return {"po_line_ids": ", ".join(finding.po_line_ids), "doc_line_ids": ", ".join(finding.doc_line_ids), "field": finding.field,
            "po_value": _shown(flag.po_value) if flag else "", "doc_value": _shown(flag.doc_value) if flag else ""}


def _records(case: Case) -> list[dict]:
    try:
        return case.read_step(CLOSE_NAME)["records"]
    except FileNotFoundError:
        return []


def _add_record(case: Case, record: dict) -> None:
    """Add a record of a close or an undo to steps/09_close.json and to the "close" list of the case's audit record."""
    case.write_step(CLOSE_STEP, CLOSE_NAME, {"records": [*_records(case), record]})
    path = case.root / AUDIT_FILE
    audit = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    _write_json(path, audit | {"close": [*audit.get("close", []), record]})


def _append_rows(case: Case, rows: list[dict]) -> None:
    """Append rows to the disposition log, with its header on a file that is new or empty, as record_dispositions writes it."""
    if not rows:
        return
    with open(case.root / DISPOSITION_FILE, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=DISPOSITION_COLUMNS, lineterminator="\n")
        if f.tell() == 0:
            writer.writeheader()
        writer.writerows(rows)
        sync(f)
