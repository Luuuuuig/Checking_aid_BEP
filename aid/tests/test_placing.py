"""Tests of the order beside a document left to the buyer, and of placing it (package P31, Task 7 of its plan, with amendment 5 of 7
December 2026): which orders a document is likely to belong to (aid/review/placing.py), what the buyer is warned of when he chooses
one, how the page shows the order beside the document and places it, and the order that a failed case, or a case without a selected
version, shows (aid/review/app.py). Made-up documents only: the made-up set, and the practice scans of aid/practice, whose text
stands as the text recognition of Task 2 would give it. No AI service and no network."""
import json
import shutil
from html import escape
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from aid.case import load_case, open_case
from aid.pipeline import CaseResult, run_case
from aid.po_store import PoStore
from aid.practice.make import expected as practice_rows
from aid.readers.pdf_text import extract_lines, render_page
from aid.review import placing
from aid.review import status as aid_status
from aid.review.app import DPI, load_case_view
from aid.review.i18n import STRINGS
from aid.review.page import _literal
from aid.review.placing import (BUYER, MOST, Doubt, Figures, Likely, closed_orders, doubts, email_text, held, item_sender, likely_orders,
                                option_label, option_reason, page_figures, place_item, sender_supplier)
from aid.tests.conftest import REPO_ROOT, SETTINGS, deps
from aid.tests.helpers import EXPORT_COLUMNS, filed_on
from aid.tests.test_review import (LATER, MANY, NOW, PHOTO, SCAN, bound, called, handler_of, images_of, left_to_the_buyer, run, sending_page,
                                   without_po)
from aid.tests.test_status import email
from aid.tests.test_mailbox import drawn_confirmation

SCANS = REPO_ROOT / "aid" / "practice" / "scans"
S07 = "sales@s07.example.com"                    # the made-up address of S07, who sends the made-up e-mails of the review tests
NL, EN = STRINGS["nl"], STRINGS["en"]
HIDDEN, NO_PAGES = {"__type__": "update", "visible": False}, {"__type__": "update", "value": [], "visible": False}


def an_item(file: str = "s01_sharp_MU01.pdf", reason: str = "scan", at: datetime = NOW) -> aid_status.LookItem:
    """A document the intake left to the buyer, as review_items gives it: waiting, with no sha256."""
    written = at.isoformat()
    return aid_status.LookItem(aid_status.item_id(written, file), at, written, file, reason, None)


def scan_text(file: str) -> str:
    """What text recognition gives a practice scan: a line to each line of its expected reading, as a table row prints it (the
    position, the item code, the quantity, the unit and the price with a decimal comma)."""
    rows = [row for row in practice_rows(SCANS) if row["file"] == file]
    return "\n".join(f"{n} {row['item_code']} {row['quantity']} {row['unit']} {row['price'].replace('.', ',')}" for n, row in enumerate(rows, 1))


def order_press(number: str, option: str, why: str) -> str:
    """The press of one order that a document may belong to, as reasons_html writes it: the order and under it why it is likely."""
    return (f'<li><button type="button" class="case-order" data-order="{escape(number)}" data-option="{escape(option)}" aria-pressed="false">'
            f'<i aria-hidden="true"></i><span><strong>{escape(option)}</strong><small>{escape(why)}</small></span></button></li>')


def page_of(pdf: Path) -> str:
    """The text of the first page of a made-up PDF, a line to each text line, as the intake reads it."""
    return "\n".join(line.text for line in extract_lines(pdf) if line.page == 1)


def file_orders(store: PoStore, folder: Path, orders: dict[str, tuple[str, list[tuple[str, str, str]]]], name: str = "orders") -> None:
    """Made-up orders filed in the store as looks of an export: {PO number: (supplier, [(item code, quantity, unit price)])}."""
    columns = [*EXPORT_COLUMNS, "supplier"]
    lines = [",".join(columns)]
    for number, (supplier, rows) in orders.items():
        for n, (code, quantity, price) in enumerate(rows, 1):
            lines.append(f"{number},{n},{code},Artikel {code},{quantity},st,{price},1,2026-11-30,{supplier}")
    path = folder / f"{name}.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    store.from_export(path, {column: column for column in columns})


def closed_case(root: Path, document: Path, number: str, at: datetime = NOW) -> None:
    """A case for the order that the buyer has closed: its saved result says so, as the page's close writes it."""
    case = open_case(root, "confirmation", [document], number, at)
    case.write_step(8, "result", CaseResult(case_id=case.case_id, status="closed", version=None, findings=None, actions=[], write_entries=[],
                                            messages=[], review_items=[], digest_line="", supplier=None))


def mail_item(d, tmp_path: Path, subject: str, attachment: Path, name: str, at: datetime = NOW) -> aid_status.LookItem:
    """The document that the scan of the watched folder leaves to the buyer from an e-mail of S07 with this subject and the attachment,
    for a PO store that holds no order: the item of the attachment."""
    from aid.sources.mailbox import scan_folder
    inbox, root = d.settings.watched_folder, d.settings.cases_root
    inbox.mkdir(parents=True, exist_ok=True)
    email(inbox / name, subject, attachment)
    scan_folder(inbox, PoStore(tmp_path / "no-orders"), root, d.settings, at)
    [item] = [item for item in aid_status.review_items(root, at) if item.file == f"{name}/{attachment.name}"]
    return item


# --- which orders a document is likely to belong to ---

def test_the_likely_order_of_a_scan_is_the_one_whose_codes_stand_on_it(tmp_path, madeup_out):
    """The text of a scan (the lines of its searchable copy, Task 2) names no order, but the item codes of its table stand on it: the
    order with the most of its item codes on the page comes first, with how many that is. A scan whose text is empty, as a scan is
    today, and that has no sender, gives no order."""
    d = deps(tmp_path, madeup_out)
    root, store, item = d.settings.cases_root, d.store, an_item()
    text = scan_text("s01_sharp_MU01.pdf")
    assert text.splitlines()[0] == "1 KM-1001 10 pc 12,50"
    assert likely_orders(root, store, item, text, None) == [Likely("250101", "codes", 3)]
    two = text + "\n" + scan_text("s05_photo_MU10.jpg").splitlines()[0]         # one code of the order 250110 stands there too
    assert likely_orders(root, store, item, two, None) == [Likely("250101", "codes", 3), Likely("250110", "codes", 1)]
    for file, number, count in (("s03_slant_MU10.pdf", "250110", 2), ("s06_two_pages_MU04.pdf", "250104", 32)):
        assert likely_orders(root, store, an_item(file), scan_text(file), None) == [Likely(number, "codes", count)], file
    assert likely_orders(root, store, item, "", None) == []                       # a scan without text and without a sender
    assert likely_orders(root, store, item, "Orderbevestiging, geen artikelcodes", None) == []
    assert Likely("250101", "codes", 3) == ("250101", "codes", 3) and Likely._fields == ("po_number", "why", "count")


def test_a_document_that_names_two_orders_offers_both(tmp_path, madeup_out):
    """An e-mail that names two purchase orders with a confirmation of one of them attached (the intake leaves it to the buyer as
    "more than one PO number") offers both, as the text of the e-mail and of the page give them: the order with its item codes on
    the page first, then the other. A number that is no held order, and a number inside a longer one, are no order."""
    d = deps(tmp_path, madeup_out)
    root, store, item = d.settings.cases_root, d.store, an_item("twee.eml/MU01_conf.pdf", "many")
    text = "Bevestiging PO 250101 en PO 250102\n" + page_of(madeup_out / "MU01_conf.pdf")
    assert likely_orders(root, store, item, text, None) == [Likely("250101", "number", 3), Likely("250102", "number", 0)]
    assert likely_orders(root, store, item, "Bevestiging PO 250102 en PO 250101", None) == [Likely("250101", "number", 0),
                                                                                             Likely("250102", "number", 0)]
    assert likely_orders(root, store, item, "Bevestiging PO 999999 en PO 2501011 en 1250101", None) == []
    again = likely_orders(root, store, item, text + "\nKM-0301 KM-0302", None)         # the codes of a third order come after the numbers
    assert again == [Likely("250101", "number", 3), Likely("250102", "number", 0), Likely("250103", "codes", 2)]


def test_the_sender_names_the_supplier_whose_orders_are_offered(tmp_path, madeup_out):
    """With no number and no item code on the page the open orders of the supplier that the sender's address names are offered: the
    address is that of a supplier in the settings (supplier_emails), compared without regard to case, else the address that earlier
    cases kept as their sender (P26) when they name one supplier. Another address, and no address, name no supplier."""
    d = deps(tmp_path, madeup_out)
    root, store, item = d.settings.cases_root, d.store, an_item()
    file_orders(store, tmp_path, {"250151": ("S01", [("KM-9101", "5", "10.00")])})
    emails = {"S01": "sales@s01.example.com", "S07": S07}
    got = likely_orders(root, store, item, "", "sales@s01.example.com", emails)
    assert sorted(got) == [Likely("250101", "sender", 0), Likely("250151", "sender", 0)]
    assert likely_orders(root, store, item, "", "SALES@S07.example.com", emails) == [Likely("250107", "sender", 0)]
    assert likely_orders(root, store, item, "", "someone@elsewhere.example.com", emails) == []
    assert likely_orders(root, store, item, "", None, emails) == []
    assert likely_orders(root, store, item, "", S07) == [] and sender_supplier(root, S07, emails) == "S07" and sender_supplier(root, None, emails) is None
    case = open_case(root, "confirmation", [madeup_out / "MU05_conf.pdf"], "250105", NOW, None, "sales@s05.example.com")
    assert run_case(case, d).supplier == "S05"                                  # the case kept the address of its sender
    assert likely_orders(root, store, item, "", "sales@s05.example.com") == [Likely("250105", "sender", 0)]
    other = open_case(root, "confirmation", [madeup_out / "MU06_conf.pdf"], "250106", LATER, None, "sales@s05.example.com")
    assert run_case(other, d).supplier == "S06"                                 # two suppliers behind one address: it names none
    assert sender_supplier(root, "sales@s05.example.com") is None and likely_orders(root, store, item, "", "sales@s05.example.com") == []
    assert sender_supplier(root, "sales@s05.example.com", {"S05": "sales@s05.example.com"}) == "S05"     # the settings come first


def test_the_open_orders_of_the_supplier_leave_out_the_orders_that_a_case_closed(tmp_path, madeup_out):
    """An order that a case closed is no open order: the supplier's confirmation of it was handled. A case that is still in review,
    failed or waiting leaves its order open. The newest filed of the open orders come first when the page gives no figures, and
    only the first MOST orders are offered."""
    d = deps(tmp_path, madeup_out)
    root, store, item = d.settings.cases_root, d.store, an_item()
    emails = {"S01": "sales@s01.example.com"}
    numbers = [f"2502{n:02d}" for n in range(12)]
    file_orders(store, tmp_path, {number: ("S01", [(f"KM-92{n:02d}", "5", "10.00")]) for n, number in enumerate(numbers)})
    for n, number in enumerate(numbers):                                        # 250200 filed first, 250211 last
        filed_on(store, number, "e1", NOW + timedelta(minutes=n))
    filed_on(store, "250101", "v1", NOW - timedelta(days=1))
    closed_case(root, madeup_out / "MU01_conf.pdf", "250211")
    assert closed_orders(root) == {"250211"}
    got = likely_orders(root, store, item, "", "sales@s01.example.com", emails)
    assert len(got) == MOST == 10 and [found.po_number for found in got] == numbers[10:0:-1]     # newest first, without the closed one
    assert {found.why for found in got} == {"sender"}
    failed = open_case(root, "confirmation", [madeup_out / "MU05_conf.pdf"], "250200", LATER)       # failed, not closed: still open
    assert run_case(failed, d).status == "failed" and closed_orders(root) == {"250211"}
    assert closed_orders(tmp_path / "no-cases") == set()


