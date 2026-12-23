"""Tests of a second charge of the same kind on one order (aid/charges.py, held_changes and judge): when the list holds a change "add this line"
of the same place that is open, entered or seen and another case asked, a confirmation with the same amount that shares an order line with that
case has nothing to add (settled, said in the audit); any other is a point for the buyer, "Overnemen" adding the line (as a line of its own) and
"Houden" none. A change that was dropped, withdrawn or put back does not count, and a case that is run again does not meet its own row. Made-up
documents, read by the parser; nothing is sent."""
from datetime import datetime
from pathlib import Path

from aid.execution.by_hand import changes, mark, open_changes
from aid.pipeline import CaseResult, run_case
from aid.practice import make as m
from aid.review.app import decide
from aid.review.close import close_case
from aid.review.hand_list import take_back
from aid.review.i18n import STRINGS, reason_label
from aid.sources.upload import open_upload_case
from aid.tests.test_standard_charges import FIRST, ORDER, carriage, made, prepared_of

TWO = (*ORDER, m.Ordered("2", "KM-3141", "Filter 3/4 inch", "4", "8.00"))
SECOND = m.Shown("2", "KM-3141", "Filter 3/4 inch", "4", "st", "8,00", "", m.DAY)


def another(root: Path, d, shown, hour: int = 10, order=ORDER):
    """A later confirmation of the same order, with these rows: its case, run."""
    case = m.AmountsCase("x", "253140", "S70", order, tuple(shown), ())
    path = root / f"conf_{hour}.pdf"
    path.write_bytes(m._amounts_confirmation_pdf(case))
    opened = open_upload_case(d.settings.cases_root, [path], "253140", "confirmation", datetime(2026, 11, 12, hour, 0))
    return opened, run_case(opened, d.model_copy(update={"clock": lambda: datetime(2026, 11, 12, hour, 5)}))


def first(tmp_path: Path, tick: bool = False, **more):
    d, case = made(tmp_path, **more)
    result = run_case(case, d)
    prepared = prepared_of(tmp_path)
    if tick:
        mark(prepared, open_changes(prepared)[0].ids, "entered", datetime(2026, 11, 12, 9, 30))
    return d, case, result, prepared


def test_the_same_amount_on_a_line_both_confirmations_share_has_nothing_to_add_whether_ticked_or_not(tmp_path):
    for tick in (False, True):
        root = tmp_path / str(tick)
        d, case, _, prepared = first(root, tick)
        second, result = another(root, d, (FIRST, carriage()))
        assert result.status == "closed" and [(a.rule_id, a.route, a.ops) for a in result.actions[:1]] == [("X01", "AUTO", [])]
        assert result.actions[0].reason == f"standard charge taken over already in case {case.case_id}"
        assert [(e.op.kind) for e in result.write_entries] == ["attach_document", "set_status"] and len(changes(prepared)[0]) == 1
        assert second.case_id not in changes(prepared)[0][0].case_ids


def test_another_amount_is_a_point_for_the_buyer_that_names_the_amount_and_the_case(tmp_path):
    d, case, _, prepared = first(tmp_path, tick=True)
    second, result = another(tmp_path, d, (FIRST, carriage("50,00")))
    assert result.status == "review" and [(a.rule_id, a.route, a.ops) for a in result.actions] == [("X01", "REVIEW", [])]
    [item] = result.review_items
    assert item.reason == f"standard charge already on the order: 45.00 | Transportkosten | {case.case_id}"
    assert reason_label(item.reason, STRINGS["nl"]) == (f"Deze order kreeg al een regel Transportkosten van 45,00 (zaak {case.case_id}). "
                                                        "Kijk of er een tweede regel bij moet.")
    assert "Transportkosten" in reason_label(item.reason, STRINGS["en"]) and "45.00" in reason_label(item.reason, STRINGS["en"])
    assert len(changes(prepared)[0]) == 1


