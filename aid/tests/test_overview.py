"""Tests of the tab "Overzicht" as HTML text (aid/review/overview.py, its strings in aid/review/i18n.py): the lines of the two views of
purchase orders, the sentences above and under them, the switch, the panel beside the table, and that everything that comes from a document
or a file is escaped. No page library and no browser: the HTML is read as a browser reads it, by a small parser, and the words are written
out here in both languages."""
import re
from datetime import date, timedelta
from html.parser import HTMLParser
from typing import NamedTuple

from aid.changed_orders import ChangedOrder, ChangedOrders, LineChange, update_request
from aid.order_reads import Named
from aid.review import look, overview
from aid.review.i18n import STRINGS
from aid.tests.conftest import SETTINGS
from aid.tests.css_rules import blocks, check_bans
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


def words(node: Node) -> str:
    """The text of an element as the buyer sees it: the parts beside each other with a space, without what only a screen reader reads. A day
    that is kept on one line (ia-nowrap) is a part of its sentence."""
    parts = [part if isinstance(part, str) else part.raw() if "ia-nowrap" in part.classes else f" {words(part)} "
             for part in node.parts if isinstance(part, str) or "ia-sr" not in part.classes]
    return " ".join("".join(parts).split())


def rows(html: str) -> list[list[str]]:
    """The text of each cell of each line of the list."""
    return [[words(cell) for cell in row.find("td")] for row in read(html).find("tr", "ia-ov-row")]


def heads(html: str) -> list[str]:
    """The titles of the columns of the first table."""
    return [head.text() for head in read(html).find("table")[0].find("th")]


def side(html: str, cls: str, which: str = "is-list") -> str | None:
    """The line under the title on one side of the switch: what counts the orders in the list, or what is said of the others."""
    [found] = [node for node in read(html).find("p", cls) if which in node.classes]
    return found.text() or None


def shows(html: str) -> list[tuple[str, str]]:
    """The two sides of the switch above a table, as (which side, its words and its number)."""
    [switch] = [node for node in read(html).find("div", "lists-shows") if "ia-ov-lang" not in node.classes]
    return [(button.attrs["data-show"], button.text()) for button in switch.find("button")]


def foot(html: str) -> list[str]:
    """The lines under the table."""
    return [line.text() for box in read(html).find("div", "ia-ov-foot") for line in box.find("p")]


def tables(html: str) -> list[tuple[str, list[list[str]]]]:
    """The tables, as (the side of the switch, the text of the cells of each line)."""
    return [(frame.classes[-1], [[words(cell) for cell in row.find("td")] for row in frame.find("tr") if row.find("td")])
            for frame in read(html).find("div", "ia-ov-frame")]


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
    assert heads(html) == ["Inkooporder", "Leverancier", "Verstuurd op", "Wacht", "Eerste levering"]
    assert read(html).find("h2")[0].text() == "Zonder bevestiging"
    html = listed(order(), order("250107", "S08", date(2026, 12, 8), 1, None, None), language="en")
    assert rows(html) == [["250106", "S07", "01-12-2026", "15 working days", "20-12-2026 passed"],
                          ["250107", "S08", "08-12-2026", "1 working day", "unknown"]]
    assert heads(html) == ["Purchase order", "Supplier", "Sent on", "Waiting", "First delivery"]
    assert read(html).find("h2")[0].text() == "Without a confirmation"


def test_a_supplier_the_store_does_not_know_is_said_so():
    assert rows(listed(order(supplier=None))) == [["250106", "onbekend", "01-12-2026", "15 werkdagen", "20-12-2026 verstreken"]]
    assert rows(listed(order(supplier=None), language="en"))[0][1] == "unknown"


def test_the_number_has_an_icon_beside_it_that_copies_it_with_one_press():
    [button] = read(listed(order())).find("button", "ia-enter-copy")
    assert set(button.attrs) == {"type", "class", "data-copy"} and (button.attrs["type"], button.attrs["data-copy"]) == ("button", "250106")
    assert button.text() == button.find("span", "ia-sr")[0].text() == "Kopieer 250106, inkoopordernummer" and len(button.find("svg")) == 2
    [button] = read(listed(order(), language="en")).find("button", "ia-enter-copy")
    assert button.text() == "Copy 250106, purchase order number"


def test_the_delivery_is_in_the_attention_tone_when_it_is_past_or_within_five_working_days_and_says_so_in_words():
    days = [date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 29), date(2026, 12, 30), date(2027, 1, 15), None]
    html = listed(*[order(f"2501{n:02d}", first=day) for n, day in enumerate(days)])
    cells = [row.find("td", "ia-ov-due")[0] for row in read(html).find("tr", "ia-ov-row")]
    assert [("tone-attention" in cell.classes, words(cell)) for cell in cells] == [
        (True, "21-12-2026 verstreken"), (True, "22-12-2026 binnen 5 werkdagen"), (True, "29-12-2026 binnen 5 werkdagen"),
        (False, "30-12-2026"), (False, "15-01-2027"), (False, "onbekend")]
    english = listed(*[order(f"2501{n:02d}", first=day) for n, day in enumerate(days[:3])], language="en")
    cells = [row.find("td", "ia-ov-due")[0] for row in read(english).find("tr", "ia-ov-row")]
    assert [words(cell) for cell in cells] == ["21-12-2026 passed", "22-12-2026 within 5 working days", "29-12-2026 within 5 working days"]


def test_the_lines_come_in_the_order_the_module_gives():
    html = listed(order("250199", waited=4), order("250101", waited=20), order("250150", waited=9))
    assert [row[0] for row in rows(html)] == ["250199", "250101", "250150"]


def test_a_reminder_that_was_noted_stands_under_the_supplier():
    html = listed(order(asked=date(2026, 12, 22)), order("250107"))
    assert [row[1] for row in rows(html)] == ["S07 herinnerd op 22-12-2026", "S07"]
    assert '<small>herinnerd op <span class="ia-nowrap">22-12-2026</span></small>' in html                   # a narrow column does not break the day
    assert [row[1] for row in rows(listed(order(asked=date(2026, 12, 22)), language="en"))] == ["S07 reminded on 22-12-2026"]


