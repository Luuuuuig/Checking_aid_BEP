"""The two lists of orders of the tab "Overzicht" as HTML text, without the page library: the orders that still wait for a confirmation, and
the orders that changed after theirs. aid/review/overview_tab.py builds the tab from it, on the parts of aid/review/layout.py; its words are
in aid/review/i18n.py (the keys that begin with "overview_"), and everything here is tested as text (aid/tests/test_overview.py). It reads
nothing from disk and writes nothing.

Each list is one view of the tab: its title, one line that counts the orders, a switch between what is in the list and what the buyer
took off it, the table and, under the table, one sentence for the orders that do not wait long enough yet and a warning for the folders and
files that could not be read. aid/review/overview_page.py says which of the two sides of the switch is on screen, and the style rules of
aid/review/overview_css.py give each part its place (is-list and is-left name the parts of one side only).

The orders without a confirmation (open_part) are shown as aid/unconfirmed.py gives them, in its order, each with its number, the supplier,
the day it was sent, the working days it has waited and its first delivery; a first delivery that has passed, or is at most SOON working
days away, is in the attention tone and says so in words (a colour never says something alone). The orders that changed after their
confirmation (changed_part) are shown as aid/changed_orders.py gives them: the number, the supplier, the day the confirmation was compared,
the day of the new print with its version (or "export") and how many changes it holds. An open order whose only changes are lines gone from
an export has no e-mail: a sentence says so beside "Gezien". An empty list is one quiet sentence and no table. At most MOST lines of a
list are drawn, with a sentence that says how many there are.

A line opens on a press, on its number, which is a button, or anywhere on the line but on its own buttons, and one line of a list is open
at a time; the icon beside the number copies it. What an open line holds stands in a panel beside the table, so that the other orders stay
in view. For an order without a confirmation it is the e-mail that asks the supplier for it (the subject and the text as
aid/unconfirmed.py writes them, in the language chosen among Dutch, English and German), "Openen in Outlook" (the mailto link), "Tekst
kopiëren", the sentence that the buyer sends the message himself, and under a line "Ik heb deze verstuurd" (the note "asked": the line then
says "herinnerd op 22-12-2026" and stays on the list) and "Geen bevestiging nodig" (the note "not_needed"). An order without an address
that the settings accept has no link; the panel says that the address is not known, or is not usable, with a press that opens the section
where it is set, and copying the text is then the first thing to do. A text that is too long for a link of the mail program (the e-mail is
not `whole`) has its link all the same, and a sentence says that the text is to be copied into the e-mail. The orders that the buyer left
out one by one stand on the other side of the switch, each with "Weer tonen" (the note "back"). The aid sends nothing: the buttons only
note, copy or open the buyer's own mail program.

The part is drawn again after every press, so SCRIPT (the script of each part's gr.HTML) keeps what the buyer was doing across it: the
folds that were open, the place in the table that scrolls, and the control that had the focus; a press sends its act and the order's
number to the page (trigger), which checks both against the lists as they are then.

Every text that comes from a document or a file (a PO number, a supplier, an address, the text of an e-mail) is escaped before it is HTML,
in text and in attributes alike. The words come from aid/review/i18n.py in the language given; a day is written 22-12-2026 in both.
"""
import re
from collections.abc import Callable, Collection
from datetime import date
from html import escape

from aid.changed_orders import ChangedOrder, ChangedOrders
from aid.review import layout
from aid.review.i18n import STRINGS
from aid.review.rows import ICONS
from aid.order_reads import Named
from aid.unconfirmed import LANGUAGES, OpenOrder, OpenOrders, Reminder, sentence, working_days_since

TAB = "overzicht"                                # the id of the tab on the page
SOON = 5                                         # a first delivery at most this many working days away is in the attention tone
MOST = 500                                       # the most lines of a list that are drawn
_MARKS = re.compile(r"([!-/:-@\[-`{-~])")        # every ASCII mark: Markdown takes each, escaped, as itself
_DAY = re.compile(r"([0-9]{1,2})[-./]([0-9]{1,2})[-./]([0-9]{4})")     # 22-12-2026, also 22.12.2026, 22/12/2026 and 2-3-2026
_ISO_DAY = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")               # 2026-12-22


