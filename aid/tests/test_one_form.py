"""One thing, one form: what several views of the review page draw has the same style rules in each of them. The views have files of their
own (aid/review/view_*.py), so a count, a fold, a sign or a search field could grow a form per view without a test of one view seeing it."""
import re
from pathlib import Path
from urllib.parse import unquote

from aid.review import layout, lists_view, look, looks, order_blocks_look, overview_css, rows, setup_css, supplier_figures, view_case, view_enter, view_exact, view_extras, view_lists, view_rules, view_settings, view_start
from aid.review.i18n import STRINGS
from aid.review.list_files import Waiting
from aid.tests.css_rules import rule

FORCED = "(forced-colors: active)"
NARROW, WIDE = "(max-width: 1099.98px)", "(min-width: 1100px)"
HERE = Path(layout.__file__).parent


def test_the_counts_in_a_row_of_choices_look_the_same_on_every_tab():
    """The start page ("Nog te doen 34"), the price list ("Alles 12") and the overview ("In de lijst 27") each have a row of choices with a
    count in it: one quiet form, so that the bold word is the choice that is open. The counts were bold on two of the three."""
    counts = rule(view_start.CSS, ".start-views .start-count")
    assert rule(view_lists.CSS, ".lists-shows > button > b") == counts and counts["font-weight"] == "400"
    assert rule(view_lists.CSS, ".lists-shows > button:hover") == rule(view_start.CSS, ".start-views .ia-seg button:hover")
    assert rule(view_lists.CSS, '.lists-shows > button[aria-pressed="true"] > b', FORCED) == {"color": "HighlightText"}


SHARED = ("done", "attention", "problem", "info", "chevron", "search")


def drawn(css: str, selector: str) -> dict[str, str]:
    """The rule of a sign that a style rule draws, checked to be a mask of one of the shared signs and no letter in a disc."""
    found = rule(css, selector)
    assert found["content"] == '""' and "font-size" not in found and "border-radius" not in found, selector
    return found


def test_the_shared_signs_are_the_icons_of_the_page():
    """A sign that a style rule draws is the icon that the HTML of a line, a notice or a link draws (aid/review/rows.py)."""
    signs = rule(layout.SKELETON_CSS, ":root")
    for name in SHARED:
        inside = re.sub(r'^<svg[^>]*>|</svg>$', "", rows.ICONS[name])
        assert unquote(signs[f"--ia-sign-{name}"]).count(inside) == 1, name


def test_an_answer_has_the_sign_of_its_tone_as_a_line_and_a_notice_have():
    """An answer drew its tone as a letter in a filled disc ("!" and a tick), where the line and the notice beside it have the icon of the
    tone: two signs for one thing. Now every one of them is that icon, also in a contrast theme of Windows, which drops a ground."""
    base = drawn(look.RULES_CSS, ".block.ia-answer.tone-done .prose p::before")
    assert base["mask"] == "var(--ia-sign-info) 50% 50% / contain no-repeat"
    for tone in ("done", "attention", "problem"):
        found = rule(look.RULES_CSS, f".block.ia-answer.tone-{tone} .prose p::before")
        assert (found["background"], found["mask-image"]) == (f"var(--ia-{tone})", f"var(--ia-sign-{tone})")
        noted = rule(overview_css.OVERVIEW_CSS, f'.block.ia-ov-note[data-tone="{tone}"] .prose p::before')
        assert (noted["background"], noted["mask-image"]) == (found["background"], found["mask-image"])
    drawn(overview_css.OVERVIEW_CSS, ".block.ia-ov-note .prose p::before")
    assert "--ia-sign-problem" in drawn(setup_css.SETUP_CSS, "#settings-file-line .prose p::before")["mask"]
    assert rule(view_enter.CSS, "#hand-note.is-part p:first-child:not(:last-child)::before")["mask-image"] == "var(--ia-sign-done)"
    for css, place in ((look.RULES_CSS, ".block.ia-answer .prose p::before"), (overview_css.OVERVIEW_CSS, ".block.ia-ov-note .prose p::before"),
                       (setup_css.SETUP_CSS, "#settings-file-line .prose p::before")):
        assert rule(css, place, FORCED) == {"forced-color-adjust": "none", "background": "CanvasText"}, place


