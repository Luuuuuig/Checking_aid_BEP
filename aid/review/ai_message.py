"""The messages that closing a case sends, as the review page shows them before the close: in the place of the points (view_html), where the
foot of the case opens them. Under the message stand the presses on its text: "Bericht aanpassen", with which the buyer writes it himself
(aid/messaging/own_text.py), the one that has the AI service write it (aid/messaging/ai_text.py), and "Standaardtekst", which takes either back;
and one line that says which text it is.

Rules. Nothing is asked of the service before the press on "Laat de AI-dienst dit schrijven". A press asks once, checks, and keeps
the answer in the case's folder; what the preview shows is read from there, with the fixed message (ai_text.shown), so that the preview and
the close choose by the same code. The page says before the close when the text it showed no longer goes (the points changed). No text of
the service's errors is shown: the reason is in the record. Every text from the case or the service is escaped. A fault shows nothing extra:
the preview is then the fixed one."""
import os
from collections.abc import Mapping
from datetime import datetime
from html import escape
from typing import NamedTuple

from aid.case import Case
from aid.messaging import Message, ai_text, own_text
from aid.pipeline import Deps
from aid.readers import exploration, stand_in
from aid.readers.llm_client import LlmRequest, LlmResponse, ReaderError
from aid.review.close import Outgoing, outgoing_messages
from aid.review.i18n import STRINGS
from aid.review.layout import back, notice
from aid.settings import Settings

_STATES = {"ai": "ai_note", "refused": "ai_refused", "stale": "ai_stale", "declined": "ai_declined", "own": "own_note", "own_stale": "own_stale"}


class Presses(NamedTuple):
    """Which presses stand under the message now."""
    edit: bool                                   # the buyer writes the text himself: there is one message, and he is not writing it already
    write: bool                                  # the AI service writes it (offered)
    standard: bool                               # back to the standard text: another one goes now


class PageWriter:
    """The writer of the review page of this PC: the client that reads documents today (build_deps of aid/runner.py), built at the first
    press for the settings as they are then. `available` says, without building anything, whether the settings name a reader that asks a
    service; the parser and a reader without its tenant do not."""

    def __init__(self, environ: Mapping[str, str] | None = None):
        self.environ = os.environ if environ is None else environ
        self.settings: Settings | None = None

    def available(self, settings: Settings) -> bool:
        """Whether the reader of the settings asks a service."""
        return settings.reader in exploration.SERVICES or (settings.reader == "llm" and (
            stand_in.active(self.environ) or bool(settings.ms_tenant_id and settings.ms_client_id)))

    def with_settings(self, settings: Settings) -> "PageWriter":
        """The writer for these settings (the page's Deps carry the settings of the moment)."""
        self.settings = settings
        return self

    def __call__(self, request: LlmRequest) -> LlmResponse:
        """Send the request through the client of build_deps; ReaderError when the settings name no reader that asks a service."""
        from aid.runner import build_deps
        if self.settings is None or not self.available(self.settings):
            raise ReaderError("no service reads documents with these settings")
        writer = build_deps(self.settings, self.environ).message_writer
        if writer is None:
            raise ReaderError("no service reads documents with these settings")
        return writer(request)


def on(settings: Settings) -> bool:
    """Whether a kept text of the AI service can go out with these settings (ai_text.for_close)."""
    return bool(settings.ai_messages and settings.plain_messages)


def offered(deps: Deps, case: Case) -> bool:
    """Whether the page offers the text of the service for the case: ai_messages on, a writer that asks a service, and a confirmation to send
    as the document of the request."""
    writer = deps.message_writer
    if writer is None or not on(deps.settings) or ai_text.document_of(case) is None:
        return False
    available = getattr(writer, "available", None)
    return bool(available(deps.settings)) if available is not None else True


def _writer(deps: Deps):
    """The writer of the Deps, made for their settings when it is the page's own."""
    writer = deps.message_writer
    return writer.with_settings(deps.settings) if isinstance(writer, PageWriter) else writer


