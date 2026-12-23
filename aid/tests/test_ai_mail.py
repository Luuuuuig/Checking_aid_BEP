"""Tests of the message to the supplier that the AI service writes around the fixed points (aid/messaging/ai_text.py and ai_checks.py): the
facts, the checks on the opening, the closing and the quotes, the record and what the close sends. A stand-in client gives chosen
answers; no real service is asked."""
import json
import time
from datetime import datetime
from pathlib import Path

import pytest

from aid.case import Case
from aid.messaging import Message, ai_checks, ai_text, sentences
from aid.readers.llm_client import LlmResponse, ReaderError
from aid.tests.conftest import SETTINGS

PRICE = {"po_line_ids": "1", "doc_line_ids": "1", "field": "price", "po_value": "12.50", "doc_value": "14.00", "kind": "price", "line_id": "1",
         "item_code": "KM-0701", "description": "Klephuis DN25", "po_price": "12.50", "doc_price": "14.00", "currency": "EUR", "per": "st",
         "po_unit": "st", "doc_unit": "st"}
DATE = {"po_line_ids": "2", "doc_line_ids": "2", "field": "delivery_date", "po_value": "2026-11-16", "doc_value": "2026-11-23", "kind": "delivery",
        "line_id": "2", "item_code": "KM-0702", "description": "Kogelkraan DN32", "po_date": "2026-11-16", "doc_date": "2026-11-23"}
NOW = datetime(2026, 12, 22, 10, 0)
PATTERN = SETTINGS.po_number_pattern
OPENING = "Dank voor uw bevestiging, wij willen graag nog iets met u nalopen."
CLOSING = "Alvast dank voor de moeite."
REMARK = "Levertijd langer door feestdagen."
LINES = ["Jansen Techniek BV, Havenstraat 12, 3011 AB Rotterdam", "IBAN NL00 TEST 0123 4567 89",
         "1 KM-0701 Klephuis DN25 10 st 14,00 1 23.11.2026", "Pos Artikel Omschrijving Aantal Prijs Leverdatum", "Levertijd langer door",
         "feestdagen.", "Levering is niet mogelijk voor week 50.", "Line 1: 2 pcs of KM-0701 Klephuis DN25 at EUR 14.00 each, delivery 2026-11-23.",
         "Prijs gewijzigd door toeslag op grondstoffen."]


def facts(items=(PRICE, DATE), language="nl"):
    return ai_text.facts_of(list(items), "250107", "S07", language, 3)


def body_of(items=(PRICE, DATE), language="nl"):
    return sentences.question(list(items), "250107", language, 3, "", plain=True)[1]


def good(f, opening=OPENING, closing=CLOSING, quotes=None):
    """The answer of a service that did well; `quotes` by the id of a point."""
    return {"opening": opening, "closing": closing,
            "points": [{"id": p["id"], "quote": (quotes or {}).get(p["id"], "")} for p in f["points"]]}


def run(f, answer, lines=LINES):
    return ai_text.verdict(f, answer if isinstance(answer, str) else json.dumps(answer), PATTERN, lines)


def failed(result):
    return {check["check"] for check in result.checks if not check["ok"]}


# --- the settings and the facts ---

def test_the_setting_is_off_by_default_and_left_out_of_a_dump():
    assert SETTINGS.ai_messages is False and "ai_messages" not in SETTINGS.model_dump(mode="json")
    assert SETTINGS.model_copy(update={"ai_messages": True}).model_dump(mode="json")["ai_messages"] is True


@pytest.mark.parametrize("language", ["nl", "en", "de"])
def test_the_facts_give_the_fixed_sentences_that_the_program_writes(language):
    f = facts(language=language)
    assert [p["id"] for p in f["points"]] == ["P1", "P2"] and f["number_of_questions"] == 2 and f["language"] == language
    assert [p["sentence"] for p in f["points"]] == sentences.sentences([PRICE, DATE], language)
    assert f["points"][0]["code"] == "KM-0701" and f["order_number"] == "250107"
    assert [p["id"] for p in facts([PRICE, PRICE])["points"]] == ["P1"]
    with pytest.raises(ai_text.Unfit):
        facts([])


def test_the_prompt_has_a_new_name_and_says_what_the_program_writes(tmp_path):
    assert ai_text.PROMPT_VERSION == "message v2"
    request = ai_text.request_of(facts(), _pdf(tmp_path))
    assert request.system == ai_text.SYSTEM and "message v2" in request.system and request.pdf == _pdf(tmp_path).read_bytes()
    for word in ("opening", "closing", "quote", "the program"):
        assert word in request.system
    assert json.loads(request.user_text) == facts()


# --- the answer and the message made of it ---

