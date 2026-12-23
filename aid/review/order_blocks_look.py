"""The style rules and the script of the blocks of the tab "In Exact invoeren" (aid/review/order_blocks.py), which aid/review/look.py adds
to the page's own (PAGE_CSS, PAGE_JS). The rules show the blocks only while they stand on the page (a block carries .ia-blocks), so that
the tab is the one of before while the switch hand_helpers is off. The script rides on the one of the table (aid/review/look.py, _OTHER_JS):
the ticks of the steps are the ticks of that script and reach the hidden group of the page; this adds the tick of an order, the search
field (it hides the orders that do not match, as one types, and the tick-all and the count then work on what shows) and the proxy
of the button "Map openen". It asks the server nothing itself.
"""

CSS = """
/* the switch hand_helpers: blocks of the orders in place of the table, the choices of a group and the section of the confirmations.
   The page's own rules carry the page library's prefix, so a rule here that changes what they lay out names its id twice */
#hand-undo-last, #hand-open-folder { display: none; }
#hand-undo-last#hand-undo-last { font-size: 0 !important; }
#hand-undo-last::after { content: attr(data-label); font-size: 15px; line-height: 20px; }
.tabitem:has(.ia-blocks) #hand-undo-last { display: inline-flex; width: auto; min-width: 0; min-height: 38px; margin: 0; padding: 6px 14px; }
/* the pair for one block goes, as each block has its own tick; of the row of a price list its file stays, with the choice of the list: its two
   presses for the whole list are the tick at the head of the list */
.tabitem:has(.ia-blocks) #hand-pairs#hand-pairs > .row:not(#hand-pricelists), .tabitem:has(.ia-blocks) #hand-confirm-part#hand-confirm-part { display: none; }
.tabitem:has(.ia-blocks) #hand-pricelists#hand-pricelists > button:not(#hand-pricelist-download), .tabitem:has(.ia-blocks) #hand-pricelists#hand-pricelists:not(:has(#hand-pricelist-download)) { display: none; }
.tabitem:has(.ia-blocks) #hand-lower#hand-lower { flex: 0 0 auto; }
.tabitem:has(.ia-blocks) #hand-done-part#hand-done-part { flex: 1 1 100%; grid-template-rows: auto auto auto auto; }
.tabitem:has(.ia-blocks) .form:has(> #hand-done-list), .tabitem:has(.ia-blocks) #hand-done-list { max-height: 240px; overflow: auto; }
.tabitem:has(.ia-blocks) #hand-table#hand-table { flex: 1000 1 0; min-height: 185px; }
/* nothing handled: the lower part is one line, without the two buttons that would do nothing */
.tabitem:has(.ia-blocks):not(:has(#hand-done-list input)) #hand-done-row#hand-done-row { display: none; }
.tabitem:has(.ia-blocks):not(:has(#hand-done-list input)) #hand-done-part#hand-done-part { display: block; }
.tabitem:has(.ia-blocks):not(:has(#hand-done-list input)) #hand-done p { display: inline; margin: 0 10px 0 0; }
.tabitem:has(.ia-blocks) #hand-actions#hand-actions { flex: 0 0 auto; }
.tabitem:has(.ia-blocks) #hand-actions#hand-actions > .row { flex: 1 1 760px; }
.ia-blocks .ia-hand-scroll { padding: 2px; background: none; }
.ia-hand-total { margin: 0; padding: 0 2px 4px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#hand-table#hand-table .ia-blocks .ia-scroll-wrap { position: relative; display: flex; flex-direction: column; flex: 1 1 0; min-height: 0; }
.ia-scroll-wrap.ia-runs-on > .ia-hand-scroll { -webkit-mask-image: linear-gradient(to bottom, var(--ia-ink) calc(100% - 44px), transparent); mask-image: linear-gradient(to bottom, var(--ia-ink) calc(100% - 44px), transparent); }
.ia-more-below { position: absolute; bottom: 2px; left: 50%; transform: translateX(-50%); margin: 0; padding: 2px 12px; white-space: nowrap; pointer-events: none; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--ia-ink); background: var(--ia-surface); border: 1px solid var(--ia-line-strong); border-radius: 999px; }
.ia-more-below[hidden] { display: none; }
.ia-blocks .ia-hand-tools { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 14px; }
#hand-actions > .ia-hand-tools { gap: 4px 14px; padding-left: 10px; }
#hand-actions > .ia-hand-tools .ia-tick-all { margin-right: 6px; display: inline-flex; align-items: center; gap: 8px; white-space: nowrap; }
.ia-hand-search { appearance: auto; width: 310px; max-width: 100%; min-height: 34px; padding: 4px 10px; font-size: 15px; color: var(--ia-ink); background: var(--ia-surface); border: 1px solid var(--ia-line-strong); border-radius: 6px; }
#hand-ticked-hidden:not(:empty) { font-size: 13px; margin-right: 8px; }
.ia-folder { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 10px; padding: 4px 2px 8px; font-size: 14px; line-height: 20px; color: var(--ia-muted); }
.ia-folder code { max-width: 100%; overflow-wrap: break-word; color: var(--ia-ink); font-size: 13px; }
.ia-folder-note { margin: 0 0 6px; font-size: 13px; line-height: 18px; color: var(--ia-attention); }
.ia-open-folder { min-height: 30px; padding: 3px 12px; font-size: 14px; color: var(--ia-ink); background: var(--ia-surface); border: 1px solid var(--ia-line-strong); border-radius: 6px; cursor: pointer; }
.ia-order { margin: 0 0 8px; background: var(--ia-surface); border: 1px solid var(--ia-line-strong); border-left: 4px solid var(--ia-accent); border-radius: 8px; }
.ia-order.ia-filtered, .ia-blocks-none[hidden] { display: none; }
.ia-order-head { display: flex; align-items: center; gap: 10px; padding: 6px 10px; font-size: 15px; line-height: 22px; background: var(--ia-tint); border-radius: 8px 8px 0 0; }
.ia-order-title { flex: 1 1 auto; min-width: 0; font-weight: 600; color: var(--ia-ink); }
.ia-order-title .ia-supplier { margin-left: 8px; font-weight: 400; color: var(--ia-muted); }
.ia-confirmed { flex: 0 0 auto; font-size: 13px; color: var(--ia-muted); }
.ia-order-head input[type="checkbox"], .ia-step input[type="checkbox"] { appearance: auto; width: 17px; height: 17px; margin: 0; flex: 0 0 auto; accent-color: var(--ia-accent); cursor: pointer; }
.ia-order-hint { margin: 0; padding: 3px 10px 3px 37px; font-size: 13px; line-height: 18px; color: var(--ia-attention); }
.ia-steps { padding: 2px 0 4px; }
.ia-step { display: grid; grid-template-columns: 17px 96px minmax(110px, 150px) 124px 168px 16px minmax(0, 1fr); align-items: center; gap: 2px 10px; padding: 3px 10px; font-size: 14px; line-height: 20px; font-variant-numeric: tabular-nums; }
.ia-step:hover { background: var(--ia-tint); }
.ia-step.ia-ticked, .ia-step.ia-ticked:hover { background: var(--ia-accent-tint); }
.ia-step .ia-what { grid-column: 2 / -1; min-width: 0; overflow-wrap: break-word; }
.ia-step .ia-wide { grid-column: 4 / 7; min-width: 0; overflow-wrap: break-word; }
.ia-step .ia-old { min-width: 0; text-align: right; color: var(--ia-muted); overflow-wrap: break-word; }
.ia-step .ia-date { white-space: nowrap; }
.ia-step .ia-arrow { color: var(--ia-muted); text-align: center; }
.ia-step .ia-file { font-weight: 600; }
.ia-step .ia-step-note { grid-column: 2 / -1; font-size: 13px; line-height: 18px; color: var(--ia-attention); }
.ia-step .ia-hand-back { font-weight: 600; color: var(--ia-attention); }
.ia-tryout-head { font-weight: 600; color: var(--ia-attention); }
.ia-then { margin: 0; padding: 2px 10px 4px 37px; font-size: 13px; line-height: 18px; color: var(--ia-muted); }
#hand-table#hand-table .ia-blocks .ia-new .ia-daychip { margin: 0 0 0 10px; font-size: 13px; }
.ia-step .ia-what .ia-copy { margin-left: 6px; }
.ia-blocks .ia-copy, .ia-folder .ia-copy { display: inline-flex; align-items: center; gap: 4px; padding: 1px 6px; font: inherit; color: var(--ia-ink); background: none; border: 1px solid transparent; border-radius: 4px; cursor: pointer; }
.ia-blocks .ia-copy:hover { background: var(--ia-surface); border-color: var(--ia-line-strong); }
.ia-blocks .ia-copy.copied { color: var(--ia-ink); background: var(--ia-accent-tint); border-color: var(--ia-accent); }
.ia-blocks .ia-copy .ia-icon { flex: 0 0 auto; width: 13px; height: 13px; opacity: .55; }
.ia-blocks-empty, .ia-blocks-none { margin: 8px 4px; color: var(--ia-muted); }
.ia-blocks :focus-visible { outline: 2px solid var(--ia-ring, var(--ia-accent)); outline-offset: 1px; }
"""