def test_a_notice_of_the_page_library_has_a_sign_too():
    """What went wrong with a case, and what is to be known of a document without an order, are texts of the page library: they stood on
    the ground of a notice without the sign that every notice of the layout has, so that their colour alone said how serious they are."""
    for place in ("#review-case > .block.notice", "#review-place > .block.notice", "#review-gone"):
        assert "--ia-sign-attention" in drawn(view_case.CSS, f"{place}::before")["mask"]
        assert rule(view_case.CSS, place)["padding"] == "12px 14px 12px 44px", place
        assert rule(view_case.CSS, f"{place}::before", FORCED)["background"] == "CanvasText"
    assert "--ia-sign-done" in drawn(view_lists.CSS, "#pricelist-remember-note:has(p)::before")["mask"]
    assert rule(view_lists.CSS, "#pricelist-remember-note")["padding"] == "12px 14px 12px 44px"
    failed = rule(view_case.CSS, "#review-case:not(:has(#review-place)) > #review-failed::before")
    assert failed == {"background": "var(--ia-problem)", "mask-image": "var(--ia-sign-problem)"}


def test_every_fold_has_the_chevron_of_the_links():
    """The folds of a case and of the overview showed the solid triangle of the browser, those of the settings the chevron of the page."""
    for name in layout.FOLDS:
        assert rule(layout.PARTS_CSS, f".{name} > summary")["list-style"] == "none", name
        assert "--ia-sign-chevron" in drawn(layout.PARTS_CSS, f".{name} > summary::before")["mask"]
        assert rule(layout.PARTS_CSS, f".{name}[open] > summary::before") == {"rotate": "90deg"}
        assert rule(layout.PARTS_CSS, f".{name} > summary::before", FORCED)["background"] == "CanvasText"
    for source in ("case_view", "notes_view", "overview", "page", "point_facts", "point_help"):
        text = (HERE / f"{source}.py").read_text(encoding="utf-8")
        assert set(re.findall(r'<details class="([\w-]+)"', text)) - {"ia-point-fold"} <= set(layout.FOLDS), source     # "Uitleg", at the right of a point


def test_a_field_that_finds_rows_shows_what_it_is_for():
    """The three fields that leave the rows which hold what is typed (the changes to enter, the suppliers of the price lists and those of
    the settings) have the magnifier before their words; only one had it. The field of "Overzicht" has a press at its end, as it searches
    only when it is told to."""
    for css, field in ((view_rules.CSS, "#suppliers-search"), (view_lists.CSS, "#pricelist-search")):
        assert "--ia-sign-search" in drawn(css, f"{field}::before")["mask"], field
        assert rule(css, f"{field}::before")["z-index"] == "2", field              # the page library lays the ground of a field on layer 1
        assert rule(css, f"{field} input")["padding"] == "7px 11px 7px 33px"
    enter = rule(order_blocks_look.CSS, ".ia-enter-search > input")
    assert enter["border-radius"] == rule(overview_css.OVERVIEW_CSS, "#overview-find-text input")["border-radius"] == "var(--ia-radius-m)"
    assert rule(order_blocks_look.CSS, ".ia-enter-search > input:focus-visible")["border-color"] == "var(--ia-ring)"


def test_the_points_of_a_case_look_the_same_in_every_case():
    """A case with a sentence about all its points had no lines between them, every other case had one above each: the number of a point
    and the ground of its choice set it apart, so no case has them."""
    for place in ("#review-case .row.decision-row", ".case-shared p", "#review-case .ia-basis-note p"):
        assert "border-top" not in rule(view_case.CSS, place), place


def test_what_could_not_be_read_is_said_as_a_warning_in_every_view_of_the_overview():
    """That a folder could not be read and is not counted stood as a warning with its icon under one list, and as a quiet line under the
    figures and the cases found."""
    for source in ("activity", "supplier_figures", "finder"):
        text = (HERE / f"{source}.py").read_text(encoding="utf-8")
        assert re.search(r'-note tone-attention">\{(layout\.)?ICONS\["attention"\]\}<span>', text), source
    assert rule(overview_css.OVERVIEW_CSS, ".ia-fig-blocks > .ia-fig-note.tone-attention")["color"] == "var(--ia-attention)"


def test_a_table_ends_where_every_table_of_the_page_ends():
    """The table of a list reaches 10 px past the words above it, so that the text of its first column stands under them and its lines run
    on. The comparison of a price list stood 10 px to the right of its title, the folds round the two tables of figures cut the
    ends off, and the table of the files reached out at the left alone."""
    assert rule(view_lists.CSS, ".lists-frame")["margin"] == "6px -10px 0"
    assert rule(overview_css.OVERVIEW_CSS, ".ia-ov-frame")["margin"] == rule(overview_css.OVERVIEW_CSS, ".ia-fig-scroll")["margin"] == "0 -10px"
    for fold in ("#overview-activity-fold", "#overview-suppliers-fold"):                      # its frame cuts at the outer side of its padding
        found = rule(overview_css.OVERVIEW_CSS, fold)
        assert (found["width"], found["margin"], found["padding"]) == ("calc(100% + 20px)", "0 -10px", "0 10px"), fold
    assert rule(view_lists.CSS, "#files-list")["margin"] == "0 -10px"


