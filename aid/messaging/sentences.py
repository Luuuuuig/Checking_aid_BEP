"""The words of the questions to a supplier in plain sentences, in Dutch, English and German (design: finding 2 of the messages round).

A question is a list of points. Each point is one item: the strings the routing gives (po_line_ids, doc_line_ids, field, po_value,
doc_value) and the facts that `facts` adds from the finding and the lines of the two documents: its kind, the quantities and units
as each side prints them, the prices with their basis, the delivery dates, the codes of merged lines and so on, all as plain
strings that hold no language, so that a record keeps them and the same point can be said in any language later. `point_of` says
one point in a language, `points` all the points of a question, and `question` and `reminder` make the subject and the text of the
message. The rules of the wording:
- Each point says what we ordered and what the confirmation says, with the line, the item code and the description so that the supplier
  finds the line, and then what we ask, which the message puts on a line of its own (Point, numbered). The opening, the closing and the
  question behind the usual points are set texts that the buyer may change (aid/message_texts.py; standard_texts gives the standard).
- Numbers, prices and days are written as the language writes them (12,50 or 12.50; 16-11-2026, 16 November 2026 or 16.11.2026; a
  week with its days), a price with its basis ("per 100 st"). The unit is the one each side printed; the aid's normal form "pc" is
  never shown. A value that is not there is not shown either: the sentence is said without it, or the point is not said at all
  (`point_of` gives None, and a question without points is not made; `sayable` turns such a point into one that asks to confirm it).
- A price of the confirmation is quoted as printed, so that the supplier finds each number on it: the printed amount with the basis it
  was printed with ("EUR 12,50 per 100 st", a pack as "per doos"), a discount as "EUR 4,10 min 5 % korting", a printed net price as it
  stands, a line total with the quantity it is for. Where the comparison needed the order's basis, or the net price, that exact value
  stands beside it in brackets ("(EUR 0,125 per st)"); a price that no decimal can say has no brackets. No price is ever rounded.
- A message never says the same sentence twice (the points of a merged line come once, not once per field).
- Wording that other modules share (the greeting, "Met vriendelijke groet", "Bestellung", "Auftragsbestätigung", "Liefertermin")
  is that of aid/unconfirmed.py, so that the same thing has the same word in every message to a supplier.
The German is kept to simple sentences."""
import re
from datetime import date
from decimal import Decimal
from fractions import Fraction
from typing import NamedTuple

from aid.comparison import Flag, Uncompared, _net, date_span
from aid.message_texts import filled
from aid.schema import DocLine, DocValue, normalize_number

LANGUAGES = ("nl", "en", "de")
# The reasons of an uncompared item that a sentence can say; the others (no value on one side, an unreadable source) cannot be asked.
SAYABLE = ("merged line", "unknown unit conversion", "total only", "match uncertain", "different currency", "currency missing")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
_UNITS = {"pc": {"nl": "stuks", "en": "pieces", "de": "Stück"}}               # the normal forms of the aid that have a word of their own
_AMOUNT = re.compile(r"(?<![\d.,])\d+(?:[.,']\d{3})*[.,]\d{2}(?![\d.,])")      # an amount of money with two decimals, as printed
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_WEEK = re.compile(r"(\d{4})-W(\d{2})")
_KINDS = {"merged line": "merged", "unknown unit conversion": "unit_conversion", "total only": "total_only", "match uncertain": "uncertain",
          "different currency": "currency_different", "currency missing": "currency_missing"}

# The words of every subject of a question and of a reminder, before the order number, in any letter case. The Outlook rule that moves the
# replies into the folder looks for them (section 3.14 of aid/MANUAL.md, and the set-up book): with other words a reply stays in the inbox, is
# filed nowhere, and nothing reports it. So they never change without that rule.
RULE_WORDS = {"nl": "Vraag over orderbevestiging PO", "en": "Question about order confirmation PO", "de": "Frage zur Auftragsbestätigung PO"}

