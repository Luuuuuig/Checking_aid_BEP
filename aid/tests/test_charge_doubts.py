"""Tests of a freight line whose words say it is a charge but whose rest is in doubt (aid/charges.py, classify and read_amount; rule X01 of
aid/pipeline.py): the aid itself never asks the supplier about it. It is a point for the buyer, "standard charge to check: <cause>", the cause one of
amount, quantity, negative, currency, order line (and list, for a list that cannot be read). "Overnemen" adds the line only for the cause "order line",
where the amount is certain. And an amount that stands only in the total column is read from the line's own row when it is the one amount there.
Made-up documents, read by the parser, and a stand-in for the check with the order in hand."""
import json

import pytest

from aid import charges
from aid.charges import CAUSES, classify, read_amount
from aid.execution.by_hand import ADD_KIND, open_changes
from aid.pipeline import run_case
from aid.practice import make as m
from aid.review.app import decide
from aid.review.close import close_case
from aid.review.i18n import STRINGS, reason_label
from aid.schema import DocLine, DocValue, SourceRef
from aid.tests.test_standard_charges import FIRST, ORDER, carriage, made, prepared_of

ROW = "90 Transportkosten 45,00 16-11-2026"


def line(description="Transportkosten", price="45.00", text="45,00", row=ROW, quantity=None, **more) -> DocLine:
    """A line of a confirmation as a reader gives it: the description and the price cite the row."""
    source = SourceRef(page=1, line=9, text=row)
    values = {"line_id": "90", "description": DocValue(value=description, text=description, source=source)}
    if price is not None:
        values["unit_price"] = DocValue(value=price, text=text, source=source)
    if quantity is not None:
        values["quantity"] = DocValue(value=quantity, text=quantity, source=source)
    return DocLine(**(values | more))


# --- an amount that stands only in the total column ---

def test_the_one_amount_of_the_row_is_the_charge_when_no_price_was_read():
    assert read_amount(line(price=None)) == ("45.00", None)
    assert read_amount(line(price=None, quantity="1")) == ("45.00", None)
    assert read_amount(line(price=None, row="90 Vrachtkosten 1.234,50 16-11-2026")) == ("1234.50", None)
    assert read_amount(line(price=None, row="90 Transportkosten 45,00 45,00 16-11-2026")) == ("45.00", None)      # the same amount twice is one


@pytest.mark.parametrize("row", ["90 Transportkosten 45,00 12,50 16-11-2026", "90 Transportkosten 16-11-2026", "90 Transportkosten"])
def test_more_than_one_amount_on_the_row_or_none_is_no_amount(row):
    assert read_amount(line(price=None, row=row)) == (None, "amount")


def test_a_date_a_weight_a_percentage_and_a_part_delivery_number_are_no_amount():
    for row in ("90 Transportkosten 25,00 kg 16-11-2026", "90 Transportkosten 5,00 % 16-11-2026", "90 Transportkosten zending 1 16.11.2026",
                "90 Transportkosten 16-11-2026"):
        assert read_amount(line(price=None, row=row)) == (None, "amount"), row
    for row in ("90 Transportkosten 45,00 25,00 kg 16-11-2026", "90 Transportkosten 5,00 % 45,00 16-11-2026", "90 Vrachtkosten zending 1 45,00 16.11.2026"):
        assert read_amount(line(price=None, row=row)) == ("45.00", None), row


def test_the_total_column_is_read_only_without_a_price_a_discount_a_basis_or_a_quantity_other_than_one():
    assert read_amount(line(price=None, quantity="2")) == (None, "quantity")
    assert read_amount(line(price=None, discount_pct=DocValue(value="5", text="5"))) == (None, "amount")
    assert read_amount(line(price=None, price_basis=DocValue(value="100", text="100"))) == (None, "amount")
    assert read_amount(line(price="45.00", row="90 Transportkosten 45,00 99,00 16-11-2026")) == (None, "amount")      # another amount on the row
    source = SourceRef(page=1, line=9, text="90 Transportkosten 45,00")
    assert read_amount(DocLine(line_id="1", item_code=DocValue(value="FRACHT", text="FRACHT", source=source),
                               description=DocValue(value="Transportkosten", text="Transportkosten"))) == ("45.00", None)      # the row of its item code
    assert read_amount(DocLine(line_id="1", description=DocValue(value="Transportkosten", text="Transportkosten"))) == (None, "amount")   # no row at all


# --- the cause of a line in doubt ---

