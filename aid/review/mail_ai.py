"""The settings sections "Postvak" and "Documenten lezen" (design of 22 December 2026, sections 6.1 and 6.2) as HTML, made from facts only:
how mail comes in and goes out, the page that links a Microsoft mailbox, the four ways to read a document, and the steps of each. It
imports neither the page library nor a file of the assistant, so that it is tested on its own (aid/tests/test_view_settings.py).

aid/review/page.py gathers the facts (MailFacts, ReadFacts) from the settings file, the token cache of this PC and the files of the
assistant, never from Microsoft, and draws the parts again after each save, each sign-in and at the page's timer. What the buyer looks at
is no fact: which way, which step he changes and whether the page "Koppelen" is open is kept in the browser by the script of
aid/review/view_settings.py, so that looking at something never waits for the server and never changes a setting. The script knows
the facts by the marker that stands in the head of each section (marker): the steps with whether each is done, the way in use, and the
values that the settings file holds, which "Annuleren" puts back.

A step is done, open or still to come. The first step that is not done is the open one, so that at most one shows its fields; a done one is
a single line with its value and "Wijzigen". When the way in use fails, the step that failed is no longer done, so that it opens again.

Every text stands in both languages (both of aid/review/layout.py), and what a press does is the data-act of its button:
  view:connect, view:overview       opens the page that links a mailbox, and goes back
  way:<way>                         shows a way of reading
  edit:<step>, cancel:<step>        opens a done step to change it, and closes it with the values of the settings file
  press:<name>                      presses the hidden button of the page with the class ia-c-<name>
  use:<way>                         makes the choice "Documenten lezen met", which tests the service first
  copy                              copies the code of the browser extension
"""
import html
import json
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from aid.connections.microsoft import COPILOT_SCOPES, MAIL_SCOPES
from aid.review import layout
from aid.review.i18n import STRINGS
from aid.review.layout import both, button, state_line, word
from aid.review.rail import LOUD, RailMark, mark_word, rail_marks
from aid.review.rows import ICONS

WAYS = ("parser", "llm", "azure_openai", "foundry")          # the readers of the settings, in the order they stand side by side
SERVICES = ("azure_openai", "foundry")                       # the two for made-up documents, each with an address and a key
SEND_ORDER = ("auto", "microsoft", "smtp", "file")           # the ways of sending, in the order of the choice
# What sending comes to now: through the mailbox, through the SMTP server, as a file, or nothing at all and why.
OUT = ("microsoft", "smtp", "file", "none_auto", "none_microsoft", "none_smtp", "none_password")
# The permissions that only the sign-in for Copilot asks for, in lower case as the token cache is read (granted of
# aid/connections/microsoft.py), and those that need an administrator's consent.
COPILOT_ONLY = frozenset(scope.lower() for scope in COPILOT_SCOPES) - {scope.lower() for scope in MAIL_SCOPES}
ADMIN_CONSENT = ("People.Read.All", "OnlineMeetingTranscript.Read.All", "ChannelMessage.Read.All", "ExternalItem.Read.All")

Spoken = Mapping[str, str]                                   # a text that stands ready in each language


class Trouble(NamedTuple):
    """A folder of the mailbox that the assistant cannot read though somebody is signed in, as it noted it."""
    kind: str                                    # "mailbox_error", the folder with confirmations, or "orders_error", that of the orders
    cause: str                                   # one of CAUSES of aid/review/attention.py
    since: str                                   # the time in words


class MailFacts(NamedTuple):
    """What "Postvak" tells."""
    ids: tuple[str, str] = ("", "")              # the two numbers of the app registration in the settings file
    account: str | None = None                   # the account that is signed in
    lapsed: bool = False                         # its sign-in has lapsed, and nobody signed in since the assistant noted it
    refused: Spoken | None = None                # why the protected store of the sign-in cannot be used on this PC
    folder: str | None = None                    # the folder with confirmations of the settings file, by its name
    folder_id: str = ""
    orders: str | None = None                    # the folder for purchase orders, by its name
    orders_id: str = ""
    mailbox: str = ""                            # the mailbox of the settings file; "" for the account's own
    pending: bool = False                        # a folder is chosen, and the assistant has not connected yet
    listed: bool = False                         # the folders of a mailbox have been fetched on this page
    listed_for: str = ""                         # that mailbox
    reads: Spoken = {}                           # the state of the mailbox in one sentence
    send_via: str = "auto"                       # the way of sending of the settings file
    out: str = "none_auto"                       # what sending comes to now, one of OUT
    filed: int = 0                               # the questions that stand ready as files, not sent
    failed: int = 0                              # the questions that could not be sent
    cause: str | None = None                     # why the last of those was not
    outbox: str = ""                             # the folder with the messages written as files
    code: str | None = None                      # the code of the browser extension
    known: bool = True                           # the files of the assistant could be read
    troubles: tuple[Trouble, ...] = ()           # what it cannot read, the confirmations first


