"""Tests of the tab "Overzicht" as HTML text (aid/review/overview.py, its strings in aid/review/i18n.py): the lines of the two lists, the
sentences above and under them, and that everything that comes from a document or a file is escaped. No page library and no browser: the
HTML is read as a browser reads it, by a small parser, and the words are written out here in both languages."""
import re
from datetime import date, timedelta
from html.parser import HTMLParser
from typing import NamedTuple

from aid.changed_orders import ChangedOrder, ChangedOrders, LineChange, update_request
from aid.order_reads import Named
from aid.review import look, overview
from aid.review.i18n import STRINGS
from aid.tests.conftest import SETTINGS
from aid.unconfirmed import OpenOrder, OpenOrders, reminder

TODAY = date(2026, 12, 22)                           # a Tuesday
NL, EN = STRINGS["nl"], STRINGS["en"]
JAN = SETTINGS.model_copy(update={"buyer_name": "Jan"})
VOID = {"br", "hr", "img", "input", "meta", "link"}


class Node:
    """An element of the HTML as the browser reads it: its tag, its attributes (entities resolved) and its children and texts in order."""

    def __init__(self, tag: str, attrs):
        self.tag, self.attrs, self.parts = tag, dict(attrs), []
        self.all_tags: set[str] = set()

    @property
    def classes(self) -> list[str]:
        return (self.attrs.get("class") or "").split()

    def text(self) -> str:
        return " ".join(self.raw().split())

    def raw(self) -> str:
        """The text of the element as it stands, its line ends and spaces as they are."""
        return "".join(part if isinstance(part, str) else part.raw() for part in self.parts)

    def walk(self):
        for part in self.parts:
            if isinstance(part, Node):
                yield part
                yield from part.walk()

    def find(self, tag: str | None = None, cls: str | None = None) -> list["Node"]:
        return [node for node in self.walk() if (tag is None or node.tag == tag) and (cls is None or cls in node.classes)]


class Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root", [])
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].parts.append(node)
        self.root.all_tags.add(tag)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].parts.append(Node(tag, attrs))
        self.root.all_tags.add(tag)

    def handle_endtag(self, tag):
        assert self.stack[-1].tag == tag, f"</{tag}> closes <{self.stack[-1].tag}>"
        self.stack.pop()

    def handle_data(self, data):
        self.stack[-1].parts.append(data)


def read(html: str) -> Node:
    """The HTML as a tree; fails for an element that is not closed or closed by another."""
    reader = Reader()
    reader.feed(html)
    reader.close()
    assert reader.stack == [reader.root], "an element is left open"
    return reader.root


def order(po="250106", supplier="S07", sent=date(2026, 12, 1), waited=15, first=date(2026, 12, 20), address="inkoop@example.com", asked=None):
    return OpenOrder(po, supplier, sent, "printed", waited, first, first is not None and first < TODAY, address, asked)


def mail_of(order, language):
    return reminder(order, JAN, language)


def listed(*orders, left_out=0, not_yet=0, skipped=0, wait=3, language="nl", noted=(), opened=None, mail="nl") -> str:
    result = OpenOrders(list(orders), left_out, not_yet, skipped, tuple(noted))
    return overview.open_part(result, TODAY, wait, language, opened, mail, mail_of)


def rows(html: str) -> list[list[str]]:
    """The text of each cell of each line of the list, but for the column of the buttons that open the line."""
    return [[cell.text() for cell in row.find("td") if "ia-ov-toggle" not in cell.classes] for row in read(html).find("tr", "ia-ov-row")]


def heads(html: str) -> list[str]:
    """The titles of the columns, but for the column of the buttons that open the line."""
    return [head.text() for head in read(html).find("th") if "ia-ov-toggle" not in head.classes]


def sentence(html: str, cls: str) -> str | None:
    found = read(html).find("p", cls)
    assert len(found) <= 1
    return found[0].text() if found else None


def change(po="250103", supplier="S07", compared=date(2026, 11, 5), version=2, day=date(2026, 11, 20), changes=None, address="inkoop@example.com"):
    made = changes if changes is not None else [LineChange("2", "KM-0302", "quantity", "4", "6")]
    return ChangedOrder(po, supplier, "250103_20261105T080000", 1, compared, version, day, "sha-of-the-print", made, address)


def change_mail(order_, language):
    return update_request(order_, JAN, language)


def changed(*orders, seen=0, skipped=0, language="nl", noted=(), opened=None, mail="nl") -> str:
    return overview.changed_part(ChangedOrders(list(orders), seen, skipped, tuple(noted)), language, opened, mail, change_mail)


def bullets(mail) -> list[str]:
    """The sentences of an e-mail about a changed order: its lines that begin with "- "."""
    return [text[2:] for text in mail.text.splitlines() if text.startswith("- ")]


# --- the orders without a confirmation ---

def test_a_line_says_the_number_the_supplier_the_day_sent_the_wait_and_the_first_delivery():
    html = listed(order(), order("250107", "S08", date(2026, 12, 8), 10, None, None))
    assert rows(html) == [["250106", "S07", "01-12-2026", "15 werkdagen", "20-12-2026 verstreken"],
                          ["250107", "S08", "08-12-2026", "10 werkdagen", "onbekend"]]
    assert heads(html) == ["Order", "Leverancier", "Verstuurd op", "Wacht", "Eerste levering"]
    assert read(html).find("h2")[0].text() == "Orders zonder bevestiging"
    html = listed(order(), order("250107", "S08", date(2026, 12, 8), 1, None, None), language="en")
    assert rows(html) == [["250106", "S07", "01-12-2026", "15 working days", "20-12-2026 passed"],
                          ["250107", "S08", "08-12-2026", "1 working day", "unknown"]]
    assert heads(html) == ["Order", "Supplier", "Sent on", "Waiting", "First delivery"]
    assert read(html).find("h2")[0].text() == "Orders without a confirmation"


def test_a_supplier_the_store_does_not_know_is_said_so():
    assert rows(listed(order(supplier=None))) == [["250106", "onbekend", "01-12-2026", "15 werkdagen", "20-12-2026 verstreken"]]
    assert rows(listed(order(supplier=None), language="en"))[0][1] == "unknown"


def test_the_number_is_a_button_that_copies_it_with_one_press():
    [button] = read(listed(order())).find("button", "ia-copy")
    assert (button.attrs["type"], button.attrs["data-copy"], button.attrs["aria-label"]) == ("button", "250106", "Kopieer 250106, inkoopordernummer")
    assert button.text() == "250106" and button.find("svg")
    [button] = read(listed(order(), language="en")).find("button", "ia-copy")
    assert button.attrs["aria-label"] == "Copy 250106, purchase order number"


