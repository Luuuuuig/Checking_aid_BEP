"""Tests of one question for one thing about one line: when the run already asked about the unit of a line and the answer is not in,
"Vragen" on the price or the quantity of that line sends no second message; the choice is kept, the case waits for the answer, and the
question stands once more only in a message that goes out for another point anyway."""
from aid.comparison import Flag
from aid.messaging import kept_text
from aid.review.app import decide
from aid.review.close import ask_now, close_case, outgoing_messages, standing_decisions
from aid.review.i18n import STRINGS
from aid.review.page import close_text
from aid.schema import DocValue
from aid.tests.conftest import deps
from aid.tests.test_pipeline import mailing, run, saved_result
from aid.tests.test_robust_messages import files, lines


def asked_by_the_run(tmp_path, madeup_out, **changes):
    """MU12 run with plain messages: the run asks about the unit of line 1, and the price and the quantity stay the buyer's points."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox", plain_messages=True, **changes)
    case, result = run(d, madeup_out, "MU12", "250112")
    assert [item.field for item in result.review_items] == ["price", "quantity"] and len(files(tmp_path / "outbox")) == 1
    return case, d


def test_vragen_about_what_the_run_asked_sends_no_second_message(tmp_path, madeup_out):
    case, d = asked_by_the_run(tmp_path, madeup_out)
    decide(case, "RI1", "ask")
    decide(case, "RI2", "ask")
    assert outgoing_messages(case, d) == []
    asking = ask_now(case, d)
    assert asking.covered == {"RI1", "RI2"} and set(asking.out) == {"RI1", "RI2"}
    result = close_case(case, d)
    assert result.status == "waiting" and len(files(tmp_path / "outbox")) == 1
    assert {item: kept["decision"] for item, kept in standing_decisions(case, 3).items()} == {"RI1": "ask", "RI2": "ask"}
    record = case.read_step("close")["records"][-1]
    assert record["messages"] == [] and record["already_asked"] == ["RI1", "RI2"]
    assert {item: kept["decision"] for item, kept in record["carried_out"].items()} == {"RI1": "ask", "RI2": "ask"}


def test_the_point_says_the_assistant_asked_already(tmp_path, madeup_out):
    from aid.review import done_notes, effects
    from aid.review.facts_data import load_data
    case, d = asked_by_the_run(tmp_path, madeup_out)
    asking = ask_now(case, d)
    data = load_data(case)
    for language in ("nl", "en"):
        situation = done_notes.situation_of(data, "RI1", asking.out["RI1"])._replace(covered=True)
        said = effects.sentences(data, "RI1", STRINGS[language], language, None, False, {}, situation)["ask"]
        assert said == STRINGS[language]["effect_covered"].format(day=asking.out["RI1"])


def with_a_delivery_point(case):
    """A third point on line 1, a later delivery date, which the run did not ask about."""
    result = saved_result(case)
    later = Flag(flag_id="F9", field="delivery_date", po_line_ids=["1"], doc_line_ids=["1"], po_value=DocValue(value="2026-11-16", text="16-11-2026"),
                 doc_value=DocValue(value="2026-11-30", text="30-11-2026"), detail="different")
    point = result.review_items[0].model_copy(update={"item_id": "RI3", "finding_id": "F9", "field": "delivery_date", "reason": "later"})
    findings = result.findings.model_copy(update={"flags": [*result.findings.flags, later]})
    case.write_step(8, "result", result.model_copy(update={"findings": findings, "review_items": [*result.review_items, point]}))


def test_with_another_point_asked_the_open_question_stands_in_that_message_once(tmp_path, madeup_out):
    case, d = asked_by_the_run(tmp_path, madeup_out)
    with_a_delivery_point(case)
    for item_id in ("RI1", "RI2", "RI3"):
        decide(case, item_id, "ask")
    [preview] = outgoing_messages(case, d)
    assert preview.item_ids == ["RI3", "RI1", "RI2"]
    result = close_case(case, d)
    mails = files(tmp_path / "outbox")
    assert result.status == "waiting" and len(mails) == 2 and "already_asked" not in case.read_step("close")["records"][-1]
    body = lines(case.root / "messages" / "sent.jsonl")[-1]
    assert body["item_ids"] == ["RI3", "RI1", "RI2"]
    text = kept_text(case, body["message_id"])[1]
    assert text.count("Welke eenheid klopt") == 1 and "30-11-2026" in text


def test_the_close_says_that_nothing_new_was_sent(tmp_path, madeup_out):
    case, d = asked_by_the_run(tmp_path, madeup_out)
    decide(case, "RI1", "ask")
    decide(case, "RI2", "ask")
    text, open_ = close_text(case, d, "nl")
    assert not open_ and STRINGS["nl"]["close_already_asked"] in text
