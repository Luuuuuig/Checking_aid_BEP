"""Supplier messages: the aid's standard questions to a supplier and its request to the approver, the mailers that send them, the
replies filed to the case and the wait for an answer (design specification, sections 5 and 6).

render gives the question of an ASK action (the template of its MessageSpec: quantity_unit, line_missing_extra or missing_info) as a
Message to the supplier's address with the buyer in copy; render_reapproval gives the request to the approver, the buyer in copy, to
approve a PO again after the aid changed it while it is above the buyer's authorization. Both are made by sentences.py, in plain sentences:
a question says for each point what was ordered and what the confirmation says and asks one thing about it, in the language of the
supplier, with the set texts that the buyer changed (aid/message_texts.py), and asks for an answer by reply within the wait of the
settings (ask_wait_working_days); the request says each change. The buyer may write the text of one question himself (own_text.py). The
templates of templates/nl/, templates/en/ and templates/de/ hold the form of before, with a table (line, item code, description, our value, your
value), which tables_in_messages gives for the record of the made-up batch: plain text that Jinja2 renders without escaping, and a variable a
template lacks fails the rendering. Besides that wait, a message shows no setting but the buyer's name and the addresses: never the authorization limit, nor a PO's total.

A mailer sends a Message and returns its SentRecord. FileMailer writes each message as a complete e-mail, <message id>.eml, and
sends nothing: for the made-up set and the demonstration, and for a run in which nothing may leave (send_via "file"); one given
for want of a way to send carries what is missing (its `unrouted`). SmtpMailer sends through the aid's mailbox with STARTTLS,
verifying the server's certificate and name, with the password of an environment variable, read at each send and never kept.
Whatever stops it is a MailerError that names the class of the error, never the password, the login or a recipient, and carries
the kind of its cause. A To recipient the server refuses fails the message before it is given, so that it goes to nobody; a refused
Cc (the buyer's copy) does not, because the supplier has the question, and the record counts it (refused_cc). A failure while the
message is handed over, or before the confirmation of it, is HandOverUnconfirmed, which carries the record of the message: nobody
knows whether it left, and the caller counts it as sent. Each e-mail has a Message-ID made of the message id and the sender's
domain, which a reply's In-Reply-To names, the header Auto-Submitted: auto-generated, and the template and the case id in the
headers X-Aid-Template and X-Aid-Case. MicrosoftMailer (microsoft_mailer.py) sends through the work mailbox with the user's
Microsoft sign-in, and its record keeps the Message-ID that Exchange gave the message (internet_message_id), whose part before
the "@" is then the record's message id.

The test mode. While settings.test_mode is true, every mailer that mailer_of of microsoft_mailer.py makes carries the guard of the
test mode (OwnOnly, made by own_only): a message goes out, or is written as a file, only when every entry of its To and of its Cc is
one of the owner's own addresses, those of settings.own_addresses and the address of the Microsoft work account that a mailer of the
work mailbox sends with at that moment. Entries are compared without their outer spaces and without regard to capitals, and the whole
entry must be one own address. Any other message is NotOwnAddress, a MailerError of the kind "test_mode", raised before anything is
read, sent or written: the file mailer makes no file, the SMTP mailer reads no password and opens no connection, and the mailer of the
work mailbox asks no token and makes no draft. Outside the test mode no mailer carries a guard, and each sends as it did before.

The messages of a case are kept in <case root>/messages/:

    sent.jsonl       one SentRecord per message sent, a JSON line each (record_sent)
    replies/         the replies, copied there by file_reply
    bounces/         the bounces, copied there by file_reply
    auto/            the automatic messages, such as an out-of-office notice or a mail server's notice of a delay
    own/             the messages of the aid's own side, such as the buyer's own reply to all
    edited/          the text that the buyer wrote himself for a question (own_text.py)
    escalated.jsonl  a JSON line {"case_id", "message_id", "reason", "at"} per question whose wait ended in review (record_escalation)
    sending.jsonl    two JSON lines per message handed to a mailer: {"id", "state": "sending", "template", "items", "at"} before it leaves
                     and {"id", "state": "done", "outcome", "at"} after it (hand_over); a case that sent nothing has no such file
    follow_up.jsonl  a JSON line per message followed up, written only with the setting follow_up_messages (record_follow_up)
    text/            the subject and text of each message sent, <message id>.txt, written after its line of sent.jsonl (keep_text)

Filing. The watched folder files the answers: scan_folder (aid/sources/mailbox.py) calls file_answer of aid/pipeline.py for each
e-mail, which finds the case by the message ids the e-mail names (named_ids: the Message-ID that its In-Reply-To or References header
names, and for a delivery report in the standard form the Message-ID of the message it returns; the message id of a question in the
case's sent.jsonl; a re-approval request is no question) and files it with file_reply, in the folder of its kind (kind_of). A filed
reply puts the case's saved result in review, so that the buyer reads it; a bounce ends the wait of its question as below; an
automatic message and a message of the aid's own side change nothing. An e-mail that names no message of the aid is not filed.
REPLY_OR_FORWARD tells a subject that begins with a reply or forward prefix, after the same tags and word in capitals: the folder for
purchase orders of the work mailbox (aid/sources/microsoft_mail.py) takes nothing from such an e-mail.

A reply belongs to its question. A filed reply answers one question of its case: the first of the ids it names that is a question
of the case, which is the one its In-Reply-To names, else the last one its References names; a bounce belongs to its question in
the same way, and a delivery report to the question whose message it returns. An e-mail that names no message at all (one put into
the folder by hand) belongs to the latest question sent before it was filed, and one that names only another message belongs to
none. So a supplier who answers two of the aid's e-mails in one reply answers the one that reply names, and the other comes back to
the buyer when its wait ends. A question that has a reply of its own is answered, whatever bounce names it besides. A filed e-mail
that cannot be read at that moment belongs to no question and is taken for no answer: its case cannot be judged until it reads.
open_questions gives the questions of a case that wait for an answer, bounced_questions those that bounced and were not shown to
the buyer yet, and outstanding_questions both.

The wait. A case waits while one of its questions has no reply of its own; a reapproval is no question, and an automatic message
answers nothing. A bounce ends the wait of its own question at once. Without one, the wait that counts is that of the latest
question without a reply: it ends when the deadline of that question is past, the time the question was sent plus the working days
of the wait, Saturday and Sunday skipped, at the same time of day. An escalation (record_escalation) covers the question it names
and the questions sent before it whose own wait had ended by then: a later question's bounce ends no wait that still runs.
ended_waits gives the questions whose wait has ended, each once (a question an escalation covers is not given again; any other
waits on its own), and names apart the cases whose files cannot be read, so that one damaged file stops no other case; pending_asks
gives their case ids. The pipeline's escalate_pending makes each a review item, and its end_empty_waits brings a case back that
waits while no question of it is out.

Following the messages up (package P31, the setting follow_up_messages; follow_up of aid/pipeline.py acts, this module keeps the
records and the rules of time). Three things come to the messages folder, and each is left out of every record while the setting
is off:
- A bounced question that was sent once more, to the sender the case kept, is a new question of the case (a SentRecord of the same
  template) that names the question it asks again (SentRecord.resends). That question is settled by it, as an escalation settles
  one (_settled): it is no longer out, and no pass brings it to the buyer as bounced. The new question has its own wait. Sent to
  the sender, it bounces or goes unanswered like any question, and then the case comes to the buyer as it always did.
- A reminder (the template REMINDER, render_reminder) goes to the supplier when half the wait has passed without an answer
  (halfway, due_reminders). It is no question: it is not among the questions (QUESTIONS), it has no wait of its own, and the wait of
  the question goes on to its deadline. It is a line of sent.jsonl all the same, naming the questions it reminds of
  (SentRecord.reminds), so that a reply to it is filed with the case (file_answer of aid/pipeline.py) and belongs to the
  questions it reminds of, which it answers. A bounce of a reminder is filed as a bounce and belongs to no question: the question
  was not what failed.
- follow_up.jsonl is the record of what was done to follow up, a JSON line each (record_follow_up): a message tried again, a
  question sent once more, a reminder, each with its time, its status and what the mailer said. The audit record of the case lists
  the same lines under "follow_ups". It tells that a reminder was tried, also when it could not be sent, and a reminder is tried
  once for a question.
"""
import email
import functools
import json
import os
import re
import shutil
import smtplib
import ssl
import uuid
from collections.abc import Callable, Collection, Iterable
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from email import policy
from email.message import EmailMessage
from email.parser import BytesHeaderParser
from email.utils import format_datetime, getaddresses, parseaddr
from pathlib import Path
from typing import NamedTuple, Protocol, get_args

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from pydantic import BaseModel, Field

from aid import patient_replace
from aid.durable import sync, write_bytes
from aid.audit import AUDIT_FILE
from aid.case import Case
from aid.execution.ops import WriteOp
from aid.routing import CaseContext, MessageSpec, Template
from aid.messaging import sentences
from aid.settings import Settings

TEMPLATES = Path(__file__).parent / "templates"  # one folder per language: nl/, en/
REAPPROVAL = "reapproval"                        # the template of the request to the approver to approve a PO again
REMINDER = "reminder"                            # the template of the reminder of a question that has no answer yet (follow_up_messages)
POINT_OTHER = "point_other"                      # the fourth question: one plain sentence per point, for a price, a delivery date or an uncompared point
QUESTIONS = (*get_args(Template), POINT_OTHER)   # the templates of the questions to a supplier (the ASK actions of the routing, and the page's)
MESSAGES = "messages"                            # the folder of the messages in the case folder, and what it holds
SENT_FILE, ESCALATED_FILE, REPLIES, BOUNCES, AUTO, OWN = "sent.jsonl", "escalated.jsonl", "replies", "bounces", "auto", "own"
SENDING_FILE = "sending.jsonl"                   # in the messages folder: each message announced before it leaves, and its outcome (hand_over)
TEXT_FOLDER = "text"                             # in the messages folder: the text of each message sent, one file for each (keep_text)
FOLLOW_UP_FILE = "follow_up.jsonl"               # in the messages folder: what was done to follow the messages up (follow_up_messages)
DECISIONS = "decisions.jsonl"                    # the buyer's decisions in the case folder (aid/review/app.py, DECISIONS_FILE)
_PREFIX = r"(?:re|fwd?|fw|aw|antw|wg|tr|doorst)\s*:"                            # a reply or forward prefix, as mail programs write it
# What may stand before the words of a bounce or of an automatic reply: the prefixes, tags in square brackets ("[EXTERN]") and tags between asterisks
# ("***SPAM***"), as a mail gateway that marks outside mail puts them there, and one word in capitals with a colon ("EXTERN:"). Each tag
# is taken whole (an atomic group), a tag between asterisks with the whole run of asterisks that ends it, so that a subject that begins
# with many tags is read in a moment: otherwise the asterisks between two tags could be split in many ways, and one subject took
# minutes. Tags separated by a space read as before; of two tags between asterisks glued to one another ("**A****B**"), the first
# takes the whole run of asterisks between them, and what follows it is no tag.
_TAGS = rf"\s*(?:(?>\[[^\]]*\]|\*+[^*]+\*+|{_PREFIX})\s*)*"
_LEAD = rf"{_TAGS}(?:(?-i:[A-Z]{{2,}}):\s*)?{_TAGS}"
# A subject that begins with a reply or forward prefix, after what mail programs and gateways put before it: the folder for purchase
# orders (sync_orders of aid/sources/microsoft_mail.py) passes over such an e-mail whole, since Outlook sets no In-Reply-To on a forward.
REPLY_OR_FORWARD = re.compile(_LEAD + _PREFIX, re.IGNORECASE)
_NOTICE = r"delivery status notification\s*\(\s*(?:delay|success)"             # a notice of a delay or a success: no bounce (kind_of)
_BOUNCE_WORDS = (r"mail delivery failed|message undeliverable|undeliverable|undelivered mail|returned mail|failure notice"   # English
                 r"|delivery has failed|delivery status notification|mailer-daemon"
                 r"|niet bezorgd|k[oa]n niet worden bezorgd|onbestelbaar|niet bestelbaar|niet te bezorgen"                  # Dutch
                 r"|unzustellbar|nicht zustellbar|nicht zugestellt|zustellung fehlgeschlagen")                              # German