def test_the_delivery_is_in_the_attention_tone_when_it_is_past_or_within_five_working_days_and_says_so_in_words():
    days = [date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 29), date(2026, 12, 30), date(2027, 1, 15), None]
    html = listed(*[order(f"2501{n:02d}", first=day) for n, day in enumerate(days)])
    cells = [row.find("td", "ia-ov-due")[0] for row in read(html).find("tr", "ia-ov-row")]
    assert [("tone-attention" in cell.classes, cell.text()) for cell in cells] == [
        (True, "21-12-2026 verstreken"), (True, "22-12-2026 binnen 5 werkdagen"), (True, "29-12-2026 binnen 5 werkdagen"),
        (False, "30-12-2026"), (False, "15-01-2027"), (False, "onbekend")]
    english = listed(*[order(f"2501{n:02d}", first=day) for n, day in enumerate(days[:3])], language="en")
    cells = [row.find("td", "ia-ov-due")[0] for row in read(english).find("tr", "ia-ov-row")]
    assert [cell.text() for cell in cells] == ["21-12-2026 passed", "22-12-2026 within 5 working days", "29-12-2026 within 5 working days"]


def test_the_lines_come_in_the_order_the_module_gives():
    html = listed(order("250199", waited=4), order("250101", waited=20), order("250150", waited=9))
    assert [row[0] for row in rows(html)] == ["250199", "250101", "250150"]


def test_a_reminder_that_was_noted_stands_under_the_supplier():
    html = listed(order(asked=date(2026, 12, 22)), order("250107"))
    assert [row[1] for row in rows(html)] == ["S07 herinnerd op 22-12-2026", "S07"]
    assert [row[1] for row in rows(listed(order(asked=date(2026, 12, 22)), language="en"))] == ["S07 reminded on 22-12-2026"]


def test_an_order_that_another_document_names_says_where_and_has_no_reminder():
    orders = [order()._replace(named=Named("case", "250105", date(2026, 12, 2))), order("250107")._replace(named=Named("waiting")),
              order("250108", asked=date(2026, 12, 3))._replace(named=Named("looked")), order("250109")]
    assert [row[1] for row in rows(listed(*orders))] == [
        "S07 staat op het document van zaak 250105 (02-12-2026)", "S07 het document wacht onder Zelf bekijken",
        "S07 stond op een document dat u zelf hebt bekeken, herinnerd op 03-12-2026", "S07"]
    assert [row[1] for row in rows(listed(*orders, language="en"))][:2] == [
        "S07 named on the document of case 250105 (02-12-2026)", "S07 the document waits under To look at"]
    asked_for = []

    def counting(order_, language):
        asked_for.append(order_.po_number)
        return mail_of(order_, language)

    for number, why in (("250106", "het document van zaak 250105 (02-12-2026) noemt deze order"),
                        ("250107", "een document dat onder Zelf bekijken wacht, noemt deze order"),
                        ("250108", "een document dat u zelf hebt bekeken, noemt deze order")):
        html = overview.open_part(OpenOrders(orders, 0, 0, 0), TODAY, 3, "nl", number, "nl", counting)
        [detail] = read(html).find("tr", "ia-ov-detail")
        assert why in detail.text() and "Er is geen herinnering" in detail.text() and "Geen bevestiging nodig" in detail.text()
        assert [button.attrs.get("data-act") for button in detail.find("button")] == ["not_needed"]
    assert asked_for == []                                                          # no e-mail is made for such an order


def test_one_sentence_above_the_list_counts_the_orders():
    assert sentence(listed(order()), "ia-ov-count") == "1 order wacht al langer dan 3 werkdagen op een bevestiging."
    assert sentence(listed(order(), order("250107"), wait=1), "ia-ov-count") == "2 orders wachten al langer dan 1 werkdag op een bevestiging."
    assert sentence(listed(order(), language="en"), "ia-ov-count") == "1 order has been waiting for a confirmation for more than 3 working days."
    assert sentence(listed(order(), order("250107"), wait=1, language="en"), "ia-ov-count") == (
        "2 orders have been waiting for a confirmation for more than 1 working day.")


def test_one_sentence_under_the_list_says_what_is_left_out_or_not_judged_yet_and_only_then():
    assert sentence(listed(order()), "ia-ov-left") is None
    assert sentence(listed(order(), left_out=1), "ia-ov-left") == "Niet in de lijst: 1 order die u hebt weggelaten."
    assert sentence(listed(order(), not_yet=3), "ia-ov-left") == "Niet in de lijst: 3 orders die nog niet lang genoeg wachten."
    assert sentence(listed(order(), skipped=2), "ia-ov-left") == "Niet in de lijst: 2 mappen of bestanden die niet konden worden gelezen."
    assert sentence(listed(order(), left_out=2, not_yet=1), "ia-ov-left") == (
        "Niet in de lijst: 2 orders die u hebt weggelaten en 1 order die nog niet lang genoeg wacht.")
    assert sentence(listed(order(), left_out=2, not_yet=1, skipped=1), "ia-ov-left") == (
        "Niet in de lijst: 2 orders die u hebt weggelaten, 1 order die nog niet lang genoeg wacht en 1 map of bestand dat niet kon worden gelezen.")
    assert sentence(listed(order(), left_out=2, not_yet=1, skipped=1, language="en"), "ia-ov-left") == (
        "Not in the list: 2 orders that you left out, 1 order that has not waited long enough and 1 folder or file that could not be read.")
    assert sentence(listed(order(), left_out=1, not_yet=4, language="en"), "ia-ov-left") == (
        "Not in the list: 1 order that you left out and 4 orders that have not waited long enough.")


def test_an_unread_folder_makes_the_sentence_a_warning_with_its_words():
    [warning] = read(listed(order(), skipped=1)).find("p", "ia-ov-left")
    assert "tone-attention" in warning.classes and warning.find("svg")
    [quiet] = read(listed(order(), left_out=1)).find("p", "ia-ov-left")
    assert "tone-attention" not in quiet.classes


def test_an_empty_list_is_one_quiet_line():
    html = listed()
    assert sentence(html, "ia-ov-count") == "Geen order wacht langer dan 3 werkdagen op een bevestiging."
    assert not read(html).find("table") and not read(html).find("tr") and not read(html).find("button")
    assert sentence(listed(language="en"), "ia-ov-count") == "No order has been waiting for a confirmation for more than 3 working days."
    assert sentence(listed(not_yet=2, left_out=1), "ia-ov-left") == (
        "Niet in de lijst: 1 order die u hebt weggelaten en 2 orders die nog niet lang genoeg wachten.")


