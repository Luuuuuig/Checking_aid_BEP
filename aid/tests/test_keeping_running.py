"""Setting the assistant up and keeping it running: what a second reader of 22 December 2026 found. A settings file with a slip after a
restart, a settings file that another program holds, the line about sending, the folder for orders that cannot be read, the answer of a
restore, the highest amount of freight and some small ones. Made-up data only; no box of Windows, no network."""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from aid import alerts, portable, runner, start, support
from aid.review import attention, extras, ready, status
from aid.review.i18n import STRINGS
from aid.review.layout import both
from aid.settings import LAST_WORKING, keep_last_working, load_settings
from aid.sources import microsoft_mail as mm
from aid.tests.conftest import SETTINGS

NL = STRINGS["nl"]
HELPDESK = "IT-helpdesk, 088 123 45 67"


@pytest.fixture(autouse=True)
def no_contact():
    """The help contact is one for the process: none before and after each test."""
    from aid.review import contact
    contact.use(None)
    yield
    contact.use(None)


def installed(tmp_path: Path, **values) -> Path:
    """The data folder of a first start, with the given settings on top; its settings file."""
    path = portable.first_start(tmp_path / "data")
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | values, indent=2) + "\n", encoding="utf-8")
    return path


def slipped(path: Path) -> tuple[str, str]:
    """Keep the working copy, then put a comma too many in the file: (the good text, the broken text)."""
    keep_last_working(path)
    stamp = datetime(2026, 12, 21, 16, 5).timestamp()
    os.utime(path.with_name("settings.laatste-werkende.json"), (stamp, stamp))
    good = path.read_text(encoding="utf-8")
    broken = good.replace('"reader"', ',"reader"', 1)
    path.write_text(broken, encoding="utf-8")
    return good, broken


class Box:
    """Fake message boxes: what was asked and told, and the answer to a question; `meanwhile` runs while the question stands."""

    def __init__(self, yes: bool = True, meanwhile=None):
        self.yes, self.meanwhile, self.asked, self.told = yes, meanwhile, [], []

    def ask(self, text: str) -> bool:
        self.asked.append(text)
        if self.meanwhile:
            self.meanwhile()
        return self.yes

    def __call__(self, text: str, warning: bool) -> None:
        self.told.append(text)

    def close(self, thread: int) -> bool:
        return False


# --- 1. a settings file with a slip after a restart ---

def test_the_question_names_the_line_the_time_of_the_copy_and_what_stays(tmp_path):
    path = installed(tmp_path)
    good, broken = slipped(path)
    box = Box(yes=True)
    assert start.mend(path, box.ask, box.told.append, lambda line: None) is True
    (text,) = box.asked
    line = next(number for number, row in enumerate(broken.splitlines(), 1) if ',"reader"' in row)
    assert f"op regel {line}" in text and "21-12-2026 16:05" in text and "settings.met-fout.json" in text
    assert "Wilt u de laatste werkende instellingen terugzetten?" in text
    assert path.read_text(encoding="utf-8") == good and path.with_name("settings.met-fout.json").read_text(encoding="utf-8") == broken


def test_no_leaves_the_file_and_says_where_it_stands_and_what_to_do(tmp_path):
    path = installed(tmp_path, help_contact=HELPDESK)
    _, broken = slipped(path)
    box = Box(yes=False)
    assert start.mend(path, box.ask, box.told.append, lambda line: None) is False
    assert path.read_text(encoding="utf-8") == broken and not path.with_name("settings.met-fout.json").exists()
    (text,) = box.told
    assert str(path) in text and "Kladblok" in text and HELPDESK in text


def test_without_a_copy_nothing_is_asked(tmp_path):
    path = installed(tmp_path)
    path.write_text("{ broken", encoding="utf-8")
    box = Box()
    assert start.mend(path, box.ask, box.told.append, lambda line: None) is False
    assert box.asked == [] and str(path) in box.told[0] and "Er is geen werkende versie bewaard" in box.told[0] and "uw beheerder" in box.told[0]


