"""The look of the review page: one set of tokens for the whole page, each pair checked against the contrast formula of WCAG 2.x;
the gradio theme made of them (page_theme); the style rules the theme cannot set (PAGE_CSS); and the page's load script (PAGE_JS).
Text needs 4.5:1 against its ground; the edge of a control, a focus ring and a state mark need 3:1. The ratios beside the tokens
are those of that formula.

The page stays neutral and calm: a daylight grey ground on which workspace sections lie as 12 px white cards, a unified light
top bar (BAND, white chrome with a hairline rule below) holding the tool's name, a segmented language switch and calm pill tabs,
and one blue accent for the active tab, links, focus and the one primary action of a view. The four tones (TONES) appear only on
chips and lines that carry their word, so that a colour never says something alone: "attention" for what waits for the buyer
("Ter beoordeling", the approval banner, the notice of a failed case), "problem" for what went wrong ("Mislukt", the problems of
the assistant), "done" for what is finished ("Vanzelf afgesloten", "Door u afgesloten") and "waiting" for what waits for someone
else ("Wacht op leverancier", "Wacht op Copilot"). Each tone has the colour of its words, the tint of its ground and the colour of
its mark (a dot, a bar or an edge).

The type is the PC's own face (Segoe UI on Windows), at 13, 14, 15, 16, 19 and 20 px; corners are 6 px on compact copy buttons,
8 px on buttons, fields and notices, 12 px on workspace cards and full pills on status chips and tabs; a soft layered shadow
(CARD_SHADOW) lifts cards from the ground; and the only motion is a brief colour or shadow transition, 150 ms in and 120 ms out,
none at all where the PC asks for reduced motion. The theme copies each of its dark values from its light twin, so that a PC in
dark mode shows the same checked page.

The review command gives the theme, the style rules and the script to launch() (launch_options of aid/review/__main__.py), never
to gr.Blocks(), which warns about them in gradio 6.31; the Colab notebook launches the page with the page library's own look.
Nothing here names an address outside the PC: the theme is built in code and never named (gradio asks the Hub for a theme it does
not know by name), its fonts are names of fonts the PC has, so that no font file is fetched or served, and the style rules and the
script hold no address. The style rules name some class names of gradio 6.31.0 itself (aid/requirements.txt pins that version):
where a later version renames one, that part keeps the page library's own look.
"""
import json
from typing import NamedTuple

from aid.review.i18n import STRINGS

GROUND = "#F5F5F7"           # daylight canvas on which workspace cards rest; INK 16.29:1, MUTED 6.55:1, CONTROL 4.44:1
SURFACE = "#FFFFFF"          # cards, top chrome, fields, tables, document frames; INK 17.74:1
SURFACE_2 = "#EFEFF2"        # segmented control track, document backdrop, secondary hover; INK 15.86:1
TINT = "#FAFAFC"             # recessed disclosure bar, notices, table headers; INK 17.07:1, MUTED 6.86:1, CONTROL 4.64:1
INK = "#111827"              # primary text; 17.74:1 on SURFACE, 16.29:1 on GROUND
INK_HOVER = "#E8E8ED"        # tab hover pill on the light top bar; INK on it 14.77:1
MUTED = "#525866"            # help under a field, meta, column heads, inactive tabs; 7.13:1 on SURFACE, 6.55:1 on GROUND, 5.68:1 on LINE
CONTROL = "#6B7280"          # control edges and placeholders; 4.83:1 on SURFACE, 4.64:1 on TINT
LINE = "#E5E5EA"             # hairline dividers and card edges (decorative)
LINE_STRONG = "#D1D1D6"      # stronger rule under table heads (decorative)
ACCENT = "#0062D6"           # primary button with white text (5.65:1), active tab text, links, focus ring; 5.65:1 on SURFACE, 5.15:1 on ACCENT_TINT
ACCENT_HOVER = "#004EB0"     # primary button hover; white on it 7.73:1
ACCENT_TINT = "#EEF5FF"      # active tab pill and chosen option fill; INK 16.43:1, ACCENT 5.15:1
BAND = SURFACE               # unified light desktop top chrome bar; INK 17.74:1, MUTED 7.13:1, ACCENT 5.65:1
CARD_SHADOW = "0 1px 2px rgba(17, 24, 39, 0.04), 0 4px 12px rgba(17, 24, 39, 0.03)"     # soft layered shadow: decorative only


class Tone(NamedTuple):
    """A tone of a state: the colour of its words, the tint of its ground and the colour of its mark (a dot, a bar or an edge)."""
    text: str
    tint: str
    mark: str


TONES = {
    "attention": Tone("#92400E", "#FFFBEB", "#B45309"),    # the words 6.84:1 on the tint, the mark 4.84:1
    "problem": Tone("#991B1B", "#FEF2F2", "#B91C1C"),      # the words 7.60:1, the mark 5.91:1 on the tint and 6.47:1 on SURFACE
    "done": Tone("#166534", "#F0FDF4", "#15803D"),         # the words 6.81:1 on the tint and 7.13:1 on SURFACE, the mark 4.79:1
    "waiting": Tone("#374151", SURFACE_2, CONTROL),        # the words 9.10:1, the mark 4.21:1
}

# The PC's own fonts, by name only: Segoe UI on Windows, the system's own face elsewhere, so that no font file is fetched or served.
# The tables take the same face: gradio sets them in its monospace face otherwise. page_theme quotes a name with a space in it
# (gradio's Font) and leaves the others plain, since a browser reads a quoted "system-ui" as the name of a family.
FONTS = ("Segoe UI", "system-ui", "-apple-system", "Helvetica Neue", "Arial", "Noto Sans", "Liberation Sans", "sans-serif")
EASE = "cubic-bezier(.2,.8,.2,1)"      # the one ease of the page's motion, which is a change of colour only
_COLOUR = ("background-color", "border-color", "color")   # what a control changes on hover, in 120 ms on the way out (PAGE_CSS: in)


def page_theme(gr):
    """The theme of the page: gradio's Base (gr is gradio, which build_app and the review command import) with the PC's own fonts,
    the page's sizes and the tokens above, each in its place; then every dark value of the theme is its light twin, so that a PC in
    dark mode shows the same checked colours. A name that Base.set does not know raises."""
    sizes = gr.themes.sizes
    font = [gr.themes.Font(name) if " " in name else name for name in FONTS]
    problem = TONES["problem"]
    theme = gr.themes.Base(
        primary_hue=gr.themes.colors.slate, secondary_hue=gr.themes.colors.blue, neutral_hue=gr.themes.colors.slate,
        text_size=sizes.Size(name="text_aid", xxs="13px", xs="13px", sm="14px", md="16px", lg="20px", xl="24px", xxl="24px"),
        spacing_size=sizes.Size(name="spacing_aid", xxs="2px", xs="4px", sm="4px", md="8px", lg="8px", xl="12px", xxl="16px"),
        radius_size=sizes.Size(name="radius_aid", xxs="2px", xs="2px", sm="4px", md="6px", lg="8px", xl="8px", xxl="12px"),
        font=font, font_mono=font,
    ).set(
        body_background_fill=GROUND, background_fill_primary=SURFACE, background_fill_secondary=SURFACE_2,
        body_text_color=INK, body_text_color_subdued=MUTED, body_text_size="16px", body_text_weight="400",
        color_accent=ACCENT, color_accent_soft=ACCENT_TINT, border_color_accent=ACCENT, border_color_accent_subdued=ACCENT,
        border_color_primary=LINE,
        link_text_color=ACCENT, link_text_color_hover=ACCENT, link_text_color_visited=ACCENT, link_text_color_active=ACCENT,
        block_background_fill=SURFACE, block_border_color=LINE, block_border_width="1px", block_radius="12px", block_shadow="none",
        block_padding="12px 16px", block_title_text_color=INK, block_title_text_size="14px", block_title_text_weight="600",
        block_label_text_color=INK, block_label_text_size="14px", block_label_text_weight="600",
        block_label_background_fill=SURFACE, block_label_border_width="0px", block_label_shadow="none",
        block_info_text_color=MUTED, block_info_text_size="14px", block_info_text_weight="400",
        container_radius="12px", layout_gap="16px", form_gap_width="0px", panel_border_width="0px",
        section_header_text_size="16px", section_header_text_weight="600", prose_text_size="16px", prose_header_text_weight="600",
        input_background_fill=SURFACE, input_border_color=CONTROL, input_border_color_hover=MUTED, input_border_color_focus=ACCENT,
        input_border_width="1px", input_placeholder_color=CONTROL, input_radius="8px", input_shadow="none",
        input_shadow_focus=f"0 0 0 1px {ACCENT}", input_text_size="16px", input_padding="10px 12px",
        checkbox_border_color=CONTROL, checkbox_border_color_hover=MUTED, checkbox_border_color_focus=ACCENT,
        checkbox_border_color_selected=INK, checkbox_background_color_selected=INK, checkbox_border_radius="4px",
        checkbox_label_background_fill=SURFACE, checkbox_label_background_fill_hover=SURFACE_2,
        checkbox_label_background_fill_selected=ACCENT_TINT, checkbox_label_border_color=LINE_STRONG,
        checkbox_label_border_color_hover=CONTROL, checkbox_label_border_color_selected=ACCENT,
        checkbox_label_text_color=INK, checkbox_label_text_color_selected=INK, checkbox_label_text_size="16px",
        checkbox_label_padding="8px 12px", checkbox_label_gap="8px", checkbox_shadow="none",
        table_border_color=LINE, table_even_background_fill=SURFACE, table_odd_background_fill=SURFACE, table_radius="12px",
        table_row_focus=GROUND, table_text_color=INK, accordion_text_color=INK,
        button_border_width="1px", button_transition=", ".join(f"{part} 120ms {EASE}" for part in _COLOUR),
        button_transform_hover="none", button_transform_active="none",
        button_primary_background_fill=ACCENT, button_primary_background_fill_hover=ACCENT_HOVER, button_primary_border_color=ACCENT,
        button_primary_border_color_hover=ACCENT_HOVER, button_primary_text_color=SURFACE, button_primary_shadow="none",
        button_secondary_background_fill=SURFACE, button_secondary_background_fill_hover=SURFACE_2,
        button_secondary_border_color=CONTROL, button_secondary_border_color_hover=MUTED, button_secondary_text_color=INK,
        button_secondary_shadow="none",
        button_cancel_background_fill=SURFACE, button_cancel_background_fill_hover=problem.tint, button_cancel_border_color=problem.mark,
        button_cancel_border_color_hover=problem.text, button_cancel_text_color=problem.mark, button_cancel_text_color_hover=problem.text,
        button_large_padding="10px 20px", button_large_radius="8px", button_large_text_size="15px", button_large_text_weight="600",
        button_medium_padding="8px 16px", button_medium_radius="8px", button_medium_text_size="15px", button_medium_text_weight="600",
        button_small_padding="6px 12px", button_small_radius="8px", button_small_text_size="14px", button_small_text_weight="600",
        shadow_drop="none", shadow_drop_lg=f"0 0 0 1px {LINE_STRONG}", shadow_inset="none", shadow_spread="2px",
        error_background_fill=problem.tint, error_border_color=problem.mark, error_text_color=problem.text, error_icon_color=problem.mark,
        loader_color=ACCENT,
    )
    for name in [name for name in vars(theme) if name.endswith("_dark")]:       # light in dark mode too: the same checked values
        if hasattr(theme, light := name[:-len("_dark")]):
            setattr(theme, name, getattr(theme, light))
    return theme


_ATTENTION, _DONE, _PROBLEM = TONES["attention"], TONES["done"], TONES["problem"]
_CHIPS = "\n".join(f".chip.{name} {{ color: {tone.text}; background: {tone.tint}; }} .chip.{name}::before {{ background: {tone.mark}; }}"
                   for name, tone in TONES.items())

# The style rules the theme cannot set. The page library adds each rule a second time with .gradio-container.gradio-container-6-31-0
# .contain before it, which raises it above the library's own rules inside the page, and keeps only that second one inside @media:
# so a selector here does not begin with .gradio-container, except where it is about the container itself, and a comma stands
# between selectors only, never inside one. A class given to a component is written .block.<class>, because the library puts the
# class of a Markdown on its block and again on the text inside it. The figures line up where they are compared (tables, decision
# rows, the list of In Exact invoeren, chips and the fold), and nowhere else, since in the PC's fallback faces they spread the
# hyphens of a day ("16 - 11 - 2026").
from aid.review.setup_css import SETUP_CSS          # noqa: E402

PAGE_CSS = f"""
/* the container cuts off what overflows sideways, as the page library's own overflow: hidden does, but makes no box that scrolls,
   so that a bar can stay at the top of the window while a list under it scrolls (position: sticky) */
.gradio-container {{ overflow: clip; }}
.gradio-container {{ -webkit-font-smoothing: antialiased; text-rendering: optimizeLegibility; }}

/* focus: a ring of 2 px in the accent, 2 px off the control, at once; a field to type in and a dropdown show it by their own edge,
   2 px in the accent (the theme), since the ring of the field inside a dropdown would stand inside its box; a cell of a table keeps
   the page library's ring inside the cell, which the table's scrolling box would cut off outside it */
:focus-visible {{ outline: 2px solid {ACCENT}; outline-offset: 2px; transition: none; }}
textarea:focus-visible, input[type="text"]:focus-visible, input[type="number"]:focus-visible, [role="combobox"]:focus-visible {{ outline: none; }}
.table-container .body-cell:focus-visible {{ outline-offset: -2px; }}

/* headings: one h1, the tool's name in crisp ink on the light desktop top bar; an h2 for each section; an h3 inside a section;
   running text at 16/24 with help lines capped at 70 characters */
.prose h1 {{ font-size: 20px; line-height: 28px; font-weight: 600; margin: 0; color: {INK}; letter-spacing: -0.025em; }}
.prose h2 {{ font-size: 19px; line-height: 26px; font-weight: 600; margin: 16px 0 0; letter-spacing: -0.015em; }}
.prose h3 {{ font-size: 15px; line-height: 22px; font-weight: 600; margin: 8px 0 0; letter-spacing: -0.01em; }}
.prose strong {{ font-weight: 600; }}
.prose p {{ line-height: 24px; }}
.prose p, .prose li, .info-text {{ max-width: 70ch; }}

/* fields lie flat on the ground, each with its own edge as its only box: the page library puts neighbouring fields in one box
   (.form) whose gaps it paints in the line colour */
.form {{ background: none; border: 0; border-radius: 0; box-shadow: none; gap: 16px; overflow: visible; }}
.form > .block {{ background: none; padding: 0; }}

/* a dropdown has the edge of a field to type in, in the control colour, with its hover and its focus: the page library draws the box
   of a dropdown (the one that holds its inner row, .wrap-inner) in the line colour, which is never the only edge of a control */
.wrap:has(> .wrap-inner) {{ border-color: var(--input-border-color); }}
.wrap:has(> .wrap-inner):hover {{ border-color: var(--input-border-color-hover); }}
.wrap:has(> .wrap-inner):focus-within {{ border-color: var(--input-border-color-focus); }}
input[type="text"], input[type="number"], textarea, .wrap:has(> .wrap-inner) {{ box-shadow: 0 1px 2px rgba(17, 24, 39, 0.04); transition: border-color 120ms {EASE}, box-shadow 120ms {EASE}; }}
input[type="text"]:focus, input[type="number"]:focus, textarea:focus, .wrap:has(> .wrap-inner):focus-within {{ box-shadow: 0 0 0 3px {ACCENT_TINT}; }}

/* the unified light desktop top chrome: the tool's name in crisp ink on the left, a segmented language switch on SURFACE_2 on the
   right, and the page's navigation tabs integrated directly beneath with a full-width hairline divider */
#page-head {{ align-items: center; padding: 10px 0 4px; border-image: linear-gradient({BAND}, {BAND}) fill 0 // 100vmax 100vmax 16px; }}
#page-head > .form {{ flex: 0 0 auto; width: auto; min-width: 0; margin-left: auto; }}
.block.language-switch {{ flex: 0 0 auto; }}
.block.language-switch .wrap {{ flex-wrap: nowrap; gap: 2px; padding: 3px; background: {SURFACE_2}; border-radius: 999px; }}
.block.language-switch label {{ position: relative; gap: 0; padding: 4px 14px; font-size: 13px; line-height: 20px; font-weight: 500; color: {MUTED}; background: transparent; border: 0; border-radius: 999px; }}
.block.language-switch label:hover {{ color: {INK}; background: {INK_HOVER}; }}
.block.language-switch label.selected {{ background: {SURFACE}; color: {INK}; font-weight: 600; box-shadow: 0 1px 2px rgba(17, 24, 39, 0.10); }}
.block.language-switch input[type="radio"] {{ position: absolute; opacity: 0; width: 0; height: 0; margin: 0; padding: 0; pointer-events: none; }}
.block.language-switch label:has(input:focus-visible) {{ outline: 2px solid {ACCENT}; outline-offset: 2px; }}

/* the tabs: calm desktop pills on the light chrome bar; active tab in soft accent tint; settings sub-tabs as a clean segmented bar */
[role="tab"] {{ font-size: 15px; font-weight: 500; color: {MUTED}; }}
[role="tab"][aria-selected="true"] {{ color: {INK}; font-weight: 600; }}
[role="tab"][aria-selected="true"]::after {{ animation: none; }}
#settings-sections [role="tab"] {{ font-size: 14px; }}
.page-tabs > .tab-wrapper {{ height: auto; margin-top: -8px; padding: 4px 0 12px; border-bottom: 1px solid {LINE}; border-image: linear-gradient({BAND}, {BAND}) fill 0 // 0 100vmax; }}
.page-tabs > .tab-wrapper {{ box-shadow: -50vmax 1px 0 0 {LINE}, 50vmax 1px 0 0 {LINE}, 0 1px 0 0 {LINE}; }}
.page-tabs > .tab-wrapper > .tab-container {{ height: auto; gap: 4px; overflow: visible; }}
.page-tabs > .tab-wrapper > .tab-container::after {{ display: none; }}
.page-tabs > .tab-wrapper > .tab-container [role="tab"] {{ height: 34px; padding: 0 14px; border-radius: 999px; font-size: 14px; color: {MUTED}; }}
.page-tabs > .tab-wrapper > .tab-container [role="tab"]:hover:not([aria-selected="true"]) {{ background: {INK_HOVER}; color: {INK}; }}
.page-tabs > .tab-wrapper > .tab-container [role="tab"][aria-selected="true"] {{ background: {ACCENT_TINT}; color: {ACCENT}; font-weight: 600; }}
.page-tabs > .tab-wrapper > .tab-container [role="tab"][aria-selected="true"]::after {{ display: none; }}
.page-tabs > .tab-wrapper > .tab-container [role="tab"]:focus-visible, .page-tabs > .tab-wrapper > .overflow-menu > button:focus-visible {{ outline-color: {ACCENT}; }}
.page-tabs > .tab-wrapper > .overflow-menu > button {{ min-width: 44px; min-height: 34px; color: {INK}; background: {SURFACE}; border-color: {CONTROL}; border-radius: 999px; }}
.page-tabs > .tab-wrapper > .overflow-menu > button:hover {{ background: {SURFACE_2}; }}
.page-tabs > .tabitem {{ padding-top: 24px; }}

/* cards: workspace sections rest as crisp 12 px white sheets with soft layered shadows on the daylight canvas */
#review-strip-row, #review-case, #review-evidence, .form:has(> #hand-rows), #pricelist-body, .column:has(> #files-title), #settings-sections > .tabitem {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 12px; box-shadow: {CARD_SHADOW}; }}
#review-case, #review-evidence, #pricelist-body, .column:has(> #files-title) {{ padding: 28px 32px; }}
#settings-sections > .tabitem {{ padding: 12px 28px 28px; }}
.form:has(> #hand-rows) {{ padding: 14px 16px; }}
#review-case .prose h2, #review-evidence > .block .prose h2, #files-title .prose h2 {{ margin-top: 0; }}
#review-record {{ border-top: 1px solid {LINE}; padding-top: 16px; margin-top: 16px; }}

/* hover: a step of one tone (the theme), in 150 ms; the way back takes the theme's 120 ms */
button:hover, label:hover {{ transition-duration: 150ms; }}
button.primary:not(:disabled) {{ box-shadow: 0 1px 2px rgba(0, 98, 214, 0.24), inset 0 1px 0 rgba(255, 255, 255, 0.16); letter-spacing: -0.005em; }}
button.primary:hover:not(:disabled) {{ box-shadow: 0 2px 8px rgba(0, 98, 214, 0.30); }}
button.secondary:not(:disabled) {{ box-shadow: 0 1px 2px rgba(17, 24, 39, 0.05); letter-spacing: -0.005em; }}
button.secondary:hover:not(:disabled) {{ box-shadow: 0 1px 3px rgba(17, 24, 39, 0.10); }}

/* tables: cells at 14/20 in the page's face, heads in 600 and muted on the tint (with !important, as the page library's own rule
   of a head cell sets its ground so), a rule under each row and none between the columns, drawn as
   the inset shadow with which the page library also rings a chosen cell (a chosen cell keeps its ring); a head's words whole, as the
   page library sizes a table's columns to hold them in a page at least 1280 px wide, and in a narrower page (a zoom of 150 or 200
   percent) a head word that cannot fit its column broken, since the library's head cell cuts off what overflows it */
.table-container {{ --input-text-size: 14px; --line-md: 20px; font-variant-numeric: tabular-nums; }}
.table-container .header-cell {{ font-weight: 600; color: {MUTED}; background-color: {TINT} !important; }}
.table-container .header-cell:not(.focus) {{ box-shadow: inset 0 -1px 0 {LINE_STRONG}; }}
.table-container .body-cell:not(.cell-selected) {{ box-shadow: inset 0 -1px 0 {LINE}; }}
.table-container .cell-wrap {{ padding: 10px 12px; min-height: 40px; }}
.table-container .header-cell, .table-container .header-cell * {{ word-break: normal; overflow-wrap: normal; hyphens: none; }}
@media (max-width: 1279.98px) {{
  .table-container .header-cell, .table-container .header-cell * {{ overflow-wrap: break-word; }}
}}
.block.decision-what, .block.hand-rows, .chip, #review-all-table, #review-next-preview {{ font-variant-numeric: tabular-nums; }}

/* the two documents: each page on the second surface, the name above it as a plain label without the page library's chip and icon;
   each page at the full width of its column with its own height, not in the library's square cell, the pages one under the other
   in the gallery's own height, which scrolls (a click on a page still opens the library's larger view, which these rules leave) */
.block.doc-view .grid-container {{ grid-template-columns: 1fr; grid-template-rows: none; grid-auto-rows: auto; }}
.block.doc-view .thumbnail-lg {{ aspect-ratio: auto; height: auto; }}
.block.doc-view .thumbnail-lg > img {{ height: auto; object-fit: contain; }}
.block.doc-view .grid-wrap, .block.doc-view .gallery-container {{ background: {SURFACE_2}; border-radius: 8px; }}
.block.doc-view label[data-testid="block-label"] {{ position: static; background: none; border: 0; box-shadow: none; padding: 0 0 8px;
  font-size: 14px; line-height: 20px; font-weight: 600; color: {INK}; }}
.block.doc-view label[data-testid="block-label"] svg {{ display: none; }}

/* notices: calm recessed callouts on TINT; attention callouts in amber tint */
.block.notice, #pricelist-notice {{ background: {TINT}; border: 0; border-left: 4px solid {CONTROL}; border-radius: 6px; padding: 12px 16px; }}
.block.notice.attention {{ background: {_ATTENTION.tint}; border-left-color: {_ATTENTION.mark}; }}
.block.notice .prose {{ font-size: 15px; line-height: 22px; }}

/* answer lines at 16/24 right under their buttons; the note of a decision row at 14 px in 600, in the colour of done, and a refusal
   there (the class refused) in the colour of a problem */
.block.answer .prose {{ font-size: 16px; line-height: 24px; }}
.block.row-note .prose, .block.row-note .prose * {{ font-size: 14px; line-height: 20px; font-weight: 600; color: {_DONE.text}; }}
.block.row-note.refused .prose, .block.row-note.refused .prose * {{ color: {_PROBLEM.text}; }}

/* the one sentence in the place of an empty list or table, muted, so that it reads as the absence of rows and not as a message */
.block.empty-line .prose, .block.empty-line .prose * {{ color: {MUTED}; }}

/* Beoordelen: one unified status bar card holding both the status pills and the assistant action button, a quiet recessed
   disclosure row for the 7-day history, a clean case-picker command row, a centered idle card, and a centered post-close
   completion stage that replaces the duplicate pick card while the next waiting case is offered */
#review-strip-row {{ flex-wrap: nowrap; align-items: center; justify-content: space-between; gap: 16px; padding: 14px 20px; }}
#review-strip {{ flex: 1 1 0; width: auto; min-width: 0; }}
@media (max-width: 760px) {{
  #review-strip-row {{ flex-wrap: wrap; }}
  #review-strip {{ flex: 1 1 100%; }}
}}
#review-strip .html-container {{ padding: 0; }}
#review-strip .strip {{ display: flex; flex-direction: column; gap: 8px; padding: 0; background: none; border: 0; box-shadow: none; }}
#review-strip .chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
#review-strip .meta {{ font-size: 13px; line-height: 18px; color: {MUTED}; }}
#review-strip-action {{ flex: 0 0 auto; width: auto; align-self: center; white-space: nowrap; min-height: 36px; padding: 6px 16px; font-size: 13px; }}
.chip {{ display: inline-flex; align-items: center; gap: 6px; min-height: 24px; padding: 2px 10px; border-radius: 999px; font-size: 13px;
  line-height: 18px; font-weight: 600; letter-spacing: -0.005em; }}
.chip::before {{ content: ""; flex: none; width: 6px; height: 6px; border-radius: 3px; }}
{_CHIPS}
#review-all {{ background: {TINT}; border: 1px solid {LINE}; border-radius: 10px; box-shadow: none; transition: border-color 120ms {EASE}, background-color 120ms {EASE}; }}
#review-all:hover {{ border-color: {LINE_STRONG}; background: {SURFACE}; }}
#review-all > button {{ font-size: 14px; font-weight: 600; color: {MUTED}; }}
#review-all > button:hover {{ color: {INK}; }}
#review-all-table table {{ width: 100%; margin: 0; border: 0; border-collapse: collapse; font-size: 14px; line-height: 20px; }}
#review-all-table tr {{ border: 0; }}
#review-all-table th, #review-all-table td {{ text-align: left; vertical-align: top; padding: 10px 12px; border: 0; border-bottom: 1px solid {LINE};
  background: none; }}
#review-all-table th {{ font-weight: 600; color: {MUTED}; border-bottom-color: {LINE_STRONG}; background: {TINT}; }}
#review-all-table td:first-child {{ white-space: nowrap; }}
#review-all-table .empty {{ color: {MUTED}; }}
#review-picker-row {{ align-items: flex-end; gap: 12px; }}
#review-picker-row > button {{ flex: 0 0 auto; width: auto; min-width: 156px; white-space: nowrap; min-height: 44px; }}
#review-pick-row {{ flex-direction: column; align-items: center; justify-content: center; text-align: center; gap: 16px;
  background: {SURFACE}; border: 1px solid {LINE}; border-radius: 12px; box-shadow: {CARD_SHADOW}; padding: 40px 32px; }}
#review-pick-row > #review-pick {{ background: none; border: 0; border-left: 0; border-radius: 0; padding: 0; max-width: 520px; }}
#review-pick-row > #review-pick .prose p {{ margin: 0; font-size: 16px; line-height: 24px; color: {MUTED}; }}
#review-pick-row:has(~ #review-close #review-next:not(.hidden)) {{ display: none; }}
#review-answer-row:has(.prose p) {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 12px; box-shadow: {CARD_SHADOW}; padding: 16px 20px; }}
#review-answer-row:has(#review-next:not(.hidden)) {{ flex-direction: column; align-items: center; justify-content: center; text-align: center; gap: 18px;
  padding: 36px 32px; box-shadow: 0 1px 2px rgba(17, 24, 39, 0.05), 0 8px 24px rgba(17, 24, 39, 0.06); }}
#review-answer-text {{ flex: 0 1 auto; width: 100%; min-width: 0; gap: 12px; }}
#review-answer-row:has(#review-next:not(.hidden)) #review-answer-text {{ align-items: center; max-width: 680px; }}
#review-answer-text > .block:first-child .prose p {{ margin: 0; font-weight: 600; color: {INK}; }}
#review-answer-row:has(#review-next:not(.hidden)) #review-answer-text > .block:first-child {{ width: auto; flex: 0 0 auto; }}
#review-answer-row:has(#review-next:not(.hidden)) #review-answer-text > .block:first-child .prose p {{ display: inline-flex; align-items: center; gap: 8px;
  padding: 6px 14px; border-radius: 999px; background: {_DONE.tint}; color: {_DONE.text}; font-size: 15px; line-height: 20px; }}
#review-answer-row:has(#review-next:not(.hidden)) #review-answer-text > .block:first-child .prose p::before {{ content: ""; flex: none; width: 8px; height: 8px; border-radius: 999px; background: {_DONE.mark}; }}
#review-next-preview {{ width: 100%; max-width: 640px; margin: 0; }}
#review-next-preview .prose p {{ margin: 0; padding: 12px 20px; background: {TINT}; border: 1px solid {LINE}; border-radius: 10px;
  font-size: 14px; line-height: 20px; color: {MUTED}; }}

/* the decision rows: structured two-column review rows with crisp bold headings on the left and equal-width 2x2 decision cards
   on the right (collapsing cleanly to one column at 200 percent zoom) */
.row.decision-row {{ border-bottom: 1px solid {LINE}; padding: 20px 0; gap: 24px; align-items: start; }}
#review-case .row.decision-row:last-child {{ border-bottom: 0; padding-bottom: 0; }}
.block.decision-what .prose p {{ margin: 0 0 4px; }}
.block.decision-what .prose p:first-of-type {{ font-weight: 600; color: {INK}; letter-spacing: -0.01em; margin-bottom: 6px; }}
.block.decision-what .prose p:nth-of-type(2) {{ color: {INK}; margin-bottom: 8px; }}
.block.decision-what .prose p:nth-of-type(n+3) {{ font-size: 13px; line-height: 18px; color: {MUTED}; }}
.decision-row .wrap {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }}
.decision-row .wrap label {{ border-radius: 8px; padding: 10px 12px; font-size: 14px; line-height: 20px; font-weight: 500; }}
.row.decision-foot {{ align-items: center; gap: 12px; margin-top: 8px; }}
@media (max-width: 900px) {{
  .decision-row .wrap {{ grid-template-columns: 1fr; }}
}}

/* primary and action button sizing */
#review-close > button, #review-close > .row > button, #review-oldest, #review-next, #hand-actions .row > button, .form:has(> #hand-rows) + .row > button {{ flex: 0 0 auto; width: auto; min-width: 200px; }}
#files-give, #pricelist-file-prices, #pricelist-view, #pricelist-carry-out, #settings-sections button.primary, #settings-sections button.stop {{ flex: 0 0 auto; width: auto; min-width: 200px; align-self: flex-start; }}
/* "Lijst vernieuwen" beside the text of In Exact invoeren and of Bestanden: its column starts from the button's natural width, and
   the button keeps its words on one line at the right end of its column, also at a width of 683 px */
.column:has(> #hand-intro) + .column, .column:has(> #files-done) + .column {{ flex-basis: auto; }}
.column:has(> #hand-intro) + .column > button, #files-refresh {{ width: auto; min-width: 160px; white-space: nowrap; align-self: flex-end; }}
button.primary:disabled {{ background: {LINE}; border-color: {LINE}; color: {MUTED}; opacity: 1; }}
button.secondary:disabled {{ background: {SURFACE_2}; border-color: {LINE_STRONG}; color: {MUTED}; box-shadow: none; opacity: 1; cursor: not-allowed; }}

/* the drop zone of a file: a dashed edge in the control colour on white, softly tinted on hover */
#files-upload, #pricelist-export, #pricelist-list {{ border: 1px dashed {CONTROL}; border-radius: 12px; background: {SURFACE}; transition: border-color 120ms {EASE}, background-color 120ms {EASE}; }}
#files-upload:hover, #pricelist-export:hover, #pricelist-list:hover {{ background: {TINT}; border-color: {ACCENT}; }}

/* a button beside a field stands level with the field and not with its label and help line */
.row > .form ~ button {{ align-self: flex-end; }}

/* In Exact invoeren: sticky bar above the list so actions stay anchored without visual weight;
   collapse empty answer and copy-feedback slots so no blank band stands above the list */
#hand-actions {{ position: sticky; top: 0; z-index: 41; background: {GROUND}; gap: 0; padding: 8px 0; margin-bottom: -8px; }}
#hand-note:has(.prose p) {{ margin-top: 8px; }}
.block.hand-rows input, .hand-copy button {{ scroll-margin-top: 148px; }}

/* In Exact invoeren: behind each row its copy buttons, drawn by PAGE_JS */
.block.hand-rows .wrap label {{ font-size: 14px; line-height: 20px; }}
.block.hand-rows .wrap.hand-copies {{ display: grid; grid-template-columns: minmax(0, max-content) minmax(0, max-content); justify-content: start; align-items: center; gap: 8px 12px; padding-right: 4px; }}
.hand-copy {{ display: flex; flex-wrap: wrap; gap: 8px; }}
.hand-copy button {{ min-height: 32px; max-width: 100%; padding: 4px 12px; font-size: 14px; line-height: 20px; font-weight: 600; color: {INK}; background: {SURFACE}; border: 1px solid {CONTROL}; border-radius: 4px; cursor: pointer; text-align: left; overflow-wrap: break-word; }}
.hand-copy button:hover {{ background: {SURFACE_2}; border-color: {MUTED}; }}
.hand-copy button.copied {{ color: {_DONE.text}; background: {_DONE.tint}; border-color: {_DONE.mark}; }}
.hand-copy button.refused {{ color: {_PROBLEM.text}; background: {_PROBLEM.tint}; border-color: {_PROBLEM.mark}; }}
#hand-copy, #hand-copy .html-container {{ margin: 0; padding: 0; }}
#hand-copy-said {{ margin: 0; font-size: 14px; line-height: 20px; font-weight: 600; color: {_DONE.text}; }}
#hand-copy-said:not(:empty) {{ margin-top: 8px; }}
#hand-copy-said.refused {{ color: {_PROBLEM.text}; }}

/* Prijslijst: removal press and standing confirmation bar */
#pricelist-remove {{ flex: 0 0 auto; width: auto; }}
#pricelist-remove-confirm {{ align-items: center; background: {TINT}; border-left: 4px solid {CONTROL}; border-radius: 6px; padding: 12px 16px; }}

/* Prijslijst: the five fields of the columns of a price list align level on one line at desktop width, wrap cleanly when zoomed,
   keep their words clear of the dropdown's arrow, and end a long title with "..." */
#pricelist-columns-row > .form {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); align-items: end; gap: 12px; width: 100%; }}
#pricelist-columns-row > .form > .block {{ min-width: 0; }}
#pricelist-column-item_code input, #pricelist-column-price input, #pricelist-column-basis input, #pricelist-column-valid_from input, #pricelist-column-valid_to input {{ padding-right: 28px; text-overflow: ellipsis; }}
@media (max-width: 1024px) {{
  #pricelist-columns-row > .form {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}
@media (max-width: 560px) {{
  #pricelist-columns-row > .form {{ grid-template-columns: 1fr; }}
}}

/* short fields (a percentage, an amount, a number of days, a time) at most 16 rem wide */
.block.short-field textarea, .block.short-field input {{ max-width: 16rem; }}

/* no motion where the PC asks for less of it */
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ transition: none !important; animation: none !important; }}
}}
"""

