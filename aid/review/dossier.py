"""The case file: what the aid holds of one case, read from the files of its folder and told in short plain sentences for the buyer, as HTML.
It does not import the page library, and it only reads: nothing is written, and no decision is taken on a case, a closed case least of
all (the tab "Overzicht" of the review page shows this for a case that is not open on the page, aid/review/finder.py). `dossier` gives the
case file, `documents` the files of the case's documents, which the tab draws with the page's own pictures of a document (doc_pages of
aid/review/app.py).

The parts. Each stands in the file only when there is something to say, in this order, under its own heading (an h3 in a section of the class
ia-dossier-part), after the title (the order), one line that says whose it is, when the case came and how it stands now, and the lead (how it
came):
- why it came to the buyer, each reason once, with the line and the two values of each of its points as the page names them (a charge that
  the close takes over is no reason and stands where it is listed), or why the aid closed it by itself, which is "everything was within your
  rules" and, for each difference the aid took over, the values and the limits that held then (with the line when there are several) and
  each charge it added as a new line;
- what was asked, which is each question to the supplier and the request to the approver to approve the order again: to whom, when, about
  what (by the fields of its points), and when the answer came (also one after the wait), or that none came, that the message came back, or
  that its wait ended; a message written as a file (cases/outbox), one kept back because an earlier one may have left and one whose sending
  was not confirmed say so;
- what the buyer decided, in the order of the time: each point, when, and what his decision prepared for Exact or changed in it (or that it
  is not carried out yet), when he closed the case, and each write he undid; a point without a value is ticked off, and a change looked at in
  Exact was let stand or put back;
- what had to be done in Exact: each change of the list In Exact invoeren that the case asked for, old and new, and whether it was entered
  (by whom it was ticked and when), is seen in a newer print of the order, was dropped, replaced or undone, or still waits; the other writes
  of the write log, the confirmation to attach and the status to set, which the buyer does by hand and ticks on the page (with hand_helpers;
  aid/execution/attach_marks.py): a step he ticked says when, and one that was undone says that he puts it back. Nothing of a try-out
  document is to be done in Exact. The list is judged by by_hand.changes, which reads every row of it and the case of each row: it is not
  read for a case that prepared_changes.csv does not name, and what it gave is kept until prepared_changes.csv or marks.jsonl changes, so
  that a call costs its time once for all the cases of the list;
- why the case failed, in the page's words, for a failed case;
- the documents of the case by name, each with its number of pages (and data-file and data-pages on its line), so that the tab can show
  them with the page's own pictures (documents gives their files).
How the case came is told from what the folder holds: the buyer put the document on an order himself (po_found_by of case.json), the pre-check
in the browser sent it (capture.json), the assistant checked it again once its order was there or the buyer submitted it again on purpose
(the line of intake.jsonl that opened it), or a message the work mailbox saved, or any other file of the watched folder, started it (the
name of that file). Nothing is said of how a case came that none of these tells. A case made from a try-out document, a case that was
replaced and a case that is still being read say so above the parts.
A cart was never confirmed, so its case file speaks of the cart where another speaks of the supplier's confirmation (the keys
"dossier_cart:<key>").
Dates are as on the page, 22-12-2026 with the time as 09:15, a price or a quantity has the decimal mark of the language (12,50 in Dutch), and
no rule number, no setting name and no word of the code ever stands in the text: the reasons are those the page labels (reason_label), the
states those of aid/review/status.py. Every name of a supplier, a file or an address, and every value of a document, goes through html.escape.

A part that cannot be read. A file that cannot be read makes the one part that needs it say so in one line (a paragraph of the class
ia-dossier-unreadable under the heading of that part), and every other part stands. A case that cannot be read at all, one whose folder or
case.json is not there or is damaged and an id that is no folder name, is one such line and nothing else.
"""
import json
import re
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from functools import cached_property
from html import escape
from pathlib import Path, PurePath
from typing import NamedTuple

from aid.case import Case, load_case
from aid.changed_orders import LOOK
from aid.charges import ARTICLE as CHARGE_ARTICLE
from aid.charges import AT_CLOSE, CHECK, HELD, SETTLED
from aid.comparison import Flag, date_span
from aid.execution import attach_marks, by_hand
from aid.execution.exact_route import WRITTEN
from aid.execution.writer import PREPARED_FILE, UNDO_RULE_ID, WriteLog, WriteLogEntry
from aid.messaging import MESSAGES, REAPPROVAL, REPLIES, SENT_FILE, SentRecord, _wait, named_ids
from aid.messaging.microsoft_mailer import OUTBOX
from aid.order_reads import compared_print, version_count
from aid.pipeline import LOOKS, MAY_HAVE_LEFT, RESULT_FILE, CaseResult, ReviewItem
from aid.readers.ocr_text import PICTURE_SUFFIXES, _picture_frames
from aid.readers.pdf_text import page_count
from aid.review import hand_list, status
from aid.review.app import CAPTURE_FILE, _decision_log
from aid.review.close import REPLACED as REPLACED_ACTION
from aid.review.close import _records
from aid.review.effects import confirm_writes
from aid.review.finder import REPLACED
from aid.review.i18n import STRINGS, reason_label
from aid.review.intake import INTAKE_FILE, OPENED
from aid.review.replies import replies_of
from aid.routing import findings_by_id
from aid.safe_mode import names_another_order
from aid.schema import DocValue
from aid.settings import Settings
from aid.tryout_mark import tryout_case

BUYER = "buyer"                                  # case.json's po_found_by of a document the buyer placed on an order (aid/pipeline.py)
HOW_OUTCOMES = (*OPENED, "unread")               # the outcomes of a line of intake.jsonl that opened the case: its detail is the case id
# The name of a message that the work mailbox saved into the watched folder: its time in UTC, "_" and the 12 hex digits of its mark
# (aid/sources/microsoft_mail.py).
_MAILBOX_MESSAGE = re.compile(r"[0-9]{8}T[0-9]{6}_[0-9a-f]{12}\.eml")
_DATE = re.compile(r"[0-9]{2}-[0-9]{2}-[0-9]{4}")       # a day as the page shows it
_NUMBER_KINDS = {"price": "po_line_price", "quantity": "po_line_quantity", "delivery_date": "po_line_date"}    # as hand_list names what a field is
_VALUE_KINDS = ("po_line_price", "po_line_date", "po_line_quantity", "article_price")       # the writes whose value hand_list shows in the page's form
# What the routing says of an action it took by itself (Action.reason of aid/routing.py), by the start of its reason, and the sentence of
# the page that tells it (the keys "dossier_auto:<kind>"); a reason that begins otherwise is told in general words.
_TOOK_OVER = (("price within threshold", "price_within"), ("price taken over", "price_taken"),
              ("delivery date earlier than the PO date", "date_earlier"), ("delivery date within the lead time", "date_lead"),
              ("delivery date taken over", "date_taken"), ("required information not needed", "required"))
_REAPPROVAL = "re-approval requested; "          # what the reason of an action begins with once its rule became R10 (aid/routing.py)
# The two writes that are a step the buyer ticks on the page: what a confirmation row of hand_list calls their entry ids, and the sentences of a
# ticked step and of a ticked step that was undone.
_STEPS = {"attach_document": ("entry_ids", "dossier_exact_state:attached_by_you", "dossier_exact_state:attach_undone"),
          "set_status": ("status_entry_ids", "dossier_exact_state:status_by_you", "dossier_exact_state:status_undone")}
_ALL_DAYS = 36500                                # every row of the list, however old, when the case file looks for the step of a confirmation
# How the status begins of a message the close kept back because an earlier one was announced and has no outcome (aid/review/close.py).
_HELD_BACK = f"not sent ({MAY_HAVE_LEFT}"
# The fields a question of each of these templates is about; a question about other fields is named by its fields.
_TEMPLATE_FIELDS = {"quantity_unit": {"quantity", "unit"}, "line_missing_extra": {"line_presence"}, "missing_info": {"required_info"}}
_ENDS = (".", "?", "!")                          # a reason that ends so is a whole sentence: nothing stands behind it on its line
REPLY_SHOWN = 1500                               # about the most characters of an answer that the case file quotes
# The line that introduces the earlier message in an answer: a separator of a mail program, the head block of Outlook, or a line with a
# time or an address that ends in "wrote:" (schreef, schrieb).
_EARLIER = re.compile(r"(?im)^[ \t]*(?:-{2,}[ \t]*(?:original message|oorspronkelijk bericht|ursprüngliche nachricht)[ \t]*-{2,}[ \t]*$"
                      r"|_{10,}[ \t]*$"
                      r"|(?:from|van|von)[ \t]*:.*\n(?:.*\n){0,2}?[ \t]*(?:sent|verzonden|gesendet|date|datum)[ \t]*:.*$"
                      r"|(?=.*(?:\d{1,2}:\d{2}|@))(?:on|op|am)\b.*(?:\n.*)?\b(?:wrote|schreef|schrieb)\b.*(?:\n.*)?:[ \t]*$)")
