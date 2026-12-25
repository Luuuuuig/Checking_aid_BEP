"""The style rules and the script of what "In Exact invoeren" has more with the switch hand_helpers ("Alles per inkooporder", data of
aid/review/order_blocks.py, HTML of aid/review/enter.py), which aid/review/look.py adds to the page's own (PAGE_CSS, PAGE_JS) after those of
aid/review/view_enter.py: the rows of an order, the field that searches them, the line of the ticks that a search hides, the link to the folder
of the confirmations, and the ways to take the last press back. The heads of the views carry .is-orders while the switch is on; without it
nothing of this shows. The script rides on the one of the view: the ticks are its ticks, and the search only hides whole orders, after which
the tick box of the head works on what shows. It asks the server nothing itself, but presses the page's own buttons out of sight.
"""
import json

from aid.review.view_enter import pieces

# The answers of a press by what they say of "Laatste keer terugnemen" (last_undone of aid/review/page.py): after the first there is a press
# to take back, after the second there is none left. "folder" are those of the link to the folder, whose press may give the same one again.
_SAYS = {"took": ("hand_entered_one", "hand_entered_many", "hand_dropped_one", "hand_dropped_many", "blk_steps_done_", "pricelist_dropped_note"),
         "back": ("blk_undone_", "blk_undo_none", "hand_reopen_not"), "folder": ("blk_folder_opened", "blk_folder_not_opened")}
SAYS = {what: pieces(starts) for what, starts in _SAYS.items()}

