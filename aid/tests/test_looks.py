"""Tests of the looks of the review page (plan of 3 December 2026, Task 1): aid/review/looks.py with the three new looks Grootboek,
Liquid Glass light and Liquid Glass dark beside today's look "standaard", which stays the default and keeps every token and rule of
aid/review/look.py; the head script that sets the chosen look before the page's components are drawn; the launch options of the
review command that carry them; and the control "Uiterlijk" at the top of the section "Uw regels", which runs in the browser only and is
relabelled by the language switch."""
import json
import re
import shutil
import subprocess

import pytest

from aid.review import look, looks
from aid.review.__main__ import launch_options
from aid.review.i18n import STRINGS
from aid.review.page import build_app, import_gradio
from aid.tests.conftest import deps
from aid.tests.test_settings_tab import section, tab

NEW = ("grootboek", "glas", "glas-donker")
FOUNDATION = tuple(re.findall(r"(--ia-[\w-]+):", look.IA_TOKENS_CSS))       # the 31 variables of Task 0
GLASS = ("--ia-wall", "--ia-glass", "--ia-glass-rim", "--ia-glass-blur")    # the four the plan adds for the looks
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")


# --- colours and the contrast formula of WCAG 2.x, also over a translucent ground ---

def channels(colour: str) -> tuple[float, float, float, float]:
    """A colour written #RRGGBB or rgb(R G B / A) as its red, green and blue (0 to 255) and its opacity (0 to 1)."""
    colour = colour.strip()
    if HEX.fullmatch(colour):
        return (*(int(colour[at:at + 2], 16) for at in (1, 3, 5)), 1.0)
    found = re.fullmatch(r"rgb\((\d+) (\d+) (\d+)(?: / ([\d.]+))?\)", colour)
    assert found, colour
    red, green, blue, alpha = found.groups()
    return float(red), float(green), float(blue), float(alpha or 1)


def over(top: tuple, under: tuple) -> tuple:
    """A translucent colour laid over a solid one."""
    alpha = top[3]
    return (*(alpha * one + (1 - alpha) * two for one, two in zip(top[:3], under[:3])), 1.0)


