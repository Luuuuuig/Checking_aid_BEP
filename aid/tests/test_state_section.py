"""Tests of the section "Stand van de assistent" (design of 22 December 2026, section 6.6): one piece of HTML (assistant-status) with
the title, what the section is for and "Vernieuwen" at the right, one verdict that tells the most urgent problem and what to do, with a
link to the place that helps, and a row for each fact of the assistant itself. The mailbox, what reads the documents and the connection to
Exact have no row while they work: the list at the left says beside the section how each stands. Every problem of the assistant
(status.problems) is told once: the most urgent one by the verdict, each other one by a row right under it. Under it a fold holds the log with its note. The HTML holds both languages at once. Its handlers keep
their wiring and the lines they write stay in the page, hidden; assistant_status_shown is bound on the triggers of the lines and,
skipping the queue, on the language switch, and assistant_status_followed reads the rows again at the page's timer, as the rail is
read. The style rules are those of aid/review/view_exact.py on the parts of aid/review/layout.py."""
import html
import json
import os
import re
from datetime import datetime, timedelta

import pytest

from aid.review import status as aid_status
from aid.review import view_exact
from aid.review.i18n import STRINGS
from aid.review.exact_view import HELPED_AT
from aid.review.layout import BAR_STATES, PROBLEMS, problem_tone, time_of
from aid.review.page import assistant_status_html, build_app, import_gradio
from aid.review.rail import LOUD, rail_marks
from aid.review.rows import ICONS
from aid.settings import Slip, load_settings
from aid.tests.conftest import SETTINGS, deps
from aid.tests.css_rules import rule
from aid.tests.test_settings_tab import FOLDER, SIX, section, tab
from aid.tests.test_status import launcher_state

NOW = datetime(2026, 11, 12, 9, 0)                    # the page's clock in these tests (deps())
SAME = {"__type__": "update"}
NAME = "assistant_status_shown"
FOLLOWED = "assistant_status_followed"


def inside(block) -> list:
    return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]


def with_id(page, elem_id: str):
    [found] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == elem_id]
    return found


def said(text: str, language: str) -> str:
    """HTML that holds both languages with the texts of one of them only, as the style rules show it."""
    [other] = set(STRINGS) - {language}
    assert f'<span lang="{other}">' in text                                        # both stand in it
    return re.sub(rf'<span lang="{other}">[^<]*</span>', "", text)