CSS = """
/* the switch hand_helpers. The rows of an order: the line of the order they change stands in the first column, the steps of its confirmation
   take the whole width, and so does the description of a new line, which has no value before it */
.is-orders td.ia-enter-order { font-weight: 400; color: var(--ia-muted); }
.is-orders td.ia-enter-new { padding-right: 4px; }
.is-orders td.ia-enter-wide { grid-column: 2 / -1; }
.is-orders td.ia-enter-wide > b { font-weight: 600; }
.is-orders td.ia-enter-text { grid-column: 4 / 7; padding-right: 4px; }
.is-orders td.ia-enter-gone { grid-area: 1 / 4 / auto / 6; }                /* a new line to take away again: its description may go on under the old value */
.is-orders td.ia-enter-gone + td.ia-enter-old { grid-area: 1 / 5; }
.is-orders .ia-enter-note td:last-child { grid-column: 2 / -1; }
.ia-enter-days { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 10px; }
.is-orders tbody.ia-filtered, .ia-enter-none[hidden] { display: none; }
.ia-enter-none { padding: 14px 10px; }
.ia-enter-none > .ia-go { padding: 2px 0; font-size: 13px; }

/* the folder with the confirmations to attach: behind the line, and while an answer stands in the place of that line at the right end of it,
   under the buttons, as the next thing to do after an answer is often to attach one; beside the buttons where those stand under the line, and
   not while the line of the ticks that the search hides stands in that place */
#hand-work { --ia-enter-down: 0px; }
#hand-work:has(#hand-actions > .row > button:nth-of-type(5)) { --ia-enter-down: 8px; }
.ia-enter-folder { display: inline-flex; align-items: center; height: 20px; vertical-align: top; }
.ia-enter-folder > .ia-go { padding: 2px 0; font-size: 13px; line-height: 20px; }
#hand-work:has(:is(#hand-note, #hand-pricelist-download-note)[data-said="new"]) .ia-enter-head[data-view="open"] .ia-state:has(.ia-enter-folder) { position: relative; z-index: 1; display: flex; grid-area: said; justify-self: end; margin: var(--ia-enter-down) 0 0; }
#hand-work:has(:is(#hand-note, #hand-pricelist-download-note)[data-said="new"]) .ia-enter-head[data-view="open"] .ia-state:has(.ia-enter-folder) > .ia-icon, #hand-work:has(:is(#hand-note, #hand-pricelist-download-note)[data-said="new"]) .ia-enter-head[data-view="open"] .ia-state :has(> .ia-enter-folder) > :not(.ia-enter-folder) { display: none; }
#hand-work:has(:is(#hand-note, #hand-pricelist-download-note)[data-said="new"]):has(.ia-enter-hidden > :not([hidden])) .ia-enter-head[data-view="open"] .ia-state:has(.ia-enter-folder) { display: none; }

/* what went wrong with the folder, above the table, which then takes the height that is left */
:has(> .ia-enter-told) { display: flex; flex-direction: column; height: 100%; }
.ia-enter-told { flex: none; margin: 0 10px 12px; }
.ia-enter-told + .ia-enter-frame { flex: 0 1 auto; height: auto; min-height: 0; }

/* the search in the head of the work, and under the buttons the ticks that it hides, above what was copied */
#hand-find, #hand-find > .html-container, #hand-find > .html-container > div, .ia-enter-find { display: contents; }
#hand-work:not(:has(.is-orders)) #hand-find, #hand-work:has(.ia-enter-nothing) #hand-find, #hand-page[data-view]:not([data-view="open"]) #hand-find { display: none; }
#hand-work:has(.ia-enter-heads.is-orders) { --ia-enter-first: 36px; }              /* the height of the field, so that the line stands clear of it */
#hand-work:has(.ia-enter-heads.is-orders) #hand-actions > .row > button { min-width: 148px; }
.ia-enter-search { position: relative; grid-area: find; justify-self: end; align-self: start; box-sizing: border-box; width: 100%; max-width: 250px; min-width: 0; height: 36px; }
.ia-enter-search > .ia-icon { position: absolute; top: 10px; left: 10px; width: 16px; height: 16px; color: var(--ia-muted); pointer-events: none; }
.ia-enter-search > input { appearance: auto; box-sizing: border-box; width: 100%; height: 36px; margin: 0; padding: 7px 8px 7px 33px; font-family: inherit; font-size: 14px; line-height: 20px; color: var(--ia-ink); background: var(--ia-surface); border: 1px solid var(--ia-control); border-radius: var(--ia-radius-m); }
.ia-enter-search > input:hover { border-color: var(--ia-muted); }
.ia-enter-search > input:focus-visible { border-color: var(--ia-ring); outline: 2px solid transparent; box-shadow: 0 0 0 3px var(--ia-accent-tint); }
.ia-enter-search > span { position: absolute; top: 8px; left: 35px; right: 8px; overflow: clip; font-size: 14px; line-height: 20px; white-space: nowrap; text-overflow: ellipsis; color: var(--ia-muted); pointer-events: none; }
.ia-enter-search > input:not(:placeholder-shown) + span { opacity: 0; }
.ia-enter-hidden { grid-area: said; align-self: start; width: 0; min-width: 100%; margin: 5px 0 0; font-size: 13px; line-height: 18px; text-align: right; color: var(--ia-attention); }
.ia-enter-hidden > [hidden] { display: none; }
.ia-enter-hidden .ia-go { margin: -3px 0 -3px 6px; padding: 3px 0; font-size: 13px; line-height: 18px; }
#hand-work:has(.ia-enter-hidden > :not([hidden])) #hand-copy { margin-top: 23px; }

/* the way back of the last press: behind its answer, and as a button at the handled changes while there is a press to take back, where its
   answer then stands too (data-here, which the script writes) */
#hand-note > .ia-enter-undo { flex: none; font-size: 13px; line-height: 20px; }
#hand-note:has(> .ia-enter-undo) { display: flex; align-items: flex-start; gap: 14px; }
#hand-note[data-said="attention"]:has(> .ia-enter-undo) { justify-content: space-between; }
#hand-note > .ia-enter-undo > .ia-go { position: sticky; top: 0; margin: -2px 0; padding: 2px 0; font-size: 13px; line-height: 20px; }
#hand-page:not([data-back]) .ia-acts:has(> [data-enter-act="undo"]) { display: none; }
#hand-page[data-view="done"] #hand-note#hand-note[data-here="done"] { display: flex; }
#hand-work:has(#hand-note[data-here="done"][data-said="new"]) .ia-enter-head[data-view="done"] .ia-state { display: none; }
@media (max-width: 799.98px) {
  #hand-work { --ia-enter-down: 8px; }
  .ia-enter-hidden { text-align: left; }
}
@media (max-width: 559.98px) {
  .is-orders .ia-enter-row:not(.is-alone) > td.ia-enter-order { display: block; }
  .is-orders tr > td.ia-enter-text { grid-column: 3 / 6; }
  .is-orders tr > td.ia-enter-wide { grid-column: 2 / -1; }
  .is-orders tr > td.ia-enter-gone { grid-area: auto / 3; }
  .is-orders tr > td.ia-enter-gone + td.ia-enter-old { grid-area: auto / 4; }
}
"""

