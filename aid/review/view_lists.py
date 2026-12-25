"""The layout of "Prijslijst" and "Bestanden" (round 3 of the redesign, design of 22 December
2026, sections 9 and 10), on the parts of aid/review/layout.py. CSS holds its style rules, on the style variables --ia-* only,
and JS its script, which runs inside the one function of PAGE_JS; aid/review/look.py joins both into the page.

What the two tabs draw themselves is in aid/review/lists_view.py. The script of "Prijslijst" opens and closes the three steps: the page
tells it what was asked of the server and which answer came in (the event "pricelist-heard", _told of aid/review/page.py), and it
writes how each step stands (data-state, which the parts of the layout draw) and what the rules here must know on #pricelist-view-row:
data-phase (none, export, list, ask, compare or done; ask: the list asks which price applies and nothing was compared yet), data-again
(the step that is opened again), data-table (the comparison has the room), data-file (a price list is chosen), data-pdf (that list has no
columns to point out), data-stored (the supplier has stored purchase prices), data-wait (another supplier was pressed, whose facts are on
their way), data-old (what the tab said of a list or a comparison is an old answer that is being taken away), data-where (the row of the
titles or the sheet is asked), data-more (the fields that a list seldom needs are open), data-refused (a list that no field can help) and
data-said (a sentence beside an open question that the question does not say itself)."""

