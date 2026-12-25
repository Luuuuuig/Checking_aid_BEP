"""Tests of the section "Koppeling met Exact" of the settings in the layout of round 3 (design of 22 December 2026, section 6.5): the
HTML that aid/review/exact_view.py makes of facts, in both languages at once, the new handlers of aid/review/page.py that draw it,
and the style rules and the script of aid/review/view_exact.py. What the section saves, and the handlers it had, are tested in
aid/tests/test_exact_settings.py, aid/tests/test_settings_tab.py and aid/tests/test_exact_overview.py; "Stand van de assistent" in
aid/tests/test_state_section.py."""
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone

import pytest

from aid.review import exact_view, view_exact
from aid.review.exact_settings import Reading, StateFacts
from aid.review.i18n import STRINGS
from aid.review.layout import both
from aid.review.rows import ICONS
from aid.tests.css_rules import rule
from aid.tests.test_state_section import rows, said, words

FILED = datetime(2026, 11, 12, 9, 30, tzinfo=timezone.utc)
LOCAL = FILED.astimezone().strftime("%d-%m-%Y %H:%M")
FACTS = StateFacts(known=22, last=("250106", 1, FILED), export=FILED, unread=0, waiting=0, to_enter=3)


def parts(facts: StateFacts = FACTS, **changes) -> str:
    """The overview's HTML under the head for these facts, with only the export of articles set."""
    return exact_view.exact_parts_html(facts, **({"po": False, "export": False, "articles": True, "numbers": "PO, Order"} | changes))


def presses(text: str, language: str = "nl") -> list[tuple[str, str]]:
    """The links of a piece of HTML in a language, in their order: (what it sends or opens, its words)."""
    return [(name, " ".join(words(inner).split())) for name, inner in
            re.findall(r'<button type="button" class="ia-go" data-(?:act|ia-go)="([\w-]+)">(.*?)</button>', said(text, language))]


def counts(text: str, language: str = "nl") -> list[str]:
    [line] = re.findall(r'<ul class="exact-counts">(.*?)</ul>', said(text, language))
    return [" ".join(words(one).split()) for one in re.findall(r"<li>(.*?)</li>", line)]


# --- the overview ---

@pytest.mark.parametrize("left, tone, nl, en", [(0, "done", "Alles is ingesteld.", "Everything is set."),
                                                (1, "attention", "Nog 1 onderdeel in te stellen.", "1 part still to set up."),
                                                (2, "attention", "Nog 2 onderdelen in te stellen.", "2 parts still to set up.")])
def test_the_head_says_how_much_is_left_to_set_up(left, tone, nl, en):
    """The head of the section: its name, how many of the three parts are still to set up, with the icon of the state, and
    "Vernieuwen", which the script hands to the button of the page library."""
    head = exact_view.exact_head_html(left)
    assert f'<p class="ia-state tone-{tone}">{ICONS[tone]}<span>' in head
    for language, line in (("nl", nl), ("en", en)):
        assert words(re.search(r"<h2>(.*?)</h2>", said(head, language))[1]) == STRINGS[language]["exact_title"]
        assert words(re.search(r'<p class="ia-state[^>]*>(.*?)</p>', said(head, language))[1]) == line
        assert words(re.search(r'data-act="exact-refresh">(.*?)</button>', said(head, language))[1]) == STRINGS[language]["exact_refresh"]


def test_each_part_is_a_row_with_its_state_and_what_to_do():
    """Four rows in one order: the purchase orders by e-mail, the two exports and the number recognition. A part that is not set asks
    for attention and offers "Instellen"; one that is set says so and offers "Wijzigen". The number recognition always has a pattern:
    its row names the words. Each link sends its part and names it for a screen reader."""
    assert rows(parts()) == [
        ("Inkooporders per e-mail (pdf)", "attention", "Nog niet ingesteld", "Tot dan leest de assistent alleen de verzonnen voorbeeldinkooporders."),
        ("Export van orderregels", "attention", "Nog niet ingesteld", f"Voor de controle voor het bestellen. Laatste export: {LOCAL}."),
        ("Export van artikelen", "done", "Ingesteld", "Voor de prijslijst."),
        ("Nummerherkenning", "done", "Ingesteld", "PO, Order")]
    assert presses(parts())[:4] == [("exact-open-po", "Instellen Inkooporders per e-mail (pdf)"), ("exact-open-export", "Instellen Export van orderregels"),
                                    ("exact-open-articles", "Wijzigen Export van artikelen"), ("exact-open-numbers", "Wijzigen Nummerherkenning")]
    assert parts().count('<span class="ia-sr">') == 4
    done = rows(parts(FACTS._replace(export=None), po=True, export=True, articles=False), "en")
    assert done[:3] == [
        ("Purchase orders by e-mail (PDF)", "done", "Set", "The assistant reads the purchase orders that Exact mails to you."),
        ("Export of order lines", "done", "Set", "For the check before ordering. No export filed yet."),
        ("Export of articles", "attention", "Not set yet", "For the price list.")]


def test_the_number_recognition_names_its_words_as_text_or_an_own_pattern():
    """The words stand as they were typed, also with marks of HTML in them; a pattern of another form, written into the settings file by
    hand, is called an own pattern, in both languages."""
    found = parts(numbers='<b>PO</b> & "nr"')
    assert "<b>PO</b>" not in found and rows(found)[3][3] == '<b>PO</b> & "nr"'
    for language in STRINGS:
        assert rows(parts(numbers=None), language)[3][3] == STRINGS[language]["exact_po_number_own"]


def test_one_quiet_line_says_how_many_orders_are_known_and_which_came_last():
    """Two lines of counts said four things, of which three were zero on most days or stand on the bar. One line says how many purchase
    orders the assistant knows and which it filed last, and when; before the first one it says none."""
    assert counts(parts()) == [f"22 inkooporders bekend, de laatste 250106 op {LOCAL}"]
    assert counts(parts(), "en") == [f"22 purchase orders known, the last 250106 on {LOCAL}"]
    assert counts(parts(FACTS._replace(known=1, last=("<b>7", None, FILED))), "en") == [f"1 purchase order known, the last <b>7 on {LOCAL}"]
    assert "<b>7" not in parts(FACTS._replace(last=("<b>7", None, FILED)))
    assert counts(parts(FACTS._replace(known=0, last=None))) == ["0 inkooporders bekend"] and "exact-last" not in parts()


def test_what_is_left_over_in_the_connection_shows_only_while_there_is_any():
    """The cases that wait for their order and the files that were not read stand beside that line only when there are any, each a link to
    the tab that has them. How many changes are still to enter stands at the bar at the left, on every tab, and here no more."""
    assert presses(parts())[4:] == [] and presses(parts(FACTS._replace(to_enter=None)))[4:] == []
    one = parts(FACTS._replace(unread=1, waiting=1, to_enter=1))
    assert counts(one)[1:] == ["1 zaak wacht op haar order", "1 bestand niet gelezen"]
    assert [name for name, _ in presses(one)[4:]] == ["beoordelen", "bestanden"]
    assert counts(one, "en")[1:] == ["1 case waits for its order", "1 file not read"]
    many = parts(FACTS._replace(unread=2, waiting=0))
    assert counts(many)[1:] == ["2 bestanden niet gelezen"] and [name for name, _ in presses(many)[4:]] == ["bestanden"]


