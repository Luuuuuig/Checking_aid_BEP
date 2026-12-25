"""Tests of the orders of the tab 'In Exact invoeren' with the switch hand_helpers: their data (aid/review/order_blocks.py), and the table with
a row per order in which they stand on the page (enter.orders_table)."""
import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from aid.execution import attach_folder, attach_marks
from aid.execution.by_hand import changes, mark, open_changes
from aid.execution.ops import WriteOp
from aid.execution.writer import PreparedWriter
from aid.review import enter, look, order_blocks, order_blocks_look, view_enter
from aid.review.hand_list import confirmation_rows
from aid.review.i18n import STRINGS
from aid.tests.css_rules import blocks as style_blocks, check_bans, rule, selectors
from aid.tests.test_exact_part1 import attach, conf_case
from aid.tests.test_hand_tab import handler, shown, tab_page
from aid.tests.test_view_enter import Node, copies_in, said, seen_words, tree


def drawn(page, seen, ticked, language):
    """What hand_table_drawn draws (the page binds it once for each listener whose output is the group: the first will do)."""
    return next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "hand_table_drawn")(seen, ticked, language)


def groups(html: str) -> dict[str, list[Node]]:
    """The rows of each order or price list of the drawn table, by its id ("po:250108"), in their order."""
    bodies = [body.all("tr") for body in tree(html).one("table").all("tbody")]
    assert all([row["class"] for row in rows].count("is-group") == 1 and rows[0]["class"] == "is-group" for rows in bodies)
    return {rows[0].one("input")["data-group"]: rows for rows in bodies}


NOW = datetime(2026, 12, 22, 9, 0)
NL, EN = STRINGS["nl"], STRINGS["en"]


def test_a_confirmation_has_an_attach_step_and_a_status_step_until_they_are_ticked(tmp_path):
    cases = tmp_path / "cases"
    prepared = cases / "prepared"
    case_id, doc = conf_case(cases, "250101", 1)
    attach(PreparedWriter(prepared), case_id, "250101", doc, NOW)
    state = order_blocks.confirmation_state(prepared, NOW)
    [item] = state.open
    assert [kind for kind, _ in item["steps"]] == ["attach", "status"] and order_blocks.open_step_count(prepared, NOW) == 2
    attach_marks.mark_done(prepared, [item["steps"][0][1]], NOW)
    [item] = order_blocks.confirmation_state(prepared, NOW).open
    assert [kind for kind, _ in item["steps"]] == ["status"]
    attach_marks.mark_done(prepared, [item["steps"][0][1]], NOW)
    state = order_blocks.confirmation_state(prepared, NOW)
    assert state.open == [] and len(state.handled) == 1
    [(text, value, _)] = order_blocks.handled_rows(state, cases, "nl")
    assert text.startswith("Bevestiging inkooporder 250101") and text.endswith("(bijgevoegd en status gezet door u op 22-12-2026)")
    assert value.startswith("attach:") and "+status:" in value


def test_a_status_prepared_later_brings_the_row_back_with_the_status_alone(tmp_path):
    cases = tmp_path / "cases"
    prepared = cases / "prepared"
    case_id, doc = conf_case(cases, "250111", 1)
    attach(PreparedWriter(prepared), case_id, "250111", doc, NOW, status=False)
    [item] = order_blocks.confirmation_state(prepared, NOW).open
    assert [kind for kind, _ in item["steps"]] == ["attach"]
    attach_marks.mark_done(prepared, [item["steps"][0][1]], NOW)
    assert order_blocks.confirmation_state(prepared, NOW).open == []
    PreparedWriter(prepared).apply(WriteOp(kind="set_status", po_number="250111", version=1, old_value="Besteld", new_value="Bevestigd"),
                                   case_id, "B01", {}, datetime(2026, 12, 23, 9, 0))
    [item] = order_blocks.confirmation_state(prepared, datetime(2026, 12, 23, 10, 0)).open
    assert [kind for kind, _ in item["steps"]] == ["status"]


