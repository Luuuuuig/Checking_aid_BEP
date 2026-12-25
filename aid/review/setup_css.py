"""The style rules of two set-up parts of the page: the notice of a settings file that cannot be read, above the settings, and the sign of
who helps, in the bar. Those of "Extra functies" stand in aid/review/view_extras.py and those of "Stand van de assistent" in
aid/review/view_exact.py. aid/review/look.py joins SETUP_CSS into PAGE_CSS.
The rules use the tokens of the page (--ia-*), so that every look keeps its own colours."""

SETUP_CSS = """
/* the notice of a settings file that cannot be read: one band above the list and the section, with its line at the left and the button
   that puts the last working version back at its end; after the press the answer is the band. No room while there is nothing to say. In a
   glass look the band is a pane like the list and the section, with the same room around it. */
.page-tabs > .tabitem > .column:has(> #settings-file-line .prose p), .page-tabs > .tabitem > .column:has(> #settings-restore-row) { display: grid; grid-template: "line act" auto "all all" minmax(0, 1fr) / minmax(0, 1fr) auto; height: 100%; }
.page-tabs > .tabitem > .column:has(> #settings-file-line .prose p) > #settings-sections, .page-tabs > .tabitem > .column:has(> #settings-restore-row) > #settings-sections { grid-area: all; height: auto; min-height: 0; }
#settings-file-line, #settings-restore-row { box-sizing: border-box; width: auto; min-height: 56px; margin: var(--ia-out) var(--ia-out) 0; padding: 8px 20px; border: 0; border-radius: var(--ia-pane-r, 0px); background: var(--ia-problem-tint); }
#settings-file-line { grid-area: line; align-content: center; }
#settings-file-line:has(+ #settings-restore-row) { margin-right: 0; border-start-end-radius: 0; border-end-end-radius: 0; }
#settings-file-line:has(.prose p) + #settings-restore-row { margin-left: 0; border-start-start-radius: 0; border-end-start-radius: 0; }
#settings-file-line:not(:has(.prose p)) { display: none; }
#settings-file-line .prose p { display: flex; align-items: flex-start; gap: 10px; max-width: none; margin: 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); }
#settings-file-line .prose p::before { content: ""; flex: none; width: 18px; height: 18px; margin-top: 1px; background: var(--ia-problem); mask: var(--ia-sign-problem) 50% 50% / contain no-repeat; }
#settings-file-line .prose strong { font-weight: 500; color: inherit; }
#settings-restore-row { grid-area: act; display: flex; flex-wrap: nowrap; justify-content: flex-end; align-items: center; gap: 16px; }
#settings-file-line:not(:has(.prose p)) + #settings-restore-row { grid-area: 1 / 1 / auto / -1; justify-content: flex-start; }
#settings-restore-row:has(> .tone-done) { background: var(--ia-done-tint); }
#settings-restore { flex: none; order: 2; width: auto; min-width: 0; min-height: 36px; padding: 7px 16px; font-size: 14px; line-height: 20px; white-space: nowrap; }
#settings-restore-note { flex: 0 1 auto; width: auto; }
#settings-restore-note:not(:has(p)) { display: none; }
#settings-restore-note .prose p { max-width: none; font-size: 14px; line-height: 20px; }
@media (max-width: 1099.98px) {
  .page-tabs > .tabitem > .column:has(> #settings-file-line .prose p), .page-tabs > .tabitem > .column:has(> #settings-restore-row) { grid-template: "line" auto "act" auto "all" 1fr / minmax(0, 1fr); flex-shrink: 0; height: auto; min-height: 100%; }
  .page-tabs > .tabitem > .column:has(> #settings-file-line .prose p) > #settings-sections, .page-tabs > .tabitem > .column:has(> #settings-restore-row) > #settings-sections { min-height: auto; }
  #settings-file-line#settings-file-line:has(+ #settings-restore-row) { margin-right: var(--ia-out); border-radius: var(--ia-pane-r, 0px) var(--ia-pane-r, 0px) 0 0; }
  #settings-file-line + #settings-restore-row { min-height: auto; justify-content: flex-start; flex-wrap: wrap; }
  #settings-file-line#settings-file-line:has(.prose p) + #settings-restore-row { margin: 0 var(--ia-out); padding: 0 20px 10px 48px; border-radius: 0 0 var(--ia-pane-r, 0px) var(--ia-pane-r, 0px); }
}
@media (forced-colors: active) {
  #settings-file-line, #settings-restore-row { border-bottom: 1px solid CanvasText; }
  #settings-file-line .prose p::before { forced-color-adjust: none; background: CanvasText; }
}
/* who helps: the third sign at the foot of the bar, in the form of the two above it (ia-sig), whose box opens beside the bar */
#help-chip > .html-container, #help-chip .html-container { padding: 0; overflow: visible; }
.ia-help-sign > summary { box-sizing: border-box; list-style: none; }
.ia-help-sign > summary::-webkit-details-marker { display: none; }
.ia-help-box { position: absolute; bottom: 0; left: calc(100% + 6px); z-index: 30; box-sizing: border-box; width: max-content; min-width: 220px; max-width: 320px; padding: 12px 16px 8px; text-align: left; font-size: 14px; line-height: 20px; color: var(--ia-ink); background: var(--ia-surface); border: 1px solid var(--ia-line-strong); border-radius: var(--ia-radius-m); box-shadow: var(--ia-shadow); overflow-wrap: break-word; }
.ia-help-box p { margin: 0; color: var(--ia-muted); }
.ia-help-box p:has(> b) { color: var(--ia-ink); }
.ia-help-box b { font-weight: 600; }
.ia-help-box .ia-go { margin-top: 4px; }
@media (max-width: 559.98px) {
  .ia-help-box { top: calc(100% + 8px); right: 0; bottom: auto; left: auto; max-width: 260px; }
}
"""
