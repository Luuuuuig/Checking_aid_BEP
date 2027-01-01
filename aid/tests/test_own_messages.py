"""Tests of the messages to a supplier that the buyer can change (round of 1 January 2027): the set texts of aid/message_texts.py and their page
(aid/review/texts_section.py), and the text that the buyer writes himself at a case (aid/messaging/own_text.py, aid/review/ai_message.py)."""
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from aid import message_texts, pipeline
from aid.messaging import Message, SentRecord, ai_text, own_text, render_question, render_reminder, sentences
from aid.message_texts import ASKS, KEYS, LANGUAGES, PLACEHOLDERS, fault, filled
from aid.review import ai_message, look, texts_section
from aid.review.app import build_app, close_case, decide
from aid.review.close import outgoing_messages
from aid.review.i18n import STRINGS
from aid.settings import Settings, SettingsInvalid, load_settings
from aid.tests.conftest import SETTINGS
from aid.tests.test_ai_mail import DATE, NOW, OPENING, PRICE, asked, on, pressed, quoting
from aid.tests.test_messaging import case_stub
from aid.tests.test_pipeline import SENDER, Flaky, asked_with_a_sender, bounce_of, sent_records
from aid.tests.test_review import answer, read_eml, sent_lines
from aid.tests.test_seen import CHANGED, close_with, drawn
from aid.tests.test_settings_tab import tab

ITEMS = {"ask_price": [PRICE, PRICE | {"kind": "price_missing", "doc_price": ""}],
         "ask_delivery_date": [DATE, DATE | {"kind": "delivery_missing", "doc_date": ""}],
         "ask_quantity": [{"kind": "quantity_different", "line_id": "3", "po_qty": "10", "po_unit": "st", "doc_qty": "12", "doc_unit": "st"},
                          {"kind": "quantity_missing", "line_id": "3", "po_qty": "10", "po_unit": "st"}],
         "ask_unit": [{"kind": "unit_different", "line_id": "4", "po_qty": "10", "po_unit": "st", "doc_qty": "10", "doc_unit": "m"},
                      {"kind": "unit_missing", "line_id": "4", "po_qty": "10", "po_unit": ""}],
         "ask_line_missing": [{"kind": "line_missing", "line_id": "5", "po_qty": "10", "po_unit": "st"}, {"kind": "line_missing", "line_id": "5"}],
         "ask_line_extra": [{"kind": "line_extra", "doc_line": "KM-9999 Filter"}],
         "ask_terms": [{"kind": "incoterm_missing", "po_value": "DAP Rotterdam"},
                       {"kind": "incoterm_different", "po_value": "DAP Rotterdam", "doc_value": "EXW"}]}


def own(**texts) -> dict:
    return {"nl": texts}


# --- the form ---

@pytest.mark.parametrize("language", LANGUAGES)
def test_every_text_of_a_point_says_something_and_then_asks_one_thing(language):
    """Each text of a point ends in its question, which the message puts on a line of its own."""
    for name, text in sentences._TEXTS[language].items():
        if name in sentences._ASKS or name in ("merged", "merged_alt", "unit_conversion", "conversion", "qty_no_unit", "qty_no_unit_price", "no_unit_price",
                                               "no_unit_qty", "no_unit_bare", "no_unit", "unclear", "uncertain", "uncertain_alt", "total_only",
                                               "currency_different", "currency_missing"):
            fact, _, ask = text.rpartition(". ")
            assert fact and ask.endswith("?") and ask[0].isupper(), name


def test_a_message_has_its_question_under_what_is_said_and_no_table():
    message = render_question("quantity_unit", [PRICE, DATE], "250107", case_stub("250107"), SETTINGS, "s@example.com")
    assert message.subject == "Vraag over orderbevestiging PO 250107 (2 vragen)"
    assert ("1. Regel 1, KM-0701 (Klephuis DN25): onze prijs is EUR 12,50 per st, uw bevestiging noemt EUR 14,00 per st.\n"
            "   Kunt u dit toelichten of corrigeren?\n\n2. Regel 2, KM-0702 (Kogelkraan DN32): ") in message.body
    assert "|" not in message.body and "---" not in message.body


