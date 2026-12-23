"""The style rules of the set-up parts of the settings tab (the section "Extra functies", the block "Klaar voor gebruik?", the self-test,
"Hulp nodig?", the chip of who helps and the sentence about the authorization limit). aid/review/look.py joins SETUP_CSS into PAGE_CSS.
The rules use the tokens of the page (--ia-*), so that every look keeps its own colours."""

SETUP_CSS = """
#extras-intro { max-width: 70ch; margin: 0 0 6px; color: var(--ia-muted); }
#extras-note { min-height: 24px; margin: 0 0 4px; }
#extras-rows .ia-extra-head { margin: 14px 0 2px; }
#extras-rows .ia-extra-row { margin: 0; }
#extras-rows .ia-need-block { margin: -2px 0 0 0; padding: 0 0 0 4px; }
#extras-rows .ia-need-block .html-container { padding: 0; }
.ia-need { display: flex; align-items: center; gap: 6px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
.ia-need .ia-icon { flex: none; width: 14px; height: 14px; }
.ia-need.tone-done .ia-icon { color: var(--ia-done); }
.ia-need.tone-attention .ia-icon { color: var(--ia-attention); }
.ia-need.tone-attention { color: var(--ia-ink); }
#extras-rows .ia-extra-under { margin: 0 0 6px 28px; padding-left: 12px; border-left: 2px solid var(--ia-line-strong); }
#extra-holidays { width: auto; margin: 2px 0 0 0; }
#ready-fold { margin: 46px 0 12px; }        /* under the refresh button, which stands at the top right of the section */
#ready-fold > .label-wrap { font-weight: 600; }
#ready-rows .html-container { padding: 0; }
#ready-rows .ia-status-row { display: grid; grid-template-columns: 200px minmax(0, 1fr) auto; column-gap: 16px; align-items: start; padding: 8px 0;
  border-bottom: 1px solid var(--ia-line); font-size: 15px; line-height: 22px; }
#ready-rows .ia-status-label { grid-column: 1; grid-row: 1 / span 2; font-weight: 600; }
#ready-rows .ia-status-state { grid-column: 2; grid-row: 1; display: inline-flex; align-items: center; gap: 6px; font-weight: 600; }
#ready-rows .ia-status-detail { grid-column: 2; grid-row: 2; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
#ready-rows .ia-status-action { grid-column: 3; grid-row: 1 / span 2; align-self: center; }
#ready-rows .tone-done .ia-status-state { color: var(--ia-done); }
#ready-rows .tone-attention .ia-status-state { color: var(--ia-attention); }
#ready-rows .tone-problem .ia-status-state { color: var(--ia-problem); }
.ia-ready-go { font: inherit; font-size: 13px; padding: 3px 10px; color: var(--ia-ink); background: none; border: 1px solid var(--ia-line-strong);
  border-radius: 6px; cursor: pointer; white-space: nowrap; }
.ia-ready-go:hover, .ia-ready-go:focus-visible { border-color: var(--ia-ink); }
#selftest-block, #help-contact-block { margin: 14px 0 0; max-width: 760px; }
#selftest-button, #support-button { flex: 0 0 auto; width: auto; min-width: 0; white-space: nowrap; }
#selftest-answer, #support-answer { align-self: center; }
#rules-compact .ia-rules-limit.ia-limit-unset p { color: var(--ia-attention); font-weight: 600; }
#settings-restore-row { align-items: center; gap: 12px; margin: 0 0 8px; flex-wrap: nowrap; }
#settings-restore { flex: 0 0 auto; width: auto; min-width: 0; white-space: nowrap; }
#settings-restore-note { align-self: center; }
#help-chip { flex: 0 0 auto; width: auto; align-self: center; position: relative; z-index: 30; overflow: visible; }
#test-mode-chip .html-container, #help-chip .html-container { padding: 0; }          /* the chips' blocks are as wide as the chips */
#test-mode-chip + #help-chip { margin-left: -4px; }        /* 8 px between the two chips, where the head's gap is 12 px */
.ia-chip-help summary { cursor: pointer; list-style: none; }
.ia-chip-help summary::-webkit-details-marker { display: none; }
.ia-chip-help summary.ia-chip { box-shadow: inset 0 0 0 1px var(--ia-line-strong); color: var(--ia-ink); }
.ia-chip-help summary:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.ia-chip-box { position: absolute; top: calc(100% + 8px); right: 0; z-index: 30; width: max-content; max-width: 340px; padding: 10px 14px;
  text-align: left; font-size: 14px; line-height: 20px; color: var(--ia-ink); background: var(--ia-surface);
  border: 1px solid var(--ia-line-strong); border-radius: var(--ia-radius-m); box-shadow: var(--ia-shadow); overflow-wrap: break-word; }
.ia-chip-box p { margin: 0; }
.ia-chip-box .ia-chip-where { margin-top: 4px; font-size: 13px; color: var(--ia-muted); }
.ia-chip-help .ia-chip-full { display: none; }
@media (min-width: 1600px) {
  .ia-chip-help.ia-chip-fits .ia-chip-short { display: none; }
  .ia-chip-help.ia-chip-fits .ia-chip-full { display: inline-block; }
}
/* the words "Proefstand aan" stand beside their icon while the head has room for them: from 1360 px, and from 1500 px with "Hulp" beside it */
@media (max-width: 1499.98px) {
  #test-mode-chip:has(+ #help-chip .ia-chip-help) .ia-chip-word { display: none; }
  #test-mode-chip:has(+ #help-chip .ia-chip-help) .ia-chip { padding: 2px 8px; }
}
@media (max-width: 1359.98px) {
  #test-mode-chip .ia-chip-word { display: none; }
  #test-mode-chip .ia-chip { padding: 2px 8px; }
}
#advised-block { border: 1px solid var(--ia-line-strong); border-radius: 8px; padding: 6px 14px 10px; margin: 6px 0 8px; max-width: 760px;
  gap: 6px; }
#advised-block .ia-extra-head { margin: 0; }
#advised-button, #advised-back { flex: 0 0 auto; width: auto; }
#advised-answer { max-height: none; }          /* the names that went on are read whole */
.ia-advised-line p { font-size: 13px; line-height: 18px; color: var(--ia-muted); }
/* the word through a variable: the page library puts its own classes before a rule, so a second rule for English would lose to the first */
:root { --ia-advised-word: "Aanbevolen"; }
:root[lang="en"] { --ia-advised-word: "Advised"; }
.ia-advised label > span::after { content: var(--ia-advised-word); margin-left: 8px; padding: 0 8px; border: 1px solid var(--ia-line-strong);
  border-radius: 10px; font-size: 12px; font-weight: 600; color: var(--ia-muted); vertical-align: 1px; }
.ia-extra-button { width: auto; align-self: flex-start; }
@media (max-width: 1099.98px) { #ready-fold { margin-top: 0; } }
"""
