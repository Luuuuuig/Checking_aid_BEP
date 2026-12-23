"""Tests of the repairs after the second reading of the robustness round: one test for each point that failed on the code before it."""
import builtins
import json
import os
import threading
from datetime import date, datetime, timedelta

import pytest

import aid.case
import aid.messaging
from aid import pipeline, runner
from aid.alerts import ASK_EVERY
from aid.case import open_case
from aid.messaging import FileMailer, Message, SentRecord, announce_send, hand_over, note_outcome, unfinished_sends
from aid.messaging.working_days import dutch_public_holidays, easter
from aid.review import status
from aid.runner import _Loop, _pass, _look_through, _load_state
from aid.tests.conftest import SETTINGS, deps
from aid.tests.test_durable_files import watch
from aid.tests.test_pipeline import NOW, Flaky, following, run, saved_result
from aid.tests.test_robust_messages import Killed, files, lines
from aid.tests.test_runner import loop_deps, opened


# --- 1 and 11: the token of an announcement ---

def test_1_a_stop_between_the_send_and_the_save_of_the_result_sends_a_retry_once(tmp_path, madeup_out, monkeypatch):
    """The follow-up sends the message that waited for a pass, and the process ends before steps/08_result.json is saved. The next pass
    finds the message in sent.jsonl by the token of its announcement, writes the result as sent, and calls the mailer no more."""
    mailer = Flaky(tmp_path / "outbox", failures=1)
    d = following(deps(tmp_path, madeup_out), mailer)
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "waiting" and len(r.unsent) == 1
    real = aid.case.Case.write_step

    def die(self, n, name, *a, **k):
        if name == "result":
            raise Killed()
        return real(self, n, name, *a, **k)
    monkeypatch.setattr(aid.case.Case, "write_step", die)
    with pytest.raises(Killed):
        pipeline.follow_up(d.settings.cases_root, d, NOW + timedelta(minutes=1))
    monkeypatch.undo()
    assert len(files(tmp_path / "outbox")) == 1 and mailer.tries == 2
    pipeline.follow_up(d.settings.cases_root, d, NOW + timedelta(minutes=2))
    assert len(files(tmp_path / "outbox")) == 1 and mailer.tries == 2
    result = saved_result(c)
    assert result.unsent == [] and result.messages[0]["status"] == "sent" and result.messages[0]["message_id"]


def test_11_an_announcement_whose_token_stands_in_sent_jsonl_is_settled_as_sent(tmp_path, madeup_out, monkeypatch):
    """The stop comes after sent.jsonl was written and before the outcome line: no false alarm of a message that may have left."""
    d = deps(tmp_path, madeup_out)
    case = open_case(d.settings.cases_root, "confirmation", [madeup_out / "MU01_conf.pdf"], "250101", NOW)
    mailer = FileMailer(tmp_path / "out", sender="aid@example.com", clock=lambda: NOW)
    message = Message(to=["s@example.com"], cc=[], subject="x", body="y", template="line_missing_extra", case_id=case.case_id)
    real = aid.messaging.note_outcome

    def die(case, token, outcome, *a, **k):
        if outcome == "sent":
            raise Killed()
        return real(case, token, outcome, *a, **k)
    monkeypatch.setattr(aid.messaging, "note_outcome", die)
    with pytest.raises(Killed):
        hand_over(case, mailer, message, [], NOW)
    monkeypatch.undo()
    [record] = lines(case.root / "messages" / "sent.jsonl")
    assert record["announced"] and unfinished_sends(case) == []


def test_a_record_without_a_token_leaves_the_json_as_it_was():
    record = SentRecord(message_id="m", to=["a@example.com"], subject="s", sent_at="2026-11-12T09:00:00", template="quantity_unit")
    assert "announced" not in json.loads(record.model_dump_json())


# --- 2: Easter ---

def test_2_easter_and_the_days_that_follow_it_by_a_hand_table():
    table = {2027: ((3, 29), (5, 6), (5, 17)), 2028: ((4, 17), (5, 25), (6, 5)), 2029: ((4, 2), (5, 10), (5, 21)), 2030: ((4, 22), (5, 30), (6, 10))}
    for year, (monday, ascension, whit) in table.items():
        found = {name: day for day, name in dutch_public_holidays(year)}
        assert (found["Easter Monday"], found["Ascension Day"], found["Whit Monday"]) == tuple(date(year, *day) for day in (monday, ascension, whit))
    assert easter(2038) == date(2038, 4, 25) and easter(2026) == date(2026, 4, 5) and easter(2024) == date(2024, 3, 31)
    assert easter(2049) == date(2049, 4, 18) and easter(2000) == date(2000, 4, 23)
    assert {name: day for day, name in dutch_public_holidays(2031)}["King's Day"] == date(2031, 4, 26)


