"""Tests of the frame and the rail of the settings redesign (plan of 3 December 2026, Task 2): the state words of the rail
(aid/review/rail.py), the style element that the page fills with them (settings-rail-style), the chip of the test mode in the head
of the page (test-mode-chip), the style rules of the bar and the rail (RAIL_CSS of aid/review/look.py) and the keyboard of the two
tab lists (PAGE_JS)."""
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from aid.review import look, rail
from aid.review.i18n import STRINGS
from aid.review.page import build_app, import_gradio, rail_facts
from aid.review.status import Assistant, Launcher, Mailbox
from aid.settings import Settings
from aid.tests.conftest import SETTINGS, deps
from aid.tests.helpers import ANDERS_LAYOUT, EXPORT_COLUMNS
from aid.tests.test_settings_tab import tab

TABS = ("regels", "leveranciers", "koppelingen", "exact", "extras", "assistent")
NOW = datetime(2026, 12, 3, 10, 0)


def marks(**given) -> dict:
    values = {"mailbox": "connected", "exact_set": 3, "exact_total": 3, "assistant": "running"} | given
    return rail.rail_marks(**values)


def words(found: dict, language: str = "nl") -> dict:
    return {key: rail.mark_word(mark, STRINGS[language]) for key, mark in found.items()}


# --- the state words ---

@pytest.mark.parametrize("state, tone, dutch, english", [
    ("connected", "done", "Verbonden", "Connected"),
    ("not_connected", "attention", "Niet verbonden", "Not connected"),
    ("lapsed", "problem", "Aanmelding verlopen", "Sign-in lapsed"),
    ("no_mailbox", "info", "Bewaakte map", "Watched folder"),
    ("unknown", "info", "Onbekend", "Unknown"),
])
def test_marks_for_each_mailbox_state(state, tone, dutch, english):
    """Under "Postvak en AI" the state of the work mailbox: connected, not connected yet, its sign-in lapsed, or no mailbox at all,
    in which case the assistant works from the watched folder; a state that cannot be read says so."""
    found = marks(mailbox=state)
    assert set(found) == {"koppelingen", "exact", "assistent"}
    assert found["koppelingen"].tone == tone
    assert words(found)["koppelingen"] == dutch and words(found, "en")["koppelingen"] == english


def test_marks_for_exact_none_some_all_set():
    """Under "Koppeling met Exact" how many of its three parts are set: all ("Ingesteld"), some ("1 van 3 ingesteld") or none."""
    assert (marks(exact_set=3)["exact"].tone, words(marks(exact_set=3))["exact"]) == ("done", "Ingesteld")
    assert (marks(exact_set=1)["exact"].tone, words(marks(exact_set=1))["exact"]) == ("attention", "1 van 3 ingesteld")
    assert words(marks(exact_set=2), "en")["exact"] == "2 of 3 set"
    assert (marks(exact_set=0)["exact"].tone, words(marks(exact_set=0))["exact"]) == ("attention", "Nog niet ingesteld")
    assert words(marks(exact_set=0), "en")["exact"] == "Not set yet"
    for wrong in (-1, 4):
        with pytest.raises(ValueError):
            marks(exact_set=wrong)


def test_marks_for_the_assistant():
    assert (marks(assistant="running")["assistent"].tone, words(marks(assistant="running"))["assistent"]) == ("done", "Loopt")
    assert (marks(assistant="stopped")["assistent"].tone, words(marks(assistant="stopped"))["assistent"]) == ("problem", "Staat stil")
    assert (marks(assistant="unknown")["assistent"].tone, words(marks(assistant="unknown"), "en")["assistent"]) == ("info", "Unknown")
    with pytest.raises(ValueError):
        marks(assistant="asleep")
    with pytest.raises(ValueError):
        marks(mailbox="maybe")


