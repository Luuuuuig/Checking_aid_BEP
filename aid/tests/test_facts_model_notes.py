"""Tests of aid/review/model_notes.py: the words of the AI service cleaned for display, and the check of the amounts in them, which must give no
false alarm."""
from decimal import Decimal

import pytest

from aid.comparison import Findings
from aid.review import model_notes as m
from aid.review.facts_data import CaseData, RunLimits
from aid.schema import DocLine, DocValue


def value(number, text=None):
    return DocValue(value=number, text=text or number)


def line(line_id, code, qty, price, basis="1", **more):
    return DocLine(line_id=line_id, item_code=value(code), quantity=value(qty), unit_price=value(price), price_basis=value(basis), **more)


def data(po=(), doc=()):
    return CaseData(None, None, {}, Findings(version=1, flags=[], matches=[], uncompared=[]), {x.line_id: x for x in po},
                    {x.line_id: x for x in doc}, None, RunLimits(None, None, None, None))


PO = [line("1", "KM-0701", "3", "12.50"), line("2", "KM-0702", "100", "55.00")]
DOC = [line("1", "KM-0701", "3", "14.00"), line("2", "KM-0702", "100", "55.00")]


@pytest.mark.parametrize("text", [
    "Price raised from 12.50 to 14.00 (+12%).",
    "The supplier raised the price by 1.50, which is 12.00 percent, or 12.00%.",
    "Delivery 23.11.2026 and 2026-11-23, article KM-0701, KM-12.50 and A-1.234,56x.",
    "The line total is 42.00 against 37.50 on the order.",                  # 3 x 14.00 and 3 x 12.50
    "The whole confirmation comes to 5.542,00.",                            # 3 x 14.00 + 100 x 55.00
    "The order total is 5.537,50, in 5.537,50 and 5,537.50 and 5537,50.",
    "The difference is 4.50 on the line, 4,50 in Dutch.",                   # 42.00 - 37.50
    "Two prices, 26.50 together (12.50 + 14.00) and 1.50 apart.",
    "Version 3.10 of the order, page 2.5, 100 pcs at 55.00 each.",
    "Priced at 14.00/pc and 14.00, at EUR 14.00 or €14.00.",
    "About 1.234.567 pieces and 12,5 kg.",
])
def test_known_amounts_and_other_numbers_give_no_alarm(text):
    assert m.amounts_not_in_comparison(data(PO, DOC), [text]) == []


def test_an_amount_that_is_nowhere_gives_an_alarm_once():
    found = m.amounts_not_in_comparison(data(PO, DOC), ["It says 49.20 here and 49,20 again; 14.00 is fine; also 13.50."])
    assert found == [Decimal("49.20"), Decimal("13.50")]


def test_amounts_are_read_with_point_or_comma_and_thousands_marks():
    assert m.amounts_in("1.234,50 and 1,234.50 and 12,50 and 0.99") == [Decimal("1234.50"), Decimal("1234.50"), Decimal("12.50"), Decimal("0.99")]
    assert m.amounts_in("12.5 and 12.505 and 15% and 12.50 %") == []


def test_the_form_counts_as_known():
    form = [{"unit_price": {"value": "13.50", "printed": "13,50"}, "line_total": {"value": "40.50", "printed": None}}]
    assert m.amounts_not_in_comparison(data(PO, DOC), ["13.50 and 40.50"], form) == []


def test_clean_drops_invisible_characters_and_cuts():
    assert m.clean("a\u202eb\u200bc\x00d\ne  f", 50) == "abcd e f"
    assert m.clean("x" * 400, 300) == "x" * 300 + " ..." and m.clean(None, 5) == ""


# --- on the page ---

def written(case, free="Line 1 says 49.20 while the order says 12.50 <b>bold</b> https://x.example/y.",
            note="The confirmation says P40 while the order says K40. [link](https://e.example) 49.20"):
    case.write_step(2, "order_check", {"used": True, "prompt_version": "v3", "question": "q", "free_answer": free,
                                       "answer": {"lines": [{"po_line": "Line 1", "status": "confirmed", "unsure": True, "note": note}]}})


