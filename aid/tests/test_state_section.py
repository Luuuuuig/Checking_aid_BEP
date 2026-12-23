"""Tests of the section "Stand van de assistent" in the settings redesign (plan of 3 December 2026, Task 7): status rows in the place
of today's sentences, in one piece of HTML (assistant-status) under a lead that says what the section is for, each row a label, the
icon and word of its state and today's sentence or its facts as its detail, a problem of the assistant (status.problems, the bold
lines of today) always a row in the tone of a problem; "Stand van de assistent vernieuwen" with its answer beside it; the log in a
quiet box with its note right under it; and the style rules of all this (STATE_CSS of aid/review/look.py). Today's handlers keep
their wiring and today's lines stay in the page, hidden, as what they write; the new handlers are assistant_status_shown, bound on
today's triggers of the lines and, skipping the queue, on the language switch, and assistant_status_followed, which reads the rows
again at the page's timer, as the rail is read."""
import html
import json
import os
import re
from datetime import datetime, timedelta

import pytest

from aid.review import look
from aid.review import status as aid_status
from aid.review.i18n import STRINGS
from aid.review.page import DAY_FORM, _trigger_text, _when, assistant_status_html, build_app, import_gradio
from aid.review.rows import ICONS
from aid.settings import Slip, load_settings
from aid.tests.conftest import deps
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


def rows(text: str) -> list[tuple[str, str, str, str]]:
    """The status rows of the section's HTML as (label, tone, word, detail), unescaped; each row's icon is that of its tone."""
    found = []
    for tone, body in re.findall(r'<div class="ia-status-row tone-(\w+)">(.*?)</div>', text):
        label = re.search(r'<span class="ia-status-label">(.*?)</span>', body)[1]
        assert ICONS[tone] in body, (tone, body)                                 # never by colour alone: its icon beside its word
        word = re.search(r'<span class="ia-status-word">(.*?)</span>', body)[1]
        detail = re.search(r'<span class="ia-status-detail">(.*?)</span>', body)
        found.append((html.unescape(label), tone, html.unescape(word), html.unescape(detail[1]) if detail else ""))
    return found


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
    documents saved, so that the word of the row and today's sentence of the mailbox agree."""
    path, _, _ = tab(tmp_path, madeup_out, **SIX)
    (tmp_path / "cases").mkdir(exist_ok=True)
    mailbox = {"mailbox": None, "folder": FOLDER, "connected_at": "2026-11-12T08:00:00", "delta_link": "made-up",
               "last_sync": "2026-11-12T08:30:00", "saved": 3, "known": []}
    (tmp_path / "cases" / "mailbox_state.json").write_text(json.dumps(mailbox), encoding="utf-8")
    return load_settings(path)


SET_UP_ROWS = {STRINGS[language][f"assistant_row:{key}"] for language in ("nl", "en") for key in ("limit", "digest", "disk", "settings_file")}


def shown(settings, assistant: aid_status.Assistant, lines=(), language: str = "nl") -> list[tuple[str, str, str, str]]:
    """The rows of the facts of today. The rows of the set-up work (the authorization limit, the daily digest, a full disk, a settings file
    with a slip, aid/tests/test_attention.py and test_ready.py) stand after them and are left out here."""
    return [row for row in rows(assistant_status_html(settings, assistant, list(lines), NOW, STRINGS[language])) if row[0] not in SET_UP_ROWS]


def set_up(settings, assistant: aid_status.Assistant, language: str = "nl") -> list[tuple[str, str, str, str]]:
    """Only the rows of the set-up work."""
    return [row for row in rows(assistant_status_html(settings, assistant, [], NOW, STRINGS[language])) if row[0] in SET_UP_ROWS]


# --- the rows ---

