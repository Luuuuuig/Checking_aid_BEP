"""Tests of the foundation of the settings redesign (plan of 3 December 2026, Task 0): the inline icons and the status row of
aid/review/rows.py, the style variables --ia-* that aid/review/look.py sets from today's tokens (IA_TOKENS_CSS), the empty
constants into which each lane of the build writes its style rules, joined into PAGE_CSS in their order, and the anchors in
aid/review/i18n.py under which each lane adds its words."""
import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

from aid.review import look, rows

TONES = ("done", "attention", "problem", "waiting", "info")
ICON_NAMES = ("done", "attention", "problem", "waiting", "info", "chevron", "back", "lock", "copy", "search", "plus", "trash", "check")
VARIABLES = ("--ia-ground --ia-surface --ia-surface-2 --ia-tint --ia-ink --ia-muted --ia-control --ia-line --ia-line-strong "
             "--ia-accent --ia-accent-hover --ia-accent-tint --ia-on-accent --ia-rail --ia-rail-ink --ia-rail-muted --ia-rail-active "
             "--ia-rail-mark --ia-ring --ia-done --ia-done-tint --ia-attention --ia-attention-tint --ia-problem --ia-problem-tint "
             "--ia-waiting --ia-waiting-tint --ia-radius-s --ia-radius-m --ia-radius-l --ia-shadow").split()
LANES = ("RAIL_CSS", "RULES_CSS", "SUPPLIERS_CSS", "MAILBOX_CSS", "EXACT_CSS", "STATE_CSS")
ANCHORS = ("looks", "rail", "rules", "suppliers", "mailbox", "exact", "state")
REVIEW = Path(look.__file__).parent


def test_every_tone_has_an_icon_and_a_class():
    """Each tone of a status row has its own icon and its class tone-<tone>, so that a state is never shown by colour alone: the
    icon and the word stand beside each other in the row."""
    assert rows.ROW_TONES == TONES
    assert set(ICON_NAMES) == set(rows.ICONS)
    for tone in TONES:
        row = rows.status_row("Postvak", tone, "Verbonden")
        assert row.startswith(f'<div class="ia-status-row tone-{tone}">'), row
        assert rows.ICONS[tone] in row and "Verbonden" in row and "Postvak" in row
    assert len({rows.ICONS[tone] for tone in TONES}) == len(TONES)


def test_every_icon_is_inline_16_px_in_the_text_colour_and_hidden_from_a_screen_reader():
    for name, icon in rows.ICONS.items():
        assert icon.startswith("<svg ") and icon.endswith("</svg>"), name
        for part in ('width="16"', 'height="16"', 'viewBox="0 0 24 24"', 'fill="none"', 'stroke="currentColor"', 'aria-hidden="true"'):
            assert part in icon, (name, part)


def test_status_row_escapes_every_text():
    """The label, the word and the detail are text, never markup; the action is HTML that the page itself makes."""
    row = rows.status_row("<b>&", "done", '"Ingesteld"<i>', detail="<script>x</script>", action='<button type="button">Wijzigen</button>')
    assert "&lt;b&gt;&amp;" in row and "<b>" not in row
    assert "&quot;Ingesteld&quot;&lt;i&gt;" in row and "<i>" not in row
    assert "&lt;script&gt;x&lt;/script&gt;" in row and "<script>" not in row
    assert '<button type="button">Wijzigen</button>' in row


def test_status_row_leaves_out_an_empty_detail_and_action():
    row = rows.status_row("Exact", "attention", "1 van 3 ingesteld")
    assert "ia-status-detail" not in row and "ia-status-action" not in row
    full = rows.status_row("Exact", "attention", "1 van 3 ingesteld", detail="Deel 2 en 3 ontbreken", action="<a>Instellen</a>")
    assert full.index("ia-status-label") < full.index("ia-status-word") < full.index("ia-status-detail") < full.index("ia-status-action")


@pytest.mark.parametrize("tone", ["", "warning", "Done", "ok", None])
def test_status_row_refuses_an_unknown_tone(tone):
    with pytest.raises(ValueError):
        rows.status_row("Postvak", tone, "Verbonden")


def test_icons_name_no_address():
    """Nothing is fetched from outside the PC: no icon names an address, not even the namespace of SVG, which inline SVG in a
    page of HTML does not need."""
    for name, icon in rows.ICONS.items():
        assert "http" not in icon and "url(" not in icon and "//" not in icon, name


def test_rows_needs_no_page_library():
    """rows.py makes HTML only, so that it is tested without the page library."""
    found = subprocess.run([sys.executable, "-B", "-c", "import sys, aid.review.rows; print('gradio' in sys.modules)"],
                           capture_output=True, text=True, check=True)
    assert found.stdout.strip() == "False"