class Down(NamedTuple):
    """Copilot failing as a whole, as the assistant noted it."""
    cause: str                                   # "sign_in", "unreachable", "code" or "other"
    code: str | None                             # the status code for "code"
    since: str                                   # the time in words


class ReadFacts(NamedTuple):
    """What "Documenten lezen" tells."""
    use: str = "parser"                          # the reader of the settings file, one of WAYS
    ids: tuple[str, str] = ("", "")
    account: str | None = None
    copilot_signed: bool = False                 # the sign-in holds the permissions of Copilot
    refused_store: Spoken | None = None          # why the protected store of the sign-in cannot be used on this PC
    stand_in: bool = False                       # a stand-in answers for Copilot (aid/readers/stand_in.py): no numbers, no sign-in
    fields: Mapping[str, Mapping[str, str]] = {}      # the settings of each service in the settings file, by field
    keys: frozenset[str] = frozenset()           # the services whose key is stored on this PC
    key_say: Mapping[str, Spoken] = {}           # what must be said of a key: that it is stored unprotected, or why it cannot be read
    test_mode: bool = False
    down: Down | None = None
    mended: bool = False                         # somebody signed in after the assistant noted that the sign-in had lapsed
    waiting: int = 0                             # the cases that wait for the service in use
    refused: int | None = None                   # the documents Copilot refused in the last days; 0 when it refused but none of these days


# --- small parts ---

def spoken(text: Spoken) -> str:
    """A text that stands ready in each language as both() writes one of aid/review/i18n.py."""
    return "".join(f'<span lang="{language}">{html.escape(text[language])}</span>' for language in STRINGS)


def marker(**facts) -> str:
    """The facts by which the page's script shows the steps, as data of an element that is never shown."""
    return f'<i class="ia-marker" hidden data-facts="{html.escape(json.dumps(facts, ensure_ascii=False, sort_keys=True))}"></i>'


def _of(key: str) -> str:
    """What a press belongs to, added to its words for a screen reader alone, where a press with the same words stands elsewhere too."""
    return f'<span class="ia-sr"> ({both(key)})</span>'


def press(key: str, act: str, of: str = "") -> str:
    """A press in words alone, without a chevron: it changes something in its place and opens no page. `of` is the text of its step (_of)."""
    return f'<button type="button" class="ia-go" data-act="{html.escape(act)}">{both(key)}{_of(of) if of else ""}</button>'


def question(key: str) -> str:
    """The "?" that opens a whole help text over the page (its script is that of the folds of aid/review/look.py)."""
    texts = "".join(f'<p lang="{language}">{html.escape(strings[key])}</p>' for language, strings in STRINGS.items())
    return (f'<details class="ia-more ia-question"><summary><span class="ia-q" aria-hidden="true">?</span>'
            f'<span class="ia-sr">{both("rules_more")}</span></summary>{texts}</details>')


def say(text: str, after: str = "") -> str:
    """A sentence of help, with what follows it on its line: a "?" or a press."""
    return f'<div class="ia-say"><p class="ia-text">{text}</p> {after}</div>'


def ends(*buttons: str) -> str:
    """The buttons of a step, in one row."""
    return f'<div class="ia-end">{"".join(buttons)}</div>'


def only(when: str, *parts: str) -> str:
    """Parts that show only in a state of the section, which the style rules tell by the class is-<when>."""
    return f'<div class="ia-only is-{when}">{"".join(parts)}</div>'


def _whole(*parts: str) -> str:
    """What stands in one block of the page, in both languages of which one shows."""
    return f'<div class="ia-both">{"".join(parts)}</div>'


