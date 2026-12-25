"""Tests of the layout of "Extra functies" (aid/review/view_extras.py): two columns of switches and one pane, the explanation of the chosen
function alone, the sign of a missing need in the tone of attention only where it asks for something, the answers in the pane or at the
foot of a narrow window, and the script that keeps which function is chosen."""
import re

from aid.review import extras, extras_section, look, view_extras, view_rules, view_settings
from aid.review.i18n import STRINGS
from aid.review.layout import both
from aid.tests.css_rules import blocks, check_bans, rule

NARROW, SMALL = "(max-width: 1239.98px)", "(max-width: 760px)"
CHOSEN = "#extras-rows:has(.ia-extra[data-ia-chosen])"


def test_the_rules_and_the_script_come_right_after_those_of_the_buyers_rules():
    """They are joined by aid/review/look.py with those of the other views, and so stand after the older rules of the section."""
    assert view_rules.CSS + view_extras.CSS in look.PAGE_CSS and view_rules.JS + view_extras.JS in look.PAGE_JS
    check_bans(view_extras.CSS)
    assert "__" not in view_extras.CSS                                         # every place in the text is filled


def test_the_functions_stand_in_two_columns_beside_one_pane():
    """At 1366 px a row is 32 px high, so that the 22 functions and their six groups stand in one screen, and the explanation has the
    width of the pane. The rows and the columns are no place of their own for it, or it would not stand in the pane."""
    css = view_extras.CSS
    whole = rule(css, "#extras-rows")
    assert whole["position"] == "relative" and whole["grid-template-columns"].endswith("var(--ia-extra-pane)")
    assert rule(css, "#extras-rows .ia-extra-row")["min-height"] == "32px"
    about = rule(css, "#extras-rows .ia-extra-about")
    assert about["position"] == "absolute" and "var(--ia-extra-pane)" in about["width"]
    for part in ("#extras-rows .ia-extra-side", "#extras-rows .ia-extra", "#extras-pane"):
        assert rule(css, part)["position"] == "static", part
    assert rule(css, "#extras-pane")["padding"].startswith("var(--ia-extra-high) ") and whole["--ia-extra-high"] == "0px"
    assert {group for groups in extras_section.COLUMNS for group in groups} == {extra.group for extra in extras.EXTRAS}
    # no box in the section: the one line is that of the pane
    assert rule(css, "#extras-pane")["border-left"] == "1px solid var(--ia-line)"
    assert not [head for media, listed in blocks(css).items() for head, body in listed if "box-shadow" in body and body["box-shadow"] != "none"]


def test_only_the_explanation_of_the_chosen_function_shows_and_the_hint_while_none_is():
    css = view_extras.CSS
    assert rule(css, "#extras-rows .ia-extra:not([data-ia-chosen]) > .ia-extra-about") == {"display": "none"}
    assert rule(css, f"{CHOSEN} #extras-hint")["display"] == "none" and rule(css, f"{CHOSEN} #advised-answer")["display"] == "none"
    assert rule(css, f"{CHOSEN} #extras-hint", NARROW)["display"] == "block"             # there it stands above the functions
    assert rule(css, "#extras-rows #extras-note[data-ia-other]")["display"] == "none"    # the answer about another function


def test_the_sign_of_a_missing_need_has_the_tone_of_attention_only_where_it_asks_for_something():
    """Grey while the function is off and could go on; in the tone while it is on, or a number above 1, or when it cannot go on at all."""
    css = view_extras.CSS
    assert rule(css, ".ia-extra-lacks")["color"] == "var(--ia-muted)" and rule(css, ".ia-extra .ia-need > .ia-icon")["color"] == "var(--ia-muted)"
    [toned] = [head for head, body in blocks(css)[""] if body.get("color") == "var(--ia-attention)"]
    states = (".ia-extra-row input:checked", '.ia-seg input:checked:not([value="1"])', ".ia-need.is-refusing")
    assert toned.split(", ") == [f".ia-extra:has({state}) {part}" for state in states for part in (".ia-extra-lacks", ".ia-need.tone-attention > .ia-icon")]
    assert rule(css, ".ia-extra:has(.ia-need.tone-attention) .ia-extra-name > .ia-extra-lacks")["display"] == "inline-flex"


