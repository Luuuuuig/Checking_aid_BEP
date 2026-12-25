"""Tests of the list 'In Exact invoeren' with a standard charge on it (aid/review/hand_list.py): its row "Regel toevoegen" in the block of its
order, what the buyer copies from it, the tick and its take-back, the put-back of it and the table of round 2. The case is a run of the pipeline
with the setting standard_charges on, on the made-up documents of test_standard_charges. Made-up data only."""
from datetime import datetime
from pathlib import Path

from aid.execution.by_hand import ADD_KIND, changes, mark, open_changes, reopen
from aid.pipeline import run_case
from aid.practice import make as m
from aid.review.hand_list import (COPY_PARTS, blocks, copy_buttons, copy_parts, done_rows, row_text, table_rows, take_back, tick_rows)
from aid.review.i18n import STRINGS
from aid.tests.test_standard_charges import carriage, made

NOW = datetime(2026, 11, 12, 10, 0)
LATER = datetime(2026, 11, 13, 10, 0)


def ran(tmp_path: Path, **more):
    """A run of the case of the finding with the setting on: (deps, the prepared folder, the case)."""
    d, case = made(tmp_path, **more)
    run_case(case, d)
    return d, tmp_path / "cases" / "prepared", case


def test_the_row_stands_in_the_block_of_its_order_with_its_description_and_amount(tmp_path):
    d, prepared, case = ran(tmp_path)
    shown = blocks(open_changes(prepared), d.store, Path(d.settings.cases_root), "nl")
    [(block_id, heading, rows)] = shown
    assert block_id == "po:253140" and [text for text, _ in rows] == ["Regel toevoegen: Transportkosten, 45,00 (artikel INK, aantal 1)"]
    english = blocks(open_changes(prepared), d.store, Path(d.settings.cases_root), "en")
    assert [text for text, _ in english[0][2]] == ["Add line: Transportkosten, 45.00 (article INK, quantity 1)"]
    assert tick_rows(shown)[0][0].endswith(", Regel toevoegen: Transportkosten, 45,00 (artikel INK, aantal 1)")


def test_the_row_comes_after_the_changes_of_the_lines_of_its_order(tmp_path):
    d, prepared, case = ran(tmp_path, shown=(m.Shown("1", "KM-3140", "Koppeling 3/8", "10", "st", "12,60", "", "16-11-2026"),
                                              carriage()))
    [rows] = [rows for block_id, _, rows in blocks(open_changes(prepared), d.store, Path(d.settings.cases_root), "nl") if block_id == "po:253140"]
    assert [text.split(":")[0] for text, _ in rows][-1] == "Regel toevoegen" and len(rows) == 2


def test_the_buyer_copies_the_order_the_article_ink_the_description_and_the_amount(tmp_path):
    d, prepared, case = ran(tmp_path)
    [change] = open_changes(prepared)
    root = Path(d.settings.cases_root)
    assert COPY_PARTS == ("order", "article", "description", "value")
    assert copy_parts(change, root, "nl") == [("order", "253140"), ("article", "INK"), ("description", "Transportkosten"), ("value", "45,00")]
    assert copy_parts(change, root, "en")[3] == ("value", "45.00")
    [buttons] = copy_buttons([change], root, "nl").values()
    assert [text for text, _, _ in buttons] == ["253140", "INK", "Transportkosten", "45,00"]
    assert all(f"hand_copy:{part}" in STRINGS[language] for part in COPY_PARTS for language in ("nl", "en"))


def test_the_table_row_of_round_2_names_the_field_and_the_article(tmp_path):
    d, prepared, case = ran(tmp_path)
    root = Path(d.settings.cases_root)
    open_ = open_changes(prepared)
    [row] = table_rows(blocks(open_, d.store, root, "nl"), open_, d.store, root, "nl")
    assert (row["field"], row["item"], row["order"], row["new"], row["line"]) == ("Nieuwe regel", "INK", "253140", "45,00", "")


def test_the_tick_the_take_back_and_the_drop_work_as_on_any_row(tmp_path):
    d, prepared, case = ran(tmp_path)
    [change] = open_changes(prepared)
    assert mark(prepared, change.ids, "entered", NOW) == 1 and open_changes(prepared) == []
    root = Path(d.settings.cases_root)
    [done] = done_rows(changes(prepared)[0], LATER, "nl", store=d.store, cases_root=root)
    assert "Regel toevoegen: Transportkosten, 45,00" in done[0] and "door u afgevinkt" in done[0]
    assert reopen(prepared, change.ids, LATER) == "open" and len(open_changes(prepared)) == 1
    assert mark(prepared, change.ids, "dropped", NOW) == 1 and open_changes(prepared) == []


