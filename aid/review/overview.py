"""The tab "Overzicht" as HTML text, without the page library: the two lists of orders that wait for the buyer, each a title, one sentence
that counts them, one line for each order and, under the lines, one sentence for what the list leaves out. aid/review/overview_tab.py
builds the tab from it, its words are in aid/review/i18n.py (the keys that begin with "overview_"), and everything here is tested as text
(aid/tests/test_overview.py). It reads nothing from disk and writes nothing.

The orders without a confirmation (open_part) are shown as aid/unconfirmed.py gives them, in its order, each with its number, which is a
button that copies it, the supplier, the day it was sent, the working days it has waited and its first delivery; a first delivery that
has passed, or is at most SOON working days away, is in the attention tone and says so in words (a colour never says something alone).
The orders that changed after their confirmation (changed_part) are shown as aid/changed_orders.py gives them: the number, the supplier,
the day the confirmation was compared, the day of the new print with its version (or "export") and how many changes it holds. An open
order whose only changes are lines gone from an export has no e-mail: a sentence says so beside "Gezien". An empty list is one
quiet sentence and no table. At most MOST lines of a list are drawn, with a sentence that says how many there are. Under a list one
sentence says what it leaves out or does not judge yet (the orders the buyer left out, those that do not wait long enough, those whose
change he has seen, and the folders and files that could not be read, which make it a warning), and nothing is said when there is
nothing to say.

A line opens on a press, on its button at the left or anywhere on the line but on its own buttons, and one line of a list is open at a
time. The open line of an order without a confirmation shows the e-mail that asks the supplier for it (the subject and the text as
aid/unconfirmed.py writes them, in the language chosen among Dutch, English and German, which the buttons above change), two buttons
that copy the subject and the text, "Openen in Outlook" (the mailto link) and, beside them, "Ik heb deze verstuurd" (the note "asked":
the line then says "herinnerd op 22-12-2026" and stays on the list) and "Geen bevestiging nodig" (the note "not_needed"), and under the
buttons the text itself. An order without an address that the settings accept has no link; the line says that the address is not
known, or is not usable, and where it is set. A text that is too long for a link of the mail program (the e-mail is not `whole`) has
its link all the same, and a sentence says that the text is to be copied into the e-mail; the text always stands on the page to copy.
The orders that the buyer left out one by one stand in a fold under the list, each with "Weer tonen" (the note "back"). The aid sends
nothing: the buttons only note, copy or open the buyer's own mail program.

The part is drawn again after every press, so SCRIPT (the script of each part's gr.HTML) keeps what the buyer was doing across it: the
folds that were open, the place in the frame that scrolls, and the control that had the focus; a press sends its act and the order's
number to the page (trigger), which checks both against the lists as they are then.

Every text that comes from a document or a file (a PO number, a supplier, an address, the text of an e-mail) is escaped before it is HTML,
in text and in attributes alike. The words come from aid/review/i18n.py in the language given; a day is written 22-12-2026 in both.
"""
import re
from collections.abc import Callable, Collection
from datetime import date
from html import escape