def test_a_file_that_was_mended_while_the_question_stood_is_not_overwritten(tmp_path):
    path = installed(tmp_path)
    good, _ = slipped(path)
    mended = good.replace('"test_mode": true', '"test_mode": false')
    box = Box(yes=True, meanwhile=lambda: path.write_text(mended, encoding="utf-8"))
    assert start.mend(path, box.ask, box.told.append, lambda line: None) is True
    assert path.read_text(encoding="utf-8") == mended


def test_the_launcher_in_a_window_says_the_same_and_names_the_flag(tmp_path, capsys):
    path = installed(tmp_path)
    good, broken = slipped(path)
    assert start.main(["--settings", str(path)]) == 2
    said = capsys.readouterr().out
    assert "21-12-2026 16:05" in said and "--restore-settings" in said and str(path) in said and path.read_text(encoding="utf-8") == broken


def test_the_flag_puts_the_copy_back_and_starts(tmp_path, monkeypatch, capsys):
    path = installed(tmp_path)
    good, _ = slipped(path)
    started = []
    monkeypatch.setattr(start, "supervise", lambda settings, *args, **kwargs: started.append(settings) or 0)
    assert start.main(["--settings", str(path), "--restore-settings"]) == 0
    assert started == [path.resolve()] and path.read_text(encoding="utf-8") == good


def test_at_logon_without_a_window_windows_asks_and_yes_starts(tmp_path, monkeypatch):
    path = installed(tmp_path)
    good, _ = slipped(path)
    box, started = Box(yes=True), []
    monkeypatch.setattr(portable, "BOX", box)
    monkeypatch.setattr(start, "_windows", lambda: True)
    monkeypatch.setattr(start, "supervise", lambda *args, **kwargs: started.append(True) or 0)
    monkeypatch.setattr(sys, "stdout", None)
    assert start.main(["--settings", str(path)]) == 0
    assert len(box.asked) == 1 and started == [True] and path.read_text(encoding="utf-8") == good


def test_the_folder_start_asks_before_anything_else_and_goes_on_after_yes(tmp_path, monkeypatch):
    path = installed(tmp_path)
    good, _ = slipped(path)
    box, seen = Box(yes=True), []
    monkeypatch.setattr(sys, "stdout", None)

    def run(cmd, **kwargs):
        seen.append((cmd[cmd.index("--settings") + 2:], load_settings(path) if "--status" not in cmd else None))
        return subprocess.CompletedProcess(cmd, 1 if "--status" in cmd else 2, "", "")
    monkeypatch.setattr(portable, "self_check", lambda: [])
    portable.start(path.parent, run=run, answers=lambda url: False, open_page=lambda url: True, wait_seconds=0.1, box=box)
    assert len(box.asked) == 1 and path.read_text(encoding="utf-8") == good
    assert any(options == ["--install-autostart"] for options, _ in seen)


def test_the_folder_start_after_no_starts_nothing(tmp_path, monkeypatch):
    path = installed(tmp_path)
    _, broken = slipped(path)
    box, seen = Box(yes=False), []
    monkeypatch.setattr(sys, "stdout", None)

    def run(cmd, **kwargs):
        seen.append(cmd[cmd.index("--settings") + 2:])
        return subprocess.CompletedProcess(cmd, 1, "", "")
    assert portable.start(path.parent, run=run, answers=lambda url: False, box=box) == 1
    assert seen == [["--status"]] and path.read_text(encoding="utf-8") == broken and len(box.told) == 1
    assert not (path.parent / "start.lock").exists()


def test_the_boxes_of_windows_ask_with_yes_and_no():
    shown = []

    class User32:
        def MessageBoxW(self, owner, text, title, flags):
            shown.append(flags)
            return 6 if len(shown) == 1 else 7
    boxes = portable._MessageBoxes(User32())
    assert boxes.ask("x") is True and boxes.ask("x") is False and shown[0] & 0x4 and shown[0] & 0x40000


# --- 2. a settings file that another program holds ---

