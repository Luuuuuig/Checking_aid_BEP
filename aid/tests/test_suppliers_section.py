"""Tests of the section "Leveranciers" of the settings redesign (plan of 3 December 2026, Task 4): the table of the suppliers whose
row chooses the supplier in the page's own dropdown, kept and hidden; the search above it; "Leverancier toevoegen" at the top; the
question in place before a supplier is removed; and the words of the section in both languages. Its HTML and its style rules have
their tests in test_view_rules.py. The handlers of today (supplier_chosen, save_supplier, remove_supplier, buyer_opened,
buyer_relabel, suppliers_table_shown) keep their triggers, inputs and outputs: the table of today stays in the page as the hidden
carrier of what they show, and the new parts are new handlers."""
import re

import pytest

from aid.review import look, view_rules
from aid.review.buyer_settings import supplier_rows
from aid.review.i18n import STRINGS
from aid.review.page import NEW_SUPPLIER, build_app, import_gradio
from aid.review.rules_view import suppliers_count_html
from aid.settings import load_settings
from aid.tests.conftest import deps
from aid.tests.css_rules import rule
from aid.tests.test_settings_tab import BUYER, held, section, tab
from aid.tests.test_view_rules import words

NEW_WORDS = ("suppliers_search", "suppliers_search_placeholder", "suppliers_count", "suppliers_count_one", "suppliers_found",
             "suppliers_without_email", "suppliers_none_found", "suppliers_no_email", "suppliers_no_lead_time", "suppliers_day",
             "suppliers_days", "suppliers_column:lead_time", "suppliers_new_title", "suppliers_remove_question", "suppliers_keep",
             "suppliers_remove_yes")


def fn_of(page, name: str):
    """The one listener of the page whose function has this name."""
    [found] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    return found


def inside(block) -> list:
    return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]


def by_id(page, elem_id: str):
    [found] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == elem_id]
    return found


def names_in(table: str) -> list[str]:
    """The suppliers of the table drawn, by the name that a press on their row sends."""
    return re.findall(r'<tr class="is-press" data-supplier="([^"]*)"', table)


# --- the table and its search ---