def test_the_figures_of_the_suppliers_fit_a_small_laptop():
    """One long line in a cell ("Zonder aantal, niet geteld: 1") made its column so wide that the last column was cut off on a screen of
    1280 px. The lines of that column alone may wrap; the other figures and their short lines stay whole."""
    assert rule(overview_css.FIGURES_CSS, ".ia-fig-line")["white-space"] == "nowrap"
    assert rule(overview_css.FIGURES_CSS, ".ia-fig-sup td:nth-child(5) > .ia-fig-line")["white-space"] == "normal"
    assert supplier_figures.COLUMNS[4] == "prices"


def test_a_press_without_an_edge_ends_where_its_head_ends():
    for kind in ("quiet", "danger"):
        assert rule(layout.PARTS_CSS, f".ia-head .ia-acts > .is-{kind}:last-child")["margin-right"] == "-8px"


def test_a_link_under_the_head_of_a_price_list_has_the_weight_of_every_link():
    assert "font-weight" not in rule(view_lists.CSS, ".lists-facts .ia-go")


def test_the_line_under_bestand_toevoegen_leaves_the_kinds_to_the_drop_zone():
    """The kinds of file stand in the drop zone. With the reading of scans on, the line under the title listed them all once more."""
    for strings in STRINGS.values():
        for key in ("files_intro", "files_intro_export", "files_intro_pictures", "files_intro_export_pictures"):
            assert not re.search(r"pdf|png|jpeg|tiff|csv", strings[key], re.IGNORECASE) and len(strings[key]) < 140, key


def test_the_words_at_the_right_of_the_price_list_suppliers_have_one_weight():
    """"lijst staat klaar" stood in bold under a supplier, "geen lijst in 2026" and every word of the other lists do not: the colour and the
    word say it. The small text at the foot of the start page is as small as it was meant: the size of the tab was the stronger rule."""
    assert "font-weight" not in rule(view_lists.CSS, "#pricelist-suppliers .lists-ready")
    assert rule(view_lists.CSS, "#pricelist-record .prose p")["font-size"] == "13px"


def test_the_head_and_the_buttons_of_extra_functies_stand_where_those_of_every_section_stand():
    """The line under the title stood 4 px higher than in the other sections, and the two buttons beside a field stuck out over its edge."""
    assert rule(view_extras.CSS, "#extras-head h2")["margin-bottom"] == rule(layout.PARTS_CSS, ".ia-state")["margin"].split()[0] == "4px"
    for button in ("#extra-holidays", "#safety-trial"):
        assert rule(view_extras.CSS, f"#extras-rows {button}")["padding-inline"] == "13px", button


def test_the_panel_of_an_order_has_the_head_of_the_panel_of_a_supplier_and_shows_its_presses():
    """The two panels beside a list closed with a cross and with the word "Sluiten": now both have the word. The way to the suppliers stands
    in the line about the missing address, so that the presses at the foot of the panel are on a screen of 1366 by 768."""
    close, other = rule(overview_css.OVERVIEW_CSS, ".ia-ov-card .ia-ov-card-head .ia-ov-close"), rule(view_rules.CSS, "#supplier-form #supplier-form-close")
    assert (close["min-height"], close["padding"]) == (other["min-height"], other["padding"]) == ("28px", "3px 0")
    assert "display" not in rule(overview_css.OVERVIEW_CSS, ".ia-ov-noaddress .ia-go")


def test_the_cross_that_takes_a_chosen_file_away_can_be_hit():
    """The page library draws it 20 px square, on Bestanden, Prijslijst and in the set-ups of Exact; every press of the page is 24 px or more."""
    for css, place in ((view_lists.CSS, "#files-upload"), (view_lists.CSS, "#pricelist-export"), (view_lists.CSS, "#pricelist-list"),
                       (view_exact.CSS, "#settings-sections .exact-drop-place")):
        assert rule(css, f"{place} .icon-button") == {"min-width": "24px", "min-height": "24px"}, place


def test_a_step_that_is_done_stands_in_the_middle_of_its_line():
    """The tick and the link of the line stand in the middle; where the file read takes two lines, the name of the step stands beside them."""
    done = rule(view_lists.CSS, '#pricelist-stair .ia-stair-step[data-state="ok"] .ia-stair-done')
    assert (rule(layout.PARTS_CSS, ".ia-stair-line")["align-items"], done["align-items"]) == ("center", "center")