def test_a_held_file_is_read_again_at_the_next_pass(tmp_path, monkeypatch):
    path = installed(tmp_path)
    loop = runner._Loop(runner.build_deps(load_settings(path), {}), path, lambda new: runner.build_deps(new, {}))
    stat = path.stat()
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | {"first_cases_review": 9}), encoding="utf-8")
    os.utime(path, ns=(stat.st_mtime_ns + 10 ** 9,) * 2)
    assert load_settings(path).first_cases_review == 9
    real = runner.load_settings

    def held(where):
        raise PermissionError(13, "held", str(where))
    monkeypatch.setattr(runner, "load_settings", held)
    loop.reload()
    loop.reload()
    assert loop.deps.settings.first_cases_review != 9
    monkeypatch.setattr(runner, "load_settings", real)
    loop.reload()
    assert loop.deps.settings.first_cases_review == 9 and loop.slip is None
    log = (Path(loop.deps.settings.cases_root) / "runner.log").read_text(encoding="utf-8")
    assert log.count("PermissionError") == 1


# --- 3. the line about sending ---

SEND_CASES = [({"send_via": "smtp", "smtp_host": "mail.example.com", "smtp_user": "aid@example.com"}, {}, "attention", "AID_MAIL_PASSWORD"),
              ({"send_via": "auto", "smtp_host": "mail.example.com", "smtp_user": None}, {"AID_MAIL_PASSWORD": "made-up"}, "attention", "smtp_user"),
              ({"send_via": "smtp", "smtp_host": "mail.example.com", "smtp_user": "aid@example.com"}, {"AID_MAIL_PASSWORD": "made-up"}, "done", ""),
              ({"send_via": "auto", "smtp_host": None}, {}, "attention", "geen postvak gekoppeld")]


@pytest.mark.parametrize("values, environ, tone, names", SEND_CASES)
def test_the_line_about_sending_follows_the_route_of_the_mailer(monkeypatch, values, environ, tone, names):
    monkeypatch.delenv("AID_MAIL_PASSWORD", raising=False)
    for key, value in environ.items():
        monkeypatch.setenv(key, value)
    held = SETTINGS.model_copy(update=values | {"mail_folder": None})
    facts = ready.Facts(None, False, datetime(2026, 12, 22, 9, 0))
    (line,) = [line for line in ready.lines(held, None, facts, NL) if line.key == "send"]
    assert line.tone == tone and names in line.detail and line.place == "koppelingen" and extras.sends(held) is (tone == "done")


# --- 4. the folder for orders ---

def orders_loop(tmp_path: Path, monkeypatch, failing: list) -> tuple:
    """A runner with a mailbox and a folder for orders, both stand-ins; the folder for orders fails while `failing` holds an error."""
    path = installed(tmp_path, mail_folder="AAA", mail_folder_name="Bevestigingen", order_folder="BBB", order_folder_name="Inkooporders",
                     ms_tenant_id="00000000-0000-0000-0000-000000000000", ms_client_id="11111111-1111-1111-1111-111111111111")
    loop = runner._Loop(runner.build_deps(load_settings(path), {}), path, account=object())
    monkeypatch.setattr(runner, "sync_mailbox", lambda *args, **kwargs: mm.MailSync([], 0, None))

    def orders(*args, **kwargs):
        if failing:
            raise failing[0]
        return mm.OrderSync([], 0, None, 0, None)
    monkeypatch.setattr(runner, "sync_orders", orders)
    root = Path(loop.deps.settings.cases_root)
    root.mkdir(parents=True, exist_ok=True)
    return path, loop, root


