"""What the second reader found on the tab "In Exact invoeren": a press on a value that was replaced or handled meanwhile says so by row,
an old value that changed today is named, "Laatste keer terugnemen" takes back only what the last press wrote, and the folder of the
ready PDFs keeps what it could not remove."""
import json
from datetime import timedelta

import pytest

from aid.execution import attach_marks
from aid.execution.by_hand import changes, mark, open_changes, prepared_rows
from aid.execution.ops import WriteOp
from aid.execution.writer import PreparedWriter
from aid.review.i18n import STRINGS
from aid.tests.test_hand_tab import handler, shown, tab_page

NL, EN = STRINGS["nl"], STRINGS["en"]


def price_row(listed: dict) -> tuple[str, str]:
    """The (text, value) of the price change of order 250108 among the tick boxes."""
    [row] = [(text, value) for text, value in listed["rows"]["choices"] if "250108" in text and "prijs 12,50" in text]
    return row


def newer_price(prepared, d, value: str) -> None:
    """A newer confirmation of 250108 closes while the page stands: another price for the same line."""
    [change] = [change for change in open_changes(prepared) if change.kind == "po_line_price" and change.po_number == "250108"]
    PreparedWriter(prepared).apply(WriteOp(kind="po_line_price", po_number="250108", version=change.version, line_id=change.line_id,
                                           old_value=change.old_value, new_value=value), change.case_ids[-1], "R04", {}, d.clock())


@pytest.mark.parametrize("helpers", [False, True])
def test_a_press_on_a_replaced_value_says_so_by_row_and_the_row_names_what_it_was(tmp_path, madeup_out, helpers):
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=helpers)
    _, seen_value = price_row(shown(page, "list_opened", "nl"))
    newer_price(prepared, d, "13.10")
    out = shown(page, "changes_entered", [seen_value], "nl")
    assert out["note"] == ("Order 250108, regel 1: niet afgevinkt. De prijs is intussen 13,10 (u zag 12,70). "
                           "Pas Exact aan en vink de regel dan af.")
    assert attach_marks.done(prepared) == {} and not [change for change in changes(prepared)[0] if change.state == "entered"]
    text, _ = price_row(out)
    assert text.endswith("(was 12,70, vandaag gewijzigd)")


