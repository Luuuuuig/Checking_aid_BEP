"""The safe mode of the check (aid/readers/order_check.py, check_document with safe=True): a value counts only when the aid finds it printed on the
line's own row of the confirmation. Made-up documents only; the model is data."""

import pytest

from aid.readers.order_check import Check, check_document
from aid.readers.pdf_text import extract_lines
from aid.tests.fakes import line, po
from aid.tests.safe_set import answer, entry, pdf, value

DAY = "2026-11-16"


def order():
    return po([line("KM-1001", "10", "12.50", desc="Slang", date=DAY, unit="pc", basis="1"),
               line("KM-1002", "5", "12.50", desc="Klep", date=DAY, unit="pc", basis="1")], currency="EUR", incoterm="DAP Rotterdam")


def judge(tmp_path, rows, entries, safe=True, pages=None, language="nl", currency=("EUR", "EUR"), incoterm=("DAP Rotterdam", "DAP Rotterdam")):
    """The document and the unproven values of an answer `entries` for the confirmation of `rows`."""
    path = pdf(tmp_path / "c.pdf", rows, pages=pages)
    check = Check.model_validate(answer("250101", "S01", entries, language=language, currency=currency, incoterm=incoterm))
    unproven: list = []
    doc, _ = check_document(check, order(), extract_lines(path), safe=safe, unproven=unproven, source_file="c.pdf", pages=1, reader="check:test:v3")
    return doc, {(u.line_id, u.field, u.why) for u in unproven}


def e1(row, q="10", p="12,50", d="16-11-2026", *, qv=None, pv="12.50", dv=DAY, **kw):
    return entry("1", row, value(qv or q, q), value(pv, p), value(dv, d), code="KM-1001", **kw)


ROW = "1 KM-1001 Slang 10 st 12,50 1 16-11-2026"
HEAD = ["Orderbevestiging", "Valuta: EUR", "Leveringsvoorwaarden: DAP Rotterdam"]


def test_a_value_on_its_row_is_proven_and_nothing_changes_without_the_mode(tmp_path):
    doc, bad = judge(tmp_path, HEAD + [ROW], [e1(ROW)])
    assert bad == set() and not doc.lines[0].unit_price.uncertain
    doc, bad = judge(tmp_path, HEAD + [ROW], [e1(ROW, p="14,00")], safe=False)
    assert bad == set() and not doc.lines[0].unit_price.uncertain          # without the mode nothing is looked up


@pytest.mark.parametrize("field,change", [("price", {"p": "13,00"}), ("quantity", {"q": "11"}), ("delivery_date", {"d": "20-12-2026", "dv": "2026-12-20"})])
def test_a_value_that_stands_on_another_row_only_is_unproven(tmp_path, field, change):
    """The model copies the order's value; the printed text it names stands on the row of line 2, not on this one."""
    other = "2 KM-1002 Klep 5 st 13,00 1 20-12-2026 11 st"
    doc, bad = judge(tmp_path, HEAD + [ROW, other], [e1(ROW, **change), entry("2", other, value("5", "5"), value("12.50", "13,00"), value("2026-11-16", "20-12-2026"))])
    assert any(f == field and why == "not on the row" for _, f, why in bad)


def test_the_position_number_is_not_the_quantity(tmp_path):
    row = "5 KM-1002 Klep 6 st 12,50 1 16-11-2026"
    e = entry("2", row, value("5", "5"), value("12.50", "12,50"), value("2026-11-16", "16-11-2026"), code="KM-1002")
    _, bad = judge(tmp_path, HEAD + [row], [e])
    assert ("1", "quantity", "not on the row") in bad
    ok = entry("2", row, value("6", "6"), value("12.50", "12,50"), value("2026-11-16", "16-11-2026"), code="KM-1002")
    assert judge(tmp_path, HEAD + [row], [ok])[1] == set()


def test_a_price_is_not_proven_by_the_quantity(tmp_path):
    row = "1 KM-1001 Slang 5 st 6,00 1 16-11-2026"
    e = entry("1", row, value("5", "5"), value("6", "5"), value(DAY, "16-11-2026"), code="KM-1001")
    _, bad = judge(tmp_path, HEAD + [row], [e])
    assert ("1", "price", "not on the row") in bad


