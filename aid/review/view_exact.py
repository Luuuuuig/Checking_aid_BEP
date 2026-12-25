"""The layout of "Koppeling met Exact" and "Stand van de assistent" (round 3 of the redesign, design of 22 December
2026, sections 6.5 and 6.6), on the parts of aid/review/layout.py. CSS holds its style rules, on the style variables --ia-* only,
and JS its script, which runs inside the one function of PAGE_JS; aid/review/look.py joins both into the page. The HTML that they
style is that of aid/review/exact_view.py.

"Koppeling met Exact" opens on its overview, one column: the head, a row for each part, the counts in one line, and the test mode. The
switch is the checkbox of the page library, with what the test mode does beside it: the rules show the text of the state the switch
is in, so that it needs no answer of the server. Its own label is for a screen reader. Before the switch goes off the script holds
the click and shows the question under it; the space bar and the Enter key go the same way.

Each part is a page of its own with the way back on top. The parts that are set up with a sample have three steps in a row, of which one
is open, and their buttons at the foot. The fields, the choices and the drop zone are those of the page library: the rules put a label
beside its field and the words of the page over the drop zone, whose own words are English. A refused "Testen" names the fields at fault
in data-refused of its answer, by which the rules give each its red edge (_refused).

"Stand van de assistent" is one column: the head, the verdict and the rows, and a line that opens the log. The log is hidden while
that line is closed. The answer of "Vernieuwen" stands under it, over the empty right of the head, so that it moves nothing."""

from aid.review.exact_settings import ARTICLE_FORM, EXPORT_FORM, MEANINGS, SLOTS, field_key
from aid.review.i18n import STRINGS
from aid.review.view_rules import CHOICE, LABEL, TICK

# The words of the parts of the page library in the section, as those of view_rules.py: the script of view_settings.py writes them.
WORDS = {f"#exact-back-{part}": "exact_title" for part in ("po", "numbers", "export", "articles", "tryout")}
WORDS |= {f"#exact-field-{field}{LABEL}": f"exact_field:{field}" for field in (
    "po_label", "date_label", "supplier_label", "supplier_line", "version_label", "currency_label", "incoterm_label", "title_word", "numbers",
    "table_end", "po_words", "po_digits_least", "po_digits_most")}
WORDS |= {f"#export-field-{field}{LABEL}": field_key(field) for field in EXPORT_FORM}
WORDS |= {f"#articles-field-{field}{LABEL}": f"exact_articles_field:{field}" for field in ARTICLE_FORM}
WORDS |= {f"#{part}-numbers{LABEL}": "exact_export_field:numbers" for part in ("export", "articles")}
WORDS |= {
    "#exact-find": "exact_find", "#exact-field-per_piece" + TICK: "exact_field:per_piece",
    "#exact-field-po_words .info-text": "exact_help:po_words", "#exact-numbers-save": "exact_po_number_save",
    "#export-fill-down" + TICK: "exact_export_field:fill_down", ".ia-f-tryout-po" + LABEL: "tryout_po", ".ia-f-tryout-change" + LABEL: "tryout_change",
    "#tryout-give": "tryout_give", "#tryout-make": "tryout_make", "#tryout-cart-change" + LABEL: "tryout_cart_change",
    "#tryout-cart-make": "tryout_cart_make", "#assistant-log" + LABEL: "assistant_log"}
WORDS |= {place + CHOICE.format(key.split(":")[1]): key for place, kind in ((".ia-f-tryout-change", "tryout_change:"), ("#tryout-cart-change", "tryout_cart_change:"))
          for key in STRINGS["nl"] if key.startswith(kind)}
EMPTY = {"#exact-field-table_end :is(input, textarea)": "exactview:empty_end"}
CHOSEN = {f"#{part}-fields input": ["exact_export_no_column"] for part in ("export", "articles")} | {
    "#exact-po-slots input": [f"exact_meaning:{meaning}" for meaning in MEANINGS]}


def _refused() -> str:
    """The boxes of the fields that a refused "Testen" names, as one list of selectors: a field above the table and a word of the title
    row by their places in _exact_section (aid/review/page.py), a field of an export by its own id. A field that has the focus is not
    among them, so that it shows its focus as any other field does."""
    boxes = {("po", "po_label"): "#exact-po-main .form > .block:nth-child(1) textarea",
             ("po", "supplier_line"): "#exact-po-main .form > .block:nth-child(4) textarea",
             ("po", "title_row"): "#exact-po-title textarea", ("po", "senders"): "#exact-po-senders textarea"}
    boxes |= {("po", f"columns-{n}"): f"#exact-po-slots .form > .block:nth-child({n}) .container > .wrap" for n in range(1, SLOTS + 1)}
    boxes |= {("export", field): f"#export-field-{field} .container > .wrap" for field in EXPORT_FORM}
    boxes |= {("articles", field): f"#articles-field-{field} .container > .wrap" for field in ARTICLE_FORM}
    boxes |= {(part, "sample"): ".exact-drop-place .upload-container" for part in ("po", "export", "articles")}
    boxes |= {("numbers", "words"): ".form > .block:first-child textarea", ("numbers", "digits"): ".form > .block:nth-child(n+2) textarea"}
    return ", ".join(f'#settings-sections #exact-view-{part}:has([data-refused~="{field}"]) {box}:not(:focus-within)'
                     for (part, field), box in boxes.items())


