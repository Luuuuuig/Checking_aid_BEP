"""Tests of the lines and sums of a point without values (aid/review/line_facts.py, and their marks on the documents and place on the page)."""
from aid.case import load_case
from aid.review.app import load_case_view
from aid.review.facts_data import load_data
from aid.review.i18n import STRINGS
from aid.review.line_facts import lines_of, printed_amounts
from aid.schema import DocLine, DocValue, SourceRef
from aid.tests.conftest import deps
from aid.tests.test_review import run


def data_of(tmp_path, madeup_out, case, po):
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, case, po)
    return d, c, load_data(load_case(d.settings.cases_root, c.case_id))


def test_a_total_only_line_gives_the_sum_and_says_equal(tmp_path, madeup_out):
    _, _, data = data_of(tmp_path, madeup_out, "MU06", "250106")
    found = lines_of(data, "RI1", STRINGS["nl"], "nl")
    assert found.sentence == "3 x 64,00 = 192,00, gelijk aan het totaal op het document."
    assert "regel 1" in found.html and "KM-0601" in found.html
    assert lines_of(data, "RI3", STRINGS["en"], "en").sentence == "12 x 6.20 = 74.40, equal to the total on the document."


def test_a_total_that_is_not_equal_gives_the_difference(tmp_path, madeup_out):
    _, c, data = data_of(tmp_path, madeup_out, "MU06", "250106")
    line = data.doc_lines["1"]
    line.quantity.source = SourceRef(page=1, line=8, text="1 KM-0601 Magneetventiel 24 V 3 st 192,01 16-11-2026")
    data.doc_lines["1"] = line.model_copy(update={"quantity": line.quantity.model_copy(update={"source": SourceRef(page=1, line=8, text="3 st 192,01")}),
                                                  "item_code": DocValue(value="KM-0601"), "description": DocValue(),
                                                  "unit": DocValue(value="pc"), "delivery_date": DocValue()})
    assert lines_of(data, "RI1", STRINGS["nl"], "nl").sentence == "3 x 64,00 = 192,00; het document noemt 192,01, een verschil van 0,01."


def test_a_merged_line_adds_up_the_order_lines(tmp_path, madeup_out):
    _, _, data = data_of(tmp_path, madeup_out, "MU19", "250119")
    sentence = lines_of(data, "RI1", STRINGS["nl"], "nl").sentence
    assert sentence == "Leverancier: 4 x 31,50 = 126,00. Inkooporder: 4 x 24,00 + 4 x 7,50 = 126,00. Gelijk."


def test_unit_conversion_unknown_says_both_units(tmp_path, madeup_out):
    _, _, data = data_of(tmp_path, madeup_out, "MU12", "250112")
    assert lines_of(data, "RI1", STRINGS["nl"], "nl").sentence == "Eenheid: inkooporder m, leverancier pcs."


def test_a_point_with_values_or_an_uncertain_match_gives_nothing(tmp_path, madeup_out):
    _, _, data = data_of(tmp_path, madeup_out, "MU07", "250107")
    assert lines_of(data, "RI1", STRINGS["nl"], "nl") is None


def test_printed_amounts_leave_out_the_quantity_and_the_discount():
    value = lambda text: DocValue(value="1", text=text, source=SourceRef(page=1, line=1, text="1 X 3 st 192,00 5,00"))
    line = DocLine(line_id="1", quantity=DocValue(value="5.00", text="5,00"), unit=value("st"))
    assert {str(a) for a in printed_amounts(line)} == {"192.00"}


def test_the_lines_are_marked_on_both_documents_and_stand_in_the_point(tmp_path, madeup_out):
    """MU19: its four points mark the supplier's line 1 and the order's lines 1 and 2, each once, and the block holds the sum and the fold."""
    from aid.tests.test_row_notes import blocks
    d, c, _ = data_of(tmp_path, madeup_out, "MU19", "250119")
    view = load_case_view(load_case(d.settings.cases_root, c.case_id))
    assert len(view.doc_marks) == 1 and len(view.po_marks) == 2
    html = blocks(d, c)["RI1"]
    assert "Gelijk." in html and '<details class="ia-point-fold">' in html and "ia-p25-lines" in html