def test_an_order_that_another_document_names_says_where_and_has_no_reminder():
    orders = [order()._replace(named=Named("case", "250105", date(2026, 12, 2))), order("250107")._replace(named=Named("waiting")),
              order("250108", asked=date(2026, 12, 3))._replace(named=Named("looked")), order("250109")]
    assert [row[1] for row in rows(listed(*orders))] == [
        "S07 staat op het document van zaak 250105 (02-12-2026)", "S07 het document wacht bij Beoordelen",
        "S07 stond op een document dat u zelf hebt bekeken, herinnerd op 03-12-2026", "S07"]
    assert [row[1] for row in rows(listed(*orders, language="en"))][:2] == [
        "S07 named on the document of case 250105 (02-12-2026)", "S07 the document waits at Review"]
    asked_for = []

    def counting(order_, language):
        asked_for.append(order_.po_number)
        return mail_of(order_, language)

    for number, why in (("250106", "het document van zaak 250105 (02-12-2026) noemt deze order"),
                        ("250107", "een document dat bij Beoordelen onder Zonder inkooporder wacht, noemt deze order"),
                        ("250108", "een document dat u zelf hebt bekeken, noemt deze order")):
        html = overview.open_part(OpenOrders(orders, 0, 0, 0), TODAY, 3, "nl", number, "nl", counting)
        detail = card(html)
        assert why in detail.text() and "Er is geen herinnering" in detail.text() and "Geen bevestiging nodig" in detail.text()
        assert detail.find("h3")[0].text() == f"Inkooporder {number}"                                   # no "Herinnering voor"
        assert [button.attrs.get("data-act") for button in detail.find("button")] == ["open", "not_needed"]
    assert asked_for == []                                                          # no e-mail is made for such an order


def test_one_sentence_above_the_list_counts_the_orders_and_the_row_of_the_view_gets_the_same_number():
    assert side(listed(order()), "ia-ov-count") == "1 order wacht langer dan 3 werkdagen."
    assert side(listed(order(), order("250107"), wait=1), "ia-ov-count") == "2 orders wachten langer dan 1 werkdag."
    assert side(listed(order(), language="en"), "ia-ov-count") == "1 order has been waiting for more than 3 working days."
    assert side(listed(order(), order("250107"), wait=1, language="en"), "ia-ov-count") == "2 orders have been waiting for more than 1 working day."
    [part] = read(listed(order(), order("250107"), wait=1)).find("div", "ia-ov")
    assert (part.attrs["data-part"], part.attrs["data-count"], part.attrs["data-about"]) == ("open", "2", "Langer dan 1 werkdag")
    [part] = read(listed(wait=5, language="en")).find("div", "ia-ov")
    assert (part.attrs["data-count"], part.attrs["data-about"]) == ("0", "More than 5 working days")
    assert overview.about_wait("nl", 3) == "Langer dan 3 werkdagen"


def test_the_switch_above_the_table_counts_what_is_in_the_list_and_what_the_buyer_left_out_and_leads_to_the_old_orders():
    html = listed(order(), order("250107"), left_out=4)
    assert shows(html) == [("list", "In de lijst 2"), ("left", "Weggelaten 4")]
    [switch] = [node for node in read(html).find("div", "lists-shows")]
    assert (switch.attrs["role"], switch.attrs["aria-label"]) == ("group", "Welke orders")
    assert [button.attrs["aria-pressed"] for button in switch.find("button")] == ["true", "false"]
    [old] = [button for button in read(html).find("button") if "data-day" in button.attrs]              # the way to the day before which all is left out
    assert (old.text(), old.attrs["data-show"], old.classes) == ("Oude orders weglaten", "left", ["ia-go", "is-list"])
    assert shows(listed(language="en")) == [("list", "In the list 0"), ("left", "Left out 0")]
    assert shows(changed(change(), seen=2)) == [("list", "Nieuw 1"), ("left", "Gezien 2")]
    assert shows(changed(change(), language="en")) == [("list", "New 1"), ("left", "Seen 0")]
    assert not [button for button in read(changed(change())).find("button") if "data-day" in button.attrs]


def test_the_lines_under_the_list_say_what_is_not_judged_yet_or_could_not_be_read_and_only_then():
    assert foot(listed(order())) == [] and foot(listed(order(), left_out=1)) == []                  # what he left out stands on the switch
    assert foot(listed(order(), not_yet=1)) == ["1 order wacht nog niet lang genoeg."]
    assert foot(listed(order(), not_yet=3)) == ["3 orders wachten nog niet lang genoeg."]
    assert foot(listed(order(), skipped=2)) == ["2 mappen of bestanden konden niet worden gelezen en tellen niet mee."]
    assert foot(listed(order(), left_out=2, not_yet=1, skipped=1)) == [
        "1 order wacht nog niet lang genoeg.", "1 map of bestand kon niet worden gelezen en telt niet mee."]
    assert foot(listed(order(), left_out=2, not_yet=4, skipped=1, language="en")) == [
        "4 orders have not waited long enough yet.", "1 folder or file could not be read and is not counted."]


def test_the_other_side_of_the_switch_says_why_orders_are_not_in_the_list():
    assert side(listed(order()), "ia-ov-count", "is-left") == "U hebt geen orders weggelaten."
    left = "Deze orders staan niet meer in de lijst, omdat u dat koos."
    assert side(listed(left_out=1, noted=(order("250111"),)), "ia-ov-count", "is-left") == left
    assert side(listed(left_out=2, noted=(order("250111"),)), "ia-ov-count", "is-left") == left + " 1 order van vóór de datum staat hier niet apart."
    assert side(listed(left_out=9), "ia-ov-count", "is-left") == left + " 9 orders van vóór de datum staan hier niet apart."
    assert side(listed(left_out=3, noted=(order("250111"),), language="en"), "ia-ov-count", "is-left") == (
        "These orders are no longer in the list, because you chose so. 2 orders from before the date are not listed here.")
    assert side(changed(change()), "ia-ov-count", "is-left") == "U hebt nog bij geen order Gezien gedrukt."
    assert side(changed(change(), seen=1, language="en"), "ia-ov-count", "is-left") == (
        "You have seen what changed in these orders. With a new version they come back in the list.")