def test_a_folder_for_orders_that_cannot_be_read_is_kept_named_and_cleared(tmp_path, monkeypatch):
    failing = [mm.GraphError("HTTP 404", 404)]
    path, loop, root = orders_loop(tmp_path, monkeypatch, failing)
    now = datetime(2026, 12, 14, 8, 0)
    state = runner._load_state(root, now)
    runner._read_mailbox(loop, root, state, now)
    runner._read_mailbox(loop, root, state, now + timedelta(days=1))
    held = runner._load_state(root, now)
    assert held[attention.ORDERS_ERROR] == {"since": now.isoformat(), "cause": "missing", "code": "404"}
    settings = loop.deps.settings
    found = status.assistant(path, root, settings, now)
    problem = next(problem for problem in status.problems(found, []) if problem.kind == "orders_error")
    assert problem.since == now and "orders_error" in alerts.ALERT_KINDS
    (note,) = [note for note in attention.digest_notes(held, settings, root) if "Inkooporders" in note]
    assert "14-12-2026 08:00" in note and "verplaatst of verwijderd" in note
    from aid.review.page import _problem_text
    assert "Inkooporders" in _problem_text(problem, NL, None)
    box = []
    watch = alerts.DesktopAlerts(path, box.append, box=lambda text, warning: box.append(text), windows=True)
    watch._show("orders_error", settings, {}, 0.0)
    for thread in __import__("threading").enumerate():
        if thread is not __import__("threading").current_thread() and thread.daemon:
            thread.join(2)
    assert any("Inkooporders" in str(text) for text in box)
    failing.clear()
    runner._read_mailbox(loop, root, state, now + timedelta(days=2))
    assert attention.ORDERS_ERROR not in runner._load_state(root, now)


# --- 5. the answer after a restore ---

def test_the_answer_of_a_restore_says_from_when_and_stays_in_sight(tmp_path, madeup_out):
    from aid.review import setup_pages
    from aid.tests.test_extras_tab import named, tab
    path, page, _ = tab(tmp_path, madeup_out)
    slipped(path)
    assert setup_pages.restore_available(path)
    note, line, row, button = named(page, "restore_pressed")("nl")
    assert "21-12-2026 16:05" in note["value"] and "weg" in note["value"] and "settings.met-fout.json" in note["value"]
    assert button["visible"] is False and row["visible"] is True
    row, button, kept = named(page, "restore_shown")("nl", note["value"])
    assert row["visible"] is True and button["visible"] is False and kept.get("value", note["value"]) == note["value"]
    assert named(page, "restore_shown")("nl", "")[0]["visible"] is False


def test_the_answer_of_a_restore_goes_with_the_language_of_the_page(tmp_path, madeup_out, monkeypatch):
    """It stays above the sections until the page is opened again, so it stood in Dutch over the English settings."""
    from aid.review import setup_pages
    from aid.tests.test_extras_tab import named, tab
    path, page, _ = tab(tmp_path, madeup_out)
    slipped(path)

    def said(key: str, **values) -> str:
        return f'<span class="ia-both">{both(key, **values)}</span>'
    assert named(page, "restore_pressed")("nl")[0]["value"] == said("settings_restored", when="21-12-2026 16:05")
    (path.parent / LAST_WORKING).unlink()
    assert setup_pages.restore_press(path) == (said("settings_restore_none"), False)

    def held(_path):
        raise PermissionError("held by another program")
    (path.parent / LAST_WORKING).write_text("{}", encoding="utf-8")
    monkeypatch.setattr(setup_pages, "restore_last_working", held)
    assert setup_pages.restore_press(path) == (said("settings_restore_failed", code="PermissionError"), False)


def test_after_a_restore_the_list_the_bar_and_the_verdict_are_read_again_at_once(tmp_path, madeup_out):
    """The restore is one of the events after which the words of the list, the foot of the bar and "Stand van de assistent" are read
    again, as they are after a save: no place says "Fout in instellingen" once the file reads."""
    from aid.tests.test_extras_tab import named, tab
    path, page, _ = tab(tmp_path, madeup_out)
    [restored] = [event for event in page.fns.values() if getattr(event.fn, "__name__", "") == "restore_pressed"]
    after = {getattr(event.fn, "__name__", "") for event in page.fns.values() if event.trigger_after == restored._id}
    assert {"rail_filled", "bar_filled", "assistant_shown"} <= after
    slipped(path)
    assert NL["assistant_word:slip"] in str(named(page, "assistant_status_shown")("nl"))
    named(page, "restore_pressed")("nl")
    assert NL["assistant_word:slip"] not in str(named(page, "assistant_status_shown")("nl"))