# What runs in the browser for each part of the tab (js_on_load of its gr.HTML: `element` is the part, `trigger` and `watch` are the page
# library's). A press on a copy button copies its text through the browser's clipboard, or, where the browser gives a page none, through
# a field of the page for a moment; the part's own line (data-said) says what was copied (the button's data-label, else the text itself)
# or that copying did not work, in the words of the part (data-copied, data-failed), and the button shows a check for a moment. A press on
# anything that has a data-act (a button, or a line outside its own buttons) sends that act, the order's number, the
# language and the button's key (the version and print that "Gezien" was drawn for) to the page; the page draws the part again, so
# before it the script notes the place of each table that scrolls, of the line that is pressed in it, and the control that is to have the focus
# (data-focus-after, else data-focus), and after it, whenever the part's value changed, sets the folds as they were, the tables at their
# place (the line that was pressed where it was under the pointer, since the panel makes the table narrower) and the focus back. Where the panel
# stands above the table (a narrow window) it is brought into view. A text of a document is set as text, never read as markup.
SCRIPT = """
const last = { focus: '', tops: [], card: 0, act: '', po: '', at: 0 };
const keep = {};
const copyText = (button) => {
  const text = button.dataset.copy || '';
  const shown = button.dataset.label || text;
  const part = button.closest('[data-part]') || element;
  const line = part.querySelector('[data-said]');
  const done = (ok) => {
    if (line) {
      line.textContent = ((ok ? part.dataset.copied : part.dataset.failed) || '').split('{text}').join(shown);
      line.classList.toggle('refused', !ok);
    }
    clearTimeout(button.copiedTimer);
    button.classList.toggle('copied', ok);
    button.classList.toggle('refused', !ok);
    button.copiedTimer = setTimeout(() => button.classList.remove('copied', 'refused'), 1500);
  };
  const throughAField = () => {
    const field = document.createElement('textarea');
    field.value = text;
    field.setAttribute('readonly', '');
    field.setAttribute('aria-hidden', 'true');
    field.style.position = 'fixed';
    field.style.opacity = '0';
    document.body.appendChild(field);
    field.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (error) { ok = false; }
    field.remove();
    button.focus({ preventScroll: true });
    return ok;
  };
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(() => done(true), () => done(throughAField()));
  } else {
    done(throughAField());
  }
};
const frames = () => Array.from(element.querySelectorAll('.ia-ov-frame'));
const lineOf = (po) => Array.from(element.querySelectorAll('tr.ia-ov-row')).find((row) => row.dataset.po === po);
element.addEventListener('toggle', (event) => {
  const fold = event.target;
  if (fold && fold.matches && fold.matches('details[data-fold]')) keep[fold.dataset.fold] = fold.open;
}, true);
element.addEventListener('click', (event) => {
  const target = event.target instanceof Element ? event.target : null;
  if (!target) return;
  const copy = target.closest('button[data-copy]');
  if (copy) {
    event.preventDefault();
    copyText(copy);
    return;
  }
  const press = target.closest('[data-act]');
  if (!press || !element.contains(press)) return;
  if (press.tagName !== 'BUTTON' && target.closest('a, button, input, summary, textarea, select, label')) return;
  event.preventDefault();
  const card = element.querySelector('.ia-ov-card'), line = lineOf(press.dataset.po);
  last.tops = frames().map((frame) => frame.scrollTop);
  last.card = card ? card.scrollTop : 0;
  last.focus = press.dataset.focusAfter || press.dataset.focus || '';
  last.act = press.dataset.act;
  last.po = press.dataset.po || '';
  last.at = line ? line.getBoundingClientRect().top : 0;
  trigger('click', { act: press.dataset.act, po: press.dataset.po || '', lang: press.dataset.lang || '', key: press.dataset.key || '' });
});
watch('value', () => {
  element.querySelectorAll('details[data-fold]').forEach((fold) => {
    if (keep[fold.dataset.fold] !== undefined && fold.open !== keep[fold.dataset.fold]) fold.open = keep[fold.dataset.fold];
  });
  frames().forEach((frame, index) => { if (last.tops[index]) frame.scrollTop = last.tops[index]; });
  const card = element.querySelector('.ia-ov-card'), line = lineOf(last.po), frame = line ? line.closest('.ia-ov-frame') : null;
  if (last.act === 'open' && frame) {
    frame.scrollTop += line.getBoundingClientRect().top - last.at;
    const head = frame.querySelector('thead');
    const over = frame.getBoundingClientRect().top + (head ? head.offsetHeight : 0) - line.getBoundingClientRect().top;
    const under = line.getBoundingClientRect().bottom - frame.getBoundingClientRect().bottom;
    if (over > 0) frame.scrollTop -= over;
    else if (under > 0) frame.scrollTop += under;
    if (window.innerWidth < 1100) (card || line).scrollIntoView({ block: card ? 'start' : 'nearest' });
  }
  if (last.act === 'lang' && card) card.scrollTop = last.card;
  if (last.focus) {
    const found = Array.from(element.querySelectorAll('[data-focus]')).find((one) => one.dataset.focus === last.focus);
    if (found) found.focus({ preventScroll: true });
  }
  Object.assign(last, { focus: '', tops: [], card: 0, act: '', po: '', at: 0 });
});
"""