def _done(text: str) -> str:
    """The value of a done step, with that it is done for a screen reader, which does not hear the check."""
    return f'{text}<span class="ia-sr">, {both("stair:ok")}</span>'


def _line(step: str, number: int, name: str, done: str = "", actions: str = "") -> str:
    return _whole(layout.step_line(step, number, name, _done(done or name), actions))


# --- Postvak ---

def mailbox_state(facts: MailFacts) -> str:
    """The state of the mailbox, one of MAILBOX_STATES of aid/review/rail.py: what stops the assistant from reading it comes first."""
    if facts.refused is not None:
        return "store"
    if not facts.folder:
        return "no_mailbox"
    if facts.lapsed:
        return "lapsed"
    if not facts.account:
        return "signed_out"
    if not facts.known:
        return "unknown"
    if facts.troubles:
        return "not_read" if facts.troubles[0].kind == "mailbox_error" else "orders_not_read"
    return "not_connected" if facts.pending else "connected"


def mail_done(facts: MailFacts) -> dict[str, bool]:
    """Which steps of the page that links a mailbox are done, in their order. A folder is chosen once the settings file holds it, and
    no folders of another mailbox were fetched since."""
    return {"app": all(facts.ids), "signed": bool(facts.account) and not facts.lapsed and facts.refused is None,
            "box": bool(facts.folder) and (not facts.listed or facts.listed_for.lower() == facts.mailbox.lower())}


def unsent_lines(facts: MailFacts) -> list[str]:
    """A line for each kind of question that did not go out: written as a file, with where it stands, or refused, with why."""
    lines = []
    if facts.filed:
        many = "one" if facts.filed == 1 else "many"
        lines.append(f'{both(f"mailview:filed_{many}", n=facts.filed)} {both(f"mailview:filed_do_{many}", folder=facts.outbox)}')
    if facts.failed:
        why = f"not_sent:{facts.cause}"
        lines.append(both(f'mailview:failed_{"one" if facts.failed == 1 else "many"}', n=facts.failed)
                     + (f" {both(why)}" if why in STRINGS["nl"] else ""))
    return lines


def _trouble(found: Trouble, facts: MailFacts) -> str:
    """What the assistant cannot read, since when and why, in the words of "Stand van de assistent"."""
    return f'{both(f"assistant_verdict:{found.kind}")}. {layout.trouble(found.kind, found.since, found.cause, facts.orders)}'


def mail_states(facts: MailFacts) -> list[tuple[str, str]]:
    """The lines under the title "Postvak", each with its tone: what stops the mailbox, and the questions that did not go out; with
    neither, how mail comes in and goes out now."""
    lines = []
    if facts.refused is not None:
        lines.append(("problem", both("mailview:state:store")))
    elif facts.lapsed:
        lines.append(("problem", both("settings_lapsed", account=facts.account or "")))
    elif facts.folder and not facts.account:
        lines.append(("problem", both("mailview:state:signed_out")))
    else:
        lines += [("problem", _trouble(found, facts)) for found in facts.troubles]
    lines += [("attention", text) for text in unsent_lines(facts)]
    if lines:
        return lines
    reads, out = spoken(facts.reads), both(f"mailview:out:{facts.out}")
    tone = "done" if mailbox_state(facts) == "connected" else "info"
    if facts.out in ("none_microsoft", "none_smtp", "none_password"):
        return [(tone, reads), ("attention", out)]
    return [(tone, f"{reads} {out}")]


def _folder(facts: MailFacts, reads: bool) -> str:
    """The folder the assistant reads, and whose it is; without `reads`, while it cannot be read, the folder alone."""
    whose = facts.mailbox or facts.account
    text = both(f'mailview:{"reads" if reads else "folder"}{"" if whose else "_own"}', folder=facts.folder, mailbox=whose or "")
    return f'{text} {both("mailview:orders", folder=facts.orders)}' if facts.orders and reads else text


def _said(mark: RailMark) -> str:
    """A state as the list of the sections says it: with an icon and a colour only while it asks for something."""
    text = spoken({language: mark_word(mark, strings) for language, strings in STRINGS.items()})
    return word(mark.tone if mark.tone in LOUD else "quiet", text)