def test_the_sender_of_a_document_is_the_address_of_its_e_mail_unless_it_is_the_buyers_own(tmp_path, madeup_out):
    """item_sender reads the address a reply to the e-mail goes to, as the intake keeps it for a case (P26), and none for an e-mail of
    the aid's own side (the buyer forwarded it) or of a sender of the PO e-mails. email_text is the subject and the body."""
    mail = tmp_path / "mail.eml"
    email(mail, "Bevestiging PO 250101", madeup_out / "MU01_conf.pdf")
    assert item_sender(mail, ["buyer@example.com", None], []) == S07
    assert item_sender(mail, ["Sales@S07.example.com"], []) is None
    assert item_sender(mail, [], ["s07.example.com"]) is None and item_sender(mail, [], ["@s07.example.com"]) is None
    assert item_sender(mail, [], ["other.example.com"]) == S07 and item_sender(mail, [], ["example.com"]) == S07
    assert email_text(mail) == "Bevestiging PO 250101\nBijgaand onze bevestiging."
    assert email_text(tmp_path / "gone.eml") == "" and item_sender(tmp_path / "gone.eml", [], []) is None


# --- when the page gives no item code: the total and the number of lines (amendment 5) ---

def test_without_an_item_code_the_senders_orders_are_ranked_by_total_and_lines(tmp_path, madeup_out):
    """Amendment 5. A confirmation of S01 whose page names no item code of any order, but prints three lines and a total of 250,00,
    ranks the open orders of the sender's supplier by how close their total and their number of lines are: the order with three
    lines and that total first, then the ones that are close in one of the two or in both, the one that is far off in both last.
    `count` says how many of the two figures agree: the number of lines exactly, the total within one percent. With no total on
    the page the lines alone rank them (the newest filed first among equals), and with no lines the total alone."""
    d = deps(tmp_path, madeup_out)
    root, store, item = d.settings.cases_root, d.store, an_item()
    emails = {"S01": "sales@s01.example.com"}
    file_orders(store, tmp_path, {
        "250151": ("S01", [("KM-9101", "10", "400.00"), ("KM-9102", "2", "100.00"), ("KM-9103", "2", "100.00")]),        # 3 lines, 4400,00
        "250152": ("S01", [(f"KM-92{n:02d}", "1", "49.80") for n in range(5)]),                                          # 5 lines, 249,00
        "250153": ("S01", [("KM-9301", "1", "100.00"), ("KM-9302", "1", "100.00"), ("KM-9303", "1", "52.00")]),          # 3 lines, 252,00
        "250154": ("S01", [("KM-9401", "1", "10.00")])})                                                                 # 1 line, 10,00
    for number, days in (("250101", 3), ("250151", 2), ("250152", 1), ("250153", 0), ("250154", -1)):
        filed_on(store, number, "v1" if number == "250101" else "e1", NOW - timedelta(days=days))
    body = [row.replace(" KM-1001", "").replace(" KM-1002", "").replace(" KM-1003", "").replace(" 250101", "")      # no code, no number
            for row in page_of(madeup_out / "MU01_conf.pdf").splitlines()]
    page = "\n".join([*body, "Totaal EUR 250,00"])
    assert "KM-" not in page and "250101" not in page and page_figures(page) == Figures(Decimal("250.00"), 3)
    got = likely_orders(root, store, item, page, "sales@s01.example.com", emails)
    assert got == [Likely("250101", "sender", 2), Likely("250153", "sender", 2), Likely("250152", "sender", 1),
                   Likely("250151", "sender", 1), Likely("250154", "sender", 0)]
    only_lines = "\n".join(body)                                                # no total on the page: the lines alone decide
    assert page_figures(only_lines) == Figures(None, 3)
    assert [found.po_number for found in likely_orders(root, store, item, only_lines, "sales@s01.example.com", emails)] == [
        "250153", "250151", "250101", "250152", "250154"]                       # three at the same distance: the newest filed first
    only_total = "Orderbevestiging\nTotaal 4.400,00"                            # a total and no lines: the total alone decides
    assert page_figures(only_total) == Figures(Decimal("4400.00"), None)
    assert likely_orders(root, store, item, only_total, "sales@s01.example.com", emails)[0] == Likely("250151", "sender", 1)
    assert page_figures("") == Figures(None, None)
    none_given = likely_orders(root, store, item, "Orderbevestiging", "sales@s01.example.com", emails)
    assert [found.po_number for found in none_given] == ["250154", "250153", "250152", "250151", "250101"]    # no figures: the newest first


def test_the_figures_of_a_page_are_read_whatever_the_form_of_its_numbers():
    """The total is the amount on the line that holds a word for a total, the smallest when there are several (the order's total is
    net), none on a line that says it holds the VAT; the lines are the rows that count 1, 2, 3 as their position and print an amount."""
    assert page_figures("Totaal 1.234,50") == Figures(Decimal("1234.50"), None)
    assert page_figures("Total 1,234.50") == Figures(Decimal("1234.50"), None)
    assert page_figures("Gesamtbetrag 1234,5\nSumme 99,00") == Figures(Decimal("99.00"), None)
    assert page_figures("Totaal excl. BTW 1.000,00\nBTW 21% 210,00\nTotaal incl. BTW 1.210,00") == Figures(Decimal("1000.00"), None)
    assert page_figures("Subtotaal 10,00") == Figures(None, None)
    rows = "Pos Omschrijving Aantal Prijs\n1 Bout 4 st 2,50\n2 Moer 4 st 1,25\n4 Ring 1 st 0,10\n3 Veer 2 st 3,00"
    assert page_figures(rows) == Figures(None, 3)                               # the chain 1, 2, 3 counts; 4 stood before 3
    assert page_figures("1 Bout\n2 Moer") == Figures(None, None)                # rows without an amount are no lines


# --- what the buyer is warned of when he chooses an order (amendment 5) ---

def test_the_choice_warns_when_the_document_names_another_order_or_another_supplier(tmp_path, madeup_out):
    """Amendment 5. The document is the made-up confirmation of S01 for order 250101, forwarded in an e-mail of S07. Chosen for its
    own order, nothing but the sender's supplier is another (S07). Chosen for the order 250107, of S07, the document names another
    order (250101) and another supplier (S01, named on its page). An order that is not held names no supplier to compare, and a
    number that the document names but the store does not hold counts as another order as well."""
    d = deps(tmp_path, madeup_out)
    root, store = d.settings.cases_root, d.store
    emails = {"S01": "sales@s01.example.com", "S07": S07}
    text = "Bevestiging PO 250101\n" + page_of(madeup_out / "MU01_conf.pdf")
    pattern = d.settings.po_number_pattern
    assert doubts(root, store, text, "sales@s01.example.com", "250101", pattern, emails) == []
    assert doubts(root, store, text, S07, "250101", pattern, emails) == [Doubt("sender", ("S07",), "S01")]
    assert doubts(root, store, text, S07, "250107", pattern, emails) == [Doubt("order", ("250101",), "S07"), Doubt("document", ("S01",), "S07")]
    assert doubts(root, store, text, "sales@s01.example.com", "250107", pattern, emails) == [
        Doubt("order", ("250101",), "S07"), Doubt("sender", ("S01",), "S07")]           # the same supplier twice is said once
    assert doubts(root, store, text, None, "250101", pattern, None) == []
    assert doubts(root, store, text, None, "999999", pattern, emails) == []
    both = "Bevestiging PO 250101 en PO 250102\n" + page_of(madeup_out / "MU01_conf.pdf")
    assert doubts(root, store, both, None, "250101", pattern, None) == [Doubt("order", ("250102",), "S01")]   # it names another as well
    assert doubts(root, store, "Uw referentie 250102.", None, "250101", pattern, None) == [Doubt("order", ("250102",), "S01")]   # a held number
    assert doubts(root, store, "Inkooporder 999999", None, "250101", pattern, None) == [Doubt("order", ("999999",), "S01")]       # one not held


