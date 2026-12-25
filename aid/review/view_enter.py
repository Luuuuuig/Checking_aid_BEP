"""The layout of "In Exact invoeren" and the tasks of a price list (round 3 of the redesign, design of 22 December
2026, section 8), on the parts of aid/review/layout.py. CSS holds its style rules, on the style variables --ia-* only,
and JS its script, which runs inside the one function of PAGE_JS; aid/review/look.py joins both into the page."""
import json
import re

from aid.review.i18n import STRINGS

# The answers of a press by what they are, each by the longest piece of its text without a value in it, in both languages: an error, and a
# write into Exact that did not end well, and a row that was not noted, which stay in view as a notice, and what was done, which gets a check. Any other answer says
# something to know. Both of these give their place back to the line under the title as soon as the buyer goes on.
_ANSWERS = {"problem": ("settings_failed", "hand_list_changed", "hand_exact_stop:", "hand_exact_not_made_", "hand_exact_unmarked_",
                        "hand_exact_unsure_one", "hand_exact_unsure_many"),
            "attention": ("hand_missed_entered", "hand_missed_dropped", "blk_steps_not_dropped"),
            "done": ("hand_entered_one", "hand_entered_many", "hand_dropped_one", "hand_dropped_many", "hand_reopened", "hand_exact_written_",
                     "blk_steps_done_", "blk_undone_", "pricelist_dropped_note")}


def pieces(starts: tuple[str, ...]) -> list[str]:
    """What the page's script knows the answers by whose keys begin so: the longest piece of each without a value in it, in both languages."""
    return sorted({max(re.split(r"\{[^}]*\}", text), key=len).strip() for strings in STRINGS.values() for key, text in strings.items() if key.startswith(starts)})


ANSWERS = {tone: pieces(starts) for tone, starts in _ANSWERS.items()}

