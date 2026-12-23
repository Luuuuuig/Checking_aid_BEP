"""Tests of the change "add this line to the order" (kind po_line_add) on the list of the changes that the buyer enters in Exact
(aid/execution/by_hand.py): one row for one charge of one order however many confirmations ask it, another amount replacing the first, the
tick, the take-back, and the newer print of the order that shows the line. The rows are prepared by the prepared writer itself, as the pipeline's
rule X01 prepares them. Made-up data only."""
import csv

from aid.execution.by_hand import ADD_KIND, KINDS, LINE_KINDS, changes, mark, open_changes, place_of, reconcile, reopen
from aid.execution.ops import WriteOp
from aid.execution.writer import PREPARED_FILE, PREPARED_COLUMNS, UNDO_RULE_ID, PreparedWriter, inverse
from aid.tests.fakes import line
from aid.tests.test_by_hand import LATER, NOW, asked, case, filed, marks_of, price, states, store_of


def add(amount: str | None, description: str = "Carriage and packing", po: str = "250108") -> WriteOp:
    """The change X01 prepares: a new line of the order, quantity 1, for the amount."""
    return WriteOp(kind="po_line_add", po_number=po, version=1, new_value=amount, description=description, quantity="1")


def test_the_new_kind_is_a_change_to_enter_but_no_change_of_a_line():
    assert ADD_KIND == "po_line_add" and ADD_KIND in KINDS and ADD_KIND not in LINE_KINDS


def test_the_prepared_row_keeps_the_description_in_the_document_column_and_the_columns_stay_as_they_were(tmp_path):
    [entry_id] = asked(tmp_path, case(18), add("45.00"), rule_id="X01")
    with open(tmp_path / PREPARED_FILE, encoding="utf-8", newline="") as f:
        [row] = list(csv.DictReader(f))
    assert list(row) == list(PREPARED_COLUMNS)
    assert (row["kind"], row["line_id"], row["article_code"], row["old_value"], row["new_value"], row["document"], row["rule_id"]) == (
        "po_line_add", "", "", "", "45.00", "Carriage and packing", "X01")
    [change] = open_changes(tmp_path)
    assert (change.ids, change.kind, change.new_value, change.description, change.line_id) == ([entry_id], ADD_KIND, "45.00", "Carriage and packing", None)


def test_a_write_op_of_today_dumps_as_it_did(tmp_path):
    """No new key appears in the dump of an operation that has no description or quantity: every record stays byte for byte."""
    assert "description" not in price("12.70").model_dump(mode="json") and "quantity" not in price("12.70").model_dump(mode="json")
    assert add("45.00").model_dump(mode="json")["description"] == "Carriage and packing"


def test_the_same_charge_from_two_confirmations_is_one_row_whatever_its_words_and_another_amount_replaces_it(tmp_path):
    first = asked(tmp_path, case(18), add("45.00"), rule_id="X01")
    second = asked(tmp_path, case(19), add("45.0", "Packing & carriage"), rule_id="X01")
    assert states(tmp_path) == [([first[0], second[0]], "open")]
    third = asked(tmp_path, case(20), add("50.00"), rule_id="X01")
    assert states(tmp_path) == [([first[0], second[0]], "replaced"), (third, "open")]
    other_order = asked(tmp_path, case(20), add("50.00", po="250109"), rule_id="X01")
    other_charge = asked(tmp_path, case(20), add("5.00", "Verpakkingskosten"), rule_id="X01")
    assert [ids for ids, state in states(tmp_path) if state == "open"] == [third, other_order, other_charge]


def test_the_tick_drop_and_reopen_work_as_on_any_row(tmp_path):
    [entry_id] = asked(tmp_path, case(18), add("45.00"), rule_id="X01")
    assert mark(tmp_path, [entry_id], "entered", NOW) == 1 and states(tmp_path) == [([entry_id], "entered")]
    assert reopen(tmp_path, [entry_id], NOW) == "open" and states(tmp_path) == [([entry_id], "open")]
    assert mark(tmp_path, [entry_id], "dropped", NOW) == 1 and states(tmp_path) == [([entry_id], "dropped")]


def test_the_same_charge_asked_again_after_the_tick_is_already_in_exact_and_another_amount_is_a_new_row(tmp_path):
    [first] = asked(tmp_path, case(18), add("45.00"), rule_id="X01")
    mark(tmp_path, [first], "entered", NOW)
    [again] = asked(tmp_path, case(19), add("45.00"), rule_id="X01")
    assert states(tmp_path) == [([first, again], "entered")]
    [dearer] = asked(tmp_path, case(20), add("60.00"), rule_id="X01")
    assert states(tmp_path)[-1] == ([dearer], "open")