BOUNCE = re.compile(_BOUNCE_WORDS, re.IGNORECASE)                                 # anywhere in the sender
# In the subject the words count at its start, after the lead; a Dutch or a German notice may name the message first ("Uw bericht
# kon niet worden bezorgd", "Nachricht wurde nicht zugestellt").
BOUNCE_SUBJECT = re.compile(_LEAD + r"(?:(?:uw |het )?bericht (?:is |werd )?|(?:ihre |die )?nachricht (?:wurde |konnte )?)?"
                            rf"(?:{_BOUNCE_WORDS})", re.IGNORECASE)
DELIVERY_NOTICE = re.compile(_LEAD + _NOTICE, re.IGNORECASE)                      # no bounce, whatever its sender: an automatic message
NO_FAILURE = ("delayed", "delivered", "relayed", "expanded")                      # the Actions of a delivery report that is no bounce
AUTO_REPLY = re.compile(_LEAD +                                                   # at the start, after what may stand before a bounce
                        r"(?:automatic reply|automatisch antwoord|automatische antwort|out of office|afwezig|abwesenheit)", re.IGNORECASE)
MESSAGE_ID = re.compile(r"<([^<>@\s]+)@[^<>\s]*>")    # a Message-ID, "<local part@domain>", whose local part is the aid's message id
NO_DOMAIN = "aid.invalid"                        # the domain of a Message-ID whose sender has no address
SMTP_TIMEOUT = 30                                # seconds
_SUBJECTS = {"question": {"nl": "Vraag over orderbevestiging PO {po}", "en": "Question about order confirmation PO {po}",
                          "de": "Frage zur Auftragsbestätigung PO {po}"},
             REAPPROVAL: {"nl": "Inkooporder PO {po} opnieuw ter fiattering", "en": "PO {po} for approval again"},
             REMINDER: {"nl": "Herinnering: vraag over orderbevestiging PO {po}", "en": "Reminder: question about order confirmation PO {po}",
                        "de": "Erinnerung: Frage zur Auftragsbestätigung PO {po}"}}


# The id that hand_over chose and announced for the message it is giving to the mailer, and how the mailer keeps another one before the
# message leaves (keep_message_id); None outside a hand-over.
_ANNOUNCED: ContextVar[tuple[str, Callable[[str], None]] | None] = ContextVar("announced", default=None)


def new_message_id() -> str:
    """The part before the "@" of the Message-ID a mailer gives its message: the one hand_over announced for it, else a new one."""
    announced = _ANNOUNCED.get()
    return announced[0] if announced is not None else uuid.uuid4().hex


def keep_message_id(message_id: str) -> None:
    """Keep, before the message leaves, the id it will carry when that is not the announced one (Exchange may give its own)."""
    announced = _ANNOUNCED.get()
    if announced is not None and announced[0] != message_id:
        announced[1](message_id)


class Message(BaseModel):
    to: list[str]
    cc: list[str]
    subject: str
    body: str                                    # plain text
    template: str                                # the template the body was rendered from
    case_id: str                                 # the case the message belongs to


class SentRecord(BaseModel):
    message_id: str                              # the mailer's id of the message, the part of its Message-ID before the "@": a UUID in
                                                 # 32 hex digits, or that part of the id Exchange gave it (internet_message_id)
    to: list[str]
    subject: str
    sent_at: str                                 # when it was sent, in ISO form to the second
    template: str
    refused_cc: int = 0                          # the Cc addresses (the buyer's copy) the server refused; a refused To fails the send
    # The whole Message-ID as Exchange gives it (MicrosoftMailer); None for the other mailers, and then left out of a record's JSON.
    internet_message_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    # True for a message whose hand-over was not confirmed (HandOverUnconfirmed): it counts as sent, so that a reply or a bounce
    # that names it belongs to it; left out of a record's JSON otherwise.
    unconfirmed: bool = Field(default=False, exclude_if=lambda value: not value)
    # The review items a question of a close on the review page is about (aid/review/close.py), so that which question about an
    # item is out is read from sent.jsonl alone, also when the close was cut off before its record was saved (ruling C2 of the
    # clean-up of Task 44); empty for the questions of the run, which are about no review item, and then left out of the JSON.
    item_ids: list[str] = Field(default_factory=list, exclude_if=lambda value: not value)
    # The message ids of the questions that a reminder (the template REMINDER) is about, so that a reply to the reminder belongs to
    # them (_belonging); empty for any other message, and then left out of the JSON.
    reminds: list[str] = Field(default_factory=list, exclude_if=lambda value: not value)
    # True for a question whose text the buyer changed before it went (aid/messaging/own_text.py): what it asks may differ from the items of
    # its record, so a reminder names it as an e-mail and a second sending sends its text; left out of a record's JSON otherwise.
    changed_by_buyer: bool = Field(default=False, exclude_if=lambda value: not value)
    # The message id of the bounced question that this question asks again, to the sender the case kept (follow_up_messages of
    # aid/settings.py): the bounced question is settled by it (_settled). None for any other message, and then left out of the JSON.
    resends: str | None = Field(default=None, exclude_if=lambda value: value is None)
    # The token of the announcement (sending.jsonl) that this message was sent under (hand_over): by it a record that stands in sent.jsonl
    # settles its announcement, and a message that waited for a pass is found again when the process stopped after it left. None for a
    # record made without one, and then left out of the JSON.
    announced: str | None = Field(default=None, exclude_if=lambda value: value is None)


class Mailer(Protocol):
    name: str

    def send(self, msg: Message) -> SentRecord: ...


class MailerError(Exception):
    """A message the mailer could not send. Its text names the class of the error behind it, never a password, a login or a
    recipient. `kind` is the kind of its cause, by which the review page says what to do (aid/review/page.py): "sign_in" (the
    Microsoft sign-in has lapsed), "store" (this process may not use the store of the sign-in), "unreachable" (no connection, a time-out, an answer that another try may get past), "refused"
    (the mailbox or the server will not take the message), "no_password" (the mail server's password is not set), "test_mode" (the
    guard of the test mode kept the message from an address that is not one of the owner's own, NotOwnAddress), or what a mailer
    without a route gives (NoRoute)."""

    def __init__(self, text: str, kind: str = "refused"):
        super().__init__(text)
        self.kind = kind


class HandOverUnconfirmed(MailerError):
    """A message of which nobody knows whether it left: the failure came while it was handed over, or before the confirmation of
    it (SMTP: after the data was given; the work mailbox: at the send of the draft). `record` is the record of the message, with
    its id and marked `unconfirmed`. The caller records it as sent, so that a reply or a bounce that names it finds its case and
    belongs to its question, and sends nothing again: a second copy would carry another id."""

    def __init__(self, text: str, record: SentRecord):
        super().__init__(text, "unconfirmed")
        self.record = record


TEST_MODE = "test_mode"                          # the kind of a message that the guard of the test mode keeps back (NotOwnAddress)


class NotOwnAddress(MailerError):
    """A message that the guard of the test mode keeps back (OwnOnly): an entry of its To or of its Cc is none of the owner's own
    addresses. Nothing was sent and no file was written; no password was read, no token was asked and no draft was made. Its text
    names no address, and its kind is "test_mode"."""

    def __init__(self):
        super().__init__("in the test mode a message goes to the own addresses only, and an address of this message is not one of them",
                         TEST_MODE)


class OwnOnly:
    """The guard of the test mode (settings.test_mode, settings.own_addresses). A message passes only when each entry of its To and of
    its Cc, without its outer spaces and without regard to capitals, is one of the owner's own addresses: those given (own), and the
    address of the Microsoft work account signed in at the moment of the send (signed_in, which reads the token cache on this PC and
    asks Microsoft nothing), for a mailer that sends through that account. The whole entry must be one own address: an entry that
    holds two addresses, or a name around one, is none, since the SMTP mailer gives the message to every address an entry holds, and
    neither is an empty entry. signed_in is asked only for an entry that is not among the addresses given, and at most once a
    message; one that raises, or gives no address, adds none, so that a token cache that cannot be read lets nothing more pass. check
    raises NotOwnAddress for any other message, and each mailer calls it before it reads, sends or writes anything."""

    def __init__(self, own: Iterable[str], signed_in: Callable[[], str | None] | None = None):
        self.own = frozenset(folded for folded in map(_folded, own) if folded)
        self.signed_in = signed_in

    def allows(self, to: Iterable[str], cc: Iterable[str]) -> bool:
        """Whether every entry of to and of cc is an own address (see the class docstring)."""
        account = None                           # the signed-in account's address, asked once an entry needs it
        for entry in (*to, *cc):
            folded = _folded(entry)
            if folded in self.own:
                continue
            if account is None:
                account = self._account()
            if not folded or folded != account:
                return False
        return True

    def check(self, msg: Message) -> None:
        """Raise NotOwnAddress unless every entry of the message's To and Cc is an own address."""
        if not self.allows(msg.to, msg.cc):
            raise NotOwnAddress()

    def _account(self) -> str:
        """The address of the account signed in now, folded as an entry is; "" when no account is given, none is signed in, or the
        token cache cannot be read (a store that is refused among them), as AutoMailer.current() takes such a cache."""
        if self.signed_in is None:
            return ""
        try:
            return _folded(self.signed_in())
        except Exception:
            return ""


def own_only(settings: Settings, signed_in: Callable[[], str | None] | None = None) -> OwnOnly | None:
    """The guard of these settings: OwnOnly of their own addresses, with signed_in, while the test mode is on; None outside it, so that
    a mailer made without the test mode sends as it did before."""
    return OwnOnly(settings.own_addresses, signed_in) if settings.test_mode else None


def _folded(address) -> str:
    """An address as the guard compares it: without its outer spaces, in lower case; "" for anything that is no text."""
    return address.strip().lower() if isinstance(address, str) else ""