def test_a_row_handled_in_another_window_says_so_and_the_others_are_noted(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    values = [value for _, value in listed["rows"]["choices"]]
    _, first = price_row(listed)
    mark(prepared, first.split("+"), "entered", d.clock())                              # the other window
    out = shown(page, "changes_entered", values, "nl")
    assert f"{len(values) - 1} wijzigingen verwerkt in de werklijst." in out["note"]
    assert "Order 250108, regel 1: niet afgevinkt. Deze regel was al in een ander venster afgehandeld." in out["note"]


def test_a_value_changed_on_an_earlier_day_is_not_named_any_more(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    newer_price(prepared, d.model_copy(update={"clock": lambda: d.clock() - timedelta(days=1)}), "13.10")
    assert not any("(was " in text for text, _ in shown(page, "list_opened", "nl")["rows"]["choices"])


def test_ticking_a_step_that_was_ticked_or_prepared_anew_meanwhile_says_so(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    values = [value for _, value in shown(page, "list_opened", "nl")["rows"]["choices"]]
    steps = [value for value in values if value.startswith(("attach:", "status:"))]
    attach_marks.mark_done(prepared, [steps[0].partition(":")[2]], d.clock())
    out = shown(page, "changes_entered", [steps[0]], "nl")
    assert "bevestiging bijvoegen: niet afgevinkt. Deze stap was al in een ander venster afgevinkt." in out["note"]
    status = next(value for value in steps if value.startswith("status:"))
    row = next(row for row in prepared_rows(
        prepared, ("set_status",)) if row.entry_id == status.partition(":")[2].partition("+")[0])
    PreparedWriter(prepared).apply(WriteOp(kind="set_status", po_number=row.po_number, version=row.version, old_value="Besteld",
                                           new_value="Bevestigd"), row.case_id, "R01", {}, d.clock())
    out = shown(page, "changes_entered", [status], "nl")
    assert f"Order {row.po_number}, status op Bevestigd: niet afgevinkt. Er is intussen een nieuwere bevestiging" in out["note"]
    assert not attach_marks.done(prepared).get(status.partition(":")[2])


def test_the_english_sentence(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    [(_, value)] = [(text, value) for text, value in shown(page, "list_opened", "en")["rows"]["choices"] if "250108" in text and "price 12.50" in text]
    newer_price(prepared, d, "13.10")
    assert shown(page, "changes_entered", [value], "en")["note"] == (
        "Order 250108, line 1: not ticked off. The price is now 13.10 (you saw 12.70). Change it in Exact and then tick the line.")


def test_the_list_of_views_says_how_many_orders_and_price_lists_wait(tmp_path, madeup_out):
    """The steps are counted beside "Nog invoeren", and the line under it says for how many orders and price lists they are, so that no line
    about the total stands under the table."""
    from aid.review import enter
    from aid.tests.test_view_enter import seen_words, tree

    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    steps = len(shown(page, "list_opened", "nl")["rows"]["choices"])
    [first, *_] = tree(handler(page, "hand_views_drawn")()[0]).all("button", kind="ia-item")
    assert (seen_words(first), seen_words(first, "en")) == (f"Nog invoeren {steps} 2 inkooporders", f"To enter {steps} 2 purchase orders")
    counts = {"open": 9, "done": 0, "tasks": 0}
    said = {waiting: [seen_words(tree(enter.views(counts, waiting)).all("button", kind="ia-item")[0], language).split(" ", 3)[-1] for language in STRINGS]
            for waiting in ((1, 1), (3, 2), (0, 1), (0, 0))}
    assert said == {(1, 1): ["1 inkooporder, 1 prijslijst", "1 purchase order, 1 price list"], (3, 2): ["3 inkooporders, 2 prijslijsten", "3 purchase orders, 2 price lists"],
                    (0, 1): ["1 prijslijst", "1 price list"], (0, 0): [NL["enter_about:open"], EN["enter_about:open"]]}


def test_the_two_buttons_of_the_handled_list_go_while_it_is_empty(tmp_path, madeup_out):
    """The two buttons stand in the row of each handled change; those of the page are carriers, out of sight. An empty list has none."""
    page, _, _ = tab_page(tmp_path, madeup_out, hand_helpers=True)
    [row] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "hand-done-row"]
    assert "ia-hidden-carrier" in row.elem_classes
    views, heads, done, _ = handler(page, "hand_views_drawn")()
    assert "<button" not in done and "<tbody" not in done


def test_the_ticks_reach_the_hidden_group_in_one_set(tmp_path, madeup_out):
    """One listener in the browser sets the group's value to the whole list of ticked values: ticking many rows is then one event and
    not one click for each box."""
    page, _, _ = tab_page(tmp_path, madeup_out)
    [proxy] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "hand-rows-set"]
    [rows] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "hand-rows"]
    [listener] = [f for f in page.fns.values() if f.targets == [(proxy._id, "change")]]
    assert listener.fn is None and listener.outputs == [rows] and "iaHandTicked" in listener.js and listener.queue is False


def test_take_back_undoes_only_what_the_last_press_wrote(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    values = [value for _, value in shown(page, "list_opened", "nl")["rows"]["choices"]]
    other = values[1]
    mark(prepared, other.split("+"), "entered", d.clock() - timedelta(minutes=5))          # another window
    shown(page, "changes_entered", [values[0], other], "nl")                               # writes the first only
    assert shown(page, "changes_entered", [other], "nl")["note"].count("al in een ander venster") == 1     # writes nothing
    assert shown(page, "last_undone", "nl")["note"] == "1 regel staat weer op de lijst."
    states = {"+".join(change.ids): change.state for change in changes(prepared)[0]}
    assert states[values[0]] == "open" and states[other] == "entered"


def test_a_list_that_cannot_be_read_leaves_the_press_to_take_back(tmp_path, madeup_out, monkeypatch):
    """A file that is held for a moment gives its answer; the press can still be taken back once the list can be read again."""
    from aid.review import page as page_module

    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    values = [value for _, value in shown(page, "list_opened", "nl")["rows"]["choices"]]
    shown(page, "changes_entered", [values[0]], "nl")

    def held(*_):
        raise PermissionError("held")
    with monkeypatch.context() as patched:
        patched.setattr(page_module, "changes", held)
        assert shown(page, "last_undone", "nl")["note"] == NL["settings_failed"].format(code="PermissionError")
    assert shown(page, "last_undone", "nl")["note"] == "1 regel staat weer op de lijst."


def test_a_press_that_read_the_list_again_takes_the_line_of_new_changes_away(tmp_path, madeup_out):
    """"Laatste keer terugnemen" and "Prijslijst niet invoeren" read the list again as every press does, so the line "Er zijn 2 nieuwe
    wijzigingen bijgekomen" goes with them; the handler of the other presses keeps its triggers."""
    page, _, _ = tab_page(tmp_path, madeup_out, hand_helpers=True)
    by_id = {getattr(block, "elem_id", None): block for block in page.blocks.values()}
    [gone] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "hand_new_gone"]
    assert sorted(gone.targets) == sorted((by_id[name]._id, "click") for name in ("hand-undo-last", "hand-pricelist-dropped"))
    assert gone.outputs == [by_id["hand-new"]] and gone.fn()["visible"] is False


def test_take_back_leaves_what_was_handled_again_since(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    value = shown(page, "list_opened", "nl")["rows"]["choices"][0][1]
    shown(page, "changes_entered", [value], "nl")
    later = d.clock() + timedelta(minutes=5)                                               # another window takes it back and notes it again
    mark(prepared, value.split("+"), "reopened", later)
    mark(prepared, value.split("+"), "dropped", later)
    assert shown(page, "last_undone", "nl")["note"] == NL["blk_undo_none"]


def test_the_row_of_a_try_out_says_so_once_and_asks_no_processing(tmp_path, madeup_out, monkeypatch):
    from aid.execution import by_hand
    from aid.tests.test_order_blocks import drawn, groups
    from aid.tests.test_view_enter import seen_words

    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    monkeypatch.setattr(by_hand, "case_is_tryout", lambda cases_root, case_id: case_id.endswith("_tryout"))
    PreparedWriter(prepared).apply(WriteOp(kind="po_line_price", po_number="270001", version=1, line_id="1", old_value="1.00", new_value="1.10"),
                                   "270001_tryout", "R04", {}, d.clock())
    listed = shown(page, "list_opened", "nl")
    found = groups(drawn(page, listed["seen"], [], "nl"))
    told = [seen_words(row) for row in found["po:270001"]]
    assert told[0] == "Inkooporder 270001 (proefdocument)" and "(proefdocument)" not in " ".join(told[1:])
    assert seen_words(found["po:250108"][0]).endswith(NL["blk_then"])


def test_two_confirmations_of_one_order_ask_the_status_once(tmp_path, madeup_out):
    from aid.tests.test_order_blocks import drawn, groups
    from aid.tests.test_view_enter import seen_words

    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    rows = prepared_rows(prepared, ("set_status", "attach_document"))
    first = next(row for row in rows if row.po_number == "250108")
    writer = PreparedWriter(prepared)
    for kind in ("attach_document", "set_status"):
        source = prepared.parent / "250108_second" / "input" / "tweede.pdf"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(b"%PDF-1.4 second")
        writer.apply(WriteOp(kind=kind, po_number="250108", version=first.version, old_value="Besteld", new_value="Bevestigd",
                             file=str(source)), "250108_second", "R01", {}, d.clock())
    listed = shown(page, "list_opened", "nl")
    steps = [value for text, value in listed["rows"]["choices"] if "250108" in text and value.startswith(("attach:", "status:"))]
    [status] = [value for value in steps if value.startswith("status:")]
    assert len(steps) == 3 and status.count("status:") == 2
    told = [seen_words(row) for row in groups(drawn(page, listed["seen"], [], "nl"))["po:250108"]]
    assert told.count("Status op Bevestigd zetten") == 1 and sum(row.startswith("Bevestiging bijvoegen:") for row in told) == 2
    out = shown(page, "changes_entered", [status], "nl")
    assert out["note"] == "1 stap afgevinkt." and len(attach_marks.done(prepared)) == 2
    assert not [value for _, value in out["rows"]["choices"] if value.startswith("status:") and status.split("+")[0] in value]


def test_the_button_has_the_words_of_the_switch_turned_while_the_page_stands(tmp_path, madeup_out):
    """The switch hand_helpers turned on the settings tab: the line above the list says "klik op Klaar in Exact" at once, and the button has
    that name before the first tick, after each read of the list."""
    page, prepared, _ = tab_page(tmp_path, madeup_out)
    [path] = tmp_path.glob("**/settings.json")
    value = [value for _, value in shown(page, "list_opened", "nl")["rows"]["choices"]][0]
    words = handler(page, "words_opened")
    assert words([], "nl")["value"] == NL["hand_entered"]
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "hand_helpers": True}), encoding="utf-8")
    assert "Klaar in Exact" in str(shown(page, "list_opened", "nl")["intro"])
    assert (words([], "nl")["value"], words([], "nl")["interactive"]) == ("Klaar in Exact", False)
    assert (words([value], "en")["value"], words([value], "en")["interactive"]) == ("Done in Exact (1)", True)
    [bound] = [one for one in page.fns.values() if getattr(one.fn, "__name__", "") == "words_opened"]
    assert page.fns[bound.trigger_after].fn.__name__ == "list_opened"
