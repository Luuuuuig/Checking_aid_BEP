"""Tests of how the settings tab and the tab "Prijslijst" fit one window in the states that take more room than usual: "Uw regels"
with the test mode on (its own addresses a row more) and with a change shown in the save bar, the form of a supplier after a save
and with its removal question, and the comparison of "Prijslijst" with the block of what waits and the line of the price column
above it. The rules of the page's style and its script are read as text: no browser."""
import re

from aid.review import look

TIGHT = "@media (min-width: 1200px) and (max-height: 800px) {"
LOWER = "@media (min-width: 1200px) and (max-height: 760px) {"
WIDE = "@media (min-width: 1100px) {"
S = "#settings-sections#settings-sections"


def block_of(css: str, head: str) -> str:
    """Every rule inside the media blocks that open with head, joined."""
    return "\n".join(part.split("\n}\n")[0] for part in css.split(head)[1:])


def rule_of(css: str, selector: str) -> str:
    """The declarations of the last rule with exactly this selector in css."""
    found = re.findall(re.escape(selector) + r" \{ ([^}]*) \}", css)
    assert found, selector
    return found[-1]


# --- Uw regels ---

def test_the_own_addresses_scroll_inside_a_box_of_three_lines_and_of_two_in_a_short_window():
    """The box of the test mode's own addresses does not grow with every address (23 addresses would make the section 1,129 px
    high): it holds three lines and scrolls inside itself, two lines in a window at most 800 px high."""
    css = look.COMPACT_CSS
    plain = rule_of(css.split(TIGHT)[0], f"{S} #settings-own-addresses .block.ia-row textarea")
    assert "max-height: 72px" in plain and "overflow-y: auto" in plain
    assert "max-height: none" not in plain
    tight = block_of(css, TIGHT)
    assert "max-height: 52px" in rule_of(tight, f"{S} #settings-own-addresses .block.ia-row textarea")


def test_with_the_test_mode_on_a_short_window_trims_the_headings_as_a_lower_one_does():
    """The row of the own addresses is shown only in the test mode; in a window at most 800 px high the section then trims its
    headings and its padding as a window of at most 760 px does, so that it still fits one window of 1366 x 768."""
    tight = block_of(look.COMPACT_CSS, TIGHT)
    shown = f"{S}:has(#settings-own-addresses)"
    assert "padding-top: 0; padding-bottom: 0" in rule_of(tight, f"{shown} #rules-compact .ia-compact-head h2")
    assert "min-height: 34px" in rule_of(tight, f"{shown} #rules-first-head")
    assert "padding-top: 0; padding-bottom: 4px" in rule_of(tight, f"{shown} > .tabitem:has(#rules-compact)")


def test_the_trimmed_padding_of_a_low_window_holds_for_uw_regels_only():
    """The padding of a low window is trimmed for the section of the rules only; the other four sections keep theirs."""
    lower = block_of(look.COMPACT_CSS, LOWER)
    assert f"{S} > .tabitem {{" not in lower
    assert "padding-top: 0; padding-bottom: 4px" in rule_of(lower, f"{S} > .tabitem:has(#rules-compact)")


def test_one_change_in_the_save_bar_stays_on_one_line_in_a_short_window():
    """The detail of one change (a tick such as "Leverdatum van de leverancier altijd overnemen" has a long name) stays on
    one line, cut with an ellipsis, so that the first heading's row does not grow by a third line; the changed row carries
    its own mark."""
    detail = rule_of(block_of(look.COMPACT_CSS, TIGHT), f"{S} #rules-savebar .ia-changes-detail")
    for part in ("flex: 1 1 100%", "min-width: 0", "overflow-x: clip", "white-space: nowrap", "text-overflow: ellipsis"):
        assert part in detail


def test_the_short_help_of_the_digest_time_takes_the_short_line_height():
    """The short help of the digest's time is a pseudo element with a line height of its own; in a short window it takes 18 px as
    the other short help does."""
    tight = block_of(look.COMPACT_CSS, TIGHT)
    assert "line-height: 18px" in rule_of(
        tight, f"{S} #rules-digest-row .block.ia-row.ia-row-narrow > label.container > .info-text::before")


def test_a_ticked_switch_is_noted_for_the_focus_after_undo():
    """After "Ongedaan maken" the focus goes back to the rule changed last; a tick is noted as a text field is."""
    js = look.PAGE_JS
    assert "closest('#rules-compact textarea, #rules-compact input[type=checkbox]')" in js