# --- 3: a damaged case named on the page, and told once in the digest ---

def damaged_one(tmp_path, madeup_out):
    d = loop_deps(tmp_path, madeup_out, clock=NOW)
    case = opened(d, madeup_out, "MU01", "250101")
    pipeline.run_case(case, d)
    (case.root / "steps" / "08_result.json").write_bytes(b"")
    return d, case


def test_3_the_section_of_the_assistant_names_a_damaged_case_and_the_digest_names_it_once(tmp_path, madeup_out):
    from aid.review import hand_list
    from aid.review.i18n import STRINGS
    from aid.review.page import _assistant_lines
    d, case = damaged_one(tmp_path, madeup_out)
    root = d.settings.cases_root
    state = _load_state(root, NOW)
    _look_through(root, state, NOW, set())
    runner._save_state(root, state)
    seen = status.assistant(None, root, d.settings, NOW)
    for language in ("nl", "en"):
        html = _assistant_lines(d.settings, seen, [], status.problems(seen, []), NOW, STRINGS[language])
        assert hand_list._markdown(case.case_id) in html and "inbox/processed" in html
    runner._digest_note_told = None
    first = digest_text(d)
    assert case.case_id in first
    assert case.case_id not in digest_text(d, later=True)


def digest_text(d, later=False):
    """Run a pass after the digest time on a day and return the text of the digest it wrote (the file of the day)."""
    clock = datetime(2026, 11, 12, 17, 0) + (timedelta(days=1) if later else timedelta())
    d = d.model_copy(update={"clock": lambda: clock})
    runner._pass(_Loop(d))
    folder = d.settings.cases_root / "digests"
    return next(iter(sorted(folder.glob(f"{clock.date().isoformat()}.txt"))), None).read_text(encoding="utf-8") if list(folder.glob("*.txt")) else ""


# --- 4: the reservation is patient ---

def test_4_a_short_hold_on_sent_jsonl_before_the_send_does_not_stop_the_message(tmp_path, madeup_out, monkeypatch):
    d = deps(tmp_path, madeup_out)
    case = open_case(d.settings.cases_root, "confirmation", [madeup_out / "MU01_conf.pdf"], "250101", NOW)
    mailer = FileMailer(tmp_path / "out", sender="aid@example.com", clock=lambda: NOW)
    message = Message(to=["s@example.com"], cc=[], subject="x", body="y", template="line_missing_extra", case_id=case.case_id)
    hand_over(case, mailer, message, [], NOW)
    real, state = builtins.open, {"n": 0}

    def flaky(file, mode="r", *a, **k):
        if str(file).endswith("sent.jsonl") and mode == "ab" and state["n"] < 2:
            state["n"] += 1
            raise PermissionError(13, "held by the scanner")
        return real(file, mode, *a, **k)
    from aid import patient_replace
    monkeypatch.setattr(patient_replace, "sleep", lambda seconds: None)
    monkeypatch.setattr(builtins, "open", flaky)
    hand_over(case, mailer, message, [], NOW)
    monkeypatch.undo()
    assert len(files(tmp_path / "out")) == 2 and state["n"] == 2


# --- 5: files are synced before they are renamed over another ---

def synced_before(events, name):
    kinds = [event for event in events if event[0] == "fsync" or event == ("replace", name)]
    assert ("replace", name) in kinds, name
    assert any(event[0] == "fsync" and event[1] > 0 for event in kinds[:kinds.index(("replace", name))]), f"{name} is renamed before its data is synced"


def test_5_po_json_and_settings_json_are_synced_before_the_rename(tmp_path, madeup_out, monkeypatch):
    from aid.po_store import PoStore
    from aid.settings import update_settings_file
    events = watch(monkeypatch)
    store = PoStore(tmp_path / "store")
    store.add(madeup_out / "MU01_po_v1.pdf")
    synced_before(events, "po.json")
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(SETTINGS.model_dump(mode="json") | {"cases_root": "c", "po_store_root": "p", "watched_folder": "w"}), encoding="utf-8")
    events.clear()
    update_settings_file(path, {"price_pct": "3.0"})
    synced_before(events, "settings.json")