def mail_head_html(facts: MailFacts, after: Sequence[object] = ()) -> str:
    """The head of "Postvak" with the two ways mail comes in, and the title of the choice how it goes out."""
    state = mailbox_state(facts)
    linked = bool(facts.folder)
    mark = rail_marks(mailbox=state, exact_set=0, exact_total=0, assistant="unknown")["koppelingen"]
    go = "mailview:again" if state in ("lapsed", "signed_out") else "stair:change" if linked else "mailview:link"
    rows = [layout.fact("folder", both("rail_state:watched_folder"), both("mailview:watched_say"), word("quiet", both("readview:in_use"))),
            layout.fact("mail", both("mailview:microsoft"),
                        _folder(facts, state in ("connected", "not_connected", "orders_not_read", "unknown")) if linked else both("mailview:reads_not"),
                        _said(mark) if linked else word("quiet", both("mailview:unlinked")), layout.link(both(go), act="view:connect"))]
    own = {".ia-f-tenant": facts.ids[0], ".ia-f-client": facts.ids[1]}
    held = {"app": own, "signed": {".ia-f-mailbox": facts.mailbox}, "box": {".ia-f-mailbox": facts.mailbox}}
    folders = {"folder": [facts.folder or "", facts.folder_id], "orders": [facts.orders or "", facts.orders_id]}
    return _whole(marker(steps={"connect": [[step, int(ok)] for step, ok in mail_done(facts).items()]}, send=facts.send_via, held=held,
                         folders=folders, listed=int(facts.listed), store=int(facts.refused is not None), lapsed=int(facts.lapsed),
                         after=list(after)),
                  layout.head(both("settings_connections"), "".join(state_line(*line) for line in mail_states(facts))),
                  f'<h3 class="ia-sub">{both("mailview:in")}</h3>', layout.facts(rows), f'<h3 class="ia-sub">{both("mailbox_row:send")}</h3>')


def connect_head_html(facts: MailFacts) -> str:
    """The head of the page that links a mailbox: the way back, the title, and what is wrong or what this page is for."""
    if facts.refused is not None:
        state = state_line("problem", both("settings_store_refused_see"))
    elif facts.lapsed:
        state = state_line("problem", both("settings_lapsed", account=facts.account or ""))
    elif facts.folder and not facts.account:
        state = state_line("problem", both("mailview:state:signed_out"))
    elif facts.troubles:
        state = "".join(state_line("problem", _trouble(found, facts)) for found in facts.troubles)
    else:
        state = say(_folder(facts, True) if facts.folder else both("mailview:connect_lead"), question("settings_intro"))
    title = both("mailview:microsoft" if facts.folder else "mailview:connect")
    return _whole(layout.back(both("settings_connections"), act="view:overview"), layout.head(title, state))


def mail_lines(facts: MailFacts) -> list[str]:
    """The lines of the three steps of the page that links a mailbox: app, signed, box."""
    return [_line("app", 1, both("stair:app"), "", press("stair:change", "edit:app", "stair:app")),
            _line("signed", 2, both("stair:signed"), both("settings_signed_in", account=facts.account or ""),
                  press("stair:change", "edit:signed", "stair:signed") + press("settings_sign_out", "press:sign_out")),
            _line("box", 3, both("stair:box"), both("stair:box_done", folder=facts.folder or ""),
                  press("stair:change", "edit:box", "stair:box") + press("stair:unlink", "press:unlink"))]


def folders_say_html(facts: MailFacts) -> str:
    """Over the two folder fields: whether the folders of the mailbox have been fetched, and the press that fetches them."""
    if facts.listed:
        return _whole(say(both("stair:folders_loaded"), press("stair:folders_again", "press:folders")))
    first = not facts.folder                              # then this is the one thing to do, and the fields wait for it (the script's data-first)
    return _whole(say(both("stair:folders_first" if first else "stair:folders_none"),
                      button(both("settings_folders"), act="press:folders", kind="primary" if first else "")))


def order_help_html() -> str:
    """The "?" at the field of the folder for purchase orders: its whole help text; the field itself carries the short one."""
    return _whole(question("settings_order_folder_help"))


