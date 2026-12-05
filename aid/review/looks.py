"""The looks of the review page (the settings redesign, plan of 3 December 2026, Task 1): today's look "standaard", which stays the
default, and three new ones the owner chose on 2 December 2026: "grootboek" (flat and ruled, in the colours of the owner's company:
a navy rail, bright blue for what is chosen and for focus, orange only as a small mark), "glas" (Liquid Glass light: glass on what
floats over a quiet wallpaper, solid panels for the content) and "glas-donker" (the same at night). The tokens, sizes and contrast
numbers come from the design's folder (docs/superpowers/specs/2026-12-02-settings-redesign: DESIGN.grootboek.md and
DESIGN.glas.md).

A look changes colour, corners and surfaces only. It is one attribute on the page's root, <html data-look="...">, which the head
script (LOOK_HEAD) sets from the browser's storage of this PC before the page's components are drawn (gradio 6.31.0 does not write
the head into the served page: its front end adds it by a script, after a first blank frame in today's ground; the head therefore
also holds the ground of each new look, so that a dark look does not flash light), and which the control "Uiterlijk" of the
section "Uw regels" changes while the page runs (LOOK_CHOSEN_JS; aid/review/page.py). The choice is kept in the browser only, never
in the settings file. A value that is no look, nothing stored, or a storage the browser refuses means "standaard". A dark Windows
does not change the look: each look sets its values on the root and on the body too, where the page library declares its own
variables again for a dark browser.

The style rules (LOOK_CSS) come after today's PAGE_CSS of aid/review/look.py in the page's style rules (launch_options of
aid/review/__main__.py) and touch nothing of today's look: every rule names a new look by its name, so "standaard" keeps every
token and rule of aid/review/look.py. In order:
- for each new look a block of its tokens (LOOK_TOKENS): every variable --ia-* of IA_TOKENS_CSS, the wallpaper (--ia-wall), the
  glass (--ia-glass, --ia-glass-rim, --ia-glass-blur, --ia-glass-shadow), the fill of a field (--ia-field), of a ticked box
  (--ia-check), and whether the browser's own pieces (scroll bars, the lists of a dropdown) are light or dark (--ia-scheme);
- the mapping of those tokens onto the page library's own theme variables, by which its components take the look;
- the ground of the page and its wallpaper, a layer fixed behind the page (a wallpaper painted as the body's fixed background is
  painted again on every scrolled frame);
- today's rules again, each colour, shadow and card corner of them written as its variable (repaint): a value of PAGE_CSS cannot be
  reached by a variable, so each such rule stands here once more with the weight of the looks' parent, above today's;
- the rules of the lanes of the build (RAIL_CSS to STATE_CSS of aid/review/look.py) again in the same place, written on the variables
  already, so that they keep their place above today's in a new look as well (a lane rule that starts with :root or
  .gradio-container itself does not match there; it then keeps its place by its own weight);
- the rules of Grootboek of its own (flat and ruled on one white pane: no card box, no tile on a radio choice, a rule under a
  heading of a group, no shadows, corners of 4 px) and of the two glass looks (the bar, the rail, the save bar and the bar of "In
  Exact invoeren" of glass; the page's ground transparent, so that the wallpaper shows);
- Grootboek's navy bar on every tab (round 2, Task 7): the head and the page tabs in the navy and the colours of the rail.

How the page library treats these rules (gradio 6.31.0, read in its bundled script and tried on the page in the feasibility test of 2
December): it writes each top-level rule twice, as written and with ".gradio-container.gradio-container-6-31-0 .contain" before it;
of a rule inside @media it keeps only that second copy, and it drops @supports, @layer, @container and @property. So the rules here
are top-level rules on the root, their second copy matching nothing; the rules inside the page are nested in one parent per look,
":root[data-look=...] .gradio-container .contain", whose four classes weigh more than the library's prefix of three; a selector holds
no comma inside it; nothing is an at-rule (the media rules of the looks, the fallbacks for less transparency, more contrast and
forced colours, stand in the head, LOOK_HEAD_STYLE); and no rule sets a longhand beside its own shorthand written with a variable,
which comes out of the library's rewriting empty. The nesting needs Edge or Chrome 120 or later.

Nothing here names an address: the wallpaper is gradients only, with no picture. The text of each look against its ground is
checked by the contrast formula of WCAG 2.x (look_contrast_pairs, aid/tests/test_looks.py): text 4.5:1, a control's edge, a focus
ring and a state mark 3:1; a translucent ground over the lightest and the darkest colour of the wallpaper (LIES_ON, WALL_COLOURS).
This module does not import the page library.
"""
import json
import re

from aid.review import look

LOOKS = ("standaard", "grootboek", "glas", "glas-donker")      # today's look first; the order of the control "Uiterlijk"
DEFAULT = LOOKS[0]
NEW_LOOKS = LOOKS[1:]
STORAGE_KEY = "inkoopassistent-look"                           # the name under which the browser of this PC keeps the choice

# Today's tokens, the look "standaard": the variables of IA_TOKENS_CSS with their values.
TODAY_TOKENS = dict(re.findall(r"(--ia-[\w-]+): ([^;]+);", look.IA_TOKENS_CSS))
# the colours of the state words on the rail of the settings tab, which a new look sets (today's look takes the page's tones)
RAIL_TONES = ("--ia-rail-done", "--ia-rail-attention", "--ia-rail-problem", "--ia-rail-waiting")
TOKEN_NAMES = (*TODAY_TOKENS, "--ia-wall", "--ia-glass", "--ia-glass-rim", "--ia-glass-blur", "--ia-glass-shadow", "--ia-field",
               "--ia-check", "--ia-scheme", *RAIL_TONES)

