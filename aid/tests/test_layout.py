"""Tests of the layout of round 3 (design of 22 December 2026, section 5): the parts every tab is made of (aid/review/layout.py), their
style rules, the skeleton with the bar at the left, the bar's script and its foot, and how each view of the build joins the page."""
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from html import escape
from pathlib import Path

import pytest

from aid.review import layout, look, looks, rows, start_page, view_lists
from aid.review import status as aid_status
from aid.review import page as review_page
from aid.review.i18n import STRINGS
from aid.review.page import build_app, import_gradio
from aid.review.rail import rail_marks
from aid.tests.conftest import deps
from aid.tests.css_rules import blocks, check_bans, rule, selectors
from aid.tests.test_settings_tab import SIX, tab

COLUMN = ".column:has(> #page-head)"
PAGE_TAB = '.page-tabs > .tab-wrapper > .tab-container > [role="tab"]'
LOW, NARROW, ONE_ROW = "(max-height: 679.98px)", "(max-width: 1099.98px)", "(max-width: 559.98px)"
ZOOMED = "(max-height: 439.98px) and (min-width: 560px)"


def _spans(key: str, **values) -> str:
    return "".join(f'<span lang="{language}">{escape(words[key].format(**values))}</span>' for language, words in STRINGS.items())


# --- the words in both languages ---

def test_both_holds_a_text_in_each_language():
    """A text stands in the page in both languages, each in a span that names its language, so that the language switch asks the
    server for nothing; the style rules show the one of the page (.ia-both of aid/review/look.py)."""
    assert layout.both("settings_tab") == _spans("settings_tab")
    assert layout.both("chip:review", n=3) == _spans("chip:review", n=3)
    assert set(re.findall(r'<span lang="(\w+)">', layout.both("settings_tab"))) == set(STRINGS)


def test_both_escapes_and_takes_a_value_per_language():
    """A value is text and is escaped with its sentence; a value that differs per language is given as a dictionary."""
    found = layout.both("chip:review", n="<b>&")
    assert "<b>" not in found and "&lt;b&gt;&amp;" in found
    found = layout.both("chip:review", n={"nl": "een", "en": "one"})
    assert escape(STRINGS["nl"]["chip:review"].format(n="een")) in found and escape(STRINGS["en"]["chip:review"].format(n="one")) in found
    assert STRINGS["nl"]["chip:review"].format(n="one") not in found
    with pytest.raises(KeyError):
        layout.both("no_such_text")


# --- the parts ---

@pytest.mark.parametrize("tone", rows.ROW_TONES)
def test_a_state_is_an_icon_with_words(tone):
    """No colour alone: a line and a word of a state carry the icon of their tone; "quiet" is a word without a tone."""
    line, word = layout.state_line(tone, "Tekst"), layout.word(tone, "Tekst")
    assert line == f'<p class="ia-state tone-{tone}">{rows.ICONS[tone]}<span>Tekst</span></p>'
    assert word == f'<span class="ia-word tone-{tone}">{rows.ICONS[tone]}<span>Tekst</span></span>'
    assert layout.word("quiet", "Tekst") == '<span class="ia-word">Tekst</span>'
    for wrong in (layout.state_line, layout.word, layout.notice):
        with pytest.raises(ValueError):
            wrong("rood", "Tekst")


def test_the_head_holds_title_state_and_actions():
    """The same head on every tab: the title, the line of the state under it, the actions at the right; no empty part."""
    whole = layout.head("Titel", layout.state_line("done", "Goed"), layout.button("Doen", act="doe", kind="primary"))
    assert whole.startswith('<header class="ia-head"><div class="ia-head-text"><h2>Titel</h2><p class="ia-state tone-done">')
    assert whole.endswith('<div class="ia-acts"><button type="button" class="ia-btn is-primary" data-act="doe">Doen</button></div></header>')
    assert layout.head("Titel") == '<header class="ia-head"><div class="ia-head-text"><h2>Titel</h2></div></header>'


def test_buttons_and_links_name_what_they_do():
    """A button of the page's own HTML carries its action as data (data-act, or data-ia-go for a place of the page) and never an
    address; its kinds are those of the style rules."""
    assert layout.button("Test", act="test") == '<button type="button" class="ia-btn" data-act="test">Test</button>'
    assert layout.button("Weg", act="weg", kind="danger", disabled=True) == (
        '<button type="button" class="ia-btn is-danger" data-act="weg" disabled>Weg</button>')
    assert layout.link("Openen", go="exact") == (
        f'<button type="button" class="ia-go" data-ia-go="exact"><span>Openen</span>{rows.ICONS["chevron"]}</button>')
    assert layout.back("Terug", act="terug") == (
        f'<button type="button" class="ia-back" data-act="terug">{rows.ICONS["back"]}<span>Terug</span></button>')
    assert layout.button("Zoek", act='x" onclick="y') == '<button type="button" class="ia-btn" data-act="x&quot; onclick=&quot;y">Zoek</button>'
    with pytest.raises(ValueError):
        layout.button("Test", act="test", kind="groot")
    with pytest.raises(ValueError):
        layout.link("Openen")


def test_what_ends_in_an_attribute_is_escaped():
    """The words of a part are already safe; a value that it puts in an attribute, such as the name of a supplier as the value of a
    row, is escaped by the part itself, so that a name with marks in it stays the value and nothing more."""
    name = 'A&B "><b onclick="x">'
    held = 'A&amp;B &quot;&gt;&lt;b onclick=&quot;x&quot;&gt;'
    assert f' data-value="{held}">' in layout.item(("A&amp;B", ""), value=name)
    assert f' data-ia-go="{held}">' in layout.link("Openen", go=name) and f' data-act="{held}">' in layout.link("Openen", act=name)
    assert f' data-step="{held}">' in layout.step_line(name, 1, "Lezen")


def test_a_fact_is_one_row():
    """What it is, how it stands and the one thing to do, in one row; the icon is that of the tone or one of the page's shapes."""
    row = layout.fact("mail", "Postvak", "De assistent leest een map.", layout.word("done", "Verbonden"), layout.link("Wijzigen", act="w"))
    assert row.startswith(f'<div class="ia-fact">{layout.ICONS["mail"]}<div class="ia-fact-what"><b>Postvak</b><span>De assistent leest een map.</span></div>')
    assert '<div class="ia-fact-how"><span class="ia-word tone-done">' in row and row.endswith("</button></div></div>")
    assert layout.fact("done", "Postvak", "", "Verbonden").startswith(f'<div class="ia-fact tone-done">{rows.ICONS["done"]}')
    assert layout.facts([row, row]) == f'<div class="ia-facts">{row}{row}</div>'


def test_a_notice_says_what_and_where_to_go():
    """A notice has the icon and the ground of its tone, words in bold, a sentence and at most one link; a verdict is the large one
    on top of a page."""
    found = layout.notice("problem", "De assistent staat stil.", "Er komen geen zaken binnen.", layout.link("Stand openen", go="assistent"))
    assert found.startswith(f'<div class="ia-notice tone-problem">{rows.ICONS["problem"]}<p><b>De assistent staat stil.</b> Er komen geen zaken binnen.</p>')
    assert found.endswith("</button></div>")
    large = layout.notice("problem", "De assistent staat stil.", "Er komen geen zaken binnen.", large=True)
    assert large.startswith('<div class="ia-notice is-large tone-problem">')


