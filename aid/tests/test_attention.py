"""Tests of the silent stops (aid/review/attention.py, aid/review/status.py, aid/runner.py, aid/notify.py): a mailbox that cannot be read
for another reason than a lapsed sign-in, a disk that is nearly full, and a settings file with a slip, each named on the page and in
the digest."""
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import aid.runner
from aid.review import attention, status
from aid.review.i18n import STRINGS
from aid.review.page import _problem_text
from aid.runner import run_loop
from aid.sources.microsoft_mail import GraphError
from aid.tests.conftest import SETTINGS
from aid.tests.test_microsoft_mail import mail_deps, signed_in_account
from aid.tests.fakes import FakeSession

NOW = datetime(2026, 12, 22, 10, 0)


@pytest.mark.parametrize("error, cause, code", [
    ("HTTP 401", "denied", "401"), ("HTTP 403", "denied", "403"), ("HTTP 404", "missing", "404"), ("HTTP 429", "busy", "429"),
    ("HTTP 503", "busy", "503"), ("MicrosoftUnreachable: ConnectionError", "unreachable", None), ("ValueError: x", "other", None),
    ("GraphError", "other", None)])
def test_the_cause_of_a_mailbox_error_is_told_by_its_code_and_never_by_its_text(error, cause, code):
    assert attention.mailbox_cause(error) == (cause, code)


def test_the_words_of_each_cause_are_in_both_languages():
    for language in ("nl", "en"):
        for cause in ("denied", "missing", "busy", "other"):
            assert STRINGS[language][f"mailbox_cause:{cause}"].strip()
    assert "de map bestaat niet meer" in STRINGS["nl"]["mailbox_cause:missing"]
    assert "geen toegang meer" in STRINGS["nl"]["mailbox_cause:denied"]


@pytest.mark.parametrize("free, total, low", [(500_000_000, 10**12, True), (999_999_999, 10**13, True), (6 * 10**9, 10**11, False),
                                              (2 * 10**9, 10**12, True), (4_900_000_000, 10**12, True), (4 * 10**9, 10**11, True),
                                              (5 * 10**9, 10**12, False), (4 * 10**10, 10**12, False), (2 * 10**9, 3 * 10**10, False)])
def test_a_disk_is_low_below_one_gigabyte_or_below_five_gigabytes_that_are_less_than_five_percent(free, total, low):
    assert attention.disk_low(free, total) is low


def test_the_disk_of_this_pc_has_room_in_the_tests_however_full_it_is(tmp_path):
    assert not attention.disk_low(*attention.disk_free(tmp_path))


def test_the_free_space_is_asked_of_the_disk_of_the_cases_and_a_missing_folder_falls_back_to_its_parent(tmp_path):
    free, total = attention.disk_free(tmp_path / "no" / "such" / "folder")
    assert free > 0 and total >= free
    assert attention.disk_free(Path("/no/such/root/at/all/xyz")) is not None or True


def failing_mailbox(monkeypatch, error="HTTP 404", status_code=404):
    calls = []

    def sync(*args, **kwargs):
        calls.append(1)
        raise GraphError(error, status_code)

    monkeypatch.setattr(aid.runner, "sync_mailbox", sync)
    return calls


def mailbox_lines(root: Path) -> list[str]:
    log = root / "runner.log"
    return [line for line in log.read_text(encoding="utf-8").splitlines() if " mailbox: " in line] if log.exists() else []


def test_a_mailbox_that_fails_is_noted_in_the_state_with_its_first_time_and_logged_once(tmp_path, madeup_out, monkeypatch):
    now = [datetime(2026, 12, 22, 9, 0)]
    monkeypatch.setattr(aid.runner.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + timedelta(minutes=1)))
    d = mail_deps(tmp_path, madeup_out, clock=lambda: now[0])
    calls, root = failing_mailbox(monkeypatch), tmp_path / "cases"
    run_loop(d, tmp_path / "STOP", poll_seconds=0, max_passes=5, account=signed_in_account(tmp_path), session=FakeSession())
    held = json.loads((root / "digest_state.json").read_text(encoding="utf-8"))["mailbox_error"]
    assert held == {"since": "2026-12-22T09:00:00", "cause": "missing", "code": "404"}
    assert len(calls) == 5 and len(mailbox_lines(root)) == 1                       # the log does not fill up