def code_html(code: str | None) -> str:
    """The code of the browser extension, with a button that copies it."""
    held = (f'<div class="ia-code-row"><code class="ia-code" id="mail-code">{html.escape(code)}</code>'
            f'<button type="button" class="ia-btn" data-act="copy">{ICONS["copy"]}<span class="ia-copy-rest">{both("mailview:code_copy")}</span>'
            f'<span class="ia-copy-done">{both("mailview:code_copied")}</span></button>'
            f'<span class="ia-sr" role="status" id="mail-code-said"></span></div>'
            f'<p class="ia-text ia-copy-not" role="alert">{both("mailview:code_not_copied")}</p>' if code
            else f'<p class="ia-text">{both("mailview:code_none")}</p>')
    return _whole(f'<h3 class="ia-sub">{both("mailview:code")}</h3>', f'<p class="ia-text">{both("settings_extension_code_help")}</p>', held)


def _window(act: str) -> str:
    """What happens at a sign-in, and the way for a PC on which no window opens."""
    return say(both("stair:window"), press("settings_sign_in_code", act) + question("settings_browser_note"))


def _cancel(step: str) -> str:
    return only("changing", button(both("stair:cancel"), act=f"cancel:{step}", kind="quiet"))


# What never changes: the sentences and the buttons under the fields of each step of "Postvak", drawn once.
def send_say_html() -> str:
    """Under the choice how messages go out: what the chosen way does, and the save, which shows while the choice differs from the file."""
    says = "".join(f'<p class="ia-text" data-say="{value}">{both(f"settings_via:{value}")}</p>' for value in SEND_ORDER)
    return _whole(says, ends(button(both("mailview:send_save"), act="press:send_save", kind="primary")))


def mail_app_html() -> str:
    return _whole(say(both("stair:app_say")), ends(button(both("stair:ids_save"), act="press:mail_ids", kind="primary"), _cancel("app")))


def mail_signed_html() -> str:
    """A sign-in that lapsed is still on this PC, and the line that offers "Afmelden" is not there while the step is open."""
    return _whole(_window("press:sign_code"), ends(button(both("settings_sign_in"), act="press:sign_in", kind="primary"),
                                                   only("lapsed", button(both("settings_sign_out"), act="press:sign_out")), _cancel("signed")))


def mail_box_html() -> str:
    return _whole(ends(button(both("settings_save"), act="press:mail_save", kind="primary"),
                       button(both("settings_test"), act="press:mail_test"), _cancel("box")))


def mail_parts(facts: MailFacts, after: Sequence[object] = ()) -> list[str]:
    """Every part of "Postvak" that follows its facts, in the order in which aid/review/page.py draws them."""
    return [mail_head_html(facts, after), connect_head_html(facts), *mail_lines(facts), folders_say_html(facts), code_html(facts.code)]


# --- Documenten lezen ---

def _needs(way: str, facts: ReadFacts) -> list[str]:
    """What a service cannot read without and this PC does not hold, by the name of its field: its address and its model, which stand in
    the settings file, and its key."""
    held, place = facts.fields.get(way, {}), "azure_openai_endpoint" if way == "azure_openai" else "foundry_resource"
    there = {place: held.get(place) or held.get("foundry_base_url"), f"{way}_deployment": held.get(f"{way}_deployment"), "key": way in facts.keys}
    return [field for field, value in there.items() if not value]


def _lost(facts: ReadFacts) -> bool:
    """Whether Copilot fails because the sign-in must be made again: it has lapsed, or Copilot does not accept it."""
    return facts.down is not None and not facts.mended and (facts.down.cause == "sign_in" or facts.down.code == "401")


def reading(facts: ReadFacts) -> str:
    """How the reader of the settings fares, one of READING_STATES of aid/review/rail.py."""
    if facts.use == "llm":
        if facts.down is not None:
            return "works" if facts.mended else "down"
        if not facts.stand_in and not (all(facts.ids) and facts.copilot_signed):
            return "down"
        return "works" if facts.refused is None else "refused"
    if facts.use in SERVICES:
        return "no_key" if facts.use not in facts.keys else "down" if facts.waiting else "works"
    return "works"


def read_done(way: str, facts: ReadFacts) -> dict[str, bool]:
    """Which steps of a way are done, in their order. Of the way in use, the step that fails is not."""
    failing = facts.use == way and reading(facts) in ("down", "no_key")
    if way == "llm":
        signed = facts.stand_in or (facts.copilot_signed and not _lost(facts) and facts.refused_store is None)
        return {"app": facts.stand_in or all(facts.ids), "signed": signed, "swap": facts.use == way and not (failing and signed)}
    if way in SERVICES:
        return {way: not _needs(way, facts) and not failing, "swap": facts.use == way}
    return {}