def test_the_model_s_texts_may_differ_in_form_the_aid_reads_the_value(tmp_path):
    """EUR before the price, a decimal point for a comma, a unit after the quantity, an ISO date: the same values, nothing is flagged."""
    _, bad = judge(tmp_path, HEAD + [ROW], [e1(ROW, q="10 st", p="EUR 12.50", d="2026-11-16", qv="10")])
    assert bad == set()


def test_a_thousands_separator_and_an_english_document(tmp_path):
    row = "1 KM-1001 Slang 1.250 st 1.234,50 1 16-11-2026"
    e = entry("1", row, value("1250", "1.250"), value("1234.50", "1.234,50"), value(DAY, "16-11-2026"), code="KM-1001")
    assert judge(tmp_path, HEAD + [row], [e])[1] == set()
    row = "1 KM-1001 Hose 1,250 pcs 1,234.50 1 16 Nov 2026"
    e = entry("1", row, value("1250", "1,250"), value("1234.50", "1,234.50"), value(DAY, "16 Nov 2026"), code="KM-1001")
    assert judge(tmp_path, HEAD + [row], [e], language="en")[1] == set()


def test_a_delivery_date_in_the_head_for_all_lines_and_a_week(tmp_path):
    row = "1 KM-1001 Slang 10 st 12,50 1"
    head = HEAD + ["Levering van alle regels: 16-11-2026"]
    assert judge(tmp_path, head + [row], [e1(row)])[1] == set()
    _, bad = judge(tmp_path, HEAD + ["Datum bestelling: 16-11-2026", row], [e1(row)])
    assert ("1", "delivery_date", "not on the row") in bad                  # a date that is no delivery date proves nothing
    week = "1 KM-1001 Slang 10 st 12,50 1 wk 47-2026"
    e = entry("1", week, value("10", "10"), value("12.50", "12,50"), value("2026-W47", "wk 47-2026"), code="KM-1001")
    assert judge(tmp_path, HEAD + [week], [e])[1] == set()


def test_values_the_text_layer_gives_as_separate_lines_and_a_row_over_two_lines(tmp_path):
    rows = HEAD + ["1 KM-1001 Slang", "10 st", "12,50", "16-11-2026", "2 KM-1002 Klep 5 st 12,50 1 16-11-2026"]
    assert judge(tmp_path, rows, [e1("1 KM-1001 Slang")])[1] == set()
    joined = "1 KM-1001 Slang 10 st 12,50 1 16-11-2026"
    split = HEAD + ["1 KM-1001 Slang 10 st", "12,50 1 16-11-2026"]
    assert judge(tmp_path, split, [e1(joined)])[1] == set()               # the model joined two rows


def test_a_table_whose_columns_run_over_two_pages(tmp_path):
    page1 = HEAD + ["1 KM-1001 Slang 10 st"]
    page2 = ["KM-1001 12,50 1 16-11-2026"]
    assert judge(tmp_path, None, [e1("1 KM-1001 Slang 10 st")], pages=[page1, page2])[1] == set()


def test_a_row_the_page_does_not_hold_and_a_document_without_text(tmp_path):
    nowhere = entry("1", "zzz nergens gedrukt", value("77", "77"), value("99.00", "99,00"), value("2026-12-24", "24-12-2026"))
    _, bad = judge(tmp_path, HEAD + [ROW], [nowhere])
    assert {why for _, _, why in bad} == {"no row"} and {f for _, f, _ in bad} == {"quantity", "price", "delivery_date"}
    check = Check.model_validate(answer("250101", "S01", [e1(ROW)]))
    unproven: list = []
    doc, _ = check_document(check, order(), [], safe=True, unproven=unproven, source_file="s.pdf", pages=1, reader="x")
    assert unproven == []                              # no list of values: the pipeline gives the whole case one point of its own (rule S05)
    assert not any(value.uncertain for value in (doc.lines[0].quantity, doc.lines[0].unit_price, doc.lines[0].delivery_date, doc.currency, doc.incoterm))


def test_the_currency_that_contradicts_its_own_print(tmp_path):
    doc, bad = judge(tmp_path, HEAD + [ROW], [e1(ROW)], currency=("EUR", "USD"))
    assert doc.currency.uncertain and ("", "currency", "disagrees with the print") in bad
    assert not judge(tmp_path, HEAD + [ROW], [e1(ROW)], currency=("EUR", "unknown currency"))[0].currency.uncertain
    assert not judge(tmp_path, HEAD + [ROW], [e1(ROW)], currency=("EUR", "EUR"))[0].currency.uncertain