JS = """
  // the switch hand_helpers: the tick of an order, the search field and the proxy of "Map openen" (aid/review/order_blocks_look.py)
  const blockSearch = { term: window.iaHandSearch || new URLSearchParams(window.location.search).get('order') || '' };
  const blockFilter = () => {
    const frame = document.querySelector('#hand-table .ia-blocks');
    if (!frame) return;
    const box = document.getElementById('hand-search');
    if (box && box.value !== blockSearch.term) box.value = blockSearch.term;
    const words = blockSearch.term.trim().toLowerCase().split(/\\s+/).filter(Boolean);
    let shown = 0;
    frame.querySelectorAll('.ia-order').forEach((order) => {
      const wanted = words.every((word) => (order.dataset.search || '').includes(word));
      if (order.classList.contains('ia-filtered') === wanted) order.classList.toggle('ia-filtered', !wanted);
      if (wanted) shown += 1;
    });
    const none = frame.querySelector('.ia-blocks-none');
    if (none) none.hidden = shown > 0 || frame.querySelectorAll('.ia-order').length === 0;
  };
  const blockMarks = () => {
    const frame = document.querySelector('#hand-table .ia-blocks');
    if (!frame) return;
    let hidden = 0;
    frame.querySelectorAll('.ia-order').forEach((order) => {
      const ticks = Array.from(order.querySelectorAll('input.ia-hand-tick'));
      const on = ticks.filter((tick) => tick.checked).length;
      if (order.classList.contains('ia-filtered')) hidden += on;
      const head = order.querySelector('input.ia-order-tick');
      if (head) {
        const all = ticks.length > 0 && on === ticks.length;
        if (head.checked !== all) head.checked = all;
        const some = on > 0 && on < ticks.length;
        if (head.indeterminate !== some) head.indeterminate = some;
      }
    });
    const line = document.getElementById('hand-ticked-hidden');
    const words = (frame.dataset.hidden || '').split('{n}').join(String(hidden));
    const gone = hand.cleared ? (frame.dataset.cleared || '').split('{n}').join(String(hand.cleared)) : '';
    const said = hidden ? words : gone;
    if (line && line.textContent !== said) line.textContent = said;
  };
  const blockLabels = () => {
    const frame = document.querySelector('#hand-table .ia-blocks');
    const undo = document.getElementById('hand-undo-last');
    if (frame && undo && frame.dataset.undo && undo.getAttribute('data-label') !== frame.dataset.undo) {
      undo.setAttribute('data-label', frame.dataset.undo);          // drawn by the style rule (::after), so that the page library's own text stays as it is
      undo.setAttribute('aria-label', frame.dataset.undo);
    }
    const row = document.querySelector('#hand-actions > .row');
    if (frame && undo && row && undo.parentElement !== row) row.appendChild(undo);     // after "Niet invoeren", where the buyer looks
  };
  // how many orders and price lists (of those the search shows) stand above the list, and at its foot how many follow below
  const blockWords = (frame, orders) => {
    const words = (key, n) => (frame.dataset[n === 1 ? key + 'One' : key + 'Many'] || '').split('{n}').join(String(n));
    const lists = orders.filter((order) => (order.dataset.block || '').startsWith('list:')).length;
    const parts = [];
    if (orders.length - lists || !lists) parts.push(words('orders', orders.length - lists));
    if (lists) parts.push(words('lists', lists));
    return parts;
  };
  const blockBelow = () => {
    const frame = document.querySelector('#hand-table .ia-blocks');
    const area = frame && frame.querySelector('.ia-hand-scroll');
    if (!area) return;
    const shownNow = Array.from(area.querySelectorAll('.ia-order:not(.ia-filtered)'));
    const steps = shownNow.reduce((n, order) => n + order.querySelectorAll('input.ia-hand-tick').length, 0);
    const total = frame.querySelector('.ia-hand-total');
    const said = [...blockWords(frame, shownNow), (frame.dataset[steps === 1 ? 'stepsOne' : 'stepsMany'] || '').split('{n}').join(String(steps))].join(', ');
    if (total && total.textContent !== said) total.textContent = said;
    const more = area.scrollHeight - area.scrollTop - area.clientHeight > 4;
    const foot = area.getBoundingClientRect().bottom + 1;
    const below = more ? shownNow.filter((order) => order.getBoundingClientRect().bottom > foot) : [];
    const what = below.length ? blockWords(frame, below).join(frame.dataset.and || ', ') : '';
    const line = frame.querySelector('.ia-more-below');
    const words = !more ? '' : what ? (frame.dataset.more || '').split('{what}').join(what) : frame.dataset.moreSome || '';
    if (line) {
      if (line.textContent !== words) line.textContent = words;
      if (line.hidden === Boolean(words)) line.hidden = !words;
      line.parentElement.classList.toggle('ia-runs-on', more);
    }
  };
  let blockBelowDue = false;
  const blockBelowSoon = () => {
    if (blockBelowDue) return;
    blockBelowDue = true;
    requestAnimationFrame(() => { blockBelowDue = false; blockBelow(); });
  };
  document.addEventListener('scroll', (event) => {
    if (event.target instanceof Element && event.target.matches('#hand-table .ia-hand-scroll')) blockBelowSoon();
  }, true);
  window.addEventListener('resize', blockBelowSoon);
  const blockSettle = () => { blockFilter(); handSync(); blockMarks(); blockLabels(); blockBelowSoon(); };
  blockSettle();
  new MutationObserver(blockSettle).observe(document.body, { childList: true, subtree: true });
  document.addEventListener('input', (event) => {
    if (event.target instanceof Element && event.target.matches('#hand-search')) {
      blockSearch.term = event.target.value;
      window.iaHandSearch = blockSearch.term;
      blockSettle();
    }
  }, true);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && event.target instanceof Element && event.target.matches('#hand-search')) event.preventDefault();
  }, true);
  document.addEventListener('change', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;
    if (target.matches('#hand-table input.ia-order-tick')) {
      const ticks = Array.from(target.closest('.ia-order').querySelectorAll('input.ia-hand-tick'));
      ticks.forEach((tick) => { tick.checked = target.checked; });
      handMany(ticks, target.checked);
      setTimeout(blockSettle, 0);
    } else if (target.matches('#hand-table input.ia-hand-tick, #hand-tick-all-box, #hand-rows input')) {
      setTimeout(blockSettle, 0);
    }
  }, false);
  document.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    const go = target ? target.closest('a[href*="tab=invoeren"]') : null;
    if (go) {                                    // "Naar In Exact invoeren" under the answer of a close: the tab opens, the order is searched
      event.preventDefault();
      blockSearch.term = new URL(go.getAttribute('href'), window.location.href).searchParams.get('order') || '';
      window.iaHandSearch = blockSearch.term;
      const names = ['In Exact invoeren', 'Enter in Exact'];
      const tab = Array.from(document.querySelectorAll('[role="tab"]')).find((one) => names.some((name) => one.textContent.trim().startsWith(name)));
      if (tab) tab.click();
      return;
    }
    if (target && target.closest('#hand-table .ia-open-folder')) {
      const proxy = document.querySelector('#hand-open-folder');
      if (proxy) proxy.click();
    }
  });
"""