from aid.changed_orders import ChangedOrder, ChangedOrders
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
# or that copying did not work, in the words of the part (data-copied, data-failed), and the button shows the colour of a copy for a
# moment. A press on anything that has a data-act (a button, or a line outside its own buttons) sends that act, the order's number, the
# language and the button's key (the version and print that "Gezien" was drawn for) to the page; the page draws the part again, so
# before it the script notes the place in the frame that scrolls and the control that is to have the focus (data-focus-after, else
# data-focus), and after it, whenever the part's value changed, sets the folds as they were, the frame at its place (a line that was
# just opened at the top of the frame, under its head, with its card in view) and the focus back. A text of a document is set as text,
# never read as markup.
SCRIPT = """
const last = { focus: '', top: 0, scroll: false };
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
  const frame = element.querySelector('.ia-ov-scroll');
  last.top = frame ? frame.scrollTop : 0;
  last.focus = press.dataset.focusAfter || press.dataset.focus || '';
  last.scroll = press.dataset.act === 'open';
  trigger('click', { act: press.dataset.act, po: press.dataset.po || '', lang: press.dataset.lang || '', key: press.dataset.key || '' });
});
watch('value', () => {
  element.querySelectorAll('details[data-fold]').forEach((fold) => {
    if (keep[fold.dataset.fold] !== undefined && fold.open !== keep[fold.dataset.fold]) fold.open = keep[fold.dataset.fold];
  });
  const frame = element.querySelector('.ia-ov-scroll');
  if (frame && last.top) frame.scrollTop = last.top;
  if (last.scroll) {
    const row = element.querySelector('tr.ia-ov-row.ia-open');
    const head = frame ? frame.querySelector('thead') : null;
    if (frame && row) frame.scrollTop += row.getBoundingClientRect().top - frame.getBoundingClientRect().top - (head ? head.offsetHeight : 0);
    const card = element.querySelector('.ia-ov-card');
    if (card) card.scrollIntoView({ block: 'nearest' });
  }
  if (last.focus) {
    const found = Array.from(element.querySelectorAll('[data-focus]')).find((one) => one.dataset.focus === last.focus);
    if (found) found.focus({ preventScroll: true });
  }
  last.focus = '';
  last.top = 0;
  last.scroll = false;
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


def _root(part: str, t: dict[str, str], inside: str) -> str:
    """The element of a part of the tab, which carries the words of the copy buttons for the page's script (data-copied, data-failed), and
    the line that says what a press copied (data-said)."""
    words = {"copied": t["overview_copied"], "failed": t["overview_copy_failed"]}
    attributes = " ".join(f'data-{name}="{_attr(text)}"' for name, text in words.items())
    return f'<div class="ia-ov" data-part="{part}" {attributes}>{inside}<p class="ia-ov-said" role="status" aria-live="polite" data-said></p></div>'


def _number(po_number: str, t: dict[str, str]) -> str:
    """The cell of an order number: a button that copies the number with one press, named by the number it copies."""
    name = t["overview_copy"].format(text=po_number)
    return (f'<td><button type="button" class="ia-copy" data-copy="{_attr(po_number)}" aria-label="{_attr(name)}">'
            f'<span>{escape(po_number)}</span>{ICONS["copy"]}</button></td>')


def _supplier(supplier: str | None, t: dict[str, str], note: str = "") -> str:
    """The cell of a supplier: its name as the store has it, "onbekend" for none, and under it the note when there is one."""
    name = escape(supplier) if supplier is not None else f'<span class="ia-muted">{escape(t["overview_unknown"])}</span>'
    under = f' <span class="ia-ov-asked">{escape(note)}</span>' if note else ""
    return f'<td class="ia-ov-supplier">{name}{under}</td>'


def _toggle(po_number: str, index: int, part: str, is_open: bool, t: dict[str, str]) -> str:
    """The cell with the button that opens the line (or closes it, while it is open), named by the order it opens."""
    name = t["overview_row_close" if is_open else "overview_row_open"].format(po=po_number)
    controls = f' aria-controls="ov-{part}-detail-{index}"' if is_open else ""
    return (f'<td class="ia-ov-toggle"><button type="button" class="ia-ov-open" data-act="open" data-po="{_attr(po_number)}" '
            f'data-focus="open:{index}" aria-expanded="{"true" if is_open else "false"}"{controls} aria-label="{_attr(name)}">'
            f'{ICONS["chevron"]}</button></td>')


def _heads(t: dict[str, str], columns: tuple[str, ...], right: tuple[str, ...] = (), toggle: bool = False) -> str:
    """The head of a table: a title for each column, the columns named in `right` set against the right, and with `toggle` the column of
    the buttons that open a line first, its title for a screen reader only."""
    cells = "".join('<th{}>{}</th>'.format(' class="ia-r"' if column in right else "", escape(t["overview_column:" + column])) for column in columns)
    first = f'<th class="ia-ov-toggle"><span class="ia-sr">{escape(t["overview_column:open"])}</span></th>' if toggle else ""
    return f"<thead><tr>{first}{cells}</tr></thead>"


def _attention(first: date, today: date, off: Collection[date] = ()) -> str | None:
    """"past" for a first delivery before today, "soon" for one that is at most SOON working days away (today included; the days `off` are
    no working days), else None."""
    if first < today:
        return "past"
    return "soon" if working_days_since(today, first, off) <= SOON else None


def _delivery(first: date | None, today: date, t: dict[str, str], off: Collection[date] = ()) -> str:
    """The cell of the first delivery: the day, and in the attention tone with its words when it has passed or is near."""
    if first is None:
        return f'<td class="ia-ov-due"><span class="ia-muted">{escape(t["overview_unknown"])}</span></td>'
    tone = _attention(first, today, off)
    if tone is None:
        return f'<td class="ia-ov-due">{day_text(first)}</td>'
    word = t["overview_delivery_past"] if tone == "past" else t["overview_delivery_soon"].format(days=_workdays(t, SOON))
    return f'<td class="ia-ov-due tone-attention">{day_text(first)} <span class="ia-ov-tag">{ICONS["attention"]}{escape(word)}</span></td>'


def _under(t: dict[str, str], parts: list[str], warning: bool) -> str:
    """The one sentence under a list, "Niet in de lijst: ..." with its parts joined by commas and a last "en"; nothing for no part. With
    `warning` (a folder or file could not be read, so that the list may be short) it is in the attention tone with its icon."""
    if not parts:
        return ""
    what = parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} {t['overview_and']} {parts[-1]}"
    return (f'<p class="ia-ov-left{" tone-attention" if warning else ""}">{ICONS["attention"] if warning else ""}'
            f'{escape(t["overview_out"].format(what=what))}</p>')


def _cut(t: dict[str, str], shown: int, total: int) -> str:
    return f'<p class="ia-ov-cut">{escape(t["overview_cut"].format(shown=shown, n=total))}</p>' if total > shown else ""


def _table(heads: str, rows: list[str]) -> str:
    return f'<div class="ia-ov-scroll ia-scroll"><table class="ia-ov-table">{heads}<tbody>{"".join(rows)}</tbody></table></div>'


def _count(text: str) -> str:
    """The sentence that counts the orders of a part; it can take the focus (tabindex -1), which a press that removes its line gives it."""
    return f'<p class="ia-ov-count" tabindex="-1" data-focus="count">{escape(text)}</p>'


def _no_mail(address: str | None, supplier: str | None, t: dict[str, str]) -> str:
    """The sentence of an e-mail that has no link: the supplier is not known, its address is not known, or the address is not usable, and
    where the address is set (Instellingen, Leveranciers)."""
    if address is None:
        text = t["overview_no_supplier" if supplier is None else "overview_no_address"]
    else:
        text = t["overview_bad_address"].format(address=address)
    return f'<p class="ia-ov-noaddress tone-attention">{ICONS["attention"]}{escape(text)}</p>'


def _mail_card(mail: Reminder, mail_language: str, address: str | None, supplier: str | None, t: dict[str, str], buttons: str, before: str = "") -> str:
    """What an open line shows of the e-mail: `before` (what the line adds above it), the buttons that choose the language of the message,
    its subject with a button that copies it, the buttons of the message ("Tekst kopiëren", "Openen in Outlook" when the e-mail has a
    link, then `buttons`, the presses of the line), under them the sentence that says why there is no link when there is none, or that
    the text is too long for the link (the e-mail is not `whole`: the link then opens the mail with the address and the subject only),
    and last the text itself, which stands on the page, to copy, in every case. A reminder without the field `whole` counts as whole."""
    languages = "".join(
        f'<button type="button" class="ia-ov-choice" data-act="lang" data-lang="{code}" data-focus="lang:{code}" '
        f'aria-pressed="{"true" if code == mail_language else "false"}">{escape(t["overview_lang:" + code])}</button>' for code in LANGUAGES)
    subject = (f'<p class="ia-ov-subject"><span class="ia-ov-label">{escape(t["overview_subject"])}</span> '
               f'<span class="ia-ov-subject-text">{escape(mail.subject)}</span> '
               f'<button type="button" class="ia-ov-button" data-copy="{_attr(mail.subject)}" data-label="{_attr(t["overview_label_subject"])}">'
               f'{escape(t["overview_copy_subject"])}</button></p>')
    outlook = (f'<a class="ia-ov-button ia-ov-primary ia-ov-mail" href="{_attr(mail.mailto)}">{escape(t["overview_outlook"])}</a>'
               if mail.mailto is not None else "")
    actions = (f'<div class="ia-ov-actions"><button type="button" class="ia-ov-button" data-copy="{_attr(mail.text)}" '
               f'data-label="{_attr(t["overview_label_text"])}">{escape(t["overview_copy_text"])}</button>{outlook}{buttons}</div>')
    if mail.mailto is None:
        why = _no_mail(address, supplier, t)
    elif not getattr(mail, "whole", True):
        why = f'<p class="ia-ov-toolong tone-attention">{ICONS["attention"]}{escape(t["overview_too_long"])}</p>'
    else:
        why = ""
    return (f'<div class="ia-ov-card">{before}<div class="ia-ov-lang" role="group" aria-label="{_attr(t["overview_lang_title"])}">'
            f'<span class="ia-ov-label">{escape(t["overview_lang_title"])}</span>{languages}</div>{subject}{actions}{why}'
            f'<pre class="ia-ov-text" tabindex="0">{escape(mail.text)}</pre></div>')


def _detail(part: str, index: int, columns: int, card: str) -> str:
    """The row under an open line, as wide as the table."""
    return f'<tr class="ia-ov-detail" id="ov-{part}-detail-{index}"><td colspan="{columns}">{card}</td></tr>'


def _fold(fold: str, title: str, head: str, rows: list[str]) -> str:
    """A fold under a list (closed until the buyer opens it; the script keeps it as he left it), with a table of the lines in it."""
    return f'<details class="ia-ov-fold" data-fold="{fold}"><summary>{escape(title)}</summary>{_table(head, rows)}</details>'


def _back(po_number: str, index: int, t: dict[str, str]) -> str:
    """The button "Weer tonen" of an order that the buyer left out: the press takes his note back."""
    return (f'<button type="button" class="ia-ov-button" data-act="back" data-po="{_attr(po_number)}" data-focus="back:{index}" '
            f'data-focus-after="count">{escape(t["overview_back"])}</button>')


def _noted(noted: tuple[OpenOrder, ...], t: dict[str, str]) -> str:
    """The fold of the orders that the buyer left out one by one: a line for each, with "Weer tonen"; nothing for none."""
    if not noted:
        return ""
    rows = [f'<tr class="ia-ov-noted">{_number(order.po_number, t)}{_supplier(order.supplier, t)}<td>{escape(_sent_day(order, t))}</td>'
            f'<td>{_back(order.po_number, index, t)}</td></tr>' for index, order in enumerate(noted[:MOST])]
    head = (f'<thead><tr><th>{escape(t["overview_column:order"])}</th><th>{escape(t["overview_column:supplier"])}</th>'
            f'<th>{escape(t["overview_column:sent"])}</th><th><span class="ia-sr">{escape(t["overview_back"])}</span></th></tr></thead>')
    return _fold("open-left", t["overview_left_title"].format(n=len(noted)), head, rows)


def _print_of(order: ChangedOrder, t: dict[str, str]) -> str:
    """What the newest print of a changed order is: "versie 2", or "export" for a look from an export, which is no version of the PDF."""
    return t["overview_export"] if order.export else t["overview_version"].format(n=order.version)


def _seen(noted: tuple[ChangedOrder, ...], t: dict[str, str]) -> str:
    """The fold of the orders whose change the buyer has seen: a line for each, with "Weer tonen"; nothing for none."""
    if not noted:
        return ""
    rows = [f'<tr class="ia-ov-noted">{_number(order.po_number, t)}{_supplier(order.supplier, t)}'
            f'<td>{day_text(order.day)} <span class="ia-muted">{escape(_print_of(order, t))}</span></td>'
            f'<td>{_back(order.po_number, index, t)}</td></tr>' for index, order in enumerate(noted[:MOST])]
    head = (f'<thead><tr><th>{escape(t["overview_column:order"])}</th><th>{escape(t["overview_column:supplier"])}</th>'
            f'<th>{escape(t["overview_column:changed"])}</th><th><span class="ia-sr">{escape(t["overview_back"])}</span></th></tr></thead>')
    return _fold("changed-seen", t["overview_seen_title"].format(n=len(noted)), head, rows)


def _sentences(order: ChangedOrder, language: str) -> list[str]:
    """What changed in the order, one plain sentence for each change, in the language of the page, as aid/unconfirmed.py says it (sentence)
    and as the e-mail to the supplier says it (aid/changed_orders.py, update_request): "Regel 2 (KM-0302): de hoeveelheid is gewijzigd
    van 4 naar 6."."""
    return [sentence(language, change.field, change.line if not change.item_code else f"{change.line} ({change.item_code})", change.old, change.new,
                     change.basis, change.facts) for change in order.changes]


