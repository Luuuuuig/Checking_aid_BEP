"""The layout of a case on "Beoordelen": its documents or its comparison, and its points (round 3 of the redesign, design of 22 December
2026, section 7), on the parts of aid/review/layout.py. CSS holds its style rules, on the style variables --ia-* only,
and JS its script, which runs inside the one function of PAGE_JS; aid/review/look.py joins both into the page. The HTML that they dress is
drawn by aid/review/case_view.py and aid/review/page.py."""
import json

from aid.review.i18n import STRINGS

CSS = """
/* A case on "Beoordelen" (design section 7.3): beside the list of the cases the documents or their comparison (#review-docs), as wide as
   the window leaves them, and the panel with the points (#review-panel). Each fills the height of the window and scrolls inside itself:
   the pages of a document, the table, the points between the title and the foot. Which part shows is read from what the page holds, as
   the page library leaves a hidden part out of it: a case is on screen while #review-case is in the page; what a close did stands in the
   same places (.case-ended, .case-compare) until a case opens or the buyer goes back to the start page (data-ia-read on #review-work,
   which the view buttons of the list write as well); and an answer without either, of a document placed or noted as handled, stands as a
   notice above the start page. Under 1100 px the list is a low strip across the top, which scrolls sideways, and under it the documents
   (one above the other) and the panel stand beside each other in the same window; under 860 px everything stands under each other, the
   points before the documents, and the page scrolls, with the foot of the case at the foot of the window. A rule inside @media holds no colour and no edge, as aid/review/looks.py repeats those of a look after it; the edge at
   the panel's left is a variable for that (--case-edge). */
#review-docs { flex-wrap: nowrap; gap: 0; min-width: 0; min-height: 0; padding: 0; overflow: clip; background: var(--ia-ground); border-radius: var(--ia-pane-r, 0px); }
#review-docs:not(:has(#review-evidence)):not(:has(.case-compare)) { display: none; }
#review-docs:has(#review-evidence) #review-ended-compare { display: none; }
#review-work[data-ia-read="1"] #review-docs:not(:has(#review-evidence)) { display: none; }
#review-panel { position: relative; flex-wrap: nowrap; gap: 0; min-width: 0; min-height: 0; overflow: clip; background: var(--ia-surface); border-left: max(0px, calc(var(--case-edge, 1px) - var(--ia-out))) solid var(--ia-rule); border-radius: var(--ia-pane-r, 0px); }
#review-panel:not(:has(#review-case)):not(:has(.case-ended)):not(:has(#review-answer-text .prose p)) { display: none; }
#review-work[data-ia-read="1"] #review-panel:not(:has(#review-case)) { display: none; }
#review-panel:not(:has(#review-case)) #review-case-title { display: none; }
#review-work:not([data-ia-read="1"]):has(.case-ended) #review-none { display: none; }
@media (min-width: 1100px) {
  #review-work:has(#review-case), #review-work:not([data-ia-read="1"]):has(.case-ended) { grid-template-columns: var(--ia-list-w) minmax(0, 1fr) var(--ia-panel-w); }
  #review-work:not(:has(#review-case)):not(:has(.case-ended)):has(#review-answer-text .prose p) { grid-template-rows: auto minmax(0, 1fr); }
  #review-work:not(:has(#review-case)):not(:has(.case-ended)):has(#review-answer-text .prose p) > #review-cases { grid-row: 1 / -1; }
  #review-work:not(:has(#review-case)):not(:has(.case-ended)) > #review-panel { grid-area: 1 / 2; --case-edge: 0px; }
}

/* the two documents: under each other in equal parts, each a head line with its name, its number of pages and the press that opens the
   page in view in a tab of its own, and its pages without their white margins, under each other as wide as the column, but in a wide
   window no wider than they are sharp: a picture has 1241 px of its own and is drawn 906 px wide at most, in the middle, on the white of a
   page, so that no edge shows beside it and more of each page is in view */
#review-evidence { position: relative; flex: 1 1 0; flex-wrap: nowrap; gap: 0; min-height: 0; padding: 0; }
#review-evidence > .block:has(.prose h2) { display: none; }
#review-documents { flex: 1 1 0; flex-wrap: nowrap; gap: 0; min-height: 0; }
#review-documents .doc-view:not(.hidden) { flex: 1 1 0; display: grid; grid-template: 40px minmax(0, 1fr) / auto minmax(0, 1fr); min-height: 0; background: var(--ia-surface); border: 0; border-radius: 0; box-shadow: none; }
#review-documents .doc-view:not(.hidden) + .doc-view:not(.hidden) { border-top: 1px solid var(--ia-rule); }
#review-documents .doc-view:first-child, #review-documents .doc-view.hidden + .doc-view { grid-template-rows: 54px minmax(0, 1fr); }
#review-documents .doc-view > label { position: static; grid-area: 1 / 1; display: flex; align-items: center; gap: 8px; margin: 0; padding: 0 0 0 16px; font-size: 14px; line-height: 20px; font-weight: 600; white-space: nowrap; color: var(--ia-ink); background: none; border: 0; border-radius: 0; box-shadow: none; }
#review-documents .doc-view > label > span { display: none; }
#review-documents .doc-view > label[data-pages]::after { content: attr(data-pages); font-size: 13px; font-weight: 400; color: var(--ia-muted); }
#review-documents .case-open-page { grid-area: 1 / 2; align-self: center; display: grid; place-items: center; width: 26px; height: 26px; margin-left: 6px; padding: 0; color: var(--ia-muted); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
#review-documents .case-open-page:hover { color: var(--ia-ink); background: var(--ia-soft); }
#review-documents .case-open-page:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: -2px; }
#review-documents .doc-view:first-child > label, #review-documents .doc-view.hidden + .doc-view > label { padding-top: 14px; }
#review-documents .doc-view:first-child > .case-open-page, #review-documents .doc-view.hidden + .doc-view > .case-open-page { margin-top: 14px; }
#review-documents .doc-view > .gallery-container { grid-area: 2 / 1 / 3 / 3; min-height: 0; height: auto; background: var(--ia-surface); border-top: 1px solid var(--ia-hair); border-radius: 0; }
#review-documents .doc-view .grid-wrap { padding: 0; background: none; border-radius: 0; scrollbar-width: thin; }
#review-documents .doc-view .grid-container { grid-template-columns: minmax(0, 1fr); grid-template-rows: none; grid-auto-rows: auto; gap: 0; max-width: 824px; margin: 0 auto; padding: 0; }
#review-documents .doc-view .gallery-item { overflow: clip; }
#review-documents .doc-view .thumbnail-lg { position: relative; width: 110%; max-width: none; height: auto; min-height: 200px; margin: -7% 0 0 -5%; overflow: clip; aspect-ratio: auto; background: var(--ia-surface); border: 0; border-radius: 0; box-shadow: none; }
#review-documents .doc-view .thumbnail-lg > img { width: 100%; height: auto; object-fit: contain; }
#review-documents .doc-view .thumbnail-lg:focus-visible::after { content: ""; position: absolute; inset: 4.7%; outline: 2px solid var(--ia-ring); pointer-events: none; }
#review-documents .ia-active-mark { position: absolute; outline: 2px solid var(--ia-ring); outline-offset: 2px; pointer-events: none; }
#review-evidence-tools { display: none; background: var(--ia-surface); }
#review-evidence-tools > .html-container { padding: 0; }

/* the documents or the comparison: the switch stands in the first head line, whatever shows under it */
#review-view { position: absolute; z-index: var(--layer-5); top: 17px; right: 10px; width: auto; min-width: 0; }
#review-view > .html-container { padding: 0; }
#review-view:not(:has(.case-view)) { display: none; }
.case-view > .wrap > label { white-space: nowrap; }
#review-compare, #review-ended-compare { flex: 1 1 0; flex-direction: column; min-height: 0; }
#review-compare, #review-ended-compare:not(:has(.case-compare)) { display: none; }
#review-evidence[data-view="comparison"] #review-compare:has(.case-compare), #review-evidence:has(.is-only) #review-compare, #review-ended-compare:has(.case-compare) { display: flex; }
#review-evidence[data-view="comparison"]:has(.case-compare) #review-documents, #review-evidence:has(.is-only) #review-documents { display: none; }
#review-compare > .html-container, #review-ended-compare > .html-container { flex: 1 1 0; display: flex; flex-direction: column; min-width: 0; min-height: 0; padding: 0; }
#review-compare > .html-container > div, #review-ended-compare > .html-container > div { flex: 1 1 0; display: flex; flex-direction: column; min-height: 0; }
.case-compare { flex: 1 1 0; display: flex; flex-direction: column; min-height: 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); background: var(--ia-surface); }
.case-compare > header { flex: none; display: flex; align-items: center; gap: 8px; box-sizing: border-box; height: 54px; padding: 14px 216px 0 16px; border-bottom: 1px solid var(--ia-hair); }
.case-compare > header > strong { min-width: 0; font-weight: 600; white-space: nowrap; overflow: clip; text-overflow: ellipsis; }
.case-compare > header > span { flex: none; font-size: 13px; color: var(--ia-muted); }
.case-compare.is-only > header, #review-ended-compare .case-compare > header { padding-right: 16px; }
.case-scroll { flex: 1 1 0; min-height: 0; overflow: auto; padding: 0 6px 20px; scrollbar-width: thin; }
.case-scroll:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: -2px; }
.case-table { width: 100%; border-collapse: collapse; }
.case-table thead th { position: sticky; top: 0; z-index: 1; padding: 8px 10px; font-size: 13px; line-height: 18px; font-weight: 600; text-align: left; white-space: nowrap; color: var(--ia-muted); background: var(--ia-surface); box-shadow: inset 0 -1px 0 var(--ia-rule); }
.case-table tbody th, .case-table td { padding: 11px 10px; font-weight: 400; text-align: left; vertical-align: top; border-bottom: 1px solid var(--ia-hair); }
.case-table .case-col-line { width: 32px; }
.case-table .case-col-item { width: 22%; }
.case-table .is-off { background: var(--ia-attention-tint); }
.case-table .is-quiet { color: var(--ia-muted); }
.case-item > strong, .case-item > span, .case-item > small { display: block; overflow-wrap: break-word; }
.case-item > strong { font-weight: 600; }
.case-item > span { color: var(--ia-muted); }
.case-item > small { font-size: 12px; line-height: 16px; color: var(--ia-muted); }
/* a value that differs: the number of its point, what the order says and behind the arrow what the supplier says. A column without room for
   that on one line breaks it before the arrow; two long values, and the two of a point that was not compared, stand under each other, the
   arrow under the number, and so does each pair in a window under 1280 px, whose columns have no room for the two beside the number */
.case-diff { display: flex; flex-wrap: wrap; gap: 0 7px; }
.case-diff + .case-diff { margin-top: 6px; }
.case-diff > :last-child { flex: 1 1 0; }
td:not([colspan]) > .case-diff:has(.is-long) { flex-wrap: nowrap; }
td:not([colspan]) > .case-diff > .case-no + div > .is-long > span { position: relative; display: block; }
td:not([colspan]) > .case-diff > .case-no + div > .is-long > wbr { display: none; }
td:not([colspan]) > .case-diff > .case-no + div > .is-long svg { position: absolute; top: 4px; left: -24px; margin: 0; }
.case-diff strong { font-weight: 600; }
.case-diff small { display: block; font-size: 12px; line-height: 16px; color: var(--ia-attention); }
.case-table .is-short { white-space: nowrap; }
.case-pair > span:first-child { color: var(--ia-muted); }
.case-pair svg { display: inline-block; width: 13px; height: 13px; margin: 0 5px; vertical-align: -2px; color: var(--ia-muted); }
.case-no { display: inline-grid; place-items: center; flex: none; box-sizing: border-box; width: 20px; height: 20px; font-size: 12px; line-height: 12px; font-weight: 600; color: var(--ia-attention); border: 1.5px solid currentColor; border-radius: 50%; }
.case-note { margin: 0; padding: 12px 10px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.case-found { margin: 20px 10px 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.case-found > summary { width: max-content; padding: 3px 0; font-weight: 600; color: var(--ia-ring); cursor: pointer; }
.case-found > dl { margin: 4px 0 0; }
.case-found > dl > div + div { margin-top: 8px; }
.case-found dt { font-weight: 600; color: var(--ia-ink); }
.case-found dd { margin: 0; overflow-wrap: break-word; }

/* the panel: the title, what stands above the points, the points, the press that checks the case again, and the foot */
#review-panel .html-container { padding: 0; }
#review-gone { flex: none; width: auto; margin: 14px 20px 0; padding: 12px 14px 12px 44px; background: var(--ia-attention-tint); border-radius: var(--ia-radius-m); }
#review-gone .prose p { margin: 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
#review-panel .wrap.generating { display: none; }              /* the page library draws a dark box round the points for as long as it fills them */
#review-case-title { flex: none; padding: 22px 20px 12px; background: var(--ia-surface); border-radius: var(--ia-pane-r, 0px) var(--ia-pane-r, 0px) 0 0; }
#review-case-title .prose h2 { margin: 0; padding: 0; font-size: 18px; line-height: 24px; font-weight: 600; overflow-wrap: break-word; color: var(--ia-ink); border: 0; box-shadow: none; }
#review-case-title .prose p { margin: 2px 0 0; font-size: 13px; line-height: 18px; text-wrap: balance; color: var(--ia-muted); }
#review-case { position: static; flex: 1 1 0; display: grid; grid-template-columns: minmax(0, 1fr); grid-auto-rows: max-content; align-content: start; gap: 0; min-width: 0; min-height: 0; padding: 4px 20px 8px; overflow-y: auto; overscroll-behavior-y: contain; scroll-padding-block: 10px; scrollbar-width: thin; background: var(--ia-surface); }
#review-case > .column { gap: 0; min-width: 0; }
#review-case > .block:has(.prose h2) { display: none; }
/* the check of the case again: a quiet link after the last point; for a failed case, which has none, a button with an edge under its text;
   and in its place, where a second case would open, the question before it */
#review-case > #review-case-recheck { justify-self: start; width: auto; min-width: 0; min-height: 24px; margin: 2px 0 0; padding: 3px 0; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-ring); background: none; border: 0; border-radius: var(--ia-radius-s); box-shadow: none; }
#review-case > #review-case-recheck:hover { background: none; text-decoration: underline; }
#review-case > #review-case-recheck:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 1px; }
#review-case:has(> #review-failed) > #review-case-recheck { min-height: 36px; padding: 7px 14px; font-size: 14px; line-height: 20px; color: var(--ia-ink); background: var(--ia-surface); border: 1px solid var(--ia-control); border-radius: var(--ia-radius-m); }
#review-case:has(> #review-failed) > #review-case-recheck:hover { background: var(--ia-soft); text-decoration: none; }
#review-again { margin: 10px 0 0; }
#review-again:not(:has(.ia-notice)), #review-again[data-put], #review-case:has(> #review-again:not([data-put]) .ia-notice) > #review-case-recheck { display: none; }
#review-again .ia-notice { grid-template-columns: 20px minmax(0, 1fr); align-items: start; padding: 12px 14px; }
#review-again .ia-notice > .ia-icon { margin-top: 1px; }
#review-again .ia-notice b { display: block; }
#review-again .ia-notice > .ia-acts { grid-column: 1 / -1; flex-wrap: wrap; justify-content: flex-end; gap: 6px; }
#review-again .ia-notice .ia-btn { padding-inline: 12px; }
#review-case > .block.notice { flex: none; margin: 4px 0 10px; padding: 12px 14px 12px 44px; background: var(--ia-soft); border: 0; border-radius: var(--ia-radius-m); box-shadow: none; }
#review-case > .block.notice.attention { background: var(--ia-attention-tint); }
#review-case > .block.notice .prose p { margin: 0; font-size: 14px; line-height: 20px; overflow-wrap: break-word; color: var(--ia-ink); }
#review-case > .block.notice .prose p > strong:first-child { color: var(--ia-attention); }
#review-case:not(:has(#review-place)) > #review-failed { background: var(--ia-problem-tint); }
#review-case:not(:has(#review-place)) > #review-failed .prose p > strong:first-child { color: var(--ia-problem); }
/* such a notice is a text of the page library: the sign of its tone stands where one of the layout (ia-notice) has it */
#review-gone::before, #review-case > .block.notice::before, #review-place > .block.notice::before { content: ""; position: absolute; top: 13px; left: 14px; width: 18px; height: 18px; background: var(--ia-attention); mask: var(--ia-sign-attention) 50% 50% / contain no-repeat; }
#review-case > .block.notice:not(.attention)::before { background: var(--ia-muted); mask-image: var(--ia-sign-info); }
#review-case:not(:has(#review-place)) > #review-failed::before { background: var(--ia-problem); mask-image: var(--ia-sign-problem); }

/* a point: its number, its name and the press that shows it on the documents; its reason; its values; the choice, one control of four
   equal parts, with what the chosen part does; and how its values were found */
.case-shared p { margin: 0; padding: 0 0 2px; font-size: 14px; line-height: 20px; text-wrap: pretty; color: var(--ia-ink); }
#review-case .row.decision-row { flex-direction: column; flex-wrap: nowrap; gap: 0; padding: 8px 0; scroll-margin-block: 8px; }
#review-case .row.decision-row > .column { flex: none; flex-wrap: nowrap; gap: 0; width: 100%; min-width: 0; }
.decision-what p { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.decision-what .ia-point-head { display: grid; grid-template-columns: 24px minmax(0, 1fr) auto; gap: 0 10px; font-size: 14px; line-height: 24px; color: var(--ia-ink); }
.decision-what .ia-point-head > strong { min-width: 0; font-weight: 600; overflow-wrap: break-word; }
.decision-what .ia-point-no { position: relative; display: grid; place-items: center; box-sizing: border-box; width: 24px; height: 24px; font-size: 13px; line-height: 13px; font-weight: 600; color: var(--ia-attention); background: var(--ia-attention-tint); border: 1.5px solid currentColor; border-radius: 50%; }
.decision-what .ia-point-state { position: absolute; width: 1px; height: 1px; overflow: clip; white-space: nowrap; font-size: 0; line-height: 0; color: transparent; }
.ia-show-evidence, .ia-review-link { min-height: 24px; padding: 0; font: inherit; font-size: 13px; line-height: 18px; font-weight: 600; text-align: left; color: var(--ia-ring); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
.ia-show-evidence:hover, .ia-review-link:hover { text-decoration: underline; }
.ia-show-evidence:focus-visible, .ia-review-link:focus-visible, .ia-point-head:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 1px; }
.decision-what .ia-point-reason { padding-left: 34px; }
.decision-what .ia-point-values { margin: 4px 0 0; padding-left: 34px; }
.decision-what .ia-point-value { display: grid; grid-template-columns: 80px minmax(0, 1fr); align-items: baseline; padding: 0 0 2px; }
.decision-what .ia-point-value > strong { font-size: 14px; line-height: 20px; font-weight: 600; overflow-wrap: break-word; color: var(--ia-ink); }
.decision-what .ia-point-value > small { grid-column: 2; font-size: 12px; line-height: 16px; overflow-wrap: break-word; color: var(--ia-muted); }
/* the line of a document as it is printed, and small behind it its page and line: the dot between them stands in their gap, and beside
   the text, cut off, where the place has a line of its own */
.decision-what small { overflow: clip; }
.decision-what small > span:first-child { padding-right: 10px; }
.decision-what small b { font-weight: inherit; white-space: nowrap; }
.decision-what small > span + span { position: relative; display: inline-block; white-space: nowrap; }
.decision-what small > span + span::before { content: "·"; position: absolute; left: -9px; }
.decision-what .ia-point-arrow { display: none; }
/* two values without a line of a document under them stand on one line, as does what both documents say of a value that could not be
   compared: the dot between them stands in their gap, and beside the panel, cut off, where the second has a line of its own */
.decision-what .ia-point-pair, .decision-what .ia-point-values:not(:has(small)):has(.ia-point-arrow) { display: flex; flex-wrap: wrap; gap: 0 14px; margin: 0 0 0 34px; padding: 0; line-height: 20px; overflow: clip; }
.decision-what .ia-point-side, .decision-what .ia-point-values:not(:has(small)):has(.ia-point-arrow) > .ia-point-value { position: relative; display: block; min-width: 0; padding: 0; overflow-wrap: break-word; }
.decision-what .ia-point-side + .ia-point-side::before, .decision-what .ia-point-values:not(:has(small)) > .ia-point-arrow + .ia-point-value::before { content: "·"; position: absolute; left: -9px; }
.decision-what .ia-point-side > strong { font-size: 14px; font-weight: 600; color: var(--ia-ink); }
.decision-what .ia-point-side > em { font-size: 14px; font-style: normal; color: var(--ia-ink); }
.decision-what .ia-point-quote { padding-left: 34px; }
.decision-what .ia-point-quote > small { display: block; font-size: 12px; line-height: 16px; overflow-wrap: break-word; color: var(--ia-muted); }
.decision-what .ia-point-basis, .decision-what .ia-point-scan { margin-top: 4px; padding-left: 34px; overflow-wrap: break-word; }
.decision-what .ia-p25-lines { display: grid; grid-template-columns: 80px minmax(0, 1fr); gap: 4px 0; margin: 4px 0 0; padding-left: 34px; font-size: 13px; line-height: 18px; }
.decision-what .ia-p25-lines > dt { font-weight: 400; color: var(--ia-muted); }
.decision-what .ia-p25-lines > dd { margin: 0; min-width: 0; overflow-wrap: break-word; color: var(--ia-ink); }
.decision-what .ia-p25-lines .ia-p25-value { white-space: nowrap; }
#review-case .decision-row .form, #review-case .decision-help .form { min-width: 0; padding: 0; background: none; border: 0; box-shadow: none; }
#review-case .decision-row fieldset { width: 100%; margin: 8px 0 0; }
#review-case .decision-row fieldset > .wrap:not(.hide) { display: flex; flex-wrap: nowrap; width: 100%; }
#review-case .decision-row .wrap > label { flex: 1 1 auto; min-height: 32px; padding: 4px; font-size: 13px; line-height: 18px; white-space: nowrap; }
#review-case .decision-row fieldset[data-full]:has(input:focus-visible)::after { content: attr(data-full); display: block; margin: 6px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-ink); }
.case-effects > p { display: none; margin: 6px 0 0; font-size: 13px; line-height: 18px; overflow-wrap: break-word; color: var(--ia-muted); }
.case-effects .ia-go { font-size: 13px; line-height: 18px; }
.decision-row:has(input[value="confirm"]:checked) .case-effects > p[data-choice="confirm"] { display: block; }
.decision-row:has(input[value="confirm"]:checked):has(.ia-tick input:checked) .case-effects > p[data-choice="confirm+article"] { display: block; }
.decision-row:has(input[value="confirm"]:checked):has(.ia-tick input:checked) .case-effects:has(> p[data-choice="confirm+article"]) > p[data-choice="confirm"] { display: none; }
.decision-row:has(input[value="keep"]:checked) .case-effects > p[data-choice="keep"] { display: block; }
.decision-row:has(input[value="ask"]:checked) .case-effects > p[data-choice="ask"] { display: block; }
.decision-row:has(input[value="sent"]:checked) .case-effects > p[data-choice="sent"] { display: block; }
.decision-row:has(input[value="resend"]:checked) .case-effects > p[data-choice="resend"] { display: block; }
.decision-row:has(input[value="unresolved"]:checked) .case-effects > p[data-choice="unresolved"] { display: block; }
.decision-row:has(.row-note.refused) .case-effects { display: none; }
#review-case .decision-row .case-effect { order: 1; }
#review-case .decision-row .decision-foot { order: 2; flex-wrap: wrap; gap: 4px 12px; margin: 0; }
#review-case .decision-row .case-notes { order: 3; }
#review-case .decision-foot > .form { flex: 1 1 100%; }
#review-case .decision-foot .ia-tick { margin-top: 4px; padding-top: 4px; }
#review-case .case-by-hand .decision-foot > .form { display: none; }
#review-case .decision-foot > .row-note { flex: 1 1 100%; min-width: 0; }
#review-case .row-note { border-radius: 0; }                 /* the round corner of the library's block cuts the last line of a long note */
#review-case .row-note .prose p { margin: 6px 0 0; font-size: 13px; line-height: 18px; font-weight: 400; overflow-wrap: break-word; }
#review-case .row-note:not(.refused) .prose p { color: var(--ia-muted); }
#review-case .row-note.refused .prose p { font-weight: 600; color: var(--ia-problem); }
#review-case .decision-row:not(.decision-settled) .row-note:not(.refused), #review-case .decision-settled:has(input:checked) .row-note:not(.refused) { position: absolute; width: 1px; height: 1px; min-height: 0; overflow: clip; font-size: 0; }
.case-notes p, .case-notes details { margin: 6px 0 0; font-size: 13px; line-height: 18px; overflow-wrap: break-word; color: var(--ia-muted); }
.case-notes details > p { margin: 2px 0 0; }
.case-notes summary { width: max-content; max-width: 100%; padding: 3px 0; font-weight: 600; color: var(--ia-ring); cursor: pointer; }
.case-notes details > ul { margin: 2px 0 0; padding-left: 18px; }
#review-case .ia-basis-note p { margin: 0; padding: 10px 0 2px; font-size: 13px; line-height: 18px; overflow-wrap: break-word; color: var(--ia-muted); }

/* a point's state: decided once a choice stands that settles it; "Onopgelost" leaves it open, as does a choice that was refused and so not
   saved, and a block whose items were decided one by one is decided without a choice of its own */
.decision-row:has(input:checked) .ia-point-open { display: none; }
.decision-row:not(:has(input:checked)) .ia-point-decided { display: none; }
.decision-row:has(.row-note.refused) .ia-point-open { display: inline; }
.decision-row:has(.row-note.refused) .ia-point-decided { display: none; }
.decision-row.decision-settled:not(:has(input:checked)) .ia-point-open { display: none; }
.decision-row.decision-settled:not(:has(input:checked)) .ia-point-decided { display: inline; }
.decision-row:has(input:not([value="unresolved"]):checked):not(:has(.row-note.refused)) .ia-point-no, .decision-row.decision-settled:not(:has(input:checked)) .ia-point-no { font-size: 0; line-height: 0; color: var(--ia-done); background: var(--ia-done-tint); }
.decision-row:has(input:not([value="unresolved"]):checked):not(:has(.row-note.refused)) .ia-point-no::after, .decision-row.decision-settled:not(:has(input:checked)) .ia-point-no::after { content: ""; position: absolute; top: 3px; left: 7px; box-sizing: border-box; width: 7px; height: 12px; border: solid currentColor; border-width: 0 2px 2px 0; transform: rotate(45deg); }

/* the field under a point that the assistant can keep a value for: a lead time, an address of the supplier */
#review-case .row.decision-help { flex-direction: column; flex-wrap: nowrap; align-items: stretch; gap: 6px; padding: 2px 0 14px 34px; }
#review-case .row.decision-help > * { flex: none; }
#review-case .decision-help .ia-help-text { margin: 0; font-size: 13px; line-height: 18px; overflow-wrap: break-word; color: var(--ia-muted); }
#review-case .decision-help-field { flex-wrap: nowrap; align-items: end; gap: 8px; min-width: 0; }
#review-case .decision-help-field .form { flex: 1 1 auto; }
#review-case .decision-help-field [data-testid="block-info"] { margin: 0 0 4px; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-ink); }
#review-case .decision-help-field input, #review-case .decision-help-field textarea { box-sizing: border-box; min-height: 32px; padding: 5px 10px; font-size: 14px; line-height: 20px; }
#review-case .decision-help-field > button { flex: 0 0 auto; width: auto; min-width: 0; min-height: 32px; padding: 5px 12px; font-size: 13px; line-height: 20px; font-weight: 600; white-space: nowrap; }
#review-case .decision-help .row-note:not(:has(.prose p)) { display: none; }

/* what a supplier wrote back, above the points: each reply with its sender and its time, its text as it was written, its attachments */
#review-replies { margin: 4px 0 14px; }
.ia-replies-head { margin: 0 0 4px; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.ia-replies-head > strong { font-weight: 600; }
.ia-reply { margin: 0 0 8px; padding: 10px 12px; background: var(--ia-ground); border-radius: var(--ia-radius-m); }
.ia-reply p { margin: 0; overflow-wrap: break-word; }
.ia-reply .ia-reply-head { margin: 0 0 6px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-reply-head > strong { font-weight: 600; color: var(--ia-ink); }
.ia-reply-time { white-space: nowrap; }
.ia-reply-text, .ia-reply-none, .ia-reply-unreadable { font-size: 14px; line-height: 20px; color: var(--ia-ink); }
.ia-reply-text { white-space: pre-wrap; }
.ia-reply .ia-reply-files-head { margin: 8px 0 2px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-reply-files { margin: 0; padding-left: 18px; font-size: 13px; line-height: 18px; overflow-wrap: break-word; color: var(--ia-ink); }

/* a list to choose from in the panel (an order, a write to undo), over the whole width: its field shows the focus by its edge, as a field to
   type in does, and its choices, in the size of the field, stand open while the focus is in it; the page library leaves them open over the
   panel when it goes on */
#review-panel .wrap-inner { padding: 0 12px; }
#review-panel .wrap-inner input { min-height: 34px; margin: 0; padding-right: 32px; font-size: 14px; line-height: 20px; text-overflow: ellipsis; }
#review-panel .wrap-inner input:focus-visible { outline-color: transparent; }
#review-panel .options { font-size: 14px; line-height: 20px; }
#review-panel .block:not(:focus-within) .options { display: none; }

/* a document without an order: the orders it may belong to, each a press, a field for any other, and the press that opens the case; to
   note it as handled is the second way, so its button has no fill */
#review-case > #review-place { gap: 14px; min-width: 0; padding: 0 0 12px; }
#review-place .form { padding: 0; background: none; border: 0; box-shadow: none; }
.ia-place-why-head { margin: 4px 0; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
.ia-place-why { display: grid; gap: 2px; margin: 0 -10px; padding: 0; list-style: none; }
.case-order { display: grid; grid-template-columns: 18px minmax(0, 1fr); gap: 10px; width: 100%; padding: 8px 10px; font: inherit; text-align: left; color: var(--ia-ink); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
.case-order:hover { background: var(--ia-soft); }
.case-order:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: -2px; }
.case-order > i { box-sizing: border-box; width: 18px; height: 18px; margin-top: 1px; border: 1.5px solid var(--ia-control); border-radius: 50%; }
.case-order[aria-pressed="true"] > i { border: 5.5px solid var(--ia-accent); }
.case-order strong, .case-order small { display: block; overflow-wrap: break-word; }
.case-order strong { font-size: 14px; line-height: 20px; font-weight: 600; }
.case-order small { font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-place-choice { padding: 0; background: none; border: 0; box-shadow: none; }
#review-place-choice > label.container, #review-place-choice .container { display: flex; flex-direction: column; }
#review-place-choice [data-testid="block-info"], #review-undo [data-testid="block-info"] { margin: 0 0 5px; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-ink); }
#review-place-choice .info-text { order: 3; margin: 5px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-place-choice[data-named="1"] input:not(:focus) { color: transparent; }
#review-place > .block.notice { padding: 12px 14px 12px 44px; background: var(--ia-attention-tint); border: 0; border-radius: var(--ia-radius-m); box-shadow: none; }
#review-place > .block.notice .prose p { margin: 0; font-size: 14px; line-height: 20px; overflow-wrap: break-word; color: var(--ia-ink); }
#review-place > .block.notice .prose p + p { margin-top: 6px; }
#review-place-go { width: 100%; min-width: 0; min-height: 36px; padding: 7px 12px; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-on-accent); background: var(--ia-accent); border: 1px solid transparent; }
#review-place-go:hover { background: var(--ia-accent-hover); }
#review-panel:has(#review-place) #review-handled { color: var(--ia-ink); background: var(--ia-surface); border: 1px solid var(--ia-control); }

/* the foot, as high in one state of an open case as in the next, so that its press never moves: the press that closes the case, filled once
   every point is decided, and under it two lines (#review-told): what is left to decide, with the press that goes to an open point out of
   view, and what the close does with the choices made so far; with nothing left the second alone, over both lines. The answer of a press
   takes the place of the two lines until the next choice (data-said="read"); one that is longer than they are, an error with what to do
   about it, stands above the press (data-said="long"), where the points give way. The script of this view sets the two (caseFoot) */
#review-close { flex: none; flex-wrap: nowrap; gap: 0; min-width: 0; padding: 14px 20px; background: var(--ia-surface); border-top: 1px solid var(--ia-hair); }
#review-close > .row:first-child { gap: 0; }
#review-close > .row:first-child > button { flex: 1 1 auto; width: 100%; min-width: 0; min-height: 36px; padding: 7px 16px; font-size: 14px; line-height: 20px; font-weight: 600; box-shadow: none; }
#review-close:has(#review-next-point:not([data-open="0"])) > .row:first-child > button:not(#review-handled) { color: var(--ia-ink); background: var(--ia-surface); border: 1px solid var(--ia-control); }
#review-told, #review-case + #review-close > #review-answer-row { flex: none; box-sizing: border-box; height: 36px; margin: 10px 0 0; overflow: clip; overflow-clip-margin: 4px; }
#review-told { display: grid; grid-template-columns: minmax(0, 1fr) auto; grid-template-rows: 18px 18px; gap: 0 12px; }
#review-told > * { grid-column: 1 / -1; min-width: 0; }
#review-told > #review-left { grid-area: 1 / 1; }
#review-told > #review-point-nav { grid-area: 1 / 2; width: auto; margin: -3px 0; }
#review-left .prose p, .case-closing { margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.case-closing { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: clip; overflow-wrap: break-word; }
/* behind it the way to the message that goes to the supplier: at the end of the one line while points are open, or of the line above it while
   nothing leads to the next open point there, so that the words have the whole line; else of the second line, round which the words flow */
#review-panel:not(:has(.ia-outgoing)) .case-closing > .ia-go { display: none; }
#review-panel:has(.ia-outgoing) .case-closing:has(> .ia-go) { position: relative; display: block; height: 36px; overflow: visible; }
#review-panel:has(.ia-outgoing) .case-closing:has(> .ia-go)::before { content: ""; float: right; width: 128px; height: 36px; shape-outside: inset(18px 0 0 0); }
#review-panel:has(.ia-outgoing) .case-closing[data-left="1"]:has(> .ia-go) { display: flex; height: 18px; }
#review-panel:has(.ia-outgoing) .case-closing[data-left="1"]:has(> .ia-go)::before { content: none; }
#review-panel:has(.ia-outgoing) .case-closing[data-left="1"] > .case-does { flex: 0 1 auto; min-width: 0; margin-right: 128px; overflow: clip; text-overflow: ellipsis; white-space: nowrap; }
#review-panel:has(.ia-outgoing) #review-told:has(#review-next-point[hidden]) .case-closing[data-left="1"] > .case-does { margin-right: 0; }
.case-closing > .ia-go { position: absolute; right: 0; bottom: -3px; padding: 3px 0; font-size: 13px; line-height: 18px; }
#review-told:has(#review-next-point[hidden]) .case-closing[data-left="1"] > .ia-go { bottom: 15px; }
#review-panel[data-view="message"] .case-closing > .ia-go { visibility: hidden; }
#review-close:has(.case-closing[data-left="0"]) #review-left { display: none; }
#review-close-effect:not(:has(.case-closing)), #review-point-nav:has(button[hidden]) { display: none; }
#review-close:has(.case-closing[data-left="0"]) #review-close-effect { grid-row: 1 / -1; }
#review-case .case-of { display: none; }
/* the case chosen is still on its way: what stands here is that of the one before it, and takes no press (caseComing) */
#review-panel > * { transition: opacity 0.15s ease 0.25s; }
#review-panel[inert] > * { opacity: 0.45; }
#review-answer-row { gap: 0; }
#review-answer-row:not(:has(.prose p)) { display: none; }
#review-answer-text { gap: 0; min-width: 0; }
#review-answer-text .prose p { margin: 0; font-size: 14px; line-height: 20px; font-weight: 400; overflow-wrap: break-word; color: var(--ia-ink); }
#review-panel #review-answer-text > .block:first-child { margin: 12px 0 0; padding: 10px 14px; background: var(--ia-soft); border-radius: var(--ia-radius-m); }
#review-case + #review-close:has(#review-answer-text .prose p):not([data-said]) > #review-told { display: none; }
#review-case + #review-close:not([data-said="long"]) #review-answer-text > .block:first-child { margin: 0; padding: 0; background: none; border-radius: 0; }
#review-case + #review-close:not([data-said="long"]) #review-answer-text .prose p { font-size: 13px; line-height: 18px; }
#review-case + #review-close[data-said="long"] > #review-answer-row { order: -1; height: auto; margin: 0 0 12px; }
#review-case + #review-close[data-said="long"] #review-answer-text > .block:first-child { margin: 0; }
#review-case + #review-close[data-said="read"] > #review-answer-row { position: absolute; width: 1px; height: 1px; margin: 0; opacity: 0; }
#review-next, #review-next-preview { display: none; }
/* the undo of a write, seldom needed, after the points; a closed case that is open for its undo alone starts with it, and has no press to
   close it: its foot is there for the answer of the undo only */
#review-case > #review-undo { gap: 8px; margin: 14px 0 0; padding: 12px 0 0; border-top: 1px solid var(--ia-hair); }
#review-panel:not(:has(#review-close > .row:first-child > button)) #review-case > #review-undo { order: -1; margin: 0 0 14px; padding: 0; border-top: 0; }
#review-close:not(:has(> .row:first-child > button)) > #review-told, #review-case + #review-close:not(:has(> .row:first-child > button)):not(:has(#review-answer-text .prose p)) { display: none; }
#review-case + #review-close:not(:has(> .row:first-child > button)) > #review-answer-row { height: auto; margin: 0; }
#review-undo .prose h3 { margin: 0; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
#review-undo > .row { flex-wrap: wrap; gap: 8px; }
#review-undo > .row > .form { flex: 1 1 100%; min-width: 0; padding: 0; background: none; border: 0; box-shadow: none; }
#review-undo > .row > button { flex: 0 0 auto; width: auto; min-width: 0; min-height: 36px; padding: 7px 14px; font-size: 14px; line-height: 20px; font-weight: 600; white-space: nowrap; }

/* a case that left the list meanwhile offers no press on it; the notice above the title says why */
#review-panel:has(#review-gone .prose p) #review-case-recheck, #review-panel:has(#review-gone .prose p) #review-again { display: none; }
#review-panel:has(#review-gone .prose p) .decision-row fieldset { display: none; }
#review-panel:has(#review-gone .prose p) .decision-row .decision-foot, #review-panel:has(#review-gone .prose p) .case-effects { display: none; }
#review-panel:has(#review-gone .prose p) .ia-point-state, #review-panel:has(#review-gone .prose p) #review-left { display: none; }
#review-panel:has(#review-gone .prose p) #review-close > .row:first-child, #review-panel:has(#review-gone .prose p) #review-close > #review-told { display: none; }
#review-panel:has(#review-gone .prose p) #review-close:not(:has(#review-answer-text .prose p)) { display: none; }

/* what a close did: the closed order as the title, the notice with the way on, and the next case over the whole width. The line of
   today says the same and stays in the page for a screen reader, which reads it out as it changes */
#review-ended { padding: 0; }
#review-ended, #review-ended > .html-container, #review-ended > .html-container > div, .case-ended { flex: 1 1 0; display: flex; flex-direction: column; min-height: 0; }
#review-ended:not(:has(.case-ended)), #review-panel:has(#review-case) #review-ended { display: none; }
.case-ended > header { flex: none; padding: 22px 20px 12px; }
.case-ended h2 { margin: 0; padding: 0; font-size: 18px; line-height: 24px; font-weight: 600; overflow-wrap: break-word; color: var(--ia-ink); border: 0; }
.case-ended > div { flex: 1 1 0; min-height: 0; overflow-y: auto; padding: 4px 20px 12px; }
.case-ended .ia-notice { grid-template-columns: 20px minmax(0, 1fr); align-items: start; padding: 12px 14px; }
.case-ended .ia-notice > .ia-icon { margin-top: 1px; }
.case-ended .ia-notice b { display: block; margin-bottom: 2px; }
.case-ended .ia-notice > .ia-go { grid-column: 2; justify-self: start; padding: 2px 0 0; }
.case-ended > div > .ia-go { margin-top: 10px; }
.case-ended > footer { flex: none; padding: 14px 20px; border-top: 1px solid var(--ia-hair); }
.case-ended > footer > .ia-btn { width: 100%; }
.case-ended > footer > p { min-height: 36px; margin: 10px 0 0; font-size: 13px; line-height: 18px; overflow-wrap: break-word; color: var(--ia-muted); }
#review-panel:not(:has(#review-case)) #review-close { padding: 18px 40px 0; border-top: 0; }
#review-panel:not(:has(#review-case)) #review-close > :not(#review-answer-row) { display: none; }
#review-panel:not(:has(#review-case)) #review-answer-text > .block:first-child { margin: 0; }
#review-panel:not(:has(#review-case)) #review-answer-text .prose p { max-width: none; }
#review-panel:has(.case-ended):not(:has(#review-case)) #review-close { position: absolute; width: 1px; height: 1px; padding: 0; overflow: clip; opacity: 0; }

@media (max-width: 1399.98px) {
  .case-table thead th, .case-table tbody th, .case-table td { padding-inline: 7px; }
  .case-table tr > :first-child { padding-left: 10px; }
}
@media (max-width: 1319.98px) {
  #review-panel:not(:has(#review-case)) #review-close { padding: 18px 32px 0; }
}
@media (max-width: 1279.98px) {
  .case-table thead th, .case-table tbody th, .case-table td { padding-inline: 5px; }
  #review-compare .case-compare:not(.is-only) > header > strong { display: none; }                /* the switch beside it says so, and there is no room for both */
  td:not([colspan]) > .case-diff:has(> .case-no) { flex-wrap: nowrap; }
  td:not([colspan]) > .case-diff > .case-no + div > .case-pair > span { position: relative; display: block; }
  td:not([colspan]) > .case-diff > .case-no + div > .case-pair > wbr { display: none; }
  td:not([colspan]) > .case-diff > .case-no + div > .case-pair svg { position: absolute; top: 4px; left: -24px; margin: 0; }
}
@media (max-width: 1099.98px) {
  #review-work:has(#review-case) > #review-cases, #review-work:not([data-ia-read="1"]):has(.case-ended) > #review-cases { flex: none; flex-flow: row wrap; align-items: center; }
  #review-work:has(#review-case) > #review-cases > .ia-list-head { flex: none; width: auto; min-height: 0; padding: 0 0 0 20px; }
  #review-work:not([data-ia-read="1"]):has(.case-ended) > #review-cases > .ia-list-head { flex: none; width: auto; min-height: 0; padding: 0 0 0 20px; }
  #review-work:has(#review-case) > #review-cases > #review-case-list { flex: 1 1 0; min-width: 0; }
  #review-work:not([data-ia-read="1"]):has(.case-ended) > #review-cases > #review-case-list { flex: 1 1 0; min-width: 0; }
  #review-case-list .wrap > label { width: auto; min-width: 190px; max-width: 260px; }        /* as wide as its words: the strip scrolls sideways, and one that breaks makes all of it higher */
  #review-case-list .start-face span, #review-case-list .ia-case-group { white-space: nowrap; }
  #review-case-list .start-face span:first-child { overflow: clip; text-overflow: ellipsis; }
  #review-work:not(:has(#review-case)) > #review-cases { order: -2; }
  #review-work:not(:has(#review-case)) > #review-panel { order: -1; }
  #review-work:not(:has(#review-case)):not(:has(.case-ended)) > #review-panel { --case-edge: 0px; }
  #review-panel:not(:has(#review-case)) #review-close { padding: 14px 20px 0; }
  .case-view > .wrap > label { padding-inline: 9px; }
}
@media (min-width: 860px) and (max-width: 1099.98px) {
  #review-work:has(#review-case), #review-work:not([data-ia-read="1"]):has(.case-ended) { grid-template-columns: minmax(0, 1fr) 340px; grid-template-rows: auto minmax(0, 1fr); height: 100%; }
  #review-work:has(#review-case) > #review-cases, #review-work:not([data-ia-read="1"]):has(.case-ended) > #review-cases { grid-area: 1 / 1 / 2 / 3; }
  #review-work:has(#review-case) > #review-docs, #review-work:not([data-ia-read="1"]):has(.case-ended) > #review-docs { grid-area: 2 / 1; }
  #review-work:has(#review-case) > #review-panel, #review-work:not([data-ia-read="1"]):has(.case-ended) > #review-panel { grid-area: 2 / 2; }
  #review-panel#review-panel .decision-bulk { gap: 0 5px; }                                   /* the four words for all points stay on one line */
  #review-panel#review-panel .decision-bulk button:not(:last-child)::after { right: -5px; }
}
@media (max-width: 859.98px) {
  #review-work:has(#review-case) { display: flex; flex-direction: column; flex-wrap: nowrap; gap: 0; }
  #review-work:has(#review-case) > #review-docs { order: 1; margin-top: var(--ia-out); }
  #review-case-title { margin-top: var(--ia-out); }
  #review-work:not([data-ia-read="1"]):has(.case-ended) { align-content: start; }
  #review-docs, #review-evidence, #review-documents { flex: none; }
  #review-documents .doc-view:not(.hidden) { flex: 0 0 content; }
  #review-docs, #review-panel { min-height: auto; }
  #review-documents .doc-view .grid-wrap { min-height: calc(50vh - 54px); max-height: calc(75vh - 54px); overflow: auto; }
  #review-evidence-tools:has(button:not([hidden])) { display: block; position: sticky; top: 0; z-index: var(--layer-2); padding: 4px 16px; }
  #review-evidence:has(#review-return-point:not([hidden])) #review-view { top: 49px; }
  #review-documents .doc-view { scroll-margin-block-start: 36px; }
  #review-compare, #review-compare > .html-container, #review-compare > .html-container > div { flex: none; }
  #review-ended-compare, #review-ended-compare > .html-container, #review-ended-compare > .html-container > div { flex: none; }
  #review-ended, #review-ended > .html-container, #review-ended > .html-container > div { flex: none; }
  .case-compare, .case-scroll, .case-ended, .case-ended > div { flex: none; }
  .case-scroll { max-height: 75vh; }
  #review-panel { --case-edge: 0px; overflow: visible; }
  #review-panel:has(#review-case) { display: contents; }
  #review-case { position: relative; flex: none; overflow: visible; }
  #review-close { order: 2; position: sticky; bottom: 0; z-index: var(--layer-5); flex-direction: row; flex-wrap: wrap; align-items: center; gap: 0 14px; padding: 6px 20px; }
  #review-close > .row:first-child { flex: none; width: auto; }
  #review-close > #review-told { flex: 1 1 0; min-width: 0; margin: 0; }
  #review-case + #review-close > #review-answer-row { flex: 1 1 0; min-width: 0; margin: 0; }
  #review-case + #review-close[data-said="long"] > #review-answer-row { flex: 1 0 100%; margin: 4px 0 8px; }
  #review-undo > .row { flex-wrap: nowrap; align-items: end; }
  #review-undo > .row > .form { flex: 1 1 auto; }
  .tabitem:has(#review-close) input, .tabitem:has(#review-close) button, .tabitem:has(#review-close) textarea,
  .tabitem:has(#review-close) select, .tabitem:has(#review-close) a, .tabitem:has(#review-close) [tabindex] { scroll-margin-bottom: 60px; }
}
@media (max-width: 620px) {
  #review-case .decision-row fieldset > .wrap:not(.hide) { flex-wrap: wrap; }
  #review-case .decision-row .wrap > label { flex-basis: 40%; }
}
@media (forced-colors: active) {
  #review-documents .ia-active-mark { outline: 2px solid Highlight; }
  .ia-review-link, .ia-show-evidence { color: LinkText; }
  #review-gone::before, #review-case > .block.notice::before, #review-place > .block.notice::before { forced-color-adjust: none; background: CanvasText; }
}
"""