def test_a_row_without_a_switch_says_at_its_end_how_it_stands():
    css = view_extras.CSS
    assert rule(css, ".ia-extra-now > span")["display"] == "none"
    for number in range(extras.PARALLEL[0], extras.PARALLEL[1] + 1):
        assert rule(css, f'.ia-extra:has(.ia-seg input[value="{number}"]:checked) .ia-extra-now > .is-{number}')["display"] == "inline"
    assert rule(css, ".ia-extra:has(textarea:placeholder-shown) .ia-extra-now > .is-none")["display"] == "inline"
    assert rule(css, ".ia-extra:has(textarea:not(:placeholder-shown)) .ia-extra-now > .is-set")["display"] == "inline"


def test_the_mark_of_a_refused_field_goes_under_a_long_name_and_does_not_press_it_together():
    """Beside it the name "Vracht en verpakking overnemen" stood in three narrow lines."""
    named = rule(view_extras.CSS, ".ia-extra[data-ia-refused] .ia-extra-name")
    assert (named["flex-wrap"], named["row-gap"]) == ("wrap", "0")
    assert rule(view_extras.CSS, ".ia-extra[data-ia-refused] .ia-extra-name > span:first-child")["max-width"] == "calc(100% - 22px)"     # the star beside it


def test_the_button_of_the_holidays_stays_in_its_column():
    """Its words are the longest of the section: at 1280 px it stood 27 px out of the column, close to the edge of the window."""
    button = rule(view_extras.CSS, "#extras-rows #extra-holidays")
    assert (button["max-width"], button["padding-inline"], button["white-space"]) == ("100%", "13px", "normal")


def test_the_help_under_the_free_days_does_not_break_a_day_in_two():
    """A browser breaks a line after a hyphen: with the sentence on one line the day stood there as "28-" and "12-2026"."""
    assert rule(view_extras.CSS, "#extras-rows #extra-non_working_days div.info-text")["text-wrap"] == "balance"


def test_in_a_narrow_window_the_explanation_opens_under_its_row_and_the_answer_stays_in_view():
    css = view_extras.CSS
    assert rule(css, "#extras-rows .ia-extra-about", NARROW)["position"] == "static"
    assert rule(css, "#extras-rows #extras-pane", NARROW)["display"] == "contents"
    note = rule(css, "#extras-rows #extras-note", NARROW)
    assert (note["position"], note["bottom"]) == ("sticky", "0") and rule(css, "#extras-rows #extras-note")["background"] == "var(--ia-surface)"
    # in one column the second half keeps the room above its first group
    assert rule(css, "#extras-rows .ia-extra-side + .ia-extra-side > .block.ia-extra-head:first-child", SMALL)["margin-top"] == "24px"


def test_the_words_of_the_fields_follow_the_language_at_once():
    """The headings and the explanations hold both languages; the words of the page library's own parts are written by the script of the
    settings, which knows the name of the section too."""
    words = view_settings._words()
    assert words["names"]["extras"] == {language: STRINGS[language]["settings_section:extras"] for language in STRINGS}
    parts = dict(map(tuple, ((place, tuple(text.values())) for place, text in words["parts"])))
    for place, key in view_extras.WORDS.items():
        assert parts[place] == tuple(STRINGS[language][key] for language in STRINGS), place
    assert both("extra_pick") in extras.hint_html()
    # and again when the page library makes a part, which may come after the press: the section itself, and the fields of a function put on
    assert "settingsNamed();" in view_extras.JS and "new MutationObserver(settingsNamed)" in view_extras.JS


def test_the_script_keeps_the_choice_in_the_page_and_asks_the_server_nothing():
    js = view_extras.JS
    names = re.findall(r"^  (?:const|let|function) (\w+)", js, re.M)
    assert "note.scrollIntoView({ block: 'nearest' })" in js          # an answer under a long explanation comes into view in a low window
    assert names and all(name.startswith("extra") for name in names) and len(names) == len(set(names))
    assert "http" not in js and "fetch" not in js and "trigger(" not in js and "carrierPressed" not in js
    for part in ("one.toggleAttribute('data-ia-chosen', one === row);", "press.setAttribute('aria-current', 'true')",
                 "rows.style.setProperty('--ia-extra-high'", "new ResizeObserver(() => { extraMeasured(); extraInView(); })",
                 "if (name) { extraChosen(name.dataset.extra); return; }",                    # a press on the name chooses, and nothing else
                 "if (!extraPointer && ",                                                     # what is under a pointer that is down does not move
                 "note.className.match(/(?:^| )ia-of-([a-z_]+)/)", "note.toggleAttribute('data-ia-other', other && !named);",
                 "if (next) { next.focus({ preventScroll: true }); return; }"):
        assert part in js, part
    assert all(re.fullmatch(r"[a-z_]+", extra.setting) for extra in extras.EXTRAS)            # so that the script finds each in its class
