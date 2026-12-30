"""The list at the left of the tab "Overzicht" and the script of the tab, on the parts of aid/review/layout.py and without the page library.
aid/review/overview_tab.py builds the tab from it.

The list holds the name of the tab with the sign that reads everything again, the field that finds a case again (the page library's own,
aid/review/overview_find.py), and a row for each view of the tab: under "Inkooporders" the orders without a confirmation, the orders that
changed after theirs and, only while there are some, the suggestions of a rule; under "Cijfers" what the assistant did and the figures per
supplier. All of it stands in both languages, so that the language switch asks the server for nothing.

One view is on screen at a time: the script writes it on the tab (data-view), and the style rules of aid/review/overview_css.py show it.
The tab opens on the orders without a confirmation, and a view stays while the page is open. The cases that a search found, and the file of
one of them, are views without a row: they come with the search and go with a press on a row or with an empty field. A press on a closed or
waiting case of the start page of "Beoordelen" opens its file here too, without a search; its way back leads to that page.
"""
import json
import re
from html import escape

from aid.review import layout
from aid.review.i18n import STRINGS
from aid.review.rows import ICONS

ORDERS, FIGURES = ("open", "changed", "habits"), ("activity", "suppliers")          # the views with a row, by their group
_NAMES = {"open": "overview_open_title", "changed": "overview_changed_title", "habits": "overview_row:habits", "activity": "overview_row:activity",
          "suppliers": "overview_row:suppliers"}

# The answers of a press by what they are, each by the longest piece of its text without a value in it, in both languages: an error, which
# is a red notice that stays until the next press; something to put right; and what was done, which gets a check. Any other answer says
# something to know.
_ANSWERS = {"problem": ("settings_failed",),
            "attention": ("figures_file_failed", "overview_figures_order", "overview_all_empty", "overview_all_unreadable", "overview_all_future",
                          "overview_find_gone", "overview_find_unshown"),
            "done": ("overview_said_asked", "overview_said_not_needed", "overview_said_back", "overview_said_seen", "overview_all_done",
                     "overview_all_undone", "overview_figures_saved")}
ANSWERS = {tone: sorted({max(re.split(r"\{[^}]*\}", strings[key]), key=len).strip() for strings in STRINGS.values() for key in keys})
           for tone, keys in _ANSWERS.items()}


def list_head() -> str:
    """The name of the tab and the sign that reads the lists, the suggestions and the figures again."""
    return (f'<div class="ia-both ia-list-head"><h2>{layout.both("overview_tab")}</h2><button type="button" class="ia-icon-btn" '
            f'data-overview="refresh">{ICONS["refresh"]}<span class="ia-sr">{layout.both("refresh")}</span></button></div>')


def search_sign() -> str:
    """The sign in the field that finds a case again, whose press searches as Enter does."""
    return (f'<div class="ia-both"><button type="button" class="ia-icon-btn" data-overview="search">{ICONS["search"]}'
            f'<span class="ia-sr">{layout.both("overview_find_go")}</span></button></div>')


def rows() -> str:
    """The rows of the views in their two groups. The script fills in the counts, and the second line of the first row, from what the views
    themselves say (data-count and data-about of their element), and hides the row of the suggestions while there are none."""
    def row(view: str) -> str:
        about = {"open": "", "changed": layout.both("overview_about:changed"), "habits": layout.both("overview_about:habits")}.get(view)
        return layout.item((layout.both(_NAMES[view]), ""), None if about is None else (about, ""), value=view, chosen=view == "open")

    return (f'<nav class="ia-both ia-ov-rows">{layout.group(layout.both("overview_group:orders"))}{"".join(row(view) for view in ORDERS)}'
            f'{layout.group(layout.both("overview_group:figures"))}{"".join(row(view) for view in FIGURES)}</nav>')


def back() -> str:
    """The way back from the file of a case: to the cases found, and to the start page of "Beoordelen" for one that was opened there. The
    style rules show the one of the two that the script asks for (data-from of the tab)."""
    return (f'<div class="ia-both">{layout.back(layout.both("find_aria"), act="overview-back")}'
            f'{layout.back(layout.both("start_overview"), go="beoordelen")}</div>')


def opened_mark(case_id: str, at: int) -> str:
    """The mark of a case file that the start page of "Beoordelen" opened, at the moment `at`, by which the script knows each such press."""
    return f'<span data-at="{at}" data-case="{escape(case_id)}"></span>'


def activity_head() -> str:
    """The title of what the assistant did, and the line under it for each way of counting; the style rules show that of the way chosen."""
    states = "".join(f'<p class="ia-state is-{by}"><span>{layout.both(f"overview_figures_state:{by}")}</span></p>' for by in ("week", "month"))
    return f'<div class="ia-both ia-ov">{layout.head(layout.both("figures_title"), states)}</div>'