def test_the_whole_helps_of_the_overview_stand_behind_a_question_mark():
    """The two headings of the overview carry the "?" with today's whole text under it, word for word and in both languages: what the
    section is for, and what the test mode does."""
    found = parts()
    headings = re.findall(r'<div class="exact-sub"><h3 class="ia-sub">(.*?)</h3>(<details.*?</details>)</div>', found)
    assert [words(said(name, "nl")) for name, _ in headings] == ["Wat de assistent uit Exact leest en nooit verandert", "Proefstand"]
    for (_, fold), key in zip(headings, ("exact_intro", "tryout_switch_help")):
        assert fold == exact_view.question(key)
        for language, strings in STRINGS.items():
            assert f'<p lang="{language}"><span>' in fold
            assert words(re.search(rf'<p lang="{language}">(.*?)</p>', fold)[1]) == strings[key]


def test_a_question_mark_holds_one_or_more_whole_helps():
    """The "?" is a fold whose line reads as "Meer uitleg" to a screen reader; several helps stand in it as a line each."""
    fold = exact_view.question("exact_help:po_label", "exact_help:label")
    assert fold.startswith('<details class="ia-more ia-question"><summary><span class="ia-q" aria-hidden="true">?</span>')
    for language, strings in STRINGS.items():
        assert f'<span class="ia-sr" lang="{language}">{strings["rules_more"]}</span>' in fold
        [helps] = re.findall(rf'<p lang="{language}">(.*?)</p>', fold)
        assert [words(one) for one in re.findall(r"<span>(.*?)</span>", helps)] == [strings["exact_help:po_label"], strings["exact_help:label"]]


def test_the_switch_says_what_the_test_mode_does_and_asks_before_it_goes_off():
    """Beside the switch of the test mode: what is so while it is on and while it is off, of which the style rules show the one of the
    switch; "Proefdraaien"; and the question that the script shows before the switch goes off, hidden until then, with what changes
    and its two answers. All of it is in both languages and never drawn again."""
    found = exact_view.exact_mode_html()
    told = {name: words(said(inner, "nl")) for name, inner in re.findall(r'<p class="(exact-mode-\w+)">(.*?)</p>', found)}
    nl = STRINGS["nl"]
    assert told == {"exact-mode-on": nl["exactview:mode_on"] + nl["exactview:mode_on_text"],
                    "exact-mode-off": nl["exactview:mode_off"] + nl["exactview:mode_off_text"]}
    assert presses(found, "en") == [("exact-open-tryout", "Try out")]
    ask = re.search(r'<div class="exact-mode-ask" hidden>(.*)</div>', said(found, "nl"))[1]
    assert 'class="ia-notice tone-attention"' in ask and nl["exactview:mode_ask"] in ask and nl["exactview:mode_ask_text"] in ask
    assert [(act, words(inner)) for act, inner in re.findall(r'data-act="exact-mode-(\w+)">(.*?)</button>', ask)] == [
        ("off", "Proefstand uitzetten"), ("keep", "Aan laten")]


# The page of the test below: the switch of the test mode with its label, the question under it, and what the buyer does. A click on a
# box turns it first and turns it back when a listener holds the click, as a browser does; a click on its label comes to the box after it.
SWITCH_HARNESS = r"""
const vm = require('node:vm');
const { script, steps } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const said = [], waiting = [], capture = {}, bubble = {};
class Element {
  constructor(name, parent = null, more = {}) { Object.assign(this, { name, parent, checked: false, hidden: false, dataset: {} }, more); }
  closest(selector) { for (let at = this; at; at = at.parent) if ((at.is || []).includes(selector)) return at; return null; }
  matches(selector) { return (this.is || []).includes(selector); }
  contains(other) { for (let at = other; at; at = at.parent) if (at === this) return true; return false; }
  querySelector(selector) { return selector === 'button' ? off : null; }
  focus() { focused = this.name; }
  click() { clicked(this); }
}
let focused = '';
const label = new Element('label', null, { is: ['#exact-overview-switch label'] });
const box = new Element('box', label, { checked: true });
const question = new Element('question', null, { hidden: true });
const off = new Element('off', question, { is: ['[data-act]'], dataset: { act: 'exact-mode-off' } });
const keep = new Element('keep', question, { is: ['[data-act]'], dataset: { act: 'exact-mode-keep' } });
const parts = { label, box, off, keep };
const heard = (type, event) => {
  Object.assign(event, { held: false, ended: false, preventDefault() { this.held = true; }, stopPropagation() { this.ended = true; } });
  for (const each of capture[type] || []) each(event);
  if (!event.ended) for (const each of bubble[type] || []) each(event);
  return event;
};
const clicked = (part) => {
  if (part === box) box.checked = !box.checked;
  const event = heard('click', { target: part });
  if (part === box) { if (event.held) box.checked = !box.checked; else said.push(['turned', box.checked]); }
  if (part === label && !event.held) clicked(box);
};
const document = { documentElement: { lang: 'nl' }, body: {}, querySelectorAll: () => [],
  querySelector: (selector) => ({ '#exact-overview-switch input[type="checkbox"]': box, '.exact-mode-ask': question })[selector] ?? null,
  addEventListener: (type, listener, early) => ((early ? capture : bubble)[type] ??= []).push(listener) };
const context = { document, Element, setTimeout: (work) => waiting.push(work), carrierPressed: () => {},
  MutationObserver: class { observe() {} } };
vm.createContext(context);
vm.runInContext('(() => {' + script + '})()', context);
const seen = steps.map(([what, name]) => {
  if (what === 'click') clicked(parts[name]);
  else heard('keydown', { key: what, target: parts[name] });
  while (waiting.length) waiting.shift()();
  return { on: box.checked, asks: !question.hidden, focus: focused, sent: said.splice(0) };
});
process.stdout.write(JSON.stringify(seen));
"""