def test_overnemen_adds_the_second_line_as_a_row_of_its_own_and_houden_adds_none(tmp_path):
    d, case, _, prepared = first(tmp_path / "confirm", tick=True)
    second, _ = another(tmp_path / "confirm", d, (FIRST, carriage("50,00")))
    decide(second, "RI1", "confirm")
    result = close_case(second, d)
    assert result.status == "closed"
    [added] = open_changes(prepared)
    assert (added.new_value, added.description, added.line_id) == ("50.00", "Transportkosten", "2") and len(changes(prepared)[0]) == 2
    d, case, _, prepared = first(tmp_path / "keep", tick=True)
    second, _ = another(tmp_path / "keep", d, (FIRST, carriage("50,00")))
    decide(second, "RI1", "keep")
    assert close_case(second, d).status == "closed" and open_changes(prepared) == []


def test_the_same_amount_on_other_order_lines_is_a_second_charge_for_the_buyer(tmp_path):
    d, case, result, prepared = first(tmp_path, order=TWO, shown=(FIRST, carriage()))          # line 2 is missing: that is a question of its own
    assert [c.new_value for c in open_changes(prepared)] == ["45.00"]
    second, result = another(tmp_path, d, (SECOND, carriage()), order=TWO)
    assert [(a.rule_id, a.route) for a in result.actions if a.rule_id == "X01"] == [("X01", "REVIEW")]
    assert result.review_items[-1].reason.startswith("standard charge already on the order: 45.00")


def test_the_same_kind_of_charge_in_other_words_is_met_too(tmp_path):
    d, case, _, prepared = first(tmp_path, tick=True)
    second, result = another(tmp_path, d, (FIRST, carriage("45,00", description="Vracht en verpakking")))
    assert result.status == "closed" and result.actions[0].ops == [] and len(changes(prepared)[0]) == 1


def test_a_change_that_was_put_back_withdrawn_or_dropped_does_not_count(tmp_path):
    d, case, _, prepared = first(tmp_path / "back", tick=True)
    take_back(d, changes(prepared)[0][0], datetime(2026, 11, 12, 9, 40), "nl")                  # its put-back is on the list
    second, result = another(tmp_path / "back", d, (FIRST, carriage("50,00")))
    assert result.status == "closed" and [a.ops[0].new_value for a in result.actions if a.rule_id == "X01"] == ["50.00"]
    d, case, _, prepared = first(tmp_path / "dropped")
    mark(prepared, open_changes(prepared)[0].ids, "dropped", datetime(2026, 11, 12, 9, 30))
    second, result = another(tmp_path / "dropped", d, (FIRST, carriage("50,00")))
    assert result.status == "closed" and [a.rule_id for a in result.actions] == ["X01", "R01"] and result.actions[0].ops


def test_a_case_that_is_run_again_does_not_meet_its_own_row(tmp_path):
    d, case, _, prepared = first(tmp_path)
    again = run_case(case, d, rerun=True)
    assert again.status == "closed" and again.actions[0].ops and again.actions[0].ops[0].new_value == "45.00"
    assert [c.case_ids for c in changes(prepared)[0]] == [[case.case_id]]


def test_the_close_of_a_whole_case_does_not_add_a_second_line_the_buyer_did_not_decide(tmp_path):
    """A new supplier's case with a price difference and a charge that the list holds already with another amount: the charge stays a point to decide,
    and only an explicit "confirm" adds the line."""
    d, case, _, prepared = first(tmp_path, tick=True)
    s = d.settings.model_copy(update={"first_cases_review": 99})
    second, result = another(tmp_path, d.model_copy(update={"settings": s}),
                             (m.Shown("1", "KM-3140", "Koppeling 3/8", "10", "st", "14,00", "", m.DAY), carriage("50,00")))
    items = CaseResult.model_validate(second.read_step("result")).review_items
    assert [item.settled for item in items] == [False, False]


def test_the_page_says_a_charge_was_on_the_list_already(tmp_path):
    from aid.review.app import load_case_view
    from aid.review.page import _reason
    d, case, _, prepared = first(tmp_path)
    second, result = another(tmp_path, d, (FIRST, carriage()))
    [row] = [row for row in load_case_view(second).flags if row.field == "line_presence"]
    assert _reason(STRINGS["nl"], row.reason) == f"Kostenregel stond al op de lijst (zaak {case.case_id})"
    assert _reason(STRINGS["en"], row.reason) == f"Charge line was already on the list (case {case.case_id})"
