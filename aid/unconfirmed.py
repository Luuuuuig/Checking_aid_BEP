"""The orders that got no confirmation, and the e-mail that asks the supplier for one. It does not import the page library: the page
is built from these functions (aid/review/), and everything here is tested on its own (aid/tests/test_unconfirmed.py). Nothing here
sends a message, and nothing here writes into a case or into the PO store; the one file it writes is the buyer's notes.

The orders. open_orders gives the orders of the PO store as they stand (a PDF version, or a look from an export when that is newer;
as_it_stands of aid/po_store.py) that no case confirms. An order that a document names that is no case of it (the step
02_several_orders.json of a case, or a document that names more than one PO that waits for the buyer or that he marked handled:
named_elsewhere of aid/order_reads.py) is listed with where it stands (OpenOrder.named), so that nobody asks the supplier for a
confirmation that may be on his desk. A confirmation came when a case folder of the kind "confirmation" names the
order in its case.json, whatever its state (closed, in review, waiting, failed, not read yet), once or more. These do not count:
- a cart (a case of the kind "cart");
- a case of a try-out (aid/tryout_mark.py);
- a case opened without a PO number, which names no order (the buyer places it on an order by opening a case for the same
  files with the order, and the old case is finished as replaced);
- a case that was replaced by another, because the case that replaced it names the order it belongs to: a case of the capture server
  whose capture.json holds replaced_by, or one whose steps/09_close.json holds the record of a replacement (aid/review/close.py).
A case that the buyer placed on an order (po_found_by "buyer") or whose number the aid guessed names its order like any other.

An order is listed once it waits longer than the setting ask_wait_working_days working days, counted from the day it was sent, as
aid/messaging counts the wait on an answer (working_days_since: the wait ends on the working day that _deadline of aid/messaging
gives, and the order is listed the working day after; the days of the setting non_working_days are none). The day it was sent is the
earliest date that a PDF version of the order prints (version_date), whatever print stands now: an order that nobody confirmed since
2 November and was printed again on 21 December waits since 2 November. An order
none of whose PDF versions prints a date has the day the store first filed it (the earliest modification time of its po.json files, in
local time), which is no day the order names (an export of Exact may be read weeks after the order went out): the e-mail then names no
day, and the page says that the day of sending is unknown and gives no number of days of waiting; OpenOrder.sent_by says which of the two
it is ("printed" or "filed"). An order the buyer noted as "not_needed" is left out, and so is every order sent on or before the day of his
last "all_until" mark (for an order without a day of sending, the latest day it can have been sent: latest_sent of aid/order_reads.py).
The list has the orders whose delivery date has passed first (the earliest delivery date of the lines, a week or a range by its last day,
aid.comparison.date_span; a line whose date cannot be read counts for nothing), then those with a day of sending, the longest wait first,
then those without, by their first delivery, then the number (the shorter number first, then by its text, as the store orders
them). OpenOrders counts the orders that a mark left out (left_out, of those that would be listed), the orders that wait but not
long enough and are not marked (not_yet), and the folders and files that could not be read (skipped), and holds in `noted`, in the order
of the list, the orders of left_out that the buyer noted one by one as "not_needed", so that the page can offer each a way back (a day
of "all_until" leaves out the orders sent before it without listing them).

The notes. mark appends the buyer's notes to <cases_root>/unconfirmed_marks.jsonl (MARKS_FILE), one JSON line each, all of one call in one
write (the lines and their rules are those of aid/order_reads.py, which aid/changed_orders.py reads too): "asked" (OpenOrder.asked is the
day of the last one), "not_needed", "back" (takes the order's last "not_needed" back) and "all_until" (every order sent on or before the
day of `at`). A line that cannot be read, one with a kind this module does not know and one whose time cannot be read are passed over.

The cache and the try-out. The reads of the store and the cases, with their cache and the try-out test, are in aid/order_reads.py: a call
reads again only what changed, and a folder that cannot be read is counted in `skipped`.

The e-mail. reminder gives the subject and the text of an e-mail that asks the supplier for the confirmation, in Dutch, English or
German, and the mailto link that opens it in the buyer's own mail program (the aid sends nothing). Nothing in the supplier's
documents or in the settings tells a language of a supplier (the language of the settings is the buyer's own), so the caller chooses.
"""
from collections.abc import Collection
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote

from aid.messaging import _deadline
from aid.messaging.sentences import day_text, delivery_text, unit_text
from aid.messaging.working_days import days_off
from aid.order_reads import (MARKS_FILE, Named, append_note, confirmations, latest_sent, named_elsewhere,  # noqa: F401 (MARKS_FILE is importable
                             notes, stored_orders)                                                        # from here)
from aid.settings import Settings, is_own_address

KINDS = ("asked", "not_needed", "back", "all_until")
LANGUAGES = ("nl", "en", "de")


class OpenOrder(NamedTuple):
    """An order of the store that no case confirms (see the module docstring)."""
    po_number: str
    supplier: str | None                         # None when the store does not know it
    sent: date                                   # the day the order was sent: the date it prints, else the day the store first filed it
    sent_by: str                                 # "printed" or "filed"
    waited: int                                  # the working days since `sent`, as aid/messaging counts the wait on an answer
    first_delivery: date | None                  # the earliest delivery date of its lines (a week or a range by its last day); None if none reads
    overdue: bool                                # first_delivery is before today
    address: str | None                          # the supplier's address in supplier_emails; None without one
    asked: date | None                           # the day the buyer last noted that he asked for the confirmation
    delivery_text: str | None = None             # the first delivery as the order prints it in normal form (a day, a week "2026-W50" or a range)
    named: Named | None = None                   # a document that is no case of the order names it (module docstring): no reminder then


class OpenOrders(NamedTuple):
    """What open_orders gives: the orders in their order, and the counts the page says beside them."""
    orders: list[OpenOrder]
    left_out: int                                # orders that would be listed, left out by the buyer's notes
    not_yet: int                                 # orders without a confirmation that wait, but not longer than the wait of the settings
    skipped: int                                 # order folders and case folders that could not be read
    noted: tuple[OpenOrder, ...] = ()            # of left_out the orders that the buyer noted as "not_needed", in the order of the list


class Reminder(NamedTuple):
    """The e-mail that asks the supplier for a confirmation."""
    subject: str
    text: str                                    # with plain line ends (\n)
    mailto: str | None                           # the link that opens the e-mail in the buyer's mail program; None without a good address
    language: str
    whole: bool = True                           # False when the link is cut to the address and the subject (it was too long): the buyer copies the text


# --- the orders ---

def open_orders(store, cases_root: Path, settings: Settings, today: date) -> OpenOrders:
    """The orders of the store with no confirmation, in the order of the module docstring, with the counts of what is left out. A
    store or a cases root that is not there gives nothing. Nothing is written, and nothing raises for one folder that cannot be read."""
    confirmed, bad_cases = confirmations(Path(cases_root))
    orders, bad_orders = stored_orders(Path(store.root))
    named = named_elsewhere(Path(cases_root), confirmed, Path(settings.watched_folder), settings.po_number_pattern,
                            datetime.combine(today, datetime.min.time()))
    marks = notes(Path(cases_root))
    wait, off = settings.ask_wait_working_days, days_off(settings.non_working_days)
    found, noted, left_out, not_yet = [], [], 0, 0
    for order in orders:
        if order.po_number in confirmed:
            continue
        sent, by = (order.printed, "printed") if order.printed is not None else (order.filed, "filed")
        waited = working_days_since(sent, today, off)
        known = marks.known(latest_sent(order))
        if waited <= wait:
            not_yet += 0 if marks.unneeded(order.po_number) or known else 1
            continue
        address = (settings.supplier_emails.get(order.supplier) or "").strip() or None if order.supplier is not None else None
        waiting = OpenOrder(order.po_number, order.supplier, sent, by, waited, order.first_delivery,
                            order.first_delivery is not None and order.first_delivery < today, address, marks.asked.get(order.po_number),
                            order.delivery_text, named.get(order.po_number))
        if marks.unneeded(order.po_number) or known:
            left_out += 1
            if marks.unneeded(order.po_number):
                noted.append(waiting)
            continue
        found.append(waiting)
    found.sort(key=_list_order)
    noted.sort(key=_list_order)
    return OpenOrders(found, left_out, not_yet, bad_orders + bad_cases + marks.unread, tuple(noted))


def _list_order(order: OpenOrder) -> tuple:
    """The sort key of the list: the orders whose delivery has passed first; then those whose day of sending is known, the longest wait
    first; then those whose day is unknown, whose wait since they were read says nothing, by their first delivery; then the number."""
    known = order.sent_by == "printed"
    return (not order.overdue, not known, -order.waited if known else 0, date.min if known else order.first_delivery or date.max,
            len(order.po_number), order.po_number)