# The colours of the wallpaper of a glass look: its ground and four soft fields (blue, sky, sea green, sand), as DESIGN.glas.md
# gives them; the lightest and the darkest of them are the worst a translucent ground can lie on.
WALL_COLOURS = {"glas": ("#E6EEF3", "#C4DCF2", "#D8E8F5", "#BFE5DA", "#EFE4CD"),
                "glas-donker": ("#0A161D", "#10304A", "#0D2535", "#0C3D3C", "#1C2A30")}


def _wall(ground: str, blue: str, sky: str, green: str, sand: str) -> str:
    """The wallpaper: four soft fields of colour in the corners over the ground, still and unmarked."""
    return (f"radial-gradient(60% 70% at 6% 10%, {blue} 0, transparent 64%), radial-gradient(54% 58% at 96% 4%, {sky} 0, transparent 62%), "
            f"radial-gradient(60% 66% at 84% 96%, {green} 0, transparent 64%), radial-gradient(48% 56% at 8% 98%, {sand} 0, transparent 62%), "
            f"linear-gradient({ground}, {ground})")


def _tones(done: tuple[str, str], attention: tuple[str, str], problem: tuple[str, str], waiting: tuple[str, str]) -> dict[str, str]:
    return {f"--ia-{name}{part}": colour for name, pair in (("done", done), ("attention", attention), ("problem", problem), ("waiting", waiting))
            for part, colour in zip(("", "-tint"), pair)}


_GLASS_BLUR = "blur(16px) saturate(150%)"

# The tokens of each new look, in the order of TOKEN_NAMES. Grootboek takes the colours of the owner's company (DESIGN.grootboek.md;
# the ink is its darker navy): navy for the rail and the one filled button, bright blue for focus, links and what is chosen, orange
# only as the mark of the chosen rail item, with no text on it. It has no glass and no shadow: its "glass" is the ground of a bar.
# The glass looks (DESIGN.glas.md) have a translucent rail, glass and chosen rail item; a line is written solid (the mockup's line
# at 12 to 14 percent of the ink, laid over a panel). Each new look gives the state words of the rail of the settings tab their own
# colours (--ia-rail-<tone>, read by aid/review/rail.py): Grootboek those of DESIGN.grootboek.md, light on its navy rail; a glass
# look its own tones, a step darker in "glas" and a step lighter in "glas-donker" than those of the page, so that each holds 4.5:1
# on the chosen rail item too, also where that item is laid straight on the wallpaper, as the design's contrast.js measures it.
LOOK_TOKENS: dict[str, dict[str, str]] = {
    "grootboek": {
        "--ia-ground": "#ECECF2", "--ia-surface": "#FFFFFF", "--ia-surface-2": "#ECECF2", "--ia-tint": "#ECECF2", "--ia-ink": "#17104C",
        "--ia-muted": "#5F5B84", "--ia-control": "#7C799B", "--ia-line": "#D0CFDF", "--ia-line-strong": "#7C799B",
        "--ia-accent": "#29235C", "--ia-accent-hover": "#17104C", "--ia-accent-tint": "#E9E8FF", "--ia-on-accent": "#FFFFFF",
        "--ia-rail": "#29235C", "--ia-rail-ink": "#FFFFFF", "--ia-rail-muted": "#D0CFDF", "--ia-rail-active": "#3A3478",
        "--ia-rail-mark": "#F7941D", "--ia-ring": "#4945FF",
        **_tones(("#1C6B3A", "#E1F2E6"), ("#7A4D00", "#FFF1CC"), ("#A82A1F", "#FBE6E3"), ("#5F5B84", "#ECECF2")),
        "--ia-radius-s": "4px", "--ia-radius-m": "4px", "--ia-radius-l": "6px", "--ia-shadow": "none",
        "--ia-wall": "none", "--ia-glass": "#ECECF2", "--ia-glass-rim": "none", "--ia-glass-blur": "none", "--ia-glass-shadow": "none",
        "--ia-field": "#FFFFFF", "--ia-check": "#4945FF", "--ia-scheme": "light",
        "--ia-rail-done": "#9FE0B6", "--ia-rail-attention": "#F6D584", "--ia-rail-problem": "#FFB9AE", "--ia-rail-waiting": "#D0CFDF",
    },
    "glas": {
        "--ia-ground": "#E6EEF3", "--ia-surface": "#FCFDFE", "--ia-surface-2": "#F1F5F7", "--ia-tint": "#F1F5F7", "--ia-ink": "#14212B",
        "--ia-muted": "#46545E", "--ia-control": "#7D8992", "--ia-line": "#DDE3E7", "--ia-line-strong": "#C5CED4",
        "--ia-accent": "#1A62C7", "--ia-accent-hover": "#1456B3", "--ia-accent-tint": "#E3EEFB", "--ia-on-accent": "#FFFFFF",
        "--ia-rail": "rgb(236 242 245 / 0.66)", "--ia-rail-ink": "#14212B", "--ia-rail-muted": "#3F4B54",
        "--ia-rail-active": "rgb(20 33 43 / 0.1)", "--ia-rail-mark": "#1456B3", "--ia-ring": "#1A62C7",
        **_tones(("#17693A", "#E2F1E7"), ("#7D4F00", "#FBEFCF"), ("#B3261A", "#FBE6E3"), ("#46545E", "#E9EEF1")),
        "--ia-radius-s": "8px", "--ia-radius-m": "16px", "--ia-radius-l": "12px", "--ia-shadow": "none",
        "--ia-wall": _wall(*WALL_COLOURS["glas"]), "--ia-glass": "rgb(255 255 255 / 0.6)",
        "--ia-glass-rim": ("linear-gradient(135deg, rgb(255 255 255 / 0.95) 0%, rgb(255 255 255 / 0.35) 30%, rgb(255 255 255 / 0.12) 55%, "
                           "rgb(255 255 255 / 0.7) 100%)"),
        "--ia-glass-blur": _GLASS_BLUR, "--ia-glass-shadow": "inset 0 1px 0 rgb(255 255 255 / 0.75), 0 8px 28px rgb(20 40 60 / 0.14)",
        "--ia-field": "#FCFDFE", "--ia-check": "#1A62C7", "--ia-scheme": "light",
        "--ia-rail-done": "#155E34", "--ia-rail-attention": "#734900", "--ia-rail-problem": "#9E2017", "--ia-rail-waiting": "#46545E",
    },
    "glas-donker": {
        "--ia-ground": "#0A161D", "--ia-surface": "#17222A", "--ia-surface-2": "#1F2C35", "--ia-tint": "#1F2C35", "--ia-ink": "#EEF3F6",
        "--ia-muted": "#BCC7CF", "--ia-control": "#7B8894", "--ia-line": "#33414B", "--ia-line-strong": "#4A5864",
        "--ia-accent": "#2A68D0", "--ia-accent-hover": "#1F5BC0", "--ia-accent-tint": "#1C3557", "--ia-on-accent": "#FFFFFF",
        "--ia-rail": "rgb(16 28 36 / 0.66)", "--ia-rail-ink": "#EEF3F6", "--ia-rail-muted": "#D3DBE0",
        "--ia-rail-active": "rgb(238 243 246 / 0.14)", "--ia-rail-mark": "#8BBCFF", "--ia-ring": "#8BBCFF",
        **_tones(("#6FD39B", "#163527"), ("#F0BF63", "#3A2C0B"), ("#FF9388", "#43201D"), ("#BCC7CF", "#26333C")),
        "--ia-radius-s": "8px", "--ia-radius-m": "16px", "--ia-radius-l": "12px", "--ia-shadow": "none",
        "--ia-wall": _wall(*WALL_COLOURS["glas-donker"]), "--ia-glass": "rgb(46 58 68 / 0.86)",
        "--ia-glass-rim": ("linear-gradient(135deg, rgb(255 255 255 / 0.34) 0%, rgb(255 255 255 / 0.1) 30%, rgb(255 255 255 / 0.04) 55%, "
                           "rgb(255 255 255 / 0.22) 100%)"),
        "--ia-glass-blur": _GLASS_BLUR, "--ia-glass-shadow": "inset 0 1px 0 rgb(255 255 255 / 0.16), 0 8px 28px rgb(0 0 0 / 0.4)",
        "--ia-field": "#1F2C35", "--ia-check": "#2A68D0", "--ia-scheme": "dark",
        "--ia-rail-done": "#78D6A1", "--ia-rail-attention": "#F0BF63", "--ia-rail-problem": "#FFAFA7", "--ia-rail-waiting": "#BCC7CF",
    },
}