JS = """
  // the switch hand_helpers ("Alles per inkooporder", aid/review/order_blocks_look.py): the search over the orders, the folder of the
  // confirmations, and the last press taken back
  const orderSays = __ORDER_SAYS__;
  const orderSaid = (what, text) => orderSays[what].some((words) => text.includes(words));
  // the field keeps what was typed, as no handler draws it again; the address of the page and a link to this tab can fill it
  const orderFind = { begun: false, asked: null, term: '', shown: 0, read: '' };
  const orderFound = () => {
    const field = document.getElementById('hand-search');
    if (!field) return;
    if (!orderFind.begun) {
      orderFind.begun = true;
      field.value = orderFind.asked ?? (new URLSearchParams(window.location.search).get('order') || '');
    }
    const orders = Array.from(document.querySelectorAll('#hand-table tbody[data-search]')), read = enterRead('#hand-table');
    const found = () => {
      const words = field.value.trim().toLowerCase().split(/\\s+/).filter(Boolean);
      return orders.filter((order) => words.every((word) => order.dataset.search.includes(word)));
    };
    let shown = found();
    // the last order that was found is done: the search goes, or the list would say that nothing is found while the rest still waits
    if (orders.length && !shown.length && read !== orderFind.read && orderFind.shown && orderFind.term === field.value) {
      field.value = '';
      shown = found();
    }
    Object.assign(orderFind, { term: field.value, shown: shown.length, read });
    orders.forEach((order) => { if (order.classList.contains('ia-filtered') === shown.includes(order)) order.classList.toggle('ia-filtered'); });
    const none = document.querySelector('#hand-table .ia-enter-none');
    if (none && none.hidden !== (shown.length > 0)) none.hidden = shown.length > 0;
  };
  const orderAsked = (text, view = 'open') => {                  // those words in the search, in the view that holds them
    const field = document.getElementById('hand-search');
    orderFind.asked = text;
    if (field) field.value = text;
    orderFind.begun = Boolean(field);            // a tab that was never open has no field yet: it takes the words when it comes
    enterSeen(view);
    orderSync();
  };
  // A press on another tab leads to what it names: this tab, with those words in the search. A price list stands under the orders of its
  // supplier: it comes to the top of the table, also once the opened tab has read the list again.
  const orderSought = (text, listed = false, view = 'open') => {
    const ends = Date.now() + 5000;
    orderAsked(text, view);
    placeOpened('invoeren');
    let read = null;
    const go = () => {
      const tick = document.querySelector('#hand-table tbody:not(.ia-filtered) input[data-group^="list:"]'), table = tick && tick.closest('.ia-enter-frame');
      if (shownNow(tick) && enterRead('#hand-table') !== read) {
        read = enterRead('#hand-table');
        table.scrollTop += tick.closest('tbody').getBoundingClientRect().top - table.querySelector('thead').getBoundingClientRect().bottom;
      }
      if (Date.now() < ends) setTimeout(go, 100);
    };
    if (listed) go();
  };
  const orderHidden = () => {                                    // the ticks that the search hides, or how many of them "Selectie wissen" cleared
    const line = document.getElementById('hand-hidden');
    if (!line) return;
    const hidden = enterTicks(enterTables[0]).filter((tick) => tick.checked && tick.closest('.ia-filtered')).length;
    const counts = { hidden, cleared: hidden ? 0 : enterHand.cleared };
    line.querySelectorAll('[data-said]').forEach((said) => {
      const count = counts[said.dataset.said];
      said.querySelectorAll('[data-enter-n]').forEach((place) => { if (place.textContent !== String(count)) place.textContent = String(count); });
      if (said.hidden !== !count) said.hidden = !count;
    });
  };
  const orderBack = { can: false, text: '', read: '' };
  const orderTaken = () => {                                     // whether there is a press to take back, and the link to do so behind its answer
    const page = document.getElementById('hand-page'), note = document.getElementById('hand-note'), prose = note && note.querySelector('.prose');
    if (!prose) return;
    const text = prose.textContent.trim(), read = enterRead('#hand-table');
    if (text && (text !== orderBack.text || read !== orderBack.read)) {
      if (orderSaid('took', text)) orderBack.can = true;
      else if (orderSaid('back', text)) orderBack.can = false;
    }
    Object.assign(orderBack, { text, read });
    const on = orderBack.can && Boolean(document.querySelector('.ia-enter-heads.is-orders')), link = note.querySelector(':scope > .ia-enter-undo');
    if (page.hasAttribute('data-back') !== on) page.toggleAttribute('data-back', on);
    const made = document.getElementById('hand-undo-link');
    if (link && !(on && orderSaid('took', text))) link.remove();
    else if (!link && made && on && orderSaid('took', text)) {
      const behind = made.cloneNode(true);
      behind.removeAttribute('id');
      behind.hidden = false;
      behind.className = 'ia-enter-undo ia-both';
      note.appendChild(behind);
    }
  };
  const orderSync = () => {
    if (!document.querySelector('.ia-enter-heads.is-orders, #hand-page[data-back]')) return;      // the switch is off
    orderFound();
    enterTables.slice(0, 1).forEach(enterTicked);
    orderHidden();
    orderTaken();
  };
  Object.assign(enterActs, {
    folder: () => {
      const note = enterNotes[0];
      carrierPressed('#hand-open-folder');
      if (orderSaid('folder', note.text)) { note.old = false; enterNoted(note); }      // the same answer again, which the page does not write twice
    },
    undo: () => {
      const note = document.getElementById('hand-note'), here = enterView;
      carrierPressed('#hand-undo-last');
      if (note) note.dataset.here = here;
      if (here !== 'open') enterFocused('#hand-views .ia-item[data-value="' + here + '"]');
    },
    wipe: () => { carrierPressed('#hand-tick-none'); enterFocused('#hand-search'); setTimeout(orderSync, 60); },
    unfind: () => {
      const field = document.getElementById('hand-search');
      field.value = '';
      field.focus({ preventScroll: true });
      orderSync();
    },
  });
  orderSync();
  new MutationObserver(orderSync).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'data-read'] });
  document.addEventListener('input', (event) => {
    if (event.target instanceof Element && event.target.matches('#hand-search')) orderSync();
  }, true);
  document.addEventListener('change', (event) => {
    if (event.target instanceof Element && event.target.matches('#hand-table input, #hand-rows input')) setTimeout(orderSync, 0);
  });
  document.addEventListener('click', (event) => {
    const go = event.target instanceof Element ? event.target.closest('a[href*="tab=invoeren"]') : null;
    if (!go) return;                             // "Naar In Exact invoeren" under the answer of a close: this tab, with that order found
    event.preventDefault();
    orderSought(new URL(go.getAttribute('href'), window.location.href).searchParams.get('order') || '', false, go.dataset.enterView || 'open');
  });
  document.addEventListener('click', (event) => {               // a case of the start page: the page opens the tab, here its list and its order
    const go = event.target instanceof Element ? event.target.closest('[data-enter-view] [data-ia-go]') : null;
    const work = go && go.closest('[data-enter-view]');
    if (work) orderAsked(work.dataset.order, work.dataset.enterView);
  });
""".replace("__ORDER_SAYS__", json.dumps(SAYS, ensure_ascii=False))