def test_a_step_stays_45_days_and_then_leaves_with_a_count(tmp_path):
    cases = tmp_path / "cases"
    prepared = cases / "prepared"
    case_id, doc = conf_case(cases, "250101", 1)
    attach(PreparedWriter(prepared), case_id, "250101", doc, datetime(2026, 11, 1, 9, 0))
    assert len(order_blocks.confirmation_state(prepared, datetime(2026, 12, 15, 9, 0)).open) == 1          # 44 days
    state = order_blocks.confirmation_state(prepared, datetime(2026, 12, 20, 9, 0))                         # 49 days
    assert state.open == [] and state.faded == 1
    assert order_blocks.confirmation_state(prepared, datetime(2027, 2, 1, 9, 0)).faded == 0               # long gone: no line


def test_week_and_range_chips_give_the_first_and_the_last_working_day(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=("MU14",))
    [date] = [change for change in open_changes(prepared) if change.kind == "po_line_date"]
    chips = order_blocks.day_chips(date, "nl")
    assert [(chip["text"], chip["copy"]) for chip in chips] == [("ma 23-11-2026", "23-11-2026"), ("vr 27-11-2026", "27-11-2026")]
    assert chips[0]["name"] == "Kopieer 23-11-2026, eerste dag van week 48"
    assert [chip["text"] for chip in order_blocks.day_chips(date, "en")] == ["Mon 23-11-2026", "Fri 27-11-2026"]
    assert order_blocks.day_chips(date.model_copy(update={"new_value": "2026-11-23/2026-11-27"}), "nl")[1]["name"] == "Kopieer 27-11-2026, laatste dag"
    assert order_blocks.day_chips(date.model_copy(update={"new_value": "2026-11-23"}), "nl") == []


def test_the_switch_is_off_by_default_and_a_dump_stays_as_it_was():
    from aid.settings import Settings
    from aid.tests.conftest import SETTINGS

    assert SETTINGS.hand_helpers is False and "hand_helpers" not in SETTINGS.model_dump()
    assert SETTINGS.model_copy(update={"hand_helpers": True}).model_dump()["hand_helpers"] is True
    assert Settings.model_fields["hand_helpers"].default is False


def test_an_order_is_a_row_with_what_is_to_do_for_it_under_it(tmp_path, madeup_out):
    """A row per order with one tick box for all of it, the copy button of its number, its supplier, the day of its confirmation and, at its
    right end, that the order is processed in Exact afterwards; under it a row for each change, which says the line, and for each step of the
    confirmation, whose words take the whole width. Everything stands in both languages, as the rest of the tab does."""
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    html = drawn(page, {}, [], "nl")
    found = groups(html)
    assert list(found) == ["po:250108", "po:250114"] and "is-orders" in tree(html).one("table")["class"].split()
    head, *steps = found["po:250108"]
    assert seen_words(head) == "Inkooporder 250108 S08 · bevestigd op 12-11-2026 Daarna in Exact: Verrichten"
    assert seen_words(head, "en") == "Purchase order 250108 S08 · confirmed on 12-11-2026 Then in Exact: Verrichten"
    assert [said(head.one("label"), language) for language in STRINGS] == ["Alles van Inkooporder 250108 (S08) aanvinken", "Tick everything of Purchase order 250108 (S08)"]
    assert copies_in(head) == [("250108", "Kopieer 250108, inkoopordernummer")]
    assert [seen_words(row) for row in steps] == [
        "regel 1 KM-0801 Prijs 12,50 12,70", "artikelprijs KM-0801 Inkoopprijs onbekend 12,70", "Bevestiging bijvoegen: 250108 S08 MU08_conf.pdf",
        "Status op Bevestigd zetten"]
    assert [[cell["colspan"] for cell in row.all("td")][1:] for row in steps[2:]] == [["6"], ["6"]]
    assert [box["data-group"] for row in steps for box in row.all("input")] == ["po:250108"] * 4
    values = [row.one("input")["data-value"] for row in steps]
    assert [value.partition(":")[0] for value in values[2:]] == ["attach", "status"]
    [(path, name)] = copies_in(steps[2])
    assert Path(path).parent == attach_folder.folder_of(d.settings.cases_root).resolve() and name.startswith("Kopieer pad van 250108 S08 MU08_conf.pdf")
    # the week of the other order: its name, and its first and its last working day, each with its copy button in the notation of Exact
    week = found["po:250114"][1]
    assert seen_words(week) == "regel 1 KM-1401 Leverdatum 16-11-2026 week 48 (2026): ma 23-11-2026 vr 27-11-2026"
    assert seen_words(week, "en") == "line 1 KM-1401 Delivery date 16-11-2026 week 48 (2026): Mon 23-11-2026 Fri 27-11-2026"
    assert [text for text, _ in copies_in(week)] == ["KM-1401", "23-11-2026", "27-11-2026"]
    # a ticked row, and only that one
    assert [row.one("input")["data-value"] for rows in groups(drawn(page, {}, [values[2]], "nl")).values() for row in rows
            if "checked" in row.one("input").attributes] == [values[2]]
    assert re.search(r"<script|onerror", html) is None and seen_words(tree(drawn(page, {}, [], "en"))) == seen_words(tree(html))