def words(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def rows(text: str, language: str = "nl") -> list[tuple[str, str, str, str]]:
    """The rows of facts of the section's HTML as (label, tone, how it stands, detail) in a language; each row's icon is that of its
    tone, so that no state is told by a colour alone."""
    found = []
    for tone, icon, name, detail, how in re.findall(r'<div class="ia-fact tone-(\w+)">(<svg.*?</svg>)<div class="ia-fact-what"><b>(.*?)</b>'
                                                    r'(.*?)</div><div class="ia-fact-how">(.*?)</div>', said(text, language)):
        assert icon == ICONS[tone], (tone, name)
        found.append((words(name), tone, words(how), words(detail)))
    return found


def links(text: str, language: str = "nl") -> dict[str, tuple[str, str]]:
    """The link of each row that has one, by the row's label: (the place it opens, its words)."""
    found = {}
    for row in re.split(r'(?=<div class="ia-fact )', said(text, language))[1:]:
        if link := re.search(r'<button type="button" class="ia-go" data-ia-go="(\w+)">(.*?)</button>', row):
            found[words(re.search(r"<b>(.*?)</b>", row)[1])] = (link[1], words(link[2]))
    return found


def verdict(text: str, language: str = "nl") -> tuple[str, str, str, str]:
    """The one verdict on top: (its tone, its title, what to do, the place its link opens or "")."""
    [(tone, icon, title, rest, link)] = re.findall(r'<div class="ia-notice is-large tone-(\w+)">(<svg.*?</svg>)<p><b>(.*?)</b>(.*?)</p>(.*?)</div>',
                                                   said(text, language))
    assert icon == ICONS[tone]
    return tone, words(title), re.sub(r" +", " ", words(rest)).strip(), "".join(re.findall(r'data-ia-go="(\w+)"', link))


def state(**changes) -> aid_status.Assistant:
    """The assistant at NOW: a pass a minute ago, the launcher running since 08:01 and started once, the mailbox read, the parser."""
    given = dict(last_pass=NOW - timedelta(minutes=1), late=False, launcher=aid_status.Launcher(True, datetime(2026, 11, 12, 8, 1), 1, False),
                 stopped=False, mailbox=aid_status.Mailbox("read", datetime(2026, 11, 12, 8, 0), datetime(2026, 11, 12, 8, 30), 3, None),
                 reader="parser", copilot=None, refused=0, store_refused=False)
    return aid_status.Assistant(**(given | changes))


def waiting(po_number: str | None, minutes: int) -> aid_status.CaseLine:
    return aid_status.CaseLine(f"case-{minutes}", po_number, None, NOW - timedelta(minutes=minutes), "copilot_wait", None)


@pytest.fixture
def settings(tmp_path, madeup_out):
    """The made-up settings, with the state of the work mailbox that state() tells: connected at 08:00, last read at 08:30 with 3
    documents saved."""
    path, _, _ = tab(tmp_path, madeup_out, **SIX)
    (tmp_path / "cases").mkdir(exist_ok=True)
    mailbox = {"mailbox": None, "folder": FOLDER, "connected_at": "2026-11-12T08:00:00", "delta_link": "made-up",
               "last_sync": "2026-11-12T08:30:00", "saved": 3, "known": []}
    (tmp_path / "cases" / "mailbox_state.json").write_text(json.dumps(mailbox), encoding="utf-8")
    return load_settings(path)


def shown(settings, assistant: aid_status.Assistant, lines=(), language: str = "nl") -> list[tuple[str, str, str, str]]:
    return rows(assistant_status_html(settings, assistant, list(lines), NOW), language)


def told(settings, assistant: aid_status.Assistant, lines=(), language: str = "nl") -> tuple[str, str, str, str]:
    return verdict(assistant_status_html(settings, assistant, list(lines), NOW), language)


# --- the rows ---

def test_state_rows_for_running_and_stopped(settings):
    """All well: when the last pass was, and that the launcher runs, since when and how often it started the assistant. A pass that is late
    or was never made is a problem; a launcher that runs not is a fact, no problem. The authorization limit has no row here: "Uw regels" and
    "Klaar voor gebruik" say how it stands."""
    settings = load_settings_of(settings, digest="per_case")
    assert shown(settings, state()) == [
        ("Laatste ronde", "done", "12-11 08:59", "Normaal elke minuut."),
        ("De starter", "done", "Draait", "Sinds 08:01. De assistent is 1 keer gestart.")]
    late = shown(settings, state(last_pass=NOW - timedelta(minutes=11), late=True, launcher=aid_status.Launcher(False, None, 0, False)))
    assert late == [("Laatste ronde", "problem", "12-11 08:49", "Normaal elke minuut."),
                    ("De starter", "info", "Draait niet", "De assistent is met de hand gestart, of staat stil.")]
    assert shown(settings, state(last_pass=None, late=True))[0][1:3] == ("problem", "Nog geen ronde")
    english = shown(settings, state(), language="en")
    assert [(label, word) for label, _, word, _ in english] == [("Last pass", "12-11 08:59"), ("The launcher", "Running")]
    assert english[1][3] == "Since 08:01. The assistant was started once."


def test_the_last_pass_says_what_a_daily_digest_that_does_not_come_means(settings):
    """Whoever gets a daily digest hears from its silence that the assistant stands still: the row of the last pass says from what time.
    It has no row of its own, and nothing says it while the digest is not a daily one."""
    daily = load_settings_of(settings, digest="daily", digest_time="16:30")
    assert shown(daily, state())[0] == ("Laatste ronde", "done", "12-11 08:59",
                                        "Normaal elke minuut. Komt het dagoverzicht na 16:30 niet binnen, dan staat de assistent stil.")
    assert "If the daily digest has not arrived by 16:30, the assistant is not running." in shown(daily, state(), language="en")[0][3]
    assert "dagoverzicht" not in str(shown(load_settings_of(settings, digest="per_case"), state())) and len(shown(daily, state())) == 2


def test_a_time_is_told_as_short_as_it_can_be():
    """Of today the hour alone, of another day the day too, and the year only when it is another one: a buyer reads "sinds 08:49"."""
    assert time_of(datetime(2026, 11, 12, 8, 49), NOW) == "08:49" and time_of(datetime(2026, 11, 12, 8, 49), NOW, day=True) == "12-11 08:49"
    assert time_of(datetime(2026, 11, 11, 23, 5), NOW) == "11-11 23:05" and time_of(datetime(2025, 12, 31, 8, 0), NOW) == "31-12-2025 08:00"
    assert time_of(None, NOW) == "?"


def test_no_row_repeats_what_the_list_at_the_left_says(settings):
    """The mailbox, what reads the documents and the connection to Exact each have a sign in the list, which stands beside this section on
    the same screen. A row says no more of them while they work, nor while the one problem of them is the verdict."""
    lapsed = state(mailbox=aid_status.Mailbox("read", datetime(2026, 11, 12, 8, 0), datetime(2026, 11, 12, 8, 30), 3, datetime(2026, 11, 12, 8, 40)))
    names = {strings[key] for strings in STRINGS.values() for key in ("mailbox_row:mailbox", "mailbox_row:read", "exact_title")}
    for assistant in (state(), lapsed, state(reader="llm", refused=1), state(reader="foundry")):
        for language in STRINGS:
            assert not names & {label for label, *_ in shown(settings, assistant, language=language)}


def test_the_list_has_a_loud_sign_at_the_section_that_helps():
    """What the verdict or a row tells of one of the three, the list at the left tells too, with a loud sign at the section that helps: a
    sign-in that lapsed, a store that is refused and a folder that cannot be read at "Postvak", a service that fails, that refused, or that
    has no key at "Documenten lezen", parts that are still to set up at "Koppeling met Exact"."""
    def loud(**given) -> list[str]:
        marks = rail_marks(**({"mailbox": "connected", "exact_set": 3, "exact_total": 3, "assistant": "running"} | given))
        return [place for place, mark in marks.items() if mark.tone in LOUD]

    assert loud() == []
    assert [loud(mailbox=mailbox) for mailbox in ("lapsed", "store", "not_read", "orders_not_read")] == [["koppelingen"]] * 4 and loud(unsent=1) == ["koppelingen"]
    assert [loud(reader="llm", reading=how) for how in ("down", "refused")] == [["lezen"]] * 2 == [loud(reader="foundry", reading=how) for how in ("down", "no_key")]
    assert loud(exact_set=2) == loud(exact_set=0) == ["exact"]


def test_a_row_links_to_the_place_that_helps(settings):
    """Where there is something to do, a row links to its place: a refused store and a folder that cannot be read to "Postvak", a service
    that fails to "Documenten lezen". The link has its place behind its words for a screen reader."""
    text = assistant_status_html(settings, state(store_refused=True, stopped=True), [], NOW)
    assert links(text) == {"Beveiligde opslag": ("koppelingen", "Openen (Postvak)")}
    down = state(stopped=True, reader="llm", copilot=aid_status.Copilot(datetime(2026, 11, 12, 8, 15), "code", "400", 0), mailbox=failing("orders"))
    assert links(assistant_status_html(settings, down, [], NOW)) == {"Map inkooporders": ("koppelingen", "Openen (Postvak)"),
                                                                     "Documenten lezen": ("lezen", "Openen (Documenten lezen)")}
    assert links(text, "en") == {"Protected store": ("koppelingen", "Open (Mailbox)")} and "<input" not in text and "is-primary" not in text
    assert links(assistant_status_html(settings, state(), [], NOW)) == {}


# --- the verdict ---

def test_one_verdict_says_whether_the_assistant_works(settings):
    """The verdict on top says that the assistant works and when it made its last pass, or tells the most urgent problem and what to
    do about it, with a link to the place that helps. "U hoeft niets te doen." stands there only while no sign of the list at the left asks
    for the buyer: a part to set up, a sign-in, or questions that did not go out, which only the list counts."""
    ready = load_settings_of(settings, export_columns={"po_number": "Order"}, article_columns={"item_code": "Artikel"}, po_layout=object())
    assert told(ready, state()) == ("done", "De assistent werkt", "De laatste ronde was om 08:59. U hoeft niets te doen.", "")
    assert told(ready, state(), language="en") == ("done", "The assistant is running", "The last pass was at 08:59. You need to do nothing.", "")
    assert told(settings, state()) == ("done", "De assistent werkt", "De laatste ronde was om 08:59.", "")
    waits = state(mailbox=aid_status.Mailbox("pending", None, None, 0, None))
    assert told(ready, waits) == ("done", "De assistent werkt", "De laatste ronde was om 08:59.", "")
    unsent = rail_marks(mailbox="connected", exact_set=3, exact_total=3, assistant="running", unsent=6)
    refused = rail_marks(mailbox="connected", exact_set=3, exact_total=3, assistant="running", reader="llm", reading="refused")
    for signs in (unsent, refused):
        assert verdict(assistant_status_html(ready, state(), [], NOW, signs=signs))[2] == "De laatste ronde was om 08:59."
    # the signs as the list drew them a moment ago: the mailbox and Exact are read anew, so that a sign that just went counts no more
    before = rail_marks(mailbox="lapsed", exact_set=1, exact_total=3, assistant="stopped")
    assert verdict(assistant_status_html(ready, state(), [], NOW, signs=before))[2] == "De laatste ronde was om 08:59. U hoeft niets te doen."
    late = state(last_pass=NOW - timedelta(minutes=11), late=True)
    assert told(settings, late) == ("problem", "De assistent staat stil sinds 08:49",
                                    "Zolang hij stilstaat, komt er niets binnen. Start de Inkoopassistent opnieuw, of geef dit door aan de "
                                    "onderzoeker. Is de schijf vol? Maak dan ruimte vrij.", "")
    assert told(settings, state(last_pass=None, late=True)) == (
        "problem", "De assistent staat stil", "Er is nog geen ronde gemaakt. Start de Inkoopassistent, of geef dit door aan de onderzoeker. "
        "Is de schijf vol? Maak dan ruimte vrij.", "")
    both = state(stopped=True, store_refused=True)                                   # the most urgent first, the other has its row
    assert told(settings, both)[1] == "De assistent is stopgezet" and shown(settings, both)[0][0] == "Beveiligde opslag"


@pytest.mark.parametrize("language", ["nl", "en"])
def test_copilot_that_fails_counts_only_cases_that_wait(settings, language):
    """Copilot fails as a whole: how many cases wait and go on by themselves, and the cause. With no case that waits, neither the
    verdict nor a row names a number, as "0 zaken wachten" reads like a count to look into."""
    copilot = aid_status.Copilot(datetime(2026, 11, 12, 8, 15), "code", "400", 0)
    down = state(reader="llm", copilot=copilot)
    text = assistant_status_html(settings, down, [], NOW)
    tone, title, rest, place = verdict(text, language)
    words_of = STRINGS[language]
    assert (tone, title, place) == ("problem", words_of["assistant_verdict:copilot_down"].format(since="08:15"), "lezen")
    assert rest == {"nl": "Oorzaak: code 400.", "en": "Cause: code 400."}[language]
    assert not re.search(r"\b0\b", re.sub(r"\d\d:\d\d", "", words(said(text, language))))
    assert len(shown(settings, down, [], language)) == 2                                             # and no row of cases that wait
    one = verdict(assistant_status_html(settings, down, [waiting("250108", 5)], NOW), language)
    assert one[2] == words_of["assistant_verdict:copilot_down_one"].format(cause="code 400")
    many = verdict(assistant_status_html(settings, down, [waiting("250108", 5), waiting("250109", 6)], NOW), language)
    assert many[2] == words_of["assistant_verdict:copilot_down_many"].format(n=2, cause="code 400")


def failing(orders: str | None) -> aid_status.Mailbox:
    """A linked mailbox that fails since an hour, or whose folder for purchase orders does."""
    since = NOW - timedelta(hours=1)
    error = aid_status.MailboxError(since, "missing", "404")
    return aid_status.Mailbox("read", since, since, 3, None, None if orders else error, orders=error if orders else None, folder="Inkooporders")


def test_every_problem_has_its_verdict_in_both_languages(settings):
    """Each kind of problem of aid/review/status.py has a verdict of its own; a kind without one would leave the page without its
    first line."""
    cases = {"stopped": {"stopped": True}, "given_up": {"launcher": aid_status.Launcher(True, datetime(2026, 11, 12, 8, 1), 2, True)},
             "no_pass_ever": {"last_pass": None, "late": True}, "no_pass": {"last_pass": NOW - timedelta(hours=1), "late": True},
             "store": {"store_refused": True}, "lapsed": {"mailbox": aid_status.Mailbox("pending", None, None, 0, datetime(2026, 11, 12, 8, 40))},
             "copilot_down": {"reader": "llm", "copilot": aid_status.Copilot(datetime(2026, 11, 12, 8, 15), "sign_in", None, 0)},
             "copilot_refused": {"reader": "llm", "refused": 2}, "service_wait": {"reader": "foundry"},
             # package P32: a full disk, a mailbox or a folder of orders that fails, a settings file with a slip, cases nobody can read
             "disk_low": {"disk": (400_000_000, 10 ** 12)}, "settings_unreadable": {"slip": Slip("json", 78, 19)},
             "mailbox_error": {"mailbox": failing(None)}, "orders_error": {"mailbox": failing("orders")},
             "damaged": {"damaged": (("250111_20261112T083000", "result"),)}}
    assert set(cases) == set(aid_status.PROBLEMS)
    for kind, changes in cases.items():
        lines = [waiting("250111", 3)] if kind == "service_wait" else []
        assistant = state(**changes)
        assert aid_status.problems(assistant, lines)[0].kind == kind
        for language in STRINGS:
            tone, title, rest, place = told(settings, assistant, lines, language)
            assert tone == problem_tone(kind) and title and rest and "{" not in title + rest, (kind, language)
            assert title != rest and place == HELPED_AT.get(kind, ""), kind
            # the word of the bar has the same tone: no place says green, or amber, while another says red
            assert rail_marks(mailbox="connected", exact_set=3, exact_total=3, assistant=BAR_STATES[kind])["assistent"].tone == tone, kind
    assert HELPED_AT == {"mailbox_error": "koppelingen", "orders_error": "koppelingen", "store": "koppelingen", "lapsed": "koppelingen",
                         "copilot_down": "lezen", "copilot_refused": "lezen", "service_wait": "lezen"}


def test_each_further_fact_of_today_is_a_row_of_its_own(settings):
    """A runner the launcher gave up after starting it six times, the purchase orders that wait for Copilot (oldest first, each once, its
    words escaped) and a refused store. A problem that is not the verdict stands right under it, above the two rows that are always there;
    the orders that wait stand last. A STOP file is always the verdict, which says what to do, and has no row that says it again."""
    always = ["Laatste ronde", "De starter"]
    assert [label for label, *_ in shown(settings, state(stopped=True))] == always and told(settings, state(stopped=True))[1] == "De assistent is stopgezet"
    gave_up = shown(settings, state(launcher=aid_status.Launcher(True, datetime(2026, 11, 12, 8, 1), 6, True)))
    assert gave_up[1] == ("De starter", "problem", "Gestopt na fouten", "Sinds 08:01. De assistent is 6 keer gestart.")
    copilot = aid_status.Copilot(datetime(2026, 11, 12, 8, 15), "code", "400", 2)
    lines = [waiting("250109", 20), waiting("<b>&", 25), waiting("250108", 30), waiting("250108", 31)]
    down = shown(settings, state(reader="llm", copilot=copilot, store_refused=True), lines)
    assert [label for label, *_ in down] == ["Documenten lezen", *always, "Wachten op Copilot"]
    assert down[0] == ("Documenten lezen", "problem", "Copilot werkt niet", "Sinds 08:15. Oorzaak: code 400.")
    assert down[-1] == ("Wachten op Copilot", "waiting", "3 inkooporders", "Inkooporder 250108, <b>&, 250109.")
    assert told(settings, state(reader="llm", copilot=copilot, store_refused=True), lines)[1] == "Aanmelden kan niet"
    text = assistant_status_html(settings, state(reader="llm"), lines, NOW)
    assert "&lt;b&gt;&amp;" in text and "<b>&" not in text
    one = shown(settings, state(reader="foundry"), [waiting("250110", 5)], "en")
    assert one[2] == ("Waiting for Foundry", "waiting", "1 purchase order", "Purchase order 250110.")
    assert "BadRequest" not in json.dumps(down)


def load_settings_of(settings, **changes):
    return settings.model_copy(update=changes)


@pytest.mark.parametrize("kind, changes, lines, label", [
    ("stopped", {"stopped": True}, [], None),
    ("given_up", {"launcher": aid_status.Launcher(True, datetime(2026, 11, 12, 8, 1), 2, True)}, [], "De starter"),
    ("no_pass_ever", {"last_pass": None, "late": True}, [], "Laatste ronde"),
    ("no_pass", {"last_pass": NOW - timedelta(hours=1), "late": True}, [], "Laatste ronde"),
    ("store", {"store_refused": True}, [], None),
    ("lapsed", {"mailbox": aid_status.Mailbox("pending", None, None, 0, datetime(2026, 11, 12, 8, 40))}, [], None),
    ("copilot_down", {"reader": "llm", "copilot": aid_status.Copilot(datetime(2026, 11, 12, 8, 15), "sign_in", None, 0)}, [], None),
    ("copilot_refused", {"reader": "llm", "refused": 2}, [], None),
    ("service_wait", {"reader": "azure_openai"}, [waiting("250111", 3)], None),
])
def test_each_problem_of_the_assistant_is_told_with_the_sign_of_a_problem(settings, kind, changes, lines, label):
    """What today's section sets in bold (a problem of status.problems, as the strip of "Beoordelen" tells it) is the verdict, in the tone
    it has everywhere (problem_tone) with its icon, and the row of the last pass or of the launcher that it is about has the sign of a
    problem as well; nothing else has."""
    assistant = state(**changes)
    assert [problem.kind for problem in aid_status.problems(assistant, lines)] == [kind]
    assert told(settings, assistant, lines)[0] == problem_tone(kind) == ("attention" if kind == "copilot_refused" else "problem")
    assert [row[0] for row in shown(settings, assistant, lines) if row[1] == "problem"] == ([label] if label else [])


def test_failures_of_the_last_days_without_a_problem_are_no_problem(settings):
    """Copilot reads and a case failed for it yesterday, but the runner counts no refusal now: today's line names the failure and is not
    bold (status.problems is empty), so the verdict is that the assistant works. The tone is that of status.problems, never of a
    comparison of texts."""
    failed = [aid_status.CaseLine("case-x", "250120", None, NOW - timedelta(days=1), "failed", "copilot")]
    assistant = state(reader="llm")
    assert aid_status.problems(assistant, failed) == [] and told(settings, assistant, failed)[0] == "done"
    assert [row for row in shown(settings, assistant, failed) if row[1] == "problem"] == []
    refusing = told(settings, state(reader="llm", refused=1), failed)                    # the runner counts a refusal: worth a look
    assert (refusing[0], refusing[2]) == ("attention", STRINGS["nl"]["reader_state:refused"].format(n=1))


def test_the_head_says_what_the_section_is_for_in_both_languages(settings):
    """The head: the section's name, one line of what it is for, and "Vernieuwen" at the right, which presses today's button (hidden)."""
    text = assistant_status_html(settings, state(), [], NOW)
    for language, title, lead, refresh in (("nl", "Stand van de assistent", "Of alles nog werkt, en wie u helpt.", "Vernieuwen"),
                                           ("en", "The assistant's state", "Whether everything still works, and who helps you.", "Refresh")):
        [head] = re.findall(r'<header class="ia-head">(.*?)</header>', said(text, language))
        assert words(re.search(r"<h2>(.*?)</h2>(.*?)</div>", head)[1]) == title
        assert words(re.search(r'<p class="ia-state">(.*?)</p>', head)[1]) == lead
        [(act, inside_it)] = re.findall(r'<button type="button" class="ia-btn" data-act="([\w-]+)">(.*?)</button>', head)
        assert act == "assistant-refresh" and inside_it.startswith(ICONS["refresh"]) and words(inside_it) == refresh
    assert text.startswith('<div class="ia-both">') and text.index("<header") < text.index("is-large") < text.index("ia-facts")


def test_the_new_words_are_in_both_languages():
    begins = ("assistant_row:", "assistant_word:", "assistant_detail:", "assistant_verdict:", "assistant_about:", "assistant_cause:")
    keys = sorted(key for key in STRINGS["nl"] if key.startswith(begins))
    assert keys == sorted(key for key in STRINGS["en"] if key.startswith(begins))
    assert len(keys) >= 12
    for language in ("nl", "en"):
        texts = [STRINGS[language][key] for key in [*keys, "assistant_lead", "assistant_open", "assistant_log_fold"]]
        assert all(texts) and not [text for text in texts if "\u2014" in text or "\u2013" in text], language


# --- the section on the page ---

def test_the_rows_stand_in_the_place_of_todays_lines_which_stay_hidden_as_their_carrier(tmp_path, madeup_out):
    """The section shows its head, its verdict and its rows (assistant-status) first, then the answer of "Vernieuwen", the row "Klaar voor
    gebruik" (ready-rows), the three rows under "Hulp", and the fold of the log and the log with its note. Today's lines (assistant-lines),
    today's refresh button and the fold of before (ready-fold) stay in the page, hidden by a class: the ones are written, the button is
    pressed by "Vernieuwen" in the head."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    assistant = section(page, "assistent")
    status, lines = with_id(page, "assistant-status"), with_id(page, "assistant-lines")
    whole = with_id(page, "assistant-page")
    assert isinstance(status, gr.HTML) and whole.children[0] is status and [child for child in assistant.children if child is not whole] == []
    assert "ia-hidden-carrier" in lines.elem_classes and lines in inside(assistant)
    assert "ia-hidden-carrier" in with_id(page, "assistant-refresh").elem_classes
    assert '"assistant-refresh"' in json.dumps(re.findall(r'data-act="([^"]+)"', status.value)) and "ia-facts" not in status.value
    row = with_id(page, "assistant-refresh-row")
    assert isinstance(row, gr.Row) and [block.elem_id for block in inside(row)[1:]] == ["assistant-refresh", "assistant-note"]
    note = with_id(page, "assistant-note")
    # "Stand bijgewerkt om ..." as information: the answer tells that the button was pressed and when, not that the read succeeded
    assert note.elem_classes == ["answer", "ia-answer", "tone-info"]
    order = [block.elem_id for block in inside(whole)[1:] if getattr(block, "elem_id", None)]
    assert order == ["assistant-status", "assistant-lines", "assistant-refresh-row", "assistant-refresh", "assistant-note",
                     "ready-fold", "ready-lead", "ready-rows", "assistant-help", "assistant-help-head",
                     "help-contact-block", "help-contact-row", "help-contact", "help-contact-note",
                     "selftest-block", "selftest-row", "selftest-button", "selftest-answer",
                     "support-block", "support-row", "support-button", "support-answer",
                     "assistant-log-fold", "assistant-log-box", "assistant-log", "assistant-log-help"]
    assert "ia-hidden-carrier" in with_id(page, "ready-fold").elem_classes


def test_the_three_rows_under_hulp_say_what_they_are_for_and_hold_their_field_or_button(tmp_path, madeup_out):
    """Under the heading "Hulp" three rows: who helps, with the field at its right, the self-test and the help file, each with its button. The
    name, the line and the button of a row stand in both languages, so that the language switch asks nothing; the answer of a press takes the
    place of the line. The headings, the introductions and the buttons of before stay in the page as carriers of their handlers, and the
    script presses them."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    head = with_id(page, "assistant-help-head").value
    assert [words(said(head, language)) for language in STRINGS] == ["Hulp", "Help"] and '<h3 class="ia-sub">' in head
    told = {"help-contact": (["Wie helpt u", "Een naam met telefoonnummer of e-mailadres. Staat in de teksten van de pagina."], "Who helps you"),
            "selftest": (["Zelftest", "Een paar verzonnen bevestigingen nakijken. Hooguit een minuut, zonder iets te versturen."], "Self-test"),
            "support": (["Hulpbestand", "Een tekstbestand voor wie u helpt, zonder documenten, adressen en sleutels."], "Help file")}
    for name, (nl, en) in told.items():
        row = with_id(page, f"{name}-row").value
        assert [words(part) for part in re.findall(r"<b>(.*?)</b><span>(.*?)</span></div>", said(row, "nl"))[0]] == nl
        assert words(re.search(r"<b>(.*?)</b>", said(row, "en"))[1]) == en
        block = with_id(page, f"{name}-block")
        assert "ia-help-row" in block.elem_classes
        told_before = [child for child in inside(block) if isinstance(child, gr.Markdown) and child.value]
        assert told_before and all("ia-hidden-carrier" in child.elem_classes for child in told_before)
    field = with_id(page, "help-contact")
    assert isinstance(field, gr.Textbox) and field.label == STRINGS["nl"]["help_contact_label"]              # a screen reader hears the question
    for name, act, (nl, en) in (("selftest", "selftest-start", ("Zelftest starten", "Start the self-test")),
                                ("support", "support-make", ("Hulpbestand maken", "Make a help file"))):
        row, carrier = with_id(page, f"{name}-row").value, with_id(page, f"{name}-button")
        for language, said_ in (("nl", nl), ("en", en)):
            assert re.findall(rf'<button type="button" class="ia-btn" data-act="{act}">(.*?)</button>', said(row, language)) == [f'<span lang="{language}">{said_}</span>']
        assert isinstance(carrier, gr.Button) and "ia-hidden-carrier" in carrier.elem_classes and carrier.value == nl
        assert f"'{act}': '#{name}-button'" in view_exact.JS
    css = view_exact.CSS
    assert rule(css, "#assistant-help .ia-help-row:has(> .answer p) .ia-fact-what > span") == {"display": "none"}
    assert rule(css, "#settings-sections #assistant-help .ia-help-row > .block.answer")["grid-area"] == "2 / 2"
    assert rule(css, "#assistant-help #help-contact")["width"] == "328px"


def test_klaar_voor_gebruik_opens_a_page_of_its_own_in_the_section_and_leads_back():
    """The link of the row shows the page in the place of everything else of the section, by the script and the style rules alone, and the way
    back shows the section again. The page stays open while one of its links leads to another section; a press on the section while it
    is open, on the state at the foot of the bar and on the way to the help file opens the first page. "U hoeft niets te doen." does not
    stand over a row that asks for something."""
    css, js = view_exact.CSS, view_exact.JS
    for hidden in ('#assistant-page:not([data-view="ready"]) .ia-ready-page', '#assistant-page[data-view="ready"] .ia-ready-row',
                   '#assistant-page[data-view="ready"] > :not(#ready-rows)'):
        assert rule(css, hidden) == {"display": "none"}
    assert rule(css, "#assistant-page:has(.ia-ready-row .tone-attention) .ia-nothing") == {"display": "none"}
    text = assistant_status_html(SETTINGS.model_copy(update={"export_columns": {"po_number": "Order"}, "article_columns": {"item_code": "Artikel"},
                                                             "po_layout": object()}), state(), [], NOW)
    assert '<span class="ia-nothing"><span lang="nl">U hoeft niets te doen.</span>' in text
    for act in ("ready-open", "ready-close", "ready-help"):
        assert f"press.dataset.act === '{act}'" in js
    assert "['assistent', 'hulpbestand'].includes(press.dataset.iaGo)" in js and "press.getAttribute('aria-selected') === 'true'" in js


def test_the_log_stays_with_its_note(tmp_path, madeup_out):
    """The log is a quiet box that cannot be edited, of today's size and label, and its note stands right under it, in one column
    of their own: whom the lines are for is never apart from them. The line that opens it stands above it, in both languages, and
    is no part of what a handler writes, so that an open log stays open."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    box, log, note = with_id(page, "assistant-log-box"), with_id(page, "assistant-log"), with_id(page, "assistant-log-help")
    held = [block for block in inside(box)[1:] if type(block).__name__ != "Form"]     # the page library puts a field in a form
    assert isinstance(box, gr.Column) and held == [log, note] and "ia-state-log" in box.elem_classes
    assert (log.interactive, log.lines, log.max_lines, log.label) == (False, 15, 15, STRINGS["nl"]["assistant_log"])          # round 2, Task 4: fifteen lines
    assert note.value == STRINGS["nl"]["assistant_log_help"]
    fold = with_id(page, "assistant-log-fold")
    assert fold.value.startswith('<details class="ia-both exact-fold"><summary>') and " open" not in fold.value
    assert [words(said(fold.value, language)) for language in STRINGS] == ["Meldingen van de assistent (runner.log)",
                                                                           "Messages of the assistant (runner.log)"]
    assert not [f for f in page.fns.values() if fold in f.outputs or fold in f.inputs]
    written = rule(view_exact.CSS, "#settings-sections #assistant-log textarea")
    assert "monospace" in written["font-family"] and written["line-height"] == "20px"


def test_the_log_opens_in_sight_and_fits_in_a_window_of_768_px():
    """The rows of the assistant, "Klaar voor gebruik" and "Hulp" fill a window of 768 px, so the log opens under them in the pane of the
    section, which scrolls; the script brings its box into sight. The box is never higher than a window, keeps some lines in any window,
    and its lines scroll inside it."""
    high = rule(view_exact.CSS, "#settings-sections #assistant-log textarea")["max-height"]
    least, rest, most = map(int, re.fullmatch(r"clamp\((\d+)px, calc\(100vh - (\d+)px\), (\d+)px\)", high).groups())
    assert least >= 5 * 20 and 768 - rest >= 12 * 20 and most <= 600 and rest >= 200                 # the label, the note and the line that opens it
    script = view_exact.JS
    assert "closest('#assistant-log-fold')" in script and "box.scrollIntoView({ block: 'nearest' })" in script


def test_the_rows_are_lower_while_the_assistant_has_more_to_tell():
    """On a good day a row is 62 px high. With two problems beside the verdict or more, the rows are 52 px, so that all of them and "Hulp"
    stay in sight in a window of 768 px."""
    css = view_exact.CSS
    many = "#assistant-page:has(> #assistant-status .ia-fact:nth-child(4))"
    for row in ("> #assistant-status .ia-fact", ".ia-ready-row .ia-fact"):
        assert rule(css, f"{many} {row}") == {"min-height": "52px", "padding": "5px 0"}


def test_the_rows_are_read_on_todays_triggers_and_relabelled_without_the_queue(tmp_path, madeup_out):
    """assistant_status_shown is bound where today's lines are read: the section chosen, "Vernieuwen" pressed, after a save of who helps, after a
    restore of the settings file, and after the strip's button of "Beoordelen" (chained after today's read, so that the strip's button keeps its one follower); and
    on the language switch, skipping the queue, as the one listener of the section's new words. It reads the language only and
    writes the rows only."""
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    assistant, refresh, status = section(page, "assistent"), with_id(page, "assistant-refresh"), with_id(page, "assistant-status")
    [language] = [block for block in page.blocks.values() if getattr(block, "label", None) == STRINGS["nl"]["language"]]
    bound = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == NAME]
    assert all(f.inputs == [language] and f.outputs == [status] and f.show_progress == "hidden" for f in bound)
    targets = sorted(sorted(f.targets, key=str) for f in bound if f.trigger_after is None)
    assert targets == sorted([sorted([(assistant._id, "select"), (refresh._id, "click")], key=str), [(language._id, "change")]])
    [switch] = [f for f in bound if f.targets == [(language._id, "change")]]
    assert switch.queue is False
    chained = [page.fns[f.trigger_after] for f in bound if f.trigger_after is not None]
    assert all(getattr(after.fn, "__name__", "") == "assistant_shown" for after in chained)
    before = [page.fns[after.trigger_after] for after in chained]
    # the name of who helps stands in its lines, and a settings file put back is one of them
    assert sorted(getattr(f.fn, "__name__", "") for f in before) == ["help_contact_saved", "restore_pressed", "strip_acted"]
    writes = {getattr(f.fn, "__name__", "") for f in page.fns.values() if status in f.outputs}
    assert writes == {NAME, FOLLOWED}


def test_nobody_hears_that_there_is_nothing_to_do_while_a_service_cannot_read(tmp_path, madeup_out, settings):
    """Copilot in use with nobody signed in: "Documenten lezen" and the list at the left say so at once, while the assistant notes it only
    once it tried a document. Until then the verdict says that the assistant works, but not that there is nothing to do."""
    path, page, made = tab(tmp_path, madeup_out, **(SIX | {"reader": "llm", "ms_client_id": None}))
    listed = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "rail_filled")("nl")[0]
    assert STRINGS["nl"]["rail_state:reading_down"].format(service="Copilot") in listed
    # what the assistant noted itself keeps its own words
    down = state(reader="llm", copilot=aid_status.Copilot(datetime(2026, 11, 12, 8, 15), "sign_in", None, 0))
    assert assistant_status_html(settings, down, [], NOW, "x") == assistant_status_html(settings, down, [], NOW)
    ready = load_settings_of(settings, export_columns={"po_number": "Order"}, article_columns={"item_code": "Artikel"}, po_layout=object())
    assert verdict(assistant_status_html(ready, state(reader="llm"), [], NOW), "nl")[2] == "De laatste ronde was om 08:59. U hoeft niets te doen."
    assert verdict(assistant_status_html(ready, state(reader="llm"), [], NOW, "x"), "nl")[2] == "De laatste ronde was om 08:59."


def test_the_rows_follow_the_page_timer(tmp_path, madeup_out, monkeypatch):
    """assistant_status_followed reads the rows again at the page's timer, as the rail is, so that the rows and the rail's word under
    the section never tell two things: a pass that grows late while the section is open turns its row within a tick. It reads the
    language and the rows the page shows, and gives the rows only when they changed, else an update that changes nothing; a file
    that cannot be read leaves the rows as they are. Without the queue and without a progress mark, as the rail's listener."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    status = with_id(page, "assistant-status")
    [language] = [block for block in page.blocks.values() if getattr(block, "label", None) == STRINGS["nl"]["language"]]
    [timer] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    [followed] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == FOLLOWED]
    assert followed.targets == [(timer._id, "tick")] and followed.trigger_after is None
    assert followed.inputs == [language, status] and followed.outputs == [status]
    assert followed.queue is False and followed.show_progress == "hidden"
    [shown_now] = {f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == NAME}
    root = tmp_path / "cases"
    root.mkdir(exist_ok=True)
    digest = root / "digest_state.json"
    digest.write_text(json.dumps({"last_sent": None, "reported": [], "skipped": []}), encoding="utf-8")
    os.utime(digest, ((NOW - timedelta(minutes=1)).timestamp(),) * 2)
    launcher_state(path, NOW.timestamp() - 5)
    rows_now = shown_now("nl")
    assert followed.fn("nl", rows_now) == SAME                                        # nothing changed: nothing redrawn
    assert followed.fn("nl", status.value) == rows_now                                 # the lead alone, as the page starts: the rows
    os.utime(digest, ((NOW - timedelta(minutes=11)).timestamp(),) * 2)                 # the pass grows late
    late = followed.fn("nl", rows_now)
    assert rows(late)[0][:3] == ("Laatste ronde", "problem", "12-11 08:49") and verdict(late)[0] == "problem"
    assert followed.fn("en", late) == SAME                                             # both languages stand in it: nothing to redraw
    assert rows(late, "en")[0][0] == "Last pass"
    (path.parent / "STOP").write_text("", encoding="utf-8")
    assert verdict(followed.fn("nl", late))[1] == "De assistent is stopgezet"
    for broken in (OSError("made-up: the file is held by another program"), ValueError("made-up: no settings")):
        def held_open(*args, broken=broken, **kwargs):
            raise broken
        monkeypatch.setattr("aid.review.status.case_lines", held_open)
        assert followed.fn("nl", late) == SAME