def test_a_point_that_holds_too_little_is_asked_to_be_confirmed_and_never_left_out():
    bare = {"po_line_ids": "4", "doc_line_ids": "4", "field": "price", "po_value": "", "doc_value": "", "line_id": "4", "item_code": "KM-0804"}
    message = render_question("quantity_unit", [PRICE, bare], "250107", case_stub("250107"), SETTINGS, "s@example.com")
    assert "2 vragen" in message.subject and "2. Regel 4, KM-0804: wij kunnen de prijs op uw bevestiging niet met onze order vergelijken." in message.body


@pytest.mark.parametrize("language, said", [
    ("nl", "Regel 1: onze order heeft de eenheid m, uw bevestiging stuks. Welke eenheid klopt?"),
    ("en", "Line 1: our order has the unit m; your confirmation has pieces. Which unit is correct?"),
    ("de", "Position 1: Unsere Bestellung hat die Einheit m, Ihre Bestätigung Stück. Welche Einheit ist richtig?")])
def test_a_unit_without_a_quantity_as_a_record_of_before_holds_it_reads_as_a_sentence(language, said):
    """The records made for the tables hold the two units alone; a reminder or a second sending says them now."""
    item = {"po_line_ids": "1", "doc_line_ids": "1", "field": "unit", "po_value": "m", "doc_value": "pc"}
    assert sentences.sentence(item, language) == said
    assert sentences.sentence(item | {"doc_value": ""}, language) is not None


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_standard_words_of_a_reminder_hold_for_one_e_mail_and_for_several(language):
    """The page shows one standard, from which the buyer writes his own: it must not say that there was one e-mail."""
    own_words = {key: sentences.standard_texts(language)[key] for key in ("reminder_opening", "reminder_closing")}
    body = sentences.reminder([PRICE, DATE], "250107", language, ["1", "2"], "", mails=2, own=own_words)[1]
    assert not any(word in body for word in ("een e-mail", "die e-mail", "an e-mail", "that e-mail", "eine E-Mail"))


# --- the set texts ---

@pytest.mark.parametrize("language", LANGUAGES)
def test_the_standard_of_each_set_text_can_be_kept_and_has_its_placeholders(language):
    standard = sentences.standard_texts(language)
    assert tuple(standard) == KEYS
    for key, text in standard.items():
        assert fault(key, text) is None and message_texts.cleaned(text) == text, key
        assert set(re.findall(r"\{(\w+)\}", text)) == set(PLACEHOLDERS.get(key, ())), key