_TEXTS = {
    "nl": {
        "greeting": "Geachte heer, mevrouw,", "thanks": "Hartelijk dank voor uw orderbevestiging van onze inkooporder PO {order}.",
        "asks": "Wij hebben {aantal} over de bevestiging:", "one": "een vraag", "many": "{n} vragen", "some": "vragen",
        "wait": "Wilt u binnen {termijn} antwoorden door op deze e-mail te reageren? Stuurt u zo nodig een gecorrigeerde orderbevestiging mee.",
        "day": "{n} werkdag", "days": "{n} werkdagen", "close": "Met vriendelijke groet,", "team": "Inkoop",
        "subject_many": " ({n} vragen)", "rem_subject": "Herinnering: ", "rem_subject_many": " ({n} open vragen)",
        "rem_intro": "Op {datum} stuurden wij u {aantal} over uw orderbevestiging van onze inkooporder PO {order}. "
                     "Wij hebben nog geen antwoord ontvangen op:", "rem_mail": "Onze e-mail \"{subject}\" van {date}.",
        "rem_intro_mails": ("U ontving van ons {mails} e-mails met vragen over uw orderbevestiging van onze inkooporder PO {po}, verstuurd op "
                            "{date}. Hierop hebben wij nog geen antwoord:"),
        "rem_close_mails": "Wilt u in één antwoord op alle vragen reageren? Hebt u al geantwoord, dan kunt u deze herinnering negeren.",
        "and": "en",
        "rem_close": "Wilt u antwoorden door op deze e-mail te reageren? Hebt u al geantwoord, dan kunt u deze herinnering negeren.",
        "line": "Regel", "lines": "Regels", "per": "per", "per_unit": "per eenheid", "the_unit": "de eenheid {unit}",
        "discount": "na {discount} % korting", "less_discount": "min {discount} % korting", "for_qty": "voor", "head_capital": False,
        "quantity_different": "wij bestelden {po_qty}, uw bevestiging noemt {doc_qty}. Welk aantal klopt?",
        "quantity_missing": "uw bevestiging noemt geen aantal; wij bestelden {po_qty}. Kunt u het aantal bevestigen?",
        "unit_different": "wij bestelden {po_qty}, uw bevestiging noemt {doc_qty}. Welke eenheid klopt?",
        "unit_missing": "uw bevestiging noemt geen eenheid; wij bestelden {po_qty}. Kunt u de eenheid bevestigen?",
        "unit_alone": "onze order heeft de eenheid {po_unit}, uw bevestiging {doc_unit}. Welke eenheid klopt?",
        "unit_missing_alone": "uw bevestiging noemt geen eenheid; onze order heeft de eenheid {po_unit}. Kunt u de eenheid bevestigen?",
        "line_missing": "deze regel staat niet op uw bevestiging (wij bestelden {po_qty}). Levert u deze regel ook?",
        "line_missing_alt": "deze regel staat niet op uw bevestiging. Levert u deze regel ook?",
        "line_extra": "Uw bevestiging bevat een regel die wij niet hebben besteld: {doc_line}. "
                      "Kunt u deze regel laten vervallen, of uitleggen waarom hij erbij staat?",
        "incoterm_missing": "Leveringsvoorwaarde (Incoterm): uw bevestiging noemt er geen; onze order zegt {po_value}. "
                            "Kunt u bevestigen dat {po_value} geldt?",
        "incoterm_different": "Leveringsvoorwaarde (Incoterm): uw bevestiging noemt {doc_value}; onze order zegt {po_value}. Welke geldt?",
        "price": "onze prijs is {po_price}, uw bevestiging noemt {doc_price}. Kunt u dit toelichten of corrigeren?",
        "price_missing": "uw bevestiging noemt geen prijs; onze prijs is {po_price}. Welke prijs geldt?",
        "delivery": "onze leverdatum is {po_date}, uw bevestiging noemt {doc_date}. Kunt u onze leverdatum aanhouden, of is de nieuwe datum definitief?",
        "delivery_missing": "uw bevestiging noemt geen leverdatum; onze leverdatum is {po_date}. Welke leverdatum geldt?",
        "merged": "Uw bevestiging noemt {codes} samen op één regel{doc_paren}. Kunt u per artikel het aantal, de prijs en de leverdatum geven?",
        "merged_alt": "Uw bevestiging noemt meerdere artikelen samen op één regel{doc_paren}. "
                      "Kunt u per artikel het aantal, de prijs en de leverdatum geven?",
        "unit_conversion": "uw bevestiging noemt {doc_what}; wij bestelden in {po_unit}. Hoeveel {po_unit} is dat?",
        "conversion": "wij bestelden {po_qty}, uw bevestiging noemt {doc_what}. Welke eenheid klopt, en hoeveel {po_unit} is {doc_what}?",
        "qty_no_unit": "uw bevestiging noemt {doc_qty} zonder eenheid; wij bestelden {po_qty}. Welk aantal en welke eenheid klopt?",
        "qty_no_unit_price": ("uw bevestiging noemt {doc_qty} zonder eenheid; wij bestelden {po_qty}. Welk aantal en welke eenheid klopt, en "
                              "voor welke eenheid geldt uw prijs van {doc_price}?"),
        "no_unit_price": "op uw bevestiging staat geen eenheid. Wij bestelden {po_qty}; voor welke eenheid geldt uw prijs van {doc_price}?",
        "no_unit_qty": "op uw bevestiging staat geen eenheid. Wij bestelden {po_qty}; in welke eenheid geldt uw aantal van {doc_qty}?",
        "no_unit_bare": "uw eenheid is voor ons niet duidelijk. Welke eenheid bedoelt u?",
        "no_unit": "uw eenheid is voor ons niet duidelijk. Wij bestelden {po_qty}; welke eenheid bedoelt u?",
        "unclear": "wij kunnen {the} op uw bevestiging niet met onze order vergelijken. Kunt u {the} bevestigen?",
        "uncertain_alt": "Wij kunnen een regel van uw bevestiging niet met zekerheid koppelen aan {ours}. Welke regel van onze order bedoelt u?",
        "total_only": "uw bevestiging noemt alleen een regelbedrag{total_paren} en geen prijs {per}. Kunt u de prijs {per} geven?",
        "uncertain": "Wij kunnen uw regel \"{doc_text}\" niet met zekerheid koppelen aan {ours}. Welke regel van onze order bedoelt u?",
        "ours_line": "onze regel {line}", "ours_none": "een regel van onze order",
        "currency_different": "uw bevestiging noemt de valuta {doc_currency}; onze order is in {po_currency}. Welke valuta geldt?",
        "currency_missing": "uw bevestiging noemt geen valuta; onze order is in {po_currency}. Kunt u de valuta bevestigen?"},
    "en": {
        "greeting": "Dear Sir or Madam,", "thanks": "Thank you for your order confirmation of our purchase order PO {order}.",
        "asks": "We have {aantal} about it:", "one": "a question", "many": "{n} questions", "some": "questions",
        "wait": "Could you answer within {termijn} by replying to this e-mail? If needed, please send a corrected order confirmation.",
        "day": "{n} working day", "days": "{n} working days", "close": "Kind regards,", "team": "Purchasing",
        "subject_many": " ({n} questions)", "rem_subject": "Reminder: ", "rem_subject_many": " ({n} open questions)",
        "rem_intro": "On {datum} we sent you {aantal} about your order confirmation of our purchase order PO {order}. "
                     "We have not yet received an answer to:", "rem_mail": "Our e-mail \"{subject}\" of {date}.",
        "rem_intro_mails": ("We sent you {mails} e-mails with questions about your order confirmation of our purchase order PO {po}, on {date}. "
                            "We have no answer yet to the following:"),
        "rem_close_mails": "Could you answer them all in one reply? If you have already answered, please ignore this reminder.",
        "and": "and",
        "rem_close": "Could you answer by replying to this e-mail? If you have already answered, please ignore this reminder.",
        "line": "Line", "lines": "Lines", "per": "per", "per_unit": "per unit", "the_unit": "the unit {unit}",
        "discount": "after {discount}% discount", "less_discount": "less {discount}% discount", "for_qty": "for", "head_capital": False,
        "quantity_different": "we ordered {po_qty}; your confirmation says {doc_qty}. Which quantity is correct?",
        "quantity_missing": "your confirmation gives no quantity; we ordered {po_qty}. Could you confirm the quantity?",
        "unit_different": "we ordered {po_qty}; your confirmation says {doc_qty}. Which unit is correct?",
        "unit_missing": "your confirmation gives no unit; we ordered {po_qty}. Could you confirm the unit?",
        "unit_alone": "our order has the unit {po_unit}; your confirmation has {doc_unit}. Which unit is correct?",
        "unit_missing_alone": "your confirmation gives no unit; our order has the unit {po_unit}. Could you confirm the unit?",
        "line_missing": "this line is not on your confirmation (we ordered {po_qty}). Will you deliver it as well?",
        "line_missing_alt": "this line is not on your confirmation. Will you deliver it as well?",
        "line_extra": "Your confirmation has a line that we did not order: {doc_line}. Could you remove it, or explain why it is there?",
        "incoterm_missing": "Delivery terms (Incoterm): your confirmation gives none; our order says {po_value}. "
                            "Could you confirm that {po_value} applies?",
        "incoterm_different": "Delivery terms (Incoterm): your confirmation says {doc_value}; our order says {po_value}. Which one applies?",
        "price": "our price is {po_price}; your confirmation says {doc_price}. Could you explain or correct this?",
        "price_missing": "your confirmation gives no price; our price is {po_price}. Which price applies?",
        "delivery": "our delivery date is {po_date}; your confirmation says {doc_date}. Can you keep our date, or is the new date final?",
        "delivery_missing": "your confirmation gives no delivery date; our delivery date is {po_date}. Which delivery date applies?",
        "merged": "Your confirmation lists {codes} together on one line{doc_paren}. Could you give the quantity, price and delivery date for each article?",
        "merged_alt": "Your confirmation lists several articles together on one line{doc_paren}. "
                      "Could you give the quantity, price and delivery date for each article?",
        "unit_conversion": "your confirmation says {doc_what}; we ordered in {po_unit}. How many {po_unit} is that?",
        "conversion": "we ordered {po_qty}, your confirmation says {doc_what}. Which unit is right, and how many {po_unit} is {doc_what}?",
        "qty_no_unit": "your confirmation says {doc_qty} without a unit; we ordered {po_qty}. Which quantity and which unit are right?",
        "qty_no_unit_price": ("your confirmation says {doc_qty} without a unit; we ordered {po_qty}. Which quantity and which unit are right, and "
                              "to which unit does your price of {doc_price} apply?"),
        "no_unit_price": "your confirmation gives no unit. We ordered {po_qty}; to which unit does your price of {doc_price} apply?",
        "no_unit_qty": "your confirmation gives no unit. We ordered {po_qty}; in which unit is your quantity of {doc_qty}?",
        "no_unit_bare": "your unit is not clear to us. Which unit do you mean?",
        "no_unit": "your unit is not clear to us. We ordered {po_qty}; which unit do you mean?",
        "unclear": "we cannot compare {the} on your confirmation with our order. Could you confirm {the}?",
        "uncertain_alt": "We cannot match a line of your confirmation with certainty to {ours}. Which line of our order do you mean?",
        "total_only": "your confirmation gives only a line amount{total_paren} and no price {per}. Could you give the price {per}?",
        "uncertain": "We cannot match your line \"{doc_text}\" with certainty to {ours}. Which line of our order do you mean?",
        "ours_line": "our line {line}", "ours_none": "a line of our order",
        "currency_different": "your confirmation gives the currency {doc_currency}; our order is in {po_currency}. Which currency applies?",
        "currency_missing": "your confirmation gives no currency; our order is in {po_currency}. Could you confirm the currency?"},
    "de": {
        "greeting": "Sehr geehrte Damen und Herren,", "thanks": "vielen Dank für Ihre Auftragsbestätigung zu unserer Bestellung PO {order}.",
        "asks": "Wir haben {aantal} dazu:", "one": "eine Frage", "many": "{n} Fragen", "some": "Fragen",
        "wait": "Bitte antworten Sie innerhalb von {termijn} auf diese E-Mail. Senden Sie uns bei Bedarf eine korrigierte Auftragsbestätigung.",
        "day": "{n} Arbeitstag", "days": "{n} Arbeitstagen", "close": "Mit freundlichen Grüßen", "team": "Einkauf",
        "subject_many": " ({n} Fragen)", "rem_subject": "Erinnerung: ", "rem_subject_many": " ({n} offene Fragen)",
        "rem_intro": "am {datum} haben wir Ihnen per E-Mail {aantal} zu Ihrer Auftragsbestätigung zu unserer Bestellung PO {order} gestellt. "
                     "Hierauf haben wir noch keine Antwort erhalten:", "rem_mail": "Unsere E-Mail „{subject}“ vom {date}.",
        "rem_intro_mails": ("wir haben Ihnen {mails} E-Mails mit Fragen zu Ihrer Auftragsbestätigung zu unserer Bestellung PO {po} gesendet, am {date}. "
                            "Hierauf haben wir noch keine Antwort:"),
        "rem_close_mails": "Bitte beantworten Sie alle Fragen in einer Antwort. Falls Sie bereits geantwortet haben, können Sie diese Erinnerung ignorieren.",
        "and": "und",
        "rem_close": "Bitte antworten Sie auf diese E-Mail. Falls Sie bereits geantwortet haben, können Sie diese Erinnerung ignorieren.",
        "line": "Position", "lines": "Positionen", "per": "pro", "per_unit": "pro Einheit", "the_unit": "die Einheit {unit}",
        "discount": "nach {discount} % Rabatt", "less_discount": "abzüglich {discount} % Rabatt", "for_qty": "für", "head_capital": True,
        "quantity_different": "Wir haben {po_qty} bestellt, Ihre Bestätigung nennt {doc_qty}. Welche Menge ist richtig?",
        "quantity_missing": "Ihre Bestätigung nennt keine Menge; wir haben {po_qty} bestellt. Können Sie die Menge bestätigen?",
        "unit_different": "Wir haben {po_qty} bestellt, Ihre Bestätigung nennt {doc_qty}. Welche Einheit ist richtig?",
        "unit_missing": "Ihre Bestätigung nennt keine Einheit; wir haben {po_qty} bestellt. Können Sie die Einheit bestätigen?",
        "unit_alone": "Unsere Bestellung hat die Einheit {po_unit}, Ihre Bestätigung {doc_unit}. Welche Einheit ist richtig?",
        "unit_missing_alone": "Ihre Bestätigung nennt keine Einheit; unsere Bestellung hat die Einheit {po_unit}. Können Sie die Einheit bestätigen?",
        "line_missing": "Diese Position fehlt auf Ihrer Bestätigung (bestellt: {po_qty}). Liefern Sie diese Position ebenfalls?",
        "line_missing_alt": "Diese Position fehlt auf Ihrer Bestätigung. Liefern Sie diese Position ebenfalls?",
        "line_extra": "Ihre Bestätigung enthält eine Position, die wir nicht bestellt haben: {doc_line}. "
                      "Können Sie diese Position streichen oder erklären, warum sie aufgeführt ist?",
        "incoterm_missing": "Lieferbedingung (Incoterm): Ihre Bestätigung nennt keine; laut unserer Bestellung gilt {po_value}. "
                            "Können Sie bestätigen, dass {po_value} gilt?",
        "incoterm_different": "Lieferbedingung (Incoterm): Ihre Bestätigung nennt {doc_value}, unsere Bestellung nennt {po_value}. Welche gilt?",
        "price": "Unser Preis beträgt {po_price}, Ihre Bestätigung nennt {doc_price}. Können Sie das erläutern oder korrigieren?",
        "price_missing": "Ihre Bestätigung nennt keinen Preis; unser Preis beträgt {po_price}. Welcher Preis gilt?",
        "delivery": "Unser Liefertermin ist {po_date}, Ihre Bestätigung nennt {doc_date}. "
                    "Können Sie unseren Termin halten, oder ist der neue Termin verbindlich?",
        "delivery_missing": "Ihre Bestätigung nennt keinen Liefertermin; unser Liefertermin ist {po_date}. Welcher Liefertermin gilt?",
        "merged": "Ihre Bestätigung führt {codes} in einer Position zusammen{doc_paren}. Können Sie Menge, Preis und Liefertermin je Artikel angeben?",
        "merged_alt": "Ihre Bestätigung führt mehrere Artikel in einer Position zusammen{doc_paren}. "
                      "Können Sie Menge, Preis und Liefertermin je Artikel angeben?",
        "unit_conversion": "Ihre Bestätigung nennt {doc_what}; wir haben in {po_unit} bestellt. Welcher Menge in {po_unit} entspricht das?",
        "conversion": "wir haben {po_qty} bestellt, Ihre Bestätigung nennt {doc_what}. Welche Einheit stimmt, und wie viel {po_unit} sind {doc_what}?",
        "qty_no_unit": "Ihre Bestätigung nennt {doc_qty} ohne Einheit; wir haben {po_qty} bestellt. Welche Menge und welche Einheit stimmen?",
        "qty_no_unit_price": ("Ihre Bestätigung nennt {doc_qty} ohne Einheit; wir haben {po_qty} bestellt. Welche Menge und welche Einheit stimmen, "
                              "und für welche Einheit gilt Ihr Preis von {doc_price}?"),
        "no_unit_price": "Ihre Bestätigung nennt keine Einheit. Wir haben {po_qty} bestellt. Für welche Einheit gilt Ihr Preis von {doc_price}?",
        "no_unit_qty": "Ihre Bestätigung nennt keine Einheit. Wir haben {po_qty} bestellt. In welcher Einheit ist Ihre Menge von {doc_qty}?",
        "no_unit_bare": "Ihre Einheit ist uns nicht klar. Welche Einheit meinen Sie?",
        "no_unit": "Ihre Einheit ist uns nicht klar. Wir haben {po_qty} bestellt. Welche Einheit meinen Sie?",
        "unclear": "Wir können {the} auf Ihrer Bestätigung nicht mit unserer Bestellung vergleichen. Können Sie {the} bestätigen?",
        "uncertain_alt": "Wir können eine Position Ihrer Bestätigung nicht sicher {ours} zuordnen. Welche Position unserer Bestellung meinen Sie?",
        "total_only": "Ihre Bestätigung nennt nur einen Positionsbetrag{total_paren} und keinen Preis {per}. Können Sie den Preis {per} angeben?",
        "uncertain": "Wir können Ihre Position „{doc_text}“ nicht sicher {ours} zuordnen. Welche Position unserer Bestellung meinen Sie?",
        "ours_line": "unserer Position {line}", "ours_none": "einer Position unserer Bestellung",
        "currency_different": "Ihre Bestätigung nennt die Währung {doc_currency}; unsere Bestellung ist in {po_currency}. Welche Währung gilt?",
        "currency_missing": "Ihre Bestätigung nennt keine Währung; unsere Bestellung ist in {po_currency}. Können Sie die Währung bestätigen?"}}
