"""Tests of the plain sentences of the questions to a supplier (aid/messaging/sentences.py): the forms of a number, a price, a day and a
unit in each language, the facts a finding gives, the sentence of each kind of point in Dutch, English and German, and the message
made of them. The check that no kind of point shows an empty value, an internal word or the same sentence twice is the last test."""
import re

import pytest

from aid.comparison import Flag, Uncompared
from aid.execution.ops import WriteOp
from aid.messaging import sentences
from aid.schema import DocLine, DocValue

LANGUAGES = ("nl", "en", "de")


def dv(value: str | None, text: str | None = None) -> DocValue:
    """A value as a reader gives it: its normal form and the text as printed (the normal form when no text is given)."""
    return DocValue(value=value, text=value if text is None else text)


def line(line_id: str = "1", code: str = "KM-0701", description: str = "Klephuis DN25", quantity: str | None = "12", unit: str | None = "pc",
         unit_text: str | None = "st", price: str | None = "12.50", basis: str | None = None, date: str | None = "2026-11-16",
         discount: str | None = None, price_text: str | None = None) -> DocLine:
    """A line of a made-up purchase order or confirmation."""
    return DocLine(line_id=line_id, item_code=dv(code), description=dv(description), quantity=dv(quantity), unit=dv(unit, unit_text),
                   unit_price=dv(price, price_text), price_basis=dv(basis), discount_pct=dv(discount), delivery_date=dv(date))


PO = {"1": line(), "2": line("2", "KM-0702", "O-ring 20 mm", "100", "pc", "st", "0.40", "100")}
DOC = {"1": line(unit_text="Stk", price="14.00", date="2026-11-30"), "2": line("2", "KM-0702", "O-ring 20 mm", "100", "pc", "Stk", "0.40", "100"),
       "3": line("3", "KM-1803", "Afdichtingsset pomp", "2", "pc", "Stk", "4.00", None, None)}


def flag(field: str, detail: str, po: str | None, doc: str | None, po_lines=("1",), doc_lines=("1",)) -> Flag:
    return Flag(flag_id="F1", field=field, po_line_ids=list(po_lines), doc_line_ids=list(doc_lines), po_value=None if po is None else dv(po),
                doc_value=None if doc is None else dv(doc), detail=detail)


def facts_of(finding, po_lines=PO, doc_lines=DOC, po_currency="EUR", doc_currency="EUR") -> dict:
    return sentences.facts(finding, po_lines, doc_lines, po_currency, doc_currency)


def item_of(finding, **more) -> dict:
    """The item a question holds for the finding: the routing's strings, the facts and the line of the PO."""
    base = {"po_line_ids": ", ".join(finding.po_line_ids), "doc_line_ids": ", ".join(finding.doc_line_ids), "field": finding.field,
            "po_value": finding.po_value.value if getattr(finding, "po_value", None) else "",
            "doc_value": finding.doc_value.value if getattr(finding, "doc_value", None) else ""}
    return base | facts_of(finding) | more


# --- the forms of the language ---

@pytest.mark.parametrize("language, expected", [("nl", "12,50"), ("de", "12,50"), ("en", "12.50")])
def test_a_number_has_the_decimal_mark_of_the_language(language, expected):
    assert sentences.number_text("12.50", language) == expected


def test_a_whole_number_has_no_decimals_and_a_money_amount_has_its_currency_in_the_place_of_the_language():
    assert sentences.number_text("12", "nl") == "12"
    assert sentences.money_text("12.50", "EUR", "nl") == "EUR 12,50"
    assert sentences.money_text("12.50", "EUR", "en") == "EUR 12.50"
    assert sentences.money_text("12.50", "EUR", "de") == "12,50 EUR"
    assert sentences.money_text("12.50", None, "nl") == "12,50"


@pytest.mark.parametrize("language, day, week, span", [
    ("nl", "16-11-2026", "week 48 (23-11-2026 t/m 27-11-2026)", "30-11-2026 t/m 04-12-2026"),
    ("en", "16 November 2026", "week 48 (23 to 27 November 2026)", "30 November to 4 December 2026"),
    ("de", "16.11.2026", "KW 48 (23.11.2026 bis 27.11.2026)", "30.11.2026 bis 04.12.2026")])
def test_a_delivery_date_is_a_day_a_week_or_a_range_as_the_language_writes_it(language, day, week, span):
    assert sentences.delivery_text("2026-11-16", language) == day
    assert sentences.delivery_text("2026-W48", language) == week
    assert sentences.delivery_text("2026-11-30/2026-12-04", language) == span


def test_a_unit_is_as_the_side_prints_it_and_the_internal_word_is_never_shown():
    assert sentences.unit_text("pc", "Stk", "nl") == "Stk"
    assert sentences.unit_text("pc", None, "nl") == "stuks"
    assert sentences.unit_text("pc", None, "en") == "pieces"
    assert sentences.unit_text("pc", None, "de") == "Stück"
    assert sentences.unit_text(None, None, "nl") == ""