def test_every_mark_is_a_tone_of_a_status_row_with_its_icon():
    """A state is never told by colour alone: each mark has a tone of the status rows of aid/review/rows.py, whose icon the rail
    draws beside the word."""
    from aid.review.rows import ROW_TONES
    for mailbox in rail.MAILBOX_STATES:
        for assistant in rail.ASSISTANT_STATES:
            for exact_set in range(4):
                for mark in marks(mailbox=mailbox, assistant=assistant, exact_set=exact_set).values():
                    assert mark.tone in ROW_TONES and mark.word.startswith("rail_state:")


def test_the_rail_words_exist_in_both_languages():
    keys = [f"rail_state:{name}" for name in ("connected", "not_connected", "lapsed", "watched_folder", "set", "partly", "not_set",
                                              "running", "stopped", "unknown")]
    keys += [f"rail_group:{name}" for name in ("daily", "setup", "state")] + ["test_mode_chip"]
    for key in keys:
        assert STRINGS["nl"][key] and STRINGS["en"][key] and STRINGS["nl"][key] != STRINGS["en"][key], key
    assert (STRINGS["nl"]["test_mode_chip"], STRINGS["en"]["test_mode_chip"]) == ("Proefstand aan", "Test mode on")
    assert [STRINGS["nl"][f"rail_group:{name}"] for name in ("daily", "setup", "state")] == ["Dagelijks", "Inrichting", "Stand"]


# --- the style element ---

def test_rail_css_names_each_tab_id_and_escapes_words():
    """The style element addresses each section by the id of its tab, and every word in it is a string of CSS: a quote, a backslash,
    a line break or a < in a word cannot end the string or the element."""
    css = rail.rail_css(marks(), 22, STRINGS["nl"])
    for tab_id in TABS:
        assert f'#settings-sections [role="tab"][data-tab-id="{tab_id}"]' in css, tab_id
    assert '--ia-rail-count: "22";' in css and '--ia-rail-state: "Verbonden";' in css and '--ia-rail-state: "Loopt";' in css
    nasty = STRINGS["nl"] | {"rail_state:connected": 'a"b\\c\nd</style><script>', "rail_group:daily": "}{x"}
    css = rail.rail_css(marks(), 22, nasty)
    assert '--ia-rail-state: "a\\"b\\\\c\\a d\\3c /style\\3e \\3c script\\3e ";' in css
    assert "</style" not in css and "<script" not in css and '--ia-rail-group: "}{x" / ""' not in css
    assert css.count("{") == css.count("}") and rail.css_string("}{x") == '"\\7d \\7b x"'
    style = rail.rail_style(marks(), 22, nasty)
    assert style.startswith("<style>") and style.endswith("</style>") and style.count("</style>") == 1


def test_rail_css_has_the_three_group_headings_in_both_languages():
    """The three groups of the rail: "Dagelijks" above "Uw regels", "Inrichting" above "Postvak en AI" and "Stand" above "Stand van
    de assistent", and the rail's title, the name of the tab, above them; as generated content without a name for a screen reader
    ('/ ""'), so that a tab's name stays its label with its state word."""
    for language in ("nl", "en"):
        strings = STRINGS[language]
        css = rail.rail_css(marks(), 3, strings)
        for tab_id, group in (("regels", "daily"), ("koppelingen", "setup"), ("assistent", "state")):
            rule = re.search(rf'\[data-tab-id="{tab_id}"\] \{{([^}}]*)\}}', css).group(1)
            assert f'--ia-rail-group: {rail.css_string(strings[f"rail_group:{group}"])};' in rule, (language, tab_id)
        assert f'--ia-rail-title: {rail.css_string(strings["settings_tab"])};' in css
    assert "Dagelijks" in rail.rail_css(marks(), 3, STRINGS["nl"]) and "Daily" in rail.rail_css(marks(), 3, STRINGS["en"])