def _name(way: str) -> dict[str, str]:
    return {language: strings[f"readview:name:{way}"] for language, strings in STRINGS.items()}


def read_state(facts: ReadFacts) -> tuple[str, str]:
    """The line under the title "Documenten lezen", with its tone: how documents are read now, or what is wrong and how many cases wait."""
    name, state = _name(facts.use), reading(facts)
    if facts.use == "parser":
        return "done", both("readview:now:parser")
    if facts.use == "llm" and facts.down is not None and facts.mended:
        return "info", both("readview:signed_again")
    if state == "no_key":
        return "problem", both("readview:no_key", service=name)
    if state == "refused":
        return "attention", both("reader_state:refused", n=facts.refused) if facts.refused else both("reader_state:refused_none")
    if state == "works":
        return "done", both("readview:now", service=name)
    if facts.use in SERVICES:
        return "problem", both(f'readview:service_wait_{"one" if facts.waiting == 1 else "many"}', service=name, n=facts.waiting)
    if facts.down is None:
        return "problem", both("readview:not_signed")
    cause = {language: strings[f"readview:cause:{facts.down.cause}"].format(code=facts.down.code) for language, strings in STRINGS.items()}
    wait = f' {both("readview:wait_one" if facts.waiting == 1 else "readview:wait_many", n=facts.waiting)}' if facts.waiting else ""
    return "problem", both("readview:down", service=name, since=facts.down.since, cause=cause) + wait


def way_state(way: str, facts: ReadFacts) -> str:
    """The word under the name of a way: in use, not working, or how far it is from use."""
    if facts.use == way:
        return word("problem", both("readview:broken")) if reading(facts) in ("down", "no_key") else word("done", both("readview:in_use"))
    if way == "parser":
        key = "ready"
    elif way == "llm":
        key = "ready" if facts.stand_in or (all(facts.ids) and facts.copilot_signed) else "sign_in" if all(facts.ids) else "not_set"
    else:
        key = "not_set" if _needs(way, facts) else "ready" if facts.test_mode else "test_mode"
    return word("quiet", both(f"readview:{key}"))


def read_head_html(facts: ReadFacts, after: Sequence[object] = ()) -> str:
    """The head of "Documenten lezen" and the four ways side by side, one tab list: a press shows a way and changes nothing."""
    ways = "".join(
        f'<button type="button" class="ia-way" role="tab" id="read-way-{way}" data-act="way:{way}" aria-controls="read-pane" '
        f'aria-selected="{"true" if way == facts.use else "false"}" tabindex="{0 if way == facts.use else -1}">'
        f'<b>{both(f"readview:name:{way}")}</b>{way_state(way, facts)}<small>{both(f"readview:sub:{way}")}</small></button>' for way in WAYS)
    held = {"app": {".ia-f-read-tenant": facts.ids[0], ".ia-f-read-client": facts.ids[1]}} | {
        way: {f"#settings-{field}": value for field, value in facts.fields.get(way, {}).items()} | {f"#settings-{way}-key": ""} for way in SERVICES}
    tone, text = read_state(facts)
    return _whole(marker(steps={way: [[step, int(ok)] for step, ok in read_done(way, facts).items()] for way in WAYS}, use=facts.use,
                         broken=int(reading(facts) in ("down", "no_key")), keys={way: int(way in facts.keys) for way in SERVICES}, held=held,
                         after=list(after)),
                  layout.head(both("mailbox_row:read"), state_line(tone, text)),
                  f'<span class="ia-sr" id="read-ways-name">{both("readview:ways")}</span>',
                  f'<div class="ia-ways" role="tablist" aria-labelledby="read-ways-name">{ways}</div>')


def read_about_html(facts: ReadFacts) -> str:
    """The name of each way and what it is, of which the one the buyer looks at shows. "Zonder AI" has no steps: three lines say what
    happens, and while another way is in use the switch stands under them."""
    now = both("readview:parser_now") if facts.use == "parser" else both("readview:parser_not", service=_name(facts.use))
    points = "".join(f'<li>{both(f"readview:parser:{n}")}</li>' for n in (1, 2, 3))
    switch = "" if facts.use == "parser" else ends(button(both("readview:use_none"), act="use:parser", kind="primary"))
    about = {"parser": f'{say(now)}<ul class="ia-points">{points}</ul>{switch}',
             "llm": say(both("readview:about:llm"), question("settings_ai_needs"))}
    about |= {way: say(both("readview:about:service"), question("settings_ai_service_help")) for way in SERVICES}
    return _whole(*(f'<div class="ia-about" data-for="{way}"><h3>{both(f"readview:name:{way}")}</h3>{about[way]}</div>' for way in WAYS))