def test_an_unread_folder_makes_the_line_a_warning_with_its_words():
    for html in (listed(order(), skipped=1), changed(change(), skipped=1)):
        [warning] = read(html).find("p", "ia-ov-left")
        assert "tone-attention" in warning.classes and warning.find("svg")
    [quiet] = read(listed(order(), not_yet=1)).find("p", "ia-ov-left")
    assert "tone-attention" not in quiet.classes and not quiet.find("svg")


def test_an_empty_list_is_one_quiet_line():
    html = listed()
    assert side(html, "ia-ov-count") == "Geen order wacht langer dan 3 werkdagen op een bevestiging."
    assert not read(html).find("table") and not read(html).find("tr") and not [b for b in read(html).find("button") if "data-act" in b.attrs]
    assert side(listed(language="en"), "ia-ov-count") == "No order has been waiting for a confirmation for more than 3 working days."
    assert foot(listed(not_yet=2, left_out=1)) == ["2 orders wachten nog niet lang genoeg."]


def test_a_very_long_list_is_cut_and_says_so():
    many = [order(f"{250000 + n}") for n in range(overview.MOST + 5)]
    html = listed(*many)
    assert len(rows(html)) == overview.MOST and rows(html)[-1][0] == str(250000 + overview.MOST - 1)
    assert side(html, "ia-ov-count") == f"{overview.MOST + 5} orders wachten langer dan 3 werkdagen."
    assert sentence(html, "ia-ov-cut") == (f"De eerste {overview.MOST} van {overview.MOST + 5} orders staan hier. "
                                           "Druk op Oude orders weglaten om de lijst korter te maken.")
    assert sentence(listed(*many, language="en"), "ia-ov-cut") == (f"The first {overview.MOST} of {overview.MOST + 5} orders are shown here. "
                                                                   "Press Leave out old orders to make the list shorter.")
    assert sentence(listed(*many[:overview.MOST]), "ia-ov-cut") is None


# --- a line that is pressed opens: the panel with the reminder, to copy or to open in Outlook ---

def card(html: str) -> Node:
    """The panel of the open line, beside the table."""
    [panel] = read(html).find("aside", "ia-ov-card")
    return panel


def copies(node: Node) -> list[tuple[str, str, str]]:
    """What the presses of a panel copy, as (the name of the press, the text it copies, what the line of the part says was copied)."""
    return [(button.text(), button.attrs["data-copy"], button.attrs["data-label"]) for button in node.find("button") if "data-copy" in button.attrs]


def presses(node: Node) -> list[tuple[str, str, str]]:
    """The presses at the foot of a panel, which note something of the order, as (what, the order, the words)."""
    [foot_] = node.find("div", "ia-ov-done")
    return [(button.attrs["data-act"], button.attrs["data-po"], button.text()) for button in foot_.find("button")]


def test_a_line_opens_with_a_press_on_it_and_its_number_is_the_button_that_does_so_from_the_keyboard():
    html = listed(order(), order("250107"))
    first, second = read(html).find("tr", "ia-ov-row")
    assert (first.attrs["data-act"], first.attrs["data-po"]) == ("open", "250106") and second.attrs["data-po"] == "250107"
    assert (first.attrs["data-focus-after"], second.attrs["data-focus-after"]) == ("open:0", "open:1")      # a press on the line puts the focus on its button
    [button] = first.find("button", "ia-ov-open")
    assert (button.attrs["type"], button.attrs["data-act"], button.attrs["data-po"], button.attrs["aria-expanded"]) == ("button", "open", "250106", "false")
    assert (button.text(), button.attrs["aria-label"], button.attrs["data-focus"]) == ("250106", "Openen: inkooporder 250106", "open:0")
    assert "aria-controls" not in button.attrs and not read(html).find("aside") and "aria-current" not in first.attrs
    english = read(listed(order(), language="en")).find("button", "ia-ov-open")[0]
    assert english.attrs["aria-label"] == "Open: purchase order 250106"


def test_the_open_line_shows_the_reminder_in_the_panel_beside_the_table_with_the_other_languages_to_choose():
    html = listed(order(), order("250107"), opened="250106")
    doc = read(html)
    first, second = doc.find("tr", "ia-ov-row")
    assert first.attrs["aria-current"] == "true" and "aria-current" not in second.attrs and [row[0] for row in rows(html)] == ["250106", "250107"]
    [button] = first.find("button", "ia-ov-open")
    detail = card(html)
    assert button.attrs["aria-expanded"] == "true" and button.attrs["aria-label"] == "Sluiten: inkooporder 250106"
    assert button.attrs["aria-controls"] == detail.attrs["id"] == "ov-open-card" and "is-list" in detail.classes
    assert not doc.find("table")[0].find("aside")                                                     # beside the table, never a line in it
    [title] = detail.find("h3")
    assert title.text() == "Herinnering voor 250106" and detail.attrs["aria-labelledby"] == title.attrs["id"]
    assert detail.find("p", "ia-ov-about")[0].text() == "S07, verstuurd op 01-12-2026"
    [close] = detail.find("button", "ia-ov-close")                                                     # the same press as the one on the line
    assert (close.attrs["data-act"], close.attrs["data-po"], close.attrs["data-focus-after"], close.text(), close.attrs["aria-label"]) == (
        "open", "250106", "open:0", "Sluiten", "Sluiten: inkooporder 250106")                          # the word on the panel of a supplier
    mail = mail_of(order(), "nl")
    [text] = detail.find("pre", "ia-ov-text")
    assert text.raw() == mail.text and text.text().startswith("Geachte heer, mevrouw,") and "250106" in text.text() and "01-12-2026" in text.text()
    assert detail.find("span", "ia-ov-subject-text")[0].text() == mail.subject == "Orderbevestiging gevraagd voor inkooporder 250106"
    [group] = detail.find("div", "ia-ov-lang")
    assert group.attrs["role"] == "group" and group.attrs["aria-label"] == "Taal van het bericht"
    assert [(b.attrs["data-act"], b.attrs["data-lang"], b.text(), b.attrs["aria-pressed"]) for b in group.find("button")] == [
        ("lang", "nl", "Nederlands", "true"), ("lang", "en", "English", "false"), ("lang", "de", "Deutsch", "false")]
    assert copies(detail) == [("Onderwerp kopi\u00ebren", mail.subject, "het onderwerp"), ("Tekst kopi\u00ebren", mail.text, "de tekst")]
    [link] = detail.find("a", "ia-ov-mail")
    assert link.attrs["href"] == mail.mailto and link.text() == "Openen in Outlook" and mail.mailto.startswith("mailto:inkoop@example.com?subject=")
    assert [node.text() for node in detail.walk() if "is-primary" in node.classes] == ["Openen in Outlook"]      # one filled button
    assert detail.find("p", "ia-ov-self")[0].text() == "U verstuurt het bericht zelf."
    assert presses(detail) == [("asked", "250106", "Ik heb deze verstuurd"), ("not_needed", "250106", "Geen bevestiging nodig")]
    assert not detail.find("div", "ia-ov-noaddress") and len(doc.find("aside")) == 1