# The settings redesign of 3 December 2026 (docs/superpowers/plans/2026-12-03-settings-redesign-build.md). Its new rules name
# colours, corners and the shadow only as the style variables below (var(--ia-...)), never as a value, so that a look of
# aid/review/looks.py restyles them by setting the variables on <html data-look="...">. Here they take today's tokens, which is the
# look "standaard": the rail of the settings tab is today's surface with today's ink, its chosen item in the accent tint with the
# accent as its mark. The tones are those of TONES: the colour of the words and the tint of the ground.
IA_TOKENS_CSS = f"""
:root {{
  --ia-ground: {GROUND};
  --ia-surface: {SURFACE};
  --ia-surface-2: {SURFACE_2};
  --ia-tint: {TINT};
  --ia-ink: {INK};
  --ia-muted: {MUTED};
  --ia-control: {CONTROL};
  --ia-line: {LINE};
  --ia-line-strong: {LINE_STRONG};
  --ia-accent: {ACCENT};
  --ia-accent-hover: {ACCENT_HOVER};
  --ia-accent-tint: {ACCENT_TINT};
  --ia-on-accent: {SURFACE};
  --ia-rail: {SURFACE};
  --ia-rail-ink: {INK};
  --ia-rail-muted: {MUTED};
  --ia-rail-active: {ACCENT_TINT};
  --ia-rail-mark: {ACCENT};
  --ia-ring: {ACCENT};
  --ia-done: {_DONE.text};
  --ia-done-tint: {_DONE.tint};
  --ia-attention: {_ATTENTION.text};
  --ia-attention-tint: {_ATTENTION.tint};
  --ia-problem: {_PROBLEM.text};
  --ia-problem-tint: {_PROBLEM.tint};
  --ia-waiting: {TONES["waiting"].text};
  --ia-waiting-tint: {TONES["waiting"].tint};
  --ia-radius-s: 6px;
  --ia-radius-m: 8px;
  --ia-radius-l: 12px;
  --ia-shadow: {CARD_SHADOW};
}}
"""

# The style rules of each lane of the build, one constant per lane, each written by that lane only and joined into PAGE_CSS below
# in this order. Five blank lines stand between two of them, so that two lanes at work at the same time change different lines.

# The bar: the tool's name, the page tabs as pills, the chip of the test mode and the language switch on one line of 56 px. The page
# tabs are the page library's own list, pulled up into the line of the head (#page-head) after the name, as wide as its tabs and at
# most the room between the name and the right end that the chip and the switch take (--ia-bar-right); below a window of 1280 px,
# where the page library holds the page to 1024 px and that room is too small, the list keeps a row of its own under the bar, as
# before. The rail: the settings tab's own gr.Tabs (settings-sections) as a grid of
# a column of 264 px (240 px under 1366 px) and the content, its tab list as that column, sticky while the section scrolls, its words
# (the title, the group headings, the count and the state words with their icons) generated content whose values the hidden style
# element of the head gives (settings-rail-style, aid/review/rail.py); under 1100 px, and so at a zoom of 200 percent, the rail is
# one row of tabs above the content, in a box of little padding, that scrolls sideways when the tabs do not fit, and the page tabs
# are narrower pills with less room under them; below 1280 px the page tabs stay one row too, scrolling sideways when they do not
# fit (with 3 px inside the list for the focus ring), so that at 200 percent the first screen of a section shows its content. The fields of a section stand at most 760 px wide. Every colour, corner and shadow is a style
# variable; a look may set --ia-rail-<tone> for the state words on a dark rail. The rules of the page library that the rail undoes
# (the tab list as a row, the underline of the chosen tab, the measuring copies of the list) name class names of gradio 6.31.0.
# lane of Task 2, the frame and the rail: the bar, the page tabs as pills, the settings tab as a rail beside its content
RAIL_CSS = """
#page-head { height: 56px; padding: 0; gap: 12px; flex-wrap: nowrap; border-image: linear-gradient(var(--ia-surface), var(--ia-surface)) fill 0 // 100vmax 100vmax 0; box-shadow: 0 1px 0 0 var(--ia-line), -50vmax 1px 0 0 var(--ia-line), 50vmax 1px 0 0 var(--ia-line); }
#page-head > .block.page-title { flex: 1 1 auto; width: auto; min-width: 176px; }
#page-head > .form { margin-left: 0; }
#test-mode-chip { flex: 0 0 auto; width: auto; align-self: center; }
.ia-chip { display: inline-flex; align-items: center; gap: 6px; min-height: 28px; padding: 2px 12px; border-radius: 999px; font-size: 13px; line-height: 18px; font-weight: 600; white-space: nowrap; }
.ia-chip.tone-attention { color: var(--ia-attention); background: var(--ia-attention-tint); box-shadow: inset 0 0 0 1px var(--ia-attention); }
.page-tabs { --ia-bar-name: 192px; --ia-bar-right: 340px; }
@media (min-width: 1500px) { .page-tabs { --ia-bar-right: 448px; } }
@media (min-width: 1600px) { .page-tabs { --ia-bar-right: 622px; } }
.page-tabs > .tab-wrapper { position: relative; z-index: 2; height: 56px; width: max-content; max-width: calc(100% - var(--ia-bar-name) - var(--ia-bar-right)); margin: calc(-56px - var(--layout-gap)) 0 0 var(--ia-bar-name); padding: 0; border-bottom: 0; border-image: none; box-shadow: none; }
.page-tabs > .tab-wrapper > .tab-container { height: 56px; align-items: center; flex-wrap: nowrap; background: none; }
@media (max-width: 1279.98px) {
  .page-tabs > .tab-wrapper { height: auto; width: auto; max-width: none; margin: 0; padding: 0 0 8px; }
  .page-tabs > .tab-wrapper > .tab-container { height: auto; flex-wrap: nowrap; overflow-x: auto; margin: -3px; padding: 3px; scrollbar-width: thin; }
  .page-tabs > .tab-wrapper > .tab-container [role="tab"] { flex: none; }
}

#settings-sections { display: grid; grid-template-columns: 264px minmax(0, 1fr); gap: 0 32px; align-items: start; }
#settings-sections > .tab-wrapper { grid-column: 1; grid-row: 1; position: sticky; top: 16px; height: auto; max-height: calc(100vh - 32px); overflow-y: auto; padding: 16px 12px; background: var(--ia-rail); border: 1px solid var(--ia-line); border-radius: var(--ia-radius-l); box-shadow: var(--ia-shadow); }
#settings-sections > .tabitem { grid-column: 2; grid-row: 1; min-width: 0; }
#settings-sections > .tabitem .form { max-width: 760px; }
#settings-sections > .tab-wrapper > .tab-container { flex-direction: column; flex-wrap: nowrap; align-items: stretch; height: auto; gap: 2px; overflow: visible; background: none; }
#settings-sections > .tab-wrapper > .tab-container::after { display: none; }
#settings-sections > .tab-wrapper > .tab-container.visually-hidden { display: none; }
#settings-sections > .tab-wrapper > [role="tablist"]::before { content: var(--ia-rail-title) / ""; display: block; padding: 0 12px 8px; font-size: 17px; line-height: 24px; font-weight: 600; color: var(--ia-rail-ink); }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"] { position: relative; display: block; width: 100%; height: auto; min-height: 40px; margin: 0; padding: 9px 12px; text-align: left; white-space: normal; font-size: 15px; line-height: 22px; font-weight: 500; color: var(--ia-rail-ink); background: transparent; border: 0; border-radius: var(--ia-radius-m); overflow: visible; }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]:hover:not([aria-selected="true"]) { background: color-mix(in srgb, var(--ia-rail-ink) 7%, transparent); }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"][aria-selected="true"] { font-weight: 600; color: var(--ia-rail-ink); background: linear-gradient(var(--ia-rail-mark), var(--ia-rail-mark)) 0 50% / 3px 20px no-repeat, var(--ia-rail-active); }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 0; }
#settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="regels"], #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="koppelingen"], #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="assistent"] { margin-top: 30px; }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]::before { content: var(--ia-rail-group) / ""; position: absolute; left: 12px; bottom: calc(100% + 4px); font-size: 13px; line-height: 18px; font-weight: 500; color: var(--ia-rail-muted); pointer-events: none; }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]::after { content: var(--ia-rail-state); display: block; position: static; width: auto; height: auto; margin: 2px 0 0; padding: 0 0 0 22px; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-rail-tone); background: linear-gradient(currentColor, currentColor) 0 50% / 16px 16px no-repeat; mask: var(--ia-rail-icon) 0 50% / 16px 16px no-repeat, linear-gradient(currentColor, currentColor) 20px 0 / 100% 100% no-repeat; animation: none; transform: none; }
#settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="leveranciers"]::after { content: var(--ia-rail-count); position: absolute; top: 9px; right: 12px; bottom: auto; left: auto; margin: 0; padding: 0; font-size: 14px; line-height: 22px; font-weight: 500; font-variant-numeric: tabular-nums; color: var(--ia-rail-muted); background: none; mask: none; }
@media (max-width: 1365.98px) {
  #settings-sections { grid-template-columns: 240px minmax(0, 1fr); gap: 0 24px; }
}
@media (max-width: 1099.98px) {
  #settings-sections { grid-template-columns: minmax(0, 1fr); gap: 8px; }
  #settings-sections > .tab-wrapper { position: static; max-height: none; margin: 0; padding: 4px; overflow-x: auto; scrollbar-width: thin; }
  #settings-sections > .tabitem { grid-column: 1; grid-row: 2; }
  #settings-sections > .tab-wrapper > [role="tablist"] { flex-direction: row; flex-wrap: nowrap; }
  #settings-sections > .tab-wrapper > [role="tablist"]::before { display: none; }
  #settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"] { flex: none; width: auto; min-height: 0; padding: 6px 12px; white-space: nowrap; }
  #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="regels"], #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="koppelingen"], #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="assistent"] { margin-top: 0; }
  #settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]::before { display: none; }
  #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="leveranciers"]::after { position: static; display: inline; padding-left: 8px; }
  .page-tabs > .tab-wrapper > .tab-container [role="tab"] { padding: 0 10px; }
  .page-tabs > .tabitem { padding-top: 12px; }
}
"""





# The section "Uw regels" (Task 3): each field a form row (ia-row), its label and its short help line at the left (the page library's
# help of a field, styled as ia-help, the class of a short help line that later sections write themselves) and the field at the
# right, a number or a time in a narrow field (ia-row-narrow) with its unit after it (ia-unit, its word by ia-unit-<unit>), and
# today's full help folded under it in a <details> (ia-more, in its own block ia-more-block) that holds both languages, of which the
# root's is shown; a changed field marked "Gewijzigd, nog niet opgeslagen" with a dot, a refused one "Niet opgeslagen" with its edge
# in the colour of a problem and the words of its problem (ia-problem-<kind>) under it, both in the field's own column right under
# its box; the save bar (ia-savebar) at the foot of the section, in view while the section scrolls, with the count of the changes,
# the answer of the save with the icon of its tone (a long answer scrolls within a height of its own), "Ongedaan maken" and the save.
# While the section is shown, the page keeps room above the bar when it scrolls the focus into view (scroll-padding-bottom of the
# root, of the bar's tallest height but at most 30 percent of the window), so that the bar never hides what the Tab key reaches; in
# a narrow or low window, and so at 200 percent zoom, the bar stays at the foot of the window, lower: less padding, smaller buttons,
# the save button at its own width, and the old and the new value of one change left out. The root's rule is not in an @media rule, since the page library puts its own
# prefix before the rules inside one. The words of the marks, the problems and the units are strings of the root in the page's
# language, which the load script names on <html>: Dutch unless English is chosen.
# The page library draws a text field as a label holding its name, its help and its box (in an input-container), and a choice as a
# fieldset holding the same; both are laid out as a grid, which names class names of gradio 6.31.0. A tick (the two switches of P26)
# is a checkbox-container with its name in a label-text, and its help under it: its name is set in the weight of the other rules'
# names, and a changed tick carries the mark "Gewijzigd, nog niet opgeslagen" after its name.
_RULE_UNIT_NAMES = ("percent", "euro", "days", "cases", "working-days")
_RULE_PROBLEMS = ("percent", "amount", "decimals", "days", "cases", "wait", "digest", "time", "address", "addresses", "name", "language")


def _rules_words(language: str) -> str:
    from aid.review.rail import css_string          # the escaping of the rail's words; it imports nothing of this module
    words = STRINGS[language]
    names = ({"changed": "rules_changed", "refused": "rules_refused"} | {f"unit-{unit}": f"rules_unit:{unit}" for unit in _RULE_UNIT_NAMES}
             | {f"problem-{kind}": f"settings_problem:{kind}" for kind in _RULE_PROBLEMS})
    return " ".join(f"--ia-rules-{name}: {css_string(words[key])};" for name, key in names.items())


_RULES_UNITS_CSS = "\n".join(f".block.ia-unit-{unit} {{ --ia-unit: var(--ia-rules-unit-{unit}); }}" for unit in _RULE_UNIT_NAMES)
_RULES_PROBLEMS_CSS = "\n".join(f".block.ia-problem-{kind} {{ --ia-problem-words: var(--ia-rules-problem-{kind}); }}" for kind in _RULE_PROBLEMS)
_RULES_MARK = ("order: 2; flex: 0 0 auto; width: max-content; max-width: var(--ia-under); margin-top: 6px; padding: 1px 8px 1px 22px; "
               "border-radius: var(--ia-radius-s); font-size: 13px; line-height: 20px; font-weight: 500; color: var(--ia-ink);")


# lane of Task 3, Uw regels: the form rows, the short help lines, the save bar and the marks of a changed or refused field
RULES_CSS = f"""
:root {{ --ia-savebar-room: 208px; {_rules_words("nl")} }}
:root[lang="en"] {{ {_rules_words("en")} }}
{_RULES_UNITS_CSS}
{_RULES_PROBLEMS_CSS}
.block.ia-row {{ max-width: 760px; padding: 12px 0 2px; background: none; border: 0; border-radius: 0; box-shadow: none; }}
.block.ia-row > label.container {{ --ia-under: 312px; display: grid; grid-template-columns: minmax(0, 1fr) 312px; grid-template-rows: auto 1fr; column-gap: 24px; align-items: start; }}
.block.ia-row.ia-row-narrow > label.container {{ --ia-under: 244px; grid-template-columns: minmax(0, 1fr) 96px 136px; column-gap: 12px; }}
.block.ia-row > label.container > [data-testid="block-info"] {{ grid-column: 1; grid-row: 1; margin: 0; }}
.block.ia-row > label.container > .info-text {{ grid-column: 1; grid-row: 2; }}
.block.ia-row .info-text, .ia-help {{ margin: 2px 0 0; color: var(--ia-muted); }}
.block.ia-row > label.container > .input-container {{ grid-column: 2; grid-row: 1 / span 2; flex-wrap: wrap; align-content: flex-start; }}
.block.ia-row > label.container > .input-container > textarea {{ flex: 1 0 100%; }}
.block.ia-row.ia-row-narrow textarea {{ text-align: right; }}
.block.ia-row.ia-unit > label.container::after {{ content: var(--ia-unit, none); grid-column: 3; grid-row: 1 / span 2; align-self: start; padding-top: 10px; font-size: 15px; line-height: 22px; color: var(--ia-muted); }}
fieldset.block.ia-row {{ --ia-under: 312px; display: grid; grid-template-columns: minmax(0, 1fr) 312px; grid-template-rows: auto auto 1fr; column-gap: 24px; align-items: start; }}
fieldset.block.ia-row > [data-testid="block-info"] {{ grid-column: 1; grid-row: 1; margin: 0; }}
fieldset.block.ia-row > .info-text {{ grid-column: 1; grid-row: 2 / span 2; }}
fieldset.block.ia-row > .wrap {{ grid-column: 2; grid-row: 1 / span 2; }}
.block.ia-row.ia-changed {{ --input-border-color: var(--ia-attention); }}
.block.ia-row.ia-refused {{ --input-border-color: var(--ia-problem); --input-border-color-hover: var(--ia-problem); }}
.block.ia-row.ia-refused textarea {{ box-shadow: 0 0 0 1px var(--ia-problem); }}
.block.ia-row.ia-changed > label.container > .input-container::before {{ content: var(--ia-rules-changed); {_RULES_MARK} background: radial-gradient(circle at 11px 50%, var(--ia-attention) 0 4px, transparent 4.5px), var(--ia-attention-tint); }}
.block.ia-row.ia-refused > label.container > .input-container::before {{ content: var(--ia-rules-refused); {_RULES_MARK} background: radial-gradient(circle at 11px 50%, var(--ia-problem) 0 4px, transparent 4.5px), var(--ia-problem-tint); }}
.block.ia-row.ia-refused > label.container > .input-container::after {{ content: var(--ia-problem-words, none); order: 3; flex: 0 0 var(--ia-under); width: var(--ia-under); margin-top: 4px; font-size: 14px; line-height: 20px; font-weight: 500; color: var(--ia-problem); }}
fieldset.block.ia-row.ia-changed::before {{ content: var(--ia-rules-changed); grid-column: 2; grid-row: 3; justify-self: start; {_RULES_MARK} background: radial-gradient(circle at 11px 50%, var(--ia-attention) 0 4px, transparent 4.5px), var(--ia-attention-tint); }}
.block.ia-row > label.checkbox-container {{ align-items: flex-start; }}
.block.ia-row > label.checkbox-container > .label-text {{ font-weight: 600; color: var(--ia-ink); }}
.block.ia-row.ia-changed > label.checkbox-container::after {{ content: var(--ia-rules-changed); display: inline-block; margin-left: 12px; {_RULES_MARK} margin-top: 0; background: radial-gradient(circle at 11px 50%, var(--ia-attention) 0 4px, transparent 4.5px), var(--ia-attention-tint); }}
fieldset.block.ia-row.ia-refused::before {{ content: var(--ia-rules-refused); grid-column: 2; grid-row: 3; justify-self: start; {_RULES_MARK} background: radial-gradient(circle at 11px 50%, var(--ia-problem) 0 4px, transparent 4.5px), var(--ia-problem-tint); }}
.block.ia-more-block {{ max-width: 760px; margin-top: calc(-1 * var(--layout-gap)); padding: 2px 0 12px; border: 0; border-bottom: 1px solid var(--ia-line); border-radius: 0; }}
.block.ia-more-block .html-container, #rules-savebar .html-container {{ padding: 0; }}
:root[lang="en"] .ia-more [lang="nl"], :root:not([lang="en"]) .ia-more [lang="en"] {{ display: none; }}
.ia-more summary {{ display: inline-flex; align-items: center; gap: 4px; padding: 2px 4px 2px 0; list-style: none; cursor: pointer; font-size: 14px; line-height: 20px; font-weight: 500; color: var(--ia-ring); border-radius: var(--ia-radius-s); }}
.ia-more summary::-webkit-details-marker {{ display: none; }}
.ia-more summary:focus-visible {{ outline: 2px solid var(--ia-ring); outline-offset: 2px; }}
.ia-more summary .ia-icon {{ flex: none; transition: transform 120ms {EASE}; }}
.ia-more[open] summary .ia-icon {{ transform: rotate(90deg); }}
.ia-more p {{ max-width: 60ch; margin: 6px 0 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }}
:root:has(#rules-savebar):not(:has([style*="display: none"] #rules-savebar)) {{ scroll-padding-bottom: min(var(--ia-savebar-room), 30vh); }}
.ia-savebar {{ position: sticky; bottom: 0; z-index: var(--layer-5); flex-wrap: wrap; align-items: center; gap: 8px 16px; margin: 8px -28px -28px; padding: 12px 28px; width: auto; background: var(--ia-surface); border-top: 1px solid var(--ia-line); border-radius: 0 0 var(--ia-radius-l) var(--ia-radius-l); }}
#settings-sections .ia-savebar > button {{ flex: 0 0 auto; align-self: center; min-width: 0; }}
#settings-sections .ia-savebar > button.primary {{ min-width: 200px; }}
.ia-changes {{ display: flex; flex-direction: column; gap: 2px; }}
.ia-changes-count {{ display: inline-flex; align-items: center; gap: 8px; font-size: 15px; line-height: 22px; font-weight: 600; color: var(--ia-ink); }}
.ia-changes-count::before {{ content: ""; flex: none; width: 10px; height: 10px; border-radius: 999px; background: var(--ia-attention); }}
.ia-changes-detail {{ padding-left: 18px; font-size: 14px; line-height: 20px; color: var(--ia-muted); overflow-wrap: break-word; }}
.block.ia-answer {{ max-height: 76px; overflow-y: auto; }}
.block.ia-answer .prose p {{ display: flex; align-items: flex-start; gap: 8px; margin: 0; }}
.block.ia-answer.tone-done .prose p::before, .block.ia-answer.tone-info .prose p::before, .block.ia-answer.tone-problem .prose p::before {{ flex: none; width: 18px; height: 18px; margin-top: 3px; border-radius: 999px; font-size: 12px; line-height: 18px; font-weight: 700; text-align: center; color: var(--ia-surface); }}
.block.ia-answer.tone-done .prose p::before {{ content: "\\2713"; background: var(--ia-done); }}
.block.ia-answer.tone-info .prose p::before {{ content: "i"; background: var(--ia-muted); }}
.block.ia-answer.tone-problem .prose p::before {{ content: "!"; background: var(--ia-problem); }}
@media (max-height: 719.98px) {{
  .block.ia-answer {{ max-height: 50px; }}
}}
@media (max-width: 1099.98px), (max-height: 599.98px) {{
  .ia-savebar {{ gap: 4px 8px; padding: 8px 28px; }}
  #settings-sections .ia-savebar > button {{ min-height: 36px; padding: 6px 12px; }}
  #settings-sections .ia-savebar > button.primary {{ min-width: 0; }}
  .ia-changes-detail {{ display: none; }}
}}
"""





# The head of the section "Leveranciers" holds the help line and "Leverancier toevoegen" at its right; below it the search with its
# count and the table (suppliers-list) stand beside the form of one supplier (supplier-form), one column that stays in view while a
# long table scrolls, and that goes below the table where the window has no room for both (at 200 percent). The table of today and
# the page's dropdown are kept as the carriers of what the handlers of today show, and hidden (ia-hidden-carrier). The table of HTML
# (aid/review/page.py, suppliers_table_html): hairlines, a tinted head, rows of 36 px, the chosen row in the accent tint, a muted
# word for what is missing; the question before a removal in the tint of the problem tone with its edge. The table keeps the width
# of its column (its columns are laid out by its head: the lead time and the two ticks at widths that hold their heads on two lines,
# the name a share of the rest, the address the remainder), so that a long name or address wraps in its own column, a word wrapped
# before it is broken, and no column goes behind a scroll bar. Colours, corners and shadows are style variables only.
# lane of Task 4, Leveranciers: the table of the suppliers, its search and the question before a removal
SUPPLIERS_CSS = """
#suppliers-head { align-items: flex-start; gap: 16px; flex-wrap: nowrap; }
#suppliers-head > .column { min-width: 0; }
#suppliers-add { flex: 0 0 auto; width: auto; min-width: 0; align-self: flex-start; white-space: nowrap; }
#suppliers-body { gap: 24px; align-items: flex-start; flex-wrap: wrap; }
#suppliers-list { flex: 1 1 480px; min-width: 0; gap: 12px; }
#supplier-form { flex: 0 1 288px; min-width: 260px; gap: 12px; position: sticky; top: 16px; }
#supplier-form > .form { max-width: none; }
#suppliers-tools { justify-content: flex-start; align-items: center; gap: 8px 16px; flex-wrap: wrap; }
#suppliers-search { flex: 0 1 272px; min-width: 200px; }
#suppliers-count { flex: 1 1 200px; width: auto; min-width: 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
#settings-sections .ia-hidden-carrier { display: none; }
#suppliers-table .html-container, #suppliers-count .html-container, #supplier-form-title .html-container, #supplier-remove-question .html-container { padding: 0; }
.ia-suppliers-scroll { overflow-x: auto; }
.ia-suppliers { width: 100%; table-layout: fixed; border-collapse: collapse; font-size: 14px; line-height: 20px; font-variant-numeric: tabular-nums; color: var(--ia-ink); }
.ia-suppliers th { text-align: left; vertical-align: bottom; padding: 6px 8px; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-muted); background: var(--ia-tint); border-top: 1px solid var(--ia-line-strong); border-bottom: 1px solid var(--ia-line-strong); }
.ia-suppliers td { height: 36px; padding: 8px; vertical-align: middle; border-bottom: 1px solid var(--ia-line); }
.ia-suppliers th, .ia-suppliers td { overflow-wrap: break-word; }
.ia-suppliers th.ia-col-name { width: 22%; }
.ia-suppliers th.ia-col-lead { width: 88px; }
.ia-suppliers th.ia-col-review { width: 64px; }
.ia-suppliers th.ia-col-off { width: 108px; }
.ia-suppliers th.ia-col-language { width: 104px; }
.ia-suppliers-rules { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 8px; margin-top: 4px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-suppliers-rules .ia-suppliers-yes { color: var(--ia-muted); }
.ia-suppliers .ia-num { text-align: right; }
.ia-suppliers tbody tr { cursor: pointer; }
.ia-suppliers tbody tr:hover { background: color-mix(in srgb, var(--ia-ink) 5%, transparent); }
.ia-suppliers tbody tr.is-chosen { background: var(--ia-accent-tint); }
.ia-suppliers-name button { all: unset; max-width: 100%; cursor: pointer; font-weight: 500; color: var(--ia-ink); border-radius: var(--ia-radius-s); }
.ia-suppliers-name button:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.ia-suppliers tr.is-chosen .ia-suppliers-name button { font-weight: 600; }
.ia-suppliers .ia-icon { display: inline-block; flex: none; vertical-align: -3px; }
.ia-suppliers .ia-icon-chevron { margin-left: 4px; color: var(--ia-muted); }
.ia-suppliers .ia-unit { color: var(--ia-muted); }
.ia-suppliers .ia-days { white-space: nowrap; }
.ia-suppliers-none .ia-icon { display: inline-block; flex: none; margin-top: 2px; }
.ia-suppliers-none { display: inline-flex; align-items: flex-start; gap: 6px; vertical-align: top; color: var(--ia-muted); }
.ia-suppliers .ia-num .ia-suppliers-none { justify-content: flex-end; }
.ia-suppliers-yes { display: inline-flex; align-items: center; gap: 4px; vertical-align: top; color: var(--ia-ink); }
.ia-suppliers-yes .ia-icon { color: var(--ia-done); }
.ia-suppliers-none-found { margin: 8px 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
#supplier-form-title .ia-supplier-title { margin: 0; padding: 0 0 8px; font-size: 17px; line-height: 24px; font-weight: 600; color: var(--ia-ink); border-bottom: 1px solid var(--ia-line); overflow-wrap: break-word; }
#supplier-form .ia-supplier-lead input, #supplier-form .ia-supplier-lead textarea { max-width: 96px; }
#supplier-remove-ask { flex: 0 0 auto; width: auto; min-width: 0; align-self: flex-start; padding-left: 0; padding-right: 0; color: var(--ia-problem); background: transparent; border-color: transparent; box-shadow: none; }
#supplier-remove-ask:hover { text-decoration: underline; }
#supplier-remove-ask:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
#supplier-remove-confirm { flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 12px; background: var(--ia-problem-tint); border: 1px solid var(--ia-problem); border-radius: var(--ia-radius-m); }
#supplier-remove-question { flex: 1 1 100%; overflow-wrap: break-word; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
#supplier-remove-question p { margin: 0; }
#supplier-remove-confirm > button, #supplier-remove-confirm > button.stop { flex: 0 0 auto; width: auto; min-width: 0; }
"""