# --- Leveranciers ---

def test_the_supplier_form_is_tighter_in_a_short_window():
    """With four ticks the form of a supplier would not fit a short window after a save or with its removal question; so in a
    window at most 800 px high its fields stand closer, its buttons are lower, and the save button steps aside while the
    removal question stands."""
    tight = block_of(look.COMPACT_CSS, TIGHT)
    assert "gap: 8px" in rule_of(tight, f"{S} #supplier-form > .form")
    assert "margin-top: -4px" in rule_of(
        tight, f"{S} #supplier-form .block:has(> label.checkbox-container) + .block:has(> label.checkbox-container)")
    assert "padding-top: 6px; padding-bottom: 6px" in rule_of(tight, f"{S} #supplier-form > button.primary")
    assert "padding-top: 4px; padding-bottom: 4px" in rule_of(tight, f"{S} #supplier-form > #supplier-remove-ask")
    assert "padding: 8px" in rule_of(tight, f"{S} #supplier-remove-confirm")
    assert "display: none" in rule_of(tight, f"{S} #supplier-form:has(#supplier-remove-confirm) > button.primary")


# --- Prijslijst ---

def test_the_note_under_the_comparison_stays_whole_and_the_table_takes_the_shrink():
    css = look.OTHER_CSS
    assert "flex: none" in rule_of(css, "#pricelist-result > #pricelist-note")
    table = rule_of(css, "#pricelist-result > #pricelist-table")
    assert "flex: 1 1 0" in table and "min-height: 0" in table


def test_the_block_of_what_waits_is_cut_at_whole_lines_with_a_straight_rule():
    """Six lines of 18 px, its paragraphs without a margin between them, so that the cap falls between two lines; its left rule
    straight, not bent by the library's corner."""
    css = look.OTHER_CSS
    record = rule_of(css, "#pricelist-record")
    assert "max-height: 108px" in record and "border-radius: 0" in record
    assert "margin: 0;" in rule_of(css, "#pricelist-record .prose p")
    assert "#pricelist-record .prose p:last-child" not in css


def test_the_price_column_line_stands_right_above_the_comparison():
    """With a comparison shown the price column line ends where the table begins, not at the top of an empty grid row."""
    wide = block_of(look.OTHER_CSS, WIDE)
    alone = rule_of(wide, "#pricelist-body:has(#pricelist-table) #pricelist-tier")
    assert "grid-row: 1;" in alone and "align-self: end" in alone and "margin-bottom: 8px" in alone
    with_record = rule_of(wide, "#pricelist-body:has(#pricelist-table):has(#pricelist-record) #pricelist-tier")
    assert "grid-row: 1 / span 4" in with_record


def test_the_text_blocks_of_the_tab_keep_their_first_glyph_whole():
    """A text block of the tab scrolls inside itself (the page library's overflow: auto) and would so cut the first pixel of a line's
    first glyph; the block itself gets that pixel back as padding, without a shift. Not the block of what waits, which has its
    own."""
    css = look.OTHER_CSS
    assert "padding-left: 2px; margin-left: -2px" in rule_of(css, "#pricelist-body .block:not(#pricelist-record):has(> div > div.prose)")
    assert "#pricelist-body .prose {" not in css


def test_the_mark_of_a_change_and_the_save_bar_are_lower_in_a_short_window():
    """A change adds the mark "Gewijzigd, nog niet opgeslagen" under its row and the save bar beside the first heading; in a short
    window both take lines of 16 and 18 px, so that one change still fits one window of 1366 x 768 with the test mode off and
    with it on in Dutch."""
    tight = block_of(look.COMPACT_CSS, TIGHT)
    for selector in (f"{S} #rules-compact .block.ia-row.ia-changed > label.container > .input-container::before",
                     f"{S} #rules-compact .block.ia-row.ia-changed > label.checkbox-container::after",
                     f"{S} #rules-compact fieldset.block.ia-row.ia-changed::before"):
        assert "margin-top: 2px; line-height: 16px" in rule_of(tight, selector)
    assert "line-height: 18px" in rule_of(tight, f"{S} #rules-savebar .ia-changes-count")
    assert "line-height: 16px" in rule_of(tight, f"{S} #rules-savebar .ia-changes-detail")
