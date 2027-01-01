"""The look of the review page: one set of tokens for the whole page, each pair checked against the contrast formula of WCAG 2.x;
the gradio theme made of them (page_theme); the style rules the theme cannot set (PAGE_CSS); and the page's load script (PAGE_JS).
Text needs 4.5:1 against its ground; the edge of a control, a focus ring and a state mark need 3:1. The ratios beside the tokens
are those of that formula.

The page stays neutral and calm: a bar at the left with the six tabs, the list of the open tab on a daylight grey ground beside it
and the work on white (the skeleton and the parts of aid/review/layout.py, round 3 of the redesign), and one blue accent for the
chosen tab, links, focus and the one primary action of a view. The rules of each view stand in a module of its own
(aid/review/view_*.py), joined last (VIEWS_CSS). The four tones (TONES) appear only on
chips and lines that carry their word, so that a colour never says something alone: "attention" for what waits for the buyer
("Ter beoordeling", the approval banner, the notice of a failed case), "problem" for what went wrong ("Mislukt", the problems of
the assistant), "done" for what is finished ("Vanzelf afgesloten", "Door u afgesloten") and "waiting" for what waits for someone
else ("Wacht op leverancier", "Wacht op Copilot"). Each tone has the colour of its words, the tint of its ground and the colour of
its mark (a dot, a bar or an edge).

The type is the PC's own face (Segoe UI on Windows), at 13, 14, 15, 16, 19 and 20 px; corners are 8 px on buttons,
fields and notices, 12 px on workspace cards and full pills on status chips and tabs; a soft layered shadow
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

from aid.review import view_case, view_enter, view_exact, view_extras, view_lists, view_rules, view_settings, view_start, view_texts
from aid.review.i18n import STRINGS
from aid.review.layout import LAYOUT_CSS, LAYOUT_JS
from aid.review.order_blocks_look import CSS as BLOCKS_CSS
from aid.review.order_blocks_look import JS as BLOCKS_JS
from aid.review.overview_css import FIGURES_CSS, FIND_CSS, OVERVIEW_CSS
from aid.review.points_css import POINTS_CSS
from aid.review.rail import SECTION_TOP_JS
from aid.review.setup_css import SETUP_CSS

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
LIST_ACTIVE = "#E1EDFE"      # the chosen row of the list at the left; INK 14.99:1, MUTED 6.02:1, ACCENT 4.77:1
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
        checkbox_border_color_selected=ACCENT, checkbox_background_color_selected=ACCENT, checkbox_border_radius="4px",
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

# The style rules the theme cannot set. The page library adds each rule a second time with .gradio-container.gradio-container-6-31-0
# .contain before it, which raises it above the library's own rules inside the page, and keeps only that second one inside @media:
# so a selector here does not begin with .gradio-container, except where it is about the container itself, and a comma stands
# between selectors only, never inside one. A class given to a component is written .block.<class>, because the library puts the
# class of a Markdown on its block and again on the text inside it. The figures line up where they are compared (tables, decision
# rows, chips and the fold), and nowhere else, since in the PC's fallback faces they spread the hyphens of a day ("16 - 11 - 2026").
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

/* the tabs: calm desktop pills on the light chrome bar; active tab in soft accent tint; settings sub-tabs as a clean segmented bar */
[role="tab"] {{ font-size: 15px; font-weight: 500; color: {MUTED}; }}
[role="tab"][aria-selected="true"] {{ color: {INK}; font-weight: 600; }}
[role="tab"][aria-selected="true"]::after {{ animation: none; }}
#settings-sections [role="tab"] {{ font-size: 14px; }}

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

/* notices: calm recessed callouts on TINT; attention callouts in amber tint */
.block.notice {{ background: {TINT}; border: 0; border-left: 4px solid {CONTROL}; border-radius: 6px; padding: 12px 16px; }}
.block.notice.attention {{ background: {_ATTENTION.tint}; border-left-color: {_ATTENTION.mark}; }}
.block.notice .prose {{ font-size: 15px; line-height: 22px; }}

/* answer lines at 16/24 right under their buttons; the note of a decision row at 14 px in 600, in the colour of done, and a refusal
   there (the class refused) in the colour of a problem */
.block.answer .prose {{ font-size: 16px; line-height: 24px; }}
.block.row-note .prose, .block.row-note .prose * {{ font-size: 14px; line-height: 20px; font-weight: 600; color: {_DONE.text}; }}
.block.row-note.refused .prose, .block.row-note.refused .prose * {{ color: {_PROBLEM.text}; }}

/* the one sentence in the place of an empty list or table, muted, so that it reads as the absence of rows and not as a message */
.block.empty-line .prose, .block.empty-line .prose * {{ color: {MUTED}; }}

button.primary:disabled {{ background: {LINE}; border-color: {LINE}; color: {MUTED}; opacity: 1; }}
button.secondary:disabled {{ background: {SURFACE_2}; border-color: {LINE_STRONG}; color: {MUTED}; box-shadow: none; opacity: 1; cursor: not-allowed; }}

/* a button beside a field stands level with the field and not with its label and help line */
.row > .form ~ button {{ align-self: flex-end; }}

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
  --ia-hair: {LINE};
  --ia-rule: {LINE_STRONG};
  --ia-soft: {TINT};
  --ia-bar: {SURFACE};
  --ia-bar-brand: {ACCENT};
  --ia-bar-ink: {ACCENT};
  --ia-bar-muted: {MUTED};
  --ia-bar-active: {ACCENT_TINT};
  --ia-bar-mark: {ACCENT};
  --ia-bar-edge: {CONTROL};
  --ia-bar-badge: {ACCENT};
  --ia-bar-badge-ink: {SURFACE};
  --ia-bar-ring: {ACCENT};
  --ia-bar-done: {_DONE.text};
  --ia-bar-attention: {_ATTENTION.text};
  --ia-bar-problem: {_PROBLEM.text};
  --ia-bar-shadow: inset -1px 0 0 {LINE};
  --ia-list: {GROUND};
  --ia-list-active: {LIST_ACTIVE};
  --ia-list-mark: {ACCENT};
  --ia-list-shadow: inset -1px 0 0 {LINE};
  --ia-float: 0px;
  --ia-pane-r: 0px;
  --ia-tab-in: 0px;
  --ia-tab-r: 0px;
  --ia-check: {ACCENT};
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

# The list of the settings: the tab list of the settings tab's own gr.Tabs (settings-sections), whose place, ground and scrolling the
# skeleton gives it, as it does every tab's list (SKELETON_CSS of aid/review/layout.py). Here stand the rows of that list: the
# title, the group headings, the count and the state words are generated content, whose values the hidden style element of the head
# gives (settings-rail-style, aid/review/rail.py); a state word is quiet, and only one that says that something is wrong or waits for
# the buyer has an icon and a colour. A row has the padding, the hover and the mark of the chosen row that ia-item has. Under 1100 px,
# and so at a zoom of 200 percent, the list is one row of tabs above the content, which scrolls sideways when the tabs do not fit. The
# rules of the page library that the list undoes (the tab list as a row, the underline of the chosen tab, the measuring copies of the
# list) name class names of gradio 6.31.0.
RAIL_CSS = """
#settings-sections > .tab-wrapper { grid-column: 1; grid-row: 1; }
#settings-sections > .tabitem { grid-column: 2; grid-row: 1; min-width: 0; }
#settings-sections > .tab-wrapper > .tab-container { flex-direction: column; flex-wrap: nowrap; align-items: stretch; width: 100%; height: auto; padding: 18px 0 12px; gap: 0; overflow: visible; background: none; }
#settings-sections > .tab-wrapper > .tab-container::after { display: none; }
#settings-sections > .tab-wrapper > .tab-container.visually-hidden { display: none; }
#settings-sections > .tab-wrapper > [role="tablist"]::before { content: var(--ia-rail-title) / ""; display: block; padding: 4px 20px 14px; font-size: 18px; line-height: 24px; font-weight: 600; color: var(--ia-ink); }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"] { position: relative; display: block; box-sizing: border-box; width: calc(100% - 2 * var(--ia-tab-in, 0px)); height: auto; min-height: 34px; margin: 0 var(--ia-tab-in, 0px); padding: 7px calc(20px - var(--ia-tab-in, 0px)); text-align: left; white-space: normal; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); background: transparent; border: 0; border-radius: var(--ia-tab-r, 0px); overflow: visible; }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]:hover:not([aria-selected="true"]) { background: var(--ia-list-hover); }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"][aria-selected="true"] { color: var(--ia-ink); background: linear-gradient(var(--ia-list-mark), var(--ia-list-mark)) 0 50% / 3px calc(100% - 2 * var(--ia-tab-in, 0px)) no-repeat, var(--ia-list-active); }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: -2px; }
#settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="regels"], #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="koppelingen"], #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="assistent"] { margin-top: 32px; }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]::before { content: var(--ia-rail-group) / ""; position: absolute; left: calc(20px - var(--ia-tab-in, 0px)); bottom: calc(100% + 4px); font-size: 13px; line-height: 16px; font-weight: 600; color: var(--ia-muted); pointer-events: none; }
#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]::after { content: var(--ia-rail-state); display: block; position: static; width: auto; height: auto; margin: 0; padding: 0 0 0 var(--ia-rail-pad, 0px); font-size: 13px; line-height: 18px; font-weight: var(--ia-rail-weight, 400); color: var(--ia-rail-tone, var(--ia-muted)); background: var(--ia-rail-dot, none); mask: var(--ia-rail-mask, none); animation: none; transform: none; }
#settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="leveranciers"]::after { content: var(--ia-rail-count); position: absolute; top: 7px; right: calc(20px - var(--ia-tab-in, 0px)); bottom: auto; left: auto; margin: 0; padding: 0; font-size: 13px; line-height: 20px; font-weight: 400; font-variant-numeric: tabular-nums; color: var(--ia-muted); background: none; mask: none; }
/* "Leveranciers" has its count after its name, so what waits for a save there stands in the other generated text, under the name; in the
   row of a narrow window the count stands in the same line as the name, and what waits under both */
#settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="leveranciers"] { display: flex; flex-direction: column; align-items: flex-start; }
#settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="leveranciers"]::before { content: var(--ia-rail-state); order: 1; position: static; padding: 0 0 0 var(--ia-rail-pad, 0px); font-size: 13px; line-height: 18px; font-weight: var(--ia-rail-weight, 400); color: var(--ia-rail-tone, var(--ia-muted)); background: var(--ia-rail-dot, none); mask: var(--ia-rail-mask, none); }
@media (max-width: 1099.98px) {
  #settings-sections > .tab-wrapper { padding: 4px; }
  #settings-sections > .tabitem { grid-column: 1; grid-row: 2; }
  #settings-sections > .tab-wrapper > [role="tablist"] { flex-direction: row; flex-wrap: nowrap; }
  #settings-sections > .tab-wrapper > [role="tablist"]::before { display: none; }
  #settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"] { flex: none; width: auto; min-height: 0; padding: 6px 12px; white-space: nowrap; }
  #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="regels"], #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="koppelingen"], #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="assistent"] { margin-top: 0; }
  #settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]::before { display: none; }
  #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="leveranciers"] { display: grid; grid-auto-columns: auto minmax(0, 1fr); align-content: center; column-gap: 8px; }
  #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="leveranciers"]::after { position: static; grid-column: 2; grid-row: 1; }
  #settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="leveranciers"]::before { display: block; grid-column: 1 / span 2; grid-row: 2; }
}
"""

# The rules that the sections of the settings tab share: a fold of help (ia-more), which holds both languages and shows the one of the
# root, and the answer of a save with the icon of its tone, which scrolls within a height of its own when it is long (ia-answer).
RULES_CSS = f"""
:root[lang="en"] .ia-more [lang="nl"], :root:not([lang="en"]) .ia-more [lang="en"] {{ display: none; }}
.ia-more summary {{ display: inline-flex; align-items: center; gap: 4px; padding: 2px 4px 2px 0; list-style: none; cursor: pointer; font-size: 14px; line-height: 20px; font-weight: 500; color: var(--ia-ring); border-radius: var(--ia-radius-s); }}
.ia-more summary::-webkit-details-marker {{ display: none; }}
.ia-more summary:focus-visible {{ outline: 2px solid var(--ia-ring); outline-offset: 2px; }}
.ia-more p {{ max-width: 60ch; margin: 6px 0 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }}
.block.ia-answer {{ max-height: 76px; overflow-y: auto; }}
.block.ia-answer .prose p {{ display: flex; align-items: flex-start; gap: 8px; margin: 0; }}
.block.ia-answer.tone-done .prose p::before, .block.ia-answer.tone-info .prose p::before, .block.ia-answer.tone-attention .prose p::before, .block.ia-answer.tone-problem .prose p::before {{ content: ""; flex: none; width: 18px; height: 18px; margin-top: 3px; mask: var(--ia-sign-info) 50% 50% / contain no-repeat; }}
.block.ia-answer.tone-done .prose p::before {{ background: var(--ia-done); mask-image: var(--ia-sign-done); }}
.block.ia-answer.tone-info .prose p::before {{ background: var(--ia-muted); }}
.block.ia-answer.tone-attention .prose p::before {{ background: var(--ia-attention); mask-image: var(--ia-sign-attention); }}
.block.ia-answer.tone-problem .prose p::before {{ background: var(--ia-problem); mask-image: var(--ia-sign-problem); }}
@media (max-height: 719.98px) {{
  .block.ia-answer {{ max-height: 50px; }}
}}
@media (forced-colors: active) {{
  .block.ia-answer .prose p::before {{ forced-color-adjust: none; background: CanvasText; }}
}}
"""

PAGE_CSS += IA_TOKENS_CSS + RAIL_CSS + RULES_CSS

# The frame: the page in the window's height, the frames that scroll inside, the narrow window.
FRAME_CSS = """
/* The page is one frame of the window's height: the page library's room above and under the page and its width of at most 1280 px
   are taken off, and the skeleton (SKELETON_CSS of aid/review/layout.py) divides it. No part of a tab is squeezed to fit (a fold or a
   block that cuts off what overflows it would be cut), and the container cuts off what overflows sideways only. ia-scroll is a frame
   that scrolls inside itself, the head of a table in it at its top. A rule inside @media names no root, as the page library keeps only
   its own prefixed copy there, and it splits a selector list at every comma, so no comma stands inside brackets there. */
