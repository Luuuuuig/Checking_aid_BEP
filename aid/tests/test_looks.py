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
BAR = ".column:has(> #page-head)::before"                                   # the ground of the bar at the left (aid/review/layout.py)
FOUNDATION = tuple(re.findall(r"(--ia-[\w-]+):", look.IA_TOKENS_CSS))       # the 31 variables of Task 0 and the 26 of round 3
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
    assert set(looks.LOOK_TOKENS) == set(NEW) and len(FOUNDATION) == 31 + 26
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
    assert (grootboek["--ia-bar"], grootboek["--ia-bar-mark"]) == ("#29235C", "#F7941D")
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
    assert "background-color: var(--ia-tint) !important" in repaint             # the one exception, as in today's rule
    parent = ", ".join(f':root[data-look="{look_id}"] .gradio-container .contain' for look_id in NEW)
    assert looks.LOOK_CSS.count(f"{parent} {{") == (3 if looks._lanes().strip() else 2) and repaint in looks.LOOK_CSS
    lane = "#settings-sections .ia-more { color: var(--ia-ink); }"
    built = looks.build_look_css(css, lane)
    assert built.index(looks.repaint(css)) < built.index(f"\n  {lane}") < built.index(looks._flat()[0])


def test_a_new_look_repeats_the_colours_of_round_3_after_every_older_rule():
    """The rules of the layout and its views name the variables themselves, but a new look nests today's rules in a parent that weighs
    more than any rule outside it. So the look repeats their colours, grounds, edges, corners and shadows last, in the same parent, and
    a rule of a view wins there over an older one as it does in today's look. A size or a place is not repeated, so that a narrow
    window can still change it, and a rule inside @media is not either."""
    css = """
#review-case { padding: 4px; background: var(--ia-soft); border-top: 1px solid var(--ia-hair); border-radius: var(--ia-radius-m); }
.ia-only-a-size { width: 10px; }
@media (max-width: 1099.98px) {
  #review-case { background: none; padding: 0; }
}
"""
    again = looks.restated(css)
    assert again.count("{") == 2 and "#review-case { background: var(--ia-soft); border-top: 1px solid var(--ia-hair); border-radius: var(--ia-radius-m); }" in again
    assert "ia-only-a-size" not in again and "padding" not in again and "@media" not in again
    built = looks.build_look_css("#review-case { background: #FFFFFF; }", "#review-case { color: var(--ia-ink); }", css)
    assert built.endswith(again) and built.index(looks._flat()[0]) < built.index("var(--ia-soft)")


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


def test_the_words_of_the_list_of_the_settings_hold_4_5_on_the_list_and_on_its_chosen_row_in_every_look():
    """The list of the settings (aid/review/rail.py, RAIL_CSS) writes a name in the ink, the word of a section where all is well in the
    muted text, and the word and the icon of one that waits or is wrong in the tone of the page: each holds 4.5:1 on the list and on its
    chosen row in every look, and look_contrast_pairs names these pairs. The chosen row lies on the pane of the list in every look, so
    its ground is measured on that pane laid on the wallpaper."""
    from aid.review import layout, rail
    from aid.tests.css_rules import rule
    listed = '#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]'
    assert rule(look.RAIL_CSS, listed)["color"] == rule(look.RAIL_CSS, f'{listed}[aria-selected="true"]')["color"] == "var(--ia-ink)"
    assert rule(look.RAIL_CSS, f"{listed}::after")["color"] == "var(--ia-rail-tone, var(--ia-muted))"
    assert rule(layout.SKELETON_CSS, "#settings-sections > .tab-wrapper")["background"] == "var(--ia-list)"
    loud = [re.search(r"--ia-rail-tone: var\((--ia-[\w-]+)\);", rail._LOUD_CSS.format(icon="", tone=tone))[1] for tone in rail.LOUD]
    assert loud == ["--ia-attention", "--ia-problem"]
    failed = []
    for look_id in looks.LOOKS:
        pairs = {(one, two) for one, two, minimum in looks.look_contrast_pairs(look_id) if minimum == 4.5}
        for name in ("--ia-ink", "--ia-muted", *loud):
            for ground in ("--ia-list", "--ia-list-active"):
                assert (name, ground) in pairs, (look_id, name, ground)
                [text] = solid(look_id, name)
                worst = min(contrast(text, under) for under in solid(look_id, ground))
                if worst < 4.5:
                    failed.append((look_id, name, ground, round(worst, 2)))
    assert failed == []