_TOTAL_PAREN = {"nl": " ({total})", "en": " ({total})", "de": " ({total})"}
_DOC_PAREN = " ({what})"
_THE = {"nl": ("de prijs", "het aantal", "de eenheid", "de leverdatum", "deze regel", "de leveringsvoorwaarde", "de gegevens"),
        "en": ("the price", "the quantity", "the unit", "the delivery date", "this line", "the delivery terms", "the details"),
        "de": ("den Preis", "die Menge", "die Einheit", "den Liefertermin", "diese Position", "die Lieferbedingung", "die Angaben")}
_FIELD_ORDER = ("price", "quantity", "unit", "delivery_date", "line_presence", "required_info")     # the order of _THE
_HEADLESS = ("line_extra", "incoterm_missing", "incoterm_different", "merged", "uncertain")


# --- the forms of a language ---

def number_text(value: str, language: str) -> str:
    """A number in normal form as the language writes it: the decimal comma in Dutch and German, the point in English."""
    return value if language == "en" else value.replace(".", ",")


def money_text(amount: str, currency: str | None, language: str) -> str:
    """An amount with its currency: "EUR 12,50" in Dutch, "EUR 12.50" in English, "12,50 EUR" in German; no currency, no word."""
    number = number_text(amount, language)
    if not currency:
        return number
    return f"{number} {currency}" if language == "de" else f"{currency} {number}"


def day_text(day: date, language: str) -> str:
    """A day: 16-11-2026, 16 November 2026 or 16.11.2026."""
    if language == "en":
        return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"
    return f"{day:%d.%m.%Y}" if language == "de" else f"{day:%d-%m-%Y}"


def delivery_text(value: str, language: str) -> str:
    """A delivery date in normal form as the page writes it: a day, a week with its first and last day (the days the comparison counts
    for it), or a range of days. A text that is none of these is returned as it is."""
    try:
        first, last = date_span(value)
    except ValueError:
        return value
    if _DAY.fullmatch(value):
        return day_text(first, language)
    week = _WEEK.fullmatch(value)
    span = _span(first, last, language)
    if week:
        return f"{'KW' if language == 'de' else 'week'} {int(week[2])} ({span})"
    return span