def day_text(day: date) -> str:
    """A day as the page writes it, in both languages: 22-12-2026."""
    return f"{day:%d-%m-%Y}"


def label(language: str, count: int | None) -> str:
    """The label of the tab: "Overzicht", and "Overzicht (4)" when `count` orders wait longer than the setting; no number while it is not
    known (None) or when none waits."""
    t = STRINGS[language]
    return t["overview_tab_count"].format(n=count) if count else t["overview_tab"]


def parse_day(text: str | None) -> date | None:
    """The day that the buyer typed, as the page writes one (22-12-2026; also 22.12.2026, 22/12/2026, 2-3-2026 and 2026-12-22), with
    spaces around it allowed; None for anything else, a day that is not on the calendar included."""
    text = (text or "").strip()
    try:
        if found := _DAY.fullmatch(text):
            return date(int(found[3]), int(found[2]), int(found[1]))
        if found := _ISO_DAY.fullmatch(text):
            return date(int(found[1]), int(found[2]), int(found[3]))
    except ValueError:
        return None
    return None


def literal(text: str) -> str:
    """A text of a document as Markdown shows it as it is, at the start of a line too: every ASCII mark escaped, and a space after a space,
    or at the start, as a space that HTML does not fold away (for a note of the tab that stands in a Markdown component)."""
    return re.sub(r"(?:^|(?<= )) ", "\u00a0", _MARKS.sub(r"\\\1", text))


def _attr(text: str) -> str:
    """A text as the value of an attribute in double quotes."""
    return escape(text, quote=True)


def _words(t: dict[str, str], key: str, n: int, **fields) -> str:
    """The words of the key in the singular for one and in the plural for any other number (key_one, key_many), with {n} and the fields."""
    return t[f"{key}_{'one' if n == 1 else 'many'}"].format(n=n, **fields)


def _workdays(t: dict[str, str], n: int) -> str:
    """A number of working days in words: 1 werkdag, 3 werkdagen."""
    return _words(t, "overview_workdays", n)


def _root(part: str, t: dict[str, str], inside: str, count: int, about: str = "") -> str:
    """The element of a part of the tab, which carries what its row in the list at the left says (data-count, and data-about for its second
    line where that depends on a setting) and the words of the copy buttons for the page's script (data-copied, data-failed), and holds the
    line that says what a press copied (data-said)."""
    words = {"count": str(count), "copied": t["overview_copied"], "failed": t["overview_copy_failed"]} | ({"about": about} if about else {})
    attributes = " ".join(f'data-{name}="{_attr(text)}"' for name, text in words.items())
    return f'<div class="ia-ov" data-part="{part}" {attributes}>{inside}<p class="ia-ov-said" role="status" aria-live="polite" data-said></p></div>'


def _days(text: str) -> str:
    """A text as HTML, whose days do not break at the end of a line."""
    return re.sub(r"\b\d\d-\d\d-\d{4}\b", lambda found: f'<span class="ia-nowrap">{found[0]}</span>', escape(text))


def _head(title: str, listed: str, left: str) -> str:
    """The title of a part and the line under it for each side of its switch: what counts the orders in the list, and what is said of those
    that are not in it. The title can take the focus (tabindex -1), which a press that removes its line gives it."""
    return layout.head(f'<span tabindex="-1" data-focus="title">{escape(title)}</span>',
                       f'<p class="ia-state ia-ov-count is-list"><span>{escape(listed)}</span></p>'
                       f'<p class="ia-state ia-ov-count is-left"><span>{escape(left)}</span></p>')


def _shows(t: dict[str, str], listed: tuple[str, int], left: tuple[str, int], more: str = "") -> str:
    """The switch between the orders in the list and those that the buyer took off it, each with its number, and at its right `more`. The
    script of the page writes which of the two is on screen."""
    buttons = "".join(f'<button type="button" data-show="{show}" aria-pressed="{pressed}">{escape(words)} <b>{number}</b></button>'
                      for show, pressed, (words, number) in (("list", "true", listed), ("left", "false", left)))
    return f'<div class="ia-ov-top"><div class="lists-shows" role="group" aria-label="{_attr(t["overview_shows"])}">{buttons}</div>{more}</div>'