def _shown(case: Case, one: Outgoing, deps: Deps) -> ai_text.Shown:
    """What goes of a message now: the text of the buyer where he wrote one for these points (the state "own"), else that of the AI service
    where it goes, else the standard one; "own_stale" when the buyer wrote one for other points."""
    written = ai_text.Shown(one.message, "fixed", "", "none")
    if on(deps.settings):
        facts, frame = ai_text.basis(one.items, one.po_number, one.supplier, deps.settings)
        written = ai_text.shown(case, one.message, facts, frame)
    own = own_text.chosen(case, one.message, written.message)
    if own.state == "own":
        return ai_text.Shown(own.message, "buyer", "the buyer wrote the text himself", "own")
    return written if own.state == "none" or written.state == "ai" else written._replace(state="own_stale")     # he had it written since


def _body(chosen: ai_text.Shown, strings: dict[str, str]) -> str:
    """The text of a message as HTML: escaped, and what the AI service wrote marked (a background with a border, and words for a screen
    reader that say where it starts and ends)."""
    if not chosen.marked:
        return escape(chosen.message.body)
    return "".join(f'<mark class="ia-ai-part"><span class="ia-sr">{escape(strings["ai_part_start"])} </span>{escape(text)}'
                   f'<span class="ia-sr"> {escape(strings["ai_part_end"])}</span></mark>' if written else escape(text) for text, written in chosen.marked)


def chosen(case: Case, deps: Deps, outgoing: list[Outgoing]) -> list[tuple[Outgoing, ai_text.Shown]]:
    """Each message a close would send with what goes of it now (_shown)."""
    return [(one, _shown(case, one, deps)) for one in outgoing]


def message_html(one: Outgoing, message: Message, body: str, language: str, note: str = "") -> str:
    """A message that closing the case sends: to whom, its subject and its text as the supplier gets them (`body`, HTML), and a line on that
    text. Its name for a screen reader is "Bericht dat bij afsluiten naar <supplier> gaat"."""
    strings = STRINGS[language]
    return (f'<article class="ia-outgoing" aria-label="{escape(strings["outgoing_summary"].format(supplier=one.supplier), quote=True)}">'
            f'<p class="ia-outgoing-to">{escape(strings["message_to"])} {escape(", ".join(message.to))}</p><p class="ia-outgoing-subject">'
            f'<span class="ia-sr">{escape(strings["outgoing_subject"])}: </span>{escape(message.subject)}</p>'
            f'<div class="ia-reply-text">{body}</div>{note}</article>')


def view_html(messages: list[str], language: str, opened: int = 0) -> str:
    """The messages of a case in the place of its points, with the way back above them. `opened` is a number of its own for each close that was
    held because the buyer had not seen the text as it goes: the script of the page then opens this view by itself, once for each number, and
    a notice says why. "" for no message."""
    if not messages:
        return ""
    strings = STRINGS[language]
    return (f'<div class="ia-messages"{f" data-open={chr(34)}{int(opened)}{chr(34)}" if opened else ""}>{back(escape(strings["message_back"]), act="case-points")}'
            f'{notice("attention", escape(strings["message_new"])) if opened else ""}{"".join(messages)}</div>')


def not_the_text(picked: list[tuple[Outgoing, ai_text.Shown]]) -> bool:
    """Whether the standard text goes where the buyer wrote another or had the AI service write one: it was refused, or the points changed
    since."""
    return any(shown.state in ("refused", "stale", "own_stale") for _, shown in picked)


def own_overtaken(case: Case, picked: list[tuple[Outgoing, ai_text.Shown]]) -> str:
    """A mark of the text that goes in the place of the buyer's own, which was written for other points: the close is held once for each such
    mark (carried_out of aid/review/page.py). "" when no text of the buyer was overtaken."""
    return next((own_text.digest_of(shown.message) for _, shown in picked if shown.state == "own_stale"), "")


