"""The style rules of the tab "Overzicht" (aid/review/overview_tab.py and the modules of its parts), which aid/review/look.py joins into
PAGE_CSS, on the parts of aid/review/layout.py: OVERVIEW_CSS the place of everything on the tab and the two lists of orders, FIGURES_CSS the
tables and lists of figures and the suggestions (aid/review/activity.py, supplier_figures.py and overview_habits.py draw their HTML), FIND_CSS
the cases that a search found and the case file (aid/review/finder.py, aid/review/dossier.py). The rules use the tokens of the page (--ia-*),
so that every look keeps its own colours.
"""

# The place of everything. The tab is a list and the work beside it (ia-view); the work holds the views (ia-ov-view), of which the one that the
# script wrote on the tab (data-view) is on screen. A view is a grid of one column: the title with its button, the line under it, a notice, the
# bar with a switch or fields, the line of the old orders, the table and the lines under it; what only holds pieces of it (display: contents)
# makes no box. The table is as high as its rows until it meets the end of the window, and then scrolls inside itself; nothing else on the tab
# scrolls. With an order open the message stands beside the table, from the bar down, over the whole height, behind one thin line.
OVERVIEW_CSS = """
#overview-side > .block, #overview-find { flex: none; }
#overview-find { position: relative; display: block; padding: 0 16px 4px; }
#overview-find-text { padding: 0; overflow: visible; background: none; border: 0; border-radius: 0; box-shadow: none; }
#overview-find-text input, #overview-find-text textarea { box-sizing: border-box; min-height: 36px; padding: 7px 40px 7px 11px; font-size: 14px; line-height: 20px; border: 1px solid var(--ia-control); border-radius: var(--ia-radius-m); }
#overview-find-text input:focus, #overview-find-text textarea:focus { border-color: var(--ia-ring); }
#overview-find-sign { position: absolute; z-index: 1; top: 2px; right: 18px; width: auto; }
.ia-ov-rows .ia-item { padding-top: 7px; padding-bottom: 7px; }
.ia-ov-rows .ia-item[hidden] { display: none; }
/* in a small window the rows are a row of buttons, whose ground and chosen button are drawn once --ia-ov-row is 100% */
.ia-ov-rows { background: linear-gradient(var(--ia-surface-2), var(--ia-surface-2)) 0 0 / var(--ia-ov-row, 0) 100% no-repeat; }
.ia-ov-rows .ia-item[aria-current="true"] { background: linear-gradient(var(--ia-surface), var(--ia-surface)) 0 0 / var(--ia-ov-row, 0) 100% no-repeat, linear-gradient(var(--ia-list-mark), var(--ia-list-mark)) 0 50% / 3px calc(100% - 2 * var(--ia-tab-in, 0px)) no-repeat, var(--ia-list-active); box-shadow: inset 0 0 0 var(--ia-ov-edge, 0px) var(--ia-control); }

#overview-work { position: relative; }
#overview-results, .ia-ov-through, .ia-ov-through > .html-container, .ia-ov-through > .html-container > div, .ia-ov-through .ia-both, .ia-ov, .ia-ov .ia-head, .ia-ov .ia-head-text { display: contents; }
#overview-activity, #overview-activity-fold, #overview-activity-fold > div:not(.wrap), #overview-activity-fold > div > .column, #overview-suppliers, #overview-suppliers-fold, #overview-suppliers-fold > div:not(.wrap), #overview-suppliers-fold > div > .column { box-sizing: border-box; width: 100%; height: 100%; min-height: 0; margin: 0; padding: 0; background: none; border: 0; border-radius: 0; box-shadow: none; }
#overview-activity-fold, #overview-suppliers-fold { width: calc(100% + 20px); margin: 0 -10px; padding: 0 10px; }      /* its page library frame cuts off what leaves it */
#overview-activity .ia-ov-view, #overview-suppliers .ia-ov-view { flex: 1 1 0; width: 100%; max-width: var(--ia-day-w); min-height: 0; }
#overview-activity-fold > .label-wrap, #overview-suppliers-fold > .label-wrap, #overview-all > .label-wrap { display: none; }
#overview-page[data-view]:not([data-view="open"]) #overview-view-open, #overview-page:not([data-view="changed"]) #overview-view-changed, #overview-page:not([data-view="habits"]) #overview-habits, #overview-page:not([data-view="activity"]) #overview-activity, #overview-page:not([data-view="suppliers"]) #overview-suppliers, #overview-page:not([data-view="found"]) #overview-found, #overview-page:not([data-view="case"]) #overview-case, #overview-page:not([data-view="found"]) #overview-results > .block { display: none; }
#overview-work > .ia-ov-view, #overview-results > .ia-ov-view { flex: 1 1 0; width: 100%; max-width: var(--ia-day-w); min-height: 0; }
.ia-ov-view { position: relative; display: grid; grid-template-columns: minmax(0, 1fr) auto; grid-template-rows: auto auto auto auto auto auto minmax(0, max-content) auto; grid-template-areas: "back back" "title acts" "line acts" "say say" "top top" "all all" "body body" "foot foot"; gap: 0 24px; align-content: start; }
.ia-ov-view:has(.ia-ov-card):not([data-show="left"]) { max-width: none; grid-template-columns: minmax(0, 1fr) var(--ia-panel-w); grid-template-rows: auto auto auto auto auto auto minmax(0, 1fr) auto; grid-template-areas: "back back" "title title" "line line" "say say" "top card" "all card" "body card" "foot card"; gap: 0 28px; }
.ia-ov-view[data-show="left"] .is-list, .ia-ov-view:not([data-show="left"]) .is-left, .ia-ov-view:not([data-show="left"]) > #overview-all { display: none; }
.ia-ov-view h2 { grid-area: title; min-width: 0; margin: 0; padding: 0; border: 0; font-size: 22px; line-height: 28px; font-weight: 600; letter-spacing: -.01em; color: var(--ia-ink); overflow-wrap: break-word; }
.ia-ov-view h2 > span:focus { outline: none; }
.ia-ov-view .ia-state { grid-area: line; margin: 4px 0 12px; }
.ia-ov-through > .wrap { grid-area: body; }

/* the answer of a press, in the place of the line; once the buyer goes on, the line is back (data-old), and an error is a notice that stays */
.ia-ov-view .block.ia-ov-note { grid-area: line; align-self: start; width: auto; max-height: none; margin: 4px 0 12px; padding: 0; overflow: visible; background: none; border: 0; box-shadow: none; }
.ia-ov-view .block.ia-ov-note:not([data-tone]), .ia-ov-view .block.ia-ov-note[data-old]:not([data-tone="problem"]), .block.ia-ov-told:not([data-tone]) { display: none; }
.block.ia-ov-note .prose p, .block.ia-ov-told .prose p { display: flex; align-items: flex-start; gap: 7px; max-width: none; margin: 0; font-size: 14px; line-height: 20px; overflow-wrap: break-word; }
.block.ia-ov-note .prose p::before, .block.ia-ov-told[data-tone="attention"] .prose p::before, .block.ia-ov-told[data-tone="problem"] .prose p::before, .ia-ov-habits .ia-state[class*="tone-"]::before, .ia-ov-said.refused::before { flex: none; box-sizing: border-box; width: 16px; height: 16px; margin-top: 2px; content: ""; background: var(--ia-muted); mask: var(--ia-sign-info) 50% 50% / contain no-repeat; }
.block.ia-ov-note[data-tone="done"] .prose p::before, .ia-ov-habits .ia-state.tone-done::before { background: var(--ia-done); mask-image: var(--ia-sign-done); }
.block.ia-ov-note[data-tone="attention"] .prose p::before, .block.ia-ov-told[data-tone="attention"] .prose p::before { background: var(--ia-attention); mask-image: var(--ia-sign-attention); }
.block.ia-ov-note[data-tone="problem"] .prose p::before, .block.ia-ov-told[data-tone="problem"] .prose p::before, .ia-ov-habits .ia-state.tone-problem::before, .ia-ov-said.refused::before { background: var(--ia-problem); mask-image: var(--ia-sign-problem); }
.ia-ov-view .block.ia-ov-note[data-tone="problem"] { grid-area: say; box-sizing: border-box; min-height: 40px; margin: 0 0 12px; padding: 10px 14px; background: var(--ia-problem-tint); border-radius: var(--ia-radius-m); }
.ia-ov-view:has(> .block.ia-ov-note[data-tone]:not([data-old]):not([data-tone="problem"])) .ia-state, .ia-ov-view:has(> .ia-ov-kept > .block.ia-ov-note[data-tone]:not([data-tone="problem"])) .ia-state { display: none; }
.ia-ov-failed { grid-area: body; display: flex; align-items: flex-start; gap: 8px; margin: 8px 0 0; padding: 10px 14px; font-size: 14px; line-height: 20px; color: var(--ia-ink); background: var(--ia-problem-tint); border-radius: var(--ia-radius-m); }
.ia-ov-failed .ia-icon { flex: none; width: 18px; height: 18px; margin-top: 1px; color: var(--ia-problem); }
.ia-ov-said { position: absolute; width: 1px; height: 1px; margin: 0; font-size: 0; line-height: 0; color: transparent; }
.ia-ov-said.refused { position: static; grid-area: say; display: flex; align-items: flex-start; gap: 7px; box-sizing: border-box; width: auto; height: auto; margin: 0 0 12px; padding: 10px 14px; font-size: 14px; line-height: 20px; color: var(--ia-ink); background: var(--ia-problem-tint); border-radius: var(--ia-radius-m); }
.ia-ov-view:has(> .block.ia-ov-note[data-tone="problem"]) .ia-ov-said.refused { display: none; }

/* the switch, and at its right the way to leave out the old orders */
.ia-ov-top { grid-area: top; display: flex; align-items: center; justify-content: space-between; gap: 8px 24px; min-height: 34px; margin: 0 0 6px; }

/* the line that leaves out the old orders, on the other side of the switch: a sentence with a date in it */
#overview-all { grid-area: all; width: auto; min-height: 46px; margin: 0 0 6px; padding: 8px 0 0; background: none; border: 0; box-shadow: none; }
#overview-all > div > .column { gap: 6px; }
#overview-all-row, #overview-all-said { align-items: center; flex-wrap: wrap; gap: 8px; font-size: 14px; line-height: 20px; }
#overview-all-row > .block, #overview-all-said > .block { flex: 0 1 auto; width: auto; min-width: 0; padding: 0; background: none; border: 0; box-shadow: none; }
#overview-all-row > button, #overview-all-day input, #overview-all-day textarea { min-height: 32px; }
#overview-all-row > button { padding: 5px 14px; }
#overview-all-day { width: 124px; }
#overview-all-said:not(:has(> .block.ia-ov-told[data-tone])):not(:has(> button)) { display: none; }
#overview-all-said > button { min-height: 28px; padding: 3px 0; }

/* a table, whose head stays while its rows scroll */
.ia-ov-frame, .ia-fig-scroll { grid-area: body; position: relative; min-height: 0; margin: 0 -10px; overflow: auto; scrollbar-width: thin; }
.ia-ov-table { margin: 0; }
.ia-ov-table th { white-space: nowrap; }
.ia-ov-table td { overflow-wrap: break-word; }
.ia-ov-table small, .ia-find small { display: block; font-size: 12px; line-height: 16px; color: var(--ia-muted); }
.ia-ov-table td.ia-ov-po { width: 1%; min-width: 128px; padding-right: 4px; font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
.ia-ov-table td.ia-ov-due, .ia-ov-table td.ia-ov-day { white-space: nowrap; }
.ia-ov-table td.ia-ov-due.tone-attention, .ia-ov-due.tone-attention small { color: var(--ia-attention); }
.ia-ov-due .ia-icon { display: inline-block; vertical-align: -3px; }
.ia-ov-table td.ia-ov-back { width: 1%; padding-top: 3px; padding-bottom: 3px; text-align: right; }
.ia-ov-quiet { color: var(--ia-muted); }
.ia-ov-open { display: inline-block; vertical-align: middle; min-height: 24px; margin: -2px 0; padding: 2px 0; font: inherit; font-weight: 600; text-align: left; color: var(--ia-ink); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
.ia-ov-open:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.ia-ov-view:has(.ia-ov-card):not([data-show="left"]) .ia-ov-gone { display: none; }
.ia-ov-table tbody tr { scroll-margin-top: 40px; }
.ia-ov-foot { grid-area: foot; padding: 10px 0 0; }
.ia-ov-foot p { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-ov-foot p + p { margin-top: 2px; }
.ia-ov-foot p.tone-attention, .ia-fig-blocks > .ia-fig-note.tone-attention { display: flex; align-items: flex-start; gap: 6px; color: var(--ia-attention); }
.ia-ov-foot p .ia-icon, .ia-fig-note > .ia-icon { flex: none; margin-top: 1px; }

/* the open order: its message and what can be noted of it */
.ia-ov-card { grid-area: card; position: relative; box-sizing: border-box; min-height: 0; margin: 0; padding: 0 2px 4px 28px; overflow: auto; font-size: 14px; line-height: 20px; color: var(--ia-ink); border-left-color: var(--ia-hair); scrollbar-width: thin; }
.ia-ov-card-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.ia-ov-card h3 { min-width: 0; margin: 0; font-size: 16px; line-height: 24px; font-weight: 600; color: var(--ia-ink); overflow-wrap: break-word; }
.ia-ov-card .ia-ov-card-head .ia-ov-close { flex: none; min-height: 28px; padding: 3px 0; }
.ia-ov-about { margin: 2px 0 12px; color: var(--ia-muted); overflow-wrap: break-word; }
.ia-ov-card .ia-ov-lang { width: max-content; max-width: 100%; }
.ia-ov-subject { margin: 12px 0 0; overflow-wrap: break-word; }
.ia-ov-subject-text { font-weight: 600; }
.ia-ov-text { margin: 8px 0 0; padding: 12px 14px; font-family: inherit; font-size: 14px; line-height: 20px; white-space: pre-wrap; overflow-wrap: break-word; color: var(--ia-ink); background: var(--ia-soft); border: 0; border-radius: var(--ia-radius-m); }
.ia-ov-card .ia-ov-actions { gap: 8px; margin-top: 12px; }
.ia-ov-actions .ia-icon-check { display: none; }
.ia-ov-actions .copied .ia-icon-check { display: block; }
.ia-ov-actions .copied:not(.is-primary) { color: var(--ia-done); }
.ia-ov-self { margin: 6px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-ov-noaddress, .ia-ov-toolong { display: flex; align-items: flex-start; gap: 7px; margin: 12px 0 0; }
.ia-ov-noaddress p, .ia-ov-toolong p { min-width: 0; margin: 0; overflow-wrap: break-word; }
.ia-ov-noaddress > .ia-icon, .ia-ov-toolong > .ia-icon { flex: none; margin-top: 2px; color: var(--ia-attention); }
.ia-ov-noaddress .ia-go { margin: -2px 0 -2px 6px; padding: 2px 0; }
.ia-ov-nothing { margin: 0; }
.ia-ov-done { display: flex; flex-wrap: wrap; gap: 0 4px; margin: 12px 0 0; padding: 6px 0 0; border-top: 1px solid var(--ia-hair); }
.ia-ov-done .ia-btn { margin-left: -6px; }
.ia-ov-done .ia-btn.is-quiet.ia-ov-button { padding-left: 6px; padding-right: 6px; }
.ia-ov-done .ia-btn + .ia-btn { margin-left: 0; }
.ia-ov-changes { max-height: 44vh; margin: 0; padding: 0; overflow: auto; scrollbar-width: thin; list-style: none; border-top: 1px solid var(--ia-hair); }
.ia-ov-changes li { padding: 7px 0; overflow-wrap: break-word; border-bottom: 1px solid var(--ia-hair); }
.ia-ov-changes + .ia-ov-nothing { margin-top: 12px; }
.ia-ov-sub { margin: 16px 0 8px; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
.ia-ov-fold { margin: 10px 0 0; }
.ia-ov-fold > summary { width: max-content; padding: 2px 0; font-weight: 600; color: var(--ia-ring); cursor: pointer; }
.ia-ov-fold > summary:hover { text-decoration: underline; }
.ia-ov-fold > .ia-ov-subject { margin-top: 6px; }

/* the bar of a view of figures and its button at the right of the title; the answer of a save with the file to download beside it */
.ia-ov-view .ia-ov-save { grid-area: acts; align-self: start; margin: 0 0 0 16px; }
.ia-ov-bar { grid-area: top; flex-wrap: wrap; align-items: center; gap: 8px; width: auto; min-height: 34px; margin: 0 0 6px; font-size: 14px; line-height: 20px; }
.ia-ov-kept { grid-area: line; flex-wrap: wrap; align-items: center; gap: 0 14px; width: auto; margin: 4px 0 12px; }
.ia-ov-kept:not(:has(> .block.ia-ov-note[data-tone])) { display: none; }
.ia-ov-kept:has(> .block.ia-ov-note[data-tone="problem"]) { grid-area: say; margin: 0; }
.ia-ov-view .ia-ov-kept > .block.ia-ov-note:not([data-tone="problem"]) { flex: 0 1 auto; min-width: 0; margin: 0; }
.ia-ov-kept > button { flex: none; }
.ia-ov-view button.ia-ov-word.secondary { min-height: 28px; padding: 3px 0; color: var(--ia-ring); background: none; border: 0; box-shadow: none; }
.ia-ov-view button.ia-ov-word.secondary:hover { background: none; text-decoration: underline; }
#overview-activity-more { margin-left: auto; }
@media (max-width: 1319.98px) {
  .ia-ov-view:has(.ia-ov-card):not([data-show="left"]) { column-gap: 22px; }
  .ia-ov-card { padding-left: 22px; }
}
@media (min-width: 1100px) {
  .ia-ov-card { border-left-width: 1px; }              /* beside the list only: a new look repeats the edges outside @media, which would win in a small window */
}
@media (max-width: 1099.98px) {
  #overview-page { height: 100%; grid-template-rows: auto minmax(0, 1fr); }
  #overview-side { flex-direction: row; flex-wrap: wrap; align-items: center; gap: 8px 12px; max-height: none; padding: 10px 14px 10px 20px; overflow: visible; }
  #overview-side-head { order: 3; width: auto; margin-left: auto; }
  #overview-side .ia-list-head { min-height: 0; padding: 0; }
  #overview-side h2 { position: absolute; width: 1px; height: 1px; font-size: 0; line-height: 0; color: transparent; }
  #overview-find { order: 2; flex: 1 1 130px; width: 130px; min-width: 0; max-width: 240px; padding: 0; }
  #overview-find-sign { right: 2px; }
  #overview-side > #overview-rows { order: 1; flex: 1 0 100%; width: auto; min-width: 0; max-width: 100%; }
  .ia-ov-rows { --ia-ov-row: 100%; --ia-ov-edge: 1px; display: flex; flex-wrap: wrap; width: fit-content; gap: 2px; padding: 2px; border-radius: var(--ia-radius-s); }
  .ia-ov-rows .ia-group { display: none; }
  .ia-ov-rows .ia-item { width: auto; min-height: 30px; margin: 0; padding: 4px 10px; border-radius: var(--ia-radius-s); }
  .ia-ov-rows .ia-item-a { gap: 6px; white-space: nowrap; }
  .ia-ov-rows .ia-item-a > span:first-child { font-weight: 400; }
  .ia-ov-rows .ia-item-a > span:empty { display: none; }
  .ia-ov-rows .ia-item-b { position: absolute; width: 1px; height: 1px; font-size: 0; line-height: 0; color: transparent; }
  #overview-work { padding: 14px 20px 18px; overflow: auto; }
  #overview-work > .ia-ov-view:has(.ia-ov-card):not([data-show="left"]) { flex: none; grid-template-columns: minmax(0, 1fr); grid-template-rows: auto; grid-template-areas: "back" "title" "line" "say" "top" "all" "card" "body" "foot"; }
  .ia-ov-view:has(.ia-ov-card):not([data-show="left"]) .ia-ov-frame { max-height: 72vh; }
  .ia-ov-card { max-width: 640px; min-height: auto; margin: 6px 0 14px; padding: 0 0 12px; overflow: visible; border-bottom: 1px solid var(--ia-hair); }
}
@media (max-width: 799.98px) {
  #overview-side { gap: 4px 2px; }
  #overview-side > #overview-rows, #overview-rows > .html-container, #overview-rows > .html-container > div, .ia-ov-rows { display: contents; }
  .ia-ov-rows .ia-item { order: 1; padding: 4px 9px; }
  #overview-find { max-width: 200px; margin-left: 8px; }
  #overview-work > .ia-ov-view, #overview-results > .ia-ov-view { flex: none; grid-template-rows: auto; }
  #overview-activity, #overview-suppliers, #overview-activity-fold, #overview-suppliers-fold, #overview-activity-fold > div:not(.wrap), #overview-suppliers-fold > div:not(.wrap), #overview-activity-fold > div > .column, #overview-suppliers-fold > div > .column { flex: none; height: auto; }
  #overview-activity .ia-ov-view, #overview-suppliers .ia-ov-view { flex: none; grid-template-rows: auto; }
  .ia-ov-view .ia-ov-frame, .ia-ov-view .ia-fig-scroll { max-height: 72vh; }
  .ia-ov-view h2, .ia-ov-view .ia-head-text > h2 { font-size: 18px; line-height: 24px; }
  .ia-ov-table th { padding-left: 6px; padding-right: 6px; }
  .ia-ov-table td { padding-left: 6px; padding-right: 6px; }
  .ia-ov-table td.ia-ov-po { min-width: 100px; }
}
@media (forced-colors: active) {
  .ia-ov-rows .ia-item[aria-current="true"] { forced-color-adjust: none; color: HighlightText; background: Highlight; }
  .block.ia-ov-note .prose p::before, .block.ia-ov-told .prose p::before, .ia-ov-habits .ia-state::before, .ia-ov-said.refused::before { forced-color-adjust: none; background: CanvasText; }
}
"""