def _copy(text: str, name: str, label: str = "") -> str:
    """The icon that copies `text`, named for a screen reader and as its tooltip by `name`; `label` is what the line of the part then says was
    copied, when that is not the text itself."""
    said = f' data-label="{_attr(label)}"' if label else ""
    return (f'<button type="button" class="ia-enter-copy" data-copy="{_attr(text)}"{said}>{ICONS["copy"]}{ICONS["check"]}'
            f'<span class="ia-sr">{escape(name)}</span></button>')


def _number(po_number: str, t: dict[str, str], opens: str = "") -> str:
    """The cell of an order number, with the icon that copies it; `opens` is the button that opens the line and shows the number, which else
    stands as text."""
    shown = opens or f"<span>{escape(po_number)}</span>"
    return f'<td class="ia-ov-po">{shown}{_copy(po_number, t["overview_copy"].format(text=po_number))}</td>'


def _opens(po_number: str, index: int, part: str, is_open: bool, t: dict[str, str]) -> str:
    """The number of an order as the button that opens its line, or closes it while it is open."""
    name = t["overview_row_close" if is_open else "overview_row_open"].format(po=po_number)
    controls = f' aria-controls="ov-{part}-card"' if is_open else ""
    return (f'<button type="button" class="ia-ov-open" data-act="open" data-po="{_attr(po_number)}" data-focus="open:{index}" '
            f'aria-expanded="{"true" if is_open else "false"}"{controls} aria-label="{_attr(name)}">{escape(po_number)}</button>')


def _supplier(supplier: str | None, t: dict[str, str], note: str = "") -> str:
    """The cell of a supplier: its name as the store has it, "onbekend" for none, and under it the note when there is one."""
    name = escape(supplier) if supplier is not None else f'<span class="ia-ov-quiet">{escape(t["overview_unknown"])}</span>'
    under = f'<small>{_days(note)}</small>' if note else ""
    return f'<td>{name}{under}</td>'


def _heads(t: dict[str, str], columns: tuple[str, ...], right: str = "", gone: str = "", last: str = "") -> str:
    """The head of a table: a title for each column. The column `right` is set against the right, the column `gone` leaves the table while a
    line is open (the panel says it), and `last` names a last column for a screen reader only."""
    kinds = {right: "ia-end-num", gone: "ia-ov-gone"}
    cells = "".join('<th{}>{}</th>'.format(f' class="{kinds[column]}"' if kinds.get(column) else "", escape(t["overview_column:" + column]))
                    for column in columns)
    unseen = f'<th><span class="ia-sr">{escape(last)}</span></th>' if last else ""
    return f"<thead><tr>{cells}{unseen}</tr></thead>"


def _attention(first: date, today: date, off: Collection[date] = ()) -> str | None:
    """"past" for a first delivery before today, "soon" for one that is at most SOON working days away (today included; the days `off` are
    no working days), else None."""
    if first < today:
        return "past"
    return "soon" if working_days_since(today, first, off) <= SOON else None


def _delivery(first: date | None, today: date, t: dict[str, str], off: Collection[date] = ()) -> str:
    """The cell of the first delivery: the day, and in the attention tone, with its icon and its words on a second line, when it has passed or
    is near."""
    if first is None:
        return f'<td class="ia-ov-due"><span class="ia-ov-quiet">{escape(t["overview_unknown"])}</span></td>'
    tone = _attention(first, today, off)
    if tone is None:
        return f'<td class="ia-ov-due">{day_text(first)}</td>'
    word = t["overview_delivery_past"] if tone == "past" else t["overview_delivery_soon"].format(days=_workdays(t, SOON))
    return f'<td class="ia-ov-due tone-attention">{day_text(first)} {ICONS["attention"]}<small>{escape(word)}</small></td>'


def _foot(t: dict[str, str], shown: int, total: int, not_yet: int, skipped: int) -> str:
    """The lines under a table: that not every order is drawn, how many do not wait long enough yet, and, as a warning with its icon, how many
    folders and files could not be read, so that the list may be short; "" for none of them."""
    lines = [f'<p class="ia-ov-cut">{escape(t["overview_cut"].format(shown=shown, n=total))}</p>' if total > shown else "",
             f'<p class="ia-ov-left">{escape(_words(t, "overview_out_not_yet", not_yet))}</p>' if not_yet else "",
             f'<p class="ia-ov-left tone-attention">{ICONS["attention"]}<span>{escape(_words(t, "overview_out_skipped", skipped))}</span></p>'
             if skipped else ""]
    return f'<div class="ia-ov-foot is-list">{"".join(lines)}</div>' if any(lines) else ""