def test_the_words_of_the_search_stand_with_each_order(tmp_path, madeup_out):
    """The script finds an order by its number, its supplier, its articles and the name of its file, without a press of the server; when none
    holds the words, a line under the table says so and clears them."""
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    html = drawn(page, {}, [], "nl")
    looked_in = [body["data-search"] for body in tree(html).one("table").all("tbody")]
    assert all(word in looked_in[0] for word in ("250108", "s08", "km-0801", "mu08_conf")) and "250114" in looked_in[1] and "250114" not in looked_in[0]
    none = tree(html).one("p", kind="ia-enter-none")
    assert "hidden" in none.attributes and said(none) == f"{NL['blk_none_found']} {NL['blk_search_clear']}" and none.one("button")["data-enter-act"] == "unfind"


def test_the_switch_off_leaves_the_table_as_it_was(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    assert listed["tab"]["label"] == "In Exact invoeren (3)" and not any(":" in value.partition("+")[0][:7] for _, value in listed["rows"]["choices"])
    assert "is-orders" not in str(drawn(page, listed["seen"], [], "nl"))
    assert not (prepared / "bijvoegen").exists() and not (prepared / attach_marks.FILE).exists()


def test_two_confirmations_of_one_order_have_one_status_in_the_label_as_in_the_list(tmp_path, madeup_out):
    """The label counted the status of an order once per confirmation after a read of the list, and once per order at the next tick of
    the timer: the number fell without a press."""
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    for number in (1, 2):
        case_id, doc = conf_case(prepared.parent, "250199", number, f"MU_conf{number}.pdf", b"%PDF " + str(number).encode())
        attach(PreparedWriter(prepared), case_id, "250199", doc, d.clock())
    listed = shown(page, "list_opened", "nl")
    [ticked] = [f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "hand_label_ticked"][:1]
    in_list = len(set(re.findall(r'value="((?:attach|status):[^"]+)"', drawn(page, listed["seen"], [], "nl"))))
    assert in_list == 4 + 3                                  # two orders with two steps, and two confirmations with one status
    assert listed["tab"]["label"] == ticked("nl", listed["seen"])[0]["label"] == f"In Exact invoeren ({3 + in_list})"


def test_ticking_steps_and_taking_the_last_press_back(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    listed = shown(page, "list_opened", "nl")
    values = [value for _, value in listed["rows"]["choices"]]
    steps = [value for value in values if value.startswith(("attach:", "status:"))]
    assert len(steps) == 4 and listed["tab"]["label"] == "In Exact invoeren (7)"          # 3 changes and 4 steps
    price = [value for _, value in listed["rows"]["choices"] if "prijs 12,50" in dict((v, t) for t, v in listed["rows"]["choices"])[value]][0]
    out = shown(page, "changes_entered", [price, steps[0]], "nl")
    assert out["note"] == "1 wijziging verwerkt in de werklijst. 1 stap afgevinkt." and out["tab"]["label"] == "In Exact invoeren (5)"
    undone = shown(page, "last_undone", "nl")
    assert undone["note"] == "2 regels staan weer op de lijst." and undone["tab"]["label"] == "In Exact invoeren (7)"
    assert shown(page, "last_undone", "nl")["note"] == NL["blk_undo_none"]
    dropped = shown(page, "changes_dropped", [steps[1]], "nl")
    assert dropped["note"] == NL["blk_steps_not_dropped"] and attach_marks.done(prepared) == {}


def test_the_ready_pdfs_follow_the_open_attach_steps(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    drawn(page, {}, [], "nl")
    folder = attach_folder.folder_of(d.settings.cases_root)
    names = sorted(path.name for path in folder.iterdir())
    assert names == ["250108 S08 MU08_conf.pdf", "250114 S14 MU14_conf.pdf"]
    [attach_id] = [row["entry_id"] for row in confirmation_rows(prepared, datetime(2026, 11, 12, 9, 0)) if row["po_number"] == "250108"]
    attach_marks.mark_done(prepared, [attach_id], datetime(2026, 11, 12, 10, 0))
    drawn(page, {}, [], "nl")
    assert sorted(path.name for path in folder.iterdir()) == ["250114 S14 MU14_conf.pdf"]
    attach_marks.reopen(prepared, [attach_id], datetime(2026, 11, 12, 11, 0))
    drawn(page, {}, [], "nl")
    assert len(list(folder.iterdir())) == 2
    assert changes(prepared) and mark and Path


def test_the_intro_of_the_orders_says_how_to_work_and_leaves_the_empty_sentence_to_the_list():
    from aid.review.hand_list import intro

    for language, strings in (("nl", NL), ("en", EN)):
        text = intro([], 0, language, helpers=True, to_attach=3)
        assert text == strings["hand_intro_helpers"] and "Klaar in Exact" in NL["hand_intro_helpers"] and "Done in Exact" in EN["hand_intro_helpers"]
        assert intro([], 0, language, helpers=False, to_attach=3).endswith(strings["hand_nothing_attach_many"].format(n=3))


def test_a_price_list_stands_last_with_a_tick_for_all_and_its_file(tmp_path, madeup_out):
    """The article prices of a price list stand under a row of that list, the newest list first and after the orders: a tick for all, when it
    was put on the list, and the press that downloads its prices. A price that a confirmation asks too stands with its order alone."""
    from aid.tests.test_hand_tab import carry_out, price_list

    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    root = d.settings.cases_root
    for supplier, rows, old, at in (("S04", [("KM-0401", "4.95")], {"KM-0401": "4.80"}, datetime(2026, 11, 19, 9, 0)),
                                    ("S01", [("KM-1001", "12.70"), ("KM-1002", "8.40")], {"KM-1001": "12.50", "KM-1002": "8.00"}, datetime(2026, 11, 20, 9, 30)),
                                    ("S08", [("KM-0801", "12.70")], {"KM-0801": "12.50"}, datetime(2026, 11, 21, 8, 5))):     # the price that order 250108 asks
        carry_out(Path(price_list(tmp_path, f"{supplier}.csv", rows, titles=("item_code", "price"))), supplier, old, {}, root, at)
    found = groups(drawn(page, {}, [], "nl"))
    assert list(found)[:2] == ["po:250108", "po:250114"] and [name[:18] for name in list(found)[2:]] == ["list:pricelist_S01", "list:pricelist_S04"]
    head, *prices = found[list(found)[2]]
    assert seen_words(head) == "Prijslijst S01 20-11-2026 09:30 Prijzen downloaden (csv voor Excel)"
    assert said(head.one("label")) == "Alles van Prijslijst S01 (20-11-2026 09:30) aanvinken"
    [file] = head.all("button")
    assert (file["data-enter-act"], f"list:{file['data-value']}") == ("download", list(found)[2]) and said(file).endswith(": Prijslijst S01 (20-11-2026 09:30)")
    assert [seen_words(row) for row in prices] == ["artikelprijs KM-1001 Inkoopprijs 12,50 12,70", "artikelprijs KM-1002 Inkoopprijs 8,00 8,40"]


def test_the_authorization_hint_stands_once_in_the_row_of_its_order(tmp_path, madeup_out):
    from decimal import Decimal

    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True, limit=Decimal("100.13"))
    listed = shown(page, "list_opened", "nl")
    assert listed["intro"] == f"{NL['hand_intro_helpers']}" and NL["hand_hint"] not in listed["intro"]       # no line per order above the list
    html = drawn(page, listed["seen"], [], "nl")
    [(name, row)] = [(name, row) for name, rows in groups(html).items() for row in rows if NL["hand_hint"] in seen_words(row)]
    assert (name, row["class"], len(row.all("svg", kind="ia-icon-attention"))) == ("po:250114", "is-group", 1)


def test_a_confirmation_without_a_copy_in_the_folder_says_so_in_its_own_row(tmp_path, madeup_out):
    """What could not be copied stands under its own row, so that the buyer knows which file he must look for; the notice above the table is
    for what no row can say: a copy that is still in the folder because the file is open."""
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    for source in d.settings.cases_root.glob("250108*/input/*"):
        source.unlink()
    html = drawn(page, {}, [], "nl")
    rows = groups(html)["po:250108"]
    [note] = [row for row in rows if row["class"] == "ia-enter-note"]
    before = rows[rows.index(note) - 1]
    assert seen_words(note) == NL["blk_not_in_folder"] and seen_words(before).startswith("Bevestiging bijvoegen:")
    assert note["data-for"] == before.one("input")["data-value"] and "ia-enter-told" not in html
    built = {language: [] for language in STRINGS}
    told = tree(enter.orders_table(built, [], [("blk_folder_failed", 0), ("blk_folder_held", 1)])).one(kind="ia-enter-told")
    assert (said(told), said(told, "en")) == (NL["blk_folder_held_one"], EN["blk_folder_held_one"])


def test_a_handled_confirmation_goes_back_on_the_list_by_the_button_of_the_handled_list(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    listed = shown(page, "list_opened", "nl")
    steps = [value for _, value in listed["rows"]["choices"] if value.startswith(("attach:", "status:"))][:2]
    shown(page, "changes_entered", steps, "nl")
    done_opened = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "done_opened")
    texts, choice = done_opened("nl", None)[0], done_opened("nl", None)[1]
    [row] = [(text, value) for text, value in choice["choices"] if text.startswith("Bevestiging inkooporder")]
    assert row[1] == "+".join(steps) and row[0].endswith("(bijgevoegd en status gezet door u op 12-11-2026)") or "bijgevoegd" in row[0]
    reopened = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "change_reopened")
    result = reopened(row[1], "nl")
    assert result[5] == "De regel staat weer op de lijst." or NL["hand_reopened"] in str(result)
    assert attach_marks.done(prepared) == {}
    put_back = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "change_put_back")
    assert NL["blk_step_not_put_back"] in str(put_back(row[1], "nl"))
    assert texts