def read_lines(facts: ReadFacts) -> list[str]:
    """The lines of the steps, in the order app, signed, azure_openai, foundry, swap; the last holds one line for each way, and under
    that of Copilot what to do while it fails for a reason that no sign-in mends."""
    change = [press("stair:change", f"edit:{step}", name) for step, name in (
        ("app", "stair:app"), ("signed", "stair:signed_copilot"), *((way, "stair:connection") for way in SERVICES))]
    lines = [_line("app", 1, both("stair:app"), "", change[0]),
             _line("signed", 2, both("stair:signed_copilot"), both("settings_signed_in", account=facts.account or ""),
                   change[1] + press("settings_sign_out", "press:read_sign_out")),
             *(_line(way, 1, both("stair:connection"), both("stair:connection_done"), change[2 + at]) for at, way in enumerate(SERVICES))]
    swaps = []
    for way in WAYS[1:]:
        done = both("stair:swap_done", service=_name(way))
        line = layout.step_line("swap", 3 if way == "llm" else 2, done if way == facts.use else both("stair:swap", service=_name(way)), _done(done))
        hint = ""
        if way == facts.use == "llm" and facts.down is not None and not facts.mended and not _lost(facts):
            key = f"copilot_hint:{facts.down.code}"
            hint = f'<p class="ia-text ia-hint">{both(key if key in STRINGS["nl"] else "copilot_hint:other")}</p>'
        swaps.append(f'<div data-for="{way}">{line}{hint}</div>')
    return [*lines, _whole(*swaps)]


def signed_say_html(facts: ReadFacts) -> str:
    """Over the button of the sign-in for Copilot: why it cannot be made on this PC, or who is signed in for the mailbox alone, and what
    happens at a press."""
    if facts.refused_store is not None:
        return _whole(state_line("problem", spoken(facts.refused_store)))
    mail_only = f'<p class="ia-text">{both("stair:mail_only", account=facts.account)}</p>' if facts.account and not facts.copilot_signed else ""
    return _whole(mail_only, _window("press:copilot_code"))


def key_say_html(way: str, facts: ReadFacts) -> str:
    """Under the box of a key: what the service still needs, once a part of its connection was saved, since the step then stays open,
    but not the key of the service in use, of which the head tells; else where the key is kept; and what must be said of the one that is
    stored."""
    told, needs = facts.key_say.get(way), _needs(way, facts)
    names = {language: ", ".join(strings[f"settings_ai_field:{field}"] for field in needs) for language, strings in STRINGS.items()}
    still = 0 < len(needs) < 3 and (facts.use != way or needs != ["key"])
    small = word("attention", both("stair:still", fields=names)) if still else "" if told else both("stair:key_say")
    return _whole(f'<p class="ia-small">{small}</p>' if small else "", state_line("attention", spoken(told)) if told else "")


def first_help_html() -> str:
    """The "?" at the tick that lets a known template go first: its whole help text; the tick itself carries the short one."""
    return _whole(question("settings_template_first_help"))


def scopes_html() -> str:
    """The permissions IT must give the app registration for Copilot, from the list the sign-in asks for, in two rows: those that the user can
    consent to, and those that need an administrator. The list opens in the step, so that it covers neither the button nor the next step."""
    def names(admin: bool) -> str:
        return " ".join(f"<code>{html.escape(scope)}</code>" for scope in COPILOT_SCOPES if (scope in ADMIN_CONSENT) is admin)
    rows = f'<dt>{both("stair:own_consent")}</dt><dd>{names(False)}</dd><dt>{both("stair:admin")}</dt><dd>{names(True)}</dd>'
    return f'<details class="ia-scopes"><summary>{ICONS["chevron"]}{both("stair:which")}</summary><dl>{rows}</dl></details>'


# What never changes: the sentences and the buttons under the fields of each step of "Documenten lezen", drawn once.
_OUT = only("broken", button(both("readview:use_none"), act="use:parser"))       # the way out while the way in use fails


