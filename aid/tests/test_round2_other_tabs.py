"""Tests of round 2 of the page redesign (plan of 4 December 2026), Task 5, the other tabs: "In Exact invoeren" as one table whose
ticks reach today's group of tick boxes, kept as a hidden carrier, with the handled changes as one list to pick from; "Bestanden" with a
drop zone of 120 px whose words follow the page's language; "Prijslijst" with "Instellen" beside the notice of columns not set, and its
workflow in two columns. Through the handlers by name as the page holds them, and the style rules and the script of the page as text:
no browser. Every case, change and price is made up."""
import html
import re
from datetime import datetime

from aid.execution.by_hand import mark
from aid.review import look
from aid.review.hand_list import ids_of
from aid.review.i18n import STRINGS
from aid.review.page import import_gradio
from aid.tests.test_hand_tab import inside, pricelist_page, pricelist_tab, shown, tab_page, value_of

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


def rows_of(table: str) -> list[dict]:
    """The rows of the drawn table of "In Exact invoeren": each row's value, its cells as text, the texts its copy buttons copy, whether
    its tick box is ticked, the name of its tick box, and the note under it ("" for none)."""
    found = []
    for value, body in re.findall(r'<tr class="ia-hand-row[^"]*" data-value="([^"]*)">(.*?)</tr>', table, flags=re.S):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", cell)).strip() for cell in re.findall(r"<td[^>]*>(.*?)</td>", body, flags=re.S)]
        box = re.search(r'<input type="checkbox" class="ia-hand-tick"[^>]*>', body).group(0)
        note = re.search(rf'<tr class="ia-hand-note" data-for="{re.escape(value)}"><td></td><td colspan="8">(.*?)</td></tr>', table, flags=re.S)
        found.append({"value": html.unescape(value), "cells": cells[1:], "copies": [html.unescape(text) for text in re.findall(r'data-copy="([^"]*)"', body)],
                      "ticked": " checked" in box, "name": html.unescape(re.search(r'aria-label="([^"]*)"', box).group(1)),
                      "note": html.unescape(re.sub(r"<[^>]+>", "", note.group(1))).strip() if note else ""})
    return found


def heads_of(table: str) -> list[str]:
    return [html.unescape(re.sub(r"<[^>]+>", "", head)).strip() for head in re.findall(r"<th[^>]*>(.*?)</th>", table, flags=re.S)]


# --- In Exact invoeren ---

def test_the_hand_table_holds_one_row_per_choice_with_its_value(tmp_path, madeup_out):
    """The open changes stand as one table (hand-table, gr.HTML, a frame that scrolls inside): a row per tick box of today's group,
    in its order, each carrying the tick box's value (data-value) so that a tick in the table finds its box; the columns tick,
    Inkooporder, Leverancier, Regel, Artikel, Veld, Oud, Nieuw; the order number, the item code and the new value are the copy buttons
    of today (hand_list.copy_parts), the values themselves; a week is no value to paste and stays text. hand_table_drawn draws it
    after every listener whose output is the group: the reads of the list, its presses and the language switch."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    table = handler(page, "hand_table_drawn")(listed["seen"], [], "nl")
    assert heads_of(table) == ["Aanvinken", "Inkooporder", "Leverancier", "Regel", "Artikel", "Veld", "Oud", "", "Nieuw"]
    rows = rows_of(table)
    assert [row["value"] for row in rows] == [value for _, value in listed["rows"]["choices"]]
    assert [row["name"] for row in rows] == [text for text, _ in listed["rows"]["choices"]]       # the tick box named as today's
    assert [row["cells"] for row in rows] == [
        ["250108", "S08", "1", "KM-0801", "Prijs", "12,50", "→", "12,70"],
        ["250114", "S14", "1", "KM-1401", "Leverdatum", "16-11-2026", "→", "week 48 (2026): 23-11-2026 t/m 27-11-2026"],
        ["Artikelprijs", "S08", "", "KM-0801", "Inkoopprijs", "onbekend", "→", "12,70"]]
    assert [row["copies"] for row in rows] == [["250108", "KM-0801", "12,70"], ["250114", "KM-1401"], ["KM-0801", "12,70"]]
    assert [row["note"] for row in rows] == ["", "", ""] and not any(row["ticked"] for row in rows)
    assert 'aria-label="Kopieer 12,70, nieuwe waarde"' in table                                     # the copy button's name of today
    assert table.index('id="hand-tick-all-box"') < table.index("<thead>")                          # the tick-all above the head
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


def test_a_note_and_a_put_back_stand_with_their_row(tmp_path, madeup_out):
    """A row's note (what a print shows now, or a tick a print ended) is one muted line under its row, and a row that a print put back
    names it; a name or a value from a document is text to the browser, never markup."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    price = value_of(listed, "prijs 12,50")
    rows = {row["value"]: row for row in rows_of(handler(page, "hand_table_drawn")(listed["seen"], [price], "nl"))}
    assert rows[price]["ticked"] and not any(row["ticked"] for value, row in rows.items() if value != price)
    text = [text for text, value in listed["rows"]["choices"] if value == price][0]
    assert text.startswith("Inkooporder 250108 (S08), ") and "<" not in rows[price]["name"]