def ran(harness: str, **given):
    """What a harness says of the view's own script, run in node on the page that the harness makes."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    done = subprocess.run([node, "-e", harness], input=json.dumps({"script": view_exact.JS, **given}), capture_output=True, encoding="utf-8",
                          timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def switch_run(*steps) -> list[dict]:
    """What the page's own script makes of the presses `steps` on the switch of the test mode, which is on at the start: after each,
    whether it is on, whether the question shows, where the focus is, and what the page library was told."""
    return ran(SWITCH_HARNESS, steps=steps)


@pytest.mark.parametrize("press", [("click", "box"), ("click", "label"), ("Enter", "box")])
def test_the_test_mode_goes_off_only_after_the_question(press):
    """A press that would turn the test mode off turns nothing and tells the page library nothing: the question shows, with the focus on
    its first answer. Only "Proefstand uitzetten" turns the switch, once. Turning it on again asks nothing. The Enter key does what the
    space bar does, since the page library turns a box at Enter without telling its server."""
    asked, turned, again = switch_run(press, ("click", "off"), press)
    assert asked == {"on": True, "asks": True, "focus": "off", "sent": []}
    assert turned == {"on": False, "asks": False, "focus": "box", "sent": [["turned", False]]}
    assert again == {"on": True, "asks": False, "focus": "box", "sent": [["turned", True]]}


@pytest.mark.parametrize("answer", [("click", "keep"), ("Escape", "keep"), ("Escape", "off")])
def test_the_test_mode_stays_on_after_no(answer):
    """"Aan laten", or Escape inside the question, takes the question away, leaves the switch as it was and brings the focus back to it."""
    _, kept = switch_run(("click", "box"), answer)
    assert kept == {"on": True, "asks": False, "focus": "box", "sent": []}


# The page of the three tests below: presses on buttons of the drawn HTML, each with the count of the click as a browser gives it, the
# place of a sample, whose drop zone the page library makes anew after a file is taken away, and a dropdown with its list.
PRESS_HARNESS = r"""
const vm = require('node:vm');
const { script, clicks } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const heard = [], keyed = [], pressed = [], named = [], watches = [];
class Element {
  constructor(more = {}) { Object.assign(this, { dataset: {}, said: {}, holds: {} }, more); }
  closest(selector) { return selector === '#exact-block .block' ? this.block ?? null : selector === '[data-act]' && this.dataset.act ? this : null; }
  matches() { return false; }
  querySelector(selector) { return this.holds[selector] ?? null; }
  getAttribute(name) { return this.said[name] ?? null; }
  setAttribute(name, value) { this.said[name] = value; named.push([name, value]); }
}
const place = new Element({ holds: { '.upload-container': new Element(), '.exact-drop .ia-both': { id: 'exact-drop-po' } } });
const document = { body: {}, querySelector: () => null, querySelectorAll: (selector) => selector === '#exact-block .exact-drop-place' ? [place] : [],
  addEventListener: (type, listener) => { if (type === 'click') heard.push(listener); if (type === 'keydown') keyed.push(listener); } };
const context = { document, Element, carrierPressed: (selector) => pressed.push(selector),
  MutationObserver: class { constructor(work) { watches.push(work); } observe() {} } };
vm.createContext(context);
vm.runInContext('(() => {' + script + '})()', context);
const seen = [];
for (const [act, detail] of clicks) {
  for (const listener of heard) listener({ target: new Element({ dataset: { act } }), detail, preventDefault() {}, stopPropagation() {} });
  seen.push(pressed.splice(0));
}
const names = [named.splice(0)];
const changed = () => { for (const work of watches) work(); names.push(named.splice(0)); };
changed();
place.holds['.upload-container'] = null;             // a file stands in the place of the drop zone
changed();
place.holds['.upload-container'] = new Element();
changed();
const list = { tabIndex: 0 }, stops = [];
for (const [key, block] of [['a', { '.option-list': list }], ['Tab', {}], ['Tab', { '.option-list': list }]]) {
  for (const listener of keyed) listener({ key, target: new Element({ block: new Element({ holds: block }) }), preventDefault() {}, stopPropagation() {} });
  stops.push(list.tabIndex);
}
process.stdout.write(JSON.stringify({ seen, names, stops }));
"""


def test_a_double_click_on_a_button_of_a_step_presses_once():
    """A step's button gives its place to that of the next step, which stands under the pointer when the second click of a double click
    comes: a double click on "Volgende: testen en opslaan" tests the sample and does not save. A press by a key counts no clicks."""
    seen = ran(PRESS_HARNESS, clicks=[("exact-test-po", 1), ("exact-save-po", 2), ("exact-save-po", 1), ("exact-test-export", 0), ("something-else", 1)])["seen"]
    assert seen == [["#exact-po-savebar button.secondary"], [], ["#exact-po-savebar button.primary"], ["#export-test"], []]


# The page of the test below: the view of a set-up on its first step, with or without a sample, for a part that is set or not.
SAMPLE_HARNESS = r"""
const vm = require('node:vm');
const { script, sample, already, steps } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const heard = [], sentence = { hidden: true };
class Element { constructor(near) { this.near = near; } closest(selector) { return this.near[selector] ?? null; } }
const first = { firstElementChild: sentence };
const view = { querySelector: (selector) => ({ '.exact-first': first, '.file-preview': sample ? {} : null, '[id$="-already"] .ia-state': already ? {} : null })[selector] ?? null };
const next = new Element({ '#exact-block [data-act^="exact-step-"]:not([data-act$="-1"])': { closest: () => view } });
const chosen = new Element({ '#exact-block [id^="exact-view-"]': view, '.exact-drop-place': {} });
const document = { body: {}, querySelector: () => null, querySelectorAll: () => [], addEventListener: (type, run, down) => { if (down === true) heard.push([type, run]); } };
const context = { document, Element, MutationObserver: class { observe() {} } };
vm.createContext(context);
vm.runInContext('(() => {' + script + '})()', context);
process.stdout.write(JSON.stringify(steps.map((type) => {
  let stopped = false;
  for (const [name, run] of heard) if (name === type) run({ target: type === 'click' ? next : chosen, detail: 1, preventDefault() {}, stopPropagation() { stopped = true; } });
  return [stopped, sentence.hidden];
})));
"""


def test_a_set_up_without_a_sample_stays_on_its_first_step_and_asks_for_one():
    """"Volgende: kolommen aanwijzen" without an example went to a second step with nothing to point at. The press goes no further than
    the browser now, and "Kies eerst een voorbeeld." shows beside the button, in a live region; a sample chosen or dropped takes it away.
    A part that is set has its columns, and goes on without a sample."""
    asks, goes = [True, False], [False, True]
    assert ran(SAMPLE_HARNESS, sample=False, already=False, steps=["click", "click", "change", "click", "drop"]) == [asks, asks, goes, asks, goes]
    assert ran(SAMPLE_HARNESS, sample=True, already=False, steps=["click"]) == ran(SAMPLE_HARNESS, sample=False, already=True, steps=["click"]) == [goes]
    for part in ("po", "export", "articles"):
        assert (f'<span class="exact-first" role="status"><span hidden>{ICONS["problem"]}<span>{both("exactview:sample_first")}</span></span></span>'
                in exact_view.exact_step_nav_html(part, 1))
        assert not any("exact-first" in exact_view.exact_step_nav_html(part, step) for step in (2, 3))
    assert (STRINGS["nl"]["exactview:sample_first"], STRINGS["en"]["exactview:sample_first"]) == ("Kies eerst een voorbeeld.", "Choose a sample first.")
    # a set part opens on its second step with a check at the first one, so the empty place of the sample says how to fill it, not that a step was missed
    assert (STRINGS["nl"]["exactview:sample_none"], STRINGS["en"]["exactview:sample_none"]) == (
        "Kies in stap 1 een voorbeeld om het hier te zien.", "Choose a sample in step 1 to see it here.")


def test_the_drop_zone_is_named_by_the_words_over_it():
    """The page library's drop zone says "Drop File Here" to a screen reader, in English: it is named by the page's words that stand over
    it, also when it is made anew, and it is written once, since the script watches the page that it writes in."""
    name = ["aria-labelledby", "exact-drop-po"]
    assert ran(PRESS_HARNESS, clicks=[])["names"] == [[name], [], [], [name]]
    assert '<div class="ia-both" id="exact-drop-po">' in exact_view.exact_drop_html("po")


def test_a_dropdown_that_the_tab_key_leaves_closes_its_list():
    """The page library leaves the list of a dropdown open when the Tab key goes on to the next one, over the fields around it: a list
    shows only while its dropdown has the focus. A browser stops at a list that scrolls, which goes away under that stop: the list is
    taken out of the order of the Tab key before the browser moves on, so that one press reaches the next field."""
    assert "#settings-sections #exact-block .block:not(:focus-within) .options { display: none; }" in view_exact.CSS
    assert ran(PRESS_HARNESS, clicks=[])["stops"] == [0, 0, -1]


def test_a_chosen_answer_keeps_its_mark_under_the_pointer():
    """The page library paints a chosen radio button white, with a border of no colour, while the pointer lies on it, which is where it
    lies right after the press that chose it: in "Proefdraaien" the mark of the answer would be gone until the mouse moves on."""
    assert "#settings-sections #exact-view-tryout input:checked:hover { background-color: var(--ia-check, var(--ia-ink)); }" in view_exact.CSS


def test_a_refused_field_shows_the_focus_as_every_field_does():
    """The red edge of a refused field is its border and a line right inside it, which is a shadow, as is the mark by which a field shows
    that it has the focus: while the buyer is in the field, the red edge gives way to that."""
    boxes = view_exact._refused().split(", ")
    assert all(box.endswith(":not(:focus-within)") for box in boxes)
    assert rule(view_exact.CSS, boxes[0]) == {"border-color": "var(--ia-problem)", "box-shadow": "inset 0 0 0 1px var(--ia-problem)"}


def test_a_contrast_theme_shows_what_is_on_and_what_is_chosen():
    """In a contrast theme of Windows, which takes the grounds away: the switch of the test mode that is on, the answer chosen in
    "Proefdraaien", and the icons, whose colour of a look would stand dark on the black of such a theme."""
    themed = "(forced-colors: active)"
    assert rule(view_exact.CSS, "#settings-sections #exact-overview-switch .ia-switch input:checked", themed) == {"background": "Highlight"}
    assert rule(view_exact.CSS, '#settings-sections #exact-view-tryout input[type="radio"]', themed) == {"appearance": "auto"}
    for place, part in (("exact-block", "fact"), ("exact-block", "notice"), ("assistant-status", "fact"), ("assistant-status", "notice")):
        assert rule(view_exact.CSS, f"#settings-sections #{place} .ia-{part} > .ia-icon", themed) == {"color": "CanvasText"}


def test_a_set_up_is_whole_on_paper():
    """On paper nothing scrolls: the frame of the sample is as long as its lines, a long line goes on on the next one, and the buttons
    stand under the step and not over it."""
    assert rule(view_exact.CSS, ".exact-lines", "print") == {"max-height": "none", "overflow": "visible"}
    assert rule(view_exact.CSS, ".exact-lines li > span + span", "print") == {"white-space": "normal"}
    assert rule(view_exact.CSS, "#settings-sections #exact-block .ia-foot", "print") == {"position": "static"}


# The page of the test below: the link of a part in the overview, and what has the focus while the way back of that part is answered.
BACK_HARNESS = r"""
const { back, held } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const waiting = [], body = { id: '' }, link = { offsetParent: body, focus: () => { focused = 'link'; } };
let focused = '';
globalThis.setTimeout = (work) => waiting.push(work);
globalThis.document = { body, activeElement: held === null ? body : { id: held },
  querySelector: (selector) => (selector === '#exact-block' ? { dataset: { iaPart: 'po' } } : link) };
