"""The style rules of what a point and its case say to help with a decision (package P32), which aid/review/look.py joins into PAGE_CSS: the
facts of a point, the note of the AI service and the closed fold "Uitleg" (aid/review/point_facts.py); the digits on the choices and the line that
decides every open point (the setting review_shortcuts, aid/review/page.py); what stands once above the points: a reason about the whole case,
what the assistant already did, the notes of the confirmation (aid/review/notes_view.py); the question that a reply answers; and the messages that
closing the case sends, in the place of the points (aid/review/ai_message.py). The place of a point's own parts is that of
aid/review/view_case.py: under the name of the point, 34 px in from the edge. The rules use the tokens of the page (--ia-*), so that every
look keeps its own colours. No colour stands inside @media, as aid/review/looks.py repeats those of a look after it."""

POINTS_CSS = """
/* what stands above the points: a reason about the whole case, as a notice; what the assistant already did, in quiet lines */
#review-panel #review-entered, #review-panel #review-after { flex: none; min-height: fit-content; }
#review-panel #review-entered .prose, #review-panel #review-after .prose { overflow-wrap: break-word; }
/* what the last close did, once, above the case that opened by itself after it */
#review-panel .case-after { display: grid; grid-template-columns: 20px minmax(0, 1fr); gap: 0 10px; padding: 0 0 12px; color: var(--ia-muted); }
#review-panel #review-after .case-after * { color: inherit; }      /* the library gives each word and each stroke of an icon in it the ink */
#review-panel #review-after .case-after > .ia-icon { width: 18px; height: 18px; color: var(--ia-done); }
#review-panel #review-after .case-after.tone-attention > .ia-icon { color: var(--ia-attention); }
#review-panel .case-after p { margin: 0; font-size: 13px; line-height: 18px; }
#review-panel #review-after .case-after b { font-weight: 600; color: var(--ia-ink); }
#review-panel #review-after .case-after .ia-go { color: var(--ia-ring); padding: 3px 0; font-size: 13px; line-height: 18px; text-decoration: none; vertical-align: middle; }
#review-panel #review-after .case-after .ia-go:hover { text-decoration: underline; }
#review-panel .case-outside { padding: 4px 0 8px; }
#review-panel .ia-notes { display: grid; grid-template-columns: 20px minmax(0, 1fr); gap: 0 10px; padding: 10px 14px; font-size: 13px; line-height: 18px; color: var(--ia-ink); background: var(--ia-soft); border-radius: var(--ia-radius-m); }
#review-panel .ia-notes.tone-attention { background: var(--ia-attention-tint); }
#review-panel .ia-notes > .ia-icon { width: 18px; height: 18px; margin-top: 1px; }
#review-panel .ia-notes p { margin: 0; overflow-wrap: break-word; }
#review-panel .ia-notes p + p, #review-panel .ia-notes details > p { margin-top: 4px; }
#review-panel .ia-notes b { display: block; font-size: 14px; line-height: 20px; font-weight: 600; }
#review-panel .ia-notes.tone-attention > .ia-icon, #review-panel .ia-notes.tone-attention > div > p:first-child > b { color: var(--ia-attention); }
#review-panel .ia-notes q { quotes: "“" "”"; }
#review-panel .ia-note-linked { margin: 4px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .decision-above { padding: 4px 0 8px; }
#review-panel .decision-above .ia-notice { grid-template-columns: 20px minmax(0, 1fr); align-items: start; padding: 10px 14px; font-size: 13px; line-height: 18px; }
#review-panel .decision-above .ia-notice > .ia-icon { margin-top: 1px; }
#review-panel .decision-above .ia-notice b { display: block; font-size: 14px; line-height: 20px; }
#review-panel .decision-above .ia-notice > .ia-other-case { grid-column: 2; }
#review-panel .ia-done { padding: 2px 0 8px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .ia-done p { margin: 0; overflow-wrap: break-word; }
#review-panel .block.ia-shortcuts-mark { display: none; }
#review-panel .case-shared .ia-sum { padding-top: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .case-shared .ia-sum.is-other { font-weight: 600; color: var(--ia-attention); }

/* the line that decides every open point: words, and each choice as a press in the line */
#review-panel .decision-bulk { flex-wrap: wrap; align-items: baseline; gap: 0 8px; min-height: 28px; padding: 0 0 4px; }
#review-panel[data-bulk='off'] .decision-bulk { display: none; }
#review-panel .decision-bulk .block { flex: 0 0 auto; width: auto; min-width: 0; }
#review-panel .decision-bulk .decision-bulk-title p { margin: 0; font-size: 13px; line-height: 24px; color: var(--ia-ink); }
#review-panel .decision-bulk button { position: relative; flex: 0 0 auto; width: auto; min-width: 0; min-height: 24px; padding: 0; font-size: 13px; line-height: 24px; font-weight: 600; color: var(--ia-ring); background: none; border: 0; border-radius: var(--ia-radius-s); box-shadow: none; }
#review-panel .decision-bulk button:hover { background: none; text-decoration: underline; }
#review-panel .decision-bulk button:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 1px; }
#review-panel .decision-bulk button:not(:last-child)::after { content: "·"; position: absolute; right: -6px; color: var(--ia-muted); }
#review-panel .decision-bulk-note .prose p { margin: 0 0 8px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
/* the digits of the keys, on the point that they choose for: the first one that is open */
#review-panel .decision-row:not(:has(.wrap > label > input:checked)):not(.decision-row:not(:has(.wrap > label > input:checked)) ~ .decision-row) .wrap > label[data-key]::after { content: attr(data-key); margin-left: 3px; font-size: 10px; line-height: 12px; color: var(--ia-muted); vertical-align: super; }

/* the facts of a point under its values; the press that opens the rest under them stands in the head, beside the one that shows the line */
#review-panel .decision-what { position: relative; }
#review-panel .decision-what:has(.ia-point-fold) .ia-point-head > strong { padding-right: 52px; }
#review-panel .decision-what .ia-point-facts { padding-left: 34px; overflow-wrap: break-word; color: var(--ia-ink); }
#review-panel .decision-what .ia-point-value em, #review-panel .decision-what .ia-point-value strong > em { font-size: 13px; font-style: normal; font-weight: 400; color: var(--ia-muted); }
#review-panel .decision-what .ia-point-newer { margin-top: 4px; padding-left: 34px; font-weight: 600; color: var(--ia-attention); }
#review-panel .ia-other-case { white-space: nowrap; }
#review-panel .ia-other-case .ia-go { font-size: 13px; line-height: 18px; }
#review-panel .ia-point-fold { padding-left: 34px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .ia-point-fold > summary { position: absolute; top: 0; right: 0; padding: 3px 0; list-style: none; font-weight: 600; color: var(--ia-ring); cursor: pointer; }
#review-panel .decision-what:has(.ia-show-evidence) .ia-point-fold > summary { right: 46px; }
#review-panel .ia-point-fold > summary::-webkit-details-marker { display: none; }
#review-panel .ia-point-fold > summary:hover { text-decoration: underline; }
#review-panel .ia-point-fold > :not(summary) { margin: 4px 0 0; padding-left: 0; overflow-wrap: break-word; }
/* the words of the AI service on a line, where the buyer must read them */
#review-panel .ia-point-model { margin-top: 2px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .decision-what .ia-point-model { padding-left: 34px; }
#review-panel .ia-point-fold .ia-point-model { padding-left: 0; }
#review-panel .ia-point-model p { margin: 0; overflow-wrap: break-word; }
#review-panel .ia-model-text { font-style: italic; }
#review-panel div.ia-model-text { margin: 4px 0 0; white-space: pre-wrap; overflow-wrap: break-word; }
#review-panel p.ia-model-mismatch { margin: 2px 0 0; color: var(--ia-attention); }
#review-panel .case-free { margin: 8px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel :is(.case-free, .ia-done, .ia-notes) summary { width: max-content; max-width: 100%; padding: 3px 0; font-weight: 600; color: var(--ia-ring); cursor: pointer; }
#review-panel .row-write p { margin: 6px 0 0; font-size: 13px; line-height: 18px; overflow-wrap: break-word; color: var(--ia-muted); }

/* the question that a reply answers, and the rest of a long one, each behind a press under it */
#review-panel :is(.ia-reply-question, .ia-reply-more) > summary { width: max-content; max-width: 100%; padding: 3px 0; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-ring); cursor: pointer; }
#review-panel .ia-reply-question .ia-reply-text { font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .ia-reply-more[open] > summary { display: none; }

/* a message that may have left: its two answers are read before one is chosen, so each has a row of its own */
#review-case .decision-row .ia-seg-stacked > .wrap:not(.hide) { flex-direction: column; }
#review-case .decision-row .ia-seg-stacked > .wrap > label { flex: none; width: 100%; box-sizing: border-box; }

/* the messages that closing the case sends, in the place of the points while the panel shows them (data-view, set by the script of
   aid/review/view_case.py); with more than one a line between them. Under the text what the AI service has to do with it, and its presses */
#review-panel:not([data-view="message"]) :is(#review-outgoing, #review-own-edit, #review-ai-write, #review-ai-standard, #review-own) { display: none; }
#review-panel[data-view="message"] #review-case > :not(.column:has(> #review-outgoing)), #review-panel[data-view="message"] #review-case > .column > :not(#review-outgoing, #review-own-edit, #review-ai-write, #review-ai-standard, #review-own) { display: none; }
#review-panel[data-view="message"] #review-case > .column { display: flex; flex-flow: row wrap; align-items: baseline; gap: 0 20px; }
#review-panel[data-view="message"] #review-case #review-outgoing { flex: 1 0 100%; min-width: 0; }
#review-panel .ia-messages > .ia-notice { margin: 6px 0 0; padding: 10px 14px; }
#review-panel .ia-outgoing { padding: 10px 0; font-size: 13px; line-height: 18px; }
#review-panel .ia-outgoing + .ia-outgoing { border-top: 1px solid var(--ia-hair); }
#review-panel .ia-outgoing-to { margin: 0; overflow-wrap: break-word; color: var(--ia-muted); }
#review-panel .ia-outgoing-subject { margin: 2px 0 10px; font-size: 14px; line-height: 20px; font-weight: 600; overflow-wrap: break-word; color: var(--ia-ink); }
#review-panel .ia-outgoing .ia-reply-text { font-size: 13px; line-height: 18px; }
#review-panel .ia-ai-note { margin: 10px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-panel .ia-own-kept { margin: 10px 0 0; }
#review-panel .ia-own-kept > summary { width: fit-content; font-size: 13px; line-height: 24px; font-weight: 600; color: var(--ia-ring); cursor: pointer; }
/* while the buyer writes the message himself its fields stand in its place, and the presses under it wait */
#review-panel #review-case > .column:has(> #review-own) :is(.ia-outgoing, #review-own-edit, #review-ai-write, #review-ai-standard) { display: none; }
#review-panel[data-view="message"] #review-case #review-own { flex: 1 0 100%; min-width: 0; gap: 10px; padding: 10px 0; }
#review-panel .ia-own-note { margin: 0; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-problem); }
#review-panel #review-own-acts { gap: 8px; justify-content: flex-start; }
#review-panel #review-own-acts > button { flex: 0 0 auto; min-width: 0; }
#review-panel .ia-ai-part { padding: 0 2px; color: inherit; background: var(--ia-accent-tint); border-bottom: 1px solid var(--ia-ring); }
#review-panel :is(#review-own-edit, #review-ai-write, #review-ai-standard) { flex: 0 0 auto; width: auto; min-width: 0; min-height: 24px; margin: 0; padding: 0; font-size: 13px; line-height: 24px; font-weight: 600; color: var(--ia-ring); background: none; border: 0; box-shadow: none; }
#review-panel :is(#review-own-edit, #review-ai-write, #review-ai-standard):hover { background: none; text-decoration: underline; }
#review-panel :is(#review-own-edit, #review-ai-write, #review-ai-standard):focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 1px; }
"""