CSS = """
/* Koppeling met Exact: the overview */
#settings-sections #exact-overview { gap: 0; }
.exact-sub { display: flex; align-items: center; gap: 6px; margin: 26px 0 6px; }
.exact-sub:first-child { margin-top: 0; }
.exact-sub > .ia-sub { flex: none; margin: 0; }
#settings-sections#settings-sections #exact-block .ia-question[open] > p { left: 0; right: auto; max-width: min(420px, 60vw); }
#settings-sections#settings-sections #exact-block .ia-question > p > span { display: block; }
#settings-sections#settings-sections #exact-block .ia-question > p > span + span { margin-top: 8px; }
.exact-counts { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 24px; margin: 10px 0 0; padding: 0; list-style: none; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.exact-counts li { margin: 0; padding: 3px 0; }
.exact-counts li > .ia-go { margin: -3px 0; padding: 3px 0; font-size: 13px; line-height: 18px; }
#settings-sections #exact-overview-switch { display: grid; grid-template-columns: 38px minmax(0, 1fr); gap: 0 14px; align-items: start; padding: 6px 0 0; }
#settings-sections #exact-overview-switch .ia-switch { width: 46px; min-width: 0; margin: -4px; padding: 4px; background: none; border: 0; box-shadow: none; }
#settings-sections #exact-overview-switch .ia-switch > label.checkbox-container { position: relative; display: grid; width: 38px; height: 22px; margin: 0; }
#settings-sections #exact-overview-switch .ia-switch .label-text { position: absolute; width: 1px; height: 1px; margin: 0; font-size: 0; line-height: 0; color: transparent; }
#settings-sections #exact-overview-switch .ia-switch .info-text, #settings-sections #exact-overview-switch .ia-switch [data-testid="status-tracker"] { display: none; }
#settings-sections #exact-overview-switch .ia-switch input:checked { background: var(--ia-check, var(--ia-accent)); }
.exact-mode { display: grid; grid-template-columns: minmax(0, 1fr) auto; column-gap: 24px; align-items: start; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.exact-mode > p { grid-column: 1; grid-row: 1; margin: 0; }
.exact-mode > p b { display: block; font-weight: 600; line-height: 22px; }
.exact-mode > p > span { display: block; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.exact-mode > .ia-go { grid-column: 2; grid-row: 1; }
.exact-mode-ask { grid-column: 1 / -1; margin-top: 12px; }
#exact-overview-switch:has(input:checked) .exact-mode-off, #exact-overview-switch:not(:has(input:checked)) .exact-mode-on, #exact-overview-switch:not(:has(input:checked)) .exact-mode-ask { display: none; }
.exact-answers { display: inline-flex; align-items: center; gap: 8px; }
#settings-sections #exact-overview-switch > #exact-switch-note { grid-column: 2; min-width: 0; margin: 10px 0 0; }
#settings-sections #exact-overview-switch > #exact-switch-note .prose p { font-size: 14px; line-height: 20px; }
@media (max-width: 760px) {
  .exact-mode { grid-template-columns: minmax(0, 1fr); row-gap: 4px; }
  .exact-mode > .ia-go { grid-column: 1; grid-row: 2; justify-self: start; }
  .exact-mode-ask .exact-answers { grid-column: 2; flex-wrap: wrap; }
}

/* Koppeling met Exact: a page of its own for each part, with the way back on top */
#settings-sections #exact-block [id^="exact-view-"], #settings-sections #exact-block [id^="exact-view-"] .column { gap: 0; }
#settings-sections #exact-block .ia-exact-back { position: relative; flex: none; align-self: flex-start; width: auto; min-width: 0; min-height: 24px; margin: -2px 0 6px; padding: 2px 0 2px 20px; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ring); background: none; border: 0; border-radius: var(--ia-radius-s); box-shadow: none; }
#settings-sections #exact-block .ia-exact-back::before { content: ""; position: absolute; left: 0; top: 4px; width: 16px; height: 16px; background: currentColor; mask: var(--ia-sign-chevron) 50% 50% / contain no-repeat; rotate: 180deg; }
#settings-sections #exact-block .ia-exact-back:hover { text-decoration: underline; background: none; }
#settings-sections #exact-block .ia-exact-back:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }

/* the three steps in a row, with the marks of ia-stair-step */
.ia-steps { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; margin: -4px 0 22px; padding: 0; list-style: none; }
.ia-steps > .ia-stair-step { display: flex; align-items: center; gap: 10px; width: auto; margin: 0; padding: 0; }
.ia-steps > .ia-stair-step + .ia-stair-step::before { content: ""; flex: none; width: 34px; height: 1px; background: var(--ia-rule); }
.ia-steps button { display: inline-flex; align-items: center; gap: 9px; margin: 0; padding: 0 6px 0 0; font-family: inherit; font-size: 14px; line-height: 20px; font-weight: 400; color: var(--ia-muted); background: none; border: 0; border-radius: 14px; cursor: pointer; }
.ia-steps button[aria-current="step"] { color: var(--ia-ink); }
.ia-steps button:hover .ia-stair-name { text-decoration: underline; }
.ia-steps button:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
/* a part that is set opens on its columns, without a sample: its first step is not done then, and keeps its number */
#exact-view-po:has(#exact-po-lines .is-empty) .ia-stair-step:first-child[data-state="ok"] .ia-stair-no, #exact-view-export:has(#export-rows .is-empty) .ia-stair-step:first-child[data-state="ok"] .ia-stair-no,
  #exact-view-articles:has(#articles-rows-drawn .is-empty) .ia-stair-step:first-child[data-state="ok"] .ia-stair-no { color: var(--ia-muted); background: none; border-color: var(--ia-control); }
#exact-view-po:has(#exact-po-lines .is-empty) .ia-stair-step:first-child[data-state="ok"] .ia-stair-no b, #exact-view-export:has(#export-rows .is-empty) .ia-stair-step:first-child[data-state="ok"] .ia-stair-no b,
  #exact-view-articles:has(#articles-rows-drawn .is-empty) .ia-stair-step:first-child[data-state="ok"] .ia-stair-no b { display: block; }
#exact-view-po:has(#exact-po-lines .is-empty) .ia-stair-step:first-child[data-state="ok"] .ia-stair-no .ia-icon, #exact-view-export:has(#export-rows .is-empty) .ia-stair-step:first-child[data-state="ok"] .ia-stair-no .ia-icon,
  #exact-view-articles:has(#articles-rows-drawn .is-empty) .ia-stair-step:first-child[data-state="ok"] .ia-stair-no .ia-icon { display: none; }

/* step 1: the sample */
#settings-sections [id^="exact-"][id$="-already"] .ia-state { margin: 0 0 14px; color: var(--ia-ink); }
#settings-sections [id^="exact-"][id$="-already"] .ia-icon { color: var(--ia-done); }
#settings-sections .exact-drop-place { position: relative; gap: 0; width: 100%; max-width: 620px; }
#settings-sections .exact-drop-place > .block:not(.exact-drop) { margin: 0; padding: 0; background: none; border: 0; box-shadow: none; }
#settings-sections .exact-drop-place > .block:has(.upload-container) { height: 180px; }
#settings-sections .exact-drop-place [data-testid="block-label"] { position: absolute; width: 1px; height: 1px; margin: 0; padding: 0; font-size: 0; line-height: 0; color: transparent; background: none; border: 0; box-shadow: none; pointer-events: none; }
#settings-sections .exact-drop-place [data-testid="block-label"] > span { display: none; }
#settings-sections .exact-drop-place .upload-container { box-sizing: border-box; width: 100%; min-height: 0; background: var(--ia-soft); border: 1.5px dashed var(--ia-control); border-radius: var(--ia-radius-l); cursor: pointer; }
#settings-sections .exact-drop-place .upload-container:hover { background: var(--ia-accent-tint); border-color: var(--ia-accent); }
#settings-sections .exact-drop-place .upload-container:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
#settings-sections .exact-drop-place [data-testid="upload-text"] { visibility: hidden; }
#settings-sections .exact-drop-place > .exact-drop { position: absolute; inset: 0; width: auto; padding: 0 20px; pointer-events: none; }
#settings-sections .exact-drop-place:not(:has(.upload-container)) > .exact-drop { display: none; }
#settings-sections .exact-drop-place > .exact-drop, .exact-drop .html-container, .exact-drop .html-container > div { height: 100%; }
.exact-drop .ia-both { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; height: 100%; font-size: 14px; line-height: 20px; text-align: center; color: var(--ia-ink); }
.exact-drop .ia-icon { width: 24px; height: 24px; margin-bottom: 4px; color: var(--ia-muted); }
.exact-drop b { font-weight: 600; }
.exact-drop small { font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#settings-sections #exact-block .file-preview-holder { box-sizing: border-box; height: auto; min-height: 0; padding: 6px 44px 6px 14px; background: var(--ia-soft); border: 1px solid var(--ia-rule); border-radius: var(--ia-radius-m); }
#settings-sections #exact-block .file-preview { width: 100%; max-height: none; margin: 0; padding: 0; border-spacing: 0; font-size: 14px; line-height: 20px; }
#settings-sections #exact-block .file-preview tr { margin: 0; padding: 0; background: none; border: 0; }
#settings-sections #exact-block .file-preview td { margin: 0; padding: 7px 0; font-weight: 600; color: var(--ia-ink); }
#settings-sections #exact-block .file-preview td.download { font-weight: 400; }
#settings-sections .exact-drop-place .icon-button-wrapper { top: 8px; right: 8px; background: none; border: 0; box-shadow: none; }
#settings-sections .exact-drop-place .icon-button { min-width: 24px; min-height: 24px; }
.exact-label { display: flex; align-items: center; gap: 4px; margin: 20px 0 4px; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
#settings-sections #exact-po-senders > .form, #settings-sections #export-row, #settings-sections #articles-row { padding: 0; background: none; border: 0; box-shadow: none; }
#settings-sections #exact-po-senders .form > .block { width: 100%; max-width: 360px; margin: 0; padding: 0; border: 0; }
#settings-sections #exact-po-senders [data-testid="block-info"] { position: absolute; width: 1px; height: 1px; margin: 0; font-size: 0; line-height: 0; color: transparent; }
#settings-sections #exact-po-senders textarea { min-height: 36px; padding: 7px 11px; font-size: 14px; line-height: 20px; }

/* step 2: the fields, each with its label beside it, and the sample beside them */
#settings-sections #exact-po-work { display: grid; grid-template-columns: minmax(0, 1fr) 420px; gap: 32px; align-items: start; }
#settings-sections #exact-po-main > .form { display: grid; grid-template-columns: 308px max-content; justify-content: start; gap: 6px 12px; padding: 0; background: none; border: 0; box-shadow: none; overflow: visible; }
#settings-sections #exact-po-main .form > .block { grid-column: 1; width: auto; min-width: 0; padding: 0; background: none; border: 0; overflow: visible; }
#settings-sections #exact-po-main .form > .block:nth-child(4) { grid-column: 2; grid-row: 3; }
#settings-sections #exact-po-main label.container { display: grid; grid-template-columns: 160px minmax(0, 140px); align-items: center; gap: 8px; }
#settings-sections #exact-po-main .form > .block:nth-child(4) label.container { grid-template-columns: max-content 52px; gap: 8px; }
#settings-sections #exact-po-step-2 [data-testid="block-info"], #settings-sections #export-more [data-testid="block-info"], #settings-sections #articles-more [data-testid="block-info"], #settings-sections #export-row [data-testid="block-info"], #settings-sections #articles-row [data-testid="block-info"] { position: static; width: auto; height: auto; margin: 0; font-size: 14px; line-height: 20px; font-weight: 400; color: var(--ia-ink); }
#settings-sections #exact-po-step-2 textarea, #settings-sections #export-row input, #settings-sections #articles-row input { box-sizing: border-box; min-height: 32px; max-height: 32px; padding: 5px 10px; font-size: 14px; line-height: 20px; white-space: nowrap; overflow: clip; resize: none; }
.exact-lines { box-sizing: border-box; max-height: 228px; margin: 0; padding: 6px 0; overflow: auto; list-style: none; font-size: 12px; line-height: 22px; color: var(--ia-ink); background: var(--ia-soft); border: 1px solid var(--ia-hair); border-radius: var(--ia-radius-m); scrollbar-width: thin; }
.exact-lines li { display: grid; grid-template-columns: 34px minmax(0, 1fr); gap: 10px; margin: 0; padding: 0 12px 0 0; }
.exact-lines li > span:first-child { text-align: right; font-variant-numeric: tabular-nums; color: var(--ia-muted); }
.exact-lines li > span + span { overflow: clip; text-overflow: ellipsis; white-space: nowrap; }
.exact-lines li[aria-current="true"] { font-weight: 600; background: var(--ia-accent-tint); }
.exact-lines:focus-visible, .exact-scroll:focus-visible, .exact-wide:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.exact-lines + .ia-text { margin-top: 6px; font-size: 13px; line-height: 18px; }
#settings-sections #exact-po-table { margin-top: 18px; }
#settings-sections #exact-po-title, #settings-sections #exact-po-more, #settings-sections #export-more, #settings-sections #articles-more { flex-wrap: wrap; align-items: center; justify-content: flex-start; gap: 8px 20px; }
#settings-sections #exact-po-title { gap: 8px; }
#settings-sections #exact-block #exact-po-title > .form, #settings-sections #exact-block #exact-po-more > .form, #settings-sections #exact-block #export-more > .form, #settings-sections #exact-block #articles-more > .form { display: flex; flex: 0 1 auto; flex-flow: row wrap; align-items: center; gap: 8px 20px; width: auto; min-width: 0; max-width: max-content; padding: 0; background: none; border: 0; box-shadow: none; overflow: visible; }
#settings-sections #exact-po-title .form > .block, #settings-sections #exact-po-more .form > .block, #settings-sections #export-more .form > .block, #settings-sections #articles-more .form > .block { flex: 0 0 auto; width: auto; min-width: 0; margin: 0; padding: 0; background: none; border: 0; box-shadow: none; overflow: visible; }
#settings-sections #exact-po-title label.container, #settings-sections #exact-po-more label.container, #settings-sections #export-row label.container, #settings-sections #articles-row label.container { display: flex; align-items: center; gap: 8px; }
#settings-sections #exact-po-title .input-container { width: 120px; }
#settings-sections #exact-po-more .input-container { width: 170px; }
#settings-sections #exact-po-title > button.secondary { min-height: 32px; padding: 5px 12px; align-self: center; }
#settings-sections #exact-po-title > #exact-title-note { flex: 1 1 200px; width: auto; min-width: 0; padding: 0; }
#settings-sections #exact-title-note .prose p, #settings-sections #exact-sample-note .prose p, #settings-sections #export-sample-note .prose p, #settings-sections #articles-sample-note .prose p { font-size: 14px; line-height: 20px; }
#settings-sections #exact-sample-note:has(p), #settings-sections #export-sample-note:has(p), #settings-sections #articles-sample-note:has(p) { margin-top: 10px; }
#settings-sections #exact-block .ia-seg { display: flex; align-items: center; gap: 8px; }
#settings-sections #exact-po-slots > .form, #settings-sections #export-fields > .form, #settings-sections #articles-fields > .form { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); align-items: end; gap: 8px 6px; width: 100%; padding: 0; background: none; border: 0; box-shadow: none; overflow: visible; }
#settings-sections #export-fields > .form, #settings-sections #articles-fields > .form { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
#settings-sections #exact-po-slots .form > .block, #settings-sections #export-fields .form > .block, #settings-sections #articles-fields .form > .block { width: 100%; min-width: 0; padding: 0; background: none; border: 0; box-shadow: none; overflow: visible; }
#settings-sections #exact-po-slots, #settings-sections #exact-po-more, #settings-sections #export-more, #settings-sections #articles-more { margin-top: 12px; }
#settings-sections #exact-block #exact-po-slots [data-testid="block-info"], #settings-sections #export-fields [data-testid="block-info"], #settings-sections #articles-fields [data-testid="block-info"] { display: block; margin: 0 0 4px; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-ink); overflow-wrap: break-word; }
#settings-sections #exact-po-slots .wrap-inner, #settings-sections #export-fields .wrap-inner, #settings-sections #articles-fields .wrap-inner { position: relative; box-sizing: border-box; height: 32px; min-height: 0; padding: 0; gap: 0; }
#settings-sections #exact-po-slots .icon-wrap, #settings-sections #export-fields .icon-wrap, #settings-sections #articles-fields .icon-wrap { position: absolute; top: 50%; right: 3px; margin: 0; transform: translateY(-50%); pointer-events: none; }
#settings-sections #exact-po-slots input, #settings-sections #export-fields input, #settings-sections #articles-fields input { box-sizing: border-box; flex: none; width: 100%; height: 30px; min-height: 0; margin: 0; padding: 0 20px 0 8px; font-size: 13px; line-height: 18px; text-overflow: ellipsis; }
/* under the third of the four columns, the field of the supplier */
#settings-sections #articles-fields { flex-wrap: wrap; gap: 4px; }
#settings-sections #articles-fields > #articles-no-supplier { flex: 1 0 100%; box-sizing: border-box; padding: 0 0 0 calc(50% + 5px); }
#articles-no-supplier .ia-text { max-width: none; margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#settings-sections #exact-block .wrap-inner input:focus-visible { outline: none; }
#settings-sections #exact-po-slots .options { min-width: 232px; }
#settings-sections #exact-po-slots .form > .block:nth-child(8n) .options { transform: translateX(-50%); }
#settings-sections #exact-block .block:not(:focus-within) .options { display: none; }
#settings-sections #exact-block .options .item { box-sizing: border-box; min-width: 100%; padding: 5px 10px; font-size: 14px; line-height: 20px; }

/* the first rows of an export, as a spreadsheet shows them */
#settings-sections #exact-export-sample, #settings-sections #exact-articles-sample { margin-top: 18px; }
#settings-sections #exact-view-export:has(#exact-export-step-1) #export-rows:has(.is-empty), #settings-sections #exact-view-articles:has(#exact-articles-step-1) #articles-rows-drawn:has(.is-empty) { display: none; }
.exact-scroll { overflow: auto; border: 1px solid var(--ia-hair); border-radius: var(--ia-radius-m); scrollbar-width: thin; }
@media (min-width: 1100px) and (min-height: 600px) {
  .exact-scroll { max-height: clamp(96px, 100vh - 496px, 420px); }
  #exact-view-export:has(#exact-export-step-2) .exact-scroll { max-height: clamp(96px, 100vh - 606px, 420px); }
  #exact-view-articles:has(#exact-articles-step-2) .exact-scroll { max-height: clamp(96px, 100vh - 464px, 420px); }
}
#settings-sections .column:has([id$="-step-2"]) .exact-scroll tr:has(~ tr[aria-current="true"]) { display: none; }
.exact-scroll .ia-table { font-size: 13px; line-height: 18px; }
.exact-scroll .ia-table td { padding: 5px 10px; white-space: nowrap; }
.exact-scroll .ia-table td:first-child { text-align: right; font-variant-numeric: tabular-nums; color: var(--ia-muted); }
#settings-sections #export-row, #settings-sections #articles-row { width: auto; margin: 14px 0 0; }
#settings-sections #export-row input, #settings-sections #articles-row input { width: 72px; }
#settings-sections #exact-export-step-1:not(:has(.file-preview)) > .form, #settings-sections #exact-articles-step-1:not(:has(.file-preview)) > .form { display: none; }

/* step 3: what the assistant read */
#settings-sections #exact-block [id$="-reading"] .ia-notice.is-large { margin-bottom: 20px; }
.exact-why { display: block; }
.exact-line { margin: 0 0 14px; }
.exact-remarks { margin: 0 0 18px; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.exact-remarks b { font-weight: 600; }
.exact-remarks ul { margin: 2px 0 0; padding: 0 0 0 18px; list-style: disc; }
.exact-values { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px 20px; margin: 0; }
.exact-values > div { display: flex; flex-direction: column-reverse; min-width: 0; }
.exact-values dt { font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.exact-values dd { margin: 0; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); overflow-wrap: break-word; }
.exact-wide { margin: 20px 0 0; overflow-x: auto; }
.exact-wide .ia-table { font-size: 13px; line-height: 18px; }
.exact-wide .ia-table th, .exact-wide .ia-table td { padding: 7px 8px; }
.exact-wide .ia-table th:first-child, .exact-wide .ia-table td:first-child { padding-left: 0; }
.exact-wide .ia-table th:last-child, .exact-wide .ia-table td:last-child { padding-right: 0; }
.exact-wide td, .exact-wide td > span { white-space: nowrap; }
.exact-wide td.exact-long { white-space: normal; }

/* the number recognition: the two numbers on one line */
#settings-sections #exact-block #exact-view-numbers > .form { display: grid; grid-template-columns: 242px max-content; justify-content: start; gap: 12px 10px; padding: 0; background: none; border: 0; box-shadow: none; overflow: visible; }
#settings-sections #exact-view-numbers .form > .block { grid-column: 1; width: auto; min-width: 0; margin: 0; padding: 0; background: none; border: 0; overflow: visible; }
#settings-sections #exact-view-numbers .form > .block:first-child { grid-column: 1 / -1; }
#settings-sections #exact-view-numbers .form > .block:nth-child(3) { grid-column: 2; }
#settings-sections #exact-view-numbers label.container { display: grid; grid-template-columns: 180px minmax(0, 560px); align-items: center; gap: 4px 10px; }
#settings-sections #exact-view-numbers .form > .block:nth-child(3) label.container { grid-template-columns: max-content 52px; }
#settings-sections #exact-view-numbers [data-testid="block-info"] { margin: 0; font-size: 14px; line-height: 20px; font-weight: 400; color: var(--ia-ink); }
#settings-sections #exact-view-numbers .input-container { grid-column: 2; grid-row: 1; max-width: 360px; }
#settings-sections #exact-view-numbers .info-text { grid-column: 2; margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#settings-sections #exact-view-numbers textarea { box-sizing: border-box; min-height: 36px; padding: 7px 11px; font-size: 14px; line-height: 20px; }

/* trying out: an order, what differs, and the document made of it */
#settings-sections #exact-view-tryout .form > .block { min-width: 0; margin: 0; padding: 0; background: none; border: 0; box-shadow: none; overflow: visible; }
#settings-sections #tryout-controls .form > .block:first-child { width: 100%; max-width: 420px; }
#settings-sections #exact-view-tryout fieldset > .wrap:not(.hide) { flex-direction: column; align-items: flex-start; gap: 2px; }
#settings-sections #exact-view-tryout fieldset > .wrap > label { min-height: 28px; padding: 4px 0; font-size: 14px; line-height: 20px; font-weight: 400; color: var(--ia-ink); background: none; border: 0; box-shadow: none; }
/* the page library paints a chosen answer white under the pointer */
#settings-sections #exact-view-tryout input:checked:hover { background-color: var(--ia-check, var(--ia-ink)); }
#settings-sections #tryout-controls > .form { gap: 16px; }
#settings-sections #tryout-controls > .row { flex-wrap: wrap; gap: 10px; margin-top: 16px; }
#settings-sections #tryout-note:has(p) { margin-top: 10px; }
#settings-sections #tryout-note .prose p, #settings-sections #tryout-why .prose p { font-size: 14px; line-height: 20px; }
#settings-sections #tryout-cart { margin-top: 22px; }
#settings-sections #tryout-cart > button { margin-top: 12px; }
#settings-sections #tryout-download { width: 100%; max-width: 620px; margin: 0 0 18px; padding: 0; background: none; border: 0; box-shadow: none; }
#settings-sections #tryout-download .file-preview-holder { padding-right: 14px; }

/* the foot: the buttons of the step, why a "Testen" was refused, and that the sample is being read */
#settings-sections #exact-block [id^="exact-view-"] > :not(.ia-foot) :is(input, textarea, button, summary, [tabindex]) { scroll-margin-bottom: 80px; }
#settings-sections #exact-block [data-testid="block-info"] { z-index: auto; }
#settings-sections #exact-block .ia-foot > .block { flex: 0 0 auto; width: auto; min-width: 0; padding: 0; }
#settings-sections #exact-block .ia-foot > .block:has(.exact-answer), #settings-sections #exact-block .ia-foot > #exact-number-note { flex: 1 1 0; }
#settings-sections #exact-number-note .prose p { font-size: 14px; line-height: 20px; }
.exact-nav { display: flex; align-items: center; gap: 10px; }
.exact-busy { display: none; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
#settings-sections #exact-block [id^="exact-view-"]:has(.exact-busy) :is(.form, .exact-drop-place, .ia-foot) [data-testid="status-tracker"] { display: none; }
/* the note of each set-up, which a screen reader reads out: what it says is drawn beside the buttons and in the last step */
#settings-sections #exact-block #exact-note, #settings-sections #exact-block #export-note, #settings-sections #exact-block #articles-note { position: absolute; width: 1px; height: 1px; }
#settings-sections #exact-block #exact-note .prose *, #settings-sections #exact-block #export-note .prose *, #settings-sections #exact-block #articles-note .prose * { font-size: 0; line-height: 0; color: transparent; }
.exact-answer p, .exact-first > span:not([hidden]) { display: flex; align-items: flex-start; gap: 8px; margin: 0; font-size: 14px; line-height: 20px; color: var(--ia-problem); }
.exact-answer .ia-icon, .exact-first .ia-icon { flex: none; margin-top: 2px; }
#settings-sections #exact-view-po:has(#exact-po-step-3) .exact-answer, #settings-sections #exact-view-export:has(#exact-export-step-3) .exact-answer, #settings-sections #exact-view-articles:has(#exact-articles-step-3) .exact-answer { display: none; }
#exact-po-savebar:has(#exact-note > [data-testid="status-tracker"]:not(.hide)) .exact-busy, #export-savebar:has(#export-note > [data-testid="status-tracker"]:not(.hide)) .exact-busy, #articles-savebar:has(#articles-note > [data-testid="status-tracker"]:not(.hide)) .exact-busy { display: inline; }
""" + _refused() + """ { border-color: var(--ia-problem); box-shadow: inset 0 0 0 1px var(--ia-problem); }
@media (max-width: 1319.98px) {
  #settings-sections #exact-po-work { grid-template-columns: minmax(0, 1fr) 380px; gap: 24px; }
  #settings-sections #exact-po-slots input { font-size: 12px; }
  .exact-wide .ia-table th, .exact-wide .ia-table td { padding-left: 6px; padding-right: 6px; }
  #settings-sections #exact-block .ia-foot { bottom: -22px; margin-bottom: -22px; }
}
@media (max-height: 759.98px) {
  #settings-sections #exact-po-table { margin-top: 12px; }
  #settings-sections #export-fields > .form { row-gap: 6px; }
  #settings-sections #export-more { margin-top: 8px; }
  #settings-sections #exact-export-sample { margin-top: 12px; }
}
@media (max-width: 1099.98px) {
  #settings-sections #exact-block .ia-foot { bottom: 0; margin-bottom: -18px; }
}
@media (max-height: 599.98px) {
  #settings-sections #exact-block .ia-foot { position: static; margin-bottom: 0; padding-bottom: 0; }
}
@media (max-width: 999.98px) {
  #settings-sections #exact-po-work { grid-template-columns: minmax(0, 1fr); gap: 18px; }
  #settings-sections #exact-po-slots > .form { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  #settings-sections #exact-po-slots .form > .block:nth-child(4n) .options { transform: translateX(-50%); }
}
@media (max-width: 760px) {
  .ia-steps > .ia-stair-step + .ia-stair-step::before { display: none; }
  #settings-sections #exact-block #exact-view-numbers > .form { grid-template-columns: 242px minmax(0, 1fr); }
  #settings-sections #exact-block .ia-foot { flex-wrap: wrap; }
  #settings-sections #exact-block .ia-foot > .block:has(.exact-answer p) { flex: 1 1 100%; }
  #settings-sections #exact-block .ia-foot > #exact-number-note:has(p) { flex: 1 1 100%; }
  #settings-sections #export-fields > .form { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  #settings-sections #articles-fields > .form { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  #settings-sections #articles-fields > #articles-no-supplier { padding-left: 0; }
}

/* Stand van de assistent */
#settings-sections #assistant-page { position: relative; flex-wrap: nowrap; gap: 0; max-width: 960px; }
#settings-sections #assistant-refresh-row { position: absolute; top: 38px; right: 0; width: auto; min-width: 0; margin: 0; }
#settings-sections #assistant-note .prose p { gap: 6px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#settings-sections #assistant-note .prose p::before { width: 16px; height: 16px; margin-top: 1px; }
.exact-fold > summary { display: inline-flex; align-items: center; gap: 4px; padding: 5px 0; list-style: none; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ring); border-radius: var(--ia-radius-s); cursor: pointer; }
.exact-fold > summary::-webkit-details-marker { display: none; }
.exact-fold > summary:hover { text-decoration: underline; }
.exact-fold > summary:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.exact-fold > summary .ia-icon { flex: none; }
.exact-fold[open] > summary .ia-icon { transform: rotate(90deg); }
#settings-sections #assistant-log-fold { margin-top: 18px; }
#settings-sections #assistant-log-fold:not(:has(details[open])) + #assistant-log-box { display: none; }
#settings-sections #assistant-log-box { margin-top: 6px; gap: 6px; }
/* the box of the log is as high as the window leaves under the head of the page, and scrolls inside itself; its script brings it into sight */
#settings-sections #assistant-log textarea { max-height: clamp(140px, calc(100vh - 330px), 480px); }
#settings-sections #assistant-log { padding: 0; background: none; border: 0; box-shadow: none; }
#settings-sections #assistant-log [data-testid="block-info"] { margin: 0 0 6px; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-ink); }
#settings-sections #assistant-log textarea { padding: 10px 14px; font-family: "Cascadia Mono", Consolas, "Liberation Mono", "DejaVu Sans Mono", monospace; font-size: 13px; line-height: 20px; color: var(--ia-ink); background: var(--ia-soft); border: 1px solid var(--ia-hair); border-radius: var(--ia-radius-m); box-shadow: none; }
#settings-sections #assistant-log-help .prose p { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
/* the row "Klaar voor gebruik" goes on under those of the assistant; the page that it opens stands in the place of everything else */
#assistant-page > #ready-rows .ia-ready-row > .ia-facts { border-top: 0; }
#assistant-page:not([data-view="ready"]) .ia-ready-page, #assistant-page[data-view="ready"] .ia-ready-row, #assistant-page[data-view="ready"] > :not(#ready-rows) { display: none; }
#assistant-page:has(.ia-ready-row .tone-attention) .ia-nothing { display: none; }
#assistant-page .ia-ready-page > .ia-back { margin-bottom: 6px; }
#assistant-page .ia-ready-page .ia-fact { grid-template-columns: 24px minmax(0, 1fr) 160px 176px; min-height: 52px; padding: 6px 0; }
#assistant-page .ia-ready-page .ia-ready-done { margin-top: 14px; }
#assistant-page .ia-ready-page .ia-ready-done > .ia-state { font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#assistant-page .ia-ready-page .ia-ready-done > .ia-state > .ia-icon { margin-top: 1px; color: var(--ia-done); }
/* the rows are a little lower while the assistant has more to tell than on a good day, so that all of them stay in sight */
#assistant-page:has(> #assistant-status .ia-fact:nth-child(4)) > #assistant-status .ia-fact, #assistant-page:has(> #assistant-status .ia-fact:nth-child(4)) .ia-ready-row .ia-fact { min-height: 52px; padding: 5px 0; }
#assistant-page:has(> #assistant-status .ia-fact:nth-child(4)) .ia-notice.is-large { margin-bottom: 16px; padding: 12px 18px; }
/* Hulp: the name of a row and what it is for, or its answer once there is one, and at the right the field or the button. The parts that the
   page library puts around a row take no place, so that all of it stands in one grid. */
#settings-sections #assistant-help { gap: 0; }
#assistant-help-head .ia-sub { margin: 26px 0 6px; }
#settings-sections #assistant-help .ia-help-row { display: grid; grid-template-columns: 24px minmax(0, 1fr) auto; gap: 0 12px; align-items: center; box-sizing: border-box; min-height: 52px; padding: 6px 0; border-bottom: 1px solid var(--ia-hair); }
#assistant-help-head + .ia-help-row { border-top: 1px solid var(--ia-hair); }
#assistant-help .ia-help-row :has(.ia-fact-what) { display: contents; }
#assistant-help .ia-help-row .ia-fact-how, #assistant-help .ia-help-row .ia-fact-do:empty { display: none; }
#assistant-help .ia-help-row .ia-fact-do, #assistant-help .ia-help-row > .block.ia-inline, #assistant-help .ia-help-row > .form > .block { grid-area: 1 / 3 / span 2 / auto; margin-left: 12px; }
#assistant-help #help-contact { width: 328px; }
#settings-sections #assistant-help .ia-help-row > .block.answer { grid-area: 2 / 2; min-width: 0; max-height: none; margin: 0; padding: 0; }
#assistant-help .ia-help-row > .block.answer:not(:has(p)) { display: none; }
#settings-sections #assistant-help .ia-help-row > .block.answer .prose p { font-size: 13px; line-height: 18px; overflow-wrap: break-word; }
#assistant-help .ia-help-row:has(> .answer p) .ia-fact-what > span { display: none; }
@media (max-width: 760px) {
  #settings-sections #assistant-refresh-row { position: static; margin: 0 0 10px; }
  #assistant-page .ia-ready-page .ia-fact { grid-template-columns: 24px minmax(0, 1fr) fit-content(45%); }
  #settings-sections #assistant-help .ia-help-row { grid-template-columns: 24px minmax(0, 1fr); row-gap: 6px; }
  #assistant-help .ia-help-row .ia-fact-do, #assistant-help .ia-help-row > .block.ia-inline, #assistant-help .ia-help-row > .form > .block { grid-area: 3 / 2; justify-self: start; margin-left: 0; }
  #assistant-help #help-contact { width: 100%; max-width: 328px; }
}

/* both sections in a contrast theme of Windows, which takes every ground away, and on paper, where nothing scrolls */
@media (forced-colors: active) {
  #settings-sections #exact-overview-switch .ia-switch input:checked { background: Highlight; }
  #settings-sections #exact-view-tryout input[type="radio"] { appearance: auto; }
  #settings-sections #exact-block .ia-exact-back::before { forced-color-adjust: none; background: CanvasText; }
  #settings-sections #exact-block .ia-fact > .ia-icon, #settings-sections #exact-block .ia-notice > .ia-icon, #settings-sections #assistant-status .ia-fact > .ia-icon, #settings-sections #assistant-status .ia-notice > .ia-icon { color: CanvasText; }
}
@media print {
  .exact-lines { max-height: none; overflow: visible; }
  .exact-lines li > span + span { white-space: normal; }
  #settings-sections #exact-block .ia-foot { position: static; }
}
"""

