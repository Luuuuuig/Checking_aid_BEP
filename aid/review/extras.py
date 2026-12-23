"""The section "Extra functies" of the settings tab, without the page library, so that it is tested on its own (aid/tests/test_extras.py).

One table (EXTRAS) holds the rows: per row the setting, its heading (GROUPS), its kind ("tick", "number" or "lines"), the settings that
stand under its tick while it is on (standard_charges: the list of words and the largest amount), and the way its need is judged (the
function need, from the settings and a few Facts of this PC). Some rows are advised for the start (ADVISED): the section marks them
and turns on with one press those that are off. The texts of a row stand in aid/review/setup_texts.py under
"extra:<setting>:label", ":sentence" and ":help", and under "extra_need:<setting>:<state>" for what it needs. A row whose setting the
class Settings does not have is left out (present): the settings of the other packages come at the merge, and their rows appear with
them. The page draws the rows, saves every tick at once through update_settings_file (which writes that key alone) and shows the need
of each row beside the live state.

A need has a state: "none" (nothing is needed), "ok" (what is needed is there), "partly" (the setting may be ticked, and the line
says what is missing: an AI service is not chosen, no messages can be sent) and "missing" (the tick is refused, with the reason and what
to do: refusal_key). Two rows have a need that refuses: scan_reading (text recognition that starts on this PC, ocr_found) and
ai_messages (plain_messages on and a reader that asks an AI service). Nothing here makes a web call or writes a file. Every tick is off by
default, except scan_reading (on since 22 December 2026).
"""
import html
import os
import re
import sys
from collections.abc import Mapping
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import NamedTuple

from aid.messaging import FileMailer
from aid.messaging.microsoft_mailer import mailer_of
from aid.review.rows import ICONS
from aid.settings import Settings

GROUPS = ("read", "compare", "decide", "messages", "exact", "warn")
PARALLEL = (1, 4)                                # the lowest and the highest number of documents read at the same time
AI_READERS = ("llm", "azure_openai", "foundry")  # the readers that use an AI service


class Extra(NamedTuple):
    """A row of the section."""
    setting: str
    group: str                                   # one of GROUPS
    kind: str                                    # "tick", "number" or "lines"
    under: tuple[str, ...] = ()                  # settings shown under the tick while it is on


EXTRAS = (
    Extra("scan_reading", "read", "tick"), Extra("body_as_confirmation", "read", "tick"), Extra("reread_missing_lines", "read", "tick"),
    Extra("templates_after_service_failure", "read", "tick"), Extra("several_orders_to_buyer", "read", "tick"),
    Extra("stuck_files_to_review", "read", "tick"), Extra("parallel_readings", "read", "number"),
    Extra("confirmation_notes", "read", "tick"),
    Extra("pack_size_conversion", "compare", "tick"), Extra("combined_lines", "compare", "tick"), Extra("proven_by_amounts", "compare", "tick"),
    Extra("standard_charges", "compare", "tick", ("standard_charge_words", "standard_charge_max")),
    Extra("linked_confirmations", "compare", "tick"),
    Extra("review_shortcuts", "decide", "tick"), Extra("safety_mode", "decide", "tick"),
    Extra("plain_messages", "messages", "tick"), Extra("follow_up_messages", "messages", "tick"), Extra("ai_messages", "messages", "tick"),
    Extra("non_working_days", "messages", "lines"),
    Extra("hand_helpers", "exact", "tick"), Extra("keep_pricelist_copy", "exact", "tick"),
    Extra("desktop_alerts", "warn", "tick"),
)
_STATES = {"scan_reading": ("ok", "missing"), "body_as_confirmation": ("ok", "partly"), "reread_missing_lines": ("ok", "partly"),
           "templates_after_service_failure": ("ok", "partly"), "parallel_readings": ("ok", "partly"), "linked_confirmations": ("ok", "partly"),
           "safety_mode": ("ok", "partly"), "plain_messages": ("ok", "partly"), "follow_up_messages": ("ok", "partly"),
           "desktop_alerts": ("ok", "partly"), "ai_messages": ("ok", "missing", "noreader")}