def test_ticked_steps_leave_the_words_of_what_is_left_in_exact_while_the_switch_is_on(tmp_path):
    """With the switch on the close answer, "Beoordelen" and the digest follow the ticks of the steps and their 45 days; with it off
    they are the list of confirmations of 7 days, as before."""
    from aid.review.exact_work import cases_attaching, cases_status_only, confirmations_waiting, work_of_case
    from aid.review.page import _todo
    from aid.review.status import CaseLine

    cases = tmp_path / "cases"
    prepared = cases / "prepared"
    case_id, doc = conf_case(cases, "250101", 1)
    attach(PreparedWriter(prepared), case_id, "250101", doc, NOW)
    [item] = order_blocks.confirmation_state(prepared, NOW).open
    attach_marks.mark_done(prepared, [item["steps"][0][1]], NOW)
    assert work_of_case(prepared, NOW, case_id, helpers=True) == (0, False, True)
    assert cases_attaching(prepared, NOW, helpers=True) == set() and cases_status_only(prepared, NOW, helpers=True) == {case_id}
    assert work_of_case(prepared, NOW, case_id) == (0, True, True) and cases_status_only(prepared, NOW) == set()      # switch off
    closed = CaseLine(case_id, "250101", "S01", NOW, "closed_itself", None)
    assert _todo(closed, set(), set(), {case_id}) == "closed_status" and _todo(closed, {case_id}, set(), {case_id}) == "closed_changes_status"
    assert NL["todo:closed_status"] == "Zet de status in Exact op Bevestigd."
    attach_marks.mark_done(prepared, [item["steps"][1][1]], NOW)
    assert work_of_case(prepared, NOW, case_id, helpers=True) == (0, False, False) and confirmations_waiting(prepared, NOW, True) == []
    later = datetime(2027, 1, 21, 9, 0)                                                                  # 30 days: past 7, within 45
    other, doc = conf_case(cases, "250102", 2)
    attach(PreparedWriter(prepared), other, "250102", doc, NOW)
    assert cases_attaching(prepared, later, helpers=True) == {other} and cases_attaching(prepared, later) == set()