def suppliers_head() -> str:
    """The title of the figures per supplier; the line under it, the period, comes with the figures."""
    return f'<div class="ia-both ia-ov">{layout.head(layout.both("figures_sup_title"))}</div>'


# The script of the tab (js_on_load of the rows: `element` is that part). It writes the view on screen on the tab (data-view) and which side
# of its switch a list shows (data-show on its view), and hands every press to the page's own controls, which are in the page out of sight.
# `wanted` is the view that the buyer asked for: a row, or "found" from a search on. A search shows its view as soon as the server has
# opened it, and the file of a case while there is one; until then the view before it stays. The file of a case that the start page of
# "Beoordelen" opened comes with a mark of its press (opened_mark): the script then shows it as after a search, with the way back to that page
# (data-from), and once it is closed the view before it, or the cases of an earlier search. A press on a row, or an emptied field, closes
# the results, or such a file, on the server too. The two folds of the figures are the page library's own and are read when they are opened: the first look at
# their view presses the fold, which stays open from then on, so that "Lijst vernieuwen" reads the figures too. The counts of the rows, and
# the tone of each answer (data-tone, by ANSWERS), are read from the page after every change of it. An answer stands in the place of the line
# under the title until the next press in its view, or until the buyer goes to another one (data-old), and an error is a notice of its own.
SCRIPT = """
const page = element.closest('#overview-page');
const answers = __ANSWERS__;
const one = (selector, from = page) => from.querySelector(selector);
const all = (selector, from = page) => Array.from(from.querySelectorAll(selector));
const press = (selector) => { const found = one(selector); if (found && !found.disabled) found.click(); return Boolean(found); };
const set = (what, name, value) => {
  if (what.getAttribute(name) === value) return;
  if (value === null) what.removeAttribute(name); else what.setAttribute(name, value);
};
const write = (what, text) => { if (what && what.textContent !== text) what.textContent = text; };
const places = { open: '#overview-view-open', changed: '#overview-view-changed', habits: '#overview-habits', activity: '#overview-activity',
  suppliers: '#overview-suppliers', found: '#overview-found', case: '#overview-case' };
const answered = '[data-act]:not([data-act="open"]):not([data-act="lang"]), #overview-all button, .ia-ov-save';      // the presses that get an answer
const notes = (from) => all('.block.ia-ov-note', from), told = () => all('.block.ia-ov-note, .block.ia-ov-told');
const day = '#overview-all-day input, #overview-all-day textarea';
const read = new Set();                                     // the folds of the figures that were opened
let row = 'open', wanted = 'open', shown = '', opened = '', tops = {}, turn = 0, arrived = false, marked = '', from = '';
const scrolled = (view) => { const place = one(places[view]); return place ? all('.ia-ov-frame, .ia-fig-scroll', place) : []; };
const habits = '#overview-habits [data-part], #overview-habits > .block:not(#overview-habits-list)';       // the suggestions, or the line that says they failed
const part = (view) => one(view === 'habits' ? habits : '.ia-ov[data-part="' + view + '"]');
const old = (view) => {                                      // the buyer goes on: no answer is new any more, but that of a file, for its download
  turn += 1;
  notes(view).forEach((note) => { if (!note.closest('.ia-ov-kept')) note.dataset.old = 'true'; });
};
const sync = () => {
  const found = one('#overview-found, #overview-results > .block'), file = one('#overview-case');
  const mark = one('#overview-case-from [data-at]');
  if (mark && mark.dataset.at !== marked) {                   // opened on the start page, maybe in the place of another file
    marked = mark.dataset.at;
    opened = mark.dataset.case;
    from = 'start';
    wanted = 'found';
    if (shown === 'case') { arrived = true; old(); one('#overview-work').scrollTop = 0; }
  }
  if (!file) from = '';
  set(page, 'data-from', from || null);
  if (wanted === 'habits' && !part('habits')) wanted = row = 'open';
  const next = wanted !== 'found' ? wanted : file ? 'case' : found ? 'found' : shown || row;
  if (next !== shown) {
    const before = shown;
    if (before) tops[before] = scrolled(before).map((frame) => frame.scrollTop);
    shown = next;
    set(page, 'data-view', shown);
    scrolled(shown).forEach((frame, index) => { if (tops[shown]?.[index]) frame.scrollTop = tops[shown][index]; });
    if (before === 'case' && shown === 'found') one('button[data-case="' + CSS.escape(opened) + '"]')?.focus({ preventScroll: true });
    arrived = shown === 'case';
    if (before) old();
    one('#overview-work').scrollTop = 0;
  }
  const back = arrived && one(from ? '.ia-back[data-ia-go]' : '.ia-back:not([data-ia-go])');
  if (back && back.offsetParent) {                            // the file of a case is in the page: the keyboard goes on from its way back
    arrived = false;
    back.focus({ preventScroll: true });
  }
  if ((shown === 'activity' || shown === 'suppliers') && !read.has(shown)) {
    const fold = one('#overview-' + shown + '-fold > button.label-wrap');
    if (fold) { read.add(shown); if (!fold.classList.contains('open')) fold.click(); }
  }
  all('.ia-item', element).forEach((item) => {
    const view = item.dataset.value, said = part(view);
    set(item, 'aria-current', view === shown ? 'true' : null);
    set(item, 'hidden', view === 'habits' && !said ? '' : null);
    write(one('.ia-item-a > span:last-child', item), said?.dataset.count || '');
    if (said?.dataset.about) write(one('.ia-item-b > span:first-child', item), said.dataset.about);
  });
  all('.ia-ov-view').forEach((view) => {
    const side = view.dataset.show || 'list';
    all('.lists-shows > [data-show]', view).forEach((show) => set(show, 'aria-pressed', String(show.dataset.show === side)));
  });
  told().forEach((note) => {
    const text = note.textContent.trim();
    if (text !== (note.dataset.text || '')) { note.dataset.text = text; delete note.dataset.old; }
    set(note, 'data-tone', text ? Object.keys(answers).find((tone) => answers[tone].some((piece) => text.includes(piece))) || 'info' : null);
  });
};
const chosen = (view) => {
  const left = wanted === 'found' || one('#overview-found');
  wanted = row = view;
  if (left && !press('#overview-found-close')) press('#overview-case-close');      // a file that no search opened
  sync();
};
const search = () => { wanted = 'found'; setTimeout(sync); };
page.addEventListener('click', (event) => {
  const target = event.target instanceof Element ? event.target : null, button = target && target.closest('button, tr[data-case]');
  if (!button) return;
  const view = button.closest('.ia-ov-view');
  if (button.matches('.ia-ov-rows .ia-item')) chosen(button.dataset.value);
  else if (button.dataset.overview === 'refresh') press('#overview-refresh');
  else if (button.dataset.overview === 'search') { press('#overview-find-go'); search(); }
  else if (button.matches('.ia-back')) {
    if (!one('#overview-found, #overview-results > .block')) wanted = row;      // no search stands behind the file: the view before it is next
    press('#overview-case-close');
  }
  else if (button.dataset.case) { opened = button.dataset.case; from = ''; }
  else if (button.dataset.show && view) {
    if (view.dataset.show !== button.dataset.show) { view.dataset.show = button.dataset.show; old(view); }
    if ('day' in button.dataset) one(day)?.focus();
    sync();
  }
  if (view && button.matches(answered)) {                     // the same answer as before is no change of the page: it is new all the same
    const now = turn;
    setTimeout(() => { if (now === turn) notes(view).forEach((note) => { delete note.dataset.old; }); }, 1500);
  }
  const next = button.closest('#overview-all-back') ? day : button.closest('#overview-activity-more') ? '#overview-activity-table .ia-fig-scroll' : '';
  if (next) setTimeout(() => { if (!button.isConnected) one(next)?.focus({ preventScroll: true }); }, 1500);      // a button that goes with its press
}, true);
page.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && !event.isComposing && event.target instanceof Element && event.target.closest('#overview-find-text')) search();
}, true);
page.addEventListener('input', (event) => {
  const field = event.target instanceof Element ? event.target.closest('#overview-find-text input, #overview-find-text textarea') : null;
  if (field && !field.value && wanted === 'found' && !from) chosen(row);      // a file of the start page came without a search
});
page.addEventListener('change', (event) => {                // another period searches again
  if (!(event.target instanceof Element) || !event.target.closest('#overview-find-period')) return;
  setTimeout(() => { press('#overview-find-go'); search(); }, 50);
});
page.addEventListener('pointerover', (event) => {           // the name of a sign as its tooltip, in the language of the page
  const sign = event.target instanceof Element ? event.target.closest('.ia-icon-btn') : null;
  const name = sign && (one('.ia-sr [lang="' + document.documentElement.lang + '"]', sign) || one('.ia-sr', sign));
  if (name) set(sign, 'title', name.textContent);
});
new MutationObserver(sync).observe(page, { childList: true, subtree: true, characterData: true });
sync();
""".replace("__ANSWERS__", json.dumps(ANSWERS, ensure_ascii=False))