_TONES = {"none": "info", "ok": "done", "partly": "attention", "missing": "attention", "noreader": "attention"}
# The functions advised for the start (the block "Aanbevolen voor de start" and the chip beside a row); scan_reading is advised only on a PC
# with text recognition (advised). Every one but scan_reading, which is on by default, stays off until the buyer turns it on.
ADVISED = frozenset({"review_shortcuts", "plain_messages", "hand_helpers", "linked_confirmations", "several_orders_to_buyer", "standard_charges",
                     "stuck_files_to_review", "desktop_alerts", "safety_mode", "confirmation_notes", "scan_reading"})
# A switch that does nothing while the key is off: it stays as the buyer set it, and turning the key off says so.
IDLE_WITHOUT = {"plain_messages": "ai_messages"}


class Facts(NamedTuple):
    """What this PC offers that some rows need."""
    ocr: bool                                    # text recognition is found (ocr_found)
    layouts: int                                 # the layouts of confirmations the assistant knows
    windows: bool                                # a Windows PC, where a message box can be shown


class Need(NamedTuple):
    """What a row needs and whether it is there (see the module docstring)."""
    state: str                                   # "none", "ok", "partly" or "missing"
    values: dict                                 # what its words are formatted with
    refuses: bool                                # the tick is refused (state "missing")


def present(settings: Settings | None = None) -> list[Extra]:
    """The rows whose setting the class Settings has, in the order of the table."""
    return [extra for extra in EXTRAS if extra.setting in Settings.model_fields]


def advised(facts: "Facts") -> list[Extra]:
    """The advised rows that the class Settings has, in the order of the table, scan_reading only with text recognition on this PC."""
    return [extra for extra in present() if extra.setting in ADVISED and (extra.setting != "scan_reading" or facts.ocr)]


def advised_off(settings: Settings, facts: "Facts") -> list[Extra]:
    """The advised rows that are off in the settings."""
    return [extra for extra in advised(facts) if not is_on(extra, settings)]


def refusal_key(extra: Extra, found: "Need") -> str:
    """The key of the text that says why a tick is refused and what to do: "extra_refuse:<setting>", with the state behind it for
    another state than "missing"."""
    return f"extra_refuse:{extra.setting}" + ("" if found.state == "missing" else f":{found.state}")


def under_present(extra: Extra) -> tuple[str, ...]:
    """The settings under a row's tick that the class Settings has."""
    return tuple(name for name in extra.under if name in Settings.model_fields)


def need_states(extra: Extra) -> tuple[str, ...]:
    """The states a row's need is told in: each has a text under "extra_need:<setting>:<state>"."""
    return _STATES.get(extra.setting, ("none",))


def is_on(extra: Extra, settings: Settings) -> bool:
    """Whether the row is on in the settings: a tick that is true, a number above its lowest, a list that holds a line."""
    value = getattr(settings, extra.setting, None)
    if extra.kind == "number":
        return isinstance(value, int) and value > PARALLEL[0]
    return bool(value)


def count_on(settings: Settings, ocr: bool | None = None) -> int:
    """How many rows of the section are on. scan_reading, which is on by default, counts only where this PC can read a scan (`ocr`, looked up when
    it is not given)."""
    on = [extra.setting for extra in present(settings) if is_on(extra, settings)]
    return len(on) - ("scan_reading" in on and not (ocr_found() if ocr is None else ocr))


def rail_word(count: int, strings: dict[str, str]) -> str:
    """The state word of the rail for the section: "3 aan", or "Alles uit" when none is on."""
    return strings["rail_state:extras_on"].format(n=count) if count else strings["rail_state:extras_off"]