JS = """
  // Koppeling met Exact and Stand van de assistent: a button of the drawn HTML presses the button of the page library that does the work
  const exactPresses = {
    'assistant-refresh': '#assistant-refresh', 'selftest-start': '#selftest-button', 'support-make': '#support-button',
    'exact-refresh': '#exact-state-head button',
    'exact-test-po': '#exact-po-savebar button.secondary', 'exact-save-po': '#exact-po-savebar button.primary',
    'exact-test-export': '#export-test', 'exact-save-export': '#export-save',
    'exact-test-articles': '#articles-test', 'exact-save-articles': '#articles-save',
  };
  // the switch of the test mode asks before it goes off, and is turned once the question is answered; turning it on asks nothing
  const exactSwitch = () => document.querySelector('#exact-overview-switch input[type="checkbox"]');
  const exactQuestion = () => document.querySelector('.exact-mode-ask');
  let exactSure = false;
  const exactAsked = (open) => {
    const question = exactQuestion();
    if (!question) return;
    question.hidden = !open;
    const next = open ? question.querySelector('button') : exactSwitch();
    if (next) setTimeout(() => next.focus(), 0);   // a click that is held back turns the box back after its event
  };
  const exactTurned = () => {
    const box = exactSwitch();
    exactSure = true;
    if (box && box.checked) box.click();
    exactSure = false;
    exactAsked(false);
  };
  document.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    const box = target && target.closest('#exact-overview-switch label') ? exactSwitch() : null;
    if (!box || exactSure) return;
    // a click on the box has turned it by now; a click on its label comes to the box after this
    const off = target === box ? !box.checked : box.checked;
    if (!off) return;
    event.preventDefault();
    event.stopPropagation();
    exactAsked(true);
  }, true);
  document.addEventListener('keydown', (event) => {
    const question = exactQuestion();
    if (event.key === 'Escape' && question && !question.hidden && question.contains(event.target)) exactAsked(false);
    if (event.key !== 'Enter' || event.target !== exactSwitch()) return;
    event.preventDefault();                       // Enter turns the box of the page library without telling the server: it goes as a click
    event.stopPropagation();
    event.target.click();
  }, true);
  document.addEventListener('click', (event) => {
    const press = event.target instanceof Element ? event.target.closest('[data-act]') : null;
    if (!press || event.detail > 1) return;       // the second click of a double click falls on a button of the step that the first one opened
    if (exactPresses[press.dataset.act]) carrierPressed(exactPresses[press.dataset.act]);
    if (press.dataset.act === 'exact-mode-off') exactTurned();
    if (press.dataset.act === 'exact-mode-keep') exactAsked(false);
  });
  // "Klaar voor gebruik" is a page of its own inside "Stand van de assistent", with a way back. It stays open while one of its links leads to
  // another section, so that whoever sets the assistant up finds the list again; a press on the section itself while it is open, on the
  // state at the foot of the bar or on the way to the help file opens the first page.
  const exactStateView = (view, focus) => {
    const page = document.querySelector('#assistant-page');
    if (!page || (page.dataset.view || 'state') === view) return;
    page.dataset.view = view;
    const next = focus && page.querySelector(focus);
    for (let pane = page.closest('.tabitem'); pane; pane = pane.parentElement.closest('.tabitem')) pane.scrollTop = 0;      // whichever scrolls
    if (next) next.focus({ preventScroll: true });
  };
  document.addEventListener('click', (event) => {
    const press = event.target instanceof Element ? event.target.closest('[data-act^="ready-"], [data-ia-go], #settings-sections > .tab-wrapper [data-tab-id="assistent"]') : null;
    if (!press) return;
    if (press.dataset.act === 'ready-open') exactStateView('ready', '.ia-ready-page > .ia-back');
    else if (press.dataset.act === 'ready-close') exactStateView('state', '[data-act="ready-open"]');
    else if (press.dataset.act === 'ready-help') exactStateView('state', '#help-contact input, #help-contact textarea');
    else if (press.dataset.iaGo ? ['assistent', 'hulpbestand'].includes(press.dataset.iaGo) : press.getAttribute('aria-selected') === 'true') exactStateView('state');
  }, true);
  // the log opens under the rows, where the window ends: its box comes into sight
  document.addEventListener('toggle', (event) => {
    const fold = event.target instanceof Element && event.target.closest('#assistant-log-fold');
    const box = fold && event.target.open && document.querySelector('#assistant-log-box');
    if (box) requestAnimationFrame(() => box.scrollIntoView({ block: 'nearest' }));
  }, true);
  // "Volgende: kolommen aanwijzen", or a later step itself, without a sample: a part that is not set yet stays on its first step and asks
  // for one beside the button; a sample chosen or dropped takes the sentence away
  document.addEventListener('click', (event) => {
    const press = event.target instanceof Element ? event.target.closest('#exact-block [data-act^="exact-step-"]:not([data-act$="-1"])') : null;
    const view = press && press.closest('[id^="exact-view-"]'), first = view && view.querySelector('.exact-first');
    if (!first || view.querySelector('.file-preview') || view.querySelector('[id$="-already"] .ia-state')) return;
    event.preventDefault();
    event.stopPropagation();
    first.firstElementChild.hidden = false;
  }, true);
  ['change', 'drop'].forEach((name) => document.addEventListener(name, (event) => {
    const view = event.target instanceof Element ? event.target.closest('#exact-block [id^="exact-view-"]') : null;
    const first = view && event.target.closest('.exact-drop-place') && view.querySelector('.exact-first');
    if (first) first.firstElementChild.hidden = true;
  }, true));
  // the drop zone of a sample is named by the words that stand over it, in the language of the page; the page library makes it anew
  // after a file is taken away
  const exactZones = () => document.querySelectorAll('#exact-block .exact-drop-place').forEach((place) => {
    const zone = place.querySelector('.upload-container'), words = place.querySelector('.exact-drop .ia-both');
    if (zone && words && zone.getAttribute('aria-labelledby') !== words.id) zone.setAttribute('aria-labelledby', words.id);
  });
  new MutationObserver(exactZones).observe(document.body, { childList: true, subtree: true });
  exactZones();
  // the page library leaves the list of a dropdown open when the Tab key goes on (a style rule closes it), and a browser stops at a list
  // that scrolls: the list is taken out of the order of that key, so that one press reaches the next field
  document.addEventListener('keydown', (event) => {
    const field = event.key === 'Tab' && event.target instanceof Element ? event.target.closest('#exact-block .block') : null;
    const list = field && field.querySelector('.option-list');
    if (list) list.tabIndex = -1;
  }, true);
  // one "?" of the section is open at a time
  document.addEventListener('toggle', (event) => {
    const opened = event.target;
    if (!(opened instanceof Element) || !opened.open || !opened.matches('#exact-block details.ia-question')) return;
    document.querySelectorAll('#exact-block details.ia-question[open]').forEach((other) => { if (other !== opened) other.open = false; });
  }, true);
"""
