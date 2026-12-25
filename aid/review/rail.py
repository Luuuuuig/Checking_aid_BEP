"""The words of the list of the settings tab (its rail): the state of each section under its name, the count of the suppliers beside
"Leveranciers", the three group headings and the title of the list, and the chip of the test mode in the head of the page. It does not
import the page library, so that it is tested on its own (aid/tests/test_rail.py).

The list is the settings tab's own gr.Tabs (settings-sections of aid/review/page.py), whose rows RAIL_CSS of aid/review/look.py draws.
The page library shows a tab's label as plain text, so the words beside the labels are generated content: rail_css writes, for each
section by the id of its tab, the custom properties that RAIL_CSS draws (--ia-rail-state, --ia-rail-count, --ia-rail-group and, on the
list, --ia-rail-title), in Dutch, and again in English for a page whose root says so, so that the words change with the language at
once. The page puts them into a hidden style element of its head (settings-rail-style), which one handler fills again when the page
loads, when the tab is chosen, at the page's timer and after a save that changes a state (rail_filled of aid/review/page.py).

A colour means something: a section where all is well, or that needs nothing, has a quiet word. One where something is wrong or waits
for the buyer (a mark whose tone is one of LOUD) has the icon of its tone beside its word, in the colour of that tone (--ia-rail-mask,
--ia-rail-dot, --ia-rail-tone, --ia-rail-pad, --ia-rail-weight), so that a state is never told by colour alone. A screen reader reads
the state word and the count as part of the tab's name; the group headings and the title carry an empty text for it ('/ ""'), so that a
tab's name stays its label. The words cannot be found with the browser's search, which is the limit of the technique.
"""
import html
from collections.abc import Mapping
from typing import NamedTuple
from urllib.parse import quote

from aid.review.i18n import STRINGS
from aid.review.layout import BAR_TONES, both, link
from aid.review.rows import ICONS

# The state of the work mailbox: linked and read, not connected yet, its sign-in lapsed, a folder chosen and nobody signed in, the
# protected store of the sign-in refused by this PC, signed in and still not to be read, or its folder of purchase orders not to be read,
# no mailbox at all (the assistant works from the watched folder), or not known.
MAILBOX_STATES = ("connected", "not_connected", "lapsed", "signed_out", "store", "not_read", "orders_not_read", "no_mailbox", "unknown")
# How the reader of the settings fares: it works, it fails as a whole, it refuses documents, or its key is not stored.
READING_STATES = ("works", "down", "refused", "no_key")
ASSISTANT_STATES = tuple(BAR_TONES)              # those of the foot of the bar, in its words and its tones: the two never tell two things
SECTIONS = ("regels", "leveranciers", "koppelingen", "lezen", "exact", "extras", "assistent")       # the ids of the tabs, in their order
SECTION = '#settings-sections [role="tab"][data-tab-id="{tab_id}"]'
LIST = '#settings-sections > .tab-wrapper > [role="tablist"]'
GROUPS = {"regels": "rail_group:daily", "koppelingen": "rail_group:setup", "assistent": "rail_group:state"}
LOUD = ("attention", "problem")                  # the tones that carry an icon and a colour in the list; any other is a quiet word
# The readers that need a service, by their names in the text readview:name:<reader>, the same in both languages.
SERVICE_NAMES = {"llm": "Copilot", "azure_openai": "Azure OpenAI", "foundry": "Foundry"}


class RailMark(NamedTuple):
    """The state of a section in the list: the tone of a status row (aid/review/rows.py ROW_TONES), the key of its word in
    aid/review/i18n.py, and the values the word is formatted with ("Nog {n} in te stellen")."""
    tone: str
    word: str
    values: tuple[tuple[str, int | str], ...] = ()


_MAILBOX = {"connected": RailMark("done", "rail_state:connected"), "not_connected": RailMark("attention", "rail_state:not_connected"),
            "lapsed": RailMark("problem", "rail_state:lapsed"), "signed_out": RailMark("problem", "rail_state:signed_out"),
            "store": RailMark("problem", "bar_state:sign_in"), "not_read": RailMark("problem", "rail_state:not_read"),
            "orders_not_read": RailMark("problem", "rail_state:orders_not_read"), "no_mailbox": RailMark("info", "rail_state:watched_folder"),
            "unknown": RailMark("info", "rail_state:unknown")}