def facts() -> Facts:
    """The facts of this PC the needs are judged by, looked up without the network."""
    try:
        from aid.readers.supplier_parser import load_templates
        layouts = len(load_templates())          # the layouts of confirmations (the layouts of purchase orders are not among them)
    except Exception:                            # a fault here only leaves the count at 0
        layouts = 0
    return Facts(ocr_found(), layouts, sys.platform == "win32")


def ocr_found() -> bool:
    """Whether text recognition is on this PC and starts (usable of aid/readers/ocr_text.py)."""
    try:
        from aid.readers.ocr_text import usable
        return usable()
    except Exception:
        return False


def send_gap(settings: Settings) -> str | None:
    """Why no message of the aid leaves this PC, by the mailer that it would make (mailer_of of aid/messaging), so that this never says
    more than the mailer does; None when messages leave. "file": writing files is the choice (send_via); "way": no mailbox is
    connected and no mail server set; "user": the mail server has no user name; "password": the password of the mail server is not in
    the environment."""
    mailer = mailer_of(settings, os.environ, account=lambda: SimpleNamespace(account=None))
    if not isinstance(mailer, FileMailer):
        return None
    if mailer.unrouted is None:
        return "file"
    if mailer.unrouted == "no_password":
        return "password"
    return "user" if settings.smtp_host else "way"


def sends(settings: Settings) -> bool:
    """Whether the aid has a way to send messages (send_gap)."""
    return send_gap(settings) is None


def need(extra: Extra, settings: Settings, facts: Facts) -> Need:
    """What the row needs and whether it is there (see the module docstring)."""
    name, reader = extra.setting, settings.reader
    if name == "scan_reading":
        return Need("ok", {}, False) if facts.ocr else Need("missing", {}, True)
    if name in ("body_as_confirmation", "linked_confirmations"):
        return Need("ok" if settings.mail_folder else "partly", {}, False)
    if name == "reread_missing_lines":
        return Need("ok" if reader == "llm" else "partly", {}, False)
    if name == "templates_after_service_failure":
        return Need("ok" if reader in AI_READERS else "partly", {"n": facts.layouts}, False)
    if name in ("parallel_readings", "safety_mode"):
        return Need("ok" if reader in AI_READERS else "partly", {}, False)
    if name in ("plain_messages", "follow_up_messages"):
        return Need("ok" if sends(settings) else "partly", {}, False)
    if name == "ai_messages":
        if not settings.plain_messages:
            return Need("missing", {}, True)
        from aid.review.ai_message import PageWriter          # whether the reader asks a service, as the page's button asks it
        return Need("ok", {}, False) if PageWriter().available(settings) else Need("noreader", {}, True)
    if name == "desktop_alerts":
        return Need("ok" if facts.windows else "partly", {}, False)
    return Need("none", {}, False)


def need_html(found: Need, extra: Extra, strings: dict[str, str]) -> str:
    """The line under a row: "Nodig:" and what the row needs with its live state, small, in the tone of the state with its icon."""
    tone = _TONES[found.state]
    text = strings[f"extra_need:{extra.setting}:{found.state}"].format(**found.values)
    return (f'<div class="ia-need tone-{tone}">{ICONS[tone]}<span>{html.escape(strings["extra_needs"])} {html.escape(text)}</span></div>')


def help_fold_html(setting: str) -> str:
    """The closed "?" of a row with its longer help in both languages (the style rules show the one of the page's root, so that the
    language switch sends it nothing and an open fold stays open)."""
    from aid.review.i18n import STRINGS
    words = '<span class="ia-q" aria-hidden="true">?</span>' + "".join(
        f'<span class="ia-sr" lang="{code}">{html.escape(strings["rules_more"])}</span>' for code, strings in STRINGS.items())
    helps = "".join(f'<p lang="{code}">{html.escape(strings[f"extra:{setting}:help"])}</p>' for code, strings in STRINGS.items())
    return f'<div class="ia-both"><details class="ia-more ia-question"><summary>{words}</summary>{helps}</details></div>'