def test_a_step_line_shows_its_number_or_its_result():
    """The line of a step (a number, its name, and once it is done its result with the ways back) is one piece of HTML for each state:
    which of them shows is told by data-state on the step around it, so that a press needs no answer of the server."""
    line = layout.step_line("app", 1, "App-registratie", "Nummers opgeslagen", layout.link("Wijzigen", act="edit:app"))
    assert line.startswith('<div class="ia-stair-line" data-step="app"><i class="ia-stair-no" aria-hidden="true"><b>1</b>')
    assert '<span class="ia-stair-open">App-registratie</span><span class="ia-stair-done">Nummers opgeslagen</span>' in line
    assert line.endswith("</button></span></div>") and rows.ICONS["check"] in line
    assert '<span class="ia-stair-done">App-registratie</span>' in layout.step_line("app", 1, "App-registratie")
    assert '<span class="ia-stair-name"><span class="ia-sr">1. </span>' in line      # the disc is drawn only, and texts name a step by its number


def test_a_row_of_the_list_is_a_button_of_two_lines():
    """A row of a list: two lines of a left and a right part, the chosen one marked for a screen reader too."""
    row = layout.item(("<b>250109</b>", "prijs"), ("S09", "22-12"), value="case:1", chosen=True)
    assert row == ('<button type="button" class="ia-item" data-value="case:1" aria-current="true"><span class="ia-item-a"><span><b>250109</b></span>'
                   '<span>prijs</span></span><span class="ia-item-b"><span>S09</span><span>22-12</span></span></button>')
    assert layout.item(("Alle zaken", "22"), value="all") == ('<button type="button" class="ia-item is-one" data-value="all"><span class="ia-item-a">'
                                                               '<span>Alle zaken</span><span>22</span></span></button>')
    assert layout.group("Ter beoordeling", 9) == '<h3 class="ia-group"><span>Ter beoordeling</span><span>9</span></h3>'


# --- the skeleton ---

def test_the_bar_stands_at_the_left_over_the_height_of_the_window():
    """Design section 5: the page is a grid of the window's height. The bar of 84 px stands at the left from top to foot: the mark, the
    six tabs, the state of the assistant, who helps and the language, under each other; the open tab takes all the rest. The page library's head
    and its gr.Tabs give their children to that grid, so that no component moves."""
    css = layout.SKELETON_CSS
    column = rule(css, COLUMN)
    assert (column["--ia-bar-w"], column["--ia-list-w"], column["--ia-panel-w"], column["--ia-day-w"]) == ("84px", "252px", "376px", "1120px")
    assert (column["display"], column["height"]) == ("grid", "100vh")
    assert column["grid-template-columns"] == "calc(var(--ia-bar-w) + var(--ia-out)) minmax(0, 1fr)"
    assert rule(css, "#page-head")["display"] == rule(css, ".page-tabs")["display"] == "contents"
    ground = rule(css, f"{COLUMN}::before")
    assert (ground["grid-column"], ground["grid-row"], ground["background"]) == ("1", "1 / -1", "var(--ia-bar)")
    places = {"#page-head > .page-title": "1", ".page-tabs > .tab-wrapper": "2", "#bar-foot": "3", "#page-head > #help-chip": "4", "#page-head > .form": "5"}
    assert {selector: rule(css, selector)["grid-row"] for selector in places} == places
    pane = rule(css, ".page-tabs > .tabitem")
    assert (pane["grid-column"], pane["grid-row"], pane["height"], pane["overflow"]) == ("2", "1 / -1", "100vh", "auto")


def test_a_view_is_a_list_and_the_work_beside_it():
    """Design section 5: on every tab the list is 252 px wide (236 px below 1320 px) and scrolls inside itself, and the work beside it
    has the same room round it, so that the title stands on one line on every tab; the settings' own gr.Tabs is such a view."""
    css = layout.SKELETON_CSS
    for view, listed, work in ((".ia-view", ".ia-list", ".ia-work"),
                               ("#settings-sections", "#settings-sections > .tab-wrapper", "#settings-sections > .tabitem")):
        assert rule(css, view)["grid-template-columns"] == "var(--ia-list-w) minmax(0, 1fr)"
        assert rule(css, listed)["overflow-y"] == "auto" and rule(css, listed)["background"] == "var(--ia-list)"
        assert rule(css, work)["padding"] == "18px 40px 26px" and rule(css, work)["overflow"] == "auto"
    assert rule(css, COLUMN, "(max-width: 1319.98px)") == {"--ia-list-w": "236px", "--ia-panel-w": "360px"}
    # a wide window gives the list and the points of a case more room, and the documents never less than they had
    assert rule(css, COLUMN, "(min-width: 1700px)") == {"--ia-list-w": "300px", "--ia-panel-w": "clamp(376px, calc(100vw - 1344px), 560px)"}
    # two widths, by kind: a form and rows of facts, and the tables of each day (--ia-day-w), whose right edge is the same on every tab
    assert rule(css, ".ia-fit")["max-width"] == "960px"


def test_a_low_and_a_narrow_window_keep_the_bar():
    """Design section 11. In a window lower than 680 px, and so at 200 percent zoom, the bar is 76 px wide and its tabs 40 px high, so
    that the six tabs, the three signs and the language fit; below 1100 px the list stands above the work and the open tab scrolls, not the
    page; below 560 px the bar is one row at the top."""
    css = layout.SKELETON_CSS
    assert rule(css, COLUMN, LOW)["--ia-bar-w"] == "76px" and rule(css, PAGE_TAB, LOW)["min-height"] == "40px"
    for view in (".ia-view", "#settings-sections"):
        assert rule(css, view, NARROW)["grid-template-columns"] == "minmax(0, 1fr)"
    # the ground of the page does not show under a section that is shorter than the window
    assert rule(css, "#settings-sections", NARROW)["min-height"] == rule(css, ".ia-view.ia-single", NARROW)["min-height"] == "100%"
    assert rule(css, "#settings-sections", NARROW)["grid-template-rows"] == rule(view_lists.CSS, "#pricelist-view-row", NARROW)["grid-template-rows"] == "auto 1fr"
    assert rule(css, ".ia-list", NARROW)["max-height"] == "40vh"
    # the list of the settings is a row of names there: it scrolls sideways to the last one, which the rule of the list at the left forbids
    assert rule(css, "#settings-sections > .tab-wrapper", NARROW) == {"overflow-x": "auto"}
    assert rule(css, COLUMN, ONE_ROW)["grid-template-rows"] == "48px minmax(0, 1fr)"
    assert rule(css, ".page-tabs > .tab-wrapper > .tab-container", ONE_ROW)["flex-direction"] == "row"
    assert [head for head, body in blocks(css)[NARROW] if head == COLUMN and "height" in body] == []     # the window keeps its frame


def test_the_bar_at_200_percent_holds_six_tabs_three_signs_and_the_language():
    """A window of 1366 x 768 at a zoom of 200 percent is 683 x 384: the mark gives its room (its name stays for a screen reader) and the
    tabs are as high as their words, so that the six tabs, the state, "Proefstand", "Hulp" and the language stand in it without scrolling;
    "In Exact invoeren" takes two lines. A pane of a glass look keeps up to 4 px above and under the bar."""
    css = layout.SKELETON_CSS
    low, sign, mark = rule(css, PAGE_TAB, LOW), rule(css, ".ia-sig", LOW), rule(css, "#page-head > .page-title", ZOOMED)
    tab_rule = rule(css, PAGE_TAB, ZOOMED)
    pad, least, gap, line = int(tab_rule["padding"].split("px")[0]), int(tab_rule["min-height"][:-2]), int(low["gap"][:-2]), int(low["line-height"][:-2])
    tabs = sum(max(least, 18 + gap + lines * line + 2 * pad) for lines in (1, 2, 1, 1, 1, 1))
    signs = 3 * (14 + int(sign["gap"][:-2]) + int(sign["line-height"][:-2]) + 2 * int(sign["padding"][:-2]))
    assert mark["height"] == "0" and least >= 24
    assert 2 + tabs + 2 + signs + (2 + 26 + 4) + 2 * 4 <= 384