def test_the_day_of_sending_leaves_the_table_while_a_line_is_open_and_the_panel_says_it():
    html = listed(order(), order("250107", None, date(2026, 12, 8))._replace(sent_by="filed"), opened="250107")
    gone = [head.text() for head in read(html).find("th", "ia-ov-gone")]
    assert gone == ["Verstuurd op"] and [words(cell) for cell in read(html).find("td", "ia-ov-gone")] == ["01-12-2026", "onbekend (ingelezen op 08-12-2026)"]
    assert card(html).find("p", "ia-ov-about")[0].text() == "Leverancier onbekend, dag van versturen onbekend, ingelezen op 08-12-2026"
    html = changed(change(), opened="250103", language="en")
    assert [head.text() for head in read(html).find("th", "ia-ov-gone")] == ["Confirmed on"]
    assert re.search(r"(?m)^\.ia-ov-view:has\(\.ia-ov-card\)\S* \.ia-ov-gone \{ display: none; \}", look.OVERVIEW_CSS)


def test_the_open_line_in_another_language_of_the_message_and_of_the_page():
    en = card(listed(order(), opened="250106", mail="en"))
    assert en.find("pre")[0].raw() == mail_of(order(), "en").text and en.find("pre")[0].text().startswith("Dear Sir or Madam,")
    assert [(b.attrs["data-lang"], b.attrs["aria-pressed"]) for b in en.find("button", "ia-ov-choice")] == [("nl", "false"), ("en", "true"), ("de", "false")]
    de = card(listed(order(), opened="250106", mail="de"))
    assert de.find("pre")[0].raw() == mail_of(order(), "de").text and de.find("pre")[0].text().startswith("Sehr geehrte Damen und Herren,")
    page_en = card(listed(order(), opened="250106", language="en"))                  # the page in English, the message still in Dutch
    assert page_en.find("pre")[0].raw() == mail_of(order(), "nl").text and page_en.find("h3")[0].text() == "Reminder for 250106"
    assert page_en.find("div", "ia-ov-lang")[0].attrs["aria-label"] == "Language of the message"
    assert page_en.find("p", "ia-ov-about")[0].text() == "S07, sent on 01-12-2026"
    assert [b.text() for b in page_en.find("button")] == ["Close", "Nederlands", "English", "Deutsch", "Copy the subject",
                                                          "Copy the text", "I have sent this", "No confirmation needed"]
    assert page_en.find("a", "ia-ov-mail")[0].text() == "Open in Outlook" and page_en.find("p", "ia-ov-subject")[0].text().startswith("Subject: ")
    assert page_en.find("p", "ia-ov-self")[0].text() == "You send the message yourself."


def test_an_open_line_that_is_not_in_the_list_draws_no_detail_and_only_the_open_order_gets_its_message_made():
    asked = []

    def counting(order_, language):
        asked.append((order_.po_number, language))
        return mail_of(order_, language)

    result = OpenOrders([order(), order("250107"), order("250108")], 0, 0, 0)
    assert not read(overview.open_part(result, TODAY, 3, "nl", "250999", "nl", counting)).find("aside") and asked == []
    overview.open_part(result, TODAY, 3, "nl", "250107", "de", counting)
    assert asked == [("250107", "de")]
    assert not read(overview.open_part(result, TODAY, 3, "nl", None, "nl", counting)).find("aside")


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
    [said] = detail.find("div", "ia-ov-toolong")
    assert said.text() == "De tekst is te lang voor de koppeling. Kopieer hem en plak hem in de e-mail."
    assert "tone-attention" in said.classes and said.find("svg") and not detail.find("div", "ia-ov-noaddress")
    assert detail.find("a", "ia-ov-mail")[0].attrs["href"] == "mailto:inkoop@example.com?subject=Onderwerp"
    text = long_mail(order(), "nl").text
    assert detail.find("pre")[0].raw() == text and copies(detail)[-1][1] == text
    english = card(overview.open_part(OpenOrders([order()], 0, 0, 0), TODAY, 3, "en", "250106", "en", long_mail))
    assert english.find("div", "ia-ov-toolong")[0].text() == "The text is too long for the link. Copy it and paste it into the e-mail."
    assert not card(listed(order(), opened="250106")).find("div", "ia-ov-toolong")                    # a reminder that has no such field counts as whole
    complete = card(overview.open_part(OpenOrders([order()], 0, 0, 0), TODAY, 3, "nl", "250106", "nl",
                                       lambda order_, language: Long(*mail_of(order_, language)[:4], whole=True)))
    assert not complete.find("div", "ia-ov-toolong") and complete.find("a", "ia-ov-mail")
    without = card(overview.open_part(OpenOrders([order(address=None)], 0, 0, 0), TODAY, 3, "nl", "250106", "nl",
                                      lambda order_, language: Long(*mail_of(order_, language)[:4])))
    assert not without.find("div", "ia-ov-toolong") and not without.find("a", "ia-ov-mail") and without.find("div", "ia-ov-noaddress")