def test_the_handler_reads_the_files_of_this_pc_and_leaves_the_rows_when_they_cannot_be_read(tmp_path, madeup_out, monkeypatch):
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    [fn] = {f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == NAME}
    root = tmp_path / "cases"
    root.mkdir(exist_ok=True)
    digest = root / "digest_state.json"
    digest.write_text(json.dumps({"last_sent": None, "reported": [], "skipped": []}), encoding="utf-8")
    os.utime(digest, ((NOW - timedelta(minutes=1)).timestamp(),) * 2)
    launcher_state(path, NOW.timestamp() - 5)
    found = rows(fn("nl"))
    assert [row[:3] for row in found] == [("Laatste ronde", "done", "12-11 08:59"), ("De starter", "done", "Draait")]
    assert found[0][3].startswith("Normaal elke minuut.") and found[1][3] == "Sinds 08:01. De assistent is 1 keer gestart."
    assert fn("en") == fn("nl") and [label for label, *_ in rows(fn("en"), "en")][:2] == ["Last pass", "The launcher"]
    (path.parent / "STOP").write_text("", encoding="utf-8")
    assert verdict(fn("nl"))[1] == "De assistent is stopgezet"

    def held_open(*args, **kwargs):
        raise OSError("made-up: the file is held by another program")
    monkeypatch.setattr("aid.review.status.case_lines", held_open)
    assert fn("nl") == SAME