def test_5_a_copy_of_an_input_document_a_drop_and_an_eml_are_synced(tmp_path, madeup_out, monkeypatch):
    from aid.sources.dropin import drop
    events = watch(monkeypatch)
    open_case(tmp_path / "cases", "confirmation", [madeup_out / "MU01_conf.pdf"], "250101", NOW)
    assert any(event[0] == "fsync" and event[1] > 1000 for event in events)           # the copy of the PDF itself, not only case.json
    events.clear()
    drop(madeup_out / "MU01_conf.pdf", "x.pdf", tmp_path / "inbox")
    assert any(event[0] == "fsync" and event[1] > 1000 for event in events)
    events.clear()
    FileMailer(tmp_path / "out", sender="aid@example.com", clock=lambda: NOW).send(
        Message(to=["s@example.com"], cc=[], subject="x", body="y", template="quantity_unit", case_id="c"))
    assert any(event[0] == "fsync" and event[1] > 100 for event in events)


def test_5_an_attachment_from_the_mailbox_is_synced_before_the_rename(tmp_path, monkeypatch):
    from aid.tests.test_microsoft_mail import (DELTA_1, DELTA_2, FakeResponse, FakeSession, connected, eml_name, message, page, supplier_mail,
                                               sync, value_url)
    connected(tmp_path, known=("BASE",))
    fresh = message("M2", "2026-11-12T09:02:30Z")
    session = FakeSession({("GET", DELTA_1): page([fresh], delta_link=DELTA_2), ("GET", value_url("M2")): FakeResponse(content=supplier_mail("M2"))})
    events = watch(monkeypatch)
    sync(tmp_path, session, now=datetime(2026, 11, 12, 10, 0).astimezone())
    synced_before(events, eml_name("M2", fresh["receivedDateTime"]))


# --- 6: a damaged sent.jsonl or decisions.jsonl of a waiting case ---

@pytest.mark.parametrize("name", ["sent.jsonl", "decisions.jsonl"])
def test_6_a_damaged_messages_file_of_a_waiting_case_counts_as_a_damaged_case(tmp_path, madeup_out, name):
    from aid.tests.test_pipeline import mailing
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    case, result = run(d, madeup_out, "MU17", "250117")
    assert result.status == "waiting"
    target = case.root / ("messages" if name == "sent.jsonl" else "") / name
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(b'{"template": "quantity_unit", "message_id"\n{"x": 1}\n')
    state = _load_state(d.settings.cases_root, NOW)
    _look_through(d.settings.cases_root, state, NOW, set())
    assert state["damaged_cases"][case.case_id]["file"] == name


# --- 7 and 8: a stop with readings under way, a busy service ---

def test_7_a_stop_takes_back_the_readings_that_have_not_started(tmp_path, madeup_out):
    from aid.tests.test_parallel_readings import CASES, Slow
    d = loop_deps(tmp_path, madeup_out, clock=NOW)
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"parallel_readings": 2})})
    for name, po in CASES:
        opened(d, madeup_out, name, po)
    stop = tmp_path / "STOP"
    reader = Slow(d.reader, delay=0.2)
    inner = reader.__call__

    def reading(path, kind):
        if len(reader.began) == 0:
            stop.write_text("")
        return inner(path, kind)
    d = d.model_copy(update={"reader": reading})
    loop = _Loop(d)
    loop.stop_file = stop
    _pass(loop)
    assert len(reader.began) <= 3 and len(list(d.settings.cases_root.glob("*/steps/08_result.json"))) <= 1


def test_8_the_pass_after_a_busy_service_reads_one_by_one(tmp_path, madeup_out):
    from aid.tests.test_parallel_readings import CASES, Slow
    d = loop_deps(tmp_path, madeup_out, clock=NOW)
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"parallel_readings": 3})})
    for name, po in CASES[:6]:
        opened(d, madeup_out, name, po)
    reader = Slow(d.reader, delay=0.1, fail="MU02")
    d = d.model_copy(update={"reader": reader})
    loop = _Loop(d)
    _pass(loop)                                          # three readings at once, one refused: the service is busy
    assert loop.read_serially is True and reader.most >= 2
    reader.fail, reader.most = None, 0
    _pass(loop)
    assert reader.most == 1 and loop.read_serially is False