def test_a_ticked_row_is_put_back_as_a_row_that_removes_the_line(tmp_path):
    d, prepared, case = ran(tmp_path)
    [change] = open_changes(prepared)
    mark(prepared, change.ids, "entered", NOW)
    note = take_back(d, changes(prepared)[0][0], LATER, "nl")
    assert "Terugzetten: Regel verwijderen: Transportkosten, 45,00" in note
    [back] = open_changes(prepared)
    assert (back.kind, back.old_value, back.new_value, back.description) == (ADD_KIND, "45.00", None, "Transportkosten") and back.puts_back is not None
    root = Path(d.settings.cases_root)
    assert row_text(back, root, "en") == "Put back: Remove line: Transportkosten, 45.00 (article INK, quantity 1)"
    [row] = table_rows(blocks([back], d.store, root, "nl"), [back], d.store, root, "nl")
    assert (row["old"], row["new"], row["back"]) == ("45,00", "regel verwijderen", True) and "value" not in row["copies"]
    assert take_back(d, changes(prepared)[0][0], LATER, "nl") != note               # asked again: it is on the list already
    assert len(open_changes(prepared)) == 1


def test_under_its_order_a_new_line_shows_what_to_type_and_put_back_what_to_remove(tmp_path):
    """With hand_helpers the row of a new line has the article, the description and the amount to copy, no line number and no old value; the row
    that removes it again names the amount and says that the line goes."""
    from aid.review import enter, order_blocks
    from aid.tests.test_view_enter import copies_in, seen_words, tree
    d, prepared, case = ran(tmp_path)
    root = Path(d.settings.cases_root)

    def drawn():
        built = {language: order_blocks.build(open_changes(prepared), changes(prepared)[0], d.store, root, prepared, language, LATER) for language in STRINGS}
        [row] = [row for row in tree(enter.orders_table(built, [])).all("tr", kind="ia-enter-row") if "Transportkosten" in seen_words(row)]
        return row

    row = drawn()
    assert (seen_words(row), seen_words(row, "en")) == ("nieuwe regel INK Transportkosten 45,00", "new line INK Transportkosten 45.00")
    assert not row.all("td", kind="ia-enter-arrow") and [text for text, _ in copies_in(row)] == ["INK", "Transportkosten", "45,00"]
    assert [text for text, _ in copies_in(row, "en")] == ["INK", "Transportkosten", "45.00"]
    [change] = open_changes(prepared)
    mark(prepared, change.ids, "entered", NOW)
    take_back(d, changes(prepared)[0][0], LATER, "nl")
    assert seen_words(drawn()) == "nieuwe regel INK Terugzetten Transportkosten 45,00 regel verwijderen"


def test_the_button_into_exact_never_sends_a_new_line(tmp_path):
    from aid.execution.exact_route import sendable
    d, prepared, case = ran(tmp_path)
    [change] = open_changes(prepared)
    assert not sendable(change)


def test_the_comparison_of_the_case_says_the_charge_was_taken_over_with_its_amount(tmp_path):
    """On a case that goes to the buyer for another reason (a price above the limits) the extra line is no difference to decide: its row says it is a
    standard charge that was taken over, with the amount, in both languages, and no decision is offered on it (it names no review item)."""
    from aid.review.app import load_case_view
    from aid.review.page import _reason
    d, prepared, case = ran(tmp_path, shown=(m.Shown("1", "KM-3140", "Koppeling 3/8", "10", "st", "14,00", "", m.DAY), carriage()))
    view = load_case_view(case)
    [charge] = [row for row in view.flags if row.field == "line_presence"]
    [price] = [row for row in view.flags if row.field == "price"]
    assert charge.item_id == "F1" and price.item_id.startswith("RI")
    assert _reason(STRINGS["nl"], charge.reason) == "Standaard kostenregel overgenomen: 45,00"
    assert _reason(STRINGS["en"], charge.reason) == "Standard charge taken over: 45.00"
    assert "extra" not in _reason(STRINGS["nl"], charge.reason).lower()


