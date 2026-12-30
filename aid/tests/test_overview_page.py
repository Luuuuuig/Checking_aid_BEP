"""Tests of the list at the left of the tab 'Overzicht' of the review page and of the script of the tab (aid/review/overview_page.py): the
rows and their words, that the script presses and shows only parts that the page has, that it knows every answer of the tab by its words in
both languages, and the style rules that show one view at a time. The script is read as text, and played on a small document of its own for
the file of a case, which comes from a search or from the start page of "Beoordelen"."""
import json
import re
import shutil
import subprocess

import pytest

from aid.review import look, overview, overview_page
from aid.review.i18n import STRINGS
from aid.review.overview_page import ANSWERS, FIGURES, ORDERS, SCRIPT
from aid.tests.css_rules import blocks, rule, selectors
from aid.tests.test_overview import Node, order, listed, read, words
from aid.tests.test_view_start import START_HARNESS
from aid.tests.test_overview_tab import inside, overview_page as page_of, tab_of

NL, EN = STRINGS["nl"], STRINGS["en"]
VIEWS = (*ORDERS, *FIGURES, "found", "case")


def in_language(node: Node, language: str) -> str:
    """The words of an element that stand there in one language."""
    return " ".join(words(piece) for piece in node.find("span") if piece.attrs.get("lang") == language)


def ids_of(page) -> set[str]:
    return {block.elem_id for block in inside(tab_of(page)) if getattr(block, "elem_id", None)}


def test_the_list_names_the_views_in_two_groups_in_both_languages_and_opens_on_the_orders_without_a_confirmation():
    doc = read(overview_page.rows())
    items = doc.find("button", "ia-item")
    assert [item.attrs["data-value"] for item in items] == [*ORDERS, *FIGURES] == ["open", "changed", "habits", "activity", "suppliers"]
    assert [item.attrs["data-value"] for item in items if item.attrs.get("aria-current") == "true"] == ["open"]
    said = {language: [in_language(item.find("span", "ia-item-a")[0], language) for item in items] for language in ("nl", "en")}
    assert said["nl"] == ["Zonder bevestiging", "Veranderd na bevestiging", "Voorstellen", "Per week of maand", "Per leverancier"]
    assert said["en"] == ["Without a confirmation", "Changed after confirmation", "Suggestions", "Per week or month", "Per supplier"]
    assert [in_language(group, "nl") for group in doc.walk() if "ia-group" in group.classes] == ["Inkooporders", "Cijfers"]
    assert [in_language(group, "en") for group in doc.walk() if "ia-group" in group.classes] == ["Purchase orders", "Figures"]
    about = {item.attrs["data-value"]: item.find("span", "ia-item-b") for item in items}
    assert [view for view, line in about.items() if line] == list(ORDERS)                        # a second line for the orders and none for the figures
    assert [in_language(about[view][0], "nl") for view in ORDERS] == ["", "Nog niet gezien", "Vaste regels"]       # the first comes with the read: a setting


def test_the_head_of_the_list_and_the_field_have_a_sign_with_its_name_in_both_languages():
    for markup, what, names in ((overview_page.list_head(), "refresh", ("Lijst vernieuwen", "Refresh the list")),
                                (overview_page.search_sign(), "search", ("Zoeken", "Search"))):
        [button] = read(markup).find("button", "ia-icon-btn")
        [name] = button.find("span", "ia-sr")
        assert button.attrs["data-overview"] == what and tuple(in_language(name, language) for language in ("nl", "en")) == names and button.find("svg")
    assert in_language(read(overview_page.list_head()).find("h2")[0], "nl") == "Overzicht"


def test_the_file_of_a_case_leads_back_to_where_it_was_opened():
    """To the cases found, or to the start page of "Beoordelen"; the script says which (data-from), and the style rules show that one alone."""
    found, start = read(overview_page.back()).find("button", "ia-back")
    assert (found.attrs["data-act"], in_language(found, "nl"), in_language(found, "en")) == ("overview-back", "Gevonden zaken", "Cases found")
    assert (start.attrs["data-ia-go"], in_language(start, "nl"), in_language(start, "en")) == ("beoordelen", "Startpagina", "Start page")
    assert "data-ia-go" not in found.attrs and "data-act" not in start.attrs
    for shown in ("#overview-page:not([data-from]) #overview-case-back [data-ia-go]", "#overview-page[data-from] #overview-case-back [data-act]"):
        assert rule(look.OVERVIEW_CSS + look.FIND_CSS, shown)["display"] == "none"