def working_days_since(sent: date, today: date, off: Collection[date] = ()) -> int:
    """The working days that have passed from the day `sent` to `today`, counted as the wait on an answer is (_deadline of
    aid/messaging: Saturday, Sunday and the days `off`, those of the setting non_working_days, skipped): the most days k for which the wait
    of k working days from `sent` has ended on `today` or before; 0 for a day that is not after `sent`. Sent on Friday, Monday is the first
    working day, and a Saturday or a Sunday counts for none. Every seven days hold five working days, so only the days left over are walked;
    the days off that fall on one of those working days are taken from the sum."""
    if today <= sent:
        return 0
    weeks = (today - sent).days // 7
    rest = today - timedelta(days=7 * weeks)
    start, k = datetime.combine(sent, datetime.min.time()), 0
    while _deadline(start, k + 1) <= datetime.combine(rest, datetime.min.time()):
        k += 1
    return 5 * weeks + k - sum(1 for day in set(off) if sent < day <= today and day.weekday() < 5)


# --- the notes ---

def mark(cases_root: Path, what: str, po_numbers: list[str], at: datetime, day: date | None = None) -> None:
    """Note what the buyer did, at `at`: one line of MARKS_FILE in the cases root for each of the PO numbers, all in one write; for
    "all_until" the line holds `day`, by default the day of `at`, and no number (po_numbers is not read); mark_all_back takes the last of
    those back. The folder is made when it is not there. Raises
    ValueError for a kind that is none of KINDS, and for a number that is not a text or is empty, and then writes nothing."""
    if what not in KINDS:
        raise ValueError(f"unknown note {what!r}, expected one of {KINDS}")
    stamp = at.isoformat(timespec="seconds")
    if what == "all_until":
        lines = [{"what": what, "day": (day or at.date()).isoformat(), "at": stamp}]
    else:
        if not po_numbers or not all(isinstance(po, str) and po.strip() for po in po_numbers):
            raise ValueError("a note names at least one PO number, each a text that is not empty")
        lines = [{"what": what, "po": po, "at": stamp} for po in po_numbers]
    append_note(cases_root, lines)


def mark_all_back(cases_root: Path, at: datetime) -> None:
    """Take back the last "all_until" note (a line "back" of "all_until"): the one before it counts again, and with none before it no
    day is left out any more. It changes nothing when there is none. The notes on single orders stay as they are."""
    append_note(cases_root, [{"what": "back", "of": "all_until", "at": at.isoformat(timespec="seconds")}])


# --- the e-mail ---

LINK_MAX = 1800                                  # Windows mail programs cut a link of more than about 2,000 characters (mailto)
_TEXTS = {
    "nl": {"subject": "Orderbevestiging gevraagd voor inkooporder {po}", "greeting": "Geachte heer, mevrouw,",
           "sent": "Op {sent} stuurden wij u inkooporder {po}. Wij hebben daarvan nog geen orderbevestiging ontvangen.",
           "filed": "Wij stuurden u inkooporder {po}. Wij hebben daarvan nog geen orderbevestiging ontvangen.",
           "asked": "Wij hebben u hier op {asked} al om gevraagd.", "ask": "Wilt u ons de bevestiging sturen, met per regel de prijs en de leverdatum?",
           "due": "De eerste levering staat gepland voor {when}.", "due_past": "De eerste levering stond gepland voor {when}.",
           "close": "Met vriendelijke groet,", "team": "Inkoop"},
    "en": {"subject": "Order confirmation requested for purchase order {po}", "greeting": "Dear Sir or Madam,",
           "sent": "On {sent} we sent you purchase order {po}. We have not yet received an order confirmation for it.",
           "filed": "We sent you purchase order {po}. We have not yet received an order confirmation for it.",
           "asked": "We asked you for it before, on {asked}.",
           "ask": "Could you please send us the confirmation, with the price and the delivery date for each line?",
           "due": "The first delivery is due {when}.", "due_past": "The first delivery was due {when}.", "close": "Kind regards,", "team": "Purchasing"},
    "de": {"subject": "Bitte um Auftragsbestätigung zu Bestellung {po}", "greeting": "Sehr geehrte Damen und Herren,",
           "sent": "am {sent} haben wir Ihnen die Bestellung {po} gesendet. Dazu haben wir noch keine Auftragsbestätigung erhalten.",
           "filed": "wir haben Ihnen die Bestellung {po} gesendet. Dazu haben wir noch keine Auftragsbestätigung erhalten.",
           "asked": "Wir haben Sie bereits am {asked} darum gebeten.",
           "ask": "Bitte senden Sie uns die Bestätigung mit dem Preis und dem Liefertermin je Position.",
           "due": "Die erste Lieferung ist für {when} vorgesehen.", "due_past": "Die erste Lieferung war für {when} vorgesehen.",
           "close": "Mit freundlichen Grüßen", "team": "Einkauf"},
}
_NOT_STATED = {"nl": "niet vermeld", "en": "not stated", "de": "nicht angegeben"}


