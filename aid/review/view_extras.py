"""The layout of "Extra functies" (design of 22 December 2026, section 21.7), on the parts of aid/review/layout.py. CSS holds its style
rules, on the style variables --ia-* only, and JS its script, which runs inside the one function of PAGE_JS; aid/review/look.py joins
both into the page.

The components are those of aid/review/extras_section.py: a switch and a name to a row, and beside each row its explanation with the
fields that belong to it. In a wide window the explanation of the chosen function stands in the pane at the right, over the room that
the script keeps for it (--ia-extra-high), so that the answers of the pane come right under it; in a narrow window it opens under its
row. Which function is chosen is kept by the script in the page alone (data-ia-chosen): a press on a name chooses, and so does a switch
that is pressed or that gets the focus. The sign that something is missing is grey while the function is off and takes the colour of
attention once it is on, or when it cannot be turned on."""

# The words of the page library's own parts, which the script of aid/review/view_settings.py writes at a press on the language.
WORDS = {"#extra-non_working_days .info-text": "extra_days_info", "#extra-holidays": "extra_holidays_button", "#safety-trial": "safety_trial_button",
         '#extra-standard_charge_words [data-testid="block-info"]': "extra_words_label",
         '#extra-standard_charge_max [data-testid="block-info"]': "extra_max_label", "#advised-back": "advised_put_back"}
COUNTED = {"#advised-button": ("advised_button_one", "advised_button_many")}      # a button whose words hold a number: for one, and for more

_ON = (":has(.ia-extra-row input:checked)", ":has(.ia-seg input:checked:not([value=\"1\"]))", ":has(.ia-need.is-refusing)")
_SIGNS = ", ".join(f".ia-extra{state} {part}" for state in _ON for part in (".ia-extra-lacks", ".ia-need.tone-attention > .ia-icon"))
_COUNTS = ", ".join(f'.ia-extra:has(.ia-seg input[value="{n}"]:checked) .ia-extra-now > .is-{n}' for n in range(1, 5))

