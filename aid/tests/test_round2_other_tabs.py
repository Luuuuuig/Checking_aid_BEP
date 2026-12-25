"""Tests of round 2 of the page redesign (plan of 4 December 2026), Task 5, the other tabs: "In Exact invoeren" as one table whose
ticks reach today's group of tick boxes, kept as a hidden carrier (its layout of today: test_view_enter.py); the drop zones of
"Bestanden" and "Prijslijst", whose words follow the page's language; "Prijslijst" with "Instellen" beside the notice of columns
not set. Through the handlers by name as the page holds them, and the style rules and the script of the page as text: no browser.
Every case, change and price is made up."""
import re
from datetime import datetime

from aid.execution.by_hand import mark
from aid.review import look, view_enter
from aid.review.hand_list import ids_of
from aid.review.i18n import STRINGS
from aid.review.page import import_gradio
from aid.review.view_lists import CSS as LISTS_CSS
from aid.tests.test_hand_tab import inside, pricelist_page, shown, tab_page, value_of
from aid.tests.test_view_enter import copies_in, said, seen_words, tree

NL, EN = STRINGS["nl"], STRINGS["en"]


def bound(page, name: str) -> list:
    """Every listener of the page that runs the function of that name."""
    return [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]


def handler(page, name: str):
    """The function of that name, as the first of its listeners runs it (a function of the lane is bound after several events)."""
    return bound(page, name)[0].fn


def after(page, name: str) -> set[str]:
    """The names of the functions after whose listeners a listener of the function of that name is chained (.then)."""
    found = set()
    for f in bound(page, name):
        if f.trigger_after is not None:
            found.add(getattr(page.fns[f.trigger_after].fn, "__name__", ""))
    return found


def block(page, elem_id: str):
    [found] = [one for one in page.blocks.values() if getattr(one, "elem_id", None) == elem_id]
    return found


def rows_of(table: str, language: str = "nl") -> list[dict]:
    """The rows of the drawn table of "In Exact invoeren", as the page shows them in the language: each row's value, the words of the row
    above the changes of its order or price list ("" for an order with one change, which has none), its cells, the texts its copy buttons
    copy, whether its tick box is ticked and the name of that box."""
    found = []
    for body in tree(table).all("tbody"):
        group = "".join(seen_words(row, language) for row in body.all("tr") if row["class"] == "is-group")
        for row in body.all("tr", kind="ia-enter-row"):
            box = row.one("input")
            found.append({"value": box["data-value"], "group": group, "cells": [seen_words(cell, language) for cell in row.all("td")[1:]],
                          "copies": [text for text, _ in copies_in(row, language)], "ticked": "checked" in box.attributes,
                          "name": said(row.one("label"), language)})
    return found


def heads_of(table: str, language: str = "nl") -> list[str]:
    return [seen_words(head, language) for head in tree(table).all("th")]


# --- In Exact invoeren ---