def reminder(order: OpenOrder, settings: Settings, language: str) -> Reminder:
    """The e-mail that asks the supplier of the order for its confirmation, in "nl", "en" or "de" (ValueError for another), as the
    module docstring says: short and polite, with the order's number and the day it was sent in the reader's form (19-10-2026,
    19 October 2026, 19.10.2026), the price and the delivery date per line asked for, the first delivery when it is known (in the past
    tense when it has passed; a week or a range as a question to the supplier writes it), one sentence when the buyer asked before, and the buyer's name of
    the settings at the end when there is one. An order whose day is the day the store filed it (sent_by "filed": a look from an export
    can be older than the sending) names no day. mailto opens the e-mail, with the address of the order and the subject, in the buyer's own
    mail program, cut to the address and the subject when the whole link is longer than LINK_MAX characters (then `whole` is False); it is
    None when the order has no address that is_own_address of aid/settings.py accepts."""
    if language not in LANGUAGES:
        raise ValueError(f"unknown language {language!r}, expected one of {LANGUAGES}")
    t = _TEXTS[language]
    first = (t["sent"].format(sent=day_text(order.sent, language), po=order.po_number) if order.sent_by == "printed"
             else t["filed"].format(po=order.po_number))
    if order.asked is not None:
        first += " " + t["asked"].format(asked=day_text(order.asked, language))
    second = t["ask"]
    if order.first_delivery is not None:
        when = _when(order.delivery_text or order.first_delivery.isoformat(), language)
        second += " " + t["due_past" if order.overdue else "due"].format(when=when)
    name = " ".join(settings.buyer_name.split())
    text = "\n\n".join([t["greeting"], first, second, t["close"], t["team"] + (f"\n{name}" if name else "")])
    subject = t["subject"].format(po=order.po_number)
    link, whole = _link(order.address, subject, text)
    return Reminder(subject, text, link, language, whole)


def _when(value: str, language: str) -> str:
    """A delivery date in normal form as it stands behind "gepland voor", "due" and "für" (delivery_text of aid/messaging/sentences.py): in
    English "on" a day, "in" a week and "between" the two days of a range; in German "den" before a day and "die Zeit vom" before a range."""
    text, week, span = delivery_text(value, language), "W" in value, "/" in value
    if language == "en":
        return f"in {text}" if week else f"between {text.replace(' to ', ' and ')}" if span else f"on {text}"
    if language == "de":
        return text if week else f"die Zeit vom {text}" if span else f"den {text}"
    return text


def mailto(address: str | None, subject: str, text: str) -> str | None:
    """The mailto link of the e-mail: every character that is not a letter, a digit or one of -_.~ is percent-encoded (a space is %20,
    never +), and the line ends are %0D%0A. When the whole link is longer than LINK_MAX characters it carries the address and the subject
    only (_link says which). None without an address, or one that is_own_address of aid/settings.py does not accept (one address, with
    no name around it, no list, no colon: "<x@example.com>" and "mailto:x@example.com" are refused)."""
    return _link(address, subject, text)[0]


def _link(address: str | None, subject: str, text: str) -> tuple[str | None, bool]:
    """The link of mailto, and whether it holds the whole text (False for a link cut to the address and the subject)."""
    address = (address or "").strip()
    if not address or not is_own_address(address) or not address.isprintable():
        return None, True
    head = f"mailto:{quote(address, safe='@')}?subject={quote(subject, safe='')}"
    body = text.replace("\r\n", "\n").replace("\n", "\r\n")
    whole = f"{head}&body={quote(body, safe='')}"
    return (whole, True) if len(whole) <= LINK_MAX else (head, False)