# The section "Postvak en AI" (aid/review/page.py, plan of 3 December 2026, Task 5): the three status rows on top (mailbox-status) as
# ruled rows of a label, the state's icon and word with its detail under it, and the action at the right; the five steps as folds
# between hairlines, no card boxes, each label led by the mark of its class beside its words: a check (ia-step-done), "!" (ia-step-
# attention), a cross (ia-step-problem, as the circle with a cross of a status row of a problem) or "i" (ia-step-info, a step that the
# watched folder does not need); "Postvak opslaan" in a save bar under step 4 that stays in view while steps 1 to 4 scroll, with room
# kept above it for the focus as under the bar of "Uw regels" (the root's rule stands outside any @media rule, for the reason given
# there); the tick box of template_first and the code of the browser extension as form rows. In a window below 900 px (a narrow
# window, or 200 percent zoom) a status row stands as one column. Colours, corners and shadows are style variables only.
# lane of Task 5, Postvak en AI: the status rows and the folded steps
MAILBOX_CSS = """
#mailbox-status { max-width: 760px; margin-top: 4px; }
#mailbox-status .html-container { padding: 0; }
#mailbox-status .ia-status-rows { border-top: 1px solid var(--ia-line-strong); }
#mailbox-status .ia-status-row { display: grid; grid-template-columns: 168px minmax(0, 1fr) auto; column-gap: 16px; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--ia-line); font-size: 15px; line-height: 22px; color: var(--ia-ink); }
#mailbox-status .ia-status-label { grid-column: 1; grid-row: 1 / span 2; font-weight: 600; }
#mailbox-status .ia-status-state { grid-column: 2; grid-row: 1; display: inline-flex; align-items: center; gap: 6px; font-weight: 600; }
#mailbox-status .ia-status-state .ia-icon { flex: none; }
#mailbox-status .ia-status-detail { grid-column: 2; grid-row: 2; font-size: 14px; line-height: 20px; color: var(--ia-muted); overflow-wrap: break-word; }
#mailbox-status .ia-status-action { grid-column: 3; grid-row: 1 / span 2; justify-self: end; }
#mailbox-status .tone-done .ia-status-state { color: var(--ia-done); }
#mailbox-status .tone-attention .ia-status-state { color: var(--ia-attention); }
#mailbox-status .tone-problem .ia-status-state { color: var(--ia-problem); }
#mailbox-status .tone-waiting .ia-status-state { color: var(--ia-waiting); }
#mailbox-status .tone-info .ia-status-state { color: var(--ia-muted); }
#mailbox-status .ia-status-go { padding: 4px 2px; font: inherit; font-size: 15px; font-weight: 600; color: var(--ia-ring); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; white-space: nowrap; }
#mailbox-status .ia-status-go:hover { text-decoration: underline; }
#mailbox-status .ia-status-go:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
#mailbox-setup { max-width: 760px; margin-top: 16px; background: none; border: 0; border-radius: 0; }
#mail-step-1 { border-top: 1px solid var(--ia-line-strong); }
#settings-sections .ia-step { max-width: 760px; margin: 0; padding: 0; background: none; border: 0; border-bottom: 1px solid var(--ia-line); border-radius: 0; box-shadow: none; }
#settings-sections .ia-step > button.label-wrap { align-items: center; gap: 12px; margin: 0; padding: 12px 0; text-align: left; border-radius: var(--ia-radius-s); }
#settings-sections .ia-step > button.label-wrap:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
#settings-sections .ia-step > button.label-wrap > span:first-child { display: inline-flex; align-items: flex-start; gap: 10px; font-size: 15px; line-height: 22px; font-weight: 600; color: var(--ia-ink); }
#settings-sections .ia-step > button.label-wrap > span:first-child::before { content: ""; flex: none; box-sizing: border-box; width: 18px; height: 18px; margin-top: 2px; border-radius: 999px; font-size: 11px; line-height: 15px; font-weight: 700; text-align: center; border: 1.5px solid var(--ia-muted); }
#settings-sections .ia-step.ia-step-done > button.label-wrap > span:first-child::before { content: "\\2713"; color: var(--ia-done); border-color: var(--ia-done); }
#settings-sections .ia-step.ia-step-attention > button.label-wrap > span:first-child::before { content: "!"; color: var(--ia-attention); border-color: var(--ia-attention); }
#settings-sections .ia-step.ia-step-problem > button.label-wrap > span:first-child::before { content: "\\00D7"; font-size: 13px; color: var(--ia-problem); border-color: var(--ia-problem); }
#settings-sections .ia-step.ia-step-info > button.label-wrap > span:first-child::before { content: "i"; color: var(--ia-muted); border-color: var(--ia-muted); }
#settings-sections .ia-step > button.label-wrap > .icon { flex: none; font-size: 12px; color: var(--ia-muted); }
#settings-sections .ia-step > [data-testid="accordion-content"] { padding: 0 0 16px 28px; }
#settings-sections .ia-mailbox-savebar { max-width: none; margin: 0 -28px 8px; border-radius: 0; border-bottom: 1px solid var(--ia-line); }
:root:has(#mailbox-savebar):not(:has([style*="display: none"] #mailbox-savebar)) { scroll-padding-bottom: min(var(--ia-savebar-room), 30vh); }
#settings-sections .ia-mailbox-savebar > .block { flex: 1 1 240px; min-width: 0; }
#settings-template-first { padding: 12px 0; border-top: 1px solid var(--ia-line); border-bottom: 1px solid var(--ia-line); }
#settings-template-first > .info-text { margin: 2px 0 0; padding-left: 28px; max-width: 60ch; color: var(--ia-muted); }
#settings-sections .ia-mailbox-code { margin-top: 16px; }
@media (max-width: 899.98px) {
  #mailbox-status .ia-status-row { grid-template-columns: minmax(0, 1fr); row-gap: 2px; }
  #mailbox-status .ia-status-label { grid-column: 1; grid-row: 1; }
  #mailbox-status .ia-status-state { grid-column: 1; grid-row: 2; }
  #mailbox-status .ia-status-detail { grid-column: 1; grid-row: 3; }
  #mailbox-status .ia-status-action { grid-column: 1; grid-row: 4; justify-self: start; margin-top: 2px; }
  #mailbox-status .ia-status-go { white-space: normal; text-align: left; }
}
"""





# The section "Koppeling met Exact" (Task 6): the overview's heading "Stand van de koppeling" with "Stand vernieuwen" at its right, the
# state lines as rows under a strong rule, each with hairlines between them (its label at the left, its value or the icon and word of
# its state, a muted detail), and under the heading "Inrichting" one row per part with its state and a button in the style of a link
# that opens it; the switch of the test mode under the last row. A part's view: the way back in the style of a link with a chevron,
# the title, the stepper (three steps, the one shown filled in the accent tint with its number on the accent), the steps, the
# sample of part 1 in a column beside the fields that goes below them where the window has no room for both (a row that wraps), the
# buttons "Vorige stap" and "Volgende stap", and the save bar of Task 3 (ia-savebar) with "Testen", the save and its answer. The
# state words carry the colour of their tone beside their icon; a value that is no state has no icon. Colours, corners and shadows
# are style variables only; the selectors begin at the section (exact-block), so that the page library's own button rules give way.
# lane of Task 6, Koppeling met Exact: the overview, the part views and their steps
EXACT_CSS = """
#exact-block .html-container { padding: 0; }
#exact-state-head { align-items: center; flex-wrap: nowrap; gap: 16px; max-width: 760px; }
#exact-state-head > .block { flex: 1 1 auto; min-width: 0; }
#exact-state-head > button { flex: 0 0 auto; width: auto; min-width: 0; }
#exact-overview-state, #exact-overview-parts, #exact-overview-switch { max-width: 760px; }
#exact-block .ia-exact-rows { border-top: 1px solid var(--ia-line-strong); }
#exact-block #exact-state-head .prose h3, #exact-block .ia-exact-subhead { margin: 0; font-size: 17px; line-height: 24px; font-weight: 600; color: var(--ia-ink); }
#exact-block .ia-exact-subhead { margin: 20px 0 8px; }
#exact-block #exact-state-head .prose h3 { border-bottom: 0; padding-bottom: 0; }
#exact-block .ia-exact-title h3 { margin: 4px 0 0; font-size: 22px; line-height: 28px; font-weight: 600; color: var(--ia-ink); }
#exact-po-main .block.ia-row:not(.ia-row-narrow) > label.container, #exact-po-main fieldset.block.ia-row { grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr); column-gap: 16px; }
#exact-labels-help { margin-top: 0; }
#exact-labels-help .ia-help { margin: 0 0 2px; font-size: 14px; line-height: 20px; }
:root[lang="en"] #exact-labels-help .ia-help[lang="nl"], :root:not([lang="en"]) #exact-labels-help .ia-help[lang="en"] { display: none; }
#exact-block .ia-status-row { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 16px; padding: 9px 0; border-bottom: 1px solid var(--ia-line); font-size: 15px; line-height: 22px; color: var(--ia-ink); }
#exact-block .ia-status-label { flex: 0 0 min(42%, 300px); min-width: 0; overflow-wrap: break-word; }
#exact-block #exact-overview-parts .ia-status-label { font-weight: 600; }
#exact-block .ia-status-state { display: inline-flex; align-items: center; gap: 6px; font-weight: 600; }
#exact-block .ia-status-state .ia-icon { flex: none; align-self: center; }
#exact-block .ia-status-value { font-variant-numeric: tabular-nums; }
#exact-block .ia-status-detail { flex: 1 1 180px; min-width: 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); overflow-wrap: break-word; }
#exact-block .ia-status-action { margin-left: auto; }
#exact-block .ia-status-row.tone-done .ia-status-state { color: var(--ia-done); }
#exact-block .ia-status-row.tone-attention .ia-status-state { color: var(--ia-attention); }
#exact-block .ia-status-row.tone-problem .ia-status-state { color: var(--ia-problem); }
#exact-block .ia-status-row.tone-waiting .ia-status-state { color: var(--ia-waiting); }
#exact-block .ia-status-row.tone-info .ia-status-state { color: var(--ia-muted); }
#exact-block .ia-exact-open { display: inline-flex; align-items: center; gap: 2px; min-height: 30px; margin: -4px -6px; padding: 4px 6px; border: 0; border-radius: var(--ia-radius-s); background: none; font: inherit; font-weight: 600; color: var(--ia-ring); cursor: pointer; white-space: nowrap; }
#exact-block .ia-exact-open:hover { text-decoration: underline; }
#exact-block .ia-exact-open:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
#exact-overview-switch { padding-bottom: 8px; border-bottom: 1px solid var(--ia-line); }
#exact-block .ia-exact-back { position: relative; flex: 0 0 auto; align-self: flex-start; width: auto; min-width: 0; padding: 2px 6px 2px 20px; font-size: 14px; font-weight: 500; color: var(--ia-ring); background: none; border-color: transparent; box-shadow: none; }
#exact-block .ia-exact-back::before { content: ""; position: absolute; left: 8px; top: 50%; width: 6px; height: 6px; border-left: 2px solid currentColor; border-bottom: 2px solid currentColor; transform: translateY(-50%) rotate(45deg); }
#exact-block .ia-exact-back:hover { text-decoration: underline; background: none; }
#exact-block .ia-exact-back:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
#exact-block .ia-stepper { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 0; margin: 4px 0 12px; padding: 0; list-style: none; }
#exact-block .ia-stepper-step { display: flex; align-items: center; margin: 0; }
#exact-block .ia-stepper-step + .ia-stepper-step::before { content: ""; flex: none; width: 24px; height: 1px; margin: 0 8px; background: var(--ia-line-strong); }
#exact-block .ia-stepper button { display: inline-flex; align-items: center; gap: 8px; min-height: 36px; padding: 4px 14px 4px 6px; border: 0; border-radius: 999px; background: none; font: inherit; font-size: 15px; line-height: 22px; font-weight: 500; color: var(--ia-muted); cursor: pointer; }
#exact-block .ia-stepper button:hover:not([aria-current="step"]) { background: color-mix(in srgb, var(--ia-ink) 6%, transparent); }
#exact-block .ia-stepper button:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
#exact-block .ia-stepper-number { display: inline-grid; place-items: center; flex: none; width: 24px; height: 24px; border: 1.5px solid var(--ia-control); border-radius: 999px; font-size: 13px; line-height: 1; font-weight: 600; color: var(--ia-ink); }
#exact-block .ia-stepper button[aria-current="step"] { font-weight: 600; color: var(--ia-ink); background: var(--ia-accent-tint); }
#exact-block .ia-stepper button[aria-current="step"] .ia-stepper-number { color: var(--ia-on-accent); background: var(--ia-accent); border-color: var(--ia-accent); }
#exact-po-work { flex-wrap: wrap; align-items: flex-start; gap: 16px 24px; }
#exact-po-main, #exact-po-sample { gap: 12px; }
#exact-po-sample { position: sticky; top: 16px; }
#exact-block .ia-step-nav { display: flex; flex-wrap: wrap; gap: 8px 12px; max-width: 760px; margin: 8px 0 0; }
#exact-block .ia-step-nav button { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 6px 14px; border: 1px solid var(--ia-control); border-radius: var(--ia-radius-m); background: var(--ia-surface); font: inherit; font-size: 15px; line-height: 22px; font-weight: 500; color: var(--ia-ink); cursor: pointer; }
#exact-block .ia-step-nav button:hover { background: color-mix(in srgb, var(--ia-ink) 6%, var(--ia-surface)); }
#exact-block .ia-step-nav button:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
#exact-block .ia-step-nav .ia-step-next { margin-left: auto; }
#exact-block .ia-exact-savebar { flex-wrap: wrap; }
#exact-block .ia-exact-savebar > .column { min-width: min(200px, 100%); }
@media (max-width: 1099.98px) {
  #exact-block .ia-stepper { gap: 6px 8px; }
  #exact-block .ia-stepper-step + .ia-stepper-step::before { display: none; }
}
"""





# The section "Stand van de assistent" (Task 7): its lead in muted words; the state as status rows under a strong rule, hairlines
# between them, each its label at the left and at the right the icon and word of its state in the colour of its tone over its detail
# in muted words (a row that tells a problem says what to do there); "Stand van de assistent vernieuwen" with its answer beside it,
# the answer in ink with the mark of information, as it tells only when the button was pressed; and the log as a quiet box (the
# second surface, a hairline edge, the lines in a monospace font of the PC) with its label as the heading of the box and its note in
# muted words right under it. In a window below 900 px (a narrow window, or 200 percent zoom) a row stands as one column. Colours,
# corners and shadows are style variables only.
# lane of Task 7, Stand van de assistent: its status rows and the log
STATE_CSS = """
#assistant-status { max-width: 760px; }
#assistant-status .html-container { padding: 0; }
#assistant-status .ia-state-lead { margin: 0 0 16px; max-width: 60ch; font-size: 15px; line-height: 22px; color: var(--ia-muted); }
#assistant-status .ia-status-rows { border-top: 1px solid var(--ia-line-strong); }
#assistant-status .ia-status-row { display: grid; grid-template-columns: 184px minmax(0, 1fr); column-gap: 16px; align-items: start; padding: 10px 0; border-bottom: 1px solid var(--ia-line); font-size: 15px; line-height: 22px; color: var(--ia-ink); }
#assistant-status .ia-status-label { grid-column: 1; grid-row: 1 / span 2; font-weight: 600; overflow-wrap: break-word; }
#assistant-status .ia-status-state { grid-column: 2; grid-row: 1; display: inline-flex; align-items: center; gap: 6px; font-weight: 600; }
#assistant-status .ia-status-state .ia-icon { flex: none; }
#assistant-status .ia-status-detail { grid-column: 2; grid-row: 2; font-size: 14px; line-height: 20px; color: var(--ia-muted); overflow-wrap: break-word; }
#assistant-status .tone-problem .ia-status-detail { color: var(--ia-ink); }
#assistant-status .tone-done .ia-status-state { color: var(--ia-done); }
#assistant-status .tone-attention .ia-status-state { color: var(--ia-attention); }
#assistant-status .tone-problem .ia-status-state { color: var(--ia-problem); }
#assistant-status .tone-waiting .ia-status-state { color: var(--ia-waiting); }
#assistant-status .tone-info .ia-status-state { color: var(--ia-muted); }
#assistant-refresh-row { max-width: 760px; margin-top: 16px; align-items: center; flex-wrap: wrap; gap: 8px 16px; }
#assistant-refresh-row > button { flex: 0 0 auto; width: auto; min-width: 0; }
#assistant-refresh-row > .block { flex: 1 1 200px; min-width: 0; }
#assistant-note .prose p { font-size: 14px; line-height: 20px; color: var(--ia-ink); }
#assistant-log-box { max-width: 760px; margin-top: 24px; gap: 8px; }
#assistant-log { padding: 0; background: none; border: 0; box-shadow: none; }
#assistant-log span[data-testid="block-info"] { margin-bottom: 8px; font-size: 17px; line-height: 24px; font-weight: 600; color: var(--ia-ink); }
#assistant-log textarea { padding: 12px 16px; font-family: "Cascadia Mono", Consolas, "Liberation Mono", "DejaVu Sans Mono", monospace; font-size: 13px; line-height: 20px; color: var(--ia-ink); background: var(--ia-surface-2); border: 1px solid var(--ia-line); border-radius: var(--ia-radius-m); box-shadow: none; }
#assistant-log-help .prose p { margin: 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
@media (max-width: 899.98px) {
  #assistant-status .ia-status-row { grid-template-columns: minmax(0, 1fr); row-gap: 2px; }
  #assistant-status .ia-status-label { grid-row: 1; }
  #assistant-status .ia-status-state { grid-column: 1; grid-row: 2; }
  #assistant-status .ia-status-detail { grid-column: 1; grid-row: 3; }
}
"""





PAGE_CSS += IA_TOKENS_CSS + RAIL_CSS + RULES_CSS + SUPPLIERS_CSS + MAILBOX_CSS + EXACT_CSS + STATE_CSS

# The style rules of each lane of round 2 of the redesign (plan of 4 December 2026), one constant per lane, each written by that lane
# only and joined into PAGE_CSS below, after those of round 1, in this order. Five blank lines stand between two of them, so that two
# lanes at work at the same time change different lines.

# lane of round 2, Task 1, the frame: the page in the window's height, the frames that scroll inside, the strip, the narrow window
FRAME_CSS = """
/* The frame (design sections 5 and 9). The page is one frame of the window's height: the page library's room above and under the
   page and its width of at most 1280 px are taken off (the one rule that names its container, besides the container's own), so
   that the bar of 56 px stands at the top of the window and the content of a tab is the window's height less the bar's, which
   the tab's column fills. No part of a tab is squeezed to fit (a fold or a block that cuts off what overflows it would be cut):
   a tab whose content is still higher runs on under the window, and the page scrolls as before, as the container keeps cutting
   off what overflows sideways only. A part that fills the rest of the frame says so itself (flex: 1 1 0; min-height: 0). Below 1280 px the page tabs take a row of their own under the bar
   (RAIL_CSS), and the content takes what the bar and that row leave; below 1100 px, and so at 200 percent zoom, the page may
   scroll, and the content is as high as it is. ia-scroll is a frame that scrolls inside itself, the head of a table in it at
   its top; ia-fade a frame that runs on, faded out over its last 28 px, with as much room under its last line. The strip of
   Beoordelen is one line of 44 px: its counts and the assistant's problems as status words, each the icon of its tone and its
   words, no filled pill (a problem keeps its tint), "Stand van de assistent openen" a quiet button at its right, and its last
   line an element of its own (#review-strip-meta), which the lane of Beoordelen places at the foot of the case list. The strip
   is a plain band with one hairline under it, no card, in every look: round 1 drew its row as a card, which each new look
   repaints under its root, so the band's rule names the row by two ids, which outrank a look's root and one id. Below 1366 px,
   and so at 1280 x 720, the decision panel is 360 px (the settings' rail is 240 px there by round 1's rules, which stand);
   below 1100 px Beoordelen is one column in the order of the page (the case list as one row that scrolls sideways, the
   documents, the decisions), with "Zaak afsluiten" at the window's foot, and a control that takes the keyboard's focus is
   scrolled into view with room for that bar under it. A rule inside @media names no root, as the page library keeps only its
   own prefixed copy there, and it splits a selector list at every comma, so no comma stands inside brackets there. */
.gradio-container { overflow-x: clip; overflow-y: visible; }
.gradio-container > .main.app { max-width: none; padding: 0 24px; }
.page-tabs > .tabitem { box-sizing: border-box; height: calc(100vh - 56px); min-height: 0; padding: 12px 0; }
.page-tabs > .tabitem > .column { flex: 1 1 auto; min-height: 0; }
.page-tabs > .tabitem > .column > * { flex-shrink: 0; }
.ia-scroll { overflow: auto; min-height: 0; scrollbar-width: thin; }
.ia-scroll thead th { position: sticky; top: 0; z-index: 1; background: var(--ia-surface); }
.ia-fade { -webkit-mask-image: linear-gradient(to bottom, var(--ia-ink) calc(100% - 28px), transparent); mask-image: linear-gradient(to bottom, var(--ia-ink) calc(100% - 28px), transparent); padding-bottom: 28px; }
#review-strip-row { min-height: 44px; padding: 4px 8px 4px 16px; gap: 12px; }
#review-strip-row:has(#review-strip) { background: none; border: 0; border-radius: 0; box-shadow: inset 0 -1px 0 var(--ia-line); }
#review-strip .strip { flex-direction: row; flex-wrap: wrap; align-items: center; gap: 0 16px; }
#review-strip .ia-strip-words { display: flex; flex-wrap: wrap; align-items: center; gap: 0 16px; min-width: 0; }
#review-strip .ia-strip-word { display: inline-flex; align-items: center; gap: 6px; min-height: 28px; font-size: 14px; line-height: 20px; font-weight: 500; color: var(--ia-ink); background: none; white-space: nowrap; font-variant-numeric: tabular-nums; }
#review-strip .ia-strip-word .ia-icon { flex: none; }
#review-strip .ia-strip-word.tone-attention .ia-icon { color: var(--ia-attention); }
#review-strip .ia-strip-word.tone-problem .ia-icon { color: var(--ia-problem); }
#review-strip .ia-strip-word.tone-waiting .ia-icon { color: var(--ia-waiting); }
#review-strip .ia-strip-word.tone-done .ia-icon { color: var(--ia-done); }
#review-strip .ia-strip-word.ia-strip-problem { padding: 2px 10px; font-weight: 600; color: var(--ia-problem); background: var(--ia-problem-tint); border-radius: var(--ia-radius-s); white-space: normal; }
#review-strip #review-strip-meta { flex-basis: 100%; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-strip-action { min-height: 32px; padding: 4px 10px; font-size: 14px; font-weight: 500; color: var(--ia-ring); background: none; border-color: transparent; box-shadow: none; }
#review-strip-action:hover { color: var(--ia-ring); background: var(--ia-accent-tint); border-color: transparent; }
@media (max-width: 1279.98px) {
  .column:has(> #page-head) { height: 100vh; }
  .page-tabs { display: flex; flex-direction: column; flex: 1 1 0; min-height: 0; }
  .page-tabs > .tabitem { height: auto; flex: 1 1 0; }
}
@media (max-width: 1365.98px) {
  #review-panel { flex: 0 0 360px; width: 360px; max-width: 360px; }
}
@media (max-width: 1099.98px) {
  .column:has(> #page-head) { height: auto; }
  .page-tabs > .tabitem { height: auto; flex: none; }
  #review-work { flex-direction: column; flex-wrap: nowrap; }
  #review-cases, #review-docs, #review-panel { flex: none; width: 100%; max-width: none; min-width: 0; }
  #review-case-list .wrap { flex-direction: row; flex-wrap: nowrap; overflow-x: auto; scrollbar-width: thin; }
  #review-case-list .wrap > label { flex: none; }
  #review-panel { overflow: visible; height: auto; max-height: none; }
  #review-close { position: sticky; bottom: 0; z-index: var(--layer-5); background: var(--ia-surface); box-shadow: 0 -1px 0 var(--ia-line); }
  .tabitem:has(#review-close) input, .tabitem:has(#review-close) button, .tabitem:has(#review-close) textarea,
  .tabitem:has(#review-close) select, .tabitem:has(#review-close) a, .tabitem:has(#review-close) [tabindex] { scroll-margin-bottom: 80px; }
  #review-strip-row { flex-wrap: nowrap; min-height: 0; padding: 2px 4px 2px 8px; }
  #review-strip { flex: 1 1 0; min-width: 0; }
  #review-strip > .html-container { overflow-x: auto; scrollbar-width: thin; }
  #review-strip .strip { flex-wrap: nowrap; }
  #review-strip .ia-strip-words { flex-wrap: nowrap; }
  #review-strip .ia-strip-word.ia-strip-problem { white-space: nowrap; }
}
"""