def _table(heads: str, rows: list[str], side: str) -> str:
    """A table in the frame that scrolls, on one side of the switch ("is-list" or "is-left"); "" without a row."""
    if not rows:
        return ""
    return f'<div class="ia-ov-frame {side}"><table class="ia-table ia-ov-table">{heads}<tbody>{"".join(rows)}</tbody></table></div>'


def _no_mail(address: str | None, supplier: str | None, t: dict[str, str]) -> str:
    """The sentence of an e-mail that has no link: the supplier is not known, its address is not known, or the address is not usable, and for
    a supplier that is known the press that opens the section of the settings where the address is set (Leveranciers)."""
    if address is not None:
        text = t["overview_bad_address"].format(address=address)
    else:
        text = t["overview_no_supplier" if supplier is None else "overview_no_address"]
    way = layout.link(escape(t["overview_go_suppliers"]), go="leveranciers") if supplier is not None else ""
    return f'<div class="ia-ov-noaddress tone-attention">{ICONS["attention"]}<p>{escape(text)}{way}</p></div>'


def _press(act: str, po_number: str, words: str, after: str, key: str | None = None) -> str:
    """A quiet button of the panel that notes something of the order."""
    version = f' data-key="{_attr(key)}"' if key is not None else ""
    return (f'<button type="button" class="ia-btn is-quiet ia-ov-button" data-act="{act}" data-po="{_attr(po_number)}"{version} '
            f'data-focus-after="{after}">{escape(words)}</button>')


def _mail(mail: Reminder, mail_language: str, address: str | None, supplier: str | None, t: dict[str, str], fold: str = "") -> str:
    """The message in the panel of an open line: the buttons that choose its language, its subject with the icon that copies it, its text, the
    sentence that says why there is no link when there is none, or that the text is too long for the link (the e-mail is not `whole`: the
    link then opens the mail with the address and the subject only), "Openen in Outlook" when the e-mail has a link, "Tekst kopiëren", which
    is the filled button without one, and that the buyer sends it himself. With `fold` (its name) the subject and the text stand in a fold,
    which is open when the text is to be copied by hand. A reminder without the field `whole` counts as whole."""
    languages = "".join(
        f'<button type="button" class="ia-ov-choice" data-act="lang" data-lang="{code}" data-focus="lang:{code}" '
        f'aria-pressed="{"true" if code == mail_language else "false"}">{escape(t["overview_lang:" + code])}</button>' for code in LANGUAGES)
    subject = (f'<p class="ia-ov-subject"><span class="ia-sr">{escape(t["overview_subject"])}: </span>'
               f'<span class="ia-ov-subject-text">{escape(mail.subject)}</span>'
               f'{_copy(mail.subject, t["overview_copy_subject"], t["overview_label_subject"])}</p>')
    text = f'{subject}<pre class="ia-ov-text" tabindex="0">{escape(mail.text)}</pre>'
    by_hand = mail.mailto is None or not getattr(mail, "whole", True)
    if fold:
        text = (f'<details class="ia-ov-fold" data-fold="{_attr(fold)}"{" open" if by_hand else ""}><summary>{escape(t["overview_text"])}</summary>'
                f'{text}</details>')
    if mail.mailto is None:
        why = _no_mail(address, supplier, t)
    elif by_hand:
        why = f'<div class="ia-ov-toolong tone-attention">{ICONS["attention"]}<p>{escape(t["overview_too_long"])}</p></div>'
    else:
        why = ""
    link = _attr(mail.mailto) if mail.mailto is not None else ""
    outlook = f'<a class="ia-btn is-primary ia-ov-mail" href="{link}">{escape(t["overview_outlook"])}</a>' if link else ""
    first = " is-primary" if mail.mailto is None else ""
    return (f'<div class="ia-ov-lang lists-shows" role="group" aria-label="{_attr(t["overview_lang_title"])}">{languages}</div>{text}{why}'
            f'<div class="ia-end ia-ov-actions">{outlook}<button type="button" class="ia-btn{first} ia-ov-button" data-copy="{_attr(mail.text)}" '
            f'data-label="{_attr(t["overview_label_text"])}">{ICONS["check"]}{escape(t["overview_copy_text"])}</button></div>'
            f'<p class="ia-ov-self">{escape(t["overview_you_send"])}</p>')