def test_state_rows_for_running_stopped_and_lapsed(settings):
    """All well: the last pass "Loopt" with its time, the launcher "Draait" with since when and how often it started the assistant,
    the mailbox in the word and tone of the rail with today's sentence of its state, and what reads the documents. A pass that is
    late is "Staat stil" with today's sentence of what to do, and none yet "Nog geen ronde"; a launcher that runs not is a fact, no
    problem; a sign-in that lapsed is "Aanmelding verlopen" with today's sentence of the lapse before the state of the mailbox."""
    nl = STRINGS["nl"]
    trigger = _trigger_text(settings, nl, DAY_FORM)
    assert trigger == nl["settings_trigger_on"].format(since=_when("2026-11-12T08:00:00", DAY_FORM),
                                                       last=_when("2026-11-12T08:30:00", DAY_FORM), saved=3)
    assert shown(settings, state()) == [
        ("Laatste ronde", "done", "Loopt", "12-11-2026 08:59"),
        ("De starter", "done", "Draait", "sinds 12-11-2026 08:01 · de assistent is 1 keer gestart"),
        ("Postvak", "done", "Verbonden", trigger),
        ("Documenten lezen", "done", "Zonder AI", "")]
    late = shown(settings, state(last_pass=NOW - timedelta(minutes=11), late=True, launcher=aid_status.Launcher(False, None, 0, False)))
    assert late[:2] == [("Laatste ronde", "problem", "Staat stil", nl["assistant_pass_old"].format(time="12-11-2026 08:49")),
                        ("De starter", "info", "Draait niet", "De assistent is met de hand gestart, of staat stil.")]
    assert shown(settings, state(last_pass=None, late=True))[0] == ("Laatste ronde", "problem", "Nog geen ronde", nl["assistant_pass_none"])
    lapsed = state(mailbox=aid_status.Mailbox("read", datetime(2026, 11, 12, 8, 0), datetime(2026, 11, 12, 8, 30), 3, datetime(2026, 11, 12, 8, 40)))
    assert shown(settings, lapsed)[2] == ("Postvak", "problem", "Aanmelding verlopen",
                                          f"{nl['assistant_lapsed'].format(since='12-11-2026 08:40')} {trigger}")
    english = shown(settings, lapsed, language="en")
    assert [(label, word) for label, _, word, _ in english] == [("Last pass", "Running"), ("The launcher", "Running"),
                                                                ("Mailbox", "Sign-in lapsed"), ("Reading documents", "Without AI")]
    assert english[1][3] == "since 12-11-2026 08:01 · the assistant was started once"