def test_a_very_long_list_is_cut_and_says_so():
    many = [order(f"{250000 + n}") for n in range(overview.MOST + 5)]
    html = listed(*many)
    assert len(rows(html)) == overview.MOST and rows(html)[-1][0] == str(250000 + overview.MOST - 1)
    assert sentence(html, "ia-ov-count") == f"{overview.MOST + 5} orders wachten al langer dan 3 werkdagen op een bevestiging."
    assert sentence(html, "ia-ov-cut") == (f"De eerste {overview.MOST} van {overview.MOST + 5} orders staan hier. "
                                           "Laat oude orders weg met de datum hieronder.")
    assert sentence(listed(*many, language="en"), "ia-ov-cut") == (f"The first {overview.MOST} of {overview.MOST + 5} orders are shown here. "
                                                                   "Leave out old orders with the date below.")
    assert sentence(listed(*many[:overview.MOST]), "ia-ov-cut") is None


# --- a line that is pressed opens: the reminder, to copy or to open in Outlook ---

def card(html: str) -> Node:
    [detail] = read(html).find("tr", "ia-ov-detail")
    return detail


def test_a_line_has_a_button_that_opens_it_and_so_has_the_row():
    html = listed(order(), order("250107"))
    first, second = read(html).find("tr", "ia-ov-row")
    assert (first.attrs["data-act"], first.attrs["data-po"]) == ("open", "250106") and second.attrs["data-po"] == "250107"
    assert (first.attrs["data-focus-after"], second.attrs["data-focus-after"]) == ("open:0", "open:1")      # a press on the line puts the focus on its button
    [button] = first.find("button", "ia-ov-open")
    assert (button.attrs["type"], button.attrs["data-act"], button.attrs["data-po"], button.attrs["aria-expanded"]) == ("button", "open", "250106", "false")
    assert button.attrs["aria-label"] == "Openen: inkooporder 250106" and "aria-controls" not in button.attrs and button.find("svg")
    assert not read(html).find("tr", "ia-ov-detail") and "ia-open" not in first.classes
    english = read(listed(order(), language="en")).find("button", "ia-ov-open")[0]
    assert english.attrs["aria-label"] == "Open: purchase order 250106"


def test_the_open_line_shows_the_reminder_in_dutch_to_copy_with_the_other_languages_to_choose():
    html = listed(order(), order("250107"), opened="250106")
    doc = read(html)
    first, second = doc.find("tr", "ia-ov-row")
    assert "ia-open" in first.classes and "ia-open" not in second.classes and [row[0] for row in rows(html)] == ["250106", "250107"]
    [button] = first.find("button", "ia-ov-open")
    detail = card(html)
    assert button.attrs["aria-expanded"] == "true" and button.attrs["aria-label"] == "Sluiten: inkooporder 250106"
    assert button.attrs["aria-controls"] == detail.attrs["id"] == "ov-open-detail-0"
    assert detail.find("td")[0].attrs["colspan"] == "6"
    mail = mail_of(order(), "nl")
    [text] = detail.find("pre", "ia-ov-text")
    assert text.raw() == mail.text and text.text().startswith("Geachte heer, mevrouw,") and "250106" in text.text() and "01-12-2026" in text.text()
    assert detail.find("span", "ia-ov-subject-text")[0].text() == mail.subject == "Orderbevestiging gevraagd voor inkooporder 250106"
    [group] = detail.find("div", "ia-ov-lang")
    assert group.attrs["role"] == "group" and group.attrs["aria-label"] == "Taal van het bericht"
    assert [(b.attrs["data-act"], b.attrs["data-lang"], b.text(), b.attrs["aria-pressed"]) for b in group.find("button")] == [
        ("lang", "nl", "Nederlands", "true"), ("lang", "en", "English", "false"), ("lang", "de", "Deutsch", "false")]
    copies = [(b.text(), b.attrs["data-copy"], b.attrs["data-label"]) for b in detail.find("button") if "data-copy" in b.attrs]
    assert copies == [("Onderwerp kopi\u00ebren", mail.subject, "het onderwerp"), ("Tekst kopi\u00ebren", mail.text, "de tekst")]
    [link] = detail.find("a", "ia-ov-mail")
    assert link.attrs["href"] == mail.mailto and link.text() == "Openen in Outlook" and mail.mailto.startswith("mailto:inkoop@example.com?subject=")
    presses = [(b.attrs["data-act"], b.attrs["data-po"], b.text()) for b in detail.find("button") if b.attrs.get("data-act") in ("asked", "not_needed")]
    assert presses == [("asked", "250106", "Ik heb deze verstuurd"), ("not_needed", "250106", "Geen bevestiging nodig")]
    assert not detail.find("p", "ia-ov-noaddress") and len(doc.find("tr", "ia-ov-detail")) == 1


def test_the_open_line_in_another_language_of_the_message_and_of_the_page():
    en = card(listed(order(), opened="250106", mail="en"))
    assert en.find("pre")[0].raw() == mail_of(order(), "en").text and en.find("pre")[0].text().startswith("Dear Sir or Madam,")
    assert [(b.attrs["data-lang"], b.attrs["aria-pressed"]) for b in en.find("button", "ia-ov-choice")] == [("nl", "false"), ("en", "true"), ("de", "false")]
    de = card(listed(order(), opened="250106", mail="de"))
    assert de.find("pre")[0].raw() == mail_of(order(), "de").text and de.find("pre")[0].text().startswith("Sehr geehrte Damen und Herren,")
    page_en = card(listed(order(), opened="250106", language="en"))                  # the page in English, the message still in Dutch
    assert page_en.find("pre")[0].raw() == mail_of(order(), "nl").text
    assert page_en.find("div", "ia-ov-lang")[0].attrs["aria-label"] == "Language of the message"
    assert [b.text() for b in page_en.find("button")] == ["Nederlands", "English", "Deutsch", "Copy the subject", "Copy the text",
                                                          "I have sent this", "No confirmation needed"]
    assert page_en.find("a", "ia-ov-mail")[0].text() == "Open in Outlook" and page_en.find("span", "ia-ov-label")[1].text() == "Subject"