# The mark of the press that opens a page of a document in a tab of its own: external-link of the icon set of aid/review/rows.py, drawn as
# its icons are.
_OPEN_PAGE = ('<svg class="ia-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" '
              'stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M15 3h6v6"/><path d="M10 14 21 3"/>'
              '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>')

# The script of the question before a check of the case again (js_on_load of #review-again): the press goes to the server, which says
# whether a second case would open (case_again_asked of aid/review/page.py). The script below names the press in the event "case-again".
AGAIN_JS = "element.addEventListener('case-again', () => trigger('click'));"

# The script of a case. It saves, sends and closes nothing: a press of its own presses the button of the page that has the handler. After
# each change of the page caseLaidOut puts right what the page library does not draw: which of the two, the documents or their comparison,
# the buyer chose for the case on screen (caseChosen, forgotten once another case is chosen); the panel out of use while the points in it are
# not yet those of the case chosen, which "Zaak afsluiten" would close unseen (caseComing); both documents at the line of the first open
# point once their pages are in, where the buyer has not scrolled meanwhile (caseLined); at each document the press that opens the page
# in view in a tab of its own, as a press on a page does; the question before a check of the case again (caseAgainAsked), which goes on at
# once where the new case replaces this one; the two lines of the foot and the answer that takes their place (caseFoot); the order chosen
# among those a document may
# belong to; one stop of the Tab key at the choices of each point, through which the arrow keys go (caseStops: the page library gives each
# word a name of its own, so that the browser sees no group); the names of those groups, of the case list and of the pictures of the pages
# for a screen reader (caseNamed); the attribute that shows the start page in place of an answer, taken away once
# a new answer comes or a case opens; and the keyboard's place, which goes with the button of a close once the case leaves: it goes to the
# next step then, unless the buyer has put it elsewhere meanwhile. A switch of the language draws the points anew, with their folds closed
# and the fields under them empty: what the buyer had opened and typed comes back at once (caseKept, forgotten with the case).
JS = """
  // a case on "Beoordelen" (aid/review/view_case.py)
  const caseWords = __CASE_WORDS__;
  const caseIcons = __CASE_ICONS__;
  let caseChosen = { of: null, view: 'documents' };
  const caseFromTop = () => {                      // in a narrow window the page itself scrolls: a case, or what a close did, starts at its first line
    const page = document.getElementById('review-work')?.closest('.tabitem');
    if (page && page.scrollTop) page.scrollTop = 0;
  };
  // The case on screen into view in the list, which alone scrolls, where the buyer does not see it there: into the middle of the list beside the
  // case, and in the strip above it behind the case before it, which starts at the edge then, so that no word there is cut.
  const caseInList = () => {
    const list = document.getElementById('review-case-list');
    const item = list?.querySelector('input:checked')?.closest('label');
    if (!item) return;
    const [at, before, frame] = [item, item.previousElementSibling || item, list].map((one) => one.getBoundingClientRect());
    const start = at.right - before.left > frame.right - frame.left ? at : before;
    if (at.left < frame.left || at.right > frame.right) list.scrollLeft += start.left - frame.left;
    if (at.top < frame.top || at.bottom > frame.bottom) list.scrollTop += (at.top + at.bottom - frame.top - frame.bottom) / 2;
  };
  const caseViewed = () => {
    const frame = document.getElementById('review-evidence');
    if (!frame) return;
    const now = selectedCase();
    if (now && caseChosen.of !== now) {            // another case: its documents, and all of it from the first line
      caseChosen = { of: now, view: 'documents' };
      frame.dataset.view = 'documents';            // before the scrolls: a frame that is not on screen keeps its own and has it again later
      document.querySelectorAll('#review-documents .grid-wrap, #review-case').forEach((box) => { box.scrollTop = 0; });
      caseFromTop();
    }
    const drawn = frame.querySelector('.case-view');
    const view = drawn && drawn.dataset.case === now ? caseChosen.view : 'documents';       // never the table of the case before it
    if ((frame.dataset.view || '') !== view) frame.dataset.view = view;
    frame.querySelectorAll('.case-view input').forEach((input) => {
      const on = input.value === caseChosen.view;
      if (input.checked !== on) input.checked = on;
      input.parentElement.classList.toggle('selected', on);
    });
  };
  let caseShown;                                   // the case whose points the panel shows, once they came; a question that was put away stays there and is none of it
  const caseComing = () => {
    const panel = document.getElementById('review-panel');
    if (!panel) return;
    const now = selectedCase();
    if (!now || Array.from(panel.querySelectorAll('[data-case]:not(#review-again *)')).some((one) => one.dataset.case === now)) caseShown = now;
    const coming = Boolean(now) && caseShown !== now;
    if (panel.inert !== coming) panel.inert = coming;
  };
  const caseDocumentsShown = () => { caseChosen = { of: selectedCase(), view: 'documents' }; caseViewed(); };
  const casePaged = () => document.querySelectorAll('#review-documents .doc-view').forEach((frame) => {
    const label = frame.querySelector(':scope > label');
    const press = frame.querySelector(':scope > .case-open-page');
    if (!label || !frame.querySelector('.gallery-item img')) { if (press) press.remove(); return; }
    const name = caseWords[reviewLanguage()].openPage.replace('{name}', label.textContent.trim());
    const button = press || Object.assign(document.createElement('button'), { type: 'button', className: 'case-open-page' });
    if (button.title !== name) { button.title = name; button.setAttribute('aria-label', name); }
    if (!press) { button.insertAdjacentHTML('afterbegin', caseIcons.open); frame.append(button); }
  });
  const casePages = (frame) => Array.from(frame.querySelectorAll('.gallery-item img'));
  const casePageOpened = (page) => { if (page) window.open(page.src, '_blank', 'noopener'); };
  const casePageInView = (frame) => {
    const scroll = frame.querySelector('.grid-wrap'), pages = casePages(frame);
    const top = scroll ? scroll.getBoundingClientRect().top + 40 : 0;
    return pages.find((one) => one.getBoundingClientRect().bottom > top) || pages[0];
  };
  // The documents of a case that opens: `left` are the frames still to be brought to their line, `held` the ones that the buyer scrolled
  // himself since, each with the page it began with then, as he may have scrolled those of the case before this one.
  let caseLine = { of: null, left: null, held: new Map() };
  const caseFirstPage = (scroll) => scroll.querySelector('.gallery-item img')?.src;
  const caseLined = () => {
    const now = selectedCase();
    if (caseLine.of !== now) caseLine = { of: now, left: null, held: new Map() };
    if (!now || (caseLine.left && !caseLine.left.length)) return;
    if (!caseLine.left) {
      const points = Array.from(document.querySelectorAll('#review-case .decision-row'));
      const drawn = points.length && points.every((row) => row.querySelector('.ia-point-head') && row.querySelector('fieldset input'));
      if (!drawn || document.querySelector('#review-case .case-of [data-case]')?.dataset.case !== now) return;      // on their way
      const open = points.filter((row) => !row.querySelector('fieldset input:checked, .row-note:not(.refused) .prose p'));
      const first = open.find((row) => row.matches('.ia-decision-required')) || open[0];         // one that he may leave open, where nothing else is left
      const lines = JSON.parse(first?.querySelector('.ia-show-evidence')?.dataset.evidence || '[]');
      caseLine.left = ['order', 'supplier'].map((side) => ({ scroll: document.querySelector(`#review-documents .ia-evidence-${side} .grid-wrap`), line: lines.find((one) => one[0] === side) })).filter((one) => one.scroll);
    }
    caseLine.left = caseLine.left.filter(({ scroll, line }) => {
      if (!scroll.isConnected || (caseLine.held.has(scroll) && caseLine.held.get(scroll) === caseFirstPage(scroll))) return false;
      if (!line) { scroll.scrollTop = 0; return false; }
      const [, page, box] = line, pages = casePages(scroll).slice(0, page);
      if (pages.length === page && scroll.clientHeight && pages.every((one) => one.complete && one.naturalWidth)) { lineCentred(scroll, pages[page - 1], box); return false; }
      pages.forEach((one) => { if (one.loading !== 'eager') one.loading = 'eager'; });
      return true;                                 // until its pages are in, and the documents stand on the screen
    });
  };
  // "Opnieuw controleren" asks the server first whether a second case would open beside this one: `seen` is its last answer, `put` the
  // question that the buyer answered, and `sure` lets the press through to the handler of the page.
  const caseAgain = { seen: '', put: '', sure: false };
  const caseAgainGoes = () => { caseAgain.sure = true; carrierPressed('#review-case-recheck'); caseAgain.sure = false; };
  const caseAgainAsked = () => {
    if (!selectedCase() && document.getElementById('review-none')) caseAgain.put = caseAgain.seen;       // he went to the start page, where the panel has no block
    const block = document.getElementById('review-again');
    const answer = block && block.querySelector('[data-at]');
    if (!answer) return;
    const at = answer.dataset.at, fresh = at !== caseAgain.seen, mine = answer.dataset.case === selectedCase();
    if (!mine && selectedCase()) caseAgain.put = at;         // he went to another case: the question does not wait for him in this one
    const put = !mine || caseAgain.put === at ? '1' : null;
    if (block.getAttribute('data-put') !== put) { if (put) block.setAttribute('data-put', put); else block.removeAttribute('data-put'); }
    if (!fresh) return;
    caseAgain.seen = at;
    if (mine && answer.dataset.goes) caseAgainGoes();
    else if (mine) { answer.querySelector('[data-act="again-no"]')?.focus({ preventScroll: true }); block.scrollIntoView({ block: 'nearest' }); }
  };
  const caseAgainAnswered = (goes) => {
    caseAgain.put = caseAgain.seen;
    caseAgainAsked();
    document.getElementById('review-case-recheck')?.focus({ preventScroll: true });
    if (goes) caseAgainGoes();
  };
  // The foot: the answer of the last press in the place of its two lines until the buyer makes the next choice, or above the button when it is
  // longer than they are.
  const caseSaid = { text: '', read: false, shown: '' };
  const caseFoot = (sized) => {
    const foot = document.getElementById('review-close');
    if (!foot || !document.getElementById('review-case')) return;
    const answer = foot.querySelector('#review-answer-text .prose'), text = answer ? answer.textContent.trim() : '';
    if (text !== caseSaid.text) Object.assign(caseSaid, { text, read: false });
    const shown = `${caseSaid.read}|${text}`;
    if (shown === caseSaid.shown && sized !== true) return;
    caseSaid.shown = shown;
    const set = (found, name, value) => { if (value) found.dataset[name] = value; else delete found.dataset[name]; };
    set(foot, 'said', text && caseSaid.read ? 'read' : '');
    if (text && !caseSaid.read) {
      const row = document.getElementById('review-answer-row');
      if (row.scrollHeight > row.clientHeight + 1) set(foot, 'said', 'long');
    }
  };
  const caseSaidRead = (read) => { if (caseSaid.text && caseSaid.read !== read) { caseSaid.read = read; caseFoot(); } };
  const caseOrders = () => {                        // the order chosen among those named; the field for another one shows it no second time
    const field = document.querySelector('#review-place-choice input');
    if (!field) return;
    let named = '0';
    document.querySelectorAll('#review-place-why .case-order').forEach((press) => {
      const on = [press.dataset.order, press.dataset.option].includes(field.value.trim());
      if (on) named = '1';
      if (press.getAttribute('aria-pressed') !== String(on)) press.setAttribute('aria-pressed', String(on));
    });
    const frame = field.closest('#review-place-choice');
    if (frame.dataset.named !== named) frame.dataset.named = named;
  };
  const caseOrderPicked = (press) => {              // the order into the field, as typing its number and Enter puts it there
    const field = document.querySelector('#review-place-choice input');
    if (!field) return;
    field.focus();
    carrierFilled('#review-place-choice', press.dataset.order);
    field.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    press.focus({ preventScroll: true });
    setTimeout(caseOrders, 0);
  };
  const caseChoices = (row) => Array.from(row ? row.querySelectorAll('fieldset input[type="radio"]') : []);
  const caseStops = () => document.querySelectorAll('#review-case .decision-row').forEach((row) => {
    const choices = caseChoices(row);
    const stop = choices.find((one) => one === document.activeElement) || choices.find((one) => one.checked) || choices[0];
    choices.forEach((one) => { const at = one === stop ? 0 : -1; if (one.tabIndex !== at) one.tabIndex = at; });
  });
  const caseName = (element, name) => { if (element.getAttribute('aria-label') !== name) element.setAttribute('aria-label', name); };
  const caseNamed = () => {
    document.querySelectorAll('fieldset#review-case-list').forEach((list) => caseName(list, caseWords[reviewLanguage()].cases));
    document.querySelectorAll('#review-case .decision-row').forEach((row) => {
      const parts = ['fieldset [data-testid="block-info"]', '.ia-point-no', '.ia-point-head strong'].map((one) => row.querySelector(one)?.textContent.trim());
      const group = row.querySelector('fieldset');
      if (group && parts.every(Boolean)) caseName(group, `${parts[0]}, ${parts[1]}. ${parts[2]}`);
    });
    document.querySelectorAll('#review-documents .doc-view').forEach((frame) => {
      const label = frame.querySelector(':scope > label');
      if (label) frame.querySelectorAll('.gallery-item > button').forEach((press, at) =>
        caseName(press, caseWords[reviewLanguage()].pressPage.replace('{name}', label.textContent.trim()).replace('{n}', at + 1)));
    });
    document.querySelectorAll('#overview-case-pages .gallery-item > button').forEach((press) => {      // of a case file on "Overzicht"
      const [, file, at] = /^(.*?)(?: [(]([0-9]+)[/][0-9]+[)])?$/.exec(press.querySelector('img')?.alt || '');
      caseName(press, caseWords[reviewLanguage()].pressPage.replace('{n}', at || 1).replace('{name}', () => file));
    });
  };
  let caseKept = { of: null, points: 0, typed: [], open: [], top: 0 };
  const caseFields = () => Array.from(document.querySelectorAll('#review-case .decision-help-field input, #review-case .decision-help-field textarea'));
  const caseFolds = () => Array.from(document.querySelectorAll('#review-case details'));
  const caseKeptBack = () => {
    const points = document.querySelectorAll('#review-case .decision-row').length;
    if (!points) return;
    if (caseKept.of !== selectedCase() || caseKept.points !== points) caseKept = { of: selectedCase(), points, typed: [], open: [], top: 0 };
    const shut = caseFolds().filter((fold, at) => caseKept.open[at] && !fold.open);
    shut.forEach((fold) => { fold.open = true; });
    if (shut.length) document.getElementById('review-case').scrollTop = caseKept.top;        // the closed folds had left less to scroll
    caseFields().forEach((field, at) => {
      if (field.value || !caseKept.typed[at]) return;
      field.value = caseKept.typed[at];
      field.dispatchEvent(new Event('input', { bubbles: true }));
    });
  };
  const caseAnswers = {};
  const caseAnswered = () => {
    const work = document.getElementById('review-work');
    if (!work) return;
    let fresh = Boolean(document.getElementById('review-case')) && !startLeft;      // a case that is being left takes its answer with it
    ['#review-answer-text .prose', '#review-ended .case-ended'].forEach((place) => {
      const found = document.querySelector(place);
      const said = found ? found.textContent.trim() : '';
      if (said && said !== caseAnswers[place]) { fresh = true; if (found.matches('.case-ended')) caseFromTop(); }
      caseAnswers[place] = said;
    });
    if (fresh && work.hasAttribute('data-ia-read')) work.removeAttribute('data-ia-read');
  };
  const caseRead = () => {                         // the answer was read: the start page again
    const work = document.getElementById('review-work');
    if (work && work.dataset.iaRead !== '1') work.dataset.iaRead = '1';
  };
  const caseOverview = () => {                     // by the view the buyer had before the case, which reads its table; the first one has no name there
    const views = Array.from(document.querySelectorAll('#review-views button[data-ia-view]'));
    const work = document.getElementById('review-work');
    const view = views.find((one) => work && one.dataset.iaView === work.dataset.iaOverview) || views[0];
    if (view) { view.click(); view.focus({ preventScroll: true }); }
    caseLeft = 'start';
    caseRead();
  };
  // The message that the close sends, in the place of the points (data-view of the panel, for the style rules): opened from the foot, by itself
  // once a close was held for a text that the buyer had not seen (data-open, another number each time), and put away with its case.
  const caseMessage = { of: null, on: false, held: '', top: 0 };
  const caseMessaged = () => {
    const panel = document.getElementById('review-panel');
    if (!panel) return;
    const now = selectedCase(), drawn = panel.querySelector('#review-outgoing .ia-messages');
    const gone = !now && document.getElementById('review-case');       // the list is drawn again: the case stands there still
    if (caseMessage.of !== now && !gone) Object.assign(caseMessage, { of: now, on: false });
    const held = drawn?.dataset.open || '', opens = held && held !== caseMessage.held;
    if (opens) Object.assign(caseMessage, { held, on: true });
    const view = caseMessage.on && drawn ? 'message' : '';
    if ((panel.dataset.view || '') === view) return;
    if (view) panel.dataset.view = view; else delete panel.dataset.view;
  };
  const caseMessageShown = (on) => {               // the press that opens it, and the one that leads back to the same place among the points
    const points = document.getElementById('review-case');
    if (!points) return;
    if (on) caseMessage.top = points.scrollTop;
    caseMessage.on = on;
    caseMessaged();
    caseSaidRead(true);                            // what a held close said of the message was read
    points.scrollTop = on ? 0 : caseMessage.top;
    document.querySelector(on ? '#review-outgoing .ia-back' : '#review-close [data-act="case-message"]')?.focus();
  };
  const caseSought = (id) => {                     // the order of that case in the search of "Overzicht", whose parts come in when the tab first opens
    let waits = 60;
    const seek = () => {
      const field = document.querySelector('#overview-find-text input, #overview-find-text textarea');
      if (!field) { waits -= 1; if (waits) setTimeout(seek, 250); return; }
      field.value = String(id || '').replace(/_\\d{8}T\\d{6}.*$/, '');
      field.dispatchEvent(new Event('input', { bubbles: true }));
      setTimeout(() => carrierPressed('button[data-overview="search"]') || carrierPressed('#overview-find-go'), 100);       // once the field has told the page its text
    };
    seek();
  };
  const caseOther = (id) => {                      // another case of the same order: open here while it waits for the buyer, else found on "Overzicht"
    const input = Array.from(document.querySelectorAll('#review-case-list input')).find((one) => one.value === id);
    if (input) { input.closest('label').click(); return; }
    placeOpened('overzicht');
    caseSought(id);
  };
  let caseLeft = '';                               // the press that takes the case, or its answer, away: where the keyboard's place goes then
  const caseMoved = () => { caseLeft = ''; };      // the buyer went on, by a key or by the mouse
  const caseGoes = (press) => {
    if (press.matches('#review-handled, #review-place-go, #review-case-recheck')) caseLeft = 'start';
    else if (press.matches('#review-close > .row:first-child > button')) caseLeft = 'ended';
    else if (press.matches('#review-undo button, .decision-bulk button')) caseLeft = 'next';      // it goes away, the case stays: its title
  };
  const caseHeld = () => {
    const held = document.activeElement;
    if (!caseLeft || (held && held !== document.body && shownNow(held))) return;
    const opened = caseLeft === 'ended' && shownNow(document.querySelector('#review-after .case-after'));       // the next case opened by itself
    const onward = caseLeft === 'next' || opened ? document.querySelector('#review-case-title h2') :
      Array.from(document.querySelectorAll(caseLeft === 'start' ? '#review-none button' : '#review-ended [data-act]')).sort(
        (one, other) => (other.dataset.act === 'case-next') - (one.dataset.act === 'case-next')).find(shownNow);
    if (!shownNow(onward) || (onward.matches('h2') && !document.getElementById('review-case'))) return;
    if (onward.matches('h2')) onward.tabIndex = -1;
    onward.focus({ preventScroll: true });
  };
  let caseListed = null;                           // the open case that the list was scrolled to: the strip has its width once the case is on the screen
  const caseFound = () => {
    const now = selectedCase();
    if (!document.getElementById('review-case')) caseListed = null;
    else if (now && now !== caseListed) { caseListed = now; caseInList(); }
  };
  const caseLaidOut = () => { caseViewed(); caseFound(); caseComing(); casePaged(); caseLined(); caseAgainAsked(); caseMessaged(); caseFoot(); caseOrders(); caseStops(); caseNamed(); caseKeptBack(); caseAnswered(); caseHeld(); };
  caseLaidOut();
  new MutationObserver(caseLaidOut).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['class', 'data-at'] });
  document.addEventListener('load', (event) => { if (event.target.closest?.('#review-documents')) caseLined(); }, true);        // a page of a document
  document.addEventListener('scroll', (event) => {
    const scroll = event.target;
    if (scroll.scrollTop > 0 && caseLine.left?.length !== 0 && scroll.matches?.('#review-documents .grid-wrap')) caseLine.held.set(scroll, caseFirstPage(scroll));
  }, { capture: true, passive: true });
  window.addEventListener('resize', () => { caseFoot(true); caseInList(); });
  document.addEventListener('change', (event) => {
    if (event.target instanceof HTMLInputElement && event.target.closest('#review-case .decision-row')) caseSaidRead(true);      // a choice: the lines say what it does
    if (event.target instanceof HTMLInputElement && event.target.name === 'case-view') caseChosen = { of: selectedCase(), view: event.target.value };
    if (event.target.closest('.language-switch') && document.getElementById('review-case')) caseKept.top = document.getElementById('review-case').scrollTop;
    caseLaidOut();
  }, true);
  document.addEventListener('input', (event) => {
    const at = caseFields().indexOf(event.target);
    if (at >= 0) caseKept.typed[at] = event.target.value;
  }, true);
  document.addEventListener('focusout', () => setTimeout(caseLaidOut, 0), true);
  document.addEventListener('keydown', caseMoved, true);
  document.addEventListener('keydown', (event) => {      // through the words of a point, which choose nothing: a choice is saved at once
    const choices = event.target instanceof HTMLInputElement ? caseChoices(event.target.closest('#review-case .decision-row')) : [];
    const at = choices.indexOf(event.target);
    const to = { ArrowRight: at + 1, ArrowDown: at + 1, ArrowLeft: at - 1, ArrowUp: at - 1, Home: 0, End: choices.length - 1 }[event.key];
    if (at < 0 || to === undefined) return;
    event.preventDefault();
    choices[(to + choices.length) % choices.length].focus();
    caseStops();
  }, true);
  document.addEventListener('pointerdown', caseMoved, true);
  // A double click on a button that ends a case is one press: where its answer is in before the second click comes, "Volgende zaak openen"
  // stands under the pointer, and that click would take the answer away unread and open the next case.
  document.addEventListener('click', (event) => {
    const press = event.detail > 1 && event.target instanceof Element && event.target.closest('#review-close > .row button, #review-ended button, #review-case-recheck, #review-place-go');
    if (!press) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    caseGoes(press);                               // its second pointerdown said that the buyer went on
  }, true);
  document.addEventListener('click', (event) => {      // to an open point from the message: the points first, then the press of the page
    if (caseMessage.on && event.target instanceof Element && event.target.closest('#review-next-point')) caseMessageShown(false);
  }, true);
  document.addEventListener('keydown', (event) => { if (event.key === 'Enter' && caseFields().includes(event.target)) caseSaidRead(true); }, true);
  document.addEventListener('click', (event) => {      // a press on a page, which the page library has a use of its own for
    const frame = event.target instanceof Element && event.target.closest('#review-documents .gallery-item, #overview-case-pages .gallery-item');
    if (!frame) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (event.detail < 2) casePageOpened(frame.querySelector('img'));
  }, true);
  document.addEventListener('click', (event) => {
    const block = event.target instanceof Element && event.target.closest('#review-case-recheck') && !caseAgain.sure && document.getElementById('review-again');
    if (!block) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    Array.from(block.querySelectorAll('*')).pop()?.dispatchEvent(new CustomEvent('case-again', { bubbles: true }));
  }, true);
  document.addEventListener('click', (event) => {
    if (!(event.target instanceof Element)) return;
    const fold = event.target.closest('#review-case summary');
    if (fold) caseKept.open[caseFolds().indexOf(fold.parentElement)] = !fold.parentElement.open;       // as the press will leave it
    const press = event.target.closest('button');
    if (!press) return;
    if (press.matches('#review-close > .row button, #review-undo button, #review-place-go, #review-case-recheck')) caseSaidRead(false);     // its answer may be the one before it again
    if (press.closest('#review-case .decision-help-field, #review-own-acts')) caseSaidRead(true);        // what the close asked for is being done
    if (press.matches('.case-open-page')) casePageOpened(casePageInView(press.parentElement));
    else if (press.matches('#review-again [data-act]')) caseAgainAnswered(press.dataset.act === 'again-yes');
    else if (press.matches('.case-order')) caseOrderPicked(press);
    else if (press.dataset.act === 'case-message' || press.dataset.act === 'case-points') caseMessageShown(press.dataset.act === 'case-message');
    else if (press.dataset.act === 'case-other') caseOther(press.closest('[data-case]')?.dataset.case);
    else if (press.matches('.ia-other-case [data-ia-go]')) caseSought(press.closest('[data-case]').dataset.case);
    else if (press.dataset.act === 'case-overview') caseOverview();
    else if (press.matches('#review-views button') && document.querySelector('#review-ended .case-ended')) caseRead();
    else if (press.dataset.act === 'case-next') { caseLeft = 'next'; if (!carrierPressed('#review-next')) carrierPressed('#review-oldest'); }
    else caseGoes(press);
  });
"""
JS = JS.replace("__CASE_WORDS__", json.dumps({language: {"openPage": words["open_page"], "pressPage": words["press_page"], "cases": words["review_cases"]} for language, words in STRINGS.items()}, ensure_ascii=False))
JS = JS.replace("__CASE_ICONS__", json.dumps({"open": _OPEN_PAGE}))