# What a translucent token lies on, for its contrast: the rail and the glass on the wallpaper, the chosen rail item on the rail.
LIES_ON = {"--ia-rail": "--ia-wall", "--ia-glass": "--ia-wall", "--ia-rail-active": "--ia-rail"}

# The ground of the page in each new look: Grootboek's content is one white pane (its ground colour is kept for the bars, the heads
# of tables and the fixed fields), a glass look shows its ground under the wallpaper.
PAGE_GROUND = {"grootboek": "--ia-surface", "glas": "--ia-ground", "glas-donker": "--ia-ground"}


def look_tokens(look_id: str) -> dict[str, str]:
    """The tokens of a look: today's (IA_TOKENS_CSS of aid/review/look.py) for "standaard", else those of LOOK_TOKENS."""
    return dict(TODAY_TOKENS) if look_id == DEFAULT else LOOK_TOKENS[look_id]


def look_contrast_pairs(look_id: str) -> list[tuple[str, str, float]]:
    """The pairs of a look that the contrast formula checks, as (the variable of the text or mark, the variable of its ground, the
    least ratio): text 4.5, a control's edge, a focus ring and a mark 3. The wallpaper is --ia-wall. A pair that names a variable
    the look does not have (today's has no glass) is left out."""
    grounds = ("--ia-ground", "--ia-surface", "--ia-surface-2", "--ia-tint", "--ia-field")
    text = [("--ia-ink", ground) for ground in (*grounds, "--ia-accent-tint", "--ia-glass", "--ia-wall")]
    text += [("--ia-muted", ground) for ground in (*grounds, "--ia-accent-tint", "--ia-glass", "--ia-wall")]     # help, meta, placeholders
    text += [("--ia-ring", ground) for ground in (*grounds, "--ia-accent-tint")]               # links and the chosen page tab
    text += [("--ia-on-accent", "--ia-accent"), ("--ia-on-accent", "--ia-accent-hover")]       # the one filled button
    for tone in ("done", "attention", "problem", "waiting"):
        text += [(f"--ia-{tone}", ground) for ground in (f"--ia-{tone}-tint", "--ia-surface", "--ia-ground")]
        text += [("--ia-ink", f"--ia-{tone}-tint")]                                            # a notice in a tone
    text += [(ink, ground) for ink in ("--ia-rail-ink", "--ia-rail-muted") for ground in ("--ia-rail", "--ia-rail-active")]
    tokens = look_tokens(look_id)
    for tone in ("done", "attention", "problem", "waiting", "info"):        # the state words of the rail, as aid/review/rail.py colours them
        word = f"--ia-rail-{tone}" if f"--ia-rail-{tone}" in tokens else "--ia-rail-muted" if tone == "info" else f"--ia-{tone}"
        text += [(word, ground) for ground in ("--ia-rail", "--ia-rail-active")]
    marks = [("--ia-control", ground) for ground in (*grounds, "--ia-glass")]                  # the edge of a field, a box, a button
    marks += [("--ia-ring", ground) for ground in (*grounds, "--ia-accent-tint")]              # the focus ring
    marks += [("--ia-check", "--ia-surface"), ("--ia-on-accent", "--ia-check"), ("--ia-accent", "--ia-surface")]    # ticked box, filled button
    marks += [("--ia-rail-mark", "--ia-rail-active"), ("--ia-rail-mark", "--ia-rail")]
    if look_id == "grootboek":                  # the navy bar (_navy_bar): its texts and marks on the rail's colours
        text += [("--ia-rail-attention", "--ia-rail-active")]                               # the chip "Proefstand aan"
        marks += [("--ia-rail-ink", "--ia-rail"), ("--ia-rail-ink", "--ia-rail-active"),    # the focus ring on the bar
                  ("--ia-rail-muted", "--ia-rail"), ("--ia-surface", "--ia-rail"),          # the language switch's edge, its choice
                  ("--ia-rail-attention", "--ia-rail"), ("--ia-rail-attention", "--ia-rail-active")]     # the chip's edge and icon
    have = set(look_tokens(look_id)) | {"--ia-wall"}
    return [(one, two, minimum) for pairs, minimum in ((text, 4.5), (marks, 3)) for one, two in pairs if {one, two} <= have]