def test_without_an_address_the_panel_says_so_with_the_way_to_the_suppliers_and_the_text_stays_to_copy():
    def said(language="nl", **fields):
        panel = card(listed(order(**fields), opened="250106", language=language))
        [line] = panel.find("div", "ia-ov-noaddress")
        assert "tone-attention" in line.classes and line.find("svg") and not panel.find("a", "ia-ov-mail") and panel.find("pre")
        assert len(copies(panel)) == 2 and [node.text() for node in panel.walk() if "is-primary" in node.classes] == [copies(panel)[1][0]]
        ways = [(way.text(), way.attrs["data-ia-go"]) for way in line.walk() if "data-ia-go" in way.attrs]        # the script of the frame opens the section
        return words(line), ways

    assert said(address=None) == ("Het e-mailadres van deze leverancier is niet bekend. Leveranciers openen", [("Leveranciers openen", "leveranciers")])
    assert said(address="not an address") == ("Het e-mailadres van deze leverancier (not an address) is niet bruikbaar. Leveranciers openen",
                                              [("Leveranciers openen", "leveranciers")])
    assert said(supplier=None, address=None) == (
        "De leverancier van deze order is niet bekend, dus ook zijn e-mailadres niet. U kopieert de tekst en verstuurt hem zelf.", [])
    assert said("en", address=None) == ("The e-mail address of this supplier is not known. Open Suppliers", [("Open Suppliers", "leveranciers")])
    assert said("en", address="not an address")[0] == "The e-mail address of this supplier (not an address) cannot be used. Open Suppliers"
    assert said("en", supplier=None, address=None) == (
        "The supplier of this order is not known, so neither is its e-mail address. Copy the text and send it yourself.", [])


def test_what_the_buyer_left_out_stands_on_the_other_side_of_the_switch_with_a_way_back_for_each_line():
    noted = (order("250111", "S07", waited=22, first=None), order("250112", None, date(2026, 12, 8), 10, date(2026, 12, 21), None))
    html = listed(order(), left_out=3, noted=noted)
    assert tables(html)[1:] == [("is-left", [["250111", "S07", "01-12-2026", "Weer tonen"], ["250112", "onbekend", "08-12-2026", "Weer tonen"]])]
    back = [button for row in read(html).find("tr", "ia-ov-noted") for button in row.find("button") if "data-act" in button.attrs]
    assert [(b.attrs["data-act"], b.attrs["data-po"], b.attrs["type"], b.text()) for b in back] == [
        ("back", "250111", "button", "Weer tonen: 250111"), ("back", "250112", "button", "Weer tonen: 250112")]
    assert [b.attrs["data-copy"] for row in read(html).find("tr", "ia-ov-noted") for b in row.find("button", "ia-enter-copy")] == ["250111", "250112"]
    assert shows(html)[1] == ("left", "Weggelaten 3") and not read(html).find("details")
    assert [which for which, _ in tables(listed(order(), left_out=2))] == ["is-list"]                   # left out with the day: not one by one
    assert tables(listed(left_out=1, noted=noted[:1], language="en")) == [("is-left", [["250111", "S07", "01-12-2026", "Show again"]])]
    assert re.search(r'(?m)^\.ia-ov-view\[data-show="left"\] \.is-list, \.ia-ov-view:not\(\[data-show="left"\]\) \.is-left,[^{]*\{ display: none; \}',
                     look.OVERVIEW_CSS)


def own_tags(doc: Node) -> set[str]:
    """The tags that a text of a document could bring in; the page itself writes only the two numbers of a switch in bold."""
    assert all(bold.text().isdigit() for bold in doc.find("b"))
    return {"i", "u", "s"} & doc.all_tags


def test_everything_that_comes_from_a_document_is_escaped_in_an_open_line_and_on_the_other_side_too():
    nasty = order(NASTY, BOLD, address='"><i> x@example.com')                                      # a space: no address the settings accept
    html = listed(nasty, opened=NASTY, noted=(order('<i>"1', "<b>y</b>"),), left_out=1)
    assert not own_tags(read(html)) and BOLD not in html and "<i>" not in html and "<b>y</b>" not in html
    detail = card(html)
    mail = mail_of(nasty, "nl")
    assert detail.find("pre")[0].raw() == mail.text and NASTY in mail.text and detail.find("h3")[0].text() == f"Herinnering voor {NASTY}"
    assert [text for _, text, _ in copies(detail)] == [mail.subject, mail.text]
    assert detail.find("div", "ia-ov-noaddress")[0].text().startswith('Het e-mailadres van deze leverancier ("><i> x@example.com) is niet bruikbaar.')
    [asked, not_needed] = detail.find("div", "ia-ov-done")[0].find("button")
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
    assert side(html, "ia-ov-count") == "1 order wacht langer dan 3 werkdagen. Van 1 order is niet bekend wanneer hij is verstuurd."
    assert side(listed(export, export._replace(po_number="2600002")), "ia-ov-count") == "Van 2 orders is niet bekend wanneer ze zijn verstuurd."
    english = listed(export, language="en")
    assert rows(english)[0][2:4] == ["unknown (read on 01-12-2026)", "unknown"]
    assert side(english, "ia-ov-count") == "It is not known when 1 order was sent."
    noted = listed(order(), noted=(export,))
    assert "onbekend (ingelezen op 01-12-2026)" in words(read(noted))


def test_a_changed_order_has_a_line_with_the_confirmation_the_change_and_what_changed():
    html = changed(change(), change("250104", "S08", date(2026, 11, 6), 3, date(2026, 11, 25), [
        LineChange("1", "KM-0301", "price", "10.00", "10.50", "1"), LineChange("2", None, "line_added", None, "4 pc, 8.00")]))
    assert rows(html) == [["250103", "S07", "05-11-2026", "20-11-2026 versie 2", "1 wijziging"],
                          ["250104", "S08", "06-11-2026", "25-11-2026 versie 3", "2 wijzigingen"]]
    assert heads(html) == ["Inkooporder", "Leverancier", "Bevestigd op", "Veranderd op", "Wijzigingen"]
    assert read(html).find("h2")[0].text() == "Veranderd na bevestiging"
    assert side(html, "ia-ov-count") == "2 orders zijn veranderd nadat de leverancier ze bevestigde."
    [part] = read(html).find("div", "ia-ov")
    assert (part.attrs["data-part"], part.attrs["data-count"]) == ("changed", "2") and "data-about" not in part.attrs
    html = changed(change(), language="en")
    assert rows(html) == [["250103", "S07", "05-11-2026", "20-11-2026 version 2", "1 change"]]
    assert heads(html) == ["Purchase order", "Supplier", "Confirmed on", "Changed on", "Changes"]
    assert side(html, "ia-ov-count") == "1 order changed after the supplier confirmed it."
    assert read(html).find("h2")[0].text() == "Changed after confirmation"