def read_app_html() -> str:
    return _whole(say(f'{both("stair:app_say")} {both("stair:app_copilot")}', scopes_html()),
                  ends(button(both("stair:ids_save"), act="press:read_ids", kind="primary"), _OUT, _cancel("app")))


def read_signed_html() -> str:
    return _whole(ends(button(both("settings_sign_in"), act="press:copilot", kind="primary"), _OUT, _cancel("signed")))


def _key_remove(way: str) -> str:
    """The removal of a service's key, whose name for a screen reader names the service."""
    return only("keyed", f'<button type="button" class="ia-btn is-danger" data-act="press:{way}_remove">{both("settings_ai_key_remove")}'
                         f'{_of(f"readview:name:{way}")}</button>')


def service_html(way: str) -> str:
    return _whole(ends(button(both(f"settings_ai_save:{way}"), act=f"press:{way}_save", kind="primary"), _OUT, _cancel(way), _key_remove(way)))


def swap_html() -> str:
    """The last step of a way: the one button that switches, the test of Copilot, and the way back once the way is in use."""
    use = "".join(f'<div data-for="{way}">{button(both("readview:use", service=_name(way)), act=f"use:{way}", kind="primary")}</div>'
                  for way in WAYS[1:])
    test = f'<div data-for="llm">{button(both("settings_ai_test"), act="press:copilot_test")}</div>'
    removes = "".join(f'<div data-for="{way}">{_key_remove(way)}</div>' for way in SERVICES)
    return _whole(ends(only("unused", use), test, only("used", button(both("readview:use_none"), act="use:parser")), removes),
                  only("unused", f'<p class="ia-small ia-rest">{both("stair:swap_note")}</p>'),
                  f'<p class="ia-small ia-testing" role="status">{both("stair:testing")}</p>')


def read_parts(facts: ReadFacts, after: Sequence[object] = ()) -> list[str]:
    """Every part of "Documenten lezen" that follows its facts, in the order in which aid/review/page.py draws them."""
    return [read_head_html(facts, after), read_about_html(facts), *read_lines(facts), signed_say_html(facts),
            *(key_say_html(way, facts) for way in SERVICES)]


# --- the answers of a press ---

# The answers that tell of something done, and those that ask the buyer to wait or to do something, by their key; any other answer of the
# two sections says why nothing was done.
ANSWERS = {
    "done": ("settings_buyer_saved", "settings_signed_out", "settings_folders_loaded", "settings_tested", "settings_tested_empty", "settings_order_tested",
             "settings_order_tested_empty", "settings_ai_signed_in", "settings_ai_answer", "settings_ai_switched", "settings_ai_service_switched",
             "settings_ai_saved_tested", "settings_ai_saved_untested", "settings_ai_saved_tested_later", "settings_ai_key_removed",
             "settings_ai_key_removed_reader", "stair:unlinked", "readview:signed_out"),
    "info": ("settings_waiting", "settings_code", "settings_ai_key:none"),
}


def answer_starts() -> dict[str, list[str]]:
    """How the answers of each tone of ANSWERS begin, in both languages: up to their first value. The page's script tells by them."""
    return {tone: sorted({strings[key].partition("{")[0].strip() for strings in STRINGS.values() for key in keys}) for tone, keys in ANSWERS.items()}


_STARTS = answer_starts()


def answer_tone(answer: str | None) -> str:
    """The tone of the answer of a press, by how each of its paragraphs begins: a problem when one of them tells one, else done or info;
    "" for no answer."""
    tones = [next((tone for tone, starts in _STARTS.items() if text.strip().startswith(tuple(starts))), "problem")
             for text in (answer or "").split("\n\n") if text.strip()]
    return "problem" if "problem" in tones else tones[0] if tones else ""


def folders_missed(answer: str | None) -> bool:
    """Whether an answer says that Microsoft gave no folders. The sign-in of "Postvak" fetches them after it, so that this is the answer of a
    sign-in that was made."""
    return (answer or "").strip().startswith(tuple(strings["settings_graph_failed"].partition("{")[0] for strings in STRINGS.values()))


def step_did(step: str, answer: str | None) -> bool:
    """Whether the press answered so did its step."""
    return answer_tone(answer) == "done" or (step == "signed" and folders_missed(answer))