def test_7_the_readings_are_closed_also_when_the_pass_is_ended_from_inside(tmp_path, madeup_out, monkeypatch):
    """Whatever ends the loop over the cases (here a process that is stopped in the middle of its first case), the readings made ahead are
    taken back and their threads end."""
    from aid.tests.test_parallel_readings import CASES, Slow
    d = loop_deps(tmp_path, madeup_out, clock=NOW)
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"parallel_readings": 2})})
    for name, po in CASES[:4]:
        opened(d, madeup_out, name, po)
    d = d.model_copy(update={"reader": Slow(d.reader, delay=0.05)})
    monkeypatch.setattr(runner, "_run", lambda *a, **k: (_ for _ in ()).throw(Killed()))
    with pytest.raises(Killed):
        _pass(_Loop(d))
    assert [t for t in threading.enumerate() if t.name.startswith("aid-reading") and t.is_alive()] == []


# --- 10: sending.jsonl counts as touched only when something may have left ---

def test_10_a_failed_send_leaves_the_case_untouched(tmp_path, madeup_out):
    from aid.review.close import untouched
    d = deps(tmp_path, madeup_out)
    case = open_case(d.settings.cases_root, "confirmation", [madeup_out / "MU01_conf.pdf"], "250101", NOW)
    assert untouched(case)
    token = announce_send(case, "quantity_unit", [], NOW)
    assert not untouched(case) and pipeline._cut_off_after_writes(case)           # announced, no outcome: it may have left
    note_outcome(case, token, "failed", NOW)
    assert untouched(case) and not pipeline._cut_off_after_writes(case)
    announce_send(case, "quantity_unit", [], NOW)
    assert not untouched(case)


# --- 13: a PC that slept ---

def test_13_the_time_without_a_pass_is_counted_from_the_tick_after_a_sleep(tmp_path):
    from aid.tests.test_robust_alerts import Fake
    fake = Fake(tmp_path)
    last_pass = datetime.fromtimestamp(fake.now) - timedelta(hours=1)
    fake.alerts.problems = lambda settings: [("no_pass", last_pass)]
    fake.alerts.tick()                                      # a tick as the launcher makes them, each second
    fake.now += 5 * 3600                                    # the PC sleeps for five hours
    fake.alerts.tick()
    assert fake.boxes == []                                 # no pass is counted missing from before the sleep
    for _ in range(int(ASK_EVERY)):                         # the launcher ticks each second
        fake.now += 1
        fake.alerts.tick()
    assert fake.entered.acquire(timeout=5) and len(fake.boxes) == 1             # ten minutes after the sleep with no pass: the alert
    fake.release.set()


# --- 9: the daily look is cheap, and the launcher's alert reads no case folder ---

def test_9_the_look_goes_through_the_cases_of_the_last_90_days_only(tmp_path):
    root = tmp_path / "cases"
    now = datetime(2026, 12, 22, 9, 0)
    made = {}
    for name, age_days, touched_days in (("250101_20260101T090000", 355, 355), ("250102_20260101T090000", 355, 2), ("250103_20261201T090000", 21, 21)):
        folder = root / name
        (folder / "steps").mkdir(parents=True)
        (folder / "case.json").write_bytes(b"")
        stamp = (now - timedelta(days=touched_days)).timestamp()
        os.utime(folder, (stamp, stamp))
        made[name] = folder
    state = {"last_sent": None, "reported": [], "skipped": []}
    _look_through(root, state, now, set())
    assert set(state["damaged_cases"]) == {"250102_20260101T090000", "250103_20261201T090000"}      # the old, untouched one is not opened


def test_9_the_alert_of_the_launcher_reads_the_state_file_and_no_case_folder(tmp_path, monkeypatch):
    from aid.alerts import _status_problems
    monkeypatch.setattr(status, "case_lines", lambda *a, **k: (_ for _ in ()).throw(AssertionError("a case folder was read")))
    settings = SETTINGS.model_copy(update={"cases_root": tmp_path / "cases", "reader": "azure_openai"})
    (tmp_path / "cases").mkdir()
    (tmp_path / "cases" / "digest_state.json").write_text(json.dumps({"last_sent": None, "reported": [], "skipped": [], "copilot_cases": {
        "250101_20261112T090000": {"refused": 0, "failed": 1, "read_after": False}}}))
    kinds = [item[0] if isinstance(item, tuple) else item for item in _status_problems(tmp_path / "settings.json")(settings)]
    assert "service_wait" in kinds
