"""Tests of the announcement of a message before it leaves (aid/messaging, sending.jsonl) and of the close that cannot send twice:
a stop in the moment after an e-mail left and before sent.jsonl was written sends nothing a second time, on every path that sends."""
import json
import threading
from datetime import datetime, timedelta

import pytest

import aid.messaging
from aid import pipeline
from aid.case import load_case
from aid.messaging import FileMailer, announce_send, note_outcome, unfinished_sends
from aid.pipeline import MAY_HAVE_LEFT, CaseResult, run_case
from aid.review.app import decide
from aid.review.close import close_case
from aid.tests.conftest import deps
from aid.tests.test_pipeline import NOW, Flaky, following, mailing, run, saved_result, with_settings


class Killed(BaseException):
    """A power cut or a forced restart: nothing after it runs, and nothing catches it."""


def die(*args, **kwargs):
    raise Killed()


def lines(path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def files(out) -> list:
    return sorted(out.glob("*.eml")) if out.exists() else []


def test_a_message_is_announced_before_it_leaves_and_its_outcome_follows(tmp_path, madeup_out):
    """The run writes one line to messages/sending.jsonl before it gives a question to the mailer, with the template, the items and
    the time, and a second line with its outcome after it."""
    out = tmp_path / "outbox"
    c, r = run(mailing(deps(tmp_path, madeup_out), out), madeup_out, "MU17", "250117")
    announce, done = lines(c.root / "messages" / "sending.jsonl")
    assert announce["state"] == "sending" and announce["template"] == r.messages[0]["template"] and announce["items"] == r.messages[0]["items"]
    assert announce["at"] == NOW.isoformat()
    assert done["state"] == "done" and done["id"] == announce["id"] and done["outcome"] == "sent" and done["message_id"] == r.messages[0]["message_id"]
    assert unfinished_sends(c) == []


def test_a_case_that_never_sent_anything_keeps_no_sending_file(tmp_path, madeup_out):
    """No mailer, a mailer without a route and a message without an address leave no new file in the case folder."""
    c, r = run(deps(tmp_path / "none", madeup_out), madeup_out, "MU17", "250117")
    assert r.messages and not (c.root / "messages" / "sending.jsonl").exists()
    nowhere = FileMailer(tmp_path / "outbox", sender="aid@example.com", clock=lambda: NOW, unrouted="no_mailbox")
    c, r = run(mailing(deps(tmp_path / "unrouted", madeup_out), tmp_path / "x").model_copy(update={"mailer": nowhere}), madeup_out, "MU17", "250117")
    assert r.messages and not (c.root / "messages" / "sending.jsonl").exists()
    c, r = run(with_settings(mailing(deps(tmp_path / "address", madeup_out), tmp_path / "y"), supplier_emails={}), madeup_out, "MU17", "250117")
    assert r.messages and not (c.root / "messages" / "sending.jsonl").exists()


def test_a_send_that_failed_with_a_known_error_counts_as_an_outcome(tmp_path, madeup_out):
    """The mailer raised: the line of the outcome says "failed", nothing is announced without an outcome, and the message is tried
    again at the next pass as before."""
    mailer = Flaky(tmp_path / "outbox", failures=1)
    d = following(deps(tmp_path, madeup_out), mailer)
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "waiting" and len(r.unsent) == 1
    announce, done = lines(c.root / "messages" / "sending.jsonl")
    assert done["outcome"] == "failed" and done["id"] == announce["id"] and unfinished_sends(c) == []
    assert pipeline.follow_up(d.settings.cases_root, d, NOW + timedelta(minutes=1)) == [] and mailer.tries == 2 and len(files(tmp_path / "outbox")) == 1
    assert [line["outcome"] for line in lines(c.root / "messages" / "sending.jsonl") if line["state"] == "done"] == ["failed", "sent"]


def test_a_stop_after_the_mail_left_and_before_sent_jsonl_is_not_followed_by_a_second_mail(tmp_path, madeup_out, monkeypatch):
    """The process ends in the moment after the e-mail left and before sent.jsonl was written. The next pass runs the case again:
    it sends nothing, and the case goes to the buyer with the sentence that a message may have left and that he looks in Sent items."""
    out = tmp_path / "outbox"
    d = mailing(deps(tmp_path, madeup_out), out)
    monkeypatch.setattr(aid.messaging, "record_sent", die)
    with pytest.raises(Killed):
        run(d, madeup_out, "MU17", "250117")
    monkeypatch.undo()
    [case_folder] = [p for p in d.settings.cases_root.iterdir() if p.name.startswith("250117_")]
    c = load_case(d.settings.cases_root, case_folder.name)
    assert len(files(out)) == 1 and not (c.root / "messages" / "sent.jsonl").exists() and len(unfinished_sends(c)) == 1
    result = run_case(c, d)
    assert len(files(out)) == 1 and result.status == "review" and result.messages == []
    assert [item.reason for item in result.review_items] == ["run cut off after writes: check the write log", MAY_HAVE_LEFT]
    assert unfinished_sends(c) == [] and lines(c.root / "messages" / "sending.jsonl")[-1]["outcome"] == "unknown"


def test_the_follow_up_does_not_send_again_after_a_stop_in_its_own_send(tmp_path, madeup_out, monkeypatch):
    """A message that waited for a pass is sent by the follow-up; the process ends after it left and before its record was written.
    Neither the next pass of the follow-up nor a reminder sends anything, and the pass that finds the stop old enough brings the case
    to the buyer with the sentence."""
    mailer = Flaky(tmp_path / "outbox", failures=1)
    d = following(deps(tmp_path, madeup_out), mailer)
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "waiting" and len(r.unsent) == 1
    monkeypatch.setattr(aid.messaging, "record_sent", die)
    with pytest.raises(Killed):
        pipeline.follow_up(d.settings.cases_root, d, NOW + timedelta(minutes=1))
    monkeypatch.undo()
    assert len(files(tmp_path / "outbox")) == 1 and len(unfinished_sends(c)) == 1
    for minutes in (2, 3, 4):
        assert pipeline.follow_up(d.settings.cases_root, d, NOW + timedelta(minutes=minutes)) == []
    assert len(files(tmp_path / "outbox")) == 1 and mailer.tries == 2
    assert pipeline.report_doubtful_sends(d.settings.cases_root, NOW + timedelta(minutes=5), "nl") == []        # too young: it may be running
    assert pipeline.report_doubtful_sends(d.settings.cases_root, NOW + timedelta(minutes=30), "nl") == [c.case_id]
    result = saved_result(c)
    assert result.status == "review" and MAY_HAVE_LEFT in [item.reason for item in result.review_items] and unfinished_sends(c) == []
    assert pipeline.report_doubtful_sends(d.settings.cases_root, NOW + timedelta(minutes=40), "nl") == []


def test_a_reminder_is_not_sent_again_after_a_stop_in_its_send(tmp_path, madeup_out, monkeypatch):
    """The reminder is a message like the others: after a stop in its send, no second reminder goes."""
    mailer = Flaky(tmp_path / "outbox", failures=0)
    d = following(deps(tmp_path, madeup_out), mailer)
    c, r = run(d, madeup_out, "MU17", "250117")
    monkeypatch.setattr(aid.messaging, "record_sent", die)
    with pytest.raises(Killed):
        pipeline.follow_up(d.settings.cases_root, d, datetime(2026, 11, 13, 21, 1))
    monkeypatch.undo()
    assert len(files(tmp_path / "outbox")) == 2
    pipeline.follow_up(d.settings.cases_root, d, datetime(2026, 11, 13, 21, 2))
    assert len(files(tmp_path / "outbox")) == 2


def decided_to_ask(d, madeup_out):
    """MU12 run with no mailer, then the buyer decides to ask about the price and keeps the rest; returns the case."""
    c, r = run(d, madeup_out, "MU12", "250112")
    decide(c, "RI1", "ask")
    decide(c, "RI2", "keep")
    return c


def test_a_close_that_was_stopped_after_its_mail_left_does_not_send_it_again(tmp_path, madeup_out, monkeypatch):
    """The close of the review page sends a question; the process ends after it left. The next close sends nothing, says that a message
    may have left, and the item the question was about waits for a new decision of the buyer."""
    out = tmp_path / "outbox"
    page = mailing(deps(tmp_path, madeup_out), out)
    c = decided_to_ask(page.model_copy(update={"mailer": None}), madeup_out)
    monkeypatch.setattr(aid.messaging, "record_sent", die)
    with pytest.raises(Killed):
        close_case(c, page)
    monkeypatch.undo()
    sent_before = len(files(out))
    assert sent_before >= 1 and len(unfinished_sends(c)) >= 1
    result = close_case(c, page)
    assert len(files(out)) == sent_before and result.status == "review"
    assert MAY_HAVE_LEFT in [item.reason for item in result.review_items] and unfinished_sends(c) == []
    again = close_case(c, page)                         # nothing is asked again by itself
    assert len(files(out)) == sent_before and again.status == "review"


def test_closing_a_case_twice_at_the_same_time_sends_one_message(tmp_path, madeup_out):
    """A double click, two tabs of the browser or a close pressed while the first still runs: both go through close_case. The second
    waits for the first and finds its question out, so that one message leaves."""
    out = tmp_path / "outbox"
    inside, release, sends = threading.Event(), threading.Event(), []

    class Slow:
        """The file mailer, slow enough for the second close to start while the first is at its send."""
        name = "slow"

        def __init__(self):
            self.files = FileMailer(out, sender="aid@example.com", clock=lambda: NOW)

        def send(self, msg):
            sends.append(msg.template)
            inside.set()
            release.wait(timeout=5)
            return self.files.send(msg)

    c = decided_to_ask(mailing(deps(tmp_path, madeup_out), out).model_copy(update={"mailer": None}), madeup_out)
    page = mailing(deps(tmp_path, madeup_out), out).model_copy(update={"mailer": Slow()})
    results: list = []

    def close():
        try:
            results.append(close_case(load_case(page.settings.cases_root, c.case_id), page))
        except ValueError as refused:                   # the case is no longer in review: the first close made it wait
            results.append(refused)

    first = threading.Thread(target=close)
    first.start()
    assert inside.wait(timeout=5)
    second = threading.Thread(target=close)
    second.start()
    second.join(timeout=0.5)                            # the second waits for the first
    release.set()
    first.join(timeout=10)
    second.join(timeout=10)
    assert not first.is_alive() and not second.is_alive() and len(results) == 2
    assert len(sends) == 1 and len(files(out)) == 1
    assert len(lines(c.root / "messages" / "sent.jsonl")) == 1 and unfinished_sends(c) == []
    final = CaseResult.model_validate(c.read_step("result"))
    assert final.status == "waiting" and MAY_HAVE_LEFT not in [item.reason for item in final.review_items]      # no false alarm


def test_the_helpers_pair_an_announcement_with_its_outcome(tmp_path, madeup_out):
    """announce_send gives a token, note_outcome closes it; a line torn by a stop is passed over."""
    c, _ = run(deps(tmp_path, madeup_out), madeup_out, "MU01", "250101")
    token = announce_send(c, "quantity_unit", [{"field": "price"}], NOW)
    assert [entry["id"] for entry in unfinished_sends(c)] == [token]
    path = c.root / "messages" / "sending.jsonl"
    with open(path, "ab") as f:
        f.write(b'{"id": "torn", "state": "sen')
    note_outcome(c, token, "failed", NOW)
    assert unfinished_sends(c) == []


# --- a record that cannot be written after the send (a file held by a virus scanner or a sync client) ---

def locked(monkeypatch, name: str, times: int):
    """The first `times` appends to the file `name` of a case fail as a file held by another program does."""
    real, state = aid.messaging._append_line, {"n": 0}

    def flaky(path, line):
        if path.name == name and state["n"] < times:
            state["n"] += 1
            raise PermissionError(13, "The process cannot access the file because it is being used by another process", str(path))
        return real(path, line)
    monkeypatch.setattr(aid.messaging, "_append_line", flaky)
    return state


def test_a_record_that_cannot_be_written_does_not_stop_the_run_and_sends_nothing_again(tmp_path, madeup_out, monkeypatch):
    """Reproduction 1 of the finding: the question leaves, writing sent.jsonl fails once. The run goes on, a new check of the case and
    the next pass send nothing, and the pass writes the record that sending.jsonl kept."""
    out = tmp_path / "outbox"
    d = mailing(deps(tmp_path, madeup_out), out)
    locked(monkeypatch, "sent.jsonl", 1)
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "waiting" and r.error is None and len(files(out)) == 1 and not (c.root / "messages" / "sent.jsonl").exists()
    assert [u["outcome"] for u in aid.messaging.unrecorded_sends(c)] == ["unrecorded"]
    with pytest.raises(ValueError):                       # a second run is refused, and sends nothing
        run_case(c, d)
    assert pipeline.report_doubtful_sends(d.settings.cases_root, NOW, "nl") == []         # repaired: nothing to tell the buyer
    assert len(lines(c.root / "messages" / "sent.jsonl")) == 1 and aid.messaging.unrecorded_sends(c) == [] and len(files(out)) == 1


def test_a_record_that_stays_unwritten_gives_the_buyer_one_item_and_nothing_is_sent_again(tmp_path, madeup_out, monkeypatch):
    """Reproduction 2: the record and the result are both locked for a while; the case is run again at each pass and sends once. The
    buyer gets one item, sent but not recorded, when the record still cannot be written."""
    out = tmp_path / "outbox"
    d = mailing(deps(tmp_path, madeup_out), out)
    locked(monkeypatch, "sent.jsonl", 100)
    c, r = run(d, madeup_out, "MU17", "250117")
    for _ in range(3):
        assert pipeline.report_doubtful_sends(d.settings.cases_root, NOW, "nl") in ([c.case_id], [])
    result = saved_result(c)
    assert len(files(out)) == 1 and result.status == "review"
    assert [item.reason for item in result.review_items].count(pipeline.NOT_RECORDED) == 1
    monkeypatch.undo()
    pipeline.report_doubtful_sends(d.settings.cases_root, NOW, "nl")
    assert len(lines(c.root / "messages" / "sent.jsonl")) == 1


def test_a_case_that_was_stopped_with_its_result_locked_is_not_run_again(tmp_path, madeup_out, monkeypatch):
    """The result cannot be written after the send: the case keeps no result, and the next pass finishes it in review, sending nothing."""
    out = tmp_path / "outbox"
    d = mailing(deps(tmp_path, madeup_out), out)
    from aid.case import Case
    real = Case.write_step

    def refused(self, n, name, payload):
        if name == "result":
            raise PermissionError(13, "Access is denied", "08_result.json")
        return real(self, n, name, payload)
    monkeypatch.setattr(Case, "write_step", refused)
    with pytest.raises(PermissionError):
        run(d, madeup_out, "MU17", "250117")
    monkeypatch.undo()
    [folder] = [p for p in d.settings.cases_root.iterdir() if p.name.startswith("250117_")]
    result = run_case(load_case(d.settings.cases_root, folder.name), d)
    assert len(files(out)) == 1 and result.status == "review"


def test_the_close_that_cannot_record_its_question_sends_it_once(tmp_path, madeup_out, monkeypatch):
    """Reproduction 3: the close sends the question and sent.jsonl is locked; the buyer presses the close again, and nothing more leaves."""
    out = tmp_path / "outbox"
    page = mailing(deps(tmp_path, madeup_out), out)
    c = decided_to_ask(page.model_copy(update={"mailer": None}), madeup_out)
    before = len(files(out))
    locked(monkeypatch, "sent.jsonl", 1)
    close_case(c, page)
    assert len(files(out)) == before + 1
    try:
        close_case(c, page)
    except ValueError:
        pass
    assert len(files(out)) == before + 1


def test_nothing_is_sent_when_the_case_folder_cannot_take_the_record(tmp_path, madeup_out, monkeypatch):
    """The folder is checked before the send: when it cannot be written, nothing leaves, and the message is recorded as not sent."""
    out = tmp_path / "outbox"
    d = mailing(deps(tmp_path, madeup_out), out)

    def refused(case):
        raise PermissionError(13, "Access is denied", "sent.jsonl")
    monkeypatch.setattr(aid.messaging, "_reserve", refused)
    c, r = run(d, madeup_out, "MU17", "250117")
    assert files(out) == [] and r.messages[0]["status"] == "not sent (PermissionError)"


def test_the_record_is_written_again_after_a_short_hold(tmp_path, monkeypatch):
    """_append_line waits and tries again when the system refuses with PermissionError, as patient_replace does for a rename."""
    from aid import patient_replace
    waits, real, state = [], open, {"n": 0}
    monkeypatch.setattr(patient_replace, "sleep", waits.append)

    def opening(path, mode="r", *args, **kwargs):
        if str(path).endswith("x.jsonl") and state["n"] < 2:
            state["n"] += 1
            raise PermissionError(13, "held")
        return real(path, mode, *args, **kwargs)
    monkeypatch.setattr("builtins.open", opening)
    aid.messaging._append_line(tmp_path / "x.jsonl", "{}")
    monkeypatch.undo()
    assert (tmp_path / "x.jsonl").read_text() == "{}\n" and len(waits) == 2