def test_in_a_glass_look_the_bar_and_the_list_are_panes_of_glass():
    """Design section 11: in a glass look the bar and the list of a tab are panes of glass that float 12 px off the window's edge and
    off each other, over the wallpaper; the work is a solid panel, so that what is read stands on a plain ground. In the two other
    looks nothing floats and no corner is round: the bar and the list run to the window's edge."""
    for look_id in ("glas", "glas-donker"):
        found, tokens = effective(look_id), looks.LOOK_TOKENS[look_id]
        assert found[BAR]["background"] == "var(--ia-bar)" and found[".ia-list"]["background"] == "var(--ia-list)", look_id
        for pane in (BAR, ".ia-list"):
            assert found[pane]["backdrop-filter"] == "var(--ia-glass-blur, none)", (look_id, pane)
        assert channels(tokens["--ia-bar"])[3] < 1 and channels(tokens["--ia-list"])[3] < 1, look_id
        assert found[".ia-work"]["background"] == "var(--ia-surface)" and channels(tokens["--ia-surface"])[3] == 1, look_id
        assert (tokens["--ia-float"], tokens["--ia-pane-r"]) == ("12px", "16px"), look_id
    for look_id in ("standaard", "grootboek"):
        assert (looks.look_tokens(look_id)["--ia-float"], looks.look_tokens(look_id)["--ia-pane-r"]) == ("0px", "0px"), look_id


CARD_EDGE = f"border: 1px solid {look.LINE}"


def test_grootboek_is_flat_and_ruled_with_no_card_box_and_no_tile():
    """Grootboek is flat and ruled (design section 6, DESIGN.grootboek.md): the content stands on one white pane, a radio choice has
    no tile and a heading of a group has a rule under it. Only what must be a box stays one (the pages of the two documents, at
    6 px). Since round 3 no rule of today draws a card (a ground with a hairline edge all round) in any look, so Grootboek has none
    to take away; a card that comes back fails here."""
    today = look.PAGE_CSS[:look.PAGE_CSS.index(look.IA_TOKENS_CSS)]
    assert [head for head, body in rules(today) if not head.startswith("@") and CARD_EDGE in body and "background:" in body] == []
    grootboek, page = effective("grootboek"), root_declarations("grootboek")
    assert page["--body-background-fill"] == "var(--ia-surface)"
    for part in ("background-fill", "background-fill-hover", "background-fill-selected", "border-color", "border-color-hover",
                 "border-color-selected"):
        assert page[f"--checkbox-label-{part}"] == "transparent", part
    assert page["--checkbox-label-shadow"] == "none"
    assert grootboek[".prose h2"]["border-bottom"] == "1px solid var(--ia-line-strong)"
    assert grootboek[".block.doc-view .grid-wrap"]["border-radius"] == "var(--ia-radius-l)"
    for selector in ("button.primary:not(:disabled)", "button.secondary:not(:disabled)", 'input[type="text"]', "textarea"):
        assert grootboek[selector]["box-shadow"] == "none", selector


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
    compact, the last row of the rules under "Dagoverzicht en uiterlijk"), with the four looks in the page's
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
    assert opaque == {"--ia-bar": "var(--ia-surface)", "--ia-list": "var(--ia-surface)", "--ia-glass": "var(--ia-surface)",
                      "--ia-rail": "var(--ia-surface)", "--ia-glass-blur": "none",
                      "--ia-glass-rim": "linear-gradient(var(--ia-line-strong), var(--ia-line-strong))"}
    assert {name: f"var({token})" for name, token in looks.OPAQUE.items()} == {name: opaque[name] for name in looks.OPAQUE}
    forced = dict(found[HEAD_MEDIA[1]])
    assert forced["html:root[data-look], html:root[data-look] body"] == {"--ia-wall": "none", "--ia-glass-blur": "none"}
    assert forced["html:root[data-look] body::before"] == {"display": "none"}
    edges = [declared for selector, declared in forced.items() if selector.endswith("#settings-sections#settings-sections > .tab-wrapper")]
    assert edges == [{"border-color": "CanvasText", "background": "Canvas"}]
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
            return value if value[3] == 1 else over(value, colour(looks.LIES_ON[name]))      # only a chosen item stays a tint, on its pane
        failed = []
        for foreground, ground, minimum in looks.look_contrast_pairs(look_id):
            if ground not in ("--ia-glass", "--ia-rail", "--ia-rail-active", "--ia-bar", "--ia-bar-active", "--ia-list", "--ia-list-active"):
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
    """The rules of a small window (below 1320 px a narrower list, below 1100 px the list above the work, below 560 px the bar at the
    top, and in a low window, so at 200 percent zoom, a lower bar) name no root and no look, so that the page library's own copy of a
    rule inside @media, with its prefix, matches in every look: they stay in the skeleton (aid/review/layout.py) and in RAIL_CSS, and
    the head holds only what names the root."""
    from aid.review import layout
    for wanted in ("(max-width: 1319.98px)", "(max-height: 679.98px)", "(max-width: 1099.98px)", "(max-width: 559.98px)"):
        assert f"@media {wanted}" in layout.SKELETON_CSS, wanted
    assert "@media (max-width: 1099.98px)" in look.RAIL_CSS
    for head, body in rules(look.RAIL_CSS + layout.LAYOUT_CSS):
        if head.startswith("@media"):
            assert ":root" not in body and "data-look" not in body, head
    assert "max-width" not in looks.LOOK_HEAD_STYLE