# lane of round 2, Task 2, Beoordelen in layout B: the case list, the documents and the decision panel
REVIEW_CSS = """
/* Layout B of Beoordelen (design section 6, the pictures beoordelen-b). Under the strip one row (#review-work) fills the rest of
   the tab: the case list (#review-cases, 220 px, on the ground of the rail of each look), the documents (#review-docs) and the
   decision panel (#review-panel, 388 px, 360 px under 1366 px by the frame's rule); while no case is chosen the view without a case
   (#review-none) stands where the documents and the panel stand. Which shows is read from what the page holds: the page library
   leaves a hidden part out of the page, so a case is chosen while #review-case is in it. The panel stands without a case while it
   holds the answer of a close. Only the list, the document frames, the table of all cases and the panel scroll, inside themselves.
   The case list is a radio list drawn as a list of two short lines per case, the radio's dot kept for the keyboard but not drawn,
   the chosen case on the rail's mark; today's dropdown "Zaak" stays as a hidden carrier. A point in the panel is a block of its
   own with no line under it: its number, heading and state word, its values, its reason and the fold of its sources over the
   choice in short words as one segmented control, the tick and the note under it. The state word shows "Te besluiten" until a
   choice stands and the decision taken after (the page's script writes it). Two ids outrank the cards of round 1 and their repaint
   in each look. After the second reader: the page library's columns wrap and grow by their scale, so the panel says it does not
   wrap and its two parts do not grow (scale 0 in page.py), and so stack, the close at the panel's foot; the case list and the table
   of all cases fade out at their foot (ia-fade, the list's own padding giving the room under its last line), a long name wraps
   inside the list, and the tables of the comparison keep the width they had under the documents, the fold scrolling sideways. The
   page library keeps a block from scrolling by a style of its own and holds an open fold's content as a plain block, so the table
   of all cases scrolls in its inner box (which carries ia-scroll and ia-fade too), its frame filling the fold. Below 1100 px the page is
   one column as high as its content, where the open fold, which fills the column in a wide window (flex 1 1 0), had a height of 8 px at
   200 percent zoom and showed none of its lists: there it is as high as its lists up to three quarters of the window and scrolls inside
   itself (P31, Task 8, since the pack size, a line total and a scan are said in the lists of the fold). */
#review-work { flex: 1 1 0; min-height: 0; flex-wrap: nowrap; gap: 0; align-items: stretch; }
#review-cases { flex: 0 0 220px; width: 220px; max-width: 220px; min-width: 0; min-height: 0; gap: 0; padding: 8px 8px 10px; color: var(--ia-rail-ink); background: var(--ia-rail); border-radius: var(--ia-radius-l); box-shadow: 0 0 0 1px var(--ia-line); }
#review-cases-head { flex: none; flex-wrap: nowrap; align-items: center; justify-content: space-between; gap: 8px; padding: 2px 0 6px 8px; }
#review-cases-head > .block { flex: 1 1 auto; width: auto; min-width: 0; }
#review-cases-head > button { flex: none; width: auto; min-width: 0; min-height: 28px; padding: 2px 8px; font-size: 13px; font-weight: 500; color: var(--ia-rail-ink); background: none; border-color: var(--ia-rail-muted); box-shadow: none; }
#review-cases-title .prose h2 { margin: 0; padding: 0; font-size: 18px; line-height: 24px; color: var(--ia-rail-ink); border: 0; box-shadow: none; }
#review-cases .ia-hidden-carrier, #review-cases > .form { display: none; }
#review-case-list { flex: 1 1 0; min-height: 0; background: none; border: 0; box-shadow: none; padding: 0 0 28px; }
#review-case-list > .wrap:not(.hide) { display: flex; flex-direction: column; flex-wrap: nowrap; gap: 2px; }
#review-case-list .wrap > label { position: relative; display: block; width: 100%; margin: 0; padding: 4px 8px 4px 10px; font-size: 13px; line-height: 17px; white-space: pre-line; overflow-wrap: break-word; color: var(--ia-rail-muted); background: none; border: 0; border-radius: var(--ia-radius-s); box-shadow: none; cursor: pointer; }
#review-case-list .wrap > label > input { position: absolute; top: 0; left: 0; width: 1px; height: 1px; margin: 0; opacity: 0; }
#review-case-list .wrap > label > span { display: block; margin: 0; }
#review-case-list .wrap > label > span::first-line { font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-rail-ink); }
#review-case-list .wrap > label:hover { background: var(--ia-rail-active); }
#review-case-list .wrap > label.selected { color: var(--ia-rail-ink); background: var(--ia-rail-active); box-shadow: inset 3px 0 0 var(--ia-rail-mark); }
#review-case-list .wrap > label:has(input:focus-visible) { outline: 2px solid var(--ia-ring); outline-offset: -2px; }
#review-case-list .ia-case-group { display: flex; justify-content: space-between; padding: 8px 8px 2px; font-size: 13px; line-height: 18px; color: var(--ia-rail-muted); }
#review-cases-foot { flex: none; gap: 4px; padding: 6px 0 0; box-shadow: 0 -1px 0 var(--ia-line); }
#review-all-open { justify-content: flex-start; width: 100%; min-height: 32px; padding: 4px 8px; font-size: 14px; font-weight: 500; text-align: left; color: var(--ia-rail-ink); background: none; border-color: transparent; box-shadow: none; }
#review-all-open:hover { background: var(--ia-rail-active); }
#review-cases-meta .meta { margin: 0; padding: 0 8px; font-size: 12px; line-height: 16px; color: var(--ia-rail-muted); }
#review-strip-row #review-strip-meta { display: none; }
#review-none { flex: 1 1 0; min-width: 0; min-height: 0; gap: 12px; padding: 0 0 0 20px; }
#review-work:has(#review-case) #review-none { display: none; }
#review-work #review-pick-row { flex: none; flex-direction: row; justify-content: space-between; align-items: center; text-align: left; gap: 16px; padding: 4px 0 14px; background: none; border: 0; border-radius: 0; box-shadow: inset 0 -1px 0 var(--ia-line); }
#review-work #review-pick-row > #review-pick .prose p { font-size: 18px; line-height: 24px; color: var(--ia-ink); }
#review-work:has(#review-next:not(.hidden)) #review-pick-row { display: none; }
#review-none #review-all { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; padding: 0; background: none; border: 0; border-radius: 0; box-shadow: none; }
#review-none #review-all > button { flex: none; padding: 0 0 8px; font-size: 18px; color: var(--ia-ink); }
#review-none #review-all > div:has(#review-all-table) { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; }
#review-none #review-all > div:has(#review-all-table) > .column { height: 100%; min-height: 0; }
#review-none #review-all-table { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; padding: 0; -webkit-mask-image: none; mask-image: none; background: var(--ia-surface); border-radius: var(--ia-radius-l); box-shadow: 0 0 0 1px var(--ia-line); }
#review-all-table > .html-container { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; padding: 0; }
#review-all-table .html-container > div { flex: 1 1 0; min-height: 0; }
#review-recheck-row { flex: none; align-items: flex-end; gap: 10px; padding-top: 8px; }
#review-recheck-row > button { flex: 0 0 auto; width: auto; white-space: nowrap; }
#review-recheck-note { flex: none; }
#review-recheck-note:not(:has(.prose p)) { display: none; }
#review-docs { flex: 1 1 0; min-width: 0; min-height: 0; padding: 0 16px 0 20px; }
#review-docs:not(:has(#review-evidence)) { display: none; }
#review-docs #review-evidence { flex: 1 1 0; min-height: 0; gap: 8px; padding: 0; background: none; border: 0; border-radius: 0; box-shadow: none; }
#review-evidence > .block:not(.gr-accordion):has(.prose h2) { display: none; }
#review-documents { flex: 1 1 0; min-height: 0; gap: 10px; }
#review-documents .doc-view { flex: 1 1 0; min-height: 0; }
#review-documents .doc-view > label[data-pages]::after { content: " · " attr(data-pages); padding-left: 4px; font-weight: 400; color: var(--ia-muted); }
#review-documents .doc-view .grid-wrap[data-runs-on="1"] { -webkit-mask-image: linear-gradient(to bottom, var(--ia-ink) calc(100% - 28px), transparent); mask-image: linear-gradient(to bottom, var(--ia-ink) calc(100% - 28px), transparent); }
#review-docs #review-comparison { flex: none; max-height: 45%; overflow: auto; padding: 4px 0; background: none; border: 0; border-radius: 0; box-shadow: none; }
#review-comparison .table-container { min-width: 1240px; }
#review-docs:has(#review-comparison > button.open) #review-documents { display: none; }
#review-docs #review-comparison:has(> button.open) { flex: 1 1 0; max-height: none; min-height: 0; }
#review-comparison .table-container { position: relative; }
#review-comparison .table-container > .header-row { position: absolute; top: 0; right: 0; z-index: 2; }
#review-docs #review-comparison > button { padding: 4px 0; font-size: 15px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
#review-record > .block:has(.prose h2) { display: none; }
#review-docs #review-record { margin: 0; padding: 0; border: 0; }
#review-panel { flex: 0 0 388px; flex-wrap: nowrap; width: 388px; max-width: 388px; min-width: 0; min-height: 0; align-self: stretch; gap: 0; background: var(--ia-surface); border-radius: var(--ia-radius-l); box-shadow: 0 0 0 1px var(--ia-line); }
#review-panel:not(:has(#review-case)):not(:has(#review-answer-text .prose p)) { display: none; }
#review-panel #review-gone { flex: none; padding: 12px 16px 0; }
#review-panel #review-gone .prose p { margin: 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
#review-panel #review-case-title { flex: none; padding: 12px 16px 4px; }
/* The notes and the entered values above the points (aid/review/notes_view.py): a block that keeps its height in the panel, whatever the panel holds below it,
   and a long sentence that breaks inside the width. */
#review-panel #review-entered { flex: none; min-height: fit-content; }
#review-panel #review-entered .prose { overflow-wrap: break-word; }
#review-panel #review-case-title .prose h2 { margin: 0; padding: 0; font-size: 18px; line-height: 24px; border: 0; box-shadow: none; }
#review-panel #review-case-title .prose p { margin: 2px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel #review-case { flex: none; gap: 8px; padding: 0 16px 8px; background: none; border: 0; border-radius: 0; box-shadow: none; }
#review-panel #review-case > .block:has(.prose h2) { display: none; }
#review-panel #review-case > .column { gap: 2px; min-width: 0; }
#review-panel #review-case > .notice { flex: 0 0 auto; }
#review-case-recheck { align-self: flex-start; width: auto; }
#review-panel:has(#review-gone .prose p) #review-case-recheck { display: none; }
#review-panel .row.decision-row { flex-direction: column; flex-wrap: nowrap; gap: 6px; padding: 10px 0; border: 0; }
#review-panel .row.decision-row > .column { flex: none; width: 100%; min-width: 0; gap: 6px; }
#review-panel .decision-what p { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .decision-what .ia-point-head { display: flex; align-items: center; gap: 8px; font-size: 15px; line-height: 20px; color: var(--ia-ink); }
#review-panel .decision-what .ia-point-head > strong { flex: 1 1 auto; font-weight: 600; }
#review-panel .decision-what .ia-point-no { display: inline-grid; place-items: center; flex: none; width: 18px; height: 18px; font-size: 11px; font-weight: 700; color: var(--ia-ink); background: var(--ia-attention-tint); border-radius: var(--ia-radius-l); box-shadow: 0 0 0 1px var(--ia-attention); }
#review-panel .decision-what .ia-point-state { display: inline-flex; align-items: center; gap: 4px; flex: none; font-size: 13px; color: var(--ia-ink); }
#review-panel .decision-what .ia-point-open .ia-icon { color: var(--ia-attention); }
#review-panel .decision-what .ia-point-decided .ia-icon { color: var(--ia-done); }
#review-panel .decision-what .ia-point-values { padding-left: 26px; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
#review-panel .decision-what .ia-point-reason { padding-left: 26px; }
#review-panel .decision-what .ia-point-basis { padding-left: 26px; overflow-wrap: break-word; color: var(--ia-ink); }
/* What a point says of how its values were found (P31, Task 8): the pack size that converted its line, and a value read from a scan with the two
   readings of a value that the proof of the scan refused; text of a document, so a long word breaks at the edge. */
#review-panel .decision-what .ia-point-pack, #review-panel .decision-what .ia-point-scan, #review-panel .decision-what .ia-point-check { padding-left: 26px; overflow-wrap: break-word; color: var(--ia-ink); }
/* The facts of a point (the facts round, aid/review/point_facts.py): one line of facts, the AI service's note, the verdict of a whole-case rule,
   and one closed fold "Uitleg"; quiet, in the ink of a value, the AI's words in a grey quote. */
#review-panel .decision-what .ia-point-facts, #review-panel .decision-what .ia-point-verdict { padding-left: 26px; overflow-wrap: break-word; color: var(--ia-ink); }
#review-panel .decision-what .ia-point-fold, #review-panel .decision-what .ia-point-model { padding-left: 26px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .decision-what .ia-point-fold > summary, #review-panel .decision-what .ia-point-model > summary { cursor: pointer; color: var(--ia-ring); width: max-content; }
#review-panel .decision-what .ia-point-fold > p, #review-panel .decision-what .ia-point-fold > div { margin: 2px 0 0; overflow-wrap: break-word; }
#review-panel .ia-point-model { margin: 2px 0 0 26px; padding: 4px 8px; font-size: 13px; line-height: 18px; color: var(--ia-muted); border-left: 3px solid var(--ia-control); }
#review-panel .decision-what .ia-point-fold .ia-point-model { margin-left: 0; }
#review-panel .ia-model-title { display: block; font-size: 12px; }
#review-panel .ia-model-text { white-space: pre-wrap; overflow-wrap: break-word; color: var(--ia-ink); font-style: italic; }
#review-panel .ia-model-mismatch { margin: 2px 0 0; color: var(--ia-ink); }
#review-panel .decision-row .wrap > label[data-key]::after { content: attr(data-key); margin-left: 4px; font-size: 10px; line-height: 12px; color: var(--ia-muted); vertical-align: super; }
#review-panel .decision-row .wrap > label.selected[data-key]::after { color: var(--ia-on-accent); }
#review-panel .decision-bulk { align-items: center; gap: 6px; padding: 6px 0; flex-wrap: wrap; }
#review-panel[data-bulk='off'] .decision-bulk { display: none; }
#review-panel .decision-bulk .block { min-width: 0; }
#review-panel .decision-bulk button { flex: 0 0 auto; min-width: max-content; }
#review-panel .decision-bulk .decision-bulk-title { flex: 1 0 100%; }
#review-panel .decision-bulk .decision-bulk-title p { margin: 0; font-size: 13px; line-height: 18px; }
#review-panel .decision-above ul { margin: 2px 0 0; padding-left: 20px; }
#review-panel .ia-done { font-size: 13px; line-height: 18px; color: var(--ia-ink); }
#review-panel .ia-done p { margin: 0; }
#review-panel .decision-above { padding: 4px 0; }
#review-panel .block.decision-above, #review-panel .decision-above > .html-container { padding-top: 0; padding-bottom: 0; }
#review-panel .block.ia-shortcuts-mark { display: none; }
/* The answer of a choice says what the choice will do, so it takes the whole width, under the tick of the article price and not beside it. */
#review-panel .row.decision-foot > .form, #review-panel .row.decision-foot > .block.row-note { flex: 1 1 100%; }
#review-panel .row.decision-foot .block.row-note .prose, #review-panel .row.decision-foot .block.row-note .prose * { font-size: 13px; line-height: 18px; font-weight: 500; }
#review-panel .row.decision-foot label > span { font-size: 14px; line-height: 20px; }
/* The field that places a document (P31, Task 11): the order and its reason are one long text; room for the arrow, and an ellipsis where it is cut. */
#review-place-choice input { text-overflow: ellipsis; padding-right: 36px; }
#review-panel p.ia-basis-note { margin: 0; padding: 8px 0 2px; font-size: 13px; line-height: 18px; overflow-wrap: break-word; color: var(--ia-ink); }
#review-panel .decision-what .ia-point-source { padding-left: 26px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .decision-what .ia-point-source > summary { cursor: pointer; color: var(--ia-ring); width: max-content; }
#review-panel .decision-what .ia-point-source > p { margin: 2px 0 0; overflow-wrap: break-word; }
#review-panel .decision-row:has(input:checked) .ia-point-open { display: none; }
#review-panel .decision-row:not(:has(input:checked)) .ia-point-decided { display: none; }
/* The block of a line that could not be paired (P25, Task 3 part B): its two candidate lines as the picture beoordelen-b-mu10
   draws them, the side's name quiet in a column of its own and each value whole; and a block whose items were decided one by one
   (decision-settled) decided, though none of its choices is marked. */
#review-panel .decision-what .ia-p25-lines { display: grid; grid-template-columns: auto minmax(0, 1fr); column-gap: 10px; row-gap: 2px; margin: 2px 0 0; padding-left: 26px; font-size: 13px; line-height: 18px; }
#review-panel .decision-what .ia-p25-lines > dt { color: var(--ia-muted); }
#review-panel .decision-what .ia-p25-lines > dd { margin: 0; min-width: 0; color: var(--ia-ink); }
#review-panel .decision-what .ia-p25-lines .ia-p25-value { white-space: nowrap; }
#review-panel .decision-row.decision-settled:not(:has(input:checked)) .ia-point-open { display: none; }
#review-panel .decision-row.decision-settled:not(:has(input:checked)) .ia-point-decided { display: inline-flex; }
#review-panel .decision-row .form { padding: 0; background: none; border: 0; box-shadow: none; }
#review-panel .decision-row fieldset.block { padding: 0; background: none; border: 0; box-shadow: none; }
#review-panel .decision-row fieldset > .wrap:not(.hide) { display: flex; flex-wrap: nowrap; gap: 2px; padding: 2px; border-radius: var(--ia-radius-s); box-shadow: inset 0 0 0 1px var(--ia-control); }
#review-panel .decision-row .wrap > label { position: relative; flex: 1 1 auto; justify-content: center; min-width: 0; min-height: 28px; margin: 0; padding: 2px 6px; font-size: 13px; line-height: 18px; font-weight: 500; white-space: nowrap; background: none; border: 0; border-radius: var(--ia-radius-s); box-shadow: none; }
#review-panel .decision-row .wrap > label > input { position: absolute; width: 1px; height: 1px; margin: 0; opacity: 0; }
#review-panel .decision-row .wrap > label > span { margin: 0; }
#review-panel .decision-row .wrap > label.selected { color: var(--ia-on-accent); background: var(--ia-accent); }
#review-panel .decision-row .wrap > label:has(input:focus-visible) { outline: 2px solid var(--ia-ring); outline-offset: 1px; }
#review-panel .decision-row fieldset[data-full]:has(input:focus-visible)::after { content: attr(data-full); display: block; margin: 4px 2px 0; font-size: 13px; line-height: 18px; color: var(--ia-ink); }
#review-panel .row.decision-foot:not(:has(input)):not(:has(.prose p)) { display: none; }
#review-panel .row.decision-foot { margin: 0; padding-left: 0; gap: 4px 12px; flex-wrap: wrap; }
#review-panel #review-close { position: sticky; bottom: 0; z-index: var(--layer-2); flex: none; gap: 6px; margin-top: auto; padding: 12px 16px; background: var(--ia-surface); box-shadow: 0 -1px 0 var(--ia-line); }
#review-close { position: sticky; bottom: 0; background: var(--ia-surface); }
#review-panel #review-close > .row > button { flex: 1 1 auto; width: 100%; min-width: 0; }
#review-panel #review-left .prose p { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-ink); }
#review-panel #review-answer-row:has(.prose p) { padding: 8px 0 0; background: none; border: 0; border-radius: 0; box-shadow: none; }
#review-panel:has(#review-gone .prose p) .decision-row fieldset { display: none; }
#review-panel:has(#review-gone .prose p) .decision-row .decision-foot { display: none; }
#review-panel:has(#review-gone .prose p) .ia-point-state { display: none; }
#review-panel:has(#review-gone .prose p) #review-close > .row:first-child { display: none; }
#review-panel:has(#review-gone .prose p) #review-left { display: none; }
/* The replies of the suppliers above the decisions (P31, Task 9): each reply a quiet block on the tint with its sender and its time
   above its text, which stands as it was written (its line breaks kept, a long word broken at the edge), and the names of its
   attachments in a list under it; a reply that holds no text, or a file that cannot be read, is one sentence in the same block. */
#review-panel #review-replies { min-width: 0; }
/* The reasons under the field that places a document (P31, second reader's finding 9): the field's choices are short, and the whole reason of
   each order stands here, one line to each, wrapped at the edge of the panel instead of cut off at 1366 pixels. */
#review-panel #review-place-why { min-width: 0; }
#review-panel #review-place-why .ia-place-why-head { margin: 4px 0 2px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel #review-place-why .ia-place-why { margin: 0 0 6px; padding-left: 18px; font-size: 13px; line-height: 18px; color: var(--ia-ink); overflow-wrap: break-word; }
#review-panel .ia-replies-head { margin: 0 0 6px; font-size: 15px; line-height: 20px; color: var(--ia-ink); }
#review-panel .ia-reply-text, #review-panel .ia-reply-none, #review-panel .ia-reply-unreadable { margin: 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); overflow-wrap: break-word; }
#review-panel .ia-reply-text { white-space: pre-wrap; }
#review-panel .ia-reply { margin: 0 0 8px; padding: 8px 12px; background: var(--ia-tint); border-left: 4px solid var(--ia-control); border-radius: var(--ia-radius-s); }
#review-panel .ia-reply-head { margin: 0 0 6px; font-size: 13px; line-height: 18px; color: var(--ia-muted); overflow-wrap: break-word; }
#review-panel .ia-reply-head > strong { color: var(--ia-ink); }
#review-panel .ia-reply-time { white-space: nowrap; }
#review-panel .ia-reply-files-head { margin: 8px 0 2px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .ia-reply-files { margin: 0; padding-left: 18px; font-size: 13px; line-height: 18px; color: var(--ia-ink); overflow-wrap: break-word; }
#review-panel .ia-reply-question { margin: 0 0 4px; padding: 6px 12px; border-left: 4px solid var(--ia-line); }
#review-panel .ia-reply-question-head { margin: 0 0 4px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .ia-reply-question .ia-reply-text { font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .ia-outgoing { margin: 8px 0 0; font-size: 14px; line-height: 20px; }
#review-panel .ia-outgoing > summary { cursor: pointer; color: var(--ia-ink); }
#review-panel .ia-outgoing-subject { margin: 6px 0 4px; font-size: 13px; line-height: 18px; color: var(--ia-muted); overflow-wrap: break-word; }
#review-panel .ia-ai-note { margin: 10px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .ia-ai-part { background: var(--ia-accent-tint); color: inherit; border: 1px solid var(--ia-muted); border-radius: var(--ia-radius-s); padding: 0 2px; }
#review-panel .ia-sr { position: absolute; left: -200vw; white-space: nowrap; }
/* The help beside a point (P31, part 12c): the closed fold of the other prices of a price's article, in the type of the fold "Bron"
   under it, and under a point "no lead time known for the supplier" or "no address for the supplier" a row of its own, indented
   as the point's text is, with the line that says what to do, the field and its button side by side, and the note of the press. */
#review-panel .decision-what .ia-point-earlier { padding-left: 26px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .decision-what .ia-point-earlier > summary { cursor: pointer; color: var(--ia-ring); width: max-content; }
#review-panel .decision-what .ia-point-earlier > ul { margin: 2px 0 0; padding-left: 18px; overflow-wrap: break-word; }
#review-panel .row.decision-help { flex-direction: column; flex-wrap: nowrap; gap: 6px; padding: 0 0 10px 26px; border: 0; align-items: stretch; }
#review-panel .decision-help .ia-help-text { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-ink); overflow-wrap: break-word; }
#review-panel .decision-help .decision-help-field { flex-wrap: nowrap; align-items: end; gap: 8px; min-width: 0; }
#review-panel .decision-help .decision-help-field .form { flex: 1 1 auto; min-width: 0; padding: 0; background: none; border: 0; box-shadow: none; }
#review-panel .decision-help .block.row-note:not(:has(.prose p)) { display: none; }
@media (max-width: 1365.98px) {
  #review-panel { flex: 0 0 360px; width: 360px; max-width: 360px; }
}
@media (max-width: 1099.98px) {
  #review-cases { flex: none; width: 100%; max-width: none; height: auto; }
  #review-none { flex: none; width: 100%; padding: 0; }
  #review-docs { flex: none; width: 100%; padding: 0; }
  #review-case-list { flex: none; overflow-x: auto; padding: 0; -webkit-mask-image: none; mask-image: none; }
  #review-case-list > .wrap:not(.hide) { flex-direction: row; align-items: stretch; }
  #review-case-list .wrap > label { flex: none; width: auto; }
  #review-case-list .ia-case-group { flex: none; flex-direction: column; justify-content: flex-start; }
  #review-none #review-all { flex: none; }
  #review-none #review-all > div:has(#review-all-table) { flex: none; }
  #review-none #review-all > div:has(#review-all-table) > .column { height: auto; }
  #review-none #review-all-table { flex: none; height: 60vh; }
  #review-docs #review-evidence { flex: none; }
  #review-documents { flex: none; }
  #review-documents .doc-view { flex: none; min-height: 50vh; max-height: 75vh; }
  #review-documents .doc-view .grid-wrap { max-height: 70vh; overflow: auto; }
  #review-docs #review-comparison:has(> button.open) { flex: none; max-height: 75vh; }
  #review-work { display: contents; }
  #review-panel { display: contents; }
  #review-panel #review-close { flex-direction: row; flex-wrap: wrap; align-items: center; gap: 2px 12px; padding: 6px 12px; }
  #review-panel #review-close > .row:first-child { flex: none; width: auto; }
  #review-panel #review-close > .row > button { flex: none; width: auto; min-height: 36px; padding: 4px 16px; }
  #review-panel #review-left { flex: 1 1 160px; min-width: 0; }
  #review-panel #review-answer-row { flex-basis: 100%; }
  #review-panel #review-undo { flex-basis: 100%; }
}
"""