def test_an_undo_of_an_unticked_row_cancels_both_and_one_of_a_ticked_row_is_a_row_to_enter(tmp_path):
    [entry_id] = asked(tmp_path, case(18), add("45.00"), rule_id="X01")
    writer = PreparedWriter(tmp_path)
    undo = writer.apply(inverse(add("45.00")), case(18), UNDO_RULE_ID, {}, NOW)
    assert states(tmp_path) == [([entry_id], "undone"), ([undo.entry_id], "undone")] and open_changes(tmp_path) == []
    [other] = asked(tmp_path, case(19), add("45.00", po="250200"), rule_id="X01")
    mark(tmp_path, [other], "entered", NOW)
    back = writer.apply(inverse(add("45.00", po="250200")), case(19), UNDO_RULE_ID, {}, NOW)
    [change] = open_changes(tmp_path)
    assert change.ids == [back.entry_id] and change.new_value is None and change.old_value == "45.00" and change.description == "Carriage and packing"


def test_a_row_is_seen_in_a_newer_print_that_holds_its_words_and_its_amount(tmp_path):
    store = store_of(tmp_path)
    filed(store, 1, line("KM-0801", "3", "12.50"))
    [entry_id] = asked(tmp_path, case(18), add("45.00"), rule_id="X01")
    assert reconcile(tmp_path, store, tmp_path / "cases", LATER) == 0
    filed(store, 2, line("KM-0801", "3", "12.50"), line("INK", "1", "50.00", desc="Carriage and packing"))     # another amount
    filed(store, 3, line("KM-0801", "3", "12.50"), line("INK", "1", "45.00", desc="Kogelkraan"))              # other words
    assert reconcile(tmp_path, store, tmp_path / "cases", LATER) == 0 and open_changes(tmp_path)[0].state == "open"
    filed(store, 4, line("KM-0801", "3", "12.50"), line("INK", "1", "45.00", desc="Packing & Carriage"))
    assert reconcile(tmp_path, store, tmp_path / "cases", LATER) == 1
    assert marks_of(tmp_path) == [{"entry_id": entry_id, "mark": "seen", "at": "2026-11-19T08:00:00", "by": "version 4"}]
    assert states(tmp_path) == [([entry_id], "seen")]


def test_a_print_filed_before_the_row_was_asked_shows_nothing_and_a_tick_is_never_ended_by_a_print(tmp_path):
    store = store_of(tmp_path)
    filed(store, 1, line("KM-0801", "3", "12.50"), line("INK", "1", "45.00", desc="Carriage and packing"))        # filed before the row
    [entry_id] = asked(tmp_path, case(18), add("45.00"), rule_id="X01")
    assert reconcile(tmp_path, store, tmp_path / "cases", LATER) == 0
    mark(tmp_path, [entry_id], "entered", NOW)
    filed(store, 2, line("KM-0801", "3", "12.50"))                                                                 # a print without the line
    assert reconcile(tmp_path, store, tmp_path / "cases", LATER) == 0 and states(tmp_path) == [([entry_id], "entered")]


def test_the_place_of_a_charge_is_its_order_and_its_words(tmp_path):
    asked(tmp_path, case(18), add("45.00"), rule_id="X01")
    [change] = changes(tmp_path)[0]
    assert place_of(change) == (ADD_KIND, "250108", ("charge", ("carriage", "packing"), None), False)


def test_the_writer_into_exact_cannot_add_a_line_so_the_retrying_writer_prepares_it(tmp_path):
    """No endpoint adds a line: the API writer raises WriterError at once (no request is made), and the fallback prepares the row."""
    from aid.execution.exact_api import ExactApiWriter
    from aid.execution.writer import RetryingWriter, WriterError
    import pytest
    api = ExactApiWriter("http://127.0.0.1:9", {"po_line": "/po/{po}/line/{line}"}, token=lambda: "t", timeout=0.1)
    with pytest.raises(WriterError):
        api.apply(add("45.00"), "c1", "X01", {}, NOW)
    entry = RetryingWriter(api, PreparedWriter(tmp_path)).apply(add("45.00"), "c1", "X01", {}, NOW)
    assert entry.status == "prepared" and open_changes(tmp_path)[0].kind == ADD_KIND