def test_the_search_on_the_page_filters_the_table_and_keeps_the_choice(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    filtered = fn_of(page, "suppliers_filtered")
    search, table = by_id(page, "suppliers-search"), by_id(page, "suppliers-table")
    assert [table, by_id(page, "suppliers-count"), by_id(page, "supplier-form-title"), by_id(page, "suppliers-tools")] == filtered.outputs
    assert filtered.inputs[0] is search and filtered.trigger_mode == "always_last" and filtered.queue is False
    assert (search._id, "input") in filtered.targets
    shown, count, title, tools = filtered.fn("s0", "S07", "nl")
    assert tools == {"__type__": "update", "visible": True}
    assert names_in(shown) == ["S01", "S07"] and '<tr class="is-press" data-supplier="S07" aria-current="true">' in shown
    assert words(count, "nl") == "2 van 3 leveranciers ." and "S07" in title
    assert STRINGS["en"]["suppliers_new_title"] in filtered.fn("", NEW_SUPPLIER, "en")[2]


def test_a_search_pasted_or_taken_away_filters_the_table_as_a_typed_one_does(tmp_path, madeup_out):
    """The page library's input event of a text field comes for a letter typed, not for Backspace, Delete, a cut or a paste, so that a
    search emptied with Backspace would leave the table filtered; its change event comes for each of them. So
    suppliers_search_settled, bound to that change, gives what suppliers_filtered gives for a letter, with the same inputs and
    outputs. It writes nothing into the search."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    settled, typed = fn_of(page, "suppliers_search_settled"), fn_of(page, "suppliers_filtered")
    search = by_id(page, "suppliers-search")
    assert settled.targets == [(search._id, "change")] and (search._id, "change") not in typed.targets
    assert settled.inputs == typed.inputs and settled.outputs == typed.outputs and search not in settled.outputs
    assert (settled.queue, settled.trigger_mode, settled.show_progress) == (False, "always_last", "hidden")
    assert settled.fn("s07", NEW_SUPPLIER, "nl") == typed.fn("s07", NEW_SUPPLIER, "nl") and names_in(settled.fn("s07", None, "nl")[0]) == ["S07"]


def test_the_table_is_drawn_again_whenever_the_choice_or_the_suppliers_change(tmp_path, madeup_out):
    """The hidden table of today carries what every handler of today shows: its change, the dropdown's change, the page's load and
    the section's select draw the visible table again, so that a save, a removal and a change made by hand all show."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    filtered = fn_of(page, "suppliers_filtered")
    [carrier] = [block for block in inside(section(page, "leveranciers")) if isinstance(block, gr.Dataframe)]
    choice = fn_of(page, "supplier_chosen").inputs[0]
    events = {(page.blocks[target].elem_id if target in page.blocks else target, event) for target, event in filtered.targets}
    assert {(None, "change"), ("suppliers-search", "input")} <= events
    assert (carrier._id, "change") in filtered.targets and (choice._id, "change") in filtered.targets
    assert (section(page, "leveranciers")._id, "select") in filtered.targets
    assert any(event == "load" for target, event in filtered.targets)


# --- a row chooses the supplier ---

def test_a_row_click_chooses_the_supplier(tmp_path, madeup_out):
    """A click on a row (or Enter on its button) sends the row's name; the new handler puts it into the page's own dropdown, whose
    change of today (supplier_chosen) fills the form. A name the file does not hold (taken out meanwhile) chooses nothing."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    picked = fn_of(page, "supplier_row_picked")
    choice, note = fn_of(page, "supplier_chosen").inputs[0], by_id(page, "settings-supplier-note")
    table = by_id(page, "suppliers-table")
    assert picked.targets == [(table._id, "click")] and picked.outputs[:2] == [choice, note] and picked.queue is False
    assert "trigger('click'" in table.js_on_load and "data-supplier" in table.js_on_load
    update, cleared = picked.fn(gr.EventData(None, {"supplier": "S07"}), "nl")[:2]
    assert update["value"] == "S07" and ("S07", "S07") in update["choices"] and cleared == ""
    assert update["choices"][0] == (STRINGS["nl"]["settings_supplier_new"], NEW_SUPPLIER)
    for wrong in ({"supplier": "Nobody"}, {"supplier": NEW_SUPPLIER}, {}, None):
        assert picked.fn(gr.EventData(None, wrong), "nl")[0] == {"__type__": "update"}
    assert handler_name_bound_to(page, choice, "change") >= {"supplier_chosen"}


def handler_name_bound_to(page, block, event: str) -> set[str]:
    return {getattr(f.fn, "__name__", "") for f in page.fns.values() if (block._id, event) in f.targets}


def test_the_dropdown_and_the_table_of_today_stay_and_are_hidden_by_a_class(tmp_path, madeup_out):
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    blocks = inside(section(page, "leveranciers"))
    [dropdown, language] = [block for block in blocks if isinstance(block, gr.Dropdown)]     # the second is a field of the form
    assert language.elem_id == "supplier-message-language"
    [carrier] = [block for block in blocks if isinstance(block, gr.Dataframe)]
    assert "ia-hidden-carrier" in dropdown.elem_classes and "ia-hidden-carrier" in carrier.elem_classes
    assert dropdown.elem_id is None and carrier.elem_id is None          # their names in the wiring stay as they were
    assert re.search(r"\.ia-hidden-carrier[^{}]*\{ display: none;", look.PAGE_CSS)


# --- add, and the question before a removal ---

def test_add_empties_the_form(tmp_path, madeup_out):
    """"Leverancier toevoegen" puts the dropdown on its first choice and empties the form with the name open, also when the dropdown
    is on that choice already and the buyer has typed into the form; it writes nothing."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    added = fn_of(page, "supplier_added")
    choice = fn_of(page, "supplier_chosen").inputs[0]
    assert added.targets == [(by_id(page, "suppliers-add")._id, "click")]
    assert added.outputs == [choice, *fn_of(page, "supplier_chosen").outputs, by_id(page, "settings-supplier-note"),
                             by_id(page, "supplier-remove-confirm"), by_id(page, "supplier-remove-ask")]
    before = held(path)
    dropdown, name, email, lead_time, review, off, incoterm, price, message_language, filled, note, confirm, opener = added.fn("nl")
    assert message_language["value"] == "" if isinstance(message_language, dict) else message_language == ""
    assert dropdown["value"] == NEW_SUPPLIER and dropdown["choices"][0] == (STRINGS["nl"]["settings_supplier_new"], NEW_SUPPLIER)
    assert (name["value"], name["interactive"], email, lead_time, review, off, incoterm, price) == ("", True, "", "", False, False, False, False)
    assert filled == {"name": NEW_SUPPLIER, "email": "", "lead_time": "", "review": False, "off": False, "incoterm": False,
                      "price": False, "language": ""} and note == ""
    assert confirm == {"__type__": "update", "visible": False} and opener == {"__type__": "update", "visible": False}   # a new one: nothing to remove
    assert held(path) == before
    focus = [f for f in page.fns.values() if f.targets == [(None, "then")] and f.fn is None and f.js and "supplier-form" in f.js]
    assert focus                                                              # the name field gets the focus after it


def test_remove_asks_first_and_only_yes_removes(tmp_path, madeup_out):
    """"Verwijderen" at the foot of the form asks in place and removes nothing; the removal of today (remove_supplier, unchanged) is
    bound to the button of the question only, which names the action; without a supplier chosen the press says so, as today."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    asked = fn_of(page, "supplier_remove_asked")
    opener, confirm = by_id(page, "supplier-remove-ask"), by_id(page, "supplier-remove-confirm")
    [remove] = [page.blocks[target] for target, event in fn_of(page, "remove_supplier").targets]
    assert asked.targets == [(opener._id, "click")] and handler_name_bound_to(page, opener, "click") == {"supplier_remove_asked"}
    assert isinstance(confirm, gr.Row) and confirm.visible is False and remove in inside(confirm)
    assert remove.value == nl["suppliers_remove_yes"] == "Verwijderen" and remove.variant == "stop" and opener.variant != "primary"
    before = held(path)
    row, question, opener_shown, note = asked.fn("S07", "nl")
    assert row == {"__type__": "update", "visible": True} and opener_shown == {"__type__": "update", "visible": False} and note == ""
    assert nl["suppliers_remove_question"].format(name="S07") in question and held(path) == before
    assert "S07 verwijderen?" in question and "ongedaan" in question and 'id="supplier-remove-sentence"' in question
    tricky = asked.fn('<i>"X"</i>', "en")[1]
    assert "<i>" not in tricky and "&lt;i&gt;" in tricky
    row, question, opener_shown, note = asked.fn(NEW_SUPPLIER, "nl")
    assert row["visible"] is False and opener_shown["visible"] is True and note == nl["settings_supplier_choose"]
    assert asked.fn(None, "nl")[3] == nl["settings_supplier_choose"]


def test_keep_closes_the_question_and_removes_nothing(tmp_path, madeup_out):
    """"Laten staan" closes the question; so does another supplier chosen (by a row, a save, a removal or "Leverancier
    toevoegen"), so that the question never names another supplier than the one that would go; and so does the removal itself."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    closed = fn_of(page, "supplier_remove_closed")
    keep, confirm, opener = by_id(page, "supplier-keep"), by_id(page, "supplier-remove-confirm"), by_id(page, "supplier-remove-ask")
    choice = fn_of(page, "supplier_chosen").inputs[0]
    [remove] = [target for target, event in fn_of(page, "remove_supplier").targets]
    assert {(keep._id, "click"), (choice._id, "change"), (remove, "click")} == set(closed.targets)
    assert closed.outputs == [confirm, opener] and closed.inputs == [choice] and keep.value == STRINGS["nl"]["suppliers_keep"]
    before = held(path)
    assert closed.fn("S07") == ({"__type__": "update", "visible": False}, {"__type__": "update", "visible": True}) and held(path) == before
    for nobody in (NEW_SUPPLIER, None, ""):                                   # no supplier chosen: nothing to remove, no press
        assert closed.fn(nobody) == ({"__type__": "update", "visible": False}, {"__type__": "update", "visible": False})


def test_the_question_stays_open_through_the_timer(tmp_path, madeup_out):
    """The page's timer reads the rail again and nothing of this section: no handler on its tick changes the question, the choice,
    the form or the search."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    [ticker] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    mine = {by_id(page, elem_id)._id for elem_id in ("supplier-remove-confirm", "supplier-remove-question", "supplier-remove-ask",
                                                     "suppliers-search", "suppliers-table")}
    mine |= {block._id for block in fn_of(page, "supplier_chosen").inputs[:1] + fn_of(page, "supplier_chosen").outputs}
    on_tick = [f for f in page.fns.values() if (ticker._id, "tick") in f.targets]
    assert on_tick and not [f for f in on_tick if {block._id for block in f.outputs} & mine]


# --- the words, and the switch of the language ---

def test_the_new_words_exist_in_both_languages():
    for key in NEW_WORDS:
        assert STRINGS["nl"][key] and STRINGS["en"][key], key
        for language in ("nl", "en"):
            assert "\u2014" not in STRINGS[language][key] and "\u2013" not in STRINGS[language][key], key
    assert STRINGS["nl"]["suppliers_remove_question"].format(name="S02").startswith("S02 verwijderen?")
    assert "ongedaan" in STRINGS["nl"]["suppliers_remove_question"] and "undone" in STRINGS["en"]["suppliers_remove_question"]
    assert STRINGS["nl"]["suppliers_keep"] == "Laten staan" and STRINGS["nl"]["suppliers_new_title"] == "Nieuwe leverancier"


def test_the_switch_of_the_language_relabels_the_new_words_and_keeps_the_search_the_choice_and_the_question(tmp_path, madeup_out):
    """One listener of the section on the language switch, outside the queue: the search's label and hint, "Leverancier toevoegen",
    "Verwijderen" and "Laten staan" in the new language, and the question, the table, the count and the form's title for the supplier
    chosen and the search typed, which hold both languages. It sends no value to the search and no visibility to the question, so that
    what is typed and an open question stay."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    relabelled = fn_of(page, "suppliers_relabelled")
    language = fn_of(page, "supplier_chosen").inputs[1]
    assert relabelled.targets == [(language._id, "change")] and relabelled.queue is False
    ids = [block.elem_id for block in relabelled.outputs]
    assert ids == ["suppliers-search", "suppliers-add", "supplier-remove-ask", "supplier-remove-question", "supplier-keep", "suppliers-table",
                   "suppliers-count", "supplier-form-title"]
    en = STRINGS["en"]
    search, add, opener, question, keep, table, count, title = relabelled.fn("en", "s0", "S07")
    assert search == {"__type__": "update", "label": en["suppliers_search"], "placeholder": en["suppliers_search_placeholder"]}
    assert add == {"__type__": "update", "value": en["settings_supplier_new"]} and opener == {"__type__": "update", "value": en["settings_supplier_remove"]}
    assert keep == {"__type__": "update", "value": en["suppliers_keep"]} and en["suppliers_remove_question"].format(name="S07") in question
    assert en["suppliers_column:lead_time"] in table and names_in(table) == ["S01", "S07"]
    assert (table, question, count, title) == tuple(relabelled.fn("nl", "s0", "S07")[at] for at in (5, 3, 6, 7))
    assert words(count, "en") == "2 of 3 suppliers ." and "S07" in title
    assert relabelled.fn("nl", "", NEW_SUPPLIER)[3] == ""                    # no supplier chosen: no question to word


NEW_HANDLERS = {"suppliers_filtered", "suppliers_search_settled", "supplier_row_picked", "supplier_added", "supplier_remove_asked",
                "supplier_remove_closed", "suppliers_relabelled", "supplier_remove_worded", "supplier_answered", "supplier_refusals_kept",
                "supplier_refusals_gone", "supplier_form_emptied"}


def test_on_a_public_link_and_without_a_file_the_new_handlers_are_not_there_either(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, share=True, **BUYER)
    assert not {getattr(f.fn, "__name__", "") for f in page.fns.values()} & NEW_HANDLERS
    assert not {getattr(f.fn, "__name__", "") for f in build_app(deps(tmp_path / "nofile", madeup_out)).fns.values()} & NEW_HANDLERS
    path, page, made = tab(tmp_path / "file", madeup_out, **BUYER)
    assert NEW_HANDLERS <= {getattr(f.fn, "__name__", "") for f in page.fns.values()}


# --- the arrangement of the section ---

def test_the_table_stands_beside_one_column_of_the_form(tmp_path, madeup_out):
    """The head holds the title with the help of the section behind its "?", the count of the suppliers under it, and the search and
    "Leverancier toevoegen" at its right; below it the table at the left, and the form of one supplier at the right as one column: its
    title in a row with "Sluiten", the name, the address, the lead time in a row with its unit, the four exceptions under a heading of
    their own, and the two buttons, or the question in their place."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    suppliers = section(page, "leveranciers")
    head, body = by_id(page, "suppliers-head"), by_id(page, "suppliers-body")
    assert isinstance(head, gr.Row) and isinstance(body, gr.Row) and head.parent is suppliers and body.parent is suppliers
    assert by_id(page, "suppliers-add") in inside(head) and by_id(page, "suppliers-add").value == nl["settings_supplier_new"]
    listing, form = by_id(page, "suppliers-list"), by_id(page, "supplier-form")
    assert [child for child in body.children] == [listing, form] and isinstance(form, gr.Column)
    for elem_id in ("suppliers-search", "suppliers-count"):
        assert by_id(page, elem_id) in inside(head)
    assert by_id(page, "suppliers-table") in inside(listing)
    labels = [getattr(block, "label", None) for block in inside(form) if isinstance(block, (gr.Textbox, gr.Checkbox))]
    assert labels == [nl["settings_supplier_name"], nl["settings_supplier_email"], nl["suppliers_column:lead_time"],
                      nl["settings_supplier_review"], nl["settings_supplier_messages_off"], nl["settings_supplier_incoterm"],
                      nl["settings_supplier_price"]]
    assert [block.elem_id for block in inside(form) if isinstance(block, gr.Row)] == ["supplier-form-head", "supplier-lead", "supplier-form-end",
                                                                                      "supplier-remove-confirm"]
    assert inside(form)[1] is by_id(page, "supplier-form-head") and inside(form)[2] is by_id(page, "supplier-form-title")
    search = by_id(page, "suppliers-search")
    assert (search.label, search.placeholder, search.show_label) == (nl["suppliers_search"], nl["suppliers_search_placeholder"], False)


# --- the colours ---

@pytest.mark.parametrize("look_id", ["standaard", "grootboek", "glas", "glas-donker"])
def test_the_marks_of_the_table_hold_their_contrast_in_every_look(look_id):
    """Beside the pairs every look is checked for, the table puts the muted words of what is missing on the chosen row's tint, and the form
    puts the words of the question on the tint of the problem tone (text, 4.5:1); "Uw regels" puts the days that count for nothing on
    the quiet ground."""
    from aid.review.looks import look_tokens
    from aid.tests.test_settings_tab import contrast
    tokens = look_tokens(look_id)
    assert contrast(tokens["--ia-muted"], tokens["--ia-surface-2"]) >= 4.5
    assert contrast(tokens["--ia-muted"], tokens["--ia-accent-tint"]) >= 4.5
    assert contrast(tokens["--ia-ink"], tokens["--ia-problem-tint"]) >= 4.5


def test_the_focus_follows_the_question(tmp_path, madeup_out):
    """The press that asks hides itself while the question stands in its place, so the focus goes to "Laten staan", the safe answer;
    "Laten staan" gives it back to the press that asks. Both run in the browser only."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    asked = fn_of(page, "supplier_remove_asked")
    after = [f for f in page.fns.values() if f.fn is None and f.targets == [(None, "then")] and f.js and "#supplier-keep" in f.js]
    assert len(after) == 1 and after[0].trigger_after == asked._id
    keep = by_id(page, "supplier-keep")
    back = [f for f in page.fns.values() if f.fn is None and f.targets == [(keep._id, "click")]]
    assert len(back) == 1 and "#supplier-remove-ask" in back[0].js and back[0].outputs == [] and back[0].inputs == []


# --- the repairs after the second reading of Task 4 ---

def test_the_lines_of_today_point_to_where_the_controls_now_stand():
    """Two lines of today named a place that the redesign moved: the empty line said "Leverancier toevoegen" stands below it (it now
    stands at the top right, above it), and the refusal of a name already listed sent the buyer to the dropdown "Leverancier", which
    is now hidden; the supplier is chosen in the table."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert nl["settings_suppliers_empty"] == ("Nog geen leveranciers ingesteld. Kies rechtsboven \"Leverancier toevoegen\" en vul het "
                                              "e-mailadres of de levertijd in.")
    assert en["settings_suppliers_empty"] == "No suppliers set yet. Choose \"Add a supplier\" at the top right and enter the e-mail address or lead time."
    assert nl["settings_supplier_listed"] == ("Niet opgeslagen: er staat al een leverancier met deze naam in de lijst. Kies die leverancier "
                                              "in de tabel om hem te wijzigen.")
    assert en["settings_supplier_listed"] == "Not saved: a supplier with this name is already listed. Choose that supplier in the table to change it."
    for line in (nl["settings_suppliers_empty"], en["settings_suppliers_empty"]):
        assert "hieronder" not in line and "below" not in line


def test_the_question_says_what_goes_in_words_that_stay_true():
    """The question names the supplier and says that everything set for it goes and that this cannot be undone, without counting
    the settings, so that it stays true when more rules per supplier are added (P26)."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert nl["suppliers_remove_question"].format(name="S02") == ("S02 verwijderen? Alles wat voor deze leverancier is ingesteld, vervalt. "
                                                                 "Dit kan niet ongedaan worden gemaakt.")
    assert en["suppliers_remove_question"].format(name="S02") == ("Remove S02? Everything set for this supplier is removed. "
                                                                 "This cannot be undone.")
    assert (nl["suppliers_remove_yes"], en["suppliers_remove_yes"]) == ("Verwijderen", "Remove")


def test_the_button_of_the_question_says_verwijderen_also_after_a_switch_of_the_language(tmp_path, madeup_out):
    """The button that removes says "Verwijderen", as the plan asks. buyer_relabel of today gives it the word of the press that asks at
    every switch of the language; a handler bound after it (.then, so always after it) gives it its own word again."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    worded = fn_of(page, "supplier_remove_worded")
    relabel = fn_of(page, "buyer_relabel")
    [remove] = [page.blocks[target] for target, event in fn_of(page, "remove_supplier").targets]
    assert remove in relabel.outputs                                          # today's relabel still writes it, unchanged
    assert worded.targets == [(None, "then")] and worded.trigger_after == relabel._id and worded.outputs == [remove]
    assert worded.queue is False and worded.inputs == [fn_of(page, "supplier_chosen").inputs[1]]
    assert worded.fn("en") == {"__type__": "update", "value": "Remove"} and worded.fn("nl") == {"__type__": "update", "value": "Verwijderen"}


def test_the_press_that_asks_shows_only_while_a_supplier_is_chosen_and_the_search_only_with_suppliers(tmp_path, madeup_out):
    """With no supplier chosen (a new one, or no suppliers at all) there is nothing to remove, so the press that asks is not shown;
    with no suppliers there is nothing to search, so the search and its count are not shown and the line of today says so."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    assert by_id(page, "supplier-remove-ask").visible is False               # the page opens on a new supplier
    filtered = fn_of(page, "suppliers_filtered")
    assert filtered.fn("", NEW_SUPPLIER, "nl")[3] == {"__type__": "update", "visible": True}
    path, page, made = tab(tmp_path / "none", madeup_out, **(BUYER | {"supplier_lead_times": {}, "supplier_emails": {},
                                                                       "review_suppliers": [], "messages_off_suppliers": []}))
    table, count, title, tools = fn_of(page, "suppliers_filtered").fn("", NEW_SUPPLIER, "nl")
    assert (table, count, tools) == ("", "", {"__type__": "update", "visible": False})


def test_the_focus_after_a_removal_goes_to_the_search(tmp_path, madeup_out):
    """The removal hides the question and so the button that held the focus: after it, a script in the browser puts the focus in the
    search, or on "Leverancier toevoegen" when the search is not shown (no suppliers left)."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    removal = fn_of(page, "remove_supplier")
    after = [f for f in page.fns.values() if f.fn is None and f.targets == [(None, "then")] and f.trigger_after == removal._id]
    assert len(after) == 1 and after[0].inputs == [] and after[0].outputs == []
    assert "#suppliers-search" in after[0].js and "#suppliers-add" in after[0].js and ".focus()" in after[0].js
    # the search goes a moment later when the last supplier is gone, and a focus on it with it: the script looks again, and gives the
    # focus only while nothing in view has it
    assert "setTimeout(go, 300)" in after[0].js and "tries++ <" in after[0].js
    assert "at === document.body || at.offsetParent === null" in after[0].js


def test_the_name_of_a_supplier_stays_readable_in_a_narrow_window():
    """At a zoom of 200 percent the four columns of the marks, the address and the lead time left 29 px for the name in the glass look, and
    beside the open form 24 px at 1100 px: a name broke at each letter. The columns are narrower from 1280 px down, the lead time goes at
    900 px and the address at 760 px, and beside an open form the marks go at 1200 px, which the form shows; the name keeps 75 px or more."""
    css, narrower = view_rules.CSS, "(max-width: 1279.98px)"
    mail = float(rule(css, ".ia-suppliers th:nth-child(2)")["width"].rstrip("%"))
    lead, mark = (int(rule(css, selector, narrower)["width"].removesuffix("px")) for selector in (".ia-suppliers th:nth-child(3)", ".ia-suppliers .ia-mark"))
    for column, narrow in ((3, "(max-width: 899.98px)"), (2, "(max-width: 760px)")):
        for cell in ("th", "td"):
            assert rule(css, f".ia-suppliers {cell}:nth-child({column})", narrow) == {"display": "none"}

    def left(table: float, *, address: bool = True, days: bool = True, marks: int = 4) -> float:
        """What a table of that many pixels leaves for the name beside its other columns."""
        return table * (1 - mail / 100 * address) - lead * days - mark * marks

    # the narrowest table of each step, in the glass look, whose frame takes most: at 1100, 900, 761 and 683 px
    assert left(690) >= 90 and left(740) >= 90 and left(600, days=False) >= 90 and left(523, address=False, days=False) >= 200
    assert rule(css, "#suppliers-body:has(#supplier-form) .ia-suppliers .ia-mark", "(max-width: 1199.98px)") == {"display": "none"}
    # from 1200 px on the marks stay beside the form: a table of 440 px there leaves the name more than 120
    assert left(440, address=False, days=False) >= 120
    # the column of the language, while a supplier has one: with the address from 1200 px on, beside the form from 1280 px on
    assert left(788, marks=5) >= 90 and rule(css, ".ia-suppliers .ia-mark-word", "(max-width: 1199.98px)") == {"display": "none"}
    assert rule(css, "#suppliers-body:has(#supplier-form) .ia-suppliers .ia-mark-word", narrower) == {"display": "none"}
    lead, mark = (int(rule(css, selector, *window)["width"].removesuffix("px")) for selector, window in (
        (".ia-suppliers th:nth-child(3)", ()), (".ia-suppliers:has(.ia-mark-word) .ia-mark", ("(min-width: 1280px)",))))
    assert left(868, marks=5) >= 100 and left(520, address=False, days=False, marks=5) >= 100


def test_the_line_under_the_title_goes_only_when_it_says_nothing():
    """The page library splits a selector list inside brackets in the copy it makes of each rule, and the half that came of it hid the
    sentence after the removal of the last supplier. So the rule has no comma: it asks for the count and for the sentence apart."""
    assert rule(view_rules.CSS, "#suppliers-line:not(:has(#suppliers-count span)):not(:has(#suppliers-removed span))") == {"display": "none"}
    assert not re.findall(r"#suppliers-line:not\(:has\([^{]*,[^{]*\{", view_rules.CSS)


def test_after_a_removal_the_form_closes_and_the_line_under_the_title_says_it(tmp_path, madeup_out):
    """The form stayed open as an empty "Nieuwe leverancier" with "Opgeslagen" under it. It closes now, and the line under the title says
    who is removed before the count of those that are left, in a live region (the old count stood beside it for a moment, and was read out
    too); the next press in the section takes the sentence away in the browser. An answer that says something else, such as a refusal,
    stays where it stands."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    removal, told = fn_of(page, "remove_supplier"), fn_of(page, "supplier_removed_said")
    line = by_id(page, "suppliers-removed")
    assert told.trigger_after == removal._id
    assert told.outputs == [by_id(page, "supplier-form"), by_id(page, "settings-supplier-note"), line, by_id(page, "suppliers-count")]
    assert "aria-live" in line.js_on_load and line.parent is by_id(page, "suppliers-count").parent and told.queue is False
    for language, said in (("nl", "S07 is verwijderd."), ("en", "S01 is removed.")):
        name = said.split()[0]
        answer = removal.fn(name, language)[0]
        assert answer == said and name not in held(path)["supplier_emails"]
        shown, note, html, count = told.fn(answer, "")
        assert shown == {"__type__": "update", "visible": False} and note == "" and words(html, language) == said
        assert count == suppliers_count_html(supplier_rows(load_settings(path)), "") != ""
    for other in (STRINGS["nl"]["settings_buyer_unchanged"], STRINGS["nl"]["settings_supplier_choose"], "", None):
        assert told.fn(other, "") == ({"__type__": "update"}, {"__type__": "update"}, "", {"__type__": "update"})
    [cleared] = [f for f in page.fns.values() if f.outputs == [line] and f.fn is None]
    assert {(by_id(page, "suppliers-table")._id, "click"), (by_id(page, "suppliers-add")._id, "click"),
            (section(page, "leveranciers")._id, "select")} < set(cleared.targets) and cleared.js == "() => ''"


TYPED = ("supplier_name", "supplier_email", "supplier_lead_time")            # the fields of the form that a save can refuse


def marked(updates) -> dict[str, list[str]]:
    """The classes that a handler gives the three typed fields of the form, by the field."""
    return {field: update["elem_classes"] for field, update in zip(TYPED, updates)}


def test_a_refused_value_of_a_supplier_is_marked_at_its_field_and_the_answer_has_its_tone(tmp_path, madeup_out):
    """After a press of "Leverancier opslaan" the save of today still refuses and names each refused field with its problem in the
    answer; then supplier_answered marks these fields, with the kind of the problem, as rules_checked does in "Uw regels", so that the
    style rules give them a red edge and say why under them, and gives the answer the tone of what it says. It reads the answer in the
    language it was given in, writes no text and sends no value to a field."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    save, removal = fn_of(page, "save_supplier"), fn_of(page, "remove_supplier")
    after = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "supplier_answered"]
    fields = save.inputs[1:4]
    note = by_id(page, "settings-supplier-note")
    assert [f.trigger_after for f in after] == [save._id, removal._id]
    for f in after:
        assert f.inputs == [note, *fields] and f.outputs[:4] == [note, *fields] and type(f.outputs[4]).__name__ == "State" and len(f.outputs) == 5
        assert (f.queue, f.show_progress) == (False, "hidden")
    answered = after[0].fn
    kinds = {"supplier_name": "supplier_name", "supplier_email": "address", "supplier_lead_time": "days"}
    plain = {"supplier_name": ["ia-supplier-name"], "supplier_email": [], "supplier_lead_time": []}
    before = held(path)
    for language in STRINGS:
        for wrong in (["supplier_email"], ["supplier_lead_time"], ["supplier_name", "supplier_email", "supplier_lead_time"]):
            given = ["" if "supplier_name" in wrong else "New BV", "no address" if "supplier_email" in wrong else "new@example.org",
                     "400" if "supplier_lead_time" in wrong else "5"]
            answer = save.fn(NEW_SUPPLIER, *given, False, False, False, False, None, language)[0]
            line, *marks, refused = answered(answer, *given)
            assert line == {"__type__": "update", "elem_classes": ["answer", "ia-answer", "tone-problem"]}
            assert marked(marks) == plain | {field: [*plain[field], "ia-refused", f"ia-problem-{kinds[field]}"] for field in wrong}, (language, wrong)
            assert all(set(mark) == {"__type__", "elem_classes"} for mark in marks)
            assert refused == {field: [given[TYPED.index(field)], kinds[field]] for field in wrong}
    assert held(path) == before
    saved = save.fn("S07", "S07", "orders@s07.example.org", "12", False, False, False, False, {"name": "S07", "email": "sales@s07.example.com",
                    "lead_time": "10", "review": False, "off": False, "incoterm": False, "price": False}, "nl")[0]
    for answer, tone in ((saved, "tone-done"), (STRINGS["en"]["settings_buyer_unchanged"], "tone-info"), (STRINGS["nl"]["settings_supplier_empty"], "tone-problem")):
        line, *marks, refused = answered(answer, "S07", "orders@s07.example.org", "12")
        assert line["elem_classes"] == ["answer", "ia-answer", tone] and marked(marks) == plain and refused == {}
    assert saved == STRINGS["nl"]["settings_buyer_saved"] and answered("", "", "", "")[0]["elem_classes"] == ["answer"]


def test_a_new_supplier_with_the_name_of_another_is_marked_at_its_name(tmp_path, madeup_out):
    """A new supplier whose name is in the list already is refused with one sentence under the buttons, which says what to do. Its name
    gets the red edge of a refused value (design section 13), without words of its own under it, until it holds another name."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    save, kept = fn_of(page, "save_supplier"), fn_of(page, "supplier_refusals_kept")
    answered = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "supplier_answered")
    edge = {"supplier_name": ["ia-supplier-name", "ia-refused"], "supplier_email": [], "supplier_lead_time": []}
    before = held(path)
    for language, strings in STRINGS.items():
        answer = save.fn(NEW_SUPPLIER, " S07 ", "new@example.org", "5", False, False, False, False, None, language)[0]
        assert answer == strings["settings_supplier_listed"]
        line, *marks, refused = answered(answer, " S07 ", "new@example.org", "5")
        assert line["elem_classes"] == ["answer", "ia-answer", "tone-problem"] and marked(marks) == edge, language
        *marks, still = kept.fn(refused, "S07", "new@example.org", "50")
        assert marked(marks) == edge and still == refused
        *marks, still = kept.fn(refused, "S07 BV", "new@example.org", "5")
        assert marked(marks) == edge | {"supplier_name": ["ia-supplier-name"]} and still == {}
    assert held(path) == before