# The settings tab made compact (round 2, Task 4, design section 7), so that each section fits one window of 1366 x 768: no line
# between rows and no box around a group, the full width of the section, the rows of "Uw regels" as a label (292 px; 236 px below
# 1366 px), the field with its unit (316 px: a number's field of 84 px, then its unit) and the short help line with its "?"
# (PAGE_JS), whose fold opens as a popover under the line; the digest, "vanaf" and its time on one row, the help of the time and
# of "Uiterlijk" as a short line of these rules (the field's own help stays in the page for a screen reader, at a font size of 0,
# and in full behind the "?"); the save bar a small pane at the right of the first heading, or a whole line under it while it
# holds a refusal, which wraps there; the table of the suppliers in a frame that scrolls inside itself with its head fixed and
# round 1's widths of its columns, the form at the right behind one hairline; the steps of "Postvak en AI" one line each with the
# word of their state and "Openen" (strings of the root in both languages, from aid/review/i18n.py), the save bar of steps 1 to 4
# right under the one that is open; the overview of Exact as a quiet list with the test mode as a switch, the parts' views with
# their fields, column choices and samples in frames that scroll inside themselves and fade at their foot (ia-scroll and ia-fade
# of FRAME_CSS); the log of the assistant fifteen lines of 20 px. A frame's height follows the window's only in a window of at
# least 1100 x 600 px; below that, and so at 200 percent zoom, it is as high as its content and the page scrolls. Below 1200 px a
# rule row stands as round 1 drew it, its help under its label, and the save bar takes a line of its own under the first heading
# (rules on the window's width: the page library drops @container rules from the page's style). The rules begin with the id of
# the sections twice (two ids), so that they weigh more than round 1's rules, which the new looks repeat inside the root of their
# look (aid/review/looks.py); inside @media no comma stands inside brackets. Colours, corners and shadows are style variables only.
# Merged with P26 (5 December 2026): in a window at least 1200 px wide and at most 800 px high the rule rows take 18 px lines and no
# padding, the detail of one change in the save bar stays on one line (cut with an ellipsis; the changed row carries its own mark),
# and with the test mode on (the row of the own addresses shown) the headings and the section's padding are trimmed as at 760 px.
# The own addresses scroll inside a box of three lines (two in such a window). The form of a supplier, with P26's four ticks, is
# tighter there too, and its save button steps aside while the question to remove the supplier stands.
# lane of round 2, Task 4, Instellingen compact: the rule rows under three headings, the save bar, the supplier form, Exact's parts
COMPACT_CSS = "".join(
    f":root{root} {{ " + " ".join(f"--ia-compact-{name}: {json.dumps(STRINGS[code][key], ensure_ascii=False)};" for name, key in (
        ("from", "compact_from"), ("open", "compact_open"), ("state-done", "compact_state:done"),
        ("state-attention", "compact_state:attention"), ("state-problem", "compact_state:problem"),
        ("state-info", "compact_state:info"), ("look", "compact_look"), ("time", "compact_time"))) + " }\n"
    for code, root in (("nl", ""), ("en", '[lang="en"]'))) + """
:root[lang="en"] .ia-both [lang="nl"], :root:not([lang="en"]) .ia-both [lang="en"] { display: none; }
.ia-both .ia-sr { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; white-space: nowrap; opacity: 0; pointer-events: none; }
§ > .tabitem { padding: 4px 24px 8px; }
§ > .tabitem .form { max-width: none; }
§ .ia-help-q { display: inline-grid; place-items: center; box-sizing: border-box; width: 20px; height: 20px; margin: 0 0 0 6px; padding: 0; vertical-align: -4px; font: inherit; font-size: 12px; line-height: 1; font-weight: 700; color: var(--ia-muted); background: none; border: 1.5px solid currentColor; border-radius: 999px; cursor: pointer; }
§ .ia-help-q:hover, § .ia-help-q[aria-expanded="true"] { color: var(--ia-ring); }
§ .ia-help-q:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
§ .form:has(.ia-help-q) + .block.ia-more-block { position: relative; z-index: 30; height: 0; min-height: 0; margin: 0; padding: 0; border: 0; }
§ .form:has(.ia-help-q) + .block.ia-more-block .ia-more > summary { display: none; }
§ .form:has(.ia-help-q) + .block.ia-more-block .ia-more[open] { position: absolute; top: -6px; right: 0; width: min(420px, 100%); box-sizing: border-box; padding: 10px 14px; background: var(--ia-surface); border: 1px solid var(--ia-line-strong); border-radius: var(--ia-radius-m); box-shadow: var(--ia-shadow); }
§ .form:has(.ia-help-q) + .block.ia-more-block .ia-more p { max-width: none; margin: 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); }

§ #rules-compact { gap: 0; --ia-cols: 292px 84px 212px minmax(0, 1fr); }
§ #rules-compact .column, § #rules-compact .form { gap: 0; }
§ #rules-compact .ia-compact-head h2 { margin: 0; padding: 8px 0 2px; font-size: 17px; line-height: 24px; font-weight: 600; border: 0; }
§ #rules-first-head { align-items: center; justify-content: space-between; flex-wrap: nowrap; gap: 8px 16px; min-height: 44px; }
§ #rules-first-head > .block { flex: 0 0 auto; width: auto; min-width: 0; white-space: nowrap; }
§ #rules-first-head > #rules-savebar { white-space: normal; }
§ #rules-first-head .ia-compact-head h2 { padding-top: 2px; }
§ #rules-first-head:has(#settings-buyer-note.tone-problem) { flex-wrap: wrap; }
§ #rules-first-head:has(#settings-buyer-note.tone-problem) > #rules-savebar { flex: 1 1 100%; flex-wrap: wrap; margin: 0 0 4px; }
§ #rules-first-head:has(#settings-buyer-note.tone-problem) > #rules-savebar > .column { flex: 1 1 100%; }
§ #rules-compact .block.ia-row { max-width: none; padding: 1px 0; }
§ #rules-compact .block.ia-row > label.container { --ia-under: 316px; grid-template-columns: var(--ia-cols); grid-template-rows: auto auto; column-gap: 20px; align-items: center; }
§ #rules-compact .block.ia-row > label.container > [data-testid="block-info"] { grid-column: 1; grid-row: 1; margin: 0; font-size: 15px; line-height: 20px; font-weight: 400; color: var(--ia-ink); }
§ #rules-compact .block.ia-row > label.container > .info-text { grid-column: 4; grid-row: 1; margin: 0; font-size: 14px; line-height: 20px; }
§ #rules-compact .block.ia-row > label.container > .input-container { grid-column: 2 / span 2; grid-row: 1 / span 2; }
§ #rules-compact .block.ia-row.ia-row-narrow > label.container > .input-container { grid-column: 2; }
§ #rules-compact .block.ia-row.ia-unit > label.container::after { grid-column: 3; grid-row: 1; align-self: center; padding-top: 0; }
§ #rules-compact .block.ia-row textarea { max-height: 34px; padding-top: 6px; padding-bottom: 6px; font-size: 15px; line-height: 20px; }
§ #settings-own-addresses .block.ia-row textarea { max-height: 72px; overflow-y: auto; }
§ #rules-compact .block.ia-row:has(> label.checkbox-container) { display: grid; grid-template-columns: var(--ia-cols); grid-template-rows: auto auto; column-gap: 20px; align-items: center; }
§ #rules-compact .block.ia-row > label.checkbox-container { display: contents; }
§ #rules-compact .block.ia-row > label.checkbox-container > .label-text { grid-column: 1; grid-row: 1; margin: 0; font-size: 15px; line-height: 20px; font-weight: 400; color: var(--ia-ink); cursor: pointer; }
§ #rules-compact .block.ia-row > label.checkbox-container > input { grid-column: 2; grid-row: 1; justify-self: start; margin: 0; }
§ #rules-compact .block.ia-row:has(> label.checkbox-container) > .info-text { grid-column: 3 / span 2; grid-row: 1; margin: 0; font-size: 14px; line-height: 20px; }
§ #rules-compact .block.ia-row.ia-changed > label.checkbox-container::after { grid-column: 2 / span 3; grid-row: 2; justify-self: start; margin: 2px 0 0; }
§ #rules-compact fieldset.block.ia-row { --ia-under: 316px; grid-template-columns: var(--ia-cols); grid-template-rows: auto auto; column-gap: 20px; align-items: center; }
§ #rules-compact fieldset.block.ia-row > [data-testid="block-info"] { grid-column: 1; grid-row: 1; font-size: 15px; line-height: 20px; font-weight: 400; color: var(--ia-ink); }
§ #rules-compact fieldset.block.ia-row > .info-text { grid-column: 4; grid-row: 1; margin: 0; font-size: 14px; line-height: 20px; }
§ #rules-compact fieldset.block.ia-row > .wrap { grid-column: 2 / span 2; grid-row: 1; display: inline-flex; flex-wrap: wrap; gap: 0; width: max-content; max-width: 100%; padding: 2px; border: 1px solid var(--ia-control); border-radius: var(--ia-radius-m); }
§ #rules-compact fieldset.block.ia-row > .wrap > label { margin: 0; padding: 3px 8px; min-height: 0; font-size: 14px; line-height: 22px; background: none; border: 1px solid transparent; border-radius: var(--ia-radius-s); box-shadow: none; }
§ #rules-compact fieldset.block.ia-row > .wrap > label.selected { font-weight: 600; background: var(--ia-accent-tint); border-color: var(--ia-accent); }
§ #rules-compact fieldset.block.ia-row > .wrap > label input { position: absolute; width: 1px; height: 1px; margin: 0; opacity: 0; }
§ #rules-compact fieldset.block.ia-row > .wrap > label:has(input:focus-visible) { outline: 2px solid var(--ia-ring); outline-offset: 1px; }
§ #rules-compact fieldset.block.ia-row.ia-changed::before, § #rules-compact fieldset.block.ia-row.ia-refused::before { grid-column: 2 / span 3; grid-row: 2; }
§ #rules-digest-row { position: relative; flex-wrap: nowrap; align-items: center; gap: 0 12px; }
§ #rules-digest-row > .form:has(fieldset) { flex: 0 0 auto; width: auto; min-width: 0; max-width: max-content; }
§ #rules-digest-row > .form:has(fieldset) > fieldset.block.ia-row { grid-template-columns: 292px max-content max-content; column-gap: 20px; }
§ #rules-digest-row fieldset.block.ia-row > .wrap { grid-column: 2; }
§ #rules-digest-row fieldset.block.ia-row > .info-text { grid-column: 3; max-width: none; margin-left: -8px; font-size: 0; line-height: 0; }
§ #rules-digest-row > .form:has(.ia-row-narrow) { flex: 1 1 0; min-width: 0; }
§ #rules-digest-row > .block.ia-more-block { position: static; flex: 0 0 0; width: 0; }
§ #rules-digest-row > .block.ia-more-block .ia-more[open] { top: 100%; }
§ #rules-digest-row .block.ia-row.ia-row-narrow > label.container { grid-template-columns: auto 72px minmax(0, 1fr); column-gap: 8px; }
§ #rules-digest-row .block.ia-row.ia-row-narrow > label.container::before { content: var(--ia-compact-from); grid-column: 1; grid-row: 1; font-size: 15px; line-height: 20px; color: var(--ia-muted); }
§ #rules-digest-row .block.ia-row.ia-row-narrow > label.container > [data-testid="block-info"] { position: absolute; width: 1px; height: 1px; margin: 0; white-space: nowrap; opacity: 0; pointer-events: none; }
§ #rules-digest-row .block.ia-row.ia-row-narrow > label.container > .input-container { grid-column: 2; }
§ #rules-digest-row .block.ia-row.ia-row-narrow > label.container > .info-text { grid-column: 3; max-width: none; font-size: 0; line-height: 0; }
§ #rules-digest-row .block.ia-row.ia-row-narrow > label.container > .info-text::before { content: var(--ia-compact-time) "\\00A0"; font-size: 14px; line-height: 20px; }
§ #rules-compact .info-text > .ia-help-q { width: 18px; height: 18px; margin: 1px 0 0 6px; font-size: 11px; vertical-align: top; }
§ #rules-compact .ia-rules-limit p { margin: 2px 0 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
§ #look-part { margin: 0; }
§ #rules-compact #look-part fieldset.block.ia-row { grid-template-columns: 292px max-content minmax(0, 1fr); }
§ #rules-compact #look-part fieldset.block.ia-row > .wrap { grid-column: 2; flex-wrap: nowrap; }
§ #rules-compact #look-part fieldset.block.ia-row > .info-text { grid-column: 3; grid-row: 1; max-width: none; font-size: 0; line-height: 0; }
§ #rules-compact #look-part fieldset.block.ia-row > .info-text::before { content: var(--ia-compact-look) "\\00A0"; font-size: 14px; line-height: 20px; }
§ #settings-own-addresses { gap: 0; }
@media (min-width: 1200px) and (max-height: 800px) {
  #settings-sections#settings-sections #rules-compact .block.ia-row { padding: 0; }
  #settings-sections#settings-sections #rules-compact .block.ia-row > label.container > [data-testid="block-info"] { line-height: 18px; }
  #settings-sections#settings-sections #rules-compact .block.ia-row > label.container > .info-text { line-height: 18px; }
  #settings-sections#settings-sections #rules-compact fieldset.block.ia-row > [data-testid="block-info"] { line-height: 18px; }
  #settings-sections#settings-sections #rules-compact fieldset.block.ia-row > .info-text { line-height: 18px; }
  #settings-sections#settings-sections #rules-compact .block.ia-row > label.checkbox-container > .label-text { line-height: 18px; }
  #settings-sections#settings-sections #rules-compact .block.ia-row:has(> label.checkbox-container) > .info-text { line-height: 18px; }
  #settings-sections#settings-sections #rules-digest-row .block.ia-row.ia-row-narrow > label.container > .info-text::before { line-height: 18px; }
  #settings-sections#settings-sections #rules-savebar .ia-changes-count { line-height: 18px; }
  #settings-sections#settings-sections #rules-savebar .ia-changes-detail { flex: 1 1 100%; min-width: 0; overflow-x: clip; white-space: nowrap; text-overflow: ellipsis; line-height: 16px; }
  #settings-sections#settings-sections #rules-compact .block.ia-row.ia-changed > label.container > .input-container::before { margin-top: 2px; line-height: 16px; }
  #settings-sections#settings-sections #rules-compact .block.ia-row.ia-changed > label.checkbox-container::after { margin-top: 2px; line-height: 16px; }
  #settings-sections#settings-sections #rules-compact fieldset.block.ia-row.ia-changed::before { margin-top: 2px; line-height: 16px; }
  #settings-sections#settings-sections #settings-own-addresses .block.ia-row textarea { max-height: 52px; }
  #settings-sections#settings-sections:has(#settings-own-addresses) #rules-compact .ia-compact-head h2 { padding-top: 0; padding-bottom: 0; }
  #settings-sections#settings-sections:has(#settings-own-addresses) #rules-first-head { min-height: 34px; }
  #settings-sections#settings-sections:has(#settings-own-addresses) > .tabitem:has(#rules-compact) { padding-top: 0; padding-bottom: 4px; }
}
@media (min-width: 1200px) and (max-height: 760px) {
  #settings-sections#settings-sections #rules-compact .ia-compact-head h2 { padding-top: 0; padding-bottom: 0; }
  #settings-sections#settings-sections #rules-first-head { min-height: 34px; }
  #settings-sections#settings-sections > .tabitem:has(#rules-compact) { padding-top: 0; padding-bottom: 4px; }
}
@media (max-width: 1365.98px) {
  #settings-sections#settings-sections #rules-compact { --ia-cols: 236px 84px 156px minmax(0, 1fr); }
  #settings-sections#settings-sections #rules-digest-row > .form > fieldset.block.ia-row { grid-template-columns: 236px max-content max-content; }
  #settings-sections#settings-sections #rules-compact #look-part fieldset.block.ia-row { grid-template-columns: 236px max-content minmax(0, 1fr); }
}
@media (max-width: 1199.98px) {
  #settings-sections#settings-sections #rules-compact .block.ia-row > label.container { grid-template-columns: minmax(0, 1fr) 244px; }
  #settings-sections#settings-sections #rules-compact .block.ia-row.ia-row-narrow > label.container { grid-template-columns: minmax(0, 1fr) 96px 136px; }
  #settings-sections#settings-sections #rules-compact .block.ia-row > label.container > .info-text { grid-column: 1; grid-row: 2; }
  #settings-sections#settings-sections #rules-compact .block.ia-row:has(> label.checkbox-container) { grid-template-columns: minmax(0, 1fr) 244px; }
  #settings-sections#settings-sections #rules-compact .block.ia-row:has(> label.checkbox-container) > .info-text { grid-column: 1; grid-row: 2; }
  #settings-sections#settings-sections #rules-compact .block.ia-row > label.container > .input-container { grid-column: 2; }
  #settings-sections#settings-sections #rules-compact .block.ia-row.ia-unit > label.container::after { grid-column: 3; }
  #settings-sections#settings-sections #rules-compact fieldset.block.ia-row { grid-template-columns: minmax(0, 1fr); }
  #settings-sections#settings-sections #rules-compact fieldset.block.ia-row > .info-text { grid-column: 1; grid-row: 3; }
  #settings-sections#settings-sections #rules-compact fieldset.block.ia-row > .wrap { grid-column: 1; grid-row: 2; }
  #settings-sections#settings-sections #rules-compact .block.ia-row.ia-unit > label.container::after { grid-row: 1 / span 2; align-self: center; }
  #settings-sections#settings-sections #rules-digest-row { flex-wrap: wrap; }
  #settings-sections#settings-sections #rules-digest-row > .form:has(fieldset) { flex: 1 1 100%; max-width: none; }
  #settings-sections#settings-sections #rules-digest-row > .form:has(.ia-row-narrow) { flex: 1 1 100%; }
  #settings-sections#settings-sections #rules-digest-row > .form:has(fieldset) > fieldset.block.ia-row { grid-template-columns: max-content minmax(0, 1fr); }
  #settings-sections#settings-sections #rules-digest-row > .form:has(fieldset) > fieldset.block.ia-row > [data-testid="block-info"] { grid-column: 1 / span 2; }
  #settings-sections#settings-sections #rules-digest-row > .form:has(fieldset) > fieldset.block.ia-row > .wrap { grid-column: 1; grid-row: 2; }
  #settings-sections#settings-sections #rules-digest-row > .form:has(fieldset) > fieldset.block.ia-row > .info-text { grid-column: 2; grid-row: 2; margin-left: 0; }
  #settings-sections#settings-sections #rules-digest-row .block.ia-row.ia-row-narrow > label.container { grid-template-columns: auto 96px minmax(0, 1fr); }
  #settings-sections#settings-sections #rules-digest-row .block.ia-row.ia-row-narrow > label.container > .input-container { grid-column: 2; grid-row: 1; }
  #settings-sections#settings-sections #rules-digest-row .block.ia-row.ia-row-narrow > label.container > .info-text { grid-column: 3; grid-row: 1; }
  #settings-sections#settings-sections #rules-compact #look-part fieldset.block.ia-row { grid-template-columns: minmax(0, 1fr); }
  #settings-sections#settings-sections #rules-compact #look-part fieldset.block.ia-row > .wrap { grid-column: 1; grid-row: 2; flex-wrap: wrap; }
  #settings-sections#settings-sections #rules-compact #look-part fieldset.block.ia-row > .info-text { grid-column: 1; grid-row: 3; }
}

§ #rules-savebar { position: static; flex: 0 1 auto; width: auto; min-width: 0; margin: 0 0 0 auto; padding: 1px 2px 1px 12px; flex-wrap: nowrap; align-items: center; gap: 2px 8px; background: var(--ia-tint); border: 1px solid var(--ia-line); border-radius: var(--ia-radius-m); box-shadow: none; }
§ #rules-savebar > .column { flex: 1 1 auto; width: auto; min-width: 0; flex-direction: row; flex-wrap: wrap; align-items: center; gap: 0 12px; }
§ #rules-savebar .ia-changes { flex-direction: row; flex-wrap: wrap; align-items: baseline; gap: 0 6px; }
§ #rules-savebar .ia-changes-count { font-size: 14px; line-height: 20px; white-space: nowrap; }
§ #rules-savebar .ia-changes-detail { padding-left: 0; font-size: 13px; line-height: 18px; }
§ #rules-savebar .ia-changes-detail::before { content: "\\00B7\\00A0"; }
§ #rules-savebar .block.ia-answer .prose p { font-size: 14px; line-height: 20px; }
§ #rules-savebar > button { flex: 0 0 auto; min-width: 0; min-height: 32px; padding: 4px 12px; }
§ #rules-savebar > button.primary { min-width: 0; }
§ #rules-savebar > #rules-undo { color: var(--ia-ring); background: none; border-color: transparent; box-shadow: none; }
§ #rules-savebar > #rules-undo:hover { text-decoration: underline; }
@media (max-width: 1199.98px) {
  #settings-sections#settings-sections #rules-first-head { flex-wrap: wrap; }
  #settings-sections#settings-sections #rules-first-head > .block { flex: 1 1 100%; white-space: normal; }
  #settings-sections#settings-sections #rules-savebar { flex: 1 1 100%; flex-wrap: wrap; margin: 0; }
  #settings-sections#settings-sections #rules-savebar > .column { flex: 1 1 100%; }
}

§ #suppliers-head { align-items: center; flex-wrap: nowrap; gap: 8px 16px; }
§ #suppliers-tools { flex: 0 1 auto; width: auto; flex-wrap: nowrap; gap: 8px 16px; }
§ #suppliers-search { flex: 0 0 240px; min-width: 0; }
§ #suppliers-count { flex: 0 1 auto; white-space: nowrap; }
§ #suppliers-help-q { position: relative; flex: 0 0 auto; width: auto; }
§ #suppliers-add { margin-left: auto; }
§ #suppliers-body { flex-wrap: nowrap; align-items: stretch; gap: 0; margin-top: 8px; }
§ #suppliers-list { flex: 1 1 0; min-width: 0; max-width: none; }
§ #supplier-form { flex: 0 0 360px; min-width: 0; position: static; gap: 10px; margin-left: 24px; padding-left: 24px; border-left: 1px solid var(--ia-line); }
§ #supplier-form-head { align-items: center; flex-wrap: nowrap; gap: 8px; }
§ #supplier-form-head > .block { flex: 1 1 auto; min-width: 0; }
§ #supplier-form-close { flex: 0 0 auto; width: auto; min-width: 0; color: var(--ia-ring); background: none; border-color: transparent; box-shadow: none; }
§ #supplier-form-close:hover { text-decoration: underline; }
§ #supplier-form-title .ia-supplier-title { padding: 0; border-bottom: 0; }
§ .ia-suppliers-scroll { overflow: auto; }
§ .ia-suppliers thead th { position: sticky; top: 0; z-index: 1; background: var(--ia-surface); border-top: 0; border-bottom: 1px solid var(--ia-line-strong); }
§ .ia-suppliers td { height: 32px; padding: 6px 8px; border-bottom: 0; }
§ #supplier-form .block > label > span:first-child, § #supplier-form .block > label > [data-testid="block-info"] { margin-bottom: 4px; font-size: 14px; line-height: 20px; font-weight: 400; color: var(--ia-muted); }
§ #supplier-form input:not([type=checkbox]), § #supplier-form textarea { min-height: 0; padding-top: 6px; padding-bottom: 6px; }
§ #supplier-form .block:has(> label.checkbox-container) { padding-top: 0; padding-bottom: 0; }
§ #supplier-form .block > label.checkbox-container { align-items: flex-start; }
§ #supplier-form .block:has(> label.checkbox-container) + .block:has(> label.checkbox-container) { margin-top: -6px; }
§ #supplier-form .block > label.checkbox-container > .label-text { font-size: 14px; line-height: 18px; }
@media (min-width: 1200px) and (max-height: 800px) {
  #settings-sections#settings-sections #supplier-form > .form { gap: 8px; }
  #settings-sections#settings-sections #supplier-form .block:has(> label.checkbox-container) + .block:has(> label.checkbox-container) { margin-top: -4px; }
  #settings-sections#settings-sections #supplier-form > button.primary { padding-top: 6px; padding-bottom: 6px; }
  #settings-sections#settings-sections #supplier-form > #supplier-remove-ask { padding-top: 4px; padding-bottom: 4px; }
  #settings-sections#settings-sections #supplier-remove-confirm { gap: 6px 12px; padding: 8px; }
  #settings-sections#settings-sections #supplier-remove-confirm > button { min-height: 34px; padding-top: 4px; padding-bottom: 4px; }
  #settings-sections#settings-sections #supplier-form:has(#supplier-remove-confirm) > button.primary { display: none; }
}
§ .ia-question { display: inline-block; }
§ .ia-question > summary { display: inline-grid; place-items: center; box-sizing: border-box; width: 20px; height: 20px; padding: 0; font-size: 12px; line-height: 1; font-weight: 700; color: var(--ia-muted); border: 1.5px solid currentColor; border-radius: 999px; }
§ .ia-question > summary .ia-icon { display: none; }
§ .ia-question[open] > summary { color: var(--ia-ring); }
§ .ia-question[open] > p { position: absolute; top: calc(100% + 6px); right: 0; z-index: 30; width: 420px; max-width: calc(100vw - 48px); margin: 0; padding: 10px 14px; font-size: 14px; line-height: 20px; color: var(--ia-ink); background: var(--ia-surface); border: 1px solid var(--ia-line-strong); border-radius: var(--ia-radius-m); box-shadow: var(--ia-shadow); }

§ #mailbox-intro .ia-both, § #exact-intro-line .ia-both { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 12px; margin: 0; font-size: 15px; line-height: 22px; color: var(--ia-muted); }
§ .ia-both > .ia-more > summary { padding: 0; }
§ .ia-both > .ia-more[open] { flex: 1 1 100%; }
§ .ia-both > .ia-more p { max-width: 80ch; margin: 2px 0 6px; }
§ #mailbox-status { max-width: none; margin-top: 4px; }
§ #mailbox-status .ia-status-rows { border-top: 0; }
§ #mailbox-status .ia-status-row { grid-template-columns: 200px auto minmax(0, 1fr) auto; column-gap: 12px; padding: 7px 0; border-bottom: 0; }
§ #mailbox-status .ia-status-label { grid-row: 1; font-weight: 400; }
§ #mailbox-status .ia-status-detail { grid-column: 3; grid-row: 1; }
§ #mailbox-status .ia-status-action { grid-column: 4; grid-row: 1; }
§ #mailbox-setup { max-width: none; margin-top: 8px; }
§ #mailbox-setup h2 { margin: 0; padding: 4px 0; font-size: 17px; line-height: 24px; border: 0; }
§ #mail-step-1 { border-top: 0; }
§ .ia-step { max-width: none; border-bottom: 0; }
§ .ia-step > button.label-wrap { gap: 12px; padding: 7px 0; }
§ .ia-step > button.label-wrap > span:first-child { flex: 1 1 auto; min-width: 0; font-weight: 400; }
§ .ia-step > button.label-wrap::before { order: 1; flex: 0 0 120px; font-size: 15px; line-height: 22px; font-weight: 600; }
§ .ia-step > button.label-wrap > .icon { display: none; }
§ .ia-step > button.label-wrap::after { content: var(--ia-compact-open) "\\00A0\\203A"; order: 2; flex: 0 0 auto; font-size: 15px; line-height: 22px; font-weight: 600; color: var(--ia-ring); }
§ .ia-step > button.label-wrap.open::after { content: "\\2039"; transform: rotate(90deg); }
§ .ia-step.ia-step-done > button.label-wrap::before { content: var(--ia-compact-state-done); color: var(--ia-done); }
§ .ia-step.ia-step-attention > button.label-wrap::before { content: var(--ia-compact-state-attention); color: var(--ia-attention); }
§ .ia-step.ia-step-problem > button.label-wrap::before { content: var(--ia-compact-state-problem); color: var(--ia-problem); }
§ .ia-step.ia-step-info > button.label-wrap::before { content: var(--ia-compact-state-info); color: var(--ia-muted); }
§ #mailbox-savebar { position: static; margin: 0 0 4px 28px; padding: 8px 0; background: none; border: 0; box-shadow: none; backdrop-filter: none; }
§:not(:has(#mail-step-1 > .label-wrap.open, #mail-step-2 > .label-wrap.open, #mail-step-3 > .label-wrap.open, #mail-step-4 > .label-wrap.open)) #mailbox-savebar { display: none; }
§ .column:has(> #mail-step-1 > .label-wrap.open) > #mailbox-savebar { order: 1; }
§ .column:has(> #mail-step-1 > .label-wrap.open) > #mail-step-2 { order: 2; }
§ .column:has(> #mail-step-1 > .label-wrap.open) > #mail-step-3 { order: 2; }
§ .column:has(> #mail-step-1 > .label-wrap.open) > #mail-step-4 { order: 2; }
§ .column:has(> #mail-step-1 > .label-wrap.open) > #mailbox-savebar ~ * { order: 2; }
§ .column:has(> #mail-step-2 > .label-wrap.open) > #mailbox-savebar { order: 1; }
§ .column:has(> #mail-step-2 > .label-wrap.open) > #mail-step-3 { order: 2; }
§ .column:has(> #mail-step-2 > .label-wrap.open) > #mail-step-4 { order: 2; }
§ .column:has(> #mail-step-2 > .label-wrap.open) > #mailbox-savebar ~ * { order: 2; }
§ .column:has(> #mail-step-3 > .label-wrap.open) > #mailbox-savebar { order: 1; }
§ .column:has(> #mail-step-3 > .label-wrap.open) > #mail-step-4 { order: 2; }
§ .column:has(> #mail-step-3 > .label-wrap.open) > #mailbox-savebar ~ * { order: 2; }
§ .ia-mailbox-code { max-width: none; margin: 8px 0 0; padding: 4px 0; }
§ .ia-mailbox-code > label.container { grid-template-columns: 244px minmax(0, 380px) minmax(0, 1fr); grid-template-rows: auto; column-gap: 16px; align-items: center; }
§ .ia-mailbox-code > label.container > [data-testid="block-info"] { grid-column: 1; grid-row: 1; font-weight: 400; color: var(--ia-ink); }
§ .ia-mailbox-code > label.container > .input-container { grid-column: 2; grid-row: 1; }
§ .ia-mailbox-code > label.container > .icon-button-wrapper { position: relative; top: auto; right: auto; grid-column: 2; grid-row: 1; justify-self: end; align-self: center; z-index: 1; margin-right: 6px; }
§ .ia-mailbox-code > label.container > .info-text { grid-column: 3; grid-row: 1; margin: 0; }
§ #mailbox-intro .html-container, § #exact-intro-line .html-container { padding: 0; }

§ #exact-state-head, § #exact-overview-state, § #exact-overview-parts, § #exact-overview-switch { max-width: none; }
§ #exact-block .ia-exact-rows { border-top: 0; }
§ #exact-block .ia-status-row { padding: 4px 0; border-bottom: 0; }
§ #exact-overview-state .ia-status-label { flex: 0 0 min(46%, 464px); color: var(--ia-muted); }
§ #exact-overview-parts .ia-status-row { display: grid; grid-template-columns: minmax(0, 232px) minmax(0, 1fr) 200px auto; column-gap: 16px; align-items: center; }
§ #exact-overview-parts .ia-status-label { grid-column: 1; grid-row: 1; }
§ #exact-overview-parts .ia-status-detail { grid-column: 2; grid-row: 1; }
§ #exact-overview-parts .ia-status-state { grid-column: 3; grid-row: 1; }
§ #exact-overview-parts .ia-status-action { grid-column: 4; grid-row: 1; }
§ #exact-block .ia-exact-subhead { margin: 12px 0 4px; }
§ #exact-overview-switch { padding-bottom: 0; border-bottom: 0; }
§ #exact-state-head > button { min-height: 32px; padding: 4px 12px; font-size: 14px; }
§ #exact-overview-switch .form > .block { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; padding: 4px 0; }
§ #exact-overview-switch .form > .block > .info-text { max-width: none; margin: 0; font-size: 0; line-height: 0; }
§ #exact-overview-switch .form:has(.ia-help-q) + .block.ia-more-block .ia-more[open] { top: auto; bottom: 36px; right: auto; left: 0; }
§ #exact-overview-switch input[type="checkbox"] { appearance: none; position: relative; flex: none; width: 36px; height: 20px; margin: 0; background: var(--ia-control); border: 0; border-radius: 999px; box-shadow: none; cursor: pointer; }
§ #exact-overview-switch input[type="checkbox"]::before { content: ""; position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; background: var(--ia-surface); border-radius: 999px; transition: left 0.15s; }
§ #exact-overview-switch input[type="checkbox"]:checked { background: var(--ia-accent); }
§ #exact-overview-switch input[type="checkbox"]:checked::before { left: 18px; }
§ #exact-overview-switch input[type="checkbox"]:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
§ #exact-block .ia-scroll { overflow: auto; }
§ #exact-block .ia-step-nav { max-width: none; }
§ #exact-block .ia-exact-savebar { position: static; margin: 8px 0 0; padding: 0; background: none; border: 0; box-shadow: none; backdrop-filter: none; }
§ #exact-po-main .block.ia-row { padding: 2px 0; }
§ #exact-po-main .block.ia-row textarea { max-height: 34px; padding-top: 6px; padding-bottom: 6px; line-height: 20px; }
§ #exact-block .ia-exact-title + .block p { max-width: none; font-size: 15px; line-height: 22px; }
§ #exact-block .upload-container.boundedheight { height: auto; }
§ #exact-block .upload-container > .wrap { min-height: 96px; padding: 8px; font-size: 15px; line-height: 20px; }
§ #exact-block #exact-po-step-2, § #exact-export-step-2, § #exact-articles-step-2 { overflow: auto; padding-right: 8px; }
§ #exact-view-po, § #exact-view-export, § #exact-view-articles, § #exact-view-numbers, § #export-part, § #articles-part { gap: 8px; }
§ #exact-block [id^="exact-stepper-"] { padding-top: 0; padding-bottom: 0; }
§ #exact-block [id^="exact-step-nav-"] { padding-top: 0; }
§ #exact-block .ia-exact-savebar > button { min-height: 36px; padding: 6px 14px; }
§ #exact-po-work > #exact-po-sample { max-width: 42%; }
§ #exact-export-step-1, § #exact-articles-step-1 { flex-direction: row; flex-wrap: wrap; align-items: flex-start; gap: 8px 16px; }
§ #exact-export-step-1 > .block, § #exact-articles-step-1 > .block { flex: 2 1 360px; min-width: 0; }
§ #exact-export-step-1 > .form, § #exact-articles-step-1 > .form { flex: 1 1 220px; min-width: 0; }
§ #export-part, § #articles-part { flex-direction: row; flex-wrap: wrap; align-items: center; column-gap: 16px; }
§ #export-part > *, § #articles-part > * { flex: 1 1 100%; min-width: 0; }
§ #export-part > [id^="exact-step-nav-"], § #articles-part > [id^="exact-step-nav-"] { flex: 1 1 0; min-width: 420px; }
§ #export-part > .ia-exact-savebar, § #articles-part > .ia-exact-savebar { flex: 0 1 auto; margin: 0; }
§ #exact-po-main .block.ia-row > label.container > [data-testid="block-info"], § #exact-export-step-2 .block > label > [data-testid="block-info"], § #exact-articles-step-2 .block > label > [data-testid="block-info"] { font-size: 14px; line-height: 20px; font-weight: 400; }

§ > .tabitem:has(#assistant-refresh-row) { position: relative; }
§ #assistant-status { max-width: none; }
§ #assistant-status .ia-state-lead { max-width: calc(100% - 520px); min-height: 36px; margin: 0 0 8px; }
§ #assistant-status .ia-status-rows { border-top: 0; }
§ #assistant-status .ia-status-row { grid-template-columns: 224px auto minmax(0, 1fr); column-gap: 12px; padding: 7px 0; border-bottom: 0; }
§ #assistant-status .ia-status-label { grid-row: 1; font-weight: 400; }
§ #assistant-status .ia-status-detail { grid-column: 3; grid-row: 1; }
§ #assistant-refresh-row { position: absolute; top: 6px; right: 24px; z-index: 1; max-width: 520px; margin: 0; flex-direction: row-reverse; flex-wrap: nowrap; align-items: center; gap: 12px; }
§ #assistant-refresh-row > .block { flex: 0 1 auto; }
§ #assistant-log-box { max-width: none; margin-top: 12px; gap: 4px; }
§ #assistant-log textarea { line-height: 20px; padding: 10px 14px; }
@media (min-width: 1100px) and (min-height: 600px) {
  #settings-sections#settings-sections .ia-suppliers-scroll { max-height: calc(100vh - 230px); }
  #settings-sections#settings-sections #exact-block .ia-scroll { max-height: calc(100vh - 300px); }
  #settings-sections#settings-sections #exact-block #exact-po-sample { max-height: calc(100vh - 290px); }
  #settings-sections#settings-sections #exact-block #exact-po-step-2 { max-height: calc(100vh - 380px); }
  #settings-sections#settings-sections #exact-view-export:has(#exact-export-step-1) #exact-export-sample { max-height: calc(100vh - 510px); }
  #settings-sections#settings-sections #exact-view-articles:has(#exact-articles-step-1) #exact-articles-sample { max-height: calc(100vh - 510px); }
  #settings-sections#settings-sections #exact-block #exact-export-step-2 { max-height: calc((100vh - 360px) * 0.55); }
  #settings-sections#settings-sections #exact-block #exact-articles-step-2 { max-height: calc((100vh - 360px) * 0.55); }
  #settings-sections#settings-sections #exact-view-export:has(#exact-export-step-2) #exact-export-sample { max-height: calc((100vh - 360px) * 0.45); }
  #settings-sections#settings-sections #exact-view-articles:has(#exact-articles-step-2) #exact-articles-sample { max-height: calc((100vh - 360px) * 0.45); }
}
@media (max-width: 1099.98px) {
  #settings-sections#settings-sections #assistant-refresh-row { position: static; max-width: none; flex-direction: row; }
  #settings-sections#settings-sections #assistant-status .ia-state-lead { max-width: none; }
  #settings-sections#settings-sections #suppliers-body { flex-wrap: wrap; }
  #settings-sections#settings-sections #supplier-form { flex: 1 1 100%; margin: 16px 0 0; padding: 16px 0 0; border-left: 0; border-top: 1px solid var(--ia-line); }
  #settings-sections#settings-sections #suppliers-head, #settings-sections#settings-sections #suppliers-tools { flex-wrap: wrap; }
}
@media (max-width: 899.98px) {
  #settings-sections#settings-sections #mailbox-status .ia-status-row, #settings-sections#settings-sections #assistant-status .ia-status-row { grid-template-columns: minmax(0, 1fr); }
  #settings-sections#settings-sections #mailbox-status .ia-status-detail { grid-column: 1; grid-row: 3; }
  #settings-sections#settings-sections #mailbox-status .ia-status-action { grid-column: 1; grid-row: 4; }
  #settings-sections#settings-sections #assistant-status .ia-status-detail { grid-column: 1; grid-row: 3; }
  #settings-sections#settings-sections .ia-mailbox-code > label.container { grid-template-columns: minmax(0, 1fr); }
  #settings-sections#settings-sections .ia-mailbox-code > label.container > .info-text { grid-column: 1; grid-row: 2; }
  #settings-sections#settings-sections .ia-mailbox-code > label.container > .input-container { grid-column: 1; grid-row: 3; }
  #settings-sections#settings-sections .ia-mailbox-code > label.container > .icon-button-wrapper { grid-column: 1; grid-row: 3; }
  #settings-sections#settings-sections #exact-overview-parts .ia-status-row { grid-template-columns: minmax(0, 1fr) auto; }
}
@media (min-width: 1200px) and (max-width: 1365.98px) {
  #settings-sections#settings-sections #rules-digest-row > .form:has(fieldset) > fieldset.block.ia-row { grid-template-columns: 236px max-content max-content; }
  #settings-sections#settings-sections #exact-block .ia-status-row { padding: 2px 0; }
  #settings-sections#settings-sections #exact-block .ia-exact-subhead { margin: 8px 0 2px; }
}
""".replace("§", "#settings-sections#settings-sections")