CART_WORDS = "dossier_cart:"                     # the prefix of the words of the case file of a cart
_LISTS: dict[Path, tuple[tuple, list[by_hand.Change]]] = {}     # by cases root: what the list was read from (_stamp of its two files), and its changes


class _Unreadable(Exception):
    """A file of a part cannot be read: `key` names the line that says so ("dossier_unreadable:<key>")."""

    def __init__(self, key: str):
        """Names the line (see the class) that says the part cannot be read."""
        super().__init__(key)
        self.key = key


class _Replaced(NamedTuple):
    """How a case was replaced by another: when (None when the record has no time) and by which case."""
    at: datetime | None
    by: str | None


class _Reading:
    """What the parts of one case file read of the case folder, each file once and only when a part asks for it. A file that cannot be read
    raises where a part asks for it, so that the part says so and the others stand (see the module docstring)."""

    def __init__(self, root: Path, case: Case, settings: Settings, language: str):
        """Reads the case of the folder `root` for the language; nothing is read before a part asks for it. A cart has words of its own for
        some texts (_cart_words): nothing of it was confirmed."""
        self.root, self.case, self.settings, self.language = root, case, settings, language
        self.strings = _cart_words(STRINGS[language]) if case.kind == "cart" else STRINGS[language]

    @cached_property
    def meta(self) -> dict:
        """The record case.json of the case. Raises for one that cannot be read or holds no object."""
        found = json.loads((self.case.root / "case.json").read_text(encoding="utf-8"))
        if not isinstance(found, dict):
            raise ValueError("case.json holds no object")
        return found

    @cached_property
    def tryout(self) -> bool:
        """Whether the case is made from a try-out document (aid/tryout_mark.py); a document that cannot be read is a supplier's."""
        try:
            return tryout_case(self.case)
        except Exception:                        # a document is read by a PDF library, which may raise anything for a damaged file
            return False

    @cached_property
    def opened(self) -> datetime | None:
        """When the case was opened, in the local time of this PC; None when case.json holds no time that can be read."""
        return status._time(self.meta.get("opened_at"))

    @cached_property
    def result(self) -> CaseResult | None:
        """The saved result; None for a case that has none yet. Raises for one that cannot be read."""
        try:
            data = (self.case.root / "steps" / RESULT_FILE).read_bytes()
        except FileNotFoundError:
            return None
        return CaseResult.model_validate_json(data)

    @cached_property
    def supplier(self) -> str | None:
        """The supplier of the result; None while the case has none, and for a result that cannot be read (that part says so)."""
        try:
            return self.result.supplier if self.result is not None else None
        except (OSError, ValueError):
            return None

    @cached_property
    def compared_version(self) -> int | None:
        """The PDF version of the order the case was compared with, when the store holds more than one of the order; None otherwise, for
        a comparison with a look from an export, and when it cannot be told."""
        try:
            version = self.result.version.version if self.result is not None and self.result.version is not None else None
        except (OSError, ValueError):
            return None
        number = self.case.po_number
        if version is None or number is None or version_count(self.settings.po_store_root, number) < 2:
            return None
        compared = compared_print(self.root, self.case.case_id, version)
        return version if compared is not None and not compared.document.reader.startswith(LOOK) else None

    @cached_property
    def replacement(self) -> _Replaced | None:
        """How the case was replaced by another, from the record of steps/09_close.json, else the mark of its capture.json; None when it was
        not, and for records that cannot be read."""
        try:
            for record in _records(self.case):
                if isinstance(record, dict) and record.get("action") == REPLACED_ACTION:
                    by = record.get("by")
                    return _Replaced(status._time(record.get("at")), by if isinstance(by, str) else None)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            mark = json.loads((self.case.root / CAPTURE_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        by = mark.get("replaced_by") if isinstance(mark, dict) else None
        return _Replaced(None, by if isinstance(by, str) else None) if by is not None else None

    @cached_property
    def state(self) -> str | None:
        """How the case stands, as the page tells it (status.case_states), REPLACED for a case that was replaced; None when it cannot be told."""
        found = status.case_states(self.root, [self.case.case_id]).get(self.case.case_id)
        return REPLACED if found is None and self.replacement is not None else found

    @cached_property
    def ticks(self) -> dict[str, str]:
        """The steps the buyer ticked in the list In Exact invoeren, {entry id: the time of the tick} (attach_marks.done), read once. Raises for a
        file that cannot be read."""
        return attach_marks.done(self.root / by_hand.FOLDER)

    @cached_property
    def attached(self) -> list:
        """The rows of the list that attach a confirmation, read once (by_hand.prepared_rows)."""
        return by_hand.prepared_rows(self.root / by_hand.FOLDER, ("attach_document",))

    @cached_property
    def confirmations(self) -> list[dict]:
        """The confirmations of the list as the page makes them, of any age: those of one order with the same file merged into one
        (hand_list.confirmation_rows)."""
        return hand_list.confirmation_rows(self.root / by_hand.FOLDER, datetime.now(), _ALL_DAYS)

    @cached_property
    def how(self) -> str | None:
        """How the case came: "hand" for a document the buyer placed on its order, "capture" for the pre-check in the browser, else by the line
        of intake.jsonl that opened it: "again" (submitted again on purpose), "recheck" (checked again by the assistant once its order was
        there), "mailbox" (a message saved by the work mailbox) or "folder" (any other file or message of the watched folder). None when
        nothing tells."""
        if self.meta.get("po_found_by") == BUYER:
            return "hand"
        if (self.case.root / CAPTURE_FILE).exists():             # the capture server writes it for each case of its own
            return "capture"
        found = _opening(self.root, self.case.case_id)
        if found is None:
            return None
        outcome, file = found
        if outcome in ("recheck", "recheck_manual"):
            return "recheck" if outcome == "recheck" else "again"
        mail, _, attachment = file.partition("/")
        return "mailbox" if attachment and _MAILBOX_MESSAGE.fullmatch(mail) else "folder"


def _cart_words(strings: dict[str, str]) -> dict[str, str]:
    """The strings of a language for a cart: each key "dossier_cart:<key>" takes the place of <key> (the values of a reason, a reason that
    names a confirmation, what the buyer chose)."""
    return {**strings, **{key.removeprefix(CART_WORDS): text for key, text in strings.items() if key.startswith(CART_WORDS)}}


def _opening(root: Path, case_id: str) -> tuple[str, str] | None:
    """The outcome and the file of the first line of <cases root>/intake.jsonl that opened the case (HOW_OUTCOMES, its detail the case id);
    None without one, and without the file. The lines are looked at only when they name the id."""
    try:
        data = (root / INTAKE_FILE).read_bytes()
    except OSError:
        return None
    needle = case_id.encode("utf-8")
    for line in data.split(b"\n"):
        if needle not in line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("detail") == case_id and event.get("outcome") in HOW_OUTCOMES and isinstance(event.get("file"), str):
            return event["outcome"], event["file"]
    return None


# --- the case file ---

class _Part(NamedTuple):
    """A part of the case file: the key of its line when it cannot be read, its heading (None for no heading; must not raise) and its body as
    HTML, "" for nothing to say (which raises for a file that cannot be read)."""
    key: str
    heading: Callable[[_Reading], str | None]
    build: Callable[[_Reading], str]


def dossier(cases_root: Path, case_id: str, settings: Settings, language: str) -> str:
    """The case file of the case as HTML in the language ("nl" or "en"), read only (see the module docstring). `settings` are those of the
    page: the reader of the settings names the service a case waits for, and the wait for an answer is theirs. A case that cannot be read
    is one line."""
    root = Path(cases_root)
    try:
        read = _Reading(root, load_case(root, case_id), settings, language)
        head = _head(read)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return f'<p class="ia-dossier-unreadable">{escape(STRINGS[language]["dossier_unreadable_case"])}</p>'
    return f'<div class="ia-dossier">{head}{"".join(_section(read, part) for part in PARTS)}</div></div>'


def documents(cases_root: Path, case_id: str) -> list[Path]:
    """The documents of the case that are still on this PC: its input files in the order of its case.json (the record beside the
    searchable copy of a scan is none). None for a case that cannot be read, or whose id is no folder name: an empty list."""
    try:
        case = load_case(Path(cases_root), case_id)
        return [path for path in case.input_files if path.parent == case.root / "input" and path.is_file()]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def _section(read: _Reading, part: _Part) -> str:
    """A part as a section with its heading, "" when it has nothing to say; one line that says it cannot be read when a file of it cannot."""
    heading = part.heading(read)
    try:
        body = part.build(read)
    except _Unreadable as unreadable:
        body = f'<p class="ia-dossier-unreadable">{escape(read.strings[f"dossier_unreadable:{unreadable.key}"])}</p>'
    except Exception:                            # whatever is wrong with one part's files is one line, and never the rest of the case file
        body = f'<p class="ia-dossier-unreadable">{escape(read.strings[f"dossier_unreadable:{part.key}"])}</p>'
    if not body:
        return ""
    return f'<section class="ia-dossier-part">{f"<h3>{escape(heading)}</h3>" if heading else ""}{body}</section>'


def _head(read: _Reading) -> str:
    """The title (the order), the line under it (the supplier, when the case came and how it stands now) and, as the first lines of what
    stands under that (the element is closed by dossier), the lead: how the case came, when it was replaced, the version of the order it was
    compared with, and what it is when it is a try-out."""
    strings = read.strings
    title = strings["find_order"].format(po=read.case.po_number or strings["find_unknown_po"])
    facts, sentences = [read.supplier] if read.supplier else [], []
    if read.opened is not None:
        facts.append(strings["dossier_when"].format(day=_day(read.opened), time=_clock(read.opened)))
    if (how := read.how) is not None:
        sentences.append(strings[f"dossier_how:{how}"])
    state = read.state
    if state is not None:
        facts.append(strings["find_state:replaced"] if state == REPLACED else _state_words(read, state))
    if state == REPLACED:
        sentences += _replaced_sentences(read)
    if (version := read.compared_version) is not None:
        sentences.append(strings["dossier_compared"].format(version=version))
    if read.tryout:
        sentences.append(strings["dossier_tryout"])
    lead = f'<p class="ia-dossier-lead">{_text(" ".join(sentences))}</p>' if sentences else ""
    return (f'<h2 class="ia-dossier-title">{escape(title)}</h2><p class="ia-state ia-dossier-state"><span>{_text(", ".join(facts))}</span></p>'
            f'<div class="ia-dossier-parts">{lead}')


def _replaced_sentences(read: _Reading) -> list[str]:
    """What the lead says of a case that was replaced: when, and when the case that replaced it came in, as far as they are known."""
    strings, replaced = read.strings, read.replacement
    if replaced.at is None:                                           # the state above says it already
        return []
    sentences = [strings["dossier_replaced"].format(day=_day(replaced.at), time=_clock(replaced.at))]
    came = None
    if replaced.by and Path(replaced.by).name == replaced.by:         # the id of a case, which is the name of one folder
        try:
            came = status._time(json.loads((read.root / replaced.by / "case.json").read_text(encoding="utf-8")).get("opened_at"))
        except (OSError, ValueError, AttributeError):
            pass
    if came is not None:
        sentences.append(strings["dossier_replaced_by"].format(day=_day(came), time=_clock(came)))
    return sentences


def _state_words(read: _Reading, state: str) -> str:
    """The state in the page's words; a case that waits for the AI service names the exploration service that reads, as the page does."""
    strings = read.strings
    service = status.waits_for(read.settings.reader, strings)
    if state == "copilot_wait" and service is not None:
        return strings["state:service_wait"].format(service=service)
    return status.state_text(state, read.language)


def _day(moment: datetime) -> str:
    """A day as the page shows it: 22-12-2026."""
    return f"{moment:%d-%m-%Y}"


def _clock(moment: datetime) -> str:
    """A time of day as the page shows it: 09:15."""
    return f"{moment:%H:%M}"


# --- why it came to the buyer, or why the aid closed it by itself ---

def _why_heading(read: _Reading) -> str | None:
    """The heading of the part: why the aid closed the case itself, or why it came to the buyer (when its result holds a reason); None when
    neither is known, as for a result that cannot be read."""
    try:
        if read.state == "closed_itself":
            return read.strings["dossier_part:why_auto"]
        if read.result is not None and read.result.review_items:
            return read.strings["dossier_part:why_review"]
    except (OSError, ValueError):
        pass
    return None


def _why(read: _Reading) -> str:
    """The reasons a case came to the buyer (_reasons), kept for a case that another replaced, or "everything was within your rules" and what
    the aid took over by itself for a case it closed itself."""
    if read.state == "closed_itself":
        return _why_auto(read)
    try:
        result = read.result
    except (OSError, ValueError) as error:
        raise _Unreadable("result") from error
    if result is None:
        return ""
    items = _points(result)
    if not items:
        return ""
    found = findings_by_id(result.findings) if result.findings is not None else {}
    return _reasons(read, items, found)


def _reasons(read: _Reading, items: list[ReviewItem], found: dict) -> str:
    """The reasons of the items as a list, each label once, in the order of their first items. A reason of one point that is no whole sentence
    stands with its line and values behind it ("... (regel 1): ..."); else the label stands alone and under it one short line for each of its
    points, with the line and the values, each once."""
    points: dict[str, list[tuple[str, str, str]]] = {}
    for item in items:
        terms = _no_terms(read, item.field, _shown(read, item.field, item.po_value), _shown(read, item.field, item.doc_value))
        values = "" if terms else _values(read, item.field, item.po_value, item.doc_value)
        points.setdefault(_reason_label(read, item), []).append((_lines_of(item, found), values, terms))
    entries = []
    for label, of_label in points.items():
        sentence = label.endswith(_ENDS)
        if len(of_label) == 1 and not sentence:
            [(lines, values, terms)] = of_label
            if terms:                            # the sentence says it all; the reason before it, unless it only says that they are missing
                entries.append(_text(terms if label == _field_name(read, "required_info") else f"{label}. {terms}"))
                continue
            point = label + (read.strings["dossier_line"].format(lines=lines) if lines else "")
            entries.append(_text(f"{point}: {values}." if values else f"{point}."))
            continue
        under = list(dict.fromkeys(short for short in (terms or _short(read, lines, values) for lines, values, terms in of_label) if short))
        head = label if sentence else f"{label}:" if under else f"{label}."
        entries.append(_text(head) + (_list(under) if under else ""))
    return '<ul class="ia-dossier-list">' + "".join(f"<li>{entry}</li>" for entry in entries) + "</ul>"


def _short(read: _Reading, lines: str, values: str) -> str:
    """A point under its reason: "Regel 1: op de inkooporder staat ...", "Regel 1." without values, the values alone without a line, "" for neither."""
    if lines:
        head = read.strings["dossier_at_line"].format(lines=lines)
        return f"{head}: {values}." if values else f"{head}."
    return f"{values[0].upper()}{values[1:]}." if values else ""


def _label(read: _Reading, item: ReviewItem) -> str:
    """The reason of a review item in the page's words (reason_label; "another reason" for one without a label)."""
    return reason_label(item.reason, read.strings) or read.strings["reason:other"]


def _field_name(read: _Reading, field: str | None) -> str | None:
    """The name of a field in the case file: the page's, but the required information by what it is, the delivery terms."""
    return read.strings.get(f"dossier_field:{field}") or read.strings.get(f"field:{field}")


def _reason_label(read: _Reading, item: ReviewItem) -> str:
    """The reason of a review item as the case file says it (_label); delivery terms that are only missing are named by their field."""
    if item.field == "required_info" and _base_reason(item.reason) == "missing on the document":
        return _field_name(read, item.field)
    return _label(read, item)


def _no_terms(read: _Reading, field: str | None, po: str, doc: str) -> str:
    """The sentence of delivery terms that the order states and the confirmation leaves out; "" for any other point."""
    if field != "required_info" or not po.strip() or doc.strip():
        return ""
    return read.strings["dossier_no_terms"].format(po=po.strip())


def _lines_of(item: ReviewItem, found: dict) -> str:
    """The lines of the finding of a review item, those of the order, else those of the document; "" without any."""
    finding = found.get(item.finding_id) if item.finding_id is not None else None
    return (", ".join(finding.po_line_ids) or ", ".join(finding.doc_line_ids)) if finding is not None else ""


def _point(read: _Reading, item: ReviewItem, found: dict, named: bool = False) -> str:
    """The point of a review item in a few words, for what the buyer decided: its reason with the lines of its finding; for a reason that is a
    whole sentence, which the case file tells above, the name of its field instead. With `named` the field stands before the lines, so that
    two points of one line can be told apart (not for a line that is missing or extra, which has no other point)."""
    if item.announced:                           # whether a message left: named as what it is, not as "Punt"
        return read.strings["dossier_point_doubt"]
    label = _reason_label(read, item)
    sentence = label.endswith(_ENDS)
    if sentence:
        label = _field_name(read, item.field) or read.strings["dossier_point"]
    lines = _lines_of(item, found)
    field = _field_name(read, item.field) if named and not sentence and item.field != "line_presence" else None
    if field and field != label:
        return label + (read.strings["dossier_field_line"].format(field=field.lower(), lines=lines) if lines else f" ({field.lower()})")
    return label + (read.strings["dossier_line"].format(lines=lines) if lines else "")


def _values(read: _Reading, field: str | None, po: DocValue | None, doc: DocValue | None) -> str:
    """What the order and the supplier say of a value of a document, as one clause; "" when neither says anything."""
    return _clause(read, field, _shown(read, field, po), _shown(read, field, doc))


def _clause(read: _Reading, field: str | None, po: str, doc: str) -> str:
    """What the order and the supplier say, as one clause: the two values, in normal form or as printed, in the form of the page; "" when
    neither says anything."""
    strings, po, doc = read.strings, _form(read, field, po), _form(read, field, doc)
    if po and doc:
        return strings["dossier_values:both"].format(po=po, doc=doc)
    if po:
        return strings["dossier_values:po"].format(po=po)
    return strings["dossier_values:doc"].format(doc=doc) if doc else ""


def _shown(read: _Reading, field: str | None, value: DocValue | None) -> str:
    """The value of a document in normal form, as printed when it has none; "" for none."""
    if value is None:
        return ""
    return value.value if value.value is not None else (value.text or "").strip()


def _form(read: _Reading, field: str | None, text: str) -> str:
    """A value in the form of the page (hand_list._value: a price or a quantity with the decimal mark of the language, a day as dd-mm-yyyy,
    a week with its days), the unit for pieces by its label; anything else as it is."""
    if field in _NUMBER_KINDS:
        return hand_list._value(text, _NUMBER_KINDS[field], read.language) if text else ""
    return read.strings["unit:pc"] if field == "unit" and text == "pc" else text


def _points(result: CaseResult) -> list[ReviewItem]:
    """The review items of a result that are a point for the buyer: all but the charges that the close takes over by itself."""
    return [item for item in result.review_items if not (item.settled and item.reason.startswith(AT_CLOSE))]


def _why_auto(read: _Reading) -> str:
    """"Everything was within your rules" and, for each difference the aid took over, a sentence with the values and the limits that held when
    it did (the decisions of audit.json, with the reasons of the actions of step 06), with its line when there are several, and a sentence
    for each charge the aid added as a line (_charges)."""
    try:
        differences = _differences(read)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise _Unreadable("audit") from error
    sentences = [_took_over(read, decision, flag, reason) for decision, flag, reason in differences]
    if len(sentences) > 1:
        sentences = [_at_line(read, flag, sentence) for (_, flag, _), sentence in zip(differences, sentences)]
    sentences += _charges(read)
    return f'<p>{_text(read.strings["dossier_all_within"])}</p>' + (_list(sentences) if sentences else "")


def _at_line(read: _Reading, flag: dict, sentence: str) -> str:
    """The sentence of a difference with the line of its flag in front, so that two sentences of two lines can be told apart."""
    lines = flag.get("po_line_ids") or flag.get("doc_line_ids")
    if not isinstance(lines, list) or not lines:
        return sentence
    return read.strings["dossier_auto_line"].format(lines=", ".join(str(line) for line in lines), sentence=sentence[:1].lower() + sentence[1:])


def _charges(read: _Reading) -> list[str]:
    """A sentence for each charge the aid took over by itself (the rule of a standard charge, aid/charges.py, in step 06): the line it adds,
    with its description and amount, or that the list held it already from another case. None when step 06 cannot be read."""
    try:
        actions = read.case.read_step("route")["actions"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    found = []
    for action in actions if isinstance(actions, list) else []:
        if not isinstance(action, dict):
            continue
        for op in action.get("ops") or []:
            if isinstance(op, dict) and op.get("kind") == by_hand.ADD_KIND and op.get("new_value") is not None:
                found.append(read.strings["dossier_auto:charge"].format(description=op.get("description") or read.strings["dossier_unknown"],
                                                                        amount=hand_list._value(op["new_value"], by_hand.ADD_KIND, read.language)))
        reason = action.get("reason")
        if isinstance(reason, str) and reason.startswith(SETTLED) and (label := reason_label(reason, read.strings)) is not None:
            found.append(f"{label}.")
    return found


def _differences(read: _Reading) -> list[tuple[dict, dict, str | None]]:
    """Each difference the aid took over by itself (a decision of the audit record with the result AUTO about a price, a delivery date or
    the required information), as the decision, the flag it covers and the reason of the action of step 06 that made it (None when step 06
    cannot be read or does not say). Raises for an audit record that cannot be read."""
    decisions = json.loads((read.case.root / "audit.json").read_bytes())["decisions"]
    if not isinstance(decisions, list):
        raise ValueError("the decisions are no list")
    try:
        actions = read.case.read_step("route")["actions"]
    except (OSError, ValueError, KeyError, TypeError):
        actions = []
    paired = len(actions) == len(decisions) if isinstance(actions, list) else False
    found = []
    for number, decision in enumerate(decisions):
        if not isinstance(decision, dict) or decision.get("result") != "AUTO" or decision.get("rule_id") not in ("R02", "R04", "R08", "R10"):
            continue
        action = actions[number] if paired and isinstance(actions[number], dict) and actions[number].get("rule_id") == decision.get("rule_id") else None
        reason = _base_reason(action["reason"]) if action is not None and isinstance(action.get("reason"), str) else None
        covered = decision.get("inputs", {}).get("findings") if isinstance(decision.get("inputs"), dict) else None
        found += [(decision, flag, reason) for flag in (covered if isinstance(covered, list) else []) if isinstance(flag, dict)]
    return found


def _base_reason(reason: str) -> str:
    """The reason of an action as the rule it came from gave it: the reason of an action that asks the approver to approve the order again
    (rule R10) names the rule and the reason it had behind "re-approval requested; "."""
    if reason.startswith(_REAPPROVAL):
        rest = reason[len(_REAPPROVAL):]
        return rest.partition(" ")[2] if rest[:1] == "R" and rest[1:3].isdigit() else rest
    return reason


def _took_over(read: _Reading, decision: dict, flag: dict, reason: str | None) -> str:
    """The sentence of one difference the aid took over: by the reason of its action, else by what its decision holds (the settings the rule
    read and the values), in general words where neither says which."""
    strings, threshold = read.strings, decision.get("threshold") if isinstance(decision.get("threshold"), dict) else {}
    old, new = _plain(flag.get("po_value")), _plain(flag.get("doc_value"))
    kind = _kind_of(reason, flag, threshold, old, new)
    try:
        if kind in ("price_within", "price_taken"):
            change = (Decimal(new) - Decimal(old)) / Decimal(old) * 100
            values = {"old": _shown_text(read, "price", old), "new": _shown_text(read, "price", new),
                      "more": strings["dossier_more" if change >= 0 else "dossier_less"],
                      "diff": _decimal(abs(change.quantize(Decimal("0.1"), ROUND_HALF_UP)), read.language)}
            if kind == "price_within":
                values |= {"pct": _decimal(Decimal(str(threshold["price_pct"])).normalize(), read.language),
                           "amount": str(threshold["price_abs"]).replace(".", _mark(read))}
            return strings[f"dossier_auto:{kind}"].format(**values)
        if kind in ("date_lead", "date_earlier", "date_taken"):
            values = {"old": _shown_text(read, "delivery_date", old), "new": _shown_text(read, "delivery_date", new),
                      "days": _lead_time(decision, threshold), "margin": threshold["lead_time_tolerance_days"] if kind == "date_lead" else ""}
            return strings[f"dossier_auto:{kind}"].format(**values)
        if kind == "required":
            return strings["dossier_auto:required"]
    except (KeyError, TypeError, ValueError, ArithmeticError):       # a value or a limit the record does not hold: told in general words
        pass
    return strings["dossier_auto:other"]


def _kind_of(reason: str | None, flag: dict, threshold: dict, old: str, new: str) -> str:
    """Which sentence tells the difference: by the reason of its action; without one by what its decision holds: the field of its flag, the
    setting that decided it and the two values."""
    if reason is not None:
        return next((kind for start, kind in _TOOK_OVER if reason.startswith(start)), "other")
    field = flag.get("field")
    if field == "price":
        return "other" if "price_taken_over_suppliers" in threshold else "price_within"      # a marked supplier's price may be either
    if field == "delivery_date":
        if "always_take_delivery_date" in threshold:
            return "date_taken"
        try:
            return "date_earlier" if date_span(new)[1] < date_span(old)[1] else "date_lead"
        except ValueError:
            return "other"
    return "required" if field == "required_info" and "incoterm_not_needed_suppliers" in threshold else "other"


def _lead_time(decision: dict, threshold: dict) -> int | str:
    """The lead time of the supplier that held then: that of the context of the decision, else the one entry of the settings it cites."""
    context = decision.get("inputs", {}).get("context") if isinstance(decision.get("inputs"), dict) else None
    if isinstance(context, dict) and isinstance(context.get("supplier_lead_time_days"), int):
        return context["supplier_lead_time_days"]
    times = threshold.get("supplier_lead_times")
    return next(iter(times.values())) if isinstance(times, dict) and len(times) == 1 else ""


def _plain(value) -> str:
    """The normal form of a value of a flag in an audit record (its value, else its text); "" for none."""
    if isinstance(value, dict):
        for name in ("value", "text"):
            if isinstance(value.get(name), str):
                return value[name]
    return ""


def _shown_text(read: _Reading, field: str, text: str) -> str:
    """The text of a value of this field of a document in the form of the page (a price or a quantity with the decimal mark of the language)."""
    return hand_list._value(text, _NUMBER_KINDS[field], read.language)


def _mark(read: _Reading) -> str:
    """The decimal mark of the language, as the page shows it (hand_list._DECIMAL)."""
    return hand_list._DECIMAL[read.language]


def _decimal(value: Decimal, language: str) -> str:
    """A number without an exponent, with the decimal mark of the language; 2 for 2.0, 2,5 for 2.5, 1,6 for 1.6."""
    return format(value, "f").replace(".", hand_list._DECIMAL[language])


def _list(sentences) -> str:
    """The sentences as a list, each as _text makes it."""
    return '<ul class="ia-dossier-list">' + "".join(f"<li>{_text(sentence)}</li>" for sentence in sentences) + "</ul>"


def _text(sentence: str) -> str:
    """A sentence as HTML: escaped, with each day (22-12-2026) in a span that does not break, since a day that the line ends in the middle
    of reads as two numbers."""
    return _DATE.sub(lambda found: f'<span class="ia-nowrap">{found[0]}</span>', escape(sentence))


# --- what was asked ---

def _asked_heading(read: _Reading) -> str | None:
    """The heading of the part about what was asked."""
    return read.strings["dossier_part:asked"]


def _asked(read: _Reading) -> str:
    """Each message of the case that asks someone something, in the order they were made: the question to the supplier and the request to the
    approver to approve the order again, to whom, when, about what, and for a question when the answer came (or that none came, that the
    message came back, or that no answer came within the wait). A question that could not be sent says so."""
    try:
        result = read.result
    except (OSError, ValueError) as error:
        raise _Unreadable("asked") from error
    asked = [record for record in (result.messages if result is not None else []) if isinstance(record, dict) and isinstance(record.get("template"), str)]
    quoted = _quoted_replies(read, asked)
    if not asked:
        return "".join(quoted.get("", []))
    sent = [record["message_id"] for record in asked if record["template"] != REAPPROVAL and record.get("status") == "sent"
            and isinstance(record.get("message_id"), str)]
    try:
        answers = _answers(read, sent) if sent else {}
    except (OSError, ValueError):
        answers = None
    entries = "".join(f'<li>{_text(_asked_sentence(read, record, answers))}{"".join(quoted.get(str(record.get("message_id")), []))}</li>'
                      for record in asked)
    return f'<ul class="ia-dossier-list">{entries}</ul>{"".join(quoted.get("", []))}'


def _asked_sentence(read: _Reading, record: dict, answers: dict[str, tuple[str, datetime | None]] | None) -> str:
    """One message as a sentence: when and to whom (or that it was not sent), about what, and for a question what became of it."""
    strings, template = read.strings, record.get("template")
    moment = status._time(record.get("sent_at") if record.get("status") == "sent" else None) or status._time(record.get("timestamp"))
    when = {"day": _day(moment) if moment is not None else "?", "time": _clock(moment) if moment is not None else "?"}
    was_sent = record.get("status") == "sent"
    how = "_file" if was_sent and _written_as_file(read, record) else "" if was_sent else (
        "_held" if str(record.get("status")).startswith(_HELD_BACK) else "_unsent")
    if template == REAPPROVAL:
        who = ", ".join(str(address) for address in record.get("to") or []) or strings["dossier_who:approver"]
        sentences = [strings[f"dossier_approver{how}"].format(to=who, **when)]
    else:
        items = [item for item in record.get("items") or [] if isinstance(item, dict)]
        who = ", ".join(str(address) for address in record.get("to") or []) or strings["dossier_who:supplier"]
        sentences = [strings[f"dossier_asked{how}"].format(to=who, subject=_subject(read, template, items), **when)]
        sentences += [_item(read, item) for item in items]
        if record.get("changed_by_buyer"):           # what it asked may differ from the points above
            sentences.append(strings["dossier_own_text"])
    if was_sent and record.get("unconfirmed"):
        sentences.append(strings["dossier_unconfirmed"])
    if was_sent and template != REAPPROVAL:
        sentences.append(_answer(read, record.get("message_id"), answers))
    return " ".join(sentences)


def _quoted_replies(read: _Reading, asked: list[dict]) -> dict[str, list[str]]:
    """The text of each answer filed with the case (messages/replies/), oldest first, as HTML under the message id of the question it
    answers: the first of the ids it names that was asked (named_ids of aid/messaging), else, for one that names none, the latest
    question sent before it; "" for an answer to none of them."""
    replies = {reply.file: reply for reply in replies_of(read.case)}
    if not replies:
        return {}
    known = {str(record["message_id"]): status._time(record.get("sent_at") or record.get("timestamp")) for record in asked
             if record.get("status") == "sent" and record.get("message_id")}
    found: dict[str, list[tuple[datetime, str]]] = {}
    for path in sorted((read.case.root / MESSAGES / REPLIES).iterdir()):
        reply = replies.get(path.name)
        if reply is None:
            continue
        try:
            named = named_ids(path)
        except (OSError, ValueError, LookupError):
            named = []
        target = next((name for name in named if name in known), None)
        if target is None and not named and reply.at is not None:
            target = next((name for name, sent in reversed(known.items()) if sent is not None and sent <= reply.at), None)
        found.setdefault(target or "", []).append((reply.at or datetime.min, _reply_block(read, reply)))
    return {target: [block for _, block in sorted(blocks, key=lambda one: one[0])] for target, blocks in found.items()}


def _reply_block(read: _Reading, reply) -> str:
    """An answer: who sent it and when, and its text without the earlier message it quotes (_unquoted), cut at REPLY_SHOWN characters."""
    strings = read.strings
    if not reply.readable:
        return f'<p>{_text(strings["dossier_reply_unreadable"])}</p>'
    when = {"day": _day(reply.at) if reply.at is not None else "?", "time": _clock(reply.at) if reply.at is not None else "?"}
    head = strings["dossier_reply_from" if reply.sender else "dossier_reply"].format(who=reply.sender, **when)
    text = _unquoted(reply.text)
    if len(text) > REPLY_SHOWN:
        text = f"{text[:REPLY_SHOWN].rsplit(' ', 1)[0].rstrip()} {strings['dossier_shortened']}"
    if not text:
        return f'<p>{_text(head)}</p><p>{_text(strings["dossier_reply_empty"])}</p>'
    return f'<p>{_text(head)}</p><div class="ia-dossier-reply">{escape(text)}</div>'


def _unquoted(text: str) -> str:
    """The text of an answer without the earlier message it quotes, where that is easy to tell (_EARLIER): the lines marked with ">" go,
    and, when none stands behind the line that introduces the earlier message, everything from that line on. The whole text when nothing
    else would be left."""
    found = _EARLIER.search(text)
    new = text
    if found is not None:
        after = text[found.end():]
        new = text[:found.start()] + (after if any(line.lstrip().startswith(">") for line in after.split("\n")) else "")
    new = "\n".join(line for line in new.split("\n") if not line.lstrip().startswith(">"))
    return re.sub(r"\n{3,}", "\n\n", new).strip() or text.strip()


def _written_as_file(read: _Reading, record: dict) -> bool:
    """Whether the message was written as a file into <cases_root>/outbox (the file mailer, send_via "file"), and so was sent by no one."""
    message_id = record.get("message_id")
    return isinstance(message_id, str) and PurePath(message_id).name == message_id and (read.root / OUTBOX / f"{message_id}.eml").is_file()


def _subject(read: _Reading, template: str, items: list[dict]) -> str:
    """What a question is about, in words: those of its template when its points are of the fields of that template, else its fields."""
    fields = list(dict.fromkeys(item["field"] for item in items if isinstance(item.get("field"), str)))
    if set(fields) <= _TEMPLATE_FIELDS.get(template, set()):
        return read.strings.get(f"dossier_subject:{template}", read.strings["dossier_subject:other"])
    words = [read.strings.get(f"dossier_field_subject:{field}") for field in fields]
    if not words or None in words:
        return read.strings.get(f"dossier_subject:{template}", read.strings["dossier_subject:other"])
    return _joined(read, list(dict.fromkeys(words)))


def _item(read: _Reading, item: dict) -> str:
    """One item of a question as a sentence: the field, the lines and the two values."""
    strings, field = read.strings, item.get("field")
    po, doc = str(item.get("po_value") or ""), str(item.get("doc_value") or "")
    if terms := _no_terms(read, field, po, doc):
        return terms
    label = _field_name(read, field) or strings["dossier_point"]
    lines = str(item.get("po_line_ids") or item.get("doc_line_ids") or "")
    values = _clause(read, field, po, doc)
    point = label + (strings["dossier_line"].format(lines=lines) if lines else "")
    return f"{point}: {values}." if values else f"{point}."


def _answer(read: _Reading, message_id, answers: dict[str, tuple[str, datetime | None]] | None) -> str:
    """What became of a question that was sent, in a sentence (see _answers); that it cannot be said when the files cannot be read."""
    strings = read.strings
    if answers is None:
        return strings["dossier_answer_unreadable"]
    how, moment = answers.get(message_id, ("open", None))
    if how == "answered":
        return strings["dossier_answered"].format(day=_day(moment), time=_clock(moment)) if moment is not None else strings["dossier_answered_undated"]
    if how == "silent" and moment is not None:
        return strings["dossier_silent_late"].format(days=read.settings.ask_wait_working_days, day=_day(moment), time=_clock(moment))
    if how == "silent":
        return strings["dossier_silent"].format(days=read.settings.ask_wait_working_days)
    return strings["dossier_bounced"] if how == "bounced" else strings["dossier_unanswered"]


def _answers(read: _Reading, ids: list[str]) -> dict[str, tuple[str, datetime | None]]:
    """What became of each question sent (its message id): "answered" with the time of the first reply that belongs to it, "bounced",
    "silent" (its wait ended without an answer; with the time of a reply that came after it) or "open", as aid/messaging tells it with the
    wait of the settings. Raises OSError for a filed e-mail that cannot be read at this moment, and ValueError for a list of sent messages
    that is damaged."""
    folder = read.case.root / MESSAGES
    if not (folder / SENT_FILE).exists():
        return {}
    wait = _wait(folder, read.settings.ask_wait_working_days)
    times = _reply_times(read, wait.questions) if wait.answered or wait.settled else {}
    found: dict[str, tuple[str, datetime | None]] = {}
    for message_id in ids:
        if message_id in wait.answered:
            found[message_id] = ("answered", times.get(message_id))
        elif message_id in wait.returned:
            found[message_id] = ("bounced", None)
        elif message_id in wait.settled:
            found[message_id] = ("silent", times.get(message_id))
    return found


def _reply_times(read: _Reading, questions: list[SentRecord]) -> dict[str, datetime]:
    """The time of the first reply filed with the case to each question, by the message each reply names (named_ids of aid/messaging, the
    first of its ids that is a question); a reply that names none belongs to the latest question sent before it, as aid/messaging has it."""
    when = {reply.file: reply.at for reply in replies_of(read.case) if reply.at is not None}
    known = {question.message_id for question in questions}
    found: dict[str, datetime] = {}
    folder = read.case.root / MESSAGES / REPLIES
    for path in sorted(folder.iterdir()) if folder.is_dir() else []:
        moment = when.get(path.name)
        if moment is None or not path.is_file():
            continue
        try:
            named = named_ids(path)
        except (ValueError, LookupError):
            continue
        target = next((name for name in named if name in known), None)
        if target is None and not named:
            target = next((question.message_id for question in reversed(questions)
                           if (sent := status._time(question.sent_at)) is not None and sent <= moment), None)
        if target is not None and (target not in found or moment < found[target]):
            found[target] = moment
    return found


# --- what the buyer decided ---

def _decided_heading(read: _Reading) -> str | None:
    """The heading of the part about what the buyer decided."""
    return read.strings["dossier_part:decided"]


def _decided(read: _Reading) -> str:
    """What the buyer decided and did on the review page, in the order of the time: for each point his last decision, when, and what it
    changed (the writes of the close that carried it out) or that it is not carried out yet; when he closed the case; and each write he
    undid. A decision on a point the result does not hold (or cannot be read) is a point of the case."""
    try:
        latest, records = _decision_log(read.case)[0], _records(read.case)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise _Unreadable("decided") from error
    try:
        result = read.result
    except (OSError, ValueError):                # without its result the points are told in general words, and the decisions still stand
        result = None
    strings = read.strings
    items = {item.item_id: item for item in result.review_items} if result is not None else {}
    found = findings_by_id(result.findings) if result is not None and result.findings is not None else {}
    events: list[tuple[datetime, int, str]] = []
    alone = result is not None and len(_points(result)) == 1
    alike = Counter((_reason_label(read, item), _lines_of(item, found)) for item in _points(result)) if result is not None else Counter()
    for item_id, decision in latest.items():
        item = items.get(item_id)
        twin = item is not None and alike[(_reason_label(read, item), _lines_of(item, found))] > 1
        sentence = _decision_sentence(read, item, found, decision, _carrying(records, item_id, decision), alone, records, twin)
        if sentence is not None:
            events.append((status._time(decision.get("at")) or datetime.min, 0, sentence))
    for record in records:
        if not isinstance(record, dict) or (moment := status._time(record.get("at"))) is None:
            continue
        if record.get("action") == "close" and record.get("status") == "closed":
            events.append((moment, 1, strings["dossier_closed"].format(day=_day(moment), time=_clock(moment))))
        elif record.get("action") == "undo" and isinstance(record.get("undo"), dict):
            events.append((moment, 2, strings["dossier_undone"].format(day=_day(moment), time=_clock(moment), what=_undone(read, record["undo"]))))
    events.sort(key=lambda event: event[:2])
    return _list(sentence for _, _, sentence in events) if events else ""


def _carrying(records: list, item_id: str, decision: dict) -> dict | None:
    """The close of steps/09_close.json that carried this decision of the item out (the last one that did); None while none did."""
    return next((record for record in reversed(records) if isinstance(record, dict) and record.get("action") == "close"
                 and isinstance(record.get("carried_out"), dict) and record["carried_out"].get(item_id) == decision), None)


def _decision_sentence(read: _Reading, item: ReviewItem | None, found: dict, decision: dict, carrying: dict | None, alone: bool,
                       records: list, twin: bool) -> str | None:
    """The sentence of one decision: the point, when and what the buyer chose, then what it prepared for Exact or changed in it, or, while the
    case is open and the close has something left to do (_still_to_do), that it is not carried out yet. A point without a value is ticked off,
    not named again when it is the only one of the case (`alone`: why it came to the buyer told it), and a change looked at in Exact is let
    stand or put back. "Overnemen" where nothing was written, or where nothing will be (_writes), is told as a choice that wrote nothing, or,
    without a value of the supplier, as seen; the point then names its field, as it does when another point of the case would read the same
    (`twin`). None for a decision of a kind this module does not know."""
    strings, choice = read.strings, decision.get("decision")
    kind = "confirm_article" if choice == "confirm" and decision.get("article_update") else choice
    if f"dossier_choice:{kind}" not in strings:
        return None
    moment = status._time(decision.get("at"))
    when = {"day": _day(moment) if moment is not None else "?", "time": _clock(moment) if moment is not None else "?"}
    takes = item is not None and choice == "confirm" and item.finding_id is not None and item.reason not in LOOKS and not item.announced
    wrote = not takes or (_wrote(records, item.item_id) if carrying is not None else _writes(read, item, found))
    point = _point(read, item, found, twin or not wrote) if item is not None else strings["dossier_point"]
    if item is not None and choice in ("confirm", "keep") and item.finding_id is None and item.reason not in LOOKS:
        nameless = item.field is None and _label(read, item).endswith(_ENDS)          # a reason told in full above, about the whole case
        key = "dossier_seen_only" if alone else "dossier_seen_nameless" if nameless else "dossier_seen"
        sentences = [strings[key].format(point=point, **when)]
    else:
        key = f"dossier_look:{choice}" if item is not None and item.reason in LOOKS and choice in ("confirm", "keep") else f"dossier_choice:{kind}"
        if not wrote:
            key = "dossier_choice:confirm_seen" if _no_value(found.get(item.finding_id)) else "dossier_choice:confirm_nothing"
        sentences = [f"{point}: {strings[key].format(**when)}."]
    if carrying is None:
        if wrote and _still_to_do(item, choice):
            sentences.append(strings["dossier_pending"])
    else:
        entries = [entry for entry in carrying.get("write_entries") or [] if isinstance(entry, dict) and entry.get("status") in ("done", "prepared")
                   and isinstance(entry.get("evidence"), dict) and entry["evidence"].get("item_id") == decision.get("item_id")]
        for words, of_status in (("dossier_changed", "done"), ("dossier_planned", "prepared")):
            if phrases := [phrase for entry in entries if entry["status"] == of_status and (phrase := _changed(read, entry["op"], words))]:
                sentences.append(strings[words].format(changes=_joined(read, phrases)))
    return " ".join(sentences)


def _wrote(records: list, item_id: str) -> bool:
    """Whether a close of the case made or prepared a write for the item: an entry of its write_entries whose evidence names it."""
    return any(isinstance(entry, dict) and entry.get("status") in ("done", "prepared") and isinstance(entry.get("evidence"), dict)
               and entry["evidence"].get("item_id") == item_id
               for record in records if isinstance(record, dict) and record.get("action") == "close"
               for entry in record.get("write_entries") or [])


def _writes(read: _Reading, item: ReviewItem, found: dict) -> bool:
    """Whether the close will write something for "Overnemen" on the item, as confirm_writes of aid/review/effects.py tells the page;
    nothing on a case whose document names another order, and for a charge in doubt only the line it then adds (aid/charges.py)."""
    reason = _base_reason(item.reason)
    if reason.startswith(HELD) or reason == f"{CHECK}: order line":
        return True
    try:
        actions = read.result.actions
    except (OSError, ValueError, AttributeError):
        actions = []
    return confirm_writes(found.get(item.finding_id)) and not names_another_order(actions)


def _no_value(finding) -> bool:
    """Whether the document holds no value of the supplier for the finding (a flag without one)."""
    return isinstance(finding, Flag) and (finding.doc_value is None or not (finding.doc_value.value or (finding.doc_value.text or "").strip()))


def _still_to_do(item: ReviewItem | None, choice: str) -> bool:
    """Whether closing the case has something left to do for the decision: a question to send, a value to write, or a change to put back. A
    point ticked off, a point left open, a value of the order kept and a change that stands in Exact already ask for nothing."""
    if choice == "ask" or item is None:
        return choice in ("ask", "confirm")
    if item.reason in LOOKS:
        return choice == "keep"
    return choice == "confirm" and item.finding_id is not None


def _changed(read: _Reading, op: dict, words: str) -> str | None:
    """A write in a phrase of `words` (made in Exact: "dossier_changed"; prepared for Exact: "dossier_planned"): the price, the delivery date
    or the quantity of a line, the price of an article or a new line, with the new value and the old; None for any other write (attaching the
    confirmation and the status belong to the close, not to a point)."""
    strings, kind = read.strings, op.get("kind")
    if f"{words}:{kind}" not in strings:
        return None
    old = hand_list._value(op["old_value"], kind, read.language) if op.get("old_value") is not None else strings["dossier_unknown"]
    return strings[f"{words}:{kind}"].format(line=op.get("line_id") or "", article=op.get("article_code") or "", old=old,
                                             new=hand_list._value(op.get("new_value"), kind, read.language),
                                             description=op.get("description") or strings["dossier_unknown"])


def _undone(read: _Reading, undo: dict) -> str:
    """What an undo did, in a phrase, from its entry (the reverse of the write it undid). An undo that only prepared something for Exact names
    the change it undid, since the buyer may never have made it; one made in Exact says the value that stands again, and for an article price
    whose old price the aid never read that the buyer puts it back himself."""
    strings, op = read.strings, undo.get("op") if isinstance(undo.get("op"), dict) else {}
    kind, description = op.get("kind"), op.get("description") or strings["dossier_unknown"]
    if undo.get("status") == "prepared" and f"dossier_undone_planned:{kind}" in strings:
        value = op.get("old_value")
        shown = hand_list._value(value, kind, read.language) if kind in _VALUE_KINDS and value is not None else (value or strings["dossier_unknown"])
        return strings[f"dossier_undone_planned:{kind}"].format(line=op.get("line_id") or "", article=op.get("article_code") or "",
                                                                value=shown, description=description)
    value = op.get("new_value")
    if kind == "article_price" and value is None:
        kind = "article_price_unknown"
    if f"dossier_undone:{kind}" not in strings:
        return strings["dossier_undone:other"]
    shown = hand_list._value(value, kind, read.language) if kind in _VALUE_KINDS else (value or "")
    return strings[f"dossier_undone:{kind}"].format(line=op.get("line_id") or "", article=op.get("article_code") or "", value=shown,
                                                    description=description)


def _joined(read: _Reading, phrases: list[str]) -> str:
    """The phrases as a list in words: "a", "a and b", "a, b and c"."""
    return phrases[0] if len(phrases) == 1 else ", ".join(phrases[:-1]) + read.strings["dossier_and"] + phrases[-1]


# --- what had to be done in Exact ---

def _exact_heading(read: _Reading) -> str | None:
    """The heading of the part about what had to be done in Exact; for a try-out document, of which nothing is to be done, what would have to be."""
    return read.strings["dossier_part:exact_tryout" if read.tryout else "dossier_part:exact"]


def _exact(read: _Reading) -> str:
    """What the case asked of Exact, in the order it was asked: each change of the list In Exact invoeren that the case asked for (the
    price, the delivery date or the quantity of a line, the price of an article) with its old and its new value and how it stands by the
    marks of that list (aid/execution/by_hand.py): still to enter, entered and by whom it was ticked and when, seen in a newer print of the
    order, dropped, replaced, undone; and each other write of the write log: the confirmation to attach and the status to set, which are
    no rows to tick, and a write the assistant made in Exact itself. A row that only cancels a change that was never entered says nothing."""
    try:
        changes = _list_of(read.root, read.case.case_id)
        entries = WriteLog(read.case.root).entries()
    except (OSError, ValueError) as error:
        raise _Unreadable("exact") from error
    mine = [change for change in changes if read.case.case_id in change.case_ids]
    statuses = [entry.entry_id for entry in entries if entry.op.kind == "set_status" and entry.undo_of is None]
    covered = {entry_id for change in mine for entry_id in change.ids}
    undone = {entry.undo_of for entry in entries if entry.undo_of is not None and entry.status != "failed"}
    rows: list[tuple[datetime, str]] = [(status._time(change.prepared_at) or datetime.min, _change_sentence(read, change))
                                        for change in mine if not (change.rule_id == UNDO_RULE_ID and change.state == "undone")]
    rows += [(status._time(entry.timestamp) or datetime.min,
              _entry_sentence(read, entry, entry.entry_id in undone, [other for other in statuses[statuses.index(entry.entry_id) + 1:] if other not in undone]
                              if entry.entry_id in statuses else []))
             for entry in entries if entry.undo_of is None and entry.entry_id not in covered]
    rows.sort(key=lambda row: row[0])                # stable: rows of one moment keep their order, the changes first
    return _list(sentence for _, sentence in rows) if rows else ""


def _list_of(root: Path, case_id: str) -> list[by_hand.Change]:
    """The changes of the list In Exact invoeren, as by_hand.changes gives them (it judges every row of the list and reads the case of each
    row, so a list of thousands of rows takes its time): none, without reading the list, when prepared_changes.csv does not name the case,
    since only a row names a case in a change; and else the list as it was last read, which is read again only when prepared_changes.csv or
    marks.jsonl changed (their size and time, taken before the list is read). A list that cannot be read raises, and is not kept."""
    prepared = root / by_hand.FOLDER
    try:
        if case_id.encode("utf-8") not in (prepared / PREPARED_FILE).read_bytes():
            return []
    except FileNotFoundError:
        return []
    stamp = tuple(_stamp(prepared / name) for name in (PREPARED_FILE, by_hand.MARKS_FILE))
    kept = _LISTS.get(root)
    if kept is not None and kept[0] == stamp:
        return kept[1]
    found, _ = by_hand.changes(prepared)
    _LISTS[root] = (stamp, found)
    return found


def _stamp(path: Path) -> tuple[int, int] | None:
    """The time and size of a file, None for one that is not there."""
    try:
        found = path.stat()
    except FileNotFoundError:
        return None
    return found.st_mtime_ns, found.st_size


def _write_words(read: _Reading, kind: str, line: str | None, article: str | None, old: str | None, new: str | None,
                 description: str | None = None) -> str:
    """A write as the sentence of the list: "Prijs van regel 1: 12,50 wordt 14,00."; for an article price whose old price the aid never read
    "Artikelprijs van KM-0701 wordt 14,00."; for a line that is added (a charge) its description and amount, and the article the buyer gives it,
    and for its removal (no new value) the same."""
    strings = read.strings
    shown = {"line": line or "", "article": article or "", "new": hand_list._value(new, kind, read.language) if new is not None else strings["dossier_unknown"],
             "old": hand_list._value(old, kind, read.language) if old is not None else strings["dossier_unknown"]}
    key = f"dossier_exact:{kind}_new" if kind == "article_price" and old is None else f"dossier_exact:{kind}"
    if kind == by_hand.ADD_KIND:
        shown |= {"article": CHARGE_ARTICLE, "description": description or strings["dossier_unknown"]}
        key = "dossier_exact:po_line_add_back" if new is None else key
    return strings[key].format(**shown)


def _change_sentence(read: _Reading, change: by_hand.Change) -> str:
    """A change of the list as a sentence: what it changes and how it stands. A put-back (the row of an undo that the buyer must enter) says so."""
    what = _write_words(read, change.kind, change.line_id, change.article_code, change.old_value, change.new_value, change.description)
    if change.rule_id == UNDO_RULE_ID and not (change.kind == by_hand.ADD_KIND and change.new_value is None):     # its words say "remove"
        what = read.strings["dossier_exact_back"].format(what=what)
    return f"{what} {_change_state(read, change)}"


def _change_state(read: _Reading, change: by_hand.Change) -> str:
    """How a change stands by the marks of the list: its state, who ticked it and when."""
    strings, moment = read.strings, status._time(change.marked_at)
    when = {"day": _day(moment) if moment is not None else "?", "time": _clock(moment) if moment is not None else "?"}
    by = change.marked_by or ""
    if change.state == "entered":
        return strings["dossier_exact_state:entered_exact" if by == WRITTEN else "dossier_exact_state:entered"].format(**when)
    if change.state == "seen":
        if by.startswith("version "):
            return strings["dossier_exact_state:seen_version"].format(version=by.partition(" ")[2], **when)
        return strings["dossier_exact_state:seen_export"].format(**when)
    if change.state == "dropped":
        return strings["dossier_exact_state:dropped"].format(**when)
    if change.state == "replaced" and change.withdrawn:
        return strings["dossier_exact_state:withdrawn"]
    if change.state in ("already", "replaced", "undone"):
        return strings[f"dossier_exact_state:{change.state}"]
    if read.tryout:
        return strings["dossier_exact_state:tryout"]
    return strings["dossier_exact_state:open"] + (" " + strings["dossier_exact_state:ended"] if change.ended is not None else "")


def _entry_sentence(read: _Reading, entry: WriteLogEntry, undone: bool, later: list[str]) -> str:
    """A write of the write log that is no change of the list as a sentence: what it was and what became of it (prepared for the buyer to do
    himself, made by the assistant in Exact, made but not checked, failed, or undone). A prepared attaching or status that the buyer ticked says
    when (also after an undo, which then asks him to put it back); `later` are the statuses that the case prepared after this one."""
    strings, op = read.strings, entry.op
    if op.kind in ("attach_document", "detach_document"):
        what = strings[f"dossier_exact:{op.kind}"].format(file=PurePath((op.document or "").replace("\\", "/")).name)
    elif op.kind == "set_status":
        what = strings["dossier_exact:set_status"].format(old=op.old_value or strings["dossier_unknown"], new=op.new_value or strings["dossier_unknown"])
    else:
        what = _write_words(read, op.kind, op.line_id, op.article_code, op.old_value, op.new_value, op.description)
    step = _STEPS.get(op.kind) if entry.status == "prepared" else None
    ticked = status._time(_ticked(read, entry, later)) if step is not None else None
    if ticked is not None:
        said = strings[step[2] if undone else step[1]].format(day=_day(ticked), time=_clock(ticked))
    elif undone:
        said = strings["dossier_exact_state:undone_plain"]
    elif entry.status == "prepared" and read.tryout:
        said = strings["dossier_exact_state:tryout"]
    else:
        said = strings[f"dossier_exact_state:{('done_unverified' if entry.error else 'done') if entry.status == 'done' else entry.status}"]
    return f"{what} {said}"


def _ticked(read: _Reading, entry: WriteLogEntry, later: list[str]) -> str | None:
    """When the buyer ticked the step of this write in the list In Exact invoeren (aid/execution/attach_marks.py), the time of the mark; None when
    he did not, or took the tick back. Its own tick counts, for a status also that of a status the case prepared later, and that of the one step
    which the page makes of a confirmation filed in more than one case (_same_step)."""
    ids = [entry.entry_id, *later]
    if read.ticks and not any(entry_id in read.ticks for entry_id in ids):
        ids += _same_step(read, entry)
    return next((read.ticks[entry_id] for entry_id in ids if entry_id in read.ticks), None)


def _same_step(read: _Reading, entry: WriteLogEntry) -> list[str]:
    """The entry ids of the step which the page makes of this write's confirmation together with other cases: a confirmation filed twice for one
    order is one row there (hand_list.confirmation_rows), and one tick settles it. The rows are merged, which reads the case of each, only
    when another case attaches a file to the same order."""
    if not any(row.po_number == entry.op.po_number and row.case_id != read.case.case_id for row in read.attached):
        return []
    key = _STEPS[entry.op.kind][0]
    return [entry_id for item in read.confirmations if entry.entry_id in item[key] for entry_id in item[key]]


# --- why it failed ---

def _failed_heading(read: _Reading) -> str | None:
    """The heading of the part about why the case failed: only for a case that failed."""
    return read.strings["dossier_part:failed"] if read.state in ("failed", "handled") else None


def _failed(read: _Reading) -> str:
    """Why a case failed in the page's words (status.fail_text and the step it failed at), and when the buyer noted that he handled it."""
    if read.state not in ("failed", "handled"):
        return ""
    strings, result = read.strings, read.result
    step = status.failed_step(read.root, read.case.case_id)
    after = " " + strings["failed_step"].format(step=status.fail_step_text(step, read.language)) if step is not None else ""
    sentences = [strings["dossier_failed"].format(reason=status.fail_text(status._reason(result.error), read.language), step=after)]
    if read.state == "handled":
        try:
            noted = status._time(json.loads((read.case.root / status.HANDLED_FILE).read_text(encoding="utf-8")).get("at"))
        except (OSError, ValueError, AttributeError):
            noted = None
        if noted is not None:
            sentences.append(strings["dossier_failed_handled"].format(day=_day(noted), time=_clock(noted)))
    return f"<p>{_text(' '.join(sentences))}</p>"


# --- the documents ---

def _documents_heading(read: _Reading) -> str | None:
    """The heading of the part with the documents."""
    return read.strings["dossier_part:documents"]


def _documents(read: _Reading) -> str:
    """The documents of the case by name, in the order of its case.json, each with its number of pages: the pages the review page draws of it
    (a PDF, a PNG, the frames of a picture; none for a page saved as HTML or an e-mail), that it is no longer on this PC, or that it cannot
    be read. Each line carries data-file, the name, and data-pages, the number of pages when it is known, so that the tab can show the
    pages (`documents` gives the files)."""
    files = read.meta.get("files")
    if not isinstance(files, list):
        raise _Unreadable("documents")
    strings, lines = read.strings, []
    for one in files:
        name = one.get("name") if isinstance(one, dict) else None
        if not isinstance(name, str) or PurePath(name).name != name:
            continue
        try:
            count = _pages(read.case.root / "input" / name)
        except FileNotFoundError:
            count, sentence = None, strings["dossier_pages_gone"].format(name=name)
        except Exception:                        # a document is read by libraries that may raise anything for a damaged file
            count, sentence = None, strings["dossier_pages_unreadable"].format(name=name)
        else:
            key = "dossier_pages_none" if count == 0 else "dossier_pages_one" if count == 1 else "dossier_pages_many"
            sentence = strings[key].format(name=name, n=count)
        pages = f' data-pages="{count}"' if count is not None else ""
        lines.append(f'<li data-file="{escape(name)}"{pages}>{escape(sentence)}</li>')
    for reply in reversed(replies_of(read.case)):            # the answers, oldest first: no pages to draw
        key = "dossier_document_reply_from" if reply.sender else "dossier_document_reply"
        lines.append(f'<li>{escape(strings[key].format(name=reply.file, who=reply.sender))}</li>')
    return f'<ul class="ia-dossier-list">{"".join(lines)}</ul>' if lines else ""


def _pages(path: Path) -> int:
    """The number of pages the review page draws of the document (the pages of _pages of aid/review/app.py, counted and not drawn): those
    of a PDF, one for a PNG, a page for each frame of a picture file, none for anything else. FileNotFoundError for a file that is not there."""
    if not path.is_file():
        raise FileNotFoundError(path.name)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return page_count(path)
    if suffix == ".png":
        return 1
    return _picture_frames(path) if suffix in PICTURE_SUFFIXES else 0


PARTS = (_Part("why", _why_heading, _why), _Part("asked", _asked_heading, _asked), _Part("decided", _decided_heading, _decided),
         _Part("exact", _exact_heading, _exact), _Part("failed", _failed_heading, _failed),
         _Part("documents", _documents_heading, _documents))     # in the order of the case file