@pytest.mark.parametrize("media", ("", LOW), ids=("a window of any height", "a low window"))
def test_no_name_in_the_bar_breaks_before_its_last_letter(media):
    """The longest word of the bar, "Instellingen", is 67 px wide in the bold letter of a chosen tab ("Inter", the widest of the faces
    the page may get). Each look leaves it that room: in a glass look, whose tabs stand free of the edges of the bar, and in a low
    window, whose bar is narrower, as well."""
    css = layout.SKELETON_CSS
    tab_rule, bar = rule(css, PAGE_TAB, media), rule(css, COLUMN, media)["--ia-bar-w"]
    beside = tab_rule["padding"].split()[1]
    # how much narrower than the bar a tab is, in times the inset of the look, and so half of that beside it at either side
    narrower = {("calc(100% - 2 * var(--ia-tab-in, 0px))", "0 var(--ia-tab-in, 0px)"): 2,
                ("calc(100% - var(--ia-tab-in, 0px))", "0 calc(var(--ia-tab-in, 0px) / 2)"): 1}[tab_rule["width"], tab_rule["margin"]]
    for look_id in looks.LOOKS:
        inset = looks.LOOK_TOKENS.get(look_id, {}).get("--ia-tab-in") or rule(look.PAGE_CSS, ":root")["--ia-tab-in"]
        room = float(bar[:-2]) - narrower * float(inset[:-2]) - 2 * float(beside[:-2])
        assert room >= 68, (look_id, room)


def test_the_bar_in_one_row_shows_every_tab():
    """Below 560 px the bar is one row of 48 px: the mark, the six icons, the state and the language stand on one line, and the icons
    become narrower before one of them is out of view. Below 410 px, where they would be too narrow, the mark gives its room; its name
    stays for a screen reader."""
    css, tight = layout.SKELETON_CSS, "(max-width: 409.98px)"
    tab = rule(css, PAGE_TAB, ONE_ROW)
    assert (tab["flex"], tab["min-width"], tab["padding"], tab["line-height"]) == ("0 1 44px", "0", "0", "0")
    for part in ("#page-head > .page-title", "#bar-foot", "#page-head > .form"):
        assert rule(css, part, ONE_ROW)["align-self"] == "center", part
    assert rule(css, "#page-head > .page-title", tight) == {"width": "0", "margin": "0"}
    badge = rule(css, f"{PAGE_TAB}::after", ONE_ROW)
    assert (badge["left"], badge["right"], badge["transform"]) == ("auto", "2px", "none")
    order = list(blocks(css))
    assert order.index(LOW) < order.index(NARROW) < order.index(ONE_ROW) < order.index(tight)
    room = 6 * 24 + 2 * 30 + 30 + 76                     # six icons, each wide enough to press, the state, the test mode, who helps, the language
    assert room <= 320                                   # the width of a window of 1280 px at a zoom of 400 percent


def test_a_long_count_stays_inside_its_tab():
    """A tab cuts what stands out of it (the page library says so), and half a count is another count: a badge that would reach over
    the edge of its tab moves to the left, over the icon, by its own width."""
    badge = rule(layout.SKELETON_CSS, f"{PAGE_TAB}::after")
    assert badge["left"] == "calc(50% + 7px)" and badge["width"] == "auto"
    assert badge["transform"] == "translateX(min(0px, calc(var(--ia-bar-w) / 2 - var(--ia-tab-in, 0px) - 9px - 100%)))"


def test_the_ring_of_the_focus_in_the_bar_has_the_colour_of_the_bar_and_stands_inside():
    """The ring of the page is made for a white ground and stands outside its part. A tab cuts what stands out of it, and the signs of
    the foot stand against each other, so in the bar the ring stands inside, in a colour that shows on the bar of the look."""
    for part in (f"{PAGE_TAB}:focus-visible", ".ia-sig:focus-visible"):
        assert rule(layout.SKELETON_CSS, part) == {"outline": "2px solid var(--ia-bar-ring)", "outline-offset": "-3px"}, part


def test_larger_text_stays_whole_in_the_bar():
    """With a larger text and no zoom (a browser's own setting) the bar stays as wide as it is: a name that no longer fits goes on on
    the next line, since a tab cuts what stands out of it, and the badge grows with its count. The words are as wide as their tab for
    that, not as wide as their longest word, which would then never break."""
    css = layout.SKELETON_CSS
    for part, icon in ((PAGE_TAB, f"{PAGE_TAB}::before"), (".ia-sig", ".ia-sig .ia-icon")):
        assert (rule(css, part)["overflow-wrap"], rule(css, part)["align-items"]) == ("break-word", "stretch"), part
        assert rule(css, icon)["align-self"] == "center", icon
    for media, least in (("", "18px"), (LOW, "16px")):
        badge = rule(css, f"{PAGE_TAB}::after", media)
        assert badge["min-height"] == least == badge["line-height"], media
    assert rule(css, f"{PAGE_TAB}::after")["height"] == "auto" and "height" not in badge     # or the page library's 2 px come back at the chosen tab


def test_every_tab_has_its_icon_and_its_name(tmp_path, madeup_out):
    """The six tabs of the page, each with an icon of its own, drawn as a mask in the colour of its words, and its name in both
    languages; the ids are those of the page's own tabs."""
    gr = import_gradio()
    page = build_app(deps(tmp_path, madeup_out))
    [tabs] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and "page-tabs" in (block.elem_classes or [])]
    ids = [child.id for child in tabs.children if isinstance(child, gr.Tab)]
    assert ids == list(layout.BAR_SHAPES) == list(layout.TAB_WORDS)
    for tab_id, key in layout.TAB_WORDS.items():
        icon = rule(layout.SKELETON_CSS, f'.page-tabs > .tab-wrapper [data-tab-id="{tab_id}"]')["--ia-bar-icon"]
        assert icon.startswith('url("data:image/svg+xml,') and STRINGS["nl"][key] and STRINGS["en"][key]
    assert len(set(layout.BAR_SHAPES.values())) == 6
    [head] = [block for block in page.blocks.values() if isinstance(block, gr.Row) and block.elem_id == "page-head"]
    assert head.parent is tabs.parent                      # the bar stands beside every tab, in none of them
    assert "current" in rule(layout.SKELETON_CSS, f"{PAGE_TAB}::before")["background"]


def test_the_mark_keeps_its_four_corners():
    """The page library clips what stands in the block of the mark (it writes overflow: auto on the block itself) to the corners of a
    block of the theme, 12 px, which are rounder than those of the mark in the look "Standaard": so the block has none."""
    assert rule(layout.SKELETON_CSS, "#page-head > .page-title")["border-radius"] == "0"


def test_the_language_switch_is_one_rounded_control_with_a_whole_ring():
    """The chosen half of the switch follows the corners of the control, at the left for NL and at the right for EN. The page library
    clips this block too (overflow: auto on the block itself), so that the block keeps the room the ring of a half takes round it."""
    css, half = layout.SKELETON_CSS, "calc(var(--ia-radius-s) - 1px)"
    assert rule(css, ".block.language-switch .wrap:not(.hide)")["border"].startswith("1px ")
    assert rule(css, ".block.language-switch label:nth-of-type(1)")["border-radius"] == f"{half} 0 0 {half}"
    assert rule(css, ".block.language-switch label:nth-of-type(2)")["border-radius"] == f"0 {half} {half} 0"
    ring, switch = rule(css, ".block.language-switch label:has(input:focus-visible)"), rule(css, ".block.language-switch")
    room = int(ring["outline"].split("px")[0]) + int(ring["outline-offset"].removesuffix("px"))
    assert (switch["margin"], switch["padding"], switch["flex"]) == (f"-{room}px", f"{room}px", f"0 0 calc(100% + {2 * room}px)")