CSS = """
/* Extra functies: the head, whose two lines are each one sentence after the other */
#extras-head { margin-bottom: 0; }
#extras-head .ia-head-text { gap: 0; }
#extras-head h2 { margin-bottom: 4px; }
#extras-head .ia-acts { justify-content: flex-end; }
#extras-head .ia-extras-line { display: block; text-wrap: pretty; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
#extras-head .ia-extras-line > *, #extras-head .ia-extras-line > * div, #extras-head .ia-extras-line p { display: inline; min-width: 0; max-width: none; margin: 0; padding: 0; font-size: 14px; line-height: 20px; }
#extras-head .ia-extras-line :is(p, .md, .ia-both, .ia-both > span) { font-size: 14px; line-height: 20px; color: var(--ia-muted); }
#extras-head .ia-extras-line > :not(:last-child)::after { content: " "; }
#extras-head .ia-extras-line [data-testid="status-tracker"] { display: none; }
.ia-extra-star { color: var(--ia-ring); }
.ia-extra-star .ia-icon, .ia-extra-lacks .ia-icon { flex: none; width: 15px; height: 15px; }
#extras-head .ia-extra-star .ia-icon { display: inline-block; vertical-align: -2px; margin-right: 2px; }

/* the functions: two columns of rows under the names of their groups, and the pane */
#extras-rows { --ia-extra-high: 0px; position: relative; display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr) var(--ia-extra-pane); gap: 0 20px; max-width: 1180px; --ia-extra-pane: clamp(272px, 50% - 170px, 316px); }
#extras-rows .ia-extra-side, #extras-rows .ia-extra { position: static; display: block; min-width: 0; }
#extras-rows .block.ia-extra-head { margin: 24px 0 6px; padding: 0; }
#extras-rows .prose.ia-extra-head { margin: 0; }
#extras-rows .ia-extra-side > .block.ia-extra-head:first-child { margin-top: 0; }
#extras-rows .ia-extra-head h3 { margin: 0; font-size: 15px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
#extras-rows .ia-extra-row { display: flex; flex-wrap: nowrap; align-items: center; gap: 10px; width: auto; min-height: 32px; margin: 0 -8px; padding: 0 8px; border-radius: var(--ia-radius-s); }
#extras-rows .ia-extra-row:hover { background: var(--ia-list-hover); }
#extras-rows .ia-extra[data-ia-chosen] > .ia-extra-row { background: var(--ia-list-active); }
#extras-rows .ia-extra-row > .form { flex: none; width: 38px; max-width: 38px; background: none; border: 0; border-radius: 0; box-shadow: none; overflow: visible; }
#extras-rows .ia-switch { width: 46px; min-width: 0; margin: -4px; padding: 4px; }
#extras-rows .ia-switch > label.checkbox-container { position: relative; display: grid; width: 38px; height: 22px; margin: 0; padding: 0; }
#extras-rows .ia-switch .label-text, #extras-rows .ia-switch .info-text, #extras-rows .ia-seg > .info-text, #extras-rows #extra-non_working_days [data-testid="block-info"] { position: absolute; width: 1px; height: 1px; margin: 0; font-size: 0; line-height: 0; color: transparent; pointer-events: none; }
#extras-rows .ia-extra-row [data-testid="status-tracker"] { display: none; }
#extras-rows .ia-extra-named { flex: 1 1 0; min-width: 0; }
#extras-rows .ia-extra-row:not(:has(.ia-switch)) > .ia-extra-named { padding-left: 48px; }
.ia-extra-name { display: flex; align-items: center; gap: 7px; box-sizing: border-box; width: 100%; min-height: 32px; margin: 0; padding: 4px 0; font-family: inherit; font-size: 14px; line-height: 20px; text-align: left; color: var(--ia-ink); background: none; border: 0; border-radius: var(--ia-radius-s); cursor: pointer; }
.ia-extra-name > span:first-child { min-width: 0; overflow-wrap: break-word; }
.ia-extra-name:focus-visible { outline: 2px solid var(--ia-ring); outline-offset: 2px; }
.ia-extra-name > .ia-extra-star, .ia-extra-name > .ia-extra-lacks { position: relative; display: inline-flex; flex: none; }
.ia-extra-lacks { color: var(--ia-muted); }
.ia-extra-name > .ia-extra-lacks, .ia-extra-name > .ia-extra-refused, .ia-extra-now > span { display: none; }
.ia-extra:has(.ia-need.tone-attention) .ia-extra-name > .ia-extra-lacks { display: inline-flex; }
.ia-extra-now { flex: none; margin-left: auto; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
__COUNTS__, .ia-extra:has(textarea:placeholder-shown) .ia-extra-now > .is-none, .ia-extra:has(textarea:not(:placeholder-shown)) .ia-extra-now > .is-set { display: inline; }
.ia-extra[data-ia-refused] .ia-extra-name > .ia-extra-refused { display: inline-flex; flex: none; align-items: center; gap: 5px; margin-left: auto; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-problem); }
.ia-extra-refused .ia-icon { flex: none; width: 15px; height: 15px; }
.ia-extra[data-ia-refused] .ia-extra-name { flex-wrap: wrap; row-gap: 0; }
.ia-extra[data-ia-refused] .ia-extra-name > span:first-child { max-width: calc(100% - 22px); }
#extras-rows .ia-extra[data-ia-refused] .ia-extra-now { display: none; }

/* the explanation of the chosen function: its name and sentence, what it needs, the help, its fields */
#extras-rows .ia-extra-about { position: absolute; z-index: 1; top: 0; right: 0; box-sizing: border-box; width: calc(var(--ia-extra-pane) - 24px); min-width: 0; gap: 10px; }
#extras-rows .ia-extra:not([data-ia-chosen]) > .ia-extra-about { display: none; }
.ia-extra-about h4 { margin: 0 0 6px; font-size: 14px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }
.ia-extra-about p { margin: 0; font-size: 14px; line-height: 20px; color: var(--ia-ink); overflow-wrap: break-word; }
.ia-extra-about p.ia-extra-help { font-size: 13px; line-height: 19px; color: var(--ia-muted); }
#extras-rows [id^="extra-need-"]:not(:has(.ia-need)) { display: none; }
.ia-extra .ia-need { display: grid; grid-template-columns: 16px minmax(0, 1fr); gap: 0 8px; align-items: start; font-size: 13px; line-height: 18px; color: var(--ia-ink); }
.ia-extra .ia-need > .ia-icon { width: 16px; height: 16px; margin-top: 1px; color: var(--ia-muted); }
.ia-extra .ia-need.tone-done > .ia-icon { color: var(--ia-done); }
.ia-extra .ia-need > :not(.ia-icon) { grid-column: 2; justify-self: start; }
.ia-extra .ia-need .ia-go { padding: 3px 0; font-size: 13px; line-height: 18px; }
.ia-extra .ia-need .ia-go > .ia-icon { width: 16px; height: 16px; color: inherit; }
__SIGNS__ { color: var(--ia-attention); }
#extras-rows .ia-extra-about > .form, #extras-rows .ia-extra-under > .form { background: none; border: 0; border-radius: 0; box-shadow: none; overflow: visible; }
#extras-rows .ia-extra-about .block { background: none; }
#extras-rows .ia-extra-under { gap: 12px; margin: 0; padding: 0; border: 0; }
#extras-rows #extra-standard_charge_max :is(input, textarea) { flex: none; width: 112px; text-align: right; }
#extras-rows #extra-holidays, #extras-rows #safety-trial { flex: none; align-self: flex-start; width: auto; margin: 0; padding-inline: 13px; }
#extras-rows #safety-trial-answer { max-height: none; }
#extras-rows .ia-extra-about .block:not(:has(p)):is(#safety-trial-answer) { display: none; }
#extras-rows #extra-holidays { max-width: 100%; white-space: normal; text-wrap: balance; }
#extras-rows #extra-non_working_days div.info-text { text-wrap: balance; }                                     /* so that a day stays whole */
.ia-extra-about[data-ia-refused]::after { content: attr(data-ia-refused); font-size: 13px; line-height: 18px; color: var(--ia-problem); }
.ia-extra-about[data-ia-refused=""]::after, #extras-rows:has(#extras-note:not([data-ia-other])) .ia-extra-about::after { content: none; }

/* the pane: what to press while nothing is chosen, and the answers, under the explanation */
#extras-pane { position: static; box-sizing: border-box; min-width: 0; gap: 12px; padding: var(--ia-extra-high) 0 0 23px; border-left: 1px solid var(--ia-line); }
#extras-rows:has(.ia-extra[data-ia-chosen]) #extras-hint, #extras-rows:has(.ia-extra[data-ia-chosen]) #advised-answer { display: none; }
#extras-hint p { display: flex; align-items: center; gap: 8px; margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#extras-hint p:first-child { margin-bottom: 10px; font-size: 14px; line-height: 20px; }
#extras-hint p + p + p { margin-top: 4px; }
#extras-hint .ia-extra-star > .ia-icon { color: var(--ia-ring); }
#extras-rows #extras-note, #extras-rows #advised-answer { min-height: 0; max-height: none; margin: 0; }
#extras-rows #extras-note { scroll-margin: 14px 0; background: var(--ia-surface); border: 0 solid var(--ia-line); border-radius: 0; }
#extras-rows:has(.ia-extra[data-ia-chosen]) #extras-note { margin-top: 12px; }
#extras-rows #extras-note[data-ia-other], #extras-rows #extras-note:not(:has(p)), #extras-rows #advised-answer:not(:has(p)) { display: none; }
#extras-note .prose p, #advised-answer .prose p, #safety-trial-answer .prose p { font-size: 13px; line-height: 18px; color: var(--ia-ink); }
#extras-note .prose p::before, #advised-answer .prose p::before, #safety-trial-answer .prose p::before { margin-top: 0; }
#advised-answer .prose p + p { margin-top: 8px; }
#extras-rows #advised-answer.ia-went .prose p:first-child::before { background: var(--ia-done); mask-image: var(--ia-sign-done); }
#extras-rows #advised-answer.ia-lacks .prose p:last-child::before { background: var(--ia-attention); mask-image: var(--ia-sign-attention); }
#extras-note[data-ia-of]::before { content: attr(data-ia-of); display: block; margin-bottom: 2px; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-ink); }

@media (max-width: 1319.98px) {
  #extras-rows { gap: 0 16px; }
  #extras-pane { padding-left: 19px; }
  #extras-rows .ia-extra-about { width: calc(var(--ia-extra-pane) - 20px); }
}
@media (max-width: 1239.98px) {
  #extras-rows { grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 0 24px; align-items: start; }
  #extras-rows .ia-extra-about { position: static; width: auto; max-width: 560px; margin: 4px 0 14px; padding: 0 0 0 48px; }
  #extras-rows #extras-pane { display: contents; }
  #extras-rows #advised-answer { grid-column: 1 / -1; order: -2; margin-bottom: 14px; }
  #extras-rows #extras-hint { grid-column: 1 / -1; order: -1; margin-bottom: 14px; }
  #extras-rows:has(.ia-extra[data-ia-chosen]) #extras-hint { display: block; }
  #extras-hint > div, #extras-hint .ia-both { display: flex; flex-wrap: wrap; gap: 2px 18px; }
  #extras-hint p:first-child, #extras-hint p + p + p { margin: 0; }
  #extras-rows #extras-note { position: sticky; bottom: 0; z-index: 2; grid-column: 1 / -1; order: 1; margin: 12px 0 0; padding: 10px 0; border-width: 1px 0 0; }
}
@media (max-width: 760px) {
  #extras-rows .ia-extra-about { padding-left: 0; }
  #extras-rows .ia-extra-side + .ia-extra-side > .block.ia-extra-head:first-child { margin-top: 24px; }
}
@media (forced-colors: active) {
  #extras-rows .ia-extra[data-ia-chosen] > .ia-extra-row { outline: 2px solid Highlight; outline-offset: -2px; }
  #extras-rows #advised-answer.ia-went .prose p:first-child::before, #extras-rows #advised-answer.ia-lacks .prose p:last-child::before { background: CanvasText; }
}
""".replace("__COUNTS__", _COUNTS).replace("__SIGNS__", _SIGNS)