def _kept_html(case: Case, strings: dict[str, str]) -> str:
    """The buyer's own text that no longer goes, folded under the message, for copying."""
    kept = own_text.read(case)
    if kept is None:
        return ""
    return (f'<details class="ia-own-kept"><summary>{escape(strings["own_kept"])}</summary><p class="ia-outgoing-subject">{escape(kept["subject"])}</p>'
            f'<div class="ia-reply-text">{escape(kept["body"])}</div></details>')


def preview(case: Case, deps: Deps, language: str, outgoing: list[Outgoing] | None = None, opened: int = 0,
            picked: list[tuple[Outgoing, ai_text.Shown]] | None = None) -> str:
    """The view of the messages that closing sends, each with the text that goes and the one line that says which text it is; under a message
    that took the place of the buyer's own text that text, for copying."""
    strings = STRINGS[language]
    if picked is None:
        picked = chosen(case, deps, outgoing_messages(case, deps) if outgoing is None else outgoing)
    parts = []
    for one, shown in picked:
        note = f'<p class="ia-ai-note">{escape(strings[_STATES[shown.state]])}</p>' if shown.state in _STATES else ""
        parts.append(message_html(one, shown.message, _body(shown, strings), language, note)
                     + (_kept_html(case, strings) if own_text.chosen(case, one.message, one.message).state == "stale" else ""))
    return view_html(parts, language, opened)


def presses(case: Case, deps: Deps, outgoing: list[Outgoing]) -> Presses:
    """Which presses stand under the message. The one that asks the AI service does not while the text of the buyer goes, which it would put
    aside, and not without facts for any message."""
    states = {_shown(case, one, deps).state for one in outgoing}
    asked = offered(deps, case) and any(ai_text.basis(one.items, one.po_number, one.supplier, deps.settings)[0] is not None for one in outgoing)
    return Presses(len(outgoing) == 1, asked and "own" not in states, bool(states & {"ai", "own"}))


def write(case: Case, deps: Deps, now: datetime) -> None:
    """The press: ask the service for each message of the preview, once, and keep what came. Never raises."""
    try:
        for one in outgoing_messages(case, deps):
            facts, frame = ai_text.basis(one.items, one.po_number, one.supplier, deps.settings)
            if facts is None:
                continue
            ai_text.write_message(case, facts, frame, _writer(deps), deps.settings.po_number_pattern, now)
    except Exception:
        return


def own_fields(case: Case, deps: Deps) -> tuple[str, str, str] | None:
    """What the fields of "Bericht aanpassen" open with: the subject and the text that would go now, and the mark of the standard message they
    are written from, which own_save asks for. None when there is no message, or more than one."""
    picked = chosen(case, deps, outgoing_messages(case, deps))
    if len(picked) != 1:
        return None
    [(one, shown)] = picked
    return shown.message.subject, shown.message.body, own_text.digest_of(one.message)


def own_save(case: Case, deps: Deps, subject: str, body: str, of: str, now: datetime, language: str) -> str:
    """The press on "Opslaan" under those fields: the text of the buyer is kept for the message that it was written from. "" when it is, else why
    not, in the language: the message became another one meanwhile, a field that cannot be taken, or a folder that cannot be written. A text
    that says what goes already changes nothing (that of the AI service stays the service's), and the standard text is the press on
    "Standaardtekst"."""
    strings = STRINGS[language]
    try:
        picked = chosen(case, deps, outgoing_messages(case, deps))
        if len(picked) != 1 or own_text.digest_of(picked[0][0].message) != of:
            return strings["own_changed"]
        [(one, shown)] = picked
        wrong = own_text.fault(subject, body, one.message)
        if wrong is not None:
            return strings[f"own_fault:{wrong}"].format(words=own_text.kept_words(one.message))
        if own_text.same(shown.message, subject, body):
            return ""
        if own_text.same(one.message, subject, body):
            standard(case, now)
            return ""
        own_text.save(case, one.message, subject, body, now)
    except Exception as error:
        return strings["own_failed"].format(code=type(error).__name__)
    return ""


def standard(case: Case, now: datetime) -> None:
    """The press on "Standaardtekst": the text of the buyer goes no more, and neither does that of the AI service."""
    own_text.decline(case, now)
    ai_text.decline(case)