def test_without_a_settings_file_or_on_a_public_link_there_are_no_rows(tmp_path, madeup_out):
    """The tab's two early states show their one line as today: no section, so no rows and no handler of them."""
    for page in (build_app(deps(tmp_path / "nofile", madeup_out)), tab(tmp_path / "public", madeup_out, share=True)[1]):
        assert not {NAME, FOLLOWED} & {getattr(f.fn, "__name__", "") for f in page.fns.values()}
        assert not [block for block in page.blocks.values() if getattr(block, "elem_id", None) in ("assistant-status", "assistant-log-box")]


SLIP = Slip("json", 78, 19)
SINCE = datetime(2026, 11, 12, 8, 0)


@pytest.mark.parametrize("kind, changes, title, text, row", [
    ("mailbox_error", {"mailbox": failing(None)}, "De assistent leest uw postvak niet",
     "Sinds 08:00: de map bestaat niet meer. Is hij in Outlook verplaatst of verwijderd? Nieuwe bevestigingen komen pas weer binnen als dit is "
     "opgelost. Geef dit door aan uw beheerder.",
     ("Postvak", "problem", "Niet gelezen", "Sinds 08:00: de map bestaat niet meer. Is hij in Outlook verplaatst of verwijderd?")),
    ("orders_error", {"mailbox": failing("orders")}, "De assistent leest de map met inkooporders niet",
     "Map Inkooporders, sinds 08:00: de map bestaat niet meer. Is hij in Outlook verplaatst of verwijderd? Nieuwe inkooporders komen pas weer "
     "binnen als dit is opgelost. Geef dit door aan uw beheerder.",
     ("Map inkooporders", "problem", "Niet gelezen", "Inkooporders, sinds 08:00: de map bestaat niet meer. Is hij in Outlook verplaatst of verwijderd?")),
    ("disk_low", {"disk": (400_000_000, 10 ** 12)}, "De schijf is bijna vol",
     "Nog 0,4 GB vrij. Is hij vol, dan staat de assistent stil. Maak ruimte vrij, bijvoorbeeld door downloads te verwijderen.",
     ("Schijf", "problem", "Bijna vol", "Nog 0,4 GB vrij. Is hij vol, dan staat de assistent stil. Maak ruimte vrij.")),
    ("settings_unreadable", {"slip": SLIP}, "Het instellingenbestand heeft een fout",
     "Regel 78, teken 19. De assistent werkt met de oude waarden. Geef dit door aan uw beheerder.",
     ("Instellingenbestand", "problem", "Fout in het bestand", "Regel 78, teken 19. De assistent werkt met de oude waarden.")),
    ("damaged", {"damaged": (("250111_20261112T083000", "result"),)}, "1 zaak is onleesbaar",
     "Zaak 250111_20261112T083000. Geef het document nog eens aan de assistent; het staat in inbox/processed. De assistent controleert het dan "
     "vanaf het begin, ook als de zaak al was afgehandeld.",
     ("Zaken", "attention", "1 onleesbaar", "Zaak 250111_20261112T083000. Geef het document nog eens aan de assistent; het staat in inbox/processed.")),
])
def test_the_five_problems_of_the_set_up_work_have_a_verdict_and_a_row(settings, kind, changes, title, text, row):
    """The mailbox, the folder of the orders, the disk, the settings file and a case that cannot be read (package P32): as the most urgent
    problem the verdict says since when, why and what to do; under a more urgent one the same problem is the first row, with a word that
    says what is wrong. Never both: main showed the mailbox twice, once in green."""
    alone, under = state(**changes), state(**changes, stopped=True)
    assert told(settings, alone)[1:3] == (title, text) and told(settings, alone)[0] == problem_tone(kind)
    assert [label for label, *_ in shown(settings, alone)] == ["Laatste ronde", "De starter"]
    assert told(settings, under)[1] == "De assistent is stopgezet" and shown(settings, under)[0] == row and len(shown(settings, under)) == 3
    assert [label for label, *_ in shown(settings, under, language="en")][1:] == ["Last pass", "The launcher"]