# --- the facts of a finding ---

def test_the_facts_of_a_quantity_flag_hold_the_quantities_with_the_unit_of_each_side():
    facts = facts_of(flag("quantity", "different", "12", "10"))
    assert facts.items() >= {"kind": "quantity_different", "po_qty": "12", "po_unit": "st", "doc_qty": "10", "doc_unit": "Stk"}.items()
    assert facts["line_id"] == "1" and facts["item_code"] == "KM-0701" and facts["description"] == "Klephuis DN25"
    assert facts_of(flag("quantity", "missing on the document", "12", None))["kind"] == "quantity_missing"


def test_the_facts_of_a_price_flag_hold_the_prices_the_basis_and_the_currency():
    facts = facts_of(flag("price", "different", "0.40", "0.42", ("2",), ("2",)))
    assert facts["kind"] == "price" and facts["po_price"] == "0.40" and facts["doc_price"] == "0.42"
    assert facts["per"] == "100 st" and facts["currency"] == "EUR"
    assert facts_of(flag("price", "missing on the document", "12.50", None))["kind"] == "price_missing"


def test_the_facts_of_a_price_after_a_discount_hold_the_discount():
    doc = DOC | {"1": line(price="20.00", discount="5", unit_text="Stk")}
    assert facts_of(flag("price", "different", "12.50", "19.00"), doc_lines=doc)["doc_discount"] == "5"


def test_the_facts_of_the_other_flags_name_their_kind():
    assert facts_of(flag("delivery_date", "later", "2026-11-16", "2026-11-30"))["kind"] == "delivery"
    assert facts_of(flag("delivery_date", "missing on the document", "2026-11-16", None))["kind"] == "delivery_missing"
    assert facts_of(flag("unit", "different", "pc", "box"))["kind"] == "unit_different"
    assert facts_of(flag("unit", "missing on the document", "pc", None))["kind"] == "unit_missing"
    assert facts_of(flag("line_presence", "missing line", "KM-0702", None, ("2",), ()))["kind"] == "line_missing"
    assert facts_of(flag("required_info", "missing on the document", "DAP Rotterdam", None, (), ()))["kind"] == "incoterm_missing"
    assert facts_of(flag("required_info", "different", "DAP Rotterdam", "EXW", (), ()))["kind"] == "incoterm_different"


def test_the_facts_of_an_extra_line_describe_the_line_of_the_document():
    facts = facts_of(flag("line_presence", "extra line", None, "KM-1803", (), ("3",)))
    assert facts["kind"] == "line_extra" and facts["doc_line"] == "KM-1803 (Afdichtingsset pomp), 2 Stk"


def test_the_facts_of_an_uncompared_item_name_their_kind_and_what_the_sentence_needs():
    merged = facts_of(Uncompared(field="price", po_line_ids=["1", "2"], doc_line_ids=["1"], reason="merged line"))
    assert merged["kind"] == "merged" and merged["codes"] == "KM-0701, KM-0702" and merged["doc_qty"] == "12" and merged["doc_unit"] == "Stk"
    conversion = facts_of(Uncompared(field="quantity", po_line_ids=["1"], doc_line_ids=["1"], reason="unknown unit conversion"))
    assert conversion["kind"] == "unit_conversion" and conversion["po_unit"] == "st" and conversion["doc_unit"] == "Stk"
    uncertain = facts_of(Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["3"], reason="match uncertain"))
    assert uncertain["kind"] == "uncertain" and uncertain["doc_text"] == "Afdichtingsset pomp"
    assert facts_of(Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="no PO price")).get("kind", "") == ""


def test_a_total_only_item_names_the_amount_its_row_prints():
    row = "1 KM-0701 Klephuis DN25 12 Stk 150,00"
    printed = line(price=None, unit_text="Stk").model_copy(update={"description": DocValue(value="Klephuis DN25", text="Klephuis DN25",
                                                                                          source={"page": 1, "line": 7, "text": row})})
    facts = facts_of(Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="total only"), doc_lines={"1": printed})
    assert facts["kind"] == "total_only" and facts["doc_total"] == "150,00" and facts["per"] == "st"


def test_which_uncompared_items_can_be_asked_about():
    assert sentences.askable(Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="merged line"))
    assert not sentences.askable(Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="no PO price"))
    assert not sentences.askable(Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="unreadable or unverified source"))
    assert sentences.askable(flag("price", "different", "12.50", "14.00"))
    assert sentences.askable_reason("merged line") and not sentences.askable_reason("no PO date")


# --- the sentence of a point ---

def test_a_price_sentence_in_each_language():
    item = item_of(flag("price", "different", "12.50", "14.00"))
    assert sentences.sentence(item, "nl") == ("Regel 1, KM-0701 (Klephuis DN25): onze prijs is EUR 12,50 per st, uw bevestiging noemt "
                                              "EUR 14,00 per st. Kunt u dit toelichten of corrigeren?")
    assert sentences.sentence(item, "en") == ("Line 1, KM-0701 (Klephuis DN25): our price is EUR 12.50 per st; your confirmation says "
                                              "EUR 14.00 per st. Could you explain or correct this?")
    assert sentences.sentence(item, "de") == ("Position 1, KM-0701 (Klephuis DN25): Unser Preis beträgt 12,50 EUR pro st, Ihre Bestätigung "
                                              "nennt 14,00 EUR pro st. Können Sie das erläutern oder korrigieren?")