def _span(first: date, last: date, language: str) -> str:
    """Two days joined: "23-11-2026 t/m 27-11-2026", "23 to 27 November 2026", "23.11.2026 bis 27.11.2026"."""
    if language != "en":
        return f"{day_text(first, language)} {'bis' if language == 'de' else 't/m'} {day_text(last, language)}"
    if first.year != last.year:
        return f"{day_text(first, language)} to {day_text(last, language)}"
    if first.month != last.month:
        return f"{first.day} {_MONTHS[first.month - 1]} to {day_text(last, language)}"
    return f"{first.day} to {day_text(last, language)}"


def unit_text(normal: str | None, printed: str | None, language: str) -> str:
    """A unit as the side printed it; when it printed none, the word of the language for the normal form ("pc" is "stuks", "pieces",
    "Stück"), else the normal form as it is; "" for no unit."""
    if printed and printed.strip():
        return printed.strip()
    if not normal:
        return ""
    return _UNITS.get(normal, {}).get(language, normal)


def _unit(value: str, language: str) -> str:
    """A unit of an item: what a side printed, or the normal form, which then gets the word of the language."""
    return unit_text(value, None, language)


def _quantity(quantity: str, unit: str, language: str) -> str:
    """A quantity with its unit, whichever of the two there is."""
    return " ".join(part for part in (number_text(quantity, language) if quantity else "", _unit(unit, language) if unit else "") if part)


def _per(per: str, language: str) -> str:
    """The basis of a price as the sentence says it: "per 100 st", "per st"; the unit gets its word when the side printed none."""
    t = _TEXTS[language]
    if not per:
        return ""
    amount, _, unit = per.partition(" ")
    shown = f"{amount} {_unit(unit, language)}" if unit and amount.isdigit() else _unit(per, language)
    return f"{t['per']} {shown}"


# --- the language of a document ---

_MARKERS = {"de": ("auftragsbestätigung", "ihre bestellung", "liefertermin", "lieferbedingung", "unsere bestellung", "menge", "stück", "preis"),
            "en": ("order confirmation", "your order", "delivery date", "delivery terms", "quantity", "unit price", "purchase order"),
            "nl": ("orderbevestiging", "uw bestelling", "uw order", "leverdatum", "leveringsvoorwaarde", "aantal", "stuks", "prijs")}


def guess_language(text: str) -> str | None:
    """"de" or "en" when a document's text is plainly in that language, else None: at least two different typical words of the language
    (Auftragsbestätigung, Liefertermin; order confirmation, delivery date) and none of Dutch, which this aid's own side writes. Nothing is
    guessed from one word: a hint to the buyer may be missing, never wrong on thin ground."""
    low = text.casefold()
    found = {language: sum(1 for word in words if word in low) for language, words in _MARKERS.items()}
    if found["nl"]:
        return None
    best = max(("de", "en"), key=lambda language: found[language])
    return best if found[best] >= 2 and found["de" if best == "en" else "en"] == 0 else None


# --- the facts of a finding ---

def _text(value: DocValue | None) -> str:
    """What a value says: its normal form, else its text as printed, else nothing."""
    return "" if value is None else (value.value if value.value is not None else value.text or "").strip()


def _printed_unit(line: DocLine | None) -> str:
    """A line's unit as it printed it, else its normal form, else nothing."""
    return "" if line is None else (line.unit.text or line.unit.value or "").strip()


def _basis(line: DocLine | None) -> str | None:
    """A line's price basis when it is one other than per one, else None."""
    value = None if line is None else line.price_basis.value
    return None if value in (None, "", "1") else value