# --- the e-mail about an order that changed after it was confirmed (aid/changed_orders.py) ---

CHANGE_TEXTS = {
    "nl": {"subject": "Inkooporder {po} is gewijzigd: nieuwe orderbevestiging gevraagd",
           "intro": "U bevestigde inkooporder {po}{on}. Sindsdien is de order gewijzigd{version}:", "on": " op {day}", "version": " (versie {version})",
           "ask": "Wilt u ons een nieuwe orderbevestiging sturen, met per regel de prijs en de leverdatum?",
           "quantity": "Regel {where}: de hoeveelheid is gewijzigd van {old} naar {new}.",
           "unit": "Regel {where}: de eenheid is gewijzigd van {old} naar {new}.",
           "price": "Regel {where}: de prijs is gewijzigd van {old} naar {new}{basis}.", "basis": " (per {basis})",
           "delivery_date": "Regel {where}: de leverdatum is gewijzigd van {old} naar {new}.",
           "line_added": "Regel {where} is toegevoegd: {facts}.", "line_removed": "Regel {where} is vervallen (was: {facts}).",
           "line_gone": "Regel {where} staat niet meer in de export (geleverd of vervallen).",
           "price_of": "prijs {price}", "date_of": "leverdatum {date}",
           # the confirmation came after the newest print and was for an older version (ChangedOrder.older)
           "on_of": " van {day}", "subject_older": "Inkooporder {po}: uw bevestiging was voor versie {compared}, nu geldt versie {version}",
           "intro_older": "Uw bevestiging{on} was voor versie {compared} van inkooporder {po}, maar nu geldt versie {version}. De verschillen:",
           "subject_older_export": "Inkooporder {po}: uw bevestiging was voor versie {compared}",
           "intro_older_export": "Uw bevestiging{on} was voor versie {compared} van inkooporder {po}, maar de order luidt nu anders. De verschillen:"},
    "en": {"subject": "Purchase order {po} has changed: a new order confirmation requested",
           "intro": "You confirmed purchase order {po}{on}. The order has changed since then{version}:", "on": " on {day}", "version": " (version {version})",
           "ask": "Could you please send us a new order confirmation, with the price and the delivery date for each line?",
           "quantity": "Line {where}: the quantity has changed from {old} to {new}.",
           "unit": "Line {where}: the unit has changed from {old} to {new}.",
           "price": "Line {where}: the price has changed from {old} to {new}{basis}.", "basis": " (per {basis})",
           "delivery_date": "Line {where}: the delivery date was {old} and is now {new}.",
           "line_added": "Line {where} has been added: {facts}.", "line_removed": "Line {where} has been taken out (it was: {facts}).",
           "line_gone": "Line {where} is no longer in the export (delivered or cancelled).",
           "price_of": "price {price}", "date_of": "delivery date {date}",
           "on_of": " of {day}", "subject_older": "Purchase order {po}: your confirmation was for version {compared}, version {version} holds now",
           "intro_older": "Your confirmation{on} was for version {compared} of purchase order {po}, but version {version} holds now. The differences:",
           "subject_older_export": "Purchase order {po}: your confirmation was for version {compared}",
           "intro_older_export": "Your confirmation{on} was for version {compared} of purchase order {po}, but the order reads differently now. "
                                 "The differences:"},
    "de": {"subject": "Bestellung {po} wurde geändert: neue Auftragsbestätigung erbeten",
           "intro": "Sie haben die Bestellung {po}{on} bestätigt. Seitdem wurde die Bestellung geändert{version}:", "on": " am {day}",
           "version": " (Version {version})",
           "ask": "Bitte senden Sie uns eine neue Auftragsbestätigung mit dem Preis und dem Liefertermin je Position.",
           "quantity": "Position {where}: Die Menge wurde von {old} auf {new} geändert.",
           "unit": "Position {where}: Die Einheit wurde von {old} auf {new} geändert.",
           "price": "Position {where}: Der Preis wurde von {old} auf {new} geändert{basis}.", "basis": " (pro {basis})",
           "delivery_date": "Position {where}: Der Liefertermin wurde von {old} auf {new} geändert.",
           "line_added": "Position {where} wurde hinzugefügt: {facts}.", "line_removed": "Position {where} entfällt (war: {facts}).",
           "line_gone": "Position {where} steht nicht mehr im Export (geliefert oder entfallen).",
           "price_of": "Preis {price}", "date_of": "Liefertermin {date}",
           "on_of": " vom {day}", "subject_older": "Bestellung {po}: Ihre Bestätigung bezog sich auf Version {compared}, jetzt gilt Version {version}",
           "intro_older": "Ihre Bestätigung{on} bezog sich auf Version {compared} der Bestellung {po}, inzwischen gilt jedoch die Version {version}. "
                          "Die Unterschiede:",
           "subject_older_export": "Bestellung {po}: Ihre Bestätigung bezog sich auf Version {compared}",
           "intro_older_export": "Ihre Bestätigung{on} bezog sich auf Version {compared} der Bestellung {po}, inzwischen lautet die Bestellung anders. "
                                 "Die Unterschiede:"},
}