# --- the style rules of the parts ---

def test_the_work_scrolls_inside_itself():
    """Design section 5: the work is as high as the window and scrolls in it. A column of the page library in a row of it wraps (the
    library says so), so that what does not fit in the height would stand beside the rest: the work does not wrap, and a block of the
    library, which cuts what is higher than itself, keeps its height there."""
    skeleton = layout.SKELETON_CSS
    assert rule(skeleton, ".ia-work")["flex-wrap"] == "nowrap" and rule(skeleton, ".ia-work > .block")["flex-shrink"] == "0"


def test_the_page_prints_whole_and_without_the_bar():
    """On the screen the page is as high as the window and each part of it scrolls inside itself. On paper nothing scrolls: every part
    is as high as what it holds, whatever its own rules say, and the bar, which leads nowhere on paper, stays away."""
    css = layout.SKELETON_CSS
    assert rule(css, COLUMN, "print") == {"display": "block", "height": "auto"}
    for part in (f"{COLUMN}::before", "#page-head > *", ".page-tabs > .tab-wrapper"):
        assert rule(css, part, "print")["display"] == "none", part
    assert rule(css, ".page-tabs > .tabitem", "print") == {"height": "auto", "padding": "0", "overflow": "visible"}
    inside = ".page-tabs > .tabitem div:not(#ia-a):not(#ia-b):not(#ia-c)"      # outweighs a rule that names its part by an id or two
    assert rule(css, inside, "print") == {"height": "auto", "min-height": "auto", "max-height": "none", "overflow": "visible"}
    order = list(blocks(css))
    assert order.index("print") > order.index(ONE_ROW)      # a sheet of paper is a narrow window, whose rules it follows and then these


def test_a_button_that_cannot_be_used_is_grey_whatever_its_kind():
    """Each kind of button that has a colour of its own loses it while the button cannot be used, on the page's own buttons and on
    those of the page library in the work, and does not take it back under the mouse."""
    listed = [(selector, body) for head, body in blocks(layout.PARTS_CSS)[""] for selector in selectors(head)]
    coloured = {selector for selector, body in listed if "color" in body and re.search(r"\.is-(primary|quiet|danger)$", selector)}
    assert {".ia-btn.is-primary", ".ia-btn.is-quiet", ".ia-btn.is-danger", ".ia-work button.is-quiet", ".ia-work button.is-danger"} <= coloured
    for selector in coloured:
        [at] = [at for at, (head, _) in enumerate(listed) if head == f"{selector}:disabled"]
        assert listed[at][1]["color"] == "var(--ia-muted)" and listed[at][1]["text-decoration"] == "none"
        assert all(earlier < at for earlier, (head, _) in enumerate(listed) if head == f"{selector}:hover")


def test_a_long_name_breaks_inside_its_row():
    """A name that is one long word, as that of a file or an address, breaks inside a row of the list and a row of facts, instead of
    pushing the rest out of view; the word at the right of a row, a state or a date, stays on one line."""
    css = layout.PARTS_CSS
    for line in (".ia-item-a", ".ia-item-b"):
        name, right = rule(css, f"{line} > span:first-child"), rule(css, f"{line} > span + span")
        assert (name["min-width"], name["overflow-wrap"]) == ("0", "break-word")
        assert (right["flex"], right["max-width"], right["text-align"]) == ("none", "70%", "right")
    how = rule(css, ".ia-fact-how")
    assert (how["min-width"], how["overflow-wrap"]) == ("0", "break-word")
    # a state in it is a box of its own, which is never wider than the row leaves it, nor are its words
    assert rule(css, ".ia-fact-how > .ia-word") == {"max-width": "100%"} and rule(css, ".ia-fact-how > .ia-word > span") == {"min-width": "0"}
    assert rule(css, '.ia-fact-how > .ia-word:not([class*="tone-"])') == {"display": "inline"}
    assert rule(css, ".ia-tick .label-text")["overflow-wrap"] == "break-word"
    assert rule(css, ".ia-table .ia-end-num")["white-space"] == "nowrap"


def test_the_ring_of_a_field_is_whole_and_a_press_is_24_px_high():
    """The page library cuts what stands out of the block of a radio and of a checkbox (it writes overflow: auto on the block itself),
    so these blocks keep the room that the ring of the focus takes round them, and lie that much further out: nothing moves. What is
    pressed is at least 24 px high, with its line of 20 px."""
    css = layout.PARTS_CSS
    ring, wrap = rule(css, ".ia-seg > .wrap > label:has(input:focus-visible)"), rule(css, ".ia-seg > .wrap:not(.hide)")
    out = int(ring["outline"].split("px")[0]) + int(ring["outline-offset"].removesuffix("px")) - int(wrap["padding"].removesuffix("px"))
    assert rule(css, ".block.ia-seg") == {"margin": f"-{out}px", "padding": f"{out}px"}              # more than .form > .block weighs
    ring = rule(css, '.ia-switch input[type="checkbox"]:focus-visible')
    out = int(ring["outline"].split("px")[0]) + int(ring["outline-offset"].removesuffix("px"))
    assert rule(css, ".block.ia-tick") == {"margin": f"-{out}px", "padding": f"{out}px"} and rule(css, ".ia-tick")["width"] == "auto"
    assert (rule(css, ".ia-back")["margin"], rule(css, ".ia-back")["padding"]) == ("-2px 0 6px", "2px 0")
    label = rule(css, ".ia-tick > label.checkbox-container")
    assert (label["margin"], label["padding"]) == ("-2px 0", "2px 0")


def test_the_fields_of_the_page_library_stand_alike():
    """A choice from a list stands as a field of text does: its label above it, 36 px high, its help under it. The help of a switch
    starts under its words. A choice in one row stands at the left. A field inside a sentence stands in the row of its words, and the
    number in it on one line."""
    css = layout.PARTS_CSS
    assert rule(css, ".ia-fields .block > .container") == {"display": "flex", "flex-direction": "column"}
    assert rule(css, ".ia-fields .info-text")["order"] == "3"
    wrap, field = rule(css, ".ia-fields .wrap-inner"), rule(css, '.ia-fields .wrap-inner input:not([type="checkbox"]):not([type="radio"])')
    assert (wrap["min-height"], field["min-height"], field["margin"]) == ("34px", "34px", "0")        # and an edge of 1 px round it
    box, gap = rule(css, '.ia-switch input[type="checkbox"]')["width"], rule(css, ".ia-tick > label.checkbox-container")["gap"]
    assert int(rule(css, ".ia-switch .info-text")["margin-left"].removesuffix("px")) == int(box.removesuffix("px")) + int(gap.removesuffix("px"))
    assert "auto" not in rule(css, ".block.ia-seg")["margin"]
    assert rule(css, ".form:has(> .ia-inline)") == {"display": "contents"}
    for width in ("is-number", "is-amount"):
        assert rule(css, f".ia-inline.{width} textarea")["white-space"] == "pre"