def look_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
    """The choices of the control "Uiterlijk" in a language: (the look's name, its id), in the order of LOOKS."""
    return [(strings[f"look:{look_id}"], look_id) for look_id in LOOKS]


# --- the head script and the control's two scripts, which run in the browser only ---

def _script(text: str) -> str:
    """A script of the looks with the four looks, the name of the storage and the default written in as JavaScript values."""
    for name, value in (("LOOKS", LOOKS), ("KEY", STORAGE_KEY), ("DEFAULT", DEFAULT)):
        text = text.replace(f"__{name}__", json.dumps(value))
    return text


# The fallbacks of the looks (Task 7 of the plan), each in a media rule of its own, in the head: the page library keeps of a rule
# inside @media of css= only its own copy with its prefix, which a rule on the root of a look never matches, and it does not touch the
# head. Nothing stands outside a media rule, so that a PC that asks for none of them sees the looks as they are. Every selector starts
# with html:root, whose weight is above that of the looks' blocks of tokens (:root[data-look=...] and its body) and above the rules of
# the page library's components; an id named twice, or a :not() of an id no element has, lifts a rule above the looks' own rules of
# the same element, without !important.
# - Less transparency, or more contrast: every glass surface of a glass look is opaque. The glass and the rail take the colour of a
#   panel (OPAQUE), with no blur and a plain edge in the colour of a strong line; the chosen rail item stays a tint on it.
# - Forced colours (a contrast theme of Windows): the browser sets every colour, so the wallpaper and the blur are dropped; the rail
#   and the save bars keep an edge in the colour of text on the window's ground, and the chosen tab of both tab lists, whose ground
#   the browser drops, an edge in the colour of what is chosen. An edge and not an outline: the outline is the focus ring, which the
#   chosen tab, where the keyboard lands in a tab list, must still show. Every tab of both lists has an edge of that width in the
#   colour of the window's ground, so that choosing a tab moves nothing; the focus ring of a rail tab, which stands on the tab,
#   stands 2 px off it, so that it is not read as a thicker edge. The state words of the rail keep their icon (a mask over the
#   colour of the words, which the browser would drop as a picture) in the colour of text. Grootboek's navy bar draws no band,
#   which the browser would leave under the theme's text.
# - Less motion: only colours change. No animation, no transition of a size, a place or a turn, and no smooth scrolling.
# The rules of forced colours and of less motion name no look, so they hold in standaard too, on purpose: layout 1, and so the rail,
# is drawn in every look, and a PC that asks for forced colours or less motion asks it of the whole page.
# The rules of a narrow window (the page tabs on a row of their own below 1280 px, the rail a row of tabs above the content below
# 1100 px and so at 200 percent zoom) name no root and no look, so the page library's copy matches them in every look: they stay in
# RAIL_CSS of aid/review/look.py.
OPAQUE = {"--ia-glass": "--ia-surface", "--ia-rail": "--ia-surface"}      # what the glass and the rail take where the PC asks for less glass
GLASS_LOOKS = ("glas", "glas-donker")


def opaque_tokens(look_id: str) -> dict[str, str]:
    """The tokens of a glass look where the PC asks for less transparency or more contrast: the glass and the rail opaque, in the
    colour of a panel. A look without glass raises KeyError."""
    if look_id not in GLASS_LOOKS:
        raise KeyError(look_id)
    tokens = dict(LOOK_TOKENS[look_id])
    tokens.update({name: tokens[token] for name, token in OPAQUE.items()})
    return tokens


_STILL = ":not(#ia-still)"      # an id no element has: a rule of less motion weighs more than any rule of one class or more


def _head_rule(selector: str, declarations: dict[str, str]) -> str:
    return f"{selector} {{ " + " ".join(f"{name}: {value};" for name, value in declarations.items()) + " }"


_OPAQUE_RULE = _head_rule(", ".join(f'html:root[data-look="{look_id}"]{tail}' for look_id in GLASS_LOOKS for tail in ("", " body")),
                          {**{name: f"var({token})" for name, token in OPAQUE.items()}, "--ia-glass-blur": "none",
                           "--ia-glass-rim": "linear-gradient(var(--ia-line-strong), var(--ia-line-strong))"})
_TAB_LISTS = ('html:root[data-look] body .page-tabs > .tab-wrapper [role="tablist"] > [role="tab"]',      # the page's tabs and the rail
              'html:root[data-look] body #settings-sections#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]')