def test_each_further_fact_of_today_is_a_row_of_its_own(settings):
    """A STOP file, a runner the launcher gave up after starting it six times, the purchase orders that wait for Copilot (oldest
    first, each once, its words escaped), Copilot failing and a refused store: each the row of a problem with today's sentence, or
    of waiting with the orders; the watched folder is the word of the rail with today's sentence, as information."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    stop = shown(settings, state(stopped=True))
    assert [label for label, *_ in stop] == ["Laatste ronde", "De starter", "STOP-bestand", "Postvak", "Documenten lezen"]
    assert stop[2] == ("STOP-bestand", "problem", "Aanwezig", nl["assistant_stop"])
    gave_up = shown(settings, state(launcher=aid_status.Launcher(True, datetime(2026, 11, 12, 8, 1), 6, True)))
    assert gave_up[1] == ("De starter", "problem", "Gestopt na fouten",
                          f"sinds 12-11-2026 08:01 · de assistent is 6 keer gestart. {nl['assistant_given_up']}")
    copilot = aid_status.Copilot(datetime(2026, 11, 12, 8, 15), "code", "400", 2)
    lines = [waiting("250109", 20), waiting("<b>&", 25), waiting("250108", 30), waiting("250108", 31)]
    down = shown(settings, state(reader="llm", copilot=copilot, store_refused=True), lines)
    assert down[3:] == [
        ("Documenten lezen", "problem", "Met Copilot", nl["reader_state:down"].format(since="12-11-2026 08:15", cause="code 400", n=4)),
        ("Wachten op Copilot", "waiting", "3 inkooporders", "inkooporder 250108, <b>&, 250109"),
        ("Beveiligde opslag", "problem", "Geweigerd", nl["assistant_store"])]
    text = assistant_status_html(settings, state(reader="llm"), lines, NOW, nl)
    assert "&lt;b&gt;&amp;" in text and "<b>" not in text
    one = shown(settings, state(reader="foundry"), [waiting("250110", 5)], "en")
    assert one[3][:2] == ("Reading documents", "problem") and one[4] == ("Waiting for Foundry", "waiting", "1 purchase order", "purchase order 250110")
    folder = load_settings_of(settings, mail_folder=None)
    off = shown(folder, state(mailbox=aid_status.Mailbox("off", None, None, 0, None)))
    assert off[2] == ("Postvak", "info", "Bewaakte map", nl["settings_trigger_off"])
    assert en["assistant_word:stop"] == "Present" and "BadRequest" not in json.dumps(down)


def load_settings_of(settings, **changes):
    return settings.model_copy(update=changes)


@pytest.mark.parametrize("kind, changes, lines, label", [
    ("stopped", {"stopped": True}, [], "STOP-bestand"),
    ("given_up", {"launcher": aid_status.Launcher(True, datetime(2026, 11, 12, 8, 1), 2, True)}, [], "De starter"),
    ("no_pass_ever", {"last_pass": None, "late": True}, [], "Laatste ronde"),
    ("no_pass", {"last_pass": NOW - timedelta(hours=1), "late": True}, [], "Laatste ronde"),
    ("store", {"store_refused": True}, [], "Beveiligde opslag"),
    ("lapsed", {"mailbox": aid_status.Mailbox("pending", None, None, 0, datetime(2026, 11, 12, 8, 40))}, [], "Postvak"),
    ("copilot_down", {"reader": "llm", "copilot": aid_status.Copilot(datetime(2026, 11, 12, 8, 15), "sign_in", None, 0)}, [], "Documenten lezen"),
    ("copilot_refused", {"reader": "llm", "refused": 2}, [], "Documenten lezen"),
    ("service_wait", {"reader": "azure_openai"}, [waiting("250111", 3)], "Documenten lezen"),
])
def test_each_problem_of_the_assistant_is_the_row_of_a_problem(settings, kind, changes, lines, label):
    """What today's section sets in bold (a problem of status.problems, as the strip of "Beoordelen" tells it) is a row in the tone of
    a problem, with its icon and its word; nothing else is."""
    assistant = state(**changes)
    assert kind in {problem.kind for problem in aid_status.problems(assistant, lines)}
    found = shown(settings, assistant, lines)
    assert [row[0] for row in found if row[1] == "problem"] == [label]


def test_failures_of_the_last_days_without_a_problem_are_no_problem_row(settings):
    """Copilot reads and a case failed for it yesterday, but the runner counts no refusal now: today's line names the failure and is
    not bold (status.problems is empty), so the row of reading is information with that line, not a problem. The tone of the row is
    that of status.problems, never of a comparison of texts."""
    failed = [aid_status.CaseLine("case-x", "250120", None, NOW - timedelta(days=1), "failed", "copilot")]
    assistant = state(reader="llm")
    assert aid_status.problems(assistant, failed) == []
    found = shown(settings, assistant, failed)
    assert [row for row in found if row[1] == "problem"] == []
    assert found[3] == ("Documenten lezen", "info", "Met Copilot", STRINGS["nl"]["reader_state:refused"].format(n=1))
    refusing = shown(settings, state(reader="llm", refused=1), failed)                   # the runner counts a refusal: a problem
    assert refusing[3] == ("Documenten lezen", "problem", "Met Copilot", STRINGS["nl"]["reader_state:refused"].format(n=1))
    assert shown(settings, state(reader="llm"))[3] == ("Documenten lezen", "done", "Met Copilot", "")


def test_the_lead_says_what_the_section_is_for_in_both_languages(settings):
    for language in ("nl", "en"):
        text = assistant_status_html(settings, state(), [], NOW, STRINGS[language])
        assert text.startswith(f'<p class="ia-state-lead">{html.escape(STRINGS[language]["assistant_lead"])}</p><div class="ia-status-rows">')
    assert STRINGS["nl"]["assistant_lead"] == "Wat de assistent nu doet en of alles nog werkt. Hier stelt u niets in."


def test_the_new_words_are_in_both_languages():
    keys = sorted(key for key in STRINGS["nl"] if key.startswith(("assistant_row:", "assistant_word:", "assistant_detail:")))
    assert keys == sorted(key for key in STRINGS["en"] if key.startswith(("assistant_row:", "assistant_word:", "assistant_detail:")))
    assert len(keys) >= 12
    for language in ("nl", "en"):
        words = [STRINGS[language][key] for key in [*keys, "assistant_lead"]]
        assert all(words) and not [word for word in words if "\u2014" in word or "\u2013" in word], language


# --- the section on the page ---

def test_the_rows_stand_in_the_place_of_todays_lines_which_stay_hidden_as_their_carrier(tmp_path, madeup_out):
    """The section shows the rows (assistant-status) first, the refresh button with its answer in a row beside it, then the log
    with its note. Today's lines (assistant-lines) stay in the page, written by today's handlers as before, hidden by a class."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    assistant = section(page, "assistent")
    status, lines = with_id(page, "assistant-status"), with_id(page, "assistant-lines")
    assert isinstance(status, gr.HTML) and assistant.children[2] is status      # after the fold "Klaar voor gebruik?" and the self-test
    assert "ia-hidden-carrier" in lines.elem_classes and lines in inside(assistant)
    row = with_id(page, "assistant-refresh-row")
    assert isinstance(row, gr.Row) and [block.elem_id for block in inside(row)[1:]] == ["assistant-refresh", "assistant-note"]
    note = with_id(page, "assistant-note")
    # "Stand bijgewerkt om ..." as information: the answer tells that the button was pressed and when, not that the read succeeded
    assert note.elem_classes == ["answer", "ia-answer", "tone-info"]
    set_up = {"ready-fold", "ready-lead", "ready-rows", "selftest-block", "selftest-button", "selftest-answer", "help-contact-block",
              "help-contact", "help-contact-note", "support-button", "support-answer"}              # the set-up parts at the top and the foot
    order = [block.elem_id for block in inside(assistant) if getattr(block, "elem_id", None) and block.elem_id not in set_up]
    assert order == ["assistant-status", "assistant-lines", "assistant-refresh-row", "assistant-refresh", "assistant-note",
                     "assistant-log-box", "assistant-log", "assistant-log-help"]