def _card(part: str, index: int, po_number: str, title: str, about: str, inside: str, presses: str, t: dict[str, str]) -> str:
    """The panel of the open line: its title with the button that closes it, one line on the order, what it holds, and under a line the
    presses that note something."""
    closes = t["overview_row_close"].format(po=po_number)
    return (f'<aside class="ia-ov-card is-list" id="ov-{part}-card" aria-labelledby="ov-{part}-title"><div class="ia-ov-card-head">'
            f'<h3 id="ov-{part}-title">{escape(title)}</h3><button type="button" class="ia-btn is-quiet ia-ov-close" data-act="open" '
            f'data-po="{_attr(po_number)}" data-focus-after="open:{index}" aria-label="{_attr(closes)}">{escape(t["compact_close"])}</button></div>'
            f'<p class="ia-ov-about">{_days(about)}</p>{inside}<div class="ia-ov-done">{presses}</div></aside>')


def _back(po_number: str, index: int, t: dict[str, str]) -> str:
    """The cell with "Weer tonen" of an order that the buyer took off the list: the press takes his note back."""
    return (f'<td class="ia-ov-back"><button type="button" class="ia-go ia-ov-button" data-act="back" data-po="{_attr(po_number)}" '
            f'data-focus="back:{index}" data-focus-after="title">{escape(t["overview_back"])}<span class="ia-sr">: {escape(po_number)}</span>'
            f'</button></td>')


def _noted(noted: tuple[OpenOrder, ...], t: dict[str, str]) -> str:
    """The table of the orders that the buyer left out one by one: a line for each, with "Weer tonen"; nothing for none."""
    rows = [f'<tr class="ia-ov-noted">{_number(order.po_number, t)}{_supplier(order.supplier, t)}<td>{escape(_sent_day(order, t))}</td>'
            f'{_back(order.po_number, index, t)}</tr>' for index, order in enumerate(noted[:MOST])]
    return _table(_heads(t, ("order", "supplier", "sent"), last=t["overview_back"]), rows, "is-left")


def _print_of(order: ChangedOrder, t: dict[str, str]) -> str:
    """What the newest print of a changed order is: "versie 2", or "export" for a look from an export, which is no version of the PDF."""
    return t["overview_export"] if order.export else t["overview_version"].format(n=order.version)


def _seen(noted: tuple[ChangedOrder, ...], t: dict[str, str]) -> str:
    """The table of the orders whose change the buyer has seen: a line for each, with "Weer tonen"; nothing for none."""
    rows = [f'<tr class="ia-ov-noted">{_number(order.po_number, t)}{_supplier(order.supplier, t)}'
            f'<td>{day_text(order.day)}<small>{escape(_print_of(order, t))}</small></td>'
            f'{_back(order.po_number, index, t)}</tr>' for index, order in enumerate(noted[:MOST])]
    return _table(_heads(t, ("order", "supplier", "changed"), last=t["overview_back"]), rows, "is-left")


def _sentences(order: ChangedOrder, language: str) -> list[str]:
    """What changed in the order, one plain sentence for each change, in the language of the page, as aid/unconfirmed.py says it (sentence)
    and as the e-mail to the supplier says it (aid/changed_orders.py, update_request): "Regel 2 (KM-0302): de hoeveelheid is gewijzigd
    van 4 naar 6."."""
    return [sentence(language, change.field, change.line if not change.item_code else f"{change.line} ({change.item_code})", change.old, change.new,
                     change.basis, change.facts) for change in order.changes]


def _row(po_number: str, index: int, part: str, is_open: bool, cells: str, t: dict[str, str]) -> str:
    """A line of a list, which opens on a press; the open one is marked, for a screen reader too."""
    return (f'<tr class="ia-ov-row is-press"{" aria-current=" + chr(34) + "true" + chr(34) if is_open else ""} data-act="open" '
            f'data-po="{_attr(po_number)}" data-focus-after="open:{index}">'
            f'{_number(po_number, t, _opens(po_number, index, part, is_open, t))}{cells}</tr>')


def about_wait(language: str, wait: int) -> str:
    """The second line of the row of the orders without a confirmation in the list at the left, for the setting ask_wait_working_days."""
    t = STRINGS[language]
    return t["overview_about:open"].format(days=_workdays(t, wait))