def test_an_open_line_that_is_not_in_the_list_draws_no_detail_and_only_the_open_order_gets_its_message_made():
    asked = []

    def counting(order_, language):
        asked.append((order_.po_number, language))
        return mail_of(order_, language)

    result = OpenOrders([order(), order("250107"), order("250108")], 0, 0, 0)
    assert not read(overview.open_part(result, TODAY, 3, "nl", "250999", "nl", counting)).find("tr", "ia-ov-detail") and asked == []
    overview.open_part(result, TODAY, 3, "nl", "250107", "de", counting)
    assert asked == [("250107", "de")]
    assert not read(overview.open_part(result, TODAY, 3, "nl", None, "nl", counting)).find("tr", "ia-ov-detail")


class Long(NamedTuple):
    """A reminder as aid/unconfirmed.py will give one whose text is too long for a link of a Windows mail program (whole is False)."""
    subject: str
    text: str
    mailto: str | None
    language: str
    whole: bool = False


def test_a_text_too_long_for_the_link_keeps_its_link_says_that_it_is_to_be_copied_and_stands_on_the_page_to_copy():
    def long_mail(order_, language):
        made = mail_of(order_, language)
        return Long(made.subject, made.text + "\n" + "x" * 2000, f"mailto:{order_.address}?subject=Onderwerp", language)

    detail = card(overview.open_part(OpenOrders([order()], 0, 0, 0), TODAY, 3, "nl", "250106", "nl", long_mail))
    [said] = detail.find("p", "ia-ov-toolong")
    assert said.text() == "De tekst is te lang voor de koppeling. Kopieer hem hieronder en plak hem in de e-mail."
    assert "tone-attention" in said.classes and said.find("svg") and not detail.find("p", "ia-ov-noaddress")
    assert detail.find("a", "ia-ov-mail")[0].attrs["href"] == "mailto:inkoop@example.com?subject=Onderwerp"
    text = long_mail(order(), "nl").text
    assert detail.find("pre")[0].raw() == text and [b.attrs["data-copy"] for b in detail.find("button") if "data-copy" in b.attrs][-1] == text
    [shown] = detail.find("div", "ia-ov-card")
    assert [node.attrs.get("class", "").split()[0] for node in shown.parts if isinstance(node, Node)] == [
        "ia-ov-lang", "ia-ov-subject", "ia-ov-actions", "ia-ov-toolong", "ia-ov-text"]                  # the text stands under the buttons
    english = card(overview.open_part(OpenOrders([order()], 0, 0, 0), TODAY, 3, "en", "250106", "en", long_mail))
    assert english.find("p", "ia-ov-toolong")[0].text() == "The text is too long for the link. Copy it below and paste it into the e-mail."
    assert not card(listed(order(), opened="250106")).find("p", "ia-ov-toolong")                      # a reminder that has no such field counts as whole
    complete = card(overview.open_part(OpenOrders([order()], 0, 0, 0), TODAY, 3, "nl", "250106", "nl",
                                       lambda order_, language: Long(*mail_of(order_, language)[:4], whole=True)))
    assert not complete.find("p", "ia-ov-toolong") and complete.find("a", "ia-ov-mail")
    without = card(overview.open_part(OpenOrders([order(address=None)], 0, 0, 0), TODAY, 3, "nl", "250106", "nl",
                                      lambda order_, language: Long(*mail_of(order_, language)[:4])))
    assert not without.find("p", "ia-ov-toolong") and not without.find("a") and without.find("p", "ia-ov-noaddress")


def test_without_an_address_the_line_says_so_and_where_it_is_set_and_the_text_stays_to_copy():
    detail = card(listed(order(address=None), opened="250106"))
    assert not detail.find("a") and detail.find("pre") and [b.text() for b in detail.find("button") if "data-copy" in b.attrs]
    [said] = detail.find("p", "ia-ov-noaddress")
    assert said.text() == "Het e-mailadres van deze leverancier is niet bekend. U stelt het in bij Instellingen, onder Leveranciers."
    assert "tone-attention" in said.classes and said.find("svg")
    said = card(listed(order(address="not an address"), opened="250106")).find("p", "ia-ov-noaddress")[0]
    assert said.text() == "Het e-mailadres van deze leverancier (not an address) is niet bruikbaar. U verbetert het bij Instellingen, onder Leveranciers."
    said = card(listed(order(supplier=None, address=None), opened="250106")).find("p", "ia-ov-noaddress")[0]
    assert said.text() == "De leverancier van deze order is niet bekend, dus ook zijn e-mailadres niet. U kopieert de tekst en verstuurt hem zelf."
    said = card(listed(order(address=None), opened="250106", language="en")).find("p", "ia-ov-noaddress")[0]
    assert said.text() == "The e-mail address of this supplier is not known. Set it under Settings, Suppliers."
    said = card(listed(order(address="not an address"), opened="250106", language="en")).find("p", "ia-ov-noaddress")[0]
    assert said.text() == "The e-mail address of this supplier (not an address) cannot be used. Correct it under Settings, Suppliers."
    said = card(listed(order(supplier=None, address=None), opened="250106", language="en")).find("p", "ia-ov-noaddress")[0]
    assert said.text() == "The supplier of this order is not known, so neither is its e-mail address. Copy the text and send it yourself."


def test_what_the_buyer_left_out_stands_in_a_fold_with_a_way_back_for_each_line():
    noted = (order("250111", "S07", waited=22, first=None), order("250112", None, date(2026, 12, 8), 10, date(2026, 12, 21), None))
    html = listed(order(), left_out=3, noted=noted)
    [fold] = read(html).find("details")
    assert fold.attrs["data-fold"] == "open-left" and fold.find("summary")[0].text() == "Door u weggelaten (2)" and "open" not in fold.attrs
    assert [[cell.text() for cell in row.find("td")] for row in fold.find("tr", "ia-ov-noted")] == [
        ["250111", "S07", "01-12-2026", "Weer tonen"], ["250112", "onbekend", "08-12-2026", "Weer tonen"]]
    assert [(b.attrs["data-act"], b.attrs["data-po"], b.attrs["type"]) for b in fold.find("button") if "data-act" in b.attrs] == [
        ("back", "250111", "button"), ("back", "250112", "button")]
    assert [b.attrs["data-copy"] for b in fold.find("button", "ia-copy")] == ["250111", "250112"]
    assert sentence(html, "ia-ov-left") == "Niet in de lijst: 3 orders die u hebt weggelaten."
    assert not read(listed(order(), left_out=2)).find("details")
    english = read(listed(order(), left_out=1, noted=noted[:1], language="en")).find("details")[0]
    assert english.find("summary")[0].text() == "Left out by you (1)" and english.find("tr", "ia-ov-noted")[0].find("button")[1].text() == "Show again"
    assert [row.find("td")[0].text() for row in read(listed(left_out=2, noted=noted)).find("tr", "ia-ov-noted")] == ["250111", "250112"]