class EndedWait(NamedTuple):
    """A question whose wait has ended (ended_waits)."""
    case_id: str
    message_id: str
    bounced: bool                                # it bounced; else it has no reply and its deadline is past


class _Escalation(BaseModel):
    """A line of escalated.jsonl (record_escalation)."""
    case_id: str
    message_id: str
    reason: str
    at: str
    # The questions it covers, named when it was made (ruling C3 of the clean-up of Task 44); None in a line of older data, whose
    # cover is worked out with the wait of the day (_settled).
    covers: list[str] | None = Field(default=None, exclude_if=lambda value: value is None)
    # The number of the last line of the buyer's decisions file (DECISIONS) when it was made: a decision on a later line was made
    # after the questions it covers had ended (question_ends). None when that file could not be read, and in older data.
    decisions: int | None = Field(default=None, exclude_if=lambda value: value is None)


# --- the messages ---

def render(spec: MessageSpec, case: Case, ctx: CaseContext, settings: Settings, supplier_email: str) -> Message:
    """The question of an ASK action to the supplier at supplier_email, the buyer in copy, in the language of the settings: the
    template of the spec, with its items in a table. An item gives its line_id (else its po_line_ids, joined by ", "), its
    item_code and description (blank when it has none), its po_value and its doc_value."""
    return render_question(spec.template, spec.items, ctx.po_number, case, settings, supplier_email, supplier_language(settings, ctx.supplier))


def supplier_language(settings: Settings, supplier: str | None) -> str:
    """The language of the questions and reminders to the supplier: its entry of supplier_languages, else the language of the settings."""
    return settings.supplier_languages.get(supplier or "", settings.language)


def render_ask(template: str, items: list[dict], case: Case, ctx: CaseContext, settings: Settings, supplier_email: str) -> Message:
    """The question of a template and its items to the supplier of the context, in the language of that supplier (render_question)."""
    return render_question(template, items, ctx.po_number, case, settings, supplier_email, supplier_language(settings, ctx.supplier))


def render_question(template: str, items: list[dict], po_number: str, case: Case, settings: Settings, supplier_email: str,
                    language: str | None = None) -> Message:
    """render for a question that is made from what a case keeps (its template, its items and its PO number) and not from the
    context of a run: the same question, as it is sent once more after a bounce (follow_up of aid/pipeline.py). It says and asks each
    point in plain sentences (aid/messaging/sentences.py), with the set texts that the buyer changed (message_texts); a point that holds too
    little for its own text asks the supplier to confirm it. Only the form of before (tables_in_messages) sends the three tables, and it
    raises ValueError for the fourth template (POINT_OTHER) when no point can be said. `language` is the supplier's, else that of the settings."""
    language = language or settings.language
    if template == POINT_OTHER or settings.plain_messages:
        made = sentences.question(sentences.sayable(items, language) if settings.plain_messages else items, po_number, language,
                                  settings.ask_wait_working_days, settings.buyer_name, plain=settings.plain_messages,
                                  own=settings.message_texts.get(language))
        if made is None:
            raise ValueError("no point of the question can be said")
        return Message(to=[supplier_email], cc=[settings.buyer_email], subject=made[0], body=made[1], template=template, case_id=case.case_id)
    body = _templates(language).get_template(f"{template}.txt").render(
        po=po_number, items=[_row(item) for item in items], wait_days=settings.ask_wait_working_days, buyer_name=settings.buyer_name)
    return Message(to=[supplier_email], cc=[settings.buyer_email], subject=_SUBJECTS["question"][language].format(po=po_number),
                   body=body, template=template, case_id=case.case_id)


def render_reapproval(ops: list[WriteOp], ctx: CaseContext, settings: Settings, lines: dict | None = None,
                      currency: str | None = None, quoted: dict[str, str] | None = None) -> Message:
    """The request to the approver, the buyer in copy, to approve the PO again after the aid made these changes to it, because the
    supplier's confirmation differs from the order while the PO is above the buyer's authorization; for a case of the kind cart
    (ctx.kind), which has no confirmation yet, because the cart at the supplier differs from the order. Each change is listed with
    its kind, its line or article and its old and new value. The context names no case, so the message's case_id is empty and the
    caller sets it. With the lines of the order given (by line id, with their currency), it is made of one
    sentence for each change instead: the article, how many, from what to what and what it costs more or less on that line
    (sentences.approval), still never the total of the order or the limit; `quoted` then holds, by line id, the price the confirmation
    prints where it is not the price that is written (sentences.quoted_prices)."""
    if settings.plain_messages and lines is not None:
        made = sentences.approval(ops, lines, ctx.po_number, ctx.supplier, ctx.kind == "cart", settings.language, settings.buyer_name, currency,
                                  quoted=quoted)
        if made is not None:
            return Message(to=[settings.approver_email], cc=[settings.buyer_email], subject=made[0], body=made[1], template=REAPPROVAL, case_id="")
    body = _templates(settings.language).get_template(f"{REAPPROVAL}.txt").render(
        po=ctx.po_number, supplier=ctx.supplier, changes=ops, buyer_name=settings.buyer_name, cart=ctx.kind == "cart")
    return Message(to=[settings.approver_email], cc=[settings.buyer_email], body=body, template=REAPPROVAL, case_id="",
                   subject=_SUBJECTS[REAPPROVAL][settings.language].format(po=ctx.po_number))


def render_reminder(questions: list[SentRecord], case: Case, settings: Settings, result=None) -> Message:
    """The reminder of questions that have no answer yet (the setting follow_up_messages), in the language of the supplier (its entry
    of supplier_languages, else that of the settings): to the address the latest of the questions went to, the buyer in copy. Its text
    names each question by its subject and the day it was sent, once when several share both, and asks for the answer to be given by
    replying to that e-mail; a supplier who has answered already may ignore it. With the saved result of the case given, it names the
    open points themselves, as the questions ask them (the items of the records of `result` for these questions), when it finds them, but a
    question whose text the buyer changed by its subject and day; from more than one e-mail it names their days and asks for one answer to
    all. Its opening and closing are the buyer's where he changed them (message_texts). It is no question: it has the template REMINDER,
    which is not among QUESTIONS."""
    po = case.po_number or ""
    language = supplier_language(settings, getattr(result, "supplier", None))
    if settings.plain_messages and result is not None:
        ids = {question.message_id for question in questions}
        as_asked = {question.message_id for question in questions if not question.changed_by_buyer}
        items = [item for record in result.messages if record.get("message_id") in as_asked for item in record.get("items", [])]
        days = [sentences.day_text(datetime.fromisoformat(question.sent_at).date(), language) for question in questions]
        named = [(question.subject, day) for question, day in zip(questions, days) if question.changed_by_buyer]
        made = sentences.reminder(sentences.sayable(items, language), po, language, list(dict.fromkeys(days)), settings.buyer_name, mails=len(ids),
                                  own=settings.message_texts.get(language), named=list(dict.fromkeys(named)))
        if made is not None:
            return Message(to=list(questions[-1].to), cc=[settings.buyer_email], subject=made[0], body=made[1], template=REMINDER,
                           case_id=case.case_id)
    asked = list(dict.fromkeys((question.subject, _day(question.sent_at, language)) for question in questions))     # each line once
    body = _templates(language).get_template(f"{REMINDER}.txt").render(
        po=po, count=len(questions), asked=[{"subject": subject, "sent_on": day} for subject, day in asked], buyer_name=settings.buyer_name)
    return Message(to=list(questions[-1].to), cc=[settings.buyer_email], subject=_SUBJECTS[REMINDER][language].format(po=po), body=body,
                   template=REMINDER, case_id=case.case_id)


def _day(sent_at: str, language: str) -> str:
    """The day a message was sent as a reminder names it: 12-11-2026 in Dutch, 2026-11-12 in English."""
    return datetime.fromisoformat(sent_at).strftime({"nl": "%d-%m-%Y", "de": "%d.%m.%Y"}.get(language, "%Y-%m-%d"))


@functools.cache
def _templates(language: str) -> Environment:
    """The templates of the language: plain text, nothing escaped, and a variable a template lacks fails the rendering."""
    environment = Environment(loader=FileSystemLoader(TEMPLATES / language), autoescape=False, undefined=StrictUndefined,
                              trim_blocks=True, lstrip_blocks=True)
    environment.globals["table"] = _table
    return environment


def _row(item: dict) -> dict[str, str]:
    """An item of a question as its table shows it (see render)."""
    lines = item.get("po_line_ids", "")
    return {"line_id": item.get("line_id", lines if isinstance(lines, str) else ", ".join(lines)), "item_code": item.get("item_code") or "",
            "description": item.get("description") or "", "po_value": item["po_value"], "doc_value": item["doc_value"]}


def _table(columns: list[tuple[str, str]], rows: list[dict]) -> str:
    """A plain-text table, for the templates: the labels of the columns, a rule, and a line per row with the value of each column's
    key. The columns are as wide as their widest cell and parted by " | "; an empty value shows as "-"."""
    cells = [[label for label, _ in columns]] + [[" ".join(str(row[key] or "").split()) or "-" for _, key in columns] for row in rows]
    widths = [max(len(line[n]) for line in cells) for n in range(len(columns))]
    lines = [" | ".join(cell.ljust(width) for cell, width in zip(line, widths)).rstrip() for line in cells]
    return "\n".join([lines[0], "-+-".join("-" * width for width in widths), *lines[1:]])


# --- the mailers ---

class FileMailer:
    """Writes each message as a complete e-mail to <out_dir>/<message id>.eml and sends nothing: for the made-up set and the
    demonstration. The message id is a random UUID in hex and the time sent the clock's (datetime.now unless a clock is given).
    `unrouted` is None for a mailer that writes files by choice (send_via "file", a mailer made in code), and says why for one
    given for want of a way to send (mailer_of of microsoft_mailer.py: "no_mailbox" or "no_password"). The mailer writes its file
    either way; the review page's close neither writes nor counts a message through a mailer that has no route
    (aid/review/close.py). With the guard of the test mode (`guard`, see the module docstring) a message to an address that is not
    one of the owner's own is NotOwnAddress, and no folder and no file is made for it."""
    name = "file"

    def __init__(self, out_dir: Path, sender: str = "", clock: Callable[[], datetime] | None = None, unrouted: str | None = None,
                 guard: OwnOnly | None = None):
        self.out_dir, self.sender, self.clock, self.unrouted, self.guard = Path(out_dir), sender, clock or datetime.now, unrouted, guard

    def send(self, msg: Message) -> SentRecord:
        if self.guard is not None:               # the test mode: only to the own addresses, before anything is written
            self.guard.check(msg)
        message_id, sent_at = new_message_id(), self.clock()
        self.out_dir.mkdir(parents=True, exist_ok=True)
        write_bytes(self.out_dir / f"{message_id}.eml", bytes(_email(msg, self.sender, sent_at, message_id)))      # synced: a copy that is a record
        return _sent(message_id, msg, sent_at)


