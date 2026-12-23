"""Tests of the section "Leveranciers" of the settings redesign (plan of 3 December 2026, Task 4): the table of the suppliers as a
small piece of HTML (suppliers_table_html of aid/review/page.py) whose row chooses the supplier in the page's own dropdown, kept and
hidden; the search above it; "Leverancier toevoegen" at the top; the question in place before a supplier is removed; the words of
the section in both languages; and its style rules (SUPPLIERS_CSS of aid/review/look.py). The handlers of today (supplier_chosen,
save_supplier, remove_supplier, buyer_opened, buyer_relabel, suppliers_table_shown) keep their triggers, inputs and outputs: the
table of today stays in the page as the hidden carrier of what they show, and the new parts are new handlers."""
import html
import re

import pytest

from aid.review import look
from aid.review.i18n import STRINGS
from aid.review.page import NEW_SUPPLIER, build_app, import_gradio, suppliers_count_line, suppliers_table_html
from aid.tests.conftest import deps
from aid.tests.test_settings_tab import BUYER, held, section, tab

ROWS = [["S30 Voorbeeld", "", "", True, False], ["S01", "s01@example.com", 10, False, False], ["S03", "", 14, False, True],
        ["S07", "verkoop.s07@example.org", 1, True, False]]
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


def body_rows(table: str) -> list[str]:
    return re.findall(r"<tr data-supplier=.*?</tr>", table, re.S)


# --- the table, as HTML ---

def test_the_table_marks_yes_and_a_missing_address():
    """A tick is the word for yes with a check icon, never a colour alone; a supplier without an address shows a muted "geen
    e-mailadres" with an icon, one without a lead time a muted "geen levertijd"; a lead time carries its unit, one day as "dag"."""
    nl = STRINGS["nl"]
    table = suppliers_table_html(ROWS, None, "", nl)
    rows = body_rows(table)
    assert len(rows) == 4 and table.count("<button") == 4 and table.count('data-supplier="') == 8      # the row and its one button
    s30, s01, s03, s07 = rows
    assert nl["suppliers_no_email"] in s30 and nl["suppliers_no_lead_time"] in s30 and "ia-icon-info" in s30
    assert s30.count(f">{nl['settings_tick']}<") == 1 and s30.count("ia-icon-check") == 1          # always to the buyer: yes, once
    assert "s01@<wbr>example.<wbr>com" in s01 and nl["suppliers_no_email"] not in s01 and f"10 <span class=\"ia-unit\">{nl['suppliers_days']}</span>" in s01
    assert "ia-icon-check" not in s01 and nl["settings_tick"] not in re.sub(r"<[^>]+>", " ", s01).split()
    assert "ia-icon-check" in s03 and f"14 <span class=\"ia-unit\">{nl['suppliers_days']}</span>" in s03
    assert f"1 <span class=\"ia-unit\">{nl['suppliers_day']}</span>" in s07
    for key in ("name", "email", "review", "messages_off"):
        assert html.escape(nl[f"settings_supplier_column:{key}"]) in table
    assert nl["suppliers_column:lead_time"] in table and 'scope="col"' in table
    en = suppliers_table_html(ROWS, None, "", STRINGS["en"])
    assert STRINGS["en"]["suppliers_no_email"] in en and f">{STRINGS['en']['settings_tick']}<" in en and nl["suppliers_no_email"] not in en
    assert suppliers_table_html([], None, "", nl) == ""                       # no suppliers: the empty line of today says so


def test_the_chosen_row_is_marked_for_the_eye_and_for_a_screen_reader():
    table = suppliers_table_html(ROWS, "S03", "", STRINGS["nl"])
    chosen = [row for row in body_rows(table) if 'aria-current="true"' in row]
    assert len(chosen) == 1 and 'data-supplier="S03"' in chosen[0] and "is-chosen" in chosen[0] and "ia-icon-chevron" in chosen[0]
    assert table.count('aria-current="true"') == 1
    assert 'aria-current="true"' not in suppliers_table_html(ROWS, NEW_SUPPLIER, "", STRINGS["nl"])