# The figures: a table of numbers whose head stays in view, its numbers right-aligned in figures of one width, a zero fainter than a count; the two
# lists of reasons beside each other under it, one line to a reason with its number at the right; the figures of one supplier, two lines to an
# ordinary row, with a quiet word beside the number of orders of a supplier with fewer than five and the line under the table that says what
# it means; and the suggestions of a rule, each a sentence with the buyer's two buttons under it, apart by one thin line.
FIGURES_CSS = """
.ia-fig, .ia-ov-through .ia-fig { display: contents; }
.ia-fig-table { margin: 0; font-variant-numeric: tabular-nums; }
.ia-table.ia-fig-table th, .ia-table.ia-fig-table td { padding: 5px 10px; }
.ia-table.ia-fig-table thead th { min-width: 80px; vertical-align: bottom; }
.ia-table.ia-fig-table tbody th { position: static; font-size: 14px; line-height: 20px; font-weight: 600; font-variant-numeric: normal; white-space: nowrap; color: var(--ia-ink); background: none; border-bottom: 1px solid var(--ia-hair); box-shadow: none; }
.ia-table.ia-fig-table th.ia-r, .ia-table.ia-fig-table td.ia-r { text-align: right; }
.ia-table.ia-fig-table td.ia-zero { color: var(--ia-muted); }
.ia-fig-blocks { grid-area: foot; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 0 40px; margin: 0; padding: 14px 0 0; }
.ia-fig-block h4 { margin: 0 0 4px; font-size: 13px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
.ia-fig-block ul { margin: 0; padding: 0; list-style: none; }
.ia-fig-block li { display: flex; justify-content: space-between; gap: 12px; padding: 2px 0; font-size: 13px; line-height: 20px; color: var(--ia-ink); }
.ia-fig-label { min-width: 0; overflow-wrap: break-word; }
.ia-fig-count { flex: none; font-weight: 600; font-variant-numeric: tabular-nums; }
.ia-fig-block p { margin: 0; font-size: 13px; line-height: 20px; color: var(--ia-muted); }
p.ia-fig-none { grid-area: body; margin: 8px 0 0; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
.ia-table.ia-fig-sup td, .ia-table.ia-fig-sup tbody th { padding: 7px 10px; vertical-align: top; }
.ia-table.ia-fig-sup tbody th { white-space: normal; overflow-wrap: break-word; }
.ia-fig-line { white-space: nowrap; }
.ia-fig-sup td:nth-child(5) > .ia-fig-line { white-space: normal; }      /* a price without a quantity: the one long line, which pushed the last column out of view */
.ia-fig-line:first-child { font-weight: 600; }
.ia-fig-line + .ia-fig-line { font-size: 13px; line-height: 18px; font-weight: 400; color: var(--ia-muted); }
.ia-fig-few { font-size: 13px; font-weight: 400; color: var(--ia-muted); white-space: nowrap; }
.ia-fig-blocks > .ia-fig-note { grid-column: 1 / -1; margin: 0 0 8px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-fig-nowrap { white-space: nowrap; }
#overview-activity:has(#overview-activity-by label:first-child.selected) .is-month, #overview-activity:has(#overview-activity-by label:last-child.selected) .is-week { display: none; }
.ia-ov-view:has(.ia-fig-blocks) { grid-template-rows: auto auto auto auto auto auto minmax(120px, max-content) auto; }
#overview-suppliers-from > .container, #overview-suppliers-to > .container { display: flex; align-items: center; gap: 8px; }
#overview-suppliers-from [data-testid="block-info"], #overview-suppliers-to [data-testid="block-info"] { position: static; width: auto; height: auto; font-size: 14px; line-height: 20px; font-weight: 400; white-space: nowrap; color: var(--ia-ink); }
#overview-suppliers-from input, #overview-suppliers-to input, #overview-suppliers-from textarea, #overview-suppliers-to textarea { width: 104px; }
#overview-suppliers-supplier { width: 220px; }
#overview-suppliers-supplier .wrap-inner { min-height: 30px; padding: 0 4px 0 0; }
#overview-suppliers-supplier input { min-height: 30px; margin: 0; outline: none; }
#overview-suppliers-row > button { min-height: 32px; padding: 5px 14px; }
.ia-ov-habits .ia-state { max-width: 740px; }
.ia-ov-habits .ia-state[class*="tone-"] { color: var(--ia-ink); }
.ia-fig-habit-list { grid-area: body; min-height: 0; max-width: 740px; margin: 0; padding: 0; overflow: auto; list-style: none; border-top: 1px solid var(--ia-hair); scrollbar-width: thin; }
.ia-fig-habit { padding: 16px 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); overflow-wrap: break-word; border-bottom: 1px solid var(--ia-hair); }
.ia-fig-habit p { margin: 0 0 10px; }
.ia-fig-habit .ia-end { margin: 0; }
@media (max-width: 799.98px) {
  .ia-fig-blocks { grid-template-columns: minmax(0, 1fr); gap: 12px; }
  #overview-suppliers-supplier { width: 156px; }
}
"""