# --- the bar at the left in each look (round 3, design of 22 December 2026, sections 5 and 11) ---

PAGE_TAB = '.page-tabs > .tab-wrapper > .tab-container > [role="tab"]'
SWITCH = ".block.language-switch"
# Each text of the bar: (its selector, the variable of its words, the variable of its ground).
BAR_TEXTS = (("#page-head .prose h1", "--ia-bar-brand", "--ia-bar"),
             (PAGE_TAB, "--ia-bar-muted", "--ia-bar"),
             (f'{PAGE_TAB}:hover:not([aria-selected="true"])', "--ia-bar-ink", "--ia-bar"),
             (f'{PAGE_TAB}[aria-selected="true"]', "--ia-bar-ink", "--ia-bar-active"),
             (f"{PAGE_TAB}::after", "--ia-bar-badge-ink", "--ia-bar-badge"),
             (".ia-sig", "--ia-bar-muted", "--ia-bar"), (".ia-sig.tone-done", "--ia-bar-done", "--ia-bar"),
             (".ia-sig.tone-attention", "--ia-bar-attention", "--ia-bar"), (".ia-sig.tone-problem", "--ia-bar-problem", "--ia-bar"),
             (f"{SWITCH} label", "--ia-bar-muted", "--ia-bar"), (f"{SWITCH} label:hover", "--ia-bar-ink", "--ia-bar"),
             (f"{SWITCH} label.selected", "--ia-bar-badge-ink", "--ia-bar-badge"))


def test_each_look_has_a_bar_of_its_own():
    """The bar shows the look on every tab, not only in the settings: white with blue in today's look, the navy of the owner's company
    in Grootboek with the orange mark at the chosen tab, glass in the two glass looks. Its rules are written once, on the variables of
    the bar, and each look sets those."""
    assert (looks.look_tokens("standaard")["--ia-bar"], looks.look_tokens("standaard")["--ia-bar-ink"]) == (look.SURFACE, look.ACCENT)
    grootboek = looks.LOOK_TOKENS["grootboek"]
    assert (grootboek["--ia-bar"], grootboek["--ia-bar-ink"], grootboek["--ia-bar-mark"]) == ("#29235C", "#FFFFFF", "#F7941D")
    for look_id in NEW:
        found = effective(look_id)
        assert found[BAR]["background"] == "var(--ia-bar)", look_id
        for selector, words, _ in BAR_TEXTS:
            assert found[selector]["color"] == f"var({words})", (look_id, selector)
    written = " ".join(body for head, body in rules(looks.LOOK_CSS) if "page-tabs" in body or "page-head" in body)
    assert "100vmax" not in written                              # no band drawn past the window, as the bar on top had


def test_every_text_of_the_bar_and_the_list_passes_in_every_look():
    """Each text of the bar on its ground, and the words of a list on the list and on its chosen row, are among the pairs of
    look_contrast_pairs, which hold 4.5:1 in every look; the ring of the focus and the mark of the chosen tab hold 3:1."""
    for look_id in looks.LOOKS:
        pairs = set(looks.look_contrast_pairs(look_id))
        for _, words, ground in BAR_TEXTS:
            assert (words, ground, 4.5) in pairs, (look_id, words, ground)
        for words in ("--ia-ink", "--ia-muted", "--ia-attention", "--ia-problem"):
            assert (words, "--ia-list", 4.5) in pairs and (words, "--ia-list-active", 4.5) in pairs, (look_id, words)
        assert ("--ia-bar-ring", "--ia-bar", 3) in pairs and ("--ia-list-mark", "--ia-list-active", 3) in pairs, look_id
    orange = looks.LOOK_TOKENS["grootboek"]["--ia-bar-mark"]
    assert ("--ia-bar-mark", "--ia-bar-active", 3) in looks.look_contrast_pairs("grootboek")
    assert [pair for pair in looks.look_contrast_pairs("grootboek") if looks.LOOK_TOKENS["grootboek"][pair[1]] == orange] == []


