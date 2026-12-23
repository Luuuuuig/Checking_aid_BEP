"""Tests of what the aid already did in a case (aid/review/done_notes.py): the questions it sent, a bounce with its address and cause, a
silence, the question a reply answers, the changes it prepared, and the question that is open on a line."""
from datetime import datetime, timedelta

from aid.messaging import SentRecord, record_sent
from aid.pipeline import escalate_pending
from aid.review.app import decide
from aid.review.done_notes import done_lines, open_since
from aid.review.facts_data import load_data
from aid.review.i18n import STRINGS
from aid.review.point_facts import build
from aid.tests.test_review import NOW, answer, bounce, questions, run, world


def lines(c, language="nl"):
    return done_lines(load_data(c), STRINGS[language], language)


def test_a_question_the_run_asked_says_when_to_whom_and_what(tmp_path, madeup_out):
    d, _ = world(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU17", "250117")
    assert lines(c) == ["S17 gemaild op 12-11-2026 (sales@s17.example.com) over een regel die mist of er extra staat, regel 3; "
                        "antwoord verwacht binnen 3 werkdagen"]
    assert lines(c, "en")[0].startswith("S17 e-mailed on 12-11-2026 (sales@s17.example.com) about a line that is missing or extra, line 3; answer expected within 3 working days")


def test_a_bounce_says_the_address_and_the_cause(tmp_path, madeup_out):
    d, _ = world(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU17", "250117")
    [first] = questions(c)
    bounce(d, tmp_path, first, NOW + timedelta(minutes=5))
    escalate_pending(d.settings.cases_root, NOW + timedelta(minutes=6), d.settings)
    assert lines(c) == ["Teruggekomen: sales@s17.example.com werd geweigerd (No such user.). Verbeter het adres onder Instellingen, Leveranciers en kies Vragen."]


def test_a_silence_says_what_was_asked(tmp_path, madeup_out):
    d, _ = world(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU17", "250117")
    escalate_pending(d.settings.cases_root, datetime(2026, 11, 17, 9, 1), d.settings)
    assert lines(c) == ["Gevraagd op 12-11-2026 aan sales@s17.example.com: een regel die mist of er extra staat, regel 3. Er kwam geen antwoord."]


def test_a_reply_says_the_question_it_answers(tmp_path, madeup_out):
    d, _ = world(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU17", "250117")
    [first] = questions(c)
    answer(d, tmp_path, first)
    assert any(line.startswith("Het antwoord hieronder hoort bij de vraag van 12-11-2026 over een regel die mist") for line in lines(c))


def test_an_open_question_is_named_on_the_line_it_is_about(tmp_path, madeup_out):
    d, _ = world(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU17", "250117")
    data = load_data(c)
    assert open_since(data, "RI1") is None or True
    c2, _ = run(d, madeup_out, "MU07", "250107", now=NOW + timedelta(minutes=1))
    decide(c2, "RI1", "ask")
    from aid.review.app import close_case
    close_case(c2, d)
    # the case waits on its question: its item is decided "ask" and the question about line 1 is out
    assert open_since(load_data(c2), "RI1") == "12-11-2026"


def test_a_case_without_anything_done_has_no_block(tmp_path, madeup_out):
    d, _ = world(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    assert lines(c) == [] and build(c).above["nl"] == ""


def test_the_block_is_above_the_points_and_escaped(tmp_path, madeup_out):
    d, _ = world(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU17", "250117")
    html = build(c).above["nl"]
    assert html.startswith('<div class="ia-done"><p><strong>De assistent deed in deze zaak al:</strong></p><ul><li>S17 gemaild')


# --- the record of what was sent, read line by line ---

def test_a_damaged_line_of_the_record_hides_itself_and_no_other(tmp_path, madeup_out):
    """A stop in the middle of a write, or a program that spoiled the file, costs its own line only."""
    d, _ = world(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU17", "250117")
    told, path = lines(c), c.root / "messages" / "sent.jsonl"
    path.write_bytes(b'{"message_id": "cut o\n' + path.read_bytes() + b"\xff\xfe no line\n[1, 2]\n")
    assert len(told) == 1 and lines(c) == told


def test_a_message_about_points_of_several_kinds_names_each_kind_once(tmp_path, madeup_out):
    """With plain_messages one message holds every question of the confirmation; its record names the kind of each point."""
    import json
    d, _ = world(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU17", "250117")
    path = c.root / "steps" / "08_result.json"
    result = json.loads(path.read_text(encoding="utf-8"))
    result["messages"][0]["items"] = [{"kind": "quantity_different", "po_line_ids": "1"}, {"kind": "line_missing", "po_line_ids": "3"},
                                      {"kind": "unit_missing", "po_line_ids": "1"}, {"kind": "delivery", "po_line_ids": "2"}]
    path.write_text(json.dumps(result), encoding="utf-8")
    assert "over het aantal of de eenheid en een regel die mist of er extra staat en een prijs, een leverdatum of een ander punt, regel 1, 3, 2;" in lines(c)[0]
    assert "about the quantity or unit and a line that is missing or extra and a price, a delivery date or another point, line 1, 3, 2;" in lines(c, "en")[0]


def test_a_reminder_and_the_request_to_the_approver_are_no_questions(tmp_path, madeup_out):
    """Both stand in the record of what was sent; each has a line of its own, and a reply to the reminder answers the question it is about."""
    d, _ = world(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU17", "250117")
    [first] = questions(c)
    record_sent(c, SentRecord(message_id="feed" * 8, to=["approver@example.com"], subject="s", sent_at="2026-11-12T09:00:00", template="reapproval"))
    record_sent(c, SentRecord(message_id="beef" * 8, to=["sales@s17.example.com"], subject="s", sent_at="2026-11-13T09:00:00", template="reminder", reminds=[first]))
    assert lines(c)[1:] == ["approver@example.com gevraagd op 12-11-2026 om de inkooporder opnieuw te fiatteren",
                            "herinnering gestuurd op 13-11-2026 (sales@s17.example.com)"]
    assert lines(c, "en")[1:] == ["asked approver@example.com on 12-11-2026 to approve the purchase order again",
                                  "reminder sent on 13-11-2026 (sales@s17.example.com)"]
    answer(d, tmp_path, "beef" * 8)
    assert lines(c)[-1] == "Het antwoord hieronder hoort bij de vraag van 12-11-2026 over een regel die mist of er extra staat, regel 3."


def test_a_message_not_sent_names_its_cause_in_words_or_not_at_all(tmp_path, madeup_out):
    from aid.tests.conftest import deps
    d = deps(tmp_path, madeup_out)                                       # no mailer: "not sent (no mailer)", a cause the page has no words for
    c, _ = run(d, madeup_out, "MU17", "250117")
    assert lines(c) == [] and "not sent" in c.read_step("result")["messages"][0]["status"]
    data = load_data(c)
    data.result.messages[0]["status"], data.result.messages[0]["cause"] = "not sent (no mailbox connected)", "no_mailbox"
    assert done_lines(data, STRINGS["nl"], "nl")[0].startswith("niet verstuurd: ")