def test_the_notice_of_a_slip_is_one_band_with_its_line_its_button_and_its_answer():
    """The line of a file that cannot be read stands at the left of the band and the button that puts the last working version back at its
    end, above the list and the section, which keep the rest of the height. The band takes no room while there is nothing to say; after the press
    the answer is the band, in the tone of what was done. In a narrow page the button stands under the line."""
    from aid.review import setup_css
    from aid.tests.css_rules import rule
    css, page = setup_css.SETUP_CSS, ".page-tabs > .tabitem > .column:has(> {})"
    for shown in ("#settings-file-line .prose p", "#settings-restore-row"):
        whole = rule(css, page.format(shown))
        assert (whole["display"], whole["height"]) == ("grid", "100%") and whole["grid-template"].startswith('"line act" auto "all all" minmax(0, 1fr)')
        assert rule(css, page.format(shown) + " > #settings-sections")["grid-area"] == "all"
        assert rule(css, page.format(shown), "(max-width: 1099.98px)") == {
            "grid-template": '"line" auto "act" auto "all" 1fr / minmax(0, 1fr)', "flex-shrink": "0", "height": "auto", "min-height": "100%"}      # the page of a tab scrolls there
    line, row = rule(css, "#settings-file-line"), rule(css, "#settings-restore-row")
    assert (line["grid-area"], row["grid-area"]) == ("line", "act") and line["background"] == row["background"] == "var(--ia-problem-tint)"
    for part in ("#settings-file-line", "#settings-restore-row"):
        assert rule(css, part, "(forced-colors: active)") == {"border-bottom": "1px solid CanvasText"}           # its ground is not drawn there
    assert rule(css, "#settings-file-line:not(:has(.prose p))") == {"display": "none"}
    assert rule(css, "#settings-file-line:not(:has(.prose p)) + #settings-restore-row")["grid-area"] == "1 / 1 / auto / -1"
    assert rule(css, "#settings-restore-row:has(> .tone-done)") == {"background": "var(--ia-done-tint)"}
    # the handler of the page writes the line in bold, which has a colour of its own in the page's shared rules, as the text has a width
    text = rule(css, "#settings-file-line .prose p")
    assert (text["color"], text["max-width"]) == ("var(--ia-ink)", "none") and rule(css, "#settings-file-line .prose strong")["color"] == "inherit"


def test_a_slip_without_a_copy_to_put_back_says_who_helps(tmp_path, madeup_out):
    """While the page holds a copy the button stands in the notice, so the line only says what is wrong and what still works. Without a copy
    there is no button, and the line says who to tell."""
    from aid.settings import LAST_WORKING
    from aid.tests.test_extras_tab import named, tab
    path, page, _ = tab(tmp_path, madeup_out, help_contact=None)
    slipped(path)
    line = named(page, "buyer_opened")("nl")
    assert "Het instellingenbestand kan niet worden gelezen: regel " in str(line) and "Geef dit door" not in str(line)
    path.with_name(LAST_WORKING).unlink()
    line = named(page, "buyer_opened")("nl")
    assert "Opslaan kan pas weer na herstel. Geef dit door aan " in str(line)
    row, button, _ = named(page, "restore_shown")("nl", "")
    assert row["visible"] is False and button["visible"] is False


# --- 6. the highest amount of freight ---

@pytest.mark.parametrize("typed, stored", [("50", "50"), ("50,5", "50.5"), ("1000", "1000"), ("1000,00", "1000.00"), ("", None)])
def test_an_amount_is_read_as_uw_regels_reads_it(typed, stored):
    assert extras.amount_values("standard_charge_max", typed) == ({"standard_charge_max": stored}, None)