# Find a case again: the period and the table of the cases found, and the file of one case, its facts at the left and its documents beside them
# over the whole height.
FIND_CSS = """
.ia-ov-view > .form:has(> #overview-find-period) { display: contents; }
#overview-find-period { grid-area: top; justify-self: start; min-height: 36px; margin-bottom: 5px; }
.ia-find { margin: 0; table-layout: fixed; }
.ia-find th:nth-child(1) { width: 132px; }
.ia-find th:nth-child(2) { width: 27%; }
.ia-find th:nth-child(3) { width: 98px; }
.ia-find th:nth-child(5) { width: 190px; }
.ia-find td { overflow-wrap: break-word; }
.ia-find-order { font-variant-numeric: tabular-nums; }
.ia-find-day { white-space: nowrap; }

#overview-case { max-width: none; grid-template-columns: var(--ia-panel-w) minmax(0, 1fr) auto; grid-template-rows: auto auto auto auto minmax(0, 1fr); grid-template-areas: "back back back" "title title acts" "line line acts" "say say say" "body papers papers"; gap: 0 28px; }
#overview-case-back { grid-area: back; justify-self: start; width: auto; }
#overview-page:not([data-from]) #overview-case-back [data-ia-go], #overview-page[data-from] #overview-case-back [data-act] { display: none; }      /* back to where the case was opened */
#overview-case-open { grid-area: acts; align-self: start; }
#overview-case-papers { grid-area: papers; gap: 8px; min-width: 0; min-height: 0; }
#overview-case-papers > button { flex: none; }
#overview-case-pages { flex: 1 1 0; min-height: 0; background: var(--ia-soft); border: 0; border-radius: var(--ia-radius-m); box-shadow: none; }
#overview-case-pages .grid-wrap { padding: 14px; background: none; border-radius: 0; scrollbar-width: thin; }
#overview-case-pages .grid-container { grid-template-columns: minmax(0, 1fr); grid-template-rows: none; grid-auto-rows: auto; gap: 14px; max-width: 824px; margin: 0 auto; padding: 0; }
#overview-case-pages .thumbnail-lg { width: 100%; height: auto; min-height: 200px; aspect-ratio: auto; background: var(--ia-surface); border: 1px solid var(--ia-hair); border-radius: 0; box-shadow: none; }
#overview-case-pages .thumbnail-lg > img { width: 100%; height: auto; object-fit: contain; }
.ia-ov-case, .ia-ov-case > .ia-dossier { display: contents; }
.ia-dossier-parts { grid-area: body; min-height: 0; padding: 0 10px 8px 0; overflow: auto; font-size: 14px; line-height: 20px; color: var(--ia-ink); overflow-wrap: break-word; scrollbar-width: thin; }
.ia-dossier-lead { margin: 0 0 12px; }
.ia-dossier-part { margin: 0; padding: 10px 0 4px; border-top: 1px solid var(--ia-hair); }
.ia-dossier-part h3 { margin: 0 0 4px; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
.ia-dossier-part p { margin: 0 0 8px; }
.ia-dossier-list { margin: 0 0 8px; padding-left: 18px; }
.ia-dossier-list li { margin: 0 0 6px; }
.ia-dossier-list .ia-dossier-list { margin: 4px 0 0; }
.ia-dossier-list .ia-dossier-list li { margin: 0 0 2px; }
.ia-dossier-reply { margin: 0 0 8px; padding: 10px 14px; white-space: pre-wrap; overflow-wrap: break-word; background: var(--ia-soft); border-radius: var(--ia-radius-m); }
.ia-nowrap { white-space: nowrap; }
.ia-dossier-part p.ia-dossier-unreadable, p.ia-dossier-unreadable { grid-area: body; align-self: start; margin: 0 0 8px; padding: 8px 14px; color: var(--ia-ink); background: var(--ia-soft); border-radius: var(--ia-radius-m); }
@media (max-width: 1099.98px) {
  #overview-case { grid-template-columns: minmax(0, 1fr) auto; grid-template-rows: auto; grid-template-areas: "back back" "title acts" "line acts" "say say" "body body" "papers papers"; }
  .ia-dossier-parts { min-height: auto; max-width: 640px; overflow: visible; }      /* as high as its text: the documents stand under it */
  #overview-case-papers:has(> #overview-case-pages) { height: 80vh; }      /* the pane fills it: the page library gives it 100% as its height */
}
@media (max-width: 799.98px) {
  .ia-find th:nth-child(1) { width: 92px; }
  .ia-find th:nth-child(2) { width: 22%; }
  .ia-find th:nth-child(5) { width: 124px; }
}
"""