def test_rail_css_gives_each_state_its_icon_and_tone_and_names_no_address():
    """Each marked section has the icon of its tone, drawn as a mask in the colour of its word, and the colour of its tone in the
    rail (a look may set --ia-rail-<tone> for a dark rail; else the tone of the page). The icons are inline: the only address in the
    element is the name of the SVG namespace, which a browser does not ask for."""
    css = rail.rail_css(marks(mailbox="lapsed", exact_set=1, assistant="running"), 4, STRINGS["nl"])
    assert css.count("--ia-rail-icon: url(\"data:image/svg+xml,") == 3
    assert "--ia-rail-tone: var(--ia-rail-problem, var(--ia-problem));" in css
    assert "--ia-rail-tone: var(--ia-rail-attention, var(--ia-attention));" in css
    assert "--ia-rail-tone: var(--ia-rail-done, var(--ia-done));" in css
    assert css.count("http") == css.count("http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg") == 3
    assert "#" not in css.replace("#settings-sections", "") and "url(http" not in css


def test_rail_needs_no_page_library():
    found = subprocess.run([sys.executable, "-B", "-c", "import sys, aid.review.rail; print('gradio' in sys.modules)"],
                           capture_output=True, text=True, check=True)
    assert found.stdout.strip() == "False"


def test_the_chip_says_the_test_mode_with_icon_and_word():
    for language in ("nl", "en"):
        chip = rail.chip_html(STRINGS[language])
        words = STRINGS[language]["test_mode_chip"]               # also the name of the chip, for the width where only its icon shows
        assert chip.startswith(f'<span class="ia-chip tone-attention" role="img" aria-label="{words}" title="{words}">') and f">{words}</span>" in chip
        assert '<svg class="ia-icon ia-icon-attention"' in chip and "http" not in chip


# --- the facts behind the words ---

def assistant(mailbox: str = "read", lapsed: datetime | None = None, late: bool = False, stopped: bool = False,
              given_up: bool = False) -> Assistant:
    return Assistant(last_pass=NOW, late=late, launcher=Launcher(True, NOW, 1, given_up), stopped=stopped,
                     mailbox=Mailbox(mailbox, NOW, NOW, 0, lapsed), reader="parser", copilot=None, refused=0, store_refused=False)


def made(**values) -> Settings:
    return SETTINGS.model_copy(update={"po_layout": None, "export_columns": {}, "article_columns": {}, "test_mode": False} | values)


def test_rail_facts_read_the_state_the_page_shows():
    """The facts of the rail come from what the page shows today: the state of the mailbox of aid/review/status.py (the line of
    "Postvak en AI"), the three parts of "Koppeling met Exact" (the PO layout, the export columns and the article columns), the
    state of the assistant (a pass of the runner that is not late, no STOP file and a launcher that has not given up), the number of
    suppliers and the test mode."""
    settings = made(supplier_lead_times={"S01": 10, "S02": 5}, supplier_emails={"S03": "s03@example.com"}, review_suppliers=[],
                    messages_off_suppliers=[])
    assert rail_facts(settings, assistant()) == {"mailbox": "connected", "exact_set": 0, "exact_total": 3, "assistant": "running",
                                                 "supplier_count": 3, "test_mode": False}
    assert rail_facts(settings, assistant("unread"))["mailbox"] == "connected"
    assert rail_facts(settings, assistant("pending"))["mailbox"] == "not_connected"
    assert rail_facts(settings, assistant("off"))["mailbox"] == "no_mailbox"
    assert rail_facts(settings, assistant("read", lapsed=NOW))["mailbox"] == "lapsed"
    for stopped in ({"late": True}, {"stopped": True}, {"given_up": True}):
        assert rail_facts(settings, assistant(**stopped))["assistant"] == "stopped", stopped
    # an assistant that has not made a pass yet is "Staat stil", in the tone of a problem, as the strip of "Beoordelen" counts it
    # among its problems (no_pass_ever of aid/review/status.py)
    assert rail_facts(settings, assistant(late=True)._replace(last_pass=None))["assistant"] == "stopped"
    unknown = rail_facts(settings, None)
    assert (unknown["mailbox"], unknown["assistant"]) == ("unknown", "unknown")
    full = made(po_layout=ANDERS_LAYOUT, export_columns=EXPORT_COLUMNS, article_columns={"item_code": "Artikel", "price": "Prijs"},
                    test_mode=True)
    assert (rail_facts(full, assistant())["exact_set"], rail_facts(full, assistant())["test_mode"]) == (3, True)
    assert rail_facts(made(export_columns=EXPORT_COLUMNS), assistant())["exact_set"] == 1