def test_the_view_of_the_confirmations_goes_while_each_stands_with_its_order(tmp_path, madeup_out):
    """With the switch the confirmations stand with their orders, so the list at the left has no view for them, or each would stand on the
    page twice; without it the view is there."""
    for helpers in (True, False):
        page = tab_page(tmp_path / str(helpers), madeup_out, hand_helpers=helpers)[0]
        views = handler(page, "hand_views_drawn")()[0]
        assert 'data-value="open"' in views and ('data-value="attach"' in views) is not helpers


def test_the_file_of_a_price_list_comes_from_the_row_of_that_list(tmp_path, madeup_out):
    """Today's choice of a list, its presses for the whole list and its download stay in the page, out of sight. The press in the row of a list
    writes that list into a hidden field, behind a number that makes each press a change; the choice takes it, and once the file of the
    list chosen is there, the page says whose file it is, by which the script waits before it presses the download."""
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    by_id = {getattr(block, "elem_id", None): block for block in page.blocks.values()}
    for name in ("hand-pricelist-dropped", "hand-pricelist-download", "hand-pricelist-asked"):
        assert "ia-hidden-carrier" in by_id[name].elem_classes, name
    [asked] = [f for f in page.fns.values() if f.targets == [(by_id["hand-pricelist-asked"]._id, "change")]]
    [choice] = asked.outputs
    assert asked.fn is None and "asked.indexOf(' ') + 1" in asked.js and "ia-hidden-carrier" in choice.elem_classes and choice.label == NL["hand_pricelist"]
    [written] = [f for f in page.fns.values() if "dataset.enterFile" in str(f.js)]
    assert page.fns[written.trigger_after].fn.__name__ == "prices_downloadable" and written.inputs == [choice]
    for part in ("carrierFilled('#hand-pricelist-asked', mine + ' ' + wanted)", "document.documentElement.dataset.enterFile",
                 "carrierPressed('#hand-pricelist-download')", "enterLine('noFile', false)"):
        assert part in view_enter.JS, part
    assert f'data-no-file="{NL["enter_file_failed"]}' in by_id["hand-copy"].value