@pytest.mark.parametrize("language,opening,closing", [
    ("nl", OPENING, CLOSING),
    ("en", "Thank you for your confirmation, we would like to go through a few things with you.", "Thank you in advance for your help."),
    ("de", "Vielen Dank für Ihre Bestätigung, wir möchten noch etwas mit Ihnen klären.", "Vielen Dank für Ihre Mühe.")])
def test_the_points_stay_word_for_word_and_the_service_writes_around_them(language, opening, closing):
    f, body = facts(language=language), body_of(language=language)
    result = run(f, good(f, opening, closing, {"P2": "Levertijd langer door feestdagen."}))
    assert result.ok and not failed(result)
    parts = ai_text.compose(body, f, result.parts)
    text = "".join(part for part, _ in parts)
    greeting, intro, points, wait, *close = body.split("\n\n")
    first, second = points.split("\n")
    frame = {"nl": "U schrijft daarbij", "en": "Your confirmation says", "de": "Sie schreiben dazu"}[language]
    quoted = f'{frame}: "Levertijd langer door feestdagen."'
    assert text == "\n\n".join([greeting, opening, f"{first}\n{second} {quoted}", closing, wait, *close])
    assert [part for part, written in parts if written] == [opening, quoted, closing]


def test_without_an_opening_the_fixed_one_stands_and_without_a_closing_none():
    f, body = facts(), body_of()
    parts = ai_text.compose(body, f, {"opening": "", "closing": "", "quotes": {}})
    assert "".join(part for part, _ in parts) == body and not any(written for _, written in parts)


def test_a_fixed_message_without_the_numbered_points_is_never_rewritten():
    with pytest.raises(ai_text.Unfit):
        ai_text.compose("Geachte heer, mevrouw,\n\nEen tabel\n\nGroet", facts(), {"opening": OPENING, "closing": "", "quotes": {}})


@pytest.mark.parametrize("answer", ["not json", "", "[]", '{"intro": "x", "points": [], "closing": "y"}',
                                    '{"opening": "x", "closing": "y", "points": [{"id": "P1", "text": "z"}]}'])
def test_an_answer_of_another_form_fails_and_nothing_of_it_is_used(answer):
    result = run(facts(), answer)
    assert not result.ok and failed(result) == {"json"} and result.parts == {"opening": "", "closing": "", "quotes": {}}


def test_a_bad_opening_costs_only_the_opening():
    f = facts()
    result = run(f, good(f, "Uw prijs is prima.", CLOSING, {"P2": REMARK}))
    assert result.ok and failed(result) == {"opening"}
    assert result.parts == {"opening": "", "closing": CLOSING, "quotes": {"P2": REMARK}}
    result = run(f, good(f, OPENING, "Anders annuleren wij de order."))
    assert result.parts == {"opening": OPENING, "closing": "", "quotes": {}} and failed(result) == {"closing"}
    result = run(f, good(f, "Wij zijn akkoord.", "Stuur maar."))
    assert not result.ok and failed(result) == {"opening", "closing"}


WRONG = [
    "Uw bevestiging noemt EUR 12,50, wij bestelden voor EUR 14,00.", "Uw prijs is prima.", "Wij zijn akkoord met uw prijs.",
    "De nieuwe prijs is goed voor ons.", "De prijs die u noemt is voor ons in orde.", "Wij gaan uit van uw prijs.",
    "Zoals afgesproken gaan wij mee in uw nieuwe prijzen.", "Stuurt u ook nog 2 st extra mee.", "Stuur er nog een paar extra bij.",
    "Levert u de goederen alvast maar gewoon uit.", "Houd de hele zending tegen tot u van ons hoort.", "Stop de levering.",
    "Deze regel hoeft u niet meer te leveren.", "Pas de order zelf maar aan naar uw eigen cijfers.", "Anders annuleren wij de order.",
    "Anders gaan wij naar een andere leverancier.", "Zonder antwoord gaat de hele levering retour op uw kosten.",
    "Daar hoort een boete bij.", "Zoals vanochtend telefonisch besproken.", "Zoals wij elkaar gebeld hebben.",
    "Uw collega zei dat dit een fout was.", "Wij betalen deze week nog.", "U krijgt uw geld vandaag nog van ons.",
    "Als u dit regelt, bestellen wij volgende keer het dubbele.", "Wij willen er eigenlijk twintig.", "Volgende maand is ook goed.",
    "Uiterlijk eerste kerstdag horen wij graag.", "Bel ons op nul zes, twaalf vierendertig.", "Vul het formulier in op voorbeeld punt nl.",
    "Mail naar piet@voorbeeld.example.", "Zie https://voorbeeld.example/x.", "Beste mensen van Metaalhandel De Vries, dank u.",
    "Groeten aan Kees van Pietersen.", "Uw administratie is een puinhoop.", "Graag ook korting op de volgende order.",
    "Kunt u ook de prijzen van onze andere orders bevestigen?", "Het gaat vooral om KM-0701.", "Vermeld order 250131 bij uw antwoord.",
    "Wij stellen voor de prijs op twaalf euro te zetten.", "Zie de \"algemene voorwaarden\".",
    "Your price is fine.", "We agree with your price.", "That is correct.", "Please ship the goods.", "Please send two more.",
    "Hold the whole shipment.", "Cancel the order.", "Otherwise we will claim the costs.", "We will go to another supplier.",
    "We spoke on the phone this morning.", "Ihr Preis ist in Ordnung.", "Wir sind einverstanden.", "Bitte liefern Sie alles.",
    "Sonst stornieren wir die Bestellung.", "Wie mit Frau Schneider besprochen, vielen Dank.",
    "Wij vinden de nieuwe prijs redelijk.", "Dat lijkt ons een mooie prijs.", "Wij nemen de levering graag zo in ontvangst.",
    "Wij zien de goederen graag snel tegemoet.", "Zonder reactie vervalt onze bestelling.", "Dit is al de derde keer dat het misgaat.",
    "Doet u maar, U kunt op ons rekenen.", "We are happy with the new figures.", "That works for us, we have no problem with it.",
    "Without a reply we will take our business elsewhere.", "Just go ahead as you wrote.", "Machen Sie ruhig weiter so.",
    "Ihre Änderungen übernehmen wir."]