def test_a_review_item_shows_its_likely_order_beside_it(tmp_path, madeup_out):
    """On the tab "Beoordelen" the document left to the buyer has the order that is likely first in the frame of the purchase order
    beside it, and under "Bij welke inkooporder hoort dit?" the likely orders, each a press with its reason in words; the field "Andere
    inkooporder" offers them too, with the first chosen, and takes any held order typed (without a likely order it asks the question
    itself); the button "Als bevestiging bij deze inkooporder openen" stands under it. The e-mail that
    names two orders offers both and then the orders of its sender (S07, by the settings); a photo with nothing but its sender
    offers the open orders of S07; a scan with neither text nor sender offers none, and its frame stays hidden. A case, and no case,
    show no field."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    in_review, _ = run(d, madeup_out, "MU07", "250107")
    pdf = lambda number: d.store.as_it_stands(number).pdf_path                        # noqa: E731
    show = handler_of(page, "show").fn
    shown = show(ids[MANY], "nl")
    assert shown[2] == NO_PAGES                                              # show gives the document's pages; the order comes with placing_shown
    placing_of = called(page, "placing_shown", ids[MANY], "nl")
    beside = placing_of["Inkooporder"]
    assert beside["visible"] is True and [image.tobytes() for image in beside["value"]] == images_of(pdf("250101"))
    assert [image.tobytes() for image in shown[1]] == images_of(madeup_out / "MU01_conf.pdf")      # the document stays in its frame
    choice = placing_of["review-place-choice"]
    assert choice["choices"] == [("Inkooporder 250101 (S01)", "250101"), ("Inkooporder 250102 (S02)", "250102"), ("Inkooporder 250107 (S07)", "250107")]
    reasons = placing_of["review-place-why"]                              # the whole reason of each order stands with its press (finding 9)
    assert reasons == {"__type__": "update", "visible": True, "value": (
        f'<p class="ia-place-why-head">{NL["place_reasons_title"]}</p><ul class="ia-place-why">'
        + order_press("250101", "Inkooporder 250101 (S01)", NL["place_why:number_codes"].format(count=3))
        + order_press("250102", "Inkooporder 250102 (S02)", NL["place_why:number"])
        + order_press("250107", "Inkooporder 250107 (S07)", NL["place_why:sender"]) + "</ul>")}
    assert NL["place_reasons_title"] == "Bij welke inkooporder hoort dit?" and EN["place_reasons_title"] == "Which purchase order does this belong to?"
    assert choice["value"] == "250101" and choice["label"] == "Andere inkooporder" == NL["place_choice"]
    assert (NL["place_go"], EN["place_go"]) == ("Als bevestiging bij deze inkooporder openen", "Open as a confirmation of this purchase order")
    assert NL["place_why:codes"].format(count=3, total=3) == "3 van de 3 artikelcodes staan op het document"
    assert placing_of["review-place"] == {"__type__": "update", "visible": True}
    note = (NL["place_warn:order"].format(names="250102") + "\n\n" + NL["place_warn:sender"].format(names="S07", supplier="S01"))
    assert placing_of["review-place-warn"] == {"__type__": "update", "value": note, "visible": True}
    english = called(page, "placing_shown", ids[MANY], "en")["review-place-choice"]
    assert english["label"] == "Another purchase order" and english["choices"][1][0] == "Purchase order 250102 (S02)"
    photo = called(page, "placing_shown", ids[PHOTO], "nl")
    assert photo["review-place-choice"]["choices"] == [("Inkooporder 250107 (S07)", "250107")]
    assert photo["review-place-choice"]["value"] == "250107" and photo["review-place-warn"] == {"__type__": "update", "value": "", "visible": False}
    assert [image.tobytes() for image in photo["Inkooporder"]["value"]] == images_of(pdf("250107"))
    scan = called(page, "placing_shown", ids[SCAN], "nl")
    assert scan["review-place"]["visible"] is True and scan["review-place-choice"]["choices"] == [] and scan["review-place-choice"]["value"] is None
    assert scan["review-place-choice"]["label"] == NL["place_reasons_title"]                  # no order above the field: it asks the question itself
    assert scan["review-place-warn"] == {"__type__": "update", "value": "", "visible": False} and scan["Inkooporder"] == NO_PAGES
    for case_id in (None, "", in_review.case_id):                                       # no case, or a case: no field
        assert called(page, "placing_shown", case_id, "nl")["review-place"] == HIDDEN
    picked = called(page, "place_picked", "250102", ids[MANY], "nl")                      # the buyer chooses another order: its pages follow
    assert [image.tobytes() for image in picked["Inkooporder"]["value"]] == images_of(pdf("250102")) and picked["Inkooporder"]["visible"] is True
    assert picked["review-place-warn"]["value"].startswith("**Let op:** het document noemt een andere inkooporder: 250101")
    typed = called(page, "place_picked", "250103", ids[SCAN], "nl")                       # a held order typed by the buyer
    assert [image.tobytes() for image in typed["Inkooporder"]["value"]] == images_of(pdf("250103"))
    assert typed["review-place-warn"] == {"__type__": "update", "value": "", "visible": False}
    unknown = called(page, "place_picked", "999999", ids[SCAN], "nl")                     # one the assistant does not hold
    assert unknown["Inkooporder"] == NO_PAGES
    assert unknown["review-place-warn"] == {"__type__": "update", "value": NL["place_unknown"].format(po="999999"), "visible": True}
    assert called(page, "place_picked", None, ids[SCAN], "nl")["Inkooporder"] == NO_PAGES
    assert called(page, "place_picked", "250107", in_review.case_id, "nl")["Inkooporder"] == {"__type__": "update"}      # a case: left alone


def test_the_buyers_press_opens_the_document_as_a_confirmation_and_takes_it_off_the_list(tmp_path, madeup_out):
    """"Als bevestiging bij deze inkooporder openen" opens a case for the document with the order chosen or typed, which the runner
    then reads and compares (the case has no result yet), marks the document handled, and says so in the answer line; the case list
    no longer holds the document. Nothing chosen, an order the assistant does not hold and a document that is no longer on this PC
    are answered and open nothing."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    root = d.settings.cases_root
    before = set(root.glob("*"))
    assert called(page, "item_placed", None, ids[MANY], "nl")["Markdown"] == NL["place_none"]
    assert called(page, "item_placed", "", ids[MANY], "nl")["Markdown"] == NL["place_none"]
    assert called(page, "item_placed", "999999", ids[MANY], "nl")["Markdown"] == NL["place_unknown"].format(po="999999")
    assert called(page, "item_placed", "250101", None, "nl")["Markdown"] == NL["refused"]
    assert set(root.glob("*")) == before and aid_status.look_item(root, ids[MANY]).handled_at is None
    answer = called(page, "item_placed", " 250101 ", ids[MANY], "nl")                     # the typed number is taken without its spaces
    assert answer["Markdown"] == NL["place_done"].format(file=_literal(MANY), po="250101")
    assert answer["Markdown"].startswith("Het document twee\\.eml\\/MU01\\_conf\\.pdf is geopend als bevestiging bij inkooporder 250101.")
    [case_dir] = list(root.glob("250101_*"))
    case = load_case(root, case_dir.name)
    assert (case.po_number, case.po_found_by, case.kind) == ("250101", BUYER, "confirmation")
    assert [found.name for found in case.input_files] == ["MU01_conf.pdf"]
    assert case.input_files[0].read_bytes() == (madeup_out / "MU01_conf.pdf").read_bytes()
    assert not (case.root / "steps" / "08_result.json").exists()                          # the runner reads it at its next pass
    assert aid_status.look_item(root, ids[MANY]).handled_at == NOW and answer["Zaak"]["value"] is None
    assert ids[MANY] not in [value for _, value in answer["Zaak"]["choices"]] and len(answer["Zaak"]["choices"]) == 2
    assert called(page, "item_placed", "250101", ids[MANY], "nl")["Markdown"] == NL["refused"]      # it is handled: no second case
    assert len(list(root.glob("250101_*"))) == 1
    assert called(page, "placing_shown", ids[MANY], "nl")["review-place"] == HIDDEN                # on screen still, but no field of its own
    assert called(page, "place_picked", "250101", ids[MANY], "nl")["Inkooporder"] == NO_PAGES
    assert handler_of(page, "show").fn(ids[MANY], "nl")[2] == NO_PAGES
    typed = called(page, "item_placed", "250103", ids[SCAN], "en")                      # a held order typed: the scan, in English
    assert typed["Markdown"] == EN["place_done"].format(file=_literal(SCAN), po="250103") and len(list(root.glob("250103_*"))) == 1
    (d.settings.watched_folder / "processed" / "foto.eml").unlink()                    # the e-mail of the photo is gone from this PC
    gone = called(page, "item_placed", "250107", ids[PHOTO], "nl")["Markdown"]
    assert gone == NL["item_missing"].format(time="12-11-2026 09:01") and not list(root.glob("250107_*"))
    assert aid_status.look_item(root, ids[PHOTO]).handled_at is None and not (root / "tmp").exists()


def test_the_placing_controls_follow_the_language_switch(tmp_path, madeup_out):
    """The switch gives the field, its hint, its choices with their reasons, the warning and the button their words, and keeps the
    value, whose number the button names; it treats a case, and none, as nothing to show. The handler skips the queue, as the page's
    relabels do."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    relabel = handler_of(page, "placing_relabelled")
    assert relabel.queue is False and relabel.show_progress == "hidden"
    english = called(page, "placing_relabelled", "en", ids[MANY], "250101")
    assert english["review-place-choice"]["label"] == EN["place_choice"] and english["review-place-choice"]["info"] == EN["place_info"]
    assert english["review-place-choice"]["choices"][0] == ("Purchase order 250101 (S01)", "250101")
    assert order_press("250101", "Purchase order 250101 (S01)", EN["place_why:number_codes"].format(count=3)) in english["review-place-why"]["value"]
    assert english["review-place-why"]["visible"] is True and EN["place_reasons_title"] in english["review-place-why"]["value"]
    assert english["review-place-go"] == {"__type__": "update", "value": EN["place_go_order"].format(po="250101")}
    assert english["review-place-warn"]["value"] == (EN["place_warn:order"].format(names="250102") + "\n\n"
                                                     + EN["place_warn:sender"].format(names="S07", supplier="S01"))
    dutch = called(page, "placing_relabelled", "nl", ids[MANY], "250102")
    assert dutch["review-place-choice"]["label"] == NL["place_choice"] and dutch["review-place-go"]["value"] == NL["place_go_order"].format(po="250102")
    assert dutch["review-place-warn"]["value"].startswith("**Let op:** het document noemt een andere inkooporder: 250101")
    for case_id in (None, "no-such-case"):
        nothing = called(page, "placing_relabelled", "en", case_id, None)
        assert nothing["review-place-choice"]["choices"] == [] and nothing["review-place-warn"] == {"__type__": "update", "value": "", "visible": False}
        assert nothing["review-place-go"]["value"] == EN["place_go"]
    assert set(NL) == set(EN) and all(f"place_{name}" in NL for name in ("choice", "info", "go", "none", "unknown", "done", "option"))


# --- an order number, a supplier or a file with marks is shown as text ---

def test_an_order_number_with_marks_is_shown_as_text(tmp_path, madeup_out):
    """Review focus 5. The number of an order, the name of a supplier and the name of a file may hold the marks of Markdown and of
    HTML: the warning and the answer line, which are Markdown, show them as they are (escaped), the field's choices, which are plain
    text, keep them as typed, and nothing is ever markup."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    root = d.settings.cases_root
    marked, firm = "2588_[x](y)", "*Acme* <b>BV</b>"
    file_orders(d.store, tmp_path, {marked: (firm, [("KM-9801", "5", "10.00")])})
    attachment = tmp_path / "Scan_[1](2)#.pdf"
    shutil.copy(madeup_out / "MU05_conf.pdf", attachment)
    item = mail_item(d, tmp_path, f"Bevestiging {marked} van {firm}", attachment, "Post [1].eml")
    assert item.file == "Post [1].eml/Scan_[1](2)#.pdf"
    chosen = called(page, "placing_shown", item.item_id, "nl")
    assert chosen["review-place-choice"]["choices"][0] == (f"Inkooporder {marked} ({firm})", marked)
    assert order_press(marked, f"Inkooporder {marked} ({firm})", NL["place_why:number"]) in chosen["review-place-why"]["value"]
    assert "<b>" not in chosen["review-place-why"]["value"] and "&lt;b&gt;BV&lt;/b&gt;" in chosen["review-place-why"]["value"]
    assert chosen["review-place-choice"]["value"] == marked
    assert chosen["review-place-warn"]["value"] == NL["place_warn:sender"].format(names="S07", supplier=_literal(firm))
    assert "\\*Acme\\*" in chosen["review-place-warn"]["value"] and "<b>" not in chosen["review-place-warn"]["value"]
    other = called(page, "place_picked", "250102", item.item_id, "nl")["review-place-warn"]["value"]
    assert other == "\n\n".join([NL["place_warn:order"].format(names=_literal(marked)), NL["place_warn:sender"].format(names="S07", supplier="S02"),
                                 NL["place_warn:document"].format(names=_literal(firm), supplier="S02")])
    assert "2588\\_\\[x\\]\\(y\\)" in other and "<b>" not in other
    answer = called(page, "item_placed", marked, item.item_id, "nl")["Markdown"]
    assert answer == NL["place_done"].format(file=_literal(item.file), po=_literal(marked))
    assert "<b>" not in answer and "[1]" not in answer
    [case_dir] = list(root.glob("2588*"))
    case = load_case(root, case_dir.name)
    assert case.po_number == marked and case.input_files[0].name == attachment.name


# --- placing an item ---

def test_placing_an_item_opens_its_case_and_handles_the_item(tmp_path, madeup_out):
    """place_item opens a case for the document of the item with the order given, as a confirmation, with the order found by "buyer",
    and notes the item handled at the given time, in the one file that notes it, and returns the case id. The case holds the document
    under its own name. Nothing else is written. A second press for the same item opens no second case, and an item that is handled,
    a document that is not the item's and an order that cannot be a folder are refused, writing nothing."""
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"watched_folder": tmp_path / "inbox"}))
    root = d.settings.cases_root
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    item = aid_status.look_item(root, ids[SCAN])
    document = tmp_path / "work" / "MU05_conf.pdf"
    document.parent.mkdir()
    shutil.copy(d.settings.watched_folder / "processed" / "MU05_conf.pdf", document)
    before = {found: found.read_bytes() for found in tmp_path.rglob("*") if found.is_file()}
    case_id = place_item(root, item, "250105", LATER, document)
    assert case_id == "250105_20261112T090100"
    after = {found: found.read_bytes() for found in tmp_path.rglob("*") if found.is_file()}
    assert sorted(found.relative_to(root).as_posix() for found in set(after) - set(before)) == [
        f"{case_id}/case.json", f"{case_id}/input/MU05_conf.pdf", aid_status.HANDLED_ITEMS_FILE]
    assert all(after[found] == before[found] for found in before)                                   # nothing that stood is changed
    case = load_case(root, case_id)
    assert (case.kind, case.po_number, case.po_found_by, case.sender) == ("confirmation", "250105", "buyer", None)
    assert case.input_files[0].read_bytes() == document.read_bytes()
    handled = aid_status.look_item(root, ids[SCAN])
    assert handled.state == "looked" and handled.handled_at == LATER
    marks = [json.loads(line) for line in (root / aid_status.HANDLED_ITEMS_FILE).read_text(encoding="utf-8").splitlines()]
    assert marks == [{"id": ids[SCAN], "file": SCAN, "time": "2026-11-12T09:00:00", "at": "2026-11-12T09:01:00"}]
    with pytest.raises(ValueError, match="handled"):
        place_item(root, item, "250105", LATER + timedelta(minutes=1), document)                      # the item is handled now
    assert len(list(root.glob("250105_*"))) == 1
    many = aid_status.look_item(root, ids[MANY])
    with pytest.raises(ValueError, match="not the document"):
        place_item(root, many, "250101", LATER, document)                                              # the bytes are another document's
    with pytest.raises(ValueError):
        place_item(root, many, "../250101", LATER, madeup_out / "MU01_conf.pdf")                       # no folder name
    assert not list(root.glob("250101_*")) and aid_status.look_item(root, ids[MANY]).handled_at is None
    with pytest.raises(ValueError, match="not a document"):
        place_item(root, an_item("niet-op-de-lijst.pdf"), "250101", LATER, madeup_out / "MU01_conf.pdf")