eval(back)();
while (waiting.length) waiting.shift()();
process.stdout.write(JSON.stringify(focused));
"""


@pytest.mark.parametrize("held, focused", [(None, "link"), ("exact-back-po", "link"), ("bar-foot-press", "")])
def test_the_way_back_moves_the_focus_only_while_it_has_it(held, focused):
    """After the way back the focus goes to the link that opened the part. It stays where it is when it is elsewhere by then: "Proefstand"
    at the foot of the bar presses the way back itself and then goes to the switch of the test mode."""
    from aid.review.page import _EXACT_BACK_FOCUS_JS
    assert ran(BACK_HARNESS, back=_EXACT_BACK_FOCUS_JS, held=held) == focused


def test_the_names_of_the_script_begin_with_the_view():
    """The script stands inside the one function of the page's script, beside those of the other views: each name that it makes at that
    level begins with "exact", so that no two scripts take the same name."""
    made = re.findall(r"^  (?:const|let|var|function) (\w+)", view_exact.JS, re.M)
    assert made and all(name.startswith("exact") for name in made), made


def test_the_price_list_opens_the_part_of_the_articles_with_the_link_of_the_overview():
    """The price list's tab opens "Export van artikelen" by a press on the link of that row: the selector of its script finds the link
    that the overview draws, which is there whether the part is set or not."""
    from aid.review.page import _PRICELIST_PART3_JS
    [selector] = re.findall(r"#exact-overview-parts (\[[^\]]+\])", _PRICELIST_PART3_JS)
    for set_up in (True, False):
        assert parts(articles=set_up).count(selector.strip("[]")) == 1


# --- the three set-ups ---

def pressed(text: str, language: str = "nl") -> list[tuple[str, str, str]]:
    """The buttons of a set-up in a language, in their order: (what it sends, its kind, its words)."""
    return [(act, kind.removeprefix(" is-"), " ".join(words(inner).split())) for kind, act, inner in
            re.findall(r'<button type="button" class="ia-btn( is-\w+)?" data-act="([\w-]+)">(.*?)</button>', said(text, language))]


def whys(text: str, language: str = "nl") -> list[str]:
    """The reasons that a piece of HTML gives in a language, in their order."""
    return [words(one) for one in re.findall(r'<span class="exact-why">(.*?)</span>(?=<span class="exact-why">|</span>|</p>)', said(text, language))]


@pytest.mark.parametrize("part, name", [("po", "Inkooporders per e-mail instellen"), ("export", "Export van orderregels instellen"),
                                        ("articles", "Export van artikelen instellen")])
@pytest.mark.parametrize("step", [1, 2, 3])
def test_a_set_up_has_its_steps_in_one_row_on_top(part, name, step):
    """The title of a set-up, the line that says what the step asks, and its three steps in one row: a step before the open one is done,
    the open one is the current step for a screen reader too, and the others come later. Each is a button that opens its step; the
    third, where the reading stands, asks for the reading first."""
    found = exact_view.exact_stepper_html(part, step)
    dutch = said(found, "nl")
    assert found.startswith('<div class="ia-both">') and words(re.search(r"<h2>(.*?)</h2>", dutch)[1]) == name
    for language, strings in STRINGS.items():
        assert words(re.search(r'<p class="ia-state">(.*?)</p>', said(found, language))[1]) == strings[f"exactview:lead:{part}:{step}"]
    items = re.findall(r'<li class="ia-stair-step" data-state="(\w+)"><button type="button" data-act="([\w-]+)"( aria-current="step")?>'
                       r'<i class="ia-stair-no" aria-hidden="true"><b>(\d)</b>(<svg.*?</svg>)</i><span class="ia-stair-name">(.*?)</span></button></li>', dutch)
    assert [state for state, *_ in items] == [["on", "later", "later"], ["ok", "on", "later"], ["ok", "ok", "on"]][step - 1]
    assert [bool(current) for _, _, current, *_ in items] == [n == step for n in (1, 2, 3)]
    assert [act for _, act, *_ in items] == [f"exact-step-{part}-1", f"exact-step-{part}-2", f"exact-step-{part}-3" if step == 3 else f"exact-test-{part}"]
    assert [(number, icon, words(word)) for *_, number, icon, word in items] == [
        ("1", ICONS["check"], "Voorbeeld kiezen"), ("2", ICONS["check"], "Kolommen aanwijzen"), ("3", ICONS["check"], "Testen en opslaan")]
    [(named, label)] = re.findall(r'<ol class="ia-steps" aria-labelledby="([\w-]+)">.*?</ol><span class="ia-sr" id="\1">(.*?)</span></div>$', dutch)
    assert (named, words(label)) == (f"exact-steps-{part}", "Stappen van dit deel")


def test_each_step_has_one_filled_button_and_the_way_back():
    """The buttons of a step, the one to press next first and the only one that is filled: to the second step; to the reading of the
    sample, which opens the last step; and there the save, with "Opnieuw testen". From the second step on, "Vorige"."""
    nav = exact_view.exact_step_nav_html
    assert pressed(nav("po", 1)) == [("exact-step-po-2", "primary", "Volgende: kolommen aanwijzen")]
    assert pressed(nav("po", 2)) == [("exact-test-po", "primary", "Volgende: testen en opslaan"), ("exact-step-po-1", "quiet", "Vorige")]
    assert pressed(nav("po", 3)) == [("exact-save-po", "primary", "Opmaak opslaan"), ("exact-test-po", "", "Opnieuw testen"),
                                     ("exact-step-po-2", "quiet", "Vorige")]
    assert pressed(nav("export", 3))[0] == ("exact-save-export", "primary", "Exportkolommen opslaan")
    assert pressed(nav("articles", 3), "en")[0] == ("exact-save-articles", "primary", STRINGS["en"]["exact_articles_save"])
    assert pressed(nav("articles", 2), "en") == [("exact-test-articles", "primary", "Next: test and save"), ("exact-step-articles-1", "quiet", "Previous")]
    for step in (1, 2, 3):
        assert words(re.search(r'<span class="exact-busy">(.*?)</span></\w+>$', said(nav("po", step), "nl"))[1]) == "Het voorbeeld wordt gelezen."


def test_a_button_of_a_step_is_never_turned_into_that_of_another():
    """The page library changes HTML in place where the kind of an element stays the same. The buttons of each step stand in an element of
    their own kind, so that those of another step are new ones: a press begun on "Volgende: testen en opslaan" never ends on
    "Opmaak opslaan", and the focus does not wait on a save that the buyer did not see."""
    outer = [re.match(r"<(\w+) class=\"ia-both exact-nav\">", exact_view.exact_step_nav_html("po", step))[1] for step in (1, 2, 3)]
    assert len(set(outer)) == 3, outer


def test_the_sample_stands_line_by_line_with_the_title_row_marked():
    """The first page of the sample beside the fields: each line with the number that "of op regel" takes, as text whatever stands in it;
    the row that "Kopregel zoeken" found is marked, once; under them what is not shown."""
    lines = [["1", "Voorbeeldbedrijf <b>B.V.</b> & zoon"], ["2", "Artikel  Aantal Prijs"], ["3", "KM-0001 5 12,50"], ["4", "Artikel Aantal Prijs"]]
    more = {language: strings["exact_page_more"].format(n=60) for language, strings in STRINGS.items()}
    found = exact_view.exact_page_html(lines, more, ["Artikel", "Aantal", "Prijs"])
    assert "<b>B.V." not in found
    shown = re.findall(r'<li( aria-current="true")?><span>(\d+)</span><span>(.*?)</span></li>', found)
    assert [(bool(mark), number, words(text)) for mark, number, text in shown] == [(n == 2, number, text) for n, (number, text) in enumerate(lines, 1)]
    [(name, named)] = re.findall(r'<h3 class="ia-sub" id="([\w-]+)">.*?</h3><ol class="exact-lines" tabindex="0" aria-labelledby="([\w-]+)">', found)
    assert name == named and words(said(found, "nl")).startswith("Het voorbeeld, regel voor regel")
    assert words(said(found, "en")).endswith(more["en"])
    assert "aria-current" not in exact_view.exact_page_html(lines, None, []) and "aria-current" not in exact_view.exact_page_html(lines, None, ["Anders"])
    whole = exact_view.exact_page_html(lines, {"nl": "", "en": ""}, ["Artikel", "Aantal", "Prijs"])                  # a page of 60 lines or fewer
    assert whole.endswith("</ol></div>") and whole.count("<li") == 4


def test_without_a_sample_or_with_one_that_cannot_be_read_the_place_of_its_lines_says_so():
    """No sample yet: where to choose it. A sample without text, or one that cannot be opened: the reason stands there once more."""
    for language, strings in STRINGS.items():
        assert words(said(exact_view.exact_page_html([]), language)) == strings["exactview:sample"] + strings["exactview:sample_none"]
        why = {other: texts["exact_problem:scan"] for other, texts in STRINGS.items()}
        assert words(said(exact_view.exact_page_html([], why), language)) == strings["exactview:sample"] + strings["exact_problem:scan"]
        assert words(said(exact_view.exact_rows_html("export", [], []), language)) == strings["exact_export_head"] + strings["exactview:sample_none"]
        assert words(said(exact_view.exact_rows_html("export", [], [], None, why), language)) == strings["exact_export_head"] + strings["exact_problem:scan"]
    assert 'class="ia-both exact-rows is-empty"' in exact_view.exact_rows_html("export", [], [])
    assert exact_view.exact_page_html([]).startswith('<div class="ia-both is-empty">') and "is-empty" not in exact_view.exact_page_html([("1", "Artikel")])
    nothing = {"nl": "", "en": ""}
    assert exact_view.exact_page_html([], nothing) == exact_view.exact_page_html([]) and exact_view.exact_rows_html("po", [], [], None, nothing) == (
        exact_view.exact_rows_html("po", [], []))


@pytest.mark.parametrize("part, sample", [("po", "exact-po-lines"), ("export", "export-rows"), ("articles", "articles-rows-drawn")])
def test_the_first_step_is_not_drawn_as_done_while_there_is_no_sample(part, sample):
    """"Wijzigen" opens a part that is set on its second step, on a page that holds no sample yet. The first step showed a check mark there
    beside the line that asks for a sample; it keeps its number until there is one."""
    first = f'#exact-view-{part}:has(#{sample} .is-empty) .ia-stair-step:first-child[data-state="ok"] .ia-stair-no'
    assert rule(view_exact.CSS, first) == {"color": "var(--ia-muted)", "background": "none", "border-color": "var(--ia-control)"}
    assert rule(view_exact.CSS, f"{first} b") == {"display": "block"} and rule(view_exact.CSS, f"{first} .ia-icon") == {"display": "none"}


def test_the_first_rows_of_an_export_stand_as_in_a_spreadsheet_with_the_row_of_the_titles_marked():
    """The first rows of the sample of an export, each with its number and its cells as text, the columns by their letters; the row with
    the column names is marked, for a screen reader too."""
    head = [["1", "Openstaande regels", ""], ["2", "Artikel", "<i>Prijs</i>"], ["3", "KM-0001", "12,50"]]
    found = exact_view.exact_rows_html("articles", ["A", "B"], head, 2)
    assert "<i>" not in found
    table = re.findall(r"<tr(.*?)>(.*?)</tr>", said(found, "nl"))
    assert [words(cell) for cell in re.findall(r"<th.*?>(.*?)</th>", table[0][1])] == ["Rij", "A", "B"]
    assert [[words(cell) for cell in re.findall(r"<t[dh].*?>(.*?)</t[dh]>", row)] for _, row in table[1:]] == head
    assert [mark for mark, _ in table[1:]] == ["", ' class="is-group" aria-current="true"', ""]
    [(name, named)] = re.findall(r'<h3 class="ia-sub" id="([\w-]+)">.*?</h3><div class="exact-scroll" tabindex="0" role="group" aria-labelledby="([\w-]+)">', found)
    assert name == named == "exact-rows-articles"


def test_the_sample_scrolls_in_a_frame_that_follows_the_window_only_where_there_is_room():
    """The lines of a pdf and the first rows of an export scroll inside a frame of their own. The frame of the rows is as high as the
    window has room for, so that the fields above it and the buttons under it stay in sight; in a window under 1100 x 600 px, and so at
    200 percent zoom, it is as high as its rows and the page scrolls, so that no frame shrinks to a row or two."""
    [wide] = re.findall(r"@media \(min-width: 1100px\) and \(min-height: 600px\) \{\n((?:  [^\n]*\n)*)\}", view_exact.CSS)
    assert view_exact.CSS.count("100vh - ") - view_exact.CSS.count("#assistant-log textarea { max-height: clamp(140px, calc(100vh - ") == 3
    assert wide.count("100vh") == 3 == wide.count(".exact-scroll { max-height: clamp(96px, 100vh - ")
    for frame in (".exact-lines", ".exact-scroll"):
        assert re.search(r"^" + re.escape(frame) + r" \{[^}]*overflow: auto;", view_exact.CSS, re.M), frame


def test_the_foot_of_a_set_up_covers_no_field():
    """The buttons of a step stay in sight at the foot of the work, over what scrolls under them: a field that takes the focus comes to
    stand above them, no label shows through them, and in a window under 600 px high, and so at 200 percent zoom, where they would cover
    a quarter of the work, they stand under the step as the rest of the page does."""
    rules = view_exact.CSS
    assert '#settings-sections #exact-block [data-testid="block-info"] { z-index: auto; }' in rules
    assert re.search(r"^#settings-sections #exact-block \[id\^=\"exact-view-\"\] > :not\(\.ia-foot\) :is\(input, textarea, button, summary, \[tabindex\]\) "
                     r"\{ scroll-margin-bottom: 80px; \}$", rules, re.M)
    low = re.search(r"@media \(max-height: 599\.98px\) \{\n((?:  [^\n]*\n)*)\}", rules)[1]
    assert "#settings-sections #exact-block .ia-foot { position: static;" in low


def reading(language: str, **changes) -> Reading:
    strings = STRINGS[language]
    return Reading(**({"line": strings["exact_read"].format(n=2, answer=strings["exact_yes"]), "values": [(strings["exact_header:po_reference"], "250106")],
                       "columns": [strings["exact_meaning:item_code"], strings["exact_meaning:unit_price"]],
                       "rows": [["KM-<1>", "12.5 (12,50)"], ["KM-2", "3"]], "numbers": (1,)} | changes))


def in_both(**changes) -> dict[str, Reading]:
    """A reading in each language; a change that differs per language is a function of its texts."""
    return {language: reading(language, **{name: value(strings) if callable(value) else value for name, value in changes.items()})
            for language, strings in STRINGS.items()}


def each(key: str, **values) -> dict[str, list[str]]:
    """One reason, by its key, in each language."""
    return {language: [strings[key].format(**values)] for language, strings in STRINGS.items()}


def verdict(text: str, language: str = "nl") -> tuple[str, str, str]:
    """The verdict on top of a reading in a language: (its tone, its title, what it says under it before the reasons)."""
    [(tone, icon, title, told)] = re.findall(r'^<div class="ia-both"><div(?: role="status")?><div class="ia-notice is-large tone-(\w+)">(<svg.*?</svg>)'
                                             r"<p><b>(.*?)</b>(.*?)</p></div></div>", said(text, language))
    assert icon == ICONS[tone]
    return tone, words(title), words(told.split('<span class="exact-why">')[0]).strip()


def test_a_reading_without_a_problem_asks_to_compare_it_and_to_save():
    """The last step of a set-up after a good reading: one verdict in the tone of a success, made of the sentence that says what was read;
    the values above the table by their names, and the table, with its numbers at the right, as text whatever stands in it."""
    found = exact_view.exact_reading_html(in_both())
    assert verdict(found) == ("done", "Het voorbeeld is gelezen: 2 orderregels",
                              "Klopt alles met de inkooporder in Exact? Sla dan de opmaak op. Het totaal is te berekenen: ja.")
    assert verdict(found, "en")[1] == "The sample was read: 2 order lines"
    assert re.findall(r'<dl class="exact-values"><div><dt>(.*?)</dt><dd>(.*?)</dd></div></dl>', said(found, "en"))[0][1] == "250106"
    table = re.search(r'<table class="ia-table">(.*?)</table>', said(found, "nl"))[1]
    assert [words(cell) for cell in re.findall(r"<th.*?>(.*?)</th>", table)] == ["Artikelcode", "Prijs"]
    assert "<1>" not in table and [(end, words(cell)) for end, cell in re.findall(r"<td( class=\"ia-end-num\")?>(.*?)</td>", table)] == [
        ("", "KM-<1>"), (' class="ia-end-num"', "12.5 (12,50)"), ("", "KM-2"), (' class="ia-end-num"', "3")]
    assert whys(found) == [] and STRINGS["nl"]["exactview:remarks"] not in found


def test_a_code_or_a_date_of_a_reading_never_breaks_at_its_hyphen():
    """A column of longer texts may take more lines, at its spaces only, since a code or a date that breaks at a hyphen reads badly. The
    style rules hold a cell of another column, and each part with a hyphen, on one line."""
    found = exact_view.exact_reading_html(in_both(columns=lambda strings: ["Code", "Text", "Price", "Quantity"], numbers=(2, 3),
                                                  rows=[("KM-2303", "Slang <10 mm>, op-maat", "3.2 (3,20)", "25"),
                                                        ("st (pc)", "Kogelkraan", "1234.5 (1.234,50)", "1000 (1.000)")]))
    assert re.findall(r"<td(.*?)>(.*?)</td>", said(found, "nl")) == [
        ("", "<span>KM-2303</span>"), (' class="exact-long"', "Slang &lt;10 mm&gt;, <span>op-maat</span>"),
        (' class="ia-end-num"', "3.2 (3,20)"), (' class="ia-end-num"', "25"),
        ("", "st (pc)"), (' class="exact-long"', "Kogelkraan"), (' class="ia-end-num"', "1234.5 (1.234,50)"), (' class="ia-end-num"', "1000 (1.000)")]


def test_a_number_is_broken_only_where_a_table_has_many_columns():
    """A number in both its forms stands on one line, while a longer text beside it takes a second one. Only in a table of nine columns or
    more, which has no room for that in a window of 1280 x 720, does a longer number break between its two forms."""
    def prices(columns: int) -> list[str]:
        found = exact_view.exact_reading_html(in_both(columns=lambda strings: [f"c{n}" for n in range(columns)], numbers=(1,),
                                                      rows=[["Hydraulische slang 10 mm", "1234.5 (1.234,50)", *["x"] * (columns - 2)]]))
        return re.findall(r"<td class=\"(.*?)\">", said(found, "nl"))

    assert prices(8) == ["exact-long", "ia-end-num"]
    assert prices(9) == ["exact-long", "ia-end-num exact-long"]


def test_a_date_above_a_reading_has_no_wide_hyphens():
    """The values above the table of a reading are no column of numbers: in figures of one width the hyphens of a date stand wide apart."""
    assert "font-variant-numeric" not in rule(view_exact.CSS, ".exact-values dd")


def test_the_columns_of_a_reading_stand_closer_together_in_a_small_window():
    """The reading of an export has nine columns or more. A window of 1280 px leaves 848 px for them in a glass look: with the margins of
    a wide window the title of the last column fell outside the frame of the table. The rule of a wide window names both kinds of cell
    without a bracket: the page library writes its own class into an ":is(th, td)", which makes a rule heavier than one in "@media"."""
    small = re.search(r"@media \(max-width: 1319\.98px\) \{\n((?:  [^\n]*\n)*)\}", view_exact.CSS)[1]
    assert "  .exact-wide .ia-table th, .exact-wide .ia-table td { padding-left: 6px; padding-right: 6px; }\n" in small
    assert "\n.exact-wide .ia-table th, .exact-wide .ia-table td { padding: 7px 8px; }\n" in view_exact.CSS
    assert ".ia-table :is(" not in view_exact.CSS


def test_a_count_line_of_one_sentence_is_the_title_of_its_verdict():
    line = lambda strings: strings["exact_articles_read"].format(articles=strings["pricelist_articles_one"], passed=strings["pricelist_passed_one"])
    tone, title, told = verdict(exact_view.exact_reading_html(in_both(line=line, values=())))
    assert (tone, told) == ("done", "") and title == line(STRINGS["nl"]).rstrip(".")


def test_what_the_reader_passed_over_stands_under_the_verdict():
    """The remarks of a reading are no problem: they stand under "Let op", and the verdict stays that of a good reading."""
    found = exact_view.exact_reading_html(in_both(remarks=lambda strings: [strings["exact_warning:ended"].format(page=2), strings["exact_warning:passed"].format(line=4)]))
    assert verdict(found)[0] == "done" and whys(found) == []
    for language, strings in STRINGS.items():
        block = re.search(r'<div class="exact-remarks"><b>(.*?)</b><ul>(.*?)</ul></div>', said(found, language))
        assert words(block[1]) == strings["exactview:remarks"]
        assert [words(one) for one in re.findall(r"<li>(.*?)</li>", block[2])] == [strings["exact_warning:ended"].format(page=2),
                                                                                  strings["exact_warning:passed"].format(line=4)]


def test_a_reading_with_a_problem_never_looks_like_a_good_one():
    """Every way in which the last step can say that something is not right: a problem of the reading, a sender that is refused after a good
    reading, a form that gave no reading, a save that was refused, and a sample that was not tested. None of them has the mark of a
    success; the reasons stand in the verdict, each in both languages, and what was read stays under it."""
    wrong = in_both(line="", problems=lambda strings: [strings["exact_problem:no_number"], strings["exact_problem:no_quantity"].format(line="<3>")])
    found = exact_view.exact_reading_html(wrong)
    assert verdict(found)[:2] == ("attention", "Het voorbeeld is nog niet goed gelezen") and "250106" in found and "<3>" not in found
    assert whys(found, "en") == [STRINGS["en"]["exact_problem:no_number"], STRINGS["en"]["exact_problem:no_quantity"].format(line="<3>")]
    sender = each("exact_problem:sender", text="info@")
    found = exact_view.exact_reading_html(in_both(), sender)
    assert verdict(found) == ("attention", "Dit kan nog niet worden opgeslagen", "Ga terug naar stap 1 en pas de afzender aan.") and whys(found) == sender["nl"]
    assert "Sla dan de opmaak op" not in found                                 # the good reading's own advice waits for the sender
    assert len(whys(exact_view.exact_reading_html(wrong, sender))) == 3
    none = each("exact_problem:no_sample")
    found = exact_view.exact_reading_html(None, none)
    assert verdict(found) == ("attention", "Het voorbeeld is nog niet getest", "") and whys(found) == none["nl"] and "<table" not in found
    refused = exact_view.exact_reading_html(in_both(problems=lambda strings: wrong["nl" if strings is STRINGS["nl"] else "en"].problems), sender, refused=True)
    assert "Sla dan de opmaak op" not in refused
    assert verdict(refused) == ("problem", "Niet opgeslagen", "") and len(whys(refused)) == 3 and "250106" in refused
    assert verdict(exact_view.exact_reading_html()) == ("info", "Het voorbeeld is nog niet getest", STRINGS["nl"]["exactview:untested_text"])


def test_the_count_line_of_an_export_stays_beside_its_problems():
    """An export says what was read also when something is wrong with it: the count line stands under the verdict, which is not made of it."""
    line = lambda strings: strings["exact_export_read"].format(orders="4", passed="5", below=strings["exact_export_first"])
    found = exact_view.exact_reading_html(in_both(line=line, problems=lambda strings: [strings["exact_export_problem:no_lines"]]))
    assert verdict(found)[0] == "attention"
    assert words(re.search(r'<p class="ia-text exact-line">(.*?)</p>', said(found, "nl"))[1]) == line(STRINGS["nl"])
    assert 'class="ia-text exact-line"' not in exact_view.exact_reading_html(in_both(line=line))


@pytest.mark.parametrize("key, rest", [("exact_saved", True), ("exact_export_saved", False)])
def test_a_save_that_was_written_says_so_in_both_languages(key, rest):
    """After a save the verdict is "Opgeslagen" with what happens next, in both languages, whatever language the answer was given in; the
    reading stays under it, without the sentence that asked to save."""
    for language, strings in STRINGS.items():
        found = exact_view.exact_reading_html(in_both(), saved=exact_view.each_language(strings[key]))
        for other, texts in STRINGS.items():
            tone, title, told = verdict(found, other)
            assert (tone, title) == ("done", texts["exactview:saved"])
            assert told == (texts[key].partition(". ")[2] if rest else "")
        assert "250106" in found and 'class="ia-text exact-line"' not in found


def test_an_answer_of_a_save_is_known_in_both_languages():
    """The sentence by which a save was refused stands in the page in both languages: it is found by its template among the answers that
    a save gives, with the values in it, and the beginning that the verdict already says is taken off. An answer that is none of them
    stands as it was given."""
    for strings in STRINGS.values():
        for key, values in (("exact_changed", {}), ("exact_export_changed", {}), ("settings_failed", {"code": "OSError"}), ("settings_file_write_route", {}),
                            ("settings_file_unreadable", {"fields": ""})):
            assert exact_view.each_language(strings[key].format(**values)) == {language: texts[key].format(**values) for language, texts in STRINGS.items()}, key
        assert exact_view.each_language("Iets <anders>") == dict.fromkeys(STRINGS, "Iets <anders>")
        told = exact_view.each_language(strings["exact_changed"])
        found = exact_view.exact_reading_html(None, {language: [text] for language, text in told.items()}, refused=True)
        assert verdict(found)[:2] == ("problem", "Niet opgeslagen")
        assert whys(found) == ["De koppeling is intussen op een andere plek gewijzigd. Open het tabblad Instellingen opnieuw en kijk de opmaak na."]


def test_a_refused_test_says_why_beside_its_button_and_names_the_fields():
    """"Testen" without a reading: the reasons, in both languages, and the fields at fault as data, by which the style rules give each its
    red edge. Without a reason the line is empty and names no field."""
    why = {language: [strings["exact_problem:po_label"], strings["exact_problem:sender"].format(text="<x>")] for language, strings in STRINGS.items()}
    found = exact_view.exact_answer_html(why, ["po_label", "columns-3", "senders"])
    assert found.startswith('<div class="ia-both exact-answer" data-refused="po_label columns-3 senders">') and "<x>" not in found
    assert whys(found) == why["nl"] and whys(found, "en") == why["en"] and ICONS["problem"] in found
    assert exact_view.exact_answer_html() == '<div class="ia-both exact-answer" data-refused=""></div>'
    assert exact_view.exact_answer_html({language: [] for language in STRINGS}, []) == exact_view.exact_answer_html()


def test_a_screen_reader_hears_each_answer_of_a_set_up_once():
    """The note of each set-up stands in the page out of sight, where the page's script marks it as read out: it holds the reasons of a
    refused "Testen" and the answer of a save, so that what is drawn of these does not say it again. After a reading the note is empty, and
    the verdict is a status of its own."""
    why, saved = each("exact_problem:po_label"), exact_view.each_language(STRINGS["nl"]["exact_saved"])
    for found in (exact_view.exact_reading_html(), exact_view.exact_reading_html(in_both()),
                  exact_view.exact_reading_html(in_both(problems=lambda strings: [strings["exact_problem:po_label"]]))):
        assert found.startswith('<div class="ia-both"><div role="status"><div class="ia-notice ') and found.count("role=") == 1
    for found in (exact_view.exact_reading_html(None, why), exact_view.exact_reading_html(in_both(), why), exact_view.exact_reading_html(None, why, refused=True),
                  exact_view.exact_reading_html(in_both(), saved=saved), exact_view.exact_answer_html(why, ["po_label"])):
        assert "role=" not in found and "aria-live" not in found
    for note in ("exact-note", "export-note", "articles-note"):
        place = f"#settings-sections #exact-block #{note}"
        [box] = re.findall(re.escape(place) + r"(?:, [^{\n]*)? \{([^}]*)\}", view_exact.CSS)
        [text] = re.findall(re.escape(place) + r" \.prose \*(?:, [^{\n]*)? \{([^}]*)\}", view_exact.CSS)
        assert box.strip() == "position: absolute; width: 1px; height: 1px;" and text.strip() == "font-size: 0; line-height: 0; color: transparent;", note


def test_a_part_that_is_set_says_so_above_its_sample():
    """A set-up of a part that is set already: that its settings stand in the second step. Nothing for a part that is not set."""
    found = exact_view.exact_already_html(True)
    assert f'<p class="ia-state tone-done">{ICONS["done"]}' in found and words(said(found, "en")) == STRINGS["en"]["exactview:already"]
    assert exact_view.exact_already_html(False) == ""


@pytest.mark.parametrize("part, kind", [("po", "pdf"), ("export", "sheet"), ("articles", "sheet")])
def test_the_place_for_a_sample_says_what_to_drop_there(part, kind):
    """The words over the drop zone of the page library, in both languages, under an id by which the script names the zone."""
    found = exact_view.exact_drop_html(part)
    assert found.startswith(f'<div class="ia-both" id="exact-drop-{part}">') and ICONS["upload"] in found
    for language, strings in STRINGS.items():
        assert [words(one) for one in re.findall(r"<(?:b|small)>(.*?)</(?:b|small)>", said(found, language))] == [
            strings[f"exactview:drop:{part}"], strings[f"exactview:drop:{kind}"]]


def test_the_headings_of_a_set_up_hold_the_whole_helps_of_today():
    """The headings of the second step, with a line that says what is asked, and the label of the sender, each with its whole helps behind
    the "?"."""
    found = exact_view.exact_sub_html("exactview:above", "exactview:above_sub", "exact_help:po_label", "exact_help:label")
    assert words(said(re.search(r'<h3 class="ia-sub">(.*?)</h3>', found)[1], "nl")) == "Boven de tabel het woord op de pdf direct voor de waarde"
    assert exact_view.question("exact_help:po_label", "exact_help:label") in found and found.startswith('<div class="ia-both"><div class="exact-sub">')
    alone = exact_view.exact_sub_html("exactview:columns")                                    # without words beside it, and without a help
    assert "<small>" not in alone and "<details" not in alone and words(said(alone, "nl")) == STRINGS["nl"]["exactview:columns"]
    label = exact_view.exact_label_html("exact_field:senders", "exact_help:senders")
    assert words(said(label.split("<details")[0], "en")) == STRINGS["en"]["exact_field:senders"] and exact_view.question("exact_help:senders") in label


# --- the answers ---

# The answers of the section that tell that something was done, and those that only inform; every other answer is a refusal.
DONE = {"exact_saved", "exact_export_saved", "exact_title_found", "exactview:found_one", "settings_buyer_saved", "tryout_saved", "tryout_saved_reader",
        "tryout_saved_open", "tryout_saved_open_one", "tryout_made", "tryout_given", "tryout_cart_made"}
INFORMS = {"exact_page_more", "exact_title_saved_long", "settings_buyer_unchanged", "tryout_none_known"}
REFUSED = {"exact_not_saved", "exact_changed", "exact_export_changed", "exact_number_changed", "exact_title_missing", "exact_title_long",
           "exact_export_unopenable", "tryout_switch_refilled", "tryout_not_offered", "tryout_refused", "settings_failed", "settings_not_saved",
           "settings_file_unreadable", "settings_file_write_route", "settings_buyer_refused", "settings_buyer_refilled"}
KINDS = ("exact_problem:", "exact_export_problem:", "exact_articles_problem:", "exact_export_refused:", "exact_warning:")


@pytest.mark.parametrize("language", list(STRINGS))
@pytest.mark.parametrize("value", ["12", "Opgeslagen.", "a. b"])
def test_only_what_was_done_gets_the_mark_of_a_success(language, value):
    """The tone of every answer the section can give, whatever stands in it: done for what was saved, found or made, information for what
    only informs, and a problem for every other answer, so that a refusal never gets the check of a success. An answer that was taken
    away has no tone."""
    strings = STRINGS[language]
    refused = REFUSED | {key for key in strings if key.startswith(KINDS)}
    assert len(refused) > len(REFUSED) + 50
    for tone, keys in (("done", DONE), ("info", INFORMS), ("problem", refused)):
        for key in sorted(keys):
            assert exact_view.answer_tone(re.sub(r"\{\w+\}", value, strings[key])) == tone, key
    both_told = strings["tryout_saved_reader"].format(service=value) + strings["tryout_saved_open"].format(n=3).removeprefix(strings["tryout_saved"])
    assert exact_view.answer_tone(both_told) == "done"                          # two things told after one save
    assert exact_view.answer_tone("") == exact_view.answer_tone("  ") == ""
