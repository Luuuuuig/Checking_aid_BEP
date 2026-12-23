"""The words of the rail of the settings tab (plan of 3 December 2026, Task 2): the state of each set-up section under its name, the
count of the suppliers beside "Leveranciers", the three group headings and the rail's title, and the chip of the test mode in the
head of the page. It does not import the page library, so that it is tested on its own (aid/tests/test_rail.py).

The rail is the settings tab's own gr.Tabs (settings-sections of aid/review/page.py), drawn as a column by the style rules RAIL_CSS
of aid/review/look.py. The page library shows a tab's label as plain text, so the words beside the labels are generated content:
rail_css writes, for each section by the id of its tab, the custom properties that RAIL_CSS draws (--ia-rail-state, --ia-rail-icon,
--ia-rail-tone, --ia-rail-count, --ia-rail-group and, on the list, --ia-rail-title). The page puts them into a hidden style element
of its head (settings-rail-style), which one handler fills again when the page loads, when the tab is chosen, at the language switch,
at the page's timer and after a save that changes a state (rail_filled of aid/review/page.py).

A state is never told by colour alone: each mark has a tone of the status rows of aid/review/rows.py, whose icon stands beside its
word, in the colour of its tone (--ia-rail-<tone> where a look sets one for its rail, else the tone of the page). A screen reader
reads the state word and the count as part of the tab's name; the group headings and the title carry an empty text for it ('/ ""'),
so that a tab's name stays its label. The words cannot be found with the browser's search, which is the limit of the technique
(design of 2 December 2026, section 7.1).
"""
import html
from typing import NamedTuple
from urllib.parse import quote

from aid.review.rows import ICONS

MAILBOX_STATES = ("connected", "not_connected", "lapsed", "no_mailbox", "unknown")
ASSISTANT_STATES = ("running", "stopped", "unknown")
SECTION = '#settings-sections [role="tab"][data-tab-id="{tab_id}"]'
GROUPS = {"regels": "rail_group:daily", "koppelingen": "rail_group:setup", "assistent": "rail_group:state"}


class RailMark(NamedTuple):
    """The state of a section on the rail: the tone of a status row (aid/review/rows.py ROW_TONES), the key of its word in
    aid/review/i18n.py, and the values the word is formatted with ("{set} van {total} ingesteld")."""
    tone: str
    word: str
    values: tuple[tuple[str, int], ...] = ()


_MAILBOX = {"connected": RailMark("done", "rail_state:connected"), "not_connected": RailMark("attention", "rail_state:not_connected"),
            "lapsed": RailMark("problem", "rail_state:lapsed"), "no_mailbox": RailMark("info", "rail_state:watched_folder"),
            "unknown": RailMark("info", "rail_state:unknown")}
_ASSISTANT = {"running": RailMark("done", "rail_state:running"), "stopped": RailMark("problem", "rail_state:stopped"),
              "unknown": RailMark("info", "rail_state:unknown")}


def rail_marks(*, mailbox: str, exact_set: int, exact_total: int, assistant: str, extras_on: int | None = None) -> dict[str, RailMark]:
    """The marks of the three sections that carry a state: "Postvak en AI" (koppelingen) by the state of the work mailbox, one of
    MAILBOX_STATES ("no_mailbox": the assistant works from the watched folder); "Koppeling met Exact" (exact) by how many of its
    exact_total parts are set; and "Stand van de assistent" (assistent) by the state of the assistant, one of ASSISTANT_STATES. A
    state outside these, or a number of parts outside 0 to exact_total, raises ValueError."""
    if mailbox not in _MAILBOX:
        raise ValueError(f"unknown state of the mailbox: {mailbox!r}")
    if assistant not in _ASSISTANT:
        raise ValueError(f"unknown state of the assistant: {assistant!r}")
    if not 0 <= exact_set <= exact_total:
        raise ValueError(f"{exact_set} of {exact_total} parts of Exact set")
    if exact_set == exact_total:
        exact = RailMark("done", "rail_state:set")
    elif exact_set:
        exact = RailMark("attention", "rail_state:partly", (("set", exact_set), ("total", exact_total)))
    else:
        exact = RailMark("attention", "rail_state:not_set")
    marks = {"koppelingen": _MAILBOX[mailbox], "exact": exact, "assistent": _ASSISTANT[assistant]}
    if extras_on is not None:
        marks["extras"] = (RailMark("done", "rail_state:extras_on", (("n", extras_on),)) if extras_on else RailMark("info", "rail_state:extras_off"))
    return marks


def mark_word(mark: RailMark, strings: dict[str, str]) -> str:
    """The word of a mark in the language of `strings`."""
    return strings[mark.word].format(**dict(mark.values))


def css_string(text: str) -> str:
    """The text as a string of CSS, in double quotes: a quote, a backslash, a brace, a line break or any other control character,
    and the characters of markup (<, >, &) are written as escapes, so that no word can end the string, the rule or the style
    element."""
    out = []
    for char in str(text):
        if char in '"\\{}<>&' or ord(char) < 32 or ord(char) == 127:
            out.append(f"\\{ord(char):x} " if char not in '"\\' else f"\\{char}")
        else:
            out.append(char)
    return '"' + "".join(out) + '"'