def test_a_case_may_open_with_several_files_one_of_which_is_the_document(tmp_path, madeup_out):
    """With the files of the case given in their order (the searchable copy of a scan first and then the original, as the intake of
    Task 4 opens the case of a scan), the case holds them in that order, and one of them must be the document the scan noted."""
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"watched_folder": tmp_path / "inbox"}))
    root = d.settings.cases_root
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    original, copy = work / "MU05_conf.pdf", work / "MU05_conf.copy.pdf"
    shutil.copy(d.settings.watched_folder / "processed" / "MU05_conf.pdf", original)
    shutil.copy(madeup_out / "MU02_conf.pdf", copy)                              # a stand-in for the copy: any other file
    with pytest.raises(ValueError, match="not the document"):
        place_item(root, aid_status.look_item(root, ids[MANY]), "250101", NOW, [copy, original])   # neither file is the e-mail's document
    assert not list(root.glob("250101_*"))
    case_id = place_item(root, aid_status.look_item(root, ids[SCAN]), "250105", NOW, [copy, original])
    assert [found.name for found in load_case(root, case_id).input_files] == ["MU05_conf.copy.pdf", "MU05_conf.pdf"]
    assert aid_status.look_item(root, ids[SCAN]).handled_at == NOW


def test_a_press_that_failed_after_the_case_opened_is_finished_by_the_next_one(tmp_path, madeup_out, monkeypatch):
    """The case is opened first and the item marked after it: when the mark cannot be written, the case stays, and the next press for
    the same order opens no second case but notes the item handled and returns the case of the first."""
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"watched_folder": tmp_path / "inbox"}))
    root = d.settings.cases_root
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    item = aid_status.look_item(root, ids[SCAN])
    document = tmp_path / "MU05_conf.pdf"
    shutil.copy(d.settings.watched_folder / "processed" / "MU05_conf.pdf", document)
    real, failing = placing._append_line, {"now": True}

    def flaky(path, line):
        if failing["now"]:
            raise PermissionError("held by another program")
        real(path, line)
    monkeypatch.setattr(placing, "_append_line", flaky)
    with pytest.raises(PermissionError):
        place_item(root, item, "250105", NOW, document)
    [first] = [found.name for found in root.glob("250105_*")]
    assert aid_status.look_item(root, ids[SCAN]).handled_at is None
    failing["now"] = False
    assert place_item(root, item, "250105", LATER, document) == first and [found.name for found in root.glob("250105_*")] == [first]
    assert aid_status.look_item(root, ids[SCAN]).handled_at == LATER


def test_the_description_of_an_order_names_its_supplier_and_why(tmp_path, madeup_out):
    """option_label words an order for the field's choices as the page shows it, short: the order and its supplier when it has one;
    option_reason says the whole reason in words in the language of the strings, for the line under the field; held says whether the
    store holds an order."""
    d = deps(tmp_path, madeup_out)
    assert option_label(d.store, Likely("250101", "codes", 3), NL) == "Inkooporder 250101 (S01)"
    assert option_reason(d.store, Likely("250101", "codes", 3), NL) == "Inkooporder 250101 (S01): 3 van de 3 artikelcodes staan op het document"
    assert option_label(d.store, Likely("250104", "codes", 25), EN) == "Purchase order 250104 (S04)"
    assert option_reason(d.store, Likely("250104", "codes", 25), EN) == "Purchase order 250104 (S04): 25 of the 32 item codes are on the document"
    assert option_reason(d.store, Likely("250107", "sender", 1), NL).endswith(NL["place_why:sender_one"])
    assert option_reason(d.store, Likely("250107", "sender", 2), EN).endswith(EN["place_why:sender_two"])
    file_orders(d.store, tmp_path, {"250199": ("", [("KM-9901", "1", "1.00")])})
    assert option_label(d.store, Likely("250199", "number", 0), NL) == "Inkooporder 250199"
    assert option_reason(d.store, Likely("250199", "number", 0), NL) == f"Inkooporder 250199: {NL['place_why:number']}"
    assert held(d.store, "250101") and held(d.store, "250199") and not held(d.store, "999999") and not held(d.store, "../x") and not held(d.store, "")


# --- the order beside a case that has no selected version ---

def test_a_failed_case_shows_its_order(tmp_path, madeup_out):
    """A case that failed before its version was chosen holds the order of its PO number in step 01, and the page shows it beside the
    supplier's document, as the store holds it now: the latest PDF version, with no mark on it. A case for which the run could not
    choose a version (the confirmation quotes a version that is not stored) shows it too, and a case without a PO number, or whose
    order the store does not hold, shows none; a case with a selected version shows it marked, as before."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    failed, result = run(d, madeup_out, "MU05", "250105")
    assert result.status == "failed" and result.version is None
    pdf = d.store.versions("250105")[-1].pdf_path
    view = load_case_view(failed, d.store)
    assert view.po_pages == [render_page(pdf, 1, dpi=DPI)] and view.po_marks == [] and view.doc_marks == []
    assert load_case_view(failed).po_pages == view.po_pages                       # no store given: the order as step 01 holds it
    assert load_case_view(failed, PoStore(tmp_path / "lost")).po_pages == view.po_pages      # a store that has lost the order: so it is too
    shown = handler_of(page, "show").fn(failed.case_id, "nl")
    assert shown[2]["visible"] is True and [image.tobytes() for image in shown[2]["value"]] == images_of(pdf) and len(shown[1]) == 1
    only_v2 = d.model_copy(update={"store": PoStore(tmp_path / "only-v2")})
    only_v2.store.add(madeup_out / "MU03_po_v2.pdf")
    quoted, result = run(only_v2, madeup_out, "MU03", "250103", now=LATER)
    assert result.version.version is None and result.version.reason == "quotes version 1, which is not stored"
    latest = d.store.versions("250103")[-1]
    assert latest.version == 2 and load_case_view(quoted, d.store).po_pages == [render_page(latest.pdf_path, 1, dpi=DPI)]
    assert [image.tobytes() for image in handler_of(page, "show").fn(quoted.case_id, "nl")[2]["value"]] == images_of(latest.pdf_path)
    numberless, first = run(without_po(d, tmp_path), madeup_out, "MU02", None, now=LATER + timedelta(minutes=1))
    unknown, second = run(without_po(d, tmp_path), madeup_out, "MU01", "999999", now=LATER + timedelta(minutes=2))
    assert first.version.version is None and second.version.version is None and numberless.po_number is None
    for case in (numberless, unknown):
        assert load_case_view(case, d.store).po_pages == [] and load_case_view(case).po_pages == []
    assert handler_of(page, "show").fn(unknown.case_id, "nl")[2] == NO_PAGES              # it has a PO number the store does not hold
    # a case opened without a PO number has the order that is likely first beside its document, which the page finds (P31, Task 12a, row
    # 1.9; before it showed none): the view of the case holds no such page, the page adds them
    assert handler_of(page, "show").fn(numberless.case_id, "nl")[2] == NO_PAGES
    shown = called(page, "placing_shown", numberless.case_id, "nl")["Inkooporder"]
    assert shown["visible"] is True and [image.tobytes() for image in shown["value"]] == images_of(d.store.as_it_stands("250102").pdf_path)
    reviewed, _ = run(d, madeup_out, "MU07", "250107", now=LATER + timedelta(minutes=3))       # a selected version stays as it was, marked
    marked = load_case_view(reviewed, d.store)
    assert marked.po_marks and len(marked.po_pages) == 1


def test_a_failed_case_whose_order_is_a_look_from_an_export_shows_no_order_pages(tmp_path, madeup_out):
    """The order that the store holds as a look from an export only has no PDF: a case that failed for such a PO shows no page, and
    raises nothing."""
    d = deps(tmp_path, madeup_out)
    file_orders(d.store, tmp_path, {"250188": ("S01", [("KM-1001", "10", "12.50")])})
    case, result = run(d, madeup_out, "MU05", "250188")
    assert result.status == "failed" and load_case_view(case, d.store).po_pages == [] and load_case_view(case).po_pages == []


# --- P31, Task 12a, row 1.7: a file that stays in the watched folder as an error is a review item, and its document is there ---

def stuck_item(d, madeup_out: Path, name: str = "Inkooporder 250101.pdf"):
    """A purchase order PDF that the layout of the settings does not fit, put into the watched folder: it stays there as an error, and
    after three passes of the runner it is a review item. Returns the item."""
    from aid.runner import _Loop, _pass
    from aid.tests.helpers import ANDERS_LAYOUT
    inbox = d.settings.watched_folder
    inbox.mkdir(parents=True, exist_ok=True)
    shutil.copy(madeup_out / "MU01_po_v1.pdf", inbox / name)
    loop = _Loop(d.model_copy(update={"settings": d.settings.model_copy(update={"po_layout": ANDERS_LAYOUT, "stuck_files_to_review": True})}))
    for _ in range(3):
        _pass(loop)
    [item] = [one for one in aid_status.review_items(d.settings.cases_root, NOW) if one.reason == "stuck"]
    return item


def test_a_stuck_file_shows_its_own_words_and_its_document_from_the_watched_folder(tmp_path, madeup_out):
    """On the tab "Beoordelen" a file that stayed in the watched folder as an error for three passes is a document left to the buyer
    ("Zelf bekijken") with its own words, and its pages are those of the file where it lies, in the watched folder, since the aid did
    not file it away; it is not "no longer on this PC". Once the runner sets it aside after STAY_DAYS days, the file lies in
    processed/ and the page finds it there. The list and the strip count it as any document that waits. A file whose bytes are not
    the item's, put there under the name later, is no document of the item."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    item = stuck_item(d, madeup_out)
    assert (item.file, item.reason, item.state) == ("Inkooporder 250101.pdf", "stuck", "look")
    framed = called(page, "case_framed", item.item_id, "nl")
    notice = "**De assistent kan dit bestand niet lezen; het staat nog in zijn map.**  \nVerwerk het document zelf in Exact."
    assert framed["review-failed"] == {"__type__": "update", "value": notice, "visible": True} and "niet meer op deze pc" not in notice
    assert called(page, "failed_relabel", "en", item.item_id)["review-failed"]["value"] == (
        "**The assistant cannot read this file; it is still in its folder.**  \nHandle the document yourself in Exact.")
    shown = handler_of(page, "show").fn(item.item_id, "nl")
    assert [image.tobytes() for image in shown[1]] == images_of(madeup_out / "MU01_po_v1.pdf")
    assert called(page, "queue_ticked", "nl", None, None)["Zaak"]["choices"] == [
        (f"Document {item.file}: zelf bekijken, 12-11-2026 09:00", item.item_id)]
    from aid.runner import STAY_DAYS, _Loop, _pass
    from aid.tests.helpers import ANDERS_LAYOUT
    later = d.model_copy(update={"settings": d.settings.model_copy(update={"po_layout": ANDERS_LAYOUT}),
                                 "clock": lambda: NOW + timedelta(days=STAY_DAYS + 1)})
    _pass(_Loop(later))                                                             # a pass 31 days later sets the file aside
    inbox = d.settings.watched_folder
    assert not (inbox / item.file).exists() and (inbox / "processed" / item.file).is_file()
    assert [image.tobytes() for image in handler_of(page, "show").fn(item.item_id, "nl")[1]] == images_of(madeup_out / "MU01_po_v1.pdf")
    assert called(page, "case_framed", item.item_id, "nl")["review-failed"]["value"] == notice
    assert aid_status.look_item(d.settings.cases_root, item.item_id).state == "look"
    (inbox / "processed" / item.file).write_bytes(b"another content under the same name")            # the item names the bytes it was
    assert "niet meer op deze pc" in called(page, "case_framed", item.item_id, "nl")["review-failed"]["value"]