def test_the_form_closes_when_the_tab_is_opened_again(tmp_path, madeup_out):
    """Each time the tab is opened, the fill of today puts the file's values in every field and leaves the supplier form empty, for a new
    supplier (buyer_opened). The form then closes: an empty "Nieuwe leverancier" that nobody asked for would stand there, and in a
    window narrower than 1100 pixels in the place of the table, so that the buyer would come back to a page without his suppliers."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    [emptied] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "supplier_form_emptied"]
    [opened] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "buyer_opened"]
    assert emptied.trigger_after == opened._id and emptied.queue is False
    assert emptied.inputs == [] and [block.elem_id for block in emptied.outputs] == ["supplier-form"]
    assert emptied.fn() == {"__type__": "update", "visible": False}


def test_the_mark_of_a_refused_value_goes_with_the_value(tmp_path, madeup_out):
    """A refused field keeps its mark while it holds the text that was refused, as in "Uw regels"; another text in it, typed, pasted or
    of another supplier, takes the mark away and leaves those of the other fields. "Leverancier toevoegen" starts afresh: it takes them
    all away, also where the empty name was refused and the name stays empty."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    save, kept, gone = fn_of(page, "save_supplier"), fn_of(page, "supplier_refusals_kept"), fn_of(page, "supplier_refusals_gone")
    fields = save.inputs[1:4]
    [state] = {f.outputs[4] for f in page.fns.values() if getattr(f.fn, "__name__", "") == "supplier_answered"}
    assert sorted(kept.targets) == sorted((field._id, "change") for field in fields) and kept.inputs == [state, *fields]
    assert kept.outputs == [*fields, state] == gone.outputs and gone.inputs == [] and gone.trigger_after == fn_of(page, "supplier_added")._id
    assert (kept.queue, kept.trigger_mode, kept.show_progress) == (False, "always_last", "hidden") and gone.queue is False
    refused = {"supplier_email": ["no address", "address"], "supplier_lead_time": ["400", "days"]}
    *marks, still = kept.fn(refused, "New BV", " no address ", "40")
    assert marked(marks) == {"supplier_name": ["ia-supplier-name"], "supplier_email": ["ia-refused", "ia-problem-address"], "supplier_lead_time": []}
    assert still == {"supplier_email": ["no address", "address"]}
    for nothing in ({}, None):                                        # nothing was refused: a letter typed changes nothing on the page
        assert list(kept.fn(nothing, "S", "", "")) == [{"__type__": "update"}] * 4
    *marks, still = gone.fn()
    assert marked(marks) == {"supplier_name": ["ia-supplier-name"], "supplier_email": [], "supplier_lead_time": []} and still == {}