@pytest.mark.parametrize("key", ASKS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_own_question_stands_behind_each_point_of_its_kind_and_changes_no_fact(language, key):
    for item in ITEMS[key]:
        before, after = sentences.point_of(item, language), sentences.point_of(item, language, {key: "Graag uw antwoord."})
        assert after.fact == before.fact and after.ask == "Graag uw antwoord." != before.ask
        for other in ASKS:
            if other != key:
                assert sentences.point_of(item, language, {other: "x"}) == before, other


def test_a_rare_question_keeps_its_own_words():
    item = {"kind": "unit_conversion", "line_id": "1", "po_qty": "50", "po_unit": "m", "doc_qty": "50", "doc_unit": "pcs"}
    assert sentences.point_of(item, "nl", {"ask_unit": "x", "ask_quantity": "x"}).ask == "Welke eenheid klopt, en hoeveel m is 50 pcs?"


def test_the_own_opening_and_closing_are_filled_in_for_the_questions_of_the_run_too():
    settings = SETTINGS.model_copy(update={"buyer_name": "", "message_texts": own(opening="Beste leverancier,\n\nOver {order} hebben wij {aantal}:",
                                                                                 closing="Graag binnen {termijn}.\n\nGroet,\n{naam}\nInkoop")})
    body = render_question("line_missing_extra", [PRICE], "250107", case_stub("250107"), settings, "s@example.com").body
    assert body.startswith("Beste leverancier,\n\nOver 250107 hebben wij een vraag:\n\n1. ") and body.endswith("Graag binnen 3 werkdagen.\n\nGroet,\nInkoop")
    english = render_question("line_missing_extra", [PRICE], "250107", case_stub("250107"), settings, "s@example.com", "en").body
    assert english.startswith("Dear Sir or Madam,")                            # the texts of another language are not touched


@pytest.mark.parametrize("key, text, wrong", [
    ("opening", "Over {ordernummer}", ("word", "{ordernummer}")), ("opening", "Over {termijn}", ("word", "{termijn}")), ("opening", "Over {order", ("brace", "{")),
    ("closing", "a } b", ("brace", "}")), ("ask_price", "{order}?", ("word", "{order}")), ("ask_price", "Een\nTwee", ("lines", "")), ("ask_price", "x" * 301, ("long", "300")),
    ("opening", "x" * 1501, ("long", "1500")), ("opening", "  ", ("empty", "")), ("subject", "x", ("key", "subject"))])
def test_a_text_that_cannot_be_used_is_refused_with_what_is_wrong(key, text, wrong):
    assert fault(key, text) == wrong


def test_the_settings_take_the_texts_cleaned_and_refuse_one_that_cannot_be_used(tmp_path):
    good = Settings.model_validate(SETTINGS.model_dump() | {"message_texts": {"nl": {"ask_price": " Klopt dit? "}, "de": {}}})
    assert good.message_texts == {"nl": {"ask_price": "Klopt dit?"}} and good.model_dump(mode="json")["message_texts"] == good.message_texts
    for texts in ({"fr": {"ask_price": "x"}}, {"nl": {"ask_prijs": "x"}}, {"nl": {"opening": "Geheime tekst {foo}"}}):
        with pytest.raises(ValueError) as error:
            Settings.model_validate(SETTINGS.model_dump() | {"message_texts": texts})
        assert "Geheime tekst" not in str(error.value).split("input_value")[0]


def test_filled_takes_a_line_without_its_value_away_and_reads_no_value_as_a_placeholder():
    assert filled("Groet,\n{naam}\n\nInkoop", naam="") == "Groet,\n\nInkoop"
    assert filled("{naam} en {order}", naam="{order}", order="1") == "{order} en 1"


def test_the_text_of_the_ai_service_still_fits_around_the_own_texts():
    """An own opening stays whole: the opening of the service comes behind its greeting, and is left out where it is one paragraph."""
    for opening, before in (("Beste leverancier,\n\nWij hebben {aantal}:\n\nLet op: noem ons ordernummer.", True), ("Beste leverancier, over {order}:", False)):
        settings = SETTINGS.model_copy(update={"message_texts": own(opening=opening, ask_price="Klopt uw prijs?")})
        facts, frame = ai_text.basis([PRICE, DATE], "250107", "S07", settings)
        body = render_question("point_other", [PRICE, DATE], "250107", case_stub("250107"), settings, "s@example.com").body
        pieces = ai_text.compose(body, facts, {"opening": OPENING, "closing": "", "quotes": {"P1": "Een opmerking."}})
        text = "".join(part for part, _ in pieces)
        assert text.startswith(f"Beste leverancier,\n\n{OPENING}\n\nWij hebben 2 vragen:\n\nLet op: noem ons ordernummer.\n\n1. " if before else
                               "Beste leverancier, over 250107:\n\n1. ") and '   Klopt uw prijs?\n   U schrijft daarbij: "Een opmerking."\n\n2. ' in text
        assert frame[0] == filled(opening, order="", aantal="een vraag")


# --- the text that the buyer writes himself ---

def standard_of(c, d):
    [one] = outgoing_messages(c, d)
    return one.message


WORDS = "Vraag over orderbevestiging PO 250107"                                  # what the subject of its question keeps


def write(c, d, subject="Vraag over orderbevestiging PO 250107: klopt de prijs?", body="Beste,\n\nKlopt de prijs?"):
    subject_now, body_now, of = ai_message.own_fields(c, d)
    assert ai_message.own_save(c, d, subject, body, of, NOW, "nl") == ""


def test_the_own_text_goes_and_the_case_says_that_the_buyer_changed_it(tmp_path, madeup_out):
    from aid.review.dossier import dossier
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    standard = standard_of(c, d)
    assert ai_message.own_fields(c, d)[:2] == (standard.subject, standard.body)
    write(c, d)
    shown = ai_message.preview(c, d, "nl")
    assert "Klopt de prijs?" in shown and "Door u aangepast." in shown and "Hartelijk dank" not in shown
    assert ai_message.presses(c, d, outgoing_messages(c, d)) == (True, False, True)
    result = close_case(c, d)
    mail = read_eml(next((tmp_path / "outbox").glob("*.eml")))
    assert mail["Subject"] == "Vraag over orderbevestiging PO 250107: klopt de prijs?" and mail.get_content().strip() == "Beste,\n\nKlopt de prijs?"
    assert result.messages[0]["changed_by_buyer"] is True and result.messages[0]["items"] and sent_lines(c)[0]["changed_by_buyer"] is True
    assert "U had de tekst van het bericht aangepast." in dossier(d.settings.cases_root, c.case_id, d.settings, "nl")
    assert own_text.read(c) is None                                            # over: a later question starts from its own standard text


def test_the_standard_text_comes_back_with_its_press_and_with_the_standard_words(tmp_path, madeup_out):
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    standard = standard_of(c, d)
    write(c, d)
    ai_message.standard(c, NOW)
    assert ai_message.chosen(c, d, outgoing_messages(c, d))[0][1].message == standard and own_text.read(c) is None
    write(c, d)
    write(c, d)                                                                # saved again as it is: nothing new is noted
    write(c, d, standard.subject, standard.body + "\n")                        # typed back to what the standard says
    assert own_text.read(c) is None and ai_message.presses(c, d, outgoing_messages(c, d)).standard is False
    result = close_case(c, d)
    assert "changed_by_buyer" not in result.messages[0] and "changed_by_buyer" not in sent_lines(c)[0]
    log = [json.loads(line)["did"] for line in (c.root / "messages" / "edited" / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert log == ["changed", "standard", "changed", "standard"]


@pytest.mark.parametrize("subject, body, kind", [("", "x", "subject"), (WORDS, " \n ", "body"), ("Uw bevestiging", "x", "words"), ("PO 250107: uw prijs", "x", "words"),
                                                 (f"{WORDS}1", "x", "words"), (f"{WORDS} " + "x" * 200, "x", "long"), (WORDS, "x" * 10001, "long")])
def test_a_text_without_the_words_of_the_outlook_rule_or_an_empty_one_is_not_kept(tmp_path, madeup_out, subject, body, kind):
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    of = ai_message.own_fields(c, d)[2]
    for language in ("nl", "en"):
        assert ai_message.own_save(c, d, subject, body, of, NOW, language) == STRINGS[language][f"own_fault:{kind}"].format(words=WORDS)
    assert own_text.read(c) is None and not (c.root / "messages" / "edited").exists()
    write(c, d, f"Spoed!  {WORDS.upper()}, graag vandaag", "x")                # free before and behind them, in any letter case
    assert own_text.read(c)["subject"] == f"Spoed! {WORDS.upper()}, graag vandaag"


@pytest.mark.parametrize("language", LANGUAGES)
def test_an_outlook_rule_made_by_the_manual_finds_the_reply_to_every_question_and_reminder(language):
    """A reply keeps the subject after its "RE:". The manual and the set-up book have IT make a rule on these words, and a reply that the rule
    does not find stays in the inbox: it is not filed and nothing reports it. So each subject holds them, and the order number behind them."""
    words = f"{sentences.RULE_WORDS[language]} 250107"
    questions = [sentences.question(items, "250107", language, 3, "", plain=plain)[0] for items in ([PRICE], [PRICE, DATE]) for plain in (True, False)]
    reminders = [sentences.reminder(items, "250107", language, ["1"], "", named=named)[0]
                 for items, named in (([PRICE], ()), ([PRICE, DATE], ()), ([], [("x", "1")]), ([PRICE], [("x", "1")]))]
    for subject in (*questions, *reminders):
        assert words.casefold() in subject.casefold(), subject
    assert (len(set(questions)), len(set(reminders))) == (2, 2) and "(2 " in questions[2] and "(2 " in reminders[1]
    for subject in questions:                                                  # and an own subject keeps the same words
        standard = Message(to=["s@example.com"], cc=[], subject=subject, body="x", template="point_other", case_id="C1")
        assert own_text.kept_words(standard) == words
    manual = (Path(sentences.__file__).parents[1] / "MANUAL.md").read_text(encoding="utf-8").split("**What must reach the folder.**")[1].split("\n")[0]
    assert f'"{sentences.RULE_WORDS[language]}"' in manual


def test_points_that_changed_bring_the_standard_text_back_and_the_own_text_stays_to_copy(tmp_path, madeup_out):
    """The set text of the price question changes after the buyer wrote: what he wrote no longer fits, so it does not go."""
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    of = ai_message.own_fields(c, d)[2]
    write(c, d)
    later = d.model_copy(update={"settings": d.settings.model_copy(update={"message_texts": own(ask_price="Graag onze prijs bevestigen.")})})
    shown = ai_message.preview(c, later, "nl")
    assert "Graag onze prijs bevestigen." in shown and STRINGS["nl"]["own_stale"] in shown
    assert '<details class="ia-own-kept"><summary>Uw eigen tekst</summary>' in shown and "Klopt de prijs?" in shown.split("ia-own-kept")[1]
    assert ai_message.own_save(c, later, "PO 250107", "x", of, NOW, "nl") == STRINGS["nl"]["own_changed"]
    result = close_case(c, later)
    mail = read_eml(next((tmp_path / "outbox").glob("*.eml")))
    assert "Graag onze prijs bevestigen." in mail.get_content() and "changed_by_buyer" not in result.messages[0] and own_text.read(c) is None


def test_the_close_waits_once_when_the_standard_text_takes_the_place_of_the_own_text(tmp_path, madeup_out):
    """The guard of "what is shown is what is sent" alone would let it go: the page drew the standard text again by itself."""
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    write(c, d)
    later = d.model_copy(update={"settings": d.settings.model_copy(update={"ask_wait_working_days": 9})})
    page, held = build_app(later), {}
    drawn(later, c, held)
    text, _ = close_with(page, c, held)
    assert text == CHANGED and held["open"] == held["read"] == c.case_id and not sent_lines(c)
    drawn(later, c, held)
    text, _ = close_with(page, c, held)
    assert CHANGED not in text and "9 werkdagen" in read_eml(next((tmp_path / "outbox").glob("*.eml"))).get_content()


def test_the_close_waits_while_the_fields_are_open(tmp_path, madeup_out):
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    page, held = build_app(d), {"drafts": {c.case_id: ("x", "y", "z")}}
    drawn(d, c, held)
    for language in ("nl", "en"):
        assert close_with(page, c, held, language)[0] == STRINGS[language]["own_unsaved"]
    assert not sent_lines(c) and "open" not in held
    [again] = [f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "shown_again"]
    from aid.review import seen
    kept, seen.Windows.here = seen.Windows.here, lambda self: held
    try:
        assert set(map(str, again(c.case_id, "nl"))) == {str({"__type__": "update"})}          # nothing is drawn, so the typed text stays
    finally:
        seen.Windows.here = kept
    held["drafts"].clear()
    assert STRINGS["nl"]["own_unsaved"] not in close_with(page, c, held)[0] and sent_lines(c)


def test_fields_that_stood_open_for_a_question_that_was_taken_back_hold_no_close(tmp_path, madeup_out):
    """The message is gone, and its presses with it: a close that waited for them could never be made."""
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    decide(c, "RI1", "keep")
    page, held = build_app(d), {"drafts": {c.case_id: ("x", "y", "z")}}
    assert STRINGS["nl"]["own_unsaved"] not in close_with(page, c, held)[0] and held["drafts"] == {} and not sent_lines(c)


def test_the_own_text_goes_before_the_text_of_the_ai_service_and_the_standard_press_takes_both_back(tmp_path, madeup_out):
    d = on(tmp_path, madeup_out).model_copy(update={"message_writer": lambda request: None})
    c = asked(d, madeup_out)
    _, one = pressed(c, d, quoting)
    assert OPENING in ai_message.own_fields(c, d)[1]                          # the fields open with the text that goes: that of the service
    write(c, d)
    assert ai_message.presses(c, d, outgoing_messages(c, d)) == (True, False, True)
    ai_message.standard(c, NOW)
    assert ai_message.chosen(c, d, outgoing_messages(c, d))[0][1].message == one.message
    write(c, d)
    result = close_case(c, d)
    assert result.messages[0]["ai_text"] == {"source": "fixed", "why": "the buyer wrote the text himself"} and result.messages[0]["changed_by_buyer"] is True


def test_the_text_of_the_service_saved_as_it_is_stays_the_services(tmp_path, madeup_out):
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    pressed(c, d, quoting)
    subject, body, _ = ai_message.own_fields(c, d)
    write(c, d, subject, body)
    [(one, shown)] = ai_message.chosen(c, d, outgoing_messages(c, d))
    assert shown.state == "ai" and shown.marked and own_text.read(c) is None
    write(c, d, one.message.subject, one.message.body)                          # the standard text typed over it: the press "Standaardtekst"
    assert ai_message.chosen(c, d, outgoing_messages(c, d))[0][1].state == "declined"


def test_a_text_of_the_service_asked_for_after_the_own_text_was_overtaken_says_what_it_is(tmp_path, madeup_out):
    d = on(tmp_path, madeup_out).model_copy(update={"message_writer": lambda request: None})
    c = asked(d, madeup_out)
    write(c, d)
    later = d.model_copy(update={"settings": d.settings.model_copy(update={"ask_wait_working_days": 9})})
    assert ai_message.chosen(c, later, outgoing_messages(c, later))[0][1].state == "own_stale"
    pressed(c, later, quoting)
    shown = ai_message.preview(c, later, "nl")
    assert STRINGS["nl"]["ai_note"] in shown and STRINGS["nl"]["own_stale"] not in shown and "Klopt de prijs?" in shown.split("ia-own-kept")[1]
    assert ai_message.presses(c, later, outgoing_messages(c, later)).standard is True
    assert close_case(c, later).messages[0]["ai_text"]["source"] == "ai" and own_text.read(c) is None


def test_a_changed_message_that_may_have_left_is_recorded_as_the_buyers(tmp_path, madeup_out):
    """The process stopped while the e-mail left: the buyer finds it in Sent items, and the case says that he changed it."""
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    write(c, d)

    class Stopped:
        def send(self, message):
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        close_case(c, d.model_copy(update={"mailer": Stopped()}))
    close_case(c, d)
    [item] = [item for item in c.read_step("result")["review_items"] if item.get("announced")]
    decide(c, item["item_id"], "sent")
    result = close_case(c, d)
    assert [message["changed_by_buyer"] for message in result.messages if message["status"] == "sent"] == [True] and own_text.read(c) is None
    assert sent_lines(c)[0]["changed_by_buyer"] is True


def test_a_text_changed_in_another_window_during_the_close_does_not_go(tmp_path, madeup_out):
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    with ai_text.as_it_is(c):
        own_text.save(c, standard_of(c, d), "PO 250107: later", "later", NOW)
        assert ai_message.chosen(c, d, outgoing_messages(c, d))[0][1].state == "none"
    assert ai_message.chosen(c, d, outgoing_messages(c, d))[0][1].state == "own"


def test_a_file_that_cannot_be_read_means_no_own_text(tmp_path, madeup_out):
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    write(c, d)
    path = c.root / "messages" / "edited" / "text.json"
    for content in ("{", "[]", '{"of": 1, "subject": "x", "body": "y"}', "\xff"):
        path.write_text(content, encoding="utf-8")
        assert own_text.read(c) is None and ai_message.chosen(c, d, outgoing_messages(c, d))[0][1].state == "none"


# --- after it was sent ---

def test_a_reminder_names_a_changed_message_and_asks_the_points_of_the_others(tmp_path):
    def question(name, changed):
        return SentRecord(message_id=name, to=["s@example.com"], subject=f"PO 250107: {name}", sent_at="2026-12-22T10:00:00", template="point_other", changed_by_buyer=changed)
    result = SimpleNamespace(supplier="S07", messages=[{"message_id": "a", "items": [PRICE]}, {"message_id": "b", "items": [DATE]}])
    settings = SETTINGS.model_copy(update={"message_texts": own(reminder_opening="Beste,\n\nOp {datum} mailden wij {aantal} over {order}:", reminder_closing="Groet")})
    one = render_reminder([question("a", True)], case_stub("250107"), settings, result)
    assert one.subject == "Herinnering: vraag over orderbevestiging PO 250107" and "KM-0701" not in one.body
    assert "changed_by_buyer" not in question("b", False).model_dump()
    assert one.body == 'Beste,\n\nOp 22-12-2026 mailden wij vragen over 250107:\n\n1. Onze e-mail "PO 250107: a" van 22-12-2026.\n\nGroet'
    both = render_reminder([question("a", True), question("b", False)], case_stub("250107"), SETTINGS, result).body
    assert "1. Regel 2, KM-0702" in both and '2. Onze e-mail "PO 250107: a" van 22-12-2026.' in both and "KM-0701" not in both
    plain = render_reminder([question("a", False)], case_stub("250107"), SETTINGS, result)
    assert plain.subject == "Herinnering: vraag over orderbevestiging PO 250107" and "1. Regel 1, KM-0701" in plain.body


def test_a_changed_message_that_bounced_goes_once_more_as_the_buyer_wrote_it(tmp_path, madeup_out):
    now = [datetime(2026, 11, 12, 9, 0)]
    mailer = Flaky(tmp_path / "outbox", failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path, madeup_out, mailer)
    path = c.root / "messages" / "sent.jsonl"                                  # the question as if the buyer had changed it
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | {"changed_by_buyer": True}) + "\n", encoding="utf-8")
    (c.root / "messages" / "text" / f"{first}.txt").write_text("PO 250117: mijn vraag\n\nMijn eigen woorden.\n", encoding="utf-8")
    now[0] += timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path, now[0])
    assert pipeline.follow_up(d.settings.cases_root, d, now[0]) == []
    again = sent_records(c)[1]
    mail = read_eml(tmp_path / "outbox" / f"{again['message_id']}.eml")
    assert (mail["To"], mail["Subject"], mail.get_content().strip()) == (SENDER, "PO 250117: mijn vraag", "Mijn eigen woorden.") and again["changed_by_buyer"] is True