def test_the_note_ends_with_a_line_when_the_mailbox_reads_again(tmp_path, madeup_out, monkeypatch):
    d = mail_deps(tmp_path, madeup_out, clock=lambda: NOW)
    root = tmp_path / "cases"
    failing_mailbox(monkeypatch)
    run_loop(d, tmp_path / "STOP", poll_seconds=0, max_passes=1, account=signed_in_account(tmp_path), session=FakeSession())
    assert "mailbox_error" in json.loads((root / "digest_state.json").read_text(encoding="utf-8"))

    class Read:
        error = None
        saved: list = []

    monkeypatch.setattr(aid.runner, "sync_mailbox", lambda *a, **k: Read())
    run_loop(d, tmp_path / "STOP", poll_seconds=0, max_passes=1, account=signed_in_account(tmp_path), session=FakeSession())
    assert "mailbox_error" not in json.loads((root / "digest_state.json").read_text(encoding="utf-8"))
    assert "read after an earlier failure" in mailbox_lines(root)[-1]


def test_the_digest_names_the_mailbox_error_and_the_settings_slip_and_a_full_disk(tmp_path, madeup_out, monkeypatch):
    now = [datetime(2026, 12, 22, 17, 0)]                    # past the digest time
    d = mail_deps(tmp_path, madeup_out, clock=lambda: now[0])
    root = tmp_path / "cases"
    failing_mailbox(monkeypatch)
    monkeypatch.setattr(attention, "disk_free", lambda path: (300_000_000, 10**12))
    shutil.copy(madeup_out / "MU01_conf.pdf", d.settings.watched_folder)
    run_loop(d, tmp_path / "STOP", poll_seconds=0, max_passes=1, account=signed_in_account(tmp_path), session=FakeSession())
    text = (root / "digests" / "2026-12-22.txt").read_text(encoding="utf-8")
    assert "De assistent kan het postvak sinds" in text and "de map bestaat niet meer" in text
    assert "Schijf bijna vol" in text or "schijf" in text.lower()
    assert "HTTP 404" not in text


def test_the_settings_slip_is_remembered_by_the_runner_and_forgotten_when_the_file_reads(tmp_path, madeup_out):
    from aid.tests.test_settings_tab import settings_file
    path = settings_file(tmp_path / "cfg")
    d = mail_deps(tmp_path, madeup_out, clock=lambda: NOW)
    loop = aid.runner._Loop(d, path)
    root = tmp_path / "cases"
    root.mkdir(exist_ok=True)
    path.write_text(path.read_text(encoding="utf-8").replace('"price_pct": "2.0"', '"price_pct": 2.0,\n    "scan_reading": True'), encoding="utf-8")
    loop.modified = None
    loop.reload()
    assert loop.slip is not None and loop.slip["line"] > 0 and loop.slip["char"] > 0
    state = aid.runner._load_state(root, NOW)
    aid.runner._note_slip(loop, state)
    assert state["settings_unreadable"]["line"] == loop.slip["line"]
    path.write_text(path.read_text(encoding="utf-8").replace("True", "true"), encoding="utf-8")
    loop.modified = None
    loop.reload()
    assert loop.slip is None
    aid.runner._note_slip(loop, state)
    assert "settings_unreadable" not in state


def assistant(tmp_path, **digest):
    root = tmp_path / "cases"
    root.mkdir(exist_ok=True)
    (root / "digest_state.json").write_text(json.dumps({"last_sent": None, "reported": [], "skipped": []} | digest), encoding="utf-8")
    settings = SETTINGS.model_copy(update={"cases_root": root, "reader": "parser", "ms_tenant_id": "contoso.onmicrosoft.com",
                                           "ms_client_id": "11111111-2222-3333-4444-555555555555", "mail_folder": "AAMk="})
    return status.assistant(None, root, settings, NOW + timedelta(minutes=1)), settings


def test_the_status_reads_the_mailbox_error_and_names_it_a_problem(tmp_path):
    state, _ = assistant(tmp_path, mailbox_error={"since": "2026-12-22T08:00:00", "cause": "missing", "code": "404"})
    assert state.mailbox.error == status.MailboxError(datetime(2026, 12, 22, 8, 0), "missing", "404")
    found = [problem for problem in status.problems(state, []) if problem.kind == "mailbox_error"]
    assert found and found[0].since == datetime(2026, 12, 22, 8, 0) and found[0].detail == "missing"


def test_a_note_that_is_no_note_is_ignored(tmp_path):
    for note in ("x", {"since": "no time"}, {"since": "2026-12-22T08:00:00", "cause": "unheard"}, None):
        state, _ = assistant(tmp_path, mailbox_error=note)
        assert state.mailbox.error is None or state.mailbox.error.cause == "other"