.gradio-container { overflow-x: clip; overflow-y: visible; }
.gradio-container > .main.app { max-width: none; padding: 0; }
.page-tabs > .tabitem > .column { flex: 1 1 auto; min-height: 0; }
.page-tabs > .tabitem > .column > * { flex-shrink: 0; }
.ia-scroll { overflow: auto; min-height: 0; scrollbar-width: thin; }
.ia-scroll thead th { position: sticky; top: 0; z-index: 1; background: var(--ia-surface); }
"""

# What the parts of the settings share: text that stands in the page in both languages (ia-both), and the fold of help in it. The
# rules begin with the id of the sections twice (two ids), so that they weigh more than those before them, which the new looks repeat
# inside the root of their look (aid/review/looks.py). The layout of each section stands in its own module: aid/review/view_settings.py,
# view_rules.py and view_exact.py.
COMPACT_CSS = """
/* the page library counts the seconds of a press in a layer it only makes transparent, so that a screen reader read them out */
[data-testid="status-tracker"].hide { visibility: hidden; }
:root[lang="en"] .ia-both [lang="nl"], :root:not([lang="en"]) .ia-both [lang="en"] { display: none; }
.ia-both .ia-sr { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; white-space: nowrap; opacity: 0; pointer-events: none; }
§ .ia-both > .ia-more > summary { padding: 0; }
§ .ia-both > .ia-more[open] { flex: 1 1 100%; }
§ .ia-both > .ia-more p { max-width: 80ch; margin: 2px 0 6px; }
""".replace("§", "#settings-sections#settings-sections")

# Round 3 (design of 22 December 2026): the skeleton and the parts of aid/review/layout.py, then the rules of each view. They stand
# after every rule before them, and aid/review/looks.py repeats their colours after those of the rules before them, so that a plain
# rule of a view wins over an older one of the same weight in every look. The rules of the parts that package P32 added stand between
# the two, one module for each part: the set-up of the assistant (setup_css.py), what a point and its case say (points_css.py), the tab
# "Overzicht" (overview_css.py); after them those of the orders on "In Exact invoeren" (order_blocks_look.py), which go on where
# those of its view end.
VIEWS = (view_settings, view_rules, view_extras, view_texts, view_exact, view_start, view_case, view_enter, view_lists)
VIEWS_CSS = LAYOUT_CSS + "".join(view.CSS for view in VIEWS)
PIECES_CSS = SETUP_CSS + POINTS_CSS + FIGURES_CSS + OVERVIEW_CSS + FIND_CSS
ROUND3_CSS = PIECES_CSS + VIEWS_CSS + BLOCKS_CSS             # what aid/review/looks.py repeats for its looks, in this order
PAGE_CSS += FRAME_CSS + COMPACT_CSS + ROUND3_CSS

# Run once by gradio when the page has loaded. It names the page's language on <html> (nl, and en while English is chosen; gradio's
# own page says en), so that a screen reader and the browser read the page in its language; and it marks each answer line
# (.block.answer, and the note of a decision row, .block.row-note) once as a polite live region (role status), so that a screen
# reader reads an answer as it comes, without moving the focus, but not the seconds that the page library counts over
# it. It watches the page for lines that appear later. It holds no address. The status line of "Beoordelen" and every note that answers a press on a tab have the class answer (aid/review/page.py).
# It sets autocomplete "new-password" on the input of each key box of the settings tab (settings-azure_openai-key and
# settings-foundry-key, _service_block of aid/review/page.py), so that the browser does not offer to remember a key: the page library
# renders a password box with an empty autocomplete and does not apply the one of html_attributes (the review's code-1). It does so
# at the load and again whenever the page renders anew.
#
# It gives the controls of the two service blocks of the settings tab that would otherwise share one name a name of their own for a
# screen reader (named): each "Sleutel verwijderen" button, each "Deployment" field and each key box gets an aria-label that starts
# with its visible text and names its service (screen_reader_names), in the language of the page, at the load, whenever the page
# renders anew and at the language switch (the gate's P5). The page library sets no aria-label on a button itself. A group of
# choices is named by the text above it, which the page library ties to nothing; those of a case have names of their own
# (aid/review/view_case.py). What the page library says once a press is done, a word it lacks in every language, becomes the page's own
# word (doneWords).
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
  const answers = () => {
    document.querySelectorAll('.block.answer, .block.row-note').forEach((line) => {
      if (!line.hasAttribute('role')) {
        line.setAttribute('role', 'status');
        line.setAttribute('aria-live', 'polite');
      }
    });
    document.querySelectorAll('.block.answer .progress-text, .block.row-note .progress-text').forEach((clock) => {
      if (!clock.hasAttribute('aria-hidden')) clock.setAttribute('aria-hidden', 'true');
    });
  };
  const keys = () => document.querySelectorAll('#settings-azure_openai-key input, #settings-foundry-key input').forEach((box) => {
    if (box.getAttribute('autocomplete') !== 'new-password') box.setAttribute('autocomplete', 'new-password');
  });
  const names = __NAMES__;
  let groupsTied = 0;
  const named = () => {
    const chosen = document.querySelector('.language-switch input:checked');
    const words = names[chosen && chosen.value === 'en' ? 'en' : 'nl'];
    Object.entries(words).forEach(([selector, name]) => document.querySelectorAll(selector).forEach((element) => {
      if (element.getAttribute('aria-label') !== name) element.setAttribute('aria-label', name);
    }));
    document.querySelectorAll('fieldset:not([aria-label])').forEach((group) => {
      const text = group.closest('#review-case, #review-case-list') ? null : group.querySelector('[data-testid="block-info"]');
      if (!text || document.getElementById(group.getAttribute('aria-labelledby'))) return;
      if (!text.id) text.id = 'ia-group-text-' + (groupsTied += 1);
      group.setAttribute('aria-labelledby', text.id);
    });
  };
  const doneWords = __DONE__;
  new MutationObserver((changes) => changes.forEach(({ target }) => {
    if (target.nodeValue === 'common.complete') target.nodeValue = doneWords[document.documentElement.lang];
  })).observe(document.body, { characterData: true, subtree: true });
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
  keys();
  named();
  new MutationObserver(() => { language(); answers(); keys(); named(); }).observe(document.body, { childList: true, subtree: true });
  document.addEventListener('change', () => { language(); named(); }, true);
  tablists();
  new MutationObserver(tablists).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['aria-selected'] });
  document.addEventListener('change', tablists, true);
  window.addEventListener('resize', tablists);
  document.addEventListener('keydown', moved);
  // The help behind a "?" (details.ia-question): Escape, with the focus back on its "?", and a click elsewhere close an open one. And the
  // rule field typed in last (window.iaRuleTyped), where the focus goes back after "Ongedaan maken" (_RULES_UNDO_BACK_JS of page.py).
  const questionsClosed = () => document.querySelectorAll('#settings-sections details.ia-question[open]').forEach((details) => {
    details.open = false;
  });
  document.addEventListener('input', (event) => {
    const field = event.target instanceof Element ? event.target.closest('#rules-compact textarea, #rules-compact input[type=checkbox]') : null;
    if (field) window.iaRuleTyped = field;
  }, true);
  document.addEventListener('click', (event) => {
    if (!(event.target instanceof Element && event.target.closest('details.ia-question'))) questionsClosed();
  }, true);
  document.addEventListener('keydown', (event) => {
    const question = event.key === 'Escape' && document.querySelector('#settings-sections details.ia-question[open]');
    if (!question) return;
    questionsClosed();
    const summary = question.querySelector('summary');
    if (summary) summary.focus();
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
PAGE_JS = PAGE_JS.replace("__DONE__", json.dumps({language: words["stair:ok"] for language, words in STRINGS.items()}))
PAGE_JS = PAGE_JS.replace("__RAIL__", json.dumps({language: words["settings_tab"] for language, words in STRINGS.items()}, ensure_ascii=False))


# lane of round 2, Task 2, Beoordelen in layout B: its block at the end of PAGE_JS. It gives each short word of a point's choice in the
# decision panel ("Overnemen", "Houden", "Vragen", "Onopgelost") today's full sentence as its title, in the page's language, from the
# words of i18n.py (decision values by language), and writes the short word of the chosen choice as a decided point's state word; it
# marks the groups of the case list, a heading before the first case of each group (_LIST_GROUPS of page.py: "Ter beoordeling",
# "Mislukt" and so on with their counts, and "Niet meer op de lijst" without one), read from the list's classes, which give the group of each case and
# the language of the labels in the same answer as the labels (_list_classes of page.py; after the second reader, as the words of a
# label's second line counted a failed case as one for review while a language switch was under way); it keeps the chosen case in
# view in the list, and the list at its top once no case is chosen; and it makes the list one stop of the Tab key, as a radio
# group of the browser is, the arrow keys moving to the case above or under and choosing it (the page library names each radio of
# the list apart). It does so at the load, whenever the page renders anew, at a choice and at the language switch, and leaves what
# is right as it is, so that its own change does not call it again without end. The headings are elements of the script, outside
# the radio's own labels, which it never changes.
_REVIEW_WORDS = {language: {"titles": {decision: words[decision] for decision in ("confirm", "keep", "ask", "unresolved", "sent", "resend")},
                            "groups": {"review": words["state:review"], "failed": words["state:failed"], "look": words["start_group:look"],
                                       "waiting": words["state:waiting_po"], "undo": words["start_group:undo"], "gone": words["review_list_gone"]},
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
  // the open points of which the buyer does not see the heading or the choice: outside the part of the panel that scrolls, or, where the
  // page itself scrolls, outside the window above the foot of the case
  const openPointsUnseen = () => {
    const panel = document.getElementById('review-case');
    const foot = document.getElementById('review-close');
    const open = panel && foot ? openPoints() : [];
    if (!open.length) return open;
    const frame = panel.getBoundingClientRect();
    const top = Math.max(frame.top, panel.closest('.tabitem')?.getBoundingClientRect().top || 0) - 1;
    const bottom = Math.min(frame.bottom, foot.getBoundingClientRect().top) + 1;
    return open.filter((row) => {
      const [heading, choice] = ['.ia-point-head', 'fieldset'].map((part) => (row.querySelector(part) || row).getBoundingClientRect());
      return heading.top < top || choice.bottom > bottom;
    });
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
      const open = String(openPoints().length);
      if (next.dataset.open !== open) next.dataset.open = open;        // for the button above it, filled once none is open
      next.hidden = openPointsUnseen().length === 0;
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
  const lineCentred = (scroll, image, [, top, , bottom]) => {      // the line in the middle of the frame of its document, which alone scrolls
    const imageTop = image.getBoundingClientRect().top - scroll.getBoundingClientRect().top;
    scroll.scrollTop += imageTop + image.clientHeight * (top + bottom) / 2 - scroll.clientHeight / 2;
  };
  const showMarkedLine = (frame, page, box, button, wanted) => {    // wanted: the page goes to this line, the first of the point in its document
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
    if (!wanted) return;
    const center = () => {
      if (evidenceButton === button && mark.isConnected) lineCentred(scroll, image, box);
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
    caseDocumentsShown();                          // of aid/review/view_case.py: the documents, where the comparison stood in their place
    navigateReview();
    requestAnimationFrame(() => {
      if (evidenceButton !== button || !button.isConnected) return;
      targets.forEach(({ frame, page, box }, at) => showMarkedLine(frame, page, box, button, targets.findIndex((one) => one.frame === frame) === at));
      const back = document.getElementById('review-return-point');
      if (back?.getClientRects().length) {
        targets[0]?.frame.scrollIntoView({ block: 'start', inline: 'nearest' });
        back.focus({ preventScroll: true });
      }
    });
  };
  let navigationDue = false;                        // whether an open point is out of view changes as the buyer scrolls or sizes the window
  const navigateSoon = (event) => {
    if (navigationDue || (event.type === 'scroll' && !event.target.matches?.('#review-case, .tabitem'))) return;
    navigationDue = true;
    requestAnimationFrame(() => { navigationDue = false; navigateReview(); });
  };
  document.addEventListener('scroll', navigateSoon, { capture: true, passive: true });
  window.addEventListener('resize', navigateSoon);
  document.addEventListener('focusin', (event) => {
    const row = event.target.closest?.('#review-case .decision-row');
    if (row) activatePoint(row);
  });
  document.addEventListener('click', (event) => {
    const button = event.target.closest?.('button');
    if (!button) return;
    if (button.id === 'review-next-point') {
      const points = openPointsUnseen();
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
    // each document frame names its pages after its label (gate of round 2)
    const pageWords = reviewWords[reviewLanguage()].pages;
    document.querySelectorAll('#review-documents .doc-view').forEach((frame) => {
      const name = frame.querySelector(':scope > label');
      const count = frame.querySelectorAll('.gallery-item').length;
      const said = count ? (count === 1 ? pageWords.one : pageWords.many.replace('{n}', count)) : '';
      if (name && (name.dataset.pages || '') !== said) { if (said) name.dataset.pages = said; else delete name.dataset.pages; }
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
    const named = { r: 'review', f: 'failed', l: 'look', w: 'waiting', u: 'undo', g: 'gone' };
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
        head.className = 'ia-case-group ia-group';
        head.dataset.group = wanted[at];
        head.setAttribute('aria-hidden', 'true');
        const [name, count] = wanted[at].split('|');
        head.append(Object.assign(document.createElement('span'), { textContent: name }), Object.assign(document.createElement('span'), { textContent: count }));
        label.before(head);
      });
    }
    // the chosen case is brought into view once for each place, top and height it takes in the list (a case that left the list
    // moves to its foot, under a heading of its own that may come in a later answer)
    const chosen = wrap.querySelector('label.selected');
    const place = chosen ? `${chosen.querySelector('input') ? chosen.querySelector('input').value : ''}|${labels.indexOf(chosen)}|${labels.length}|${chosen.offsetTop}|${chosen.offsetHeight}` : '';
    if (!chosen && reviewShown) {
      box.scrollTop = 0;
      box.scrollLeft = 0;                          // the strip of a narrow window begins at "Ter beoordeling" again
    }
    const moved = place !== reviewShown;
    reviewShown = place;
    if (chosen && moved) {
      const at = chosen.getBoundingClientRect();
      const frame = box ? box.getBoundingClientRect() : at;
      const foot = frame.bottom - (parseFloat(getComputedStyle(box).paddingBottom) || 0);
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
  // the keys 1 to 4 choose Overnemen, Houden, Vragen and Onopgelost on the first open point, while no text field has the focus and only with
  // the setting review_shortcuts; the buttons stay the way in for everyone else
  // one press decides one point (a held key repeats), and only a point that is on the screen (not while another tab is shown)
  document.addEventListener('keydown', (event) => {
    if (!document.getElementById('ia-shortcuts-on') || event.repeat || event.ctrlKey || event.altKey || event.metaKey) return;
    const value = { '1': 'confirm', '2': 'keep', '3': 'ask', '4': 'unresolved' }[event.key];
    const at = event.target;
    if (!value || (at instanceof HTMLElement && (at.isContentEditable || at.matches('textarea, select, input:not([type=radio]):not([type=checkbox]):not([type=button])')))) return;
    const open = Array.from(document.querySelectorAll('#review-panel .decision-row')).find((row) => !row.querySelector('.wrap > label > input:checked'));
    const choice = open && open.getClientRects().length && !open.closest('[inert]') && open.querySelector('.wrap > label > input[value="' + value + '"]');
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


# The script of the other tabs: "In Exact invoeren" has its own in aid/review/view_enter.py; what stands here is that of the rows per
# order that its table has with the switch hand_helpers (aid/review/order_blocks_look.py), which rides on it, so after it.
# In a narrow window, where the sections of the settings scroll as one, a press on another section begins at its top (aid/review/rail.py).
_OTHER_JS = BLOCKS_JS + SECTION_TOP_JS
PAGE_JS = PAGE_JS[:PAGE_JS.rindex("}")] + LAYOUT_JS + "".join(view.JS for view in VIEWS) + _OTHER_JS + "}\n"
