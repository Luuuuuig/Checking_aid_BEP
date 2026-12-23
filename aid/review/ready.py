"""The block "Klaar voor gebruik?" at the top of "Stand van de assistent", without the page library, so that it is tested on its own
(aid/tests/test_ready.py). It tells whoever sets the assistant up what is done and what is not, in lines, each with a state and the place
of the settings tab where it is done: the addresses of the buyer and of the approver (an address on example.com or example.org is not done),
the authorization limit (by its state, never its amount), the mailbox, how messages leave, how documents are read (in words what still stops
it), the purchase orders (when the last one came in), the export for the price list, the program that starts with Windows, the test mode
(only while it is on), how many of the advised functions are on (never a thing that is not done) and who helps (which is no
condition).

lines gives the Lines from the settings, what the runner found (Assistant: the mailbox as aid/review/status.py reads it, and whether
reading documents has a problem) and a few Facts of this PC. A line is `needed` when the assistant cannot do its work as meant without it;
the block is open while a needed line is not done (is_open) and is one closed line when all is done (label). Nothing here writes a file or
makes a web call: the facts are looked up on this PC (facts).
"""
import html as _html
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from aid.review import attention, extras
from aid.review.rows import status_row
from aid.settings import Settings

EXAMPLE_DOMAINS = ("example.com", "example.org", "example.net")
PLACES = ("regels", "koppelingen", "exact", "assistent", "extras")      # the ids of the sections of the settings tab
SEARCH_LIMIT = 5000                                                       # the files looked at in the store of the orders


class Facts(NamedTuple):
    """What this PC tells: when the last purchase order came in (None: none), whether the program starts with Windows (None: not known,
    as off Windows) and the time of the page's clock."""
    last_po: datetime | None
    autostart: bool | None
    now: datetime
    ocr: bool = False                            # text recognition is found, so that scan_reading is advised


class Assistant(NamedTuple):
    """What the lines need of the state of the assistant (aid/review/status.py): its mailbox, and whether reading documents has a problem."""
    mailbox: object | None = None
    reading_problem: bool = False


class Line(NamedTuple):
    """One line of the block: its key, the tone of its state, the word of the state, a sentence of detail, the section of the settings tab
    where it is done, and whether the assistant needs it."""
    key: str
    tone: str
    word: str
    detail: str
    place: str
    needed: bool


def facts(settings: Settings, now: datetime) -> Facts:
    """The facts of this PC for the lines, from files only: the newest file of the store of the orders, and the start at logon."""
    return Facts(_last_file(Path(settings.po_store_root)), _autostart(), now, extras.ocr_found())


def _last_file(folder: Path) -> datetime | None:
    """The modification time of the newest file under the folder (a limited look); None for none."""
    newest, seen = None, 0
    try:
        for path in folder.rglob("*"):
            seen += 1
            if seen > SEARCH_LIMIT:
                break
            try:
                if path.is_file() and (newest is None or path.stat().st_mtime > newest):
                    newest = path.stat().st_mtime
            except OSError:
                continue
    except OSError:
        return None
    return datetime.fromtimestamp(newest) if newest is not None else None


def _autostart() -> bool | None:
    """Whether the start at logon is set: the shortcut or the .cmd file of the launcher stands in the Startup folder; None off Windows."""
    import sys
    if sys.platform != "win32":
        return None
    try:
        from aid.start import startup_folder
        folder = startup_folder()
        return any((folder / name).exists() for name in ("Inkoopassistent.lnk", "Inkoopassistent.cmd"))
    except Exception:
        return None


def limit_text(settings: Settings, strings: dict[str, str]) -> str:
    """The sentence of "Uw regels" about the authorization limit: whether it is set, never the amount."""
    return strings["settings_limit_set" if settings.authorization_limit is not None else "settings_limit_unset"]


def _example(address: str) -> bool:
    """Whether the address is on a domain made for examples."""
    return address.rsplit("@", 1)[-1].strip().lower() in EXAMPLE_DOMAINS