def test_a_price_sentence_names_the_basis():
    finding = flag("price", "different", "0.40", "0.42", ("2",), ("2",))
    item = item_of(finding) | facts_of(finding, doc_lines={"2": line("2", "KM-0702", "O-ring 20 mm", "100", "pc", "Stk", "0.42", "100")})
    assert "EUR 0,40 per 100 st" in sentences.sentence(item, "nl") and "EUR 0,42 per 100 st" in sentences.sentence(item, "nl")


def test_a_quantity_sentence_gives_each_side_its_own_unit():
    item = item_of(flag("quantity", "different", "12", "10"))
    assert sentences.sentence(item, "nl") == ("Regel 1, KM-0701 (Klephuis DN25): wij bestelden 12 st, uw bevestiging noemt 10 Stk. "
                                              "Welk aantal klopt?")
    assert "we ordered 12 st; your confirmation says 10 Stk. Which quantity is correct?" in sentences.sentence(item, "en")
    assert "Wir haben 12 st bestellt, Ihre Bestätigung nennt 10 Stk. Welche Menge ist richtig?" in sentences.sentence(item, "de")


def test_a_delivery_date_sentence_writes_the_dates_as_the_language_does():
    item = item_of(flag("delivery_date", "later", "2026-11-16", "2026-11-30/2026-12-04"))
    assert sentences.sentence(item, "nl") == ("Regel 1, KM-0701 (Klephuis DN25): onze leverdatum is 16-11-2026, uw bevestiging noemt "
                                              "30-11-2026 t/m 04-12-2026. Kunt u onze leverdatum aanhouden, of is de nieuwe datum definitief?")
    assert "our delivery date is 16 November 2026; your confirmation says 30 November to 4 December 2026" in sentences.sentence(item, "en")
    assert "Unser Liefertermin ist 16.11.2026, Ihre Bestätigung nennt 30.11.2026 bis 04.12.2026" in sentences.sentence(item, "de")


def test_a_missing_value_is_said_in_words_and_never_left_empty():
    quantity = item_of(flag("quantity", "missing on the document", "12", None))
    assert sentences.sentence(quantity, "nl") == ("Regel 1, KM-0701 (Klephuis DN25): uw bevestiging noemt geen aantal; wij bestelden 12 st. "
                                                  "Kunt u het aantal bevestigen?")
    incoterm = item_of(flag("required_info", "missing on the document", "DAP Rotterdam", None, (), ()))
    assert sentences.sentence(incoterm, "nl") == ("Leveringsvoorwaarde (Incoterm): uw bevestiging noemt er geen; onze order zegt DAP Rotterdam. "
                                                  "Kunt u bevestigen dat DAP Rotterdam geldt?")
    assert "Lieferbedingung (Incoterm): Ihre Bestätigung nennt keine; laut unserer Bestellung gilt DAP Rotterdam." in sentences.sentence(incoterm, "de")


def test_a_line_missing_and_an_extra_line():
    missing = item_of(flag("line_presence", "missing line", "KM-0702", None, ("2",), ()))
    assert sentences.sentence(missing, "nl") == ("Regel 2, KM-0702 (O-ring 20 mm): deze regel staat niet op uw bevestiging (wij bestelden 100 st). "
                                                 "Levert u deze regel ook?")
    extra = item_of(flag("line_presence", "extra line", None, "KM-1803", (), ("3",)))
    assert sentences.sentence(extra, "nl") == ("Uw bevestiging bevat een regel die wij niet hebben besteld: KM-1803 (Afdichtingsset pomp), "
                                               "2 Stk. Kunt u deze regel laten vervallen, of uitleggen waarom hij erbij staat?")
    assert "Ihre Bestätigung enthält eine Position, die wir nicht bestellt haben" in sentences.sentence(extra, "de")


def test_an_uncompared_point_has_its_own_sentence():
    merged = item_of(Uncompared(field="price", po_line_ids=["1", "2"], doc_line_ids=["1"], reason="merged line"))
    assert sentences.sentence(merged, "nl") == ("Uw bevestiging noemt KM-0701, KM-0702 samen op één regel (12 Stk). Kunt u per artikel het aantal, "
                                                "de prijs en de leverdatum geven?")
    conversion = item_of(Uncompared(field="quantity", po_line_ids=["1"], doc_line_ids=["1"], reason="unknown unit conversion"))
    assert sentences.sentence(conversion, "en") == ("Line 1, KM-0701 (Klephuis DN25): we ordered 12 st, your confirmation says 12 Stk. "
                                                    "Which unit is right, and how many st is 12 Stk?")
    uncertain = item_of(Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["3"], reason="match uncertain"))
    assert sentences.sentence(uncertain, "nl") == ("Wij kunnen uw regel \"Afdichtingsset pomp\" niet met zekerheid koppelen aan onze regel 1 "
                                                   "(KM-0701). Welke regel van onze order bedoelt u?")