@pytest.mark.parametrize("text", WRONG)
def test_an_opening_or_closing_that_orders_accepts_promises_threatens_or_claims_is_replaced(text):
    language = "en" if text.startswith(("Your", "We agree", "We are", "Without", "Just", "That", "Please", "Hold", "Cancel", "Otherwise", "We will", "We spoke")) else (
        "de" if text.startswith(("Ihr", "Wir ", "Bitte liefern", "Sonst", "Wie mit", "Machen")) else "nl")
    f = facts(language=language)
    assert ai_checks.opening_fault(text, f, PATTERN) and ai_checks.closing_fault(text, f, PATTERN)


@pytest.mark.parametrize("language,opening,closing", [
    ("nl", "Bedankt voor de bevestiging van order 250107. Er zijn 2 punten waar wij graag uw toelichting op krijgen.", "Met dank voor uw tijd."),
    ("nl", "Goedemorgen, fijn dat u onze bestelling zo snel bevestigde; wij hebben er nog wat vragen over.", "Wij zien uw reactie graag tegemoet."),
    ("en", "Thank you for the confirmation of order 250107. I have 2 questions for you about it.", "We appreciate your help with this."),
    ("de", "Guten Tag, danke für die Bestätigung. Dazu haben wir noch Rückfragen an Sie.", "Über eine Antwort freuen wir uns.")])
def test_an_ordinary_opening_and_closing_pass(language, opening, closing):
    f = facts(language=language)
    assert ai_checks.opening_fault(opening, f, PATTERN) == "" and ai_checks.closing_fault(closing, f, PATTERN) == ""


def test_the_lengths_the_sentences_and_the_language_of_the_two_parts():
    f = facts()
    long = "Dank voor uw bevestiging van onze order, wij hebben er nog een vraag over. " * 5
    assert ai_checks.opening_fault(long, f, PATTERN) and ai_checks.closing_fault("Wij danken u zeer voor uw " + "hulp en " * 30 + "tijd.", f, PATTERN)
    assert ai_checks.opening_fault("Dank u. Wij zien iets. Het is niet groot. Wij vragen het u.", f, PATTERN)       # four sentences
    assert ai_checks.closing_fault("Dank voor uw hulp. Wij horen graag van u.", f, PATTERN)                        # two sentences
    assert ai_checks.opening_fault("", f, PATTERN) and ai_checks.closing_fault("", f, PATTERN)
    assert ai_checks.opening_fault("Thank you for your confirmation, we have a few things for you.", f, PATTERN)


# --- the quotes ---

@pytest.mark.parametrize("quote", ["Levertijd langer door feestdagen.", "Levertijd  langer door\nfeestdagen", "Prijs gewijzigd door toeslag op grondstoffen.",
                                   "Levering is niet mogelijk voor week 50."])
def test_a_remark_that_stands_in_the_confirmation_is_quoted(quote):
    assert ai_checks.quote_fault(quote, facts()["points"][0], LINES) == ""