def about(html: str) -> str:
    """The line under the title of the panel."""
    [line] = card(html).find("p", "ia-ov-about")
    return line.text()


def test_a_changed_order_whose_confirmation_came_after_the_newest_print_says_which_version_it_was_for():
    older = change()._replace(older=True, compared_day=date(2026, 11, 24))
    assert rows(changed(older)) == [["250103", "S07", "24-11-2026 versie 1", "20-11-2026 versie 2", "1 wijziging"]]
    assert about(changed(older, opened="250103")) == "S07, bevestigd op 24-11-2026 voor versie 1, veranderd op 20-11-2026 (versie 2)"
    assert about(changed(older, opened="250103", language="en")) == "S07, confirmed on 24-11-2026 for version 1, changed on 20-11-2026 (version 2)"
    assert about(changed(older._replace(export=True), opened="250103")) == (
        "S07, bevestigd op 24-11-2026 voor versie 1, veranderd op 20-11-2026 (export)")


def test_the_number_of_a_changed_order_is_copied_with_one_press_too():
    [button] = read(changed(change())).find("button", "ia-enter-copy")
    assert (button.attrs["data-copy"], button.text()) == ("250103", "Kopieer 250103, inkoopordernummer")


def test_the_count_of_changed_orders_is_a_sentence_and_a_line_under_the_list_comes_only_with_something_to_say():
    assert side(changed(change()), "ia-ov-count") == "1 order is veranderd nadat de leverancier hem bevestigde."
    assert foot(changed(change())) == [] and foot(changed(change(), seen=3)) == []                  # the orders seen stand on the switch
    assert foot(changed(change(), seen=3, skipped=2)) == ["2 mappen of bestanden konden niet worden gelezen en tellen niet mee."]
    assert foot(changed(change(), skipped=1, language="en")) == ["1 folder or file could not be read and is not counted."]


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
    assert second.attrs["aria-current"] == "true" and "aria-current" not in first.attrs
    [button] = second.find("button", "ia-ov-open")
    detail = card(html)
    assert button.attrs["aria-expanded"] == "true" and button.attrs["aria-controls"] == detail.attrs["id"] == "ov-changed-card"
    assert len(doc.find("aside")) == 1 and detail.find("h3")[0].text() == "Wijzigingen in 250104"
    assert about(html) == "S07, bevestigd op 05-11-2026, veranderd op 20-11-2026 (versie 2)"
    sentences = [li.text() for li in detail.find("li")]
    assert len(sentences) == 3 and sentences[0] == "Regel 2 (KM-0302): de hoeveelheid is gewijzigd van 4 naar 6."
    assert sentences == bullets(change_mail(ordered, "nl"))                      # the sentences of the page are those of the e-mail, in Dutch
    mail = change_mail(ordered, "nl")
    assert detail.find("h4")[0].text() == "Bericht aan de leverancier"
    [fold] = detail.find("details")                                              # its text says the changes once more, so it is folded
    assert "open" not in fold.attrs and fold.find("summary")[0].text() == "Tekst bekijken" and fold.attrs["data-fold"] == "text-250104"
    assert fold.find("pre")[0].raw() == mail.text and fold.find("span", "ia-ov-subject-text")[0].text() == mail.subject
    assert [(name, text) for name, text, _ in copies(detail)] == [("Onderwerp kopi\u00ebren", mail.subject), ("Tekst kopi\u00ebren", mail.text)]
    assert detail.find("a", "ia-ov-mail")[0].attrs["href"] == mail.mailto and detail.find("a", "ia-ov-mail")[0].text() == "Openen in Outlook"
    chosen = [(b.attrs["data-lang"], b.attrs["aria-pressed"]) for b in detail.find("button", "ia-ov-choice")]
    assert chosen == [("nl", "true"), ("en", "false"), ("de", "false")]
    assert presses(detail) == [("seen", "250104", "Gezien")]
    assert detail.find("div", "ia-ov-done")[0].find("button")[0].attrs["data-key"] == "2:sha-of-the-print"


def test_the_open_changed_line_in_english_and_in_the_other_languages_of_the_message():
    ordered = change("250104", "S07", changes=TWO)
    html = changed(ordered, opened="250104", language="en")
    detail = card(html)
    assert about(html) == "S07, confirmed on 05-11-2026, changed on 20-11-2026 (version 2)" and detail.find("h3")[0].text() == "Changes in 250104"
    assert [li.text() for li in detail.find("li")] == bullets(change_mail(ordered, "en"))
    assert detail.find("li")[0].text() == "Line 2 (KM-0302): the quantity has changed from 4 to 6."
    assert detail.find("pre")[0].raw() == change_mail(ordered, "nl").text                          # the message stays in Dutch until the buyer chooses
    assert [name for name, _, _ in copies(detail)] == ["Copy the subject", "Copy the text"] and presses(detail) == [("seen", "250104", "Seen")]
    assert detail.find("a", "ia-ov-mail")[0].text() == "Open in Outlook" and detail.find("summary")[0].text() == "View the text"
    german = card(changed(ordered, opened="250104", mail="de"))
    assert german.find("pre")[0].raw() == change_mail(ordered, "de").text and [li.text() for li in german.find("li")] == bullets(change_mail(ordered, "nl"))
    chosen = [(b.attrs["data-lang"], b.attrs["aria-pressed"]) for b in german.find("button", "ia-ov-choice")]
    assert chosen == [("nl", "false"), ("en", "false"), ("de", "true")]