_FORCED_RULES = [
    _head_rule("html:root[data-look], html:root[data-look] body", {"--ia-wall": "none", "--ia-glass-blur": "none"}),
    _head_rule("html:root[data-look] body::before", {"display": "none"}),
    _head_rule("html:root[data-look] body #settings-sections#settings-sections > .tab-wrapper", {"border-color": "CanvasText", "background": "Canvas"}),
    _head_rule("html:root[data-look] body #settings-sections#settings-sections .ia-savebar", {"border": "1px solid CanvasText", "background": "Canvas"}),
    _head_rule(", ".join(_TAB_LISTS), {"border": "2px solid Canvas"}),
    _head_rule(", ".join(f'{tabs}[aria-selected="true"]' for tabs in _TAB_LISTS), {"border-color": "Highlight"}),
    _head_rule(f"{_TAB_LISTS[1]}:focus-visible", {"outline-offset": "2px"}),
    _head_rule('html:root[data-look] body #settings-sections#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]::after',
               {"forced-color-adjust": "none", "color": "CanvasText"}),
    # Grootboek's navy bar (_navy_bar): the browser leaves its band, an image, under the theme's text, so it draws none
    _head_rule('html:root[data-look="grootboek"] body #page-head#page-head, '
               'html:root[data-look="grootboek"] body .page-tabs > .tab-wrapper:not(#ia-still)', {"border-image": "none"}),
]
_MOTION_RULES = [
    _head_rule("html:root", {"scroll-behavior": "auto"}),
    _head_rule(f"html:root body *{_STILL}, html:root body *{_STILL}::before, html:root body *{_STILL}::after",
               {"animation": "none", "transition-property": "color, background-color, border-color, outline-color, fill, stroke"}),
]


def _media(query: str, lines: list[str]) -> str:
    return f"@media {query} {{\n" + "\n".join(f"  {line}" for line in lines) + "\n}\n"


LOOK_HEAD_STYLE = (_media("(prefers-reduced-transparency: reduce), (prefers-contrast: more)", [_OPAQUE_RULE])
                   + _media("(forced-colors: active)", _FORCED_RULES) + _media("(prefers-reduced-motion: reduce)", _MOTION_RULES))
# The ground of the page of each new look as a value: the page library sets the head in the page by a script, before it draws the
# components but also before the style rules of the looks arrive, so a dark look would otherwise show a light ground for a moment.
LOOK_HEAD_GROUND = " ".join(f':root[data-look="{look_id}"] body {{ background: {LOOK_TOKENS[look_id][token]}; }}'
                            for look_id, token in PAGE_GROUND.items())
LOOK_HEAD = (_script("<script>(function () { var looks = __LOOKS__, look = __DEFAULT__; try { var stored = window.localStorage.getItem(__KEY__); "
                     "if (looks.indexOf(stored) >= 0) { look = stored; } } catch (error) {} "
                     'document.documentElement.setAttribute("data-look", look); })();</script>')
             + f'<style id="look-ground">{LOOK_HEAD_GROUND}</style><style id="look-media">{LOOK_HEAD_STYLE}</style>')

# At the page's load: the look stored in the browser, as the control's value.
LOOK_READ_JS = _script("() => { const looks = __LOOKS__; try { const stored = window.localStorage.getItem(__KEY__); "
                       "return looks.includes(stored) ? stored : __DEFAULT__; } catch (error) { return __DEFAULT__; } }")

# A choice: the look set on <html>, kept in the browser (where the browser refuses, for this visit only), and the page library asked
# to measure its tab lists again, since a look changes their widths.
LOOK_CHOSEN_JS = _script("(look) => { const looks = __LOOKS__; const chosen = looks.includes(look) ? look : __DEFAULT__; "
                         'document.documentElement.setAttribute("data-look", chosen); '
                         "try { window.localStorage.setItem(__KEY__, chosen); } catch (error) {} "
                         'window.dispatchEvent(new Event("resize")); return []; }')


# --- the style rules ---

def _scope(looks: tuple[str, ...], tail: str = "") -> str:
    """The selectors of a rule for the looks named, each on the page's root by its name, with tail after it."""
    return ", ".join(f':root[data-look="{look_id}"]{tail}' for look_id in looks)


def _nested(looks: tuple[str, ...], lines: list[str]) -> str:
    """Rules inside the page, nested in the parent of the looks named, which weighs more than the page library's prefix."""
    return f"{_scope(looks, ' .gradio-container .contain')} {{\n" + "\n".join(f"  {line}" for line in lines) + "\n}\n"


def _rule(selector: str, declarations: dict[str, str]) -> str:
    return f"{selector} {{ " + " ".join(f"{name}: {value};" for name, value in declarations.items()) + " }"


def _var(name: str) -> str:
    return f"var(--ia-{name})"