def _number(value: str, language: str) -> str:
    """A number in normal form with the decimal mark of the language (a comma in Dutch and German)."""
    return value.replace(".", ",") if language != "en" else value


def sentence(language: str, field: str, where: str, old: str | None, new: str | None, basis: str | None = None,
             facts: tuple | None = None) -> str:
    """The sentence that says one change of an order (field: "quantity", "unit", "price", "delivery_date", "line_added" or
    "line_removed") in the language; `where` is the line as the reader knows it ("2 (KM-0302)"). A number is written with the decimal
    mark of the language, a day, a week (with its first and last day), a range and a unit as the questions to a supplier write them
    (aid/messaging/sentences.py), and a missing value as "niet vermeld", "not stated" or "nicht angegeben". An added or
    removed line is told by `facts`, its (quantity, unit, price, delivery date) in normal form, each None when the line has none; a line
    "line_gone", which an export no longer holds, by nothing."""
    t = CHANGE_TEXTS[language]
    if field == "line_gone":
        return t[field].format(where=where)
    if field in ("line_added", "line_removed"):
        quantity, unit, price, day = facts or (None, None, None, None)
        parts = [" ".join(part for part in (_number(quantity, language) if quantity else None, unit_text(unit, None, language)) if part),
                 t["price_of"].format(price=_number(price, language)) if price else "",
                 t["date_of"].format(date=delivery_text(day, language)) if day else ""]
        return t[field].format(where=where, facts=", ".join(part for part in parts if part) or _NOT_STATED[language])

    def shown(value: str | None) -> str:
        if value is None:
            return _NOT_STATED[language]
        if field == "delivery_date":
            return delivery_text(value, language)
        if field == "unit":
            return unit_text(value, None, language)
        return _number(value, language) if field in ("quantity", "price") else value
    return t[field].format(where=where, old=shown(old), new=shown(new),
                           basis=t["basis"].format(basis=basis) if field == "price" and basis else "")


def change_request(po_number: str, confirmed: date | None, version: int, compared_version: int, sentences: list[str], address: str | None,
                   settings: Settings, language: str, older: bool = False, export: bool = False) -> Reminder:
    """The e-mail that tells the supplier what changed in an order it confirmed and asks for a new confirmation: the greeting, one line
    for each sentence, the request and the buyer's closing as reminder has it; mailto as reminder gives it. The day of the confirmation
    is named when it is known, and the version when it is not the one the supplier confirmed. With `older`, a confirmation of an older
    version that came after the newest print, the subject and the first sentence say that it was for version compared_version while
    `version` holds, or for a look from an export (`export`) that the order reads differently now."""
    if language not in LANGUAGES:
        raise ValueError(f"unknown language {language!r}, expected one of {LANGUAGES}")
    t, base = CHANGE_TEXTS[language], _TEXTS[language]
    name = " ".join(settings.buyer_name.split())
    if older:
        kind = "_older_export" if export else "_older"
        values = {"po": po_number, "compared": compared_version, "version": version}
        intro = t["intro" + kind].format(**values, on=t["on_of"].format(day=day_text(confirmed, language)) if confirmed else "")
        subject = t["subject" + kind].format(**values)
    else:
        intro = t["intro"].format(po=po_number, on=t["on"].format(day=day_text(confirmed, language)) if confirmed else "",
                                  version=t["version"].format(version=version) if version != compared_version else "")
        subject = t["subject"].format(po=po_number)
    text = "\n\n".join([base["greeting"], intro + "\n\n" + "\n".join(f"- {line}" for line in sentences), t["ask"], base["close"],
                         base["team"] + (f"\n{name}" if name else "")])
    link, whole = _link(address, subject, text)
    return Reminder(subject, text, link, language, whole)