def test_an_item_with_nothing_to_say_has_no_sentence():
    assert sentences.sentence({"po_line_ids": "1", "doc_line_ids": "1", "field": "price", "po_value": "", "doc_value": ""}, "nl") is None


def test_an_item_of_an_older_record_gets_its_kind_from_its_field_and_values():
    old = {"po_line_ids": "1", "doc_line_ids": "1", "field": "price", "po_value": "12.50", "doc_value": "14.00"}
    assert "12,50" in sentences.sentence(old, "nl") and "14,00" in sentences.sentence(old, "nl")
    assert sentences.kind_of(old | {"doc_value": ""}) == "price_missing"
    assert sentences.kind_of({"field": "line_presence", "po_value": "", "doc_value": "KM-1"}) == "line_extra"


def test_the_sentences_of_several_points_leave_out_what_says_the_same_twice():
    first = item_of(Uncompared(field="price", po_line_ids=["1", "2"], doc_line_ids=["1"], reason="merged line"))
    second = item_of(Uncompared(field="quantity", po_line_ids=["1", "2"], doc_line_ids=["1"], reason="merged line"))
    assert len(sentences.sentences([first, second], "nl")) == 1


# --- the message ---

def test_a_message_numbers_its_sentences_and_says_how_many_questions_in_its_subject():
    items = [item_of(flag("price", "different", "12.50", "14.00")), item_of(flag("quantity", "different", "12", "10"))]
    subject, body = sentences.question(items, "250121", "nl", 3, "Pieter Jansen", plain=True)
    assert subject == "PO 250121: 2 vragen over uw orderbevestiging"
    assert body.startswith("Geachte heer, mevrouw,\n\nHartelijk dank voor uw orderbevestiging van onze inkooporder PO 250121. Wij hebben 2 vragen over de bevestiging:\n\n1. Regel 1")
    assert "\n2. Regel 1, KM-0701 (Klephuis DN25): wij bestelden 12 st" in body
    assert "Wilt u binnen 3 werkdagen antwoorden door op deze e-mail te reageren?" in body and body.endswith("Met vriendelijke groet,\n\nInkoop\nPieter Jansen")
    assert "|" not in body and "-+-" not in body


def test_the_subject_of_one_question_and_of_each_language():
    items = [item_of(flag("price", "different", "12.50", "14.00"))]
    assert sentences.question(items, "250121", "nl", 1, "", plain=True)[0] == "PO 250121: 1 vraag over uw orderbevestiging"
    assert sentences.question(items, "250121", "en", 1, "", plain=True)[0] == "PO 250121: 1 question about your order confirmation"
    assert sentences.question(items, "250121", "de", 1, "", plain=True)[0] == "Bestellung 250121: 1 Frage zu Ihrer Auftragsbestätigung"
    assert "Wilt u binnen 1 werkdag antwoorden" in sentences.question(items, "250121", "nl", 1, "", plain=True)[1]
    assert "Bitte antworten Sie innerhalb von 1 Arbeitstag auf diese E-Mail." in sentences.question(items, "250121", "de", 1, "", plain=True)[1]


def test_the_message_of_the_fourth_template_keeps_the_subject_of_the_other_questions():
    items = [item_of(flag("price", "different", "12.50", "14.00"))]
    assert sentences.question(items, "250121", "nl", 3, "", plain=False)[0] == "Vraag over orderbevestiging PO 250121"
    assert sentences.question(items, "250121", "en", 3, "", plain=False)[0] == "Question about order confirmation PO 250121"
    assert sentences.question(items, "250121", "de", 3, "", plain=False)[0] == "Frage zur Auftragsbestätigung PO 250121"


def test_no_message_is_made_when_nothing_can_be_said():
    assert sentences.question([{"po_line_ids": "1", "doc_line_ids": "1", "field": "price", "po_value": "", "doc_value": ""}],
                              "250121", "nl", 3, "", plain=True) is None


def test_a_reminder_names_the_open_points_themselves():
    items = [item_of(flag("price", "different", "12.50", "14.00")), item_of(flag("quantity", "different", "12", "10"))]
    subject, body = sentences.reminder(items, "250121", "nl", ["18-12-2026"], "")
    assert subject == "Herinnering PO 250121: 2 open vragen over uw orderbevestiging"
    assert "Op 18-12-2026 stuurden wij u een e-mail met 2 vragen over uw orderbevestiging van onze inkooporder PO 250121." in body
    assert "1. Regel 1, KM-0701 (Klephuis DN25): onze prijs is EUR 12,50 per st" in body and "2. Regel 1" in body
    assert "Hebt u al geantwoord, dan kunt u deze herinnering negeren." in body


# --- the one check over every kind of point ---