_ASSISTANT = {state: RailMark(tone, f"bar_state:{state}") for state, tone in BAR_TONES.items()}


def _mail(mailbox: str, unsent: int) -> RailMark:
    """The mark of "Postvak": a mailbox that does not work first, then the questions to suppliers that did not go out, else its state."""
    if mailbox not in _MAILBOX:
        raise ValueError(f"unknown state of the mailbox: {mailbox!r}")
    if unsent and _MAILBOX[mailbox].tone != "problem":
        return RailMark("attention", "rail_state:unsent_one") if unsent == 1 else RailMark("attention", "rail_state:unsent", (("n", unsent),))
    return _MAILBOX[mailbox]


def _reading(reader: str, reading: str) -> RailMark:
    """The mark of "Documenten lezen": the way in use while it works, else what is wrong with it."""
    if reader not in ("parser", *SERVICE_NAMES):
        raise ValueError(f"unknown reader: {reader!r}")
    if reading not in READING_STATES:
        raise ValueError(f"unknown state of the reader: {reading!r}")
    if reading == "down":
        return RailMark("problem", "rail_state:reading_down", (("service", SERVICE_NAMES.get(reader, reader)),))
    if reading == "refused":
        return RailMark("attention", "bar_state:refused")
    if reading == "no_key":
        return RailMark("problem", "rail_state:no_key")
    return RailMark("info", f"readview:name:{reader}")


def rail_marks(*, mailbox: str, exact_set: int, exact_total: int, assistant: str, reader: str = "parser", reading: str = "works",
               unsent: int = 0, extras_on: int | None = None) -> dict[str, RailMark]:
    """The marks of the sections that carry a state: "Postvak" (koppelingen) by the state of the work mailbox, one of
    MAILBOX_STATES, and the number of questions to suppliers that did not go out; "Documenten lezen" (lezen) by the reader of the
    settings and how it fares, one of READING_STATES; "Koppeling met Exact" (exact) by how many of its exact_total parts are set;
    "Stand van de assistent" (assistent) by the state of the assistant, one of ASSISTANT_STATES; and, when `extras_on` is given, "Extra
    functies" (extras) by how many of its functions are on. A state outside these, or a number of parts outside 0 to exact_total, raises
    ValueError."""
    if assistant not in _ASSISTANT:
        raise ValueError(f"unknown state of the assistant: {assistant!r}")
    if not 0 <= exact_set <= exact_total:
        raise ValueError(f"{exact_set} of {exact_total} parts of Exact set")
    if exact_set == exact_total:
        exact = RailMark("done", "rail_state:set")
    elif exact_set:
        exact = RailMark("attention", "rail_state:to_set", (("n", exact_total - exact_set),))
    else:
        exact = RailMark("attention", "rail_state:not_set")
    marks = {"koppelingen": _mail(mailbox, unsent), "lezen": _reading(reader, reading), "exact": exact, "assistent": _ASSISTANT[assistant]}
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


# The state word of a loud mark: a mask that shows the icon of its tone in the first 16 px and the word after it, both in the colour of
# the tone (RAIL_CSS draws them with these properties, and without them the word alone).
_LOUD_CSS = ("--ia-rail-mask: {icon} 0 50% / 16px 16px no-repeat, linear-gradient(currentColor, currentColor) 20px 0 / 100% 100% no-repeat; "
             "--ia-rail-dot: linear-gradient(currentColor, currentColor) 0 50% / 16px 16px no-repeat; "
             "--ia-rail-tone: var(--ia-{tone}); --ia-rail-pad: 21px; --ia-rail-weight: 600;")


def rail_css(marks: dict[str, RailMark], supplier_count: int, texts: Mapping[str, Mapping[str, str]] = STRINGS) -> str:
    """The rules of the hidden style element of the list (see the module docstring): its title, the group heading on the first section
    of each group, the count beside "Leveranciers", and the word of each marked section, with its icon and its colour while its tone is
    loud; every word a string of CSS (css_string), in the languages of `texts`."""
    rules = []
    for tab_id in SECTIONS:
        parts = [f"--ia-rail-count: {css_string(str(int(supplier_count)))};"] if tab_id == "leveranciers" else []
        if tab_id in marks and marks[tab_id].tone in LOUD:
            tone = marks[tab_id].tone
            parts.append(_LOUD_CSS.format(icon=_icon(tone), tone=tone))
        if parts:
            rules.append(f"{SECTION.format(tab_id=tab_id)} {{ {' '.join(parts)} }}")
    for language, strings in texts.items():
        root = ':root[lang="en"] ' if language == "en" else ""
        rules.append(f'{root}{LIST} {{ --ia-rail-title: {css_string(strings["settings_tab"])}; }}')
        for tab_id in SECTIONS:
            parts = [f"--ia-rail-group: {css_string(strings[GROUPS[tab_id]])};"] if tab_id in GROUPS else []
            if tab_id in marks:
                parts.append(f"--ia-rail-state: {css_string(mark_word(marks[tab_id], strings))};")
            if parts:
                rules.append(f"{root}{SECTION.format(tab_id=tab_id)} {{ {' '.join(parts)} }}")
    return "\n".join(rules)