def open_part(result: OpenOrders, today: date, wait: int, language: str, opened: str | None = None, mail: str = "nl",
              mail_of: Callable[[OpenOrder, str], Reminder] | None = None, off: Collection[date] = ()) -> str:
    """The part "Zonder bevestiging": its title, the sentence that counts the orders (`wait` is the setting ask_wait_working_days,
    and `off` the days on which nobody works, for how near a first delivery is), the switch with how many are in the list and how many the buyer
    left out, their lines in the order of `result`, at most MOST, under them the sentence for what the module does not judge
    yet (not_yet) or could not read (skipped), and the table of the orders that the buyer left out one by one (result.noted). Without an
    order the count sentence says so and there is no table. The line of the order numbered `opened` is open, with the e-mail that
    mail_of(order, mail) gives, in the language `mail` ("nl", "en" or "de"); an order that is not in the list opens nothing, and mail_of
    is asked for the open order only. An order that another document names (order.named) says where under its supplier, and its panel
    says why there is no reminder, with "Geen bevestiging nodig" alone."""
    t = STRINGS[language]
    orders = result.orders
    days = _workdays(t, wait)
    unknown = sum(order.sent_by != "printed" for order in orders)           # no day of sending: no number of days of waiting for them
    known = len(orders) - unknown
    said = [_words(t, "overview_open_count", known, days=days) if known else "" if unknown else t["overview_open_none"].format(days=days),
            _words(t, "overview_open_unknown", unknown) if unknown else ""]
    by_day = result.left_out - len(result.noted)                             # left out with the date, which are not listed one by one
    left = [t["overview_left_state" if result.left_out else "overview_left_none"], _words(t, "overview_left_by_day", by_day) if by_day > 0 else ""]
    rows, card = [], ""
    for index, order in enumerate(orders[:MOST]):
        is_open = opened is not None and order.po_number == opened and mail_of is not None
        asked = t["overview_asked"].format(day=day_text(order.asked)) if order.asked is not None else ""
        note = ", ".join(part for part in (_named(order.named, t, "overview_named"), asked) if part)
        rows.append(_row(order.po_number, index, "open", is_open,
                         f'{_supplier(order.supplier, t, note)}<td class="ia-ov-gone">{_days(_sent_day(order, t))}</td>'
                         f'<td class="ia-end-num">{escape(_workdays(t, order.waited) if order.sent_by == "printed" else t["overview_unknown"])}</td>'
                         f'{_delivery(order.first_delivery, today, t, off)}', t))
        if is_open:
            not_needed = _press("not_needed", order.po_number, t["overview_not_needed"], "title")
            supplier = order.supplier if order.supplier is not None else t["figures_supplier_none"]
            about = t["overview_card_sent" if order.sent_by == "printed" else "overview_card_read"]
            about = about.format(supplier=supplier, day=day_text(order.sent))
            if order.named is not None:
                inside, presses = f'<p class="ia-ov-nothing">{_days(_named(order.named, t, "overview_named_why"))}</p>', not_needed
            else:
                inside = _mail(mail_of(order, mail), mail, order.address, order.supplier, t)
                presses = _press("asked", order.po_number, t["overview_sent"], f"open:{index}") + not_needed
            title = t["overview_card_no_mail" if order.named is not None else "overview_card_mail"].format(po=order.po_number)
            card = _card("open", index, order.po_number, title, about, inside, presses, t)
    inside = (_head(t["overview_open_title"], " ".join(part for part in said if part), " ".join(part for part in left if part))
              + _shows(t, (t["overview_show:list"], len(orders)), (t["overview_show:left"], result.left_out),
                       f'<button type="button" class="ia-go is-list" data-show="left" data-day>{escape(t["overview_left_link"])}</button>')
              + _table(_heads(t, ("order", "supplier", "sent", "waits", "delivery"), right="waits", gone="sent"), rows, "is-list")
              + _noted(result.noted, t) + _foot(t, min(len(orders), MOST), len(orders), result.not_yet, result.skipped) + card)
    return _root("open", t, inside, len(orders), about_wait(language, wait))


def _sent_day(order: OpenOrder, t: dict[str, str]) -> str:
    """The day the order was sent; for an order that prints none, that it is unknown, with the day it was read."""
    day = day_text(order.sent)
    return day if order.sent_by == "printed" else t["overview_day_unknown"].format(day=day)


def _named(named: Named | None, t: dict[str, str], key: str) -> str:
    """What the line of an order that another document names says of it, in the words of `key` ("overview_named" under the supplier,
    "overview_named_why" in the panel); "" for an order that none names."""
    if named is None:
        return ""
    case = f"{named.po_number} ({day_text(named.day)})" if named.where == "case" else ""
    return t[f"{key}:{named.where}"].format(case=case)