SEARCH = r"""
const vm = require('node:vm');
const { script, address, steps } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
class Classes extends Set { contains(name) { return this.has(name); } toggle(name) { if (!this.delete(name)) this.add(name); } }
let orders = [], read = '0';
const field = { value: '' }, none = { hidden: true };
let there = steps[0][0] !== 'sought', went = [];                       // the page draws the tab the first time it opens
const document = { getElementById: (id) => (id === 'hand-search' && there ? field : null), querySelectorAll: () => orders, querySelector: () => none };
const context = { document, enterRead: () => read, window: { location: { search: address } }, URLSearchParams, Date, enterSync: () => went.push('drawn'),
  placeOpened: (place) => { went.push(place); } };
const { run, sought } = vm.runInContext('(() => { let enterView; ' + script + '; const orderSync = orderFound; return { run: orderFound, sought: (text) => { orderSought(text); return enterView; } }; })()',
  vm.createContext(context));
process.stdout.write(JSON.stringify(steps.map(([what, value]) => {
  if (what === 'sought') { went = []; return [sought(value), ...went]; }
  if (what === 'draws') there = true;
  if (what === 'types') field.value = value;
  if (what === 'draws') { orders = value.map((search) => ({ dataset: { search }, classList: new Classes() })); read = String(Number(read) + 1); }
  run();
  return [field.value, orders.filter((order) => !order.classList.contains('ia-filtered')).map((order) => order.dataset.search), !none.hidden];
})));
"""