# The work is one grid for every view: the title at the left with the buttons at the right; under the title one line, which says what to
# do and in the test mode that it is for the test Exact, and under the buttons what was copied; then what cannot be read, the table, and
# the changes that came in. The table takes the height it needs, or that is left, and then scrolls in it. The answer of a press stands in
# the place of the line, and the changes that came in under the table, so that no row moves under the pointer; an error has a place of
# its own above the table (data-said, which the script writes on the two notes). What only holds other parts gives them to the grid
# (display: contents). The script writes the view on screen on #hand-page (data-view); until it does, the first view is on screen. With a
# route into Exact there is a third button, and in a narrow window there is little width: the buttons then take a line of their own.
# The open and the handled changes are drawn as rows of one grid each, with the same columns, so that a change stands in the same place
# in both, and the row of an order or a price list can stay in view as long as its own changes are: in a table drawn as a table it
# would stay to the end of it. The tick boxes are drawn as the page library draws its own (--checkbox-*), with a dash where a part of a
# group is ticked.
CSS = """
/* the list of views; on half a screen it is a row of buttons, whose ground and chosen button are drawn once --ia-enter-row is 100% */
.ia-enter-views { background: linear-gradient(var(--ia-surface-2), var(--ia-surface-2)) 0 0 / var(--ia-enter-row, 0) 100% no-repeat; }
.ia-enter-views .ia-item { padding-top: 7px; padding-bottom: 7px; }
.ia-enter-views .ia-item[aria-current="true"] { background: linear-gradient(var(--ia-surface), var(--ia-surface)) 0 0 / var(--ia-enter-row, 0) 100% no-repeat, linear-gradient(var(--ia-list-mark), var(--ia-list-mark)) 0 50% / 3px calc(100% - 2 * var(--ia-tab-in, 0px)) no-repeat, var(--ia-list-active); box-shadow: inset 0 0 0 var(--ia-enter-edge, 0px) var(--ia-control); }
.ia-enter-views .ia-item-b { gap: 0; }

/* the work. The rows of the answers are as high as what they say (max-content): gradio lets an answer scroll, and an auto row would then give
   way to the table in a low window, with the answer over the buttons */
#hand-work { --ia-enter-first: 32px; display: grid; grid-template-columns: auto minmax(0, 1fr) auto; grid-template-rows: var(--ia-enter-first) max-content auto max-content minmax(0, max-content) auto; grid-template-areas: "title find acts" "line line said" "notices notices notices" "answer answer answer" "body body body" "new new again"; gap: 0 24px; align-content: start; padding: 18px max(40px, calc(100% - var(--ia-day-w) - 40px)) 20px 40px; }
#hand-titles, #hand-titles > .html-container, #hand-titles > .html-container > div, .ia-enter-heads, .ia-enter-head .ia-head, .ia-enter-head .ia-head-text, #hand-head, #hand-head > .column, #hand-actions, #hand-lower, #hand-lower > .column, #hand-pricelists, #price-todo { display: contents; }
.ia-enter-head h2 { grid-area: title; }
.ia-enter-head .ia-state { grid-area: line; flex-wrap: wrap; margin: 0 0 12px; }
.ia-enter-head .ia-state:has(> .ia-icon) { flex-wrap: nowrap; }                       /* a sign stays beside its words */
.ia-enter-head .ia-state > .ia-go, .ia-enter-nothing > .ia-go { margin-top: -2px; margin-bottom: -2px; padding: 2px 0; font-size: 13px; }
.ia-enter-nothing { grid-area: line; margin: 0 0 12px; }
.ia-enter-notices { grid-area: notices; }
.ia-enter-notices:not(:empty) { margin-bottom: 12px; }
#hand-work:has(:is(#hand-note.is-long, #hand-pricelist-download-note)[data-said="new"]) .ia-enter-notices:not(:empty) { margin-top: 6px; }
#hand-work:has(#hand-table table) .ia-enter-nothing { display: none; }
#hand-work:not(:has(#hand-table table)) .ia-enter-head:has(.ia-enter-nothing) .ia-state { display: none; }
#hand-actions > .row, #price-todo-buttons { grid-area: acts; flex-wrap: nowrap; justify-self: end; align-self: start; gap: 10px; width: auto; }
#hand-actions > .row > button { flex: none; min-width: 160px; font-variant-numeric: tabular-nums; }
#hand-actions > .row > button:nth-last-of-type(2) { min-width: 186px; }
#price-todo-done { min-width: 176px; font-variant-numeric: tabular-nums; }
#hand-copy { grid-area: said; min-height: 18px; margin-top: 5px; }
#hand-copy-said { width: 0; min-width: 100%; margin: 0; font-size: 13px; line-height: 18px; text-align: right; overflow-wrap: break-word; color: var(--ia-muted); }
#hand-copy-said:not(.refused) { overflow: clip; white-space: nowrap; text-overflow: ellipsis; }      /* a path is longer: no row moves under the pointer */
#hand-copy-said.refused { color: var(--ia-problem); }

/* the answer of a press, in the place of the line; once the buyer goes on, the line is back (is "old"), and an error is a notice that stays */
#hand-note, #hand-done-note { grid-area: line; align-self: start; max-height: none; margin: 0; padding: 0; border-radius: 0; overflow: visible; }
#hand-note[data-said="new"], #hand-done-note[data-said="new"] { margin-bottom: 12px; }
#hand-note p, #hand-done-note p, #price-todo-summary p { max-width: none; margin: 0; font-size: 14px; line-height: 20px; }
#hand-note[data-said="new"] p, #hand-done-note[data-said="new"] p { gap: 5px; }
#hand-note p::before, #hand-done-note p::before { margin-top: 1px; }
/* a long answer, as that of "Oude waarde op de lijst", which names the row the list now holds: its two lines are as high as the line and
   the space under it */
#hand-note.is-long, #hand-done-note.is-long { min-height: 32px; margin-bottom: 0; }
#hand-note.is-long p, #hand-done-note.is-long p { font-size: 13px; line-height: 16px; }
#hand-note.is-long p::before, #hand-done-note.is-long p::before { margin-top: -1px; }
#hand-note[data-said="old"] > *, #hand-done-note[data-said="old"] > * { display: none; }
#hand-work:has(#hand-note[data-said="new"]) .ia-enter-head[data-view="open"] .ia-state { display: none; }
#hand-work:has(#hand-done-note[data-said="new"]) .ia-enter-head[data-view="done"] .ia-state { display: none; }
#hand-work:has(#hand-note[data-said="new"]) .ia-enter-nothing { grid-area: body; }
#hand-note[data-said="problem"], #hand-done-note[data-said="problem"], #hand-note[data-said="attention"], #hand-done-note[data-said="attention"], #price-todo-summary { grid-area: answer; box-sizing: border-box; min-height: 40px; margin: 0 0 12px; padding: 10px 14px; background: var(--ia-problem-tint); border: 0; border-radius: var(--ia-radius-m); }
/* rows that were not noted: what was noted first, behind a check, and then a sentence for each row, which scroll when there are many */
#hand-note[data-said="attention"], #hand-done-note[data-said="attention"] { max-height: 116px; overflow: auto; scrollbar-width: thin; background: var(--ia-attention-tint); }
#hand-note[data-said="attention"] p + p { margin-top: 4px; }
#hand-note.is-part p:first-child:not(:last-child)::before { background: var(--ia-done); mask-image: var(--ia-sign-done); }
/* where the file with the prices of a price list stands, once the buyer asked for it */
#hand-pricelist-download-note { grid-area: line; align-self: start; min-height: 32px; max-height: none; margin: 0; padding: 0; border-radius: 0; overflow: visible; }
#hand-pricelist-download-note p { max-width: none; margin: 0; font-size: 13px; line-height: 16px; overflow-wrap: break-word; color: var(--ia-muted); }
#hand-pricelist-download-note:not([data-said="new"]) { display: none; }
#hand-work:has(#hand-pricelist-download-note[data-said="new"]) .ia-enter-head[data-view="open"] .ia-state { display: none; }
#hand-work:has(#price-todo-table table) #price-todo-summary { display: none; }

/* the changes that came in since the list was read, under the table, with the press that reads it again */
#hand-new { grid-area: new; grid-column-end: -1; box-sizing: border-box; min-height: 48px; margin: 12px 0 0; padding: 14px 190px 14px 14px; background: var(--ia-soft); border: 0; border-radius: var(--ia-radius-m); }
#hand-new p { max-width: none; margin: 0; font-size: 14px; line-height: 20px; }
#hand-head > .column > button { grid-area: again; z-index: 1; justify-self: end; align-self: center; margin: 12px 6px 0 0; }
#hand-work:not(:has(#hand-new)) #hand-head > .column > button { display: none; }

#price-todo-done:not(:disabled) { color: var(--ia-on-accent); background: var(--ia-accent); border-color: var(--ia-accent); }
#price-todo-done:not(:disabled):hover { background: var(--ia-accent-hover); }
#hand-table, #hand-confirmations-table, #hand-done-table, #price-todo-table { grid-area: body; width: auto; min-width: 0; min-height: 0; margin: 0 -10px; }
#hand-table > .html-container, #hand-confirmations-table > .html-container, #hand-done-table > .html-container, #price-todo-table > .html-container, :has(> .ia-enter-frame) { height: 100%; }
#hand-work:has(#hand-actions > .row > button:nth-of-type(5)) #hand-actions > .row { justify-self: start; margin-bottom: 12px; }
#hand-work:has(#hand-actions > .row > button:nth-of-type(5)) { grid-template-columns: auto minmax(0, 1fr); grid-template-rows: var(--ia-enter-first) max-content auto auto max-content minmax(0, max-content) auto; grid-template-areas: "title find" "line line" "acts said" "notices notices" "answer answer" "body body" "new again"; }
#hand-work:has(#hand-actions > .row > button:nth-of-type(5)) :is(#hand-note.is-long, #hand-pricelist-download-note)[data-said="new"] { margin-bottom: 6px; }

/* one view at a time; where a view has no buttons, what was copied takes the room beside its title */
.ia-enter-head { display: none; }
.ia-enter-head .ia-acts { grid-area: acts; align-self: start; }
#hand-page:not([data-view]) .ia-enter-head[data-view="open"], #hand-page[data-view="open"] .ia-enter-head[data-view="open"], #hand-page[data-view="attach"] .ia-enter-head[data-view="attach"], #hand-page[data-view="done"] .ia-enter-head[data-view="done"], #hand-page[data-view="tasks"] .ia-enter-head[data-view="tasks"] { display: contents; }
#hand-page[data-view]:not([data-view="open"]) #hand-actions > .row, #hand-page[data-view]:not([data-view="open"]) #hand-note, #hand-page[data-view]:not([data-view="open"]) #hand-new, #hand-page[data-view]:not([data-view="open"]) #hand-head > .column > button, #hand-page[data-view]:not([data-view="open"]) #hand-table, #hand-page[data-view]:not([data-view="open"]) #hand-pricelists { display: none; }
#hand-page:not([data-view="attach"]) #hand-confirmations-table, #hand-page:not([data-view="done"]) #hand-done-note, #hand-page:not([data-view="done"]) #hand-done-table, #hand-page:not([data-view="tasks"]) #price-todo > *, #hand-page:not([data-view="tasks"]) #price-todo-table, #hand-page[data-view="done"] #hand-copy { display: none; }
#hand-page[data-view="attach"] #hand-copy { grid-area: title / said / line / said; align-self: end; margin: 0 0 12px; }
#hand-page[data-view="attach"] #hand-copy-said { width: 340px; min-width: 0; }

/* the tables; a frame holds the words for a screen reader too, which else make the work longer than the window */
#hand-done-table[data-busy] { opacity: 0.6; pointer-events: none; }
.ia-enter-frame { position: relative; height: 100%; overflow: auto; scrollbar-width: thin; }
.ia-enter-table { margin: 0; }
.ia-enter-table .ia-enter-box { width: 42px; padding-right: 0; }
.ia-enter-table thead .ia-enter-box { padding-top: 6px; padding-bottom: 6px; }
.ia-enter-box > label { position: relative; display: grid; align-items: center; width: 24px; height: 24px; margin: -1px 0; cursor: pointer; }
.ia-enter-box input[type="checkbox"] { appearance: none; box-sizing: border-box; width: 18px; height: 18px; margin: 0; background: var(--checkbox-background-color) 50% 50% / contain no-repeat; border: 1px solid var(--checkbox-border-color); border-radius: var(--checkbox-border-radius); cursor: pointer; }
.ia-enter-box input[type="checkbox"]:hover { border-color: var(--checkbox-border-color-hover); }
.ia-enter-box input[type="checkbox"]:checked { background-color: var(--checkbox-background-color-selected); background-image: var(--checkbox-check); border-color: var(--checkbox-border-color-selected); }
.ia-enter-box input[type="checkbox"]:indeterminate { background: linear-gradient(var(--ia-on-accent), var(--ia-on-accent)) 50% 50% / 8px 2px no-repeat var(--checkbox-background-color-selected); border-color: var(--checkbox-border-color-selected); }
.ia-enter-box input[type="checkbox"]:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.ia-enter-table .ia-enter-old { text-align: right; font-variant-numeric: tabular-nums; }
.ia-enter-table td.ia-enter-new, .ia-enter-table td.ia-enter-old { text-wrap: balance; }
.ia-enter-table td.ia-enter-old { color: var(--ia-muted); }
.ia-enter-table .ia-enter-arrow { padding-left: 0; padding-right: 0; text-align: center; color: var(--ia-muted); }
.ia-enter-arrow .ia-icon { display: inline-block; vertical-align: -3px; }
.ia-enter-table td.ia-enter-new, .ia-enter-table td.ia-enter-order { font-weight: 600; font-variant-numeric: tabular-nums; }
.is-tasks td.ia-enter-new { font-variant-numeric: normal; }
.ia-enter-table .ia-enter-muted { font-weight: 400; color: var(--ia-muted); }
.ia-enter-table tbody input, .ia-enter-table tbody button { scroll-margin-top: 100px; }
.ia-enter-table small { display: block; font-size: 12px; line-height: 16px; font-weight: 400; color: var(--ia-muted); }
.ia-enter-day, .ia-enter-whole { white-space: nowrap; }
.ia-enter-day { font-variant-numeric: normal; }                             /* the strokes of a date are as wide as a figure among figures of one width */
.ia-enter-whole.is-long { display: inline-block; max-width: 100%; white-space: normal; overflow-wrap: break-word; }
.ia-enter-copy { position: relative; display: inline-grid; place-items: center; width: 28px; height: 28px; margin: -4px 0 -4px 1px; padding: 0; vertical-align: middle; color: var(--ia-muted); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
.ia-enter-copy .ia-icon { grid-area: 1 / 1; width: 16px; height: 16px; }
.ia-enter-copy:hover { color: var(--ia-ink); background: var(--ia-surface-2); }
.ia-enter-copy:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: -2px; }
.ia-enter-copy .ia-icon-check, .ia-enter-copy.copied .ia-icon-copy { visibility: hidden; }
.ia-enter-copy.copied .ia-icon-check { visibility: visible; color: var(--ia-done); }
.ia-enter-warned { display: flex; align-items: flex-start; gap: 6px; }
.ia-enter-warned > .ia-icon { flex: none; margin-top: 1px; color: var(--ia-attention); }

/* the open and the handled changes: one grid of columns for both, a row of which is a row of the table; the widths hold with the scroll bar
   of a long list as well, which takes 11 px of them */
.is-changes, .is-changes thead, .is-changes tbody, .is-done, .is-done thead, .is-done tbody { display: block; margin: 0; padding: 0; }
.is-changes tr, .is-done tr { display: grid; grid-template-columns: 38px var(--ia-enter-order, 128px) minmax(120px, 226px) 116px 104px 26px minmax(150px, 1fr); align-items: start; margin: 0; padding: 0; border-bottom: 1px solid var(--ia-hair); }
.is-changes thead, .is-done thead { position: sticky; top: 0; z-index: 2; }
.is-changes thead tr, .is-done thead tr { align-items: stretch; border-bottom: 0; }
.is-changes tr > *, .is-done tr > * { box-sizing: border-box; width: auto; min-width: 0; margin: 0; overflow-wrap: break-word; }
.is-changes td, .is-done td { padding: 6px 10px 5px; border-bottom: 0; }
.is-changes .is-group { position: sticky; top: 34px; z-index: 1; background: var(--ia-soft); }
.is-changes .is-group td:last-child { grid-column: 2 / -1; padding-top: 8px; padding-bottom: 8px; }
.is-changes .is-group .ia-enter-box { padding-top: 8px; }
.ia-enter-above { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 10px; }
.ia-enter-above > .ia-enter-end { margin: -2px 0 -2px auto; padding: 2px 0; font-size: 13px; line-height: 20px; }
.ia-enter-above > span.ia-enter-end { font-weight: 400; color: var(--ia-muted); }
.ia-enter-hint { margin-top: 2px; font-size: 13px; line-height: 18px; font-weight: 400; }
.is-changes td:nth-child(3), .is-done td:nth-child(3), .is-changes td:nth-child(4), .is-done td:nth-child(4), .is-changes td:nth-child(7), .is-done td:nth-child(7) { padding-right: 4px; }
.is-changes td:nth-child(3) .ia-enter-copy { margin-right: -8px; }
.is-changes tr.ia-enter-row:has(+ .ia-enter-note) { border-bottom: 0; }
.is-changes .ia-enter-note td { padding-top: 0; font-size: 13px; line-height: 18px; }
.is-changes .ia-enter-note td:last-child { grid-column: 3 / -1; }
.is-changes .ia-enter-note.is-alone td:last-child { grid-column: 2 / -1; }

/* a handled change: the mark of how it ended in the place of its tick box, and under its values what happened and what can be done */
.ia-enter-mark .ia-icon { display: block; width: 18px; height: 18px; margin: 1px 0; color: var(--ia-muted); }
.ia-enter-mark.is-done .ia-icon { color: var(--ia-done); }
.is-done tbody tr { grid-template-rows: auto 1fr; }
.is-done tbody td:nth-child(-n+3) { grid-row: 1 / span 2; }
.is-done td.ia-enter-how { grid-area: 2 / 4 / auto / 7; padding-top: 4px; font-size: 12px; line-height: 16px; color: var(--ia-muted); }
.is-done td.ia-enter-presses { grid-area: 2 / 7; display: flex; flex-wrap: wrap; gap: 0 var(--ia-enter-apart, 10px); padding-top: 0; padding-right: 0; padding-bottom: 3px; }
.is-done th:nth-child(n+8) { position: absolute; width: 1px; height: 1px; padding: 0; font-size: 0; line-height: 0; opacity: 0; }
.ia-enter-presses > .ia-go { padding: 2px 0; font-size: 13px; }
/* a confirmation whose steps were ticked has no values: its file over the places of the article and the field */
.is-done td.ia-enter-text { grid-column: 3 / 5; }

.is-attach { table-layout: fixed; }
.is-attach td, .is-tasks td { vertical-align: baseline; }
.is-tasks td.ia-enter-box { vertical-align: top; }
.is-attach td { overflow-wrap: break-word; }
.is-attach th:nth-child(1) { width: 130px; }
.is-attach th:nth-child(2) { width: 20%; }
.is-attach th:nth-child(4) { width: 112px; }
.is-attach th:nth-child(5) { width: 20%; }
.is-attach .ia-enter-whole.is-long { display: inline; }
.is-tasks th:nth-child(2) { width: 250px; }
.is-tasks th:nth-child(4) { width: 214px; }
.is-tasks th:nth-child(5) { width: 180px; }
.is-tasks th:nth-child(6) { width: 100px; }

/* an old value of two days, the week of a change that is put back: its column shares the room that is left with that of the new value */
@media (min-width: 800px) {
  .is-changes:has(td.ia-enter-old .ia-enter-day ~ .ia-enter-day) tr { grid-template-columns: 38px var(--ia-enter-order, 128px) minmax(120px, 226px) 116px minmax(104px, 1fr) 26px minmax(150px, 1fr); }
  .is-done:has(td.ia-enter-old .ia-enter-day ~ .ia-enter-day) tr { grid-template-columns: 38px var(--ia-enter-order, 128px) minmax(120px, 226px) 116px minmax(104px, 1fr) 26px minmax(150px, 1fr); }
}
/* where they have the room, what happened with such a confirmation stands beside its file */
@media (min-width: 800px) {
  .is-done td.ia-enter-text { grid-column: 3; }
  .is-done .is-step > td:empty { display: none; }
  .is-done .is-step > td.ia-enter-how { grid-row: 1 / span 2; padding-top: 8px; }
  .is-done .is-step > td.ia-enter-presses { grid-row: 1 / span 2; padding-top: 4px; }
}
/* a wide window: the name of a long supplier on one line */
@media (min-width: 1500px) {
  .is-changes { --ia-enter-order: 200px; }
  .is-done { --ia-enter-order: 200px; --ia-enter-apart: 16px; }
}
@media (max-width: 1319.98px) {
  #hand-work { padding-left: 32px; padding-right: 32px; }
}
/* where the column of the new value has no room for the two buttons of a handled change, beside the list and again in a narrower window
   without it, they stand with what happened on a line under the whole change */
@media (min-width: 1100px) and (max-width: 1279.98px) {
  .is-done tbody td:nth-child(-n+3) { grid-row: auto; }
  .is-done td.ia-enter-how { grid-column: 2 / 5; }
  .is-done td.ia-enter-presses { grid-column: 5 / -1; }
}
@media (max-width: 1019.98px) {
  .is-done tbody td:nth-child(-n+3) { grid-row: auto; }
  .is-done td.ia-enter-how { grid-column: 2 / 5; }
  .is-done td.ia-enter-presses { grid-column: 5 / -1; }
}
/* half a screen, with Exact on the other half: the list a row of buttons above the work */
@media (max-width: 1099.98px) {
  #hand-page { height: 100%; grid-template-rows: auto minmax(0, 1fr); }
  .ia-enter-nav { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 14px 10px 20px; }
  .ia-enter-nav .ia-list-head { order: 2; min-height: 0; padding: 0; }
  .ia-enter-nav h2 { position: absolute; width: 1px; height: 1px; font-size: 0; line-height: 0; color: transparent; }
  .ia-enter-views { --ia-enter-row: 100%; --ia-enter-edge: 1px; display: flex; flex-wrap: wrap; gap: 2px; padding: 2px; border-radius: var(--ia-radius-s); }
  .ia-enter-views .ia-item { width: auto; min-height: 30px; margin: 0; padding: 4px 12px; border-radius: var(--ia-radius-s); }
  .ia-enter-views .ia-item-a { gap: 6px; white-space: nowrap; }
  .ia-enter-views .ia-item-a > span:first-child { font-weight: 400; }
  .ia-enter-views .ia-item-b { position: absolute; width: 1px; height: 1px; font-size: 0; line-height: 0; color: transparent; }
  #hand-work { padding: 14px 20px 18px; overflow: auto; }
}
/* a window of 200 percent zoom: the buttons on a line of their own, and the columns closer together */
@media (max-width: 799.98px) {
  #hand-work { grid-template-columns: auto minmax(0, 1fr); grid-template-rows: auto max-content auto auto max-content minmax(180px, max-content) auto; grid-template-areas: "title find" "line line" "acts said" "notices notices" "answer answer" "body body" "new again"; }
  .ia-enter-head h2 { font-size: 18px; line-height: 24px; }
  .ia-enter-head .ia-state { margin-bottom: 8px; }
  #hand-note[data-said="new"]:not(.is-long) { margin-bottom: 8px; }
  #hand-done-note[data-said="new"]:not(.is-long) { margin-bottom: 8px; }
  #hand-note[data-said="new"].is-long { margin-bottom: 6px; }
  #hand-pricelist-download-note[data-said="new"] { margin-bottom: 6px; }
  #hand-actions > .row { justify-self: start; margin-bottom: 12px; }
  #price-todo-buttons { justify-self: start; margin-bottom: 12px; }
  /* with the third button they are wider than the window: they go on on a next line, and what was copied stands under them */
  #hand-work:has(#hand-actions > .row > button:nth-of-type(5)) { grid-template-columns: minmax(0, 1fr) auto; grid-template-rows: auto max-content repeat(3, auto) max-content minmax(180px, max-content) auto; grid-template-areas: "title find" "line line" "acts acts" "said said" "notices notices" "answer answer" "body body" "new again"; }
  #hand-work:has(#hand-actions > .row > button:nth-of-type(5)) #hand-actions > .row { flex-wrap: wrap; margin-bottom: 4px; }
  #hand-work:has(#hand-actions > .row > button:nth-of-type(5)) #hand-copy { margin-bottom: 6px; }
  #hand-work:has(#hand-actions > .row > button:nth-of-type(5)) #hand-copy-said { text-align: left; }
  .ia-enter-table th { padding-left: 5px; padding-right: 5px; }
  .ia-enter-table td { padding-left: 5px; padding-right: 5px; }
  .ia-enter-table th:first-child { padding-left: 10px; }
  .ia-enter-table td:first-child { padding-left: 10px; }
  .is-changes tr { grid-template-columns: 38px 104px minmax(90px, 1fr) 90px 84px 22px minmax(110px, 1fr); }
  .is-done tr { grid-template-columns: 38px 104px minmax(90px, 1fr) 90px 84px 22px minmax(110px, 1fr); }
  .is-done td.ia-enter-how { grid-column: 2 / 4; }
  .is-done td.ia-enter-presses { grid-column: 4 / -1; }
  .is-attach th:nth-child(1) { width: 100px; }
  .is-attach th:nth-child(4) { width: 92px; }
  .is-attach th:nth-child(5) { width: 18%; }
  .is-tasks th:nth-child(2) { width: 140px; }
  .is-tasks th:nth-child(4) { width: auto; }
  .is-tasks th:nth-child(5) { width: 96px; }
  .is-tasks th:nth-child(6) { width: 60px; }
}
/* the narrowest window, with the bar on top: the order has a line of its own above its change */
@media (max-width: 559.98px) {
  .is-changes tr { grid-template-columns: 38px minmax(80px, 1fr) 90px 88px 20px minmax(100px, 1fr); }
  .is-done tr { grid-template-columns: 38px minmax(80px, 1fr) 90px 88px 20px minmax(100px, 1fr); }
  .is-changes tr > :nth-child(2) { grid-column: 2 / -1; }
  .is-done tr > :nth-child(2) { grid-column: 2 / -1; }
  .is-changes tr > :nth-child(3) { grid-column: 2; }
  .is-done tr > :nth-child(3) { grid-column: 2; }
  .is-done tr > td.ia-enter-text { grid-area: auto / 2 / auto / -1; }
  .is-changes thead tr > :first-child { grid-row: 1 / span 2; }
  .is-done thead tr > :first-child { grid-row: 1 / span 2; }
  .is-changes thead tr > :nth-child(2) { box-shadow: none; }
  .is-done thead tr > :nth-child(2) { box-shadow: none; }
  .is-changes .is-group { top: 68px; }
  .ia-enter-table tbody input { scroll-margin-top: 134px; }
  .ia-enter-table tbody button { scroll-margin-top: 134px; }
  .is-changes .ia-enter-row:not(.is-alone) > .ia-enter-order { display: none; }
  .is-changes .ia-enter-note td:last-child { grid-column: 2 / -1; }
  .is-done td.ia-enter-how { grid-area: 3 / 2 / auto / -1; }
  .is-done td.ia-enter-presses { grid-area: 4 / 2 / auto / -1; }
}
@media (forced-colors: active) {
  .ia-enter-box input[type="checkbox"] { appearance: auto; }
  #hand-note.is-part p:first-child:not(:last-child)::before { background: CanvasText; }
}
"""
# The script. Every tick, press and choice stays with the page's own controls, which are in the page out of sight; the tables and
# the list beside them are drawn by the server, and the script joins the two. The library changes drawn HTML in place, so a drawing is
# known by its number (data-read), and what the script writes into it is written again after each change.
# A tick in a table ticks the box of the same value in its group of tick boxes, and the table shows what the group holds. The ticks of the
# changes, of which an order or a whole list may take many in one press, go to the group as one list (enterPush), so that the page library
# answers one event and not one for each box; those of the few tasks go box by box. The ticks the
# buyer made are remembered, so that a read of the list or a switch of the language, which empty the group, do not lose them; a press
# of the tab forgets them, so that what it leaves unticked stays so. A press of a button in a row of the handled changes chooses its
# change in the page's own list and presses the page's own button, once, as soon as the page holds that change (data-enter-done of the root, which
# the choice itself writes); from the press until the table is drawn anew, and for the moment in which the rows move up under the
# pointer, the table takes no other press. A button that goes, or becomes inactive, with the answer to its own press gives its focus to
# the table, or to the first view when there is none, unless the buyer moved it. The answer of a press shows until the next tick or
# press, and then the line whose place it took is back; the page library writes nothing when an answer says the same as the one before, so
# that a table drawn anew after a press shows the answer again. When the last change is gone, the page library writes the
# name of the tab without a count over the same name, which the bar's script (barWords of aid/review/layout.py) takes for its own writing:
# the second observer sees that write by its old value and takes the count away.
JS = """
  // In Exact invoeren (aid/review/view_enter.py)
  let enterView = 'open';
  const enterTables = [
    { table: '#hand-table', group: '#hand-rows', whole: '#hand-rows-set',
      presses: '#hand-actions > .row > button:not(.ia-hidden-carrier), #hand-pairs button, #hand-pricelists button:not(#hand-pricelist-download), #hand-done-row button, #hand-undo-last',
      leaves: '#hand-actions > .row > button, #hand-head button, #hand-note [data-enter-act]' },
    { table: '#price-todo-table', group: '#price-todo-items', presses: '#price-todo-done', leaves: '#price-todo-done' },
  ].map((one) => ({ ...one, mine: new Set(), read: '', left: null }));
  const enterRead = (table) => {
    const frame = document.querySelector(table + ' .ia-enter-frame');
    return frame ? frame.dataset.read : '';
  };
  const enterTicks = (one) => Array.from(document.querySelectorAll(one.table + ' input[data-value]'));
  const enterBoxes = (one) => new Map(Array.from(document.querySelectorAll(one.group + ' input[type="checkbox"]')).map((box) => [box.name, box]));
  const enterSet = (box, on) => {
    if (!box || box.checked === on) return;
    box.checked = on;
    box.dispatchEvent(new Event('input', { bubbles: true }));
    box.dispatchEvent(new Event('change', { bubbles: true }));
  };
  // The changes are ticked in one event, however many boxes change: the whole list of values goes to the listener of #hand-rows-set
  // (_SET_THE_TICKS of aid/review/page.py). `want` holds what was last set, until the hidden group shows it.
  const enterHand = { want: null, due: false, turn: 0, cleared: 0 };
  const enterChecked = (one, boxes) => (one.whole && enterHand.want) || new Set(Array.from(boxes).filter(([, box]) => box.checked).map(([value]) => value));
  const enterPush = (one) => {
    if (enterHand.due) return;
    enterHand.due = true;
    setTimeout(() => {
      enterHand.due = false;
      const proxy = document.querySelector(one.whole + ' textarea, ' + one.whole + ' input');
      if (!enterHand.want || !proxy) return;
      window.iaHandTicked = Array.from(enterBoxes(one).keys()).filter((value) => enterHand.want.has(value));
      enterHand.turn += 1;
      proxy.value = String(enterHand.turn);
      proxy.dispatchEvent(new Event('input', { bubbles: true }));
    }, 0);
  };
  const enterSetAll = (one, boxes, values, on) => {
    if (!one.whole) { values.forEach((value) => enterSet(boxes.get(value), on)); return; }
    const held = enterChecked(one, boxes), want = new Set(held);
    values.forEach((value) => { if (boxes.has(value)) { if (on) want.add(value); else want.delete(value); } });
    if (want.size === held.size && Array.from(want).every((value) => held.has(value))) return;
    enterHand.want = want;
    enterPush(one);
  };
  const enterLost = (from) => !document.activeElement || document.activeElement === document.body || document.activeElement === from;
  const enterFocused = (...selectors) => {
    const next = selectors.map((selector) => document.querySelector(selector)).find(Boolean);
    if (next) next.focus({ preventScroll: true });
  };
  const enterShown = (ticks) => ticks.filter((tick) => !tick.closest('.ia-filtered'));       // those that the search over the orders leaves in view
  // Ticks or unticks these tick boxes of the changes, as the buyer did it himself.
  const enterMany = (ticks, on, one = enterTables[0]) => {
    const values = ticks.map((tick) => tick.dataset.value);
    values.forEach((value) => { if (on) one.mine.add(value); else one.mine.delete(value); });
    enterHand.cleared = 0;
    enterSetAll(one, enterBoxes(one), values, on);
    enterTicked(one);
  };
  // "Selectie wissen" (_CLEAR_EVERY_ROW of aid/review/page.py): every tick goes, also of an order that the search hides, and the page says
  // how many of those there were.
  window.iaHandClear = () => {
    const one = enterTables[0], boxes = enterBoxes(one), checked = enterChecked(one, boxes);
    const hidden = enterTicks(one).filter((tick) => tick.closest('.ia-filtered') && checked.has(tick.dataset.value)).length;
    one.mine.clear();
    enterSetAll(one, boxes, Array.from(checked), false);
    enterHand.cleared = hidden;
    enterTicked(one);
  };
  const enterTicked = (one) => {
    const ticks = enterTicks(one), boxes = enterBoxes(one), read = enterRead(one.table);
    if (read !== one.read) {
      one.read = read;
      if (one.whole) enterHand.want = null;
      const listed = new Set(ticks.map((tick) => tick.dataset.value));
      boxes.forEach((box, value) => { if (box.checked) one.mine.add(value); });
      one.mine.forEach((value) => { if (!listed.has(value)) one.mine.delete(value); });
    }
    if (one.mine.size) enterSetAll(one, boxes, Array.from(one.mine), true);
    if (one.whole && enterHand.want && Array.from(boxes).every(([value, box]) => box.checked === enterHand.want.has(value))) enterHand.want = null;
    const held = enterChecked(one, boxes);
    ticks.forEach((tick) => {
      const on = boxes.has(tick.dataset.value) ? held.has(tick.dataset.value) : one.mine.has(tick.dataset.value);
      if (tick.checked !== on) tick.checked = on;
      if (tick.indeterminate) tick.indeterminate = false;       // the box of an order until the library made it the box of a row
    });
    document.querySelectorAll(one.table + ' .ia-enter-box input:not([data-value])').forEach((all) => {
      const own = all.dataset.group ? ticks.filter((tick) => tick.dataset.group === all.dataset.group) : enterShown(ticks);
      const ticked = own.filter((tick) => tick.checked).length;
      all.checked = ticked > 0 && ticked === own.length;
      all.indeterminate = ticked > 0 && ticked < own.length;
    });
    if (one.left && one.left.read !== read && (one.left.press.disabled || !shownNow(one.left.press))) {     // its answer is there, and it is gone
      if (enterLost(one.left.press)) enterFocused(one.table + ' thead input', '#hand-views .ia-item[data-value="open"]');
      one.left = null;
    }
  };
  const enterAnswers = __ENTER_ANSWERS__;
  const enterNotes = [['#hand-note', '#hand-table'], ['#hand-done-note', '#hand-done-table']].map(([note, table]) => ({ note, table, text: '', read: '', asked: false, old: false }));
  const enterNoted = (one) => {
    const note = document.querySelector(one.note), prose = note && note.querySelector('.prose');
    if (!prose) return;
    const text = prose.textContent.trim(), read = enterRead(one.table), holds = (kind) => enterAnswers[kind].some((words) => text.includes(words));
    if (text !== one.text || (one.asked && read !== one.read)) { one.old = false; one.asked = false; }
    one.text = text;
    one.read = read;
    const tone = !text ? '' : ['problem', 'attention', 'done'].find(holds) || 'info';
    const said = tone === 'done' || tone === 'info' ? (one.old ? 'old' : 'new') : tone;      // a notice stays until the next answer
    if (note.dataset.said !== said) {
      note.dataset.said = said;
      if (said === 'new') enterLine('', true);                  // what was copied before goes: the link of the folder comes in its place
    }
    [['ia-answer', Boolean(tone)], ['is-long', said === 'new' && text.length > 80], ['is-part', tone === 'attention' && holds('done')], ...['done', 'info', 'attention', 'problem'].map((kind) => [`tone-${kind}`, tone === kind])].forEach(([name, on]) => {
      if (note.classList.contains(name) !== on) note.classList.toggle(name, on);
    });
  };
  let enterFiled = false;                                         // the line that says where the file of a price list stands is in view
  const enterFiledShown = () => {
    const note = document.getElementById('hand-pricelist-download-note'), said = enterFiled ? 'new' : 'old';
    if (!note || note.dataset.said === said) return;
    note.dataset.said = said;
    if (enterFiled) enterLine('', true);
  };
  const enterWentOn = (asked) => {                                // a tick or a press: the answer of the one before it goes
    enterNotes.forEach((one) => {
      one.old = true;
      one.asked = one.asked || asked;
      enterNoted(one);
    });
    enterFiled = false;
    enterFiledShown();
  };
  const enterSync = () => {
    const page = document.getElementById('hand-page');
    if (!page) return;
    const views = Array.from(page.querySelectorAll('.ia-enter-views .ia-item'));
    if (views.length && !views.some((one) => one.dataset.value === enterView)) enterView = 'open';     // the last task was finished
    if (page.dataset.view !== enterView) page.dataset.view = enterView;
    views.forEach((one) => {
      const on = one.dataset.value === enterView;
      if (on && one.getAttribute('aria-current') !== 'true') one.setAttribute('aria-current', 'true');
      if (!on && one.hasAttribute('aria-current')) one.removeAttribute('aria-current');
    });
    enterTables.forEach(enterTicked);
    enterNotes.forEach(enterNoted);
    enterFiledShown();
  };
  const enterThroughAField = (text, press) => {                // where the browser gives the page no clipboard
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
    press.focus({ preventScroll: true });
    return done;
  };
  const enterLine = (key, ok, text = '') => {                    // the line under the buttons, in the words of #hand-copy-data
    const words = document.getElementById('hand-copy-data'), line = document.getElementById('hand-copy-said');
    if (!words || !line) return;
    line.textContent = (words.dataset[key] || '').split('{text}').join(text);
    line.classList.toggle('refused', !ok);
  };
  const enterCopied = (press) => {
    const text = press.dataset.copy;
    const done = (ok) => {
      enterLine(ok ? 'copied' : 'failed', ok, text);
      clearTimeout(press.enterTimer);
      press.classList.toggle('copied', ok);
      press.classList.toggle('refused', !ok);
      press.enterTimer = setTimeout(() => press.classList.remove('copied', 'refused'), 1500);
    };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(() => done(true), () => done(enterThroughAField(text, press)));
    else done(enterThroughAField(text, press));
  };
  // "Prijzen downloaden" at the row of a price list: that list is chosen in the page's own list (#hand-pricelist-asked), and once the page
  // says that its file is there (data-enter-file of the root, "" for the only list), the page's own button gives it.
  let enterAsked = 0;
  const enterDownload = (press) => {
    const wanted = press.dataset.value, mine = ++enterAsked;
    let ends = Date.now() + 10000, told = false;
    const only = () => document.querySelectorAll('#hand-table [data-enter-act="download"]').length === 1;
    const there = () => { const held = document.documentElement.dataset.enterFile; return held === wanted || (held === '' && only()); };
    const go = () => {
      if (mine !== enterAsked) return;                          // another list was asked for meanwhile
      if (there() && carrierPressed('#hand-pricelist-download')) {
        enterFiled = true;
        enterFiledShown();
        return;
      }
      if (there() && !told) { told = true; ends = Date.now() + 1500; }       // answered, and the button of a file comes with the answer
      if (Date.now() < ends) setTimeout(go, 60);
      else enterLine('noFile', false);
    };
    if (!there()) carrierFilled('#hand-pricelist-asked', mine + ' ' + wanted);
    go();
  };
  const enterSeen = (view) => {
    enterView = view;
    enterSync();
    const said = document.getElementById('hand-copy-said');
    if (said) said.textContent = '';
    const work = document.getElementById('hand-work');           // not in the page until the tab was open once
    if (work) work.scrollTop = 0;
  };
  const enterActs = {                                            // the presses of the page's own HTML; those of the switch hand_helpers join them
    refresh: () => carrierPressed('#hand-head > .column:last-child > button'),
    view: (press) => { enterSeen(press.dataset.value); enterFocused('#hand-views .ia-item[data-value="' + press.dataset.value + '"]'); },
    download: enterDownload,
  };
  const enterDone = (act, value, press) => {
    const table = document.getElementById('hand-done-table');
    if (!table || table.dataset.busy) return;
    table.dataset.busy = 'true';
    const read = enterRead('#hand-done-table'), start = Date.now();
    const note = () => (document.getElementById('hand-done-note') || table).textContent;
    const free = () => setTimeout(() => { delete table.dataset.busy; }, 300);
    let pressed = false, told = note(), ends = start + 8000;      // no press within 8 s, or no answer within 20 s, frees the table all the same
    const go = () => {
      if (enterRead('#hand-done-table') !== read) {
        const same = '#hand-done-table [data-enter-act="' + act + '"][data-value="' + CSS.escape(value) + '"]';
        if (enterLost(press)) enterFocused(same, '#hand-done-table [data-enter-act]', '#hand-views .ia-item[data-value="done"]');
        free();
        return;
      }
      if (!pressed && document.documentElement.dataset.enterDone === value) {
        const today = document.querySelectorAll('#hand-done-row > button')[act === 'reopen' ? 0 : 1];
        pressed = true;
        ends = Date.now() + 20000;
        if (today) today.click();
      } else if (pressed && note() !== told) {                // answered: a list that cannot be read draws no table
        told = note();
        ends = Date.now() + 2000;
      } else if (!pressed) {
        const choice = Array.from(document.querySelectorAll('#hand-done-list input[type="radio"]')).find((one) => one.value === value);
        if (choice && !choice.checked) choice.click();
      }
      if (Date.now() > ends) free();
      else setTimeout(go, 40);
    };
    go();
  };
  enterSync();
  new MutationObserver(enterSync).observe(document.body, { childList: true, subtree: true, attributes: true,
    attributeFilter: ['aria-current', 'class', 'data-read', 'disabled'] });
  new MutationObserver((records) => records.forEach((one, place) => {
    const tab = one.target.parentElement, next = records.slice(place + 1).find((later) => later.target === one.target);
    if (!tab || one.oldValue !== tab.dataset.iaName || (next ? next.oldValue : one.target.nodeValue) !== one.oldValue) return;
    delete tab.dataset.iaCount;
    tab.removeAttribute('aria-label');
  })).observe(document.body, { subtree: true, characterData: true, characterDataOldValue: true });
  document.addEventListener('change', (event) => {
    const tick = event.target instanceof Element && event.target.matches('.ia-enter-box input') ? event.target : null;
    const one = tick && enterTables.find((each) => tick.closest(each.table));
    if (!one) return;
    enterWentOn(false);
    enterMany(enterShown(enterTicks(one)).filter((each) => (tick.dataset.value ? each === tick : !tick.dataset.group || each.dataset.group === tick.dataset.group)), tick.checked, one);
  }, true);
  document.addEventListener('click', (event) => {
    const press = event.target instanceof Element ? event.target.closest('#hand-page button') : null;
    if (!press) return;
    enterWentOn(!press.matches('.ia-enter-copy'));
    enterTables.forEach((one) => {
      if (press.matches(one.presses)) one.mine.clear();
      if (press.matches(one.leaves)) one.left = { press, read: one.read };
    });
    const act = press.dataset.enterAct;
    if (press.matches('.ia-enter-views .ia-item')) enterSeen(press.dataset.value);
    else if (enterActs[act]) enterActs[act](press);
    else if (act) enterDone(act, press.dataset.value, press);
    else if (press.matches('.ia-enter-copy')) enterCopied(press);
  });
  document.addEventListener('pointerover', (event) => {      // the name of a button without words as its tooltip, in the language of the page
    const press = event.target instanceof Element ? event.target.closest('.ia-enter-copy, .ia-enter-nav .ia-icon-btn') : null;
    const name = press && (press.querySelector('.ia-sr [lang="' + document.documentElement.lang + '"]') || press.querySelector('.ia-sr'));
    if (name && press.title !== name.textContent) press.title = name.textContent;
  });
""".replace("__ENTER_ANSWERS__", json.dumps(ANSWERS, ensure_ascii=False))