CSS = """
/* the drop zones of both tabs: dashed, with the page's own words (--ia-files-drop and --ia-files-types, which the style element
   files-words in the page's head sets) in the place of those of the page library, which follow the browser's language; a file that is
   chosen is one line with its size and the press that takes it out */
.page-tabs { --ia-files-drop: ""; --ia-files-types: ""; }
#files-upload, #pricelist-export, #pricelist-list { box-sizing: border-box; width: 100%; margin: 0; padding: 0; background: var(--ia-soft); border: 1.5px dashed var(--ia-control); border-radius: var(--ia-radius-l); box-shadow: none; }
#files-upload:has(.file-preview), #pricelist-export:has(.file-preview), #pricelist-list:has(.file-preview) { background: var(--ia-surface); border: 1px solid var(--ia-control); border-radius: var(--ia-radius-m); }
#files-upload > [data-testid="block-label"], #pricelist-export > [data-testid="block-label"], #pricelist-list > [data-testid="block-label"] { display: none; }
#files-upload [data-testid="upload-text"], #pricelist-export [data-testid="upload-text"], #pricelist-list [data-testid="upload-text"] { display: flex; flex-direction: column; align-items: center; gap: 6px; margin: auto; padding: 0 12px; font-size: 0; line-height: 0; text-align: center; color: transparent; }
#files-upload [data-testid="upload-text"]::before, #pricelist-export [data-testid="upload-text"]::before, #pricelist-list [data-testid="upload-text"]::before { content: var(--ia-files-drop); order: 1; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
#files-upload [data-testid="upload-text"]::after, #pricelist-export [data-testid="upload-text"]::after, #pricelist-list [data-testid="upload-text"]::after { content: var(--ia-files-types); order: 2; font-size: 13px; line-height: 20px; color: var(--ia-muted); }
#files-upload .or, #pricelist-export .or, #pricelist-list .or, #pricelist-export [data-testid="upload-icon"], #pricelist-list [data-testid="upload-icon"] { display: none; }
#files-upload .upload-container:hover, #pricelist-export .upload-container:hover, #pricelist-list .upload-container:hover { background: var(--ia-accent-tint); }
#files-upload .upload-container:focus-visible, #pricelist-export .upload-container:focus-visible, #pricelist-list .upload-container:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: -2px; border-radius: var(--ia-radius-l); }
#files-upload .file-preview, #pricelist-export .file-preview, #pricelist-list .file-preview { width: 100%; margin: 0; padding: 0; }
#files-upload .file, #pricelist-export .file, #pricelist-list .file { margin: 0; padding: 7px 44px 7px 12px; font-size: 14px; line-height: 20px; background: none; }
#files-upload .file td, #pricelist-export .file td, #pricelist-list .file td { margin: 0; padding: 0; font-size: 14px; line-height: 20px; }
#files-upload .file .download, #pricelist-export .file .download, #pricelist-list .file .download { width: auto; min-width: 0; padding-left: 8px; }      /* the name of the file has the rest */
#files-upload .icon-button-wrapper, #pricelist-export .icon-button-wrapper, #pricelist-list .icon-button-wrapper { top: 1px; right: 4px; background: none; border: 0; box-shadow: none; }
#files-upload .icon-button, #pricelist-export .icon-button, #pricelist-list .icon-button { min-width: 24px; min-height: 24px; }

/* the words that the page library draws in the work of both tabs, in the size of those of the parts of the layout. Such a text scrolls
   inside its block, which cuts what stands at its edge and, where a look has round corners, the foot of the first letter: the block has
   no corner here, and 2 px beside the text that take no place. An answer that is empty takes no room */
#pricelist-work .prose, #pricelist-work .prose p, #files-work .prose, #files-work .prose p { max-width: 740px; font-size: 14px; line-height: 20px; }
#pricelist-work .block:not(#pricelist-record, #pricelist-remember-note):has(> div > .prose), #files-work .block:has(> div > .prose) { left: -2px; padding-left: 2px; border-radius: 0; }
#pricelist-work .prose p, #files-work .prose p { margin: 0; overflow-wrap: break-word; }
#pricelist-work .prose p + p { margin-top: 4px; }
#pricelist-remove-note:not(:has(p)), #pricelist-export-note:not(:has(p)), #pricelist-said:not(:has(#pricelist-note p)), #pricelist-remember-note:not(:has(p)), #files-note:not(:has(p)) { display: none; }

/* "Prijslijst", the list of suppliers: the field that finds and adds stays on top, the two groups scroll under it */
#pricelist-side-head, #pricelist-search { flex: none; }
#pricelist-search { box-sizing: border-box; margin: -4px 0 0; padding: 4px 16px 8px; background: none; border: 0; box-shadow: none; }
#pricelist-search input { box-sizing: border-box; height: 36px; padding: 7px 11px 7px 33px; font-size: 14px; line-height: 20px; }
#pricelist-search::before { content: ""; position: absolute; z-index: 2; top: 14px; left: 26px; width: 16px; height: 16px; background: var(--ia-muted); mask: var(--ia-sign-search) 50% 50% / contain no-repeat; pointer-events: none; }
#pricelist-suppliers { display: flex; flex-direction: column; flex: 0 1 auto; min-height: 0; }
#pricelist-suppliers > .html-container { flex: 0 1 auto; min-height: 0; padding-bottom: 8px; overflow: auto; scrollbar-width: thin; }
#pricelist-suppliers .ia-item { padding-block: 3px; }
#pricelist-suppliers .ia-item-a > span:first-child { min-width: 0; font-weight: 600; overflow-wrap: break-word; }
#pricelist-suppliers .ia-item-a > span:last-child { flex: none; color: var(--ia-muted); }
#pricelist-suppliers .lists-late { color: var(--ia-attention); }
#pricelist-suppliers .lists-ready { color: var(--ia-done); }
#pricelist-suppliers .lists-add .ia-item-a > span:first-child { display: flex; gap: 8px; color: var(--ia-ring); }
#pricelist-suppliers .lists-add .ia-icon { flex: none; width: 16px; height: 20px; }
#pricelist-suppliers .lists-none { padding: 8px 20px; font-size: 13px; line-height: 18px; }

/* the work: the notice that the columns of the export are not set takes the place of the steps, and the list goes with them; the one
   that the stored prices cannot be read stands under the supplier's name. The page library puts its own notice and "Instellen" in the
   page while they are true, and takes them out again */
#pricelist-work { flex-wrap: nowrap; gap: 0; }
#pricelist-view-row:has(#pricelist-setup) { grid-template-columns: minmax(0, 1fr); }
#pricelist-view-row:has(#pricelist-setup) #pricelist-side, #pricelist-empty:not(:has(#pricelist-setup)), #pricelist-view-row:not(:has(#pricelist-notice)) #pricelist-unreadable { display: none; }
#pricelist-empty { flex: none; flex-direction: column; gap: 16px; max-width: var(--ia-day-w); }
#pricelist-unreadable { margin: 0 0 20px; }
#pricelist-unset-title h2 { margin: 0; font-size: 22px; line-height: 28px; font-weight: 600; color: var(--ia-ink); }
#pricelist-body { display: block; max-width: var(--ia-day-w); }
#pricelist-head { flex-wrap: nowrap; }
#pricelist-head > .ia-head-text { gap: 4px; }
#pricelist-state p { color: var(--ia-muted); }
#pricelist-view-row:not([data-stored]) #pricelist-remove { display: none; }
#pricelist-remove-confirm { align-items: center; gap: 10px; margin: 0 0 20px; padding: 8px 8px 8px 14px; background: var(--ia-soft); border-radius: var(--ia-radius-m); }
#pricelist-remove-confirm > .column { flex: 1 1 270px; min-width: 0; }
#pricelist-remove-confirm > button { align-self: center; }
#pricelist-remove-note { margin: 0 0 20px; }
#pricelist-view-row:not([data-phase="none"]) #pricelist-intro { display: none; }
#pricelist-intro { margin: 0 0 20px; }
#pricelist-intro p { color: var(--ia-muted); }

/* the three steps: the script writes which one is open; a done one is a line with what was read, and the sentence of a step stands
   under it while the step is open, and under all three while no supplier is chosen */
#pricelist-stair { max-width: none; }
#pricelist-stair .ia-stair-body { padding-bottom: 2px; }
#pricelist-stair .ia-end { margin-top: 0; }
#pricelist-stair .ia-stair-step[data-state="ok"] .ia-stair-done { display: flex; flex-wrap: wrap; align-items: center; gap: 0 16px; }
#pricelist-stair .ia-stair-step[data-state="ok"] .ia-stair-done > :not(.lists-read) { min-width: 216px; }
#pricelist-stair .lists-row-read:has(.lists-row-no:empty) { display: none; }
#pricelist-stair .lists-read { flex: 1 1 200px; min-width: 0; font-size: 14px; color: var(--ia-muted); overflow-wrap: break-word; }
#pricelist-stair .lists-ask, #pricelist-view-row:not([data-again]) #pricelist-stair .lists-cancel { display: none; }
/* beside a press: the way back, and what is being done once that takes longer than a moment. The page library's own sign of it, a line
   in English over each field, stays away; its sign of an error stays */
.lists-beside { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.lists-busy { visibility: hidden; margin: 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
.lists-busy.is-scan, #pricelist-list-part:has(#pricelist-note em:first-child) .lists-busy:not(.is-scan) { display: none; }
#pricelist-list-part:has(#pricelist-note em:first-child) .lists-busy.is-scan { display: block; }
#pricelist-stair .ia-end:has(> [aria-busy="true"]) .lists-busy, #pricelist-choose:has(> [aria-busy="true"]) .lists-busy { visibility: visible; transition: visibility 0s .4s; }
#pricelist-view-row [data-testid="status-tracker"]:not(:has(.error)) { display: none; }
#pricelist-stair .ia-stair-step[data-state="on"] .lists-ask { display: block; margin: 8px 0 0 40px; }
#pricelist-view-row[data-phase="none"] #pricelist-stair .ia-stair-step[data-state="later"] .lists-ask { display: block; margin: 0 0 0 40px; }
#pricelist-view-row[data-file] #pricelist-step-2 .lists-ask { display: none; }
#pricelist-table-empty { width: auto; margin: 0 0 0 40px; }
#pricelist-view-row[data-table] #pricelist-table-empty, #pricelist-view-row[data-phase="ask"] #pricelist-table-empty { display: none; }
#pricelist-export, #pricelist-list { max-width: 560px; }
#pricelist-export-note { width: auto; margin: 10px 0 2px 40px; }
/* what the tab says of a price list: a notice under the file while step 2 is open, with the sign of something to do, or that of
   information when its first words stand in *...* */
#pricelist-said { flex-wrap: nowrap; align-items: flex-start; gap: 10px; box-sizing: border-box; width: auto; max-width: 740px; padding: 9px 14px; background: var(--ia-attention-tint); border-radius: var(--ia-radius-m); }
#pricelist-said-sign { flex: none; width: 18px; min-width: 0; padding: 1px 0; }
#pricelist-said-sign .ia-icon { display: block; width: 18px; height: 18px; color: var(--ia-attention); }
#pricelist-said-sign .ia-icon-info, #pricelist-said:has(em:first-child) .ia-icon-attention { display: none; }
#pricelist-said:has(em:first-child) .ia-icon-info { display: block; color: var(--ia-muted); }
#pricelist-said:has(em:first-child) { background: var(--ia-soft); }
#pricelist-note { flex: 1 1 0; width: auto; min-width: 0; }
#pricelist-said #pricelist-note strong { font-weight: 600; color: var(--ia-attention); }
#pricelist-said .pending { opacity: 1; }
#pricelist-note em { font-style: normal; font-weight: 600; }
/* what was said of an export goes once another one is chosen; the sentence of a price list or of the comparison while another step is
   opened again, and while it is about an older list or comparison */
#pricelist-view-row[data-export] #pricelist-export-note, #pricelist-view-row[data-again] #pricelist-said, #pricelist-view-row[data-old] #pricelist-said { display: none; }
#pricelist-view-row:not([data-file]) #pricelist-columns-row, #pricelist-view-row:not([data-file]) #pricelist-columns-hint, #pricelist-view-row:not([data-file]) #pricelist-tier, #pricelist-view-row:not([data-file]) #pricelist-more-press, #pricelist-view-row:not([data-file]) #pricelist-list-part > .form { display: none; }
/* the fields of step 2, five beside each other: the row of the titles and the sheet only when the list asks for one of them, or behind
   "Meer keuzes" with the others, and none at all for a file that no field can help */
#pricelist-columns-row > .form, #pricelist-where > .form, #pricelist-more-fields > .form { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); align-items: end; width: 100%; }
#pricelist-view-row:not([data-where]):not([data-more]) #pricelist-where, #pricelist-view-row[data-pdf] #pricelist-where, #pricelist-view-row:not([data-more]) #pricelist-more { display: none; }
#pricelist-view-row[data-more]:not([data-where]) #pricelist-where, #pricelist-view-row[data-more]:not([data-where]) #pricelist-where ~ :is(#pricelist-more, .form, .ia-end) { order: 1; }
#pricelist-view-row[data-refused] #pricelist-list-part > :is(#pricelist-where, #pricelist-columns-row, #pricelist-columns-hint, #pricelist-tier, #pricelist-more-press, #pricelist-more, .form) { display: none; }
#pricelist-view-row[data-pdf] :is(#pricelist-qty-col, #pricelist-at-qty, #pricelist-disc-col) { display: none; }
#pricelist-more { margin: -3px; padding: 3px; background: none; border: 0; border-radius: 0; box-shadow: none; }
#pricelist-more > .label-wrap { display: none; }
#pricelist-per-piece { grid-column: span 3; align-self: center; margin: 14px 0 0; }
.lists-more .ia-icon { transition: rotate .15s; }
.lists-more .ia-go[aria-expanded="true"] .ia-icon { rotate: 90deg; }
#pricelist-more-press { margin: -6px 0; }
/* the page library cuts what stands out of the block of a field, and the choices of the comparison scroll inside themselves: each has
   room round it for the ring of the focus and lies that much further out, here as with the search and the choices */
#pricelist-columns-row .block, #pricelist-where .block, #pricelist-more-fields .block:not(#pricelist-per-piece) { width: auto; min-width: 0; margin: 0 -3px -3px; padding: 0 3px 3px; }
#pricelist-columns-row .wrap-inner, #pricelist-where .wrap-inner, #pricelist-more-fields .wrap-inner { padding: 0; }
#pricelist-columns-row .wrap-inner input, #pricelist-where .wrap-inner input, #pricelist-more-fields .wrap-inner input { min-height: 34px; margin: 0; padding: 6px 28px 6px 11px; text-overflow: ellipsis; }
#pricelist-columns-row .icon-wrap, #pricelist-where .icon-wrap, #pricelist-more-fields .icon-wrap { right: 6px; }
/* what a list asks before its prices can be compared: one question under the other. A question that is open is a sentence with its answers
   under each other, each as a row with the name of the column (or the quantity), how far it lies from Exact, and what is to be known of it;
   the script of the tab gives a row those three parts. An answered one is one line, with the answers beside each other and the one given
   pressed, so that it can be changed with one press */
#pricelist-view-row:not([data-phase="ask"]):not([data-table]) #pricelist-ask, #pricelist-view-row[data-table="done"] #pricelist-ask { display: none; }
#pricelist-ask { flex-wrap: nowrap; gap: 0; width: auto; padding: 6px 0 0 40px; }
#pricelist-ask > .form { display: flex; flex-direction: column; gap: 16px; background: none; border: 0; box-shadow: none; overflow: visible; }
#pricelist-ask fieldset { box-sizing: border-box; width: auto; min-width: 0; max-width: 740px; margin: -3px; padding: 3px; background: none; border: 0; border-radius: 0; box-shadow: none; }
#pricelist-ask [data-testid="block-info"] { display: block; margin: 0; font-size: 15px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
#pricelist-ask .info-text { max-width: 64ch; margin: 2px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#pricelist-ask fieldset > .wrap { display: grid; grid-template-columns: max-content max-content max-content minmax(0, 1fr); gap: 0; margin: 8px 0 0; border-top: 1px solid var(--ia-hair); }
#pricelist-ask fieldset > .wrap > label { display: grid; grid-column: 1 / -1; grid-template-columns: subgrid; align-items: center; justify-items: start; box-sizing: border-box; min-height: 40px; margin: 0; padding: 6px 10px 6px 4px; font-size: 14px; line-height: 20px; font-weight: 400; color: var(--ia-ink); background: none; border: 0; border-bottom: 1px solid var(--ia-hair); border-radius: 0; box-shadow: none; cursor: pointer; }
#pricelist-ask fieldset > .wrap > label:hover { background: var(--ia-soft); }
#pricelist-ask fieldset > .wrap > label > input { width: 18px; height: 18px; margin: 0 12px 0 0; }
#pricelist-ask fieldset > .wrap > label > span { margin: 0; font-weight: 600; }
#pricelist-ask label > span[data-name] { display: grid; grid-column: 2 / 4; grid-template-columns: subgrid; font-size: 0; line-height: 0; }
#pricelist-ask label > span[data-name]::before { content: attr(data-name) / ""; grid-column: 1; grid-row: 1; margin-right: 28px; font-size: 14px; line-height: 20px; font-weight: 600; }
#pricelist-ask label > span[data-name]::after { content: attr(data-far) / ""; grid-column: 2; grid-row: 1; margin-right: 16px; font-size: 14px; line-height: 20px; font-weight: 400; }
#pricelist-ask label[data-mark]::after { content: attr(data-mark) / ""; padding: 1px 8px; font-size: 12px; line-height: 18px; font-weight: 400; color: var(--ia-ink); background: var(--ia-surface-2); border-radius: 10px; }
#pricelist-ask fieldset > .wrap > label:has(input:focus-visible) { outline: 2px solid var(--ia-ring); outline-offset: -2px; border-radius: var(--ia-radius-s); }
#pricelist-ask fieldset:has(input:checked) { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; max-width: none; }
#pricelist-ask fieldset:has(input:checked) [data-testid="block-info"] { font-size: 14px; font-weight: 400; }
#pricelist-ask fieldset:has(input:checked) .info-text, #pricelist-ask fieldset:has(input:checked) label > input, #pricelist-ask fieldset:has(input:checked) label > span[data-name]::after, #pricelist-ask fieldset:has(input:checked) label[data-mark]::after { display: none; }
#pricelist-ask fieldset:has(input:checked) > .wrap { display: inline-flex; flex-wrap: wrap; gap: 2px; margin: 0; padding: 2px; background: var(--ia-surface-2); border: 0; border-radius: var(--ia-radius-s); }
#pricelist-ask fieldset:has(input:checked) > .wrap > label { display: flex; min-height: 28px; padding: 3px 12px; border: 0; border-radius: var(--ia-radius-s); }
#pricelist-ask fieldset:has(input:checked) > .wrap > label > span { display: block; font-weight: 400; }
#pricelist-ask fieldset:has(input:checked) > .wrap > label > span[data-name]::before { margin: 0; font-weight: inherit; }
#pricelist-ask fieldset:has(input:checked) > .wrap > label:hover { background: var(--ia-hair); }
#pricelist-ask fieldset:has(input:checked) > .wrap > label:has(input:checked) { background: var(--ia-surface); box-shadow: inset 0 0 0 1px var(--ia-control); }
#pricelist-ask fieldset:has(input:checked) > .wrap > label:has(input:checked) > span { font-weight: 600; }
#pricelist-asking { min-height: 0; }
#pricelist-asking .lists-busy { display: none; padding: 10px 0 0; }
#pricelist-stair:has(#pricelist-view[aria-busy="true"]) #pricelist-asking .lists-busy { display: block; visibility: visible; transition: visibility 0s .4s; }
.lists-filed { white-space: nowrap; }
#pricelist-columns-hint:has(+ #pricelist-tier) { margin-bottom: -10px; }                    /* the two lines under the fields stand as one block */
#pricelist-columns-hint p, #pricelist-tier p { font-size: 13px; line-height: 18px; color: var(--ia-muted); }
/* what waits and what was saved is about all suppliers: it stands on the start of the tab, not under the supplier that is worked on */
#pricelist-view-row:not([data-phase="none"]) #pricelist-record { display: none; }
#pricelist-view-row[data-stored] #pricelist-state { display: none; }                       /* step 1 says it */
#pricelist-record { margin: 4px 0 0; padding: 14px 0 0; border: 0; border-top: 1px solid var(--ia-hair); border-radius: 0; }
#pricelist-record .prose p { font-size: 13px; line-height: 18px; }

/* the comparison: the three lines, a press per group with its count, what is to be known of the prices in one small line, one table with
   a tick box in each row that can go on the list, and at its foot what is ticked, the approval and the press. The note of the view stays for
   a screen reader where the drawn comparison says the same */
#pricelist-view-row:not([data-table]) #pricelist-compare, #pricelist-view-row[data-table="done"] #pricelist-choose, #pricelist-view-row[data-table] #pricelist-export-note { display: none; }
#pricelist-view-row[data-table] #pricelist-head { margin-bottom: 14px; }
#pricelist-view-row[data-table] #pricelist-stair { display: grid; grid-template-columns: minmax(0, 1fr); grid-template-rows: auto auto auto auto auto minmax(0, 1fr); }
#pricelist-view-row[data-table] #pricelist-step-1, #pricelist-view-row[data-table] #pricelist-line-2 { padding-bottom: 8px; }
/* what the tab says of the list stands in step 2, whose own box and body then give way: it comes between the line of step 3 and the table,
   and beside an open question under the line of step 2 */
#pricelist-view-row[data-table] #pricelist-step-3, #pricelist-view-row:is([data-table], [data-said]) #pricelist-step-2, #pricelist-view-row:is([data-table], [data-said]) #pricelist-list-part { display: contents; }
#pricelist-view-row:is([data-table], [data-said]) #pricelist-list-part > :not(#pricelist-said) { display: none; }
#pricelist-view-row[data-said] #pricelist-said { margin: 0 0 16px 40px; }
#pricelist-view-row[data-said] #pricelist-line-2 { padding-bottom: 16px; }
#pricelist-view-row[data-table] #pricelist-line-2 { grid-row: 2; }
#pricelist-view-row[data-table] #pricelist-line-3 { grid-row: 3; }
#pricelist-view-row[data-table] #pricelist-said { grid-row: 4; max-width: none; margin: 2px 0 0 40px; padding: 0; background: none; border-radius: 0; }
#pricelist-view-row[data-table] #pricelist-said-sign { display: none; }
#pricelist-view-row[data-table] #pricelist-note .prose, #pricelist-view-row[data-table] #pricelist-note p { max-width: none; }
#pricelist-view-row[data-table] #pricelist-note p { display: inline; margin: 0 6px 0 0; }
#pricelist-view-row[data-table] #pricelist-note strong { color: inherit; }
#pricelist-view-row[data-table="compare"]:has(#pricelist-rows [data-said]) #pricelist-said { position: absolute; left: 0; width: 1px; height: 1px; margin: 0; padding: 0; overflow: clip; }
#pricelist-view-row[data-table] #pricelist-ask { grid-row: 5; padding: 8px 0 6px; }
#pricelist-view-row[data-table] #pricelist-ask > .form { gap: 6px; }
#pricelist-view-row[data-table] #pricelist-compare { display: flex; flex-flow: column nowrap; grid-row: 6; align-items: stretch; gap: 0; min-height: 0; padding: 8px 0 0; }
#pricelist-result { flex: 0 1 auto; flex-wrap: nowrap; gap: 0; width: auto; min-width: 0; min-height: 0; }
#pricelist-rows, #pricelist-rows > .html-container, #pricelist-rows > .html-container > div, .lists-compare { display: flex; flex-direction: column; flex: 0 1 auto; min-width: 0; min-height: 0; }
.lists-top { display: flex; flex: none; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 24px; }
.lists-shows { display: flex; flex: none; flex-wrap: wrap; gap: 2px; padding: 2px; background: var(--ia-surface-2); border-radius: var(--ia-radius-s); }
.lists-shows > button { min-height: 30px; padding: 4px 13px; font-family: inherit; font-size: 14px; line-height: 20px; white-space: nowrap; color: var(--ia-ink); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
.lists-shows > button > b { margin-left: 2px; font-weight: 400; font-variant-numeric: tabular-nums; color: var(--ia-muted); }
.lists-shows > button:hover { background: var(--ia-list-hover); }
.lists-shows > button[aria-pressed="true"] { font-weight: 600; background: var(--ia-surface); box-shadow: inset 0 0 0 1px var(--ia-control); }
.lists-shows > button:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 1px; }
.lists-compare > .ia-notice { flex: none; margin: 8px 0 0; }
#pricelist-waits, #pricelist-waits-all { width: auto; max-width: 740px; }
#pricelist-waits-all { margin-bottom: 24px; }
#pricelist-view-row[data-file] #pricelist-waits, #pricelist-waits:not(:has(li)), #pricelist-waits-all:not(:has(li)) { display: none; }
/* what is to be known before a price is chosen: one block, a line for each with its press at the end; two lines in sight, the others behind
   one press */
.ia-notice.lists-notices { align-items: start; padding-top: 4px; padding-bottom: 4px; }
.lists-notices > .ia-icon { margin-top: 9px; }
.ia-notice.lists-notices:not(:has(li + li)) { align-items: center; }
.lists-notices:not(:has(li + li)) > .ia-icon { margin-top: 0; }
.lists-notices > div { grid-column: 2 / -1; min-width: 0; }
.lists-notices ul { margin: 0; padding: 0; list-style: none; }
.lists-notices li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 2px 20px; min-height: 36px; padding: 3px 0; }
.lists-notices li + li { border-top: 1px solid var(--ia-hair); }
#pricelist-view-row:has(#pricelist-remember-note p) .lists-notices li[data-day] + li { border-top: 0; }
.lists-notices li > p { flex: 1 1 380px; min-width: 0; margin: 0; }
.lists-does { display: flex; flex: none; flex-wrap: wrap; align-items: center; gap: 4px 8px; }
.lists-notices:not([data-all]) li[data-more] { display: none; }
.lists-notices-more { padding: 4px 0 6px; }
.lists-notices-more .ia-icon { transition: rotate .15s; }
.lists-notices-more[aria-expanded="true"] .ia-icon { rotate: 90deg; }
/* the two presses about the day that the prices start stand for the page library's own, which its handlers show and hide; once the list is
   kept, what the tab says of that takes the place of the line */
#pricelist-view-row:not(:has(#pricelist-compare-day)) [data-act="pricelist-day"], #pricelist-view-row:not(:has(#pricelist-remember)) [data-act="pricelist-remember"] { display: none; }
#pricelist-view-row:has(#pricelist-remember-note p) .lists-notices li[data-day] { display: none; }
#pricelist-view-row:has(#pricelist-remember-note p) .lists-notices:not(:has(li:not([data-day]):not([data-more]))) { display: none; }
#pricelist-remember-note { width: auto; margin: 8px 0 0; padding: 12px 14px 12px 44px; background: var(--ia-done-tint); border-radius: var(--ia-radius-m); }
#pricelist-remember-note .prose, #pricelist-remember-note p { max-width: none; }
#pricelist-remember-note:has(p)::before { content: ""; position: absolute; top: 13px; left: 14px; width: 18px; height: 18px; background: var(--ia-done); mask: var(--ia-sign-done) 50% 50% / contain no-repeat; }
.lists-facts .ia-go { font-size: 13px; line-height: 18px; }
.lists-facts { flex: none; margin: 8px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.lists-frame { flex: 0 1 auto; min-height: 0; margin: 6px -10px 0; overflow: auto; scrollbar-width: thin; }
.lists-compared .ia-enter-box { width: 42px; padding-right: 0; }
.lists-compared tbody > tr:last-child > td { border-bottom: 0; }
.lists-compared .lists-article { min-width: 160px; overflow-wrap: break-word; }
.lists-compared td { padding-top: 7px; padding-bottom: 7px; }
.lists-compared .lists-came { padding-left: 24px; }
.lists-compared small { display: block; font-size: 13px; line-height: 18px; color: var(--ia-attention); }
.lists-compared small.lists-how { color: var(--ia-muted); }
.lists-compared .lists-place { width: 1%; padding-left: 24px; white-space: nowrap; color: var(--ia-muted); }
.lists-compared tr:has(input:checked) > td { background: var(--ia-accent-tint); }
.lists-compare[data-show="price"] tbody > tr:not([data-group="price"]), .lists-compare[data-show="new"] tbody > tr:not([data-group="new"]), .lists-compare[data-show="absent"] tbody > tr:not([data-group="absent"]), .lists-compare[data-show="review"] tbody > tr:not([data-group="review"]), .lists-compare[data-show="same"] tbody > tr:not([data-group="same"]) { display: none; }
#pricelist-choose { display: flex; flex: none; flex-flow: row wrap; align-items: center; gap: 10px 24px; width: auto; padding: 12px 0 0; border-top: 1px solid var(--ia-rule); }
#pricelist-choose > .block:has(.lists-chosen) { flex: 1 1 200px; width: auto; min-width: 0; }
#pricelist-choose .lists-beside { display: grid; align-items: center; }
#pricelist-choose .lists-beside > * { grid-area: 1 / 1; }
.lists-chosen { margin: 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
#pricelist-view-row[data-picked] .lists-chosen { font-weight: 600; color: var(--ia-ink); }
#pricelist-choose:has(> [aria-busy="true"]) .lists-chosen { visibility: hidden; transition: visibility 0s .4s; }
#list-selection { flex: 1 1 100%; gap: 0; width: auto; min-width: 0; }
#pricelist-view-row:not([data-picked="prices"]) #list-selection { display: none; }
#list-selection .form { width: auto; background: none; border: 0; box-shadow: none; }
#list-confirmed { margin: -4px; padding: 4px; }
#pricelist-carry-out { flex: none; }

/* another supplier was pressed: what stands here is of the one before it, for as long as the server takes */
#pricelist-body { transition: opacity .15s .25s; }
#pricelist-view-row[data-wait] #pricelist-body { opacity: .5; }
#pricelist-view-row button[aria-busy="true"] { cursor: progress; }

/* "Bestanden": the drop zone at the left, what became of the files at the right */
#files-work { flex-wrap: nowrap; gap: 0; }
#files-head { flex: none; }
#files-head > .ia-head-text { gap: 4px; }
#files-intro p { color: var(--ia-muted); }
#files-halves { display: grid; align-items: stretch; grid-template-columns: 400px minmax(0, 1fr); grid-template-rows: minmax(0, 1fr); flex: 1 1 0; gap: 48px; max-width: 1212px; min-height: 0; }
#files-give-part { flex-wrap: nowrap; gap: 12px; min-width: 0; }
#files-title, #files-done { flex: none; width: auto; min-width: 0; }
#files-title h2, #files-done h2 { margin: 0; padding: 8px 0; border: 0; font-size: 15px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
#files-title h2::after, #files-done h2::after { display: none; }
#files-title { margin-bottom: -6px; }
#files-upload [data-testid="upload-icon"] { width: 28px; height: 28px; margin: 0; color: var(--ia-muted); }
#files-give-part > button.primary { width: 100%; }
#files-give-part:has(#files-recheck) #files-give { display: none; }                         /* a file that was checked before has one press */
#files-done-part { flex-wrap: nowrap; gap: 0; min-width: 0; min-height: 0; }
#files-done-head { flex: none; flex-wrap: nowrap; align-items: center; justify-content: space-between; gap: 16px; margin: 0 0 6px; }
#files-done-head > .block { flex: none; width: auto; min-width: 0; }
#files-refresh-press button { margin-right: -9px; }
#files-list { display: flex; flex-direction: column; flex: 0 1 auto; min-height: 0; width: auto; margin: 0 -10px; }
#files-list > .html-container { flex: 0 1 auto; min-height: 0; overflow: auto; scrollbar-width: thin; }
.lists-handled { margin: 0; }
.lists-handled .lists-time { width: 64px; white-space: nowrap; color: var(--ia-muted); }
.lists-handled .lists-file { width: 170px; max-width: 170px; overflow-wrap: break-word; }
.lists-handled .lists-now { display: block; font-size: 13px; line-height: 20px; font-weight: 600; color: var(--ia-muted); }
.lists-handled .lists-why { display: block; font-size: 13px; line-height: 20px; color: var(--ia-muted); }
.lists-handled .lists-why.tone-attention { font-weight: 600; color: var(--ia-attention); }
.lists-handled .lists-now.tone-attention { color: var(--ia-attention); }
.lists-handled .tone-problem { color: var(--ia-problem); }
.lists-handled .lists-open { width: 1%; }
.lists-handled thead td { position: sticky; top: 0; z-index: 1; padding: 0; background: var(--ia-surface); border: 0; box-shadow: inset 0 -1px 0 var(--ia-rule); }
#files-empty p { color: var(--ia-muted); }

/* beside the list the comparison takes the height of the window: only the table scrolls, inside itself */
@media (min-width: 1100px) {
  #pricelist-view-row[data-table] #pricelist-body { display: flex; flex-flow: column nowrap; flex: 1 1 0; gap: 0; min-height: 0; }
  #pricelist-view-row[data-table] #pricelist-head { flex: none; }
  #pricelist-view-row[data-table] #pricelist-stair { flex: 0 1 auto; min-height: 0; }
}

/* where the layout makes the list of a view narrower, the drop zone and the names of the files give way as well, so that what became of a
   file stays on one line */
@media (max-width: 1319.98px) {
  #files-halves { grid-template-columns: 360px minmax(0, 1fr); gap: 40px; }
  .lists-handled .lists-file { width: 150px; max-width: 150px; }
}
/* a narrow window, or a large zoom: one column, and the page scrolls; the comparison and the list of files keep their heads and their
   scroll bars in sight */
@media (max-width: 1099.98px) {
  #pricelist-view-row { min-height: 100%; grid-template-rows: auto 1fr; }      /* a short supplier fills the window under the list */
  .lists-frame { max-height: 70vh; }
  #files-halves { grid-template-columns: minmax(0, 1fr); grid-template-rows: auto; flex: none; gap: 24px; }
  #files-list > .html-container { max-height: 70vh; }
}
@media (max-width: 1023.98px) {
  #pricelist-columns-row > .form { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  #pricelist-where > .form { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  #pricelist-more-fields > .form { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  #pricelist-per-piece { grid-column: 1 / -1; }
}
@media (max-width: 760px) {
  #pricelist-remove-confirm > .column { flex-basis: 100%; }
  .lists-compared .lists-article { min-width: 0; }
}
@media (max-width: 559.98px) {
  #pricelist-columns-row > .form { grid-template-columns: minmax(0, 1fr); }
  #pricelist-where > .form { grid-template-columns: minmax(0, 1fr); }
  #pricelist-more-fields > .form { grid-template-columns: minmax(0, 1fr); }
  #pricelist-ask { padding-left: 0; }
}
/* the contrast themes of Windows, which drop every ground: the words of the supplier chosen in the colour that belongs to the ground of
   what is chosen, and a box with the browser's own tick */
@media (forced-colors: active) {
  #pricelist-suppliers .ia-item[aria-current="true"] span { color: HighlightText; }
  #list-confirmed input[type="checkbox"] { appearance: auto; }
  .lists-shows > button[aria-pressed="true"] { color: HighlightText; background: Highlight; forced-color-adjust: none; }
  .lists-shows > button[aria-pressed="true"] > b { color: HighlightText; }
  #pricelist-remember-note::before { forced-color-adjust: none; background: CanvasText; }
}
/* on paper: a row of the comparison stays on one page, and the presses above it have no use there */
@media print {
  .lists-compared tr { break-inside: avoid; }
  .lists-shows { display: none; }
}
"""