def test_the_search_leaves_the_orders_it_finds_and_goes_when_the_last_of_them_is_done():
    """Every word must stand in what is known of the order; a term that finds nothing keeps its words and says so; and once the last order
    found is ticked off the search goes, for "Geen order gevonden" would stand there while the other orders still wait. The term stays
    through a drawing in which its order is still there, and the address of the page can hold one. A link on another tab, "In Exact
    invoeren" under the answer of a close or above a price list that was put on the list, leads to what it names."""
    if shutil.which("node") is None:
        pytest.skip("needs node")
    script = "".join(part[part.index(start):part.index(end)] for part, start, end in (
        (view_enter.JS, "  const enterSeen =", "  const enterActs ="), (order_blocks_look.JS, "  const orderFind =", "  const orderHidden =")))

    def found(address: str, *steps) -> list:
        given = json.dumps({"script": script, "address": address, "steps": steps})
        done = subprocess.run([shutil.which("node"), "-e", SEARCH], input=given, capture_output=True, encoding="utf-8", timeout=60)
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)
    a, b, c = "250108 s08 km-0801", "250109 s09 km-0901", "250114 s14 km-1401"
    assert found("", ["draws", [a, b, c]], ["types", "25010"], ["types", " KM-0901  S09 "], ["types", "zzz"], ["types", ""]) == [
        ["", [a, b, c], False], ["25010", [a, b], False], [" KM-0901  S09 ", [b], False], ["zzz", [], True], ["", [a, b, c], False]]
    assert found("", ["draws", [a, b, c]], ["types", "250109"], ["draws", [a, b, c]], ["draws", [a, c]]) == [
        ["", [a, b, c], False], ["250109", [b], False], ["250109", [b], False], ["", [a, c], False]]
    assert found("?tab=invoeren&order=250114", ["draws", [a, b, c]], ["types", ""]) == [["250114", [c], False], ["", [a, b, c], False]]
    assert found("?order=259999", ["draws", [a, b, c]])[-1] == ["259999", [], True]                      # an order that is done already
    # a link of another tab fills it too, also before this tab was opened for the first time, and in place of what was typed since
    lists = [a, b, "s09 s09 (22-12-2026 22:25) km-0901"]
    assert found("?order=250108", ["sought", "S09"], ["draws", lists], ["types", "250108"], ["sought", "250109"], ["draws", lists]) == [
        ["open", "drawn", "invoeren"], ["S09", lists[1:], False], ["250108", [a], False], ["open", "drawn", "invoeren"], ["250109", [b], False]]


LINK = r"""
const vm = require('node:vm');
const { script, steps } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
class Element {
  constructor(href, row) { this.href = href; this.dataset = row; }
  closest(asked) { return asked.startsWith('a[') === Boolean(this.href) ? this : null; }
  getAttribute() { return this.href; }
}
const seen = { field: null, opened: [] }, clicked = [];
const pressed = (event) => clicked.forEach((heard) => heard(event));
const document = { addEventListener: (kind, heard) => { if (kind === 'click') clicked.push(heard); }, body: null, documentElement: { lang: 'nl' },
  getElementById: (id) => (id === 'hand-search' ? seen.field : null), querySelectorAll: () => [],
  querySelector: (asked) => (asked.includes('.is-orders') ? seen.field : null) };
class MutationObserver { observe() {} }
vm.runInContext('(() => { let enterView = "done"; ' + script + '; heard.drawn = orderSync; heard.view = () => enterView; })()', vm.createContext({ document, MutationObserver, Element, URL, URLSearchParams, setTimeout,
  heard: seen, enterActs: {}, enterTables: [], enterTicked: () => {}, enterTicks: () => [], enterHand: { cleared: 0 }, enterRead: () => '1',
  enterSync: () => {}, placeOpened: (tab) => seen.opened.push(tab), window: { location: { search: '', href: 'http://localhost/' } } }));
process.stdout.write(JSON.stringify(steps.map(([what, value]) => {
  if (what === 'comes') { seen.field = { value: '' }; seen.drawn(); }
  if (what === 'types') seen.field.value = value;
  if (what === 'goes') pressed({ target: new Element('?tab=invoeren&order=' + value, {}), preventDefault: () => {} });
  if (what === 'left') pressed({ target: new Element('?tab=invoeren&order=' + value[1], { enterView: value[0] }), preventDefault: () => {} });
  if (what === 'row') pressed({ target: new Element(null, { enterView: value[0], order: value[1] }), preventDefault: () => {} });
  return what === 'row' || what === 'left' ? [seen.field && seen.field.value, seen.view()] : [seen.field && seen.field.value, seen.opened.length];
})));
"""