def rail_style(marks: dict[str, RailMark], supplier_count: int, texts: Mapping[str, Mapping[str, str]] = STRINGS) -> str:
    """The value of the hidden style element: the rules of rail_css in a <style> element."""
    return f"<style>{rail_css(marks, supplier_count, texts)}</style>"


def waiting_style(tab_id: str, count: int, texts: Mapping[str, Mapping[str, str]] = STRINGS) -> str:
    """A <style> element that says under the name of a section how many of its changes are not saved ("1 niet opgeslagen"), with the
    triangle of what waits for the buyer; "" for none. The section itself carries it, in what its handlers draw of the changes, so that the
    list says it as soon as they do and asks the server nothing of its own."""
    if not count:
        return ""
    at, tone = SECTION.format(tab_id=tab_id), "attention"
    rules = [f"{at} {{ {_LOUD_CSS.format(icon=_icon(tone), tone=tone)} }}"]
    for language, strings in texts.items():
        root = ':root[lang="en"] ' if language == "en" else ""
        rules.append(f"{root}{at} {{ --ia-rail-state: {css_string(strings['rail_state:unsaved'].format(n=int(count)))}; }}")
    return f"<style>{' '.join(rules)}</style>"


def chip_html(strings: dict[str, str]) -> str:
    """The chip of the test mode in the head of the page: the icon of the tone attention and the words "Proefstand aan"."""
    words = html.escape(strings["test_mode_chip"])          # also the name and the title, for the width where only the icon shows
    return (f'<span class="ia-chip tone-attention" role="img" aria-label="{words}" title="{words}">{ICONS["attention"]}'
            f'<span class="ia-chip-word">{words}</span></span>')


def help_sign_html(contact: str | None) -> str:
    """The sign "Hulp" at the foot of the bar, the third under the state of the assistant and "Proefstand", or "" while nobody is named: a
    press or Enter opens a box beside the bar (a <details>) with the whole contact, and the way to the button that makes the help file, on
    "Stand van de assistent"."""
    if not contact:
        return ""
    return (f'<div class="ia-both"><details class="ia-help-sign"><summary class="ia-sig">{ICONS["help"]}<span>{both("help_sign")}</span></summary>'
            f'<div class="ia-help-box"><p><b>{html.escape(contact)}</b></p><p>{both("help_sign_text")}</p>'
            f'{link(both("support_button"), go="hulpbestand")}</div></details></div>')


# Escape, a press elsewhere and a press on the link in it close the box of the person who helps (js_on_load of the block help-chip; the
# listeners stand on the document, as the page library draws the block's content anew).
HELP_SIGN_JS = """
document.addEventListener('click', (event) => {
  const open = document.querySelector('#help-chip details[open]');
  if (open && (!open.contains(event.target) || event.target.closest('[data-ia-go]'))) open.open = false;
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
      pressed.scrollIntoView({ block: 'nearest', inline: 'nearest' });        // the row of names of a narrow window scrolls sideways
      const sections = document.getElementById('settings-sections');
      if (sections && sections.getBoundingClientRect().top < 0) sections.scrollIntoView({ block: 'start' });
    });
  }, true);
  window.addEventListener('resize', () => {                                       // that row stays at the section that is open, sideways alone
    const row = document.querySelector('#settings-sections > .tab-wrapper'), open = row?.querySelector('[role="tab"][aria-selected="true"]');
    if (!open) return;
    const [at, frame] = [open, row].map((one) => one.getBoundingClientRect());
    if (at.right > frame.right) row.scrollLeft += at.right - frame.right;
    else if (at.left < frame.left) row.scrollLeft += at.left - frame.left;
  });
"""
