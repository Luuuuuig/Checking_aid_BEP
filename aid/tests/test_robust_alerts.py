"""Tests of the message on the screen when the aid stands still (aid/alerts.py, the setting desktop_alerts) and of the digest that goes by SMTP
when the work mailbox cannot send it."""
import json
import threading

import pytest

import aid.runner
from aid.alerts import ALERT_EVERY, ASK_EVERY, STATE, DesktopAlerts
from aid.messaging import SentRecord
from aid.messaging.microsoft_mailer import SignInLapsed
from aid.review.i18n import STRINGS
from aid.runner import _Loop, _pass
from aid.settings import Settings, keep_last_working
from aid.tests.conftest import SETTINGS
from aid.tests.test_runner import AFTER_DIGEST_TIME, loop_deps


class Fake:
    """A clock, a log, a message box that stays open until it is released, and the kinds of the problems that stand."""

    def __init__(self, tmp_path, on=True, windows=True, language="nl"):
        self.now, self.lines, self.boxes, self.kinds, self.asked = 1_000_000.0, [], [], [], 0
        self.release = threading.Event()
        self.entered = threading.Semaphore(0)
        self.file = tmp_path / "settings.json"
        data = SETTINGS.model_dump(mode="json") | {"cases_root": str(tmp_path / "cases"), "desktop_alerts": on, "language": language}
        self.file.write_text(json.dumps(data), encoding="utf-8")
        self.alerts = DesktopAlerts(self.file, self.lines.append, wall=lambda: self.now, clock=lambda: self.now, box=self.box, windows=windows,
                                    problems=self.problems)

    def box(self, text, warning):
        self.boxes.append((text, warning, threading.current_thread().name))
        self.entered.release()
        self.release.wait(timeout=5)

    def problems(self, settings):
        self.asked += 1
        return list(self.kinds)

    def look(self, seconds=ASK_EVERY):
        self.now += seconds
        self.alerts.tick()


def test_the_setting_is_off_by_default_and_left_out_of_a_dump_while_it_is():
    assert SETTINGS.desktop_alerts is False and "desktop_alerts" not in SETTINGS.model_dump(mode="json")
    assert Settings.model_validate(SETTINGS.model_dump() | {"desktop_alerts": True}).model_dump(mode="json")["desktop_alerts"] is True


def test_nothing_is_asked_while_the_setting_is_off_or_before_the_ten_minutes_are_over(tmp_path):
    off = Fake(tmp_path, on=False)
    off.kinds = ["lapsed"]
    off.look()
    assert off.asked == 0 and off.boxes == []
    (tmp_path / "on").mkdir()
    on = Fake(tmp_path / "on")
    on.kinds = ["lapsed"]
    on.look(ASK_EVERY - 1)
    assert on.asked == 0 and on.boxes == []
    on.look(1)
    assert on.asked == 1
    on.release.set()


def test_one_box_in_a_thread_of_its_own_with_a_fixed_sentence(tmp_path):
    """The box does not hold up the caller; its text is the sentence of its kind, with no address and no document text."""
    fake = Fake(tmp_path)
    fake.kinds = ["lapsed"]
    fake.look()
    assert fake.entered.acquire(timeout=5)
    [(text, warning, thread)] = fake.boxes
    assert text == STRINGS["nl"]["alert:lapsed"] and warning and thread == "aid-alert-lapsed" and "@" not in text
    assert any("desktop alert lapsed shown" in line for line in fake.lines)
    fake.release.set()


def test_never_two_boxes_at_once_and_a_kind_at_most_once_a_day(tmp_path):
    fake = Fake(tmp_path)
    fake.kinds = ["lapsed", "copilot_down"]
    fake.look()
    assert fake.entered.acquire(timeout=5)
    fake.look()                                          # the first box still stands: nothing else is shown
    assert [box[0] for box in fake.boxes] == [STRINGS["nl"]["alert:lapsed"]]
    fake.release.set()
    fake.alerts.thread.join(timeout=5)
    fake.release.clear()
    fake.look()                                          # the first kind was shown today: the other follows
    assert fake.entered.acquire(timeout=5)
    assert [box[0] for box in fake.boxes] == [STRINGS["nl"]["alert:lapsed"], STRINGS["nl"]["alert:copilot_down"]]
    fake.release.set()
    fake.alerts.thread.join(timeout=5)
    fake.release.clear()
    fake.look()
    assert len(fake.boxes) == 2                          # both shown today
    fake.look(ALERT_EVERY)                               # a day later the first again
    assert fake.entered.acquire(timeout=5) and len(fake.boxes) == 3 and fake.boxes[-1][0] == STRINGS["nl"]["alert:lapsed"]
    fake.release.set()