def _exact(amount: Fraction) -> str:
    """An exact price as a plain decimal with at least two decimals, or "" when no decimal can say it (never rounded)."""
    rest, places = amount.denominator, {2: 0, 5: 0}
    for prime in places:
        while rest % prime == 0:
            rest //= prime
            places[prime] += 1
    if rest != 1:
        return ""
    digits = max(2, *places.values())
    whole, part = divmod(abs(amount.numerator) * 10 ** digits // amount.denominator, 10 ** digits)
    return f"{'-' if amount < 0 else ''}{whole}.{part:0{digits}d}"


def _price_facts(po: DocLine | None, doc: DocLine | None) -> dict[str, str]:
    """What the confirmation prints as the price of its line `doc`, for the sentence: "doc_printed" the amount (the net price where it
    prints one, else the unit price), "doc_per" the basis it prints when that is not the order's, "doc_discount" the discount that
    goes off the amount, and "doc_exact" the exact net price per the basis of the order line `po` where that says something else."""
    if doc is None:
        return {}
    net = doc.net_price.value is not None
    value = doc.net_price if net else doc.unit_price
    if value.value is None:
        return {}
    pack = value.origin == "pack"                      # converted to a piece: the price as printed is its text, per pack
    found = _AMOUNT.search(value.text or "") if pack else None
    printed = normalize_number(found.group() if found else value.text or "") if pack else value.value
    if printed is None:
        return {}
    discount = Decimal(0) if net or doc.discount_pct.value is None else abs(Decimal(doc.discount_pct.value))
    own, theirs = _basis(doc), _basis(po)
    unit = doc.unit.text.strip() if pack and doc.unit.text else _printed_unit(doc) or _printed_unit(po)
    other = own != theirs
    result = {"doc_printed": printed, "doc_per": " ".join(part for part in (own, unit) if part) if other or pack else "",
              "doc_discount": format(discount.normalize(), "f") if discount else ""}
    amount = _net(doc)
    if amount is not None and po is not None and (other or pack or discount):
        result["doc_exact"] = _exact(Fraction(amount) * Fraction(Decimal(theirs or "1")) / Fraction(Decimal(own or "1")))
    return {key: text for key, text in result.items() if text}


def askable_reason(reason: str) -> bool:
    """Whether an uncompared item with this reason can be asked about."""
    return reason in SAYABLE


def askable(finding: Flag | Uncompared) -> bool:
    """Whether a question can be made about the finding: a flag always, an uncompared item when its reason can be said."""
    return isinstance(finding, Flag) or askable_reason(finding.reason)


def _kind(finding: Flag | Uncompared) -> str:
    """The kind of point a finding is, "" for one that no sentence says."""
    if isinstance(finding, Uncompared):
        return _KINDS.get(finding.reason, "")
    missing = finding.detail == "missing on the document"
    return {"quantity": "quantity_missing" if missing else "quantity_different", "unit": "unit_missing" if missing else "unit_different",
            "price": "price_missing" if missing else "price", "delivery_date": "delivery_missing" if missing else "delivery",
            "line_presence": "line_extra" if finding.detail == "extra line" else "line_missing",
            "required_info": "incoterm_missing" if missing else "incoterm_different"}.get(finding.field, "")


def facts(finding: Flag | Uncompared, po_lines: dict[str, DocLine], doc_lines: dict[str, DocLine], po_currency: str | None,
          doc_currency: str | None) -> dict[str, str]:
    """The facts of a finding that its sentence needs, as plain strings without a language, from the lines of the purchase order and of
    the document (by line id) and the two currencies; only what is known is in the result. See the module docstring."""
    found: dict[str, str] = {}
    kind = _kind(finding)
    if kind:
        found["kind"] = kind
    po = po_lines.get(finding.po_line_ids[0]) if finding.po_line_ids else None
    doc = doc_lines.get(finding.doc_line_ids[0]) if finding.doc_line_ids else None

    def put(key: str, value: str | None) -> None:
        if value:
            found[key] = value

    if po is not None:
        put("line_id", ", ".join(finding.po_line_ids))
        if len(finding.po_line_ids) == 1:
            put("item_code", _text(po.item_code))
            put("description", _text(po.description))
        put("po_unit", _printed_unit(po))
    put("doc_unit", _printed_unit(doc))
    if doc is not None and doc.quantity.origin == "pack":          # converted to pieces: what is printed is the count of packs
        put("doc_unit", _printed_unit(po))
        put("doc_qty_printed", " ".join(part for part in (doc.quantity.text, doc.unit.text) if part))
    if kind in ("quantity_different", "quantity_missing", "unit_different", "unit_missing", "line_missing", "unit_conversion", "merged"):
        put("po_qty", _text(po.quantity) if po is not None and kind != "merged" else "")
        put("doc_qty", _text(doc.quantity) if doc is not None else "")
    if isinstance(finding, Flag):
        po_value, doc_value = _text(finding.po_value), _text(finding.doc_value)
        if kind in ("quantity_different", "quantity_missing"):
            put("po_qty", po_value)
            put("doc_qty", doc_value)
        elif kind.startswith("price"):
            put("po_price", po_value)
            put("doc_price", doc_value)
            put("currency", po_currency or doc_currency)
            basis = po.price_basis.value if po is not None else None
            unit = found.get("po_unit", "")
            put("per", f"{basis} {unit}".strip() if basis and basis != "1" else unit)
            found |= _price_facts(po, doc)
        elif kind.startswith("delivery"):
            put("po_date", po_value)
            put("doc_date", doc_value)
        elif kind == "line_extra" and doc is not None:
            code, description = _text(doc.item_code), _text(doc.description)
            who = f"{code} ({description})" if code and description else code or description
            quantity = " ".join(part for part in (_text(doc.quantity), _printed_unit(doc)) if part)
            put("doc_line", ", ".join(part for part in (who, quantity) if part))
            found.pop("line_id", None)
        return found
    if kind == "merged":
        put("codes", ", ".join(code for code in (_text(po_lines[i].item_code) for i in finding.po_line_ids if i in po_lines) if code))
    elif kind == "unit_conversion" and finding.field == "price" and doc is not None and not _printed_unit(doc):
        put("doc_price", _text(doc.net_price) or _text(doc.unit_price))         # asked about: no unit says what this price is for
        put("currency", po_currency or doc_currency)
        found |= {key: value for key, value in _price_facts(None, doc).items() if key != "doc_per"}
        put("doc_per", _basis(doc))
    elif kind == "total_only":
        basis = po.price_basis.value if po is not None else None
        unit = found.get("po_unit", "")
        put("per", f"{basis} {unit}".strip() if basis and basis != "1" else unit)
        put("doc_total", _printed_total(doc))
        put("doc_qty", _text(doc.quantity) if doc is not None else "")
        put("currency", po_currency or doc_currency)
    elif kind == "uncertain":
        put("doc_text", _text(doc.description) or _text(doc.item_code) if doc is not None else "")
    elif kind.startswith("currency"):
        put("po_currency", po_currency)
        put("doc_currency", doc_currency)
    return found


def _printed_total(line: DocLine | None) -> str:
    """The amount of its own that a document line prints, as printed: the one amount on its row besides its quantity, its discount and the
    sizes in its description ("Slang DN25 1,50 m"); nothing when there is none, or more than one."""
    if line is None:
        return ""
    values = [value for _, value in line if isinstance(value, DocValue)]
    own = {Decimal(value.value) for value in (line.quantity, line.discount_pct) if value.value is not None}
    sizes = set(re.findall(r"\d+[.,]\d{2}(?!\d)", line.description.value or ""))
    printed = {}
    for text in (text for value in values for text in (value.text, value.source.text if value.source else None) if text):
        for found in _AMOUNT.finditer(text):
            amount = normalize_number(found.group())
            if amount is not None and found.group() not in sizes and Decimal(amount) not in own:
                printed.setdefault(Decimal(amount), found.group())
    return next(iter(printed.values())) if len(printed) == 1 else ""


def price_texts(item: dict, language: str) -> tuple[str, str]:
    """The price of the order and the price of the confirmation of a point as a sentence says them, "" for one that is not known. The
    confirmation's is as printed (see the module docstring); an item of a record that holds no printed form says its value."""
    t = _TEXTS[language]
    currency, per = _get(item, "currency"), _per(_get(item, "per"), language)

    def said(amount: str, basis: str) -> str:
        return " ".join(part for part in (money_text(amount, currency, language), basis) if part)

    po = _get(item, "po_price")
    ours = said(po, per) if po else ""
    printed, discount = _get(item, "doc_printed"), _get(item, "doc_discount")
    if not printed:                                    # an older record
        doc = _get(item, "doc_price")
        text = said(doc, per) if doc else ""
        if text and discount:
            text += " (" + t["discount"].format(discount=number_text(discount, language)) + ")"
        return ours, text
    text = said(printed, _per(_get(item, "doc_per"), language) or per)
    if discount:
        text += " " + t["less_discount"].format(discount=number_text(discount, language))
    if _get(item, "doc_exact"):
        text += f" ({said(_get(item, 'doc_exact'), per)})"
    return ours, text


def quoted_prices(findings, po_lines: dict[str, DocLine], doc_lines: dict[str, DocLine], po_currency: str | None, doc_currency: str | None,
                  language: str) -> dict[str, str]:
    """By PO line id, the price of each price difference among `findings` as the confirmation prints it, for the lines where that is
    not simply the price per the order's basis (another basis, a pack, a discount): the request to the approver quotes it beside the
    price that is written."""
    quoted = {}
    for finding in findings:
        if isinstance(finding, Flag) and finding.field == "price" and len(finding.po_line_ids) == 1:
            item = facts(finding, po_lines, doc_lines, po_currency, doc_currency)
            if any(item.get(key) for key in ("doc_exact", "doc_discount", "doc_per")) and (text := price_texts(item, language)[1]):
                quoted[finding.po_line_ids[0]] = text
    return quoted


# --- the sentence of a point ---

def kind_of(item: dict) -> str:
    """The kind of point an item is: the kind it holds, else, for an item of a record made before the kinds, the kind its field and
    its values suggest ("" when there is none)."""
    if item.get("kind"):
        return item["kind"]
    field, po, doc = item.get("field", ""), item.get("po_value", ""), item.get("doc_value", "")
    if field == "line_presence":
        return "line_missing" if po else "line_extra" if doc else ""
    names = {"quantity": ("quantity_different", "quantity_missing"), "unit": ("unit_different", "unit_missing"),
             "price": ("price", "price_missing"), "delivery_date": ("delivery", "delivery_missing"),
             "required_info": ("incoterm_different", "incoterm_missing")}
    if field not in names or not (po or doc):
        return ""
    return names[field][0 if doc else 1]


_ASKED = {"quantity_missing": "quantity_unit", "quantity_different": "quantity_unit", "unit_missing": "quantity_unit", "unit_different": "quantity_unit",
          "line_missing": "line_missing_extra", "line_extra": "line_missing_extra", "incoterm_missing": "missing_info", "incoterm_different": "missing_info"}
_ASKED_OTHER = frozenset(("price", "price_missing", "delivery", "delivery_missing", "unclear", *_KINDS.values()))


def asked_templates(message: dict) -> tuple[str, ...]:
    """The templates whose questions a message sent holds, for the record of it in the result (its "template" and "items"): with the setting
    plain_messages one message asks about points of several kinds, and each item then says its kind, so the template of each, once, in the
    order of the items ("point_other" for a price, a date or a point that could not be compared); else the message's own template, as for
    a request to the approver, whose items say what they change and no kind of point."""
    kinds = [item.get("kind") for item in message.get("items") or [] if isinstance(item, dict)]
    found = [_ASKED.get(kind, "point_other") for kind in kinds if kind in _ASKED or kind in _ASKED_OTHER]
    return tuple(dict.fromkeys(found)) or (str(message.get("template")),)


def _get(item: dict, key: str) -> str:
    """A fact of an item, for an item of an older record from its routing strings."""
    if item.get(key):
        return str(item[key]).strip()
    field = item.get("field", "")
    old = {"quantity": ("po_qty", "doc_qty"), "price": ("po_price", "doc_price"), "delivery_date": ("po_date", "doc_date"),
           "unit": ("po_unit", "doc_unit")}.get(field)
    if old and key in old:
        return str(item.get("po_value" if key == old[0] else "doc_value") or "").strip()
    if key == "doc_line" and field == "line_presence":
        return str(item.get("doc_value") or "").strip()
    return ""


def _head(item: dict, language: str) -> str:
    """"Regel 1, KM-0701 (Klephuis DN25)": the line, and its code and description when they are known; "" for no line."""
    t = _TEXTS[language]
    line = str(item.get("line_id") or item.get("po_line_ids") or "").strip()
    if not line:
        return ""
    if "," in line:
        return f"{t['lines']} {line}"
    code, description = _get(item, "item_code"), _get(item, "description")
    who = f"{code} ({description})" if code and description else code or description
    return f"{t['line']} {line}" + (f", {who}" if who else "")


# The set text that a question of a point comes from (ASKS of aid/message_texts.py), by the name of its text above. The questions that
# are not named here ask something of their own (a unit to convert, several articles on one line) and are no set text.
_ASKS = {"price": "ask_price", "price_missing": "ask_price", "delivery": "ask_delivery_date", "delivery_missing": "ask_delivery_date",
         "quantity_different": "ask_quantity", "quantity_missing": "ask_quantity", "unit_different": "ask_unit", "unit_missing": "ask_unit",
         "unit_alone": "ask_unit", "unit_missing_alone": "ask_unit",
         "line_missing": "ask_line_missing", "line_missing_alt": "ask_line_missing", "line_extra": "ask_line_extra",
         "incoterm_missing": "ask_terms", "incoterm_different": "ask_terms"}


class Point(NamedTuple):
    """A point of a message: what the order and the confirmation say, and the question about it ("" for a line that asks nothing)."""
    fact: str
    ask: str

    @property
    def text(self) -> str:
        """Both on one line."""
        return f"{self.fact} {self.ask}".strip()


def sentence(item: dict, language: str, own: dict[str, str] | None = None) -> str | None:
    """What a message says and asks about one point, on one line (point_of), or None when nothing can be said about it."""
    point = point_of(item, language, own)
    return point.text if point is not None else None


def point_of(item: dict, language: str, own: dict[str, str] | None = None) -> Point | None:
    """What a message says about one point in the language and what it asks, or None when nothing can be said about it (no kind, or a value
    the text rests on is not there). `own` holds the set texts that the buyer changed for the language (aid/message_texts.py): the
    question behind the point is then his, for the kinds that have a set text."""
    kind = kind_of(item)
    t = _TEXTS[language]
    if not kind or kind not in t:
        return None
    po_unit, doc_unit = _get(item, "po_unit"), _get(item, "doc_unit")
    v = {"po_qty": _quantity(_get(item, "po_qty"), po_unit, language),
         "doc_qty": _quantity(_get(item, "doc_qty"), doc_unit, language),
         "po_unit": _unit(po_unit, language) if po_unit else "", "doc_unit": _unit(doc_unit, language) if doc_unit else "",
         "po_value": _get(item, "po_value"), "doc_value": _get(item, "doc_value"), "doc_line": _get(item, "doc_line"),
         "codes": _get(item, "codes"), "doc_text": _get(item, "doc_text"), "po_currency": _get(item, "po_currency"),
         "doc_currency": _get(item, "doc_currency"),
         "the": _THE[language][_FIELD_ORDER.index(item["field"]) if item.get("field") in _FIELD_ORDER else len(_FIELD_ORDER)]}
    if kind in ("unit_different", "unit_missing"):
        v["po_qty"] = _quantity(_get(item, "po_qty"), po_unit, language)
    per = _per(_get(item, "per"), language)
    v["po_price"], v["doc_price"] = price_texts(item, language)
    if v["doc_qty"] and _get(item, "doc_qty_printed"):
        v["doc_qty"] = f"{_get(item, 'doc_qty_printed')} ({v['doc_qty']})"
    for side in ("po", "doc"):
        date_value = _get(item, f"{side}_date")
        v[f"{side}_date"] = delivery_text(date_value, language) if date_value else ""
    needs = {"quantity_different": ("po_qty", "doc_qty"), "quantity_missing": ("po_qty",), "unit_different": ("po_qty", "doc_qty"),
             "unit_missing": ("po_qty",), "line_extra": ("doc_line",), "incoterm_missing": ("po_value",), "incoterm_different": ("po_value", "doc_value"),
             "price": ("po_price", "doc_price"), "price_missing": ("po_price",), "delivery": ("po_date", "doc_date"),
             "delivery_missing": ("po_date",),
             "currency_different": ("po_currency", "doc_currency"), "currency_missing": ("po_currency",)}.get(kind, ())
    if any(not v[key] for key in needs):
        return None
    name = kind                                                               # which of the texts above
    if kind in _UNIT_KINDS and po_unit and not doc_unit and v["po_qty"] and _differs(_get(item, "po_qty"), _get(item, "doc_qty")):
        v["doc_qty"] = number_text(_get(item, "doc_qty"), language)          # no unit, and another quantity: both are asked
        name = "qty_no_unit_price" if kind == "unit_conversion" and v["doc_price"] else "qty_no_unit"
    elif kind == "unit_conversion" and not (po_unit and doc_unit):              # no unit on one side: ask which one is meant
        v["po_qty"] = _quantity(_get(item, "po_qty"), po_unit, language)
        v["doc_qty"] = number_text(_get(item, "doc_qty"), language) if _get(item, "doc_qty") else ""
        name = "no_unit_price" if v["doc_price"] and v["po_qty"] else "no_unit_qty" if v["doc_qty"] and v["po_qty"] else "no_unit" if v["po_qty"] else "no_unit_bare"
    elif kind == "line_missing" and not v["po_qty"]:
        name = "line_missing_alt"
    elif kind in ("merged", "unit_conversion", "total_only", "uncertain"):
        if kind == "merged":
            v["doc_paren"] = _DOC_PAREN.format(what=v["doc_qty"]) if v["doc_qty"] else ""
            name = "merged" if v["codes"] else "merged_alt"
        elif kind == "unit_conversion":
            v["doc_what"] = v["doc_qty"] if _get(item, "doc_qty") else t["the_unit"].format(unit=v["doc_unit"])
            if _get(item, "doc_qty") and v["po_qty"]:                        # both quantities: one question for the line
                name = "conversion"
        elif kind == "total_only":
            total, currency = _get(item, "doc_total"), _get(item, "currency")
            if total and currency:                                  # the amount as printed, with the currency in its place
                total = f"{total} {currency}" if language == "de" else f"{currency} {total}"
            if total and v["doc_qty"]:
                total = f"{total} {t['for_qty']} {v['doc_qty']}"
            v["total_paren"] = _TOTAL_PAREN[language].format(total=total) if total else ""
            v["per"] = per or t["per_unit"]
        else:
            line = str(item.get("line_id") or item.get("po_line_ids") or "").strip()
            code = _get(item, "item_code")
            v["ours"] = t["ours_line"].format(line=f"{line} ({code})" if code and "," not in line else line) if line else t["ours_none"]
            if not v["doc_text"]:
                name = "uncertain_alt"
    if name in ("unit_different", "unit_missing") and not _get(item, "po_qty"):      # a record made for the tables holds the units alone
        name = {"unit_different": "unit_alone", "unit_missing": "unit_missing_alone"}[name]
    fact, _, ask = t[name].rpartition(". ")                                    # the last sentence of each text is its question
    text, asked = f"{fact}.".format(**v), (own or {}).get(_ASKS.get(name, "")) or ask.format(**v)
    head = "" if kind in _HEADLESS else _head(item, language)
    if kind not in _HEADLESS and not head:
        text = text[:1].upper() + text[1:]
    elif head:
        text = f"{head}: {text}"
    return Point(" ".join(text.split()), " ".join(asked.split()))


_UNIT_KINDS = ("unit_conversion", "unit_missing")


def _differs(po: str, doc: str) -> bool:
    """Whether both quantities are known and are other numbers."""
    try:
        return Decimal(po) != Decimal(doc)
    except ArithmeticError:
        return False


def _unit_line(item: dict) -> str:
    """The line a point asks the unit of, "" for a point that does not ask about a unit."""
    if kind_of(item) not in (*_UNIT_KINDS, "unit_different"):
        return ""
    return str(item.get("line_id") or item.get("po_line_ids") or "").strip()


def _one_currency(items: list[dict]) -> list[dict]:
    """The points with those that ask about the same currency of the confirmation on more than one line made one, at the place of the
    first and without a line: a confirmation has one currency."""
    groups: dict[tuple, int] = {}
    for item in items:
        if kind_of(item) in ("currency_different", "currency_missing"):
            asked = kind_of(item), _get(item, "po_currency"), _get(item, "doc_currency")
            groups[asked] = groups.get(asked, 0) + 1
    found, done = [], set()
    for item in items:
        asked = kind_of(item), _get(item, "po_currency"), _get(item, "doc_currency")
        if groups.get(asked, 0) < 2:
            found.append(item)
        elif asked not in done:
            done.add(asked)
            found.append({"kind": asked[0], "field": item.get("field", ""), "po_currency": asked[1], "doc_currency": asked[2]})
    return found


def asked_points(items: list[dict]) -> list[dict]:
    """The points of a message as it asks them: those about the unit of one line are one, and so are those about the currency."""
    return _one_currency(_one_per_line(items))


def _one_per_line(items: list[dict]) -> list[dict]:
    """The points with those about the unit of one line made one, at the place of the first: the price, the quantity and the unit of a
    line whose unit is missing or cannot be converted ask the same thing. A point that cannot be converted says it for a unit that only
    differs; the values one point lacks are taken from another."""
    groups: dict[str, list[dict]] = {}
    for item in items:
        if line := _unit_line(item):
            groups.setdefault(line, []).append(item)
    merged = {}
    for line, group in groups.items():
        asking = [item for item in group if kind_of(item) in _UNIT_KINDS]
        if len(group) < 2 or not asking:
            continue
        first = next((item for item in asking if _get(item, "doc_price")), None) or next(
            (item for item in asking if kind_of(item) == "unit_conversion" and _get(item, "doc_qty")), asking[0])
        rest = {key: value for item in group for key, value in item.items() if key in ("po_qty", "po_unit", "doc_qty", "doc_qty_printed") and value}
        kind = "unit_missing" if not _get(first, "doc_price") and any(kind_of(item) == "unit_missing" for item in asking) else kind_of(first)
        merged[line] = rest | {key: value for key, value in first.items() if value} | {"kind": kind}
    done: set[str] = set()
    found = []
    for item in items:
        line = _unit_line(item)
        if line not in merged:
            found.append(item)
        elif line not in done:
            done.add(line)
            found.append(merged[line])
    return found


def points(items: list[dict], language: str, own: dict[str, str] | None = None) -> list[Point]:
    """The points of a question in order, each once: as the message asks them (asked_points), a point that cannot be said is left out, and
    so is one that an earlier point said already (the points of a merged line, one for each field)."""
    return list(dict.fromkeys(point for item in asked_points(items) if (point := point_of(item, language, own)) is not None))


def sentences(items: list[dict], language: str) -> list[str]:
    """The points of a question, each on one line."""
    return [point.text for point in points(items, language)]


def sayable(items: list[dict], language: str) -> list[dict]:
    """The items, each so that something can be said of it: one that holds too little for its own text asks the supplier to confirm what it
    is about (the kind "unclear"), so that no point of a question is left out in silence."""
    return [item if sentence(item, language) is not None else item | {"kind": "unclear"} for item in items]


# --- the messages ---

def _close(language: str, buyer_name: str) -> str:
    """The end of the request to the approver: "Met vriendelijke groet," and the name of the buyer when there is one."""
    t = _TEXTS[language]
    return "\n\n".join([t["close"], "\n".join(part for part in (t["team"], " ".join(buyer_name.split())) if part)])


def standard_texts(language: str) -> dict[str, str]:
    """The standard of each set text in the language, with its placeholders (KEYS of aid/message_texts.py); of a question that is asked in two
    ways the one for a value that differs."""
    t = _TEXTS[language]
    sign = f"{t['close']}\n\n{t['team']}\n{{naam}}"
    asks = {"ask_price": "price", "ask_delivery_date": "delivery", "ask_quantity": "quantity_different", "ask_unit": "unit_different",
            "ask_line_missing": "line_missing", "ask_line_extra": "line_extra", "ask_terms": "incoterm_different"}
    return {"opening": f"{t['greeting']}\n\n{t['thanks']} {t['asks']}", "closing": f"{t['wait']}\n\n{sign}",
            **{key: t[name].rpartition(". ")[2] for key, name in asks.items()},
            "reminder_opening": f"{t['greeting']}\n\n{t['rem_intro']}", "reminder_closing": f"{t['rem_close']}\n\n{sign}"}


def _counted(n: int | None, language: str) -> str:
    """"een vraag", "3 vragen", or "vragen" when it is not known how many."""
    t = _TEXTS[language]
    return t["some"] if n is None else t["one"] if n == 1 else t["many"].format(n=n)


def _term(days: int, language: str) -> str:
    """"1 werkdag", "3 werkdagen"."""
    return _TEXTS[language]["day" if days == 1 else "days"].format(n=days)


def numbered(found: list[Point]) -> str:
    """The points as a message shows them: each with its number, its question on a line of its own under it, and an empty line between two."""
    return "\n\n".join(f"{number}. {point.fact}" + (f"\n{' ' * len(str(number))}  {point.ask}" if point.ask else "")
                       for number, point in enumerate(found, 1))


def frame(po: str, language: str, wait_days: int, buyer_name: str, n: int, own: dict[str, str] | None = None) -> tuple[str, str]:
    """What stands before and after the points of a question: the opening and the closing, the buyer's where he changed them."""
    texts = standard_texts(language) | (own or {})
    return (filled(texts["opening"], order=po, aantal=_counted(n, language)),
            filled(texts["closing"], termijn=_term(wait_days, language), naam=" ".join(buyer_name.split())))


def subject_of(po: str, language: str, n: int = 1, again: bool = False) -> str:
    """The subject of a question with `n` points, or of its reminder (`again`): the words of the Outlook rule (RULE_WORDS) with the order
    number, and the number of questions behind them when there are more."""
    t, words, many = _TEXTS[language], RULE_WORDS[language], "subject_many"
    if again:
        words = t["rem_subject"] + (words if language == "de" else words[0].lower() + words[1:])        # a German noun keeps its capital
        many = "rem_subject_many"
    return f"{words} {po}" + (t[many].format(n=n) if n > 1 else "")


def question(items: list[dict], po: str, language: str, wait_days: int, buyer_name: str, plain: bool,
             own: dict[str, str] | None = None) -> tuple[str, str] | None:
    """The subject and the text of a question about the points of `items` in the language: the opening with the number of questions, the
    numbered points, each with its question on a line of its own, and the closing with the wait of `wait_days` working days and the
    buyer's name when there is one. `own` holds the set texts that the buyer changed for the language. The subject starts with the words by
    which an Outlook rule finds the replies (section 3.14 of aid/MANUAL.md), and says the number of questions when there are more; that of
    the form of before (`plain` false) does not. None when no point can be said."""
    found = points(items, language, own)
    if not found:
        return None
    n = len(found)
    subject = subject_of(po, language, n if plain else 1)
    opening, closing = frame(po, language, wait_days, buyer_name, n, own)
    return subject, "\n\n".join([opening, numbered(found), closing])


def reminder(items: list[dict], po: str, language: str, sent_on: list[str], buyer_name: str, mails: int = 1,
             own: dict[str, str] | None = None, named: list[tuple[str, str]] = ()) -> tuple[str, str] | None:
    """The subject and the text of the reminder of the questions whose points are `items`: the days they were sent (`sent_on`, each
    once), how many questions, the open points and the request to reply to that e-mail. When they went in more than one e-mail (`mails`),
    it says how many and on which days, and asks for one answer to all. `named` holds the subject and the day of each e-mail whose text the
    buyer changed: it is named as an e-mail, because its points may no longer be the ones it asks, and the number of questions is then
    not said. `own`: the set texts that the buyer changed for the language. None when nothing can be said."""
    t = _TEXTS[language]
    found = [*points(items, language, own), *(Point(t["rem_mail"].format(subject=subject, date=day), "") for subject, day in named)]
    if not found:
        return None
    own, n = own or {}, len(found)
    subject = subject_of(po, language, 1 if named else n, again=True)
    days = sent_on[0] if len(sent_on) == 1 else f"{', '.join(sent_on[:-1])} {t['and']} {sent_on[-1]}"
    texts = standard_texts(language)
    if mails > 1:                                                              # the standard of several e-mails
        texts |= {"reminder_opening": f"{t['greeting']}\n\n{t['rem_intro_mails'].format(po='{order}', mails=mails, date='{datum}')}",
                  "reminder_closing": texts["reminder_closing"].replace(t["rem_close"], t["rem_close_mails"])}
    texts |= own
    opening = filled(texts["reminder_opening"], order=po, datum=days, aantal=_counted(None if named else n, language))
    return subject, "\n\n".join([opening, numbered(found), filled(texts["reminder_closing"], naam=" ".join(buyer_name.split()))])


# --- the request to the approver ---

_APPROVAL = {
    "nl": {"subject": "PO {po} ({supplier}): wijziging ter fiattering", "subject_many": "PO {po} ({supplier}): {n} wijzigingen ter fiattering",
           "greeting": "Beste collega,",
           "confirmation": "Inkooporder PO {po} van {supplier} wordt gewijzigd, omdat de orderbevestiging afwijkt van de order:",
           "cart": "Inkooporder PO {po} wordt gewijzigd, omdat de winkelwagen bij leverancier {supplier} afwijkt van de order:",
           "line": "Regel", "printed": "op de bevestiging", "price": "prijs{per} van {old} naar {new}", "price_new": "prijs{per}: {new}",
           "effect": "bij {qty} is dat {amount} {direction}", "quantity_effect": "tegen {price} is dat {amount} {direction}",
           "more": "meer", "less": "minder", "date": "leverdatum van {old} naar {new}", "date_new": "leverdatum naar {new}",
           "quantity": "aantal van {old} naar {new}", "quantity_new": "aantal naar {new}", "per": "per",
           "new_line": "Nieuwe regel op de order: {description}, {amount}",
           "article_one": "De inkoopprijs van artikel {codes} wordt ook aangepast.",
           "article_many": "De inkoopprijs van de artikelen {codes} wordt ook aangepast.", "and": "en",
           "above": "De order ligt boven het bedrag dat de inkoper zelf mag fiatteren.",
           "enters": "{who} voert de wijziging in Exact in. Wilt u de order daarna opnieuw fiatteren?", "buyer": "De inkoper",
           "enters_many": "{who} voert de wijzigingen in Exact in. Wilt u de order daarna opnieuw fiatteren?"},
    "en": {"subject": "PO {po} ({supplier}): change for approval", "subject_many": "PO {po} ({supplier}): {n} changes for approval",
           "greeting": "Dear colleague,",
           "confirmation": "Purchase order PO {po} from {supplier} is being changed, because the order confirmation differs from the order:",
           "cart": "Purchase order PO {po} is being changed, because the cart at supplier {supplier} differs from the order:",
           "line": "Line", "printed": "on the confirmation", "price": "price{per} from {old} to {new}", "price_new": "price{per}: {new}",
           "effect": "for {qty} that is {amount} {direction}", "quantity_effect": "at {price} that is {amount} {direction}",
           "more": "more", "less": "less", "date": "delivery date from {old} to {new}", "date_new": "delivery date to {new}",
           "quantity": "quantity from {old} to {new}", "quantity_new": "quantity to {new}", "per": "per",
           "new_line": "New line on the order: {description}, {amount}",
           "article_one": "The purchase price of article {codes} is changed as well.",
           "article_many": "The purchase prices of articles {codes} are changed as well.", "and": "and",
           "above": "The order is above the amount that the buyer may approve alone.",
           "enters": "{who} enters the change in Exact. Could you approve the order again after that?", "buyer": "The buyer",
           "enters_many": "{who} enters the changes in Exact. Could you approve the order again after that?"}}


def approval(ops, lines: dict[str, DocLine], po: str, supplier: str, cart: bool, language: str, buyer_name: str,
             currency: str | None, quoted: dict[str, str] | None = None) -> tuple[str, str] | None:
    """The request to the approver (nl or en) to approve a PO again after the changes `ops`, one sentence for each change of a PO line:
    the line with its item code and description, what changes from what to what, and for a price or a quantity what it costs more or
    less on that line (the change times the quantity or the price of the line, never the total of the order or the limit); the price
    of an article that changes with a line's follows in one closing sentence. A new line (a standard charge, aid/charges.py) is said with
    its description and its amount. More than one line is told as "wijzigingen", with their number in the subject. `lines` are the lines of the
    order by id, and `quoted` the price of the confirmation as printed for the lines where the price that is written is
    not what it prints (quoted_prices). A fact the order does not give (no such line, no
    quantity) leaves out its part of the sentence. None when no operation is one of a PO line or an article price."""
    t = _APPROVAL[language]
    bullets, articles = [], []
    for operation in ops:
        if operation.kind == "article_price" and operation.article_code:
            articles.append(operation.article_code)
            continue
        if operation.kind == "po_line_add":                                                 # a new line has no line of the order yet
            bullets.append("- " + t["new_line"].format(description=" ".join((operation.description or "").split()),
                                                      amount=money_text(operation.new_value or "", currency, language)) + ".")
            continue
        if operation.kind not in ("po_line_price", "po_line_date", "po_line_quantity") or not operation.line_id:
            continue
        line = lines.get(operation.line_id)
        unit = _printed_unit(line) if line is not None else ""
        unit = _unit(unit, language) if unit else ""
        old, new = operation.old_value, operation.new_value
        basis = line.price_basis.value if line is not None and line.price_basis.value not in (None, "1") else ""
        per_text = f"{basis} {unit}".strip() if basis else unit
        if operation.kind == "po_line_price":
            per = f" {t['per']} {per_text}" if per_text else ""
            what = t["price" if old else "price_new"].format(per=per, old=money_text(old or "", currency, language),
                                                             new=money_text(new or "", currency, language))
            if printed := (quoted or {}).get(operation.line_id):
                what += f" ({t['printed']}: {printed})"
            what += _effect(line, Decimal(new) - Decimal(old), unit, language, t, currency) if line is not None and old and new else ""
        elif operation.kind == "po_line_date":
            what = t["date" if old else "date_new"].format(old=delivery_text(old or "", language), new=delivery_text(new or "", language))
        else:
            what = t["quantity" if old else "quantity_new"].format(old=_quantity(old or "", _printed_unit(line), language),
                                                                  new=_quantity(new or "", _printed_unit(line), language))
            what += _price_effect(line, Decimal(new) - Decimal(old), language, t, currency) if line is not None and old and new else ""
        head = f"{t['line']} {operation.line_id}"
        if line is not None:
            code, description = _text(line.item_code), _text(line.description)
            who = f"{code} ({description})" if code and description else code or description
            head += f", {who}" if who else ""
        bullets.append(f"- {head}: {what}.")
    if not bullets and not articles:
        return None
    parts = [t["greeting"], t["cart" if cart else "confirmation"].format(po=po, supplier=supplier), "\n".join(bullets)]
    if articles:
        codes = list(dict.fromkeys(articles))
        shown = codes[0] if len(codes) == 1 else f"{', '.join(codes[:-1])} {t['and']} {codes[-1]}"
        parts.append(t["article_one" if len(codes) == 1 else "article_many"].format(codes=shown))
    many = "_many" if len(bullets) > 1 else ""                  # an article price that goes with its line is no change of its own
    parts.append(f"{t['above']} {t['enters' + many].format(who=' '.join(buyer_name.split()) or t['buyer'])}")
    parts.append(_close(language, buyer_name))
    return t["subject" + many].format(po=po, supplier=supplier, n=len(bullets)), "\n\n".join(part for part in parts if part)


def _amount(value: Decimal, currency: str | None, language: str) -> str:
    """An amount of money rounded to the cent, without its sign."""
    return money_text(format(abs(value).quantize(Decimal("0.01")), "f"), currency, language)


def _direction(change: Decimal, t: dict) -> str:
    return t["more"] if change > 0 else t["less"]


def _effect(line: DocLine, change: Decimal, unit: str, language: str, t: dict, currency: str | None) -> str:
    """"; bij 3 st is dat EUR 0,60 meer": what a change of price costs on the line, from the line's quantity and price basis; "" when the
    line gives no quantity or the change is nothing."""
    quantity = _text(line.quantity)
    if not quantity or change == 0:
        return ""
    basis = Decimal(line.price_basis.value) if line.price_basis.value not in (None, "") else Decimal(1)
    amount = change * Decimal(quantity) / basis
    if amount.quantize(Decimal("0.01")) == 0:
        return ""
    qty = " ".join(part for part in (number_text(quantity, language), unit) if part)
    return "; " + t["effect"].format(qty=qty, amount=_amount(amount, currency, language), direction=_direction(amount, t))


def _price_effect(line: DocLine, change: Decimal, language: str, t: dict, currency: str | None) -> str:
    """"; tegen EUR 12,50 per st is dat EUR 25,00 meer": what a change of quantity costs at the line's price."""
    price = line.net_price.value or line.unit_price.value
    if not price or change == 0:
        return ""
    basis = line.price_basis.value if line.price_basis.value not in (None, "", "1") else ""
    unit = _unit(_printed_unit(line), language) if _printed_unit(line) else ""
    amount = change * Decimal(price) / (Decimal(basis) if basis else Decimal(1))
    if amount.quantize(Decimal("0.01")) == 0:
        return ""
    per = " ".join(part for part in (t["per"], basis, unit) if part) if (basis or unit) else ""
    shown = money_text(price, currency, language) + (f" {per}" if per else "")
    return "; " + t["quantity_effect"].format(price=shown, amount=_amount(amount, currency, language), direction=_direction(amount, t))