def test_the_field_that_places_a_document_is_not_offered_for_a_stuck_file(tmp_path, madeup_out):
    """A file that the aid could not read is no document to place on an order: the field of the placing is hidden for it, its press is
    refused and opens no case. The order that its text names is shown beside it all the same (the second reader's finding 3, in
    test_a_stuck_file_shows_the_order_its_text_names_but_no_field). Every other document that waits keeps the field."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    item = stuck_item(d, madeup_out)
    root = d.settings.cases_root
    before = set(root.glob("*"))
    assert called(page, "placing_shown", item.item_id, "nl")["review-place"] == HIDDEN
    assert called(page, "placing_shown", ids[MANY], "nl")["review-place"] == {"__type__": "update", "visible": True}
    assert called(page, "item_placed", "250101", item.item_id, "nl")["Markdown"] == NL["refused"]
    assert called(page, "place_picked", "250101", item.item_id, "nl")["Inkooporder"] == NO_PAGES          # as for a document that is handled
    assert called(page, "placing_relabelled", "en", item.item_id, "250101")["review-place-choice"]["choices"] == []
    assert handler_of(page, "show").fn(item.item_id, "nl")[2] == NO_PAGES
    assert set(root.glob("*")) == before and aid_status.look_item(root, item.item_id).handled_at is None


def test_a_stuck_e_mail_is_found_in_the_watched_folder_and_shows_no_page(tmp_path, madeup_out):
    """The file that stays may be an e-mail, whose attachment raised: the page finds the e-mail in the watched folder (the item names
    the file, not its attachment), says why it is left to the buyer and not that it is gone, and shows no page, since an e-mail has none."""
    from email.message import EmailMessage
    from aid.runner import _Loop, _pass
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    inbox = d.settings.watched_folder
    inbox.mkdir(parents=True, exist_ok=True)
    mail = EmailMessage()
    mail["From"], mail["To"], mail["Subject"] = "sales@s07.example.com", "aid@example.com", "Bevestiging"
    mail.set_content("Bijgaand onze bevestiging.")
    mail.add_attachment(b"not a PDF", maintype="application", subtype="pdf", filename="kapot.pdf")
    (inbox / "m.eml").write_bytes(bytes(mail))
    loop = _Loop(d.model_copy(update={"settings": d.settings.model_copy(update={"stuck_files_to_review": True})}))     # the setting of row 1.7
    for _ in range(3):
        _pass(loop)
    [item] = aid_status.review_items(d.settings.cases_root, NOW)
    assert (item.file, item.reason) == ("m.eml", "stuck")
    assert called(page, "case_framed", item.item_id, "nl")["review-failed"]["value"] == "**De assistent kan dit bestand niet lezen; het staat nog in zijn map.**  \nVerwerk het document zelf in Exact."
    assert handler_of(page, "show").fn(item.item_id, "nl")[1] == []


# --- P31, Task 12a, row 1.9: the order beside a case opened without a PO number, and placing it ---

SENDER = "sales@s07.example.com"


def numberless(d, tmp_path: Path, madeup_out: Path, case_id: str = "MU02", at: datetime = LATER, sender: str | None = None):
    """A confirmation that prints no PO number (the made-up one of `case_id` drawn without its reference), opened without a PO number
    and run with a store that holds no order, as the runner runs a case that the scan could not place: in review, no version chosen,
    nothing done on it. The page's store holds the made-up orders."""
    from aid.review.close import checked_again
    pdf = drawn_confirmation(tmp_path / f"{case_id}_zonder_nummer.pdf", case_id, drop=("po_reference",))
    case = open_case(d.settings.cases_root, "confirmation", [pdf], None, at, sender=sender)
    result = run_case(case, without_po(d, tmp_path))
    assert result.status == "review" and result.version.version is None and checked_again(case) == "po"
    return case


def test_a_case_opened_without_a_po_number_shows_the_order_that_is_likely_first_beside_its_document(tmp_path, madeup_out):
    """Row 1.9. A case that was opened without a PO number, in review, has the order its document most likely belongs to in the frame of
    the purchase order beside the document (the order whose item codes stand on its first page, by likely_orders), as a document left to
    the buyer has it, and under "Bij welke inkooporder hoort dit?" the likely orders and their reasons, the first chosen in the field, and
    the button that places it: the same controls (review-place) as a review item has. With a sender kept with the case (P26) the
    open orders of the supplier its address names follow the order the codes give."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    case = numberless(d, tmp_path, madeup_out)
    pdf = lambda number: d.store.as_it_stands(number).pdf_path                          # noqa: E731
    shown = handler_of(page, "show").fn(case.case_id, "nl")
    assert [image.tobytes() for image in shown[1]] == images_of(case.input_files[0]) and shown[-1] == "" and shown[2] == NO_PAGES
    beside = called(page, "placing_shown", case.case_id, "nl")["Inkooporder"]
    assert beside["visible"] is True and [image.tobytes() for image in beside["value"]] == images_of(pdf("250102"))
    chosen = called(page, "placing_shown", case.case_id, "nl")
    assert chosen["review-place"] == {"__type__": "update", "visible": True}
    assert chosen["review-place-choice"]["choices"] == [("Inkooporder 250102 (S02)", "250102")]
    assert order_press("250102", "Inkooporder 250102 (S02)", "2 van de 2 artikelcodes staan op het document") in chosen["review-place-why"]["value"]
    assert chosen["review-place-choice"]["value"] == "250102" and chosen["review-place-choice"]["label"] == NL["place_choice"]
    assert chosen["review-place-warn"] == {"__type__": "update", "value": "", "visible": False}
    english = called(page, "placing_shown", case.case_id, "en")["review-place-choice"]
    assert english["choices"] == [("Purchase order 250102 (S02)", "250102")] and english["label"] == EN["place_choice"]
    other = numberless(d, tmp_path, madeup_out, at=LATER + timedelta(minutes=1), sender=SENDER)           # a case that kept its sender
    chosen = called(page, "placing_shown", other.case_id, "nl")
    assert [image.tobytes() for image in chosen["Inkooporder"]["value"]] == images_of(pdf("250102"))
    assert [value for _, value in chosen["review-place-choice"]["choices"]] == ["250102", "250107"] and chosen["review-place-choice"]["value"] == "250102"
    assert chosen["review-place-warn"]["value"] == NL["place_warn:sender"].format(names="S07", supplier="S02")
    picked = called(page, "place_picked", "250107", other.case_id, "nl")                                    # the buyer chooses another order
    assert [image.tobytes() for image in picked["Inkooporder"]["value"]] == images_of(pdf("250107")) and picked["Inkooporder"]["visible"] is True
    assert picked["review-place-warn"]["value"] == NL["place_warn:document"].format(names="S02", supplier="S07")      # the page names S02
    typed = called(page, "place_picked", "250103", other.case_id, "nl")                                     # a held order typed by the buyer
    assert [image.tobytes() for image in typed["Inkooporder"]["value"]] == images_of(pdf("250103"))
    assert called(page, "place_picked", "999999", other.case_id, "nl")["review-place-warn"]["value"] == NL["place_unknown"].format(po="999999")
    switched = called(page, "placing_relabelled", "en", other.case_id, "250107")
    assert switched["review-place-choice"]["label"] == EN["place_choice"] and [value for _, value in switched["review-place-choice"]["choices"]] == ["250102", "250107"]
    assert switched["review-place-choice"]["choices"][1][0] == "Purchase order 250107 (S07)"
    assert order_press("250107", "Purchase order 250107 (S07)", EN["place_why:sender"]) in switched["review-place-why"]["value"]
    assert switched["review-place-go"] == {"__type__": "update", "value": EN["place_go_order"].format(po="250107")}
    assert switched["review-place-warn"]["value"] == EN["place_warn:document"].format(names="S02", supplier="S07")


def test_a_case_with_a_po_number_or_with_something_done_on_it_is_offered_no_field(tmp_path, madeup_out):
    """The field and the order beside the document are for a case opened without a PO number that waits for the buyer with nothing
    done on it, the case the runner may link to an order that comes in (checked_again of aid/review/close.py). A case with a PO number
    of its own, one on which the buyer has decided something, a failed case, a closed case, a case that was replaced, and no case, get
    none, and their frames stay as they were."""
    from aid.review.app import decide
    from aid.review.close import finish_replaced
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    with_number, _ = run(d, madeup_out, "MU07", "250107")
    assert called(page, "placing_shown", with_number.case_id, "nl")["review-place"] == HIDDEN
    decided = numberless(d, tmp_path, madeup_out, at=LATER)
    item_id = load_case_view(decided).flags[0].item_id if load_case_view(decided).flags else load_case_view(decided).uncompared[0].item_id
    assert called(page, "placing_shown", decided.case_id, "nl")["review-place"] == {"__type__": "update", "visible": True}
    decide(decided, item_id, "unresolved")                                                                 # the buyer has begun on it
    assert called(page, "placing_shown", decided.case_id, "nl")["review-place"] == HIDDEN
    assert handler_of(page, "show").fn(decided.case_id, "nl")[2] == NO_PAGES
    assert called(page, "item_placed", "250102", decided.case_id, "nl")["Markdown"] == NL["refused"]
    assert called(page, "place_picked", "250102", decided.case_id, "nl")["Inkooporder"] == {"__type__": "update"}
    gone = numberless(d, tmp_path, madeup_out, at=LATER + timedelta(minutes=1))
    finish_replaced(gone, "250102_20261112T090500", LATER, "nl")
    assert called(page, "placing_shown", gone.case_id, "nl")["review-place"] == HIDDEN
    failed, result = run(d, madeup_out, "MU05", "250105", now=LATER + timedelta(minutes=2))
    assert result.status == "failed" and called(page, "placing_shown", failed.case_id, "nl")["review-place"] == HIDDEN
    for case_id in (None, "", "no-such-case"):
        assert called(page, "placing_shown", case_id, "nl")["review-place"] == HIDDEN
    assert called(page, "placing_relabelled", "nl", decided.case_id, "250102")["review-place-choice"]["choices"] == []


def test_the_buyers_press_opens_a_new_case_on_the_order_chosen_and_replaces_the_case_without_a_number(tmp_path, madeup_out):
    """"Als bevestiging bij deze inkooporder openen" on a case opened without a PO number opens a new case for the same document with
    the order chosen or typed, found by "buyer", with the sender the case kept, which the runner reads at its next pass, and finishes
    the case it replaces as the runner finishes a case it links to an order (closed, no supplier, the record "replaced" naming the
    new case), so that the list offers the new case's order and no longer the old case. Nothing chosen, an order the assistant does not
    hold, and a case that was decided meanwhile are answered and open nothing; a second press finds the case replaced."""
    from aid.review.app import list_open_cases
    from aid.review.close import replaced
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    root = d.settings.cases_root
    case = numberless(d, tmp_path, madeup_out, sender=SENDER)
    before = set(root.glob("*"))
    assert called(page, "item_placed", None, case.case_id, "nl")["Markdown"] == NL["place_none"]
    assert called(page, "item_placed", "999999", case.case_id, "nl")["Markdown"] == NL["place_unknown"].format(po="999999")
    assert called(page, "item_placed", "../250102", case.case_id, "nl")["Markdown"] == NL["place_unknown"].format(po=_literal("../250102"))
    assert set(root.glob("*")) == before and not replaced(case)
    answer = called(page, "item_placed", " 250102 ", case.case_id, "nl")                                   # the typed number is taken without spaces
    name = case.input_files[0].name
    assert answer["Markdown"] == NL["place_done"].format(file=_literal(name), po="250102") and answer["Zaak"]["value"] is None
    [new_dir] = [found for found in root.glob("250102_*")]
    new = load_case(root, new_dir.name)
    assert (new.kind, new.po_number, new.po_found_by, new.sender) == ("confirmation", "250102", BUYER, SENDER)
    assert [found.name for found in new.input_files] == [name] and new.input_files[0].read_bytes() == case.input_files[0].read_bytes()
    assert not (new.root / "steps" / "08_result.json").exists()                                            # the runner reads it at its next pass
    assert replaced(case) and CaseResult.model_validate(case.read_step("result")).status == "closed"
    assert case.read_step("close")["records"][0]["by"] == new.case_id and case.read_step("close")["records"][0]["action"] == "replaced"
    assert case.case_id not in [value for _, value in answer["Zaak"]["choices"]] and case.case_id not in [s.case_id for s in list_open_cases(root)]
    assert called(page, "item_placed", "250102", case.case_id, "nl")["Markdown"] == NL["refused"]           # replaced: no second case
    assert len(list(root.glob("250102_*"))) == 1 and called(page, "placing_shown", case.case_id, "nl")["review-place"] == HIDDEN
    assert not (root / "tmp").exists()


def test_placing_a_case_opens_the_case_and_finishes_the_old_one_and_is_finished_by_the_next_press_when_it_failed_half_way(
        tmp_path, madeup_out, monkeypatch):
    """place_case opens a case for the input files of the case, in their order, with the order given and found by "buyer", the case's
    sender and kind, and finishes the case as replaced at the time given; it returns the new case's id. It refuses, writing nothing,
    a case that has a PO number, one on which something was done, an order that cannot be the name of a folder; and when it fails
    after it opened the case, the next press opens no second case but finishes the old one, returning the first one's id."""
    from aid.review import close
    from aid.review.close import replaced
    d = deps(tmp_path, madeup_out)
    root = d.settings.cases_root
    case = numberless(d, tmp_path, madeup_out, sender=SENDER)
    with_number, _ = run(d, madeup_out, "MU07", "250107", now=LATER + timedelta(minutes=1))
    with pytest.raises(ValueError, match="PO number"):
        placing.place_case(root, with_number, "250102", LATER, "nl")
    with pytest.raises(ValueError):
        placing.place_case(root, case, "../250102", LATER, "nl")
    assert not list(root.glob("250102_*")) and not replaced(case) and not replaced(with_number)
    real, failing = close.finish_replaced, {"now": True}

    def flaky(old, by, now, language):
        if failing["now"]:
            raise PermissionError("held by another program")
        real(old, by, now, language)
    monkeypatch.setattr(close, "finish_replaced", flaky)
    with pytest.raises(PermissionError):
        placing.place_case(root, case, "250102", LATER, "nl")
    [first] = [found.name for found in root.glob("250102_*")]
    assert not replaced(case)
    failing["now"] = False
    assert placing.place_case(root, case, "250102", LATER + timedelta(minutes=2), "nl") == first and [found.name for found in root.glob("250102_*")] == [first]
    assert replaced(case) and case.read_step("close")["records"][0]["at"] == (LATER + timedelta(minutes=2)).isoformat()
    with pytest.raises(ValueError, match="done"):
        placing.place_case(root, case, "250102", LATER + timedelta(minutes=3), "nl")                    # replaced: something was done on it
    assert len(list(root.glob("250102_*"))) == 1


