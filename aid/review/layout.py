"""The layout of the review page (round 3 of the redesign, design of 22 December 2026, section 5): one skeleton on every tab, a bar of
84 px at the left, the list of the tab beside it and the work at the right, and the parts of which every tab is made: a head, a
state, a row of facts, a notice, the line of a step, a row of a list, a button and a link. It does not import the page library, so
that it is tested on its own (aid/tests/test_layout.py).

The functions draw HTML from HTML: what is given as a text is already safe, made by both() (a text of aid/review/i18n.py in both
languages) or by html.escape() (a name, a number, an address). An action or a value that ends in an attribute is escaped here. A text
stands in the page in both languages at once, each in a span that names its language, and the style rules show the one of the page
(.ia-both of aid/review/look.py), so that the language switch asks the server for nothing.

LAYOUT_CSS holds the style rules of the skeleton and of the parts, on the style variables --ia-* only, so that each look of
aid/review/looks.py gives them its colours, corners and shadows. The bar is the page's own gr.Tabs: a tab's label is one text of the
page library with its count in it ("Beoordelen (3)"), from which LAYOUT_JS takes the name and the count, and which draws the count as
a badge on the tab's icon. A state is never told by a colour alone: each tone has its icon beside its words.
"""
import html
import itertools
import json
import time
from datetime import datetime
from typing import NamedTuple
from urllib.parse import quote

from aid.review.i18n import STRINGS
from aid.review.rows import _SHAPES, ICONS, ROW_TONES

BUTTON_KINDS = ("primary", "quiet", "danger")          # the one thing to do next; a button without an edge; one that takes something away


_STAMPS = itertools.count(time.time_ns())


def stamp() -> int:
    """The number of an answer (its data-at), by which a script of the page sees that the same answer was given once more. No two are the
    same: the number rises at every call, since a clock may give one time twice (on Windows before Python 3.13 it steps about every 16
    ms), and it starts at the clock, so that a page that stood open over a restart of the program sees a new one too."""
    return next(_STAMPS)


def both(key: str, **values) -> str:
    """The text of aid/review/i18n.py under `key` in both languages, each in a span that names its language, escaped. A value of the
    text that differs per language is a dictionary with one for each. A key that is no text raises KeyError."""
    out = []
    for language, strings in STRINGS.items():
        filled = {name: value[language] if isinstance(value, dict) else value for name, value in values.items()}
        text = strings[key].format(**filled) if filled else strings[key]
        out.append(f'<span lang="{language}">{html.escape(text)}</span>')
    return "".join(out)


def time_of(moment: datetime | None, now: datetime, *, day: bool = False) -> str:
    """A time of the assistant as short as it can be told: the hour alone when it was today, unless `day` asks for the day too, else the
    day with the hour, and the year only when it is another one than that of `now`; "?" for a time that is not known."""
    if moment is None:
        return "?"
    if moment.date() == now.date() and not day:
        return f"{moment:%H:%M}"
    return f"{moment:%d-%m %H:%M}" if moment.year == now.year else f"{moment:%d-%m-%Y %H:%M}"


def _toned(tone: str) -> str:
    if tone not in ROW_TONES:
        raise ValueError(f"unknown tone of a state: {tone!r}")
    return ICONS[tone]


def state_line(tone: str, text: str) -> str:
    """The line under a title that says how things stand: the icon of its tone and a sentence."""
    return f'<p class="ia-state tone-{tone}">{_toned(tone)}<span>{text}</span></p>'


def word(tone: str, text: str) -> str:
    """The word of a state with the icon of its tone; "quiet" is a word without either, for what is as it should be."""
    if tone == "quiet":
        return f'<span class="ia-word">{text}</span>'
    return f'<span class="ia-word tone-{tone}">{_toned(tone)}<span>{text}</span></span>'


def _action(act: str, go: str) -> str:
    """What a press does, as data of the button: an action of the part itself (act) or a place of the page to open (go)."""
    if bool(act) == bool(go):
        raise ValueError("a button has an action or a place to go, one of the two")
    return f'data-act="{html.escape(act)}"' if act else f'data-ia-go="{html.escape(go)}"'


def button(text: str, *, act: str = "", go: str = "", kind: str = "", disabled: bool = False) -> str:
    """A button of the page's own HTML. Its kind is one of BUTTON_KINDS, or none for a button with an edge."""
    if kind and kind not in BUTTON_KINDS:
        raise ValueError(f"unknown kind of a button: {kind!r}")
    return (f'<button type="button" class="ia-btn{f" is-{kind}" if kind else ""}" {_action(act, go)}{" disabled" if disabled else ""}>'
            f'{text}</button>')


def link(text: str, *, act: str = "", go: str = "") -> str:
    """A press that opens something: words in the colour of a link with a chevron after them."""
    return f'<button type="button" class="ia-go" {_action(act, go)}><span>{text}</span>{ICONS["chevron"]}</button>'


def back(text: str, *, act: str = "", go: str = "") -> str:
    """The way back from a page of its own, above its title."""
    return f'<button type="button" class="ia-back" {_action(act, go)}>{ICONS["back"]}<span>{text}</span></button>'


def head(title: str, state: str = "", actions: str = "") -> str:
    """The head of the work, the same on every tab: the title, the line of the state under it, and the actions at the right."""
    acts = f'<div class="ia-acts">{actions}</div>' if actions else ""
    return f'<header class="ia-head"><div class="ia-head-text"><h2>{title}</h2>{state}</div>{acts}</header>'


def fact(icon: str, name: str, detail: str, how: str, action: str = "") -> str:
    """One row of facts: an icon (a tone, which colours it, or the name of a shape of ICONS), what it is with a line under it, how it
    stands, and the one thing to do."""
    tone = f" tone-{icon}" if icon in ROW_TONES else ""
    under = f"<span>{detail}</span>" if detail else ""
    return (f'<div class="ia-fact{tone}">{ICONS[icon]}<div class="ia-fact-what"><b>{name}</b>{under}</div>'
            f'<div class="ia-fact-how">{how}</div><div class="ia-fact-do">{action}</div></div>')


def facts(rows: list[str]) -> str:
    """Rows of facts under each other, with a hairline between them."""
    return f'<div class="ia-facts">{"".join(rows)}</div>'


def notice(tone: str, title: str, text: str = "", action: str = "", *, large: bool = False) -> str:
    """A notice on the ground of its tone: its icon, words in bold, a sentence and at most one link. The large one is the verdict on
    top of a page."""
    return (f'<div class="ia-notice{" is-large" if large else ""} tone-{tone}">{_toned(tone)}<p><b>{title}</b>{f" {text}" if text else ""}</p>'
            f'{action}</div>')


def step_line(step: str, number: int, name: str, done: str = "", actions: str = "") -> str:
    """The line of a step: its number, or a check once it is done; its name, or its result once it is done; and then the ways back.
    All of it is in the page at once, and data-state on the step around it (on, ok, later) tells the style rules what to show. A screen
    reader hears the number before the name."""
    return (f'<div class="ia-stair-line" data-step="{html.escape(step)}"><i class="ia-stair-no" aria-hidden="true"><b>{int(number)}</b>{ICONS["check"]}</i>'
            f'<span class="ia-stair-name"><span class="ia-sr">{int(number)}. </span><span class="ia-stair-open">{name}</span><span class="ia-stair-done">{done or name}</span></span>'
            f'<span class="ia-stair-back">{actions}</span></div>')


def group(name: str, count: object = None) -> str:
    """The heading of a group in a list, with its count at the right."""
    return f'<h3 class="ia-group"><span>{name}</span>{"" if count is None else f"<span>{int(count)}</span>"}</h3>'


