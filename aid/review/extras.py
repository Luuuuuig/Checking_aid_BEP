"""The section "Extra functies" of the settings tab, without the page library, so that it is tested on its own (aid/tests/test_extras.py).

One table (EXTRAS) holds the rows: per row the setting, its heading (GROUPS), its kind ("tick", "number" or "lines"), the settings that
stand under its tick while it is on (standard_charges: the list of words and the largest amount), and the way its need is judged (the
function need, from the settings and a few Facts of this PC). Some rows are advised for the start (ADVISED): the section marks them
and turns on with one press those that are off. The texts of a row stand in aid/review/setup_texts.py under
"extra:<setting>:label", ":short" (its name in the list), ":sentence" and ":help", and under "extra_need:<setting>:<state>" for what it needs. A row whose setting the
class Settings does not have is left out (present): the settings of the other packages come at the merge, and their rows appear with
them. The page saves every switch at once through update_settings_file (which writes that key alone) and shows the need of each row
with its live state. The HTML of a row stands here as well (name_html, about_html, need_html, help_html): it holds both languages
(layout.both), and aid/review/view_extras.py lays it out.

A need has a state: "none" (nothing is needed), "ok" (what is needed is there), "partly" (the setting may be ticked, and the line
says what is missing: an AI service is not chosen, no messages can be sent) and "missing" (the tick is refused, with the reason and what
to do: refusal_key). Two rows have a need that refuses: scan_reading (text recognition that starts on this PC, ocr_found) and
ai_messages (plain_messages on and a reader that asks an AI service). Nothing here makes a web call or writes a file. Every tick is off by
default, except scan_reading (on since 22 December 2026).
"""
import os
import re
import sys
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import NamedTuple

from aid.messaging import FileMailer
from aid.messaging.microsoft_mailer import mailer_of
from aid.review.i18n import STRINGS
from aid.review.layout import both, link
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
_TONES = {"ok": "done", "partly": "attention", "missing": "attention", "noreader": "attention"}
# Where the buyer sets what a row still needs: the id of the section of the settings with the text of its name.
_MAILBOX, _READER = ("koppelingen", "settings_connections"), ("lezen", "settings_section:reading")
_SET_AT = {("body_as_confirmation", "partly"): _MAILBOX, ("linked_confirmations", "partly"): _MAILBOX, ("plain_messages", "partly"): _MAILBOX,
           ("follow_up_messages", "partly"): _MAILBOX, ("reread_missing_lines", "partly"): _READER,
           ("templates_after_service_failure", "partly"): _READER, ("parallel_readings", "partly"): _READER, ("safety_mode", "partly"): _READER,
           ("ai_messages", "noreader"): _READER}
# The functions advised for the start (a star in the list, and the one button in the head of the section); scan_reading is advised only on a PC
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
    """The states a row's need is told in: each has a text under "extra_need:<setting>:<state>". None for a row that needs nothing."""
    return _STATES.get(extra.setting, ())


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


STAR = ('<svg class="ia-icon ia-icon-star" width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false">'
        '<path d="m12 2.5 2.9 6.1 6.6.9-4.8 4.6 1.2 6.6-5.9-3.2-5.9 3.2 1.2-6.6L2.5 9.5l6.6-.9z"/></svg>')