def test_a_charge_row_without_a_quantity_and_one_quantity_over_entries_that_share_a_row(tmp_path):
    e = entry("2", "2 Transportkosten 45,00 16-11-2026", value("1", None), value("12.50", "12,50"), value(DAY, "16-11-2026"))
    order2 = po([line("KM-1002", "1", "12.50", date=DAY, unit="pc", basis="1")], currency="EUR")
    path = pdf(tmp_path / "t.pdf", HEAD + ["2 Transportkosten 12,50 16-11-2026"])
    check = Check.model_validate(answer("250101", "S01", [{**e, "confirmation_text": "2 Transportkosten 12,50 16-11-2026"}]))
    unproven: list = []
    check_document(check, order2, extract_lines(path), safe=True, unproven=unproven, source_file="t.pdf", pages=1, reader="x")
    assert unproven == []
    shared = "1 KM-1001 Slang 15 st 12,50 1 16-11-2026"
    a = entry("1", shared, value("10", "15"), value("12.50", "12,50"), value(DAY, "16-11-2026"), code="KM-1001")
    b = entry("2", shared, value("5", "15"), value("12.50", "12,50"), value(DAY, "16-11-2026"), code="KM-1001")
    path = pdf(tmp_path / "s.pdf", HEAD + [shared])
    unproven = []
    check_document(Check.model_validate(answer("250101", "S01", [a, b])), order(), extract_lines(path), safe=True, unproven=unproven, source_file="s", pages=1, reader="x")
    assert unproven == []


def test_a_discount_or_a_price_per_hundred_the_answer_does_not_name(tmp_path):
    row = "1 KM-1001 Slang 10 st 12,50 5 % 16-11-2026"
    head = HEAD + ["Rabatt"]
    _, bad = judge(tmp_path, head + [row], [e1(row)])
    assert ("1", "price", "discount or per not named") in bad
    assert judge(tmp_path, head + [row], [e1(row, discount="5", pv="11.875")])[1] == set()
    row = "1 KM-1001 Slang 10 st 12,50 / 100 st 16-11-2026"
    _, bad = judge(tmp_path, HEAD + [row], [e1(row)])
    assert ("1", "price", "discount or per not named") in bad


def test_the_unit_is_read_from_the_row(tmp_path):
    row = "1 KM-1001 Slang 10 m 12,50 1 16-11-2026"
    doc, _ = judge(tmp_path, HEAD + [row], [e1(row)])
    assert doc.lines[0].unit.value == "m"                                   # the order says pc: the frozen comparison finds it different
    doc, _ = judge(tmp_path, HEAD + [ROW], [e1(ROW)])
    assert doc.lines[0].unit.value == "pc"
    row = "1 KM-1001 Slang 10 12,50 1 16-11-2026"
    doc, _ = judge(tmp_path, HEAD + [row], [e1(row)])
    assert doc.lines[0].unit.value == "pc"                                  # no entry prints a unit beside its quantity: the order's unit stands
    other = "2 KM-1002 Klep 5 st 12,50 1 16-11-2026"
    entry2 = entry("2", other, value("5", "5"), value("12.50", "12,50"), value(DAY, "16-11-2026"), code="KM-1002")
    doc, _ = judge(tmp_path, HEAD + [row, other], [e1(row), entry2])
    assert doc.lines[0].unit.value is None and doc.lines[1].unit.value == "pc"      # another line prints one beside its quantity and this one none
    doc, _ = judge(tmp_path, HEAD + [ROW], [e1(ROW)], safe=False)
    assert doc.lines[0].unit.value == "pc"


def test_an_invented_line_is_found_by_its_code_and_text_standing_nowhere(tmp_path):
    ghost = entry(None, "9 ZZ-9 Spook 1 st 5,00", value("1", "1"), value("5.00", "5,00"), NONE_DATE, status="extra", code="ZZ-9")
    unproven: list = []
    path = pdf(tmp_path / "c.pdf", HEAD + [ROW])
    found: list = []
    check_document(Check.model_validate(answer("250101", "S01", [e1(ROW), ghost])), order(), extract_lines(path), safe=True, unproven=unproven,
                   fabricated=found, source_file="c", pages=1, reader="x")
    assert found == ["2"]


NONE_DATE = {"value": None, "printed": None}