def contrast(one: tuple, two: tuple) -> float:
    def luminance(colour: tuple) -> float:
        red, green, blue = [part / 12.92 if part <= 0.03928 else ((part + 0.055) / 1.055) ** 2.4 for part in (c / 255 for c in colour[:3])]
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue
    lighter, darker = sorted((luminance(one), luminance(two)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def solid(look_id: str, name: str) -> list[tuple]:
    """Every solid colour a variable can be in a look: a translucent one laid over each colour of what it lies on (looks.LIES_ON),
    the wallpaper each colour of its fields and its ground (looks.WALL_COLOURS), or the ground where a look has no wallpaper."""
    tokens = looks.look_tokens(look_id)
    if name == "--ia-wall":
        return [channels(colour) for colour in looks.WALL_COLOURS.get(look_id) or (tokens["--ia-ground"],)]
    colour = channels(tokens[name])
    if colour[3] == 1:
        return [colour]
    return [over(colour, under) for under in solid(look_id, looks.LIES_ON[name])]


def test_the_formula_and_the_composite_are_those_of_wcag():
    assert round(contrast(channels("#767676"), channels("#FFFFFF")), 2) == 4.54
    assert over(channels("rgb(0 0 0 / 0.5)"), channels("#FFFFFF"))[:3] == (127.5, 127.5, 127.5)


# --- the looks and their tokens ---

def test_every_look_defines_every_token():
    """The four looks, today's first; a block of tokens for each of the three new ones, on <html data-look="..."> and on its body
    (the page library declares its own variables again on the body of a dark browser, so a look sets them there too, and so a dark
    Windows does not change the look), with every variable of Task 0, the four of the wallpaper and the glass, and the few of the
    looks' own, each once and each with the value of LOOK_TOKENS."""
    assert looks.LOOKS == ("standaard", *NEW) and looks.DEFAULT == "standaard"
    assert set(looks.LOOK_TOKENS) == set(NEW) and len(FOUNDATION) == 31
    assert set(FOUNDATION) | set(GLASS) <= set(looks.TOKEN_NAMES) and len(set(looks.TOKEN_NAMES)) == len(looks.TOKEN_NAMES)
    for look_id in NEW:
        tokens = looks.LOOK_TOKENS[look_id]
        assert tuple(tokens) == looks.TOKEN_NAMES, look_id
        head = f':root[data-look="{look_id}"], :root[data-look="{look_id}"] body {{ --ia-ground:'      # (a look's own rules follow)
        assert looks.LOOK_CSS.count(f"\n{head}") == 1, look_id
        block = looks.LOOK_CSS[looks.LOOK_CSS.index(f"\n{head}"):].split("}", 1)[0]
        for name, value in tokens.items():
            assert block.count(f"{name}:") == 1 and f"{name}: {value};" in block, (look_id, name)
    grootboek = looks.LOOK_TOKENS["grootboek"]                    # the company's colours, by the owner's word of 2 December
    assert (grootboek["--ia-accent"], grootboek["--ia-rail"], grootboek["--ia-ink"], grootboek["--ia-ring"], grootboek["--ia-ground"],
            grootboek["--ia-rail-mark"]) == ("#29235C", "#29235C", "#17104C", "#4945FF", "#ECECF2", "#F7941D")
    assert looks.LOOK_TOKENS["glas-donker"]["--ia-scheme"] == "dark" and looks.LOOK_TOKENS["glas"]["--ia-scheme"] == "light"


def test_every_text_pair_passes_4_5_and_every_edge_3_in_every_look():
    """Every pair of look_contrast_pairs by the formula of WCAG 2.x, in every look, today's too: text at least 4.5:1 against its
    ground, a control's edge, a focus ring and a state mark at least 3:1. A translucent ground (the rail and the glass of the two
    glass looks) is laid over the lightest and the darkest colour of the wallpaper first. The orange of Grootboek carries no text."""
    for look_id in looks.LOOKS:
        pairs = looks.look_contrast_pairs(look_id)
        assert len(pairs) >= 40 and {minimum for _, _, minimum in pairs} == {4.5, 3}, look_id
        failed = []
        for foreground, ground, minimum in pairs:
            [text] = solid(look_id, foreground)                     # a text or a mark is never translucent itself
            worst = min(contrast(text, under) for under in solid(look_id, ground))
            if worst < minimum:
                failed.append((foreground, ground, round(worst, 2)))
        assert failed == [], look_id
    text = {(foreground, ground) for foreground, ground, minimum in looks.look_contrast_pairs("glas") if minimum == 4.5}
    assert {("--ia-ink", "--ia-surface"), ("--ia-muted", "--ia-surface"), ("--ia-ring", "--ia-accent-tint"), ("--ia-on-accent", "--ia-accent"),
            ("--ia-rail-ink", "--ia-rail-active"), ("--ia-rail-muted", "--ia-rail"), ("--ia-ink", "--ia-glass"), ("--ia-ink", "--ia-wall"),
            ("--ia-attention", "--ia-attention-tint"), ("--ia-problem", "--ia-surface")} <= text
    orange = looks.LOOK_TOKENS["grootboek"]["--ia-rail-mark"]
    assert [pair for pair in looks.look_contrast_pairs("grootboek") if looks.LOOK_TOKENS["grootboek"][pair[1]] == orange] == []


def test_look_css_names_no_address():
    """Nothing is fetched from outside the PC: no address, no picture by url(), no import, in the style rules or the head."""
    for text in (looks.LOOK_CSS, looks.LOOK_HEAD):
        assert not re.search(r"https?:|url\(|@import|www\.|@font-face", text)


def rules(css: str) -> list[tuple[str, str]]:
    """The top-level rules of a style sheet, without its comments: (the selector or the at-rule, the body)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found, depth, last, start = [], 0, 0, 0
    for at, char in enumerate(css):
        if char == "{":
            if depth == 0:
                head, start = css[last:at].strip(), at + 1
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                found.append((head, css[start:at]))
                last = at + 1
    assert depth == 0 and not css[last:].strip()
    return found


def test_look_css_keeps_the_bans_of_the_page_css():
    """The bans the tests of aid/tests/test_settings_tab.py put on PAGE_CSS hold for the looks too: no clip-path, no overflow:
    hidden, !important only on the head cell of a table (the page library's own rule of its ground has it), no prefers-color-scheme,
    and every colour a token of a look. And what the page library's rewriting of the style rules would break is not used: no at-rule
    at the top (it keeps a rule inside @media only with its own prefix, and drops @supports, @layer, @container and @property; the
    fallbacks of the looks stand in the head), and no longhand beside its own shorthand with a variable in one rule, which comes out
    of the rewriting empty."""
    css = looks.LOOK_CSS
    assert "clip-path" not in css and "overflow: hidden" not in css and "prefers-color-scheme" not in css
    assert [line for line in css.splitlines() if "!important" in line and "header-cell" not in line] == []
    assert [head for head, _ in rules(css) if head.startswith("@")] == []
    allowed = {colour.upper() for tokens in looks.LOOK_TOKENS.values() for value in tokens.values() for colour in HEX.findall(value)}
    assert {colour.upper() for colour in HEX.findall(css)} <= allowed
    for head, body in rules(css):
        for inner in re.findall(r"\{([^{}]*)\}", body) or [body]:
            properties = re.findall(r"(?:^|;)\s*([\w-]+)\s*:\s*([^;]*)", inner)
            shorthands = {name for name, value in properties if "var(" in value and not name.startswith("--")}
            longhands = [name for name, _ in properties if any(name.startswith(f"{short}-") for short in shorthands)
                         and not name.endswith(("-radius", "-offset"))]          # no longhands of border and outline
            assert longhands == [], (head, inner)


def test_every_rule_is_scoped_to_a_look_or_to_the_mapping():
    """Every rule of LOOK_CSS starts with a new look by its name (:root[data-look="grootboek"], ...), so that today's look, with
    data-look="standaard" or none, is not touched by any of them; and no selector holds a comma inside it, which the page library's
    rewriting would split."""
    scopes = tuple(f':root[data-look="{look_id}"]' for look_id in NEW)
    for head, _ in rules(looks.LOOK_CSS):
        for selector in head.split(","):
            assert selector.strip().startswith(scopes), selector
        assert head.count("(") == head.count(")") and not re.search(r"\([^)]*,", head), head
    assert "standaard" not in looks.LOOK_CSS


def test_every_colour_of_todays_rules_is_repainted_in_the_new_looks():
    """A new look takes the place of every colour that today's rules of PAGE_CSS write as a value: each rule of today that names a
    token (or the shadow or a corner of a card) stands again inside the new looks, written on the variables --ia-*, and with a
    weight above today's (the page library writes today's rules again with its own prefix of three classes; the looks' parent has
    four). The rules of the lanes of the build, written on the variables already, stand again after them, so that they keep their
    place above today's in a new look as well."""
    css = re.sub(r"/\*.*?\*/", "", look.PAGE_CSS[:look.PAGE_CSS.index(look.IA_TOKENS_CSS)], flags=re.S)
    coloured = [head for head, body in rules(css) if not head.startswith("@") and (HEX.search(body) or look.CARD_SHADOW in body)]
    repaint = looks.repaint(css)
    assert coloured and not HEX.search(repaint) and look.CARD_SHADOW not in repaint
    for head in coloured:
        assert f"\n  {head} {{" in repaint, head
    assert "\n  .prose h1 { color: var(--ia-ink); }" in repaint
    assert "\n  :focus-visible { outline: 2px solid var(--ia-ring); }" in repaint
    assert "\n  .chip.waiting { color: var(--ia-waiting); background: var(--ia-waiting-tint); }" in repaint
    cards = ", ".join(("#review-strip-row", "#review-case", "#review-evidence", ".form:has(> #hand-rows)", "#pricelist-body",
                       ".column:has(> #files-title)", "#settings-sections > .tabitem"))
    assert (f"\n  {cards} {{ background: var(--ia-surface); border: 1px solid var(--ia-line); border-radius: var(--ia-radius-l); "
            "box-shadow: var(--ia-shadow); }") in repaint
    assert "background-color: var(--ia-tint) !important" in repaint             # the one exception, as in today's rule
    parent = ", ".join(f':root[data-look="{look_id}"] .gradio-container .contain' for look_id in NEW)
    assert looks.LOOK_CSS.count(f"{parent} {{") == (2 if looks._lanes().strip() else 1) and repaint in looks.LOOK_CSS
    lane = "#settings-sections .ia-row { color: var(--ia-ink); }"
    built = looks.build_look_css(css, lane)
    assert built.index(looks.repaint(css)) < built.index(f"\n  {lane}") < built.index("ia-savebar")


def declarations(body: str) -> dict[str, str]:
    """The declarations of one rule's body, by name, without !important."""
    found = {}
    for part in filter(None, (part.strip() for part in body.split(";"))):
        name, value = (side.strip() for side in part.split(":", 1))
        found[name] = value.replace("!important", "").strip()
    return found


def effective(look_id: str) -> dict[str, dict[str, str]]:
    """What the rules inside the page set in a look, by single selector, a later rule over an earlier one of the same weight: for
    "standaard" today's rules of PAGE_CSS (before the variables of the redesign), for a new look the rules of LOOK_CSS nested in
    a parent that names it."""
    if look_id == looks.DEFAULT:
        blocks = [look.PAGE_CSS[:look.PAGE_CSS.index(look.IA_TOKENS_CSS)]]
    else:
        parent = f':root[data-look="{look_id}"] .gradio-container .contain'
        blocks = [body for head, body in rules(looks.LOOK_CSS) if parent in head.split(", ")]
    found: dict[str, dict[str, str]] = {}
    for block in blocks:
        for head, body in rules(block):
            if head.startswith("@"):
                continue
            for selector in head.split(","):
                found.setdefault(" ".join(selector.split()), {}).update(declarations(body))
    return found


def root_declarations(look_id: str) -> dict[str, str]:
    """What the top-level rules of LOOK_CSS set on the root and the body of a look and of no other look, in order."""
    head = f':root[data-look="{look_id}"], :root[data-look="{look_id}"] body'
    found: dict[str, str] = {}
    for selector, body in rules(looks.LOOK_CSS):
        if selector == head:
            found.update(declarations(body))
    return found


def test_every_colour_one_rule_sets_on_a_ground_passes_in_every_look():
    """Where one rule of the page sets both the colour of the words and their ground (a disabled button, a chip, a table head),
    the pair passes 4.5:1 in every look: for today's look in today's rules, for a new look in the rules of LOOK_CSS that win in
    it. These pairs come from the rules themselves, beside the named pairs of look_contrast_pairs. A variable that is no token of
    the look (the colour of a state word of the rail, --ia-rail-tone, which the hidden style element of the head sets per section
    to a token) is left out here and checked by test_the_state_words_of_the_rail_hold_4_5_on_the_rail_in_every_look."""
    def colours(look_id: str, value: str) -> list[tuple] | None:
        named = re.fullmatch(r"var\((--ia-[\w-]+)\)", value)
        if named:
            return solid(look_id, named.group(1)) if named.group(1) in looks.look_tokens(look_id) else None
        return [channels(value)] if HEX.fullmatch(value) else None
    failed, checked = [], 0
    for look_id in looks.LOOKS:
        for selector, values in effective(look_id).items():
            ground = values.get("background", values.get("background-color"))
            if "color" not in values or ground is None:
                continue
            text, under = colours(look_id, values["color"]), colours(look_id, ground)
            if text is None or under is None:
                continue
            checked += 1
            worst = min(contrast(text[0], one) for one in under)
            if worst < 4.5:
                failed.append((look_id, selector, values["color"], ground, round(worst, 2)))
    assert checked > 40 and failed == []


def test_the_state_words_of_the_rail_hold_4_5_on_the_rail_in_every_look():
    """The rail of the settings tab (Task 2, aid/review/rail.py) writes each state word in --ia-rail-<tone> where a look sets one,
    else in the tone of the page, and a word of the tone "info" in --ia-rail-muted: each holds 4.5:1 on the rail and on its chosen
    item in every look, and look_contrast_pairs names these pairs. Found when the two lanes were merged: Grootboek's tones for its
    white pane stood on its navy rail at 1.5 to 2.2:1, and the red of "glas" on its chosen rail item at 4.44:1. Grootboek takes
    the state colours of its rail from DESIGN.grootboek.md."""
    from aid.review import rail
    failed = []
    for look_id in looks.LOOKS:
        tokens = looks.look_tokens(look_id)
        pairs = {(one, two) for one, two, minimum in looks.look_contrast_pairs(look_id) if minimum == 4.5}
        for tone in ("done", "attention", "problem", "waiting", "info"):
            own, fallback = re.fullmatch(r"var\((--ia-rail-[\w-]+), var\((--ia-[\w-]+)\)\)", rail._tone(tone)).groups()
            name = own if own in tokens else fallback
            for ground in ("--ia-rail", "--ia-rail-active"):
                assert (name, ground) in pairs, (look_id, name, ground)
                [text] = solid(look_id, name)
                worst = min(contrast(text, under) for under in solid(look_id, ground))
                if worst < 4.5:
                    failed.append((look_id, name, ground, round(worst, 2)))
    assert failed == []
    grootboek = looks.LOOK_TOKENS["grootboek"]
    assert (grootboek["--ia-rail-done"], grootboek["--ia-rail-attention"], grootboek["--ia-rail-problem"],
            grootboek["--ia-rail-waiting"]) == ("#9FE0B6", "#F6D584", "#FFB9AE", "#D0CFDF")


def test_the_state_words_hold_4_5_on_the_chosen_rail_item_laid_straight_on_the_wallpaper():
    """The design measures text on glass with its contrast.js, which lays a translucent fill straight on the lightest and the
    darkest colour of the wallpaper. The gate of Task 8 measured the chosen rail item so: "Staat stil" stood at 3.92 to 4.44:1 in
    "glas-donker" and at 4.43:1 in "glas", although the model of the rail laid on the wallpaper first passed. So each state word,
    and the rail's ink and muted text, hold 4.5:1 on the chosen rail item (--ia-rail-active) laid on each colour of the wallpaper
    with no rail under it, as well as on the rail (the test above)."""
    from aid.review import rail
    failed = []
    for look_id in looks.LOOKS:
        tokens = looks.look_tokens(look_id)
        chosen = channels(tokens["--ia-rail-active"])
        grounds = [over(chosen, wall) if chosen[3] < 1 else chosen for wall in solid(look_id, "--ia-wall")]
        names = {"--ia-rail-ink", "--ia-rail-muted"}
        for tone in ("done", "attention", "problem", "waiting", "info"):
            own, fallback = re.fullmatch(r"var\((--ia-rail-[\w-]+), var\((--ia-[\w-]+)\)\)", rail._tone(tone)).groups()
            names.add(own if own in tokens else fallback)
        for name in sorted(names):
            [text] = solid(look_id, name)
            worst = min(contrast(text, ground) for ground in grounds)
            if worst < 4.5:
                failed.append((look_id, name, round(worst, 2)))
    assert failed == []


def test_in_a_glass_look_the_bar_is_one_layer_of_glass_that_ends_at_its_hairline():
    """Since the frame of Task 2 the page tabs stand in the line of the head (RAIL_CSS of aid/review/look.py), and below 1280 px in
    a row of their own on the page's ground, as in today's look. So in a glass look the glass of the head ends at the head's own
    hairline, and the list of the page tabs draws no glass of its own: its image, reaching 100vmax to each side, lay over the name
    of the tool and the language switch as a second layer and greyed them (found when the two lanes were merged). The hairline is
    the last pixel of the head's own image, not the shadows of today's look, whose copies of the head beside it showed through the
    glass as lighter bands."""
    for look_id in ("glas", "glas-donker"):
        rules_of_look = effective(look_id)
        assert rules_of_look["#page-head"]["border-image"] == ("linear-gradient(var(--ia-glass) calc(100% - 1px), var(--ia-line) "
                                                               "calc(100% - 1px)) fill 0 // 100vmax 100vmax 0"), look_id
        assert rules_of_look["#page-head"]["box-shadow"] == "none", look_id
        assert rules_of_look[".page-tabs > .tab-wrapper"]["border-image"] == "none", look_id
        assert rules_of_look[".page-tabs > .tab-wrapper"]["box-shadow"] == "none", look_id


CARD_EDGE = f"border: 1px solid {look.LINE}"


def test_grootboek_is_flat_and_ruled_with_no_card_box_and_no_tile():
    """Grootboek is flat and ruled (design section 6, DESIGN.grootboek.md): the content stands on one white pane, so each box of
    today's rules (a ground with a hairline edge all round, a card, the fold of all cases, the answer and the idle card) has no
    edge, no ground, no corner and no shadow in it; a radio choice has no tile; a heading of a group has a rule under it. Only
    what must be a box stays one (the pages of the two documents, at 6 px). The glass looks keep today's cards as panels."""
    today = [(head, body) for head, body in rules(look.PAGE_CSS[:look.PAGE_CSS.index(look.IA_TOKENS_CSS)])
             if not head.startswith("@") and CARD_EDGE in body and "background:" in body]
    boxes = {" ".join(selector.split()) for head, _ in today for selector in head.split(",")}
    assert {"#review-case", "#settings-sections > .tabitem", "#review-all", "#review-pick-row", "#review-answer-row:has(.prose p)"} <= boxes
    shadowed = {selector for selector, values in effective(looks.DEFAULT).items()       # a box's other states that lift it
                if values.get("box-shadow", "none") != "none" and selector.split(":")[0] in {box.split(":")[0] for box in boxes}}
    assert "#review-answer-row:has(#review-next:not(.hidden))" in shadowed
    grootboek, glas = effective("grootboek"), effective("glas")
    for selector in boxes:
        values = grootboek[selector]
        assert (values.get("border"), values.get("background"), values.get("border-radius")) == ("0", "none", "0"), selector
        assert values.get("box-shadow") == "none", selector
        assert values.get("padding-inline") == (None if selector == "#settings-sections > .tabitem" else "0"), selector
    for selector in shadowed:
        assert grootboek.get(selector, {}).get("box-shadow") == "none", selector
    assert glas["#review-case"]["border"] == "1px solid var(--ia-line)"
    page = root_declarations("grootboek")
    assert page["--body-background-fill"] == "var(--ia-surface)"
    for part in ("background-fill", "background-fill-hover", "background-fill-selected", "border-color", "border-color-hover",
                 "border-color-selected"):
        assert page[f"--checkbox-label-{part}"] == "transparent", part
    assert page["--checkbox-label-shadow"] == "none"
    assert grootboek[".prose h2"]["border-bottom"] == "1px solid var(--ia-line-strong)"
    assert grootboek["#hand-actions"]["background"] == "var(--ia-surface)"
    assert grootboek[".block.doc-view .grid-wrap"]["border-radius"] == "var(--ia-radius-l)"


def test_the_head_gives_each_new_look_its_ground_before_the_style_rules_arrive():
    """The page library sets the head of launch() in the page by a script, and the style rules of the looks arrive after it: so the
    head holds the ground of the page of each new look as a value (the body of Grootboek white, the ground of a glass look), the
    same value the style rules give it, and a dark look does not flash light first. The style element of the media rules of Task 7
    stays its own."""
    [ground] = re.findall(r'<style id="look-ground">(.*?)</style>', looks.LOOK_HEAD, re.S)
    assert f'<style id="look-media">{looks.LOOK_HEAD_STYLE}</style>' in looks.LOOK_HEAD
    for look_id in NEW:
        token = looks.PAGE_GROUND[look_id]
        assert f':root[data-look="{look_id}"] body {{ background: {looks.LOOK_TOKENS[look_id][token]}; }}' in ground, look_id
        body = [declarations(body) for head, body in rules(looks.LOOK_CSS) if head == f':root[data-look="{look_id}"] body']
        assert body and body[-1]["background"] == f"var({token})", look_id
    assert looks.PAGE_GROUND == {"grootboek": "--ia-surface", "glas": "--ia-ground", "glas-donker": "--ia-ground"}
    assert len(HEX.findall(ground)) == 3 and "standaard" not in ground


def test_standaard_changes_no_token_of_today():
    """Today's look is the default and stays as it is: no block of tokens of its own, no rule that matches it, today's PAGE_CSS
    first and whole in the page's style rules, and its tokens (look_tokens) those of IA_TOKENS_CSS of aid/review/look.py."""
    assert "standaard" not in looks.LOOK_TOKENS
    assert looks.look_tokens("standaard") == dict(re.findall(r"(--ia-[\w-]+): ([^;]+);", look.IA_TOKENS_CSS))
    options = launch_options(None, False)
    assert options["css"].startswith(look.PAGE_CSS) and options["css"][len(look.PAGE_CSS):] == looks.LOOK_CSS
    assert options["theme"].body_background_fill == look.GROUND


NODE_HARNESS = r"""
const vm = require('node:vm');
const cases = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const results = cases.map(({script, call, stored, refused, argument}) => {
  const attributes = {}, kept = {}, events = [];
  const storage = {
    getItem: (key) => { if (refused) throw new Error('refused'); return key in kept ? kept[key] : (stored === undefined ? null : stored); },
    setItem: (key, value) => { if (refused) throw new Error('refused'); kept[key] = value; },
  };
  const window = { localStorage: storage, dispatchEvent: (event) => events.push(event.type) };
  const context = { window, localStorage: storage, Event: class { constructor(type) { this.type = type; } },
                    document: { documentElement: { setAttribute: (name, value) => { attributes[name] = String(value); } } } };
  vm.createContext(context);
  let answer = null;
  if (call) { answer = vm.runInContext('(' + script + ')', context)(argument); } else { vm.runInContext(script, context); }
  return { attributes, kept, events, answer };
});
process.stdout.write(JSON.stringify(results));
"""


def run_in_node(cases: list[dict]) -> list[dict]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    done = subprocess.run([node, "-e", NODE_HARNESS], input=json.dumps(cases), capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_head_script_falls_back_to_standaard():
    """The head script sets data-look on <html> before the page's components are drawn, from the browser's storage of this PC under
    STORAGE_KEY: one of the four looks as stored, and standaard for anything else, for nothing stored and for a storage the browser
    refuses (a private window). It holds no address, and the head has a style element for the fallbacks of the looks."""
    [script] = re.findall(r"<script>(.*?)</script>", looks.LOOK_HEAD, re.S)
    assert "<style" in looks.LOOK_HEAD and looks.STORAGE_KEY == "inkoopassistent-look"
    # what holds without node too: the default first, the storage read inside a try, and only one of the four looks taken
    assert script.startswith(f'(function () {{ var looks = {json.dumps(looks.LOOKS)}, look = "standaard"; try {{ ')
    assert 'window.localStorage.getItem("inkoopassistent-look"); if (looks.indexOf(stored) >= 0) { look = stored; } } catch (error) {} ' in script
    assert script.endswith('document.documentElement.setAttribute("data-look", look); })();')
    cases = [{"script": script, "stored": stored} for stored in (*looks.LOOKS, "Glas", "dark", "", None)]
    cases.append({"script": script, "stored": "glas", "refused": True})
    shown = [result["attributes"].get("data-look") for result in run_in_node(cases)]
    assert shown == [*looks.LOOKS, "standaard", "standaard", "standaard", "standaard", "standaard"]


def test_the_scripts_of_the_choice_read_set_and_keep_the_look():
    """The control's two scripts, which run in the browser only: at the load the look stored (or standaard) is the control's value;
    a choice sets data-look, keeps it in the storage, and asks the page library to measure its tab lists again (a resize), also where
    the storage is refused; a value that is no look is standaard."""
    read, chosen = looks.LOOK_READ_JS, looks.LOOK_CHOSEN_JS
    # what holds without node too: both fall back to standaard, and only the storage is inside a try
    assert 'return looks.includes(stored) ? stored : "standaard"; } catch (error) { return "standaard"; } }' in read
    assert 'const chosen = looks.includes(look) ? look : "standaard"; document.documentElement.setAttribute("data-look", chosen); ' in chosen
    assert 'try { window.localStorage.setItem("inkoopassistent-look", chosen); } catch (error) {} window.dispatchEvent(new Event("resize"));' in chosen
    results = run_in_node([{"script": read, "call": True, "stored": "grootboek"}, {"script": read, "call": True, "stored": "rood"},
                           {"script": read, "call": True, "refused": True},
                           {"script": chosen, "call": True, "argument": "glas-donker"}, {"script": chosen, "call": True, "argument": "x"},
                           {"script": chosen, "call": True, "argument": "glas", "refused": True}])
    assert [result["answer"] for result in results[:3]] == ["grootboek", "standaard", "standaard"]
    assert [result["attributes"] for result in results[3:]] == [{"data-look": "glas-donker"}, {"data-look": "standaard"}, {"data-look": "glas"}]
    assert [result["kept"] for result in results[3:]] == [{looks.STORAGE_KEY: "glas-donker"}, {looks.STORAGE_KEY: "standaard"}, {}]
    assert [result["events"] for result in results[3:]] == [["resize"]] * 3


def test_launch_options_carry_the_looks():
    """The review command launches the page with today's style rules and those of the looks after them, and the head with the
    script that sets the look before the page's components are drawn."""
    for share in (False, True):
        options = launch_options(None, share)
        assert options["css"] == look.PAGE_CSS + looks.LOOK_CSS and options["head"] == looks.LOOK_HEAD and options["js"] == look.PAGE_JS


def test_the_gradio_variables_the_mapping_sets_are_the_themes_own():
    """The looks restyle the page library's own components through its own theme variables: each that the mapping sets is one the
    theme of the page declares, so that none is a name the library does not read."""
    declared = set(re.findall(r"(--[\w-]+):", look.page_theme(import_gradio())._get_theme_css()))
    mapping = looks.LOOK_CSS[looks.LOOK_CSS.index(looks.MAPPING_HEAD):].split("}", 1)[0]
    named = set(re.findall(r"(--[\w-]+):", mapping)) - {name for name in re.findall(r"(--ia-[\w-]+):", mapping)}
    assert len(named) > 60 and named <= declared, sorted(named - declared)


# --- the control "Uiterlijk" ---

def choice_of(page):
    gr = import_gradio()
    [radio] = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.elem_id == "look-choice"]
    return radio


def test_the_look_choice_has_no_server_handler(tmp_path, madeup_out):
    """The control stands in "Uw regels", in a column of its own (at the top until round 2; since Task 4 of round 2, Instellingen
    compact, the last row of the rules under "Dagoverzicht, taal en uiterlijk"), with the four looks in the page's
    language and standaard chosen. It saves nothing: no handler of the server reads it, its change runs in the browser only (fn
    None, its script), and the page's load gives it the look stored in the browser by a script as well. The only handler of the
    server that writes it is the relabel of the language switch."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out)
    radio = choice_of(page)
    [group] = [block for block in page.blocks.values() if isinstance(block, gr.Column) and block.elem_id == "look-part"]
    def components(block) -> list:                   # the page library puts a component in a form of its own inside a column
        return [found for child in getattr(block, "children", []) for found in (components(child) if hasattr(child, "children") else [child])]
    [compact] = [block for block in page.blocks.values() if isinstance(block, gr.Column) and block.elem_id == "rules-compact"]
    assert compact.parent is section(page, "regels") and compact.children[-1] is group and components(group) == [radio]
    nl = STRINGS["nl"]
    assert (radio.label, radio.info, radio.value) == (nl["look_choice"], nl["look_choice_help"], "standaard")
    assert radio.choices == [(nl[f"look:{look_id}"], look_id) for look_id in looks.LOOKS]
    reads = [f for f in page.fns.values() if radio in f.inputs]
    [changed] = [f for f in page.fns.values() if (radio._id, "change") in f.targets]
    assert reads == [changed] and changed.fn is None and changed.js == looks.LOOK_CHOSEN_JS and changed.outputs == []
    assert [f for f in page.fns.values() if any(target[0] == radio._id for target in f.targets)] == [changed]
    writes = [f for f in page.fns.values() if radio in f.outputs]
    [loaded] = [f for f in writes if f.fn is None]
    assert loaded.targets == [(page._id, "load")] and loaded.js == looks.LOOK_READ_JS and loaded.inputs == []
    assert sorted(getattr(f.fn, "__name__", "") for f in writes if f.fn is not None) == ["looks_relabelled"]


def test_the_look_choice_is_relabelled(tmp_path, madeup_out):
    """The language switch relabels the control by one listener of its own that skips the queue: its label, its line of help and
    the names of the four looks in the other language, with the look chosen left as it is in the browser (no value is sent)."""
    path, page, made = tab(tmp_path, madeup_out)
    radio = choice_of(page)
    [relabel] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "looks_relabelled"]
    [language] = relabel.inputs
    assert relabel.targets == [(language._id, "change")] and relabel.outputs == [radio] and relabel.queue is False
    assert language.label == STRINGS["nl"]["language"]
    for language_now in ("en", "nl"):
        words = STRINGS[language_now]
        update = relabel.fn(language_now)
        assert "value" not in update
        assert (update["label"], update["info"]) == (words["look_choice"], words["look_choice_help"])
        assert update["choices"] == [(words[f"look:{look_id}"], look_id) for look_id in looks.LOOKS]


def test_the_words_of_the_looks_are_in_both_languages():
    keys = ["look_choice", "look_choice_help", *[f"look:{look_id}" for look_id in looks.LOOKS]]
    for language_now in ("nl", "en"):
        words = [STRINGS[language_now][key] for key in keys]
        assert all(words) and not [word for word in words if "\u2014" in word or "\u2013" in word], language_now
    assert (STRINGS["nl"]["look_choice"], STRINGS["en"]["look_choice"]) == ("Uiterlijk", "Look")
    assert len({STRINGS["en"][f"look:{look_id}"] for look_id in looks.LOOKS}) == 4


def test_without_a_settings_file_or_on_a_public_link_the_page_builds_without_the_control(tmp_path, madeup_out):
    """The tab's two early states show their one line as today and have no buyer's part, so no control; the page builds, and the
    head script still gives the page the look stored in the browser."""
    for page in (build_app(deps(tmp_path / "nofile", madeup_out)), tab(tmp_path / "public", madeup_out, share=True)[1]):
        gr = import_gradio()
        assert [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.elem_id == "look-choice"] == []
        assert "looks_relabelled" not in {getattr(f.fn, "__name__", "") for f in page.fns.values()}


# --- the fallbacks of the looks in the head (Task 7) ---

HEAD_MEDIA = ("@media (prefers-reduced-transparency: reduce), (prefers-contrast: more)", "@media (forced-colors: active)",
              "@media (prefers-reduced-motion: reduce)")


def head_rules() -> dict[str, list[tuple[str, dict[str, str]]]]:
    """The rules of LOOK_HEAD_STYLE by their media rule: (the selector, its declarations)."""
    return {head: [(selector.strip(), declarations(inner)) for selector, inner in re.findall(r"([^{}]+)\{([^{}]*)\}", body)]
            for head, body in rules(looks.LOOK_HEAD_STYLE)}


def test_head_style_has_each_fallback():
    """The fallbacks of the looks stand in the head (LOOK_HEAD_STYLE, in <style id="look-media">), where the page library does not
    rewrite a rule inside @media, each in a media rule of its own and nothing outside one, so that a PC that asks for none of them
    sees the looks as they are: with less transparency or more contrast every glass surface of a glass look is opaque (the glass and
    the rail take the colour of a panel, no blur, a plain edge); in forced colours no wallpaper and no blur, the rail and the save bar
    keep an edge in the colour of text, the chosen tab of both tab lists an edge in the colour of what is chosen and the state words
    of the rail their icon; with less motion
    only colours change, nothing moves. Every selector starts with html:root, which weighs more than the looks' own blocks of tokens
    on the root and on the body."""
    found = head_rules()
    assert tuple(found) == HEAD_MEDIA
    for media, listed in found.items():
        for selector, _ in listed:
            assert all(one.strip().startswith("html:root") for one in selector.split(",")), (media, selector)
    [(glass, opaque)] = found[HEAD_MEDIA[0]]
    assert [one.strip() for one in glass.split(",")] == [f'html:root[data-look="{look_id}"]{tail}' for look_id in ("glas", "glas-donker")
                                                         for tail in ("", " body")]
    assert opaque == {"--ia-glass": "var(--ia-surface)", "--ia-rail": "var(--ia-surface)", "--ia-glass-blur": "none",
                      "--ia-glass-rim": "linear-gradient(var(--ia-line-strong), var(--ia-line-strong))"}
    assert {name: f"var({token})" for name, token in looks.OPAQUE.items()} == {name: opaque[name] for name in looks.OPAQUE}
    forced = dict(found[HEAD_MEDIA[1]])
    assert forced["html:root[data-look], html:root[data-look] body"] == {"--ia-wall": "none", "--ia-glass-blur": "none"}
    assert forced["html:root[data-look] body::before"] == {"display": "none"}
    edges = [declared for selector, declared in forced.items() if selector.endswith("#settings-sections#settings-sections > .tab-wrapper")]
    assert edges == [{"border-color": "CanvasText", "background": "Canvas"}]
    assert any(".ia-savebar" in selector for selector in forced if "#settings-sections#settings-sections" in selector)
    [chosen] = [declared for selector, declared in forced.items() if '[aria-selected="true"]' in selector]
    assert chosen == {"border-color": "Highlight"}
    [words] = [declared for selector, declared in forced.items() if selector.endswith('[role="tab"]::after')]
    assert words == {"forced-color-adjust": "none", "color": "CanvasText"}          # the rail's state words keep their icon
    [(still, motion)] = [(selector, declared) for selector, declared in found[HEAD_MEDIA[2]] if "::before" in selector]
    assert motion == {"animation": "none", "transition-property": "color, background-color, border-color, outline-color, fill, stroke"}
    assert ("html:root", {"scroll-behavior": "auto"}) in found[HEAD_MEDIA[2]]


TAB_LISTS = ('html:root[data-look] body .page-tabs > .tab-wrapper [role="tablist"] > [role="tab"]',
             'html:root[data-look] body #settings-sections#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]')


def test_forced_colours_mark_the_chosen_tab_by_an_edge_and_leave_the_ring_to_the_focus():
    """In forced colours the browser drops the ground that marks the chosen tab, so the chosen tab of the page's tabs and of the rail
    gets an edge in the colour of what is chosen (Highlight). It is an edge, not an outline: the outline is the focus ring, which
    the chosen tab must still show when the keyboard is on it, and no forced rule draws an outline. Every tab of both lists has an
    edge of the same width in the colour of the window's ground (Canvas), so that choosing a tab moves nothing. The focus ring of a
    tab of the rail, which stands right on the tab, stands 2 px off it there, so that it is not read as a thicker edge."""
    forced = dict(head_rules()[HEAD_MEDIA[1]])
    drawn = {selector: declared for selector, declared in forced.items() if any(name.startswith("outline") for name in declared)}
    assert drawn == {f"{TAB_LISTS[1]}:focus-visible": {"outline-offset": "2px"}}
    every = ", ".join(TAB_LISTS)
    assert forced[every] == {"border": "2px solid Canvas"}
    assert forced[", ".join(f'{one}[aria-selected="true"]' for one in TAB_LISTS)] == {"border-color": "Highlight"}


def test_head_style_names_no_address_and_keeps_the_bans():
    """Nothing fetched, and the bans of PAGE_CSS: no clip-path, no overflow: hidden, no !important, no prefers-color-scheme (a dark
    Windows does not change the look), and no colour as a value: the variables of the looks and the system colours of forced
    colours only."""
    css = looks.LOOK_HEAD_STYLE
    assert css.strip() and f'<style id="look-media">{css}</style>' in looks.LOOK_HEAD
    assert not re.search(r"https?:|url\(|@import|www\.|@font-face", css)
    assert "clip-path" not in css and "overflow: hidden" not in css and "!important" not in css and "prefers-color-scheme" not in css
    assert not HEX.search(css) and "rgb(" not in css and "standaard" not in css


def test_the_opaque_glass_holds_its_contrast():
    """With less transparency or more contrast the glass and the rail of a glass look are the colour of a panel (OPAQUE): every pair
    of look_contrast_pairs that lies on them passes on that colour too, the chosen rail item laid over it."""
    for look_id in ("glas", "glas-donker"):
        tokens = looks.opaque_tokens(look_id)
        assert tokens["--ia-glass"] == tokens["--ia-rail"] == looks.LOOK_TOKENS[look_id]["--ia-surface"]

        def colour(name: str) -> tuple:
            value = channels(tokens[name])
            return value if value[3] == 1 else over(value, colour("--ia-rail"))       # only the chosen rail item stays a tint
        failed = []
        for foreground, ground, minimum in looks.look_contrast_pairs(look_id):
            if ground not in ("--ia-glass", "--ia-rail", "--ia-rail-active"):
                continue
            worst = contrast(colour(foreground), colour(ground))
            if worst < minimum:
                failed.append((foreground, ground, round(worst, 2)))
        assert failed == [], look_id
        assert {name: value for name, value in tokens.items() if name not in looks.OPAQUE} == {
            name: value for name, value in looks.LOOK_TOKENS[look_id].items() if name not in looks.OPAQUE}
    with pytest.raises(KeyError):
        looks.opaque_tokens("grootboek")


def test_the_narrow_window_rules_stand_where_the_page_library_keeps_them():
    """The rules of a narrow window (below 1280 px the page tabs take a row of their own; below 1100 px, and so at 200 percent zoom
    of a window of 1366 px, the rail is a row of tabs above the content) name no root and no look, so that the page library's own
    copy of a rule inside @media, with its prefix, matches in every look: they stay in RAIL_CSS (Task 2), and the head holds only
    what names the root."""
    assert "@media (max-width: 1279.98px)" in look.RAIL_CSS and "@media (max-width: 1099.98px)" in look.RAIL_CSS
    for head, body in rules(look.RAIL_CSS):
        if head.startswith("@media"):
            assert ":root" not in body and "data-look" not in body, head
    assert "max-width" not in looks.LOOK_HEAD_STYLE


# --- Grootboek's navy bar (round 2, Task 7: the owner's request of 4 December 2026) ---

NAVY_BAND = "linear-gradient(var(--ia-rail), var(--ia-rail)) fill 0 // 100vmax 100vmax 0"
TABS_BAND = "linear-gradient(var(--ia-rail), var(--ia-rail)) fill 0 // var(--layout-gap) 100vmax 0"
PAGE_TAB = '.page-tabs > .tab-wrapper > .tab-container [role="tab"]'
SWITCH = ".block.language-switch"
# Each text of the bar in Grootboek: (its selector, the variable of its words, the variable of its ground).
BAR_TEXTS = (("#page-head .prose h1", "--ia-rail-ink", "--ia-rail"),
             (PAGE_TAB, "--ia-rail-muted", "--ia-rail"),
             (f'{PAGE_TAB}:hover:not([aria-selected="true"])', "--ia-rail-ink", "--ia-rail-active"),
             (f'{PAGE_TAB}[aria-selected="true"]', "--ia-rail-ink", "--ia-rail-active"),
             (f"#page-head {SWITCH} label", "--ia-rail-muted", "--ia-rail"),
             (f"#page-head {SWITCH} label:hover", "--ia-rail-ink", "--ia-rail-active"),
             (f"#page-head {SWITCH} label.selected", "--ia-ink", "--ia-surface"),
             ("#page-head .ia-chip.tone-attention", "--ia-rail-attention", "--ia-rail-active"))
# Each edge or mark of the bar: (the variable of the mark, the variable of its ground).
BAR_MARKS = (("--ia-rail-mark", "--ia-rail-active"), ("--ia-rail-mark", "--ia-rail"),       # the orange bar under the chosen tab
             ("--ia-rail-ink", "--ia-rail"), ("--ia-rail-ink", "--ia-rail-active"),       # the focus ring on the bar
             ("--ia-rail-muted", "--ia-rail"),                                            # the edge of the language switch
             ("--ia-surface", "--ia-rail"),                                               # the chosen language
             ("--ia-rail-attention", "--ia-rail"), ("--ia-rail-attention", "--ia-rail-active"))     # the chip's edge and icon


def ground_of(value: str) -> str | None:
    """The variable of the solid ground of a background: the last layer of it, if that is one variable."""
    last = value.rsplit(", ", 1)[-1] if value.startswith("linear-gradient") else value
    named = re.fullmatch(r"var\((--ia-[\w-]+)\)", last.strip())
    return named.group(1) if named else None


def test_grootboek_bar_is_navy_on_every_tab(tmp_path, madeup_out):
    """In Grootboek the bar is the navy of the settings rail (--ia-rail, #29235C) on every tab, so that the look shows on every tab
    and not only in the rail: the head (#page-head), which stands above the page's tabs and not in one of them, draws one navy
    band from the top of the window and from side to side, with no hairline under it; the list of the page tabs draws the same
    band, which at 1280 px and wider lies on the head's in its line and below 1280 px, where the tabs take a row of their own
    under the head, makes that row and the gap above it navy too. The name, the chip and the language switch stand above the
    tabs' band in the head's line."""
    gr = import_gradio()
    assert looks.LOOK_TOKENS["grootboek"]["--ia-rail"] == "#29235C"
    grootboek = effective("grootboek")
    assert grootboek["#page-head"]["border-image"] == NAVY_BAND and grootboek["#page-head"]["box-shadow"] == "none"
    assert grootboek[".page-tabs > .tab-wrapper"]["border-image"] == TABS_BAND
    for selector in ("#page-head .prose h1", "#page-head > #test-mode-chip", "#page-head > .form"):
        assert (grootboek[selector]["position"], grootboek[selector]["z-index"]) == ("relative", "3"), selector
    assert grootboek["#page-head .prose h1"]["width"] == "max-content"          # the name's box ends with it, the tabs take the clicks
    assert "z-index" not in grootboek["#page-head > .block.page-title"]            # its block grows to the tabs: it stays under them
    page = build_app(deps(tmp_path, madeup_out))
    [head] = [block for block in page.blocks.values() if isinstance(block, gr.Row) and block.elem_id == "page-head"]
    [tabs] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and "page-tabs" in (block.elem_classes or [])]
    assert head.parent is tabs.parent and len([child for child in tabs.children if isinstance(child, gr.Tab)]) == 5
    parent = head.parent
    while parent is not None:
        assert not isinstance(parent, gr.Tab)
        parent = parent.parent


def test_grootboek_bar_texts_pass_4_5_on_navy():
    """Every text of Grootboek's bar has its words and its ground in the variables of the rail: the name and the chosen tab in the
    rail's ink (white), an unchosen tab and language in the rail's muted ink, a tab or a language under the pointer and the chosen
    tab on the rail's active fill, the chosen language a white segment in the ink, the chip "Proefstand aan" in the rail's tone of
    attention on the active fill (its icon and its word kept). look_contrast_pairs("grootboek") names each pair, text at 4.5:1,
    each edge or mark at 3:1, and each passes."""
    grootboek = effective("grootboek")
    pairs = set(looks.look_contrast_pairs("grootboek"))
    for selector, words, ground in BAR_TEXTS:
        values = grootboek[selector]
        assert values["color"] == f"var({words})", selector
        if ground != "--ia-rail":
            assert ground_of(values.get("background", "")) == ground, selector
        assert (words, ground, 4.5) in pairs, (words, ground)
    for mark, ground in BAR_MARKS:
        assert (mark, ground, 3) in pairs, (mark, ground)
    assert grootboek[f"#page-head {SWITCH} .wrap"]["box-shadow"] == "inset 0 0 0 1px var(--ia-rail-muted)"
    assert grootboek["#page-head .ia-chip.tone-attention"]["box-shadow"] == "inset 0 0 0 1px var(--ia-rail-attention)"
    assert grootboek[f'{PAGE_TAB}:focus-visible']["outline-color"] == "var(--ia-rail-ink)"
    assert grootboek[f"#page-head {SWITCH} label:has(input:focus-visible)"]["outline"] == "2px solid var(--ia-rail-ink)"
    failed = []
    for one, two, minimum in pairs:
        [text] = solid("grootboek", one)
        worst = min(contrast(text, under) for under in solid("grootboek", two))
        if worst < minimum:
            failed.append((one, two, round(worst, 2)))
    assert failed == []
    assert ("--ia-rail-ink", "--ia-rail", 4.5) in pairs and ("--ia-rail-muted", "--ia-rail", 4.5) in pairs


def test_grootboek_chosen_tab_has_the_orange_mark_without_text_on_it():
    """The chosen page tab in Grootboek is the rail's active fill with the orange of the rail's mark (#F7941D) as a bar of 3 px at
    its foot, under its words, as the chosen rail item carries it at its left: the words are white on the active fill and never on
    the orange, and no text of the bar has the orange as its ground."""
    grootboek = effective("grootboek")
    chosen = grootboek[f'{PAGE_TAB}[aria-selected="true"]']
    assert chosen["background"] == ("linear-gradient(var(--ia-rail-mark), var(--ia-rail-mark)) 0 100% / 100% 3px no-repeat, "
                                    "var(--ia-rail-active)")
    assert chosen["color"] == "var(--ia-rail-ink)" and chosen["font-weight"] == "600"
    assert looks.LOOK_TOKENS["grootboek"]["--ia-rail-mark"] == "#F7941D"
    for selector, values in grootboek.items():
        if "color" in values and ("#page-head" in selector or ".page-tabs" in selector):
            assert ground_of(values.get("background", values.get("background-color", ""))) != "--ia-rail-mark", selector
    orange = looks.LOOK_TOKENS["grootboek"]["--ia-rail-mark"]
    assert [pair for pair in looks.look_contrast_pairs("grootboek") if looks.LOOK_TOKENS["grootboek"][pair[1]] == orange] == []


def test_other_looks_keep_their_bar():
    """The navy bar is Grootboek's alone: its rules stand in one block nested under Grootboek's root only, today's look keeps its
    bar (no rule of LOOK_CSS names standaard, and PAGE_CSS draws the head on the surface), the two glass looks keep their bar of
    glass and their tabs in the page's colours, and look_contrast_pairs of the other looks names no pair of the navy bar."""
    navy = [head for head, body in rules(looks.LOOK_CSS) for inner, values in re.findall(r"([^{}]+)\{([^{}]*)\}", body)
            if ("#page-head" in inner or ".page-tabs" in inner) and "var(--ia-rail)" in values]
    assert navy and set(navy) == {':root[data-look="grootboek"] .gradio-container .contain'}
    assert "--ia-rail" not in effective(looks.DEFAULT).get("#page-head", {}).get("border-image", "")
    assert "var(--ia-surface)" in [declarations(body) for head, body in rules(look.RAIL_CSS) if head == "#page-head"][0]["border-image"]
    for look_id in ("glas", "glas-donker"):
        values = effective(look_id)
        assert values["#page-head"]["border-image"].startswith("linear-gradient(var(--ia-glass) calc(100% - 1px)"), look_id
        assert values[".page-tabs > .tab-wrapper"]["border-image"] == "none", look_id
        assert values[PAGE_TAB]["color"] == "var(--ia-muted)", look_id
        assert values[f'{PAGE_TAB}[aria-selected="true"]']["color"] == "var(--ia-ring)", look_id
        assert values[f'{PAGE_TAB}[aria-selected="true"]']["background"] == "var(--ia-accent-tint)", look_id
        assert "#page-head .prose h1" not in values and f"#page-head {SWITCH} label" not in values, look_id
        pairs = {(one, two, minimum) for one, two, minimum in looks.look_contrast_pairs(look_id)}
        assert ("--ia-rail-attention", "--ia-rail", 3) not in pairs and ("--ia-surface", "--ia-rail", 3) not in pairs, look_id


def test_grootboek_bar_drops_its_navy_in_forced_colours():
    """In forced colours (a contrast theme of Windows) the browser sets the colour of every text of the bar but leaves an image, so
    the navy band of Grootboek's bar would stay under the theme's text, which then stood on navy on a plate of its own (found in
    the browser with forced colours on). The fallbacks cover the new parts (design section 9): in forced colours the head and the
    list of the page tabs draw no band in Grootboek, each by a rule in the head that weighs more than the look's own rule (an id
    named twice, or a :not() of an id no element has)."""
    forced = dict(head_rules()[HEAD_MEDIA[1]])
    selectors = ('html:root[data-look="grootboek"] body #page-head#page-head',
                 'html:root[data-look="grootboek"] body .page-tabs > .tab-wrapper:not(#ia-still)')
    assert forced[", ".join(selectors)] == {"border-image": "none"}


def test_the_chosen_order_of_the_field_that_places_a_document_never_runs_under_the_arrow():
    """Found in the browser look of P31 (Task 11): the field "Bij welke inkooporder hoort dit?" holds the order and its reason in one long text, which
    the closed field clipped at its edge under the arrow of the dropdown ("... in het d" with the arrow on the last letters). The text of the field
    leaves room for the arrow and ends in an ellipsis where it is cut; the opened list wraps the whole reason, as it did."""
    [body] = [text for selector, text in rules(look.REVIEW_CSS) if selector == "#review-place-choice input"]
    assert "text-overflow: ellipsis" in body and re.search(r"padding-right: (3[2-9]|[4-9]\d)px", body)