def test_everything_that_comes_from_a_document_is_escaped_in_an_open_line_and_in_the_fold_too():
    nasty = order(NASTY, BOLD, address='"><i> x@example.com')                                      # a space: no address the settings accept
    html = listed(nasty, opened=NASTY, noted=(order('<i>"1', "<b>y</b>"),), left_out=1)
    doc = read(html)
    assert not ({"b", "i"} & doc.all_tags) and BOLD not in html and "<i>" not in html and "<b>y</b>" not in html
    detail = card(html)
    mail = mail_of(nasty, "nl")
    assert detail.find("pre")[0].raw() == mail.text and NASTY in mail.text
    assert [b.attrs["data-copy"] for b in detail.find("button") if "data-copy" in b.attrs] == [mail.subject, mail.text]
    assert detail.find("p", "ia-ov-noaddress")[0].text().startswith('Het e-mailadres van deze leverancier ("><i> x@example.com) is niet bruikbaar.')
    [asked, not_needed] = [b for b in detail.find("button") if b.attrs.get("data-act") in ("asked", "not_needed")]
    assert asked.attrs["data-po"] == not_needed.attrs["data-po"] == NASTY and set(asked.attrs) == {"type", "class", "data-act", "data-po", "data-focus-after"}
    refused = listed(order(NASTY, BOLD, address='"><i>@example.com'), opened=NASTY)                  # marks of HTML: no address for a link either
    assert not card(refused).find("a", "ia-ov-mail") and "<i>@" not in refused
    odd = order(NASTY, BOLD, address="inkoop+orders@example.com")                                      # an address with marks: percent-encoded in the link
    link = card(listed(odd, opened=NASTY)).find("a", "ia-ov-mail")[0]
    assert link.attrs["href"] == mail_of(odd, "nl").mailto and link.attrs["href"].startswith("mailto:inkoop%2Borders@example.com?subject=")
    assert "&amp;body=" in listed(odd, opened=NASTY)
    [row] = read(html).find("tr", "ia-ov-noted")
    assert row.find("td")[0].find("button")[0].attrs["data-copy"] == '<i>"1' and row.find("td")[1].text() == "<b>y</b>"
    assert row.find("button")[-1].attrs["data-po"] == '<i>"1'


# --- the label of the tab ---

def test_the_label_of_the_tab_counts_the_orders_that_wait_and_has_no_number_while_it_is_not_known_or_nothing_waits():
    assert [overview.label("nl", count) for count in (None, 0, 1, 4, 300)] == ["Overzicht", "Overzicht", "Overzicht (1)", "Overzicht (4)", "Overzicht (300)"]
    assert [overview.label("en", count) for count in (None, 0, 4)] == ["Overview", "Overview", "Overview (4)"]


# --- the day that the buyer types ---

def test_a_day_typed_by_the_buyer_is_read_in_the_forms_of_the_page_and_nothing_else_is_a_day():
    for text in ("22-12-2026", "22.12.2026", "22/12/2026", "2026-12-22", " 22-12-2026 ", "22-12-2026\n", "22-12-2026\t"):
        assert overview.parse_day(text) == date(2026, 12, 22), text
    assert overview.parse_day("1-2-2026") == date(2026, 2, 1) and overview.parse_day("29-02-2028") == date(2028, 2, 29)
    for text in ("", " ", None, "x", "31-02-2026", "29-02-2027", "2026-13-01", "22-12-26", "22 december 2026", "22-12-2026 08:00", "0-1-2026", "22-12-202",
                 "22-12-20261", "22--12-2026", "\u0662\u0662-\u0661\u0662-\u0662\u0660\u0662\u0666", "2026/12/22", "12-22-2026"):
        assert overview.parse_day(text) is None, text


# --- the orders that changed after their confirmation ---

def test_an_order_whose_day_of_sending_is_unknown_says_so_and_no_days_of_waiting():
    export = order("2600001", waited=15, sent=date(2026, 12, 1), first=date(2027, 1, 15))._replace(sent_by="filed")
    html = listed(order(), export)
    assert rows(html)[1][2:4] == ["onbekend (ingelezen op 01-12-2026)", "onbekend"]
    assert sentence(html, "ia-ov-count") == ("1 order wacht al langer dan 3 werkdagen op een bevestiging. "
                                             "Van 1 order zonder bevestiging is niet bekend wanneer hij is verstuurd.")
    assert sentence(listed(export, export._replace(po_number="2600002")), "ia-ov-count") == (
        "Van 2 orders zonder bevestiging is niet bekend wanneer ze zijn verstuurd.")
    english = listed(export, language="en")
    assert rows(english)[0][2:4] == ["unknown (read on 01-12-2026)", "unknown"]
    assert sentence(english, "ia-ov-count") == "1 order without a confirmation has no known day of sending."
    noted = listed(order(), noted=(export,))
    assert "onbekend (ingelezen op 01-12-2026)" in noted


def test_a_changed_order_has_a_line_with_the_confirmation_the_change_and_what_changed():
    html = changed(change(), change("250104", "S08", date(2026, 11, 6), 3, date(2026, 11, 25), [
        LineChange("1", "KM-0301", "price", "10.00", "10.50", "1"), LineChange("2", None, "line_added", None, "4 pc, 8.00")]))
    assert rows(html) == [["250103", "S07", "05-11-2026", "20-11-2026 versie 2", "1 wijziging"],
                          ["250104", "S08", "06-11-2026", "25-11-2026 versie 3", "2 wijzigingen"]]
    assert heads(html) == ["Order", "Leverancier", "Bevestigd op", "Veranderd op", "Wijzigingen"]
    assert read(html).find("h2")[0].text() == "Orders die na hun bevestiging veranderden"
    assert sentence(html, "ia-ov-count") == "2 orders zijn veranderd nadat de leverancier ze bevestigde."
    html = changed(change(), language="en")
    assert rows(html) == [["250103", "S07", "05-11-2026", "20-11-2026 version 2", "1 change"]]
    assert heads(html) == ["Order", "Supplier", "Confirmed on", "Changed on", "Changes"]
    assert sentence(html, "ia-ov-count") == "1 order changed after the supplier confirmed it."
    assert read(html).find("h2")[0].text() == "Orders that changed after their confirmation"