def test_the_times_are_kept_for_a_restart_of_the_launcher(tmp_path):
    fake = Fake(tmp_path)
    fake.kinds = ["no_pass"]
    fake.look()
    assert fake.entered.acquire(timeout=5)
    fake.release.set()
    fake.alerts.thread.join(timeout=5)
    assert "no_pass" in json.loads((tmp_path / STATE).read_text())
    again = DesktopAlerts(fake.file, fake.lines.append, wall=lambda: fake.now, clock=lambda: fake.now, box=fake.box, windows=True, problems=fake.problems)
    fake.now += ASK_EVERY
    again.tick()
    assert len(fake.boxes) == 1


def test_a_problem_that_is_no_stand_still_shows_no_box(tmp_path):
    fake = Fake(tmp_path)
    fake.kinds = ["stopped", "copilot_refused", "damaged", "no_pass_ever"]
    fake.look()
    assert fake.boxes == [] and fake.asked == 1


def test_off_windows_only_a_line_is_written_to_the_log(tmp_path):
    fake = Fake(tmp_path, windows=False, language="en")
    fake.kinds = ["lapsed"]
    fake.look()
    assert fake.boxes == [] and fake.alerts.thread is None and "desktop alert lapsed (not shown: no Windows)" in fake.lines
    assert "@" not in "".join(fake.lines)


def test_a_look_that_fails_is_one_line_and_never_stops_the_launcher(tmp_path):
    fake = Fake(tmp_path)

    def broken(settings):
        raise RuntimeError("made-up: the status cannot be read")
    fake.alerts.problems = broken
    fake.look()
    fake.look()
    assert fake.lines == ["the look at the status for a desktop alert failed (RuntimeError)"]


def test_the_status_of_the_page_gives_the_kinds_of_its_problems(tmp_path):
    """The default look is the status of aid/review/status.py: a lapsed sign-in in the digest state is the problem "lapsed"."""
    from aid.alerts import _status_problems
    settings = SETTINGS.model_copy(update={"cases_root": tmp_path / "cases", "ms_tenant_id": "contoso.example.com",
                                           "ms_client_id": "11111111-1111-1111-1111-111111111111", "mail_folder": "AAMk", "mail_folder_name": "x"})
    (tmp_path / "cases").mkdir()
    (tmp_path / "cases" / "digest_state.json").write_text(json.dumps({"last_sent": None, "reported": [], "skipped": [],
                                                                       "mailbox_lapsed": {"since": "2026-12-22T09:00:00", "logged": "2026-12-22T09:00:00"}}))
    kinds = [kind for kind, since in _status_problems(tmp_path / "settings.json")(settings)]
    assert "lapsed" in kinds


def test_a_settings_file_that_cannot_be_read_asks_for_no_alert(tmp_path):
    """Without a last working copy nothing says that the alerts were asked for."""
    fake = Fake(tmp_path)
    fake.file.write_text("{", encoding="utf-8")
    fake.kinds = ["lapsed"]
    fake.look()
    assert fake.asked == 0 and fake.lines == []


# --- the digest that goes by SMTP when the work mailbox cannot send it ---

class Lapsed:
    name = "lapsed"

    def send(self, msg):
        raise SignInLapsed("the Microsoft sign-in has lapsed: sign in again on the Settings tab of the review page")


class Smtp:
    """The SMTP mailer of the runner's fallback: it keeps what it is given."""
    given: list = []

    def __init__(self, host, port, user, password_env="", sender=None, clock=None, guard=None):
        self.host = host

    def send(self, msg):
        Smtp.given.append((self.host, msg.template, msg.subject))
        return SentRecord(message_id="a" * 32, to=msg.to, subject=msg.subject, sent_at=AFTER_DIGEST_TIME.isoformat(), template=msg.template)


def digest_pass(tmp_path, madeup_out, monkeypatch, smtp: bool, failing: bool = False):
    Smtp.given = []
    d = loop_deps(tmp_path, madeup_out, clock=AFTER_DIGEST_TIME, mailer=Lapsed())
    if smtp:
        d = d.model_copy(update={"settings": d.settings.model_copy(update={"smtp_host": "smtp.example.com", "smtp_user": "aid@example.com"})})
        monkeypatch.setenv("AID_MAIL_PASSWORD", "made-up")
    else:
        monkeypatch.delenv("AID_MAIL_PASSWORD", raising=False)
    if failing:
        class Down(Smtp):
            def send(self, msg):
                raise OSError("made-up: the server cannot be reached")
        monkeypatch.setattr(aid.runner, "SmtpMailer", Down)
    else:
        monkeypatch.setattr(aid.runner, "SmtpMailer", Smtp)
    _pass(_Loop(d))
    return d