def test_a_link_in_a_line_and_the_way_back_can_be_hit():
    """24 px high, with the line they stand in as high as before: what the padding adds, the margin takes back."""
    back = rule(view_exact.CSS, "#settings-sections #exact-block .ia-exact-back")
    assert (back["min-height"], back["margin"], back["padding"]) == ("24px", "-2px 0 6px", "2px 0 2px 20px")        # the sign of 16 px and the gap of 4 of .ia-back
    assert [rule(layout.PARTS_CSS, ".ia-back")[name] for name in ("margin", "padding")] == ["-2px 0 6px", "2px 0"]        # the same height and room
    sign = drawn(view_exact.CSS, "#settings-sections #exact-block .ia-exact-back::before")
    assert "--ia-sign-chevron" in sign["mask"] and (sign["width"], sign["left"], sign["rotate"]) == ("16px", "0", "180deg")
    assert rule(view_exact.CSS, "#settings-sections #exact-block .ia-exact-back::before", FORCED)["background"] == "CanvasText"
    for css, place, line in ((view_settings.CSS, ".ia-say > .ia-go", 20), (view_exact.CSS, ".exact-counts li > .ia-go", 18)):
        link = rule(css, place)
        more = int(link["padding"].split("px")[0])
        assert link["margin"] == f"-{more}px 0" and line + 2 * more >= 24, place


def test_the_choices_above_the_supplier_figures_are_of_one_height():
    """The dates, the supplier and the button of one line: 32 px, the line of the list of suppliers included."""
    inside = [rule(overview_css.FIGURES_CSS, f"#overview-suppliers-supplier {part}")["min-height"] for part in (".wrap-inner", "input")]
    assert inside == ["30px", "30px"] and rule(overview_css.FIGURES_CSS, "#overview-suppliers-row > button")["min-height"] == "32px"


def test_a_notice_that_something_is_ready_has_the_icon_of_done():
    """The bare check belongs to a tick; a notice on the ground of done has the check in its circle, as layout.notice draws it."""
    waits = [Waiting("2026-12-20T10:00:00", "S04", "lijst 2027.xlsx", "2027-01-01", "ab", "copy", None)]
    ready = lists_view.ready_html(waits, False)
    assert ready.startswith(f'<div class="ia-notice tone-done lists-notices ia-both">{rows.ICONS["done"]}')
    assert layout.notice("done", "Klaar").startswith(f'<div class="ia-notice tone-done">{rows.ICONS["done"]}')


def test_a_part_of_a_tab_keeps_its_colours_in_every_look():
    """Each new look repeats the colours of the layout and the views in its root, where they weigh more than any rule outside it. A part whose rule
    was not repeated lost there from the plain rule of the layout that it changes: in glas the chosen row of Overzicht, on half a screen a
    button, had the grey ground and the edge of a row in a list. So all three groups are repeated, in the order of today's look."""
    inside = re.search(r"\{\n(.*)\n\}", looks.restated(look.ROUND3_CSS), re.S).group(1)
    for css, chosen in ((overview_css.OVERVIEW_CSS, '.ia-ov-rows .ia-item[aria-current="true"]'), (view_enter.CSS, '.ia-enter-views .ia-item[aria-current="true"]')):
        assert rule(inside, chosen)["background"] == rule(css, chosen)["background"], chosen
        assert "var(--ia-surface)" in rule(inside, chosen)["background"], chosen
    assert inside.index(".ia-ov-rows .ia-item[") < inside.index('\n  .ia-item[aria-current="true"]') and inside in looks.LOOK_CSS


def test_an_edge_that_a_small_window_changes_is_no_rule_outside_its_condition():
    """A new look repeats edges, grounds and corners outside @media only, where they win from those inside. The line left of the panel of an order
    is therefore drawn in the wide windows alone, as that of a supplier, and the corners of the two joined lines weigh more."""
    assert "border-left" not in rule(overview_css.OVERVIEW_CSS, ".ia-ov-card") and "border-left" not in rule(overview_css.OVERVIEW_CSS, ".ia-ov-card", NARROW)
    assert rule(overview_css.OVERVIEW_CSS, ".ia-ov-card", WIDE)["border-left-width"] == rule(view_rules.CSS, "#supplier-form", WIDE)["border-left-width"] == "1px"
    assert "border-radius" in rule(setup_css.SETUP_CSS, "#settings-file-line#settings-file-line:has(+ #settings-restore-row)", NARROW)


def test_a_box_that_opens_over_the_page_lies_above_the_names_of_its_fields():
    """The page library lays the name of a field on layer 4, and the foot of a case is on layer 5. The help box and the words behind a "?" were on
    layer 3: on half a screen "Een andere inkooporder" stood through the help box, and the foot of the case covered its link."""
    assert rule(view_case.CSS, "#review-close", "(max-width: 859.98px)")["z-index"] == "var(--layer-5)"
    assert rule(view_rules.CSS, ".ia-question-text")["z-index"] == "var(--layer-5)"
    assert rule(layout.SKELETON_CSS, "#page-head > #help-chip")["z-index"] == "calc(var(--layer-5) + 1)"      # the head comes before the tabs