def test_the_hand_table_holds_one_row_per_choice_with_its_value(tmp_path, madeup_out):
    """The open changes stand as one table (hand-table, gr.HTML, a frame that scrolls inside): a row per tick box of today's group,
    in its order, each tick box of the table carrying the value of its box (data-value) so that a tick in the table finds it; the
    columns tick, Inkooporder, Artikel, Veld, Oud, Nieuw, an order of one change as one row, the prices of a list under a row that names
    them; the order number, the item code and the new value have the copy buttons of today (hand_list.copy_parts), which copy the values themselves; a week is no value to paste and
    has none. hand_table_drawn draws it after every listener whose output is the group: the reads of the list, its presses and the
    language switch."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    table = handler(page, "hand_table_drawn")(listed["seen"], [], "nl")
    assert heads_of(table) == ["", "Inkooporder", "Artikel", "Veld", "Oud", "", "Nieuw"]
    rows = rows_of(table)
    assert [row["value"] for row in rows] == [value for _, value in listed["rows"]["choices"]]
    assert [row["name"] for row in rows] == [text for text, _ in listed["rows"]["choices"]]       # the tick box named as today's
    assert [row["group"] for row in rows] == ["", "", "Artikelprijzen S08"]
    assert [row["cells"] for row in rows] == [
        ["250108 S08", "KM-0801 regel 1", "Prijs", "12,50", "", "12,70"],
        ["250114 S14", "KM-1401 regel 1", "Leverdatum", "16-11-2026", "", "week 48 (2026): 23-11-2026 t/m 27-11-2026"],
        ["", "KM-0801", "Inkoopprijs", "onbekend", "", "12,70"]]
    assert [row["copies"] for row in rows] == [["250108", "KM-0801", "12,70"], ["250114", "KM-1401"], ["KM-0801", "12,70"]]
    [group] = [row for row in tree(table).all("tr") if row["class"] == "is-group"]
    assert copies_in(group) == []
    assert not any(row["ticked"] for row in rows) and not tree(table).all(kind="ia-enter-note")
    assert ("12,70", "Kopieer 12,70, nieuwe waarde") in copies_in(tree(table))                      # the copy button's name of today
    element = block(page, "hand-table")
    assert isinstance(element, gr.HTML) and "ia-scroll" in element.elem_classes
    rows_box, seen, language = (block(page, "hand-rows"), handler_inputs(page, "hand_table_drawn")[0], handler_inputs(page, "hand_table_drawn")[2])
    for f in bound(page, "hand_table_drawn"):
        assert f.inputs[1] is rows_box and f.outputs == [element] and f.queue is False and f.show_progress == "hidden"
        assert isinstance(f.inputs[0], gr.State) and f.inputs[0] is seen and f.inputs[2] is language
    assert after(page, "hand_table_drawn") == {"list_opened", "changes_entered", "changes_dropped", "block_entered", "pricelist_entered",
                                               "hand_relabel", "change_reopened", "change_put_back", "pricelist_not_entered", "last_undone"}
    assert handler(page, "hand_table_drawn")({}, [], "nl") == ""                                   # nothing listed: no table


def handler_inputs(page, name: str) -> list:
    return bound(page, name)[0].inputs


def test_the_table_shows_the_ticks_of_the_group(tmp_path, madeup_out):
    """A row whose value is ticked in the group is ticked in the table, and no other row; its name is that of the group's box."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    price = value_of(listed, "prijs 12,50")
    rows = {row["value"]: row for row in rows_of(handler(page, "hand_table_drawn")(listed["seen"], [price], "nl"))}
    assert rows[price]["ticked"] and not any(row["ticked"] for value, row in rows.items() if value != price)
    text = [text for text, value in listed["rows"]["choices"] if value == price][0]
    assert text.startswith("Inkooporder 250108 (S08), ") and rows[price]["name"] == text


def test_a_tick_in_the_table_reaches_the_hidden_group(tmp_path, madeup_out):
    """The script of the view (aid/review/view_enter.py, JS) sets today's group to the values of the ticked rows in one event, through the
    hidden text box hand-rows-set, so that tick_buttons and every press of today read the ticks as before; it draws the table's ticks from
    the group. The group stays in the page, out of sight (a carrier)."""
    for needed in ("group: '#hand-rows'", "table: '#hand-table'", "new Event('input', { bubbles: true })", "input[data-value]", "tick.checked = on"):
        assert needed in view_enter.JS, needed
    assert "#hand-rows-set" in view_enter.JS and "window.iaHandTicked" in view_enter.JS
    assert view_enter.JS in look.PAGE_JS and not re.search(r"https?:|//[a-z]", view_enter.JS)
    page = tab_page(tmp_path, madeup_out)[0]
    assert block(page, "hand-rows").elem_classes == block(page, "hand-rows-set").elem_classes == ["ia-hidden-carrier"]