# The page library's theme variables (those of page_theme of aid/review/look.py) and the token each takes in a new look.
_MAPPING = {
    "color-scheme": _var("scheme"),
    "--body-background-fill": _var("ground"), "--background-fill-primary": _var("surface"), "--background-fill-secondary": _var("surface-2"),
    "--body-text-color": _var("ink"), "--body-text-color-subdued": _var("muted"),
    "--color-accent": _var("accent"), "--color-accent-soft": _var("accent-tint"), "--border-color-accent": _var("accent"),
    "--border-color-accent-subdued": _var("accent"), "--border-color-primary": _var("line"),
    **{f"--link-text-color{state}": _var("ring") for state in ("", "-hover", "-visited", "-active")},
    "--block-background-fill": _var("surface"), "--block-border-color": _var("line"), "--block-radius": _var("radius-l"),
    "--block-title-text-color": _var("ink"), "--block-label-text-color": _var("ink"), "--block-label-background-fill": _var("surface"),
    "--block-info-text-color": _var("muted"), "--container-radius": _var("radius-l"),
    **{f"--input-background-fill{state}": _var("field") for state in ("", "-hover", "-focus")},
    "--input-border-color": _var("control"), "--input-border-color-hover": _var("muted"), "--input-border-color-focus": _var("ring"),
    "--input-placeholder-color": _var("muted"), "--input-radius": _var("radius-m"), "--input-shadow-focus": f"0 0 0 1px {_var('ring')}",
    "--checkbox-border-color": _var("control"), "--checkbox-border-color-hover": _var("muted"), "--checkbox-border-color-focus": _var("ring"),
    "--checkbox-border-color-selected": _var("check"), "--checkbox-background-color-selected": _var("check"),
    **{f"--checkbox-background-color{state}": _var("field") for state in ("", "-hover", "-focus")},
    "--checkbox-label-background-fill": _var("surface"), "--checkbox-label-background-fill-hover": _var("surface-2"),
    "--checkbox-label-background-fill-selected": _var("accent-tint"), "--checkbox-label-border-color": _var("line-strong"),
    "--checkbox-label-border-color-hover": _var("control"), "--checkbox-label-border-color-selected": _var("ring"),
    "--checkbox-label-text-color": _var("ink"), "--checkbox-label-text-color-selected": _var("ink"),
    "--table-border-color": _var("line"), "--table-even-background-fill": _var("surface"), "--table-odd-background-fill": _var("surface"),
    "--table-row-focus": _var("accent-tint"), "--table-text-color": _var("ink"), "--table-radius": _var("radius-l"),
    "--accordion-text-color": _var("ink"),
    "--button-primary-background-fill": _var("accent"), "--button-primary-background-fill-hover": _var("accent-hover"),
    "--button-primary-border-color": _var("accent"), "--button-primary-border-color-hover": _var("accent-hover"),
    "--button-primary-text-color": _var("on-accent"), "--button-primary-text-color-hover": _var("on-accent"),
    "--button-secondary-background-fill": _var("surface"), "--button-secondary-background-fill-hover": _var("surface-2"),
    "--button-secondary-border-color": _var("control"), "--button-secondary-border-color-hover": _var("muted"),
    "--button-secondary-text-color": _var("ink"), "--button-secondary-text-color-hover": _var("ink"),
    "--button-cancel-background-fill": _var("surface"), "--button-cancel-background-fill-hover": _var("problem-tint"),
    "--button-cancel-border-color": _var("problem"), "--button-cancel-border-color-hover": _var("problem"),
    "--button-cancel-text-color": _var("problem"), "--button-cancel-text-color-hover": _var("problem"),
    **{f"--button-{size}-radius": _var("radius-m") for size in ("large", "medium", "small")},
    "--error-background-fill": _var("problem-tint"), "--error-border-color": _var("problem"), "--error-text-color": _var("problem"),
    "--error-icon-color": _var("problem"), "--loader-color": _var("accent"), "--shadow-drop-lg": f"0 0 0 1px {_var('line-strong')}",
    # some of the library's components read the steps of its neutral hue directly (the table's tools, an icon button, a hint)
    **{f"--neutral-{step}": _var(name) for step, name in (("50", "surface-2"), ("100", "surface-2"), ("200", "line"), ("300", "line-strong"),
                                                         ("400", "control"), ("500", "muted"), ("600", "muted"), ("700", "ink"),
                                                         ("800", "ink"), ("900", "ink"), ("950", "ink"))},
}
MAPPING_HEAD = ", ".join(f'{_scope((look_id,))}, {_scope((look_id,), " body")}' for look_id in NEW_LOOKS) + " {"

# today's colours by the variable a new look sets in their place
_BY_COLOUR = {look.GROUND: "ground", look.SURFACE: "surface", look.SURFACE_2: "surface-2", look.TINT: "tint", look.INK: "ink",
              look.INK_HOVER: "surface-2", look.MUTED: "muted", look.CONTROL: "control", look.LINE: "line", look.LINE_STRONG: "line-strong",
              look.ACCENT: "accent", look.ACCENT_HOVER: "accent-hover", look.ACCENT_TINT: "accent-tint"}
for _name, _tone in look.TONES.items():           # a tone's mark takes the colour of its words, which holds 3:1 on its tint and more
    for _colour, _variable in ((_tone.text, _name), (_tone.tint, f"{_name}-tint"), (_tone.mark, _name)):
        _BY_COLOUR.setdefault(_colour, _variable)
_RADII = {"6px": _var("radius-s"), "8px": _var("radius-m"), "12px": _var("radius-l")}       # today's corners: small, middle, card
_HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")


def _variable_of(colour: str, name: str, selector: str) -> str:
    """The variable a new look sets in the place of one of today's colours, in a declaration of a rule: as a token, except the accent
    where it is no ground (a focus ring, a link, the words of the chosen tab: the ring of a look, Grootboek's bright blue), white as
    words (those of a filled button), and the ground and the mark of the tone "waiting", which share today's colours of a surface and
    of a control's edge."""
    colour = colour.upper()
    waiting = look.TONES["waiting"]
    if ".waiting" in selector and colour in (waiting.tint, waiting.mark):
        return _var("waiting-tint" if colour == waiting.tint else "waiting")
    if colour == look.ACCENT and not name.startswith("background"):
        return _var("ring")
    if colour == look.SURFACE and name == "color":
        return _var("on-accent")
    return _var(_BY_COLOUR[colour])