def test_a_changed_order_whose_confirmation_came_after_the_newest_print_says_which_version_it_was_for():
    older = change()._replace(older=True, compared_day=date(2026, 11, 24))
    assert rows(changed(older)) == [["250103", "S07", "24-11-2026 versie 1", "20-11-2026 versie 2", "1 wijziging"]]
    lead = lambda html: read(html).find("p", "ia-ov-lead")[0].text()
    assert lead(changed(older, opened="250103")) == "De bevestiging was voor versie 1; nu geldt versie 2 van 20-11-2026:"
    assert lead(changed(older, opened="250103", language="en")) == "The confirmation was for version 1; version 2 of 20-11-2026 holds now:"
    assert lead(changed(older._replace(export=True), opened="250103")) == (
        "De bevestiging was voor versie 1; de export van 20-11-2026 wijkt daarvan af:")


def test_the_number_of_a_changed_order_is_copied_with_one_press_too():
    [button] = read(changed(change())).find("button", "ia-copy")
    assert (button.attrs["data-copy"], button.attrs["aria-label"]) == ("250103", "Kopieer 250103, inkoopordernummer")


def test_the_count_of_changed_orders_is_a_sentence_and_the_sentence_under_it_comes_only_with_something_to_say():
    assert sentence(changed(change()), "ia-ov-count") == "1 order is veranderd nadat de leverancier hem bevestigde."
    assert sentence(changed(change()), "ia-ov-left") is None
    assert sentence(changed(change(), seen=1), "ia-ov-left") == "Niet in de lijst: 1 order waarvan u de wijziging hebt gezien."
    assert sentence(changed(change(), seen=3, skipped=2), "ia-ov-left") == (
        "Niet in de lijst: 3 orders waarvan u de wijziging hebt gezien en 2 mappen of bestanden die niet konden worden gelezen.")
    assert sentence(changed(change(), seen=3, skipped=1, language="en"), "ia-ov-left") == (
        "Not in the list: 3 orders whose change you have seen and 1 folder or file that could not be read.")


TWO = [LineChange("2", "KM-0302", "quantity", "4", "6"), LineChange("1", "KM-0301", "price", "10.00", "10.50", "1"),
       LineChange("3", None, "line_added", None, "4 pc, 8.00")]


def test_a_changed_line_has_a_button_that_opens_it_too():
    first, second = read(changed(change(), change("250104"))).find("tr", "ia-ov-row")
    assert (first.attrs["data-act"], first.attrs["data-po"]) == ("open", "250103") and second.attrs["data-po"] == "250104"
    [button] = first.find("button", "ia-ov-open")
    assert (button.attrs["data-act"], button.attrs["data-po"], button.attrs["aria-expanded"]) == ("open", "250103", "false")
    assert button.attrs["aria-label"] == "Openen: inkooporder 250103" and "aria-controls" not in button.attrs
    assert [row[0] for row in rows(changed(change(), change("250104")))] == ["250103", "250104"]


def test_the_open_changed_line_says_each_change_in_one_plain_sentence_and_has_the_text_that_asks_for_a_new_confirmation():
    ordered = change("250104", "S07", changes=TWO)
    html = changed(change(), ordered, opened="250104")
    doc = read(html)
    first, second = doc.find("tr", "ia-ov-row")
    assert "ia-open" in second.classes and "ia-open" not in first.classes
    [button] = second.find("button", "ia-ov-open")
    detail = card(html)
    assert button.attrs["aria-expanded"] == "true" and button.attrs["aria-controls"] == detail.attrs["id"] == "ov-changed-detail-1"
    assert detail.find("td")[0].attrs["colspan"] == "6" and len(doc.find("tr", "ia-ov-detail")) == 1
    assert detail.find("p", "ia-ov-lead")[0].text() == "Sinds uw bevestiging is veranderd (versie 2 van 20-11-2026):"
    sentences = [li.text() for li in detail.find("li")]
    assert len(sentences) == 3 and sentences[0] == "Regel 2 (KM-0302): de hoeveelheid is gewijzigd van 4 naar 6."
    assert sentences == bullets(change_mail(ordered, "nl"))                      # the sentences of the page are those of the e-mail, in Dutch
    mail = change_mail(ordered, "nl")
    assert detail.find("pre")[0].raw() == mail.text and detail.find("span", "ia-ov-subject-text")[0].text() == mail.subject
    assert [(b.text(), b.attrs["data-copy"]) for b in detail.find("button") if "data-copy" in b.attrs] == [
        ("Onderwerp kopi\u00ebren", mail.subject), ("Tekst kopi\u00ebren", mail.text)]
    assert detail.find("a", "ia-ov-mail")[0].attrs["href"] == mail.mailto and detail.find("a", "ia-ov-mail")[0].text() == "Openen in Outlook"
    chosen = [(b.attrs["data-lang"], b.attrs["aria-pressed"]) for b in detail.find("button", "ia-ov-choice")]
    assert chosen == [("nl", "true"), ("en", "false"), ("de", "false")]
    presses = [(b.attrs["data-act"], b.attrs["data-po"], b.attrs["data-key"], b.text()) for b in detail.find("button") if b.attrs.get("data-act") == "seen"]
    assert presses == [("seen", "250104", "2:sha-of-the-print", "Gezien")]
    assert not [b for b in detail.find("button") if b.attrs.get("data-act") in ("asked", "not_needed")]


def test_the_open_changed_line_in_english_and_in_the_other_languages_of_the_message():
    ordered = change("250104", "S07", changes=TWO)
    detail = card(changed(ordered, opened="250104", language="en"))
    assert detail.find("p", "ia-ov-lead")[0].text() == "Changed since that confirmation (version 2 of 20-11-2026):"
    assert [li.text() for li in detail.find("li")] == bullets(change_mail(ordered, "en"))
    assert detail.find("li")[0].text() == "Line 2 (KM-0302): the quantity has changed from 4 to 6."
    assert detail.find("pre")[0].raw() == change_mail(ordered, "nl").text                          # the message stays in Dutch until the buyer chooses
    assert [b.text() for b in detail.find("button", "ia-ov-button")] == ["Copy the subject", "Copy the text", "Seen"]
    assert detail.find("a", "ia-ov-mail")[0].text() == "Open in Outlook"
    german = card(changed(ordered, opened="250104", mail="de"))
    assert german.find("pre")[0].raw() == change_mail(ordered, "de").text and [li.text() for li in german.find("li")] == bullets(change_mail(ordered, "nl"))
    chosen = [(b.attrs["data-lang"], b.attrs["aria-pressed"]) for b in german.find("button", "ia-ov-choice")]
    assert chosen == [("nl", "false"), ("en", "false"), ("de", "true")]