def test_ticks_survive_a_reload_of_the_list(tmp_path, madeup_out):
    """Review Focus 4: the page's timer gives the tab's label and the line of new changes only, never the group nor the table, so a
    tick stays through it; a read of the list again ("Lijst vernieuwen", the tab chosen) keeps the ticks the buyer made in the table of
    rows still listed (the script keeps them and ticks them again each time the table is drawn anew, until a press of the tab); the
    language switch keeps them as today (hand_relabel), and the table drawn after it shows them."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    [timer] = [one for one in page.blocks.values() if isinstance(one, gr.Timer)]
    rows_box, table = block(page, "hand-rows"), block(page, "hand-table")
    on_timer = [f for f in page.fns.values() if (timer._id, "tick") in f.targets]
    assert on_timer and all(rows_box not in f.outputs and table not in f.outputs for f in on_timer)
    listed = shown(page, "list_opened", "nl")
    price, date = value_of(listed, "prijs 12,50"), value_of(listed, "leverdatum")
    relabelled = handler(page, "hand_relabel")("en", [price, date], None)
    assert relabelled[2]["value"] == [price, date]
    drawn = rows_of(handler(page, "hand_table_drawn")(relabelled[5], relabelled[2]["value"], "en"), "en")
    assert [row["ticked"] for row in drawn] == [True, True, False]
    assert "dataset.read" in view_enter.JS and "one.mine.add(" in view_enter.JS
    # a press of the tab forgets the ticks noted, and so does "Terugnemen"; "Alles selecteren" and "Selectie wissen", which tick, are no such press
    assert "presses: '#hand-actions > .row > button:not(.ia-hidden-carrier), #hand-pairs button, #hand-pricelists button:not(#hand-pricelist-download), #hand-done-row button, #hand-undo-last'" in view_enter.JS
    first, again = (re.search(r'data-read="([^"]+)"', handler(page, "hand_table_drawn")(listed["seen"], [], "nl")).group(1) for _ in range(2))
    assert first != again                                                  # each drawing is a read of its own for the script


def test_the_actions_are_enabled_only_while_something_is_ticked(tmp_path, madeup_out):
    """The two actions above the table are inactive while nothing is ticked and carry the count once something is: today's
    tick_buttons, on the change of the group, which a tick in the table now makes (no second handler on the same outputs)."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    rows_box = block(page, "hand-rows")
    [f] = bound(page, "tick_buttons")
    assert f.targets == [(rows_box._id, "change")]
    tick = handler(page, "tick_buttons")
    assert [update["interactive"] for update in tick([], "nl")] == [False, False]
    entered, dropped = tick(["a+b", "c"], "nl")
    assert (entered["value"], dropped["value"], entered["interactive"]) == (NL["hand_entered_count"].format(n=2),
                                                                           NL["hand_dropped_count"].format(n=2), True)
    assert not bound(page, "hand_actions_enabled")


def test_the_done_list_feeds_the_hidden_dropdown_both_ways(tmp_path, madeup_out):
    """The handled changes stand in one list to pick from (hand-done-list, a gr.Radio) with the choices of today's dropdown
    "Afgehandelde wijziging", both the hidden carriers of the two buttons' handlers: a pick, which the script of the view makes for the
    row whose button is pressed, sets the dropdown (hand_done_picked), and after every listener that fills the dropdown the list
    follows it (hand_done_followed), its choice kept while it is listed."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    price = value_of(listed, "prijs 12,50")
    mark(prepared, ids_of(price), "entered", datetime(2026, 11, 12, 10, 0))
    radio = block(page, "hand-done-list")
    [done] = [one for one in page.blocks.values() if isinstance(one, gr.Dropdown) and one.label == NL["hand_done_choice"]]
    assert isinstance(radio, gr.Radio) and radio.show_label is False and "ia-hidden-carrier" in done.elem_classes and "ia-hidden-carrier" in radio.elem_classes
    [picked] = bound(page, "hand_done_picked")
    assert picked.targets == [(radio._id, "input")] and picked.inputs == [radio] and picked.outputs == [done] and picked.queue is False
    assert handler(page, "hand_done_picked")(price) == price and handler(page, "hand_done_picked")(None) is None
    followed = handler(page, "hand_done_followed")("nl", price)
    assert followed["value"] == price and [value for _, value in followed["choices"]] == [price] and followed["visible"] is True
    assert followed["choices"][0][0].startswith("Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,50 → 12,70 (door u afgevinkt op")
    assert handler(page, "hand_done_followed")("nl", "gone")["value"] is None
    assert after(page, "hand_done_followed") == {"done_opened", "change_reopened", "change_put_back"}
    for f in bound(page, "hand_done_followed"):
        assert f.outputs == [radio] and f.inputs[1] is done and f.show_progress == "hidden"


def test_nothing_handled_hides_the_done_list(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    assert handler(page, "hand_done_followed")("en", None) == {"__type__": "update", "choices": [], "value": None, "visible": False}


# --- Bestanden ---

def test_the_drop_zone_words_follow_the_page_language(tmp_path, madeup_out):
    """Over the page library's own words, which follow the browser's language, the style rules draw the page's words from a hidden style
    element (files-words) that files_words_styled fills at the load, at the language switch and when the tab is chosen: what to do, and
    the types of file, which name the export only while its columns are set, as the intro does. The two drop zones of "Prijslijst"
    have their own words, for the export of the articles and for the price list."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    assert (block(page, "files-upload").height, block(page, "pricelist-export").height, block(page, "pricelist-list").height) == (214, 82, 82)
    words = block(page, "files-words")
    assert isinstance(words, gr.HTML) and words.value == ""                  # filled at the load, as the style of the rail is
    styled = handler(page, "files_words_styled")
    assert styled("nl") == ('<style>#files-upload { --ia-files-drop: "Sleep een bestand hierheen of klik om te kiezen"; '
                            '--ia-files-types: "pdf, png of e-mail (.eml), één bestand"; } '
                            '#pricelist-export { --ia-files-drop: "Sleep de export hierheen of klik om te kiezen"; '
                            '--ia-files-types: "Excel of csv, één bestand"; } '
                            '#pricelist-list { --ia-files-drop: "Sleep de prijslijst hierheen of klik om te kiezen"; '
                            '--ia-files-types: "Excel, csv, pdf, scan of foto, één bestand"; }</style>')
    assert styled("en") == ('<style>#files-upload { --ia-files-drop: "Drop a file here or click to choose"; '
                            '--ia-files-types: "pdf, png or e-mail (.eml), one file"; } '
                            '#pricelist-export { --ia-files-drop: "Drop the export here or click to choose"; '
                            '--ia-files-types: "Excel or CSV, one file"; } '
                            '#pricelist-list { --ia-files-drop: "Drop the price list here or click to choose"; '
                            '--ia-files-types: "Excel, CSV, PDF, scan or photo, one file"; }</style>')
    [f] = bound(page, "files_words_styled")
    language = [one for one in page.blocks.values() if isinstance(one, gr.Radio) and one.label == NL["language"]][0]
    tab = [one for one in page.blocks.values() if isinstance(one, gr.Tab) and one.label == NL["files_tab"]][0]
    assert sorted(f.targets) == sorted([(page._id, "load"), (language._id, "change"), (tab._id, "select")])
    assert f.inputs == [language] and f.outputs == [words] and f.queue is False
    assert "content: var(--ia-files-drop)" in LISTS_CSS and "content: var(--ia-files-types)" in LISTS_CSS
    exported = tab_page(tmp_path / "exported", madeup_out, cases=(), export_columns={"po_number": "Inkooporder", "line": "Regel"})[0]
    assert "een export uit Exact (Excel of csv)" in handler(exported, "files_words_styled")("nl")