def test_the_answer_of_a_save_comes_into_view(tmp_path, madeup_out):
    """The answer of a save stands under the buttons of the form, which in a low window is below the edge: after the save a script in the
    browser brings the answer into view, and moves nothing where it is in view already. It brings the row of the supplier into view too: a
    new one has its place in the order of the names, which can be far down, and the table drawn anew stands at its top."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    saved = fn_of(page, "save_supplier")
    [answered] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "supplier_answered" and f.trigger_after == saved._id]
    after = [f for f in page.fns.values() if f.fn is None and f.targets == [(None, "then")] and f.trigger_after == answered._id]
    assert len(after) == 1 and after[0].inputs == [] and after[0].outputs == []          # after the reasons, which make the form higher
    assert "#settings-supplier-note p" in after[0].js and "scrollIntoView({ block: 'nearest' })" in after[0].js
    assert """'#suppliers-table tr[aria-current="true"]'""" in after[0].js and "row !== last" in after[0].js


def test_where_the_form_takes_the_place_of_the_table_a_row_brings_it_into_view(tmp_path, madeup_out):
    """In a narrow or zoomed window the form takes the place of the table, and with the table goes the row that held the focus. After
    the row's supplier is chosen, a script in the browser then scrolls the form into view and gives the focus to its first field that
    can be changed, once the form holds the supplier, whose name is fixed; beside the table it does nothing."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    picked = fn_of(page, "supplier_row_picked")
    after = [f for f in page.fns.values() if f.fn is None and f.targets == [(None, "then")] and f.trigger_after == picked._id]
    assert len(after) == 1 and after[0].outputs == []
    script = after[0].js
    assert "#supplier-form" in script and "scrollIntoView" in script and "textarea:not([disabled])" in script
    assert "list = document.querySelector('#suppliers-list')" in script and "list.offsetParent !== null" in script     # the table is shown: nothing


def test_the_question_and_the_count_are_told_to_a_screen_reader(tmp_path, madeup_out):
    """When the question opens, the focus goes to "Laten staan", which is described by the question's sentence, and the row of the
    question is a group named by it, so that a screen reader reads the sentence; the count beside the search is a polite live region,
    so that "3 van 22 leveranciers" is heard while the buyer types."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    asked = fn_of(page, "supplier_remove_asked")
    [focus] = [f for f in page.fns.values() if f.fn is None and f.targets == [(None, "then")] and f.trigger_after == asked._id]
    for part in ("aria-describedby", "supplier-remove-sentence", "role", "group", "aria-labelledby", "#supplier-keep"):
        assert part in focus.js, part
    assert 'id="supplier-remove-sentence"' in asked.fn("S07", "nl")[1]
    count = by_id(page, "suppliers-count")
    assert count.js_on_load and "aria-live" in count.js_on_load and "polite" in count.js_on_load