def test_the_log_stays_with_its_note(tmp_path, madeup_out):
    """The log is a quiet box that cannot be edited, of today's size and label, and its note stands right under it, in one column
    of their own: whom the lines are for is never apart from them."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    box, log, note = with_id(page, "assistant-log-box"), with_id(page, "assistant-log"), with_id(page, "assistant-log-help")
    held = [block for block in inside(box)[1:] if type(block).__name__ != "Form"]     # the page library puts a field in a form
    assert isinstance(box, gr.Column) and held == [log, note] and "ia-state-log" in box.elem_classes
    assert (log.interactive, log.lines, log.max_lines, log.label) == (False, 15, 15, STRINGS["nl"]["assistant_log"])          # round 2, Task 4: fifteen lines
    assert note.value == STRINGS["nl"]["assistant_log_help"]
    assert "#assistant-log textarea" in look.STATE_CSS and "monospace" in look.STATE_CSS


def test_the_rows_are_read_on_todays_triggers_and_relabelled_without_the_queue(tmp_path, madeup_out):
    """assistant_status_shown is bound where today's lines are read: the section chosen, "Stand van de assistent vernieuwen" pressed,
    after a save of who helps, and after the strip's button of "Beoordelen" (chained after today's read, so that the strip's button keeps its one follower); and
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
    # who helps stands under the log: it follows a save of the helper
    assert sorted(getattr(f.fn, "__name__", "") for f in before) == ["help_contact_saved", "strip_acted"]
    writes = {getattr(f.fn, "__name__", "") for f in page.fns.values() if status in f.outputs}
    assert writes == {NAME, FOLLOWED}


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
    assert rows(late)[0] == ("Laatste ronde", "problem", "Staat stil", STRINGS["nl"]["assistant_pass_old"].format(time="12-11-2026 08:49"))
    assert [label for label, *_ in rows(followed.fn("en", late))][:1] == ["Last pass"]   # another language: its words
    (path.parent / "STOP").write_text("", encoding="utf-8")
    assert ("STOP-bestand", "problem", "Aanwezig", STRINGS["nl"]["assistant_stop"]) in rows(followed.fn("nl", late))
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
    assert found[:2] == [("Laatste ronde", "done", "Loopt", "12-11-2026 08:59"),
                         ("De starter", "done", "Draait", "sinds 12-11-2026 08:01 · de assistent is 1 keer gestart")]
    assert [label for label, *_ in rows(fn("en"))][:2] == ["Last pass", "The launcher"]
    (path.parent / "STOP").write_text("", encoding="utf-8")
    assert ("STOP-bestand", "problem", "Aanwezig", STRINGS["nl"]["assistant_stop"]) in rows(fn("nl"))

    def held_open(*args, **kwargs):
        raise OSError("made-up: the file is held by another program")
    monkeypatch.setattr("aid.review.status.case_lines", held_open)
    assert fn("nl") == SAME