def test_tokens_css_names_every_variable():
    """Each of the 31 variables of the redesign is defined once in IA_TOKENS_CSS, on :root, from today's tokens, so that the
    default look shows the new rules in today's colours; the rail of the default look is today's surface with the ink of today and
    the chosen item in the accent tint."""
    css = look.IA_TOKENS_CSS
    defined = re.findall(r"(--ia-[a-z0-9-]+)\s*:", css)
    assert sorted(defined) == sorted(VARIABLES) and len(defined) == len(set(defined)) == 31
    assert css.strip().startswith(":root {") and css.strip().endswith("}") and css.count("{") == 1
    value = dict(re.findall(r"(--ia-[a-z0-9-]+)\s*:\s*([^;]+);", css))
    assert {name: value[name] for name in ("--ia-ground", "--ia-surface", "--ia-surface-2", "--ia-tint", "--ia-ink", "--ia-muted",
                                           "--ia-control", "--ia-line", "--ia-line-strong", "--ia-accent", "--ia-accent-hover",
                                           "--ia-accent-tint", "--ia-on-accent", "--ia-rail", "--ia-rail-ink", "--ia-rail-muted",
                                           "--ia-rail-active", "--ia-rail-mark", "--ia-ring")} == {
        "--ia-ground": look.GROUND, "--ia-surface": look.SURFACE, "--ia-surface-2": look.SURFACE_2, "--ia-tint": look.TINT,
        "--ia-ink": look.INK, "--ia-muted": look.MUTED, "--ia-control": look.CONTROL, "--ia-line": look.LINE,
        "--ia-line-strong": look.LINE_STRONG, "--ia-accent": look.ACCENT, "--ia-accent-hover": look.ACCENT_HOVER,
        "--ia-accent-tint": look.ACCENT_TINT, "--ia-on-accent": look.SURFACE, "--ia-rail": look.SURFACE, "--ia-rail-ink": look.INK,
        "--ia-rail-muted": look.MUTED, "--ia-rail-active": look.ACCENT_TINT, "--ia-rail-mark": look.ACCENT, "--ia-ring": look.ACCENT}
    for tone in ("done", "attention", "problem", "waiting"):
        assert (value[f"--ia-{tone}"], value[f"--ia-{tone}-tint"]) == (look.TONES[tone].text, look.TONES[tone].tint), tone
    assert (value["--ia-radius-s"], value["--ia-radius-m"], value["--ia-radius-l"]) == ("6px", "8px", "12px")
    assert value["--ia-shadow"] == look.CARD_SHADOW


def test_page_css_holds_the_lane_constants_in_order():
    """PAGE_CSS ends with IA_TOKENS_CSS and then the constant of each lane, in the order of the plan; each lane's constant is
    defined in a block of its own, under a comment that names its lane, at least five unchanged lines from the next, so that two
    lanes that work at the same time change different lines of look.py. Round 2 of the redesign joins its own lane constants after
    these (aid/tests/test_round2_frame.py)."""
    from aid.tests.test_round2_frame import LANES as ROUND2
    joined = look.IA_TOKENS_CSS + "".join(getattr(look, name) for name in LANES)
    assert look.PAGE_CSS.endswith(joined + "".join(getattr(look, name) for name in ROUND2)) and look.IA_TOKENS_CSS in look.PAGE_CSS
    assert all(isinstance(getattr(look, name), str) for name in LANES)
    source = (REVIEW / "look.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    lines = source.splitlines()
    where = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            where.setdefault(node.targets[0].id, (node.lineno, node.end_lineno))
    assert [name for name in where if name in LANES] == list(LANES)
    for name in LANES:
        start, _ = where[name]
        above = lines[start - 2]
        assert above.startswith("#") and "lane" in above.lower(), (name, above)
    for before, after in zip(LANES, LANES[1:]):
        assert where[after][0] - 1 - where[before][1] >= 5, (before, after)
    [join, _round2] = [node for node in tree.body if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name)
                       and node.target.id == "PAGE_CSS"]

    def names(node) -> list[str]:
        if isinstance(node, ast.BinOp):
            return names(node.left) + names(node.right)
        return [node.id] if isinstance(node, ast.Name) else ["?"]
    assert names(join.value) == ["IA_TOKENS_CSS", *LANES]
    assert join.lineno > where["STATE_CSS"][1]


def test_i18n_holds_an_anchor_for_each_lane_in_each_language():
    """Under the comment "# settings redesign: <lane>" in each language block each lane adds its words, so that lanes at work at
    the same time change different lines of i18n.py; five blank lines stand before each next anchor, under the words a lane added."""
    from aid.review import i18n
    lines = (REVIEW / "i18n.py").read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines))
    [strings] = [node for node in tree.body if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "STRINGS"]
    blocks = {key.value: (value.lineno, value.end_lineno) for key, value in zip(strings.value.keys, strings.value.values)}
    assert set(blocks) == set(i18n.STRINGS) == {"nl", "en"}
    for language, (first, last) in blocks.items():
        found = [at for at in range(first, last) if lines[at - 1].strip().startswith("# settings redesign:")]
        assert [lines[at - 1].strip() for at in found] == [f"# settings redesign: {anchor}" for anchor in ANCHORS], language
        for one, two in zip(found, found[1:]):
            assert two - one >= 6 and all(not lines[at - 1].strip() for at in range(two - 5, two)), (language, one, two)