def lines(settings: Settings, state: Assistant | None, found: Facts, strings: dict[str, str]) -> list[Line]:
    """The lines of the block, in their order (see the module docstring), in the language of `strings`."""
    state = state or Assistant()
    out: list[Line] = []

    def add(key: str, tone: str, word: str, detail: str, place: str, needed: bool) -> None:
        out.append(Line(key, tone, strings[f"ready_word:{word}"], detail, place, needed))

    if _example(settings.buyer_email) or _example(settings.approver_email):
        add("addresses", "attention", "not_set", strings["ready_detail:addresses"], "regels", True)
    else:
        add("addresses", "done", "set", "", "regels", True)
    if settings.authorization_limit is None:
        add("limit", "attention", "not_set", strings["settings_limit_unset"], "regels", True)
    else:
        add("limit", "done", "set", strings["settings_limit_set"], "regels", True)
    mailbox, error, lapsed = state.mailbox, getattr(state.mailbox, "error", None), getattr(state.mailbox, "lapsed", None)
    if not (settings.mail_folder and settings.ms_tenant_id and settings.ms_client_id):
        add("mailbox", "attention", "not_connected", strings["ready_detail:mailbox"], "koppelingen", True)
    elif lapsed is not None:
        add("mailbox", "problem", "lapsed", strings["ready_detail:lapsed"], "koppelingen", True)
    elif error is not None:
        add("mailbox", "problem", "not_read", strings["assistant_mailbox_error"].format(
            since=attention.when(error.since.isoformat()), reason=strings[f"mailbox_cause:{error.cause}"]), "koppelingen", True)
    elif getattr(mailbox, "state", None) == "pending":
        add("mailbox", "attention", "not_connected", strings["settings_trigger_pending"], "koppelingen", True)
    else:
        add("mailbox", "done", "connected", "", "koppelingen", True)
    gap = extras.send_gap(settings)
    if gap is None:
        add("send", "done", "send_mailbox" if settings.send_via != "smtp" and not settings.smtp_host else "send_smtp", "", "koppelingen", True)
    else:
        add("send", "attention", "send_file" if gap == "file" else "not_sent", strings["ready_detail:send" if gap == "file" else
            f"ready_detail:send_{gap}"], "koppelingen", True)
    if settings.reader == "llm":
        if state.reading_problem:
            add("read", "problem", "copilot", strings["ready_detail:read_problem"], "koppelingen", True)
        else:
            add("read", "done", "copilot", strings["ready_detail:copilot"], "koppelingen", True)
    elif settings.reader == "parser":
        add("read", "info", "parser", strings["ready_detail:parser"], "koppelingen", False)
    else:
        add("read", "attention", "service", strings["ready_detail:service"], "koppelingen", True)
    if found.last_po is None:
        add("orders", "attention", "none_yet", strings["ready_detail:orders_none"], "exact", True)
    else:
        add("orders", "done", "came_in", strings["ready_detail:orders"].format(date=f"{found.last_po:%d-%m-%Y}"), "exact", True)
    if settings.article_columns:
        add("export", "done", "set", "", "exact", False)
    else:
        add("export", "info", "not_set", strings["ready_detail:export"], "exact", False)
    if found.autostart is None:
        add("autostart", "info", "unknown", strings["ready_detail:autostart_unknown"], "", False)
    elif found.autostart:
        add("autostart", "done", "set", "", "", True)
    else:
        add("autostart", "attention", "not_set", strings["ready_detail:autostart"], "", True)
    if settings.test_mode:
        add("test", "attention", "on", strings["ready_detail:test"], "exact", True)
    advised = extras.advised(extras.Facts(found.ocr, 0, True))
    on = sum(1 for extra in advised if extras.is_on(extra, settings))
    out.append(Line("advised", "done" if on == len(advised) else "info", strings["ready_word:advised"].format(on=on, total=len(advised)),
                    "" if on == len(advised) else strings["ready_detail:advised"], "extras", False))
    if getattr(settings, "help_contact", None):
        add("help", "done", "set", "", "assistent", False)
    else:
        add("help", "info", "not_set", strings["ready_detail:help"], "assistent", False)
    return out


def missing(found: list[Line]) -> int:
    """How many needed lines are not done."""
    return sum(1 for line in found if line.needed and line.tone != "done")


def is_open(found: list[Line]) -> bool:
    """Whether the block opens by itself: a needed line is not done."""
    return missing(found) > 0


def label(found: list[Line], strings: dict[str, str]) -> str:
    """The label of the fold: one line, "Klaar voor gebruik? Alles is gedaan" or how many things are still to do."""
    count = missing(found)
    return strings["ready_label_done"] if not count else strings["ready_label_todo"].format(n=count)


def html(found: list[Line], strings: dict[str, str]) -> str:
    """The lines as status rows (aid/review/rows.py), each with a button that opens its place (data-ready-place, which the page's script
    handles); every text escaped."""
    rows = []
    for line in found:
        go = (f'<button type="button" class="ia-ready-go" data-ready-place="{_html.escape(line.place)}">'
              f'{_html.escape(strings[f"ready_go:{line.place}"])}</button>') if line.place else ""     # nothing on the page to fill in
        rows.append(status_row(strings[f"ready_row:{line.key}"], line.tone, line.word, line.detail, go))
    return f'<div class="ia-ready-rows">{"".join(rows)}</div>'