# lane of round 2, Task 5, the other tabs: In Exact invoeren, Bestanden and Prijslijst
OTHER_CSS = """
/* The other tabs (design section 8), each one window high at 1366 x 768. In Exact invoeren: the note about Exact on one line with
   "Lijst vernieuwen" a quiet button at its right; the tick-all with its count, the two actions and the line of a copy on one line;
   the open changes as one table that fills the rest of the window and scrolls inside itself, its head fixed, one hairline under
   the head and quiet rows, a ticked row tinted, a row's note one line with its icon; the group of tick boxes of today hidden (its
   carrier); the two pairs of today under the table, each as wide as its label, its dropdown of 280 px and its button, side by side
   where both fit and else one under the other, so that no chosen value is cut; the confirmations and the handled changes side by side under them, each scrolling inside its 216 px, the
   handled changes as one list to pick from (the bullets of today's text hidden, its heading and its sentence kept). Bestanden: no
   card, the title and the introduction on one line, a drop zone of 120 px with "Aan de assistent geven" beside it, the page's own
   words drawn over the page library's (--ia-files-drop, --ia-files-types, from files-words, a style element in the page's
   head), the table of what was handled
   scrolling inside the rest of the window. Prijslijst: the notice of columns not set as a quiet line with "Instellen" beside it;
   while set, the workflow in two columns, on the left (440 px) the supplier, the export (its drop zone of 64 px beside its button
   shows its label only, which takes its height), the price list (its drop zone with its label and the page's words under it)
   with its five column choices one under the other, each value whole in 13 px, and "Bekijken", on the right the comparison with its count line and "Op de lijst In Exact invoeren
   zetten" under the rows, the introduction above them until a list is viewed, the left column kept to the top, the comparison's
   rows quiet, without a line under each. Below 1366 px (1280 x 720) the left column is 480 px and its parts a little closer and
   lower, so that a viewed list fits the window; below 1100 px the table of In Exact invoeren is as high as its rows up to 70
   percent of the window, its head and sideways scrollbar in reach. A rule that must outweigh a look's repaint of
   today's card names its element by two ids. The page library writes flex-grow on a column and a form block in their own style
   attribute, which no rule of these outweighs: so the table of In Exact invoeren takes the free height by a weight
   of 1000 against the columns' 1, and the two parts under it are grids, which leave flex-grow aside. */
.tabitem > .column:has(> #hand-table) { gap: 10px; }
#hand-rows { display: none; }
#hand-rows-set { display: none; }
.form:has(> #hand-rows) { display: none; }
#hand-lower ~ .block { display: none; }
#hand-table > .html-container, #hand-copy > .html-container { padding: 0; }
#hand-head { align-items: center; flex-wrap: nowrap; gap: 12px; }
#hand-head > .column { min-width: 0; }
#hand-head > .column:last-child { flex: 0 0 auto; }
#hand-intro .prose p { margin: 0; }
#hand-intro .prose p, #files-intro .prose p { max-width: none; }
.column:has(> #hand-intro) + .column > button.secondary { min-width: 0; min-height: 32px; padding: 4px 8px; font-weight: 500; color: var(--ia-ring); background: none; border-color: transparent; box-shadow: none; }
.column:has(> #hand-intro) + .column > button.secondary:hover { background: var(--ia-accent-tint); }
#hand-actions#hand-actions { position: static; padding: 0; margin: 0; background: none; backdrop-filter: none; flex-direction: row; flex-wrap: wrap; align-items: center; gap: 4px 16px; }
#hand-actions > .row { flex: 0 1 auto; flex-wrap: nowrap; width: auto; align-items: center; gap: 8px; }
#hand-actions > .row > button { flex: 0 0 auto; width: auto; min-width: 0; min-height: 36px; padding: 6px 14px; }
#hand-actions #hand-note, #hand-actions #hand-copy { flex: 1 1 200px; min-width: 0; }
#hand-actions #hand-copy-said:not(:empty) { margin: 0; text-align: right; }
#hand-table { display: flex; flex-direction: column; flex: 1000 1 0; min-height: 120px; }
#hand-table > .html-container, #hand-table > .html-container > div { display: flex; flex-direction: column; flex: 1 1 0; min-height: 0; }
#hand-table .ia-hand-frame { display: flex; flex-direction: column; flex: 1 1 0; min-height: 0; }
#hand-table .ia-hand-tools { flex: 0 0 auto; padding: 0 0 4px 10px; }
.ia-tick-all { display: inline-flex; align-items: center; gap: 10px; min-height: 28px; font-size: 14px; color: var(--ia-muted); white-space: nowrap; font-variant-numeric: tabular-nums; cursor: pointer; }
#hand-table .ia-hand-scroll { flex: 1 1 0; min-height: 0; overflow: auto; scrollbar-width: thin; background: var(--ia-surface); border-radius: var(--ia-radius-m); }
#hand-table:not(:has(table)) { flex: 0 0 auto; min-height: 0; }
#hand-actions > .ia-hand-tools { flex: 0 0 auto; width: auto; padding: 0 0 0 10px; }
.ia-hand-table { width: 100%; margin: 0; padding: 0; border-collapse: separate; border-spacing: 0; font-size: 14px; line-height: 20px; font-variant-numeric: tabular-nums; }
.ia-hand-table th { position: sticky; top: 0; z-index: 1; padding: 6px 10px; text-align: left; font-size: 13px; font-weight: 600; color: var(--ia-muted); background: var(--ia-surface); box-shadow: inset 0 -1px 0 var(--ia-line-strong); white-space: nowrap; }
.ia-hand-table td { padding: 3px 10px; vertical-align: middle; white-space: nowrap; color: var(--ia-ink); }
.ia-hand-table .ia-r { text-align: right; }
.ia-hand-table .ia-old, .ia-hand-table .ia-hand-arrow, .ia-hand-table .ia-muted { color: var(--ia-muted); }
.ia-hand-table .ia-hand-arrow { width: 16px; padding-inline: 0; }
.ia-hand-table .ia-hand-tick { width: 28px; padding-right: 0; }
.ia-hand-table input.ia-hand-tick, #hand-tick-all-box { appearance: auto; width: 16px; height: 16px; margin: 0; accent-color: var(--ia-accent); background: none; border: 0; box-shadow: none; cursor: pointer; }
.ia-hand-table tr.ia-ticked td { background: var(--ia-accent-tint); }
.ia-hand-table tr.ia-hand-row:hover td { background: var(--ia-tint); }
.ia-hand-table tr.ia-hand-row.ia-ticked:hover td { background: var(--ia-accent-tint); }
.ia-hand-table tr.ia-hand-note td { padding-top: 0; padding-bottom: 6px; font-size: 13px; line-height: 18px; color: var(--ia-attention); white-space: normal; }
.ia-hand-table tr.ia-hand-note .ia-icon { display: inline-block; width: 14px; height: 14px; margin-right: 6px; vertical-align: -2px; }
.ia-hand-table .ia-hand-back { font-weight: 600; color: var(--ia-attention); }
.ia-hand-table .ia-sr { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; white-space: nowrap; border: 0; opacity: 0; }
.ia-copy { display: inline-flex; align-items: center; gap: 6px; min-height: 26px; margin: -3px 0 -3px -8px; padding: 0 6px 0 8px; font: inherit; color: var(--ia-ink); background: none; border: 1px solid transparent; border-radius: var(--ia-radius-s); cursor: pointer; }
.ia-copy .ia-icon { width: 14px; height: 14px; color: var(--ia-muted); }
.ia-copy:hover { background: var(--ia-surface); border-color: var(--ia-control); }
.ia-copy:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 1px; }
.ia-copy.copied { border-color: var(--ia-done); }
.ia-copy.copied .ia-icon { color: var(--ia-done); }
.ia-copy.refused { border-color: var(--ia-problem); }
#hand-pairs { flex-wrap: wrap; align-items: flex-end; gap: 8px 16px; }
#hand-pairs > .row { flex: 0 1 auto; width: auto; min-width: auto; flex-wrap: nowrap; align-items: flex-end; gap: 8px; }
#hand-pairs > .row > .form { flex-basis: auto; flex-shrink: 0; }
#hand-pairs > .row > button { flex: 0 0 auto; width: auto; min-width: 0; min-height: 36px; padding: 6px 14px; white-space: nowrap; }
#hand-pairs .form, #hand-pairs .block { min-width: 0; padding: 0; background: none; border: 0; box-shadow: none; }
#hand-pairs .container { display: flex; align-items: center; gap: 10px; }
#hand-pairs .container > span { flex: 0 0 auto; margin: 0; font-weight: 400; color: var(--ia-muted); }
#hand-pairs .container > .wrap { flex: 0 0 280px; width: 280px; }
#hand-pairs > #hand-pricelist-download-note { flex: 1 1 100%; }                 /* one line under the row, not a column beside it */
#hand-pricelist-download-note .prose p { margin: 0; max-width: none; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
#hand-lower { flex: 0 0 216px; flex-wrap: nowrap; align-items: stretch; gap: 28px; min-height: 0; }
#hand-lower > .column { min-height: 0; gap: 6px; padding-top: 8px; box-shadow: inset 0 1px 0 var(--ia-line); }
#hand-confirm-part { flex: 1.3 1 0; display: grid; grid-template-rows: minmax(0, 1fr); }
#hand-done-part { flex: 1 1 0; display: grid; grid-template-rows: auto minmax(0, 1fr) auto auto; }
#hand-confirmations, .form:has(> #hand-done-list) { min-height: 0; overflow: auto; scrollbar-width: thin; }
.form:has(> #hand-done-list), #hand-done-list { padding: 0; background: none; border: 0; box-shadow: none; }
#hand-confirmations .prose h2, #hand-confirmations .prose h3 { margin: 0 0 4px; padding: 0; font-size: 14px; line-height: 20px; border: 0; }
#hand-confirmations .prose, #hand-done .prose { font-size: 13px; line-height: 18px; }
#hand-confirmations .prose p, #hand-done .prose p { margin: 0 0 4px; }
#hand-confirmations .prose ul { margin: 0; padding-left: 18px; }
#hand-confirm-part:has(#hand-confirmations-table table) { grid-template-rows: auto minmax(0, 1fr); }
#hand-confirm-part:has(#hand-confirmations-table table) #hand-confirmations ul { display: none; }
#hand-confirm-part:has(#hand-confirmations-table table) #hand-confirmations { overflow: visible; }
#hand-confirmations-table { min-height: 0; padding: 0; background: none; border: 0; box-shadow: none; }
#hand-confirmations-table > .html-container { height: 100%; overflow: auto; padding: 0; scrollbar-width: thin; }
.ia-conf-table td { padding: 2px 10px; font-size: 13px; line-height: 18px; }
.ia-conf-table th { padding: 4px 10px; }
.ia-conf-table .ia-conf-note { white-space: normal; color: var(--ia-muted); }
.ia-conf-table .ia-conf-note > .ia-icon { margin-right: 4px; vertical-align: -3px; color: var(--ia-attention); }
#hand-done ul { display: none; }
#hand-done-list .wrap { flex-direction: column; flex-wrap: nowrap; gap: 2px; }
#hand-done-list .wrap label { align-items: flex-start; padding: 2px 4px; font-size: 13px; line-height: 18px; }
.form:has(> #hand-done-list) { grid-row: 2; }
#hand-done-row { grid-row: 3; flex: 0 0 auto; flex-wrap: nowrap; gap: 8px; }
#hand-done-note { grid-row: 4; }
#hand-done-row > button { flex: 0 0 auto; width: auto; min-width: 0; min-height: 36px; padding: 6px 14px; }
#hand-done-row .ia-hidden-carrier, #hand-done-row .form:has(> .ia-hidden-carrier) { display: none; }
#files-head { flex-wrap: nowrap; align-items: baseline; gap: 12px; }
#files-head > .block { flex: 0 1 auto; width: auto; min-width: 0; }
#files-title .prose h2 { margin: 0; padding: 0; font-size: 16px; line-height: 22px; white-space: nowrap; border: 0; }
#files-intro .prose p { margin: 0; color: var(--ia-muted); }
#files-give-row { flex-wrap: nowrap; align-items: flex-start; gap: 16px; }
#files-give-part > button { width: 100%; min-width: 0; }
#files-upload [data-testid="block-label"] { display: none; }
#files-upload [data-testid="upload-text"] { display: flex; flex-direction: column; align-items: center; gap: 4px; font-size: 0; line-height: 0; color: transparent; }
#files-upload [data-testid="upload-text"] .or { display: none; }
#files-upload [data-testid="upload-text"]::before { content: var(--ia-files-drop); order: 1; font-size: 15px; line-height: 22px; font-weight: 600; color: var(--ia-ink); }
#files-upload [data-testid="upload-text"]::after { content: var(--ia-files-types); order: 2; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#files-upload [data-testid="upload-icon"] { order: 0; color: var(--ia-muted); }
.column:has(> #files-done) + .column > button, #files-refresh#files-refresh { min-width: 0; min-height: 32px; padding: 4px 8px; font-weight: 500; color: var(--ia-ring); background: none; border-color: transparent; box-shadow: none; }
#files-done .prose h2 { margin: 0; padding: 0; font-size: 14px; line-height: 20px; border: 0; }
.row:has(#files-done) { align-items: center; }
#files-table [role="gridcell"], #files-table td { padding-top: 2px; padding-bottom: 2px; }
#pricelist-empty { align-items: center; flex-wrap: nowrap; gap: 16px; }
#pricelist-empty:not(:has(> *)) { display: none; }
#pricelist-empty > .block { flex: 0 1 auto; width: auto; min-width: 0; }
#pricelist-notice#pricelist-notice { padding: 0; background: none; border: 0; font-weight: 600; color: var(--ia-ink); }
#pricelist-notice .prose p { margin: 0; }
#pricelist-setup { flex: 0 0 auto; width: auto; }
#pricelist-empty:has(> #pricelist-setup) { flex-direction: column; flex-wrap: nowrap; align-items: flex-start; gap: 12px; width: 100%; max-width: 560px; margin: 120px auto 0; }
#pricelist-empty:has(> #pricelist-setup) #pricelist-notice .prose { font-size: 16px; line-height: 24px; }
#pricelist-body#pricelist-body { display: grid; grid-template-columns: 440px minmax(0, 1fr); column-gap: 24px; row-gap: 0; align-items: start; align-content: start; padding: 0; background: none; border: 0; box-shadow: none; }
#pricelist-body > *, #pricelist-list-part > * { grid-column: 1; margin-bottom: 6px; min-width: 0; }
#pricelist-list-part { display: contents; }
#pricelist-body > #pricelist-aside { grid-column: 2; grid-row: 1; gap: 8px; }
#pricelist-intro .prose p { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#pricelist-result { grid-column: 2; grid-row: 2 / span 14; gap: 10px; min-width: 0; }
#pricelist-body:has(#pricelist-table) #pricelist-intro { display: none; }
#pricelist-body:has(#pricelist-table) #pricelist-result { grid-row: 1 / span 14; }
#pricelist-table td, #pricelist-table th { padding-top: 0; padding-bottom: 0; }
#pricelist-table .table-container .body-cell:not(.cell-selected) { box-shadow: none; }
#pricelist-table .cell-wrap { min-height: 0; padding-top: 4px; padding-bottom: 4px; }
#pricelist-note .prose { font-size: 14px; line-height: 20px; }
#pricelist-result > #pricelist-table { flex: 1 1 0; min-height: 0; }
#pricelist-result > #pricelist-note { flex: none; }
#pricelist-body .block:not(#pricelist-record):has(> div > div.prose) { padding-left: 2px; margin-left: -2px; }
#pricelist-record { max-height: 108px; overflow-y: auto; padding: 0 0 0 12px; border-left: 3px solid var(--ia-line); border-radius: 0; }
#pricelist-record .prose p { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-ink); }
#pricelist-tier .prose p { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#pricelist-body #pricelist-supplier { padding: 0; }
#pricelist-body #pricelist-supplier [data-testid="block-info"] { font-size: 13px; line-height: 18px; }
.row:has(> #pricelist-remove) > .form, #pricelist-body #pricelist-remove { flex-basis: 100%; }
#pricelist-body #pricelist-remove { justify-content: flex-start; min-height: 24px; margin-top: -4px; padding: 0 2px; font-size: 13px; font-weight: 500; color: var(--ia-problem); background: none; border-color: transparent; box-shadow: none; }
#pricelist-body #pricelist-remove:hover { text-decoration: underline; }
#pricelist-state .prose p, #pricelist-columns-hint .prose p { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#pricelist-export-row { flex-wrap: nowrap; align-items: flex-end; gap: 8px; }
#pricelist-export-row > .block { flex: 1 1 0; min-width: 0; }
#pricelist-export-row > button { flex: 0 0 auto; width: auto; min-width: 0; min-height: 40px; }
#pricelist-export [data-testid="upload-text"] { display: none; }
#pricelist-list [data-testid="upload-text"] { display: flex; flex-direction: row; align-items: center; gap: 8px; font-size: 0; line-height: 0; color: transparent; }
#pricelist-list [data-testid="upload-text"] .or { display: none; }
#pricelist-list [data-testid="upload-text"]::after { content: var(--ia-files-drop); font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#pricelist-list [data-testid="upload-icon"] { width: 16px; height: 16px; color: var(--ia-muted); }
#pricelist-body #pricelist-columns-row > .form { grid-template-columns: minmax(0, 1fr); gap: 4px; }
#pricelist-body #pricelist-columns-row .container { display: grid; grid-template-columns: 220px minmax(0, 1fr); align-items: center; column-gap: 10px; }
#pricelist-body #pricelist-columns-row .container > span { margin: 0; font-size: 13px; font-weight: 400; color: var(--ia-ink); }
#pricelist-body #pricelist-columns-row .wrap-inner { min-height: 32px; padding-block: 0; padding-left: 6px; padding-right: 6px; }
#pricelist-body #pricelist-columns-row input { font-size: 13px; }
#pricelist-body #pricelist-view { width: 100%; min-height: 36px; }
#pricelist-body #pricelist-carry-out { align-self: flex-start; }
#files-head > .block:first-child { flex: 0 0 auto; }
/* Merged with P27: from 1100 px the price column line stands at the right; with a comparison shown it ends right above the table
   (align-self: end over the rows beside the block of what waits), and the table, not the note under it, takes the shrink. */
@media (min-width: 1100px) {
  #pricelist-tier { grid-column: 2; grid-row: 2 / span 3; }
  #pricelist-body #pricelist-result#pricelist-result { grid-row: 5 / span 14; align-self: stretch; contain: size; }
  #pricelist-body:has(#pricelist-table) #pricelist-tier { grid-row: 1; align-self: end; margin-bottom: 8px; }
  #pricelist-body:has(#pricelist-table) #pricelist-result#pricelist-result { grid-row: 2 / span 14; }
  #pricelist-body:has(#pricelist-record) > #pricelist-aside { grid-row: 1 / span 3; }
  #pricelist-body:has(#pricelist-record) #pricelist-tier { grid-row: 4 / span 2; }
  #pricelist-body:has(#pricelist-record) #pricelist-result#pricelist-result { grid-row: 6 / span 14; }
  #pricelist-body:has(#pricelist-table):has(#pricelist-record) > #pricelist-aside { grid-row: 1 / span 2; }
  #pricelist-body:has(#pricelist-table):has(#pricelist-record) #pricelist-tier { grid-row: 1 / span 4; }
  #pricelist-body:has(#pricelist-table):has(#pricelist-record) #pricelist-result#pricelist-result { grid-row: 5 / span 14; }
}
@media (max-width: 1365.98px) {
  #pricelist-body#pricelist-body { grid-template-columns: 480px minmax(0, 1fr); }
  #pricelist-body > *, #pricelist-list-part > * { margin-bottom: 3px; }
  #pricelist-body #pricelist-columns-row .wrap-inner { min-height: 28px; }
  #pricelist-body #pricelist-columns-row .secondary-wrap { padding-top: 0; padding-bottom: 0; min-height: 26px; }
  #pricelist-body #pricelist-view { min-height: 34px; padding-top: 4px; padding-bottom: 4px; }
}
@media (max-width: 1099.98px) {
  #hand-table, #hand-table > .html-container, #hand-table > .html-container > div, #hand-table .ia-hand-frame, #hand-table .ia-hand-scroll { flex: none; min-height: 0; }
  #hand-table .ia-hand-scroll { max-height: 70vh; }
  #hand-lower { flex: none; flex-wrap: wrap; row-gap: 12px; }
  #hand-lower > .column { flex: 1 1 100%; }
  #hand-pairs > .row { flex-wrap: wrap; min-width: 0; }
  #files-head { flex-wrap: wrap; }
  #pricelist-body#pricelist-body { grid-template-columns: minmax(0, 1fr); }
  #pricelist-body#pricelist-body > #pricelist-aside#pricelist-aside { grid-column: 1; grid-row: auto; }
  #pricelist-body#pricelist-body #pricelist-result#pricelist-result { grid-column: 1; grid-row: auto; }
}
/* The price lists compared with an Exact export (17 and 18 December 2026), after the rules above so that they outweigh them by
   their place or by one id more. Prijslijst: the note under a comparison runs the full width; what a view offers to choose
   stands at the left under "Bekijken" in a quiet frame, each choice on a line of its own with a rule under it, the chosen ones
   in the tint of the accent, each list scrolling inside 320 px. In Exact invoeren: the head in the tint of the
   accent with a rule at its left, since its first sentence says that nothing goes into Exact by itself; the buttons of the rows
   on one line that wraps; the table at least 185 px high while it has rows, its cells roomier; and the tasks of the price lists
   in a quiet frame above the two lower parts, their buttons on one line and the tasks one under the other, scrolling inside
   155 px. */
/* The full comparison (its tick box on, or a PDF, which has no column fields): the table is as high as its rows, from 250 px, and
   from 1100 px the comparison takes the whole right column, the introduction and the line of the price column giving it their
   place, so that the longer note and the choices at the left do not squeeze the table. The plain comparison keeps the rules above. */
#pricelist-body#pricelist-body:has(#pricelist-table):is(:has(#list-detailed input:checked), :not(:has(#pricelist-columns-row))) #pricelist-result > #pricelist-table#pricelist-table { flex: none; min-height: 250px; }
#pricelist-result #pricelist-note .prose { max-width: none; }
#pricelist-result #pricelist-note .prose p { margin: 0 0 5px; }
#list-selection#list-selection { gap: 10px; min-width: 0; padding: 12px; border: 1px solid var(--ia-line); border-radius: var(--ia-radius-m); }
#list-selection #missing-tools { flex-wrap: wrap; gap: 8px; }
#list-selection #missing-tools > button { flex: 0 1 auto; width: auto; min-width: 130px; min-height: 36px; white-space: normal; }
#list-selection #list-selected-prices, #list-selection #list-selected-checks { min-width: 0; max-height: 320px; overflow-y: auto; scrollbar-gutter: stable; }
:is(#list-selected-prices, #list-selected-checks, #price-todo-items) .wrap { display: flex; flex-direction: column; flex-wrap: nowrap; align-items: stretch; gap: 0; width: 100%; min-width: 0; }
:is(#list-selected-prices, #list-selected-checks, #price-todo-items) .wrap > label { display: flex; flex: 0 0 auto; align-items: center; justify-content: flex-start; gap: 12px; box-sizing: border-box; width: 100%; max-width: 100%; min-width: 0; min-height: 40px; margin: 0; padding: 8px 10px; background: var(--ia-surface); border: 0; border-bottom: 1px solid var(--ia-line); border-radius: 0; box-shadow: none; }
:is(#list-selected-prices, #list-selected-checks, #price-todo-items) .wrap > label > span { font-size: 15px; line-height: 22px; white-space: normal; overflow-wrap: break-word; color: var(--ia-ink); font-variant-numeric: tabular-nums; }
:is(#list-selected-prices, #list-selected-checks, #price-todo-items) .wrap > label > input { flex: none; width: 18px; height: 18px; margin: 0; }
:is(#list-selected-prices, #list-selected-checks, #price-todo-items) .wrap > label:hover { background: var(--ia-tint); }
:is(#list-selected-prices, #list-selected-checks, #price-todo-items) .wrap > label:has(input:checked) { background: var(--ia-accent-tint); }
#hand-head#hand-head { box-sizing: border-box; padding: 10px 16px; background: var(--ia-accent-tint); border-left: 4px solid var(--ia-accent); border-radius: var(--ia-radius-m); }
#hand-head #hand-intro .prose p { font-size: 16px; line-height: 24px; color: var(--ia-ink); }
#hand-actions#hand-actions#hand-actions { gap: 8px 16px; padding: 6px 0; }
#hand-actions#hand-actions > .row { flex-wrap: wrap; }
#hand-actions#hand-actions > .row > button, #hand-pairs#hand-pairs > .row > button { min-height: 38px; font-size: 15px; line-height: 20px; white-space: normal; }
#hand-table#hand-table:has(table) { min-height: 185px; }
#hand-table .ia-hand-table td, #hand-table .ia-hand-table th { padding: 8px 10px; font-size: 15px; line-height: 22px; }
#hand-table .ia-hand-table th { color: var(--ia-ink); background: var(--ia-tint); }
#price-todo#price-todo { flex: 0 0 auto; gap: 6px; max-height: 300px; padding: 8px 14px; overflow-y: auto; background: var(--ia-tint); border: 1px solid var(--ia-line); border-radius: var(--ia-radius-m); }
#price-todo #price-todo-summary .prose p { margin: 0; }
#price-todo #price-todo-buttons { flex: 0 0 auto; flex-wrap: wrap; align-items: center; gap: 8px; }
#price-todo #price-todo-buttons > button { flex: 0 1 auto; width: auto; min-width: 125px; min-height: 38px; padding: 6px 14px; font-size: 15px; }
#price-todo #price-todo-items { max-height: 155px; overflow-y: auto; }
@media (min-width: 1100px) {
  #pricelist-body#pricelist-body:has(#pricelist-table):is(:has(#list-detailed input:checked), :not(:has(#pricelist-columns-row))) #pricelist-result#pricelist-result#pricelist-result { grid-row: 1 / span 20; align-self: start; contain: none; }
  #pricelist-body#pricelist-body:has(#pricelist-table):is(:has(#list-detailed input:checked), :not(:has(#pricelist-columns-row))) > #pricelist-aside#pricelist-aside { display: none; }
  #pricelist-body#pricelist-body:has(#pricelist-table):is(:has(#list-detailed input:checked), :not(:has(#pricelist-columns-row))) #pricelist-tier#pricelist-tier { display: none; }
}
"""

# The figures of the tab "Overzicht", in one block of their own (aid/review/activity.py, supplier_figures.py and habits.py draw the HTML that
# these rules style): a table of numbers on the white card, its head in the quiet colour of the other tables, its numbers right-aligned in
# figures of one width, a zero fainter than a count; the lists of reasons under it, one line to a reason with its number at the right; the
# figures of one supplier, two lines to an ordinary row, with a quiet word beside the number of orders of a supplier with fewer than five and
# the line under the table that says what it means; and a suggestion of a rule, a sentence with the room for the buyer's two buttons. Every
# colour, corner and size is one the page has (the style variables --ia-*, 13 and 14 px type, 8 and 12 px corners). The block ends
# BUYER_WORKSPACE_CSS, so that it stands in PAGE_CSS where the joins of the two rounds put the last lane.
FIGURES_CSS = """
.ia-fig { font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.ia-fig-scroll { overflow-x: auto; scrollbar-width: thin; }
.ia-fig-table { width: 100%; margin: 0; padding: 0; border: 0; border-radius: 0; border-collapse: separate; border-spacing: 0;
  font-variant-numeric: tabular-nums; }
.ia-fig-table th, .ia-fig-table td { padding: 5px 10px; text-align: left; vertical-align: bottom; font-size: 14px; line-height: 20px; background: transparent;
  border: 0; border-bottom: 1px solid var(--ia-line); }
.ia-fig-table thead th { font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-muted); background: var(--ia-tint);
  border-bottom-color: var(--ia-line-strong); }
.ia-fig-table tbody th { font-weight: 600; white-space: nowrap; color: var(--ia-ink); }
.ia-fig-table th.ia-r, .ia-fig-table td.ia-r { text-align: right; }
.ia-fig-table td.ia-zero { color: var(--ia-muted); }
.ia-fig-table tbody tr:hover th, .ia-fig-table tbody tr:hover td { background: var(--ia-tint); }
.ia-fig-block { max-width: 640px; margin: 16px 0 0; }
.ia-fig-block h4 { margin: 0 0 4px; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
.ia-fig-block ul { margin: 0; padding: 0; list-style: none; }
.ia-fig-block li { display: flex; justify-content: space-between; gap: 16px; padding: 3px 0; border-bottom: 1px solid var(--ia-line); }
.ia-fig-label { min-width: 0; overflow-wrap: break-word; }
.ia-fig-count { flex: none; font-weight: 600; font-variant-numeric: tabular-nums; }
.ia-fig-block p, p.ia-fig-none { margin: 0; color: var(--ia-muted); }
.ia-fig-sup th, .ia-fig-sup td { vertical-align: top; }
.ia-fig-sup tbody th { white-space: normal; overflow-wrap: break-word; }
.ia-fig-line { min-width: 8rem; overflow-wrap: break-word; }
.ia-fig-sup .ia-fig-line { min-width: 0; white-space: nowrap; }
.ia-fig-line:first-child { font-weight: 600; }
.ia-fig-line + .ia-fig-line { margin-top: 2px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-fig-few { font-size: 13px; font-weight: 400; color: var(--ia-muted); white-space: nowrap; }
.ia-fig-period { margin: 0 0 8px; color: var(--ia-muted); }
.ia-fig-note, .ia-fig-key { margin: 12px 0 0; color: var(--ia-muted); }
.ia-fig-key + .ia-fig-note { margin-top: 4px; }
.ia-fig-habit-list { margin: 0; padding: 0; list-style: none; display: grid; gap: 8px; }
.ia-fig-nowrap { white-space: nowrap; }
.ia-fig-habit { padding: 10px 12px; color: var(--ia-ink); background: var(--ia-tint); border: 1px solid var(--ia-line); border-radius: var(--ia-radius-m);
  overflow-wrap: break-word; }
"""





BUYER_WORKSPACE_CSS = """
/* Keep the title and close controls outside the scrolling decisions. */
#review-panel { overflow: visible; }
#review-panel #review-case {
  flex: 1 1 0; min-height: 0; overflow-y: auto; overscroll-behavior-y: contain;
  scrollbar-width: thin; scroll-padding-block: 10px; padding: 2px 12px 10px;
}
#review-panel #review-case-title { padding-bottom: 10px; }
#review-panel #review-case .decision-row {
  gap: 5px; padding: 10px 4px; border-top: 1px solid var(--ia-line); scroll-margin-block: 8px;
}
#review-panel #review-case .decision-row.ia-active-point {
  background: var(--ia-accent-tint); box-shadow: inset 3px 0 var(--ia-ring);
}
#review-panel .decision-row .wrap > label {
  flex: 1 1 0; min-height: 34px; padding-inline: 5px; text-align: center; white-space: normal;
}
#review-panel .decision-row .wrap > label:hover:not(.selected) { background: var(--ia-tint); }
#review-panel .decision-what .ia-point-head { align-items: baseline; flex-wrap: wrap; }
#review-panel .decision-what .ia-point-head > strong { min-width: 0; overflow-wrap: break-word; }
#review-panel .decision-what .ia-point-values:has(.ia-point-value) {
  display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: stretch; gap: 6px;
  margin: 4px 0; padding-left: 26px;
}
#review-panel .ia-point-value {
  display: flex; flex-direction: column; padding: 4px 8px; border-radius: var(--ia-radius-s); background: var(--ia-tint);
  overflow-wrap: break-word;
}
#review-panel .ia-point-value:only-child { grid-column: 1 / -1; }
#review-panel .ia-point-value > span { color: var(--ia-muted); font-size: 12px; }
#review-panel .ia-point-value > strong { font-size: 15px; font-variant-numeric: tabular-nums; }
#review-panel .ia-point-arrow { align-self: center; color: var(--ia-muted); }
#review-panel .ia-point-links { display: flex; flex-wrap: wrap; align-items: center; gap: 0 12px; padding-left: 26px; }
#review-panel .ia-point-links .ia-point-source, #review-panel .ia-point-links .ia-point-fold { padding-left: 0; }
#review-panel .ia-point-links .ia-point-source[open], #review-panel .ia-point-links .ia-point-fold[open] { flex-basis: 100%; }
#review-panel .ia-point-links summary { min-height: 26px; line-height: 26px; }
.ia-review-link, .ia-show-evidence {
  min-height: 28px; padding: 2px 0; border: 0; background: none; color: var(--ia-ring);
  font: inherit; font-size: 13px; font-weight: 600; text-align: left; text-decoration: underline;
  text-underline-offset: 3px; cursor: pointer;
}
.ia-review-link:focus-visible, .ia-show-evidence:focus-visible, #files-upload .upload-container:focus-visible {
  outline: 2px solid var(--ia-ring); outline-offset: -2px;
}
#review-evidence-tools, #review-point-nav:has(button[hidden]) { display: none; }
#review-evidence-tools .html-container, #review-point-nav .html-container { padding: 0; }
#review-panel #review-answer-row:not(:has(.prose p)):not(:has(#review-next)) { display: none; }
#review-documents .gallery-item .thumbnail-lg { position: relative; }
#review-documents .ia-active-mark { position: absolute; outline: 2px solid var(--ia-ring); outline-offset: 2px; pointer-events: none; }

/* The file picker and submit button are one task, with the result immediately below. */
#files-head { flex-direction: column; align-items: flex-start; gap: 4px; }
#files-title .prose h2 { font-size: 22px; line-height: 28px; white-space: normal; }
#files-intro .prose p { font-size: 14px; line-height: 20px; }
#files-give-row {
  align-items: center; padding: 12px; gap: 12px; background: var(--ia-surface);
  border: 1px solid var(--ia-line); border-radius: var(--ia-radius-l);
}
#files-drop-part { min-width: 0; }
#files-upload .upload-container { max-width: 100%; padding-inline: 12px; }
#files-note:not(:has(.prose p)) { height: 0; min-height: 0; padding: 0; }
#files-note:has(.prose p) { padding: 8px 12px; background: var(--ia-tint); border-radius: var(--ia-radius-s); }
#files-note .prose p { margin: 0; overflow-wrap: break-word; }
#files-done .prose h2 { font-size: 16px; }

@media (min-width: 1100px) {
  #review-panel #review-close:has(#review-next-point:not([hidden])) {
    display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; column-gap: 8px;
  }
  #review-panel #review-close:has(#review-next-point:not([hidden])) > :not(#review-left):not(#review-point-nav) {
    grid-column: 1 / -1;
  }
}
@media (max-width: 1099.98px) {
  #review-panel #review-case { flex: none; overflow: visible; background: var(--ia-surface); border-radius: var(--ia-radius-l); }
  #review-evidence-tools:has(button:not([hidden])) { display: block; position: sticky; top: 0; z-index: 3; background: var(--ia-surface); }
  #review-return-point { padding-inline: 12px; }
  #review-documents .doc-view { scroll-margin-block-start: 36px; }
  #review-strip-action { max-width: 14rem; white-space: normal; }
}
@media (max-width: 620px) {
  #page-head { height: auto; min-height: 56px; padding: 8px 0; gap: 6px 8px; flex-wrap: wrap; }
  #page-head > .block.page-title { flex: 1 1 150px; min-width: 0; }
  #page-head > #test-mode-chip { order: 1; }
  #page-head .block.language-switch label { padding-inline: 8px; }
  .page-tabs > .tab-wrapper > .tab-container { flex-wrap: wrap; overflow-x: visible; }
  #files-give-row { flex-direction: column; align-items: stretch; }
  #files-give-row > .column { flex: none; width: 100%; }
  #review-panel .decision-row fieldset > .wrap:not(.hide) { flex-wrap: wrap; }
  #review-panel .decision-row .wrap > label { flex-basis: 40%; }
  #review-panel #review-close:has(#review-next-point:not([hidden])) #review-left { flex-basis: 9rem; }
}
@media (forced-colors: active) {
  #review-documents .ia-active-mark, #review-panel #review-case .decision-row.ia-active-point { outline: 2px solid Highlight; }
  .ia-review-link, .ia-show-evidence { color: LinkText; }
}
""" + FIGURES_CSS