def _top_rules(css: str) -> list[tuple[str, str]]:
    """The top-level style rules of a style sheet without its comments, as (selector, body), each on one line; at-rules are left out."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found, depth, last, start, head = [], 0, 0, 0, ""
    for at, char in enumerate(css):
        if char == "{":
            if depth == 0:
                head, start = " ".join(css[last:at].split()), at + 1
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                if not head.startswith("@"):
                    found.append((head, " ".join(css[start:at].split())))
                last = at + 1
    return found


def repaint(css: str) -> str:
    """Today's rules of css again, nested in the new looks, with only their declarations that name a colour of today's tokens, today's
    shadow of a card or one of its corners, each written as its variable: so that a new look gives each of today's colours its own."""
    lines = []
    for selector, body in _top_rules(css):
        kept = []
        for declaration in filter(None, (part.strip() for part in body.split(";"))):
            name, value = (part.strip() for part in declaration.split(":", 1))
            corner = name == "border-radius" and value in _RADII
            if not (_HEX.search(value) or look.CARD_SHADOW in value or corner):
                continue
            value = _RADII[value] if corner else value.replace(look.CARD_SHADOW, _var("shadow"))
            kept.append(f"{name}: {_HEX.sub(lambda found: _variable_of(found.group(0), name, selector), value)};")
        if kept:
            lines.append(f"{selector} {{ {' '.join(kept)} }}")
    return _nested(NEW_LOOKS, lines)


def _todays_rules() -> str:
    """Today's rules of PAGE_CSS: those before the variables of the redesign and the lanes' rules."""
    return look.PAGE_CSS[:look.PAGE_CSS.index(look.IA_TOKENS_CSS)]


def _lanes() -> str:
    """The rules of the lanes of the build, as aid/review/look.py joins them into PAGE_CSS after the variables."""
    return "".join(getattr(look, name) for name in ("RAIL_CSS", "RULES_CSS", "SUPPLIERS_CSS", "MAILBOX_CSS", "EXACT_CSS", "STATE_CSS"))


_GLASS = ("glas", "glas-donker")


def _boxes(today: str) -> list[str]:
    """The selectors of today's rules that draw a box: a ground with a hairline edge all round (the cards, the fold of all cases,
    the answer, the idle card, the preview of the next case)."""
    edge = f"border: 1px solid {look.LINE}"
    return [selector.strip() for head, body in _top_rules(today) if edge in body and "background:" in body for selector in head.split(",")]


def _flat(today: str) -> list[str]:
    """Grootboek's own rules (DESIGN.grootboek.md): flat and ruled on one white pane. No box of today's rules keeps its edge, ground,
    corner or shadow, no state of one lifts it, and its content stands level with the rest of the pane; the strip and the fold of all
    cases end with a hairline; a heading of a group has a rule under it; a radio choice has no tile (on the root, LOOK_CSS); only what
    must be a box stays one, at 6 px (the pages of the two documents; the samples and the log keep the page library's own box). No
    shadow on a button or a field, corners of 4 px; the bar over the list of "In Exact invoeren" on the white pane; a disabled filled
    button on the ground colour, where its muted words hold 4.5:1 (on the hairline colour they would not)."""
    return [f"{', '.join(_boxes(today))} {{ background: none; border: 0; border-radius: 0; box-shadow: none; }}",
            "#review-answer-row:has(#review-next:not(.hidden)) { box-shadow: none; }",
            # with no edge, a box's content stands at the edge of the pane, level with what lies between the boxes; the settings
            # tab keeps its room beside its sections (the rail of Task 2)
            f"{', '.join(box for box in _boxes(today) if box != '#settings-sections > .tabitem')} {{ padding-inline: 0; }}",
            "#review-strip-row, #review-all { border-bottom: 1px solid var(--ia-line); }",
            ".prose h2, #exact-block .prose h3 { padding-bottom: 8px; border-bottom: 1px solid var(--ia-line-strong); }",
            ".block.doc-view .grid-wrap, .block.doc-view .gallery-container { border-radius: var(--ia-radius-l); }",
            "#hand-actions { background: var(--ia-surface); }",
            "button.primary:disabled { background: var(--ia-surface-2); border-color: var(--ia-line); }",
            "button.primary:not(:disabled), button.primary:hover:not(:disabled), button.secondary:not(:disabled), "
            "button.secondary:hover:not(:disabled) { box-shadow: none; }",
            ".chip { border-radius: var(--ia-radius-s); }",
            '.page-tabs > .tab-wrapper > .tab-container [role="tab"], .page-tabs > .tab-wrapper > .overflow-menu > button '
            "{ border-radius: var(--ia-radius-m); }",
            ".block.language-switch .wrap, .block.language-switch label, .block.language-switch label.selected "
            "{ border-radius: var(--ia-radius-m); }",
            'input[type="text"], input[type="number"], textarea, .wrap:has(> .wrap-inner) { box-shadow: none; }']