def classified(row_line, order=(), currency="EUR", order_currency="EUR", **settings):
    from aid.comparison import Flag
    from aid.tests.conftest import SETTINGS
    flag = Flag(flag_id="F1", field="line_presence", po_line_ids=[], doc_line_ids=[row_line.line_id], po_value=None, doc_value=None, detail="extra line")
    po = {one.line_id: one for one in order}
    return classify(flag, {row_line.line_id: row_line}, [], po, SETTINGS.model_copy(update=settings), currency, order_currency)


def test_each_cause_has_its_own_name_and_a_clean_line_has_none():
    assert classified(line()) == charges.Charge("Transportkosten", "45.00", None)
    assert classified(line(quantity="2")).cause == "quantity" and classified(line(price="-45.00", text="-45,00", row="90 Transportkosten -45,00 16-11-2026")).cause == "negative"
    assert classified(line(), currency="USD").cause == "currency" and classified(line(price=None, row="90 Transportkosten")).cause == "amount"
    assert classified(line(), order=[line("Transportkosten")]).cause == "order line"
    uncertain = line(unit_price=DocValue(value="45.00", text="45,00", uncertain=True, source=SourceRef(page=1, line=9, text=ROW)))
    assert classified(uncertain).cause == "amount"
    assert classified(line("Kogelkraan")) is None and classified(line("Packing", row="90 Packing 45,00")).cause is None      # goods; a bare word without a code
    assert set(CAUSES) == {"currency", "quantity", "amount", "negative", "order line", "list"}


def test_a_zero_amount_needs_nothing_whatever_else_is_in_doubt():
    zero = classified(line(price="0.00", text="0,00", row="90 Transportkosten 0,00"), order=[line("Transportkosten")])
    assert zero == charges.Charge("Transportkosten", "0.00", None)


def test_the_order_of_the_causes_puts_the_one_that_makes_the_amount_uncertain_first():
    assert classified(line(quantity="2"), currency="USD").cause == "currency"
    assert classified(line(quantity="2", price="-1.00", text="-1,00", row="90 Transportkosten -1,00")).cause == "quantity"


# --- the case: the aid asks nothing ---

def point(result, cause):
    assert result.status == "review" and result.messages == []
    assert [(a.rule_id, a.route, a.ops, a.reason) for a in result.actions if a.rule_id == "X01"] == [("X01", "REVIEW", [], f"standard charge to check: {cause}")]
    return result.review_items[0]


def test_a_quantity_of_two_is_a_point_and_asks_the_supplier_nothing(tmp_path):
    d, case = made(tmp_path, shown=(FIRST, carriage(quantity="2", unit="st")))
    point(run_case(case, d), "quantity")
    assert open_changes(prepared_of(tmp_path)) == []


def test_a_negative_amount_a_foreign_currency_and_an_uncertain_amount_are_points(tmp_path):
    d, case = made(tmp_path / "negative", shown=(FIRST, carriage("-45,00")))
    point(run_case(case, d), "negative")
    d, case = made(tmp_path / "currency")
    from aid.pipeline import read_with_parser
    from aid.tests.test_standard_charges import _in_dollars
    point(run_case(case, d.model_copy(update={"reader": lambda path, kind: _in_dollars(read_with_parser(path, kind))})), "currency")


def test_the_order_that_holds_a_line_of_the_kind_gives_a_point_whose_overnemen_adds_the_line(tmp_path):
    held = m.Ordered("2", "KM-3199", "Transportkosten", "1", "30.00")
    shown = (FIRST, m.Shown("2", "KM-3199", "Transportkosten", "1", "st", "30,00", "", m.DAY), carriage("45,00", description="Vracht en verpakking"))
    d, case = made(tmp_path, order=(*ORDER, held), shown=shown)
    item = point(run_case(case, d), "order line")
    assert open_changes(prepared_of(tmp_path)) == []
    decide(case, item.item_id, "confirm")
    assert close_case(case, d).status == "closed"
    [added] = open_changes(prepared_of(tmp_path))
    assert (added.kind, added.new_value, added.description, added.rule_id) == (ADD_KIND, "45.00", "Vracht en verpakking", "B01")


def test_overnemen_on_a_point_with_any_other_cause_prepares_nothing(tmp_path):
    d, case = made(tmp_path, shown=(FIRST, carriage(quantity="2", unit="st")))
    item = point(run_case(case, d), "quantity")
    decide(case, item.item_id, "confirm")
    result = close_case(case, d)
    assert open_changes(prepared_of(tmp_path)) == [] and [e.op.kind for e in result.write_entries if e.op.kind == ADD_KIND] == []


def test_a_supplier_with_messages_off_gets_the_same_point(tmp_path):
    d, case = made(tmp_path, shown=(FIRST, carriage(quantity="2", unit="st")), messages_off_suppliers=["S70"])
    point(run_case(case, d), "quantity")