def item(first: tuple[str, str], second: tuple[str, str] | None = None, *, value: str, chosen: bool = False) -> str:
    """A row of a list, a button that sends its value: a first line of a left and a right part, a second line or none, and the mark of
    the chosen one, for a screen reader too."""
    lines = f'<span class="ia-item-a"><span>{first[0]}</span><span>{first[1]}</span></span>'
    if second is not None:
        lines += f'<span class="ia-item-b"><span>{second[0]}</span><span>{second[1]}</span></span>'
    return (f'<button type="button" class="ia-item{"" if second is not None else " is-one"}" data-value="{html.escape(value)}"'
            f'{" aria-current=" + chr(34) + "true" + chr(34) if chosen else ""}>{lines}</button>')


# --- the bar ---

# The icon of each of the page's six tabs, as the shapes of a 24 px drawing (Lucide, ISC licence): a clipboard with a check, a
# keyboard, a chart of columns, a price tag, a file with an arrow, and sliders. A mask takes them in the colour of the tab's words.
BAR_SHAPES = {
    "beoordelen": ('<rect width="8" height="4" x="8" y="2" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 '
                   '2-2h2"/><path d="m9 14 2 2 4-4"/>'),
    "invoeren": '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="M6 8h.01M10 8h.01M14 8h.01M18 8h.01M8 12h.01M12 12h.01M16 12h.01M7 16h10"/>',
    "overzicht": '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
    "prijslijst": ('<path d="M12.6 2.6A2 2 0 0 0 11.2 2H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.7 8.7a2.4 2.4 0 0 0 3.4 0l6.6-6.6a2.4 2.4 0 0 0 '
                   '0-3.4z"/><circle cx="7.5" cy="7.5" r=".6" fill="black"/>'),
    "bestanden": ('<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M12 18v-6"/>'
                  '<path d="m9 15 3-3 3 3"/>'),
    "instellingen": '<path d="M21 4h-7M10 4H3M21 12h-9M8 12H3M21 20h-5M12 20H3M14 2v4M8 10v4M16 18v4"/>',
}
TAB_WORDS = {"beoordelen": "review_tab", "invoeren": "hand_tab", "overzicht": "overview_tab", "prijslijst": "pricelist_tab", "bestanden": "files_tab",
             "instellingen": "settings_tab"}                 # the text of each tab's name in aid/review/i18n.py


class Told(NamedTuple):
    """Where the page tells a problem of the assistant: its state at the foot of the bar, a key of BAR_TONES, whose tone it has everywhere;
    and the section of the settings that helps with it, "assistent" for one that is helped outside the page, as its sentence says."""
    state: str
    place: str


# Every problem of aid/review/status.py (PROBLEMS) in the one table from which each place of the page takes how it tells it: the foot of the
# bar and the list of the settings (BAR_STATES), the notice of the start page, and the verdict and the rows of "Stand van de assistent".
# So no place says that all is well, or names another place that helps, while a second one tells a problem.
PROBLEMS = {"stopped": Told("stopped", "assistent"), "given_up": Told("stopped", "assistent"), "no_pass_ever": Told("stopped", "assistent"),
            "no_pass": Told("stopped", "assistent"), "disk_low": Told("disk", "assistent"), "store": Told("sign_in", "koppelingen"),
            "lapsed": Told("sign_in", "koppelingen"), "mailbox_error": Told("mailbox", "koppelingen"), "orders_error": Told("orders", "koppelingen"),
            "settings_unreadable": Told("settings", "assistent"), "copilot_down": Told("reading", "lezen"),
            "copilot_refused": Told("refused", "lezen"), "service_wait": Told("reading", "lezen"), "damaged": Told("damaged", "assistent")}
BAR_STATES = {kind: told.state for kind, told in PROBLEMS.items()}
BAR_TONES = {"running": "done", "stopped": "problem", "sign_in": "problem", "reading": "problem", "refused": "attention", "disk": "problem",
             "mailbox": "problem", "orders": "problem", "settings": "problem", "damaged": "attention", "unknown": "info"}


def problem_tone(kind: str) -> str:
    """The tone of a problem of the assistant, the same in every place that tells it."""
    return BAR_TONES[PROBLEMS[kind].state]


def trouble(kind: str, since: str, cause: str, folder: str | None = "", *, whole: bool = False) -> str:
    """Since when and why the assistant cannot read the mailbox (kind mailbox_error) or the folder of the purchase orders (orders_error),
    in a sentence, by the cause that aid/review/attention.py tells; `whole` adds what that means and who to tell."""
    why = {language: strings[f"assistant_cause:{cause}"] for language, strings in STRINGS.items()}
    return both(f"assistant_verdict:{kind}_text" if whole else f"assistant_detail:{kind}", since=since, folder=folder or "", cause=why)


def bar_foot_html(state: str, test_mode: bool) -> str:
    """The foot of the bar: the state of the assistant, a key of BAR_TONES, whose press opens "Stand van de assistent"; and
    "Proefstand" while the test mode is on, whose press opens its switch. A state that is none of them raises KeyError."""
    tone = BAR_TONES[state]
    signs = (f'<button type="button" class="ia-sig tone-{tone}" data-ia-go="assistent">{ICONS[tone]}'
             f'<span class="ia-sr">{both("settings_section:assistant")}: </span>{both(f"bar_state:{state}")}</button>')
    if test_mode:
        signs += (f'<button type="button" class="ia-sig tone-attention" data-ia-go="proefstand">{ICONS["attention"]}{both("bar_test")}</button>')
    return f'<div class="ia-both ia-bar-foot">{signs}</div>'


def _mask(shape: str) -> str:
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="1.7" stroke-linecap="round" '
           f'stroke-linejoin="round">{shape}</svg>')
    return f'url("data:image/svg+xml,{quote(svg, safe="")}")'


_TAB = '.page-tabs > .tab-wrapper > .tab-container > [role="tab"]'
_ICON_RULES = "\n".join(f'.page-tabs > .tab-wrapper [data-tab-id="{tab_id}"] {{ --ia-bar-icon: {_mask(shape)}; }}'
                        for tab_id, shape in BAR_SHAPES.items())
# The icons that a style rule draws where the HTML holds none: before an answer, which the page library writes, at a fold and in a field that
# finds rows. They are those of aid/review/rows.py, so that a tone has the same sign in an answer as in a line or a notice.
SIGNS = ("done", "attention", "problem", "info", "chevron", "search")
_SIGN_RULE = "\n:root { " + " ".join(f"--ia-sign-{name}: {_mask(_SHAPES[name])};" for name in SIGNS) + " }"
# The folds of a case and of the overview, by the class of their <details>: the words that open and close more text.
FOLDS = ("case-found", "ia-more-notes", "ia-done-all", "ia-model-free", "ia-point-earlier", "ia-reply-question", "ia-reply-more", "ia-ov-fold")


def _folds(tail: str, state: str = "") -> str:
    return ", ".join(f".{name}{state} > summary{tail}" for name in FOLDS)