# lane of the tab Overzicht (package P32, part J), the orders that wait: its block at the end of the lanes of round 2
OVERVIEW_CSS = """
/* The tab Overzicht (aid/review/overview.py, aid/review/overview_tab.py): its parts stand one under the other in the width of the
   window, each a title, one sentence that counts, a table of lines in a frame that scrolls inside itself (at most 336 px high, its
   head fixed) and one sentence under it for what the list leaves out. A first delivery that has passed or is near has the
   attention tone and its words; a sentence about a folder that could not be read has the tone and its icon too. The number of an
   order is the copy button of the page (.ia-copy), whose answer is the line of the part (.ia-ov-said). A line opens on a press
   (the button at its left, or the line itself): the open line is tinted, and under it stands one card, at most 760 px wide. The
   card holds, for a changed order, what changed in one sentence for each change; the buttons that choose the language of the
   message; its subject; the buttons, of which the one filled button is the link that opens the mail program; under them the
   sentence about that link when there is something to say; and the text, in a box of at most 200 px that scrolls. While a line is
   open its frame may be as high as 520 px (72 percent of the window), so that the card shows whole. What the buyer left out, or
   has seen, stands in a fold under the list. The answer of a press is the note beside "Lijst vernieuwen" (#overview-note); that of
   a press on a changed order is the line right above that list (#overview-changed-note). The
   fold of the old orders (#overview-all, a closed accordion between the two parts) holds its help, the field for a date of 180 px
   with its button beside it, and the line that says which day is left out. Every colour, corner and shadow is a style variable. */
#overview-open > .html-container, #overview-changed > .html-container { padding: 0; }
#overview-intro .prose p { margin: 0; max-width: none; font-size: 15px; line-height: 22px; color: var(--ia-muted); }
#overview-head { align-items: center; flex-wrap: nowrap; gap: 12px; }
#overview-head > button { flex: 0 0 auto; width: auto; min-width: 0; min-height: 32px; padding: 4px 12px; }
#overview-head > .block { flex: 1 1 0; min-width: 0; padding: 0; background: none; border: 0; box-shadow: none; }
#overview-note .prose p, #overview-changed-note .prose p { margin: 0; max-width: none; font-size: 15px; line-height: 22px; color: var(--ia-ink); }
#overview-changed-note { scroll-margin-top: 12px; }
#overview-changed-note:not(:has(p)) { margin-bottom: calc(0px - var(--layout-gap, 16px)); }   /* empty, it takes no room */
.ia-ov { display: flex; flex-direction: column; gap: 8px; max-width: 1100px; margin: 0 0 12px; color: var(--ia-ink); font-size: 14px; line-height: 20px; }
.ia-ov-title { margin: 8px 0 0; font-size: 19px; line-height: 26px; font-weight: 600; letter-spacing: -0.015em; color: var(--ia-ink); }
.ia-ov-count { margin: 0; font-size: 15px; line-height: 22px; color: var(--ia-ink); }
.ia-ov-said { margin: 0; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-done); }
.ia-ov-said:empty { display: none; }
.ia-ov-said.refused { color: var(--ia-problem); }
.ia-ov-scroll { max-height: 336px; background: var(--ia-surface); border: 1px solid var(--ia-line); border-radius: var(--ia-radius-m); }
.ia-ov-scroll:has(tr.ia-open) { max-height: min(520px, 72vh); }
.ia-ov-table { width: 100%; margin: 0; border-collapse: separate; border-spacing: 0; font-size: 14px; line-height: 20px; font-variant-numeric: tabular-nums; }
.ia-ov-table th {
  padding: 6px 10px; text-align: left; font-size: 13px; font-weight: 600; color: var(--ia-muted);
  box-shadow: inset 0 -1px 0 var(--ia-line-strong); white-space: nowrap;
}
.ia-ov-table td { padding: 5px 10px; vertical-align: top; color: var(--ia-ink); white-space: nowrap; border-bottom: 1px solid var(--ia-line); }
.ia-ov-table tbody tr:last-child td { border-bottom: 0; }
.ia-ov-table th.ia-r, .ia-ov-table td.ia-r { text-align: right; }
.ia-ov-table td.ia-ov-supplier { min-width: 140px; white-space: normal; overflow-wrap: break-word; }
.ia-ov-table .ia-ov-toggle { width: 32px; padding-right: 0; }
.ia-ov .ia-sr { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; white-space: nowrap; border: 0; opacity: 0; }
.ia-ov .ia-muted, .ia-ov-asked { color: var(--ia-muted); }
.ia-ov-asked { display: block; font-size: 13px; line-height: 18px; }
.ia-ov .tone-attention { color: var(--ia-attention); }
.ia-ov-tag { display: inline-flex; align-items: center; gap: 4px; font-weight: 600; vertical-align: top; }
.ia-ov-tag .ia-icon, .ia-ov-left .ia-icon, .ia-ov-failed .ia-icon, .ia-ov-noaddress .ia-icon, .ia-ov-toolong .ia-icon {
  flex: none; width: 14px; height: 14px;
}
.ia-ov-left, .ia-ov-cut { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-ov-left.tone-attention { display: flex; align-items: flex-start; gap: 6px; }
.ia-ov-left.tone-attention .ia-icon { margin-top: 2px; }
.ia-ov-failed {
  display: flex; align-items: flex-start; gap: 6px; margin: 0; padding: 6px 10px; font-size: 14px; line-height: 20px;
  color: var(--ia-problem); background: var(--ia-problem-tint); border-radius: var(--ia-radius-s);
}
.ia-ov-failed .ia-icon { margin-top: 3px; }
.ia-ov-table tr.ia-ov-row[data-act] { cursor: pointer; }
.ia-ov-table tr.ia-ov-row[data-act]:hover td { background: var(--ia-tint); }
.ia-ov-table tr.ia-ov-row.ia-open td { background: var(--ia-accent-tint); border-bottom-color: transparent; }
.ia-ov-open {
  display: inline-flex; align-items: center; justify-content: center; width: 28px; height: 28px; margin: -4px 0; padding: 0;
  color: var(--ia-muted); background: none; border: 1px solid transparent; border-radius: var(--ia-radius-s); cursor: pointer;
}
.ia-ov-open:hover { background: var(--ia-surface); border-color: var(--ia-control); }
.ia-ov-open .ia-icon { width: 16px; height: 16px; }
.ia-ov-open[aria-expanded="true"] .ia-icon { transform: rotate(90deg); }
.ia-ov-table tr.ia-ov-detail td { padding: 0 10px 12px; white-space: normal; background: var(--ia-tint); border-bottom: 1px solid var(--ia-line); }
.ia-ov-card {
  display: flex; flex-direction: column; gap: 10px; max-width: 760px; padding: 12px 14px;
  background: var(--ia-surface); border: 1px solid var(--ia-line); border-radius: var(--ia-radius-m);
}
.ia-ov-lead { margin: 0; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
.ia-ov-changes { display: flex; flex-direction: column; gap: 2px; margin: 0; padding: 0 0 0 20px; font-size: 14px; line-height: 20px; list-style: disc; }
.ia-ov-lang { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; }
.ia-ov-label { font-size: 13px; font-weight: 600; color: var(--ia-muted); }
.ia-ov-subject { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; margin: 0; }
.ia-ov-subject-text { min-width: 0; font-weight: 600; overflow-wrap: break-word; }
.ia-ov-text {
  max-height: 200px; margin: 0; padding: 10px 12px; overflow: auto; font: inherit; font-size: 14px; line-height: 20px;
  white-space: pre-wrap; overflow-wrap: break-word; color: var(--ia-ink); background: var(--ia-tint);
  border: 1px solid var(--ia-line); border-radius: var(--ia-radius-m);
}
.ia-ov-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.ia-ov-button, .ia-ov-choice {
  display: inline-flex; align-items: center; min-height: 32px; padding: 4px 12px; font: inherit; font-size: 14px; font-weight: 600; line-height: 20px;
  color: var(--ia-ink); text-decoration: none; background: var(--ia-surface); border: 1px solid var(--ia-control);
  border-radius: var(--ia-radius-m); cursor: pointer;
}
.ia-ov-button:hover, .ia-ov-choice:hover { background: var(--ia-surface-2); border-color: var(--ia-muted); }
.ia-ov-choice[aria-pressed="true"] { background: var(--ia-accent-tint); border-color: var(--ia-accent); }
.ia-ov a.ia-ov-primary, .ia-ov a.ia-ov-primary:visited { color: var(--ia-on-accent); background: var(--ia-accent); border-color: var(--ia-accent); }
.ia-ov a.ia-ov-primary:hover { background: var(--ia-accent-hover); border-color: var(--ia-accent-hover); }
.ia-ov-button.copied { color: var(--ia-done); background: var(--ia-done-tint); border-color: var(--ia-done); }
.ia-ov-button.refused { color: var(--ia-problem); background: var(--ia-problem-tint); border-color: var(--ia-problem); }
.ia-ov-noaddress, .ia-ov-toolong { display: flex; align-items: flex-start; gap: 6px; margin: 0; font-size: 14px; line-height: 20px; }
.ia-ov-noaddress .ia-icon, .ia-ov-toolong .ia-icon { margin-top: 3px; }
#overview-all { max-width: 1100px; margin: 0 0 12px; }
#overview-all-help .prose p { margin: 0; max-width: 70ch; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
#overview-all-row { align-items: flex-end; flex-wrap: wrap; gap: 8px 12px; }
#overview-all-row > button { flex: 0 0 auto; width: auto; min-width: 0; min-height: 40px; }
#overview-all-row > .block { flex: 0 0 180px; min-width: 160px; }
#overview-all-now .prose p { margin: 0; max-width: none; font-size: 15px; line-height: 22px; color: var(--ia-ink); }
#overview-all-back { flex: 0 0 auto; align-self: flex-start; width: auto; min-width: 0; }
.ia-ov-fold { margin: 0; }
.ia-ov-fold > summary { padding: 4px 0; font-size: 14px; font-weight: 600; color: var(--ia-ink); cursor: pointer; }
.ia-ov-fold[open] > summary { margin-bottom: 8px; }
/* "Een zaak terugvinden" (aid/review/overview_find.py): a title and one row (the field, the period, "Zoeken"); a search puts its results
   under it in a frame of about ten rows that scrolls inside itself, and the case file of a pressed row in a card under them */
#overview-find, #overview-found, #overview-case { gap: 8px; }
#overview-find { max-width: 1100px; margin: 0 0 12px; }
#overview-find-title .ia-ov { margin: 0; }
#overview-find-row { align-items: center; flex-wrap: wrap; gap: 8px 16px; }
#overview-find-row > .block, #overview-find-row > button { flex: 0 0 auto; width: auto; min-width: 0; }
#overview-find-row > #overview-find-text { flex: 0 1 400px; min-width: 300px; }
#overview-find-row > button { min-height: 40px; }
#overview-find-title > .html-container, #overview-found-list > .html-container, #overview-case-file > .html-container { padding: 0; }
#overview-find-period, #overview-activity-by { margin: 0 -2px; padding: 0 2px; border-radius: var(--ia-radius-s); }
#overview-found-list .ia-scroll { max-height: min(480px, 62vh); background: var(--ia-surface); border: 1px solid var(--ia-line);
  border-radius: var(--ia-radius-m); }
#overview-found-list tbody tr.ia-open td { background: var(--ia-accent-tint); }
#overview-found-close, #overview-case-open, #overview-case-close, #overview-case-docs { flex: 0 0 auto; align-self: flex-start; width: auto;
  min-width: 0; }
#overview-case { padding: 12px 16px; background: var(--ia-surface); border: 1px solid var(--ia-line); border-radius: var(--ia-radius-m); }
#overview-case-head { justify-content: flex-end; flex-wrap: nowrap; gap: 8px; }
#overview-case-note .prose p, #overview-case-unshown .prose p { margin: 0; max-width: none; font-size: 15px; line-height: 22px; }
#overview-case-note .prose:empty, #overview-case-unshown .prose:empty { display: none; }
/* the suggestions for a fixed rule (aid/review/overview_habits.py): each sentence with its two buttons beside it */
#overview-habits { gap: 0; max-width: 1100px; }
#overview-habits-list > .html-container { padding: 0; }
.ia-ov-habits .ia-fig-habit { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 16px; }
.ia-ov-habits .ia-fig-habit p { flex: 1 1 460px; margin: 0; }
/* the folds of the figures (aid/review/overview_figures.py), closed at first: their choices in one row, then the answer, the file and
   the table */
#overview-activity, #overview-suppliers { max-width: 1100px; }
.ia-fig-row { align-items: flex-end; flex-wrap: wrap; gap: 8px 12px; }
.ia-fig-row > .block, .ia-fig-row > button { flex: 0 0 auto; width: auto; min-width: 0; }
.ia-fig-row > button { min-height: 40px; }
.ia-fig-row > .form { flex: 0 0 auto; flex-wrap: nowrap; gap: 12px; }
.ia-fig-row > .form > .block { flex: 0 0 auto; width: 140px; }
.ia-fig-row > .form > #overview-suppliers-supplier { width: 260px; }
#overview-activity-download, #overview-activity-more, #overview-suppliers-download { flex: 0 0 auto; align-self: flex-start; width: auto;
  min-width: 0; }
#overview-activity-fold .html-container, #overview-suppliers-fold .html-container { padding: 0; }
#overview-activity-note .prose p, #overview-suppliers-note .prose p { margin: 0; max-width: none; font-size: 15px; line-height: 22px; }
#overview-activity-note .prose:empty, #overview-suppliers-note .prose:empty { display: none; }
"""

PAGE_CSS += FRAME_CSS + REVIEW_CSS + COMPACT_CSS + OTHER_CSS + BUYER_WORKSPACE_CSS + OVERVIEW_CSS





# Find a case again (aid/review/finder.py and aid/review/dossier.py), one block of its own: the list of the cases a search found, in the form
# of the table of the suppliers (a row to press, its button the name of the case, a chip for its state), and the case file (a title, a lead
# and its parts, each under an h3, at most 760 px wide as the fields of a section are). Only the variables of the page and the sizes of its
# other lists: 13, 14, 15 and 17 px type, 18, 20, 22 and 24 px lines, 6, 8 and 12 px corners.
FIND_CSS = """
.ia-find-scroll { overflow-x: auto; }
.ia-find { width: 100%; table-layout: fixed; border-collapse: collapse; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.ia-find th {
  text-align: left; vertical-align: bottom; padding: 6px 8px; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-muted);
  background: var(--ia-tint); border-top: 1px solid var(--ia-line-strong); border-bottom: 1px solid var(--ia-line-strong);
}
.ia-find td { padding: 8px; vertical-align: top; border-bottom: 1px solid var(--ia-line); overflow-wrap: break-word; }
.ia-find th.ia-col-day { width: 104px; }
.ia-find th.ia-col-order { width: 38%; }
.ia-find th.ia-col-state { width: 25%; }
.ia-find tbody tr { cursor: pointer; }
.ia-find tbody tr:hover { background: color-mix(in srgb, var(--ia-ink) 5%, transparent); }
.ia-find-day { white-space: nowrap; color: var(--ia-muted); }
.ia-find-order button {
  all: unset; max-width: 100%; cursor: pointer; font-weight: 600; color: var(--ia-ink); border-radius: var(--ia-radius-s); overflow-wrap: break-word;
}
.ia-find-order button:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.ia-find-mark, .ia-find-hit, .ia-find-open { display: block; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-find-open { margin-top: 4px; font-weight: 600; color: var(--ia-attention); }
.ia-find-state .chip { max-width: 100%; }
.ia-find-note { margin: 8px 0 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
.ia-dossier { max-width: 760px; color: var(--ia-ink); }
.ia-dossier-title {
  margin: 0 0 6px; padding: 0 0 8px; font-size: 17px; line-height: 24px; font-weight: 600; color: var(--ia-ink);
  border-bottom: 1px solid var(--ia-line); overflow-wrap: break-word;
}
.ia-dossier-lead { margin: 0 0 12px; font-size: 15px; line-height: 22px; color: var(--ia-ink); overflow-wrap: break-word; }
.ia-dossier-part { margin: 0; padding: 12px 0 4px; border-top: 1px solid var(--ia-line); }
.ia-dossier-part h3 { margin: 0 0 6px; font-size: 15px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
.ia-dossier-part p { margin: 0 0 8px; font-size: 14px; line-height: 20px; color: var(--ia-ink); overflow-wrap: break-word; }
.ia-dossier-list { margin: 0 0 8px; padding-left: 20px; font-size: 14px; line-height: 20px; color: var(--ia-ink); overflow-wrap: break-word; }
.ia-dossier-list li { margin: 0 0 8px; }
.ia-dossier-list .ia-dossier-list { margin: 4px 0 0; }
.ia-dossier-list .ia-dossier-list li { margin: 0 0 2px; }
.ia-dossier-reply {
  margin: 0 0 8px; padding: 0 0 0 12px; font-size: 14px; line-height: 20px; color: var(--ia-ink); border-left: 4px solid var(--ia-line);
  white-space: pre-wrap; overflow-wrap: break-word;
}
.ia-nowrap { white-space: nowrap; }
.ia-dossier-part p.ia-dossier-unreadable, p.ia-dossier-unreadable {
  margin: 0 0 8px; padding: 8px 12px; font-size: 14px; line-height: 20px; color: var(--ia-muted); background: var(--ia-tint);
  border-left: 4px solid var(--ia-control); border-radius: var(--ia-radius-s);
}
"""
PAGE_CSS += FIND_CSS
PAGE_CSS = SETUP_CSS + PAGE_CSS               # the set-up parts of the settings tab (aid/review/setup_css.py), before the rest

# Run once by gradio when the page has loaded. It names the page's language on <html> (nl, and en while English is chosen; gradio's
# own page says en), so that a screen reader and the browser read the page in its language; and it marks each answer line
# (.block.answer, and the note of a decision row, .block.row-note) once as a polite live region (role status), so that a screen
# reader reads an answer as it comes, without moving the focus. It watches the page for lines that appear later. It holds no
# address. The status line of "Beoordelen" and every note that answers a press on a tab have the class answer (aid/review/page.py).
# It sets autocomplete "new-password" on the input of each key box of the settings tab (settings-azure_openai-key and
# settings-foundry-key, _service_block of aid/review/page.py), so that the browser does not offer to remember a key: the page library
# renders a password box with an empty autocomplete and does not apply the one of html_attributes (the review's code-1). It does so
# at the load and again whenever the page renders anew.
#
# It gives the controls of the two service blocks of the settings tab that would otherwise share one name a name of their own for a
# screen reader (named): each "Sleutel verwijderen" button, each "Deployment" field and each key box gets an aria-label that starts
# with its visible text and names its service (screen_reader_names), in the language of the page, at the load, whenever the page
# renders anew and at the language switch (the gate's P5). The page library sets no aria-label on a button itself.
#
# It also draws the copy buttons of the tab "In Exact invoeren" (copies). The tab gives them in a hidden element (hand-copy-data:
# _copy_data of aid/review/page.py), by the value of each row's tick box, which the page library writes as the box's name. After
# each tick box the script puts a holder with the row's buttons, as the next element and never inside the box's label, so that the
# label stays the name of the box alone; it does so again whenever the rows or the element change (the rows of a list read again,
# another language), and leaves a list that is right as it is, so that its own change does not call it again without end. A press
# copies the button's text through the browser's clipboard, or where the browser gives a page none, through a field of the page
# for a moment, after which the focus is back on the button; it never ticks the row; it says what it copied in the line in the
# column of the two buttons (hand-copy-said), or that copying did not work; and the pressed button itself reads "Gekopieerd" or
# "Niet gekopieerd" for a moment, at the width it had, with its name for a screen reader unchanged. A text of a document is set
# as text, never read as markup, and never as a pattern of a replacement.
#
# It gives the two tab lists of the page, the page tabs and the rail of the settings tab (settings redesign, Task 2), the keyboard
# that the page library's tabs lack (tablists): one stop of the Tab key per list, on the chosen tab (or the tab that has the focus),
# the arrows move the focus to the next or the previous tab, round the end, and Home and End to the first and the last; Enter or
# space opens the tab as before, so that an arrow never runs the select of a section, which reads files. It names the rail by the
# name of the tab "Instellingen" in the page's language, and each list as vertical or horizontal by the direction in which it is
# drawn (the rail is a row of tabs in a narrow window). It does so at the load, whenever the page renders anew or a tab is chosen,
# at the language switch and when the window changes size; the focus stays where it is, also when the page's timer fills the rail's
# words.
PAGE_JS = """
() => {
  const language = () => {
    const chosen = document.querySelector('.language-switch input:checked');
    document.documentElement.lang = chosen && chosen.value === 'en' ? 'en' : 'nl';
  };
  const answers = () => document.querySelectorAll('.block.answer, .block.row-note').forEach((line) => {
    if (!line.hasAttribute('role')) {
      line.setAttribute('role', 'status');
      line.setAttribute('aria-live', 'polite');
    }
  });
  const keys = () => document.querySelectorAll('#settings-azure_openai-key input, #settings-foundry-key input').forEach((box) => {
    if (box.getAttribute('autocomplete') !== 'new-password') box.setAttribute('autocomplete', 'new-password');
  });
  const names = __NAMES__;
  const named = () => {
    const chosen = document.querySelector('.language-switch input:checked');
    const words = names[chosen && chosen.value === 'en' ? 'en' : 'nl'];
    Object.entries(words).forEach(([selector, name]) => document.querySelectorAll(selector).forEach((element) => {
      if (element.getAttribute('aria-label') !== name) element.setAttribute('aria-label', name);
    }));
  };
  const copies = () => {
    const data = document.getElementById('hand-copy-data');
    const list = document.querySelector('#hand-rows [data-testid="checkbox-group"]');
    if (!data || !list) return;
    let rows = {};
    try { rows = JSON.parse(data.dataset.rows || '{}'); } catch (error) { rows = {}; }
    const boxes = Array.from(list.children).filter((child) => child.tagName === 'LABEL');
    const wanted = boxes.map((box) => JSON.stringify(rows[(box.querySelector('input') || {}).name] || []));
    const holders = Array.from(list.children).filter((child) => child.classList.contains('hand-copy'));
    if (holders.length === boxes.length && boxes.every((box, at) => box.nextElementSibling === holders[at] && holders[at].dataset.made === wanted[at])) return;
    holders.forEach((holder) => holder.remove());
    boxes.forEach((box, at) => {
      const holder = document.createElement('span');
      holder.className = 'hand-copy';
      holder.dataset.made = wanted[at];
      JSON.parse(wanted[at]).forEach(([text, words, name]) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = words;
        button.setAttribute('aria-label', name);
        button.dataset.copy = text;
        holder.appendChild(button);
      });
      box.after(holder);
    });
    list.classList.add('hand-copies');
  };
  const copied = (button, done) => {
    const data = document.getElementById('hand-copy-data');
    const line = document.getElementById('hand-copy-said');
    const words = (data && (done ? data.dataset.copied : data.dataset.failed)) || '';
    if (line) {
      line.textContent = words.split('{text}').join(button.dataset.copy || '');
      line.classList.toggle('refused', !done);
    }
    const word = (data && (done ? data.dataset.done : data.dataset.notDone)) || '';
    clearTimeout(button.copiedTimer);
    if (!button.dataset.words) {
      button.dataset.words = button.textContent;
      button.style.minWidth = button.offsetWidth + 'px';
    }
    button.classList.toggle('copied', done);
    button.classList.toggle('refused', !done);
    if (word) button.textContent = word;
    button.copiedTimer = setTimeout(() => {
      button.classList.remove('copied', 'refused');
      button.textContent = button.dataset.words;
      button.style.minWidth = '';
      delete button.dataset.words;
    }, 1500);
  };
  const throughAField = (text, button) => {
    const field = document.createElement('textarea');
    field.value = text;
    field.setAttribute('readonly', '');
    field.setAttribute('aria-hidden', 'true');
    field.style.position = 'fixed';
    field.style.opacity = '0';
    document.body.appendChild(field);
    field.select();
    let done = false;
    try { done = document.execCommand('copy'); } catch (error) { done = false; }
    field.remove();
    button.focus({ preventScroll: true });
    return done;
  };
  const railNames = __RAIL__;
  const lists = [['.page-tabs > .tab-wrapper > [role="tablist"]', false],
                 ['#settings-sections > .tab-wrapper > [role="tablist"]', true]];
  const tabsOf = (list) => Array.from(list.children).filter((tab) => tab.getAttribute('role') === 'tab' && !tab.disabled);
  const tablists = () => {
    const chosen = document.querySelector('.language-switch input:checked');
    lists.forEach(([selector, isRail]) => document.querySelectorAll(selector).forEach((list) => {
      const orientation = getComputedStyle(list).flexDirection.startsWith('column') ? 'vertical' : 'horizontal';
      if (list.getAttribute('aria-orientation') !== orientation) list.setAttribute('aria-orientation', orientation);
      const name = isRail ? railNames[chosen && chosen.value === 'en' ? 'en' : 'nl'] : null;
      if (name && list.getAttribute('aria-label') !== name) list.setAttribute('aria-label', name);
      const tabs = tabsOf(list);
      const stop = tabs.find((tab) => tab === document.activeElement) || tabs.find((tab) => tab.getAttribute('aria-selected') === 'true') || tabs[0];
      tabs.forEach((tab) => { const index = tab === stop ? 0 : -1; if (tab.tabIndex !== index) tab.tabIndex = index; });
    }));
  };
  const moved = (event) => {
    const tab = event.target instanceof Element ? event.target.closest('[role="tab"]') : null;
    const list = tab && tab.parentElement;
    if (!list || !lists.some(([selector]) => list.matches(selector))) return;
    const tabs = tabsOf(list);
    const at = tabs.indexOf(tab);
    const steps = { ArrowDown: at + 1, ArrowRight: at + 1, ArrowUp: at - 1, ArrowLeft: at - 1, Home: 0, End: tabs.length - 1 };
    if (at < 0 || !(event.key in steps) || event.altKey || event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    const next = tabs[(steps[event.key] + tabs.length) % tabs.length];
    tabs.forEach((one) => { one.tabIndex = one === next ? 0 : -1; });
    next.focus();
  };
  language();
  answers();
  copies();
  keys();
  named();
  new MutationObserver(() => { language(); answers(); copies(); keys(); named(); })
    .observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['name', 'data-rows'] });
  document.addEventListener('change', () => { language(); named(); }, true);
  tablists();
  new MutationObserver(tablists).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['aria-selected'] });
  document.addEventListener('change', tablists, true);
  window.addEventListener('resize', tablists);
  document.addEventListener('keydown', moved);
  document.addEventListener('click', (event) => {
    const button = event.target instanceof Element ? event.target.closest('.hand-copy button') : null;
    if (!button) return;
    event.preventDefault();
    const text = button.dataset.copy || '';
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(() => copied(button, true), () => copied(button, throughAField(text, button)));
    } else {
      copied(button, throughAField(text, button));
    }
  });
  // round 2, Task 4 (Instellingen compact): the "?" after the short help line of each form row of the settings tab whose field is
  // followed by the fold of its full help (an ia-more-block after the field's form), and after the switch of the test mode. The "?"
  // opens that fold as a popover under the line and closes it again; Escape, or a click elsewhere, closes an open one, Escape with
  // the focus back on its "?", and so for the "?" of the suppliers' help (details.ia-question). Its name for a screen reader is the
  // fold's own "Meer uitleg" in the page's language (summary span[lang=...]); the field itself is named by its label alone
  // (aria-labelledby) and described by its short help line. The style rules hide the fold's head only where the "?" stands. It
  // watches the settings' sections only, once per frame of the browser, and asks the server nothing. It also notes the rule field
  // typed in last (window.iaRuleTyped), where the focus goes back after "Ongedaan maken" (_RULES_UNDO_BACK_JS of page.py).
  const helpRows = '#settings-sections .block.ia-row, #exact-overview-switch .form > .block';
  const helpFold = (row) => {
    const holder = row.closest('.form') || row;
    const fold = holder.nextElementSibling;
    return fold && fold.classList.contains('ia-more-block') ? fold.querySelector('details.ia-more') : null;
  };
  const helpMark = () => Math.random().toString(36).slice(2, 8);
  const helpQuestions = () => document.querySelectorAll(helpRows).forEach((row, at) => {
    const details = helpFold(row);
    if (!details) return;
    const info = row.querySelector('.info-text');
    const named = row.querySelector('[data-testid="block-info"]');
    const field = row.querySelector('textarea, input:not([type=radio]):not([type=checkbox])');
    if (named && field && !field.hasAttribute('aria-labelledby')) {
      if (!named.id) named.id = 'ia-label-' + at + '-' + helpMark();
      field.setAttribute('aria-labelledby', named.id);
      if (info) {
        if (!info.id) info.id = 'ia-short-' + at + '-' + helpMark();
        field.setAttribute('aria-describedby', info.id);
      }
    }
    const line = info && getComputedStyle(info).display !== 'none' ? info : named;
    if (!line || line.querySelector(':scope > .ia-help-q')) return;
    if (!details.id) details.id = 'ia-help-' + at + '-' + helpMark();
    const lang = document.documentElement.lang === 'en' ? 'en' : 'nl';
    const word = details.querySelector('summary span[lang="' + lang + '"]');
    const press = document.createElement('button');
    press.type = 'button';
    press.className = 'ia-help-q';
    press.textContent = '?';
    press.setAttribute('aria-label', word ? word.textContent : '?');
    press.setAttribute('aria-controls', details.id);
    press.setAttribute('aria-expanded', details.open ? 'true' : 'false');
    line.appendChild(press);
  });
  const helpsClosed = (except) => document.querySelectorAll('#settings-sections .ia-help-q[aria-expanded="true"]').forEach((press) => {
    if (press === except) return;
    const details = document.getElementById(press.getAttribute('aria-controls'));
    if (details) details.open = false;
    press.setAttribute('aria-expanded', 'false');
  });
  const questionsClosed = () => document.querySelectorAll('#settings-sections details.ia-question[open]').forEach((details) => {
    details.open = false;
  });
  let helpPending = false;
  const helpSoon = () => {
    if (helpPending) return;
    helpPending = true;
    requestAnimationFrame(() => { helpPending = false; helpQuestions(); });
  };
  const helpWatched = () => {
    const root = document.getElementById('settings-sections');
    if (!root) { setTimeout(helpWatched, 400); return; }
    helpQuestions();
    new MutationObserver(helpSoon).observe(root, { childList: true, subtree: true });
  };
  helpWatched();
  document.addEventListener('input', (event) => {
    const field = event.target instanceof Element ? event.target.closest('#rules-compact textarea, #rules-compact input[type=checkbox]') : null;
    if (field) window.iaRuleTyped = field;
  }, true);
  document.addEventListener('change', () => document.querySelectorAll('#settings-sections .ia-help-q').forEach((press) => {
    const details = document.getElementById(press.getAttribute('aria-controls'));
    const word = details && details.querySelector('summary span[lang="' + (document.documentElement.lang === 'en' ? 'en' : 'nl') + '"]');
    if (word) press.setAttribute('aria-label', word.textContent);
  }));
  document.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    const press = target ? target.closest('.ia-help-q') : null;
    if (!press) {
      if (!(target && target.closest('.ia-more-block'))) helpsClosed(null);
      if (!(target && target.closest('details.ia-question'))) questionsClosed();
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    const details = document.getElementById(press.getAttribute('aria-controls'));
    if (!details) return;
    helpsClosed(press);
    details.open = !details.open;
    press.setAttribute('aria-expanded', details.open ? 'true' : 'false');
  }, true);
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    const open = document.querySelector('#settings-sections .ia-help-q[aria-expanded="true"]');
    const question = document.querySelector('#settings-sections details.ia-question[open]');
    if (open) {
      helpsClosed(null);
      open.focus();
    }
    if (question) {
      questionsClosed();
      const summary = question.querySelector('summary');
      if (summary) summary.focus();
    }
  });
}
"""