def _icon(tone: str) -> str:
    """The icon of a tone as an address of data, to be used as a mask: the inline SVG of aid/review/rows.py with the name of its
    namespace, which an image needs and a browser does not ask for."""
    svg = ICONS[tone].replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    return f'url("data:image/svg+xml,{quote(svg, safe="")}")'


def _tone(tone: str) -> str:
    fallback = "var(--ia-rail-muted)" if tone == "info" else f"var(--ia-{tone})"
    return f"var(--ia-rail-{tone}, {fallback})"


def rail_css(marks: dict[str, RailMark], supplier_count: int, strings: dict[str, str]) -> str:
    """The rules of the hidden style element of the rail (see the module docstring): the rail's title on the list, the group heading
    on the first section of each group, the count beside "Leveranciers", and for each marked section its word, its icon and its
    tone; every word a string of CSS (css_string), in the language of `strings`."""
    rules = [f'#settings-sections > .tab-wrapper > [role="tablist"] {{ --ia-rail-title: {css_string(strings["settings_tab"])}; }}']
    for tab_id in ("regels", "leveranciers", "koppelingen", "exact", "extras", "assistent"):
        parts = []
        if tab_id in GROUPS:
            parts.append(f"--ia-rail-group: {css_string(strings[GROUPS[tab_id]])};")
        if tab_id == "leveranciers":
            parts.append(f"--ia-rail-count: {css_string(str(int(supplier_count)))};")
        if tab_id in marks:
            mark = marks[tab_id]
            parts += [f"--ia-rail-state: {css_string(mark_word(mark, strings))};", f"--ia-rail-icon: {_icon(mark.tone)};",
                      f"--ia-rail-tone: {_tone(mark.tone)};"]
        rules.append(f"{SECTION.format(tab_id=tab_id)} {{ {' '.join(parts)} }}")
    return "\n".join(rules)


def rail_style(marks: dict[str, RailMark], supplier_count: int, strings: dict[str, str]) -> str:
    """The value of the hidden style element: the rules of rail_css in a <style> element."""
    return f"<style>{rail_css(marks, supplier_count, strings)}</style>"


def chip_html(strings: dict[str, str]) -> str:
    """The chip of the test mode in the head of the page: the icon of the tone attention and the words "Proefstand aan"."""
    words = html.escape(strings["test_mode_chip"])          # also the name and the title, for the width where only the icon shows
    return (f'<span class="ia-chip tone-attention" role="img" aria-label="{words}" title="{words}">{ICONS["attention"]}'
            f'<span class="ia-chip-word">{words}</span></span>')


# The longest contact that has room in the control itself on a wide window, beside the tabs and both chips (measured at 1600 px).
CHIP_CONTACT = 28


def help_chip_html(contact: str | None, strings: dict[str, str]) -> str:
    """The control of the person who helps in the head of the page, or "" while there is none: the icon and "Hulp", which opens a box
    with the whole contact and where the help file is made (a <details>, so a press or Enter opens and closes it). From 1600 px the
    style rules show a contact of at most CHIP_CONTACT characters in the control itself."""
    if not contact:
        return ""
    full = html.escape(strings["help_chip"].format(contact=contact))
    fits = " ia-chip-fits" if len(contact) <= CHIP_CONTACT else ""
    return (f'<details class="ia-chip-help{fits}"><summary class="ia-chip tone-info">{ICONS["info"]}'
            f'<span class="ia-chip-word ia-chip-short">{html.escape(strings["help_chip_word"])}</span>'
            f'<span class="ia-chip-word ia-chip-full">{full}</span></summary>'
            f'<div class="ia-chip-box"><p>{full}</p><p class="ia-chip-where">{html.escape(strings["help_chip_where"])}</p></div></details>')


# Escape and a press elsewhere close the box of the person who helps (js_on_load of the block help-chip; the listeners stand on the
# document, as the page library draws the block's content anew).
HELP_CHIP_JS = """
document.addEventListener('click', (event) => {
  const open = document.querySelector('#help-chip details[open]');
  if (open && !open.contains(event.target)) open.open = false;
}, true);
document.addEventListener('keydown', (event) => {
  const open = event.key === 'Escape' && document.querySelector('#help-chip details[open]');
  if (!open) return;
  open.open = false;
  open.querySelector('summary').focus();
});
"""

# A press on another section, far down in the one that is open: the page goes back to the top of the settings, so that the new section is
# read from its first line. In the capture phase, so that the press still finds the section that was open (a block of PAGE_JS).
SECTION_TOP_JS = """
  document.addEventListener('click', (event) => {
    const pressed = event.target.closest?.('#settings-sections > .tab-wrapper [role="tab"]');
    if (!pressed || pressed.getAttribute('aria-selected') === 'true') return;
    requestAnimationFrame(() => {
      const sections = document.getElementById('settings-sections');
      if (sections && sections.getBoundingClientRect().top < 0) sections.scrollIntoView({ block: 'start' });
    });
  }, true);
"""