# --- the page ---

def handler(page, name: str):
    """The first function of that name bound on the page (rail_filled is bound once with its triggers and once after each save)."""
    return fns_named(page, name)[0].fn


def fns_named(page, name: str) -> list:
    return [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]


def blocks_with(page, elem_id: str) -> list:
    return [block for block in page.blocks.values() if getattr(block, "elem_id", None) == elem_id]


def test_the_rail_style_is_filled_on_load_select_language_and_timer(tmp_path, madeup_out):
    """One new handler, rail_filled, fills the hidden style element of the head (settings-rail-style) and the chip of the test mode
    (test-mode-chip): when the page loads, when the settings tab is chosen, at the language switch (without the queue, as the other
    relabels) and at the page's timer, and after each save of the mailbox, of a part of Exact and of the test mode's switch, and
    after a supplier is saved or removed (the count beside "Leveranciers"). It takes the language only."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out)
    nl = STRINGS["nl"]
    [style] = blocks_with(page, "settings-rail-style")
    [chip] = blocks_with(page, "test-mode-chip")
    [head] = blocks_with(page, "page-head")
    assert isinstance(style, gr.HTML) and isinstance(chip, gr.HTML) and style.parent is head and chip.parent is head
    assert style.visible == "hidden" and chip.visible is False
    language = fns_named(page, "review_texts")[0].inputs[0]
    [settings_tab] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == nl["settings_tab"]]
    [timer] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    filled = fns_named(page, "rail_filled")
    [first] = [f for f in filled if f.targets != [(None, "then")]]
    assert sorted(first.targets, key=str) == sorted([(page._id, "load"), (settings_tab._id, "select"), (language._id, "change"),
                                                    (timer._id, "tick")], key=str)
    for f in filled:
        assert f.inputs == [language] and f.outputs == [style, chip] and f.queue is False and f.show_progress == "hidden"
    after = {getattr(page.fns[f.trigger_after].fn, "__name__", "") for f in filled if f.targets == [(None, "then")]}
    after -= {"extra_number_saved", "extra_lines_saved", "extra_sub_saved"}        # rows of settings that the class gets at the merge
    assert after == {"save_settings", "sign_in_browser", "sign_in_code", "sign_out", "exact_saved", "exact_numbers_saved", "export_saved",
                     "articles_saved", "test_mode_saved", "save_supplier", "remove_supplier", "extra_tick_saved", "extras_holidays_saved", "help_contact_saved",
                     "advised_pressed", "advised_put_back"}


def test_rail_filled_gives_the_style_and_the_chip(tmp_path, madeup_out):
    """The handler reads the settings file and the files of the assistant, as the page does: the count of the suppliers, the state
    words in the page's language and the chip while the test mode is on."""
    path, page, _ = tab(tmp_path, madeup_out, supplier_lead_times={"S01": 10, "S02": 4}, test_mode=True)
    style, chip = handler(page, "rail_filled")("nl")
    assert style.startswith("<style>") and '--ia-rail-count: "2";' in style and '"Bewaakte map"' in style
    assert '"Nog niet ingesteld"' in style and '"Dagelijks"' in style
    assert chip["visible"] is True and "Proefstand aan" in chip["value"]
    style, chip = handler(page, "rail_filled")("en")
    assert '"Watched folder"' in style and '"Not set yet"' in style and "Test mode on" in chip["value"]
    path.write_text(path.read_text(encoding="utf-8").replace('"test_mode": true', '"test_mode": false'), encoding="utf-8")
    assert handler(page, "rail_filled")("nl")[1]["visible"] is False


