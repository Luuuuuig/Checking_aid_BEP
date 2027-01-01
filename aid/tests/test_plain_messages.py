"""Tests of the questions to a supplier that a person can read: the fourth template for a price, a delivery date or a point that could
not be compared, the text of the message kept beside its record, the one e-mail of a confirmation, and the language of the supplier."""
import json
from pathlib import Path

from aid.messaging import QUESTIONS, SENT_FILE, render_question
from aid.routing import MessageSpec
from aid.tests.test_messaging import ctx
from aid.review.app import close_case, decide
from aid.settings import load_settings
from aid.tests.conftest import SETTINGS, deps
from aid.tests.test_review import NOW, SUPPLIER, mailing, read_eml, run
from aid.tests.test_messaging import case_stub


# --- the settings ---

def test_every_message_is_readable_also_with_a_settings_file_that_says_false(tmp_path):
    """The settings files of before 2027 hold plain_messages false, as the example did: it no longer counts. Only tables_in_messages, which no
    page sets, gives the form of before, for the record of the made-up batch."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert defaults.plain_messages is True and defaults.tables_in_messages is False and defaults.supplier_languages == {} == defaults.message_texts
    dump = defaults.model_dump(mode="json")
    assert dump["plain_messages"] is True and not {"tables_in_messages", "message_texts", "supplier_languages"} & set(dump)
    held = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    for more, plain in (({"plain_messages": False}, True), ({"plain_messages": False, "tables_in_messages": True}, False), ({"tables_in_messages": True}, False)):
        path = tmp_path / "settings.json"
        path.write_text(json.dumps({key: value for key, value in held.items() if key not in ("plain_messages", "tables_in_messages", "message_texts")} | more),
                        encoding="utf-8")
        assert load_settings(path).plain_messages is plain, more
    on = SETTINGS.model_copy(update={"supplier_languages": {"S07": "de"}}).model_dump(mode="json")
    assert on["supplier_languages"] == {"S07": "de"}


# --- the fourth template ---

def test_the_fourth_template_is_a_question_and_reads_the_points_as_sentences():
    assert "point_other" in QUESTIONS
    items = [{"po_line_ids": "1", "doc_line_ids": "1", "field": "price", "po_value": "12.50", "doc_value": "14.00", "line_id": "1",
              "item_code": "KM-0701", "description": "Klephuis DN25"}]
    message = render_question("point_other", items, "250107", case_stub("250107"), SETTINGS, "sales@s07.example.com")
    assert message.template == "point_other" and message.subject == "Vraag over orderbevestiging PO 250107"
    assert "1. Regel 1, KM-0701 (Klephuis DN25): onze prijs is 12,50, uw bevestiging noemt 14,00." in message.body
    assert "|" not in message.body and "Incoterm" not in message.body and message.cc == [SETTINGS.buyer_email]


def test_asking_about_a_price_sends_a_plain_question_about_the_price(tmp_path, madeup_out):
    out = tmp_path / "outbox"
    d = mailing(deps(tmp_path, madeup_out), out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    decide(c, "RI1", "ask")
    result = close_case(c, d)
    [eml] = out.glob("*.eml")
    mail = read_eml(eml)
    assert mail["X-Aid-Template"] == "point_other" and mail["Subject"] == "Vraag over orderbevestiging PO 250107"
    text = mail.get_content()
    assert "Regel 1, KM-0701 (Klephuis DN25): onze prijs is EUR 12,50 per st, uw bevestiging noemt EUR 14,00 per st." in text
    assert "Incoterm" not in text and "|" not in text and "-+-" not in text
    assert [m["template"] for m in result.messages] == ["point_other"] and result.status == "waiting"
    assert json.loads((c.root / "messages" / SENT_FILE).read_text(encoding="utf-8").splitlines()[0])["template"] == "point_other"


# --- what will leave, what was sent ---

def mailed(tmp_path, madeup_out):
    out = tmp_path / "outbox"
    return mailing(deps(tmp_path, madeup_out), out), out


def test_the_preview_is_the_message_the_close_sends(tmp_path, madeup_out):
    from aid.review.close import outgoing_messages
    d, out = mailed(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    assert outgoing_messages(c, d) == []                         # nothing chosen: nothing leaves
    decide(c, "RI1", "ask")
    [shown] = outgoing_messages(c, d)
    assert shown.item_ids == ["RI1"] and shown.message.to == [SUPPLIER] and shown.supplier == "S07"
    close_case(c, d)
    mail = read_eml(next(out.glob("*.eml")))
    assert (shown.message.subject, shown.message.body.strip()) == (mail["Subject"], mail.get_content().strip())
    assert outgoing_messages(c, d) == []                         # the question is out: no second message for the same choice


def test_several_points_of_a_case_that_go_in_one_message_are_previewed_once(tmp_path, madeup_out):
    from aid.review.close import outgoing_messages
    d, out = mailed(tmp_path, madeup_out)
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"supplier_emails": {"S19": "sales@s19.example.com"}})})
    c, _ = run(d, madeup_out, "MU19", "250119")
    for item in ("RI1", "RI2", "RI3", "RI4"):
        decide(c, item, "ask")
    [shown] = outgoing_messages(c, d)
    assert shown.item_ids == ["RI1", "RI2", "RI3", "RI4"] and shown.message.body.count("\n1. ") == 1 and "\n2. " not in shown.message.body


def test_a_point_that_nothing_can_be_said_about_is_not_asked(tmp_path, madeup_out):
    from aid.review.close import outgoing_messages
    d, out = mailed(tmp_path, madeup_out)
    c, r = run(d, madeup_out, "MU09", "250109")
    saved = c.read_step("result")
    assert outgoing_messages(c, d) == [] and saved["review_items"][0]["reason"] == "price above threshold"


def test_the_text_that_was_sent_is_kept_beside_the_record(tmp_path, madeup_out):
    from aid.messaging import kept_text
    d, out = mailed(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    decide(c, "RI1", "ask")
    close_case(c, d)
    [line] = [json.loads(line) for line in (c.root / "messages" / SENT_FILE).read_text(encoding="utf-8").splitlines()]
    path = c.root / "messages" / "text" / f"{line['message_id']}.txt"
    mail = read_eml(next(out.glob("*.eml")))
    assert path.read_text(encoding="utf-8").startswith(f"{mail['Subject']}\n\n") and kept_text(c, line["message_id"])[0] == mail["Subject"]
    assert kept_text(c, "no-such-message") is None


def test_a_failure_to_keep_the_text_stops_nothing(tmp_path, madeup_out):
    d, out = mailed(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    (c.root / "messages").mkdir(exist_ok=True)
    (c.root / "messages" / "text").write_text("a file where the folder should be", encoding="utf-8")
    decide(c, "RI1", "ask")
    result = close_case(c, d)
    assert result.status == "waiting" and len(list(out.glob("*.eml"))) == 1


def test_a_reply_shows_the_question_it_answers(tmp_path, madeup_out):
    from aid.review.replies import replies_of
    from aid.tests.test_review import answer, sent_lines
    d, out = mailed(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    decide(c, "RI1", "ask")
    close_case(c, d)
    [line] = sent_lines(c)
    assert answer(d, tmp_path, line["message_id"]) == c.case_id
    [reply] = replies_of(c)
    assert "onze prijs is EUR 12,50 per st" in reply.question and reply.question_at is not None


# --- the digest ---

def digest_lines(language: str, items) -> list[str]:
    from aid.notify import build_digest
    from aid.tests.test_notify import DAY, PRICE, block, case_result
    from aid.comparison import Findings
    review = case_result("250107_20261118T091000", "review", supplier="S07").model_copy(update={
        "findings": Findings(version=1, flags=[PRICE], matches=[], uncompared=[]), "review_items": items})
    digest = build_digest([review], [], SETTINGS.model_copy(update={"language": language}), DAY)
    return block(digest.text, "Wacht op u" if language == "nl" else "Waiting for you")[2:]


def values_item(item_id, reason, field, po, doc):
    from aid.pipeline import ReviewItem
    from aid.schema import DocValue
    return ReviewItem(item_id=item_id, finding_id="F1", reason=reason, field=field, po_value=None if po is None else DocValue(value=po),
                      doc_value=None if doc is None else DocValue(value=doc))


def test_the_digest_shows_the_values_of_a_waiting_point_behind_its_reason():
    assert digest_lines("nl", [values_item("RI1", "price above threshold", "price", "12.50", "14.00")]) == [
        "    - Prijsverschil boven de drempel (prijs, regel 1): 12,50 → 14,00"]
    assert digest_lines("en", [values_item("RI1", "price above threshold", "price", "12.50", "14.00")]) == [
        "    - Price difference above the threshold (price, line 1): 12.50 → 14.00"]


def test_the_digest_writes_a_date_as_the_page_does_and_calls_it_the_delivery_date():
    [line] = digest_lines("nl", [values_item("RI1", "price above threshold", "delivery_date", "2026-11-16", "2026-W48")])
    assert line.endswith("(leverdatum, regel 1): 16-11-2026 → week 48 (2026): 23-11-2026 t/m 27-11-2026") and "levertijd" not in line
    [line] = digest_lines("en", [values_item("RI1", "price above threshold", "delivery_date", "2026-11-16", "2026-11-30/2026-12-04")])
    assert line.endswith("16-11-2026 → 30-11-2026 to 04-12-2026") and "delivery date, line 1" in line


def test_a_point_with_one_value_or_none_shows_what_there_is():
    assert digest_lines("nl", [values_item("RI1", "price above threshold", "price", "12.50", None)])[0].endswith("(prijs, regel 1): 12,50 → niet op het document")
    assert digest_lines("nl", [values_item("RI1", "price above threshold", "price", None, None)])[0].endswith("(prijs, regel 1)")


# --- the switch plain_messages ---

import pytest

from aid.madeup.generate import generate
from aid.messaging import FileMailer, sent_questions
from aid.pipeline import run_case
from aid.sources.upload import open_upload_case

SPECS = Path(__file__).parent / "fixtures" / "messages_specs"


@pytest.fixture(scope="module")
def mine(tmp_path_factory):
    """The made-up cases MU21 to MU23 of this round (German confirmation with three kinds of difference; carriage line; German with
    carriage line and a quantity difference), generated once."""
    out = tmp_path_factory.mktemp("mine")
    generate(SPECS, out)
    return out


def run_mine(tmp_path, mine, case: str, **settings):
    """MU2x run through the pipeline with the file mailer into tmp_path/outbox; returns (case, result, the mails read)."""
    number = "2501" + case[2:]
    base = deps(tmp_path, mine)
    emails = {f"S{case[2:]}": f"sales@s{case[2:]}.example.com"}
    update = {"supplier_emails": emails, "buyer_name": "Pieter Jansen"} | settings
    d = base.model_copy(update={"settings": base.settings.model_copy(update=update),
                                "mailer": FileMailer(tmp_path / "outbox", sender="aid@example.com", clock=lambda: NOW)})
    c = open_upload_case(d.settings.cases_root, [mine / f"{case}_conf.pdf"], number, "confirmation", NOW)
    result = run_case(c, d)
    mails = sorted((read_eml(p) for p in (tmp_path / "outbox").glob("*.eml")), key=lambda mail: mail["X-Aid-Template"])
    return c, result, mails


def test_in_the_form_of_before_three_kinds_of_difference_give_three_mails(tmp_path, mine):
    c, result, mails = run_mine(tmp_path, mine, "MU21", plain_messages=False)
    assert [m["X-Aid-Template"] for m in mails] == ["line_missing_extra", "missing_info", "quantity_unit"]
    assert all(m["Subject"] == "Vraag over orderbevestiging PO 250121" for m in mails) and "|" in mails[0].get_content()


def test_with_the_switch_one_confirmation_gets_one_mail_with_a_sentence_for_each_point(tmp_path, mine):
    c, result, mails = run_mine(tmp_path, mine, "MU21", plain_messages=True)
    [mail] = mails
    text = mail.get_content()
    assert mail["Subject"] == "Vraag over orderbevestiging PO 250121 (3 vragen)" and mail["X-Aid-Case"] == c.case_id
    assert "|" not in text and "pc" not in text.replace("pc.", "") and "None" not in text
    numbered = [line for line in text.splitlines() if line[:2] in ("1.", "2.", "3.")]
    assert len(numbered) == 3
    assert any("wij bestelden 10 st, uw bevestiging noemt 12 Stk" in line for line in numbered)
    assert any("deze regel staat niet op uw bevestiging" in line for line in numbered)
    assert any("Leveringsvoorwaarde (Incoterm): uw bevestiging noemt er geen; onze order zegt DAP Rotterdam" in line for line in numbered)
    assert [m["template"] for m in result.messages] == ["quantity_unit"] or len(result.messages) == 1
    assert len(sent_questions(c.root / "messages")) == 1 and result.status == "waiting"


def test_the_language_of_the_supplier_is_used_for_its_questions(tmp_path, mine):
    c, result, [mail] = run_mine(tmp_path, mine, "MU21", plain_messages=True, supplier_languages={"S21": "de"})
    text = mail.get_content()
    assert mail["Subject"] == "Frage zur Auftragsbestätigung PO 250121 (3 Fragen)" and text.startswith("Sehr geehrte Damen und Herren,")
    assert "Wir haben 10 st bestellt, Ihre Bestätigung nennt 12 Stk.\n   Welche Menge ist richtig?" in text
    assert text.rstrip().endswith("Mit freundlichen Grüßen\n\nEinkauf\nPieter Jansen")


def test_one_reply_to_the_one_mail_brings_the_case_back(tmp_path, mine):
    from aid.pipeline import file_answer
    d_settings = {"plain_messages": True}
    c, result, [mail] = run_mine(tmp_path, mine, "MU21", **d_settings)
    [question] = sent_questions(c.root / "messages")
    reply = tmp_path / "reply.eml"
    reply.write_text(f"From: sales@s21.example.com\nTo: aid@example.com\nSubject: AW: {mail['Subject']}\nIn-Reply-To: <{question.message_id}@example.com>\n\nAlles klar.\n",
                     encoding="utf-8")
    assert file_answer(tmp_path / "cases", reply, NOW) == c.case_id
    assert c.read_step("result")["status"] == "review"


def test_a_close_with_the_switch_sends_one_message_for_every_point_asked(tmp_path, madeup_out):
    d, out = mailed(tmp_path, madeup_out)
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"plain_messages": True, "supplier_emails": {"S12": "sales@s12.example.com"}})})
    c, _ = run(d.model_copy(update={"mailer": None}), madeup_out, "MU12", "250112")   # the run's own question did not go
    before = len(list(out.glob("*.eml")))
    decide(c, "RI1", "ask"); decide(c, "RI2", "ask")
    result = close_case(c, d)
    new = sorted(out.glob("*.eml"), key=lambda p: p.stat().st_mtime)[before:]
    assert len(new) == 1
    mail = read_eml(new[0])
    assert mail["Subject"].startswith("Vraag over orderbevestiging PO 250112") and "|" not in mail.get_content()
    assert result.status == "waiting"


def test_the_request_to_the_approver_of_a_run_names_the_article_and_the_effect(tmp_path, madeup_out):
    from aid.tests.test_pipeline import above_authorization, mailing as mailing_all
    out = tmp_path / "outbox"
    limited, limit = above_authorization(mailing_all(deps(tmp_path, madeup_out), out, plain_messages=True, buyer_name="A. Koper"))
    c = open_upload_case(limited.settings.cases_root, [madeup_out / "MU08_conf.pdf"], "250108", "confirmation", NOW)
    run_case(c, limited)
    [mail] = [m for m in map(read_eml, out.glob("*.eml")) if m["X-Aid-Template"] == "reapproval"]
    text = mail.get_content()
    assert mail["Subject"] == "PO 250108 (S08): wijziging ter fiattering"
    assert "prijs per st van EUR 12,50 naar EUR 12,70" in text and "meer." in text
    assert "De inkoopprijs van artikel KM-0801 wordt ook aangepast." in text and "onbekend" not in text and "A. Koper voert de wijziging" in text
    total = limited.store.versions("250108")[0].total
    assert str(limit) not in text and str(total) not in text


# --- the language of the supplier, in the style of the tables ---

GERMAN = SETTINGS.model_copy(update={"supplier_languages": {"S21": "de"}, "buyer_name": "A. Koper"})
ROWS = [{"po_line_ids": "1", "doc_line_ids": "1", "field": "quantity", "po_value": "10", "doc_value": "12", "line_id": "1", "item_code": "KM-2101",
         "description": "Klephuis DN25"}]


@pytest.mark.parametrize("template, intro", [
    ("quantity_unit", "Bei der Prüfung haben wir einen Unterschied bei der Menge oder der Einheit festgestellt:"),
    ("line_missing_extra", "Bei der Prüfung haben wir Positionen gefunden"),
    ("missing_info", "Bei der Prüfung haben wir festgestellt, dass uns eine Angabe fehlt")])
def test_the_tables_of_the_three_templates_are_in_german_for_a_german_supplier(template, intro):
    message = render_question(template, ROWS, "250121", case_stub("250121"), GERMAN.model_copy(update={"plain_messages": False}), "sales@s21.example.com", "de")
    assert message.subject == "Frage zur Auftragsbestätigung PO 250121" and message.body.startswith("Sehr geehrte Damen und Herren,\n\n")
    assert intro in message.body and "Position | Artikelcode | Bezeichnung | Unser Wert | Ihr Wert" in " ".join(message.body.split())
    assert "Bitte antworten Sie innerhalb von 3 Arbeitstagen auf diese E-Mail." in message.body
    assert message.body.rstrip().endswith("Mit freundlichen Grüßen\n\nEinkauf\nA. Koper")


def test_the_supplier_language_is_used_by_render_and_not_by_the_other_messages(tmp_path):
    from aid.messaging import render, render_reapproval, supplier_language
    spec = MessageSpec(template="quantity_unit", items=ROWS)
    assert render(spec, case_stub("250121"), ctx("250121", "S21"), GERMAN, "a@s21.example.com").subject == "Frage zur Auftragsbestätigung PO 250121"
    assert render(spec, case_stub("250121"), ctx("250121", "S22"), GERMAN, "a@s21.example.com").subject == "Vraag over orderbevestiging PO 250121"
    assert supplier_language(GERMAN, "S21") == "de" and supplier_language(GERMAN, "S22") == "nl" and supplier_language(GERMAN, None) == "nl"
    assert render_reapproval([], ctx("250121", "S21"), GERMAN).subject.startswith("Inkooporder PO 250121")


def test_the_reminder_is_in_the_language_of_the_supplier():
    from aid.messaging import SentRecord, render_reminder

    class Result:
        supplier = "S21"
        messages: list = []
    question = SentRecord(message_id="m1", to=["a@s21.example.com"], subject="Frage zur Auftragsbestätigung PO 250121", sent_at="2026-11-12T09:00:00",
                          template="quantity_unit")
    message = render_reminder([question], case_stub("250121"), GERMAN, Result())
    assert message.subject == "Erinnerung: Frage zur Auftragsbestätigung PO 250121"
    assert "- Frage zur Auftragsbestätigung PO 250121, gesendet am 12.11.2026" in message.body and "Falls Sie bereits geantwortet haben" in message.body


# --- the settings tab: the language of a supplier ---

def test_the_supplier_form_holds_the_language_of_the_messages():
    from aid.review.buyer_settings import (SUPPLIER_FIELDS, SUPPLIER_PARTS, supplier_changes, supplier_rows, supplier_shown, supplier_update,
                                           with_supplier, without_supplier)
    assert "supplier_languages" in SUPPLIER_FIELDS and SUPPLIER_PARTS[-1] == "language"
    settings = SETTINGS.model_copy(update={"supplier_languages": {"S21": "de"}, "supplier_emails": {"S21": "a@s21.example.com"}})
    assert supplier_shown(settings, "S21")["language"] == "de" and supplier_shown(settings, "S07")["language"] == ""
    assert [row[-1] for row in supplier_rows(settings) if row[0] == "S21"] == ["de"]
    values, problems = supplier_update(settings, "S07", {"language": "en"})
    assert problems == {} and values["supplier_languages"] == {"S21": "de", "S07": "en"}
    values, problems = supplier_update(settings, "S21", {"language": ""})
    assert problems == {} and values["supplier_languages"] == {}
    values, problems = supplier_update(settings, "S21", {"language": "fr"})
    assert values == {} and list(problems) == ["supplier_language"]
    assert supplier_changes({"language": "en"}, {"language": "de"}) == {"language": "en"} and supplier_changes({"language": ""}, {}) == {}
    assert without_supplier(settings, "S21")["supplier_languages"] == {}
    assert "S99" in [row[0] for row in supplier_rows(settings.model_copy(update={"supplier_languages": {"S99": "nl"}}))]
    assert with_supplier(settings, "S21", "a@s21.example.com", "", False, False)[0]["supplier_languages"] == {"S21": "de"}


def test_the_page_says_that_a_german_supplier_has_no_language_yet(tmp_path, mine):
    from aid.review.i18n import STRINGS
    from aid.review.page import language_hint
    c, result, _ = run_mine(tmp_path, mine, "MU21")
    saved = c.read_step("result")
    from aid.pipeline import CaseResult
    result = CaseResult.model_validate(saved)
    settings = SETTINGS
    assert language_hint(c, result, settings, STRINGS["nl"]) == STRINGS["nl"]["row_asks_writes:de"]
    assert "Instellingen, Leveranciers" in language_hint(c, result, settings, STRINGS["nl"])
    assert language_hint(c, result, settings.model_copy(update={"supplier_languages": {"S21": "de"}}), STRINGS["nl"]) == ""
    assert language_hint(c, result, settings.model_copy(update={"language": "en"}), STRINGS["en"]) == STRINGS["en"]["row_asks_writes:de"]


def test_the_reminder_with_the_switch_names_the_open_points_themselves():
    from aid.messaging import SentRecord, render_reminder

    class Result:
        supplier = "S21"
        messages = [{"message_id": "m1", "items": [
            {"po_line_ids": "1", "doc_line_ids": "1", "field": "quantity", "po_value": "10", "doc_value": "12", "kind": "quantity_different",
             "po_qty": "10", "doc_qty": "12", "po_unit": "st", "doc_unit": "Stk", "line_id": "1", "item_code": "KM-2101", "description": "Klephuis DN25"},
            {"po_line_ids": "2", "doc_line_ids": "", "field": "line_presence", "po_value": "KM-2102", "doc_value": "", "kind": "line_missing",
             "po_qty": "5", "po_unit": "st", "line_id": "2", "item_code": "KM-2102", "description": "Afdichtingsset pomp"}]}]
    question = SentRecord(message_id="m1", to=["a@s21.example.com"], subject="Vraag over orderbevestiging PO 250121 (2 vragen)",
                          sent_at="2026-11-12T09:00:00", template="quantity_unit")
    settings = SETTINGS.model_copy(update={"plain_messages": True, "buyer_name": "A. Koper"})
    message = render_reminder([question], case_stub("250121"), settings, Result())
    assert message.subject == "Herinnering: vraag over orderbevestiging PO 250121 (2 open vragen)" and message.template == "reminder"
    assert "Op 12-11-2026 stuurden wij u 2 vragen" in message.body
    assert "1. Regel 1, KM-2101 (Klephuis DN25): wij bestelden 10 st, uw bevestiging noemt 12 Stk." in message.body
    assert "2. Regel 2, KM-2102 (Afdichtingsset pomp): deze regel staat niet op uw bevestiging (wij bestelden 5 st)." in message.body
    german = render_reminder([question], case_stub("250121"), settings.model_copy(update={"supplier_languages": {"S21": "de"}}), Result())
    assert german.subject == "Erinnerung: Frage zur Auftragsbestätigung PO 250121 (2 offene Fragen)" and "am 12.11.2026 haben wir Ihnen" in german.body
    # no record of the question in the result: the reminder is the one of the tables, naming the subjects
    plain_less = render_reminder([question], case_stub("250121"), settings, type("R", (), {"supplier": "S21", "messages": []})())
    assert plain_less.subject.startswith("Herinnering: vraag over orderbevestiging") and "Vraag over orderbevestiging PO 250121 (2 vragen)" in plain_less.body


def test_the_digest_names_every_kind_the_one_message_of_a_confirmation_asks():
    from aid.notify import build_digest
    from aid.tests.test_notify import DAY, block, case_result
    items = [{"kind": "quantity_different"}, {"kind": "line_missing"}, {"kind": "incoterm_missing"}, {"kind": "price"}, {"kind": "line_extra"}]
    waiting = case_result("250121_20261118T091000", "waiting", supplier="S21").model_copy(update={"messages": [
        {"rule_id": "R06", "template": "quantity_unit", "items": items, "finding_ids": [], "status": "sent", "timestamp": "2026-11-18T09:30:00"}]})
    [line] = block(build_digest([waiting], [], SETTINGS, DAY).text, "Vraag gesteld aan de leverancier")[1:]
    assert line == "- PO 250121 (S21): aantal of eenheid, ontbrekende of extra regel, ontbrekende gegevens, vraag over een afwijking"


def test_one_reply_to_the_one_mail_lets_the_buyer_close_the_case_by_it(tmp_path, mine):
    from aid.pipeline import file_answer
    base = deps(tmp_path, mine)
    settings = base.settings.model_copy(update={"supplier_emails": {"S21": "sales@s21.example.com"}, "plain_messages": True})
    d = base.model_copy(update={"settings": settings, "mailer": FileMailer(tmp_path / "outbox", sender="aid@example.com", clock=lambda: NOW)})
    c = open_upload_case(settings.cases_root, [mine / "MU21_conf.pdf"], "250121", "confirmation", NOW)
    assert run_case(c, d).status == "waiting"
    [question] = sent_questions(c.root / "messages")
    reply = tmp_path / "reply.eml"
    reply.write_text(f"From: sales@s21.example.com\nTo: aid@example.com\nSubject: AW: x\nIn-Reply-To: <{question.message_id}@example.com>\n\nKorrigiert.\n",
                     encoding="utf-8")
    assert file_answer(settings.cases_root, reply, NOW) == c.case_id
    saved = c.read_step("result")
    assert saved["status"] == "review" and [item["reason"] for item in saved["review_items"]] == ["supplier answered: read the reply"]
    decide(c, saved["review_items"][0]["item_id"], "confirm")
    closed = close_case(c, d)
    assert closed.status == "closed" and [m["status"] for m in closed.messages] == ["sent"]


# --- a price is quoted as printed (second reading, finding 1) ---

def test_the_question_about_a_price_per_hundred_quotes_what_the_confirmation_prints(tmp_path, madeup_out):
    d, out = mailed(tmp_path, madeup_out)
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"supplier_emails": {"S09": "sales@s09.example.com"}})})
    c, _ = run(d, madeup_out, "MU09", "250109")
    decide(c, "RI1", "ask")
    close_case(c, d)
    text = read_eml(next(out.glob("*.eml"))).get_content()
    assert "onze prijs is EUR 12,50 per st, uw bevestiging noemt EUR 12,50 per 100 st (EUR 0,125 per st)." in text and "0,13" not in text


def test_the_digest_quotes_a_price_per_hundred_as_printed(tmp_path, madeup_out):
    from aid.notify import build_digest
    from aid.tests.test_notify import DAY, block
    d = deps(tmp_path, madeup_out)
    c, r = run(d, madeup_out, "MU09", "250109")
    lines = block(build_digest([r], [], d.settings, DAY).text, "Wacht op u")
    assert any(line.endswith("12,50 → 12,50 per 100 st (0,125 per st)") for line in lines), lines


@pytest.mark.parametrize("language, intro, close", [
    ("nl", "U ontving van ons 2 e-mails met vragen over uw orderbevestiging van onze inkooporder PO 250121, verstuurd op 12-11-2026 en "
           "13-11-2026. Hierop hebben wij nog geen antwoord:", "Wilt u in één antwoord op alle vragen reageren?"),
    ("en", "We sent you 2 e-mails with questions about your order confirmation of our purchase order PO 250121, on 12 November 2026 and "
           "13 November 2026. We have no answer yet to the following:", "Could you answer them all in one reply?"),
    ("de", "wir haben Ihnen 2 E-Mails mit Fragen zu Ihrer Auftragsbestätigung zu unserer Bestellung PO 250121 gesendet, am 12.11.2026 und "
           "13.11.2026. Hierauf haben wir noch keine Antwort:", "Bitte beantworten Sie alle Fragen in einer Antwort.")])
def test_a_reminder_of_questions_from_two_mails_names_both_days_and_asks_one_answer(language, intro, close):
    from aid.messaging import SentRecord, render_reminder

    def mail(name: str, at: str) -> SentRecord:
        return SentRecord(message_id=name, to=["a@s21.example.com"], subject="PO 250121", sent_at=at, template="quantity_unit")

    class Result:
        supplier = "S21"
        messages = [{"message_id": name, "items": [{"po_line_ids": line, "field": "line_presence", "kind": "line_missing", "po_qty": "5",
                                                    "po_unit": "st", "line_id": line}]} for name, line in (("m1", "1"), ("m2", "2"))]

    settings = SETTINGS.model_copy(update={"plain_messages": True, "supplier_languages": {"S21": language}})
    message = render_reminder([mail("m1", "2026-11-12T09:00:00"), mail("m2", "2026-11-13T09:00:00")], case_stub("250121"), settings, Result())
    assert intro in message.body and close in message.body and "1. " in message.body and "2. " in message.body
    same_day = render_reminder([mail("m1", "2026-11-12T09:00:00"), mail("m2", "2026-11-12T15:00:00")], case_stub("250121"), settings, Result())
    assert same_day.body.count("2026") == 1