def _navy_bar() -> list[str]:
    """Grootboek's bar (round 2, Task 7, the owner's request of 4 December 2026): the navy of the settings rail on every tab, so that
    the look shows on every tab and not only in the rail. The head draws the navy from the top of the window and from side to side,
    with no hairline under it. The list of the page tabs draws the same band: at 1280 px and wider it lies on the head's, in its
    line, and the name (its heading as wide as its words, so that the tabs beside it keep their clicks), the chip and the
    language switch stand above it; below 1280 px, where the tabs take a row of their own under the head (RAIL_CSS of
    aid/review/look.py), it makes that row and the gap above it navy too, with no rule inside @media.
    On it the rail's colours: the name and a chosen tab in the rail's ink, an unchosen tab and language in its muted ink, a tab or
    a language under the pointer on the rail's active fill; the chosen tab on that fill with the orange of the rail's mark as a bar
    of 3 px at its foot, under its words and never under text; the language switch with an edge in the muted ink and the chosen
    language a white segment in the ink; the chip "Proefstand aan", with its icon and its word, in the rail's tone of attention on
    the active fill; the focus ring white. look_contrast_pairs names each pair."""
    tab = '.page-tabs > .tab-wrapper > .tab-container [role="tab"]'
    switch = "#page-head .block.language-switch"
    return ["#page-head { border-image: linear-gradient(var(--ia-rail), var(--ia-rail)) fill 0 // 100vmax 100vmax 0; box-shadow: none; }",
            "#page-head > #test-mode-chip, #page-head > .form { position: relative; z-index: 3; }",
            "#page-head .prose h1 { position: relative; z-index: 3; width: max-content; color: var(--ia-rail-ink); }",
            ".page-tabs > .tab-wrapper { border-image: linear-gradient(var(--ia-rail), var(--ia-rail)) fill 0 // var(--layout-gap) 100vmax 0; }",
            f"{tab} {{ color: var(--ia-rail-muted); }}",
            f'{tab}:hover:not([aria-selected="true"]) {{ color: var(--ia-rail-ink); background: var(--ia-rail-active); }}',
            f'{tab}[aria-selected="true"] {{ color: var(--ia-rail-ink); font-weight: 600; background: linear-gradient(var(--ia-rail-mark), '
            "var(--ia-rail-mark)) 0 100% / 100% 3px no-repeat, var(--ia-rail-active); }",
            f"{tab}:focus-visible {{ outline-color: var(--ia-rail-ink); }}",
            f"{switch} .wrap {{ background: transparent; box-shadow: inset 0 0 0 1px var(--ia-rail-muted); }}",
            f"{switch} label {{ color: var(--ia-rail-muted); }}",
            f"{switch} label:hover {{ color: var(--ia-rail-ink); background: var(--ia-rail-active); }}",
            f"{switch} label.selected {{ color: var(--ia-ink); background: var(--ia-surface); box-shadow: none; }}",
            f"{switch} label:has(input:focus-visible) {{ outline: 2px solid var(--ia-rail-ink); }}",
            "#page-head .ia-chip.tone-attention { color: var(--ia-rail-attention); background: var(--ia-rail-active); "
            "box-shadow: inset 0 0 0 1px var(--ia-rail-attention); }"]


def build_look_css(today: str, lanes: str) -> str:
    """The style rules of the new looks, on today's rules and the lanes' rules given (see the module docstring for their order)."""
    def root(looks: tuple[str, ...]) -> str:                 # the root and the body of each look named
        return ", ".join(f'{_scope((look_id,))}, {_scope((look_id,), " body")}' for look_id in looks)

    tokens = "".join("\n" + _rule(root((look_id,)), values) for look_id, values in LOOK_TOKENS.items())
    mapping = "\n" + _rule(MAPPING_HEAD[:-2], _MAPPING)
    wall = {"content": '""', "position": "fixed", "inset": "0", "z-index": "-1", "pointer-events": "none", "background": _var("wall")}
    untiled = {f"--checkbox-label-{part}": "transparent" for part in ("background-fill", "background-fill-hover", "background-fill-selected",
                                                                     "border-color", "border-color-hover", "border-color-selected")}
    page = "".join("\n" + rule for rule in (
        *(_rule(_scope((look_id,), " body"), {"background": f"var({ground})", "color": _var("ink")}) for look_id, ground in PAGE_GROUND.items()),
        _rule(_scope(NEW_LOOKS, " body::before"), wall),
        _rule(root(("grootboek",)), {"--body-background-fill": _var("surface"), **untiled, "--checkbox-label-shadow": "none"}),
        _rule(root(_GLASS), {"--body-background-fill": "transparent"}))) + "\n"
    lane = _nested(NEW_LOOKS, [line for line in lanes.strip().splitlines()]) if lanes.strip() else ""
    flat = _flat(today)
    # the bar is one band of glass from the top of the window to the head's hairline, with the page tabs in its line (RAIL_CSS of
    # aid/review/look.py); the hairline is the last pixel of the head's own image, since the shadows that draw it in today's look
    # would show through the glass beside the head; the tabs' list draws no glass of its own, so that no second layer lies over
    # the name and the language switch, and below 1280 px, where the tabs take a row of their own, they stand on the wallpaper
    glass = ["#page-head { border-image: linear-gradient(var(--ia-glass) calc(100% - 1px), var(--ia-line) calc(100% - 1px)) "
             "fill 0 // 100vmax 100vmax 0; box-shadow: none; }",
             ".page-tabs > .tab-wrapper { border-image: none; box-shadow: none; }",
             "#hand-actions { background: var(--ia-glass); backdrop-filter: var(--ia-glass-blur); }",
             ".block.language-switch .wrap { background: var(--ia-glass); box-shadow: inset 0 0 0 1px var(--ia-line); "
             "backdrop-filter: var(--ia-glass-blur); }",
             "#settings-sections > .tab-wrapper { border: 1px solid transparent; border-radius: var(--ia-radius-l); "
             "background: linear-gradient(var(--ia-rail), var(--ia-rail)) padding-box, var(--ia-glass-rim) border-box; "
             "box-shadow: var(--ia-glass-shadow); backdrop-filter: var(--ia-glass-blur); }",
             ".ia-savebar { border: 1px solid transparent; border-radius: 24px; "
             "background: linear-gradient(var(--ia-glass), var(--ia-glass)) padding-box, var(--ia-glass-rim) border-box; "
             "box-shadow: var(--ia-glass-shadow); backdrop-filter: var(--ia-glass-blur); }"]
    return (f"\n/* the looks of aid/review/looks.py: their tokens, the page library's theme on them, the page's ground and wallpaper */"
            f"{tokens}{mapping}{page}"
            f"/* today's rules with their colours as variables, then the lanes' rules, then the looks' own */\n"
            f"{repaint(today)}{lane}{_nested(('grootboek',), flat)}{_nested(_GLASS, glass)}{_nested(('grootboek',), _navy_bar())}")


LOOK_CSS = build_look_css(_todays_rules(), _lanes())