def test_a_digest_the_lapsed_work_mailbox_cannot_send_goes_by_smtp_when_a_host_stands_in_the_settings(tmp_path, madeup_out, monkeypatch):
    d = digest_pass(tmp_path, madeup_out, monkeypatch, smtp=True)
    assert [(host, template) for host, template, _ in Smtp.given] == [("smtp.example.com", "digest")]
    assert not list((d.settings.cases_root / "outbox").glob("*.eml")) if (d.settings.cases_root / "outbox").exists() else True
    state = json.loads((d.settings.cases_root / "digest_state.json").read_text())
    assert state["last_sent"] == AFTER_DIGEST_TIME.isoformat() and state["reported"] == []


def test_without_an_smtp_host_the_digest_is_written_to_a_file_as_before(tmp_path, madeup_out, monkeypatch):
    d = digest_pass(tmp_path, madeup_out, monkeypatch, smtp=False)
    assert Smtp.given == [] and len(list((d.settings.cases_root / "outbox").glob("*.eml"))) == 1


def test_a_server_that_fails_leaves_the_digest_in_a_file(tmp_path, madeup_out, monkeypatch):
    d = digest_pass(tmp_path, madeup_out, monkeypatch, smtp=True, failing=True)
    assert len(list((d.settings.cases_root / "outbox").glob("*.eml"))) == 1


# --- the problems that came with the last work: a disk nearly full, a mailbox that cannot be read, a settings file with a slip ---

@pytest.mark.parametrize("kind", ["disk_low", "mailbox_error", "settings_unreadable"])
def test_each_new_problem_has_its_box_in_both_languages_at_most_once_a_day(tmp_path, kind):
    for language in ("nl", "en"):
        (tmp_path / language).mkdir()
        fake = Fake(tmp_path / language, language=language)
        fake.kinds = [kind]
        fake.release.set()
        fake.look()
        fake.alerts.thread.join(timeout=5)
        fake.look()
        assert [box[0] for box in fake.boxes] == [STRINGS[language][f"alert:{kind}"]]


def test_the_status_gives_the_disk_and_the_mailbox_that_cannot_be_read(tmp_path, monkeypatch):
    from aid.alerts import _status_problems
    from aid.review import attention
    settings = SETTINGS.model_copy(update={"cases_root": tmp_path / "cases", "ms_tenant_id": "contoso.example.com",
                                           "ms_client_id": "11111111-1111-1111-1111-111111111111", "mail_folder": "AAMk", "mail_folder_name": "x"})
    (tmp_path / "cases").mkdir()
    (tmp_path / "cases" / "digest_state.json").write_text(json.dumps({"last_sent": None, "reported": [], "skipped": [],
        attention.MAILBOX_ERROR: {"since": "2026-12-22T09:00:00", "cause": "missing", "code": None}}))
    monkeypatch.setattr(attention, "disk_free", lambda root: (10**8, 10**11))
    kinds = [kind for kind, since in _status_problems(tmp_path / "settings.json")(settings)]
    assert {"disk_low", "mailbox_error"} <= set(kinds)


@pytest.mark.parametrize("on", [True, False])
def test_a_settings_file_with_a_slip_is_alerted_by_what_the_last_working_copy_asked(tmp_path, on):
    fake = Fake(tmp_path, on=on)
    assert keep_last_working(fake.file)
    fake.file.write_text("{", encoding="utf-8")
    fake.kinds = ["lapsed"]
    fake.release.set()
    fake.look()
    if on:
        fake.alerts.thread.join(timeout=5)
        assert [box[0] for box in fake.boxes] == [STRINGS["nl"]["alert:settings_unreadable"]]
    else:
        assert fake.boxes == []
    assert fake.asked == 0


def test_the_box_names_who_helps_while_that_is_set(tmp_path):
    from aid.review import contact
    fake = Fake(tmp_path)
    data = json.loads(fake.file.read_text())
    fake.file.write_text(json.dumps(data | {"help_contact": "IT-helpdesk, 088 123 45 67"}), encoding="utf-8")
    fake.kinds = ["lapsed"]
    fake.release.set()
    try:
        fake.look()
        fake.alerts.thread.join(timeout=5)
        assert fake.boxes[0][0] == STRINGS["nl"]["alert:lapsed"] + " Hulp: IT-helpdesk, 088 123 45 67."
    finally:
        contact.use(None)