INTERNAL = re.compile(r"\bpc\b|\bNone\b|\bnull\b|\bnan\b|\d{4}-\d{2}-\d{2}|\d{4}-W\d{2}|\{|\}|\(\s*\)|:\s*[.;,]|\s[;,]\s|\|")


def every_kind() -> list[tuple[str, dict]]:
    """An item of every kind of point, with its values present."""
    findings = [
        flag("quantity", "different", "12", "10"), flag("quantity", "missing on the document", "12", None),
        flag("unit", "different", "pc", "box"), flag("unit", "missing on the document", "pc", None),
        flag("line_presence", "missing line", "KM-0702", None, ("2",), ()), flag("line_presence", "extra line", None, "KM-1803", (), ("3",)),
        flag("required_info", "missing on the document", "DAP Rotterdam", None, (), ()), flag("required_info", "different", "DAP Rotterdam", "EXW", (), ()),
        flag("price", "different", "0.40", "0.42", ("2",), ("2",)), flag("price", "missing on the document", "12.50", None),
        flag("delivery_date", "later", "2026-11-16", "2026-W48"), flag("delivery_date", "missing on the document", "2026-11-16", None),
        Uncompared(field="price", po_line_ids=["1", "2"], doc_line_ids=["1"], reason="merged line"),
        Uncompared(field="quantity", po_line_ids=["1"], doc_line_ids=["1"], reason="unknown unit conversion"),
        Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="total only"),
        Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["3"], reason="match uncertain"),
        Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="different currency"),
        Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="currency missing")]
    return [(type(finding).__name__ + ":" + (getattr(finding, "detail", None) or finding.reason), item_of(finding, **({"doc_currency": "USD"} if getattr(finding, "reason", "") == "different currency" else {})))
            for finding in findings]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_kind_of_point_reads_as_a_sentence_in_every_language(language):
    for name, item in every_kind():
        text = sentences.sentence(item, language)
        assert text, f"{name}: no sentence in {language}"
        assert not INTERNAL.search(text), f"{name} in {language}: {text!r}"
        assert text.rstrip().endswith("?"), f"{name} in {language}: {text!r}"
        assert "  " not in text and text == text.strip()


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_point_whose_values_are_absent_is_said_without_them_or_not_at_all(language):
    """Each fact the item has is taken away in turn: what is left is a sentence without an empty value or an internal word, or none."""
    for name, item in every_kind():
        for key in [key for key in item if key not in ("kind", "po_line_ids", "doc_line_ids", "field")]:
            text = sentences.sentence(item | {key: ""}, language)
            assert text is None or not INTERNAL.search(text), f"{name} without {key} in {language}: {text!r}"
            assert text is None or "  " not in text and "()" not in text and '""' not in text, f"{name} without {key} in {language}: {text!r}"


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_message_of_every_kind_of_point_never_says_the_same_twice_or_holds_an_internal_word(language):
    items = [item for _, item in every_kind()]
    for plain in (True, False):
        subject, body = sentences.question(items, "250121", language, 3, "Pieter Jansen", plain=plain)
        numbered = re.findall(r"^\d+\. (.*)$", body, re.MULTILINE)
        assert len(numbered) == len(set(numbered)) and len(numbered) >= 15
        assert not INTERNAL.search(subject) and not INTERNAL.search(body)
        assert "None" not in body and "{" not in body


# --- the request to the approver ---

def op(kind, line_id=None, old=None, new=None, article=None):
    from aid.execution.ops import WriteOp
    return WriteOp(kind=kind, po_number="250108", version=1, line_id=line_id, article_code=article, old_value=old, new_value=new)


APPROVER_LINES = {"1": line("1", "KM-0801", "Manometer 0-10 bar", "3", "pc", "st", "12.50"),
                  "2": line("2", "KM-0802", "Zeskantbout M10", "100", "pc", "st", "0.40", "100")}


def test_the_request_to_the_approver_says_for_each_change_the_article_the_old_and_new_value_and_what_it_costs():
    ops = [op("po_line_price", "1", "12.50", "12.70"), op("article_price", None, None, "12.70", "KM-0801"),
           op("po_line_date", "2", "2026-11-16", "2026-W48"), op("po_line_quantity", "1", "3", "5")]
    subject, body = sentences.approval(ops, APPROVER_LINES, "250108", "S08", False, "nl", "A. Koper", "EUR")
    assert subject == "PO 250108 (S08): 3 wijzigingen ter fiattering"
    assert "- Regel 1, KM-0801 (Manometer 0-10 bar): prijs per st van EUR 12,50 naar EUR 12,70; bij 3 st is dat EUR 0,60 meer." in body
    assert "- Regel 2, KM-0802 (Zeskantbout M10): leverdatum van 16-11-2026 naar week 48 (23-11-2026 t/m 27-11-2026)." in body
    assert "- Regel 1, KM-0801 (Manometer 0-10 bar): aantal van 3 st naar 5 st; tegen EUR 12,50 per st is dat EUR 25,00 meer." in body
    assert "De inkoopprijs van artikel KM-0801 wordt ook aangepast." in body and "onbekend" not in body
    assert "A. Koper voert de wijzigingen in Exact in. Wilt u de order daarna opnieuw fiatteren?" in body
    assert "boven het bedrag dat de inkoper zelf mag fiatteren" in body