def test_a_charge_that_was_not_taken_over_is_still_an_extra_line(tmp_path):
    from aid.review.app import load_case_view
    d, case = made(tmp_path, on=False)
    run_case(case, d)
    [row] = [row for row in load_case_view(case).flags if row.field == "line_presence"]
    assert row.reason == "extra line"


def test_a_write_of_the_kind_has_words_on_the_page(tmp_path):
    from aid.execution.ops import WriteOp
    from aid.review.page import _write_words
    op = WriteOp(kind="po_line_add", po_number="253140", version=1, new_value="45.00", description="Transportkosten", quantity="1")
    assert _write_words(op, STRINGS["nl"]) == "Regel toegevoegd aan de order, Transportkosten"
    assert _write_words(op, STRINGS["en"]) == "Line added to the order, Transportkosten"


# --- a case that goes to the buyer as a whole: the charge is no point of its own and is taken over when the case closes ---

def whole(tmp_path: Path):
    """A confirmation of a supplier that is new (R11: every finding goes to the buyer) with a price difference and the carriage line."""
    return ran(tmp_path, shown=(m.Shown("1", "KM-3140", "Koppeling 3/8", "10", "st", "14,00", "", m.DAY), carriage()), first_cases_review=5)


def test_on_a_case_that_goes_whole_to_the_buyer_the_charge_is_a_settled_item_with_its_amount(tmp_path):
    from aid.review.app import required_review_items
    from aid.pipeline import CaseResult
    d, prepared, case = whole(tmp_path)
    result = CaseResult.model_validate(case.read_step("result"))
    assert [a.rule_id for a in result.actions] == ["R11"] and open_changes(prepared) == []
    charge, price = result.review_items
    assert (charge.finding_id, charge.settled, charge.reason) == ("F1", True, "standard charge taken over when the case closes: 45.00")
    assert price.settled is False and required_review_items(result) == {price.item_id}
    from aid.review.page import _reason
    assert _reason(STRINGS["nl"], charge.reason) == "Kostenregel: wordt overgenomen bij afsluiten: 45,00"


def test_the_close_takes_the_charge_over_with_the_other_decisions_and_the_case_closes(tmp_path):
    from aid.review.app import decide
    from aid.review.close import close_case
    d, prepared, case = whole(tmp_path)
    decide(case, "RI2", "keep")
    result = close_case(case, d)
    assert result.status == "closed" and open_changes(prepared) != []
    [change] = [change for change in open_changes(prepared) if change.kind == ADD_KIND]
    assert (change.description, change.new_value, change.rule_id) == ("Transportkosten", "45.00", "B01")
    assert [entry.op.kind for entry in result.write_entries] == ["po_line_add", "attach_document", "set_status"]
    assert close_case.__name__ and result.review_items[0].settled


def test_a_charge_the_buyer_decided_to_keep_is_not_taken_over(tmp_path):
    from aid.review.app import decide
    from aid.review.close import close_case
    d, prepared, case = whole(tmp_path)
    decide(case, "RI1", "keep")
    decide(case, "RI2", "keep")
    result = close_case(case, d)
    assert result.status == "closed" and [change for change in open_changes(prepared) if change.kind == ADD_KIND] == []


def test_a_confirm_on_a_charge_the_pipeline_sent_to_the_buyer_adds_the_line(tmp_path):
    """A charge above the highest amount is an item to decide: "confirm" adds the line, as it writes a price."""
    from aid.review.app import decide
    from aid.review.close import close_case
    from decimal import Decimal
    d, prepared, case = ran(tmp_path, standard_charge_max=Decimal("40"))
    decide(case, "RI1", "confirm")
    result = close_case(case, d)
    assert result.status == "closed" and [change.new_value for change in open_changes(prepared) if change.kind == ADD_KIND] == ["45.00"]


def test_the_table_shows_the_description_to_copy_and_no_value_before_a_new_line(tmp_path):
    from aid.review.enter import changes_table
    d, prepared, case = ran(tmp_path)
    root = Path(d.settings.cases_root)
    open_ = open_changes(prepared)
    rows = {code: table_rows(blocks(open_, d.store, root, code), open_, d.store, root, code) for code in STRINGS}
    assert rows["nl"][0]["old"] == rows["en"][0]["old"] == ""
    html = changes_table(rows, [])
    assert '<span lang="nl">Nieuwe regel</span>' in html and 'data-copy="Transportkosten"' in html and 'data-copy="45,00"' in html and "onbekend" not in html