def test_the_answer_to_a_changed_message_comes_back_to_its_case(tmp_path, madeup_out):
    d = on(tmp_path, madeup_out, ai_messages=False)
    c = asked(d, madeup_out)
    write(c, d)
    result = close_case(c, d)
    assert answer(d, tmp_path, result.messages[0]["message_id"]) == c.case_id


# --- the page "Teksten van de vragen" ---

def handler(page, name, field=None):
    return next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == name and (field is None or (
        getattr(f.inputs[0], "elem_id", None) == f"texts-{field}" and f.targets[0][1] == "blur")))


def saving(page, field):
    """The field left, by a page that was filled with something else: (the field, its press, the example, the answer)."""
    return lambda text, code, language, was=None: handler(page, "text_saved", field)(text, code, language, was)[:4]


def test_a_page_that_stood_open_does_not_put_an_older_text_back(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    *_, was = handler(page, "texts_shown")("nl", "nl")
    saving(page, "ask_price")("Klopt uw prijs?", "nl", "nl", was)                             # in another window
    answered = handler(page, "text_saved", "ask_price")(was["ask_price"], "nl", "nl", was)
    assert all(part == {"__type__": "update"} for part in answered[:4]) and load_settings(path).message_texts == {"nl": {"ask_price": "Klopt uw prijs?"}}


def test_the_texts_of_another_language_are_shown_after_the_field_that_was_left_was_saved(tmp_path, madeup_out):
    """The handlers of the page share one place in the queue, so that an answer for the Dutch field never fills the German one."""
    _, page, _ = tab(tmp_path, madeup_out)
    found = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") in ("texts_shown", "text_saved")]
    assert len(found) == 3 + 2 * len(KEYS) and {(f.concurrency_id, f.concurrency_limit) for f in found} == {("texts", 1)}


def test_a_field_is_saved_alone_when_it_is_left_and_goes_back_to_the_standard(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    before = json.loads(path.read_text(encoding="utf-8"))
    shown = handler(page, "texts_shown")("nl", "nl")
    assert list(shown[:len(KEYS)]) == list(sentences.standard_texts("nl").values()) and not any(press["visible"] for press in shown[len(KEYS):2 * len(KEYS)])
    assert shown[-1] == sentences.standard_texts("nl")
    save = saving(page, "ask_price")
    text, press, example, note = save(" Klopt uw prijs? ", "nl", "nl")
    assert text == "Klopt uw prijs?" and press["visible"] is True and "Klopt uw prijs?" in example and note["value"] == "Opgeslagen: Prijs. De assistent gebruikt dit vanaf nu."
    held = json.loads(path.read_text(encoding="utf-8"))
    assert held.pop("message_texts") == {"nl": {"ask_price": "Klopt uw prijs?"}} and held == {key: value for key, value in before.items() if key != "message_texts"}
    assert save("Stimmt Ihr Preis?", "de", "en")[3]["value"] == "Saved: Price. The assistant uses this from now on."
    assert load_settings(path).message_texts == {"nl": {"ask_price": "Klopt uw prijs?"}, "de": {"ask_price": "Stimmt Ihr Preis?"}}
    assert all(answered == {"__type__": "update"} for answered in save("Klopt uw prijs?", "nl", "nl")[1:])                  # nothing changed: nothing said
    for emptied in ("", "Kunt u dit toelichten of corrigeren?"):
        save("Klopt uw prijs?", "nl", "nl")
        text, press, example, note = save(emptied, "nl", "nl")
        assert text == "Kunt u dit toelichten of corrigeren?" and press["visible"] is False and note["value"] == "Prijs: de standaardtekst staat terug."
    assert load_settings(path).message_texts == {"de": {"ask_price": "Stimmt Ihr Preis?"}}
    assert save("", "nl", "nl")[0] == "Kunt u dit toelichten of corrigeren?"                 # a standard field that was emptied is filled again


def test_a_text_that_cannot_be_used_stays_in_its_field_with_the_reason(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    before = path.read_bytes()
    for field, text, said in (("opening", "Over {nummer}", "Opening: niet opgeslagen. {nummer} kent de assistent hier niet. Gebruik alleen {order}, {aantal}."),
                              ("ask_price", "Over {order}?", "Prijs: niet opgeslagen. In dit veld vult de assistent niets in: haal {order} weg."),
                              ("ask_price", "Een\nTwee", "Prijs: niet opgeslagen. Houd de vraag op één regel."),
                              ("ask_price", "x" * 301, "Prijs: niet opgeslagen. De tekst mag 300 tekens hebben.")):
        answered = saving(page, field)(text, "nl", "nl")
        assert answered[0] == {"__type__": "update"} and answered[3]["value"] == said and "tone-problem" in answered[3]["elem_classes"]
    assert path.read_bytes() == before


def test_a_settings_file_that_cannot_be_read_is_not_written(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    save = saving(page, "ask_price")
    path.write_text("{", encoding="utf-8")
    assert "tone-problem" in save("Klopt uw prijs?", "nl", "nl")[3]["elem_classes"] and path.read_text(encoding="utf-8") == "{"
    with pytest.raises((SettingsInvalid, ValueError)):
        load_settings(path)


def test_the_page_opens_from_uw_regels_and_has_every_word_in_both_languages():
    name, say = texts_section.row_html()
    assert 'data-act="texts-open"' in say and "Teksten van de vragen" in name and 'data-act="texts-close"' in texts_section.head_html()
    assert "textsView(" in look.PAGE_JS and '#texts-page { display: none;' in look.PAGE_CSS
    for strings in STRINGS.values():
        for key in KEYS:
            assert strings[f"texts_field:{key}"]
    for language in LANGUAGES:
        example = texts_section.example_html(SETTINGS, language)
        assert example.count("<article") == 2 and "KM-0801" in example and "{" not in example
