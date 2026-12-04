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
.page-tabs { --ia-bar-name: 192px; --ia-bar-right: 396px; }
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
