"""Tests of the blocks of the tab 'In Exact invoeren' with the switch hand_helpers (aid/review/order_blocks.py and its place on the page)."""
import re
from datetime import datetime
from pathlib import Path

from aid.execution import attach_folder, attach_marks
from aid.execution.by_hand import changes, mark, open_changes
from aid.execution.ops import WriteOp
from aid.execution.writer import PreparedWriter
from aid.review import order_blocks
from aid.review.hand_list import confirmation_rows
from aid.review.i18n import STRINGS
from aid.tests.test_exact_part1 import attach, conf_case
from aid.tests.test_hand_tab import shown, tab_page


def drawn(page, seen, ticked, language):
    """What hand_table_drawn draws (the page binds it once for each listener whose output is the group: the first will do)."""
    return next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "hand_table_drawn")(seen, ticked, language)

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


def test_the_blocks_stand_in_the_tables_place_with_one_block_per_order(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    html = drawn(page, {}, [], "nl")
    assert 'class="ia-hand-frame ia-blocks"' in html and html.count('class="ia-order"') == 2
    assert html.index("250108") < html.index("250114") and "Daarna in Exact: Verrichten." in html
    assert 'id="hand-search"' in html and 'placeholder="Zoek op inkoopordernummer"' in html
    assert "attach:" in html and "status:" in html and "Bevestiging bijvoegen:" in html and "Status op Bevestigd zetten" in html
    assert "ma 23-11-2026" in html and "vr 27-11-2026" in html and "Artikelprijs" in html
    english = drawn(page, {}, [], "en")
    assert "Search by purchase order number" in english and "Attach confirmation:" in english and "Mon 23-11-2026" in english
    assert re.search(r"<script|onerror", html) is None


def test_the_switch_off_leaves_the_table_as_it_was(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    assert listed["tab"]["label"] == "In Exact invoeren (3)" and not any(":" in value.partition("+")[0][:7] for _, value in listed["rows"]["choices"])
    assert "ia-blocks" not in str(drawn(page, listed["seen"], [], "nl"))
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


def test_the_intro_of_the_blocks_says_how_to_work_and_leaves_the_empty_sentence_to_the_list():
    from aid.review.hand_list import intro

    for language, strings in (("nl", NL), ("en", EN)):
        text = intro([], 0, language, helpers=True, to_attach=3)
        assert text == strings["hand_intro_helpers"] and "Klaar in Exact" in NL["hand_intro_helpers"] and "Done in Exact" in EN["hand_intro_helpers"]
        assert intro([], 0, language, helpers=False, to_attach=3).endswith(strings["hand_nothing_attach_many"].format(n=3))


def test_a_price_list_has_a_block_at_the_end_under_its_name_with_a_tick_for_all(tmp_path, madeup_out):
    from aid.tests.test_hand_tab import carry_out, price_list

    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True)
    root = d.settings.cases_root
    carry_out(Path(price_list(tmp_path, "s01.csv", [("KM-1001", "12.70"), ("KM-1002", "8.40")], titles=("item_code", "price"))), "S01",
              {"KM-1001": "12.50", "KM-1002": "8.00"}, {}, root, datetime(2026, 11, 20, 9, 30))
    carry_out(Path(price_list(tmp_path, "s08.csv", [("KM-0801", "12.70")], titles=("item_code", "price"))), "S08", {"KM-0801": "12.50"}, {}, root,
              datetime(2026, 11, 21, 8, 5))                    # the price that the confirmation of PO 250108 asked too: one change, in its order
    html = drawn(page, {}, [], "nl")
    sections = html.split('<section class="ia-order"')[1:]
    titles = [re.search(r"ia-order-tick\" aria-label=\"([^\"]+)\"", section)[1] for section in sections]
    assert titles[-1] == "Alles van Prijslijst S01 (20-11-2026 09:30) aanvinken" and "Prijslijst S08" not in html
    last = sections[-1]
    assert last.count('class="ia-step ia-hand-row') == 2 and "KM-1001" in last and "KM-1002" in last and "Verrichten" not in last
    assert 'data-block="list:' in last and html.index("250108") < html.index("Prijslijst S01")


def test_the_authorization_hint_stands_once_in_the_block_of_its_order(tmp_path, madeup_out):
    from decimal import Decimal

    page, prepared, d = tab_page(tmp_path, madeup_out, hand_helpers=True, limit=Decimal("100.13"))
    listed = shown(page, "list_opened", "nl")
    assert listed["intro"] == f"{NL['hand_intro_helpers']}" and NL["hand_hint"] not in listed["intro"]       # no line per order above the list
    html = drawn(page, listed["seen"], [], "nl")
    assert html.count(NL["hand_hint"]) == 1 and html.index(NL["hand_hint"]) > html.index("250114") > html.index("250108")
    assert "Inkooporder 250114" in html.split(NL["hand_hint"])[0].rsplit("<section", 1)[1]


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
    assert NL["todo:closed_status"] == "Zet de status in Exact op Bevestigd: tabblad In Exact invoeren."
    attach_marks.mark_done(prepared, [item["steps"][1][1]], NOW)
    assert work_of_case(prepared, NOW, case_id, helpers=True) == (0, False, False) and confirmations_waiting(prepared, NOW, True) == []
    later = datetime(2027, 1, 21, 9, 0)                                                                  # 30 days: past 7, within 45
    other, doc = conf_case(cases, "250102", 2)
    attach(PreparedWriter(prepared), other, "250102", doc, NOW)
    assert cases_attaching(prepared, later, helpers=True) == {other} and cases_attaching(prepared, later) == set()


def test_the_section_of_the_confirmations_is_hidden_by_a_rule_that_beats_the_one_that_lays_it_out():
    """The page lays the section out with "#hand-confirm-part:has(table)" (two ids' worth, aid/review/look.py): the rule that hides it
    under the blocks names the id twice, or the old table stays on the page under the blocks."""
    from aid.review.order_blocks_look import CSS

    assert ".tabitem:has(.ia-blocks) #hand-confirm-part#hand-confirm-part" in CSS


def test_the_file_of_a_price_list_stays_in_view_under_the_blocks_and_its_two_presses_are_the_tick_at_its_head():
    """The line under the list holds two rows. The pair for one block goes, as each block has its own tick. The row of a price list keeps
    its file ("Prijzen downloaden"), which nothing on the blocks replaces, with the choice of the list; its two presses for the whole
    list go, as the tick at the head of the list with "Klaar in Exact" or "Niet invoeren" does the same. Without a file (a share link) the
    row goes too."""
    from aid.review.order_blocks_look import CSS

    hidden = [part.strip() for rule in CSS.split("}") if "display: none" in rule for part in rule.split("{")[0].split("*/")[-1].split(", ")]
    assert ".tabitem:has(.ia-blocks) #hand-pairs#hand-pairs > .row:not(#hand-pricelists)" in hidden
    assert ".tabitem:has(.ia-blocks) #hand-pricelists#hand-pricelists > button:not(#hand-pricelist-download)" in hidden
    assert ".tabitem:has(.ia-blocks) #hand-pricelists#hand-pricelists:not(:has(#hand-pricelist-download))" in hidden
    assert not {".tabitem:has(.ia-blocks) #hand-pairs#hand-pairs", ".tabitem:has(.ia-blocks) #hand-pricelists#hand-pricelists"} & set(hidden)