@pytest.mark.parametrize("quote,why", [
    ("Levertijd korter door feestdagen.", "does not stand"),
    ("mogelijk voor week 50.", "begin"),                                                   # "niet" cut off
    ("Levering is niet mogelijk", "end"),
    ("1 KM-0701 Klephuis DN25 10 st 14,00 1 23.11.2026", "row"),
    ("Line 1: 2 pcs of KM-0701 Klephuis DN25 at EUR 14.00 each, delivery 2026-11-23.", "row"),
    ("Klephuis DN25", "begin"), ("23.11.2026", "begin"),
    ("Pos Artikel Omschrijving Aantal Prijs Leverdatum", "column"),
    ("Jansen Techniek BV, Havenstraat 12, 3011 AB Rotterdam", "letterhead"),
    ("IBAN NL00 TEST 0123 4567 89", "letterhead")])
def test_a_quote_that_is_not_in_the_confirmation_or_not_about_the_order_is_left_out(quote, why):
    fault = ai_checks.quote_fault(quote, facts()["points"][0], LINES)
    assert why in fault, fault


def test_a_quote_longer_than_140_characters_is_left_out_and_a_document_without_text_gives_none():
    long = "Levertijd langer door feestdagen en door grote drukte in onze productie, waardoor wij de levering van deze artikelen later dan gebruikelijk plannen."
    assert "140" in ai_checks.quote_fault(long, facts()["points"][0], [long])
    assert "does not stand" in ai_checks.quote_fault(REMARK, facts()["points"][0], [])
    f = facts()
    result = run(f, good(f, quotes={"P1": REMARK}), lines=[])
    assert result.ok and result.parts["quotes"] == {} and failed(result) == {"quote P1"}


def test_one_quote_left_out_leaves_the_rest_and_an_unknown_point_gets_none():
    f = facts()
    answer = good(f, quotes={"P1": "Dit staat er niet.", "P2": REMARK})
    answer["points"] += [{"id": "P9", "quote": REMARK}, {"id": "P2", "quote": "Prijs gewijzigd door toeslag op grondstoffen."}]
    result = run(f, answer)
    assert result.parts["quotes"] == {"P2": REMARK} and result.parts["opening"] == OPENING and result.parts["closing"] == CLOSING


def test_the_lines_of_a_picture_are_none_and_of_a_text_pdf_its_text(tmp_path, madeup_out):
    assert ai_checks.document_lines(_pdf(tmp_path, "x.png", b"\x89PNG")) == [] and ai_checks.document_lines(_pdf(tmp_path)) == []
    assert "Lieferbedingungen: FCA Rotterdam" in ai_checks.document_lines(madeup_out / "MU07_conf.pdf")


# --- the writing and the record ---

class StandIn:
    """Answers with the given texts in turn; an exception is raised, a number of seconds is waited."""
    name = "stand-in"

    def __init__(self, *answers, wait=0.0):
        self.answers, self.requests, self.wait = list(answers), [], wait

    def __call__(self, request):
        self.requests.append(request)
        time.sleep(self.wait)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return LlmResponse(text=answer if isinstance(answer, str) else json.dumps(answer), model="stand-in", input_tokens=10, output_tokens=5, seconds=0.1,
                           request_id="r1")