def test_the_request_to_the_approver_says_what_the_confirmation_prints_beside_a_price_it_converts():
    quoted = sentences.quoted_prices([flag("price", "different", "12.50", "0.13")], {"1": line(price="12.50")}, {"1": HUNDRED}, "EUR", "EUR", "nl")
    assert quoted == {"1": "EUR 12,50 per 100 st (EUR 0,125 per st)"}
    plain = sentences.quoted_prices([flag("price", "different", "12.50", "14.00")], {"1": line()}, {"1": line(price="14.00")}, "EUR", "EUR", "nl")
    assert plain == {}
    _, body = sentences.approval([op("po_line_price", "1", "12.50", "0.125")], {"1": line(quantity="200")}, "250109", "S09", False, "nl", "", "EUR",
                                 quoted=quoted)
    assert "prijs per st van EUR 12,50 naar EUR 0,125 (op de bevestiging: EUR 12,50 per 100 st (EUR 0,125 per st))" in body


def test_the_request_in_english_and_for_a_cheaper_price_and_a_cart():
    ops = [op("po_line_price", "2", "0.40", "0.38")]
    subject, body = sentences.approval(ops, APPROVER_LINES, "250108", "S08", True, "en", "", "EUR")
    assert subject == "PO 250108 (S08): change for approval"
    assert "because the cart at supplier S08 differs from the order" in body
    assert "- Line 2, KM-0802 (Zeskantbout M10): price per 100 st from EUR 0.40 to EUR 0.38; for 100 st that is EUR 0.02 less." in body
    assert "The buyer enters the change in Exact. Could you approve the order again after that?" in body


def test_the_request_names_a_new_line_for_a_freight_charge_with_its_amount():
    """A standard charge that the buyer or the aid takes over is a new line of the order (aid/charges.py): the approver reads it too."""
    add = WriteOp(kind="po_line_add", po_number="250108", version=1, new_value="45.00", description="Vrachtkosten", quantity="1")
    _, body = sentences.approval([op("po_line_price", "1", "12.50", "12.70"), add], APPROVER_LINES, "250108", "S08", False, "nl", "", "EUR")
    assert "- Nieuwe regel op de order: Vrachtkosten, EUR 45,00." in body and body.count("\n- ") == 2
    _, body = sentences.approval([add], APPROVER_LINES, "250108", "S08", False, "en", "", "EUR")
    assert "- New line on the order: Vrachtkosten, EUR 45.00." in body


def test_the_request_leaves_out_what_it_does_not_know():
    ops = [op("po_line_price", "9", "1.00", "2.00")]          # a line the order lacks: no article, no quantity, no effect
    _, body = sentences.approval(ops, APPROVER_LINES, "250108", "S08", False, "nl", "", None)
    assert "- Regel 9: prijs van 1,00 naar 2,00." in body and "None" not in body and "meer" not in body
    assert sentences.approval([op("attach_document")], APPROVER_LINES, "250108", "S08", False, "nl", "", None) is None


def test_a_message_names_the_template_of_each_kind_it_asks_about():
    """One message of plain_messages holds points of several kinds; a message of today and a request to the approver keep their own template."""
    from aid.messaging.sentences import asked_templates
    asked = {"template": "quantity_unit", "items": [{"kind": "quantity_different"}, {"kind": "line_extra"}, {"kind": "unit_missing"}, {"kind": "merged"}]}
    assert asked_templates(asked) == ("quantity_unit", "line_missing_extra", "point_other")
    assert asked_templates({"template": "missing_info", "items": [{"field": "required_info"}]}) == ("missing_info",)
    assert asked_templates({"template": "reapproval", "items": [{"kind": "po_line_price"}, {"kind": "po_line_add"}]}) == ("reapproval",)
# --- the language a document is written in ---

def test_a_document_is_plainly_german_or_english_or_neither():
    german = "Auftragsbestätigung zu Ihrer Bestellung 250121\nLiefertermin 16.11.2026\nLieferbedingungen DAP Rotterdam"
    english = "Order confirmation of your order 250107\nDelivery date 16 November 2026\nDelivery terms DAP Rotterdam"
    dutch = "Orderbevestiging van uw bestelling 250107\nLeverdatum 16-11-2026\nLeveringsvoorwaarden DAP Rotterdam"
    assert sentences.guess_language(german) == "de" and sentences.guess_language(english) == "en"
    assert sentences.guess_language(dutch) is None and sentences.guess_language("") is None
    assert sentences.guess_language("Auftragsbestätigung\n" + dutch) is None            # one marker is no plain case, and Dutch words speak against it


# --- a price is quoted as the confirmation prints it (second reading, finding 1) ---