def test_a_changed_order_without_an_address_says_so_and_a_text_too_long_for_the_link_says_so_as_well():
    ordered = change("250104", "S07", address=None)
    detail = card(changed(ordered, opened="250104"))
    assert not detail.find("a") and detail.find("pre")
    assert detail.find("p", "ia-ov-noaddress")[0].text().startswith("Het e-mailadres van deze leverancier is niet bekend.")

    def long_mail(order_, language):
        made = change_mail(order_, language)
        return Long(made.subject, made.text, "mailto:inkoop@example.com?subject=x", language)

    detail = card(overview.changed_part(ChangedOrders([change("250104")], 0, 0), "nl", "250104", "nl", long_mail))
    assert detail.find("p", "ia-ov-toolong")[0].text() == "De tekst is te lang voor de koppeling. Kopieer hem hieronder en plak hem in de e-mail."
    assert detail.find("a", "ia-ov-mail") and detail.find("pre")


def test_an_order_as_an_export_shows_it_names_the_export_and_not_a_version():
    seen = change()._replace(export=True)
    html = changed(seen, opened="250103", noted=(seen._replace(po_number="250111"),), seen=1)
    assert card(html).find("p", "ia-ov-lead")[0].text() == "Sinds uw bevestiging is veranderd (export van 20-11-2026):"
    assert rows(html)[0][3] == "20-11-2026 export" and "versie" not in html
    english = changed(seen, opened="250103", language="en")
    assert card(english).find("p", "ia-ov-lead")[0].text() == "Changed since that confirmation (export of 20-11-2026):"


def test_an_order_with_only_lines_gone_from_the_export_is_something_to_look_at_and_has_no_message():
    gone = change(changes=[LineChange("3", "KM-0303", "line_gone", "2 pc", None)])._replace(export=True)
    detail = card(changed(gone, opened="250103"))
    assert detail.find("li")[0].text() == "Regel 3 (KM-0303) staat niet meer in de export (geleverd of vervallen)."
    assert not detail.find("pre") and not detail.find("a") and not detail.find("p", "ia-ov-noaddress")
    assert detail.find("p", "ia-ov-nothing")[0].text() == "Voor de leverancier is er geen bericht. Kijk of de regel geleverd of vervallen is."
    assert [button.attrs["data-act"] for button in detail.find("button")] == ["seen"]


def test_only_the_open_changed_order_gets_its_message_made_and_an_order_that_is_not_listed_opens_nothing():
    asked = []

    def counting(order_, language):
        asked.append((order_.po_number, language))
        return change_mail(order_, language)

    result = ChangedOrders([change(), change("250104"), change("250105")], 0, 0)
    assert not read(overview.changed_part(result, "nl", "250999", "nl", counting)).find("tr", "ia-ov-detail") and asked == []
    overview.changed_part(result, "nl", "250104", "en", counting)
    assert asked == [("250104", "en")]


def test_the_orders_whose_change_the_buyer_has_seen_stand_in_a_fold_with_a_way_back_for_each_line():
    noted = (change("250111", "S07", date(2026, 11, 5), 3, date(2026, 11, 25)), change("250112", None, date(2026, 11, 6), 2, date(2026, 11, 21)))
    html = changed(change(), seen=2, noted=noted)
    [fold] = read(html).find("details")
    assert fold.attrs["data-fold"] == "changed-seen" and fold.find("summary")[0].text() == "Gezien (2)" and "open" not in fold.attrs
    assert [[cell.text() for cell in row.find("td")] for row in fold.find("tr", "ia-ov-noted")] == [
        ["250111", "S07", "25-11-2026 versie 3", "Weer tonen"], ["250112", "onbekend", "21-11-2026 versie 2", "Weer tonen"]]
    assert [(b.attrs["data-act"], b.attrs["data-po"]) for b in fold.find("button") if "data-act" in b.attrs] == [("back", "250111"), ("back", "250112")]
    assert sentence(html, "ia-ov-left") == "Niet in de lijst: 2 orders waarvan u de wijziging hebt gezien."
    assert not read(changed(change(), seen=1)).find("details")
    english = read(changed(change(), seen=1, noted=noted[:1], language="en")).find("details")[0]
    assert english.find("summary")[0].text() == "Seen (1)" and english.find("tr", "ia-ov-noted")[0].find("button")[1].text() == "Show again"
    assert [row.find("td")[0].text() for row in read(changed(seen=2, noted=noted)).find("tr", "ia-ov-noted")] == ["250111", "250112"]


def test_everything_that_comes_from_a_document_is_escaped_in_an_open_changed_line_and_in_the_fold_too():
    made = [LineChange("1", "<i>KM</i>", "quantity", '"4"', "<b>6</b>"), LineChange('<u>"2', None, "line_removed", "<s>x</s>", None)]
    nasty = change(NASTY, BOLD, changes=made, address='"><i> x@example.com')
    html = changed(nasty, opened=NASTY, noted=(change('<i>"1', "<b>y</b>"),), seen=1)
    doc = read(html)
    assert not ({"b", "i", "u", "s"} & doc.all_tags) and BOLD not in html and "<i>" not in html
    detail = card(html)
    mail = change_mail(nasty, "nl")
    assert [li.text() for li in detail.find("li")] == bullets(mail) and "<i>KM</i>" in detail.find("li")[0].text() and '"4"' in detail.find("li")[0].text()
    assert detail.find("pre")[0].raw() == mail.text and NASTY in mail.text
    seen = [b for b in detail.find("button") if b.attrs.get("data-act") == "seen"][0]
    assert seen.attrs["data-po"] == NASTY and seen.attrs["data-key"] == "2:sha-of-the-print" and set(seen.attrs) == {
        "type", "class", "data-act", "data-po", "data-key", "data-focus-after"}
    assert detail.find("p", "ia-ov-noaddress")[0].text().startswith('Het e-mailadres van deze leverancier ("><i> x@example.com) is niet bruikbaar.')
    [row] = read(html).find("tr", "ia-ov-noted")
    assert row.find("td")[1].text() == "<b>y</b>" and row.find("button")[-1].attrs["data-po"] == '<i>"1'