def test_the_drop_zone_words_are_text_in_a_style_string():
    """A word with a quote or a backslash cannot end the style string it stands in."""
    from aid.review.page import _css_string
    assert _css_string('a "b" \\ c') == '"a \\"b\\" \\\\ c"'


# --- Prijslijst ---

def test_the_pricelist_setup_button_shows_with_the_notice_and_opens_part_3(tmp_path, madeup_out):
    """While the columns of the export of articles are not set, "Instellen" stands beside the notice that says so (pricelist_setup_shown,
    after the listeners that show the notice); its press opens the tab Instellingen on Koppeling met Exact (pricelist_setup_opened)
    and then the browser opens part 3's view by its own button, so that round 1's handler of that button runs as on a click."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    setup = block(page, "pricelist-setup")
    assert isinstance(setup, gr.Button) and setup.visible is False and setup.value == NL["other_setup"]
    assert handler(page, "pricelist_setup_shown")("nl") == {"__type__": "update", "visible": True, "value": "Instellen"}
    assert handler(page, "pricelist_setup_shown")("en") == {"__type__": "update", "visible": True, "value": "Set up"}
    assert after(page, "pricelist_setup_shown") == {"pricelist_opened", "pricelist_relabel"}
    assert all(f.outputs == [setup] for f in bound(page, "pricelist_setup_shown"))
    [opened] = bound(page, "pricelist_setup_opened")
    tabs = [one for one in page.blocks.values() if isinstance(one, gr.Tabs) and "page-tabs" in (one.elem_classes or [])][0]
    assert opened.targets == [(setup._id, "click")] and opened.outputs == [tabs, block(page, "settings-sections")]
    assert handler(page, "pricelist_setup_opened")() == ({"__type__": "update", "selected": "instellingen"},
                                                         {"__type__": "update", "selected": "exact"})
    [step] = [f for f in page.fns.values() if f.trigger_after == [index for index, f in page.fns.items() if f is opened][0]]
    assert step.fn is None and '#exact-overview-parts [data-act="exact-open-articles"]' in step.js and not re.search(r"https?:", step.js)
    assert block(page, "pricelist-setup").parent is block(page, "pricelist-notice").parent
    set_up = pricelist_page(tmp_path / "set", madeup_out)[0]
    assert handler(set_up, "pricelist_setup_shown")("nl") == {"__type__": "update", "visible": False, "value": "Instellen"}


def test_the_questions_of_a_price_list_stand_above_the_comparison(tmp_path, madeup_out):
    """The questions which price column applies, at which quantity, and about a discount of the list, each shown only when the list asks
    it, stand at the top of step 3, above the comparison, so that they are there before anything was compared; what the tab says of a list
    that waits for its day stands under them. The presses of the day the prices start stay in the page beside "Bekijken" of the comparison."""
    page = pricelist_page(tmp_path, madeup_out)[0]
    step, chosen = block(page, "pricelist-step-3"), block(page, "pricelist-choose")
    asks = ["pricelist-tier-choice", "pricelist-quantity-choice", "pricelist-discount-choice"]
    order = [one.elem_id for one in inside(step) if getattr(one, "elem_id", None)]
    assert not any(block(page, one).visible for one in asks)
    assert [one for one in order if one in asks] == asks and order.index(asks[-1]) < order.index("pricelist-remember-note") < order.index("pricelist-table")
    beside = [one.elem_id for one in inside(chosen) if getattr(one, "elem_id", None)]
    assert {"pricelist-compare-day", "pricelist-remember"} <= set(beside)


# --- both tabs and the frame ---

def test_the_language_switch_relabels_the_other_tabs(tmp_path, madeup_out):
    """In English the table's heads, its field words and the name of the tick of every row, the drop zone and "Instellen". The table holds
    both languages, so the one it is drawn in does not matter; the one listener of these tabs on the switch is files_words_styled,
    which skips the queue; the others follow the relabels of today after them."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "en")
    table = handler(page, "hand_table_drawn")(listed["seen"], [], "en")
    assert heads_of(table, "en") == ["", "Purchase order", "Article", "Field", "Old", "", "New"]
    assert [row["cells"][2] for row in rows_of(table, "en")] == ["Price", "Delivery date", "Purchase price"]
    assert rows_of(table, "en")[2]["group"] == "Article prices S08"
    every = tree(table).one("thead").one("label")
    assert (said(every), said(every, "en")) == ("Alles aanvinken", "Tick all")
    dutch = handler(page, "hand_table_drawn")(shown(page, "list_opened", "nl")["seen"], [], "nl")
    assert [re.sub(r' data-read="\d+"', "", one) for one in (table, dutch)].count(re.sub(r' data-read="\d+"', "", dutch)) == 2
    assert "Drop a file here" in handler(page, "files_words_styled")("en")
    words = {key: (NL[key], EN[key]) for key in NL if key.startswith("other_")}
    assert set(words) == {key for key in EN if key.startswith("other_")}
    assert all(nl and en and nl != en for nl, en in words.values() if not nl.startswith("{"))