# The skeleton. The column around the page is a grid: the bar at the left over the full height of the window (its ground is drawn by
# the column's own ::before), and the open tab beside it. The page library's head (#page-head) and its gr.Tabs give their children to
# that grid (display: contents), so that the mark, the tabs, the foot and the language switch stand under each other in the bar and
# no component moves. In a glass look the bar, the list and the work are panes with --ia-float between them; in the others that is 0.
# The page library writes overflow: auto on the block of the mark and on that of the language switch themselves, which no rule here
# outweighs: what stands on their edge is clipped to it, so that the first has no corners and the second keeps 4 px round it for the
# ring of the focus. It also lets a column in a row wrap, so that a work higher than the window would go on beside itself: it may not.
# A rule inside @media names no root, as the page library keeps only its own prefixed copy there, and splits a selector list at every
# comma, so no comma stands inside brackets there.
SKELETON_CSS = _ICON_RULES + _SIGN_RULE + """
.gradio-container > .main.app { max-width: none; padding: 0; }
.column:has(> #page-head) { --ia-bar-w: 84px; --ia-out: var(--ia-float, 0px); --ia-list-w: 252px; --ia-panel-w: 376px; --ia-day-w: 1120px; }
.column:has(> #page-head) { --ia-list-hover: color-mix(in srgb, var(--ia-list-active) 55%, transparent); }
.column:has(> #page-head) { display: grid; grid-template-columns: calc(var(--ia-bar-w) + var(--ia-out)) minmax(0, 1fr); grid-template-rows: auto minmax(0, 1fr) auto auto auto; gap: 0; height: 100vh; }
.column:has(> #page-head)::before { content: ""; grid-column: 1; grid-row: 1 / -1; margin: var(--ia-out) 0 var(--ia-out) var(--ia-out); background: var(--ia-bar); box-shadow: var(--ia-bar-shadow); border-radius: var(--ia-pane-r, 0px); backdrop-filter: var(--ia-glass-blur, none); }
#page-head, .page-tabs { display: contents; }
#page-head > *, .page-tabs > .tab-wrapper { grid-column: 1; z-index: 1; }
.ia-hidden-carrier:not(#ia-a):not(#ia-b):not(#ia-c), .form:has(> .ia-hidden-carrier):not(:has(> .block:not(.ia-hidden-carrier))) { display: none; }
#page-head > .page-title { grid-row: 1; width: 38px; min-width: 0; height: 38px; margin: calc(12px + var(--ia-out)) 0 12px calc(var(--ia-out) + (var(--ia-bar-w) - 38px) / 2); padding: 0; background: none; border: 0; border-radius: 0; }
#page-head .prose h1 { position: relative; box-sizing: border-box; width: 38px; height: 38px; margin: 0; border: 1.5px solid currentColor; border-radius: var(--ia-radius-m); font-size: 0; line-height: 0; color: var(--ia-bar-brand); }
#page-head .prose h1::before { content: "IA" / ""; position: absolute; inset: 0; display: grid; place-items: center; font-size: 15px; line-height: 20px; letter-spacing: .02em; }
.page-tabs > .tab-wrapper { grid-row: 2; align-items: flex-start; height: auto; width: var(--ia-bar-w); min-height: 0; margin: 0 0 0 var(--ia-out); padding: 0; overflow-x: clip; overflow-y: auto; scrollbar-width: none; }
.page-tabs > .tab-wrapper > .tab-container { flex-direction: column; flex-wrap: nowrap; align-items: stretch; width: 100%; height: auto; gap: 0; overflow: visible; background: none; }
.page-tabs > .tab-wrapper > .tab-container::after, .page-tabs > .tab-wrapper > .overflow-menu, .page-tabs > .tab-wrapper > .tab-container.visually-hidden { display: none; }
__TAB__ { position: relative; display: flex; flex-direction: column; justify-content: center; align-items: stretch; gap: 5px; width: calc(100% - 2 * var(--ia-tab-in, 0px)); height: auto; min-height: 64px; margin: 0 var(--ia-tab-in, 0px); padding: 9px 4px 8px; font-size: 12px; line-height: 14px; font-weight: 400; text-align: center; white-space: normal; overflow-wrap: break-word; color: var(--ia-bar-muted); background: none; border: 0; border-radius: var(--ia-tab-r, 0px); }
__TAB__::before { content: ""; flex: none; align-self: center; width: 22px; height: 22px; background: currentColor; mask: var(--ia-bar-icon) 50% 50% / contain no-repeat; }
__TAB__::after { content: attr(data-ia-count) / ""; position: absolute; top: 5px; left: calc(50% + 7px); right: auto; bottom: auto; box-sizing: border-box; width: auto; min-width: 18px; height: auto; min-height: 18px; padding: 0 5px; border-radius: 9px; font-size: 12px; line-height: 18px; font-weight: 600; font-variant-numeric: tabular-nums; color: var(--ia-bar-badge-ink); background: var(--ia-bar-badge); animation: none; transform: translateX(min(0px, calc(var(--ia-bar-w) / 2 - var(--ia-tab-in, 0px) - 9px - 100%))); }
__TAB__:not([data-ia-count])::after { display: none; }
__TAB__:hover:not([aria-selected="true"]) { color: var(--ia-bar-ink); background: none; }
__TAB__[aria-selected="true"] { font-weight: 600; color: var(--ia-bar-ink); background: linear-gradient(var(--ia-bar-mark), var(--ia-bar-mark)) 0 50% / 3px calc(100% - 16px) no-repeat, var(--ia-bar-active); }
__TAB__:focus-visible { outline: 2px solid var(--ia-bar-ring); outline-offset: -3px; }
#bar-foot { grid-row: 3; width: var(--ia-bar-w); min-width: 0; margin-left: var(--ia-out); padding: 8px 0 0; }
.ia-bar-foot { display: flex; flex-direction: column; gap: 2px; }
.ia-sig { display: flex; flex-direction: column; align-items: stretch; gap: 4px; width: 100%; padding: 7px 4px; font-family: inherit; font-size: 12px; line-height: 14px; font-weight: 600; text-align: center; overflow-wrap: break-word; color: var(--ia-bar-muted); background: none; border: 0; cursor: pointer; }
.ia-sig .ia-icon { align-self: center; width: 18px; height: 18px; }
.ia-sig.tone-done { color: var(--ia-bar-done); }
.ia-sig.tone-attention { color: var(--ia-bar-attention); }
.ia-sig.tone-problem { color: var(--ia-bar-problem); }
.ia-sig:hover { text-decoration: underline; text-underline-offset: 2px; }
.ia-sig:focus-visible { outline: 2px solid var(--ia-bar-ring); outline-offset: -3px; }
#page-head > #help-chip { grid-row: 4; position: relative; z-index: calc(var(--layer-5) + 1); width: var(--ia-bar-w); min-width: 0; margin-left: var(--ia-out); padding: 0; overflow: visible; }
#page-head > .form { grid-row: 5; box-sizing: border-box; width: 100%; margin: 8px 0 calc(10px + var(--ia-out)); padding: 0 12px 0 calc(12px + var(--ia-out)); }
.block.language-switch { flex: 0 0 calc(100% + 8px); min-width: 0; margin: -4px; padding: 4px; border: 0; background: none; }
.block.language-switch .wrap:not(.hide) { display: flex; flex-wrap: nowrap; gap: 0; padding: 0; background: none; border: 1px solid var(--ia-bar-edge); border-radius: var(--ia-radius-s); }
.block.language-switch label { position: relative; flex: 1 1 0; justify-content: center; gap: 0; min-width: 0; min-height: 26px; padding: 4px 0; color: var(--ia-bar-muted); background: none; border: 0; border-radius: 0; box-shadow: none; }
.block.language-switch label:nth-of-type(1) { border-radius: calc(var(--ia-radius-s) - 1px) 0 0 calc(var(--ia-radius-s) - 1px); }
.block.language-switch label:nth-of-type(2) { border-radius: 0 calc(var(--ia-radius-s) - 1px) calc(var(--ia-radius-s) - 1px) 0; }
.block.language-switch label > span { display: flex; margin: 0; font-size: 0; line-height: 18px; }
.block.language-switch label > span::after { content: "NL" / ""; font-size: 12px; line-height: 18px; font-weight: 600; }
.block.language-switch label:nth-of-type(2) > span::after { content: "EN" / ""; }
.block.language-switch label:hover { color: var(--ia-bar-ink); background: none; }
.block.language-switch label.selected { color: var(--ia-bar-badge-ink); background: var(--ia-bar-badge); box-shadow: inset 0 0 0 1px var(--ia-bar-ring); }
.block.language-switch input[type="radio"] { position: absolute; width: 0; height: 0; margin: 0; padding: 0; opacity: 0; pointer-events: none; }
.block.language-switch label:has(input:focus-visible) { outline: 2px solid var(--ia-bar-ring); outline-offset: 2px; z-index: 1; }

/* a tab: a list and the work beside it (ia-view), or its content in the one pane; the settings' own gr.Tabs is such a view */
.page-tabs > .tabitem { grid-column: 2; grid-row: 1 / -1; box-sizing: border-box; min-width: 0; min-height: 0; height: 100vh; padding: 12px 24px; overflow: auto; scrollbar-width: thin; }
.page-tabs > .tabitem:has(> .column > .ia-view), .page-tabs > .tabitem:has(> .column > #settings-sections) { padding: 0; }
.page-tabs > .tabitem > .column:has(> .ia-view), .page-tabs > .tabitem > .column:has(> #settings-sections) { gap: 0; }
.ia-view, #settings-sections { display: grid; grid-template-columns: var(--ia-list-w) minmax(0, 1fr); gap: var(--ia-out); box-sizing: border-box; width: 100%; height: 100%; min-height: 0; padding: var(--ia-out); align-items: stretch; }
.ia-view.ia-single { grid-template-columns: minmax(0, 1fr); }
.ia-list, #settings-sections > .tab-wrapper { position: static; box-sizing: border-box; align-items: flex-start; width: 100%; height: auto; min-width: 0; min-height: 0; max-height: none; margin: 0; padding: 0; overflow-x: clip; overflow-y: auto; scrollbar-width: thin; background: var(--ia-list); border: 0; border-radius: var(--ia-pane-r, 0px); box-shadow: var(--ia-list-shadow); backdrop-filter: var(--ia-glass-blur, none); }
.ia-list { display: flex; flex-direction: column; flex-wrap: nowrap; align-items: stretch; gap: 0; }
.ia-work, #settings-sections > .tabitem { box-sizing: border-box; min-width: 0; min-height: 0; overflow: auto; padding: 18px 40px 26px; background: var(--ia-surface); border: 0; border-radius: var(--ia-pane-r, 0px); box-shadow: none; scrollbar-width: thin; }
.ia-work { flex-wrap: nowrap; }
.ia-work > .block { flex-shrink: 0; }
#settings-sections { --ia-rail-ink: var(--ia-ink); --ia-rail-muted: var(--ia-muted); --ia-rail-active: var(--ia-list-active); --ia-rail-mark: var(--ia-list-mark); --ia-rail-done: var(--ia-done); --ia-rail-attention: var(--ia-attention); --ia-rail-problem: var(--ia-problem); }
.ia-fit { width: 100%; max-width: 960px; }
@media (min-width: 1700px) {
  .column:has(> #page-head) { --ia-list-w: 300px; --ia-panel-w: clamp(376px, calc(100vw - 1344px), 560px); }
}
@media (max-width: 1319.98px) {
  .column:has(> #page-head) { --ia-list-w: 236px; --ia-panel-w: 360px; }
  .ia-work { padding: 18px 32px 22px; }
  #settings-sections > .tabitem { padding: 18px 32px 22px; }
}
@media (max-height: 679.98px) {
  .column:has(> #page-head) { --ia-bar-w: 76px; --ia-out: calc(var(--ia-float, 0px) / 3); }
  #page-head > .page-title { width: 28px; height: 28px; margin: calc(6px + var(--ia-out)) 0 4px calc(var(--ia-out) + 24px); }
  #page-head .prose h1 { width: 28px; height: 28px; }
  #page-head .prose h1::before { font-size: 12px; }
  __TAB__ { width: calc(100% - var(--ia-tab-in, 0px)); min-height: 40px; margin: 0 calc(var(--ia-tab-in, 0px) / 2); padding: 3px 1px; gap: 2px; line-height: 12px; }
  __TAB__:focus-visible { outline-offset: -2px; }
  __TAB__::before { width: 18px; height: 18px; }
  __TAB__::after { top: 1px; min-height: 16px; line-height: 16px; }
  #bar-foot { padding: 2px 0 0; }
  .ia-bar-foot { gap: 0; }
  .ia-sig { gap: 1px; padding: 2px; line-height: 12px; }
  .ia-sig .ia-icon { width: 14px; height: 14px; }
  #page-head > .form { margin: 2px 0 calc(4px + var(--ia-out)); padding: 0 8px 0 calc(8px + var(--ia-out)); }
  .block.language-switch label { min-height: 24px; padding: 2px 0; }
}
@media (max-height: 439.98px) and (min-width: 560px) {
  #page-head > .page-title { height: 0; margin: calc(2px + var(--ia-out)) 0 0; }
  __TAB__ { min-height: 36px; padding: 2px 1px; }
}
@media (max-width: 1099.98px) {
  .page-tabs > .tabitem { padding: 8px 16px; }
  .ia-view { grid-template-columns: minmax(0, 1fr); height: auto; }
  #settings-sections { grid-template-columns: minmax(0, 1fr); height: auto; min-height: 100%; grid-template-rows: auto 1fr; }      /* a short section fills the window */
  .ia-view.ia-single { min-height: 100%; }
  .ia-list { max-height: 40vh; }
  #settings-sections > .tab-wrapper { overflow-x: auto; }
  .ia-work { padding: 12px 20px 18px; overflow: visible; }
  #settings-sections > .tabitem { padding: 12px 20px 18px; overflow: visible; }
}
@media (max-width: 559.98px) {
  .column:has(> #page-head) { grid-template-columns: auto minmax(0, 1fr) auto auto auto; grid-template-rows: 48px minmax(0, 1fr); }
  .column:has(> #page-head)::before { grid-column: 1 / -1; grid-row: 1; margin: 0; border-radius: 0; }
  #page-head > .page-title { grid-column: 1; align-self: center; margin: 0 6px; }
  .page-tabs > .tab-wrapper { grid-row: 1; width: auto; margin: 0; }
  .page-tabs > .tab-wrapper { grid-column: 2; overflow: auto; }
  .page-tabs > .tab-wrapper > .tab-container { flex-direction: row; }
  __TAB__ { flex: 0 1 44px; width: 44px; min-width: 0; min-height: 48px; margin: 0; padding: 0; gap: 0; font-size: 0; line-height: 0; }
  __TAB__::after { left: auto; right: 2px; padding: 0 3px; transform: none; }
  #bar-foot { grid-column: 3; grid-row: 1; align-self: center; margin: 0; width: auto; padding: 0; }
  .ia-bar-foot { flex-direction: row; }
  .ia-sig { width: 30px; margin: 0; padding: 6px 2px; font-size: 0; line-height: 0; gap: 0; }
  .ia-sig .ia-icon { width: 18px; height: 18px; }
  #page-head > #help-chip { grid-column: 4; grid-row: 1; align-self: center; width: 30px; margin: 0; }
  #page-head > .form { grid-column: 5; grid-row: 1; align-self: center; width: 76px; margin: 0; padding: 0 6px; }
  .page-tabs > .tabitem { grid-column: 1 / -1; grid-row: 2; height: 100%; }
}
@media (max-width: 409.98px) {
  #page-head > .page-title { width: 0; margin: 0; }
}
@media print {
  .column:has(> #page-head) { display: block; height: auto; }
  .column:has(> #page-head)::before { display: none; }
  #page-head > * { display: none; }
  .page-tabs > .tab-wrapper { display: none; }
  .page-tabs > .tabitem { height: auto; padding: 0; overflow: visible; }
  .page-tabs > .tabitem div:not(#ia-a):not(#ia-b):not(#ia-c) { height: auto; min-height: auto; max-height: none; overflow: visible; }
}
@media (forced-colors: active) {
  .column:has(> #page-head)::before { border-right: 1px solid CanvasText; background: Canvas; box-shadow: none; backdrop-filter: none; }
  .ia-list, #settings-sections > .tab-wrapper { border-right: 1px solid CanvasText; background: Canvas; backdrop-filter: none; }
  __TAB__ { forced-color-adjust: none; color: CanvasText; background: Canvas; }
  __TAB__:hover:not([aria-selected="true"]) { color: CanvasText; background: Canvas; }
  __TAB__[aria-selected="true"] { color: HighlightText; background: Highlight; }
  __TAB__::after { color: CanvasText; background: Canvas; box-shadow: 0 0 0 1px CanvasText; }
  __TAB__:focus-visible { outline-color: Highlight; outline-offset: -4px; }
  .ia-sig:focus-visible { outline-color: Highlight; outline-offset: -4px; }
  __TAB__[aria-selected="true"]:focus-visible { outline-color: HighlightText; }
  .block.language-switch label.selected { forced-color-adjust: none; color: HighlightText; background: Highlight; }
}
""".replace("__TAB__", _TAB)