def test_a_changed_order_without_an_address_says_so_and_a_text_too_long_for_the_link_says_so_and_both_open_the_text():
    ordered = change("250104", "S07", address=None)
    detail = card(changed(ordered, opened="250104"))
    assert not detail.find("a", "ia-ov-mail") and detail.find("pre") and "open" in detail.find("details")[0].attrs
    assert detail.find("div", "ia-ov-noaddress")[0].text().startswith("Het e-mailadres van deze leverancier is niet bekend.")

    def long_mail(order_, language):
        made = change_mail(order_, language)
        return Long(made.subject, made.text, "mailto:inkoop@example.com?subject=x", language)

    detail = card(overview.changed_part(ChangedOrders([change("250104")], 0, 0), "nl", "250104", "nl", long_mail))
    assert detail.find("div", "ia-ov-toolong")[0].text() == "De tekst is te lang voor de koppeling. Kopieer hem en plak hem in de e-mail."
    assert detail.find("a", "ia-ov-mail") and detail.find("pre") and "open" in detail.find("details")[0].attrs


def test_an_order_as_an_export_shows_it_names_the_export_and_not_a_version():
    seen = change()._replace(export=True)
    html = changed(seen, opened="250103", noted=(seen._replace(po_number="250111"),), seen=1)
    assert about(html) == "S07, bevestigd op 05-11-2026, veranderd op 20-11-2026 (export)"
    assert rows(html)[0][3] == "20-11-2026 export" and "versie 2" not in html
    english = changed(seen, opened="250103", language="en")
    assert about(english) == "S07, confirmed on 05-11-2026, changed on 20-11-2026 (export)"


def test_an_order_with_only_lines_gone_from_the_export_is_something_to_look_at_and_has_no_message():
    gone = change(changes=[LineChange("3", "KM-0303", "line_gone", "2 pc", None)])._replace(export=True)
    detail = card(changed(gone, opened="250103"))
    assert detail.find("li")[0].text() == "Regel 3 (KM-0303) staat niet meer in de export (geleverd of vervallen)."
    assert not detail.find("pre") and not detail.find("a") and not detail.find("div", "ia-ov-noaddress") and not detail.find("h4")
    assert detail.find("p", "ia-ov-nothing")[0].text() == "Voor de leverancier is er geen bericht. Kijk of de regel geleverd of vervallen is."
    assert [button.attrs["data-act"] for button in detail.find("button")] == ["open", "seen"]


def test_only_the_open_changed_order_gets_its_message_made_and_an_order_that_is_not_listed_opens_nothing():
    asked = []

    def counting(order_, language):
        asked.append((order_.po_number, language))
        return change_mail(order_, language)

    result = ChangedOrders([change(), change("250104"), change("250105")], 0, 0)
    assert not read(overview.changed_part(result, "nl", "250999", "nl", counting)).find("aside") and asked == []
    overview.changed_part(result, "nl", "250104", "en", counting)
    assert asked == [("250104", "en")]


def test_the_orders_whose_change_the_buyer_has_seen_stand_on_the_other_side_of_the_switch_with_a_way_back_for_each_line():
    noted = (change("250111", "S07", date(2026, 11, 5), 3, date(2026, 11, 25)), change("250112", None, date(2026, 11, 6), 2, date(2026, 11, 21)))
    html = changed(change(), seen=2, noted=noted)
    assert tables(html)[1:] == [("is-left", [["250111", "S07", "25-11-2026 versie 3", "Weer tonen"],
                                             ["250112", "onbekend", "21-11-2026 versie 2", "Weer tonen"]])]
    back = [button for row in read(html).find("tr", "ia-ov-noted") for button in row.find("button") if "data-act" in button.attrs]
    assert [(b.attrs["data-act"], b.attrs["data-po"]) for b in back] == [("back", "250111"), ("back", "250112")]
    assert shows(html)[1] == ("left", "Gezien 2") and not read(html).find("details")
    assert [which for which, _ in tables(changed(change(), seen=1))] == ["is-list"]
    assert tables(changed(seen=1, noted=noted[:1], language="en")) == [("is-left", [["250111", "S07", "25-11-2026 version 3", "Show again"]])]


def test_everything_that_comes_from_a_document_is_escaped_in_an_open_changed_line_and_on_the_other_side_too():
    made = [LineChange("1", "<i>KM</i>", "quantity", '"4"', "<b>6</b>"), LineChange('<u>"2', None, "line_removed", "<s>x</s>", None)]
    nasty = change(NASTY, BOLD, changes=made, address='"><i> x@example.com')
    html = changed(nasty, opened=NASTY, noted=(change('<i>"1', "<b>y</b>"),), seen=1)
    assert not own_tags(read(html)) and BOLD not in html and "<i>" not in html
    detail = card(html)
    mail = change_mail(nasty, "nl")
    assert [li.text() for li in detail.find("li")] == bullets(mail) and "<i>KM</i>" in detail.find("li")[0].text() and '"4"' in detail.find("li")[0].text()
    assert detail.find("pre")[0].raw() == mail.text and NASTY in mail.text and about(html).startswith(BOLD + ", bevestigd op ")
    assert detail.find("details")[0].attrs["data-fold"] == f"text-{NASTY}"
    seen = [b for b in detail.find("button") if b.attrs.get("data-act") == "seen"][0]
    assert seen.attrs["data-po"] == NASTY and seen.attrs["data-key"] == "2:sha-of-the-print" and set(seen.attrs) == {
        "type", "class", "data-act", "data-po", "data-key", "data-focus-after"}
    assert detail.find("div", "ia-ov-noaddress")[0].text().startswith('Het e-mailadres van deze leverancier ("><i> x@example.com) is niet bruikbaar.')
    [row] = read(html).find("tr", "ia-ov-noted")
    assert row.find("td")[1].text() == "<b>y</b>" and row.find("button")[-1].attrs["data-po"] == '<i>"1'


def test_no_changed_order_is_one_quiet_line():
    html = changed()
    assert side(html, "ia-ov-count") == "Geen bevestigde order is daarna veranderd."
    assert not read(html).find("table") and not [button for button in read(html).find("button") if "data-act" in button.attrs]
    assert side(changed(language="en"), "ia-ov-count") == "No confirmed order has changed since."
    assert shows(changed(seen=2)) == [("list", "Nieuw 0"), ("left", "Gezien 2")]