def test_what_is_chosen_or_on_shows_in_the_contrast_themes_of_windows():
    """In forced colours the browser drops every ground, and with it the drawn switch, which is nothing but grounds: it stands in the
    colours of the theme, off as well as on. The tick of a box is a white picture of the page library, which nobody sees on a white
    ground: there the browser draws the box itself. A chosen row of the list and a chosen choice stand on the theme's ground of what is chosen,
    all their words in the colour that belongs to it, and a chosen row of a table, which can hold a link or a tag, gets an edge."""
    css, forced = layout.PARTS_CSS, "(forced-colors: active)"
    switch = '.ia-switch input[type="checkbox"]'
    assert rule(css, '.ia-tick input[type="checkbox"]', forced) == {"appearance": "auto"}
    assert rule(css, switch, forced) == {"appearance": "none", "forced-color-adjust": "none", "background": "Canvas", "box-shadow": "inset 0 0 0 1px CanvasText"}
    order = [head for head, _ in blocks(css)[forced]]
    assert order.index('.ia-tick input[type="checkbox"]') < order.index(switch)             # a switch is an ia-tick too
    assert rule(css, f"{switch}::before", forced)["background"] == "CanvasText"
    assert (rule(css, f"{switch}:checked", forced)["background"], rule(css, f"{switch}:checked::before", forced)["background"]) == ("Highlight", "HighlightText")
    assert rule(css, '.ia-item[aria-current="true"] span', forced) == {"color": "HighlightText"}
    for chosen in ('.ia-item[aria-current="true"]', ".ia-seg > .wrap > label.selected", ".ia-seg.is-filled > .wrap > label.selected"):
        assert (rule(css, chosen, forced)["color"], rule(css, chosen, forced)["background"]) == ("HighlightText", "Highlight"), chosen
    assert rule(css, '.ia-table tr[aria-current="true"]', forced) == {"outline": "2px solid Highlight", "outline-offset": "-2px"}


def test_the_parts_fit_in_a_narrow_window():
    """Below 760 px the actions of a head go to a next line, the press of a notice stands under its words, a link and a button alike,
    and the state of a fact leaves its name at least half of the row."""
    css, narrow = layout.PARTS_CSS, "(max-width: 760px)"
    assert (rule(css, ".ia-acts", narrow)["flex"], rule(css, ".ia-acts", narrow)["flex-wrap"]) == ("0 1 auto", "wrap")
    for press in (".ia-go", ".ia-btn"):
        assert rule(css, f".ia-notice > {press}", narrow) == {"grid-column": "2", "justify-self": "start"}
    assert rule(css, ".ia-fact", narrow)["grid-template-columns"] == "24px minmax(0, 1fr) fit-content(45%)"


def test_the_bar_at_the_foot_of_the_work_ends_at_the_foot_of_the_window():
    """The bar that says what is not saved lies over the room under the work, which is 26, 22 or 18 px, and sticks to the foot of the
    window. Below 1100 px the open tab scrolls, not the work, and a tab has no room under it."""
    skeleton, css = layout.SKELETON_CSS, layout.PARTS_CSS
    for media, sticks in (("", True), ("(max-width: 1319.98px)", True), (NARROW, False)):
        room, foot = rule(skeleton, ".ia-work", media)["padding"].split()[2], rule(css, ".ia-foot", media)
        assert foot["margin-bottom"] == f"-{room}" and foot["bottom"] == (f"-{room}" if sticks else "0"), media
    assert rule(skeleton, ".ia-work", NARROW)["overflow"] == "visible"


def test_layout_css_keeps_the_bans():
    """The rules of the skeleton and of the parts keep the bans of the page's style rules (check_bans); the icons of the bar are the
    one address in them, and it is data, not a place to fetch from."""
    check_bans(layout.SKELETON_CSS, pictures=True)
    check_bans(layout.PARTS_CSS)
    named = set(re.findall(r"var\((--ia-[\w-]+)", layout.LAYOUT_CSS))
    own = set(re.findall(r"(--ia-[\w-]+):", layout.LAYOUT_CSS))
    assert named - own <= set(looks.TOKEN_NAMES)           # every colour, corner and shadow is a variable of the looks


def test_every_colour_that_a_rule_asks_for_exists_in_the_look_of_the_start():
    """The page starts in "Standaard", whose variables stand in :root of PAGE_CSS. A variable of the looks that is not there has no
    value until the buyer chooses another look, and what it colours is not drawn: a switch that is on was white on white."""
    asked = set(re.findall(r"var\((--ia-[\w-]+)\)", look.PAGE_CSS)) & set(looks.TOKEN_NAMES)
    assert asked - set(rule(look.PAGE_CSS, ":root")) == set()
    assert "--ia-check" in asked


def test_layout_needs_no_page_library():
    found = subprocess.run([sys.executable, "-B", "-c", "import sys, aid.review.layout; print('gradio' in sys.modules)"],
                           capture_output=True, text=True, check=True)
    assert found.stdout.strip() == "False"


# --- the foot of the bar ---

@pytest.mark.parametrize("language", ("nl", "en"))
@pytest.mark.parametrize("state", tuple(layout.BAR_TONES))
def test_the_foot_of_the_bar_says_how_the_assistant_stands(state, language):
    """The state of the assistant in a word and an icon, in both languages, on every tab; a press opens "Stand van de assistent", and a
    screen reader hears that name before the word, which says nothing on its own."""
    foot = layout.bar_foot_html(state, False)
    tone = layout.BAR_TONES[state]
    assert foot.startswith(f'<div class="ia-both ia-bar-foot"><button type="button" class="ia-sig tone-{tone}" data-ia-go="assistent">{rows.ICONS[tone]}')
    assert f'<span lang="{language}">{escape(STRINGS[language][f"bar_state:{state}"])}</span>' in foot and "proefstand" not in foot
    assert f'<span class="ia-sr">{layout.both("settings_section:assistant")}: </span>' in foot


def test_the_foot_of_the_bar_names_the_test_mode_while_it_is_on():
    foot = layout.bar_foot_html("running", True)
    assert 'class="ia-sig tone-attention" data-ia-go="proefstand"' in foot and layout.both("bar_test") in foot
    assert (STRINGS["nl"]["bar_test"], STRINGS["en"]["bar_test"]) == ("Proefstand", "Test mode")
    with pytest.raises(KeyError):
        layout.bar_foot_html("asleep", False)


def test_every_problem_of_the_assistant_has_a_state_in_the_bar():
    """The bar says the most urgent problem of aid/review/status.py in a word; each kind of problem has one."""
    kinds = set(re.findall(r'Problem\("(\w+)"', Path(aid_status.__file__).read_text(encoding="utf-8")))
    assert kinds == set(layout.BAR_STATES)
    assert set(layout.BAR_STATES.values()) | {"running", "unknown"} == set(layout.BAR_TONES)


def test_one_table_says_where_every_problem_of_the_assistant_is_told():
    """The word at the foot of the bar, the list of the settings, the notice of the start page, the strip's button of before and "Stand van
    de assistent" take the state, the tone and the place that helps of a problem from the one table PROBLEMS of aid/review/layout.py, in
    the order of aid/review/status.py. A problem has the tone of a problem, or that of what waits for the buyer; never one of "done"."""
    assert tuple(layout.PROBLEMS) == aid_status.PROBLEMS
    assert layout.BAR_STATES == {kind: told.state for kind, told in layout.PROBLEMS.items()}
    assert start_page.PLACES == {kind: told.place for kind, told in layout.PROBLEMS.items()}
    assert {kind: review_page._SECTIONS[place] for kind, place in review_page._PLACES.items()} == start_page.PLACES
    for kind, told in layout.PROBLEMS.items():
        assert layout.problem_tone(kind) == layout.BAR_TONES[told.state] in ("problem", "attention"), kind
        assert told.place in ("assistent", "koppelingen", "lezen"), kind
        mark = rail_marks(mailbox="connected", exact_set=3, exact_total=3, assistant=told.state)["assistent"]
        assert (mark.tone, mark.word) == (layout.problem_tone(kind), f"bar_state:{told.state}"), kind


def test_the_tab_overview_has_the_shape_of_a_chart():
    """"Overzicht" finds cases again and shows figures: a chart of three columns on its axes, which no other tab has."""
    assert layout.BAR_SHAPES["overzicht"].count("<path") == 4 and "<rect" not in layout.BAR_SHAPES["overzicht"]


