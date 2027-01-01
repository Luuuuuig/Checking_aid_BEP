"""Tests of a send that stopped half-way (the program ended after the e-mail left and before sent.jsonl was written): the point of it
has two choices of its own, "It is in Sent items" and "It is not there: send it", the Message-ID is kept before the message leaves,
and neither choice confirms anything or closes a case whose question is open."""
from datetime import datetime, timedelta
from email import message_from_bytes, policy
from email.message import EmailMessage

import pytest

import aid.messaging
from aid import pipeline
from aid.messaging import FileMailer, MailerError, unfinished_sends
from aid.pipeline import MAY_HAVE_LEFT, file_answer
from aid.review.app import decide
from aid.review.close import close_case
from aid.review.i18n import STRINGS
from aid.tests.conftest import deps
from aid.tests.test_pipeline import NOW, Flaky, following, mailing, run, saved_result
from aid.tests.test_robust_messages import Killed, decided_to_ask, die, files, lines


def half_way(tmp_path, madeup_out, monkeypatch):
    """MU12 asked about on the page, the program ended after the hand-over, and the next close: (case, deps, outbox, the point)."""
    out = tmp_path / "outbox"
    page = mailing(deps(tmp_path, madeup_out), out)
    c = decided_to_ask(page.model_copy(update={"mailer": None}), madeup_out)
    monkeypatch.setattr(aid.messaging, "record_sent", die)
    with pytest.raises(Killed):
        close_case(c, page)
    monkeypatch.undo()
    result = close_case(c, page)
    assert result.status == "review" and len(files(out)) == 1
    return c, page, out, point(c)


def point(c):
    """The open review item of a message that may have left."""
    return next(item for item in saved_result(c).review_items if item.reason == MAY_HAVE_LEFT and not item.settled)


def sent_id(out) -> str:
    """The part before the "@" of the Message-ID of the one e-mail in the outbox."""
    mail = message_from_bytes(files(out)[0].read_bytes(), policy=policy.default)
    return str(mail["Message-ID"]).strip("<>").partition("@")[0]


def answer(tmp_path, out, d):
    reply = EmailMessage()
    reply["From"], reply["Subject"] = "s12@example.com", "Re: your order confirmation"
    reply["In-Reply-To"] = f"<{sent_id(out)}@example.com>"
    reply.set_content("The price is right.")
    (tmp_path / "reply.eml").write_bytes(bytes(reply))
    return file_answer(d.settings.cases_root, tmp_path / "reply.eml", NOW + timedelta(hours=1), "nl", ["aid@example.com"])


def test_the_message_and_its_id_are_kept_before_the_message_leaves(tmp_path, madeup_out, monkeypatch):
    c, _, out, item = half_way(tmp_path, madeup_out, monkeypatch)
    announced = lines(c.root / "messages" / "sending.jsonl")[0]
    assert announced["state"] == "sending" and announced["message_id"] == sent_id(out)
    assert announced["message"]["template"] == announced["template"] and announced["extra"]["item_ids"] == ["RI1"]
    assert item.announced == announced["id"]


def test_an_answer_is_filed_to_the_case_before_the_buyer_has_chosen(tmp_path, madeup_out, monkeypatch):
    c, page, out, _ = half_way(tmp_path, madeup_out, monkeypatch)
    assert answer(tmp_path, out, page) == c.case_id and files(c.root / "messages" / "replies")


@pytest.mark.parametrize("decision", ["confirm", "keep", "ask", "unresolved"])
def test_the_point_takes_only_its_own_two_choices(tmp_path, madeup_out, monkeypatch, decision):
    c, _, _, item = half_way(tmp_path, madeup_out, monkeypatch)
    with pytest.raises(ValueError):
        decide(c, item.item_id, decision)


@pytest.mark.parametrize("decision", ["sent", "resend"])
def test_no_other_point_takes_one_of_the_two_choices(tmp_path, madeup_out, monkeypatch, decision):
    c, _, _, _ = half_way(tmp_path, madeup_out, monkeypatch)
    with pytest.raises(ValueError):
        decide(c, "RI1", decision)


def test_it_is_in_sent_items_records_the_message_and_the_case_waits_for_the_answer(tmp_path, madeup_out, monkeypatch):
    c, page, out, item = half_way(tmp_path, madeup_out, monkeypatch)
    announced, message_id = lines(c.root / "messages" / "sending.jsonl")[0], sent_id(out)
    decide(c, item.item_id, "sent")
    result = close_case(c, page)
    assert result.status == "waiting" and len(files(out)) == 1
    record = lines(c.root / "messages" / "sent.jsonl")[0]
    assert record["announced"] == announced["id"] and record["message_id"] == message_id and record["sent_at"] == announced["at"]
    assert record["template"] == announced["template"] and record["item_ids"] == ["RI1"] and record["to"] == announced["message"]["to"]
    assert aid.messaging.kept_text(c, message_id) == (announced["message"]["subject"], announced["message"]["body"])
    kept = [message for message in result.messages if message.get("message_id") == message_id]
    assert [message["status"] for message in kept] == ["sent"] and kept[0]["finding_ids"]
    assert next(found for found in result.review_items if found.item_id == item.item_id).settled
    assert [entry.op.kind for entry in result.write_entries if entry.op.kind == "set_status"] == []