def test_the_link_of_a_closed_case_opens_the_tab_also_when_it_was_never_open():
    """The page library puts a tab into the page when it opens for the first time. The link under the answer of a close, "In Exact invoeren",
    must open it before that too, and the order stands in the field once the field is there; a second link changes the field at once."""
    if shutil.which("node") is None:
        pytest.skip("needs node")
    seen = view_enter.JS[view_enter.JS.index("  const enterSeen ="):view_enter.JS.index("  const enterActs =")]
    given = json.dumps({"script": seen + order_blocks_look.JS, "steps": [["goes", "250114"], ["comes", ""], ["types", ""], ["goes", "250109"]]})
    done = subprocess.run([shutil.which("node"), "-e", LINK], input=given, capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [[None, 1], ["250114", 1], ["", 1], ["250109", 2]]


def test_a_case_opens_the_list_where_its_work_stands():
    """"In Exact invoeren" of a row of the start page and under the answer of a close: the tab opens at the list that holds the case, whatever
    view was left there. A confirmation that is only to be attached stands on "Bijvoegen" while the switch is off, and never on "Nog
    invoeren" (with the switch on that view is not there, and enterSync takes the first one); the order stands in the search."""
    if shutil.which("node") is None:
        pytest.skip("needs node")
    seen = view_enter.JS[view_enter.JS.index("  const enterSeen ="):view_enter.JS.index("  const enterActs =")]
    given = json.dumps({"script": seen + order_blocks_look.JS, "steps": [["row", ["attach", "250104"]], ["comes", ""], ["row", ["open", "250108"]],
                                                                           ["left", ["attach", "250103"]]]})
    done = subprocess.run([shutil.which("node"), "-e", LINK], input=given, capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [[None, "attach"], ["250104", 0], ["250108", "open"], ["250103", "attach"]]


def test_what_the_switch_adds_keeps_the_rules_of_the_page(tmp_path, madeup_out):
    """The style of the orders keeps the bans of the page, its script names begin with their own word, and nothing of it shows or works while
    the switch is off: the search, the links and the way back stand behind the class that enter.titles gives the heads with the switch on."""
    css, script = order_blocks_look.CSS, order_blocks_look.JS
    check_bans(css)
    assert css in look.PAGE_CSS and script in look.PAGE_JS and look.PAGE_JS.index(view_enter.JS) < look.PAGE_JS.index(script)
    assert all(name.startswith("order") for name in re.findall(r"^  (?:const|let|function) (\w+)", script, flags=re.M))
    for banned in ("innerHTML", "http", "insertAdjacentHTML", "outerHTML", ".replace('{text}'"):
        assert banned not in script, banned
    hidden = {selector for head, body in style_blocks(css)[""] if body == {"display": "none"} for selector in selectors(head)}
    assert "#hand-work:not(:has(.is-orders)) #hand-find" in hidden and '#hand-page[data-view]:not([data-view="open"]) #hand-find' in hidden
    # the link of the folder goes behind the ticks that the search hides, which stand in its place under the buttons
    assert [one for one in hidden if ".ia-enter-hidden > :not([hidden])" in one and one.endswith(".ia-state:has(.ia-enter-folder)")]
    assert "if (!document.querySelector('.ia-enter-heads.is-orders, #hand-page[data-back]')) return;" in script
    for helpers in (True, False):
        page = tab_page(tmp_path / str(helpers), madeup_out, hand_helpers=helpers)[0]
        heads = tree(handler(page, "hand_views_drawn")()[1])
        assert ("is-orders" in heads.one(kind="ia-enter-heads")["class"].split()) is helpers
        acts = [button["data-enter-act"] for button in heads.all("button", data_enter_act="")]
        assert acts == (["folder", "undo"] if helpers else [])
        assert len([block for block in page.blocks.values() if getattr(block, "elem_id", None) == "hand-find"]) == 1


def test_the_rows_of_the_orders_are_34_pixels_high_and_only_the_table_scrolls():
    """A row is as high as its tick box, of 24 px, needs: 34 px with its line, unless a note or a second value stands under it. The order stays in
    view above its rows, as in the table without the switch, and a notice above the table leaves it the height that is left."""
    css = view_enter.CSS
    box, cell = rule(css, ".ia-enter-box > label"), rule(css, ".is-changes td")["padding"].split()
    assert int(box["height"].removesuffix("px")) - 2 + sum(int(cell[at].removesuffix("px")) for at in (0, 2)) + 1 == 34 and box["margin"] == "-1px 0"
    assert rule(css, ".is-changes .is-group")["position"] == "sticky" and tree(enter.orders_table({language: [] for language in STRINGS}, [])).inside == []
    under = rule(order_blocks_look.CSS, ".ia-enter-told + .ia-enter-frame")
    assert (under["flex"], under["height"], under["min-height"]) == ("0 1 auto", "auto", "0") and rule(css, ".ia-enter-frame")["overflow"] == "auto"