# The two exploration services by the name a screen reader says after a control of their block (named in PAGE_JS).
SERVICE_NAMES = {"azure_openai": "Azure OpenAI", "foundry": "Foundry"}


def screen_reader_names() -> dict[str, dict[str, str]]:
    """For each language, the name for a screen reader of each control of the two service blocks that shares its visible text with
    the other block, by the selector of the element that takes it: the button "Sleutel verwijderen", the field "Deployment" and the
    key box (the gate's P5). Each name starts with the visible text, so that a user of speech input can say what is shown."""
    names = {}
    for language, words in STRINGS.items():
        names[language] = {}
        for value, service in SERVICE_NAMES.items():
            names[language][f"#settings-{value}-remove"] = words["settings_ai_named:remove"].format(service=service)
            names[language][f"#settings-{value}-key input"] = words["settings_ai_named:key"].format(service=service)
            names[language][f"#settings-{value}_deployment input, #settings-{value}_deployment textarea"] = (
                words["settings_ai_named:deployment"].format(service=service))
    return names


PAGE_JS = PAGE_JS.replace("__NAMES__", json.dumps(screen_reader_names(), ensure_ascii=False))
PAGE_JS = PAGE_JS.replace("__RAIL__", json.dumps({language: words["settings_tab"] for language, words in STRINGS.items()}, ensure_ascii=False))


# lane of round 2, Task 2, Beoordelen in layout B: its block at the end of PAGE_JS. It gives each short word of a point's choice in the
# decision panel ("Overnemen", "Houden", "Vragen", "Onopgelost") today's full sentence as its title, in the page's language, from the
# words of i18n.py (decision values by language), and writes the short word of the chosen choice as a decided point's state word; it
# marks the groups of the case list, a heading before the first case of each group ("Ter beoordeling", "Mislukt", "Zelf bekijken",
# with their counts, and "Niet meer op de lijst" without one), read from the list's classes, which give the group of each case and
# the language of the labels in the same answer as the labels (_list_classes of page.py; after the second reader, as the words of a
# label's second line counted a failed case as one for review while a language switch was under way); it keeps the chosen case in
# view in the list, and the list at its top once no case is chosen; and it makes the list one stop of the Tab key, as a radio
# group of the browser is, the arrow keys moving to the case above or under and choosing it (the page library names each radio of
# the list apart). It does so at the load, whenever the page renders anew, at a choice and at the language switch, and leaves what
# is right as it is, so that its own change does not call it again without end. The headings are elements of the script, outside
# the radio's own labels, which it never changes.
_REVIEW_WORDS = {language: {"titles": {decision: words[decision] for decision in ("confirm", "keep", "ask", "unresolved", "sent", "resend")},
                            "groups": {"review": words["state:review"], "failed": words["state:failed"], "look": words["state:look"],
                                       "gone": words["review_list_gone"]},
                            "pages": {"one": words["review_pages_one"], "many": words["review_pages"]},
                            "nextPoint": words["review_next_point"], "returnPoint": words["review_return_point"],
                            "upload": words["other_drop"]}
                 for language, words in STRINGS.items()}

# Navigation only reads the rendered points and marks. The page's existing handlers still save every decision.
_BUYER_NAVIGATION_JS = """
  let activePoint = null;
  let activePointCase = null;
  let evidenceButton = null;
  let evidenceCase = null;
  const selectedCase = () => document.querySelector('#review-case-list input:checked')?.value;
  const openPoints = () => {
    if (!document.querySelector('#review-left .prose p') || document.querySelector('#review-gone .prose p')) return [];
    return Array.from(document.querySelectorAll('#review-case .ia-decision-required')).filter(
      (row) => !row.querySelector('.row-note:not(.refused) .prose p')
    );
  };
  const clearEvidence = () => {
    document.querySelectorAll('#review-documents .ia-active-mark').forEach((mark) => mark.remove());
    evidenceButton = null;
    evidenceCase = null;
  };
  const pointNumber = (row) => Number(row?.querySelector('.ia-point-no')?.textContent || 0);
  const activatePoint = (row) => {
    if (activePoint === row) return;
    if (evidenceButton && evidenceButton.closest('.decision-row') !== row) clearEvidence();
    activePoint?.classList.remove('ia-active-point');
    activePoint = row;
    activePointCase = row ? selectedCase() : null;
    activePoint?.classList.add('ia-active-point');
  };
  const focusPoint = (row) => {
    const heading = row?.querySelector('.ia-point-head');
    if (!heading) return;
    activatePoint(row);
    heading.tabIndex = -1;
    heading.scrollIntoView({ block: 'start', inline: 'nearest' });
    heading.focus({ preventScroll: true });
  };
  const navigateReview = () => {
    const words = reviewWords[reviewLanguage()];
    const next = document.getElementById('review-next-point');
    if (next) {
      if (next.textContent !== words.nextPoint) next.textContent = words.nextPoint;
      next.hidden = openPoints().length === 0;
    }
    if (activePoint && (!activePoint.isConnected || activePointCase !== selectedCase())) activatePoint(null);
    if (evidenceButton && (!evidenceButton.isConnected || evidenceCase !== selectedCase())) clearEvidence();
    const back = document.getElementById('review-return-point');
    if (back) {
      const number = pointNumber(evidenceButton?.closest('.decision-row'));
      const label = number ? words.returnPoint.replace('{n}', number) : '';
      if (back.textContent !== label) back.textContent = label;
      back.hidden = !number;
    }
    const upload = document.querySelector('#files-upload .upload-container');
    if (upload && upload.getAttribute('aria-label') !== words.upload) upload.setAttribute('aria-label', words.upload);
  };
  const showMarkedLine = (frame, page, box, button) => {
    const scroll = frame.querySelector('.grid-wrap');
    const thumbnail = scroll?.querySelectorAll('.gallery-item .thumbnail-lg')[page - 1];
    const image = thumbnail?.querySelector('img');
    if (!image) return;
    const [left, top, right, bottom] = box;
    const mark = document.createElement('span');
    mark.className = 'ia-active-mark';
    mark.setAttribute('aria-hidden', 'true');
    mark.style.inset = `${top * 100}% ${(1 - right) * 100}% ${(1 - bottom) * 100}% ${left * 100}%`;
    thumbnail.append(mark);
    const center = () => {
      if (evidenceButton !== button || !mark.isConnected) return;
      const imageTop = image.getBoundingClientRect().top - scroll.getBoundingClientRect().top;
      scroll.scrollTop += imageTop + image.clientHeight * (top + bottom) / 2 - scroll.clientHeight / 2;
    };
    if (image.complete && image.naturalWidth) center();
    else {
      image.addEventListener('load', center, { once: true });
      image.loading = 'eager';
    }
  };
  const showEvidence = (button) => {
    const row = button.closest('.decision-row');
    clearEvidence();
    activatePoint(row);
    evidenceButton = button;
    evidenceCase = selectedCase();
    const targets = JSON.parse(button.dataset.evidence).map(([side, page, box]) => ({
      frame: document.querySelector(`#review-documents .ia-evidence-${side}`), page, box,
    })).filter(({ frame }) => frame);
    document.querySelector('#review-comparison > button.open')?.click();
    targets.forEach(({ frame }) => frame.querySelector('button[aria-label="Close"]')?.click());
    navigateReview();
    requestAnimationFrame(() => {
      if (evidenceButton !== button || !button.isConnected) return;
      targets.forEach(({ frame, page, box }) => showMarkedLine(frame, page, box, button));
      const back = document.getElementById('review-return-point');
      if (back?.getClientRects().length) {
        targets[0]?.frame.scrollIntoView({ block: 'start', inline: 'nearest' });
        back.focus({ preventScroll: true });
      }
    });
  };
  document.addEventListener('focusin', (event) => {
    const row = event.target.closest?.('#review-case .decision-row');
    if (row) activatePoint(row);
  });
  document.addEventListener('click', (event) => {
    const button = event.target.closest?.('button');
    if (!button) return;
    if (button.id === 'review-next-point') {
      const points = openPoints();
      focusPoint(points.find((row) => pointNumber(row) > pointNumber(activePoint)) || points[0]);
    } else if (button.id === 'review-return-point') {
      focusPoint(evidenceButton?.closest('.decision-row'));
    } else if (button.matches('#review-case .ia-show-evidence')) {
      showEvidence(button);
    }
  });
"""

_REVIEW_JS = """
  // layout B of Beoordelen (round 2 of the redesign, Task 2)
  const reviewTitles = __TITLES__;
  const reviewWords = __REVIEW_WORDS__;
  const reviewLanguage = () => { const chosen = document.querySelector('.language-switch input:checked'); return chosen && chosen.value === 'en' ? 'en' : 'nl'; };
  __BUYER_NAVIGATION__
  let reviewShown = '';
  const reviewLaidOut = () => {
    navigateReview();
    const titles = reviewTitles[reviewLanguage()];
    document.querySelectorAll('#review-panel .decision-row .wrap > label').forEach((label) => {
      const input = label.querySelector('input');
      const title = input ? titles[input.value] : null;
      if (title && label.getAttribute('title') !== title) label.setAttribute('title', title);
      if (title && input.getAttribute('aria-description') !== title) input.setAttribute('aria-description', title);
    });
    const keyed = !!document.getElementById('ia-shortcuts-on');         // the setting review_shortcuts: the digits stand on the choices
    const digits = { confirm: '1', keep: '2', ask: '3', unresolved: '4' };
    document.querySelectorAll('#review-panel .decision-row .wrap > label').forEach((label) => {
      const input = label.querySelector('input');
      const digit = keyed && input ? digits[input.value] : null;
      if (digit && label.dataset.key !== digit) label.dataset.key = digit;
      if (!digit && label.dataset.key) delete label.dataset.key;
    });
    document.querySelectorAll('#review-panel .decision-row').forEach((row) => {
      // the full sentence of the choice that has the keyboard's focus, as a line under the control (the style rules show it)
      const control = row.querySelector('fieldset');
      const focused = row.querySelector('.wrap > label > input:focus');
      const full = focused ? focused.parentElement.getAttribute('title') || '' : '';
      if (control && (control.dataset.full || '') !== full) { if (full) control.dataset.full = full; else delete control.dataset.full; }
      const checked = row.querySelector('.wrap > label > input:checked');
      const word = row.querySelector('.ia-point-word');
      const short = checked && checked.parentElement.querySelector('span');
      if (word && short && word.textContent !== short.textContent) word.textContent = short.textContent;
    });
    // the row above the points counts the points without a choice (a single choice does not draw it again), and goes below two
    const above = document.querySelector('#review-panel .decision-bulk');
    const panel = document.getElementById('review-panel');
    let gone = false;
    if (above) {
      const left = Array.from(document.querySelectorAll('#review-panel .decision-row')).filter((row) => !row.querySelector('.wrap > label > input:checked')).length;
      const said = above.querySelector('.decision-bulk-title p');
      if (said && left > 1 && said.textContent !== said.textContent.replace(/[0-9]+/, left)) said.textContent = said.textContent.replace(/[0-9]+/, left);
      gone = left < 2;
    }
    // the mark stands on the panel: the page library uses the element of the row again for a point of the next case, and a style on it
    // would hide that point
    if (panel && gone !== (panel.dataset.bulk === 'off')) { if (gone) panel.dataset.bulk = 'off'; else delete panel.dataset.bulk; }
    // each document frame names its pages after its label, and fades at its foot while its pages run on under it (gate of round 2)
    const pageWords = reviewWords[reviewLanguage()].pages;
    document.querySelectorAll('#review-documents .doc-view').forEach((frame) => {
      const name = frame.querySelector(':scope > label');
      const count = frame.querySelectorAll('.gallery-item').length;
      const said = count ? (count === 1 ? pageWords.one : pageWords.many.replace('{n}', count)) : '';
      if (name && (name.dataset.pages || '') !== said) { if (said) name.dataset.pages = said; else delete name.dataset.pages; }
      const pages = frame.querySelector('.grid-wrap');
      const runsOn = pages && pages.scrollHeight > pages.clientHeight + 1 ? '1' : '';
      if (pages && (pages.dataset.runsOn || '') !== runsOn) { if (runsOn) pages.dataset.runsOn = runsOn; else delete pages.dataset.runsOn; }
    });
    const box = document.getElementById('review-case-list');
    const first = box && box.querySelector('.wrap > label');
    const wrap = first && first.parentElement;
    if (!wrap) return;
    const labels = Array.from(wrap.children).filter((child) => child.tagName === 'LABEL');
    const inputs = labels.map((label) => label.querySelector('input')).filter(Boolean);
    const stop = inputs.find((input) => input.checked) || inputs[0];
    inputs.forEach((input) => { const want = input === stop ? 0 : -1; if (input.tabIndex !== want) input.tabIndex = want; });
    const marks = Array.from(box.classList);
    const letters = (marks.find((mark) => mark.startsWith('ia-groups-')) || 'ia-groups-').slice('ia-groups-'.length);
    const lang = (marks.find((mark) => mark.startsWith('ia-lang-')) || '').slice('ia-lang-'.length);
    const words = reviewWords[lang] || reviewWords[reviewLanguage()];
    const named = { r: 'review', f: 'failed', l: 'look', g: 'gone' };
    const groups = letters.length === labels.length ? letters.split('').map((letter) => named[letter] || 'review') : null;
    const counts = {};
    (groups || []).forEach((group) => { counts[group] = (counts[group] || 0) + 1; });
    const wanted = (groups || []).map((group, at) => (at === 0 || groups[at - 1] !== group) ?
      `${words.groups[group]}|${group === 'gone' ? '' : counts[group]}` : '');
    const heads = Array.from(wrap.children).filter((child) => child.classList.contains('ia-case-group'));
    const right = !groups || (heads.length === wanted.filter(Boolean).length && labels.every((label, at) => !wanted[at] ||
      (label.previousElementSibling && label.previousElementSibling.dataset.group === wanted[at])));
    if (!right) {
      heads.forEach((head) => head.remove());
      labels.forEach((label, at) => {
        if (!wanted[at]) return;
        const head = document.createElement('div');
        head.className = 'ia-case-group';
        head.dataset.group = wanted[at];
        head.setAttribute('aria-hidden', 'true');
        const [name, count] = wanted[at].split('|');
        head.append(Object.assign(document.createElement('span'), { textContent: name }), Object.assign(document.createElement('span'), { textContent: count }));
        label.before(head);
      });
    }
    // the chosen case is brought into view once for each place, top and height it takes in the list (a case that left the list
    // moves to its foot, under a heading of its own that may come in a later answer, and takes a third line)
    const chosen = wrap.querySelector('label.selected');
    const place = chosen ? `${chosen.querySelector('input') ? chosen.querySelector('input').value : ''}|${labels.indexOf(chosen)}|${labels.length}|${chosen.offsetTop}|${chosen.offsetHeight}` : '';
    if (!chosen && reviewShown) {
      box.scrollTop = 0;
      wrap.scrollLeft = 0;
    }
    const moved = place !== reviewShown;
    reviewShown = place;
    if (chosen && moved) {
      const at = chosen.getBoundingClientRect();
      const frame = box ? box.getBoundingClientRect() : at;
      const foot = frame.bottom - (parseFloat(getComputedStyle(box).paddingBottom) || 0);       // above the fade at its foot
      if (box && at.top < frame.top) box.scrollTop -= frame.top - at.top;
      if (box && at.bottom > foot) box.scrollTop += at.bottom - foot;
      const row = [wrap, box].find((one) => one && one.scrollWidth > one.clientWidth + 1);
      const side = row ? row.getBoundingClientRect() : at;
      if (row && at.left < side.left) row.scrollLeft -= side.left - at.left;
      if (row && at.right > side.right) row.scrollLeft += at.right - side.right;
    }
  };
  reviewLaidOut();
  // the text of a label changes as data (a case that left the list takes its third line), so the script reads that too
  new MutationObserver(reviewLaidOut).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['class'] });
  document.addEventListener('change', reviewLaidOut, true);
  document.addEventListener('focusin', reviewLaidOut, true);
  document.addEventListener('focusout', () => setTimeout(reviewLaidOut, 0), true);
  document.addEventListener('load', reviewLaidOut, true);              // a page of a document drawn: its frame may run on now
  // the keys 1 to 4 choose Overnemen, Houden, Vragen and Onopgelost on the first open point, while no text field has the focus and only with
  // the setting review_shortcuts; the buttons stay the way in for everyone else
  // one press decides one point (a held key repeats), and only a point that is on the screen (not while another tab is shown)
  document.addEventListener('keydown', (event) => {
    if (!document.getElementById('ia-shortcuts-on') || event.repeat || event.ctrlKey || event.altKey || event.metaKey) return;
    const value = { '1': 'confirm', '2': 'keep', '3': 'ask', '4': 'unresolved' }[event.key];
    const at = event.target;
    if (!value || (at instanceof HTMLElement && (at.isContentEditable || at.matches('textarea, select, input:not([type=radio]):not([type=checkbox]):not([type=button])')))) return;
    const open = Array.from(document.querySelectorAll('#review-panel .decision-row')).find((row) => !row.querySelector('.wrap > label > input:checked'));
    const choice = open && open.getClientRects().length && open.querySelector('.wrap > label > input[value="' + value + '"]');
    if (!choice) return;
    event.preventDefault();
    choice.click();
  }, true);
  // a fold of the panel that a press opens comes into view: the message that goes out stands under the last point, at the foot of the panel
  document.addEventListener('click', (event) => {
    const summary = event.target instanceof Element && event.target.closest('#review-panel summary');
    const fold = summary && summary.parentElement;
    if (fold) requestAnimationFrame(() => requestAnimationFrame(() => { if (fold.open) fold.scrollIntoView({ block: 'nearest' }); }));
  }, true);
  // the arrow keys in the case list, as in a radio group of the browser: the case above or under (Home and End the first and the
  // last) takes the focus and is chosen, by a click on its radio, which the list's input listener answers as a pick
  document.addEventListener('keydown', (event) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement) || !input.closest('#review-case-list')) return;
    const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key];
    if (!step && event.key !== 'Home' && event.key !== 'End') return;
    const all = Array.from(document.querySelectorAll('#review-case-list .wrap > label > input'));
    const at = all.indexOf(input);
    const next = event.key === 'Home' ? all[0] : event.key === 'End' ? all[all.length - 1] : all[at + step];
    event.preventDefault();
    if (!next || next === input) return;
    all.forEach((one) => { one.tabIndex = one === next ? 0 : -1; });
    next.focus();
    next.click();
  }, true);
"""
_REVIEW_JS = _REVIEW_JS.replace("__TITLES__", json.dumps({language: words["titles"] for language, words in _REVIEW_WORDS.items()}, ensure_ascii=False))
_REVIEW_JS = _REVIEW_JS.replace("__REVIEW_WORDS__", json.dumps(_REVIEW_WORDS, ensure_ascii=False))
_REVIEW_JS = _REVIEW_JS.replace("__BUYER_NAVIGATION__", _BUYER_NAVIGATION_JS)
PAGE_JS = PAGE_JS[:PAGE_JS.rindex("}")] + _REVIEW_JS + "}\n"


# lane of round 2, Task 5, the other tabs: one block of its own at the end of PAGE_JS. The table of "In Exact invoeren" (hand-table,
# hand_table_drawn of aid/review/page.py) carries on each row the value of its tick box in today's group (#hand-rows), which stays in
# the page, hidden, as the carrier of every handler of today. A tick in the table, or the tick-all beside the two actions, ticks the
# box of that value and dispatches its input and change events, as a click on it would, so that tick_buttons and every press read
# the ticks as before; the table's ticks, the tick-all and its line "{n} van {m} aangevinkt" (the table's data-ticked and data-all)
# are drawn from the group, whenever the table or the group is drawn anew or a box changes. The tick-all is drawn above the table's
# head and moved by the script to the start of the line of the two actions (#hand-actions), the one of a drawing before replacing
# the one of the drawing before it, and taken away while no table is drawn. The script keeps the values the buyer
# ticked in the table; each time the table is drawn anew (a new data-read: "Lijst vernieuwen", the tab chosen again, the language
# switch) it ticks again the boxes of those still listed, which a read of the list of today would leave unticked, and forgets those
# no longer listed; a press of the tab (the two actions, the pairs under the table, the two buttons of the handled changes) forgets
# them all, so that what a press leaves unticked stays so. A press on a value of the table copies it as the copy buttons of today
# do (the line hand-copy-said says what it copied, or that copying did not work), the button marked for a moment, its words left as
# they are. It asks the server nothing itself.
_OTHER_JS = """
  // round 2, Task 5 (the other tabs): the table of "In Exact invoeren" and the hidden group of today (see look.py above _OTHER_JS)
  const hand = { mine: new Set(), read: null, want: null, due: false, turn: 0, cleared: 0, pressed: null };
  const handGroup = () => new Map(Array.from(document.querySelectorAll('#hand-rows input[type="checkbox"]')).map((box) => [box.name, box]));
  const handTicks = () => Array.from(document.querySelectorAll('#hand-table input.ia-hand-tick')).filter((tick) => !tick.closest('.ia-filtered'));
  // the values that are ticked: what was last set, until the hidden group shows it, and then the group's own boxes
  const handChecked = (group) => hand.want || new Set(Array.from(group.values()).filter((box) => box.checked).map((box) => box.name));
  // sets the group to these ticks in one event, however many boxes change: the whole list goes to the listener of #hand-rows-set
  const handPush = () => {
    if (hand.due) return;
    hand.due = true;
    setTimeout(() => {
      hand.due = false;
      const proxy = document.querySelector('#hand-rows-set textarea, #hand-rows-set input');
      if (!hand.want || !proxy) return;
      window.iaHandTicked = Array.from(handGroup().keys()).filter((value) => hand.want.has(value));
      hand.turn += 1;
      proxy.value = String(hand.turn);
      proxy.dispatchEvent(new Event('input', { bubbles: true }));
    }, 0);
  };
  const handSet = (values, on) => {
    const group = handGroup();
    const want = new Set(handChecked(group));
    values.forEach((value) => {
      if (!group.has(value)) return;
      if (on) want.add(value); else want.delete(value);
    });
    hand.want = want;
    handPush();
  };
  // ticks or unticks the steps of these tick boxes, as the buyer did it himself
  const handMany = (ticks, on) => {
    const values = ticks.map((tick) => tick.dataset.value);
    values.forEach((value) => (on ? hand.mine.add(value) : hand.mine.delete(value)));
    hand.cleared = 0;
    handSet(values, on);
    handSync();
  };
  // "Selectie wissen": every tick goes, also of a row or block the search hides, and the page says how many of those there were
  window.iaHandClear = () => {
    const checked = handChecked(handGroup());
    const hidden = Array.from(document.querySelectorAll('#hand-table .ia-filtered input.ia-hand-tick')).filter((tick) => checked.has(tick.dataset.value));
    hand.mine.clear();
    handSet(Array.from(checked), false);
    hand.cleared = hidden.length;
    handSync();
  };
  const handSync = () => {
    const frame = document.querySelector('#hand-table .ia-hand-frame');
    const actions = document.getElementById('hand-actions');
    if (actions) {
      const fresh = document.querySelector('#hand-table .ia-hand-tools');
      const moved = Array.from(actions.querySelectorAll(':scope > .ia-hand-tools'));
      if (fresh) {
        moved.forEach((old) => old.remove());
        actions.prepend(fresh);
      } else if (!frame) {
        moved.forEach((old) => old.remove());
      }
    }
    const group = handGroup();
    if (frame && frame.dataset.read !== hand.read) {
      hand.read = frame.dataset.read;
      hand.want = null;
      Array.from(hand.mine).forEach((value) => { if (!group.has(value)) hand.mine.delete(value); });
      if (hand.mine.size) handSet(Array.from(hand.mine), true);
    }
    if (hand.want && Array.from(group.values()).every((box) => box.checked === hand.want.has(box.name))) hand.want = null;
    const checked = handChecked(group);
    const ticks = handTicks();
    let ticked = 0;
    document.querySelectorAll('#hand-table input.ia-hand-tick').forEach((tick) => {       // a row the search hides too
      const on = checked.has(tick.dataset.value);
      if (on && !tick.closest('.ia-filtered')) ticked += 1;
      if (tick.checked !== on) tick.checked = on;
      const row = tick.closest('tr');
      if (row) row.classList.toggle('ia-ticked', on);
      const note = row && row.nextElementSibling;
      if (note && note.classList.contains('ia-hand-note')) note.classList.toggle('ia-ticked', on);
    });
    const tools = document.querySelector('#hand-actions .ia-tick-all, #hand-table .ia-tick-all');
    if (!tools) return;
    const all = tools.querySelector('input');
    const count = tools.querySelector('#hand-ticked-count');
    const said = ((frame && frame.dataset.ticked) || '').split('{n}').join(String(ticked)).split('{m}').join(String(ticks.length));
    if (count && count.textContent !== said) count.textContent = said;
    const name = ((frame && frame.dataset.all) || '') + ' (' + said + ')';
    if (all.getAttribute('aria-label') !== name) all.setAttribute('aria-label', name);
    all.checked = ticks.length > 0 && ticked === ticks.length;
    all.indeterminate = ticked > 0 && ticked < ticks.length;
  };
  const handLater = () => setTimeout(handSync, 0);
  // a press that disables its button would drop the focus to the top of the page: it goes to the answer of the press instead
  const handSaid = () => ((document.getElementById('hand-note') || {}).textContent || '').trim();
  const handFocus = () => {
    const press = hand.pressed;
    const note = document.getElementById('hand-note');
    if (!press || !note) return;
    const lost = !document.activeElement || document.activeElement === document.body || (document.activeElement === press.button && press.button.disabled);
    if (!lost || !handSaid() || (handSaid() === press.said && !press.button.disabled)) return;
    hand.pressed = null;
    note.tabIndex = -1;
    note.focus({ preventScroll: true });
  };
  new MutationObserver(handFocus).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['disabled'] });
  document.addEventListener('focusin', (event) => { if (hand.pressed && event.target !== hand.pressed.button) hand.pressed = null; }, true);
  handSync();
  new MutationObserver(handSync).observe(document.body, { childList: true, subtree: true });
  document.addEventListener('change', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;
    if (target.matches('#hand-table input.ia-hand-tick')) {
      handMany([target], target.checked);
    } else if (target.matches('#hand-tick-all-box')) {
      handMany(handTicks(), target.checked);
    } else if (target.closest('#hand-rows')) {
      handLater();
    }
  }, true);
  document.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;
    const pressed = target.closest('#hand-actions .row > button, #hand-pairs button, #hand-done-row button');
    if (pressed) {
      hand.mine.clear();
      hand.pressed = { button: pressed, said: handSaid() };
    }
    const press = target.closest('#hand-table button[data-copy]');
    if (!press) return;
    event.preventDefault();
    const text = press.dataset.copy || '';
    const done = (ok) => {
      const data = document.getElementById('hand-copy-data');
      const line = document.getElementById('hand-copy-said');
      const words = (data && (ok ? data.dataset.copied : data.dataset.failed)) || '';
      if (line) {
        line.textContent = words.split('{text}').join(text);
        line.classList.toggle('refused', !ok);
      }
      clearTimeout(press.copiedTimer);
      press.classList.toggle('copied', ok);
      press.classList.toggle('refused', !ok);
      press.copiedTimer = setTimeout(() => press.classList.remove('copied', 'refused'), 1500);
    };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(() => done(true), () => done(throughAField(text, press)));
    } else {
      done(throughAField(text, press));
    }
  });
"""
PAGE_JS = PAGE_JS[:PAGE_JS.rindex("}")] + _OTHER_JS + "}\n"

# the blocks of the tab "In Exact invoeren" (switch hand_helpers): their script, in a module of their own (their rules ride in the head of the
# tab, _hand_tab of aid/review/page.py)
from aid.review import order_blocks_look  # noqa: E402

PAGE_JS = PAGE_JS[:PAGE_JS.rindex("}")] + order_blocks_look.JS + "}\n"

# another section of the settings tab opens at its top (aid/review/rail.py)
from aid.review.rail import SECTION_TOP_JS  # noqa: E402

PAGE_JS = PAGE_JS[:PAGE_JS.rindex("}")] + SECTION_TOP_JS + "}\n"