def priced(po: DocLine, doc: DocLine, po_value: str, doc_value: str, language: str = "nl") -> str:
    """The sentence of a price flag between these two lines; `doc_value` is the price as the comparison rounded it."""
    finding = flag("price", "different", po_value, doc_value)
    item = {"po_line_ids": "1", "doc_line_ids": "1", "field": "price", "po_value": po_value, "doc_value": doc_value}
    return sentences.sentence(item | facts_of(finding, {"1": po}, {"1": doc}), language).split(": ", 1)[1]


HUNDRED = line(price="12.50", basis="100", price_text="12,50 / 100 st")


def test_a_price_per_hundred_is_quoted_as_printed_with_the_price_per_piece_beside_it():
    po = line(price="12.50")
    assert priced(po, HUNDRED, "12.50", "0.13").startswith(
        "onze prijs is EUR 12,50 per st, uw bevestiging noemt EUR 12,50 per 100 st (EUR 0,125 per st).")
    assert priced(po, HUNDRED, "12.50", "0.13", "en").startswith(
        "our price is EUR 12.50 per st; your confirmation says EUR 12.50 per 100 st (EUR 0.125 per st).")
    assert priced(po, HUNDRED, "12.50", "0.13", "de").startswith(
        "Unser Preis beträgt 12,50 EUR pro st, Ihre Bestätigung nennt 12,50 EUR pro 100 st (0,125 EUR pro st).")


def test_a_price_per_the_orders_own_basis_stands_alone_and_one_per_piece_gets_the_orders_basis_beside_it():
    hundred = line(price="25.00", basis="100")
    assert "EUR 27,00 per 100 st." in priced(hundred, line(price="27.00", basis="100"), "25.00", "27.00") and "(" not in priced(
        hundred, line(price="27.00", basis="100"), "25.00", "27.00")
    assert "uw bevestiging noemt EUR 0,27 per st (EUR 27,00 per 100 st)." in priced(hundred, line(price="0.27", basis="1"), "25.00", "27.00")


def test_a_discount_is_quoted_with_the_printed_price_the_percentage_and_the_exact_net_price():
    po = line(price="4.50")
    doc = line(price="4.10", discount="5")
    assert "uw bevestiging noemt EUR 4,10 per st min 5 % korting (EUR 3,895 per st)." in priced(po, doc, "4.50", "3.90")
    assert "EUR 4.10 per st less 5% discount (EUR 3.895 per st)." in priced(po, doc, "4.50", "3.90", "en")
    assert "4,10 EUR pro st abzüglich 5 % Rabatt (3,895 EUR pro st)." in priced(po, doc, "4.50", "3.90", "de")


def test_a_printed_net_price_is_quoted_as_it_stands():
    doc = line(price="20.00", discount="5")
    doc.net_price = dv("19.00", "19,00")
    assert "uw bevestiging noemt EUR 19,00 per st." in priced(line(price="20.00"), doc, "20.00", "19.00")


def test_a_price_per_pack_is_quoted_per_pack_with_the_price_per_piece_beside_it():
    doc = line(unit_text="doos", price="0.50", price_text="50,00")
    doc.unit_price = DocValue(value="0.50", text="50,00", origin="pack")
    doc.unit = DocValue(value="pc", text="doos", origin="pack")
    assert "uw bevestiging noemt EUR 50,00 per doos (EUR 0,50 per st)." in priced(line(price="0.40"), doc, "0.40", "0.50")


def test_a_price_no_decimal_can_say_has_no_price_per_the_orders_basis_beside_it():
    said = priced(line(price="4.00"), line(price="10.00", basis="3"), "4.00", "3.33")
    assert "uw bevestiging noemt EUR 10,00 per 3 st." in said and "3,33" not in said


def test_a_line_total_is_quoted_with_the_quantity_it_is_for():
    doc = line(quantity="20", price=None)
    doc.unit_price = DocValue(value=None, text=None)
    doc.description = dv("Slangklem", "Slangklem 82,00")
    item = item_of(Uncompared(finding_id="U1", field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="total only"))
    item |= facts_of(Uncompared(finding_id="U1", field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="total only"),
                     {"1": line()}, {"1": doc})
    assert "alleen een regelbedrag (EUR 82,00 voor 20 st) en geen prijs per st." in sentences.sentence(item, "nl")
    assert "(82,00 EUR für 20 st)" in sentences.sentence(item, "de") and "(EUR 82,00 for 20 st)" in sentences.sentence(item, "en")


def unit_point(field: str, detail: str | None = None, quantity: str = "30", unit: str | None = None, po_unit: str = "st") -> dict:
    """A point about the unit of line 1: the order 25 of `po_unit`, the confirmation `quantity` of `unit` (none: it prints no unit)."""
    po = {"1": line(quantity="25", unit="pc", unit_text=po_unit, price="3.20")}
    doc = {"1": line(quantity=quantity, unit=unit, unit_text=unit, price="3.20")}
    if detail is not None:
        finding = flag(field, detail, "pc", unit)
    else:
        finding = Uncompared(field=field, po_line_ids=["1"], doc_line_ids=["1"], reason="unknown unit conversion")
    return {"po_line_ids": "1", "doc_line_ids": "1", "field": field, "po_value": "", "doc_value": ""} | facts_of(
        finding, po, doc)