def test_a_tick_in_the_table_reaches_the_hidden_group():
    """The page's script (PAGE_JS, one block of its own at its end) sets today's group to the values of the ticked rows in one event,
    through the hidden text box hand-rows-set, so that tick_buttons and every press of today read the ticks as before; it draws the
    table's ticks from the group, the tick-all and the line "{n} van {m} aangevinkt" in the browser, and the copy buttons of the table
    copy as today's do. The group stays in the page, hidden (a carrier)."""
    script = look.PAGE_JS
    start = script.index("// round 2, Task 5 (the other tabs)")
    block_js = script[start:]
    assert block_js.rstrip().endswith("}") and script.count("// round 2, Task 5 (the other tabs)") == 1
    for needed in ("#hand-rows", "#hand-table", "new Event('input', { bubbles: true })", "#hand-rows-set", "window.iaHandTicked",
                   "hand-tick-all", "data-copy", "hand-copy-said", "dataset.ticked"):
        assert needed in block_js, needed
    assert not re.search(r"https?:|//[a-z]", block_js.replace("// ", ""))
    css = look.OTHER_CSS
    assert "#hand-rows { display: none; }" in css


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
    drawn = rows_of(handler(page, "hand_table_drawn")(relabelled[5], relabelled[2]["value"], "en"))
    assert [row["ticked"] for row in drawn] == [True, True, False]
    script = look.PAGE_JS[look.PAGE_JS.index("// round 2, Task 5 (the other tabs)"):]
    assert "dataset.read" in script and "hand.mine" in script
    assert "'#hand-actions .row > button, #hand-pairs button, #hand-done-row button'" in script     # a press forgets the ticks noted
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
    """"Afgehandeld in de laatste 14 dagen" is one list to pick from (hand-done-list, a gr.Radio) with the choices of today's dropdown
    "Afgehandelde wijziging", which stays as the hidden carrier of the two buttons' handlers: a pick sets the dropdown
    (hand_done_picked), and after every listener that fills the dropdown the list follows it (hand_done_followed), its choice kept
    while it is listed."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    price = value_of(listed, "prijs 12,50")
    mark(prepared, ids_of(price), "entered", datetime(2026, 11, 12, 10, 0))
    radio = block(page, "hand-done-list")
    [done] = [one for one in page.blocks.values() if isinstance(one, gr.Dropdown) and one.label == NL["hand_done_choice"]]
    assert isinstance(radio, gr.Radio) and radio.show_label is False and "ia-hidden-carrier" in done.elem_classes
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
    # the bullets of today's text give way to the list; its heading and its sentence while nothing was handled stay
    assert "#hand-done ul { display: none; }" in look.OTHER_CSS


def test_nothing_handled_hides_the_done_list(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    assert handler(page, "hand_done_followed")("en", None) == {"__type__": "update", "choices": [], "value": None, "visible": False}


# --- Bestanden ---

def test_the_drop_zone_words_follow_the_page_language(tmp_path, madeup_out):
    """The drop zone is 120 px high; over the page library's own words, which follow the browser's language, the style rules draw the
    page's words from a hidden style element (files-words) that files_words_styled fills at the load, at the language switch and when
    the tab is chosen: the second line names the export only while its columns are set, as the intro does. The drop zone of the
    price list on "Prijslijst" (64 px high, as the export's) takes the first line."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    assert block(page, "files-upload").height == 120 and block(page, "files-table").max_height == 380    # the table scrolls inside
    assert (block(page, "pricelist-export").height, block(page, "pricelist-list").height) == (64, 64)
    words = block(page, "files-words")
    assert isinstance(words, gr.HTML) and words.value == ""                  # filled at the load, as the style of the rail is
    styled = handler(page, "files_words_styled")
    assert styled("nl") == ('<style>#files-upload, #pricelist-list { --ia-files-drop: "Sleep een bestand hierheen of '
                            'klik om te kiezen"; } #files-upload { --ia-files-types: "pdf, png of e-mail (.eml), één bestand"; }</style>')
    assert styled("en") == ('<style>#files-upload, #pricelist-list { --ia-files-drop: "Drop a file here or click to '
                            'choose"; } #files-upload { --ia-files-types: "pdf, png or e-mail (.eml), one file"; }</style>')
    [f] = bound(page, "files_words_styled")
    language = [one for one in page.blocks.values() if isinstance(one, gr.Radio) and one.label == NL["language"]][0]
    tab = [one for one in page.blocks.values() if isinstance(one, gr.Tab) and one.label == NL["files_tab"]][0]
    assert sorted(f.targets) == sorted([(page._id, "load"), (language._id, "change"), (tab._id, "select")])
    assert f.inputs == [language] and f.outputs == [words] and f.queue is False
    css = look.OTHER_CSS
    assert "content: var(--ia-files-drop)" in css and "content: var(--ia-files-types)" in css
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
    assert step.fn is None and "#exact-part-articles button.ia-exact-open" in step.js and not re.search(r"https?:", step.js)
    assert block(page, "pricelist-setup").parent is block(page, "pricelist-notice").parent
    set_up = pricelist_page(tmp_path / "set", madeup_out)[0]
    assert handler(set_up, "pricelist_setup_shown")("nl") == {"__type__": "update", "visible": False, "value": "Instellen"}


def test_the_pricelist_body_has_two_columns(tmp_path, madeup_out):
    """While the columns are set, the workflow stands in two columns (OTHER_CSS): on the left (440 px) the supplier, the export, the
    price list with its five column choices one under the other and "Bekijken"; on the right the comparison, its count line and
    "Op de lijst In Exact invoeren zetten" right under the rows (pricelist-result, inside the part of the price list). The questions
    which price column applies, at which quantity, and about a discount of the list, each shown only when the list asks for it, stand
    above the comparison."""
    gr = import_gradio()
    page, d, clock = pricelist_page(tmp_path, madeup_out)
    tab = pricelist_tab(page)
    by_id = {one.elem_id: one for one in inside(tab) if getattr(one, "elem_id", None)}
    result = by_id["pricelist-result"]
    assert isinstance(result, gr.Column) and result.parent is by_id["pricelist-list-part"]
    assert [one.elem_id for one in result.children[0].children] == ["pricelist-tier-choice", "pricelist-quantity-choice", "pricelist-discount-choice"]
    assert not any(one.visible for one in result.children[0].children)
    assert [one.elem_id for one in result.children[1:]] == ["pricelist-table-empty", "pricelist-table", "pricelist-note", "pricelist-carry-out",
                                                            None, "pricelist-remember-note"]        # the row of the day's two buttons has no id
    css = look.OTHER_CSS
    assert "grid-template-columns: 440px minmax(0, 1fr)" in css and "#pricelist-result { grid-column: 2;" in css
    assert "#pricelist-list-part { display: contents; }" in css


# --- both tabs and the frame ---

def test_the_language_switch_relabels_the_other_tabs(tmp_path, madeup_out):
    """In English the table's heads, its field words and the words of the tick-all, the handled changes, the drop zone and
    "Instellen"; the one new listener of the lane on the switch is files_words_styled, which skips the queue; the others follow the
    relabels of today after them."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "en")
    table = handler(page, "hand_table_drawn")(listed["seen"], [], "en")
    assert heads_of(table) == ["Tick", "Purchase order", "Supplier", "Line", "Item", "Field", "Old", "", "New"]
    assert [row["cells"][4] for row in rows_of(table)] == ["Price", "Delivery date", "Purchase price"]
    assert rows_of(table)[2]["cells"][0] == "Article price"
    assert 'data-ticked="{n} of {m} ticked"' in table and 'data-all="Tick all"' in table
    dutch = handler(page, "hand_table_drawn")(listed["seen"], [], "nl")
    assert 'data-ticked="{n} van {m} aangevinkt"' in dutch and 'data-all="Alles aanvinken"' in dutch
    assert "Drop a file here" in handler(page, "files_words_styled")("en")
    words = {key: (NL[key], EN[key]) for key in NL if key.startswith("other_")}
    assert set(words) == {key for key in EN if key.startswith("other_")}
    assert all(nl and en and nl != en for nl, en in words.values() if not nl.startswith("{"))


def test_other_css_keeps_the_bans():
    """The bans of PAGE_CSS hold for the lane's rules: no hex colour, no !important, no overflow: hidden, no clip-path, no
    prefers-color-scheme and nothing fetched; every colour, edge colour and shadow is a style variable."""
    css = look.OTHER_CSS
    assert css.strip()
    for banned in ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http", "url(", "rgb(", "rgba(", "@import"):
        assert banned not in css, banned
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b(?![-\w])", re.sub(r"#[a-z][\w-]*", "", css))
    for name, value in re.findall(r"(color|background|border-color|box-shadow|background-color)\s*:\s*([^;]+);", css):
        assert value.strip() in ("none", "transparent", "inherit", "currentColor") or "var(--ia-" in value, (name, value)


def test_a_narrow_window_lets_the_other_tabs_run_on():
    """Under 1100 px, and so at 200 percent zoom, the page may scroll (design section 9): the table of In Exact invoeren is as high as
    its rows and scrolls only sideways, the two parts under it stand one under the other, the title of Bestanden keeps its words
    whole, and the workflow of Prijslijst is one column, the comparison under it also once a list is viewed."""
    from aid.tests.test_round2_frame import ONE_COLUMN, _blocks
    narrow = dict(_blocks(look.OTHER_CSS)[ONE_COLUMN])
    assert narrow["#hand-table, #hand-table > .html-container, #hand-table > .html-container > div, #hand-table .ia-hand-frame, "
                  "#hand-table .ia-hand-scroll"] == {"flex": "none", "min-height": "0"}
    assert narrow["#hand-lower"]["flex-wrap"] == "wrap" and narrow["#hand-lower > .column"] == {"flex": "1 1 100%"}
    assert narrow["#pricelist-body#pricelist-body"] == {"grid-template-columns": "minmax(0, 1fr)"}
    assert narrow["#pricelist-body#pricelist-body #pricelist-result#pricelist-result"] == {"grid-column": "1", "grid-row": "auto"}
    whole = dict(_blocks(look.OTHER_CSS)[""])
    assert whole["#files-head > .block:first-child"] == {"flex": "0 0 auto"}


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


def test_both_pairs_keep_their_chosen_value_whole():
    """Finding of the second reader: with both choose-and-confirm pairs shown, the dropdowns shrank and cut their value. Each
    dropdown is 280 px wide, a pair as wide as its label, its dropdown and its button (which keep their words on one line), and the
    two pairs stand on one line only where both fit, else one under the other; under 1100 px a pair's button may go under its
    dropdown."""
    from aid.tests.test_round2_frame import ONE_COLUMN, _blocks
    whole = dict(_blocks(look.OTHER_CSS)[""])
    assert whole["#hand-pairs"]["flex-wrap"] == "wrap"
    assert whole["#hand-pairs > .row"] == {"flex": "0 1 auto", "width": "auto", "min-width": "auto", "flex-wrap": "nowrap",
                                           "align-items": "flex-end", "gap": "8px"}
    assert whole["#hand-pairs > .row > .form"] == {"flex-basis": "auto", "flex-shrink": "0"}
    assert whole["#hand-pairs .container > .wrap"] == {"flex": "0 0 280px", "width": "280px"}
    assert whole["#hand-pairs > .row > button"]["white-space"] == "nowrap"
    narrow = dict(_blocks(look.OTHER_CSS)[ONE_COLUMN])
    assert narrow["#hand-pairs > .row"] == {"flex-wrap": "wrap", "min-width": "0"}


def test_set_up_opens_part_3_from_any_view_of_exact():
    """Finding of the second reader: "Instellen" opens part 3 also when the section was left on another part's view (it presses
    that view's own way back first, once, and then part 3's button in the overview), and when part 3's view is already open it
    puts the focus on its way back, as opening it does."""
    from aid.review.page import _PRICELIST_PART3_JS as script
    assert "#exact-back-articles" in script and "[id^=\"exact-back-\"]" in script
    assert "#exact-part-articles button.ia-exact-open" in script and ".focus(" in script
    assert script.count(".click()") == 2 and "backed" in script and not re.search(r"https?:", script)


def test_the_pricelist_workflow_keeps_to_the_top_and_fits_1280():
    """Findings of the second reader: before a list is viewed the left column keeps to the top instead of spreading over the window;
    below 1366 px (1280 x 720) the left column is 480 px, its parts a little closer, the column choices and "Bekijken" lower, so that
    a viewed list fits the window."""
    from aid.tests.test_round2_frame import ONE_COLUMN, TIGHT, _blocks
    blocks = _blocks(look.OTHER_CSS)
    whole = dict(blocks[""])
    assert whole["#pricelist-body#pricelist-body"]["align-content"] == "start"
    tight = dict(blocks[TIGHT])
    assert tight["#pricelist-body#pricelist-body"] == {"grid-template-columns": "480px minmax(0, 1fr)"}
    assert tight["#pricelist-body > *, #pricelist-list-part > *"] == {"margin-bottom": "3px"}
    assert tight["#pricelist-body #pricelist-columns-row .wrap-inner"] == {"min-height": "28px"}
    assert tight["#pricelist-body #pricelist-columns-row .secondary-wrap"] == {"padding-top": "0", "padding-bottom": "0", "min-height": "26px"}
    assert tight["#pricelist-body #pricelist-view"] == {"min-height": "34px", "padding-top": "4px", "padding-bottom": "4px"}
    order = list(blocks)
    assert order.index(TIGHT) < order.index(ONE_COLUMN)            # one column under 1100 px outweighs the tight rule


def test_the_polish_of_the_second_reader():
    """A row's note is one line, its icon inline; the comparison of "Prijslijst" has quiet rows without a line under each (design
    G2); under 1100 px the table of "In Exact invoeren" keeps its head and its sideways scrollbar in reach, at most 70 percent of
    the window high; the tick-all with its count stands on the line of the two actions (the page's script moves it there from the
    drawn table, and takes it away while no table is drawn)."""
    from aid.tests.test_round2_frame import ONE_COLUMN, _blocks
    whole = dict(_blocks(look.OTHER_CSS)[""])
    assert whole[".ia-hand-table tr.ia-hand-note .ia-icon"]["display"] == "inline-block"
    assert whole["#pricelist-table .table-container .body-cell:not(.cell-selected)"] == {"box-shadow": "none"}
    assert whole["#pricelist-table .cell-wrap"] == {"min-height": "0", "padding-top": "4px", "padding-bottom": "4px"}
    assert whole["#hand-actions > .ia-hand-tools"] == {"flex": "0 0 auto", "width": "auto", "padding": "0 0 0 10px"}
    narrow = dict(_blocks(look.OTHER_CSS)[ONE_COLUMN])
    assert narrow["#hand-table .ia-hand-scroll"] == {"max-height": "70vh"}
    script = look.PAGE_JS[look.PAGE_JS.index("// round 2, Task 5 (the other tabs)"):]
    assert "actions.prepend(fresh)" in script and "#hand-actions .ia-tick-all" in script


def test_the_drop_zones_and_the_column_choices_of_prijslijst_show_their_words_whole():
    """Found in the browser once the words of the drop zones were there from the start: the export's drop zone, 64 px high beside
    its button, has room for its two lines of label only, which covered the words; it shows its label and no words of its own, and
    the price list's drop zone, the width of the column, its label and the words under it. A column choice shows its value whole,
    "(staat niet in het bestand)" included: its words 13 px, as the label beside it, with less room inside its edge."""
    from aid.tests.test_round2_frame import _blocks
    whole = dict(_blocks(look.OTHER_CSS)[""])
    assert whole['#pricelist-export [data-testid="upload-text"]'] == {"display": "none"}
    assert '#pricelist-list [data-testid="upload-text"]::after' in whole and not any(
        "#pricelist-export" in selector and "::after" in selector for selector in whole)
    assert whole["#pricelist-body #pricelist-columns-row .wrap-inner"] == {"min-height": "32px", "padding-block": "0",
                                                                          "padding-left": "6px", "padding-right": "6px"}
    assert whole["#pricelist-body #pricelist-columns-row input"] == {"font-size": "13px"}