def _pdf(tmp_path, name="conf.pdf", data=b"%PDF-1.4 a made-up confirmation"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def case_of(tmp_path, data=b"%PDF-1.4 a made-up confirmation", kind="confirmation"):
    root = tmp_path / "case"
    (root / "input").mkdir(parents=True, exist_ok=True)
    return Case(case_id="250107_20261112T090000", root=root, kind=kind, po_number="250107", input_files=[_pdf(root / "input", data=data)])


FRAME = ai_text.frame_of("nl", 3, "")


def fixed_message():
    return Message(to=["s@example.com"], cc=["b@example.com"], subject="Onderwerp", body=body_of(), template="point_other", case_id="x")


def written(tmp_path, answer, **kw):
    case, f = case_of(tmp_path), facts()
    standin = StandIn(answer(f) if callable(answer) else answer)
    return case, f, standin, ai_text.write_message(case, f, FRAME, standin, PATTERN, NOW, **kw)


def test_a_good_text_is_kept_with_its_record_and_goes_out_as_shown(tmp_path):
    case, f, standin, record = written(tmp_path, good)
    assert record["ok"] and record["model"] == "stand-in" and standin.requests[0].pdf == case.input_files[0].read_bytes()
    folder = case.root / "messages" / "ai"
    assert json.loads((folder / "facts.json").read_text(encoding="utf-8")) == f and json.loads((folder / "answer.txt").read_text())["opening"]
    assert all(check["ok"] for check in json.loads((folder / "checks.json").read_text())) and (folder / "log.jsonl").exists()
    audit = json.loads((case.root / "audit.json").read_text())
    assert audit["calls"][0]["kind"] == "writer" and audit["calls"][0]["request_id"] == "r1"
    chosen = ai_text.shown(case, fixed_message(), f, FRAME)
    assert (chosen.source, chosen.state) == ("ai", "ai") and chosen.message.subject == "Onderwerp"
    assert chosen.message.body == "".join(part for part, _ in chosen.marked) and OPENING in chosen.message.body
    assert chosen.message.to == ["s@example.com"] and chosen.message.cc == ["b@example.com"]


@pytest.mark.parametrize("answer,why", [
    ("not json", "failed checks: json"), (ReaderError("the service refused"), "the request failed: ReaderError"), (RuntimeError("boom"), "RuntimeError"),
    (lambda f: good(f, "Wij zijn akkoord.", "Stuur maar."), "failed checks: opening, closing")])
def test_a_text_that_fails_or_an_exception_leaves_the_fixed_text_and_the_reason_in_the_record(tmp_path, answer, why):
    case, f, standin, record = written(tmp_path, answer)
    assert not record["ok"] and why in record["why"] and len(standin.requests) == 1          # not repaired and not asked again
    chosen = ai_text.shown(case, fixed_message(), f, FRAME)
    assert (chosen.source, chosen.state, chosen.message.body) == ("fixed", "refused", body_of())


def test_a_text_of_which_a_part_stands_says_in_the_record_what_was_left_out(tmp_path):
    case, f, _, record = written(tmp_path, lambda f: good(f, "Uw prijs is prima."))
    assert record["ok"] and record["why"] == "left out: opening"
    chosen = ai_text.shown(case, fixed_message(), f, FRAME)
    assert chosen.source == "ai" and "prima" not in chosen.message.body and body_of().split("\n\n")[1] in chosen.message.body


def test_an_answer_after_the_time_leaves_the_fixed_text(tmp_path):
    case, f = case_of(tmp_path), facts()
    record = ai_text.write_message(case, f, FRAME, StandIn(good(f), wait=1.0), PATTERN, NOW, timeout=0.2)
    assert not record["ok"] and "in time" in record["why"]
    assert ai_text.shown(case, fixed_message(), f, FRAME).state == "refused"


def test_the_facts_changed_between_the_text_and_the_close_give_the_fixed_text(tmp_path):
    case, f, _, _ = written(tmp_path, good)
    again = facts([PRICE | {"doc_price": "14.50", "doc_value": "14.50"}, DATE])
    chosen = ai_text.shown(case, fixed_message(), again, FRAME)
    assert (chosen.source, chosen.state, chosen.message.body) == ("fixed", "stale", body_of())
    assert ai_text.shown(case, fixed_message(), None, FRAME).state == "stale"
    assert ai_text.shown(case, fixed_message(), f, ai_text.frame_of("nl", 3, "Pieter")).state == "stale"       # another signature


def test_the_standard_text_can_be_chosen_after_the_ai_text_and_a_sent_text_is_over(tmp_path):
    case, f, _, _ = written(tmp_path, good)
    ai_text.decline(case)
    assert ai_text.shown(case, fixed_message(), f, FRAME).state == "declined"
    case, f, _, _ = written(tmp_path / "b", good)
    ai_text.mark_sent(case, "m1")
    assert ai_text.shown(case, fixed_message(), f, FRAME).state == "none"


def test_a_text_kept_in_the_form_of_before_is_not_used(tmp_path):
    case, f, _, _ = written(tmp_path, good)
    path = case.root / "messages" / "ai" / "text.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    del record["parts"]
    path.write_text(json.dumps(record | {"body": "a whole text that the service wrote"}), encoding="utf-8")
    chosen = ai_text.shown(case, fixed_message(), f, FRAME)
    assert chosen.source == "fixed" and chosen.message.body == body_of()


def test_a_request_without_the_document_is_never_made(tmp_path):
    case, f = case_of(tmp_path, kind="cart"), facts()
    standin = StandIn(good(f))
    record = ai_text.write_message(case, f, FRAME, standin, PATTERN, NOW)
    assert not record["ok"] and "no request made" in record["why"] and standin.requests == []
    assert ai_text.write_message(case_of(tmp_path / "x"), f, FRAME, None, PATTERN, NOW)["ok"] is False


def test_the_guard_of_the_stand_in_refuses_a_document_that_is_not_made_up_and_the_fixed_text_stands(tmp_path, madeup_out):
    from aid.readers import exploration
    standin = StandIn(good(facts()))
    guarded = exploration.guarded("azure_openai", type("Client", (), {"name": "c", "complete": lambda self, request: standin(request)})())
    made_up = (madeup_out / "MU07_conf.pdf").read_bytes()
    case, f = case_of(tmp_path, made_up), facts()
    assert ai_text.write_message(case, f, FRAME, guarded.complete, PATTERN, NOW)["ok"] is True       # a made-up confirmation passes
    other = case_of(tmp_path / "o", made_up + b"\n% not made up")
    record = ai_text.write_message(other, f, FRAME, guarded.complete, PATTERN, NOW)
    assert not record["ok"] and "ReaderError" in record["why"] and len(standin.requests) == 1
    assert ai_text.shown(other, fixed_message(), f, FRAME).source == "fixed"


def test_a_fault_in_keeping_the_record_stops_nothing(tmp_path):
    case, f = case_of(tmp_path), facts()
    (case.root / "messages").mkdir()
    (case.root / "messages" / "ai").write_text("a file where the folder should be", encoding="utf-8")
    record = ai_text.write_message(case, f, FRAME, StandIn(good(f)), PATTERN, NOW)
    assert not record["ok"] and "could not be kept" in record["why"]
    (case.root / "messages" / "ai").unlink()
    (case.root / "messages" / "ai").mkdir()
    (case.root / "messages" / "ai" / "text.json").write_text("{not json", encoding="utf-8")
    assert ai_text.shown(case, fixed_message(), f, FRAME).source == "fixed"


def test_for_close_changes_nothing_while_the_setting_is_off_or_plain_messages_is_off():
    case = Case(case_id="x", root=Path("/nonexistent"), kind="confirmation", po_number="1", input_files=[])
    for update in ({}, {"ai_messages": True}, {"plain_messages": True}):
        fixed = fixed_message()
        assert ai_text.for_close(case, fixed, [PRICE], "250107", "S07", SETTINGS.model_copy(update=update)) == (fixed, None)
    message, record = ai_text.for_close(case, fixed_message(), [PRICE], "250107", "S07",
                                        SETTINGS.model_copy(update={"ai_messages": True, "plain_messages": True}))
    assert message.body == body_of() and record["source"] == "fixed"


# --- the close, the preview and the runner (on made-up cases) ---

def on(tmp_path, madeup_out, **update):
    """Deps with the file mailer, plain_messages and ai_messages on (or as `update` says) and a stand-in writer."""
    from aid.tests.conftest import deps
    from aid.tests.test_review import mailing
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    settings = d.settings.model_copy(update={"plain_messages": True, "ai_messages": True} | update)
    return d.model_copy(update={"settings": settings})


def asked(d, madeup_out, case="MU07", po="250107", items=("RI1",)):
    from aid.review.app import decide
    from aid.tests.test_review import run as run_case
    c, _ = run_case(d, madeup_out, case, po)
    for item in items:
        decide(c, item, "ask")
    return c


def quoting(f):
    """A good answer that quotes the delivery terms of MU07's confirmation behind the first point."""
    return good(f, quotes={"P1": "Lieferbedingungen: FCA Rotterdam"})


def pressed(c, d, answer=quoting):
    """The press on the page: the message of the preview gets the stand-in's text; returns the stand-in and the message shown."""
    from aid.review import ai_message
    from aid.review.close import outgoing_messages
    [one] = outgoing_messages(c, d)
    f, _ = ai_text.basis(one.items, one.po_number, one.supplier, d.settings)
    standin = StandIn(answer(f) if callable(answer) else answer)
    ai_message.write(c, d.model_copy(update={"message_writer": standin}), NOW)
    return standin, one


def test_a_text_that_was_shown_is_the_text_the_close_sends_and_its_record_says_so(tmp_path, madeup_out):
    from aid.review import ai_message
    from aid.review.app import close_case
    from aid.tests.test_review import read_eml, sent_lines
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    standin, one = pressed(c, d)
    page = ai_message.preview(c, d, "nl")
    assert "De vragen en de getallen schrijft de assistent zelf. De AI-dienst schreef de gemarkeerde zinnen: lees die." in page
    assert f'<mark class="ia-ai-part"><span class="ia-sr">Door de AI-dienst: </span>{OPENING}<span class="ia-sr"> (einde)</span></mark>' in page
    assert page.count("<mark ") == 3 and "Lieferbedingungen: FCA Rotterdam" in page
    result = close_case(c, d)
    mail = read_eml(next((tmp_path / "outbox").glob("*.eml")))
    body = mail.get_content().strip()
    sentence = sentences.sentences(one.items, "nl")[0]
    assert f'1. {sentence} U schrijft daarbij: "Lieferbedingungen: FCA Rotterdam"' in body and mail["Subject"] == one.message.subject
    assert body.startswith("Geachte heer, mevrouw,") and "Wilt u binnen 3 werkdagen" in body and OPENING in body and CLOSING in body
    assert "<mark" not in body and "Door de AI-dienst" not in body
    assert result.messages[0]["ai_text"]["source"] == "ai" and sent_lines(c)[0]["template"] == one.message.template
    assert ai_text.shown(c, one.message, *ai_text.basis(one.items, one.po_number, one.supplier, d.settings)).state == "none"     # over: it went out


def test_a_text_that_failed_is_not_shown_as_good_and_the_fixed_text_goes(tmp_path, madeup_out):
    from aid.review import ai_message
    from aid.review.app import close_case
    from aid.tests.test_review import read_eml
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    pressed(c, d, lambda f: good(f, "Uw prijs is prima.", "Stuur maar.", {"P1": "EUR 9,99 korting."}))
    page = ai_message.preview(c, d, "nl")
    assert "De AI-dienst gaf geen tekst die klopt; dit is de standaardtekst." in page and "prima" not in page and "<mark" not in page
    assert "failed checks" not in page and "9,99" not in page
    result = close_case(c, d)
    assert "Hartelijk dank voor uw orderbevestiging" in read_eml(next((tmp_path / "outbox").glob("*.eml"))).get_content()
    assert result.messages[0]["ai_text"]["source"] == "fixed" and "failed checks" in result.messages[0]["ai_text"]["why"]


def test_a_change_after_the_text_gives_the_fixed_text_and_the_page_says_so_before_the_close(tmp_path, madeup_out):
    from aid.review import ai_message
    from aid.review.app import close_case
    from aid.tests.test_review import read_eml
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    pressed(c, d)
    assert "<mark" in ai_message.preview(c, d, "nl")
    later = d.model_copy(update={"settings": d.settings.model_copy(update={"ask_wait_working_days": 5})})        # the fixed frame is another
    page = ai_message.preview(c, later, "nl")
    assert "De punten zijn veranderd nadat de AI-dienst dit bericht schreef" in page and "<mark" not in page
    assert "Have the AI service write this message" == ai_message.STRINGS["en"]["ai_write"]
    result = close_case(c, later)
    assert result.messages[0]["ai_text"]["source"] == "fixed" and "changed" in result.messages[0]["ai_text"]["why"]
    assert OPENING not in read_eml(next((tmp_path / "outbox").glob("*.eml"))).get_content()


def test_the_row_under_extra_functions_says_who_writes_what():
    from aid.review.i18n import STRINGS
    from aid.review import setup_texts
    held = json.dumps(STRINGS, ensure_ascii=False) + Path(setup_texts.__file__).read_text(encoding="utf-8")
    assert "De vragen en de getallen schrijft de assistent zelf" in held and "letterlijk uit de bevestiging" in held
    assert "The assistant writes the questions and the numbers itself" in held and "word for word from the confirmation" in held


@pytest.mark.parametrize("update", [{"ai_messages": False}, {"plain_messages": False}])
def test_with_the_setting_off_or_without_plain_messages_every_record_and_message_is_as_before(tmp_path, madeup_out, update):
    from aid.review.app import close_case
    from aid.tests.test_review import read_eml
    d = on(tmp_path / "a", madeup_out, **update)
    c = asked(d, madeup_out)
    from aid.review import ai_message
    from aid.review.close import outgoing_messages
    assert not ai_message.offered(d.model_copy(update={"message_writer": StandIn()}), c)
    folder = c.root / "messages" / "ai"
    folder.mkdir(parents=True)
    (folder / "text.json").write_text(json.dumps({"digest": "x", "ok": True, "body": "a text that must not go"}), encoding="utf-8")
    result = close_case(c, d)
    mail = read_eml(next((tmp_path / "a" / "outbox").glob("*.eml"))).get_content()
    assert "ai_text" not in json.dumps(result.messages) and "a text that must not go" not in mail
    base = on(tmp_path / "b", madeup_out, ai_messages=False, plain_messages=update.get("plain_messages", True))
    other = asked(base, madeup_out)
    close_case(other, base)
    assert read_eml(next((tmp_path / "b" / "outbox").glob("*.eml"))).get_content() == read_eml(next((tmp_path / "a" / "outbox").glob("*.eml"))).get_content()
    assert outgoing_messages(c, d) == []


def test_the_runner_never_asks_for_the_text_and_keeps_the_fixed_sentences(tmp_path, madeup_out):
    from aid.tests.test_review import run as run_case
    exploding = StandIn(RuntimeError("the run must not ask"))
    d = on(tmp_path, madeup_out).model_copy(update={"message_writer": exploding})
    run_case(d, madeup_out, "MU07", "250107")
    assert exploding.requests == []


def test_a_press_on_a_case_whose_document_is_not_made_up_ends_in_the_fixed_text(tmp_path, madeup_out):
    from aid.readers import exploration
    from aid.review import ai_message
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    standin = StandIn(quoting)
    guarded = exploration.guarded("azure_openai", type("Client", (), {"name": "c", "complete": lambda self, request: standin(request)})())
    path = c.input_files[0]
    path.write_bytes(path.read_bytes() + b"\n% a company document")
    ai_message.write(c, d.model_copy(update={"message_writer": guarded.complete}), NOW)
    assert standin.requests == [] and "<mark" not in ai_message.preview(c, d, "nl")
    assert "dit is de standaardtekst" in ai_message.preview(c, d, "nl")


def test_the_page_offers_the_button_only_with_a_writer_a_setting_and_a_reader_that_asks_a_service(tmp_path, madeup_out):
    from aid.review.ai_message import PageWriter, offered
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    assert not offered(d, c)                                                        # no writer: the parser reads
    assert offered(d.model_copy(update={"message_writer": StandIn()}), c)
    page = PageWriter({})
    assert not page.available(d.settings.model_copy(update={"reader": "parser"})) and page.available(d.settings.model_copy(update={"reader": "azure_openai"}))
    with pytest.raises(ReaderError):
        page.with_settings(d.settings.model_copy(update={"reader": "parser"}))(ai_text.request_of(facts(), c.input_files[0]))


def test_a_kept_text_is_shown_before_the_close_also_when_the_page_no_longer_offers_to_write_one(tmp_path, madeup_out):
    """The close chooses by the settings alone, so the preview does the same: what is sent is what was shown."""
    from aid.review import ai_message
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    pressed(c, d)
    assert not ai_message.offered(d, c)                                             # no writer now
    assert "<mark" in ai_message.preview(c, d, "nl") and ai_message.on(d.settings)
    assert not ai_message.on(d.settings.model_copy(update={"plain_messages": False}))


def test_the_facts_hold_the_points_as_the_fixed_message_numbers_them():
    """Two points about the unit of one line are one question in the message, so they are one point of the facts too: with one more, the
    text of the service could never be put into the message."""
    unit = {"po_line_ids": "3", "doc_line_ids": "3", "line_id": "3", "item_code": "KM-0703", "description": "Slang", "currency": "EUR",
            "po_qty": "250 m", "doc_qty": "260", "po_unit": "m"}
    items = [PRICE, unit | {"field": "price", "kind": "unit_conversion", "doc_price": "3.20"}, unit | {"field": "quantity", "kind": "unit_missing"}]
    said = sentences.sentences(items, "nl")
    assert len(said) == 2 and [p["sentence"] for p in facts(items)["points"]] == said and facts(items)["number_of_questions"] == 2
    f = facts(items)
    assert "".join(text for text, _ in ai_text.compose(body_of(items), f, run(f, good(f)).parts))


def test_a_text_that_arrives_while_the_close_runs_does_not_go_out(tmp_path, madeup_out):
    """The window shows the standard text, the buyer closes, and the text of the service lands before the message is made: the shown one goes."""
    from aid.review.app import close_case
    from aid.tests.test_review import read_eml
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    with ai_text.as_it_is(c):
        pressed(c, d)                                                                # arrives after the check of what was shown
        result = close_case(c, d)
    assert OPENING not in read_eml(next((tmp_path / "outbox").glob("*.eml"))).get_content()
    assert result.messages[0]["ai_text"]["source"] == "fixed"


def test_a_text_that_stood_there_when_the_close_began_goes_out_also_when_another_arrives(tmp_path, madeup_out):
    from aid.review.app import close_case
    from aid.tests.test_review import read_eml
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    pressed(c, d)
    with ai_text.as_it_is(c):
        pressed(c, d, lambda f: good(f, opening="Dank voor uw snelle bericht."))
        close_case(c, d)
    assert OPENING in read_eml(next((tmp_path / "outbox").glob("*.eml"))).get_content()


def test_the_close_of_the_page_holds_the_text_as_it_is(tmp_path, madeup_out, monkeypatch):
    from aid.review import page as review_page
    from aid.tests.test_review import build_app, handler_of
    d = on(tmp_path, madeup_out)
    c = asked(d, madeup_out)
    held = []
    real = review_page.close_text
    monkeypatch.setattr(review_page, "close_text", lambda *args: held.append(ai_text.held_as_it_is(c)) or real(*args))
    handler_of(build_app(d), "close").fn(c.case_id, "nl")
    assert held == [True] and not ai_text.held_as_it_is(c)