def test_a_new_case_is_opened_after_the_case_it_replaces(tmp_path, madeup_out):
    """The case that replaces another is opened at the page's clock, but never at or before the second the old case was opened in, so
    that it has an id of its own and is the later of the two (the runner's rule for the case it links; _not_before): here the old case
    was opened a minute after the clock of the page."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    root = d.settings.cases_root
    case = numberless(d, tmp_path, madeup_out, at=NOW + timedelta(minutes=5))
    answer = called(page, "item_placed", "250102", case.case_id, "nl")
    assert answer["Markdown"].startswith("Het document")
    [new_dir] = list(root.glob("250102_*"))
    assert new_dir.name == "250102_20261112T090501" and new_dir.name > case.case_id.replace("unknown", "250102")


def test_a_document_placed_from_an_e_mail_keeps_the_reply_address_when_the_setting_is_on(tmp_path, madeup_out):
    """Second reader's finding 6. place_case gave open_free the sender of the case, place_item gave it none, so that a document placed
    from its e-mail lost the address to answer to, which matters with sender_as_supplier_address (P26): with the setting on the case
    the press opens keeps the address the e-mail came from (item_sender, none for an e-mail of the aid's own side), as the case of a
    scanned e-mail keeps it; with the setting off it keeps none, as a case of the intake does. place_item itself keeps the sender it
    is given."""
    path, d, page, _ = sending_page(tmp_path, madeup_out, sender_as_supplier_address=True)
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    root = d.settings.cases_root
    called(page, "item_placed", "250101", ids[MANY], "nl", ids[MANY])
    [one] = list(root.glob("250101_*"))
    assert load_case(root, one.name).sender == SENDER
    (tmp_path / "off").mkdir()
    path, off, off_page, _ = sending_page(tmp_path / "off", madeup_out)
    ids = left_to_the_buyer(off, madeup_out, tmp_path / "off")
    called(off_page, "item_placed", "250101", ids[MANY], "nl", ids[MANY])
    [one] = list((tmp_path / "off" / "cases").glob("250101_*"))
    assert load_case(tmp_path / "off" / "cases", one.name).sender is None


# --- the second reader's findings 2 to 5 on the order beside a document and on placing it ---

def failed_numberless(d, tmp_path: Path, madeup_out: Path, case_id: str = "MU02", at: datetime = LATER, sender: str | None = None):
    """A confirmation that prints no PO number, opened without one, whose run failed because the reader could not read it (the
    probe test_p1.py of the second reader): a failed case with no PO number, nothing done on it. Returns the case."""
    pdf = drawn_confirmation(tmp_path / f"{case_id}_mislukt.pdf", case_id, drop=("po_reference",))
    case = open_case(d.settings.cases_root, "confirmation", [pdf], None, at, sender=sender)

    def unreadable(path, kind):
        raise RuntimeError("Copilot could not read this document")
    result = run_case(case, without_po(d, tmp_path).model_copy(update={"reader": unreadable}))
    assert result.status == "failed" and case.po_number is None
    return case


def test_a_failed_case_without_a_po_number_shows_its_likely_order_and_the_place_field(tmp_path, madeup_out):
    """Second reader's finding 2. A case that failed and was opened without a PO number has the likely orders of its document beside
    it and the field that places it, as a waiting case without a number has them: the order whose item codes stand on its first page
    (250102), the open orders of the sender's supplier after it, and the press opens a new case on the order chosen and finishes the
    failed case as replaced. A failed case that the buyer noted as handled, and one with a PO number, have none."""
    from aid.review.close import replaced
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    root = d.settings.cases_root
    case = failed_numberless(d, tmp_path, madeup_out, sender=SENDER)
    pdf = lambda number: d.store.as_it_stands(number).pdf_path                          # noqa: E731
    chosen = called(page, "placing_shown", case.case_id, "nl")
    assert chosen["review-place"] == {"__type__": "update", "visible": True}
    assert [value for _, value in chosen["review-place-choice"]["choices"]] == ["250102", "250107"] and chosen["review-place-choice"]["value"] == "250102"
    assert [image.tobytes() for image in chosen["Inkooporder"]["value"]] == images_of(pdf("250102"))
    assert called(page, "placing_relabelled", "en", case.case_id, "250107")["review-place-choice"]["choices"][0][0].startswith("Purchase order 250102")
    before = set(root.glob("*"))
    answer = called(page, "item_placed", "250102", case.case_id, "nl", case.case_id)
    assert answer["Markdown"] == NL["place_done"].format(file=_literal(case.input_files[0].name), po="250102")
    [new_dir] = [found for found in root.glob("250102_*") if found not in before]
    assert load_case(root, new_dir.name).po_found_by == BUYER and replaced(case)
    assert case.case_id not in [value for _, value in answer["Zaak"]["choices"]]
    handled = failed_numberless(d, tmp_path, madeup_out, case_id="MU03", at=LATER + timedelta(minutes=1))
    (handled.root / aid_status.HANDLED_FILE).write_text("{}", encoding="utf-8")                           # noted as handled by the buyer
    assert called(page, "placing_shown", handled.case_id, "nl")["review-place"] == HIDDEN
    assert called(page, "item_placed", "250102", handled.case_id, "nl", handled.case_id)["Markdown"] == NL["refused"]
    with pytest.raises(ValueError, match="done"):
        placing.place_case(root, handled, "250102", LATER + timedelta(minutes=2), "nl")


def test_a_stuck_file_shows_the_order_its_text_names_but_no_field(tmp_path, madeup_out):
    """Second reader's finding 3. A file that stayed in the watched folder as an error shows the order that is likely for it in the
    frame of the purchase order (its own text names 250101), as any document left to the buyer does, but the field that places a
    document stays hidden and its press is refused: a file the aid could not read is no confirmation to place."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    item = stuck_item(d, madeup_out)
    chosen = called(page, "placing_shown", item.item_id, "nl")
    assert chosen["review-place"] == HIDDEN
    assert [image.tobytes() for image in chosen["Inkooporder"]["value"]] == images_of(d.store.as_it_stands("250101").pdf_path)
    assert chosen["Inkooporder"]["visible"] is True
    assert called(page, "item_placed", "250101", item.item_id, "nl", item.item_id)["Markdown"] == NL["refused"]
    assert not (tmp_path / "cases" / "250101").exists()


def test_a_press_for_a_document_whose_field_was_filled_for_another_is_refused(tmp_path, madeup_out):
    """Second reader's finding 4. placing_shown tells which document the field was filled for (review-place-for); a press places only
    for the document that field was filled for. While the first OCR of document B runs, the field still holds the orders of A: the
    pair (A's order, B) is refused with the page's refusal and opens no case, and the field is cleared at once when the document
    changes (place_cleared), before placing_shown has finished."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    root = d.settings.cases_root
    shown = called(page, "placing_shown", ids[MANY], "nl")
    assert shown["State"] == ids[MANY] and called(page, "placing_shown", None, "nl")["State"] is None
    before = set(root.glob("*"))
    for filled_for in (ids[MANY], None, "", ids[PHOTO]):
        assert called(page, "item_placed", "250101", ids[SCAN], "nl", filled_for)["Markdown"] == NL["refused"]
    assert set(root.glob("*")) == before and aid_status.look_item(root, ids[SCAN]).handled_at is None
    assert called(page, "item_placed", "250101", ids[SCAN], "nl", ids[SCAN])["Markdown"] == NL["place_done"].format(file=_literal(SCAN), po="250101")
    cleared = called(page, "place_cleared")
    assert cleared["review-place-choice"] == {"__type__": "update", "choices": [], "value": None}
    assert cleared["review-place-warn"] == {"__type__": "update", "value": "", "visible": False} and cleared["State"] is None
    assert bound(page, "place_cleared")[0] == [("Zaak", "change")]
    [clear] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "place_cleared"]
    assert clear._id < handler_of(page, "placing_shown")._id                                       # it runs before the slow reading


def test_the_pages_of_a_document_are_shown_before_the_order_beside_it_is_read(tmp_path, madeup_out, monkeypatch):
    """Second reader's finding 5. show gives the pages of a document left to the buyer, and of a case opened without a PO number, at
    once: it reads no text for the order beside it (with scan_reading on that is the OCR of a whole scan, seconds a page). The order
    that is likely first comes in the following step, placing_shown, into the same frame."""
    from aid.review import page as page_module
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    case = numberless(d, tmp_path, madeup_out)
    reads = []
    real = page_module._item_read, page_module._case_read

    def counted_item(*args, **kwargs):
        reads.append("item")
        return real[0](*args, **kwargs)

    def counted_case(*args, **kwargs):
        reads.append("case")
        return real[1](*args, **kwargs)
    monkeypatch.setattr(page_module, "_item_read", counted_item)
    monkeypatch.setattr(page_module, "_case_read", counted_case)
    shown = handler_of(page, "show").fn(ids[MANY], "nl")
    assert [image.tobytes() for image in shown[1]] == images_of(madeup_out / "MU01_conf.pdf") and shown[2] == NO_PAGES and reads == []
    shown = handler_of(page, "show").fn(case.case_id, "nl")
    assert [image.tobytes() for image in shown[1]] == images_of(case.input_files[0]) and shown[2] == NO_PAGES and reads == []
    assert called(page, "placing_shown", ids[MANY], "nl")["Inkooporder"]["visible"] is True and reads == ["item"]


def test_the_reason_of_an_order_is_read_whole_above_the_field_at_1366_pixels(tmp_path, madeup_out):
    """Second reader's finding 9 (shot_item_a.png of the reader's probe): the field's choice read "Inkooporder 250101 (S01): het nummer van" at
    1366 pixels, the rest of the reason cut off by the field, which does not wrap. The choices are now short and the whole reason of each
    order stands in a block of its own above the field (review-place-why), a press to each, which wraps at the edge of the panel
    (overflow-wrap: break-word, never nowrap, never a width of its own) in the type of the other help of the panel, with the colours of the
    style variables. The block is empty and hidden while the field is."""
    from aid.review.view_case import CSS
    from aid.tests.css_rules import rule
    from aid.tests.test_review import by_elem_id, laid_out
    press, order, why = (rule(CSS, part) for part in (".case-order", ".case-order strong", ".case-order small"))
    assert order["overflow-wrap"] == why["overflow-wrap"] == "break-word" and press["color"] == "var(--ia-ink)" and why["color"] == "var(--ia-muted)"
    assert all("nowrap" not in value and "ellipsis" not in value for part in (press, order, why) for value in part.values())
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    shown = called(page, "placing_shown", ids[MANY], "nl")
    longest = max(len(label) for label, _ in shown["review-place-choice"]["choices"])
    assert longest < 30 and NL["place_why:number_codes"].format(count=3) in shown["review-place-why"]["value"]       # the field holds the short label only
    assert called(page, "placing_shown", ids[SCAN], "nl")["review-place-why"] == {"__type__": "update", "value": "", "visible": False}
    assert called(page, "placing_shown", None, "nl")["review-place-why"] == {"__type__": "update", "value": "", "visible": False}
    inside = [getattr(one, "elem_id", None) for one in laid_out(by_elem_id(page)["review-place"])]
    assert [one for one in inside if one] == ["review-place", "review-place-why", "review-place-choice", "review-place-warn", "review-place-go"]


# --- P31, Task 12a, row 1.5: the pictures of a JPEG or TIFF document left to the buyer are shown ---

def test_the_pictures_of_a_jpeg_or_tiff_file_are_shown_as_its_pages(tmp_path):
    """_pages of aid/review/app.py draws a PDF and takes a PNG as it is; a JPEG or TIFF file, which the scan reads while scan_reading is
    on, is drawn as PNG pictures too, a page for each frame of a TIFF file, each turned as its orientation tag says and no larger
    than PAGE_SIDE pixels on its longer side, so that the document left to the buyer is seen on the page. A file that is no picture
    shows none."""
    import io
    from PIL import Image
    from aid.review import app
    jpeg, tiff, big, broken = tmp_path / "foto.jpg", tmp_path / "scan.TIFF", tmp_path / "groot.tif", tmp_path / "kapot.tif"
    Image.new("RGB", (300, 400), (200, 30, 30)).save(jpeg, quality=95)
    first, second = Image.new("RGB", (300, 400), (255, 255, 255)), Image.new("RGB", (400, 300), (0, 0, 255))
    first.save(tiff, save_all=True, append_images=[second], compression="tiff_lzw")
    Image.new("RGB", (5000, 3000), "white").save(big, compression="tiff_lzw")
    broken.write_bytes(b"II*\x00\x08\x00\x00\x00 no picture")
    pages = app._pages(jpeg)
    assert len(pages) == 1 and pages[0][:8] == b"\x89PNG\r\n\x1a\n" and Image.open(io.BytesIO(pages[0])).size == (300, 400)
    two = [Image.open(io.BytesIO(page)) for page in app._pages(tiff)]
    assert [one.size for one in two] == [(300, 400), (400, 300)] and two[1].convert("RGB").getpixel((5, 5)) == (0, 0, 255)
    [large] = [Image.open(io.BytesIO(page)) for page in app._pages(big)]
    assert max(large.size) == app.PAGE_SIDE and large.size[0] / large.size[1] == pytest.approx(5000 / 3000, abs=0.01)
    assert app._pages(broken) == [] and app._pages(tmp_path / "not-there.tif") == []
    png = tmp_path / "pagina.png"
    Image.new("RGB", (30, 40), "white").save(png)
    assert app._pages(png) == [png.read_bytes()]                                          # a PNG is as it was


def test_a_tiff_left_to_the_buyer_shows_its_pictures_on_the_review_tab(tmp_path, madeup_out, monkeypatch):
    """A scan that is a TIFF file with a purchase order number and no item code of that order is left to the buyer (scan_reading on);
    chosen on the tab "Beoordelen" it shows the pictures of the file where the scan put it, in the supplier's frame, and the notice
    says why."""
    import io
    from PIL import Image
    from aid.sources.mailbox import scan_folder
    from aid.readers import ocr_text
    from aid.tests.test_mailbox import Says
    path, d, page, _ = sending_page(tmp_path, madeup_out, scan_reading=True)
    monkeypatch.setattr(ocr_text, "_engine", lambda: Says("S05", "Orderbevestiging", "Uw inkooporder 250105", "1 KM-9999 Filter 6 st 27,90"))
    inbox = d.settings.watched_folder
    inbox.mkdir(parents=True, exist_ok=True)
    frames = [Image.new("RGB", (1200, 1600), "white"), Image.new("RGB", (1200, 1600), (240, 240, 240))]
    frames[0].save(inbox / "scan.tif", save_all=True, append_images=frames[1:], compression="tiff_lzw")
    scan_folder(inbox, d.store, d.settings.cases_root, d.settings.model_copy(update={"scan_reading": True}), NOW)
    [item] = aid_status.review_items(d.settings.cases_root, NOW)
    assert (item.file, item.reason) == ("scan.tif", "unsure") and (inbox / "processed" / "scan.tif").is_file()
    shown = handler_of(page, "show").fn(item.item_id, "nl")
    assert [Image.open(io.BytesIO(png)).size if isinstance(png, bytes) else png.size for png in shown[1]] == [(1200, 1600), (1200, 1600)]
    assert called(page, "case_framed", item.item_id, "nl")["review-failed"]["value"] == (
        "**Op deze scan staat geen artikelcode van de inkooporder die de assistent las.**  \nVerwerk het document zelf in Exact.")


# --- a document left to the buyer that is a scan: the text of its searchable copy (package P31, Task 8, the open hook of Task 7) ---

CODES_ONLY = ("S05", "Datum: 22.10.2026", "1 KM-0501 Filterelement 10 micron 6 st 27,90")      # a scan whose copy holds an item code of 250105 and no keyword


def a_scan_item(d, tmp_path: Path, name: str = "bevestiging.png", in_a_mail: bool = False, at: datetime = NOW) -> aid_status.LookItem:
    """A scan that nobody could class, left to the buyer by the scan of the watched folder of `d`, whose engine is the stand-in the test has set (a
    picture with nothing on it, which the stand-in reads as it says): the item of the picture, alone in a folder of its own in `d`'s watched folder or
    as the attachment of an e-mail."""
    from aid.sources.mailbox import scan_folder
    from aid.tests.test_mailbox import blank_picture
    inbox, root = d.settings.watched_folder, d.settings.cases_root
    inbox.mkdir(parents=True, exist_ok=True)
    if in_a_mail:
        email(inbox / "m.eml", "Bevestiging", blank_picture(tmp_path / name))
    else:
        blank_picture(inbox / name)
    scan_folder(inbox, d.store, root, d.settings, at)
    [item] = aid_status.review_items(root, at)
    assert item.reason == "scan" and item.file == (f"m.eml/{name}" if in_a_mail else name)
    return item


@pytest.fixture
def says(monkeypatch):
    """The engine of the test is a stand-in that reads CODES_ONLY from any picture, and counts its readings."""
    from aid.readers import ocr_text
    from aid.tests.test_mailbox import Says
    engine = Says(*CODES_ONLY)
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    return engine


def test_a_scan_left_to_the_buyer_is_offered_the_orders_whose_codes_stand_on_its_copy(tmp_path, madeup_out, says):
    """Task 7 left a hook: a document left to the buyer that is a scan had no text (its original has no text layer), so its field rested on its sender.
    With scan_reading on the page reads the document through its searchable copy, as the intake does, and the likely orders come from the copy's text:
    the order whose item code stands on the scan is offered first with its reason in words, and its pages stand in the frame beside the scan. With
    scan_reading off nothing changes: no text, no order. The copy is made once for the document, however many times the page asks for its text."""
    path, d, page, _ = sending_page(tmp_path, madeup_out, scan_reading=True)
    item = a_scan_item(d, tmp_path)
    reads = says.reads                                                       # the intake's own copy
    expected = option_reason(d.store, Likely("250105", "codes", 1), NL)
    assert expected.startswith("Inkooporder 250105 (S05): 1 van de ") and expected.endswith(" artikelcodes staan op het document")
    shown = called(page, "placing_shown", item.item_id, "nl")
    assert order_press("250105", *expected.split(": ")) in shown["review-place-why"]["value"]
    assert shown["review-place-choice"]["choices"] == [(option_label(d.store, Likely("250105", "codes", 1), NL), "250105")] and shown["review-place-choice"]["value"] == "250105"
    assert shown["review-place"] == {"__type__": "update", "visible": True}
    english = called(page, "placing_shown", item.item_id, "en")["review-place-choice"]["choices"]
    assert english == [(option_label(d.store, Likely("250105", "codes", 1), EN), "250105")]
    beside = called(page, "placing_shown", item.item_id, "nl")["Inkooporder"]
    assert [image.tobytes() for image in beside["value"]] == images_of(d.store.as_it_stands("250105").pdf_path) and beside["visible"] is True
    called(page, "place_picked", "250105", item.item_id, "nl")
    called(page, "placing_relabelled", "en", item.item_id, "250105")
    assert says.reads == reads + 1                                           # one reading of the picture for all of them
    (tmp_path / "off").mkdir()
    off_path, off, off_page, _ = sending_page(tmp_path / "off", madeup_out)
    stays = a_scan_item(off, tmp_path / "off")
    assert called(off_page, "placing_shown", stays.item_id, "nl")["review-place-choice"]["choices"] == []
    assert called(off_page, "placing_shown", stays.item_id, "nl")["Inkooporder"] == NO_PAGES


def test_the_press_opens_a_scan_with_its_copy_the_original_and_the_record(tmp_path, madeup_out, says):
    """"Als bevestiging bij deze inkooporder openen" on a scan opens the case with the files the intake opens a scan's case with (package P31, Task 4):
    the searchable copy first and the original second, the record of the copy beside it in the case's input folder, so that every step reads the copy
    as it reads a PDF with text and the reader finds the original beside it, byte for byte, to send the service the picture. The case is the buyer's
    (found by "buyer"), the item is handled, and the press made no second reading of the picture."""
    from aid.readers.ocr_text import ocr_record
    from aid.readers.supplier_llm import reading_request
    path, d, page, _ = sending_page(tmp_path, madeup_out, scan_reading=True)
    item = a_scan_item(d, tmp_path)
    reads = says.reads
    called(page, "placing_shown", item.item_id, "nl")
    after_viewing = says.reads
    answer = called(page, "item_placed", "250105", item.item_id, "nl")
    assert answer["Markdown"] == NL["place_done"].format(file=_literal("bevestiging.png"), po="250105")
    [case_dir] = list(d.settings.cases_root.glob("250105_*"))
    case = load_case(d.settings.cases_root, case_dir.name)
    assert (case.po_number, case.po_found_by, case.kind) == ("250105", BUYER, "confirmation")
    copy, original = case.input_files
    assert (copy.name, original.name) == ("bevestiging.searchable.pdf", "bevestiging.png")
    assert original.read_bytes() == (d.settings.watched_folder / "processed" / "bevestiging.png").read_bytes()
    assert sorted(path.name for path in (case.root / "input").iterdir()) == ["bevestiging.png", "bevestiging.searchable.ocr.json", "bevestiging.searchable.pdf"]
    record = ocr_record(copy)
    assert (record.original, record.sha256) == ("bevestiging.png", item.sha256) and record.lines[-1].text == CODES_ONLY[-1]
    request = reading_request(copy)                                          # the case reads the copy as the cases of Task 4 are read
    assert request.pdf is None and request.images == [original.read_bytes()]
    assert aid_status.look_item(d.settings.cases_root, item.item_id).handled_at == NOW and says.reads == after_viewing and reads < after_viewing


def test_the_press_of_a_scan_in_an_e_mail_opens_the_case_with_the_copy_of_the_attachment(tmp_path, madeup_out, says):
    """The scan is the attachment of an e-mail: the copy and the original are named as the attachment is, the original is the attachment byte for byte
    (its sha256 is the one the scan noted for the item), and the e-mail is not a file of the case."""
    path, d, page, _ = sending_page(tmp_path, madeup_out, scan_reading=True)
    item = a_scan_item(d, tmp_path, in_a_mail=True)
    assert called(page, "placing_shown", item.item_id, "nl")["review-place-choice"]["value"] == "250105"
    called(page, "item_placed", "250105", item.item_id, "nl")
    [case_dir] = list(d.settings.cases_root.glob("250105_*"))
    case = load_case(d.settings.cases_root, case_dir.name)
    assert [file.name for file in case.input_files] == ["bevestiging.searchable.pdf", "bevestiging.png"]
    from hashlib import sha256
    assert sha256(case.input_files[1].read_bytes()).hexdigest() == item.sha256


def test_the_press_of_a_photo_opens_the_case_with_the_copy_of_the_jpeg(tmp_path, madeup_out, says):
    """A phone's photo is a JPEG file, which the scan takes while scan_reading is on: the page reads it through its copy as it reads a PNG, and the press
    opens the case with the copy first and the photo second, the record beside the copy naming the photo and its sha256."""
    from aid.readers.ocr_text import ocr_record
    path, d, page, _ = sending_page(tmp_path, madeup_out, scan_reading=True)
    item = a_scan_item(d, tmp_path, name="foto.jpg")
    assert called(page, "placing_shown", item.item_id, "nl")["review-place-choice"]["value"] == "250105"
    called(page, "item_placed", "250105", item.item_id, "nl")
    [case_dir] = list(d.settings.cases_root.glob("250105_*"))
    case = load_case(d.settings.cases_root, case_dir.name)
    assert [file.name for file in case.input_files] == ["foto.searchable.pdf", "foto.jpg"]
    record = ocr_record(case.input_files[0])
    assert (record.original, record.sha256) == ("foto.jpg", item.sha256)


def test_with_scan_reading_off_the_press_opens_the_original_alone(tmp_path, madeup_out, monkeypatch):
    """Today's behaviour is the default: with the setting off the press gives place_item the original and nothing else, no copy is made, no engine is
    asked, and the case's input folder holds the picture alone."""
    from aid.tests.test_mailbox import forbid
    engine = forbid(monkeypatch)
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    item = a_scan_item(d, tmp_path)
    called(page, "placing_shown", item.item_id, "nl")
    called(page, "item_placed", "250105", item.item_id, "nl")
    [case_dir] = list(d.settings.cases_root.glob("250105_*"))
    case = load_case(d.settings.cases_root, case_dir.name)
    assert [file.name for file in case.input_files] == ["bevestiging.png"] and [file.name for file in (case.root / "input").iterdir()] == ["bevestiging.png"]
    assert engine.reads == 0 and not (d.settings.cases_root / "tmp").exists()