def filled(page) -> list:
    return [fn for fn in page.fns.values() if getattr(fn.fn, "__name__", "") == "bar_filled"]


def test_the_foot_is_filled_at_the_load_at_the_timer_and_after_a_save(tmp_path, madeup_out):
    """One new handler, bar_filled, takes nothing and fills the foot of the bar (#bar-foot): at the load, at the page's timer and after
    each save that changes a state. It is not bound to the language switch, as its answer holds both languages."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, test_mode=True)
    [foot] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "bar-foot"]
    [timer] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    assert isinstance(foot, gr.HTML) and foot.parent.elem_id == "page-head"
    [chip] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "test-mode-chip"]
    assert "ia-hidden-carrier" in chip.elem_classes                # the foot names the test mode: the chip of the old head does not as well
    found = filled(page)
    [first] = [fn for fn in found if fn.targets != [(None, "then")]]
    assert sorted(first.targets, key=str) == sorted([(page._id, "load"), (timer._id, "tick")], key=str)
    after = {getattr(page.fns[fn.trigger_after].fn, "__name__", "") for fn in found if fn is not first}
    assert {"save_settings", "sign_out", "test_mode_saved"} <= after
    for fn in found:
        assert fn.inputs == [] and fn.outputs == [foot] and fn.queue is False and fn.show_progress == "hidden"
    text = found[0].fn()
    assert text == layout.bar_foot_html("stopped", True)           # no round yet, and the test mode is on
    path.write_text(path.read_text(encoding="utf-8").replace('"test_mode": true', '"test_mode": false'), encoding="utf-8")
    assert found[0].fn() == layout.bar_foot_html("stopped", False)


def running(tmp_path) -> Path:
    """The file of an assistant that made a round a minute before the page's clock (that of deps()): the foot says "Loopt"."""
    (tmp_path / "cases").mkdir(exist_ok=True)
    state = tmp_path / "cases" / aid_status.STATE_FILE
    state.write_text("{}", encoding="utf-8")
    moment = (datetime(2026, 11, 12, 9, 0) - timedelta(minutes=1)).timestamp()
    os.utime(state, (moment, moment))
    return state


def test_the_foot_names_the_most_urgent_of_the_problems(tmp_path, madeup_out):
    """The foot has room for one word. A sign-in to the mailbox that lapsed is told while the assistant runs, and gives way to "Staat
    stil" once the assistant stopped, which comes first in problems()."""
    path, page, _ = tab(tmp_path, madeup_out, **SIX)
    state = running(tmp_path)
    kept = state.stat()
    state.write_text('{"mailbox_lapsed": {"since": "2026-11-12T08:00:00"}}', encoding="utf-8")
    os.utime(state, (kept.st_mtime, kept.st_mtime))
    foot = filled(page)[0].fn
    assert foot() == layout.bar_foot_html("sign_in", False)
    (path.parent / aid_status.STOP_FILE).write_text("", encoding="utf-8")
    assert foot() == layout.bar_foot_html("stopped", False)


@pytest.mark.parametrize("how", ("gone", "damaged", "a value refused", "held"))
def test_the_foot_does_not_say_that_all_is_well_while_the_settings_cannot_be_read(tmp_path, madeup_out, monkeypatch, how):
    """While the settings file is gone, damaged or held by another program, the page works on with the settings it read last. The foot
    then says on every tab that the settings have a fault, or, while the file is only held, that the state is unknown, and not "Loopt"; a
    problem that comes before it is told, and so is the test mode."""
    path, page, _ = tab(tmp_path, madeup_out, test_mode=True)
    running(tmp_path)
    foot = filled(page)[0].fn
    assert foot() == layout.bar_foot_html("running", True)
    if how == "gone":
        path.unlink()
    elif how == "damaged":
        path.write_text(path.read_text(encoding="utf-8")[:-20], encoding="utf-8")
    elif how == "a value refused":
        path.write_text(path.read_text(encoding="utf-8").replace('"test_mode": true', '"test_mode": "misschien"'), encoding="utf-8")
    else:
        def held(file):
            raise PermissionError(13, "held by another program", str(file))
        monkeypatch.setattr(review_page, "read_settings", held)
        monkeypatch.setattr(review_page, "load_settings", held)
    assert foot() == layout.bar_foot_html("unknown" if how == "held" else "settings", True)
    (path.parent / aid_status.STOP_FILE).write_text("", encoding="utf-8")
    assert foot() == layout.bar_foot_html("stopped", True)


@pytest.mark.parametrize("name, content", (
    (aid_status.STATE_FILE, '{"mailbox_lapsed": {"since": "0001-01-01T00:00:00+14:00"}}'),            # a day no clock of a PC knows
    (aid_status.START_STATE, '{"launcher": {"heartbeat": 1' + "0" * 400 + '}}'),
    (aid_status.STATE_FILE, "[" * 100_000)), ids=("a day before every calendar", "a number without end", "brackets without end"))
def test_a_damaged_file_of_the_assistant_never_breaks_the_foot(tmp_path, madeup_out, name, content):
    """The foot is filled at every tick of the page's timer: a file of the assistant that breaks its reading gives an unknown state,
    never an error over the page."""
    path, page, _ = tab(tmp_path, madeup_out, **SIX)
    state = running(tmp_path)
    file = state if name == aid_status.STATE_FILE else path.parent / name
    kept = state.stat()
    file.write_text(content, encoding="utf-8")
    os.utime(state, (kept.st_mtime, kept.st_mtime))
    assert filled(page)[0].fn() == layout.bar_foot_html("unknown", False)


def test_the_foot_only_reads(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out, **SIX)
    running(tmp_path)

    def found() -> dict:
        return {str(file.relative_to(tmp_path)): (file.stat().st_size, file.stat().st_mtime_ns) for file in sorted(tmp_path.rglob("*"))}
    before = found()
    assert filled(page)[0].fn() == layout.bar_foot_html("running", False)
    assert found() == before


@pytest.mark.parametrize("share", (False, True), ids=("no settings file", "a public link"))
def test_the_foot_is_empty_where_the_page_knows_nothing_of_the_assistant(tmp_path, madeup_out, share):
    """Design section 13: without a settings file and through a public link no handler fills the foot, and it says nothing."""
    page = tab(tmp_path, madeup_out, share=True)[1] if share else build_app(deps(tmp_path, madeup_out))
    [foot] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "bar-foot"]
    assert filled(page) == [] and not foot.value


# --- the script of the bar ---