# The parts, in the order of a page: the head, the states, the buttons and links, the rows of facts, the notices, the steps, the
# list at the left, the fields of the page library, a table, and the bar at the foot. Sizes of type 12, 13, 14, 15, 18 and 22 px,
# weights 400 and 600; a colour only where something is wrong or done; one filled button in a view.
PARTS_CSS = """
.ia-list .html-container, .ia-work .html-container, #settings-sections > .tabitem .html-container, #bar-foot > .html-container { padding: 0; }
.ia-sr { position: absolute; width: 1px; height: 1px; font-size: 0; line-height: 0; color: transparent; }

.ia-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 24px; margin: 0 0 20px; }
.ia-head-text { min-width: 0; }
.ia-head h2 { margin: 0; padding: 0; border: 0; font-size: 22px; line-height: 28px; font-weight: 600; letter-spacing: -.01em; color: var(--ia-ink); overflow-wrap: break-word; }
.ia-acts { display: flex; flex: none; flex-wrap: nowrap; align-items: center; gap: 10px; width: auto; }
.ia-sub { display: flex; align-items: center; gap: 4px; margin: 26px 0 6px; padding: 0; border: 0; font-size: 15px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
.ia-sub:first-child { margin-top: 0; }
.ia-sub small { margin-left: 4px; font-size: 13px; font-weight: 400; color: var(--ia-muted); }
.ia-text { margin: 0; max-width: 64ch; font-size: 14px; line-height: 20px; color: var(--ia-muted); }

.ia-state { display: flex; align-items: flex-start; gap: 7px; margin: 4px 0 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
.ia-state .ia-icon { flex: none; margin-top: 2px; }
.ia-word { display: inline-flex; align-items: center; gap: 6px; vertical-align: top; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.ia-word .ia-icon { flex: none; }
.ia-word[class*="tone-"] { font-weight: 600; }
.ia-state.tone-done, .ia-word.tone-done { color: var(--ia-done); }
.ia-state.tone-attention, .ia-word.tone-attention { color: var(--ia-attention); }
.ia-state.tone-problem, .ia-word.tone-problem { color: var(--ia-problem); }
.ia-word.tone-waiting, .ia-word.tone-info { color: var(--ia-muted); }

.ia-btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; box-sizing: border-box; min-height: 36px; padding: 7px 16px; font-family: inherit; font-size: 14px; line-height: 20px; font-weight: 600; white-space: nowrap; color: var(--ia-ink); background: var(--ia-surface); border: 1px solid var(--ia-control); border-radius: var(--ia-radius-m); cursor: pointer; }
.ia-btn:hover { background: var(--ia-soft); }
.ia-btn.is-primary { color: var(--ia-on-accent); background: var(--ia-accent); border-color: var(--ia-accent); }
.ia-btn.is-primary:hover { background: var(--ia-accent-hover); }
.ia-btn.is-quiet, .ia-btn.is-danger { padding: 7px 8px; background: none; border-color: transparent; }
.ia-btn.is-quiet { color: var(--ia-ring); }
.ia-btn.is-danger { color: var(--ia-problem); }
.ia-btn.is-quiet:hover, .ia-btn.is-danger:hover { background: none; text-decoration: underline; }
.ia-btn:disabled, .ia-btn.is-primary:disabled { color: var(--ia-muted); background: var(--ia-surface-2); border-color: var(--ia-rule); cursor: default; text-decoration: none; }
.ia-go, .ia-back { display: inline-flex; align-items: center; gap: 4px; padding: 5px 0; font-family: inherit; font-size: 14px; line-height: 20px; font-weight: 600; white-space: nowrap; color: var(--ia-ring); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
.ia-back { margin: -2px 0 6px; padding: 2px 0; }
.ia-go:hover, .ia-back:hover { text-decoration: underline; }
.ia-btn:focus-visible, .ia-go:focus-visible, .ia-back:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
/* a fold has the chevron of a link before its words, which turns down while it is open */
__FOLD__ { list-style: none; }
__FOLD_MARK__ { display: none; }
__FOLD_SIGN__ { content: ""; display: inline-block; width: 16px; height: 16px; margin-right: 4px; vertical-align: -3px; background: currentColor; mask: var(--ia-sign-chevron) 50% 50% / contain no-repeat; }
__FOLD_OPEN__ { rotate: 90deg; }
__FOLD_HOVER__ { text-decoration: underline; }
/* a button of the page library (gr.Button) takes the form of ia-btn: is-quiet and is-danger as its class for the two without an edge */
.ia-work button.primary, .ia-work button.secondary, .ia-work button.stop, #settings-sections > .tabitem button.primary, #settings-sections > .tabitem button.secondary, #settings-sections > .tabitem button.stop { flex: 0 0 auto; align-self: flex-start; width: auto; min-width: 0; min-height: 36px; padding: 7px 16px; font-size: 14px; line-height: 20px; font-weight: 600; letter-spacing: 0; white-space: nowrap; box-shadow: none; }
.ia-work button.is-quiet, .ia-work button.is-danger, #settings-sections > .tabitem button.is-quiet, #settings-sections > .tabitem button.is-danger { padding: 7px 8px; background: none; border-color: transparent; }
.ia-work button.is-quiet, #settings-sections > .tabitem button.is-quiet { color: var(--ia-ring); }
.ia-work button.is-danger, #settings-sections > .tabitem button.is-danger { color: var(--ia-problem); }
.ia-work button.is-quiet:hover, .ia-work button.is-danger:hover, #settings-sections > .tabitem button.is-quiet:hover, #settings-sections > .tabitem button.is-danger:hover { text-decoration: underline; }
.ia-btn.is-quiet:disabled, .ia-btn.is-danger:disabled, .ia-work button.is-quiet:disabled, .ia-work button.is-danger:disabled, #settings-sections > .tabitem button.is-quiet:disabled, #settings-sections > .tabitem button.is-danger:disabled { opacity: 1; color: var(--ia-muted); background: none; border-color: transparent; text-decoration: none; cursor: default; }
.ia-acts > button.primary, .ia-acts > button.secondary, .ia-acts > button.stop, .ia-end > button.primary, .ia-end > button.secondary, .ia-end > button.stop { align-self: center; }
/* the words of a press without an edge at the end of a head end where the lines under it end */
.ia-head .ia-acts > .is-quiet:last-child, .ia-head .ia-acts > .is-danger:last-child { margin-right: -8px; }
.ia-end { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; width: auto; margin-top: 4px; }

.ia-facts { border-top: 1px solid var(--ia-hair); }
.ia-fact { display: grid; grid-template-columns: 24px minmax(0, 1fr) 168px 148px; column-gap: 12px; align-items: center; box-sizing: border-box; min-height: 62px; padding: 9px 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); border-bottom: 1px solid var(--ia-hair); }
.ia-fact > .ia-icon { width: 18px; height: 18px; color: var(--ia-muted); }
.ia-fact.tone-done > .ia-icon { color: var(--ia-done); }
.ia-fact.tone-attention > .ia-icon { color: var(--ia-attention); }
.ia-fact.tone-problem > .ia-icon { color: var(--ia-problem); }
.ia-fact-what { min-width: 0; overflow-wrap: break-word; }
.ia-fact-what > b { display: block; font-weight: 600; }
.ia-fact-what > span { display: block; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-fact-how { min-width: 0; overflow-wrap: break-word; }
.ia-fact-how > .ia-word { max-width: 100%; }
.ia-fact-how > .ia-word > span { min-width: 0; }
.ia-fact-how > .ia-word:not([class*="tone-"]) { display: inline; }
.ia-fact-do { justify-self: end; }

.ia-notice { display: grid; grid-template-columns: 20px minmax(0, 1fr) auto; align-items: center; gap: 10px; box-sizing: border-box; min-height: 40px; padding: 8px 14px; font-size: 14px; line-height: 20px; color: var(--ia-ink); background: var(--ia-soft); border-radius: var(--ia-radius-m); }
.ia-notice + .ia-notice { margin-top: 6px; }
.ia-notice p { margin: 0; overflow-wrap: break-word; text-wrap: pretty; }
.ia-notice b { font-weight: 600; }
.ia-notice > .ia-icon { width: 18px; height: 18px; }
.ia-notice.is-large { grid-template-columns: 28px minmax(0, 1fr) auto; gap: 14px; margin-bottom: 24px; padding: 16px 18px; border-radius: var(--ia-radius-l); }
.ia-notice.is-large > .ia-icon { width: 26px; height: 26px; }
.ia-notice.is-large b { display: block; font-size: 16px; line-height: 22px; }
.ia-notice.tone-done { background: var(--ia-done-tint); }
.ia-notice.tone-attention { background: var(--ia-attention-tint); }
.ia-notice.tone-problem { background: var(--ia-problem-tint); }
.ia-notice.tone-done > .ia-icon, .ia-notice.tone-done b { color: var(--ia-done); }
.ia-notice.tone-attention > .ia-icon, .ia-notice.tone-attention b { color: var(--ia-attention); }
.ia-notice.tone-problem > .ia-icon, .ia-notice.tone-problem b { color: var(--ia-problem); }

/* the steps under each other: a step is open (data-state="on"), done ("ok") or still to come ("later"); only the open one shows its
   body, and one without a state shows nothing yet */
.ia-stair { display: flex; flex-direction: column; flex-wrap: nowrap; gap: 0; width: 100%; max-width: 740px; }
.ia-stair-step { display: block; width: 100%; padding: 0 0 16px; }
.ia-stair-step:not([data-state]), .ia-stair-step[data-state=""] { display: none; }
.ia-stair-line { display: flex; align-items: center; gap: 12px; min-height: 28px; font-size: 15px; line-height: 20px; color: var(--ia-ink); }
.ia-stair-no { display: grid; place-items: center; flex: none; box-sizing: border-box; width: 28px; height: 28px; font-size: 13px; line-height: 13px; font-style: normal; color: var(--ia-muted); border: 1px solid var(--ia-control); border-radius: 50%; }
.ia-stair-no b { font-weight: 600; }
.ia-stair-name { flex: 1 1 auto; min-width: 0; overflow-wrap: break-word; }
.ia-stair-back, .ia-stair-no .ia-icon, .ia-stair-done { display: none; }
.ia-stair-step[data-state="on"] .ia-stair-name { font-weight: 600; }
.ia-stair-step[data-state="on"] .ia-stair-no { color: var(--ia-on-accent); background: var(--ia-accent); border-color: var(--ia-accent); }
.ia-stair-step[data-state="ok"] .ia-stair-no { color: var(--ia-done); background: var(--ia-done-tint); border-color: transparent; }
.ia-stair-step[data-state="ok"] .ia-stair-no b, .ia-stair-step[data-state="ok"] .ia-stair-open { display: none; }
.ia-stair-step[data-state="ok"] .ia-stair-no .ia-icon, .ia-stair-step[data-state="ok"] .ia-stair-done { display: block; }
.ia-stair-step[data-state="ok"] .ia-stair-back { display: inline-flex; gap: 18px; }
.ia-stair-step[data-state="later"] .ia-stair-line { color: var(--ia-muted); }
.ia-stair-body { display: none; flex-direction: column; gap: 12px; padding: 8px 0 6px 40px; }
.ia-stair-step[data-state="on"] > .ia-stair-body { display: flex; }

/* the list at the left: its title, its groups and its rows */
.ia-list-head { display: flex; align-items: center; justify-content: space-between; min-height: 60px; box-sizing: border-box; padding: 14px 12px 6px 20px; }
.ia-list-head h2 { margin: 0; padding: 0; border: 0; font-size: 18px; line-height: 24px; font-weight: 600; color: var(--ia-ink); }
.ia-group { display: flex; justify-content: space-between; align-items: center; margin: 0; padding: 12px 20px 4px; font-size: 13px; line-height: 16px; font-weight: 600; color: var(--ia-muted); }
.ia-item { position: relative; display: block; box-sizing: border-box; width: calc(100% - 2 * var(--ia-tab-in, 0px)); margin: 0 var(--ia-tab-in, 0px); padding: 4px calc(20px - var(--ia-tab-in, 0px)); font-family: inherit; font-size: 14px; line-height: 20px; text-align: left; color: var(--ia-ink); background: none; border: 0; border-radius: var(--ia-tab-r, 0px); cursor: pointer; }
.ia-item-a, .ia-item-b { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; }
.ia-item-a > span:first-child, .ia-item-b > span:first-child { min-width: 0; overflow-wrap: break-word; }
.ia-item-a > span + span, .ia-item-b > span + span { flex: none; max-width: 70%; text-align: right; }
.ia-item-a > span:first-child { font-weight: 600; }
.ia-item-a > span:last-child { font-size: 13px; }
.ia-item-b { font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-item.is-one .ia-item-a > span:first-child { font-weight: 400; }
.ia-item:hover { background: var(--ia-list-hover); }
.ia-item[aria-current="true"] { background: linear-gradient(var(--ia-list-mark), var(--ia-list-mark)) 0 50% / 3px calc(100% - 2 * var(--ia-tab-in, 0px)) no-repeat, var(--ia-list-active); }
.ia-item[aria-current="true"] .ia-item-a > span:first-child { font-weight: 600; }
.ia-item:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: -2px; }
.ia-icon-btn { display: grid; place-items: center; flex: none; width: 32px; height: 32px; padding: 0; color: var(--ia-muted); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
.ia-icon-btn .ia-icon { width: 18px; height: 18px; }
.ia-icon-btn:hover { color: var(--ia-ink); background: var(--ia-list-hover); }
.ia-icon-btn:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: -2px; }

/* the fields of the page library: ia-fields on what holds them (a label above each field of 36 px, its help under it), ia-seg on a
   gr.Radio (a choice in one row; is-filled where the choice is a decision), ia-tick and ia-switch on a gr.Checkbox, ia-inline on a
   field inside a sentence, whose label is for a screen reader. The page library cuts what stands out of the block of a radio or a
   checkbox, so ia-seg and ia-tick have room round them for the ring of the focus and lie that much further out: nothing moves */
.ia-fields { gap: 14px; }
.ia-fields .form { gap: 14px 16px; }
.ia-fields .block > .container { display: flex; flex-direction: column; }
.ia-fields [data-testid="block-info"] { margin: 0 0 5px; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-ink); }
.ia-fields .info-text { order: 3; margin: 5px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-fields textarea, .ia-fields input:not([type="checkbox"]):not([type="radio"]) { box-sizing: border-box; min-height: 36px; padding: 7px 11px; font-size: 14px; line-height: 20px; }
.ia-fields .wrap-inner { min-height: 34px; padding: 0 4px 0 0; }
.ia-fields .wrap-inner input:not([type="checkbox"]):not([type="radio"]) { min-height: 34px; margin: 0; padding: 6px 11px; outline: none; }
.ia-seg { min-width: 0; width: auto; padding: 0; background: none; border: 0; box-shadow: none; }
.block.ia-seg { margin: -1px; padding: 1px; }
.ia-seg > [data-testid="block-info"], .ia-inline [data-testid="block-info"], .ia-inline .info-text { position: absolute; width: 1px; height: 1px; margin: 0; font-size: 0; line-height: 0; color: transparent; pointer-events: none; }
.ia-seg > .wrap:not(.hide) { display: inline-flex; flex-wrap: wrap; gap: 2px; box-sizing: border-box; width: max-content; max-width: 100%; padding: 2px; background: var(--ia-surface-2); border: 0; border-radius: var(--ia-radius-s); }
.ia-seg > .wrap > label { position: relative; justify-content: center; gap: 0; min-width: 0; min-height: 30px; margin: 0; padding: 4px 13px; font-size: 14px; line-height: 20px; font-weight: 400; color: var(--ia-ink); background: none; border: 0; border-radius: var(--ia-radius-s); box-shadow: none; }
.ia-seg > .wrap > label > span { margin: 0; }
.ia-seg > .wrap > label > input { position: absolute; width: 1px; height: 1px; margin: 0; opacity: 0; pointer-events: none; }
.ia-seg > .wrap > label:hover:not(.selected) { background: var(--ia-list-hover); }
.ia-seg > .wrap > label.selected { font-weight: 600; background: var(--ia-surface); box-shadow: inset 0 0 0 1px var(--ia-control); }
.ia-seg.is-filled > .wrap > label.selected { color: var(--ia-on-accent); background: var(--ia-accent); box-shadow: none; }
.ia-seg > .wrap > label:has(input:focus-visible) { outline: 2px solid var(--ia-ring); outline-offset: 1px; }
.ia-tick { min-width: 0; width: auto; padding: 0; background: none; border: 0; box-shadow: none; }
.block.ia-tick { margin: -4px; padding: 4px; }
.ia-tick > label.checkbox-container { display: flex; align-items: flex-start; gap: 10px; margin: -2px 0; padding: 2px 0; cursor: pointer; }
.ia-tick input[type="checkbox"] { flex: none; width: 18px; height: 18px; margin: 1px 0 0; }
.ia-tick .label-text { min-width: 0; margin: 0; overflow-wrap: break-word; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.ia-tick .info-text { margin: 1px 0 0 28px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-switch input[type="checkbox"] { appearance: none; position: relative; flex: none; width: 38px; height: 22px; margin: 0; background: var(--ia-control); border: 0; border-radius: 11px; box-shadow: none; cursor: pointer; }
.ia-switch input[type="checkbox"]::before { content: ""; position: absolute; top: 3px; left: 3px; width: 16px; height: 16px; background: var(--ia-surface); border-radius: 50%; }
.ia-switch input[type="checkbox"]:checked { background: var(--ia-check); }
.ia-switch input[type="checkbox"]:checked::before { left: 19px; }
.ia-switch input[type="checkbox"]:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.ia-switch .info-text { margin-left: 48px; }
.form:has(> .ia-inline) { display: contents; }
.ia-inline { flex: 0 0 auto; width: auto; min-width: 0; margin: 0; padding: 0; background: none; border: 0; box-shadow: none; }
.ia-inline > label.container { position: relative; display: block; }
.ia-inline textarea, .ia-inline input:not([type="checkbox"]):not([type="radio"]) { box-sizing: border-box; min-height: 32px; max-height: 32px; padding: 5px 10px; font-size: 14px; line-height: 20px; }
.ia-inline.is-number { width: 58px; }
.ia-inline.is-amount { width: 72px; }
.ia-inline.is-number textarea, .ia-inline.is-amount textarea { padding: 5px 9px; text-align: right; font-variant-numeric: tabular-nums; white-space: pre; scrollbar-width: none; }
.ia-inline.is-middle { flex: 0 1 280px; width: 280px; }
.ia-inline.is-long { flex: 0 1 480px; width: 480px; }

.ia-table { width: 100%; border-collapse: collapse; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.ia-table th { position: sticky; top: 0; z-index: 1; padding: 8px 10px; font-size: 13px; line-height: 18px; font-weight: 600; text-align: left; color: var(--ia-muted); background: var(--ia-surface); border: 0; box-shadow: inset 0 -1px 0 var(--ia-rule); }
.ia-table td { padding: 8px 10px; vertical-align: middle; border: 0; border-bottom: 1px solid var(--ia-hair); }
.ia-table .ia-num { font-variant-numeric: tabular-nums; }
.ia-table .ia-end-num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.ia-table tr.is-group td { font-weight: 600; background: var(--ia-soft); }
.ia-table tr.is-press { cursor: pointer; }
.ia-table tr.is-press:hover td { background: var(--ia-soft); }
.ia-table tr[aria-current="true"] td { background: var(--ia-accent-tint); }
.ia-tag { display: inline-block; padding: 1px 8px; font-size: 12px; line-height: 18px; white-space: nowrap; color: var(--ia-ink); background: var(--ia-surface-2); border-radius: 10px; }
.ia-tag.tone-attention { color: var(--ia-attention); background: var(--ia-attention-tint); }

/* the bar at the foot of the work, only there while something is changed and not saved: over the room under the work, as high as that
   is at each width; below 1100 px the open tab scrolls, which has none */
.ia-foot { position: sticky; bottom: -26px; z-index: var(--layer-2); display: flex; flex-wrap: nowrap; align-items: center; gap: 10px; box-sizing: border-box; width: 100%; margin: 14px 0 0; margin-bottom: -26px; padding: 12px 0 14px; background: var(--ia-surface); border: 0; border-top: 1px solid var(--ia-rule); border-radius: 0; box-shadow: none; }

/* the "?" beside a label and the help it opens over the page (its script is that of today's folds) */
.ia-work .ia-question, #settings-sections .ia-question { position: relative; display: inline-block; }
.ia-work .ia-question > summary, #settings-sections .ia-question > summary { display: inline-grid; place-items: center; box-sizing: border-box; width: 24px; height: 24px; padding: 0; font-size: 13px; line-height: 13px; font-weight: 600; list-style: none; color: var(--ia-muted); background: none; border: 0; border-radius: 50%; cursor: pointer; }
.ia-work .ia-question > summary:hover, #settings-sections .ia-question > summary:hover { color: var(--ia-ink); background: var(--ia-surface-2); }
@media (max-width: 1319.98px) {
  .ia-foot { bottom: -22px; margin-bottom: -22px; }
}
@media (max-width: 1099.98px) {
  .ia-foot { bottom: 0; margin-bottom: -18px; }
}
@media (max-width: 760px) {
  .ia-fact { grid-template-columns: 24px minmax(0, 1fr) fit-content(45%); row-gap: 4px; }
  .ia-fact-do { grid-column: 2 / -1; justify-self: start; }
  .ia-head { flex-wrap: wrap; }
  .ia-acts { flex: 0 1 auto; flex-wrap: wrap; }
  .ia-notice { grid-template-columns: 20px minmax(0, 1fr); }
  .ia-notice > .ia-go, .ia-notice > .ia-btn { grid-column: 2; justify-self: start; }
}
@media (forced-colors: active) {
  .ia-item[aria-current="true"] { forced-color-adjust: none; color: HighlightText; background: Highlight; }
  .ia-item[aria-current="true"] span { color: HighlightText; }
  .ia-table tr[aria-current="true"] { outline: 2px solid Highlight; outline-offset: -2px; }
  .ia-seg > .wrap > label.selected, .ia-seg.is-filled > .wrap > label.selected { forced-color-adjust: none; color: HighlightText; background: Highlight; }
  .ia-tick input[type="checkbox"] { appearance: auto; }
  .ia-switch input[type="checkbox"] { appearance: none; forced-color-adjust: none; background: Canvas; box-shadow: inset 0 0 0 1px CanvasText; }
  .ia-switch input[type="checkbox"]::before { background: CanvasText; }
  .ia-switch input[type="checkbox"]:checked { background: Highlight; }
  .ia-switch input[type="checkbox"]:checked::before { background: HighlightText; }
  .ia-stair-step[data-state="on"] .ia-stair-no { forced-color-adjust: none; color: HighlightText; background: Highlight; }
  __FOLD_SIGN__ { forced-color-adjust: none; background: CanvasText; }
}
"""
for _name, _list in (("__FOLD__", _folds("")), ("__FOLD_MARK__", _folds("::-webkit-details-marker")), ("__FOLD_SIGN__", _folds("::before")),
                     ("__FOLD_OPEN__", _folds("::before", "[open]")), ("__FOLD_HOVER__", _folds(":hover"))):
    PARTS_CSS = PARTS_CSS.replace(_name, _list)