JS = """
  // "Extra functies": which function is chosen, whose explanation the style rules show. A press on a name chooses, and so does a switch that
  // is pressed or that gets the focus of the keyboard. The room of the explanation is measured for the pane. An answer about one function
  // shows with that function; one that comes when the buyer is at another already is shown with the name of its own, and a value that was
  // refused stays marked in its row until it is saved or read from the file again. It asks the server nothing.
  let extraNow = '';
  const extraRow = (name) => name ? document.querySelector('#extras-rows .ia-extra:has(.ia-extra-name[data-extra="' + name + '"])') : null;
  const extraOf = (node) => node.closest('.ia-extra')?.querySelector('.ia-extra-name')?.dataset.extra || '';
  const extraMeasured = () => {
    const rows = document.getElementById('extras-rows'), about = rows && rows.querySelector('.ia-extra[data-ia-chosen] > .ia-extra-about');
    if (rows) rows.style.setProperty('--ia-extra-high', (about ? about.offsetHeight : 0) + 'px');
  };
  let extraCame = -Infinity;
  const extraInView = () => {                                // in a low window: an answer under a long explanation, also when fields that come with it take room later
    const note = document.getElementById('extras-note');
    if (note && performance.now() - extraCame < 3000 && !note.hasAttribute('data-ia-other') && getComputedStyle(note).position !== 'sticky') note.scrollIntoView({ block: 'nearest' });
  };
  const extraSized = new ResizeObserver(() => { extraMeasured(); extraInView(); });
  const extraNoted = (arrived) => {
    const note = document.getElementById('extras-note');
    if (!note) return;
    const about = (note.className.match(/(?:^| )ia-of-([a-z_]+)/) || [])[1] || '', own = extraRow(about), text = note.textContent.trim();
    if (arrived && own && own.querySelector('.ia-extra-refused')) [own, own.querySelector('.ia-extra-about')].forEach((part) => {      // a switch goes back by itself
      if (text && !note.matches('.tone-problem')) delete part.dataset.iaRefused;
      else if (text || part.dataset.iaRefused !== undefined) part.dataset.iaRefused = text;
    });
    const other = Boolean(own) && about !== extraNow, named = other && arrived && text;
    note.toggleAttribute('data-ia-other', other && !named);
    if (named) note.dataset.iaOf = own.querySelector('.ia-extra-name > span [lang="' + (document.documentElement.lang === 'en' ? 'en' : 'nl') + '"]')?.textContent || '';
    else delete note.dataset.iaOf;
    if (arrived && text) { extraCame = performance.now(); extraInView(); }
  };
  const extraChosen = (name) => {
    const row = extraRow(name), from = row ? row.getBoundingClientRect().top : 0;
    extraNow = row ? name : '';
    extraSized.disconnect();
    document.querySelectorAll('#extras-rows .ia-extra').forEach((one) => {
      one.toggleAttribute('data-ia-chosen', one === row);
      const press = one.querySelector('.ia-extra-name');
      if (one === row) press.setAttribute('aria-current', 'true'); else if (press) press.removeAttribute('aria-current');
    });
    extraMeasured();
    if (row) {
      extraSized.observe(row.querySelector('.ia-extra-about'));
      const moved = row.getBoundingClientRect().top - from;  // the row that is pressed stays where it is
      let work = row.parentElement;
      while (work && !(work.scrollHeight > work.clientHeight + 1 && ['auto', 'scroll'].includes(getComputedStyle(work).overflowY))) work = work.parentElement;
      if (moved) (work || document.scrollingElement).scrollTop += moved;
    }
    extraNoted(false);
  };
  const extrasWatched = () => {
    const note = document.getElementById('extras-note');
    if (!note) { setTimeout(extrasWatched, 100); return; }
    settingsNamed();                                         // the page library makes a part when it is first shown, maybe after a press on the language
    new MutationObserver(settingsNamed).observe(document.getElementById('extras-rows'), { childList: true, subtree: true });
    new MutationObserver(() => extraNoted(true)).observe(note, { attributes: true, attributeFilter: ['class'], childList: true, subtree: true, characterData: true });
  };
  setTimeout(extrasWatched, 0);
  let extraPointer = false;
  document.addEventListener('pointerdown', () => { extraPointer = true; }, true);
  ['pointerup', 'pointercancel'].forEach((name) => document.addEventListener(name, () => { extraPointer = false; }, true));
  document.addEventListener('focusin', (event) => {          // while the pointer is down nothing may move under it: its press chooses
    if (!extraPointer && event.target instanceof Element && event.target.closest('#extras-rows .ia-extra-row')) extraChosen(extraOf(event.target));
  });
  document.addEventListener('change', (event) => {
    if (event.target instanceof Element && event.target.closest('#extras-rows .ia-extra-row')) extraChosen(extraOf(event.target));
  });
  const extraActs = '#extras-head .ia-acts button';
  document.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;
    const name = target.closest('#extras-rows .ia-extra-name');
    if (name) { extraChosen(name.dataset.extra); return; }
    if (target.closest('[role="tab"]')) document.querySelectorAll('#extras-rows [data-ia-refused]').forEach((part) => { delete part.dataset.iaRefused; });
    const act = target.closest(extraActs);
    if (!act) return;
    extraChosen('');                                         // the answer stands in the pane, in place of an explanation
    let tries = 0;
    const kept = () => {                                     // the button that is pressed goes: the focus goes on to the one in its place
      if (!act.isConnected && document.activeElement === document.body) {
        const next = document.querySelector(extraActs);
        if (next) { next.focus({ preventScroll: true }); return; }
      }
      if (tries++ < 60) setTimeout(kept, 50);
    };
    kept();
  });
"""