BAR_HARNESS = r"""
const vm = require('node:vm');
const { script, steps } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const watchers = [];                                        // as in the browser: every write of a text is a record, that of the same text too, told after the write
class Text { constructor(text) { this.nodeType = 3; this.text = text; this.drawn = text; }
  get nodeValue() { return this.text; }
  set nodeValue(text) { this.text = text; watchers.forEach((one) => one.records.push({ type: 'characterData', target: this })); } }
class MutationObserver { constructor(run) { this.run = run; this.records = []; watchers.push(this); }
  observe() {}
  takeRecords() { return this.records.splice(0); } }
const told = () => { for (let turn = 0; watchers.some((one) => one.records.length); turn++) {
  if (turn === 20) throw new Error('the script answers its own writes without end');
  watchers.filter((one) => one.records.length).forEach((one) => one.run(one.takeRecords(), one)); } };
class Element { constructor(id, text) { this.dataset = id ? { tabId: id } : {}; this.childNodes = text === undefined ? [] : [new Text(text)]; this.kept = {}; }
  getAttribute(name) { return name in this.kept ? this.kept[name] : null; }
  setAttribute(name, value) { this.kept[name] = String(value); }
  removeAttribute(name) { delete this.kept[name]; }
  closest(selector) { return selector === '.language-switch' && this.language ? this : null; } }
class HTMLInputElement extends Element {}
const tabs = [], list = new Element(), heard = {};
list.querySelectorAll = () => tabs;
const document = { documentElement: { lang: 'nl' }, querySelectorAll: () => [list], querySelector: () => list,
                   addEventListener: (name, run, capture) => { heard[name] = run; } };
const context = { document, Element, HTMLInputElement, Node: { TEXT_NODE: 3 }, setTimeout: () => 0, MutationObserver };
const shown = () => ({ list: list.kept['aria-label'], tabs: tabs.map((tab) => [tab.childNodes[0].nodeValue, tab.dataset.iaCount ?? null, tab.kept['aria-label'] ?? null]) });
const answers = [];
for (const [what, value] of steps) {
  if (what === 'tabs') { for (const [id, text] of value) tabs.push(new Element(id, text)); vm.createContext(context); vm.runInContext('(() => {' + script + '})()', context); }
  if (what === 'label') { const text = tabs[value[0]].childNodes[0]; if (text.drawn !== value[1]) { text.drawn = value[1]; text.nodeValue = value[1]; } }   // the page library writes what differs from its own last text
  if (what === 'language') { const box = new HTMLInputElement(); box.language = true; box.value = value; heard.change({ target: box }); }
  told();
  answers.push(shown());
}
process.stdout.write(JSON.stringify(answers));
"""