def test_the_table_escapes_names_and_addresses():
    """A name of up to 80 characters may hold any sign: it comes out as text, in the cell and in the attribute that the click sends."""
    rows = [['<b>"A&B"</b>', "x<y@example.com", "", False, False]]
    table = suppliers_table_html(rows, '<b>"A&B"</b>', "<b", STRINGS["nl"])
    assert "<b>" not in table and "x<y" not in table
    assert 'data-supplier="&lt;b&gt;&quot;A&amp;B&quot;&lt;/b&gt;"' in table and "x&lt;y@<wbr>example.<wbr>com" in table
    none = suppliers_table_html(rows, None, "<script>", STRINGS["nl"])
    assert "<script>" not in none and "&lt;script&gt;" in none


def test_search_filters_on_name_and_address():
    """The search keeps the rows whose name or address holds what is typed, without regard to case; a search that keeps none says so
    in place of the table; the count line says how many of how many are shown."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    names = lambda table: re.findall(r'<tr data-supplier="([^"]*)"', table)     # noqa: E731
    assert names(suppliers_table_html(ROWS, None, "s0", nl)) == ["S01", "S03", "S07"]
    assert names(suppliers_table_html(ROWS, None, "  EXAMPLE.ORG ", nl)) == ["S07"]          # on the address, case folded, trimmed
    assert names(suppliers_table_html(ROWS, None, "voorbeeld", nl)) == ["S30 Voorbeeld"]                 # a word of the name, case folded
    nothing = suppliers_table_html(ROWS, None, "zz", nl)
    assert names(nothing) == [] and html.escape(nl["suppliers_none_found"].format(query="zz")) in nothing
    assert suppliers_count_line(ROWS, "", nl) == "4 leveranciers · 2 zonder e-mailadres"
    assert suppliers_count_line(ROWS, "", en) == "4 suppliers · 2 without an e-mail address"
    assert suppliers_count_line(ROWS[1:2], "", nl) == "1 leverancier"
    assert suppliers_count_line(ROWS, "s0", nl) == "3 van 4 leveranciers"
    assert suppliers_count_line([], "", nl) == ""


def test_the_search_on_the_page_filters_the_table_and_keeps_the_choice(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    filtered = fn_of(page, "suppliers_filtered")
    search, table = by_id(page, "suppliers-search"), by_id(page, "suppliers-table")
    assert [table, by_id(page, "suppliers-count"), by_id(page, "supplier-form-title"), by_id(page, "suppliers-tools")] == filtered.outputs
    assert filtered.inputs[0] is search and filtered.trigger_mode == "always_last" and filtered.queue is False
    assert (search._id, "input") in filtered.targets
    shown, count, title, tools = filtered.fn("s0", "S07", "nl")
    assert tools == {"__type__": "update", "visible": True}
    assert re.findall(r'<tr data-supplier="([^"]*)"', shown) == ["S01", "S07"] and '<tr data-supplier="S07" class="is-chosen">' in shown
    assert '<button type="button" data-supplier="S07" aria-current="true">' in shown
    assert count == "2 van 3 leveranciers" and "S07" in title
    assert STRINGS["en"]["suppliers_new_title"] in filtered.fn("", NEW_SUPPLIER, "en")[2]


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
    assert "#settings-sections .ia-hidden-carrier { display: none; }" in look.SUPPLIERS_CSS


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
    """"Leverancier verwijderen" asks in place, in the form, and removes nothing; the removal of today (remove_supplier, unchanged) is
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
    """One listener of this lane on the language switch, outside the queue: the search's label and hint, "Leverancier toevoegen",
    "Leverancier verwijderen", the question in the new language for the supplier chosen, "Laten staan", the table, the count and the
    form's title. It sends no value to the search and no visibility to the question, so that what is typed and an open question stay."""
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
    assert en["suppliers_column:lead_time"] in table and re.findall(r'<tr data-supplier="([^"]*)"', table) == ["S01", "S07"]
    assert count == "2 of 3 suppliers" and "S07" in title
    assert relabelled.fn("nl", "", NEW_SUPPLIER)[3] == ""                    # no supplier chosen: no question to word