# --- the repair after the second reader (plan of 4 December 2026, Task 5) ---

def test_the_drop_zone_words_stand_outside_the_tabs(tmp_path, madeup_out):
    """The page library builds a tab's content only once the tab is opened, so the style element of the drop zones' words stands in
    the page's head beside the style element of the rail, which is always built: the drop zones of "Prijslijst" show the page's words
    also while "Bestanden" was never opened. On a public share link and without a settings file there is no drop zone and no
    element."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    words = block(page, "files-words")
    assert words.parent is block(page, "page-head") and words.visible == "hidden"
    parent = words.parent
    while parent is not None:
        assert not isinstance(parent, gr.Tab)
        parent = parent.parent


def test_set_up_opens_part_3_from_any_view_of_exact():
    """Finding of the second reader: "Instellen" opens part 3 also when the section was left on another part's view (it presses
    that view's own way back first, once, and then part 3's button in the overview), and when part 3's view is already open it
    puts the focus on its way back, as opening it does."""
    from aid.review.page import _PRICELIST_PART3_JS as script
    assert "#exact-back-articles" in script and "[id^=\"exact-back-\"]" in script
    assert '#exact-overview-parts [data-act="exact-open-articles"]' in script and ".focus(" in script
    assert script.count(".click()") == 2 and "backed" in script and not re.search(r"https?:", script)