def name_html(extra: Extra, starred: bool) -> str:
    """The name of a row in the list: a press on it shows what the function does and changes nothing. Behind it a star for an advised one,
    and the sign that something is missing, which the style rules show by the state of the need. A row without a switch, a number or a
    list of days, says at its end how it stands: the style rules show the word for what its field holds. Beside a switch the name is no
    stop of the Tab key, since the switch shows the same as soon as it has the focus."""
    star = f'<span class="ia-extra-star">{STAR}<span class="ia-sr">, {both("extra_star")}</span></span>' if starred else ""
    lacks = (f'<span class="ia-extra-lacks">{ICONS["attention"]}<span class="ia-sr">, {both("extra_lacks")}</span></span>' if need_states(extra) else "")
    now = ""
    if extra.kind == "number":
        now = "".join(f'<span class="is-{number}">{number}</span>' for number in range(PARALLEL[0], PARALLEL[1] + 1))
    elif extra.kind == "lines":
        now = "".join(f'<span class="is-{state}">{both(f"extra_days:{state}")}</span>' for state in ("none", "set"))
    refused = f'<span class="ia-extra-refused">{ICONS["problem"]}<span>{both("extra_refused_word")}</span></span>' if extra.kind != "tick" or extra.under else ""
    return (f'<div class="ia-both"><button type="button" class="ia-extra-name" data-extra="{extra.setting}" aria-controls="extra-about-{extra.setting}"'
            f'{"" if now else chr(32) + "tabindex=" + chr(34) + "-1" + chr(34)}><span>{both(f"extra:{extra.setting}:short")}</span>{star}{lacks}'
            f'{f"<span class={chr(34)}ia-extra-now{chr(34)}>{now}</span>" if now else ""}{refused}</button></div>')


def about_html(extra: Extra) -> str:
    """The head of the explanation of a function: its full name and the one sentence."""
    return f'<div class="ia-both"><h4>{both(f"extra:{extra.setting}:label")}</h4><p>{both(f"extra:{extra.setting}:sentence")}</p></div>'


def need_html(found: Need, extra: Extra) -> str:
    """The line under the sentence: "Nodig:" and what the row needs with its live state, in the tone of the state with its icon, and a link to
    the section where the buyer sets what is missing. "" for a row that needs nothing."""
    if found.state == "none":
        return ""
    tone, at = _TONES[found.state], _SET_AT.get((extra.setting, found.state))
    text = f'<span>{both("extra_needs")} {both(f"extra_need:{extra.setting}:{found.state}", **found.values)}</span>'
    return (f'<div class="ia-both ia-need tone-{tone}{" is-refusing" if found.refuses else ""}">{ICONS[tone]}{text}'
            f'{link(both(at[1]), go=at[0]) if at else ""}</div>')


def help_html(extra: Extra) -> str:
    """The longer help of a function, open under what it needs."""
    return f'<p class="ia-both ia-extra-help">{both(f"extra:{extra.setting}:help")}</p>'


def hint_html() -> str:
    """What stands in place of the explanation while no function is chosen: what a press on a name does, and what the two signs mean."""
    return (f'<div class="ia-both"><p>{both("extra_pick")}</p><p class="ia-extra-star">{STAR}<span>{both("extra_star")}</span></p>'
            f'<p class="ia-extra-lacks">{ICONS["attention"]}<span>{both("extra_lacks")}</span></p></div>')


def _in_both(key: str, **values) -> str:
    return f'<span class="ia-both">{both(key, **values)}</span>'


def names(settings: list[str]) -> dict[str, str]:
    """The short names of functions for a sentence, per language: "A", "A en B" or "A, B en C"."""
    out = {}
    for language, strings in STRINGS.items():
        *before, last = [strings[f"extra:{name}:short"] for name in settings]
        out[language] = f'{", ".join(before)} {strings["extra_and"]} {last}' if before else last
    return out


NAMED = 3                                        # so many functions are named in a sentence; more are counted


def advised_words(off: list[str], total: int) -> str:
    """How the advised functions stand, in both languages: how many are off, or which when it is a few, or that all are on."""
    if not off:
        return _in_both("advised_all_on", n=total)
    if len(off) > NAMED:
        return _in_both("advised_off_many", n=len(off))
    return _in_both("advised_off_one" if len(off) == 1 else "advised_off_few", names=names(off))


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


def amount_text(settings: Settings, setting: str, language: str) -> str:
    """An optional amount as a field shows it, with a decimal comma in Dutch and a point in English; "" when it is not set."""
    value = getattr(settings, setting, None)
    text = "" if value in (None, "") else str(value)
    return text.replace(".", ",") if language == "nl" else text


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