def test_the_script_presses_and_shows_only_parts_that_the_tab_has(tmp_path):
    ids = ids_of(page_of(tmp_path)[0])
    named = set(re.findall(r"#(overview-[a-z-]+[a-z])", SCRIPT))
    assert named - ids == set() and {"overview-refresh", "overview-find-go", "overview-found-close", "overview-case-close"} <= named
    for view in FIGURES:                                                                          # their folds, whose name the script puts together
        assert f"overview-{view}-fold" in ids
    places = dict(re.findall(r"(\w+): '#(overview-[a-z-]+)'", SCRIPT[SCRIPT.index("const places"):SCRIPT.index("const answered")]))
    assert set(places) == set(VIEWS) and set(places.values()) <= ids


def test_one_view_is_on_screen_at_a_time():
    """The script writes the view on the tab (data-view); every view has a rule that takes it away while another one is written there, and
    before the script has run the first view stands alone."""
    [head] = [head for head, body in blocks(look.OVERVIEW_CSS)[""] if '#overview-page[data-view]:not([data-view="open"])' in head]
    for view in VIEWS:
        assert f'[data-view="{view}"]' in head, view
    assert rule(look.OVERVIEW_CSS, '#overview-page[data-view]:not([data-view="open"]) #overview-view-open')["display"] == "none"
    assert rule(look.OVERVIEW_CSS, '#overview-page:not([data-view="changed"]) #overview-view-changed')["display"] == "none"
    [out_of_sight] = [body for head, body in blocks(look.PAGE_CSS)[""] if ".ia-hidden-carrier" in selectors(head)[0]][:1]
    assert out_of_sight["display"] == "none"                                                     # what the script presses for the buyer


def test_a_part_says_what_its_row_shows():
    """The count of a row, and the second line of the first one, stand on the part itself, so that the script counts nothing."""
    [part] = read(listed(order(), order("250107"))).find("div", "ia-ov")
    assert (part.attrs["data-part"], part.attrs["data-count"], part.attrs["data-about"]) == ("open", "2", "Langer dan 3 werkdagen")
    for piece in ("dataset.count", "dataset.about", "view === 'habits' && !said"):
        assert piece in SCRIPT, piece


def tone_of(text: str) -> str:
    """The tone that the script gives an answer: the first one of which a piece stands in the text."""
    return next((tone for tone, pieces in ANSWERS.items() if any(piece in text for piece in pieces)), "info")


def test_the_script_knows_each_answer_by_its_words_in_both_languages():
    """An error is a notice, something to put right gets a mark of attention and what was done a check; no answer passes for another."""
    values = {"po": "250106", "day": "22-12-2026", "code": "OSError", "tab": "Beoordelen", "name": "scan.pdf", "folder": "C:\\\\cases",
              "example": "01-12-2026"}
    expected = {"settings_failed": "problem", "figures_file_failed": "attention", "overview_figures_order": "attention", "overview_all_empty": "attention",
                "overview_all_unreadable": "attention", "overview_all_future": "attention", "overview_find_gone": "attention",
                "overview_find_unshown": "attention", "overview_said_asked": "done", "overview_said_not_needed": "done", "overview_said_back": "done",
                "overview_said_seen": "done", "overview_all_done": "done", "overview_all_undone": "done", "overview_figures_saved": "done",
                "overview_said_gone": "info", "overview_said_changed_again": "info", "overview_all_now": "info", "overview_find_drawing": "info"}
    for strings in (NL, EN):
        for key, tone in expected.items():
            assert tone_of(strings[key].format(**values)) == tone, (key, strings[key])
    assert list(ANSWERS) == ["problem", "attention", "done"] and all(len(piece) >= 5 for pieces in ANSWERS.values() for piece in pieces)