def open_part(result: OpenOrders, today: date, wait: int, language: str, opened: str | None = None, mail: str = "nl",
              mail_of: Callable[[OpenOrder, str], Reminder] | None = None, off: Collection[date] = ()) -> str:
    """The part "Orders zonder bevestiging": its title, the sentence that counts the orders (`wait` is the setting ask_wait_working_days,
    and `off` the days on which nobody works, for how near a first delivery is),
    their lines in the order of `result`, at most MOST, the sentence under them for what the module left out (left_out), does not judge
    yet (not_yet) or could not read (skipped), and the fold of the orders that the buyer left out one by one (result.noted). Without an
    order the count sentence says so and there is no table. The line of the order numbered `opened` is open, with the e-mail that
    mail_of(order, mail) gives, in the language `mail` ("nl", "en" or "de"); an order that is not in the list opens nothing, and mail_of
    is asked for the open order only. An order that another document names (order.named) says where under its supplier, and its open
    line says why there is no reminder, with "Geen bevestiging nodig" alone."""
    t = STRINGS[language]
    orders = result.orders
    days = _workdays(t, wait)
    unknown = sum(order.sent_by != "printed" for order in orders)           # no day of sending: no number of days of waiting for them
    known = len(orders) - unknown
    said = [_words(t, "overview_open_count", known, days=days) if known else "" if unknown else t["overview_open_none"].format(days=days),
            _words(t, "overview_open_unknown", unknown) if unknown else ""]
    count = " ".join(part for part in said if part)
    rows = []
    for index, order in enumerate(orders[:MOST]):
        is_open = opened is not None and order.po_number == opened and mail_of is not None
        asked = t["overview_asked"].format(day=day_text(order.asked)) if order.asked is not None else ""
        note = ", ".join(part for part in (_named(order.named, t, "overview_named"), asked) if part)
        rows.append(f'<tr class="ia-ov-row{" ia-open" if is_open else ""}" data-act="open" data-po="{_attr(order.po_number)}" '
                    f'data-focus-after="open:{index}">{_toggle(order.po_number, index, "open", is_open, t)}{_number(order.po_number, t)}'
                    f'{_supplier(order.supplier, t, note)}<td>{escape(_sent_day(order, t))}</td>'
                    f'<td class="ia-r">{escape(_workdays(t, order.waited) if order.sent_by == "printed" else t["overview_unknown"])}</td>'
                    f'{_delivery(order.first_delivery, today, t, off)}</tr>')
        if is_open:
            po = _attr(order.po_number)
            not_needed = (f'<button type="button" class="ia-ov-button" data-act="not_needed" data-po="{po}" data-focus-after="count">'
                          f'{escape(t["overview_not_needed"])}</button>')
            if order.named is not None:
                card = (f'<div class="ia-ov-card"><p class="ia-ov-nothing">{escape(_named(order.named, t, "overview_named_why"))}</p>'
                        f'<div class="ia-ov-actions">{not_needed}</div></div>')
            else:
                buttons = (f'<button type="button" class="ia-ov-button" data-act="asked" data-po="{po}" data-focus-after="open:{index}">'
                           f'{escape(t["overview_sent"])}</button>{not_needed}')
                card = _mail_card(mail_of(order, mail), mail, order.address, order.supplier, t, buttons)
            rows.append(_detail("open", index, 6, card))
    parts = [_words(t, "overview_out_left", result.left_out) if result.left_out else "",
             _words(t, "overview_out_not_yet", result.not_yet) if result.not_yet else "",
             _words(t, "overview_out_skipped", result.skipped) if result.skipped else ""]
    inside = (f'<h2 class="ia-ov-title">{escape(t["overview_open_title"])}</h2>{_count(count)}'
              + (_table(_heads(t, ("order", "supplier", "sent", "waits", "delivery"), ("waits",), toggle=True), rows) if rows else "")
              + _cut(t, min(len(orders), MOST), len(orders)) + _under(t, [part for part in parts if part], result.skipped > 0)
              + _noted(result.noted, t))
    return _root("open", t, inside)