NEW_HANDLERS = {"suppliers_filtered", "supplier_row_picked", "supplier_added", "supplier_remove_asked", "supplier_remove_closed",
                "suppliers_relabelled", "supplier_remove_worded"}


def test_on_a_public_link_and_without_a_file_the_new_handlers_are_not_there_either(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, share=True, **BUYER)
    assert not {getattr(f.fn, "__name__", "") for f in page.fns.values()} & NEW_HANDLERS
    assert not {getattr(f.fn, "__name__", "") for f in build_app(deps(tmp_path / "nofile", madeup_out)).fns.values()} & NEW_HANDLERS
    path, page, made = tab(tmp_path / "file", madeup_out, **BUYER)
    assert NEW_HANDLERS <= {getattr(f.fn, "__name__", "") for f in page.fns.values()}


# --- the arrangement of the section ---

def test_the_table_stands_beside_one_column_of_the_form(tmp_path, madeup_out):
    """The head holds the help line and "Leverancier toevoegen" at its right; below it the search and the table at the left, and the
    form of one supplier at the right as one column, its title first, so that more rules per supplier are more rows of it. Since round 2
    (Task 4, Instellingen compact) the search and the count stand in the head, with the help behind a question mark, and the title
    shares a row (supplier-form-head) with "Sluiten"."""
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
    assert labels == [nl["settings_supplier_name"], nl["settings_supplier_email"], nl["settings_supplier_lead_time"],
                      nl["settings_supplier_review"], nl["settings_supplier_messages_off"], nl["settings_supplier_incoterm"],
                      nl["settings_supplier_price"]]
    assert not [block for block in inside(form) if isinstance(block, gr.Row) and block.elem_id not in ("supplier-remove-confirm", "supplier-form-head")]
    assert inside(form)[1] is by_id(page, "supplier-form-head") and inside(form)[2] is by_id(page, "supplier-form-title")
    search = by_id(page, "suppliers-search")
    assert (search.label, search.placeholder, search.show_label) == (nl["suppliers_search"], nl["suppliers_search_placeholder"], False)


# --- the style rules ---