def test_the_script_holds_no_words_of_its_own_and_never_reads_the_answer_as_markup():
    assert "innerHTML" not in SCRIPT and "eval(" not in SCRIPT and "fetch(" not in SCRIPT and "http" not in SCRIPT
    assert SCRIPT.count("__ANSWERS__") == 0 and "MutationObserver" in SCRIPT


def test_the_titles_of_the_figures_stand_in_both_languages_with_a_line_for_each_way_of_counting():
    head = read(overview_page.activity_head())
    assert in_language(head.find("h2")[0], "nl") == NL["figures_title"] and in_language(head.find("h2")[0], "en") == EN["figures_title"]
    week, month = head.find("p", "is-week")[0], head.find("p", "is-month")[0]
    assert "week" in in_language(week, "nl") and "maand" in in_language(month, "nl") and "month" in in_language(month, "en")
    assert in_language(read(overview_page.suppliers_head()).find("h2")[0], "en") == EN["figures_sup_title"]
    assert re.search(r"#overview-activity-by label:first-child\.selected\) \.is-month", look.FIGURES_CSS)      # one of the two lines at a time


def test_a_copy_that_does_not_work_says_so_as_an_error_above_the_table_and_over_no_other_line():
    """The line of what was copied is for a screen reader only; when copying fails it is a notice in the place of the errors of the tab."""
    for language, words_ in (("nl", "Kopi\u00ebren is niet gelukt. Selecteer de tekst en kopieer hem zelf."),
                             ("en", "Copying did not work. Select the text and copy it yourself.")):
        [part] = read(listed(order(), language=language)).find("div", "ia-ov")
        assert part.attrs["data-failed"] == words_ and len(part.find("p", "ia-ov-said")) == 1
    assert "line.classList.toggle('refused', !ok);" in overview.SCRIPT
    refused = rule(look.OVERVIEW_CSS, ".ia-ov-said.refused")
    assert refused["grid-area"] == rule(look.OVERVIEW_CSS, '.ia-ov-view .block.ia-ov-note[data-tone="problem"]')["grid-area"] == "say"
    assert rule(look.OVERVIEW_CSS, ".ia-ov-foot")["grid-area"] == "foot"


# --- the file of a case, from a search and from the start page ---

# The script of the tab on a document that holds the views alone; the elements are those of the harness of the start page. `server` puts in the
# page what the server leaves there: the cases found, the file of a case with the mark of its press, or neither.
PLAYED = START_HARNESS[:START_HARNESS.index("const morph")].replace("const { script, own, pages, asked }", "const { script, asked, rows, back }") + r"""
const html = new Element('html', { lang: 'nl' }), page = new Element('div', { id: 'overview-page' }), pressed = [], late = [];
html.put(page);
page.put(read('<div id="overview-rows">' + rows + '</div>'
  + '<div id="overview-work" class="ia-work"><div id="overview-view-open"></div><div id="overview-view-changed"></div><div id="overview-results"></div></div>'));
const work = page.querySelector('#overview-work'), results = page.querySelector('#overview-results');
let away = false, watch = null;
const shown = (el) => html.contains(el) && !away && (!el.closest('#overview-case') || page.dataset.view === 'case') &&
  (!el.matches('.ia-back') || Boolean(el.dataset.iaGo) === Boolean(page.dataset.from));
const body = html, box = () => ({ top: 0, bottom: 0, left: 0, right: 0 }), presses = () => {};
const fire = (type, event) => {
  const within = [];
  for (let up = event.target; up; up = up.parent) if (up.listens && up.listens[type]) within.push(up.listens[type]);
  within.forEach((listener) => listener(event));
  const { attrs } = event.target;
  if (type === 'click' && /^overview-(case|found)-close$/.test(attrs.id || '')) pressed.push(attrs.id);
  return true;
};
const server = (found, file, mark) => {
  results.nodes = [];
  if (found) results.put(read('<div id="overview-found" class="column"><button data-case="a1"></button><button id="overview-found-close"></button></div>').inner[0]);
  if (file) results.put(read('<div id="overview-case" class="column"><div id="overview-case-back">' + back + '</div><div id="overview-case-from">' + (mark ? '<span data-at="' + mark + '" data-case="' + file + '"></span>' : '')
    + '</div><button id="overview-case-close"></button></div>').inner[0]);
  watch();
};
const state = () => [page.dataset.view, page.dataset.from || '', active && shown(active) ? active.dataset.iaGo || active.dataset.act || active.dataset.case || active.dataset.value : ''].filter(Boolean).join(' ');
const run = new Function('element', 'MutationObserver', 'document', 'setTimeout', 'Element', 'CSS', script);
run(page.querySelector('#overview-rows'), class { constructor(call) { watch = call; } observe() {} }, { documentElement: html }, (call) => { late.push(call); }, Element, { escape: (text) => text });
new Function('server', 'say', 'press', 'search', 'hide', 'drop', 'empty', asked)(server, () => answers.push(state()), (selector) => { page.querySelector(selector).click(); late.splice(0).forEach((call) => call()); },
  () => { page.listens.keydown({ key: 'Enter', target: Object.assign(page.querySelector('#overview-rows'), { closest: () => true }) }); late.splice(0).forEach((call) => call()); }, (on) => { away = on; }, () => { active = null; },
  () => { page.listens.input({ target: Object.assign(new Element('input'), { closest: () => ({ value: '' }) }) }); });
process.stdout.write(JSON.stringify([answers, pressed]));
"""