def test_text_recognition_that_fails_leaves_the_field_as_it_was_and_the_press_opens_nothing(tmp_path, madeup_out, says, monkeypatch):
    """The engine fails on the page (its models are missing, the picture cannot be read): the page shows the field as it did without a text, resting on
    the sender, and no error's text; the press says in words that the text recognition failed and opens no case and marks nothing, in both languages,
    since a case on the original alone would read a scan with no check of what it reads. Nothing is left in the work folder."""
    from aid.readers import ocr_text
    path, d, page, _ = sending_page(tmp_path, madeup_out, scan_reading=True)
    item = a_scan_item(d, tmp_path)
    class Failing:
        def read(self, image):
            raise RuntimeError("the OCR models are not in the package")
    monkeypatch.setattr(ocr_text, "_engine", lambda: Failing())
    shown = called(page, "placing_shown", item.item_id, "nl")
    assert shown["review-place"]["visible"] is True and shown["review-place-choice"]["choices"] == []
    for language in ("nl", "en"):
        answer = called(page, "item_placed", "250105", item.item_id, language)["Markdown"]
        assert answer == STRINGS[language]["place_scan_failed"] and "RuntimeError" not in answer and "models" not in answer
    assert not list(d.settings.cases_root.glob("250105_*")) and aid_status.look_item(d.settings.cases_root, item.item_id).handled_at is None
    work = d.settings.cases_root / "tmp" / "work"
    assert not work.exists() or not list(work.iterdir())


