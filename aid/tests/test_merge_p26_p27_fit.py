"""Tests of the repairs after the merge of P26 and P27 into round 2 of the page redesign (5 December 2026): the states the fit audit
did not open. The switches of P26 in "Uw regels" for the focus after "Ongedaan maken". The rules of the page's style and its script
are read as text: no browser."""
import re

from aid.review import look



def block_of(css: str, head: str) -> str:
    """Every rule inside the media blocks that open with head, joined."""
    return "\n".join(part.split("\n}\n")[0] for part in css.split(head)[1:])


def rule_of(css: str, selector: str) -> str:
    """The declarations of the last rule with exactly this selector in css."""
    found = re.findall(re.escape(selector) + r" \{ ([^}]*) \}", css)
    assert found, selector
    return found[-1]


# --- Uw regels ---

def test_a_ticked_switch_is_noted_for_the_focus_after_undo():
    """After "Ongedaan maken" the focus goes back to the rule changed last; a switch of P26 is noted as a text field is."""
    js = look.PAGE_JS
    assert "closest('#rules-compact textarea, #rules-compact input[type=checkbox]')" in js