def test_the_problems_stand_in_the_order_of_the_one_table(settings):
    """All of them at once: the first of status.PROBLEMS is the verdict, and every other one is a row in that order, each once."""
    all_at_once = state(stopped=True, disk=(400_000_000, 10 ** 12), store_refused=True, slip=SLIP, reader="llm", refused=1,
                        mailbox=failing(None)._replace(orders=aid_status.MailboxError(SINCE, "denied", "403")), damaged=(("a", "result"), ("b", "state")))
    kinds = [problem.kind for problem in aid_status.problems(all_at_once, [])]
    assert kinds == [kind for kind in PROBLEMS if kind in kinds] and len(kinds) == 8
    found = shown(settings, all_at_once)
    assert [label for label, *_ in found] == ["Schijf", "Beveiligde opslag", "Postvak", "Map inkooporders", "Instellingenbestand", "Documenten lezen",
                                              "Zaken", "Laatste ronde", "De starter"]
    assert [tone for _, tone, *_ in found[:7]] == [problem_tone(kind) for kind in kinds[1:]] and found[6][2] == "2 onleesbaar"


def test_the_verdict_of_a_slip_sends_the_buyer_to_the_button_only_while_it_is_there(settings):
    """The notice above the settings has the button that puts the last working version back while a copy is kept: the verdict points there;
    without a copy it says whom to ask. A file that is missing or held by another program has no fault in it."""
    def told_of(slip, **given):
        return verdict(assistant_status_html(settings, state(slip=slip), [], NOW, **given))[1:3]
    assert told_of(SLIP, restorable=True) == ("Het instellingenbestand heeft een fout",
                                              "Regel 78, teken 19. De assistent werkt met de oude waarden. Zet hierboven de laatste werkende versie terug.")
    assert told_of(Slip("fields", None, None), restorable=False) == ("Het instellingenbestand heeft een fout",
                                                                     "De assistent werkt met de oude waarden. Geef dit door aan uw beheerder.")
    for kind in ("missing", "unreadable"):
        assert told_of(Slip(kind, None, None))[0] == "Het instellingenbestand kan niet worden gelezen"