def test_the_chip_shows_only_in_the_test_mode(tmp_path, madeup_out):
    """The chip "Proefstand aan" stands in the head on every tab while the test mode is on, and is hidden otherwise; a settings file
    that cannot be read leaves the chip and the rail as the settings in use say, without an error."""
    path, page, _ = tab(tmp_path, madeup_out)
    assert handler(page, "rail_filled")("nl")[1]["visible"] is False
    path.write_text("{ no json", encoding="utf-8")
    style, chip = handler(page, "rail_filled")("nl")
    assert style.startswith("<style>") and chip["visible"] is False


def test_the_five_inner_tabs_stay_in_order_with_their_ids(tmp_path, madeup_out):
    """The rail is the settings' own gr.Tabs, drawn as a column: the six sections keep their ids and order, the tab opens on
    "Uw regels", and the list wraps where it has no room rather than moving sections into the page library's menu."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out)
    [sections] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and block.elem_id == "settings-sections"]
    assert [child.id for child in sections.children] == list(TABS) and sections.selected == "regels"
    assert sections.overflow_behavior == "wrap"


def test_the_tab_without_settings_file_still_shows_its_line(tmp_path, madeup_out):
    """On a public link and without a settings file the tab shows its one line as today: the head still holds the empty style
    element and the hidden chip, and nothing fills them."""
    gr = import_gradio()
    shared = tab(tmp_path / "share", madeup_out, share=True)[1]
    without = build_app(deps(tmp_path / "nofile", madeup_out))
    for other in (shared, without):
        [settings] = [block for block in other.blocks.values() if isinstance(block, gr.Tab) and block.label == STRINGS["nl"]["settings_tab"]]
        assert [type(child).__name__ for child in settings.children] == ["Markdown"]
        assert fns_named(other, "rail_filled") == []
        [style] = blocks_with(other, "settings-rail-style")
        [chip] = blocks_with(other, "test-mode-chip")
        assert style.value == "" and chip.visible is False


# --- the style rules and the keyboard ---

def test_rail_css_is_written_in_style_variables_under_the_bans():
    """The rules of the bar and the rail name colours, corners and shadows only as --ia-* variables, so that a look restyles them;
    they hold no hex colour, no !important, no overflow: hidden, no clip-path, no prefers-color-scheme and no address."""
    css = look.RAIL_CSS
    assert css.strip() and css in look.PAGE_CSS
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", re.sub(r"#[a-z][\w-]*", "", css))
    for banned in ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http", "url(", "rgb(", "rgba("):
        assert banned not in css, banned
    assert "grid-template-columns: 264px minmax(0, 1fr)" in css and "grid-template-columns: 240px minmax(0, 1fr)" in css
    assert "max-width: 760px" in css and "height: 56px" in css
    assert "content: var(--ia-rail-group) / \"\"" in css and "content: var(--ia-rail-state)" in css
    for selector in re.findall(r"^([^{}@/\n][^{}\n]*)\{", css, re.M):
        for part in selector.split(","):
            assert re.match(r"\s*(#settings-sections|\.page-tabs|#page-head|#test-mode-chip|\.ia-chip)", part), part


def gradio_container_steps() -> dict[int, int]:
    """The widths at which the page library widens its page (min-width of the window: max-width of the page), from its own style
    sheet."""
    gr = import_gradio()
    assets = Path(gr.__file__).parent / "templates" / "frontend" / "assets"
    steps = {}
    for sheet in assets.glob("*.css"):
        for width, cap in re.findall(r"@media \(width>=(\d+)px\)\{\.fillable[.\w-]*:not\(\.fill_width\)\{max-width:(\d+)px\}",
                                     sheet.read_text(encoding="utf-8")):
            steps[int(width)] = int(cap)
    return steps


def test_the_page_tabs_take_their_own_row_below_the_page_librarys_1280_step():
    """Below a window of 1280 px the page library holds the page to 1024 px, where the bar has no room for the name, the five page
    tabs (about 600 px in Dutch) and the chip and the switch; so the page tabs take a row of their own below that step, not below
    1240 px, where they were cut between 1240 and 1279 px (second reading of Task 2)."""
    steps = gradio_container_steps()
    assert steps.get(1024) == 1024 and steps.get(1280) == 1280
    css = look.RAIL_CSS
    own_row = re.findall(r"@media \(max-width: ([\d.]+)px\) \{\s*\.page-tabs > \.tab-wrapper \{ height: auto", css)
    assert own_row == ["1279.98"]
    assert "1239.98" not in css


def test_the_bar_box_of_the_page_tabs_ends_with_its_tabs():
    """The list of the page tabs is drawn into the line of the head; its box is as wide as its tabs (at most the room between the
    name and the chips and the switch), so that it never lies over a chip. The room kept on the right holds the chips and the switch in
    the longer language, Dutch, with the gaps of the head, as measured: below 1500 px the test mode's icon (32 px), 8 px, "Hulp"
    (75 px), 12 px and the switch (198 px); from 1500 px the chip with its words (141 px); from 1600 px the whole contact (254 px)."""
    css = look.RAIL_CSS
    assert "width: max-content; max-width: calc(100% - var(--ia-bar-name) - var(--ia-bar-right));" in css
    small, wide, widest = (int(found) for found in re.findall(r"--ia-bar-right: (\d+)px;", css))
    assert small >= 32 + 8 + 75 + 12 + 198 + 12 and wide >= 141 + 8 + 75 + 12 + 198 + 12 and widest >= 141 + 8 + 254 + 12 + 198


def test_page_js_gives_each_tab_list_one_tab_stop_and_arrow_keys():
    """The page library's tabs have no keyboard of their own: each tab is a stop of the Tab key and the arrows do nothing. The load
    script gives the page tabs and the rail one stop each (the chosen tab), moves the focus with the arrows, Home and End, opens a
    tab with Enter or space only (so that an arrow never runs a section's select), and names the rail as a vertical list."""
    js = look.PAGE_JS
    for part in ("ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight", "Home", "End", "aria-orientation", "vertical", "tabIndex",
                 "#settings-sections > .tab-wrapper > [role=\"tablist\"]", ".page-tabs > .tab-wrapper > [role=\"tablist\"]"):
        assert part in js, part
    assert "__RAIL__" not in js and '"Instellingen"' in js and '"Settings"' in js and "http" not in js


def test_page_js_names_the_orientation_each_tab_list_is_drawn_in():
    """Under 1100 px the rail is drawn as a row of tabs above the content, so its aria-orientation follows the direction in which
    the list is drawn (a column is vertical, a row horizontal), read again when the window changes size."""
    js = look.PAGE_JS
    assert "getComputedStyle(list).flexDirection" in js and "addEventListener('resize', tablists)" in js
    assert "'horizontal'], " not in js and "'vertical']]" not in js


def narrow_block(css: str, condition: str) -> str:
    """The body of the @media rule of a style sheet with that condition."""
    start = css.index(f"@media {condition} {{")
    return css[start:css.index("\n}\n", start)]


def test_at_200_percent_the_page_tabs_and_the_rail_take_one_row_each():
    """At 200 percent zoom of a window of 1366 px (a window of 683 by 384 CSS px) the gate of Task 8 found no content on the first
    screen of a settings section: the head, the page tabs on two rows and the rail as a box of two rows of tabs stood above it, and
    the panel began at 380 px. Below 1100 px the rail is now one row of tabs that scrolls sideways when it has no room, in a box of
    little padding, close to the content; the page tabs stay one row below 1280 px, also scrolling sideways when they have no room,
    with a little room inside the list for the focus ring, and narrower pills below 1100 px; the page's tab has less room above it."""
    own_row = narrow_block(look.RAIL_CSS, "(max-width: 1279.98px)")
    assert ".page-tabs > .tab-wrapper > .tab-container { height: auto; flex-wrap: nowrap; overflow-x: auto;" in own_row
    assert "flex-wrap: wrap" not in own_row
    narrow = narrow_block(look.RAIL_CSS, "(max-width: 1099.98px)")
    assert re.search(r"#settings-sections > \.tab-wrapper \{ position: static; max-height: none; margin: 0; padding: 4px; "
                     r"overflow-x: auto; [^}]*\}", narrow)
    assert '#settings-sections > .tab-wrapper > [role="tablist"] { flex-direction: row; flex-wrap: nowrap; }' in narrow
    tab = re.search(r'#settings-sections > \.tab-wrapper > \[role="tablist"\] > \[role="tab"\] \{([^}]*)\}', narrow)[1]
    assert "flex: none;" in tab and "white-space: nowrap;" in tab and "padding: 6px 12px;" in tab
    assert "#settings-sections { grid-template-columns: minmax(0, 1fr); gap: 8px; }" in narrow
    assert '.page-tabs > .tab-wrapper > .tab-container [role="tab"] { padding: 0 10px; }' in narrow
    assert ".page-tabs > .tabitem { padding-top: 12px; }" in narrow
    assert "flex-wrap: wrap" not in narrow


# --- a section opens at its top ---

def in_a_browser(tmp_path, content: str, script: str, steps: str):
    """What `steps` (statements of a browser test that fill `seen`) give on a page of `content` on which `script` ran; skipped where
    there is no browser tooling."""
    if shutil.which("node") is None or not Path("/opt/node-tools/node_modules/playwright").is_dir():
        pytest.skip("no browser tooling here")
    file = tmp_path / "steps.js"
    file.write_text("""const { chromium } = require('/opt/node-tools/node_modules/playwright');
(async () => {
  const browser = await chromium.launch(); const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
  const seen = [];
  await page.setContent(%s); await page.evaluate(%s);
  %s
  console.log(JSON.stringify(seen)); await browser.close();
})();
""" % (json.dumps(content), json.dumps(script), steps), encoding="utf-8")
    done = subprocess.run(["node", str(file)], capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def test_another_section_of_the_settings_opens_at_its_top(tmp_path):
    """Far down in a long section the rail stays in view; a press on another section brings the page back to the top of the settings, so
    that the new section is read from its first line. A press on the section that is open, and a press while the top is in view, move
    nothing."""
    assert rail.SECTION_TOP_JS in look.PAGE_JS
    content = ("<style>body { margin: 0 }</style><div style='height: 60px'></div><div id='settings-sections'><div class='tab-wrapper' style='position: sticky; top: 16px'><div role='tablist'>"
               "<button role='tab' aria-selected='true' id='one'>Uw regels</button><button role='tab' aria-selected='false' id='two'>Extra functies</button>"
               "</div></div><div style='height: 4000px'></div></div>")
    steps = """const at = () => page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(Math.round(scrollY))))));
  await page.evaluate(() => scrollTo(0, 1500)); await page.click('#one'); seen.push(await at());
  await page.click('#two'); seen.push(await at());
  await page.evaluate(() => scrollTo(0, 20)); await page.click('#two'); seen.push(await at());"""
    assert in_a_browser(tmp_path, content, rail.SECTION_TOP_JS, steps) == [1500, 60, 20]


def test_the_two_buttons_of_the_state_section_stay_on_one_line():
    """"Hulpbestand maken" and "Zelftest starten" are as wide as their words."""
    [rule] = re.findall(r"#selftest-button, #support-button \{([^}]*)\}", look.PAGE_CSS)
    assert "white-space: nowrap" in rule and "width: auto" in rule