class NoRoute:
    """The mailer of a moment at which the way to send cannot be told (`unrouted` says why: "settings" when the settings file
    cannot be read): it sends nothing and writes nothing, and what is given to it is a message not sent."""
    name = "none"

    def __init__(self, unrouted: str):
        self.unrouted = unrouted

    def send(self, msg: Message) -> SentRecord:
        raise MailerError(f"no way to send: {self.unrouted}", self.unrouted)


class SmtpMailer:
    """Sends each message through an SMTP server with STARTTLS (the server's certificate and name verified), logged in as user, from
    the sender (the user when none is given). The password is read from the environment variable password_env at each send and never
    kept. A missing variable, a failed connection and an error of the server are a MailerError that names the class of the error and
    the step it stopped at, never the password or the login: the error's own text, which may quote the login, is left out, and so is
    the error as a cause.

    The message is given by hand (MAIL, RCPT for each recipient, DATA), so that the mailer can stop before the message is given:
    when the server refuses a To recipient, the message goes to nobody, the copy included, and the MailerError counts the refused
    recipients and names none; a refused Cc alone is counted in the record, and the message goes to the others. Until the message
    is given a failure is a message not sent. A failure after that, while the message is given or before the server's answer to
    it, is HandOverUnconfirmed: nobody knows whether the message left. An answer of the server that refuses the message it was
    given is a message not sent again.

    With the guard of the test mode (`guard`, see the module docstring) a message to an address that is not one of the owner's own
    is NotOwnAddress before the password is read and before any connection is made."""
    name = "smtp"

    def __init__(self, host: str, port: int, user: str, password_env: str = "AID_MAIL_PASSWORD", sender: str | None = None,
                 clock: Callable[[], datetime] | None = None, guard: OwnOnly | None = None):
        self.host, self.port, self.user, self.password_env = host, port, user, password_env
        self.sender, self.clock, self.guard = sender or user, clock or datetime.now, guard

    def send(self, msg: Message) -> SentRecord:
        if self.guard is not None:               # the test mode: only to the own addresses, before the password and any connection
            self.guard.check(msg)
        try:
            password = os.environ[self.password_env]
        except KeyError:
            raise MailerError(f"KeyError: the environment variable {self.password_env} is not set", "no_password") from None
        message_id, sent_at = new_message_id(), self.clock()
        mail, step, given, answered, refused = _email(msg, self.sender, sent_at, message_id), "connect to", False, False, {}
        try:
            with smtplib.SMTP(self.host, self.port, timeout=SMTP_TIMEOUT) as smtp:
                step = "start TLS with"
                smtp.starttls(context=ssl.create_default_context())
                step = "log in to"
                smtp.login(self.user, password)
                step = "send the message through"
                data, refused = self._offer(smtp, mail, msg)
                if not _refused(msg.to, refused):
                    code, reply = smtp.docmd("data")
                    if code != 354:
                        raise smtplib.SMTPDataError(code, reply)
                    given = True                             # from here on a failure leaves it unknown whether the message left
                    smtp.send(data)
                    code, reply = smtp.getreply()
                    given = False                            # the server answered: it took the message, or it says that it did not
                    if code != 250:
                        raise smtplib.SMTPDataError(code, reply)
                answered = True                              # an error in closing the connection after this changes nothing
        except Exception as error:
            if given:
                raise HandOverUnconfirmed(f"{type(error).__name__}: no confirmation that {self.host}:{self.port} took the message",
                                          _sent(message_id, msg, sent_at).model_copy(update={"unconfirmed": True})) from None
            if not answered:
                code = getattr(error, "smtp_code", None)
                raise MailerError(f"{type(error).__name__}: could not {step} {self.host}:{self.port}"
                                  + (f" (SMTP code {code})" if code is not None else ""), _smtp_kind(error)) from None
        if refused_to := _refused(msg.to, refused):
            raise MailerError(f"SMTPRecipientsRefused: {refused_to} of {len(getaddresses(msg.to))} To recipients refused",
                              _smtp_kind(smtplib.SMTPRecipientsRefused(refused)))
        return _sent(message_id, msg, sent_at, refused_cc=_refused(msg.cc, refused))

    def _offer(self, smtp: smtplib.SMTP, mail: EmailMessage, msg: Message) -> tuple[bytes, dict]:
        """Name the sender and each recipient of the message to the server, and return the message as it is given after DATA (with
        CRLF line ends, a line that begins with a period given a second one, and the line that ends it) and the recipients the
        server refused, each with its answer. With a To recipient among them the conversation is reset, so that nothing of the
        message stays with the server. A sender the server refuses, and an answer 421 to a recipient (the server closes), raise
        as smtplib's own sendmail raises them."""
        smtp.ehlo_or_helo_if_needed()
        sender = getaddresses([str(mail["From"] or "")])[0][1]
        recipients = [address for _, address in getaddresses([*msg.to, *msg.cc])]
        options, shape = [], mail.policy
        if not "".join([sender, *recipients]).isascii():     # an address beyond ASCII needs the server's SMTPUTF8, as smtplib asks
            if not smtp.has_extn("smtputf8"):
                raise smtplib.SMTPNotSupportedError("the server does not take the addresses of this message")
            options, shape = ["SMTPUTF8", "BODY=8BITMIME"], mail.policy.clone(utf8=True)
        data = re.sub(rb"(?m)^\.", b"..", mail.as_bytes(policy=shape.clone(linesep="\r\n")))
        data += (b"" if data.endswith(b"\r\n") else b"\r\n") + b".\r\n"
        if smtp.does_esmtp and smtp.has_extn("size"):
            options = [f"size={len(data)}", *options]
        code, reply = smtp.mail(sender, options)
        if code != 250:
            smtp.close() if code == 421 else _reset(smtp)
            raise smtplib.SMTPSenderRefused(code, reply, sender)
        refused: dict[str, tuple] = {}
        for recipient in recipients:
            code, reply = smtp.rcpt(recipient)
            if code not in (250, 251):
                refused[recipient] = (code, reply)
            if code == 421:
                smtp.close()
                raise smtplib.SMTPRecipientsRefused(refused)
        if _refused(msg.to, refused):
            _reset(smtp)
        return data, refused


def _reset(smtp: smtplib.SMTP) -> None:
    """Reset the conversation, so that the server forgets the sender and the recipients named; a connection lost on the way
    changes nothing, since nothing was given."""
    try:
        smtp.docmd("rset")
    except smtplib.SMTPServerDisconnected:
        pass


def _smtp_kind(error: Exception) -> str:
    """The kind of the cause of a message the SMTP mailer could not send (MailerError): "unreachable" for what another try may get
    past (no connection, a time-out, a connection lost, an answer of the server with a 4xx code), "refused" for anything else (a
    5xx code, a login the server does not accept, a certificate that does not verify)."""
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        codes = [answer[0] for answer in error.recipients.values()]
        return "unreachable" if codes and all(400 <= code < 500 for code in codes) else "refused"
    if isinstance(error, smtplib.SMTPResponseException):
        return "unreachable" if 400 <= error.smtp_code < 500 else "refused"
    if isinstance(error, smtplib.SMTPServerDisconnected):
        return "unreachable"
    return "unreachable" if isinstance(error, OSError) and not isinstance(error, (smtplib.SMTPException, ssl.SSLError)) else "refused"


def _email(msg: Message, sender: str, sent_at: datetime, message_id: str) -> EmailMessage:
    """The message as an e-mail: From (when there is a sender), To, Cc, Subject, Date (a time without a zone taken as local time),
    Message-ID (<message id@the sender's domain>, NO_DOMAIN for a sender without an address), Auto-Submitted, the template and the
    case in X-Aid-Template and X-Aid-Case, and the body as plain text in UTF-8."""
    address = parseaddr(sender)[1]
    mail = EmailMessage()
    if sender:
        mail["From"] = sender
    if msg.to:
        mail["To"] = ", ".join(msg.to)
    if msg.cc:
        mail["Cc"] = ", ".join(msg.cc)
    mail["Subject"] = msg.subject
    mail["Date"] = format_datetime(sent_at if sent_at.utcoffset() is not None else sent_at.astimezone())
    mail["Message-ID"] = f"<{message_id}@{(address.rpartition('@')[2] if '@' in address else '') or NO_DOMAIN}>"
    mail["Auto-Submitted"] = "auto-generated"
    mail["X-Aid-Template"] = msg.template
    mail["X-Aid-Case"] = msg.case_id
    mail.set_content(msg.body, charset="utf-8")
    return mail


def _refused(addresses: list[str], refused: dict) -> int:
    """How many of the addresses are among the recipients the server refused, compared in lower case (refused maps each refused
    address to the server's answer, which is not kept). Every address of an entry counts, as _offer names each to the server: a
    supplier's setting may hold two in one entry."""
    refused_addresses = {address.lower() for address in refused}
    return sum(address.lower() in refused_addresses for _, address in getaddresses(addresses))


def _sent(message_id: str, msg: Message, sent_at: datetime, refused_cc: int = 0) -> SentRecord:
    return SentRecord(message_id=message_id, to=msg.to, subject=msg.subject, sent_at=sent_at.isoformat(timespec="seconds"), template=msg.template,
                      refused_cc=refused_cc)


# --- the case folder: the messages sent, the replies and the wait ---

def record_sent(case: Case, rec: SentRecord, message: Message | None = None) -> None:
    """Append the record of a message sent to <case root>/messages/sent.jsonl, creating the folder and the file on first use. Given
    the message that was sent, its text is kept beside the record afterwards (keep_text), which a failure there never stops."""
    _append_line(case.root / MESSAGES / SENT_FILE, rec.model_dump_json())
    if message is not None:
        keep_text(case, rec, message)


def keep_text(case: Case, rec: SentRecord, message: Message) -> None:
    """Keep the subject and the text of a message sent in <case root>/messages/text/<message id>.txt: the subject, a blank line and the
    text. Written after the record; a failure is not raised, since a message that was sent must never come to nothing for it."""
    try:
        folder = case.root / MESSAGES / TEXT_FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{_safe(rec.message_id)}.txt").write_text(f"{message.subject}\n\n{message.body}\n", encoding="utf-8")
    except Exception:
        return


def kept_text(case: Case, message_id: str) -> tuple[str, str] | None:
    """The subject and the text kept for a message (keep_text), None for an older message that has none or a file that cannot be read."""
    try:
        subject, _, body = (case.root / MESSAGES / TEXT_FOLDER / f"{_safe(message_id)}.txt").read_text(encoding="utf-8").partition("\n\n")
    except (OSError, ValueError):
        return None
    return subject, body.strip("\n")


def _safe(message_id: str) -> str:
    """A message id as a file name: letters, digits, dots, hyphens and underscores only."""
    return re.sub(r"[^\w.-]", "_", message_id)