def test_no_changed_order_is_one_quiet_line():
    html = changed()
    assert sentence(html, "ia-ov-count") == "Geen bevestigde order is daarna veranderd."
    assert not read(html).find("table") and not read(html).find("button")
    assert sentence(changed(language="en"), "ia-ov-count") == "No confirmed order has changed since."
    assert sentence(changed(seen=2), "ia-ov-left") == "Niet in de lijst: 2 orders waarvan u de wijziging hebt gezien."


def test_the_supplier_of_a_changed_order_the_store_does_not_know_is_said_so():
    assert rows(changed(change(supplier=None)))[0][1] == "onbekend"


def test_a_part_that_is_not_read_yet_has_its_title_and_one_line_and_one_that_failed_has_its_title_and_one_line():
    for part, title in (("open", "Orders zonder bevestiging"), ("changed", "Orders die na hun bevestiging veranderden")):
        doc = read(overview.loading_part(part, "nl"))
        assert doc.find("h2")[0].text() == title and [p.text() for p in doc.find("p")] == ["Even geduld, de lijst wordt gelezen."]
        doc = read(overview.failed_part(part, "nl", OSError("C:\\secret")))
        assert doc.find("h2")[0].text() == title and [p.text() for p in doc.find("p")] == [
            "Dit deel kon niet worden gelezen (OSError). De rest van het overzicht staat er gewoon."]
        assert "tone-problem" in doc.find("p")[0].classes and doc.find("svg") and "secret" not in overview.failed_part(part, "nl", OSError("C:\\secret"))
    assert [p.text() for p in read(overview.failed_part("open", "en", KeyError("x"))).find("p")] == [
        "This part could not be read (KeyError). The rest of the overview is as it was."]
    assert [p.text() for p in read(overview.loading_part("changed", "en")).find("p")] == ["One moment, the list is being read."]


# --- what comes from a document or a file is escaped ---

NASTY = '25"0106<i>'
BOLD = "<b>x</b>"


def test_everything_that_comes_from_a_document_is_escaped_in_the_orders_without_a_confirmation():
    html = listed(order(NASTY, BOLD, address='a"b@example.com'), order("250107", "S\u00e9 & {{x}} ${1+1} `t`"))
    doc = read(html)
    assert not ({"b", "i"} & doc.all_tags) and BOLD not in html and "<i>" not in html and NASTY not in html
    assert rows(html)[0][:2] == [NASTY, BOLD] and rows(html)[1][1] == "S\u00e9 & {{x}} ${1+1} `t`"
    [first, second] = doc.find("button", "ia-copy")
    assert first.attrs["data-copy"] == NASTY and NASTY in first.attrs["aria-label"] and second.attrs["data-copy"] == "250107"
    assert set(first.attrs) == {"type", "class", "data-copy", "aria-label"}              # a quote did not end an attribute


def test_everything_that_comes_from_a_document_is_escaped_in_the_changed_orders():
    html = changed(change(NASTY, BOLD))
    doc = read(html)
    assert not ({"b", "i"} & doc.all_tags) and BOLD not in html and "<i>" not in html and NASTY not in html
    assert rows(html)[0][:2] == [NASTY, BOLD]
    [button] = doc.find("button", "ia-copy")
    assert button.attrs["data-copy"] == NASTY and set(button.attrs) == {"type", "class", "data-copy", "aria-label"}


# --- the words ---

def test_the_words_of_the_tab_are_in_both_languages_with_the_same_places_to_fill_and_no_dash():
    nl = {key for key in NL if key.startswith("overview_")}
    assert nl and nl == {key for key in EN if key.startswith("overview_")}
    for key in nl:
        assert sorted(re.findall(r"\{(\w+)\}", NL[key])) == sorted(re.findall(r"\{(\w+)\}", EN[key])), key
        assert NL[key] and EN[key] and "\u2014" not in NL[key] + EN[key] and "\u2013" not in NL[key] + EN[key], key


# --- the style rules ---

def test_the_style_rules_of_the_tab_keep_the_bans_of_the_page_css_and_name_every_class_the_html_uses():
    css = look.OVERVIEW_CSS
    assert css.strip() and css in look.PAGE_CSS
    for banned in ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http", "url(", "rgb(", "rgba(", "@import", "anywhere"):
        assert banned not in css, banned
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b(?![-\w])", re.sub(r"#[a-z][\w-]*", "", css))
    for name, value in re.findall(r"(color|background|border-color|box-shadow|background-color)\s*:\s*([^;]+);", css):
        assert value.strip() in ("none", "transparent", "inherit", "currentColor") or "var(--ia-" in value, (name, value)
    assert not re.findall(r"border-radius:\s*(?!var\()\S", css)
    noted = (order("250111"),)
    drawn = listed(order(asked=date(2026, 12, 22)), order("250107", first=date(2026, 12, 21)), skipped=1, left_out=1, noted=noted, opened="250106")
    drawn += changed(change(), skipped=1, opened="250103", seen=1, noted=(change("250111"),)) + overview.failed_part("open", "nl", OSError())
    drawn += overview.loading_part("open", "nl")
    used = set()
    for found in re.findall(r'class="([^"]*)"', drawn):
        used |= {name for name in found.split() if name.startswith("ia-ov")}
    assert used and {"ia-ov-card", "ia-ov-text", "ia-ov-fold", "ia-ov-noted", "ia-ov-detail", "ia-ov-lead", "ia-ov-changes"} <= used
    hooks = {"ia-ov-due", "ia-ov-mail", "ia-ov-noted"}                          # marks of the cells and lines that the tests and the script find them by
    assert [name for name in sorted(used - hooks) if "." + name not in css] == []


def test_a_delivery_after_days_on_which_nobody_works_is_near_sooner():
    """The first delivery is in the attention tone when at most SOON working days are left; the days off of the settings are no working days."""
    first = TODAY + timedelta(days=9)                                                           # seven working days from a Tuesday
    result = OpenOrders([order(first=first)], 0, 0, 0)
    assert "tone-attention" not in overview.open_part(result, TODAY, 3, "nl")
    off = {date(2026, 12, 25), date(2026, 12, 28)}
    assert "tone-attention" in overview.open_part(result, TODAY, 3, "nl", off=off)


def test_the_word_beside_a_delivery_that_is_near_or_past_does_not_move_its_date_off_the_line_of_the_row():
    [rule] = re.findall(r"(?m)^\.ia-ov-tag \{([^}]*)\}", look.OVERVIEW_CSS)
    assert "vertical-align: top;" in rule                                        # an inline flex box takes its icon as its baseline without it