def tick_values(extra: Extra, ticked: bool) -> dict:
    """The one key to write for a tick: the setting alone."""
    return {extra.setting: bool(ticked)}


def number_values(extra: Extra, text) -> tuple[dict, str | None]:
    """The key to write for a number field, or no values and the key of the refusal's text."""
    try:
        number = int(str(text).strip())
    except ValueError:
        return {}, "extra_refused_number"
    if not PARALLEL[0] <= number <= PARALLEL[1]:
        return {}, "extra_refused_number"
    return {extra.setting: number}, None

_AMOUNT = re.compile(r"\d+(?:[.,](\d+))?")      # an amount as a field takes one, as the form of "Uw regels" does


def lines_values(setting: str, text) -> dict:
    """The list to write for a field of one entry per line: the lines trimmed, the empty ones left out."""
    return {setting: [line.strip() for line in str(text or "").splitlines() if line.strip()]}


def amount_values(setting: str, text) -> tuple[dict, str | None]:
    """The amount to write for an optional amount, read as "Uw regels" reads its amounts (aid/review/buyer_settings.py): digits, with
    at most two decimals behind a comma or a point. A text with a point ("50.5"), None when the field is empty, or no values and the
    key of the refusal's text: a point or a comma with three digits after it ("1.000") could mean a thousand and is never guessed."""
    text = str(text or "").strip()
    if not text:
        return {setting: None}, None
    found = _AMOUNT.fullmatch(text)
    if found is None:
        return {}, "extra_refused_amount"
    if len(found[1] or "") > 2:
        return {}, "extra_refused_decimals"
    return {setting: str(Decimal(text.replace(",", ".")))}, None


def shown_lines(settings: Settings) -> str:
    """The days that do not count as working days as the field shows them: one entry to a line; "" without the setting."""
    return "\n".join(getattr(settings, "non_working_days", None) or [])


def words_text(settings: Settings, setting: str) -> str:
    """A list setting as a field shows it, one entry to a line; "" while the class lacks the setting."""
    value = getattr(settings, setting, None)
    return "\n".join(str(entry) for entry in value) if isinstance(value, (list, tuple)) else ""


def amount_text(settings: Settings, setting: str) -> str:
    """An optional amount as a field shows it; "" when it is not set."""
    value = getattr(settings, setting, None)
    return "" if value in (None, "") else str(value)


def _easter(year: int) -> date:
    """Easter Sunday of a year (the anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    el = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * el) // 451
    month, day = divmod(h + el - 7 * m + 114, 31)
    return date(year, month, day + 1)


def holidays(year: int) -> list[date]:
    """The Dutch public holidays of a year that most companies close for, in date order: New Year's Day, Easter Monday, King's Day (27
    April, or the 26th when the 27th is a Sunday), Ascension Day, Whit Monday and both Christmas days. Good Friday and Liberation Day
    (5 May) are left out on purpose: most companies work on them; whoever closes then adds them to the list by hand."""
    easter = _easter(year)
    kings = date(year, 4, 27)
    if kings.weekday() == 6:
        kings = date(year, 4, 26)
    return sorted([date(year, 1, 1), easter + timedelta(days=1), kings, easter + timedelta(days=39), easter + timedelta(days=50),
                   date(year, 12, 25), date(year, 12, 26)])


def with_holidays(text: str, today: date) -> str:
    """The text of the field of the days that do not count, with the holidays of this year and the next added, one to a line as
    "dd-mm-jjjj", after what stands there; a line that stands already is not added again."""
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    for day in [*holidays(today.year), *holidays(today.year + 1)]:
        written = day.strftime("%d-%m-%Y")
        if written not in lines:
            lines.append(written)
    return "\n".join(lines)


def refused_by(extra_labels: Mapping[str, str], fields: list[str]) -> str:
    """The labels of the refused settings, joined for a sentence."""
    return ", ".join(extra_labels.get(field, field) for field in fields)