def test_the_question_of_a_recorded_message_keeps_a_case_open_whose_points_are_all_kept(tmp_path, madeup_out, monkeypatch):
    c, page, out, item = half_way(tmp_path, madeup_out, monkeypatch)
    decide(c, "RI1", "keep")
    decide(c, item.item_id, "sent")
    result = close_case(c, page)
    assert result.status == "waiting" and result.write_entries == []


def test_an_answer_filed_before_the_choice_counts_once_the_message_is_recorded(tmp_path, madeup_out, monkeypatch):
    c, page, out, item = half_way(tmp_path, madeup_out, monkeypatch)
    answer(tmp_path, out, page)
    decide(c, "RI1", "keep")
    decide(c, item.item_id, "sent")
    for found in saved_result(c).review_items:
        if found.item_id not in ("RI1", item.item_id):
            decide(c, found.item_id, "keep")
    assert close_case(c, page).status == "closed" and len(files(out)) == 1


def test_it_is_not_there_sends_it_once(tmp_path, madeup_out, monkeypatch):
    c, page, out, item = half_way(tmp_path, madeup_out, monkeypatch)
    announced = lines(c.root / "messages" / "sending.jsonl")[0]
    decide(c, item.item_id, "resend")
    result = close_case(c, page)
    assert result.status == "waiting" and len(files(out)) == 2 and unfinished_sends(c) == []
    record = lines(c.root / "messages" / "sent.jsonl")[0]
    assert record["subject"] == announced["message"]["subject"] and record["item_ids"] == ["RI1"]
    assert record["message_id"] != announced["message_id"]
    with pytest.raises(ValueError):                             # the case waits: nothing more to close or to send
        close_case(c, page)
    assert len(files(out)) == 2


def test_a_resend_that_fails_leaves_the_point_open_for_the_next_close(tmp_path, madeup_out, monkeypatch):
    c, page, out, item = half_way(tmp_path, madeup_out, monkeypatch)
    decide(c, item.item_id, "resend")

    def refused(self, msg):
        raise MailerError("refused", "refused")
    monkeypatch.setattr(FileMailer, "send", refused)
    result = close_case(c, page)
    assert result.status == "review" and not point(c).settled and result.messages[-1]["status"] == "not sent (MailerError)"
    monkeypatch.undo()
    assert close_case(c, page).status == "waiting" and len(files(out)) == 2


def test_a_resend_that_stops_half_way_is_asked_about_again(tmp_path, madeup_out, monkeypatch):
    c, page, out, item = half_way(tmp_path, madeup_out, monkeypatch)
    decide(c, item.item_id, "resend")
    monkeypatch.setattr(aid.messaging, "record_sent", die)
    with pytest.raises(Killed):
        close_case(c, page)
    monkeypatch.undo()
    result = close_case(c, page)
    assert len(files(out)) == 2 and result.status == "review"
    open_points = [found for found in result.review_items if found.reason == MAY_HAVE_LEFT and not found.settled]
    assert len(open_points) == 1 and open_points[0].announced != item.announced


def test_asking_again_while_the_choice_is_open_sends_nothing(tmp_path, madeup_out, monkeypatch):
    c, page, out, item = half_way(tmp_path, madeup_out, monkeypatch)
    decide(c, "RI1", "ask")
    result = close_case(c, page)
    assert result.status == "review" and len(files(out)) == 1
    assert [found.item_id for found in result.review_items if found.reason == MAY_HAVE_LEFT] == [item.item_id]


def test_a_keep_on_an_older_point_is_never_read_as_sent(tmp_path, madeup_out, monkeypatch):
    """A point from before has no link to an announcement: it takes today's choices, and keeping it records nothing."""
    c, page, out, item = half_way(tmp_path, madeup_out, monkeypatch)
    result = saved_result(c)
    c.write_step(8, "result", result.model_copy(update={"review_items": [
        found.model_copy(update={"announced": None}) for found in result.review_items]}))
    decide(c, item.item_id, "keep")
    close_case(c, page)
    assert not (c.root / "messages" / "sent.jsonl").exists() and len(files(out)) == 1