def bar_run(*steps) -> list[dict]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    done = subprocess.run([node, "-e", BAR_HARNESS], input=json.dumps({"script": layout.LAYOUT_JS, "steps": steps}), capture_output=True,
                          encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_count_of_a_tab_becomes_a_badge_and_its_name_stays_whole():
    """The page library writes a tab's label as one text with its count in it ("Beoordelen (11)"). The script writes the name back
    without the count, keeps the count as data for the badge, and gives a screen reader both; a count of 0 shows no badge, and a count
    that could not be read keeps its question mark."""
    first, more, none, unread = bar_run(["tabs", [["beoordelen", "Beoordelen (11)"], ["bestanden", "Bestanden"]]], ["label", [0, "Beoordelen (12)"]],
                                        ["label", [0, "Beoordelen (0)"]], ["label", [0, "Beoordelen (?)"]])
    assert first["tabs"] == [["Beoordelen", "11", "Beoordelen (11)"], ["Bestanden", None, None]] and first["list"] == STRINGS["nl"]["bar_name"]
    assert more["tabs"][0] == ["Beoordelen", "12", "Beoordelen (12)"]
    assert none["tabs"][0] == ["Beoordelen", None, None]
    assert unread["tabs"][0] == ["Beoordelen", "?", "Beoordelen (?)"]


def test_a_tab_loses_its_badge_when_nothing_waits_any_more():
    """Once the last case is closed the page writes the name alone ("Beoordelen", review_label of aid/review/page.py), which is the very
    text the script left in the tab. The badge and what a screen reader hears go all the same, in both languages, and a later count
    comes back; a label in the language of before, still under way at the switch, gives its count to the name of the new one."""
    nl, en = STRINGS["nl"]["review_tab"], STRINGS["en"]["review_tab"]
    _, gone, back, english, gone_en, late, again = bar_run(
        ["tabs", [["beoordelen", f"{nl} (1)"]]], ["label", [0, nl]], ["label", [0, f"{nl} (2)"]], ["language", "en"], ["label", [0, en]],
        ["label", [0, f"{nl} (4)"]], ["label", [0, en]])
    assert gone["tabs"] == [[nl, None, None]]
    assert back["tabs"] == [[nl, "2", f"{nl} (2)"]] and english["tabs"] == [[en, "2", f"{en} (2)"]]
    assert gone_en["tabs"] == [[en, None, None]]
    assert late["tabs"] == [[en, "4", f"{en} (4)"]] and again["tabs"] == [[en, None, None]]


def test_the_bar_follows_the_language_at_once_and_keeps_its_counts():
    """At the language switch the names change in the page itself, before the page library's own work, and the counts stay."""
    _, english, back = bar_run(["tabs", [["invoeren", "In Exact invoeren (3)"], ["instellingen", "Instellingen"]]], ["language", "en"], ["language", "nl"])
    assert english["list"] == STRINGS["en"]["bar_name"]
    assert english["tabs"] == [[STRINGS["en"]["hand_tab"], "3", f'{STRINGS["en"]["hand_tab"]} (3)'], [STRINGS["en"]["settings_tab"], None, None]]
    assert back["tabs"][0] == [STRINGS["nl"]["hand_tab"], "3", f'{STRINGS["nl"]["hand_tab"]} (3)']


def test_a_hidden_part_of_today_stays_hidden_whatever_its_own_rules_say():
    """A part of today that the new layout hides stays in the page (ia-hidden-carrier); its rule outweighs one that names it by an id
    or two, such as `#review-none #review-all { display: flex }`."""
    assert rule(layout.LAYOUT_CSS, ".ia-hidden-carrier:not(#ia-a):not(#ia-b):not(#ia-c)")["display"] == "none"


CARRIER_HARNESS = r"""
const vm = require('node:vm');
const { script, asked } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const said = [];
class Part { constructor(kind, name, inner = null, more = {}) { Object.assign(this, { kind, name, inner, disabled: false, value: '' }, more); }
  matches(selector) { return selector.split(', ').includes(this.kind); }
  querySelector(selector) { return this.inner && this.inner.matches(selector) ? this.inner : null; }
  click() { said.push(['pressed', this.name]); }
  dispatchEvent(event) { said.push([event.type, event.bubbles, this.name, this.value]); } }
const page = { '#save': new Part('button', 'save'), '#off': new Part('button', 'off', null, { disabled: true }), '#row': new Part('div', 'row', new Part('button', 'in the row')),
               '#name': new Part('div', 'name', new Part('textarea', 'name field')), '#empty': new Part('div', 'empty') };
const document = { documentElement: { lang: 'nl' }, querySelectorAll: () => [], querySelector: (selector) => page[selector] ?? null, addEventListener: () => {} };
const context = { document, setTimeout: () => 0, answers: [], Event: class { constructor(type, { bubbles }) { this.type = type; this.bubbles = bubbles; } } };
vm.createContext(context);
vm.runInContext('(() => {' + script + ';' + asked + '})()', context);
process.stdout.write(JSON.stringify({ answers: context.answers, said }));
"""


def test_a_view_presses_and_fills_the_hidden_parts_of_today_through_the_shared_script():
    """A view that hides a button or a text field of today (ia-hidden-carrier) presses or fills it for the buyer: the part itself or
    the one inside it, as a press or typing does. A button that is out of use, or a part that is not there, answers false."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    asked = ("for (const at of ['#save', '#row', '#off', '#empty', '#gone']) answers.push(carrierPressed(at));"
             "for (const at of ['#name', '#empty', '#gone']) answers.push(carrierFilled(at, 'S08'));")
    done = subprocess.run([node, "-e", CARRIER_HARNESS], input=json.dumps({"script": layout.LAYOUT_JS, "asked": asked}), capture_output=True,
                          encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"answers": [True, True, False, False, False, True, False, False],
                                       "said": [["pressed", "save"], ["pressed", "in the row"], ["input", True, "name field", "S08"]]}


PLACE_HARNESS = r"""
const vm = require('node:vm');
const { script, wayBack, late, part, steps } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const waiting = []; let now = 0, heard = null;                 // the page's time goes on by the steps alone
const setTimeout = (run, wait) => { waiting.push({ at: now + wait, run }); };
const passed = (time) => { const until = now + time; for (;;) { waiting.sort((a, b) => a.at - b.at); if (!waiting.length || waiting[0].at > until) break; const next = waiting.shift(); now = next.at; next.run(); } now = until; };
const page = { tab: 'beoordelen', section: 'postvak', part, focus: null };
const inSettings = () => page.tab === 'instellingen', inExact = () => inSettings() && page.section === 'exact';
const found = (name, shown, click = () => {}, more = {}) => ({ get offsetParent() { return shown() ? {} : null; }, click, focus: () => { page.focus = name; }, scrollIntoView: () => {}, ...more });
const tab = (id) => found('tab ' + id, () => true, () => { page.tab = id; });
const section = (id) => found('section ' + id, inSettings, () => { page.section = id; }, { getAttribute: () => String(page.section === id) });
const block = { dataset: part ? { iaPart: part } : {} };
const back = found('way back', () => inExact() && page.part !== null, () => setTimeout(() => { page.part = null; vm.runInContext('(' + wayBack + ')()', context); }, late));
const press = found('switch', () => inExact() && page.part === null), row = found('row', () => inExact() && page.part === null);
const document = { documentElement: { lang: 'nl' }, addEventListener: (name, run) => { if (name === 'click') heard = run; },
  querySelectorAll: (selector) => selector === '[id^="exact-back-"]' ? [back] : [],
  querySelector: (selector) => {
    const id = (selector.match(/\[data-tab-id="(\w+)"\]$/) ?? [])[1];
    if (id && selector.startsWith('.page-tabs')) return ['beoordelen', 'invoeren', 'prijslijst', 'bestanden', 'instellingen'].includes(id) ? tab(id) : null;
    if (id && selector.startsWith('#settings-sections')) return section(id);
    return { '#exact-block': block, '#exact-overview-switch input': press, [`#exact-overview-parts button[data-part="${part}"]`]: row, '.page-tabs > .tab-wrapper': {} }[selector] ?? null; } };
class Element { constructor(go) { this.dataset = { iaGo: go }; } closest(selector) { return selector === '[data-ia-go]' && this.dataset.iaGo ? this : null; } }
const context = { document, Element, setTimeout, MutationObserver: class { observe() {} takeRecords() { return []; } } };
vm.createContext(context); vm.runInContext('(() => {' + script + '})()', context);
const answers = [];
for (const [what, value] of steps) {
  if (what === 'press') heard({ isTrusted: true, target: new Element(value) });
  if (what === 'tab') { page.tab = value; page.focus = 'tab ' + value; heard({ isTrusted: true, target: new Element() }); }
  if (what === 'section') { page.section = value; page.focus = 'section ' + value; heard({ isTrusted: true, target: new Element() }); }
  if (what === 'wait') passed(value);
  answers.push({ ...page });
}
process.stdout.write(JSON.stringify({ answers, waiting: waiting.length }));
"""


def place_run(*steps, part: str | None = None, late: int = 0) -> dict:
    """What the page shows after the presses and waits of `steps`, with a part of "Koppeling met Exact" open or none, whose way back the
    server answers after `late` ms; the way back is the page's own script."""
    from aid.review.page import _EXACT_BACK_FOCUS_JS
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    asked = {"script": layout.LAYOUT_JS, "wayBack": _EXACT_BACK_FOCUS_JS, "part": part, "late": late, "steps": steps}
    done = subprocess.run([node, "-e", PLACE_HARNESS], input=json.dumps(asked), capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_link_opens_its_tab_its_section_or_the_switch_of_the_test_mode():
    """A press on data-ia-go goes to a tab, to a section of the settings, or to the switch of the test mode, and the focus goes along;
    then nothing goes on in the background."""
    done = place_run(["press", "assistent"], ["wait", 500], ["press", "bestanden"], ["wait", 500], ["press", "proefstand"], ["wait", 500])
    _, state, _, files, _, tryout = done["answers"]
    assert (state["tab"], state["section"], state["focus"]) == ("instellingen", "assistent", "section assistent")
    assert (files["tab"], files["focus"]) == ("bestanden", "tab bestanden")
    assert (tryout["tab"], tryout["section"], tryout["focus"]) == ("instellingen", "exact", "switch")
    assert done["waiting"] == 0


def test_the_switch_of_the_test_mode_keeps_the_focus_when_a_part_of_the_link_with_exact_was_open():
    """The page's own way back from a part puts the focus on the row of that part. A press on "Proefstand" asks for the switch: the
    focus goes there and stays, also when the server answers late."""
    for late in (0, 1500):
        end = place_run(["press", "proefstand"], ["wait", 5000], part="numbers", late=late)["answers"][-1]
        assert (end["section"], end["part"], end["focus"]) == ("exact", None, "switch"), late


def test_the_next_press_of_the_buyer_wins_from_a_place_that_is_still_opening():
    """While the server is slow, the buyer goes on: the section, the tab or the other link he presses then is where he stays."""
    slow = {"part": "numbers", "late": 1500}
    chosen = place_run(["press", "proefstand"], ["wait", 400], ["section", "leveranciers"], ["wait", 20000], **slow)
    assert (chosen["answers"][-1]["section"], chosen["answers"][-1]["focus"]) == ("leveranciers", "section leveranciers") and chosen["waiting"] == 0
    back = place_run(["press", "proefstand"], ["wait", 400], ["tab", "bestanden"], ["wait", 3000], ["tab", "instellingen"], ["section", "leveranciers"],
                     ["wait", 5000], **slow)["answers"][-1]
    assert (back["tab"], back["section"], back["focus"]) == ("instellingen", "leveranciers", "section leveranciers")
    other = place_run(["press", "proefstand"], ["wait", 400], ["press", "assistent"], ["wait", 5000], **slow)["answers"][-1]
    assert (other["section"], other["focus"]) == ("assistent", "section assistent")


# --- how the views of the build join the page ---

def test_the_views_join_the_style_rules_and_the_script_last():
    """Each view of round 3 is a module of its own with CSS and JS (aid/review/view_*.py). Its rules stand after every older rule and
    its script in the one function of PAGE_JS, and each new look repeats the colours of its rules last."""
    names = [view.__name__.rsplit(".", 1)[1] for view in look.VIEWS]
    assert names == ["view_settings", "view_rules", "view_extras", "view_texts", "view_exact", "view_start", "view_case", "view_enter", "view_lists"]
    assert look.VIEWS_CSS == layout.LAYOUT_CSS + "".join(view.CSS for view in look.VIEWS)
    assert look.PAGE_CSS.endswith(look.VIEWS_CSS + look.BLOCKS_CSS)      # the rows of the orders go on where a view ends
    assert layout.LAYOUT_JS in look.PAGE_JS and look.PAGE_JS.rstrip().endswith("}")
    assert look.ROUND3_CSS == look.PIECES_CSS + look.VIEWS_CSS + look.BLOCKS_CSS and looks.LOOK_CSS.endswith(looks.restated(look.ROUND3_CSS))


@pytest.mark.parametrize("view", look.VIEWS, ids=lambda view: view.__name__.rsplit(".", 1)[1])
def test_each_view_keeps_the_bans(view):
    """The bans of the page's style rules hold for each view, its variables are those of the looks, of the skeleton or its own, and its
    script names no address."""
    if view.CSS.strip():
        check_bans(view.CSS)
    named = set(re.findall(r"var\((--ia-[\w-]+)", view.CSS))
    own = set(re.findall(r"(--ia-[\w-]+):", layout.LAYOUT_CSS + view.CSS))
    assert named - own <= set(looks.TOKEN_NAMES), view.__name__
    assert "http" not in view.JS
