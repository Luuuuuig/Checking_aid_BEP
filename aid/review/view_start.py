"""The layout of the list of cases and the start page of "Beoordelen" (round 3 of the redesign, design of 22 December
2026, section 7), on the parts of aid/review/layout.py. CSS holds its style rules, on the style variables --ia-* only,
and JS its script, which runs inside the one function of PAGE_JS; aid/review/look.py joins both into the page."""
import json

from aid.review.i18n import STRINGS

CSS = """
/* Beoordelen: the list of the cases, and beside it the start page or, while a case is open, the case, whose panel takes a third column
   as wide as it is (aid/review/view_case.py). The page library takes a hidden part out of the page, so that a case is open while
   #review-case is in it. */
#review-work { grid-auto-flow: column; grid-auto-columns: auto; }
#review-work:has(#review-case) #review-none { display: none; }

/* The list is a radio list of the page library, drawn as the rows of aid/review/layout.py. The library's text of a row stands on four
   lines (list_label of aid/review/start_page.py); the script of this view puts them beside it as two lines of two parts
   (start-face), and the text itself then moves out of sight and stays the name of the row. */
#review-cases-head > .block { flex: 1 1 0; }
#review-cases-head > button { flex: 0 0 32px; box-shadow: none; }
#review-cases-head > button:has(.ia-icon) { position: relative; font-size: 0; }
#review-cases-head > button > .ia-icon { position: absolute; inset: 0; margin: auto; }
#review-case-list { flex: 1 1 0; min-height: 96px; padding: 0 0 8px; background: none; border: 0; box-shadow: none; }
#review-case-list > .wrap:not(.hide) { display: flex; flex-direction: column; flex-wrap: nowrap; gap: 0; }
#review-case-list .wrap > label { position: relative; display: block; flex: none; box-sizing: border-box; width: calc(100% - 2 * var(--ia-tab-in, 0px)); margin: 0 var(--ia-tab-in, 0px); padding: 4px calc(20px - var(--ia-tab-in, 0px)); font-size: 14px; line-height: 20px; white-space: pre-line; overflow-wrap: break-word; color: var(--ia-ink); background: none; border: 0; border-radius: var(--ia-tab-r, 0px); box-shadow: none; cursor: pointer; }
#review-case-list .wrap > label > input { position: absolute; top: 0; left: 0; width: 1px; height: 1px; margin: 0; opacity: 0; }
#review-case-list .wrap > label > span { display: block; margin: 0; }
#review-case-list .wrap > label:has(> .start-face) > span:not(.start-face) { position: absolute; width: 1px; height: 1px; font-size: 0; line-height: 0; color: transparent; }
#review-case-list .start-face { white-space: normal; }
#review-case-list .start-face .ia-item-a > span:first-child, #review-case-list .start-face .ia-item-b > span:first-child { min-width: 0; overflow: clip; text-overflow: ellipsis; white-space: nowrap; }
#review-case-list .start-face .ia-item-a > span:last-child, #review-case-list .start-face .ia-item-b > span:last-child { flex: none; white-space: nowrap; }
#review-case-list .start-face.tone-problem .ia-item-a > span:last-child { color: var(--ia-problem); }
#review-case-list .wrap > label:hover { background: var(--ia-list-hover); }
#review-case-list .wrap > label.selected { background: linear-gradient(var(--ia-list-mark), var(--ia-list-mark)) 0 50% / 3px calc(100% - 2 * var(--ia-tab-in, 0px)) no-repeat, var(--ia-list-active); }
#review-case-list .wrap > label:has(input:focus-visible) { outline: 2px solid var(--ia-ring); outline-offset: -2px; }
#review-overview { flex: none; }
#review-overview .ia-item { padding-top: 7px; padding-bottom: 7px; }
/* on the way back the page library takes the mark off the case only after a second; one row of the list is the chosen one until then too */
#review-overview:has([aria-current="true"]) ~ #review-case-list .wrap > label.selected { background: none; }

/* The start page: its head, its notices and one table, which takes what is left of the height and scrolls under its head. The heading of
   the table is the switch between its views, drawn as the one-row choice of aid/review/layout.py (ia-seg), whose choices are buttons
   here. The table holds the rows of every view; what is not of the chosen one (data-ia-overview, which is not there for the first) is
   not shown. */
#review-none { display: flex; flex-direction: column; flex-wrap: nowrap; gap: 0; }
#review-none > .block { flex: none; max-width: var(--ia-day-w); }
#review-start-notices:has(.ia-notice), #review-start-answer:has(.ia-notice) { margin-bottom: 20px; }
#review-start-answer:has(.ia-notice):has(+ #review-start-notices .ia-notice) { margin-bottom: 6px; }
#review-start-answer[data-put] { display: none; }
#review-none .ia-notice > .ia-go { margin: -3px 0; }
#review-views { margin: 0 0 6px; }
.start-views { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 18px; }
.start-views .ia-sub { margin: 0; }
.start-views .ia-seg button { box-sizing: border-box; min-height: 30px; padding: 4px 13px; font-family: inherit; font-size: 14px; line-height: 20px; font-weight: 400; white-space: nowrap; color: var(--ia-ink); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
.start-views .ia-seg button:hover { background: var(--ia-list-hover); }
.start-views .ia-seg button[aria-pressed="true"] { font-weight: 600; background: var(--ia-surface); box-shadow: inset 0 0 0 1px var(--ia-control); }
.start-views .ia-seg button:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 1px; }
.start-views .start-count { margin-left: 2px; font-weight: 400; font-variant-numeric: tabular-nums; color: var(--ia-muted); }
#review-none > #review-start-table { display: flex; flex-direction: column; flex: 1 1 0; min-height: 200px; }
#review-start-table > .html-container, #review-start-table > .html-container > div, #review-start-table .start-table { display: flex; flex-direction: column; flex: 1 1 0; min-height: 0; }
#review-start-table .start-scroll { position: relative; flex: 0 1 auto; min-height: 0; overflow: auto; margin: 0 -10px; scrollbar-width: thin; }
#review-start-table .start-foot { flex: none; margin: 10px 0 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#review-work:not([data-ia-overview]) .start-table [data-view]:not([data-view="closed"]) { display: none; }
#review-work[data-ia-overview="supplier"] .start-table [data-view]:not([data-view="supplier"]) { display: none; }
#review-work[data-ia-overview="busy"] .start-table [data-view]:not([data-view="busy"]) { display: none; }
#review-work[data-ia-overview="all"] .start-table > [data-view]:not([data-view="all"]) { display: none; }
#review-work:not([data-ia-overview]) .start-table:not([data-has~="closed"]) > .start-scroll { display: none; }
#review-work[data-ia-overview="supplier"] .start-table:not([data-has~="supplier"]) > .start-scroll { display: none; }
#review-work[data-ia-overview="busy"] .start-table:not([data-has~="busy"]) > .start-scroll { display: none; }
#review-work[data-ia-overview="all"] .start-table:not([data-has~="all"]) > .start-scroll { display: none; }
.start-table[data-has~="closed"] > p[data-view="closed"], .start-table[data-has~="supplier"] > p[data-view="supplier"], .start-table[data-has~="all"] > p[data-view="all"] { display: none; }
#review-work:not([data-ia-overview="all"]) .start-table .c-state { display: none; }
#review-work:not([data-ia-overview="supplier"]) .start-out { display: none; }
.start-table .ia-table { table-layout: fixed; min-width: 680px; margin: 0; }
#review-work[data-ia-overview="all"] .start-table .ia-table { min-width: 830px; }
.start-table .c-order { width: 98px; }
.start-table:lang(en) .c-order { width: 118px; }
.start-table .c-supplier { width: 184px; }
/* beside the state a narrow window takes from the name, which has a title, before it takes from the sentence that says what was done */
#review-work[data-ia-overview="all"] .start-table .c-supplier { width: clamp(140px, calc(100vw - 1182px - 2 * var(--ia-float, 0px)), 184px); }
#review-work[data-ia-overview="supplier"] .start-table .c-supplier { width: clamp(160px, calc(100vw - 1147px - 4 * var(--ia-float, 0px)), 184px); }      /* and before a question and its mark take a second line */
.start-table .c-time { width: 62px; }
.start-table .c-state { width: 176px; }
.start-table:lang(en) .c-state { width: 164px; }
.start-table .c-todo { width: 147px; padding-right: 0; }
.start-table:lang(en) .c-todo { width: 130px; }
.start-table .c-again { width: 40px; padding-left: 0; }
.start-table tbody td, .start-table tbody th { height: 37px; box-sizing: border-box; }
/* a sentence, or a rare state, that is too long for its column goes on on a second line within the same height of the row */
.start-table tbody .c-did, .start-table tbody .c-state { padding-top: 2px; padding-bottom: 2px; padding-right: 4px; line-height: 16px; text-wrap: pretty; overflow-wrap: break-word; }
.start-table .c-did bdi { display: inline-block; max-width: 100%; }        /* a code or a day is not broken at its hyphens */
.start-table .c-state .ia-word { line-height: 16px; }
.start-table .c-state .ia-word.tone-waiting { font-weight: 400; }
.start-table tbody th { position: static; font-size: 14px; line-height: 20px; color: var(--ia-ink); background: none; border-bottom: 1px solid var(--ia-hair); box-shadow: none; }
.start-table tbody th > span { display: block; }
.start-table tbody th:not([colspan]) > span { margin-right: -14px; }      /* the number of an order is never cut: it may use the space before the supplier */
.start-table tbody th[colspan] > span, .start-table tbody .c-supplier > span { display: block; overflow: clip; text-overflow: ellipsis; white-space: nowrap; }
.start-table tbody th .ia-ov-open { display: block; margin-right: -14px; }          /* as the number of a case to decide: its line, its room and the height of its row */
.start-table tr.is-press:hover th { background: var(--ia-soft); }         /* the head of a row that opens its case file, with its cells */
.start-table tbody .c-time { white-space: nowrap; color: var(--ia-muted); }
.start-table tbody .c-todo, .start-table tbody .c-again { padding-top: 3px; padding-bottom: 3px; }
.start-table .c-again .ia-icon-btn { width: 28px; height: 28px; margin-left: auto; }
.start-table .start-out, .start-table .start-note { white-space: nowrap; }
.start-table .start-out.ia-tag, .start-table .start-note { margin-bottom: -1px; padding-top: 0; padding-bottom: 0; line-height: 17px; vertical-align: top; }      /* no higher than its line: the row keeps its height, and the line above it its letters */
.start-table .ia-word:not([class*="tone-"]), .start-table .start-quiet, .start-table .start-out:not(.ia-tag) { color: var(--ia-muted); }

/* The answer of a document that was placed or noted stands in a row above the start page; once it is read that row holds nothing. */
@media (min-width: 1100px) {
  #review-work[data-ia-read="1"] > #review-none { grid-row: 1 / -1; }
}
@media (min-width: 1536px) {
  .start-table .c-supplier, #review-work[data-ia-overview="all"] .start-table .c-supplier, #review-work[data-ia-overview="supplier"] .start-table .c-supplier { width: 220px; }
}
@media (forced-colors: active) {
  .start-views .ia-seg button[aria-pressed="true"] { forced-color-adjust: none; color: HighlightText; background: Highlight; }
  .start-views .ia-seg button[aria-pressed="true"] .start-count { color: HighlightText; }
  #review-case-list .wrap > label.selected { forced-color-adjust: none; color: HighlightText; background: Highlight; }
  #review-case-list .wrap > label.selected span, #review-case-list .wrap > label.selected .start-face .ia-item-a > span:last-child { color: HighlightText; }
  #review-case-list .wrap > label.selected:has(input:focus-visible) { outline-color: HighlightText; outline-offset: -4px; }
  #review-overview:has([aria-current="true"]) ~ #review-case-list .wrap > label.selected span { color: CanvasText; }
}
@media (max-width: 1099.98px) {
  #review-work { grid-auto-flow: row; }
  #review-work:not(:has(#review-case)) { display: grid; }
  #review-cases { flex-direction: row; flex-wrap: wrap; }                    /* "Startpagina" is the first tile of the one row of tiles */
  #review-cases-head { flex: 1 0 100%; }
  #review-overview { flex: none; width: auto; }
  #review-overview .html-container, #review-overview .html-container > div { height: 100%; }
  #review-overview .ia-item { display: flex; align-items: center; height: 100%; min-height: 46px; padding-right: 16px; }
  #review-case-list { flex: 1 1 0; min-width: 0; min-height: 0; padding: 0; overflow-x: auto; }
  #review-case-list > .wrap:not(.hide) { flex-direction: row; align-items: stretch; width: max-content; }
  #review-case-list .wrap > label { width: 190px; padding-left: 12px; padding-right: 12px; }
  #review-case-list .ia-case-group { flex-direction: column; justify-content: flex-start; align-items: flex-start; padding: 6px 8px 0 20px; }
  #review-none > #review-start-table { flex: none; min-height: 0; }
  #review-start-table > .html-container, #review-start-table > .html-container > div, #review-start-table .start-table { flex: none; }
  #review-start-table .start-scroll { max-height: 75vh; }
}
@media print {
  #review-case-list { flex: none; overflow: visible; }      /* no div, which the frame opens on paper: without this the sheet ends its cases */
}
@media print and (max-width: 1099.98px) {
  #review-case-list > .wrap:not(.hide) { flex-wrap: wrap; width: auto; }
}
"""