@pytest.mark.parametrize("typed, key", [("1.000", "extra_refused_decimals"), ("1,000", "extra_refused_decimals"), ("1.500,50", "extra_refused_amount"),
                                        ("-5", "extra_refused_amount"), ("abc", "extra_refused_amount"), ("1e3", "extra_refused_amount")])
def test_an_amount_that_could_mean_something_else_is_refused_with_the_reason(typed, key):
    assert extras.amount_values("standard_charge_max", typed) == ({}, key)
    assert "1000" in NL["extra_refused_decimals"]


# --- 7. the small ones ---

@pytest.mark.parametrize("error", ["MicrosoftUnreachable: ConnectionError", "MicrosoftUnreachable: SSLError"])
def test_a_pc_that_cannot_reach_microsoft_is_told_to_look_at_its_internet(error):
    cause, _ = attention.mailbox_cause(error)
    assert cause == "unreachable" and "internetverbinding" in NL[f"mailbox_cause:{cause}"]
    assert attention.mailbox_cause("HTTP 503")[0] == "busy"


def test_the_row_about_starting_with_windows_has_no_button():
    facts = ready.Facts(None, False, datetime(2026, 12, 22, 9, 0))
    page = ready.html({language: ready.lines(SETTINGS, None, facts, strings) for language, strings in STRINGS.items()}).split('class="ia-ready-page"')[1]
    row = page[page.index(NL["ready_row:autostart"]):].split('<div class="ia-fact ')[0]
    assert "<button" not in row and page.count("<button") >= 5


def test_the_notes_of_the_first_digest_name_the_helper(tmp_path):
    held = SETTINGS.model_copy(update={"help_contact": HELPDESK})
    state = {attention.MAILBOX_ERROR: {"since": "2026-12-14T08:00:00", "cause": "busy", "code": None}}
    notes = " ".join(attention.digest_notes(state, held, tmp_path))
    assert "onderzoeker" not in notes and "beheerder" not in notes


def test_the_line_under_the_log_follows_a_saved_helper(tmp_path, madeup_out):
    from aid.tests.test_extras_tab import tab
    _, page, _ = tab(tmp_path, madeup_out)
    [saved] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "help_contact_saved"]
    after = [f for f in page.fns.values() if f.trigger_after == saved._id or f.trigger_after == list(page.fns).index(saved._id)]
    assert "assistant_shown" in {getattr(f.fn, "__name__", "") for f in after}


def test_putting_back_counts_each_function_once(tmp_path, madeup_out):
    from aid.tests.test_extras_tab import named, tab
    path, page, _ = tab(tmp_path, madeup_out)
    _, put_on = named(page, "advised_pressed")([], "nl")
    number = len(put_on)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["review_shortcuts"] = False
    path.write_text(json.dumps(data), encoding="utf-8")
    _, put_on = named(page, "advised_pressed")(put_on, "nl")
    assert len(put_on) == len(set(put_on)) == number
    data = json.loads(path.read_text(encoding="utf-8"))
    data["hand_helpers"] = False                                     # switched off by hand: not counted again
    path.write_text(json.dumps(data), encoding="utf-8")
    answer, left = named(page, "advised_put_back")(put_on, "nl")
    assert left == [] and answer["value"] == NL["advised_put_back_done"].format(n=number - 1)


def test_the_help_file_takes_out_the_name_of_the_signed_in_user_wherever_it_stands(tmp_path, monkeypatch):
    monkeypatch.setattr(support.getpass, "getuser", lambda: "jdevries")
    path = installed(tmp_path)
    (path.parent / "logs").mkdir(exist_ok=True)
    (path.parent / "logs" / "runner.out").write_text(
        r'File "\\fs01\home\jdevries\Documents\program\runner.py", line 1' "\n"
        r"PermissionError: [Errno 13] Permission denied: 'H:\JDevries\data\cases\state'" "\n"
        "signed in as jdevries on this PC\n", encoding="utf-8")
    text = support.build_help_file(path).read_text(encoding="utf-8")
    assert "jdevries" not in text.lower() and "signed in as <gebruiker> on this PC" in text