def announce_send(case: Case, template: str, items: list[dict], at: datetime, token: str | None = None, message: Message | None = None,
                  message_id: str | None = None, extra: dict | None = None) -> str:
    """Write, before a message is given to a mailer, the line that says it is about to leave (template, items, time) to
    <case root>/messages/sending.jsonl, and return the token that note_outcome closes it with. A case that never hands a message
    to a mailer has no such file. `token` names the announcement when the caller has to find it again (a message tried again: the
    same token for the same try); else one is made. hand_over also keeps the message itself, the id of its Message-ID and the
    fields it will set on its record (`extra`): by them an answer is filed, and the buyer can say the message left or have it
    sent, when a stop leaves the announcement without an outcome."""
    token = token or uuid.uuid4().hex
    line = {"id": token, "state": "sending", "template": template, "items": items, "at": at.isoformat()}
    line |= ({"message": message.model_dump(mode="json")} if message is not None else {}) | (
        {"message_id": message_id} if message_id else {}) | ({"extra": extra} if extra else {})
    _append_line(case.root / MESSAGES / SENDING_FILE, json.dumps(line, ensure_ascii=False))
    return token


def note_outcome(case: Case, token: str, outcome: str, at: datetime, message_id: str | None = None, record: SentRecord | None = None) -> None:
    """Write the line with the outcome of an announced message: "sent", "unconfirmed" (the hand-over was not confirmed, and counts as
    sent), "failed" (the mailer raised a known error, so that the message did not leave), "unrecorded" (it left and its record could not be
    written; the line keeps it, repair_unrecorded writes it later), "recorded" (that repair), "reported" (the buyer was told that it
    is not recorded) or "unknown" (a later run found no outcome
    and handed the case to the buyer)."""
    line = {"id": token, "state": "done", "outcome": outcome, "at": at.isoformat()} | ({"message_id": message_id} if message_id else {}) | (
        {"record": record.model_dump(mode="json")} if record is not None else {})
    _append_line(case.root / MESSAGES / SENDING_FILE, json.dumps(line, ensure_ascii=False))


def _sending_lines(case: Case) -> list[dict]:
    """The lines of sending.jsonl that can be read; a line that a stop tore is passed over."""
    path = case.root / MESSAGES / SENDING_FILE
    if not path.exists():
        return []
    found = []
    for text in path.read_bytes().split(b"\n"):
        try:
            line = json.loads(text) if text.strip() else None
        except ValueError:
            continue
        if isinstance(line, dict) and isinstance(line.get("id"), str):
            found.append(line)
    return found


def unfinished_sends(case: Case) -> list[dict]:
    """The announced messages of the case that have no outcome, in the order announced: a message may have left, and nobody can say
    whether it did. A case that announced nothing has none."""
    lines = _sending_lines(case)
    done = {line["id"] for line in lines if line.get("state") == "done"}
    open_ = [line for line in lines if line.get("state") == "sending" and line["id"] not in done]
    if open_:                                    # a record of sent.jsonl that carries the token settles its announcement as sent
        recorded = {record.announced for record in _records_with_tokens(case)}
        open_ = [line for line in open_ if line["id"] not in recorded]
    return open_


def _records_with_tokens(case: Case) -> list[SentRecord]:
    """The records of sent.jsonl that carry the token of an announcement; a line that cannot be read is passed over."""
    path = case.root / MESSAGES / SENT_FILE
    found = []
    try:
        data = path.read_bytes()
    except OSError:
        return found
    for text in data.split(b"\n"):
        if b'"announced"' not in text:
            continue
        try:
            record = SentRecord.model_validate_json(text)
        except ValueError:
            continue
        if record.announced:
            found.append(record)
    return found


def sent_with_token(case: Case, token: str) -> SentRecord | None:
    """The record of sent.jsonl that was written under the announcement with this token, else None: the message left."""
    return next((record for record in _records_with_tokens(case) if record.announced == token), None)


def may_have_sent(case: Case) -> bool:
    """Whether a message of the case may have left: it has an announcement (sending.jsonl) that did not end with the outcome "failed", a
    known error of the mailer, by which the message did not leave. A case that never announced a message, or whose every announcement
    failed, sent nothing."""
    lines = _sending_lines(case)
    failed = {line["id"] for line in lines if line.get("state") == "done" and line.get("outcome") == "failed"}
    return any(line.get("state") == "sending" and line["id"] not in failed for line in lines)


def settle_unfinished(case: Case, at: datetime) -> None:
    """Give each announced message without an outcome the outcome "unknown", once the buyer has been told that it may have left."""
    for line in unfinished_sends(case):
        note_outcome(case, line["id"], "unknown", at)


class Handed(NamedTuple):
    """What hand_over gives back: the record of the message the mailer sent, and whether it was written to sent.jsonl."""
    record: SentRecord
    recorded: bool                               # False: the message left, and its record could not be written (it is kept in sending.jsonl)


def doubtful_sends(case: Case) -> dict[str, dict]:
    """The announced messages of the case of which nobody can say whether they left and that the buyer has not decided about yet, by
    their token, in the order announced: the line that announced each (with the id kept last, "message_id"), when it has the message
    itself, the outcome is missing or "unknown", and no record of sent.jsonl carries the token."""
    lines = _sending_lines(case)
    announced: dict[str, dict] = {}
    for line in lines:
        if line.get("state") == "sending" and "message" in line:
            announced[line["id"]] = line
        elif line.get("state") == "id" and line["id"] in announced:
            announced[line["id"]] = announced[line["id"]] | {"message_id": line.get("message_id")}
    outcomes = {line["id"]: line.get("outcome") for line in lines if line.get("state") == "done"}
    recorded = {record.announced for record in _records_with_tokens(case)} if announced else set()

    def undecided(token: str) -> bool:
        if outcomes.get(token, "unknown") == "resent":       # a stop before the second send was announced leaves it undecided
            return not any(other.startswith(f"{token}-again") and outcomes.get(other) != "failed" for other in announced)
        return outcomes.get(token, "unknown") == "unknown" and token not in recorded

    return {token: line for token, line in announced.items() if undecided(token)}


def announcement(case: Case, token: str) -> dict | None:
    """The line that announced the message of this token, with the id kept last; None when the case holds none with the message."""
    found = None
    for line in _sending_lines(case):
        if line["id"] == token and line.get("state") == "sending" and "message" in line:
            found = line
        elif line["id"] == token and line.get("state") == "id" and found is not None:
            found = found | {"message_id": line.get("message_id")}
    return found


def left_as(case: Case, token: str) -> SentRecord | None:
    """The record of sent.jsonl of the doubtful message of this token, or of a second send of it: it is known to have left."""
    return next((record for record in _records_with_tokens(case)
                 if record.announced == token or record.announced.startswith(f"{token}-again")), None)


def record_as_sent(case: Case, token: str, at: datetime) -> SentRecord:
    """The buyer found the doubtful message of this token in Sent items: write its record to sent.jsonl (the id it carries, the time
    it was announced, the fields hand_over would have set) with its text beside it, and give its announcement the outcome
    "confirmed". KeyError when the case holds no such doubtful message."""
    line = doubtful_sends(case)[token]
    message = Message.model_validate(line["message"])
    record = _sent(line["message_id"], message, datetime.fromisoformat(line["at"])).model_copy(
        update=line.get("extra", {}) | {"announced": token})
    record_sent(case, record, message)
    note_outcome(case, token, "confirmed", at, record.message_id)
    return record


def send_again(case: Case, route: Mailer, token: str, at: datetime) -> Handed:
    """The buyer says the doubtful message of this token is not in Sent items: give the message that was announced to the mailer, once,
    through hand_over, under a token of its own. Its old announcement gets the outcome "resent" before the send, so that a stop in
    this send leaves one doubtful message, the new one; a mailer that raises gives the old one back its outcome "unknown", and what
    it raised is raised again. KeyError when the case holds no such doubtful message."""
    line = doubtful_sends(case)[token]
    tries = sum(1 for other in _sending_lines(case) if other.get("state") == "sending" and other["id"].startswith(f"{token}-again"))
    note_outcome(case, token, "resent", at)
    try:
        return hand_over(case, route, Message.model_validate(line["message"]), line["items"], at, f"{token}-again{tries + 1}",
                         **line.get("extra", {}))
    except Exception:
        note_outcome(case, token, "unknown", at)
        raise


def _reserve(case: Case) -> None:
    """Make sure, before a message leaves, that the messages folder takes a line (the announcement is written to it by the caller)
    and that sent.jsonl, when it exists, can be opened for appending: a file that another program holds then stops the message
    before it leaves, and nothing is sent that could not be recorded. The file is not created: it exists only once a message was sent."""
    folder = case.root / MESSAGES
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / SENT_FILE).exists():
        for wait in (*patient_replace.WAITS, None):      # another program may hold the file for a moment, as _append_line waits for it
            try:
                with open(folder / SENT_FILE, "ab"):
                    return
            except PermissionError:
                if wait is None:
                    raise
                patient_replace.sleep(wait)


def hand_over(case: Case, route: Mailer, message: Message, items: list[dict], at: datetime, token: str | None = None, **extra) -> Handed:
    """Give a message to the mailer `route` the one way every path does: check that the case folder can record it (_reserve), announce
    it (announce_send), send it, write its record to sent.jsonl and its text beside it (record_sent, with the token of the announcement and
    the fields of `extra` set on it, such as item_ids) and then its outcome. `token` names the announcement when the caller has to find the
    record again after a stop (a message tried again). What the mailer raises is raised again after its outcome "failed" was written, and a
    folder that cannot be written before the send raises OSError with nothing sent. A stop of the process (a BaseException) leaves the
    announcement without an outcome. A hand-over that was not confirmed returns the record marked unconfirmed, as it counts as sent. A record that cannot be
    written after the send is no failure of the run: the outcome "unrecorded" keeps the whole record, the message is not sent again,
    and repair_unrecorded writes the record later (the runner's pass does it, and tells the buyer when it cannot)."""
    _reserve(case)
    message_id = uuid.uuid4().hex
    token = announce_send(case, message.template, items, at, token, message, message_id, extra)

    def keep(name: str) -> None:
        _append_line(case.root / MESSAGES / SENDING_FILE, json.dumps({"id": token, "state": "id", "message_id": name}))

    held = _ANNOUNCED.set((message_id, keep))
    try:
        sent, outcome = route.send(message), "sent"
    except HandOverUnconfirmed as doubt:
        sent, outcome = doubt.record.model_copy(update={"unconfirmed": True}), "unconfirmed"
    except Exception:
        note_outcome(case, token, "failed", at)
        raise
    finally:
        _ANNOUNCED.reset(held)
    kept = sent.model_copy(update=extra | {"announced": token})
    try:
        record_sent(case, kept, message)
    except OSError:
        keep_text(case, kept, message)           # another file: it stands beside the record that repair_unrecorded writes later
        try:
            note_outcome(case, token, "unrecorded", at, sent.message_id, kept)
        except OSError:                          # the announcement then stays without an outcome: the buyer is told all the same
            pass
        return Handed(sent, False)
    note_outcome(case, token, outcome, at, sent.message_id)
    return Handed(sent, True)


def _outcomes(case: Case) -> dict[str, dict]:
    """The last line with an outcome of each announced message, by its id."""
    return {line["id"]: line for line in _sending_lines(case) if line.get("state") == "done"}