LAYOUT_CSS = SKELETON_CSS + PARTS_CSS

# The page's script of the skeleton, joined into PAGE_JS (aid/review/look.py), so inside its one function. The bar: a tab's label is
# one text of the page library with the count in it, so the name is written back without it, the count stays as data for the badge,
# and a screen reader hears both; the names follow the page's language at once, before the page library's own work for the switch.
# When nothing waits any more the page library writes the bare name, the very text that stands there already: that it wrote is told by
# the records of the observer, from which the script takes out its own.
# A press on [data-ia-go] opens a place of the page: a tab, a section of the settings, the switch of the test mode (proefstand), or the
# button that makes the help file (hulpbestand).
LAYOUT_JS = """
  const barNames = __BAR_NAMES__;
  const barList = '.page-tabs > .tab-wrapper > [role="tablist"]';
  let barWatch = null;
  const barWords = (records = []) => {
    const written = new Set([...records, ...(barWatch ? barWatch.takeRecords() : [])].map((record) => record.target));
    document.querySelectorAll(barList).forEach((list) => {
      const lang = document.documentElement.lang === 'en' ? 'en' : 'nl';
      if (list.getAttribute('aria-label') !== barNames[lang].list) list.setAttribute('aria-label', barNames[lang].list);
      list.querySelectorAll(':scope > [role="tab"]').forEach((tab) => {
        const text = Array.from(tab.childNodes).find((node) => node.nodeType === Node.TEXT_NODE && node.nodeValue.trim());
        const name = barNames[lang].tabs[tab.dataset.tabId];
        if (!text || !name) return;
        if (written.has(text) || text.nodeValue !== tab.dataset.iaName) {      // written by the page library: the count stands in it, or none
          const found = text.nodeValue.match(/\\(([^()]*)\\)\\s*$/);
          if (found && found[1] !== '0') tab.dataset.iaCount = found[1]; else delete tab.dataset.iaCount;
        }
        if (text.nodeValue !== name) text.nodeValue = name;
        tab.dataset.iaName = name;
        const full = tab.dataset.iaCount ? name + ' (' + tab.dataset.iaCount + ')' : null;
        if (full === null) tab.removeAttribute('aria-label');
        else if (tab.getAttribute('aria-label') !== full) tab.setAttribute('aria-label', full);
      });
    });
    if (barWatch) barWatch.takeRecords();                    // what the script wrote itself is no news
  };
  const barWatched = () => {
    const wrapper = document.querySelector('.page-tabs > .tab-wrapper');
    if (!wrapper) { setTimeout(barWatched, 50); return; }
    barWords();
    barWatch = new MutationObserver(barWords);
    barWatch.observe(wrapper, { childList: true, subtree: true, characterData: true });
  };
  barWatched();
  document.addEventListener('change', (event) => {
    if (!(event.target instanceof HTMLInputElement) || !event.target.closest('.language-switch')) return;
    document.documentElement.lang = event.target.value === 'en' ? 'en' : 'nl';
    barWords();
  }, true);
  const shownNow = (found) => Boolean(found) && found.offsetParent !== null;
  const carrierPressed = (selector) => {                    // a button of today that the new layout hides (ia-hidden-carrier), or the one inside the found part
    const found = document.querySelector(selector);
    const press = found && (found.matches('button') ? found : found.querySelector('button'));
    if (!press || press.disabled) return false;
    press.click();
    return true;
  };
  const carrierFilled = (selector, value) => {              // a text field of today that the new layout hides, filled as typing does
    const found = document.querySelector(selector);
    const field = found && (found.matches('input, textarea') ? found : found.querySelector('input, textarea'));
    if (!field) return false;
    field.value = value;
    field.dispatchEvent(new Event('input', { bubbles: true }));
    return true;
  };
  let presses = 0;                                          // the presses of the buyer: a place that is still opening gives way to the next one
  const placeOpened = (place) => {
    const mine = ++presses;
    const own = document.querySelector(barList + ' > [data-tab-id="' + place + '"]');
    if (own) { own.click(); own.focus({ preventScroll: true }); return; }
    const wanted = { proefstand: 'exact', hulpbestand: 'assistent' }[place] || place;
    const tab = document.querySelector(barList + ' > [data-tab-id="instellingen"]');
    if (!tab) return;
    tab.click();
    let tries = 0, backed = false;
    const go = () => {
      if (mine !== presses) return;
      const section = document.querySelector('#settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="' + wanted + '"]');
      if (shownNow(section)) {
        if (section.getAttribute('aria-selected') !== 'true') section.click();
        else if (place === 'hulpbestand') {
          const press = document.querySelector('[data-act="support-make"]');
          if (shownNow(press)) { press.scrollIntoView({ block: 'nearest' }); press.focus(); return; }
        }
        else if (place !== 'proefstand') { section.focus({ preventScroll: true }); return; }
        else {
          const back = [...document.querySelectorAll('[id^="exact-back-"]')].find(shownNow);
          if (back && !backed) {
            backed = true;
            const block = document.querySelector('#exact-block');
            if (block) delete block.dataset.iaPart;         // or the way back would take the focus to the row of this part
            back.click();
          }
          const press = document.querySelector('#exact-overview-switch input');
          if (shownNow(press) && !back) { press.scrollIntoView({ block: 'nearest' }); press.focus(); return; }
        }
      }
      if (tries++ < 300) setTimeout(go, 50);
    };
    go();
  };
  document.addEventListener('click', (event) => {
    if (event.isTrusted) presses++;
    const press = event.target instanceof Element ? event.target.closest('[data-ia-go]') : null;
    if (press) placeOpened(press.dataset.iaGo);
  });
""".replace("__BAR_NAMES__", json.dumps({language: {"list": words["bar_name"], "tabs": {tab: words[key] for tab, key in TAB_WORDS.items()}}
                                         for language, words in STRINGS.items()}, ensure_ascii=False))