def changed_part(result: ChangedOrders, language: str, opened: str | None = None, mail: str = "nl",
                 mail_of: Callable[[ChangedOrder, str], Reminder] | None = None) -> str:
    """The part "Veranderd na bevestiging": its title, the sentence that counts the orders, the switch with how many are new and how many the
    buyer has seen, a line for each in the order of `result` (the newest change first), at most MOST, the warning under them for the folders
    and files that could not be read (skipped), and the table of the orders he has seen (result.noted), each with "Weer tonen".
    The line of the order numbered `opened` is open (see open_part), with what changed since the confirmation in one sentence for each
    change, in the language of the page, and the e-mail that mail_of(order, mail) gives, which asks for a new confirmation, in the language
    `mail`, its text in a fold, since it says the changes once more; "Gezien" notes that the buyer has seen the change, at the version and
    print that the line shows."""
    t = STRINGS[language]
    orders = result.orders
    count = _words(t, "overview_changed_count", len(orders)) if orders else t["overview_changed_none"]
    rows, card = [], ""
    for index, order in enumerate(orders[:MOST]):
        is_open = opened is not None and order.po_number == opened and mail_of is not None
        compared = f'<small>{escape(t["overview_version"].format(n=order.compared_version))}</small>' if order.older else ""
        rows.append(_row(order.po_number, index, "changed", is_open,
                         f'{_supplier(order.supplier, t)}<td class="ia-ov-gone">{day_text(order.compared_day)}{compared}</td>'
                         f'<td class="ia-ov-day">{day_text(order.day)}<small>{escape(_print_of(order, t))}</small></td>'
                         f'<td class="ia-ov-day">{escape(_words(t, "overview_changes", len(order.changes)))}</td>', t))
        if is_open:
            about = t["overview_card_older" if order.older else "overview_card_changed"].format(
                supplier=order.supplier if order.supplier is not None else t["figures_supplier_none"], compared=day_text(order.compared_day),
                version=order.compared_version, day=day_text(order.day), print=_print_of(order, t))
            items = "".join(f"<li>{_days(text)}</li>" for text in _sentences(order, language))
            made = mail_of(order, mail)
            message = (f'<h4 class="ia-ov-sub">{escape(t["overview_message"])}</h4>'
                       + _mail(made, mail, order.address, order.supplier, t, f"text-{order.po_number}")
                       if made is not None else f'<p class="ia-ov-nothing">{escape(t["overview_changed_no_mail"])}</p>')
            presses = _press("seen", order.po_number, t["overview_seen"], "title", f"{order.version}:{order.print_id or ''}")
            card = _card("changed", index, order.po_number, t["overview_card_changes"].format(po=order.po_number), about,
                         f'<ul class="ia-ov-changes">{items}</ul>{message}', presses, t)
    inside = (_head(t["overview_changed_title"], count, t["overview_seen_state" if result.seen else "overview_seen_none"])
              + _shows(t, (t["overview_show:new"], len(orders)), (t["overview_seen"], result.seen))
              + _table(_heads(t, ("order", "supplier", "confirmed", "changed", "changes"), gone="confirmed"), rows, "is-list")
              + _seen(result.noted, t) + _foot(t, min(len(orders), MOST), len(orders), 0, result.skipped) + card)
    return _root("changed", t, inside, len(orders))


def loading_part(part: str, language: str) -> str:
    """A part as it is drawn before the tab is opened ("open" or "changed"): its title and one line that says that it is being read."""
    t = STRINGS[language]
    line = f'<p class="ia-state ia-ov-count"><span>{escape(t["overview_loading"])}</span></p>'
    return f'<div class="ia-ov" data-part="{part}">{layout.head(escape(t["overview_" + part + "_title"]), line)}</div>'


def failed_line(language: str, code: str) -> str:
    """The one line in a place of the tab that could not be read, with the class of the error (`code`), never its text."""
    return f'<p class="ia-ov-failed tone-problem">{ICONS["problem"]}<span>{escape(STRINGS[language]["overview_failed"].format(code=code))}</span></p>'


def failed_part(part: str, language: str, error: Exception) -> str:
    """A part whose list could not be read: its title and the line that says so (failed_line); the other parts of the tab stand as they are.
    Its row in the list at the left has a question mark in the place of a count."""
    t = STRINGS[language]
    return (f'<div class="ia-ov" data-part="{part}" data-count="?">{layout.head(escape(t["overview_" + part + "_title"]))}'
            f'{failed_line(language, type(error).__name__)}</div>')