def test_the_supplier_of_a_changed_order_the_store_does_not_know_is_said_so():
    assert rows(changed(change(supplier=None)))[0][1] == "onbekend"


def test_a_part_that_is_not_read_yet_has_its_title_and_one_line_and_one_that_failed_has_its_title_and_one_line():
    for part, title in (("open", "Zonder bevestiging"), ("changed", "Veranderd na bevestiging")):
        doc = read(overview.loading_part(part, "nl"))
        assert doc.find("h2")[0].text() == title and [p.text() for p in doc.find("p")] == ["Even geduld, de lijst wordt gelezen."]
        doc = read(overview.failed_part(part, "nl", OSError("C:\\secret")))
        assert doc.find("h2")[0].text() == title and [p.text() for p in doc.find("p")] == [
            "Dit deel kon niet worden gelezen (OSError). De rest van het overzicht staat er gewoon."]
        assert "tone-problem" in doc.find("p")[0].classes and doc.find("svg") and "secret" not in overview.failed_part(part, "nl", OSError("C:\\secret"))
        assert doc.find("div", "ia-ov")[0].attrs["data-count"] == "?"                                  # its row then has no number to show
        assert "data-count" not in read(overview.loading_part(part, "nl")).find("div", "ia-ov")[0].attrs
    assert [p.text() for p in read(overview.failed_part("open", "en", KeyError("x"))).find("p")] == [
        "This part could not be read (KeyError). The rest of the overview is as it was."]
    assert [p.text() for p in read(overview.loading_part("changed", "en")).find("p")] == ["One moment, the list is being read."]


# --- what comes from a document or a file is escaped ---

NASTY = '25"0106<i>'
BOLD = "<b>x</b>"


def test_everything_that_comes_from_a_document_is_escaped_in_the_orders_without_a_confirmation():
    html = listed(order(NASTY, BOLD, address='a"b@example.com'), order("250107", "S\u00e9 & {{x}} ${1+1} `t`"))
    doc = read(html)
    assert not own_tags(doc) and BOLD not in html and "<i>" not in html and NASTY not in html
    assert rows(html)[0][:2] == [NASTY, BOLD] and rows(html)[1][1] == "S\u00e9 & {{x}} ${1+1} `t`"
    [first, second] = doc.find("button", "ia-enter-copy")
    assert first.attrs["data-copy"] == NASTY and NASTY in first.text() and second.attrs["data-copy"] == "250107"
    assert set(first.attrs) == {"type", "class", "data-copy"}                            # a quote did not end an attribute
    assert NASTY in doc.find("button", "ia-ov-open")[0].attrs["aria-label"]


def test_everything_that_comes_from_a_document_is_escaped_in_the_changed_orders():
    html = changed(change(NASTY, BOLD))
    doc = read(html)
    assert not own_tags(doc) and BOLD not in html and "<i>" not in html and NASTY not in html
    assert rows(html)[0][:2] == [NASTY, BOLD]
    [button] = doc.find("button", "ia-enter-copy")
    assert button.attrs["data-copy"] == NASTY and set(button.attrs) == {"type", "class", "data-copy"}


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
    for part in (css, look.FIGURES_CSS, look.FIND_CSS):
        assert part.strip() and part in look.PAGE_CSS and "anywhere" not in part
        check_bans(part)
        radii = re.findall(r"border(?:-[a-z]+)*-radius:\s*([^;}]+)", part)
        assert not [radius for radius in radii if radius.strip() not in ("0", "50%") and "var(--ia-radius" not in radius], radii     # a look sets its corners
        for media, listed_rules in blocks(part).items():
            for head, body in listed_rules:
                for name, value in body.items():
                    if name in ("color", "background", "background-color", "border-color", "box-shadow") and "forced-colors" not in media:
                        assert value in ("none", "transparent", "inherit", "currentColor") or "var(--ia-" in value, (head, name, value)
    noted = (order("250111"),)
    drawn = listed(order(asked=date(2026, 12, 22)), order("250107", first=date(2026, 12, 21)), skipped=1, left_out=1, noted=noted, opened="250106")
    drawn += changed(change(), skipped=1, opened="250103", seen=1, noted=(change("250111"),)) + overview.failed_part("open", "nl", OSError())
    drawn += overview.loading_part("open", "nl")
    used = set()
    for found in re.findall(r'class="([^"]*)"', drawn):
        used |= {name for name in found.split() if name.startswith("ia-ov")}
    assert used and {"ia-ov-card", "ia-ov-text", "ia-ov-fold", "ia-ov-noted", "ia-ov-about", "ia-ov-gone", "ia-ov-changes", "ia-ov-failed"} <= used
    hooks = {f"ia-ov-{name}" for name in ("button", "choice", "count", "cut", "left", "mail", "noted", "row")}      # by which the tests find a piece
    assert [name for name in sorted(used - hooks) if "." + name not in css] == []


def test_a_delivery_after_days_on_which_nobody_works_is_near_sooner():
    """The first delivery is in the attention tone when at most SOON working days are left; the days off of the settings are no working days."""
    first = TODAY + timedelta(days=9)                                                           # seven working days from a Tuesday
    result = OpenOrders([order(first=first)], 0, 0, 0)
    assert "tone-attention" not in overview.open_part(result, TODAY, 3, "nl")
    off = {date(2026, 12, 25), date(2026, 12, 28)}
    assert "tone-attention" in overview.open_part(result, TODAY, 3, "nl", off=off)


def test_the_word_of_a_delivery_that_is_near_or_past_stands_under_its_date():
    """The date stays on the line of the row: the word is on a line of its own, and the icon stands beside the date."""
    [cell] = read(listed(order(first=date(2026, 12, 21)))).find("td", "ia-ov-due")
    assert [part.tag for part in cell.parts if isinstance(part, Node)] == ["svg", "small"] and cell.parts[0].strip() == "21-12-2026"
    assert re.search(r"(?m)^\.ia-ov-table small, [^{]*\{[^}]*display: block;", look.OVERVIEW_CSS)