def test_without_a_settings_file_or_on_a_public_link_there_are_no_rows(tmp_path, madeup_out):
    """The tab's two early states show their one line as today: no section, so no rows and no handler of them."""
    for page in (build_app(deps(tmp_path / "nofile", madeup_out)), tab(tmp_path / "public", madeup_out, share=True)[1]):
        assert not {NAME, FOLLOWED} & {getattr(f.fn, "__name__", "") for f in page.fns.values()}
        assert not [block for block in page.blocks.values() if getattr(block, "elem_id", None) in ("assistant-status", "assistant-log-box")]


# --- the style rules ---

def test_the_state_css_is_written_on_the_variables_and_keeps_the_bans():
    css = look.STATE_CSS
    assert css.strip() and css in look.PAGE_CSS
    assert not re.search(r"#[0-9A-Fa-f]{3,8}\b", re.sub(r"#assistant-[\w-]+|#settings-sections", "", css))
    assert "!important" not in css and "overflow: hidden" not in css and "clip-path" not in css and "prefers-color-scheme" not in css
    assert not re.search(r"https?:|url\(|@import", css)
    for name in ("--ia-done", "--ia-attention", "--ia-problem", "--ia-waiting", "--ia-muted", "--ia-line", "--ia-surface-2"):
        assert f"var({name})" in css, name
    assert "#assistant-status .ia-status-row" in css and "@media (max-width: 899.98px)" in css
    [note] = re.findall(r"#assistant-note \.prose p \{([^}]*)\}", css)            # the refresh answer in ink, as information
    assert "color: var(--ia-ink)" in note and "--ia-done" not in note


def test_the_rows_of_the_set_up_work_state_the_limit_by_its_state_the_digest_note_and_the_silent_stops(settings):
    nl = STRINGS["nl"]
    on = settings.model_copy(update={"authorization_limit": "5000.00", "digest": "daily", "digest_time": "16:30"})
    rows_now = set_up(on, state())
    assert rows_now[0] == ("Fiatteringsgrens", "done", "Ingesteld", nl["settings_limit_set"]) and "5000" not in str(rows_now)
    assert rows_now[1] == ("Dagoverzicht", "info", "16:30", nl["assistant_digest_note"].format(time="16:30"))
    off = settings.model_copy(update={"authorization_limit": None, "digest": "per_case"})
    assert set_up(off, state()) == [("Fiatteringsgrens", "attention", "Niet ingesteld", nl["settings_limit_unset"])]
    since = datetime(2026, 11, 12, 8, 0)
    broken = state(mailbox=aid_status.Mailbox("read", since, since, 3, None, aid_status.MailboxError(since, "missing", "404")),
                   disk=(400_000_000, 10 ** 12), slip=Slip("json", 78, 19))
    found = {row[0]: row for row in set_up(off, broken)}
    assert found["Schijf"][1:3] == ("problem", "Bijna vol") and "0,4 GB" in found["Schijf"][3] and "Maak ruimte vrij" in found["Schijf"][3]
    assert found["Instellingenbestand"][1] == "problem" and "Regel 78, teken 19 van het bestand klopt niet." in found["Instellingenbestand"][3]
    mailbox = [row for row in rows(assistant_status_html(off, broken, [], NOW, nl)) if row[0] == "Postvak" and row[1] == "problem"]
    assert mailbox and "de map bestaat niet meer" in mailbox[0][3] and "Geef dit door aan" in mailbox[0][3]