def test_a_line_that_is_no_charge_by_its_words_is_still_a_question(tmp_path):
    d, case = made(tmp_path, shown=(FIRST, carriage(quantity="2", unit="st", description="Transportband op maat")))
    result = run_case(case, d)
    assert result.status == "waiting" and [a.rule_id for a in result.actions] == ["R07"]


def test_a_total_column_only_line_is_taken_over_by_the_parser(tmp_path):
    for name, shown in (("plain", m.Shown("90", "", "Transportkosten", "", "", "", "45,00", m.DAY)),
                        ("quantity one", m.Shown("90", "", "Transportkosten", "1", "st", "", "45,00", m.DAY))):
        d, case = made(tmp_path / name, shown=(m.Shown("1", "KM-3140", "Koppeling 3/8", "10", "st", "12,50", "125,00", m.DAY), shown))
        result = run_case(case, d)
        assert result.status == "closed" and [c.new_value for c in open_changes(prepared_of(tmp_path / name))] == ["45.00"], name


def test_a_total_column_only_line_is_taken_over_on_the_answer_of_the_check_that_gives_no_unit_price(tmp_path):
    from aid.readers.order_check import order_checker
    from aid.tests.test_check_with_p31_steps import answer_of, line as entry
    from aid.tests.test_order_check import NONE, StandIn, value
    d, case = made(tmp_path, shown=(m.Shown("1", "KM-3140", "Koppeling 3/8", "10", "st", "12,50", "125,00", m.DAY),
                                    m.Shown("90", "", "Transportkosten", "", "", "", "45,00", m.DAY)))
    freight = entry(None, "90 Transportkosten 45,00 16-11-2026", NONE, NONE, status="extra")
    freight["description"], freight["line_total"] = "Transportkosten", value("45.00", "45,00")
    answer = answer_of("253140", "S70", entry("1", "1 KM-3140 Koppeling 3/8 10 st 12,50 125,00 16-11-2026", value("10", "10"), value("12.50", "12,50"),
                                              code="KM-3140"), freight)
    result = run_case(case, d.model_copy(update={"checker": order_checker(StandIn(json.dumps({"answer": "As asked."}), answer))}))
    assert case.read_step("order_check")["used"] is True
    assert result.status == "closed" and [c.new_value for c in open_changes(prepared_of(tmp_path))] == ["45.00"]


# --- the words of the page ---

@pytest.mark.parametrize("cause", CAUSES)
def test_each_cause_has_a_label_and_a_help_sentence_in_both_languages(cause):
    reason = f"{charges.CHECK}: {cause}"
    for language in ("nl", "en"):
        strings = STRINGS[language]
        label = reason_label(reason, strings)
        assert label is not None and label != strings.get("reason:other"), (language, cause)
        assert len(strings[f"reason_help:{reason}"]) > 40 and strings[f"reason_help:{reason}"] != label
    assert STRINGS["nl"][f"reason_help:{reason}"] != STRINGS["en"][f"reason_help:{reason}"]


def test_the_sentence_of_the_amount_says_what_to_do():
    assert STRINGS["nl"]["reason_help:standard charge to check: amount"] == (
        "Vracht- of verpakkingskosten, maar het bedrag is niet zeker gelezen. Kijk op de bevestiging en voeg de regel zelf toe in Exact.")


def test_a_list_that_cannot_be_read_is_a_point_with_the_cause_list(monkeypatch, tmp_path):
    """The rule on the actions of a run with the setting off, for a list whose files cannot be read: the charge is a REVIEW point of X01 with the
    cause "list", and nothing is prepared."""
    from aid.charges import standard_charges
    from aid.routing import CaseContext
    from aid.schema import Document
    d, case = made(tmp_path, on=False)
    result = run_case(case, d)
    ctx = CaseContext.model_validate(case.read_step("route")["context"])
    doc = Document.model_validate(case.read_step("read_document"))
    po = {one.line_id: one for one in d.store.versions("253140")[-1].document.lines}

    def unreadable(*args, **kwargs):
        raise OSError("held by another program")
    monkeypatch.setattr(charges, "held_changes", unreadable)
    settings = d.settings.model_copy(update={"standard_charges": True})
    actions = standard_charges(result.actions, result.findings, ctx, settings, {one.line_id: one for one in doc.lines}, po, "EUR", "EUR", "case")
    assert [(a.rule_id, a.route, a.ops, a.reason) for a in actions] == [("X01", "REVIEW", [], "standard charge to check: list")]