def test_the_note_stands_open_where_it_is_the_reason_and_the_free_answer_in_a_fold(tmp_path, madeup_out):
    from aid.review.page import _group_html, point_groups
    from aid.review.point_facts import build
    from aid.tests.test_p25_review import rows_of, shown, unsure_case
    d, c = unsure_case(tmp_path, madeup_out)
    written(c)
    state = shown(d, c)[7]
    group = point_groups(rows_of(state), state)[0]
    html = _group_html(group, state["candidates"], "nl", rows_of(state), (), state["facts"]["nl"][group.item_ids[0]])
    assert 'class="ia-point-model"' in html and "P40 while the order says K40" in html and "<details" not in html.split("P40")[0].split("ia-point-model")[0]
    assert "<a " not in html and "[link]" in html and "49,20" in html
    built = build(c)
    assert "&lt;b&gt;bold&lt;/b&gt;" in built.free["nl"] and "<details" in built.free["nl"] and built.above["nl"] == ""
    assert "49.20" in built.free["en"] and "<a " not in built.free["nl"] and "zoals geschreven" in built.free["nl"]
    assert ">Wat de AI-dienst schreef</summary>" in built.free["nl"]       # its whole title says that nobody checked it


def test_no_step_or_no_notes_shows_nothing(tmp_path, madeup_out):
    from aid.review.point_facts import build
    from aid.tests.test_p25_review import unsure_case
    d, c = unsure_case(tmp_path, madeup_out)
    assert build(c).free == build(c).above == {"nl": "", "en": ""}
    c.write_step(2, "order_check", {"used": False})
    assert build(c).free["nl"] == ""


def test_the_case_that_the_finding_describes_gives_an_alarm():
    """The order says 48.20 for 2 pieces; the form carries 48.20; the note says 49.20: one more than the order's price is no known amount."""
    po, doc = [line("2", "KM-0202", "2", "48.20")], [line("2", "KM-0202", "2", "48.20")]
    form = [{"unit_price": {"value": "48.20", "printed": "48,20"}}]
    assert m.amounts_not_in_comparison(data(po, doc), ["Supplier confirms 49.20 instead of 48.20 (+2.1%)."], form) == [Decimal("49.20")]
    assert m.amounts_not_in_comparison(data(po, doc), ["Supplier confirms 96.40 for 2 pieces, a total of 96.40."], form) == []


@pytest.mark.parametrize("note, seen", [("Paired by description, so verify the intended product.", True), ("Matched by item code.", False)])
def test_a_note_that_asks_for_a_check_stands_open_at_any_point(tmp_path, madeup_out, note, seen):
    """A price outside the limits is the reason of the point. What the AI service doubts at that line is read before the decision, so it does not
    wait in the closed fold; a note that only tells what was done does."""
    from aid.review.point_facts import build
    from aid.tests.test_safe_note import case_of
    case, result = case_of(tmp_path, madeup_out, {"1": note}, {"1": {"price": "14,00"}}, safe=False)
    assert [action.rule_id for action in result.actions] == ["R05"]
    [point] = build(case).points["nl"].values()
    assert (note in point.note, note in "".join(point.fold)) == (seen, not seen)


def test_the_point_that_is_made_of_the_note_does_not_say_it_twice(tmp_path, madeup_out):
    """The reason of a point of the safe mode's S07 quotes the note: neither the point nor its fold holds it again."""
    from aid.review.point_facts import build
    from aid.tests.test_safe_note import DOUBT, case_of
    case, result = case_of(tmp_path, madeup_out, {"2": DOUBT}, {"2": {"price": "12,70"}})
    assert [action.rule_id for action in result.actions] == ["S07"] and DOUBT in result.review_items[0].reason
    [point] = build(case).points["nl"].values()
    assert point.facts and DOUBT not in point.note + "".join(point.fold)