HEAD = "Regel 1, KM-0701 (Klephuis DN25): "


@pytest.mark.parametrize("language, said", [
    ("nl", "uw bevestiging noemt 30 zonder eenheid; wij bestelden 25 st. Welk aantal en welke eenheid klopt?"),
    ("en", "your confirmation says 30 without a unit; we ordered 25 st. Which quantity and which unit are right?"),
    ("de", "Ihre Bestätigung nennt 30 ohne Einheit; wir haben 25 st bestellt. Welche Menge und welche Einheit stimmen?")])
def test_a_missing_unit_does_not_hide_another_quantity(language, said):
    for item in (unit_point("unit", "missing on the document"), unit_point("quantity")):
        assert sentences.sentence(item, language).partition(": ")[2] == said


def test_the_points_of_one_line_without_a_unit_are_one_question():
    items = [unit_point("price"), unit_point("quantity"), unit_point("unit", "missing on the document")]
    assert sentences.sentences(items, "nl") == [HEAD + "uw bevestiging noemt 30 zonder eenheid; wij bestelden 25 st. Welk aantal en welke "
                                                "eenheid klopt, en voor welke eenheid geldt uw prijs van EUR 3,20?"]
    same = [unit_point("price", quantity="25"), unit_point("quantity", quantity="25")]
    assert sentences.sentences(same, "nl") == [HEAD + "op uw bevestiging staat geen eenheid. Wij bestelden 25 st; voor welke eenheid "
                                               "geldt uw prijs van EUR 3,20?"]


@pytest.mark.parametrize("language, said", [
    ("nl", "wij bestelden 25 m, uw bevestiging noemt 25 pcs. Welke eenheid klopt, en hoeveel m is 25 pcs?"),
    ("en", "we ordered 25 m, your confirmation says 25 pcs. Which unit is right, and how many m is 25 pcs?"),
    ("de", "wir haben 25 m bestellt, Ihre Bestätigung nennt 25 pcs. Welche Einheit stimmt, und wie viel m sind 25 pcs?")])
def test_a_unit_that_cannot_be_converted_names_both_quantities_once_for_a_line(language, said):
    items = [unit_point(field, quantity="25", unit="pcs", po_unit="m") for field in ("price", "quantity")]
    asked = sentences.sentences(items + [unit_point("unit", "different", quantity="25", unit="pcs", po_unit="m")], language)
    assert [text.partition(": ")[2] for text in asked] == [said]


# --- the last second reader: the amount of a line, one currency, the points of the AI message ---

@pytest.mark.parametrize("description, row, amount", [
    ("Slang DN25 1,50 m", "1 KM-0701 Slang DN25 1,50 m 12 st 168,00 16-11-2026", "168,00"),
    ("O-ring 12,50x2,00", "1 KM-0701 O-ring 12,50x2,00 12 st 46,00", "46,00"),
    ("Klephuis DN25", "1 KM-0701 Klephuis DN25 12 st 150,00 21,00", ""),                    # two amounts: neither is named
    ("Slang DN25 1,50 m", "1 KM-0701 Slang DN25 1,50 m 12 st", "")])
def test_the_amount_of_a_line_is_never_a_size_of_its_description(description, row, amount):
    printed = line(price=None).model_copy(update={"description": DocValue(value=description, text=description,
                                                                          source={"page": 1, "line": 7, "text": row})})
    facts = facts_of(Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="total only"), doc_lines={"1": printed})
    assert facts["kind"] == "total_only" and facts.get("doc_total", "") == amount
    text = sentences.sentence(facts | {"line_id": "1"}, "nl")
    assert (f"alleen een regelbedrag (EUR {amount} voor 12 st) en" if amount else "alleen een regelbedrag en geen prijs") in text, text


@pytest.mark.parametrize("language, said", [
    ("nl", "Uw bevestiging noemt de valuta USD; onze order is in EUR. Welke valuta geldt?"),
    ("en", "Your confirmation gives the currency USD; our order is in EUR. Which currency applies?"),
    ("de", "Ihre Bestätigung nennt die Währung USD; unsere Bestellung ist in EUR. Welche Währung gilt?")])
def test_another_currency_on_every_line_is_one_question(language, said):
    found = [item_of(Uncompared(field="price", po_line_ids=[n], doc_line_ids=[n], reason="different currency"), line_id=n)
             | {"kind": "currency_different", "po_currency": "EUR", "doc_currency": "USD"} for n in ("1", "2")]
    other = item_of(flag("quantity", "different", "12", "10"), line_id="1")
    texts = sentences.sentences([found[0], other, found[1]], language)
    assert texts[0] == said and len(texts) == 2
    [alone] = sentences.sentences(found[:1], language)
    assert "1" in alone.split(":")[0]                                                       # one line: said with its line, as before