def unrecorded_sends(case: Case) -> list[dict]:
    """The lines of outcome "unrecorded", or "reported" once the buyer was told, of the case: messages that left and whose record is
    not in sent.jsonl yet."""
    return [line for line in _outcomes(case).values() if line.get("outcome") in ("unrecorded", "reported")]


def repair_unrecorded(case: Case, at: datetime) -> tuple[int, int]:
    """Write to sent.jsonl the record of each message that left and could not be recorded (hand_over), and note it as recorded.
    Returns (the number repaired, the number that still cannot be written)."""
    done, left = 0, 0
    for line in unrecorded_sends(case):
        try:
            record_sent(case, SentRecord.model_validate(line["record"]))
            note_outcome(case, line["id"], "recorded", at, line.get("message_id"))
            done += 1
        except (OSError, ValueError, KeyError):
            left += 1
    return done, left


def file_reply(case: Case, eml: Path, own: Iterable[str | None] = ()) -> Path:
    """Copy an e-mail that answers the case to the folder of its kind (kind_of, with the addresses of the aid's own side): a reply
    to messages/replies/, a bounce to messages/bounces/, an automatic message to messages/auto/ and a message of the aid's own side
    to messages/own/, and return the path of the copy. A name the folder holds already gets _2, _3 and so on before its extension,
    as in the watched folder."""
    eml = Path(eml)
    folder = case.root / MESSAGES / _FOLDERS[kind_of(eml, own)]
    folder.mkdir(parents=True, exist_ok=True)
    target, number = folder / eml.name, 2
    while target.exists():
        target, number = folder / f"{eml.stem}_{number}{eml.suffix}", number + 1
    shutil.copy2(eml, target)
    return target


_FOLDERS = {"reply": REPLIES, "bounce": BOUNCES, "auto": AUTO, "own": OWN}


def kind_of(eml: Path, own: Iterable[str | None] = ()) -> str:
    """What an e-mail that answers a case is: "bounce", "auto" (an automatic message), "own" (a message of the aid's own side) or
    "reply", in this order:

    - A delivery report in the standard form (multipart/report with the report type delivery-status, RFC 3464) says itself what it
      is, whatever its subject or sender: the Action fields of its delivery-status part make it a bounce when one of them is
      "failed", and an automatic message when each is "delayed", "delivered", "relayed" or "expanded" (NO_FAILURE). A report whose
      Action cannot be read is judged as any other e-mail.
    - An e-mail whose sender (the address of its From) is one of `own`, the addresses of the aid's own side (the buyer's, the aid's
      and that of the mailbox; compared without regard to capitals, None and "" passed over), is a message of that side, whatever
      its subject: the buyer is in copy of every question, so his own reply to all names the question.
    - A bounce: its subject begins with the words of a bounce (BOUNCE_SUBJECT: the English, Dutch and German forms, such as "mail
      delivery failed", "onbestelbaar", "unzustellbar" or "mailer-daemon"), in upper or lower case, after what mail programs and
      gateways put before them (reply and forward prefixes, tags in square brackets or between asterisks, one word in capitals with
      a colon), so that a reply that only mentions them further on is a reply; or its sender holds one of them (BOUNCE), as a mail
      system's own address does. A notice of a delay or a success by its subject ("Delivery Status Notification (Delay)",
      DELIVERY_NOTICE) is no bounce, whatever its sender, but an automatic message.
    - An automatic message: its subject begins with the words of AUTO_REPLY ("automatic reply", "automatisch antwoord",
      "automatische Antwort", "out of office", "afwezig", "Abwesenheit"), in upper or lower case, after what may stand before the
      words of a bounce (the reply and forward prefixes "Re:", "Fwd:", "FW:", "AW:", "Antw:", "WG:", "TR:", "Doorst:", tags in
      square brackets or between asterisks, one word in capitals with a colon), so that a reply that only mentions them is a reply;
      or it has an Auto-Submitted header other than "no". It ends no wait and answers nothing.
    - Any other e-mail is a reply, whoever sent it: a supplier may answer from another address, and the buyer reads the reply."""
    with open(eml, "rb") as f:
        mail = email.message_from_binary_file(f, policy=policy.default)
    subject, sender, auto_submitted = (str(mail[name] or "") for name in ("Subject", "From", "Auto-Submitted"))
    if (reported := _reported(mail)) is not None:
        return reported
    if parseaddr(sender)[1].lower() in {address.strip().lower() for address in own if address and address.strip()}:
        return "own"
    notice = bool(DELIVERY_NOTICE.match(subject))
    if not notice and _bounce(subject, sender):
        return "bounce"
    automatic = notice or bool(AUTO_REPLY.match(subject)) or auto_submitted.partition(";")[0].strip().lower() not in ("", "no")
    return "auto" if automatic else "reply"


def is_bounce(eml: Path) -> bool:
    """Whether the e-mail is a bounce (kind_of, without the addresses of the aid's own side)."""
    return kind_of(eml) == "bounce"


def is_auto_reply(eml: Path) -> bool:
    """Whether the e-mail is an automatic message and no bounce (kind_of, without the addresses of the aid's own side): it is
    neither a reply nor a bounce, and it ends no wait."""
    return kind_of(eml) == "auto"


def bounced(case: Case) -> bool:
    """Whether a bounce is filed to the case (messages/bounces/)."""
    return _holds_files(case.root / MESSAGES / BOUNCES)


def ended_waits(cases_root: Path, now: datetime, working_days: int,
                waiting: Callable[[str], bool] | None = None) -> tuple[list[EndedWait], list[tuple[str, str]]]:
    """The questions whose wait has ended at now and the cases whose files cannot be read as (case id, class of the error), both in
    the order of the case folders, and the questions of a case in the order they were sent. A folder under cases_root that holds
    messages/sent.jsonl is a case that sent messages, and its wait concerns its questions that no escalation covers (a message of an
    ASK template; a reapproval never counts), each with the replies and the bounces that belong to it (_wait). The wait has ended
    for each of them that a bounce belongs to and no reply, at once; and for the latest of them that neither a reply nor a bounce
    belongs to, when now is past its deadline (_deadline): with two questions without a reply the wait runs from the latest one. A
    question escalated once (record_escalation) is not given again, nor is an earlier one whose own wait had ended by then, while
    any other question waits on its own. A file that cannot be read or parsed (OSError, or ValueError, which a JSON error is), a
    filed reply or bounce that cannot be read at that moment among them, puts its case among the unreadable, and the others go on.

    `waiting`, when given, is asked about a case (by its id) before anything of the case is read, and a case it denies is passed
    over: so the pass of escalate_pending reads the filed replies of the cases that wait, and of no other."""
    ended, unreadable = [], []
    for path in sorted(Path(cases_root).glob(f"*/{MESSAGES}/{SENT_FILE}")):
        folder, case_id = path.parent, path.parent.parent.name
        if waiting is not None and not waiting(case_id):
            continue
        try:
            wait = _wait(folder, working_days)
            silent, returned = wait.open(), {question.message_id for question in wait.bounced()}
            latest = silent[-1].message_id if silent and _past(now, _deadline(datetime.fromisoformat(silent[-1].sent_at), working_days)) else None
            found = [EndedWait(case_id, question.message_id, question.message_id in returned) for question in wait.questions
                     if question.message_id in returned or question.message_id == latest]
        except (OSError, ValueError) as error:
            unreadable.append((case_id, type(error).__name__))
            continue
        ended += found
    return ended, unreadable


def open_questions(folder: Path, working_days: int) -> list[SentRecord]:
    """The questions of a case's messages/ folder that wait for an answer, in the order they were sent: those of sent.jsonl that no
    escalation covers, with the wait of `working_days`, and to which no reply and no bounce belongs (_wait). A file that cannot be
    read or parsed raises OSError or ValueError; a filed reply or bounce that cannot be read at that moment raises OSError, since
    nobody can say then which question it answers."""
    return _wait(folder, working_days).open()


def bounced_questions(folder: Path, working_days: int) -> list[SentRecord]:
    """The questions of a case's messages/ folder that bounced and were not shown to the buyer yet, in the order they were sent:
    those no escalation covers to which a bounce belongs and no reply (_wait). The wait of such a question has ended (ended_waits),
    and until its escalation it has no answer, so a close does not confirm the order over it (aid/review/close.py). A question that
    has a reply of its own is answered, whatever bounce is filed of it besides."""
    return _wait(folder, working_days).bounced()


def outstanding_questions(folder: Path, working_days: int) -> list[SentRecord]:
    """The questions of a case's messages/ folder that are still out, in the order they were sent: those that wait for an answer
    (open_questions) and those that bounced and were not shown to the buyer yet (bounced_questions). While it holds one the case
    waits for something; a file that cannot be read raises as for open_questions."""
    wait = _wait(folder, working_days)
    out = {question.message_id for question in (*wait.open(), *wait.bounced())}
    return [question for question in wait.questions if question.message_id in out]


def named_ids(eml: Path) -> list[str]:
    """The message ids that an e-mail file names (the part of each Message-ID before its "@", as a SentRecord keeps it), in the order
    in which they count: those of its In-Reply-To header, then those of its References header from the last back to the first, and
    for a delivery report in the standard form (multipart/report with the report type delivery-status, RFC 3464), which a receiving
    mail server sends without either header, the Message-ID of the message it returns: of the part of the report itself that holds
    the returned headers (text/rfc822-headers) or the returned message (message/rfc822), and of a returned message only its own top
    headers, never those of a message attached inside it. The first of them that is a question of a case is the question the
    e-mail belongs to. An id counts only in angle brackets, "<id@domain>". Any other e-mail that carries a message, a forward or a
    read receipt, names by its own headers alone. Only those headers are read, up to the first empty line, unless the e-mail is a
    delivery report: a reply with a large attachment costs no more than its headers."""
    with open(eml, "rb") as f:
        head = BytesHeaderParser(policy=policy.default).parsebytes(_header_block(f))
        named = MESSAGE_ID.findall(" ".join(str(value) for value in head.get_all("In-Reply-To") or []))
        named += reversed(MESSAGE_ID.findall(" ".join(str(value) for value in head.get_all("References") or [])))
        if _is_report(head):
            f.seek(0)
            named += _returned_ids(email.message_from_binary_file(f, policy=policy.default))
    return list(dict.fromkeys(named))


def _header_block(f) -> bytes:
    """The headers of an e-mail file opened for reading bytes: what stands before its first empty line."""
    lines = []
    for line in f:
        if not line.strip():
            break
        lines.append(line)
    return b"".join(lines)


def _is_report(mail) -> bool:
    """Whether the e-mail, or its headers, is a delivery report in the standard form."""
    return mail.get_content_type() == "multipart/report" and str(mail.get_param("report-type") or "").lower() == "delivery-status"