# The script of the table of the start page and of the question of a check once more (js_on_load of the two): a press on "Opnieuw
# controleren" of a row, or of the question, goes to the server with the case it stands for (start_rechecked of
# aid/review/page.py), and so does a case that the list on the screen does not hold, which the script of the view names in the event
# "start-open" on the table (start_opened). A press on a row that opens its case file, but not on another press in it, goes to the tab
# "Overzicht" (overview_find_opened of aid/review/overview_find.py).
START_JS = """
element.addEventListener('click', (event) => {
  const press = event.target.closest('button[data-act="again"], button[data-act="again-yes"]');
  if (press) trigger('click', { act: press.dataset.act, case: press.closest('[data-case]').dataset.case });
  const row = event.target.closest('a, button:not([data-act="file"])') ? null : event.target.closest('tr.is-press');
  if (row && !(event.detail && String(getSelection()))) trigger('submit', { case: row.dataset.case });        // not where the buyer marked words to copy
});
element.addEventListener('start-open', (event) => trigger('select', event.detail));
"""

# The script of the view. It draws the face of each row of the list; it keeps the view that the buyer chose, on #review-work for the style
# rules and as aria-pressed on its button; it leads back from a case to the start page, by the row "Startpagina" of the list, which is
# marked as the chosen row while the start page is in view, and by a press on "Beoordelen" in the bar while that tab is open; it carries
# out the presses of the start page, on the controls of today where one does the same; it sets the titles in the language of the page; and
# it keeps a press and the focus on the case they were meant for: the page library changes the rows of the list and of the table in place,
# so that a row can become another case under the pointer or under the focus each time the timer reads them again. A press is refused when
# its row was another case where it began, or when another row stood under the pointer less than startLate ago; the focus moves with its
# case. A press on a case that the list does not hold, or that leaves the list before it opened (the server takes no case that its own,
# newer list lacks, and says nothing), asks the server for that case (startSought). Every name begins with "start".
JS = """
  const startKinds = __START_KINDS__;                         // what the name of a row begins with, which its face leaves out
  const startLate = 400;                                      // milliseconds, about the time from seeing a row to pressing it
  const startPatient = 10000;                                 // milliseconds in which the page has shown what became of a press
  const startWhole = 12;                                      // the letters of a name that a row of the list holds in any case
  const startRows = '#review-case-list .wrap > label, #review-start-table tbody tr, #review-views [data-ia-view]';
  const startFrames = '#review-case-list, #review-start-table .start-scroll';
  const startNames = ['class', 'value', 'title', 'aria-current', 'aria-pressed', 'data-at', 'data-case', 'data-ia-read', 'data-ia-view', 'data-title-nl'];     // what a redraw can change
  let startView = 'closed';                                   // a page that is loaded again begins with the first view
  let startBoxes = null, startPast = [];                      // where each row stands, and where it stood until when
  let startAim = null, startHeld = null;                      // the row that a press began on; what has the focus, and in which row
  let startSaid = '', startAsked = '', startAway = false;     // the last answer, the case of its question, whether it was put away
  let startOpened = false;                                    // whether a case was open when the page was last drawn
  let startOpens = false, startLeft = false;                  // a press that opens a case; one that leaves it, until the list follows
  let startWanted = '', startUntil = 0;                       // the case of the last press, until it opens, another press or the end of its time
  let startFile = '';                                         // the case whose file was opened last
  let startRepeats = false;                                   // whether the last key that went down only repeats, as one that is held
  const startWork = () => document.getElementById('review-work');
  const startAll = (selector) => Array.from(document.querySelectorAll(selector));
  const startChosen = () => Boolean(document.querySelector('#review-case, #review-case-list input:checked'));     // open, or about to be
  const startSeen = () => {                                   // the start page is there, and no closed case stands in its place
    const page = document.getElementById('review-none');
    return Boolean(page) && getComputedStyle(page).display !== 'none';
  };
  const startSet = (found, name, value) => {                  // written only when it differs, as each write calls startDrawn again
    if (value === null) { if (found.hasAttribute(name)) found.removeAttribute(name); } else if (found.getAttribute(name) !== value) found.setAttribute(name, value);
  };
  const startKey = (row) => row.matches('label') ? 'case ' + (row.querySelector('input') || { value: '' }).value :
    row.dataset.iaView ? 'view ' + row.dataset.iaView : 'row ' + row.dataset.case;
  const startOf = (found) => {                                // the row of an element, and which of the buttons in it
    const row = found instanceof Element ? found.closest(startRows) : null;
    const press = row && found.closest('[data-act], [data-ia-go]');
    return row ? { row, key: startKey(row), act: press ? press.dataset.act || press.dataset.iaGo : '' } : null;
  };
  const startRefreshed = () => document.querySelector('#review-cases-head > button')?.click();
  const startListed = (wanted) => startAll('#review-case-list .wrap > label > input').find((input) => input.value === wanted);
  const startSought = (wanted) => {                           // the page opens the case, or says that it left the list (START_JS)
    const detail = { case: wanted, open: Boolean(document.getElementById('review-case')) };
    document.querySelector('#review-start-table .ia-both')?.dispatchEvent(new CustomEvent('start-open', { bubbles: true, detail }));
  };
  const startSpan = (name, ...parts) => {
    const made = document.createElement('span');
    if (name) made.className = name;
    made.append(...parts);
    return made;
  };

  const startFaces = () => {
    const list = document.getElementById('review-case-list');
    const groups = list ? (list.className.match(/ia-groups-([a-z]*)/) || ['', ''])[1] : '';
    startAll('#review-case-list .wrap > label').forEach((label, at) => {
      const text = label.querySelector(':scope > span:not(.start-face)');
      if (!text) return;
      let face = label.querySelector(':scope > .start-face');
      if (!face) {
        face = startSpan('start-face', startSpan('ia-item-a', startSpan(), startSpan()), startSpan('ia-item-b', startSpan(), startSpan()));
        face.setAttribute('aria-hidden', 'true');
        label.append(face);
      }
      const words = text.textContent.trim().split('\\n');
      const kind = startKinds.find((one) => words[0].startsWith(one) && /[0-9.]/.test(words[0].slice(one.length)));
      if (kind) words[0] = words[0].slice(kind.length);       // "Inkooporder onbekend" keeps its kind
      face.querySelectorAll('.ia-item-a > span, .ia-item-b > span').forEach((part, n) => {
        const word = words[n] || '';
        if (part.textContent !== word) part.textContent = word;
        if (n % 2 === 0) startSet(part, 'title', word.length > startWhole ? word : null);        // the row can cut a name of so many letters
      });
      face.classList.toggle('tone-problem', groups[at] === 'f');
    });
  };
  const startMarks = () => {
    const views = startAll('#review-views [data-ia-view]');
    if (views.length && !views.some((view) => view.dataset.iaView === startView)) startView = 'closed';       // "Nog bezig" went with its last case
    startSet(startWork(), 'data-ia-overview', startView === 'closed' ? null : startView);
    const chosen = startChosen();
    if (!chosen) startLeft = false;
    const marked = chosen ? startLeft : startSeen();
    startAll('#review-overview [data-ia-home]').forEach((home) => startSet(home, 'aria-current', marked ? 'true' : null));
    views.forEach((view) => startSet(view, 'aria-pressed', String(view.dataset.iaView === startView)));
    const lang = document.documentElement.lang === 'en' ? 'titleEn' : 'titleNl';
    startAll('#review-work [data-title-nl]').forEach((found) => startSet(found, 'title', found.dataset[lang]));
    const refresh = document.querySelector('#review-cases-head > button');
    if (!refresh) return;
    startSet(refresh, 'title', refresh.textContent.trim());
    const icon = refresh.querySelector('.ia-icon') ? null : document.querySelector('#review-list-title .ia-icon');
    if (icon) refresh.append(icon.cloneNode(true));           // the page library puts only a text on a button
  };
  // the focus stays with its case, on the same button, and leaves a row that became another case; where the buyer moved it, it stays
  const startKept = () => {
    const held = startHeld, on = document.activeElement;
    if (!held || (on === held.press ? startOf(on)?.key === held.key : shownNow(held.press))) return;
    startHeld = null;
    const row = startAll(startRows).find((one) => startKey(one) === held.key);
    const press = row && (row.matches('tr') ? Array.from(row.querySelectorAll('[data-act], [data-ia-go]')).find((one) => (one.dataset.act || one.dataset.iaGo) === held.act) :
      row.querySelector('input') || row);
    if (shownNow(press)) press.focus({ preventScroll: true }); else if (on === held.press) on.blur();
  };
  // where each row stands in the frame it scrolls in; `quiet` after a press of the buyer himself
  const startPlaced = (quiet) => {
    const work = startWork().getBoundingClientRect();
    const boxes = startAll(startRows).map((row) => {
      const at = row.getBoundingClientRect(), frame = row.closest(startFrames) || { scrollTop: 0, scrollLeft: 0 };
      const down = frame.scrollTop - work.top, along = frame.scrollLeft - work.left;
      return { key: startKey(row), top: at.top + down, bottom: at.bottom + down, left: at.left + along, right: at.right + along };
    }).filter((box) => box.bottom > box.top);
    const same = startBoxes && boxes.length === startBoxes.length && boxes.every((box, n) => box.key === startBoxes[n].key && Math.abs(box.top - startBoxes[n].top) < 1 && Math.abs(box.left - startBoxes[n].left) < 1);
    const now = performance.now();
    startPast = startPast.filter((past) => now - past.until < startLate);
    if (startBoxes && !same && !quiet) startPast.push({ until: now, boxes: startBoxes });
    startBoxes = boxes;
  };
  const startStood = (event, key) => {                        // whether another row of its kind stood under the pointer a moment ago
    const work = startWork().getBoundingClientRect(), frame = event.target.closest(startFrames) || { scrollTop: 0, scrollLeft: 0 };
    const x = event.clientX - work.left + frame.scrollLeft, y = event.clientY - work.top + frame.scrollTop;
    return startPast.some((past) => performance.now() - past.until < startLate && past.boxes.some((box) => box.key !== key &&
      box.key.split(' ')[0] === key.split(' ')[0] && x >= box.left && x < box.right && y >= box.top && y < box.bottom));
  };
  // the answer of a check once more, or the question before it: a new one shows, with the focus on "Annuleren" of a question, and is put
  // away by that button and by the next case that is opened; after a new case the page is read again
  const startStands = (stands) => {
    const block = document.getElementById('review-start-answer');
    startAway = !stands;
    if (block) startSet(block, 'data-put', stands ? null : '1');
  };
  const startPut = () => {
    startStands(false);
    if (startAsked && !shownNow(document.activeElement)) {
      const row = startAll('#review-start-table tbody tr').find((one) => one.dataset.case === startAsked);
      row?.querySelector('[data-act="again"]')?.focus({ preventScroll: true });
    }
    startAsked = '';
  };
  const startAnswered = () => {
    const answer = document.querySelector('#review-start-answer [data-at]');
    if (!answer || answer.dataset.at === startSaid) startStands(!startAway);
    else {
      startPut();                                             // the one before it, whose button may have had the focus
      startStands(true);
      startSaid = answer.dataset.at;
      startAsked = answer.dataset.case || '';
      answer.querySelector('[data-act="again-no"]')?.focus();
      if (answer.dataset.done) startRefreshed();
    }
    const opened = Boolean(document.getElementById('review-case'));
    if (opened && !startOpened) { startAsked = ''; startPut(); }
    if (opened !== startOpened || performance.now() > startUntil) startWanted = '';
    startOpened = opened;
    const chosen = document.querySelector('#review-case-list input:checked');
    if (startWanted && !startListed(startWanted)) {           // the page refused the press, without a word: its list was newer
      startSought(startWanted);
      startWanted = '';
    }
    if (startOpens && opened && chosen) {
      startOpens = false;                                     // the button that opened the case is gone: the list goes on from it
      if (!shownNow(document.activeElement)) chosen.focus({ preventScroll: true });
    }
  };
  const startDrawn = (seen) => {
    startFaces();
    startMarks();
    startKept();
    startAnswered();
    const near = (node) => (node instanceof Element ? node : node.parentElement)?.closest('#review-cases, #review-none');
    if (!seen || seen.some((one) => near(one.target))) startPlaced();
  };
  const startChose = (view) => {
    startView = view;
    if (document.querySelector('#review-answer-text .prose p, #review-ended .case-ended')) startSet(startWork(), 'data-ia-read', '1');       // the answer of a close was read
    startLeft = startChosen();
    if (startLeft) carrierPressed('#review-all-open');
    startMarks();
    startAll('#review-start-table .start-scroll').forEach((frame) => { frame.scrollTop = 0; });
    startPlaced(true);
  };
  // The bar: a press on "Beoordelen" while that tab is open leads back from its case. The press that opens the tab does not, nor the
  // second click of a double click on it, nor a key that is held down: the case the buyer went back to would be gone at once.
  document.addEventListener('keydown', (event) => { startRepeats = event.repeat; }, true);
  document.addEventListener('click', (event) => {
    const tab = event.target instanceof Element ? event.target.closest('.page-tabs > .tab-wrapper [data-tab-id="beoordelen"]') : null;
    if (!tab || tab.getAttribute('aria-selected') !== 'true' || (event.detail ? event.detail > 1 : startRepeats)) return;
    if (startWork() && !startSeen()) startChose(startView);
  }, true);
  document.addEventListener('pointerdown', (event) => { startAim = startOf(event.target)?.key || null; }, true);
  document.addEventListener('focusin', (event) => {
    const row = startOf(event.target);
    startHeld = row && { press: event.target, key: row.key, act: row.act };
  });
  document.addEventListener('change', (event) => {
    if (!(event.target instanceof Element) || !event.target.closest('#review-case-list')) return;
    startLeft = false;
    startWanted = event.target.value;
    startUntil = performance.now() + startPatient;
    startMarks();
  });
  document.addEventListener('click', (event) => {
    if (!(event.target instanceof Element) || !event.target.closest('#review-cases-head')) startWanted = '';       // he pressed something else
    const found = event.detail ? startOf(event.target) : null;       // a key, and a press of a script, stand on the row itself
    if (!found || ((!startAim || startAim === found.key) && !startStood(event, found.key))) return;
    event.preventDefault();
    event.stopImmediatePropagation();
  }, true);
  document.addEventListener('click', (event) => {
    const press = event.target instanceof Element ? event.target.closest('[data-ia-home], #review-views [data-ia-view], #review-none [data-act]') : null;
    if (!press) return;
    if (press.dataset.iaHome) { startChose(startView); return; }
    if (press.dataset.iaView) { startChose(press.dataset.iaView); return; }
    if (press.dataset.act === 'again-no') { startPut(); startPlaced(true); return; }
    const wanted = press.dataset.act === 'open' && press.closest('[data-case]').dataset.case;
    if (press.dataset.act !== 'oldest' && !wanted) return;
    startOpens = true;
    const listed = wanted && startListed(wanted);
    if (listed) listed.click(); else if (wanted) startSought(wanted); else if (!carrierPressed('#review-oldest')) startRefreshed();
  });
  // The file of a case opens on the tab "Overzicht"; its way back leads to this tab, and the keyboard to the case that it left from.
  document.addEventListener('click', (event) => {
    if (!(event.target instanceof Element)) return;
    startFile = event.target.closest('#review-start-table tr.is-press')?.dataset.case || startFile;
    if (!event.target.closest('.ia-back[data-ia-go="beoordelen"]')) return;
    if (!startSeen()) startChose(startView);                  // a case was opened on this tab meanwhile: left, as the row "Startpagina" does
    let tries = 0;
    const back = () => {
      const row = startAll('#review-start-table tr.is-press').find((one) => one.dataset.case === startFile);
      const press = row && row.querySelector('[data-act="file"]');
      if (shownNow(press)) press.focus(); else if (tries++ < 40) setTimeout(back, 50);
    };
    back();
  });
  const startWatched = () => {
    if (!startWork()) { setTimeout(startWatched, 50); return; }
    startDrawn();
    const seen = new MutationObserver(startDrawn);
    seen.observe(startWork(), { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: startNames });
    seen.observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  };
  startWatched();
"""
_KINDS = sorted({text for strings in STRINGS.values() for text in (f"{strings['po_document']} ", strings["item_name"].format(file=""))})
JS = JS.replace("__START_KINDS__", json.dumps(_KINDS))