def test_suppliers_css_is_written_in_style_variables_under_the_bans():
    css = look.SUPPLIERS_CSS
    assert css.strip() and css in look.PAGE_CSS
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", re.sub(r"#[a-z][\w-]*", "", css))
    for banned in ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http", "url(", "rgb(", "rgba(", "@import"):
        assert banned not in css, banned
    for selector in re.findall(r"^([^{}@/\n][^{}\n]*)\{", css, re.M):
        for part in selector.split(","):
            assert re.match(r"\s*(#suppliers-|#supplier-|#settings-sections \.ia-hidden-carrier|\.ia-suppliers)", part), part
    assert "var(--ia-accent-tint)" in css and "var(--ia-problem-tint)" in css and "var(--ia-ring)" in css


@pytest.mark.parametrize("look_id", ["standaard", "grootboek", "glas", "glas-donker"])
def test_the_marks_of_the_table_hold_their_contrast_in_every_look(look_id):
    """Beside the pairs every look is checked for, the table puts the check icon of yes (a mark, 3:1) and the muted words on the
    chosen row's tint, and the words of the question on the tint of the problem tone (text, 4.5:1)."""
    from aid.review.looks import look_tokens
    from aid.tests.test_settings_tab import contrast
    tokens = look_tokens(look_id)
    assert contrast(tokens["--ia-done"], tokens["--ia-accent-tint"]) >= 3
    assert contrast(tokens["--ia-muted"], tokens["--ia-accent-tint"]) >= 4.5
    assert contrast(tokens["--ia-ink"], tokens["--ia-problem-tint"]) >= 4.5


def test_the_focus_follows_the_question(tmp_path, madeup_out):
    """The press that asks hides itself while the question stands in its place, so the focus goes to "Laten staan", the safe answer;
    "Laten staan" gives it back to "Leverancier verwijderen". Both run in the browser only."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    asked = fn_of(page, "supplier_remove_asked")
    after = [f for f in page.fns.values() if f.fn is None and f.targets == [(None, "then")] and f.js and "#supplier-keep" in f.js]
    assert len(after) == 1 and after[0].trigger_after == asked._id
    keep = by_id(page, "supplier-keep")
    back = [f for f in page.fns.values() if f.fn is None and f.targets == [(keep._id, "click")]]
    assert len(back) == 1 and "#supplier-remove-ask" in back[0].js and back[0].outputs == [] and back[0].inputs == []


# --- the repairs after the second reading of Task 4 ---

LONG_NAME = "Voorbeeldleverancier met een heel lange naam voor de toets van de tabel"         # 71 signs; a name may hold 80


def test_a_long_name_and_a_long_address_wrap_inside_the_table():
    """A supplier's name is often a long company name and may hold 80 signs: the table keeps its width (its columns are laid out by
    the head, table-layout: fixed), so that a long name or address wraps inside its own column and never pushes the other columns
    behind a scroll bar. A word is wrapped onto the next line before it is broken (overflow-wrap: break-word, never "anywhere"), and
    an address may also wrap after its "@" and its dots (<wbr>). The three short columns have widths of their own, wide enough for
    their heads on two lines; the name takes a share of the rest and the address the remainder."""
    css = look.SUPPLIERS_CSS
    assert ".ia-suppliers { width: 100%; table-layout: fixed;" in css
    assert ".ia-suppliers th, .ia-suppliers td { overflow-wrap: break-word; }" in css
    assert not re.search(r"\.ia-suppliers-name \{[^}]*nowrap", css)
    assert "anywhere" not in css and "break-all" not in css and "word-break" not in css
    for column, width in (("ia-col-name", "22%"), ("ia-col-lead", "88px"), ("ia-col-review", "64px"), ("ia-col-off", "108px")):
        assert f".ia-suppliers th.{column} {{ width: {width}; }}" in css
    assert ".ia-suppliers-none { display: inline-flex; align-items: flex-start;" in css          # the word wraps beside its icon
    assert ".ia-suppliers-name button { all: unset; max-width: 100%;" in css       # a button sizes to its longest word unless held
    assert "#supplier-remove-question { flex: 1 1 100%; overflow-wrap: break-word;" in css           # the question names it too
    table = suppliers_table_html([[LONG_NAME, "inkoop.afdeling@voorbeeldleverancier.example.org", 14, False, True]], None, "", STRINGS["nl"])
    heads = re.findall(r'<th scope="col" class="([^"]*)"', table)
    assert heads == ["ia-col-name", "ia-col-email", "ia-num ia-col-lead", "ia-col-review", "ia-col-off", "ia-col-language"]
    assert f">{LONG_NAME}</button>" in table                                  # the name itself is not cut
    assert "inkoop.<wbr>afdeling@<wbr>voorbeeldleverancier.<wbr>example.<wbr>org" in table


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
    """The button that removes says "Verwijderen", as the plan asks. buyer_relabel of today gives it "Leverancier verwijderen" at every
    switch of the language; a new handler bound after it (.then, so always after it) gives it its own word again."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    worded = fn_of(page, "supplier_remove_worded")
    relabel = fn_of(page, "buyer_relabel")
    [remove] = [page.blocks[target] for target, event in fn_of(page, "remove_supplier").targets]
    assert remove in relabel.outputs                                          # today's relabel still writes it, unchanged
    assert worded.targets == [(None, "then")] and worded.trigger_after == relabel._id and worded.outputs == [remove]
    assert worded.queue is False and worded.inputs == [fn_of(page, "supplier_chosen").inputs[1]]
    assert worded.fn("en") == {"__type__": "update", "value": "Remove"} and worded.fn("nl") == {"__type__": "update", "value": "Verwijderen"}


def test_the_press_that_asks_shows_only_while_a_supplier_is_chosen_and_the_search_only_with_suppliers(tmp_path, madeup_out):
    """With no supplier chosen (a new one, or no suppliers at all) there is nothing to remove, so "Leverancier verwijderen" is not
    shown; with no suppliers there is nothing to search, so the search and its count are not shown and the line of today says so."""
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


def test_where_the_form_stands_below_the_table_a_row_brings_it_into_view(tmp_path, madeup_out):
    """In a narrow or zoomed window the form stands below the table; a click on a row would then only tint the row. After the row's
    supplier is chosen, a script in the browser scrolls the form into view when it stands below the table and out of sight; beside the
    table it does nothing."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    picked = fn_of(page, "supplier_row_picked")
    after = [f for f in page.fns.values() if f.fn is None and f.targets == [(None, "then")] and f.trigger_after == picked._id]
    assert len(after) == 1 and after[0].outputs == []
    script = after[0].js
    assert "#supplier-form" in script and "#suppliers-list" in script and "scrollIntoView" in script and "bottom" in script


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


# --- P26: the two rules of a supplier ---

def test_the_table_names_the_rules_of_p26_under_the_suppliers_name():
    """A row of seven columns (supplier_rows since P26) shows the supplier's rules in a line under its name, "Niet naar u:" with
    "Incoterm" and "Prijs", each a word with a check icon; a row without them has no such line, and a row of five, as before, neither.
    The rules get no column of their own, so that the address keeps its room at 1366 pixels (the sixth column is the
    language of the messages)."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    rows = [["S08", "", 3, False, False, True, False], ["S09", "", 3, False, False, True, True], ["S10", "", 3, False, False, False, False]]
    table = suppliers_table_html(rows, None, "", nl)
    s08, s09, s10 = body_rows(table)
    assert table.count("<th ") == 6 and "ia-col-rules" not in table
    name_cell = re.search(r'<td class="ia-suppliers-name">.*?</td>', s09, re.S)[0]
    assert f'<span class="ia-suppliers-rules-head">{nl["settings_supplier_column:rules"]}:</span>' in name_cell
    assert nl["suppliers_rule:incoterm"] in name_cell and nl["suppliers_rule:price"] in name_cell and name_cell.count("ia-icon-check") == 2
    assert nl["suppliers_rule:incoterm"] in s08 and nl["suppliers_rule:price"] not in s08 and s08.count("ia-icon-check") == 1
    assert "ia-icon-check" not in s10 and "ia-suppliers-rules" not in s10
    assert (nl["settings_supplier_column:rules"], en["settings_supplier_column:rules"]) == ("Niet naar u", "Not to you")
    assert (nl["suppliers_rule:incoterm"], nl["suppliers_rule:price"], en["suppliers_rule:incoterm"], en["suppliers_rule:price"]) == (
        "Incoterm", "Prijs", "Incoterm", "Price")
    assert len(body_rows(suppliers_table_html(ROWS, None, "", nl))) == 4                          # rows of five as before
    assert (nl["settings_supplier_incoterm"], en["settings_supplier_incoterm"]) == (
        "Leveringsconditie (Incoterm) mag ontbreken: geen vraag", "The Incoterm may be missing: no question")
    assert (nl["settings_supplier_price"], en["settings_supplier_price"]) == (
        "Prijsverschil altijd overnemen (bijvoorbeeld een dienstverlener)", "Always take over a price difference (a service supplier, for example)")


def test_the_rules_line_under_a_name_is_muted_and_wraps_in_its_cell():
    css = look.SUPPLIERS_CSS
    assert ".ia-suppliers-rules { display: flex; flex-wrap: wrap;" in css and "color: var(--ia-muted); }" in css
    assert "ia-col-rules" not in css