def test_the_run_and_the_pass_give_the_point_the_same_choices(tmp_path, madeup_out, monkeypatch):
    mailer = Flaky(tmp_path / "outbox", failures=0)
    d = following(deps(tmp_path, madeup_out), mailer)
    c, _ = run(d, madeup_out, "MU17", "250117")
    monkeypatch.setattr(aid.messaging, "record_sent", die)
    with pytest.raises(Killed):
        pipeline.follow_up(d.settings.cases_root, d, datetime(2026, 11, 13, 21, 1))      # the reminder
    monkeypatch.undo()
    assert pipeline.report_doubtful_sends(d.settings.cases_root, datetime(2026, 11, 13, 21, 30), "nl") == [c.case_id]
    item = point(c)
    assert item.announced
    decide(c, item.item_id, "sent")
    result = close_case(c, d)
    assert result.status == "waiting"
    pipeline.follow_up(d.settings.cases_root, d, datetime(2026, 11, 13, 22, 0))
    assert len(files(tmp_path / "outbox")) == 2                  # the reminder counts as sent: no second one


def test_a_stop_in_the_first_run_gives_the_choices_too(tmp_path, madeup_out, monkeypatch):
    mailer = Flaky(tmp_path / "outbox", failures=0)
    d = following(deps(tmp_path, madeup_out), mailer)
    monkeypatch.setattr(aid.messaging, "record_sent", die)
    with pytest.raises(Killed):
        run(d, madeup_out, "MU17", "250117")
    monkeypatch.undo()
    case_id = next(p.name for p in d.settings.cases_root.iterdir() if p.name.startswith("250117"))
    from aid.case import load_case
    c = load_case(d.settings.cases_root, case_id)
    pipeline.run_case(c, d)
    item = point(c)
    assert item.announced
    for found in saved_result(c).review_items:
        decide(c, found.item_id, "sent" if found.item_id == item.item_id else "keep")
    result = close_case(c, d)
    assert result.status == "waiting" and len(files(tmp_path / "outbox")) == 1


def test_the_page_offers_the_two_choices_and_says_what_each_does(tmp_path, madeup_out, monkeypatch):
    from aid.review.page import _decision_choices, doubtful_points
    c, _, _, item = half_way(tmp_path, madeup_out, monkeypatch)
    doubts = doubtful_points(c)
    assert list(doubts) == [item.item_id]
    for language in ("nl", "en"):
        said = doubts[item.item_id][language]
        assert set(said) == {"sent", "resend"} and "@s12.example.com" in said["resend"]
    row = type("Row", (), {"item_id": item.item_id, "field": "", "reason": MAY_HAVE_LEFT})()
    choices = _decision_choices(row, "confirmation", STRINGS["nl"], False, frozenset(), doubtful=True)
    assert choices == [("Het staat bij Verzonden", "sent"), ("Het staat er niet: verstuur het", "resend")]
    english = _decision_choices(row, "confirmation", STRINGS["en"], False, frozenset(), doubtful=True)
    assert [label for label, _ in english] == ["It is in Sent items", "It is not there: send it"]


def test_the_case_file_says_what_the_buyer_chose(tmp_path, madeup_out, monkeypatch):
    from aid.review.dossier import dossier
    from aid.tests.test_dossier import text_of
    c, page, _, item = half_way(tmp_path, madeup_out, monkeypatch)
    decide(c, item.item_id, "sent")
    close_case(c, page)
    said = text_of(dossier(page.settings.cases_root, c.case_id, page.settings, "nl"))
    assert "Het bericht dat mogelijk is verzonden: op " in said and "zei u dat het bericht bij Verzonden staat" in said


def test_a_request_to_the_approver_is_waited_for_by_nobody(tmp_path, madeup_out, monkeypatch):
    from aid.review.page import doubtful_points
    c, _, _, item = half_way(tmp_path, madeup_out, monkeypatch)
    path = c.root / "messages" / "sending.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace('"template": "point_other"', '"template": "reapproval"'), encoding="utf-8")
    said = doubtful_points(c)[item.item_id]
    assert said["nl"]["sent"] == STRINGS["nl"]["effect_doubt_sent_approval"].format(
        to="sales@s12.example.com", subject="PO 250112: 1 vraag over uw orderbevestiging")
    assert "antwoord" not in said["nl"]["sent"] and "reply" not in said["en"]["sent"]
    assert said["nl"]["resend"] == STRINGS["nl"]["effect_doubt_resend"].format(
        to="sales@s12.example.com", subject="PO 250112: 1 vraag over uw orderbevestiging")


def test_a_case_whose_only_open_point_is_a_request_found_in_sent_items_closes(tmp_path, madeup_out, monkeypatch):
    c, page, out, item = half_way(tmp_path, madeup_out, monkeypatch)
    path = c.root / "messages" / "sending.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace('"template": "point_other"', '"template": "reapproval"'), encoding="utf-8")
    for found in saved_result(c).review_items:
        decide(c, found.item_id, "sent" if found.item_id == item.item_id else "keep")
    assert close_case(c, page).status == "closed" and len(files(out)) == 1