def _returned_ids(report) -> list[str]:
    """The message ids of the Message-ID headers of the messages that a delivery report returns, whole or by their headers alone:
    of the report's own parts only, and of a returned message only its own headers."""
    found = []
    for part in report.iter_parts():
        if part.get_content_type() == "message/rfc822":
            payload = part.get_payload()
            returned = payload[0] if isinstance(payload, list) and payload else None
        elif part.get_content_type() == "text/rfc822-headers":
            returned = BytesHeaderParser(policy=policy.default).parsebytes(part.get_payload(decode=True) or b"")
        else:
            continue
        if returned is not None:
            found += MESSAGE_ID.findall(" ".join(str(value) for value in returned.get_all("Message-ID") or []))
    return found


def _reported(mail) -> str | None:
    """What a delivery report in the standard form says it is (kind_of): "bounce" when an Action field of its delivery-status part
    is "failed", "auto" when each of them is one of NO_FAILURE; None for an e-mail that is no such report, and for a report without
    an Action that can be read or with one that is not known."""
    if not _is_report(mail):
        return None
    actions = [action for part in mail.iter_parts() if part.get_content_type() == "message/delivery-status" for action in _actions(part)]
    if "failed" in actions:
        return "bounce"
    return "auto" if actions and all(action in NO_FAILURE for action in actions) else None


def _actions(part) -> list[str]:
    """The values of the Action fields of a delivery-status part, in lower case: the part is a row of blocks of fields, one for the
    message and one for each recipient, which the parser gives as messages."""
    blocks = part.get_payload()
    if not isinstance(blocks, list):
        return [action.strip().lower() for action in re.findall(r"(?im)^action:([^\r\n]*)", str(blocks))]
    return [str(value).strip().lower() for block in blocks if hasattr(block, "get_all") for value in block.get_all("Action") or []]


class _Wait(NamedTuple):
    """The questions of a messages/ folder and where each stands (_wait)."""
    questions: list[SentRecord]                  # in the order sent
    settled: set[str]                            # the ids of those an escalation covers
    answered: set[str]                           # the ids of those a reply belongs to
    returned: set[str]                           # the ids of those a bounce belongs to and no reply

    def open(self) -> list[SentRecord]:
        return [question for question in self.questions if question.message_id not in self.settled | self.answered | self.returned]

    def bounced(self) -> list[SentRecord]:
        return [question for question in self.questions if question.message_id in self.returned - self.settled]


def _wait(folder: Path, working_days: int) -> _Wait:
    """The questions of a messages/ folder, in the order sent (_sent_questions), with the ids of those an escalation covers, of those
    a reply belongs to and of those a bounce belongs to and no reply: a question that has a reply of its own is answered, whatever
    bounce names it besides.

    An escalation (a line of escalated.jsonl) covers the question it names and the questions sent before it whose own wait, of
    `working_days`, had ended at the time of the escalation: a later question's bounce ends no wait that still runs.

    A reply (a file of replies/) belongs to the first of the ids it names (named_ids) that is a question of the folder: the question
    its In-Reply-To names, else the last one its References names, else the one a delivery report returns. When an escalation
    covers that question, the reply ends no wait, also when it names a later question further on. A file that names no message at
    all (one put there by hand) belongs to the latest question sent before it was filed, by the time of its entry in the list
    "answers" of the case's audit record, else by the file's own time, and never to a question sent after it (a question sent
    within the same second as the filing counts as sent after it, since the times are kept to the second); one that names only
    other messages belongs to none. A bounce (a file of bounces/) belongs to its question in the same way; an automatic message
    (auto/) and a message of the aid's own side (own/) belong to none. The replies and the bounces are read only for a case that
    has a question no escalation covers. A filed e-mail that cannot be read at that moment raises OSError, so that it is never
    taken for an answer nor for none; one that cannot be read as an e-mail at all names nothing and belongs to none.

    A reply that names a reminder (a line of sent.jsonl of the template REMINDER) belongs to the questions the reminder is about
    (SentRecord.reminds), as the reply to the question itself would; the bounce of a reminder belongs to none. A question that a
    later question asks again after a bounce (SentRecord.resends) is settled by it."""
    questions = _sent_questions(folder / SENT_FILE)
    settled = _settled(questions, _escalations(folder / ESCALATED_FILE), working_days)
    if all(question.message_id in settled for question in questions):
        return _Wait(questions, settled, set(), set())
    answered = _belonging(folder, REPLIES, questions, _reminders(folder / SENT_FILE))
    return _Wait(questions, settled, answered, _belonging(folder, BOUNCES, questions) - answered)


def _settled(questions: list[SentRecord], escalations: list[_Escalation], working_days: int) -> set[str]:
    """The ids of the questions that the escalations cover (_wait): those a line names as covered, or, for a line of older data
    that names none, the cover worked out with the wait of `working_days` (_covered); and those that a later question asks again
    after their bounce (SentRecord.resends)."""
    settled: set[str] = set()
    for escalation in escalations:
        if escalation.covers is not None:
            settled.update(escalation.covers)
        elif escalation.message_id in {question.message_id for question in questions}:
            settled.update(_covered(questions, escalation.message_id, datetime.fromisoformat(escalation.at), working_days))
    settled.update(question.resends for question in questions if question.resends)     # a bounced question that was sent once more
    return settled


def _covered(questions: list[SentRecord], message_id: str, at: datetime, working_days: int) -> list[str]:
    """The ids of the questions an escalation of the question message_id at `at` covers, in the order sent: the questions sent
    before it whose own wait, of `working_days`, had ended at that time, then the question itself."""
    number = next((number for number, question in enumerate(questions) if question.message_id == message_id), None)
    if number is None:
        return [message_id] if message_id else []
    return [earlier.message_id for earlier in questions[:number]
            if _past(at, _deadline(datetime.fromisoformat(earlier.sent_at), working_days))] + [message_id]


def _belonging(folder: Path, kind: str, questions: list[SentRecord], reminders: dict[str, list[str]] | None = None) -> set[str]:
    """The ids of the questions that the e-mails of the folder `kind` (REPLIES or BOUNCES) of a messages/ folder belong to (_wait).
    `reminders` maps the message id of each reminder to the questions it is about (_reminders): an e-mail whose first id that is a
    question or a reminder names a reminder belongs to those questions; the caller gives them for replies only."""
    found: set[str] = set()
    if not (folder / kind).is_dir():
        return found
    known, filed_at, reminders = {question.message_id for question in questions}, None, reminders or {}
    for path in sorted((folder / kind).iterdir()):
        if not path.is_file():
            continue
        try:
            named = named_ids(path)
        except (ValueError, LookupError):
            continue
        if named:
            question = next((name for name in named if name in known or name in reminders), None)
            if question in reminders and question not in known:      # a reply to a reminder: it answers the questions it reminds of
                found.update(reminded for reminded in reminders[question] if reminded in known)
                question = None
        else:
            filed_at = _filing_times(folder) if filed_at is None else filed_at
            filed = _filed(path, filed_at.get((kind, path.name)))    # to the second, as a question's own time: only a question sent
            question = next((question.message_id for question in reversed(questions)      # in an earlier second was sent before it
                             if _past(filed, datetime.fromisoformat(question.sent_at))), None)
        if question is not None:
            found.add(question)
    return found