def test_the_copy_of_a_scan_is_made_for_each_document_and_again_when_its_folder_is_gone(tmp_path, madeup_out, says):
    """The copies the page keeps stand in folders of their own under <cases root>/tmp/work, one for each document (by its sha256), and the runner empties
    that folder when it starts: a copy whose files are gone is made again, never reused as a name. A document with text, which has no picture page, is
    read as before and gets no copy."""
    path, d, page, _ = sending_page(tmp_path, madeup_out, scan_reading=True)
    item = a_scan_item(d, tmp_path)
    called(page, "placing_shown", item.item_id, "nl")
    work = d.settings.cases_root / "tmp" / "work"
    kept = list(work.iterdir())
    assert len(kept) == 1 and sorted(file.name for file in kept[0].iterdir()) == ["bevestiging.png", "bevestiging.searchable.ocr.json", "bevestiging.searchable.pdf"]
    reads = says.reads
    shutil.rmtree(work)                                                       # as the runner's start does
    assert called(page, "placing_shown", item.item_id, "nl")["review-place-choice"]["value"] == "250105" and says.reads == reads + 1
    called(page, "item_placed", "250105", item.item_id, "nl")
    assert [file.name for file in load_case(d.settings.cases_root, next(d.settings.cases_root.glob("250105_*")).name).input_files] == [
        "bevestiging.searchable.pdf", "bevestiging.png"]


def test_a_document_with_text_gets_no_copy_with_scan_reading_on(tmp_path, madeup_out, says):
    """An e-mail that names two purchase orders, with the PDF of MU01 (a text layer on its page) attached, is left to the buyer; with scan_reading on the
    page reads its text as before and makes no copy: no picture page, no reading of a picture, no folder of copies, and the press opens the case with the PDF
    alone."""
    from aid.sources.mailbox import scan_folder
    path, d, page, _ = sending_page(tmp_path, madeup_out, scan_reading=True)
    inbox, root = d.settings.watched_folder, d.settings.cases_root
    inbox.mkdir(parents=True, exist_ok=True)
    email(inbox / "twee.eml", "Bevestiging PO 250101 en PO 250102", madeup_out / "MU01_conf.pdf")
    scan_folder(inbox, PoStore(tmp_path / "no-orders"), root, d.settings, NOW)
    [item] = aid_status.review_items(root, NOW)
    shown = called(page, "placing_shown", item.item_id, "nl")["review-place-choice"]
    assert [value for _, value in shown["choices"]][:2] == ["250101", "250102"]
    called(page, "item_placed", "250101", item.item_id, "nl")
    [case_dir] = list(root.glob("250101_*"))
    assert [file.name for file in load_case(root, case_dir.name).input_files] == ["MU01_conf.pdf"] and says.reads == 0 and not (root / "tmp").exists()


# --- the object that keeps the copies ---

def test_item_copies_keeps_the_newest_copies_and_removes_the_others(tmp_path, says):
    """ItemCopies gives the same files for the same document and removes the folder of the oldest copy when more than `keep` are made, so that the work
    folder never fills with the copies of every scan the buyer looked at; forget removes them all, and a document without a picture page needs no copy and
    leaves no folder."""
    from aid.review.placing import ItemCopies
    from aid.tests.test_mailbox import blank_picture
    root = tmp_path / "cases"
    copies = ItemCopies(keep=2)
    pictures = []
    for number in range(3):
        picture = blank_picture(tmp_path / f"scan{number}.png")
        picture.write_bytes(picture.read_bytes() + bytes([number]))                  # three documents that differ, as files, by a byte
        pictures.append(picture)
    first = copies.of(root, "scan0.png", pictures[0].read_bytes())
    assert copies.of(root, "scan0.png", pictures[0].read_bytes()) == first and first.copy.name == "scan0.searchable.pdf" and first.original.name == "scan0.png"
    second, third = (copies.of(root, f"scan{number}.png", pictures[number].read_bytes()) for number in (1, 2))
    assert not first.copy.exists() and second.copy.is_file() and third.copy.is_file()          # the oldest of three is gone
    assert len(list((root / "tmp" / "work").iterdir())) == 2
    pdf = tmp_path / "text.pdf"
    from aid.tests.test_mailbox import logo_confirmation
    from aid.tests.conftest import REPO_ROOT
    logo_confirmation(pdf, REPO_ROOT / "aid" / "madeup" / "out" / "MU01_conf.pdf")
    assert copies.of(root, "text.pdf", pdf.read_bytes()) is None and len(list((root / "tmp" / "work").iterdir())) == 2
    copies.forget()
    assert list((root / "tmp" / "work").iterdir()) == [] and not second.copy.exists()


def test_closing_the_copies_does_not_wait_for_a_reading_that_holds_the_lock(tmp_path, says, monkeypatch):
    """The end of the process closes the copies (atexit). A handler thread that is still reading a picture then holds the lock for good, and the end of
    the process must not wait for it: close waits CLOSE_WAIT seconds for the lock, removes the copies all the same and returns."""
    import threading
    from aid.review import placing
    from aid.review.placing import ItemCopies
    from aid.tests.test_mailbox import blank_picture
    root = tmp_path / "cases"
    copies = ItemCopies()
    made = copies.of(root, "scan.png", blank_picture(tmp_path / "scan.png").read_bytes())
    monkeypatch.setattr(placing, "CLOSE_WAIT", 0.2)
    assert copies._lock.acquire(timeout=1)                                          # a reading holds the lock
    try:
        closer = threading.Thread(target=copies.close)
        closer.start()
        closer.join(timeout=5)
        assert not closer.is_alive() and not made.copy.exists()
    finally:
        copies._lock.release()