def played(asked: str) -> list:
    """What the tab shows at each say() of `asked`, "<view> <from> <where the keyboard is>", and the presses that reach the server."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    done = subprocess.run([node, "-e", PLAYED], capture_output=True, encoding="utf-8", timeout=60,
                          input=json.dumps({"script": SCRIPT, "asked": asked, "rows": overview_page.rows(), "back": overview_page.back()}))
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_file_of_a_case_of_the_start_page_is_shown_with_the_way_back_there():
    """It comes with no search and no press on this tab. The keyboard goes to the way back, once the tab is on screen; the way back closes the
    file, and the view that stood before it is there again."""
    shown, pressed = played("say(); press('[data-value=\"changed\"]'); say(); hide(true); server(false, 'a2', '1'); say(); hide(false); server(false, 'a2', '1'); say();"
                            "press('.ia-back[data-ia-go]'); server(false); say();")
    assert shown == ["open", "changed", "case start", "case start beoordelen", "changed"] and pressed == ["overview-case-close"]


def test_the_file_of_another_case_takes_the_place_of_the_one_that_stands_open():
    shown, _ = played("server(false, 'a2', '1'); say(); drop(); server(false, 'a3', '2'); say(); drop(); server(false, 'a3', '2'); say();")
    assert shown == ["case start beoordelen", "case start beoordelen", "case start"]            # the same press again moves the keyboard no more


def test_a_view_of_the_list_takes_the_file_of_a_case_away_that_no_search_opened():
    shown, pressed = played("server(false, 'a2', '1'); press('[data-value=\"changed\"]'); say(); server(false); say();")
    assert shown == ["changed start", "changed"] and pressed == ["overview-case-close"]


def test_a_search_and_the_start_page_each_have_their_own_way_back():
    """The cases of an earlier search stand behind the file that the start page opened, and a press on one of them has its own way back."""
    shown, pressed = played("search(); server(true); say(); press('[data-case=\"a1\"]'); server(true, 'a1', ''); say(); press('.ia-back[data-act]'); server(true); say();"
                            "server(true, 'a2', '1'); say(); press('.ia-back[data-ia-go]'); server(true); say(); press('[data-case=\"a1\"]'); server(true, 'a1', '1'); say();"
                            "press('[data-value=\"open\"]'); say();")
    assert shown == ["found", "case overview-back", "found a1", "case start beoordelen", "found", "case overview-back", "open"]
    assert pressed == ["overview-case-close", "overview-case-close", "overview-found-close"]


def test_the_first_search_from_a_file_of_the_start_page_shows_what_it_finds():
    """The answer of a search takes the file away a moment before the page library has drawn the cases found: the view waits for them. Words
    typed and taken out again leave the file where it is, since it came without a search."""
    shown, _ = played("server(false, 'a2', '1'); empty(); say(); search(); server(false); say(); server(true); say(); empty(); say();")
    assert shown == ["case start beoordelen", "case", "found", "open"]