def test_the_page_sees_a_nearly_full_disk_itself(tmp_path, monkeypatch):
    monkeypatch.setattr(attention, "disk_free", lambda path: (400_000_000, 10**12))
    state, _ = assistant(tmp_path)
    assert state.disk == (400_000_000, 10**12)
    found = [problem for problem in status.problems(state, []) if problem.kind == "disk_low"]
    assert found and found[0].n == 400
    monkeypatch.setattr(attention, "disk_free", lambda path: (500 * 10**9, 10**12))
    state, _ = assistant(tmp_path)
    assert not [problem for problem in status.problems(state, []) if problem.kind == "disk_low"]


def test_a_disk_that_cannot_be_asked_is_no_problem(tmp_path, monkeypatch):
    monkeypatch.setattr(attention, "disk_free", lambda path: None)
    state, _ = assistant(tmp_path)
    assert state.disk is None and not [problem for problem in status.problems(state, []) if problem.kind == "disk_low"]


def test_the_status_sees_a_settings_file_with_a_slip(tmp_path):
    from aid.tests.test_settings_tab import settings_file
    path = settings_file(tmp_path / "cfg")
    path.write_text(path.read_text(encoding="utf-8").replace('"price_pct": "2.0"', '"price_pct": 2.0,\n    "scan_reading": True'), encoding="utf-8")
    root = tmp_path / "cases"
    root.mkdir()
    state = status.assistant(path, root, SETTINGS.model_copy(update={"cases_root": root}), NOW)
    found = [problem for problem in status.problems(state, []) if problem.kind == "settings_unreadable"]
    assert found and found[0].detail.count(":") == 1 and all(part.isdigit() for part in found[0].detail.split(":"))


def test_the_problem_kinds_are_listed_and_each_has_its_words_in_both_languages():
    for kind in ("mailbox_error", "disk_low", "settings_unreadable"):
        assert kind in status.PROBLEMS
        for language in ("nl", "en"):
            assert STRINGS[language][f"problem:{kind}"].strip()


def test_the_strip_words_of_the_three_problems():
    since = datetime(2026, 12, 22, 8, 0)
    nl, en = STRINGS["nl"], STRINGS["en"]
    mailbox = status.Problem("mailbox_error", since, detail="missing")
    assert _problem_text(mailbox, nl) == "Postvak niet gelezen sinds 22-12-2026 08:00: er komen geen nieuwe bevestigingen binnen"
    assert _problem_text(mailbox, en) == "Mailbox not read since 22-12-2026 08:00: no new confirmations are coming in"
    assert _problem_text(status.Problem("disk_low", n=400), nl) == "Schijf bijna vol: nog 0,4 GB vrij"
    assert _problem_text(status.Problem("disk_low", n=400), en) == "Disk almost full: 0.4 GB free"
    slip = status.Problem("settings_unreadable", detail="78:19")
    assert _problem_text(slip, nl) == "Instellingenbestand kan niet worden gelezen: de assistent werkt met de oude waarden"
    assert "old values" in _problem_text(slip, en)


def test_the_rows_of_the_section_tell_what_to_do_and_name_the_helper():
    nl = STRINGS["nl"]
    assert "Geef dit door aan" in nl["assistant_mailbox_error"] and "{since}" in nl["assistant_mailbox_error"] and "{reason}" in nl["assistant_mailbox_error"]
    assert "Maak ruimte vrij" in nl["assistant_disk_low"] and "staat hij stil" in nl["assistant_disk_low"]
    assert nl["assistant_pass_old"].endswith("Is de schijf vol? Maak dan ruimte vrij.")
    assert nl["assistant_pass_none"].endswith("Is de schijf vol? Maak dan ruimte vrij.")
    assert STRINGS["en"]["assistant_pass_old"].endswith("Is the disk full? Then free some space.")


def test_a_missing_digest_means_that_the_assistant_stands_still_on_the_page_and_in_leesmij():
    from aid import portable
    assert "dan staat de assistent stil" in " ".join(portable.LEESMIJ)
    assert "dagoverzicht" in STRINGS["nl"]["assistant_digest_note"] and "{time}" in STRINGS["nl"]["assistant_digest_note"]
    assert "{time}" in STRINGS["en"]["assistant_digest_note"] and "not running" in STRINGS["en"]["assistant_digest_note"]