JS = """
  // --- "Prijslijst" and "Bestanden" (aid/review/view_lists.py) ---
  // What the buyer pressed last decides which step is open, whatever order the answers of the server come in. turn goes up with
  // everything that makes a comparison on its way an old one: another supplier, another list, another column, another language, a
  // newly filed export and a newer press on "Bekijken". A comparison that comes in for an older turn, new or finished, is ended and
  // never shown.
  const pricelistNow = {
    supplier: '', facts: {},                                // the supplier's field as it is, and the facts drawn last (facts of lists_view.py)
    wanted: null, sent: null, sends: 0, waits: false,       // a supplier pressed in the list, given to the field, and whether its facts are still to come
    viewed: '', again: 0, turn: 0, turns: {},               // compare or done while a comparison stands, the step opened again, the turn now and that of each press
    export: '', file: '', given: {},                        // whether an export and a price list are chosen, and for which supplier a file on its way was given
    out: {}, held: null, late: null,                        // the answers on their way, a press that waits for them, a timer
    typed: null, pressed: null,                             // a search sent with Enter, and the row under the pointer when it went down
    look: null,                                             // the ticks of a comparison that is made again in another language: due while it waits to be made, given once they are on their way back
    mine: { prices: [], tasks: [] },                        // what is ticked in the comparison
    reopen: false,                                          // a list that was kept is on its way in
    focus: null, asking: false, row: null,                  // where the focus was: in the work, in the question of a removal, on which row
    name: '', phase: '', more: false,                       // the name of the price list, how the steps stood last, and "Meer keuzes"
    refused: false, seen: false,                            // whether no field can help the list, and whether a comparison of it was asked for
    asks: false, touched: false,                            // whether the questions in the page are those of this list, and whether a field was changed since the last comparison
    ready: {}, opens: null,                                 // the kept lists as they are drawn, and the supplier whose list is to be opened once it is chosen
    due: false, watched: null,                              // whether "Omrekenen" ticked its box, after which "Bekijken" is pressed, and the questions that are watched
  };
  const pricelistView = () => document.getElementById('pricelist-view-row');
  const pricelistSet = (element, name, value) => {          // written only when it differs, as the page is watched
    if (!element || (element.getAttribute(name) || '') === value) return;
    if (value) element.setAttribute(name, value); else element.removeAttribute(name);
  };
  // An answer on its way is "runs". A supplier, a list or a language that is changed while its handler runs is kept back by the page
  // library, which asks the server again behind that run: the answer on its way is then not the last one ("again", and "next" once it
  // is in). The second question about a supplier or a list is told as the first one was. The other four are counted here once each time:
  // the language at a switch, a new drawing of the list, a tick in the comparison, and the step that makes "Bekijken" active behind each answer about the list.
  const pricelistAsked = (name) => {
    const { out } = pricelistNow, told = ['supplier', 'list', 'view'].includes(name), more = told ? out[name] && out[name] !== 'next' : ['language', 'drawn', 'picked', 'ready'].includes(name) && out[name];
    out[name] = more ? 'again' : 'runs';
  };
  const pricelistAnswered = (name) => { const { out } = pricelistNow; if (out[name] === 'again') out[name] = 'next'; else delete out[name]; };
  const pricelistOut = (...names) => names.some((name) => pricelistNow.out[name]);
  const pricelistOld = (name) => pricelistNow.turns[name] !== pricelistNow.turn;
  const pricelistDrawAgain = () => { if (carrierFilled('#pricelist-pulse', String(pricelistNow.sends += 1))) pricelistAsked('drawn'); };

  const pricelistWords = () => {                            // the words of the page library's own controls, in the page's language
    const head = document.querySelector('#pricelist-side-head [data-words]');
    if (!head) return;
    const words = JSON.parse(head.dataset.words)[document.documentElement.lang === 'en' ? 'en' : 'nl'];
    const find = document.querySelector('#pricelist-search input');
    pricelistSet(find, 'placeholder', words.placeholder);
    pricelistSet(find, 'aria-label', words.find);
    for (const field of ['export', 'list']) pricelistSet(document.querySelector('#pricelist-' + field + ' .upload-container'), 'aria-label', words[field]);
  };

  const pricelistFind = (id) => document.getElementById('pricelist-' + id);
  const pricelistSaid = () => (pricelistFind('note')?.textContent || '').trim();
  // What the tab says of a list has marked words (*...* in aid/review/i18n.py): its first words when it only tells something, and the name
  // of the field that puts it right when the list asks for its row of titles or its sheet.
  const pricelistNote = () => ['em:first-child', 'strong ~ em'].map((words) => Boolean(document.querySelector('#pricelist-note ' + words)));
  const pricelistField = { price: 'column-price', basis: 'column-basis', quantity: 'qty-col', discount: 'disc-col', fixed: 'disc-fixed', compare_on: 'compare-on', list_from: 'list-from', list_to: 'list-to' };
  const pricelistFold = () => document.querySelector('#pricelist-more [data-testid="accordion-content"]');       // the page library's own fold, which its handlers open for a row or a sheet that is asked
  const pricelistMore = (open) => {
    pricelistNow.more = open;
    if (open && pricelistFold()?.style.display === 'none') document.querySelector('#pricelist-more > button')?.click();
  };
  const pricelistQuestions = () => [...document.querySelectorAll('#pricelist-ask fieldset')];
  const pricelistAsks = () => pricelistQuestions().some((one) => ![...one.querySelectorAll('input')].some((answer) => answer.checked));
  const pricelistFirst = () => {                            // a comparison that says only that a question is open
    const words = document.querySelector('#pricelist-asking [data-first]')?.dataset.first, said = pricelistSaid();
    return Boolean(words) && JSON.parse(words).some((one) => said.startsWith(one));
  };
  const pricelistAnswersDrawn = () => document.querySelectorAll('#pricelist-tier-choice label, #pricelist-quantity-choice label').forEach((label) => {
    const said = label.querySelector('span'), text = said?.textContent || '', at = text.lastIndexOf(': ');      // "Zilver: 3,0% hoger dan in Exact (ligt het dichtst bij)": the three parts of a row
    const mark = at < 0 ? null : text.slice(at).match(/ \\(([^()]*)\\)$/);
    pricelistSet(said, 'data-name', at < 0 ? text : text.slice(0, at));
    pricelistSet(said, 'data-far', at < 0 ? '' : text.slice(at + 2, mark ? at + mark.index : undefined));
    pricelistSet(label, 'data-mark', mark ? mark[1] : '');
  });
  const pricelistAnswersWatched = () => {                   // an answer given brings the next question in while the comparison runs: drawn as it comes
    const ask = pricelistFind('ask');
    if (!ask || pricelistNow.watched === ask || typeof MutationObserver === 'undefined') return;
    pricelistNow.watched = ask;
    new MutationObserver(pricelistAnswersDrawn).observe(ask, { childList: true, subtree: true, characterData: true });
  };
  const pricelistWrite = (element, text) => { if (element && element.textContent !== text) element.textContent = text; };
  const pricelistTitles = () => document.querySelector('#pricelist-header-row input, #pricelist-header-row textarea')?.value || '';      // the row of the titles, when it is not the first
  const pricelistRead = () => pricelistNow.asks && !pricelistOut('list', 'supplier');           // both answers about the list are in, whichever came first
  const pricelistListShown = (view) => {                    // what step 2 shows of the list chosen, and its line once step 3 is open
    const now = pricelistNow, row = pricelistTitles(), [tells, names] = pricelistNote();
    if (!now.seen && !pricelistOut('list')) now.refused = Boolean(now.file && pricelistSaid()) && !tells && !names;      // what a comparison says of a field is no refusal of the list
    pricelistSet(view, 'data-pdf', now.pdf ? 'yes' : '');
    pricelistSet(view, 'data-refused', now.refused ? 'yes' : '');
    pricelistSet(view, 'data-where', row || pricelistFind('sheet') || names ? 'yes' : '');
    pricelistSet(view, 'data-more', now.more ? 'yes' : '');
    const press = document.querySelector('.lists-more');
    if (press) {                                            // how many of the fields hold a value, so that none counts unseen
      const none = JSON.parse(press.dataset.none), button = press.querySelector('button');
      const count = [...document.querySelectorAll('#pricelist-more-fields input, #pricelist-more-fields textarea')]
        .filter((field) => !(now.pdf && field.closest('#pricelist-qty-col, #pricelist-at-qty, #pricelist-disc-col')))
        .filter((field) => (field.type === 'checkbox' ? field.checked : field.value.trim() && !none.includes(field.value.trim()))).length;
      const words = JSON.parse(press.dataset.words)[document.documentElement.lang === 'en' ? 'en' : 'nl'];
      pricelistWrite(button.querySelector('span'), (count > 1 ? words.many : count ? words.one : words.none).replace('{n}', count));
      pricelistSet(button, 'aria-expanded', now.more ? 'true' : 'false');
    }
    const column = document.querySelector('#pricelist-rows .lists-compare')?.dataset.column;
    pricelistWrite(document.querySelector('.lists-file-read'), now.name);
    pricelistWrite(document.querySelector('.lists-row-no'), row || '');
    pricelistWrite(document.querySelector('.lists-column-read'), column ? ', ' + column : '');
    pricelistAnswersDrawn();
    pricelistAnswersWatched();
    // a list that was kept and is ready now: at the start of the tab under what the tab is for, and for its supplier in step 2
    const ready = document.querySelector('.lists-ready-for')?.innerHTML || '';
    for (const [id, here] of [['waits-all', !now.supplier], ['waits', Boolean(now.supplier)]]) {
      const place = pricelistFind(id), drawn = place?.querySelector('.html-container') || place, text = here ? ready : '';
      if (drawn && now.ready[id] !== text) { drawn.innerHTML = text; now.ready[id] = text; }
    }
  };

  const pricelistFocused = (open) => {                      // the focus was on something that is gone now: it goes to what stands in its place
    const now = pricelistNow, last = now.focus, at = document.activeElement;
    if (!last || (at && at !== document.body && at !== last) || (shownNow(last) && !last.disabled)) return;
    const step = document.getElementById('pricelist-step-' + (open || 3)), remove = document.getElementById('pricelist-remove');
    const first = now.again && step ? [...step.querySelectorAll('.ia-stair-body button')].find((button) => shownNow(button) && !button.disabled) : null;
    const goal = now.asking && shownNow(remove) ? remove : first
      || (open || now.viewed ? step?.querySelector('.ia-stair-line') : document.querySelector('#pricelist-title h2'));
    if (!goal) return;
    if (!goal.matches('button')) goal.tabIndex = -1;
    goal.focus({ preventScroll: true });
  };
  const pricelistBoxes = () => [...document.querySelectorAll('#pricelist-rows tbody input')];
  const pricelistSeen = (boxes) => {                        // those in the rows of the group that is shown; asked of the row and not of the browser, which would lay out thousands of rows for it
    const show = document.querySelector('.lists-compare')?.dataset.show;
    return !show || show === 'all' ? boxes : boxes.filter((box) => box.closest('tr').dataset.group === show);
  };
  const pricelistTicks = () => {                            // the tick boxes of the comparison as the buyer left them, also in one that was drawn again; the one in its head stands for the rows on screen
    const { mine } = pricelistNow, boxes = pricelistBoxes(), all = document.querySelector('#pricelist-rows thead input'), said = document.querySelector('.lists-chosen');
    const wanted = { prices: new Set(mine.prices), tasks: new Set(mine.tasks) };
    boxes.forEach((box) => { box.checked = box.dataset.pick === undefined ? wanted.tasks.has(box.dataset.task) : wanted.prices.has(box.dataset.pick); });
    if (all) {
      const seen = pricelistSeen(boxes), on = seen.filter((box) => box.checked).length;
      all.checked = on > 0 && on === seen.length;
      all.indeterminate = on > 0 && on < seen.length;
      all.disabled = !seen.length;
    }
    const ticked = boxes.filter((box) => box.checked), prices = ticked.filter((box) => box.dataset.pick !== undefined).length, tasks = ticked.length - prices;
    pricelistSet(pricelistView(), 'data-picked', prices ? 'prices' : tasks ? 'tasks' : '');
    if (!said) return;
    const words = JSON.parse(said.dataset.words)[document.documentElement.lang === 'en' ? 'en' : 'nl'];
    const counted = (name, count) => (count === 1 ? words[name + '_one'] : words[name + '_many'].replace('{n}', count));
    const text = [prices && counted('prices', prices), tasks && counted('tasks', tasks)].filter(Boolean).join(', ')
      || (boxes.length ? words.none : document.querySelector('.lists-compare')?.dataset.foot || '');             // or why nothing can be ticked
    if (said.textContent !== text) said.textContent = text;
  };
  const pricelistTicked = () => {                           // what is ticked goes to the server, which sets the choices, the approval and the press by it
    const now = pricelistNow;
    if (carrierFilled('#pricelist-picked', JSON.stringify({ ...now.mine, turn: now.sends += 1 }))) pricelistAsked('picked');
  };
  const pricelistShown = () => {                            // how the three steps stand, written into the page for the style rules
    const view = pricelistView(), now = pricelistNow;
    if (!view) return;
    pricelistWords();
    pricelistSet(view, 'data-wait', now.waits ? 'yes' : '');
    pricelistSet(view, 'data-old', pricelistOut('ended', 'list', 'language') ? 'yes' : '');      // what was said is about an older comparison or list, or in the language of before
    document.getElementById('pricelist-body')?.toggleAttribute('inert', now.waits);
    document.getElementById('list-selection')?.toggleAttribute('inert', Boolean(pricelistOut('ticked', 'picked')));      // a tick set now would go with the ticks that come back
    document.getElementById('pricelist-rows')?.toggleAttribute('inert', Boolean(pricelistOut('ticked', 'carried')));
    pricelistTicks();
    for (const [id, name] of Object.entries(pricelistPresses)) {
      const reads = name === 'view' && (now.look?.due || (now.file && pricelistOut('list', 'ready')));       // the comparison of before the switch, or the columns of the list given last
      pricelistSet(document.getElementById(id), 'aria-busy', now.held === id || pricelistOut(name) || reads ? 'true' : '');
    }
    if (now.waits) return;                                  // the steps of the supplier before it stay until the facts of this one are in
    const first = pricelistFirst();
    // a list that asks which of its prices applies has step 3 open with the question, unless the buyer is busy with the fields of step 2
    const asks = now.file && !now.touched && (now.due || pricelistOut('view') ? now.phase === 'ask' : pricelistRead() && (first || pricelistAsks()));
    const phase = !now.supplier ? 'none' : now.viewed || (now.facts.stored ? (asks ? 'ask' : 'list') : 'export');
    const open = now.again || { none: now.facts.named ? 1 : 0, export: 1, list: 2, ask: 3, compare: 3, done: 0 }[phase];
    const done = { none: 0, export: 0, list: 1, ask: 2, compare: 2, done: 3 }[phase];
    now.phase = phase;
    pricelistListShown(view);
    pricelistSet(view, 'data-said', phase === 'ask' && !now.again && pricelistSaid() && !first && !pricelistNote()[0] && !(pricelistNote()[1] && pricelistTitles()) ? 'yes' : '');      // not the row that was found, which the line of step 2 holds
    pricelistSet(view, 'data-phase', phase);
    pricelistSet(view, 'data-again', now.again ? String(now.again) : '');
    pricelistSet(view, 'data-table', now.viewed && !now.again ? now.viewed : '');
    pricelistSet(view, 'data-export', now.export);
    pricelistSet(view, 'data-file', now.file);
    pricelistSet(view, 'data-stored', now.supplier && now.facts.stored ? 'yes' : '');
    [1, 2, 3].forEach((number) => {
      const step = document.getElementById('pricelist-step-' + number);
      pricelistSet(step, 'data-state', number === open ? 'on' : number <= done ? 'ok' : 'later');
      pricelistSet(step, 'aria-current', number === open ? 'step' : '');
    });
    pricelistFocused(open);
  };

  const pricelistRow = (name) => [...document.querySelectorAll('#pricelist-suppliers .ia-item')].find((row) => row.dataset.value === name);
  const pricelistMarked = (name) => document.querySelectorAll('#pricelist-suppliers .ia-item')
    .forEach((row) => pricelistSet(row, 'aria-current', row.dataset.value === name ? 'true' : ''));
  const pricelistInSight = (name) => {                      // the supplier's row whole inside the list's own window, below what stands above it when it was out of sight there and both fit; the page itself does not scroll for it
    const row = pricelistRow(name), box = row?.closest('.html-container');
    if (!box) return;
    const at = row.getBoundingClientRect(), frame = box.getBoundingClientRect(), up = at.top - frame.top;
    const above = up < 0 ? (row.previousElementSibling ?? row).getBoundingClientRect().top - frame.top : 0;
    box.scrollTop += Math.min(up, Math.max(above, at.bottom - frame.bottom));
  };
  const pricelistPicked = (name) => {                       // a supplier of the list: marked at once, and put in the field once no answer on its way can put another one there
    const now = pricelistNow;
    if (document.querySelector('#pricelist-search input')?.value) carrierFilled('#pricelist-search', '');
    if (name === (now.wanted === null ? now.supplier : now.wanted)) return;
    now.wanted = name;
    now.waits = true;
    now.reopen = false;
    now.opens = null;
    pricelistMarked(name);
    pricelistSettled();
  };
  const pricelistEntered = () => {                          // Enter in the search, once the list answers what was typed
    const now = pricelistNow, list = document.querySelector('#pricelist-suppliers [data-query]');
    if (now.typed === null || !list || list.dataset.query !== now.typed) return;
    now.typed = null;
    if (list.dataset.enter) pricelistPicked(list.dataset.enter);
    else document.querySelector('#pricelist-suppliers .ia-item:not(.lists-add *)')?.focus();         // the first one found, not the press that adds a new one
  };

  const pricelistEnded = () => {                            // the comparison, or the one on its way, is an old one: what the server keeps of it goes too
    const now = pricelistNow;
    now.turn += 1;
    now.viewed = '';
    if (pricelistOut('view') || !carrierPressed('#pricelist-view-end')) return;
    pricelistAsked('ended');
    pricelistSet(pricelistView(), 'data-old', 'yes');
  };
  // The presses that ask the server for something, by the answer they get. A press waits while an answer is on its way that can still
  // change what it would send; only the last one waits, and a second press of the same kind is left to the page library, which
  // does nothing with it.
  const pricelistPresses = { 'pricelist-file-prices': 'filed', 'pricelist-remove': 'remove', 'pricelist-remove-yes': 'removed',
                             'pricelist-view': 'view', 'pricelist-carry-out': 'carried' };
  const pricelistAnswers = ['opened', 'supplier', 'list', 'ready', 'column', 'language', 'ended', 'ticked', 'picked', 'filed', 'remove', 'removed', 'carried'];
  const pricelistMustWait = (name) => {
    const now = pricelistNow, before = now.wanted !== null && now.sent === null && now.wanted !== now.supplier;   // before: the supplier pressed after it is not in the field yet
    return (now.waits && !before) || pricelistOut(...pricelistAnswers.filter((other) => other !== name))
      || (pricelistOut('view') && (name === 'carried' || (name === 'view' && pricelistOld('view'))));
  };
  const pricelistLetGo = () => {
    const press = document.getElementById(pricelistNow.held);
    pricelistNow.held = null;
    return press && !press.disabled && shownNow(press) ? press : null;
  };
  const pricelistSettled = () => {                          // after each answer: what waited for it goes on, in the order of the presses
    const now = pricelistNow;
    if (now.look?.due && !pricelistOut('view') && !pricelistMustWait('view')) {      // the comparison in the new language goes first, whatever was pressed meanwhile
      const press = document.getElementById('pricelist-view');
      if (press && !press.disabled) press.click(); else Object.assign(now, { viewed: '', look: null });
    }
    if (now.held && !pricelistMustWait(pricelistPresses[now.held])) pricelistLetGo()?.click();
    if (now.wanted !== null && now.wanted !== now.supplier && now.sent === null && !now.held
        && !pricelistOut('opened', 'language', 'filed', 'remove', 'removed', 'carried')) {
      now.sent = now.wanted;
      carrierFilled('#pricelist-pick', (now.sends += 1) + ' ' + now.wanted);
    }
    if (now.waits && now.sent === null && (now.wanted === null || now.wanted === now.supplier)
        && now.facts.asked === now.supplier && !pricelistOut('supplier', 'list')) {
      now.waits = false;
      now.wanted = null;
      pricelistInSight(now.facts.supplier);
    }
    if (now.opens !== null && !now.waits && !now.held && !pricelistMustWait('opens')) {          // the kept list of the supplier that is chosen now
      const name = now.opens;
      now.opens = null;
      if (name === now.supplier) carrierPressed('#pricelist-open-waiting');
    }
    pricelistShown();
    clearTimeout(now.late);                                 // an answer that stays away is asked for again; another supplier's facts never stand in for it
    if (now.waits || now.held) now.late = setTimeout(() => {
      now.sent = null;
      if (now.waits && !pricelistOut('supplier')) pricelistDrawAgain();
      pricelistSettled();
    }, 5000);
  };

  const pricelistLooked = () => {                           // the ticks of a comparison that the language switch takes away; that of a pdf is not made again by itself, as each reading of it may cost
    const now = pricelistNow;
    if (now.look) Object.assign(now.look, { due: false, given: false });                 // the ones of before are not back yet
    else if (document.getElementById('pricelist-columns-row')) now.look = { ...now.mine };
  };
  const pricelistGiven = (field, file, event) => {          // a file belongs to the supplier it was given for: one that comes in after another was chosen goes out again
    const now = pricelistNow, given = now.given[field];
    if (!file) return false;
    delete now.given[field];
    if (given === undefined || (given === now.supplier && now.wanted === null)) return true;
    event.preventDefault();
    return false;
  };
  const pricelistHeard = {                                  // what the page asked the server ("ask") and which answer is in ("in"), or that the server gave up ("failed"): _told of aid/review/page.py
    ask: {
      opened: pricelistDrawAgain,
      supplier: (value, event) => {                         // another supplier: the page empties both file fields (preventDefault), and nothing of the one before it stays
        const now = pricelistNow, name = value || '';
        now.sent = null;
        if (name === now.supplier) return;
        if (!now.reopen && (now.export || now.file)) event.preventDefault();
        now.turn += 1;
        Object.assign(now, { supplier: name, waits: true, held: null, viewed: '', again: 0, look: null, asks: false, touched: false, due: false });
        pricelistShown();                                   // at once: what stands there takes no file and no press any more
        pricelistDrawAgain();
      },
      export: (file, event) => { pricelistNow.export = pricelistGiven('export', file, event) ? 'yes' : ''; },
      list: (file, event) => {
        const now = pricelistNow;
        now.turn += 1;
        now.file = pricelistGiven('list', file, event) ? 'yes' : '';
        now.name = now.file ? file.orig_name || (file.path || '').split(/[\\\\/]/).pop() : '';
        now.pdf = Boolean(now.file) && !/\\.(xls[xmb]?|csv)$/i.test(now.name);                                    // a pdf, a scan or a photo
        Object.assign(now, { viewed: '', again: now.again === 2 ? 0 : now.again, look: null, asks: false, touched: false, more: false, refused: false, seen: false, due: false });
      },
      reopen: () => { pricelistNow.reopen = true; },        // a kept list comes in with its supplier: it stays, although the supplier is another one
      view: () => {                                         // compared again for another day or another answer about the discount, as by a press on "Bekijken"
        const now = pricelistNow;
        Object.assign(now, { look: null, due: false, seen: true });
        now.turn += 1;
        now.turns.view = now.turn;
        pricelistAsked('view');
      },
      column: () => {                                       // it ends the comparison: a second step that was opened again has none to go back to
        const now = pricelistNow;
        Object.assign(now, { again: now.again === 2 ? 0 : now.again, look: null, touched: !now.due });
        if (now.due) now.phase = 'ask';                     // step 3 stays open until its comparison is there again
        if (now.viewed) pricelistEnded(); else now.turn += 1;
      },
    },
    in: {
      mounted: pricelistDrawAgain,
      loaded: (text) => { if (pricelistNow.supplier) pricelistDrawAgain(); else pricelistHeard.in.drawn(text); },      // drawn for no supplier
      drawn: (text) => {
        const now = pricelistNow, before = now.facts, on = document.activeElement;
        now.facts = JSON.parse(text || '{}');
        if (before.asked === now.facts.asked && before.stamp !== now.facts.stamp) {      // another export was filed: a comparison with the one before it is an old one
          Object.assign(now, { again: 0, look: null });
          if (now.viewed || pricelistOut('view')) pricelistEnded();
        }
        if (before.asked === now.facts.asked && before.stored !== now.facts.stored) setTimeout(() => pricelistInSight(now.facts.supplier), 30);      // it went to the other group of the list
        pricelistMarked(now.wanted === null ? now.facts.supplier : now.wanted);
        if (now.row !== null && (on === document.body || on?.closest('#pricelist-suppliers'))) pricelistRow(now.row)?.focus({ preventScroll: true });
        pricelistEntered();
      },
      view: (table) => {
        const now = pricelistNow;
        if (pricelistOut('view')) return;                   // another answer was given while this comparison ran: the one with that answer comes behind it
        if (pricelistOld('view')) { pricelistEnded(); return; }
        now.touched = false;
        now.viewed = (table?.data || []).some((row) => row.some((cell) => cell !== '' && cell !== null)) ? 'compare' : '';
        if (!now.look) now.again = 0;                       // made again in another language: a step that the buyer has open stays open
        if (!now.viewed) now.look = null;
      },
      carried: (text) => {
        const { rows, same } = JSON.parse(text || '{}');
        if (pricelistOld('carried')) pricelistEnded(); else Object.assign(pricelistNow, { viewed: rows && same ? 'done' : '', again: 0, look: null });
        pricelistDrawAgain();
      },
      list: () => { pricelistNow.reopen = false; pricelistAsked('ready'); },
      asked: () => { pricelistNow.asks = true; },           // the questions are those of the list that is chosen, once its own answer is in too
      column: () => {                                       // the box of "Omrekenen naar een prijs per stuk" is ticked: compared again, as the buyer asked
        if (!pricelistNow.due) return;
        pricelistNow.due = false;
        carrierPressed('#pricelist-view');
      },
      filed: pricelistDrawAgain,
      language: () => {                                     // the page empties the comparison at the switch: it is made again in the new language
        const now = pricelistNow;
        if (now.viewed === 'compare') pricelistLooked();    // also behind an answer more than was counted
        if (now.look && now.wanted === null) now.look.due = true; else Object.assign(now, { viewed: '', look: null });
      },
      choices: () => {                                      // what the comparison offers to choose is drawn again: the ticks of before the switch come back
        const now = pricelistNow, { look } = now;
        if (pricelistOut('picked')) pricelistTicked();      // ticked before the choices of this comparison were in, which emptied them: set again
        else now.mine = { prices: [], tasks: [] };
        if (!look || look.due || look.given || now.viewed !== 'compare' || pricelistOut('view') || pricelistOld('view')) return;
        if (!document.getElementById('list-selection')) return;                          // nothing to choose is in the page yet; it is there, out of sight, while a step is opened again
        const { prices, tasks } = look;
        now.mine = { prices, tasks };
        look.given = Boolean((prices.length || tasks.length) && carrierFilled('#pricelist-ticked', JSON.stringify({ prices, tasks, turn: now.turn })));
        if (look.given) pricelistAsked('ticked'); else now.look = null;
      },
    },
    failed: { column: () => { pricelistNow.due = false; } },
  };
  document.addEventListener('pricelist-heard', (event) => {
    const [kind, name, value] = event.detail;
    if (kind === 'ask' && pricelistAnswers.includes(name)) pricelistAsked(name);
    if (kind === 'in') pricelistAnswered(name);
    if (kind === 'failed') delete pricelistNow.out[name];
    if (name === 'ticked' && pricelistNow.look?.given) pricelistNow.look = null;
    pricelistHeard[kind]?.[name]?.(value, event);
    setTimeout(pricelistSettled, 30);                       // once the page shows what came in
  });

  document.addEventListener('pointerdown', (event) => {
    const now = pricelistNow, on = event.target instanceof Element ? event.target : null;
    now.pressed = on?.closest('#pricelist-suppliers .ia-item')?.dataset.value ?? null;
    if (now.focus && !now.focus.contains(on)) now.focus = null;                          // the buyer went elsewhere: the focus is not brought back
    now.row = null;
  }, true);
  document.addEventListener('focusin', (event) => {
    const now = pricelistNow, on = event.target instanceof Element ? event.target : null;
    now.row = on?.closest('#pricelist-suppliers .ia-item')?.dataset.value ?? null;
    now.focus = on?.closest('#pricelist-work') ? on : null;
    now.asking = Boolean(on?.closest('#pricelist-remove-confirm'));
  });
  document.addEventListener('click', (event) => {
    const press = event.target instanceof Element ? event.target.closest('#pricelist-view-row button') : null, now = pricelistNow;
    if (!press || press.disabled) return;
    const name = pricelistPresses[press.id];
    if (name && pricelistMustWait(name)) {
      event.preventDefault();
      event.stopImmediatePropagation();
      now.held = press.id;
      if (name === 'view') now.look = null;                 // the comparison that the buyer asks for himself takes the place of the one of before the switch
      pricelistSettled();
    } else if (name) {
      if (pricelistOut(name)) return;                       // a second press while the first one runs
      pricelistAsked(name);
      if (name === 'view') { now.turn += 1; pricelistShown(); now.seen = true; if (now.look?.due) now.look.due = false; else now.look = null; }
      now.turns[name] = now.turn;
      setTimeout(pricelistShown);
    } else if (press.matches('.ia-item')) {                 // the row that the buyer saw when the pointer went down, also when the list was drawn in between
      const seen = event.detail && now.pressed !== null ? now.pressed : press.dataset.value;
      if (event.detail < 2 && pricelistRow(seen)) pricelistPicked(seen);
    } else if (press.dataset.act?.startsWith('pricelist-again:')) {
      now.again = Number(press.dataset.act.slice('pricelist-again:'.length));
      pricelistShown();
    } else if (press.dataset.act?.startsWith('pricelist-show:')) {                       // one group of the comparison
      const shown = press.closest('.lists-compare');
      shown.dataset.show = press.dataset.act.slice('pricelist-show:'.length);
      press.parentElement.querySelectorAll('button').forEach((one) => pricelistSet(one, 'aria-pressed', one === press ? 'true' : 'false'));
      shown.querySelector('.lists-frame').scrollTop = 0;
      pricelistTicks();
    } else if (press.dataset.act === 'pricelist-setup') carrierPressed('#pricelist-setup');
    else if (press.dataset.act === 'pricelist-more') { pricelistMore(!now.more); pricelistShown(); }
    else if (press.dataset.act === 'pricelist-open') { pricelistPicked(press.dataset.value); now.opens = press.dataset.value; pricelistSettled(); }
    else if (press.dataset.act === 'pricelist-day') carrierPressed('#pricelist-compare-day');
    else if (press.dataset.act === 'pricelist-remember') carrierPressed('#pricelist-remember');
    else if (press.dataset.act === 'pricelist-notices') {                                // the notices behind the first two
      const all = press.closest('.lists-notices'), open = all.getAttribute('data-all') !== 'yes', words = press.querySelector('span');
      if (open) press.dataset.more = words.textContent;
      pricelistSet(all, 'data-all', open ? 'yes' : '');
      pricelistSet(press, 'aria-expanded', open ? 'true' : 'false');
      pricelistWrite(words, open ? press.dataset.less : press.dataset.more);
    } else if (press.dataset.act === 'pricelist-per-piece') {                            // the tick under "Meer keuzes" and then "Bekijken", in one press
      const box = document.querySelector('#pricelist-per-piece input');
      if (box?.checked) carrierPressed('#pricelist-view'); else if (box) { now.due = true; box.click(); }
    } else if (press.dataset.act?.startsWith('pricelist-field:')) {                      // the field that puts it right, in step 2
      const field = pricelistField[press.dataset.act.slice('pricelist-field:'.length)];
      now.again = 2;
      if (!field.startsWith('column-')) pricelistMore(true);
      pricelistShown();
      setTimeout(() => document.querySelector('#pricelist-' + field + ' input, #pricelist-' + field + ' textarea')?.focus(), 60);
    } else if (press.matches('.lists-top [data-ia-go="invoeren"]')) {                     // the prices are on the list: that tab opens at this supplier's price list
      event.stopPropagation();
      orderSought(now.supplier, true);
    }
    else if (press.dataset.act === 'pricelist-cancel') {
      const from = now.again;
      now.again = 0;
      pricelistShown();
      document.querySelector('[data-act="pricelist-again:' + from + '"]')?.focus({ preventScroll: true });
    }
  }, true);
  document.addEventListener('change', (event) => {           // a tick box of the comparison, or the one in its head for the rows on screen
    const tick = event.target instanceof HTMLInputElement && event.target.closest('#pricelist-rows') ? event.target : null, now = pricelistNow;
    if (!tick) return;
    const boxes = pricelistBoxes(), on = tick.checked;
    (tick.closest('thead') ? pricelistSeen(boxes) : [tick]).forEach((box) => { box.checked = on; });
    const ticked = (kind) => boxes.filter((box) => box.checked && box.dataset[kind] !== undefined).map((box) => box.dataset[kind]);
    now.mine = { prices: ticked('pick'), tasks: ticked('task') };
    pricelistTicked();
    pricelistShown();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.isComposing || !(event.target instanceof HTMLInputElement) || !event.target.closest('#pricelist-search')) return;
    pricelistNow.typed = event.target.value;
    pricelistEntered();
  });
  document.addEventListener('input', (event) => {            // each character of the search, once the page library has it
    if (!(event.target instanceof Element) || !event.target.closest('#pricelist-search')) return;
    pricelistNow.typed = null;
    pricelistDrawAgain();
  });
  const pricelistGives = (event) => {                       // a file is given: its supplier is the one chosen at this moment
    const field = event.target instanceof Element ? event.target.closest('#pricelist-export, #pricelist-list') : null;
    if (field) pricelistNow.given[field.id.slice('pricelist-'.length)] = pricelistNow.supplier;
  };
  document.addEventListener('drop', pricelistGives, true);
  document.addEventListener('change', (event) => {
    const now = pricelistNow;
    if (event.target instanceof HTMLInputElement && event.target.type === 'file') pricelistGives(event);
    if (!(event.target instanceof HTMLInputElement) || !event.target.closest('.language-switch')) return;
    const asked = pricelistOut('view');
    if (asked || now.viewed === 'compare') pricelistLooked();
    if (!now.look) Object.assign(now, { viewed: '', again: now.again === 2 ? 0 : now.again });     // not made again: the server empties it
    if (now.look || !asked) now.turn += 1;                  // the reading of a pdf goes on: its table is shown in the language of its press
    pricelistAsked('language');
    pricelistShown();
  }, true);

  // "Bestanden": "Lijst vernieuwen" presses the page library's own button, and a file's case opens in "Beoordelen"
  const filesCaseOpened = (id) => {
    placeOpened('beoordelen');
    let tries = 0;
    const go = () => {
      const choice = document.querySelector('#review-case-list input[value="' + CSS.escape(id) + '"]');
      if (choice) choice.click();
      else if (tries++ < 100) setTimeout(go, 100);
    };
    go();
  };
  document.addEventListener('click', (event) => {
    const act = event.target instanceof Element ? event.target.closest('[data-act^="files-"]')?.dataset.act : null;
    if (act === 'files-refresh') carrierPressed('#files-refresh');
    else if (act) filesCaseOpened(act.slice('files-case:'.length));
  });
"""