def _sent_day(order: OpenOrder, t: dict[str, str]) -> str:
    """The day the order was sent; for an order that prints none, that it is unknown, with the day it was read."""
    day = day_text(order.sent)
    return day if order.sent_by == "printed" else t["overview_day_unknown"].format(day=day)


def _named(named: Named | None, t: dict[str, str], key: str) -> str:
    """What the line of an order that another document names says of it, in the words of `key` ("overview_named" under the supplier,
    "overview_named_why" in the open line); "" for an order that none names."""
    if named is None:
        return ""
    case = f"{named.po_number} ({day_text(named.day)})" if named.where == "case" else ""
    return t[f"{key}:{named.where}"].format(case=case)


def changed_part(result: ChangedOrders, language: str, opened: str | None = None, mail: str = "nl",
                 mail_of: Callable[[ChangedOrder, str], Reminder] | None = None) -> str:
    """The part "Orders die na hun bevestiging veranderden": its title, the sentence that counts the orders, a line for each in the order
    of `result` (the newest change first), at most MOST, the sentence under them for the orders whose change the buyer has seen (seen) and
    the folders and files that could not be read (skipped), and the fold of the orders he has seen (result.noted), each with "Weer tonen".
    The line of the order numbered `opened` is open (see open_part), with what changed since the confirmation in one sentence for each
    change, in the language of the page, and the e-mail that mail_of(order, mail) gives, which asks for a new confirmation, in the language
    `mail`; "Gezien" notes that the buyer has seen the change, at the version and print that the line shows."""
    t = STRINGS[language]
    orders = result.orders
    count = _words(t, "overview_changed_count", len(orders)) if orders else t["overview_changed_none"]
    rows = []
    for index, order in enumerate(orders[:MOST]):
        is_open = opened is not None and order.po_number == opened and mail_of is not None
        version = _print_of(order, t)
        compared = f' <span class="ia-muted">{escape(t["overview_version"].format(n=order.compared_version))}</span>' if order.older else ""
        rows.append(f'<tr class="ia-ov-row{" ia-open" if is_open else ""}" data-act="open" data-po="{_attr(order.po_number)}" '
                    f'data-focus-after="open:{index}">{_toggle(order.po_number, index, "changed", is_open, t)}{_number(order.po_number, t)}'
                    f'{_supplier(order.supplier, t)}<td>{day_text(order.compared_day)}{compared}</td>'
                    f'<td>{day_text(order.day)} <span class="ia-muted">{escape(version)}</span></td>'
                    f'<td>{escape(_words(t, "overview_changes", len(order.changes)))}</td></tr>')
        if is_open:
            words = ("overview_older_lead" if order.older else "overview_changed_lead") + ("_export" if order.export else "")
            lead = t[words].format(compared=order.compared_version, version=order.version, day=day_text(order.day))
            items = "".join(f"<li>{escape(text)}</li>" for text in _sentences(order, language))
            before = f'<p class="ia-ov-lead">{escape(lead)}</p><ul class="ia-ov-changes">{items}</ul>'
            key = f"{order.version}:{order.print_id or ''}"
            buttons = (f'<button type="button" class="ia-ov-button" data-act="seen" data-po="{_attr(order.po_number)}" data-key="{_attr(key)}" '
                       f'data-focus-after="count">{escape(t["overview_seen"])}</button>')
            made = mail_of(order, mail)
            rows.append(_detail("changed", index, 6, _mail_card(made, mail, order.address, order.supplier, t, buttons, before) if made is not None
                                else f'<div class="ia-ov-card">{before}<p class="ia-ov-nothing">{escape(t["overview_changed_no_mail"])}</p>'
                                     f'<div class="ia-ov-actions">{buttons}</div></div>'))
    parts = [_words(t, "overview_out_seen", result.seen) if result.seen else "",
             _words(t, "overview_out_skipped", result.skipped) if result.skipped else ""]
    heads = _heads(t, ("order", "supplier", "confirmed", "changed", "changes"), toggle=True)
    inside = (f'<h2 class="ia-ov-title">{escape(t["overview_changed_title"])}</h2>{_count(count)}' + (_table(heads, rows) if rows else "")
              + _cut(t, min(len(orders), MOST), len(orders)) + _under(t, [part for part in parts if part], result.skipped > 0) + _seen(result.noted, t))
    return _root("changed", t, inside)


def loading_part(part: str, language: str) -> str:
    """A part as it is drawn before the tab is opened ("open" or "changed"): its title and one line that says that it is being read."""
    t = STRINGS[language]
    return (f'<div class="ia-ov" data-part="{part}"><h2 class="ia-ov-title">{escape(t["overview_" + part + "_title"])}</h2>'
            f'<p class="ia-ov-count">{escape(t["overview_loading"])}</p></div>')


def failed_line(language: str, code: str) -> str:
    """The one line in a place of the tab that could not be read, with the class of the error (`code`), never its text."""
    return f'<p class="ia-ov-failed tone-problem">{ICONS["problem"]}{escape(STRINGS[language]["overview_failed"].format(code=code))}</p>'


def failed_part(part: str, language: str, error: Exception) -> str:
    """A part whose list could not be read: its title and the line that says so (failed_line); the other part of the tab stands as it is."""
    t = STRINGS[language]
    return (f'<div class="ia-ov" data-part="{part}"><h2 class="ia-ov-title">{escape(t["overview_" + part + "_title"])}</h2>'
            f'{failed_line(language, type(error).__name__)}</div>')