def test_the_bar_says_what_is_chosen_in_forced_colours():
    """In forced colours (a contrast theme of Windows) the browser drops a ground and leaves the text in the theme's colour. The bar
    and the list keep an edge towards the work, the icons of the tabs take the colour of the text (they are masks over it, which the
    browser would drop), and the chosen tab and the chosen language stand in the theme's colours of what is chosen."""
    from aid.review import layout
    from aid.tests.css_rules import rule
    forced = "(forced-colors: active)"
    css = layout.SKELETON_CSS
    assert rule(css, BAR, forced)["border-right"] == rule(css, ".ia-list", forced)["border-right"] == "1px solid CanvasText"
    assert rule(css, PAGE_TAB, forced)["forced-color-adjust"] == "none"
    for chosen in (f'{PAGE_TAB}[aria-selected="true"]', f"{SWITCH} label.selected"):
        assert (rule(css, chosen, forced)["color"], rule(css, chosen, forced)["background"]) == ("HighlightText", "Highlight"), chosen


def test_the_rules_for_forced_colours_win_from_the_colours_of_each_look():
    """The colours of round 3's rules stand once more for each new look, last and nested in its root (restated), where they weigh more
    than a rule inside @media, of which the page library keeps only its own copy. Without more, a chosen tab or row kept the colours of
    the look (forced-color-adjust: none is no colour, so it stayed) on a ground that Windows had changed: light names on white. So
    each rule of the skeleton, the parts and the views for forced colours stands in the head as well, under a root that weighs more."""
    from aid.tests.css_rules import blocks, rule, selectors
    forced = "(forced-colors: active)"
    [style] = re.findall(r'<style id="look-forced">(.*?)</style>', looks.LOOK_HEAD, re.S)
    root = "html:root[data-look] body .gradio-container .contain"
    assert ':root[data-look="grootboek"] .gradio-container .contain,' in looks.LOOK_CSS      # what it has to outweigh: the same without html and body
    asked = [(", ".join(f"{root} {one}" for one in selectors(head)), body) for head, body in blocks(look.ROUND3_CSS)[forced]]
    assert blocks(style) == {forced: asked}
    for chosen in (f'{PAGE_TAB}[aria-selected="true"]', f"{SWITCH} label.selected", '.ia-item[aria-current="true"]', ".ia-seg > .wrap > label.selected"):
        assert rule(style, f"{root} {chosen}", forced)["background"] == "Highlight", chosen


def test_the_chosen_order_of_the_field_that_places_a_document_never_runs_under_the_arrow():
    """Found in the browser look of P31 (Task 11): the field that places a document ("Andere inkooporder") holds the order and its reason in one long text, which
    the closed field clipped at its edge under the arrow of the dropdown ("... in het d" with the arrow on the last letters). The text of the field
    leaves room for the arrow and ends in an ellipsis where it is cut; the opened list wraps the whole reason, as it did."""
    from aid.review import view_case
    [body] = [text for selector, text in rules(view_case.CSS) if selector == "#review-panel .wrap-inner input"]
    assert "text-overflow: ellipsis" in body and re.search(r"padding-right: (3[2-9]|[4-9]\d)px", body)


def test_a_screen_reader_hears_the_word_of_the_page_once_a_press_is_done():
    """The page library ends each press with a word that it lacks in every language, so that a screen reader said "common.complete":
    the script of the page puts the page's own word in its place, in the language of the page."""
    script = look.PAGE_JS[look.PAGE_JS.index("const doneWords = "):][:600]
    assert json.dumps({"nl": "klaar", "en": "done"}) in script
    assert "'common.complete'" in script and "doneWords[document.documentElement.lang]" in script and "characterData: true" in script


def test_a_screen_reader_does_not_hear_the_clock_of_a_press():
    """While a press runs the page library counts its seconds ("processing | 0.4s", "queue: 1/1") in a layer that it only draws
    transparent, or over an answer line, which a screen reader reads as it changes: a layer that shows nothing says nothing, and the
    clock of an answer line is only seen."""
    assert '[data-testid="status-tracker"].hide { visibility: hidden; }' in look.PAGE_CSS
    answers = look.PAGE_JS[look.PAGE_JS.index("const answers = "):look.PAGE_JS.index("const keys = ")]
    assert "'.block.answer .progress-text, .block.row-note .progress-text'" in answers and "clock.setAttribute('aria-hidden', 'true')" in answers