def _filing_times(folder: Path) -> dict[tuple[str, str], str]:
    """When the answers of a case were filed, by the folder each was filed under and its file name: the entries of the list
    "answers" of the case's audit record (file_answer of aid/pipeline.py); none when the record cannot be read."""
    try:
        record = json.loads((folder.parent / AUDIT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    answers = record.get("answers") if isinstance(record, dict) else None
    return {(str(answer.get("filed_under")), str(answer.get("file"))): str(answer.get("at"))
            for answer in (answers if isinstance(answers, list) else []) if isinstance(answer, dict)}


def _filed(path: Path, noted: str | None) -> datetime:
    """When a filed e-mail came into its folder, to the second: the time the audit noted, else the file's own time (when it was
    last changed)."""
    try:
        return datetime.fromisoformat(noted or "").replace(microsecond=0)
    except ValueError:
        return datetime.fromtimestamp(path.stat().st_mtime).replace(microsecond=0)


def _sent_questions(path: Path) -> list[SentRecord]:
    """The questions of a sent.jsonl in the order sent (a message of an ASK template; a reapproval never counts), read from the end
    of the file. A damaged line on the way to the latest question raises ValueError (a pydantic ValidationError); one before it ends
    the reading there, so that the questions before a damaged line wait no longer."""
    found: list[SentRecord] = []
    for line in reversed(path.read_bytes().split(b"\n")):
        if not line.strip():
            continue
        try:
            record = SentRecord.model_validate_json(line)
        except ValueError:
            if not found:
                raise
            break
        if record.template in QUESTIONS:
            found.append(record)
    return found[::-1]


def pending_asks(cases_root: Path, now: datetime, working_days: int) -> list[str]:
    """The ids of the cases a question of which has its wait ended at now (ended_waits), each once, in the order of their folders; a
    case whose files cannot be read is left out, and ended_waits names it."""
    return list(dict.fromkeys(wait.case_id for wait in ended_waits(cases_root, now, working_days)[0]))


def sent_questions(folder: Path) -> list[SentRecord]:
    """The questions of a case's messages/ folder in the order they were sent: the messages of sent.jsonl of a template of QUESTIONS (a
    re-approval request and a reminder never count), read from the end of the file as _sent_questions reads them. A file that cannot
    be read raises OSError or ValueError."""
    return _sent_questions(folder / SENT_FILE)


class DueReminder(NamedTuple):
    """A case whose questions are due a reminder (due_reminders)."""
    case_id: str
    questions: list[SentRecord]                  # its questions that wait for an answer, in the order sent: the latest decides the address


def halfway(sent_at: datetime, working_days: int) -> datetime:
    """The moment at which half of a wait of `working_days` working days has passed for a question sent at sent_at. It is counted as
    the wait is (_deadline): the whole working days of half the wait, Saturday and Sunday skipped, at the same time of day; and
    for an odd number of days half a working day more, twelve hours. A moment that falls on a Saturday or a Sunday counts from the
    Monday, at the same time of day. Sent on Thursday at 9:00, a wait of three working days ends on Tuesday at 9:00 and its half is
    Friday at 21:00; a wait of one working day ends on Friday at 9:00 and its half is Thursday at 21:00.

    The moment is always before the deadline of the wait (second reading of package P31). Half a wait of one working day for a question
    sent on a Saturday or a Sunday counts from the Monday, which is the deadline's own day and falls after it (sent on Saturday at 9:00
    the wait ends on Monday at 9:00 and half of it would be Monday at 21:00), so that no reminder could ever be due. When the moment
    would not be before the deadline it is the start of the first working day instead, Monday at 0:00, which is before the deadline
    (Monday at 9:00) and as early as a reminder can go once the weekend is over; the reminder then goes at the first pass after
    midnight. Only a question sent on a Saturday or a Sunday at exactly 0:00 with a wait of one working day has no working time
    before its deadline (Monday at 0:00): for it the moment is the deadline itself, and no reminder is due, since a reminder is due
    only after the moment and before the deadline. The reminder is a courtesy, and none is better than one that comes with the
    deadline."""
    off = getattr(working_days, "off", frozenset())
    deadline = _deadline(sent_at, working_days)
    moment = _deadline(sent_at, working_days // 2, off)
    if working_days % 2:
        moment += timedelta(hours=12)
        while moment.weekday() >= 5 or moment.date() in off:
            moment += timedelta(days=1)
    if moment < deadline:
        return moment
    start = sent_at.replace(hour=0, minute=0, second=0, microsecond=0)       # the start of the first working day on or after the sending
    while start.weekday() >= 5 or start.date() in off:
        start += timedelta(days=1)
    return start if sent_at <= start < deadline else deadline


def due_reminders(cases_root: Path, now: datetime, working_days: int, waiting: Callable[[str], bool] | None = None) -> list[DueReminder]:
    """The cases under cases_root whose questions are due a reminder at now, with the wait of `working_days`, in the order of the case
    folders. A case is due one when the latest of its questions that wait for an answer (no reply, no bounce, no escalation that
    covers it; _wait) has passed half its wait (halfway) and has not passed its deadline, and no reminder was tried for that question
    yet (_reminded): a reminder that could not be sent counts as tried, so that it is not tried at every pass. The reminder is about
    all the questions of the case that wait. A case whose files cannot be read is passed over, escalate_pending names it. `waiting`,
    when given, is asked about a case (by its id) before anything of the case is read, and a case it denies is passed over."""
    due = []
    for path in sorted(Path(cases_root).glob(f"*/{MESSAGES}/{SENT_FILE}")):
        folder, case_id = path.parent, path.parent.parent.name
        if waiting is not None and not waiting(case_id):
            continue
        try:
            silent = _wait(folder, working_days).open()
            if not silent:
                continue
            sent_at = datetime.fromisoformat(silent[-1].sent_at)
            if not _past(now, halfway(sent_at, working_days)) or _past(now, _deadline(sent_at, working_days)):
                continue
            if silent[-1].message_id in _reminded(folder):
                continue
        except (OSError, ValueError):
            continue
        due.append(DueReminder(case_id, silent))
    return due


def record_follow_up(case: Case, line: dict) -> None:
    """Add a line to messages/follow_up.jsonl, creating the folder and the file on first use: what was done to follow a message up
    (the setting follow_up_messages), as aid/pipeline.py makes the line. The case's audit record lists the same line."""
    _append_line(case.root / MESSAGES / FOLLOW_UP_FILE, json.dumps(line, ensure_ascii=False))


def _follow_up_lines(folder: Path) -> list[dict]:
    """The lines of a case's messages/follow_up.jsonl; none when the file does not exist, and a line that cannot be read is passed
    over."""
    path = folder / FOLLOW_UP_FILE
    if not path.exists():
        return []
    lines = []
    for text in path.read_bytes().split(b"\n"):
        try:
            line = json.loads(text) if text.strip() else None
        except ValueError:
            continue
        if isinstance(line, dict):
            lines.append(line)
    return lines


def _reminders(path: Path) -> dict[str, list[str]]:
    """The questions each reminder of a sent.jsonl is about, by the message id of the reminder (SentRecord.reminds). A line that
    cannot be read is passed over, and the file is read for a line that holds the word of the template only."""
    found: dict[str, list[str]] = {}
    for line in path.read_bytes().split(b"\n"):
        if b'"reminder"' not in line:
            continue
        try:
            record = SentRecord.model_validate_json(line)
        except ValueError:
            continue
        if record.template == REMINDER and record.reminds:
            found[record.message_id] = record.reminds
    return found


def _reminded(folder: Path) -> set[str]:
    """The ids of the questions that a reminder was tried for: those that a reminder of sent.jsonl is about, and those that a line of
    follow_up.jsonl of the kind "reminder" names (a reminder that could not be sent has no line in sent.jsonl)."""
    reminded = {question for reminds in _reminders(folder / SENT_FILE).values() for question in reminds}
    for line in _follow_up_lines(folder):
        if line.get("kind") == "reminder" and isinstance(line.get("questions"), list):
            reminded.update(question for question in line["questions"] if isinstance(question, str))
    return reminded


def record_escalation(case: Case, reason: str, at: datetime, message_id: str | None = None, working_days: int | None = None,
                      line: dict | None = None) -> dict:
    """Note in messages/escalated.jsonl that the wait for a question ended in review, and why: ended_waits does not give that question
    again. The line is `line` when given (as escalation_line made it), else escalation_line's of the other arguments. Returns the
    line as written."""
    made = _Escalation.model_validate(line if line is not None else escalation_line(case, reason, at, message_id, working_days))
    _append_line(case.root / MESSAGES / ESCALATED_FILE, made.model_dump_json())
    return made.model_dump(mode="json")


def escalation_line(case: Case, reason: str, at: datetime, message_id: str | None = None, working_days: int | None = None) -> dict:
    """The line of escalated.jsonl of an escalation of a question at `at`, for this reason: {"case_id", "message_id", "reason",
    "at", "covers", "decisions"}. The question is message_id, else the case's latest question. Given the wait of the moment
    (`working_days`), the line names the questions the escalation covers (ruling C3 of the clean-up of Task 44: the question and
    the earlier ones whose own wait had ended by then), so that a later change of the wait changes no cover; without it the line
    names none ("covers" left out), as a line of older data, and its cover is worked out when it is read. "decisions" is the
    number of the last line of the buyer's decisions file at that moment (decision_lines; left out when it cannot be read). A
    damaged line of sent.jsonl on the way to the latest question raises ValueError, as for _sent_questions."""
    sent = case.root / MESSAGES / SENT_FILE
    questions = _sent_questions(sent) if sent.exists() else []
    if message_id is None:
        message_id = questions[-1].message_id if questions else ""
    covers = _covered(questions, message_id, at, working_days) if working_days is not None else None
    return _Escalation(case_id=case.case_id, message_id=message_id, reason=reason, at=at.isoformat(), covers=covers,
                       decisions=decision_lines(case.root)).model_dump(mode="json")


def decision_lines(root: Path) -> int | None:
    """The number of the last line of the case folder's decisions file (DECISIONS) that holds anything, counted as the review page
    counts them (aid/review/app.py, _decision_log): 0 for a file that is missing or holds nothing, None for one that cannot be
    read. The file is only ever added to, so a decision on a later line was made after this moment."""
    try:
        lines = (Path(root) / DECISIONS).read_bytes().split(b"\n")
    except FileNotFoundError:
        return 0
    except OSError:
        return None
    return next((number for number in range(len(lines), 0, -1) if lines[number - 1].strip()), 0)


def question_ends(folder: Path) -> dict[str, int]:
    """For each question of a case's messages/ folder whose end was noted with the number of lines the buyer's decisions file
    held then (decision_lines): that number, of its earliest such end. A question ends with an escalation that covers it (a line of
    escalated.jsonl with "decisions"; one that names no cover ends only the question it names) and with a reply filed for it (an
    entry of the list "answers" of the case's audit record with "filed_under" replies and "decisions", file_answer of
    aid/pipeline.py; a reply that names a reminder ends the questions the reminder is about). A decision on a later line was made
    after the question ended (aid/review/close.py, ruling C1 of the clean-up of Task 44). An escalations file that cannot be read
    raises as for _wait; an audit record that cannot be read gives no answers."""
    ends: dict[str, int] = {}

    def noted(message_id, number) -> None:
        if isinstance(message_id, str) and isinstance(number, int) and not isinstance(number, bool):
            ends[message_id] = min(number, ends.get(message_id, number))
    for escalation in _escalations(folder / ESCALATED_FILE):
        for message_id in escalation.covers if escalation.covers is not None else [escalation.message_id]:
            noted(message_id, escalation.decisions)
    try:
        record = json.loads((folder.parent / AUDIT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        record = None
    reminders = _reminders(folder / SENT_FILE) if (folder / SENT_FILE).exists() else {}
    answers = record.get("answers") if isinstance(record, dict) else None
    for answer in answers if isinstance(answers, list) else []:
        if isinstance(answer, dict) and answer.get("filed_under") == REPLIES:
            named = answer.get("message_id")
            for message_id in (reminders.get(named, [named]) if isinstance(named, str) else [named]):      # a reply to a reminder
                noted(message_id, answer.get("decisions"))
    return ends


def _deadline(sent_at: datetime, working_days: int, off: Collection[date] | None = None) -> datetime:
    """The end of the wait: sent_at plus the working days, Saturday and Sunday skipped, and the days of `off` (dates; the days that do not
    count, see aid/messaging/working_days.py), at the same time of day. `off` is the one the wait carries when it is not given: a
    WaitDays (wait_days(settings)) holds the days of the setting non_working_days, and a plain number holds none. Sent on Friday 20 November at
    16:00 with 3 working days, the deadline is Wednesday 25 November at 16:00; sent on Tuesday 22 December 2026 with 3 working days and
    25 and 26 December off, it is Monday 28 December at the same time (23 and 24 December count, then Saturday and Sunday, then 28 December)."""
    off = getattr(working_days, "off", frozenset()) if off is None else off
    deadline, left = sent_at, int(working_days)
    while left > 0:
        deadline += timedelta(days=1)
        if deadline.weekday() < 5 and deadline.date() not in off:              # Monday to Friday, and no day of `off`
            left -= 1
    return deadline


def _past(now: datetime, deadline: datetime) -> bool:
    """Whether now is past the deadline. A time without a zone is local time, so that one with a zone and one without compare."""
    if (now.utcoffset() is None) != (deadline.utcoffset() is None):
        now, deadline = now.astimezone(), deadline.astimezone()
    return now > deadline


def _escalations(path: Path) -> list[_Escalation]:
    """The escalations of a case (escalated.jsonl); none when the file does not exist. A damaged line raises ValueError."""
    if not path.exists():
        return []
    return [_Escalation.model_validate_json(line) for line in path.read_bytes().split(b"\n") if line.strip()]


def _bounce(subject: str, sender: str) -> bool:
    return bool(BOUNCE_SUBJECT.match(subject) or BOUNCE.search(sender))


def _holds_files(folder: Path) -> bool:
    return folder.is_dir() and any(path.is_file() for path in folder.iterdir())


def _append_line(path: Path, line: str) -> None:
    """Add the line at the end of the file, creating the file and its folder on first use. When the file does not end with a newline
    (a crash cut its last line off), the line starts a line of its own, as in the write log."""
    data = line.encode("utf-8") + b"\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    for wait in (*patient_replace.WAITS, None):  # another program (a virus scanner, a sync client) may hold the file for a moment
        try:
            with open(path, "ab+") as f:
                if f.seek(0, os.SEEK_END) > 0:
                    f.seek(-1, os.SEEK_END)
                    if f.read(1) != b"\n":
                        data = b"\n" + data
                f.write(data)                    # the file is opened for appending, so this goes to its end
                sync(f)                          # on the disk before the call returns: a power cut loses no line that was said written
            return
        except PermissionError:
            if wait is None:
                raise
            patient_replace.sleep(wait)
