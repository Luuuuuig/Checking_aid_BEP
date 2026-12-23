"""Tests of the watched folder source (aid/sources/mailbox.py) on the made-up documents, and on e-mails and variants of them
that the tests build with the standard library and the generator. Every address is made up (example.com)."""
import csv
import hashlib
import io
import json
import mimetypes
import os
import re
import shutil
import tempfile
import unicodedata
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path, PureWindowsPath

import pytest
from openpyxl import Workbook
import pypdfium2 as pdfium
from PIL import Image, ImageChops
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from aid.case import find_case_by_hash, load_case, sha256_file
from aid.decider import LlmDecider, NoDecider
from aid.madeup.generate import TRYOUT_EXPORT_COLUMNS, Row, Text, confirmation_pages, export_csv, load_specs, pdf_bytes, po_pages
from aid.po_store import PoStore
from aid.practice.make import SCANS, expected
from aid.readers import ocr_text
from aid.readers.ocr_text import Reading, Segment, ocr_record
from aid.readers.llm_client import LlmResponse
from aid.readers.pdf_text import extract_lines, render_page
from aid.readers.po_pdf import fits
from aid.readers.supplier_parser import load_templates
from aid.sources import mailbox
from aid.sources.mailbox import (CASE_ID_TRIES, CONTEXT_CHARS, FOUND_HELD_NUMBER, KEYWORDS, NO_ORDER_LINES, NOT_AN_EXPORT, TITLE_CLASSES,
                                 TITLE_LINES,
                                 SMALL_PICTURE, ScanResult, classify_attachment, extract_eml, find_po_numbers, held_numbers, open_free, reply_address,
                                 scan_folder, sender_of, titled_confirmation)
from aid.tests.conftest import REPO_ROOT, SETTINGS
from aid.tests.fakes import FakeDecider
from aid.tests.helpers import ANDERS_LAYOUT, ANDERS_PO, EXPORT_COLUMNS, MADEUP_LAYOUT, first_page
from aid.tryout_mark import TRYOUT_OUTSIDE

SPECS = {spec.case_id: spec for spec in load_specs(Path(__file__).resolve().parents[1] / "madeup" / "spec")}


def write_eml(path: Path, subject: str | None = "", body: str | None = "", html: str | None = None, attachments: list = (),
              sender: str | None = "supplier@example.com", reply_to: str | None = None) -> Path:
    """An e-mail at path, built with made-up addresses. None leaves out the subject, plain-text body, HTML body or From header, and
    reply_to, when given, is its Reply-To header.
    An attachment is a file, attached under its own name, or a pair (name, bytes), where the name None attaches the bytes without a
    name, or a triple (name, bytes, content type). Without a type, the type is the one the name suggests, else PDF. A pair
    (name, EmailMessage) attaches the message itself, as a mail client does when it forwards a message as an attachment."""
    message = EmailMessage()
    if sender is not None:
        message["From"] = sender
    message["To"] = "aid@example.com"
    if reply_to is not None:
        message["Reply-To"] = reply_to
    if subject is not None:
        message["Subject"] = subject
    if body is not None:
        message.set_content(body)
        if html is not None:
            message.add_alternative(html, subtype="html")
    elif html is not None:
        message.set_content(html, subtype="html")
    for attachment in attachments:
        name, data, *content_type = (attachment.name, attachment.read_bytes()) if isinstance(attachment, Path) else attachment
        if isinstance(data, EmailMessage):
            message.add_attachment(data, **({"filename": name} if name else {}))
            continue
        kind, _, subtype = (content_type or [mimetypes.guess_type(name or "")[0] or "application/pdf"])[0].partition("/")
        message.add_attachment(data, maintype=kind, subtype=subtype, **({"filename": name} if name else {}))
    path.write_bytes(message.as_bytes())
    return path


def test_classify(madeup_out):
    assert classify_attachment(madeup_out / "MU01_conf.pdf", None) == "confirmation" and classify_attachment(madeup_out / "MU01_po_v1.pdf", None) == "po_pdf"
    assert classify_attachment(Path("x.pdf"), "Pakbon nr 5") == "packing_slip" and classify_attachment(Path("x.pdf"), "Rechnung 77") == "invoice"


def test_find_po_numbers():
    assert find_po_numbers("Uw inkooporder 250101 en PO 250102", SETTINGS.po_number_pattern) == ["250101", "250102"]


def test_a_po_number_pattern_skips_a_windows_device_name():
    assert find_po_numbers("Ref CON\nRef 250101", r"Ref (\w+)") == ["250101"]


@pytest.mark.parametrize("name, expected", [
    ("NUL.pdf", "_NUL.pdf"),
    ("con.PDF", "_con.PDF"),
    ("COM1 .pdf", "_COM1 .pdf"),
    ("AUX.order.pdf", "_AUX.order.pdf"),
    ("CONTRACT.pdf", "CONTRACT.pdf"),
])
def test_windows_device_names_are_prefixed_for_attachments(name, expected):
    assert mailbox.safe_name(name, "attachment") == expected


def test_shortening_a_name_keeps_the_windows_device_prefix_within_the_byte_limit():
    name = mailbox.safe_name("COM1" + " " * mailbox.NAME_BYTES + "tail.pdf", "attachment")
    assert name == "_COM1" + " " * (mailbox.NAME_BYTES - len("_COM1.pdf")) + ".pdf"


def test_scan_opens_one_case_and_skips_duplicate(tmp_path, madeup_out):
    inbox = tmp_path / "inbox"; inbox.mkdir(); shutil.copy(madeup_out / "MU01_po_v1.pdf", inbox); shutil.copy(madeup_out / "MU01_conf.pdf", inbox)
    r = scan_folder(inbox, PoStore(tmp_path / "store"), tmp_path / "cases", SETTINGS, datetime(2026, 11, 16, 8, 0))
    assert r.stored_pos == ["250101"] and len(r.new_cases) == 1 and (inbox / "processed" / "MU01_conf.pdf").exists()
    shutil.copy(madeup_out / "MU01_conf.pdf", inbox / "again.pdf")
    r2 = scan_folder(inbox, PoStore(tmp_path / "store"), tmp_path / "cases", SETTINGS, datetime(2026, 11, 16, 9, 0))
    assert r2.new_cases == [] and r2.skipped == [("again.pdf", "duplicate")]


def test_the_attachments_of_an_email_are_unpacked_under_the_cases_root_never_in_the_temporary_folder(tmp_path, madeup_out, monkeypatch):
    """A scan unpacks an e-mail's attachments into a folder of its own under <cases_root>/tmp/work, made when the scan has an e-mail,
    and removes it when the scan is done, with the folders it made on the way: a document of a case never lies in the system's
    temporary folder, which is outside the aid's folders. A scan without an e-mail makes no folder for it."""
    (system := tmp_path / "system temp").mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(system))
    unpacked, unpack = [], mailbox._Scan.unpack

    def noting(self, number, path, scratch):
        unpacked.append((path.name, scratch, scratch is not None and scratch.is_dir()))
        return unpack(self, number, path, scratch)
    monkeypatch.setattr(mailbox._Scan, "unpack", noting)
    inbox, cases = tmp_path / "inbox", tmp_path / "cases"
    inbox.mkdir()
    shutil.copy(madeup_out / "MU01_po_v1.pdf", inbox)
    write_eml(inbox / "confirmation.eml", "Orderbevestiging PO 250101", "made-up body", attachments=[madeup_out / "MU01_conf.pdf"])
    result = scan_folder(inbox, PoStore(tmp_path / "store"), cases, SETTINGS, datetime(2026, 11, 16, 8, 0))
    assert len(result.new_cases) == 1 and result.stored_pos == ["250101"]
    assert [name for name, _, _ in unpacked] == ["MU01_po_v1.pdf", "confirmation.eml"]
    assert all(scratch.parent == cases / "tmp" / "work" and seen for _, scratch, seen in unpacked)
    assert unpacked[0][1].name.startswith("aid_mailbox_") and not (cases / "tmp").exists() and list(system.iterdir()) == []
    shutil.copy(madeup_out / "MU02_po_v1.pdf", inbox)
    scan_folder(inbox, PoStore(tmp_path / "store"), cases, SETTINGS, datetime(2026, 11, 16, 9, 0))
    assert unpacked[-1] == ("MU02_po_v1.pdf", None, False) and not (cases / "tmp").exists()


def test_two_po_numbers_are_not_a_case(tmp_path, madeup_out):
    inbox = tmp_path / "inbox"; inbox.mkdir(); write_eml(inbox / "m.eml", subject="Bevestiging PO 250101 en PO 250102", attachments=[madeup_out / "MU01_conf.pdf"])
    r = scan_folder(inbox, PoStore(tmp_path / "store"), tmp_path / "cases", SETTINGS, datetime(2026, 11, 16, 8, 0))
    assert r.new_cases == [] and r.skipped[0][1] == "more than one PO number" and (tmp_path / "cases" / "review_items.jsonl").exists()


# The tests below cover what the rulings add to the brief's four tests above.

NOW = datetime(2026, 11, 16, 8, 0)


# --- find_po_numbers and the default PO number pattern ---

@pytest.mark.parametrize("text, number", [
    ("Uw inkooporder 250101, versie 1", "250101"),           # the nl confirmations print the reference like this
    ("Ihre Bestellung 250104", "250104"),                    # the de ones
    ("Your PO 250102", "250102"),                            # the en ones
    ("UW INKOOPORDER 250101", "250101"), ("uw inkooporder 250101", "250101"), ("IHRE BESTELLUNG 250104", "250104"),
    ("Inkooporder 250101", "250101"),                        # the heading of a PO PDF
    ("po 250101", "250101"), ("PO250101", "250101"), ("PO: 250101", "250101"), ("PO #250101", "250101"), ("Order-250101", "250101"),
    ("Bestelling 25010123", "25010123"), ("Bestellung\n250104", "250104"),
])
def test_the_default_pattern_finds_a_po_number_in_every_phrase_of_the_made_up_documents(text, number):
    assert find_po_numbers(text, SETTINGS.po_number_pattern) == [number]


@pytest.mark.parametrize("text", ["PO 12345", "Orderbevestiging", "Datum: 16-11-2026", "Uw referentie KM-1001", "Bestellung", ""])
def test_the_default_pattern_finds_no_po_number_where_there_is_none(text):
    assert find_po_numbers(text, SETTINGS.po_number_pattern) == []


def test_the_default_pattern_alone_does_not_depend_on_the_flags_of_find_po_numbers():
    """Whoever uses the setting directly gets the same case-insensitive match."""
    assert re.findall(SETTINGS.po_number_pattern, "Uw inkooporder 250101 en ihre bestellung 250104") == ["250101", "250104"]


def test_a_po_number_is_listed_once_and_in_the_order_of_its_first_appearance():
    text = "PO 250103, Ihre Bestellung 250101, nochmals PO 250103 und po 250102 sowie Order 250101"
    assert find_po_numbers(text, SETTINGS.po_number_pattern) == ["250103", "250101", "250102"]


def test_find_po_numbers_uses_the_pattern_it_is_given_without_regard_to_case():
    assert find_po_numbers("Ref AB-123456 and ref ab-654321", r"ab-(\d+)") == ["123456", "654321"]
    assert find_po_numbers("Ref AB-123456", r"AB-\d+") == ["AB-123456"]                  # no group: the whole match
    assert find_po_numbers("Ref AB-123456", r"(x\d+)?AB-(\d+)") == []                    # the first group is the number; it matched nothing


# --- documents drawn by the tests ---

def page_of(*lines: str) -> list[Row]:
    """A page of text rows, one per line."""
    return [Row([Text(0, line)]) for line in lines]


def drawn(path: Path, *pages: list[Row]) -> Path:
    """A PDF with a text layer at `path`, drawn by the generator from these pages."""
    path.write_bytes(pdf_bytes(list(pages), path.name))
    return path


# --- classification ---

@pytest.mark.parametrize("doc_class, keyword", [(doc_class, word) for doc_class, words in KEYWORDS.items() for word in words])
def test_every_keyword_gives_its_class(doc_class, keyword):
    assert classify_attachment(Path("x.pdf"), f"{keyword} 250101\nS01") == doc_class
    assert classify_attachment(Path("x.pdf"), f"{keyword.upper()} 250101\nS01") == doc_class
    if doc_class not in TITLE_CLASSES:                                                  # the keywords of a PO count at the start of a title line only
        assert classify_attachment(Path("x.pdf"), f"S01\nAdres\nTelefoon\nzie {keyword} 250101") == doc_class


def test_the_keywords_and_the_order_in_which_the_classes_are_tried():
    assert KEYWORDS == {
        "confirmation": ["orderbevestiging", "opdrachtbevestiging", "auftragsbestätigung", "bestellbestätigung", "order confirmation",
                         "order acknowledgement", "order acknowledgment", "acknowledgement of order"],
        "po_pdf": ["inkooporder", "purchase order", "bestellung"],
        "packing_slip": ["pakbon", "lieferschein", "packing slip", "delivery note"],
        "invoice": ["factuur", "rechnung", "invoice"], "quotation": ["offerte", "angebot", "quotation", "quote"]}
    assert list(KEYWORDS) == ["confirmation", "po_pdf", "packing_slip", "invoice", "quotation"]      # the order in which they are tried
    assert TITLE_LINES == 3 and TITLE_CLASSES == ("po_pdf",)


UNTITLED = "S01\nAdres\nTelefoon\n"                 # three lines that name no kind of document: the title lines of a page


@pytest.mark.parametrize("text", ["Auftragsbestätigung", "AUFTRAGSBESTÄTIGUNG", "Auftragsbestatigung", "auftragsbestatigung",
                                  unicodedata.normalize("NFD", "Auftragsbestätigung"), "ORDER\nCONFIRMATION", "Order   confirmation"])
def test_keywords_are_found_without_regard_to_case_accents_and_spacing(text):
    assert classify_attachment(Path("x.pdf"), text) == "confirmation"
    assert classify_attachment(Path("x.pdf"), "Factuur 77\nAdres\nTelefoon\n" + text) == "confirmation"      # and below a title line that begins with another keyword


def test_an_accent_in_the_text_does_not_hide_a_keyword():
    assert classify_attachment(Path("x.pdf"), "Fáctuur 5") == "invoice" and classify_attachment(Path("x.pdf"), "Pàkbon 5") == "packing_slip"


@pytest.mark.parametrize("text, expected", [
    ("S01\nOrderbevestiging\nUw inkooporder 250101\nPakbon en factuur volgen, zie offerte", "confirmation"),   # a confirmation names the PO and more
    ("Inkooporder 250101\nS01\nLevering DAP\nPakbon verplicht\nFactuuradres S01\nInvoice address\nOfferte 7", "po_pdf"),
    (UNTITLED + "Pakbon 5 bij factuur 77, offerte 12 en inkooporder 250101", "packing_slip"),
    (UNTITLED + "Factuur 77 bij offerte 12 en inkooporder 250101", "invoice"),
    (UNTITLED + "Offerte 12 op uw inkooporder 250101", "quotation"),
    ("Algemene voorwaarden", "other"), ("", "other"),
])
def test_the_first_class_in_the_order_with_a_keyword_on_the_page_wins(text, expected):
    assert classify_attachment(Path("x.pdf"), text) == expected


@pytest.mark.parametrize("lines, expected", [
    (["Inkooporder 250101", "S01", "Pakbon 5"], "po_pdf"),                                    # the PO word begins the first line
    (["S01", "Adres", "Inkooporder: 250101"], "po_pdf"),                                       # or the third
    (["S01", "Adres", "INKOOPORDER 250101"], "po_pdf"),
    (["S01", "Adres", "Uw inkooporder 250101"], "other"),                                      # inside a line it only mentions the PO
    (["S01", "Adres", "Telefoon", "Inkooporder 250101"], "other"),                             # the fourth line is not a title line
    (["", "S01", "  ", "Adres", "Inkooporder 250101"], "po_pdf"),                              # blank lines are not lines
    (["S01", "Adres", "Telefoon", "", "  ", "Inkooporder 250101"], "other"),
    (["S01", "Pakbon 5", "Uw inkooporder 250101"], "packing_slip"),                            # the PO is only named: the packing slip is what the title says
    (["S01", "Adres", "Telefoon", "Pakbon 5", "Uw inkooporder 250101"], "packing_slip"),
])
def test_a_po_keyword_counts_at_the_start_of_one_of_the_first_three_lines_only(lines, expected):
    assert classify_attachment(Path("x.pdf"), "\n".join(lines)) == expected


@pytest.mark.parametrize("lines, expected", [
    (["S01", "Factuur 77", "Uw inkooporder 250101", "Totaal EUR 192,00"], "invoice"),                  # a Dutch invoice that cites the PO on line 3
    (["S01", "Adres", "Uw inkooporder 250101", "Telefoon", "Factuur 77"], "invoice"),                  # with its title further down
    (["Invoice", "Purchase order: 250102", "Date: 2026-11-16"], "invoice"),                            # an English invoice that cites it on line 2
    (["Factuur 77", "Pakbon 5", "Inkooporder 250101"], "invoice"),                                      # the earliest line that begins with a keyword decides
    (["Offerte 12", "Pakbon 5", "Factuur 7"], "quotation"),                                             # also where the order of the classes would choose another
    (["Factuur 7", "Pakbon 5"], "invoice"),
    (["Purchase order: 250102", "Invoice"], "po_pdf"),                                                  # and for a PO
    (["Pakbon 5", "Invoice address: Main Street 1"], "packing_slip"),
])
def test_the_earliest_title_line_that_begins_with_a_keyword_decides(lines, expected):
    assert classify_attachment(Path("x.pdf"), "\n".join(lines)) == expected


@pytest.mark.parametrize("line", ["Factuuradres: Hoofdstraat 1", "Rechnungsadresse: Hauptstrasse 1", "Inkoopordernummer 5", "Pakbonnummer 5", "Purchase orders",
                                  "Bestellungen 5"])
def test_a_title_line_must_begin_with_a_whole_word(line):
    assert classify_attachment(Path("x.pdf"), f"{line}\nS01\nAdres") == "other"


def test_a_confirmation_keyword_anywhere_on_the_page_still_ranks_first():
    assert classify_attachment(Path("x.pdf"), "Factuur 77\nInkooporder 250101\nTelefoon\nBetreft: orderbevestiging 12") == "confirmation"
    assert classify_attachment(Path("x.pdf"), "Purchase order confirmation 4500123\nACME Ltd") == "confirmation"      # a title line that begins with the words of a PO


def test_the_keywords_of_the_other_classes_count_anywhere_on_the_page():
    lines = ["S01", "Adres", "Telefoon", "Postbus", "Plaats", "KvK", "BTW", "Pakbon 5"]
    assert classify_attachment(Path("x.pdf"), "\n".join(lines)) == "packing_slip"


@pytest.mark.parametrize("text", ["Factuuradres: Hoofdstraat 1", "Rechnungsadresse: Hauptstrasse 1", "Pakbonnummer 5", "Lieferscheinnummer 5",
                                  "Invoices", "Quoted price", "Orderbevestigingen", "Offertes",              # a longer word that starts with the keyword
                                  "Voorfactuur 5", "Preorder confirmation", "Sonderangebot"])               # and one that ends with it
def test_a_keyword_must_be_a_whole_word(text):
    assert classify_attachment(Path("x.pdf"), UNTITLED + text) == "other"


@pytest.mark.parametrize("text, expected", [
    ("Factuur: 77", "invoice"), ("(Factuur)", "invoice"), ("Factuur-77", "invoice"), ("FACTUUR", "invoice"), ("Rechnung/Invoice", "invoice"),
    ("Pakbon, nr 5", "packing_slip"), ("Offerte.", "quotation"), ("Orderbevestiging!", "confirmation"), ("-- Delivery note --", "packing_slip"),
])
def test_a_keyword_next_to_punctuation_is_still_a_word(text, expected):
    assert classify_attachment(Path("x.pdf"), UNTITLED + text) == expected


def test_a_keyword_is_text_and_not_an_expression_and_may_start_or_end_with_punctuation(monkeypatch):
    monkeypatch.setitem(KEYWORDS, "invoice", ["pro-forma (nr.)", "c.o.d."])          # a keyword that a later task or setting could add
    assert classify_attachment(Path("x.pdf"), UNTITLED + "Pro-forma (nr.) 5") == "invoice"
    assert classify_attachment(Path("x.pdf"), UNTITLED + "Cash c.o.d. only") == "invoice"
    assert classify_attachment(Path("x.pdf"), UNTITLED + "Pro-forma (nrX) 5") == "other"                 # a dot is a dot
    assert classify_attachment(Path("x.pdf"), UNTITLED + "cXoXdX") == "other"
    assert classify_attachment(Path("x.pdf"), UNTITLED + "Xc.o.d. and c.o.d.s") == "other"               # and the word does not touch letters
    assert classify_attachment(Path("x.pdf"), "Pro-forma (nr.) 5\nS01") == "invoice"                      # the same where a title line begins with it
    assert classify_attachment(Path("x.pdf"), "c.o.d. only\nS01") == "invoice"
    assert classify_attachment(Path("x.pdf"), "Pro-forma (nrX) 5\nS01") == "other" and classify_attachment(Path("x.pdf"), "cXoXdX\nS01") == "other"
    assert classify_attachment(Path("x.pdf"), "c.o.d.s only\nS01") == "other"


def test_a_dutch_po_page_with_words_of_other_classes_is_still_a_po(tmp_path):
    spec = SPECS["MU01"]
    [page] = po_pages(spec, spec.po.versions[0])
    page += page_of("Factuuradres: S01 Hoofdstraat 1", "Rechnungsadresse: Hauptstrasse 1", "Pakbon verplicht", "Offerte nr 7 is akkoord")
    assert classify_attachment(drawn(tmp_path / "po.pdf", page), None) == "po_pdf"


def test_an_english_po_page_with_an_invoice_address_is_a_po():
    page = "Purchase order 4500123\nSupplier: ACME Ltd\nDelivery: DAP Rotterdam\nInvoice address: Main Street 1\nDelivery note must accompany the goods"
    assert classify_attachment(Path("x.pdf"), page) == "po_pdf"
    assert classify_attachment(Path("x.pdf"), "ACME Ltd\nPurchase order 4500123\nInvoice address: Main Street 1") == "po_pdf"       # also with the invoice words in the title lines


def test_a_german_confirmation_titled_bestellbestaetigung_is_a_confirmation_and_not_a_po():
    page = "S04\nBestellbestätigung\nIhre Bestellung 250104\nDatum: 23.10.2026"
    assert classify_attachment(Path("x.pdf"), page) == "confirmation"
    assert classify_attachment(Path("x.pdf"), "Bestellung 250104\nS04") == "po_pdf"                  # the same word as a title is a PO


def test_a_confirmation_that_names_the_po_is_not_a_po_pdf(madeup_out):
    for name in ("MU01_conf.pdf", "MU02_conf.pdf", "MU04_conf.pdf"):                  # the nl, en and de confirmations all print "inkooporder", "PO" or "Bestellung"
        assert classify_attachment(madeup_out / name, None) == "confirmation", name


def test_every_made_up_pdf_is_classified_and_a_scan_has_no_class(madeup_out):
    scans = {f"{case_id}_conf.pdf" for case_id, spec in SPECS.items() if spec.confirmation and spec.confirmation.layout == "scan"}
    classes = {path.name: classify_attachment(path, None) for path in sorted(madeup_out.glob("*.pdf"))}
    assert scans == {"MU05_conf.pdf", "MU16_conf.pdf"} and len(classes) == 41
    assert classes == {name: "po_pdf" if "_po_v" in name else "other" if name in scans else "confirmation" for name in classes}


def test_every_made_up_document_names_its_own_po_number_and_no_other(madeup_out):
    """The default PO number pattern reads the nl, de and en phrases of all the made-up confirmations and the heading of the POs."""
    checked = 0
    for path in sorted(madeup_out.glob("*.pdf")):
        first_page = "\n".join(line.text for line in extract_lines(path) if line.page == 1)
        if first_page:                                                                                   # the scans (MU05, MU16) have no text
            assert find_po_numbers(first_page, SETTINGS.po_number_pattern) == [f"2501{path.name[2:4]}"], path.name
            checked += 1
    assert checked == 39


def test_the_class_comes_from_the_first_page_alone(tmp_path):
    pdf = drawn(tmp_path / "two_pages.pdf", page_of("Inkooporder 250101"), page_of("Factuur", "Pakbon"))
    assert classify_attachment(pdf, None) == "po_pdf"
    unclear = drawn(tmp_path / "unclear.pdf", page_of("Algemene voorwaarden"), page_of("Orderbevestiging"))
    assert classify_attachment(unclear, None) == "other"


def test_a_png_has_no_first_page_to_read(madeup_out):
    assert classify_attachment(madeup_out / "CART02.png", None) == "other"


# --- the decider ---

def test_a_scan_goes_to_the_decider_with_its_file_name_and_the_text_of_the_e_mail(madeup_out):
    decider = FakeDecider("confirmation", 0.9)
    assert classify_attachment(madeup_out / "MU05_conf.pdf", None, decider, "Bijgaand de bevestiging van PO 250105") == "confirmation"
    [decision] = decider.decisions
    assert decision.kind == "document_type" and decision.options == ["po_pdf", "confirmation", "packing_slip", "invoice", "quotation", "other"]
    assert decision.context["file_name"] == "MU05_conf.pdf" and decision.context["email_text"] == "Bijgaand de bevestiging van PO 250105"
    assert "first_page" not in decision.context                           # a scan has no text on its page
    assert set(decision.context["what_the_options_mean"]) == set(decision.options)


def test_without_an_e_mail_the_decider_gets_no_e_mail_text(madeup_out):
    decider = FakeDecider("invoice", 1.0)
    assert classify_attachment(madeup_out / "CART02.png", None, decider) == "invoice"
    assert set(decider.decisions[0].context) == {"file_name", "what_the_options_mean"}
    classify_attachment(madeup_out / "CART02.png", None, decider, "  \n")                  # an e-mail with no text says nothing either
    assert set(decider.decisions[1].context) == {"file_name", "what_the_options_mean"}


def test_a_text_that_no_keyword_settles_goes_to_the_decider_with_its_first_page():
    decider = FakeDecider("confirmation", 0.95)
    assert classify_attachment(Path("bevestiging.pdf"), "Wij bevestigen uw bestelling 250101", decider) == "confirmation"
    assert decider.decisions[0].context["first_page"] == "Wij bevestigen uw bestelling 250101" and "email_text" not in decider.decisions[0].context


def test_what_the_decider_is_given_of_a_long_text_is_cut():
    decider = FakeDecider(None, 0.0)
    classify_attachment(Path("x.pdf"), "x" * (CONTEXT_CHARS + 500), decider, "y" * (CONTEXT_CHARS + 500))
    assert len(decider.decisions[0].context["first_page"]) == len(decider.decisions[0].context["email_text"]) == CONTEXT_CHARS


@pytest.mark.parametrize("choice, confidence, expected", [
    ("invoice", 0.8, "invoice"),                                          # exactly the minimum confidence
    ("invoice", 0.79, "other"), ("invoice", 0.0, "other"),
    (None, 1.0, "other"),                                                 # no choice
    ("telegram", 1.0, "other"),                                           # not one of the options
    ("other", 0.95, "other"),
])
def test_the_decider_counts_only_with_enough_confidence_and_an_option(choice, confidence, expected):
    assert classify_attachment(Path("x.pdf"), "Algemene voorwaarden", FakeDecider(choice, confidence)) == expected


def test_the_decider_is_not_asked_when_a_keyword_settles_the_class(madeup_out):
    decider = FakeDecider("invoice", 1.0)
    assert classify_attachment(madeup_out / "MU01_conf.pdf", None, decider) == "confirmation"
    assert classify_attachment(Path("x.pdf"), "Pakbon 5", decider) == "packing_slip"
    assert decider.decisions == []


def test_no_decider_and_the_decider_that_chooses_nothing_leave_a_scan_other(madeup_out):
    assert classify_attachment(madeup_out / "MU05_conf.pdf", None, NoDecider()) == classify_attachment(madeup_out / "MU05_conf.pdf", None) == "other"


# --- extract_eml ---

def test_extract_eml_gives_the_subject_and_the_body_and_writes_the_attachments_in_order(tmp_path, madeup_out):
    eml = write_eml(tmp_path / "m.eml", subject="Bevestiging PO 250101", body="Beste inkoper,\n\n   bijgaand onze   bevestiging.\n",
                    attachments=[madeup_out / "MU02_conf.pdf", madeup_out / "MU01_conf.pdf"])
    text, attachments = extract_eml(eml, tmp_path / "out")
    folder = tmp_path / "out" / sha256_file(eml)[:12]                  # the first 12 hex digits of the sha256 of the message file
    assert text == "Bevestiging PO 250101\nBeste inkoper,\nbijgaand onze bevestiging."
    assert attachments == [folder / "MU02_conf.pdf", folder / "MU01_conf.pdf"]
    assert [a.read_bytes() for a in attachments] == [(madeup_out / "MU02_conf.pdf").read_bytes(), (madeup_out / "MU01_conf.pdf").read_bytes()]


def test_windows_device_names_keep_older_attachment_references_working(tmp_path, madeup_out):
    first = (madeup_out / "MU05_conf.pdf").read_bytes()
    second = (madeup_out / "MU16_conf.pdf").read_bytes()
    mail = write_eml(tmp_path / "m.eml", attachments=[("NUL.pdf", first), ("_NUL.pdf", second)])

    _, documents = extract_eml(mail, tmp_path / "out")

    assert [(document.name, document.read_bytes()) for document in documents] == [
        ("_NUL_2.pdf", first), ("_NUL.pdf", second),
    ]
    assert mailbox.attachment_of(mail, "NUL.pdf") == first
    assert mailbox.attachment_of(mail, "_NUL_2.pdf") == first
    assert mailbox.attachment_of(mail, "_NUL.pdf") == second


def test_an_html_only_body_is_turned_into_text_by_stripping_the_tags(tmp_path):
    html = ("<html><head><style>p { color: red }</style></head><body><p>Beste <b>inkoper</b>,</p><p>wij bevestigen &amp; danken u.<br>Uw PO&nbsp;250101"
            " &lt;ok&gt;</p><script>var po = 'PO 999999';</script><table><tr><td>Order</td><td>250102</td></tr></table></body></html>")
    text, attachments = extract_eml(write_eml(tmp_path / "m.eml", subject="Bevestiging", body=None, html=html), tmp_path / "out")
    assert text == "Bevestiging\nBeste inkoper,\nwij bevestigen & danken u.\nUw PO 250101 <ok>\nOrder 250102" and attachments == []


def test_the_plain_part_is_preferred_to_the_html_part_and_an_empty_one_gives_way(tmp_path):
    both = write_eml(tmp_path / "both.eml", subject="S", body="plain PO 250101", html="<p>html PO 250102</p>")
    assert extract_eml(both, tmp_path / "out")[0] == "S\nplain PO 250101"
    empty = write_eml(tmp_path / "empty.eml", subject="S", body="  \n", html="<p>html PO 250102</p>")
    assert extract_eml(empty, tmp_path / "out")[0] == "S\nhtml PO 250102"


def test_an_e_mail_without_a_body_or_attachments_gives_its_subject_and_writes_nothing(tmp_path):
    text, attachments = extract_eml(write_eml(tmp_path / "m.eml", subject="Alleen een onderwerp", body=None), tmp_path / "out")
    assert (text, attachments) == ("Alleen een onderwerp", []) and not (tmp_path / "out").exists()
    assert extract_eml(write_eml(tmp_path / "n.eml", subject="", body=""), tmp_path / "out") == ("", [])


def test_an_encoded_subject_and_a_body_in_another_character_set_are_decoded(tmp_path):
    text, _ = extract_eml(write_eml(tmp_path / "m.eml", subject="Bevestiging café ü", body="Grüße, PO 250101"), tmp_path / "out")
    assert text == "Bevestiging café ü\nGrüße, PO 250101"
    raw = (b"From: supplier@example.com\r\nSubject: =?iso-8859-1?q?Caf=E9?=\r\nContent-Type: text/plain; charset=iso-8859-1\r\n"
           b"Content-Transfer-Encoding: 8bit\r\n\r\nCaf\xe9 PO 250101\r\n")
    (tmp_path / "latin.eml").write_bytes(raw)
    assert extract_eml(tmp_path / "latin.eml", tmp_path / "out")[0] == "Café\nCafé PO 250101"


def test_a_character_set_that_python_does_not_know_does_not_stop_the_e_mail(tmp_path):
    raw = (b"From: supplier@example.com\r\nSubject: S\r\nContent-Type: text/plain; charset=x-no-such-set\r\n"
           b"Content-Transfer-Encoding: 8bit\r\n\r\nBevestiging PO 250101\r\n")
    (tmp_path / "m.eml").write_bytes(raw)
    assert extract_eml(tmp_path / "m.eml", tmp_path / "out")[0] == "S\nBevestiging PO 250101"


@pytest.mark.parametrize("name, safe", [
    ("Orderbevestiging 250101 (2).pdf", "Orderbevestiging 250101 (2).pdf"), ("Auftragsbestätigung é.pdf", "Auftragsbestätigung é.pdf"),
    ("../../evil.pdf", "evil.pdf"), ("..\\..\\evil.pdf", "evil.pdf"), ("/etc/passwd", "passwd.pdf"), ("C:\\Users\\x\\bevestiging.pdf", "bevestiging.pdf"),
    ('a:b*c?d"e<f>g|h.pdf', "a_b_c_d_e_f_g_h.pdf"), ("a\x07b.pdf", "a_b.pdf"), (" .hidden. ", "hidden.pdf"),         # no extension: the one of the type
    ("..", "attachment_1.pdf"), ("   ", "attachment_1.pdf"), (None, "attachment_1.pdf"),
])
def test_an_attachment_is_written_under_its_name_made_safe(tmp_path, name, safe):
    eml = write_eml(tmp_path / "m.eml", attachments=[(name, b"%PDF-1.4", "application/pdf")])
    [attachment] = extract_eml(eml, tmp_path / "out")[1]
    assert attachment == tmp_path / "out" / sha256_file(eml)[:12] / safe and attachment.read_bytes() == b"%PDF-1.4"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["m.eml", "out"]            # nothing was written beside the output folder


def test_an_attachment_without_a_name_gets_the_extension_of_its_type_and_its_place(tmp_path):
    eml = write_eml(tmp_path / "m.eml", attachments=[(None, b"1", "application/pdf"), (None, b"2", "image/png"), (None, b"3", "application/x-made-up")])
    assert [a.name for a in extract_eml(eml, tmp_path / "out")[1]] == ["attachment_1.pdf", "attachment_2.png", "attachment_3"]


def test_attachments_of_one_name_are_all_kept(tmp_path):
    eml = write_eml(tmp_path / "m.eml", attachments=[("a.pdf", b"1"), ("A.PDF", b"2"), ("a.pdf", b"3"), ("b.pdf", b"4")])
    attachments = extract_eml(eml, tmp_path / "out")[1]
    assert [a.name for a in attachments] == ["a.pdf", "A_2.PDF", "a_3.pdf", "b.pdf"] and [a.read_bytes() for a in attachments] == [b"1", b"2", b"3", b"4"]


def test_a_very_long_name_is_cut_and_keeps_its_extension(tmp_path):
    for name in ("x" * 400 + ".pdf", "é" * 300 + ".pdf"):
        [attachment] = extract_eml(write_eml(tmp_path / "m.eml", attachments=[(name, b"%PDF-1.4")]), tmp_path / "out")[1]
        assert attachment.exists() and attachment.name.endswith(".pdf") and len(attachment.name.encode()) <= 200


def test_text_parts_of_the_body_and_pictures_in_it_are_not_attachments(tmp_path):
    message = EmailMessage()
    message["Subject"] = "Bevestiging"
    message.set_content("Zie de bijlage.")
    message.add_alternative('<p>Zie de bijlage.</p><img src="cid:logo">', subtype="html")
    message.get_payload()[1].add_related(b"\x89PNG-made-up", "image", "png", cid="<logo>")        # the picture of the signature
    message.add_attachment(b"%PDF-1.4", maintype="application", subtype="pdf", filename="bevestiging.pdf")
    message.add_attachment(b"notities", maintype="text", subtype="plain", filename="notities.txt")  # a text file is an attachment
    (tmp_path / "m.eml").write_bytes(message.as_bytes())
    text, attachments = extract_eml(tmp_path / "m.eml", tmp_path / "out")
    assert text == "Bevestiging\nZie de bijlage." and [a.name for a in attachments] == ["bevestiging.pdf", "notities.txt"]


def test_a_forwarded_message_is_an_attachment_with_its_own_text(tmp_path):
    inner = EmailMessage()
    inner["Subject"] = "Doorgestuurd"
    inner.set_content("PO 250101")
    outer = EmailMessage()
    outer["Subject"] = "Fwd"
    outer.set_content("Zie bijlage.")
    outer.add_attachment(inner)
    (tmp_path / "m.eml").write_bytes(outer.as_bytes())
    [attachment] = extract_eml(tmp_path / "m.eml", tmp_path / "out")[1]
    assert extract_eml(attachment, tmp_path / "out2")[0] == "Doorgestuurd\nPO 250101"


def nested_eml(path: Path, attachments: list[tuple[str, bytes]], signed: bool = False) -> Path:
    """An e-mail whose attachments lie a level down: a multipart/mixed inside the multipart/mixed, or inside a multipart/signed that
    has a made-up signature part beside it. This is how forwarding and signing programs pack a message."""
    inner = EmailMessage()
    inner.set_content("Zie de bijlage.")
    for name, data in attachments:
        inner.add_attachment(data, maintype="application", subtype="pdf", filename=name)
    outer = EmailMessage()
    outer["From"], outer["To"], outer["Subject"] = "supplier@example.com", "aid@example.com", "Doorgestuurd"
    if signed:
        outer["Content-Type"] = 'multipart/signed; protocol="application/pkcs7-signature"; micalg=sha-256'
        signature = EmailMessage()
        signature.set_content(b"made-up signature", maintype="application", subtype="pkcs7-signature", disposition="attachment", filename="smime.p7s")
        outer.attach(inner)
        outer.attach(signature)
    else:
        outer.make_mixed()
        outer.attach(inner)
    path.write_bytes(outer.as_bytes())
    return path


def logo_eml(path: Path) -> Path:
    """A mail with an HTML body and a picture in it and nothing else, packed as Outlook packs it: a multipart/related whose root is the
    multipart/alternative of the body, and the logo, an inline picture with a content id, beside it."""
    body = EmailMessage()
    body.set_content("Met vriendelijke groet")
    body.add_alternative('<p>Met vriendelijke groet</p><img src="cid:logo">', subtype="html")
    logo = EmailMessage()
    logo.set_content(b"\x89PNG-made-up", maintype="image", subtype="png", disposition="inline", filename="image001.png", cid="<logo>")
    message = EmailMessage()
    message["Subject"] = "Handtekening"
    message["Content-Type"] = 'multipart/related; type="multipart/alternative"'
    message.attach(body)
    message.attach(logo)
    path.write_bytes(message.as_bytes())
    return path


PDF = b"%PDF-1.4 made up"


def multipart(kind: str, *parts: EmailMessage) -> EmailMessage:
    """A multipart/<kind> message that holds these parts."""
    message = EmailMessage()
    message["Content-Type"] = f"multipart/{kind}"
    for part in parts:
        message.attach(part)
    return message


def text_part(text: str, subtype: str = "plain", **kw) -> EmailMessage:
    part = EmailMessage()
    part.set_content(text, subtype=subtype, **kw)
    return part


def file_part(data: bytes, maintype: str, subtype: str, name: str, disposition: str = "attachment", cid: str | None = None) -> EmailMessage:
    part = EmailMessage()
    part.set_content(data, maintype=maintype, subtype=subtype, disposition=disposition, filename=name, **({"cid": cid} if cid else {}))
    return part


def apple_rich_text(data: bytes, name: str) -> EmailMessage:
    """alternative > [text/plain, mixed > [text/html, the PDF, text/html]]: how Apple Mail writes rich text with a file."""
    return multipart("alternative", text_part("Beste inkoper, zie bijlage."),
                     multipart("mixed", text_part("<p>Beste inkoper,</p>", "html"), file_part(data, "application", "pdf", name, "inline"),
                               text_part("<p>Met vriendelijke groet</p>", "html")))


def alternative_with_related_pdf(data: bytes, name: str) -> EmailMessage:
    """alternative > [text/plain, related > [text/html, the PDF as an inline part]]."""
    return multipart("alternative", text_part("Zie bijlage."),
                     multipart("related", text_part("<p>Zie bijlage.</p>", "html"), file_part(data, "application", "pdf", name, "inline", "<pdf>")))


def related_in_mixed(data: bytes, name: str) -> EmailMessage:
    """mixed > [related > [alternative > [text/plain, text/html], a picture, the PDF]]: the whole message in one related."""
    return multipart("mixed", multipart("related", multipart("alternative", text_part("Zie bijlage."), text_part("<p>Zie <img src='cid:logo'></p>", "html")),
                                        file_part(b"\x89PNG-made-up", "image", "png", "image001.png", "inline", "<logo>"),
                                        file_part(data, "application", "pdf", name, "inline", "<pdf>")))


SHAPES = {"apple-rich-text": apple_rich_text, "alternative-related": alternative_with_related_pdf, "related-in-mixed": related_in_mixed}


def attachment_names(tmp_path: Path, message: EmailMessage) -> list[str]:
    message["Subject"] = "Bevestiging"
    (tmp_path / "m.eml").write_bytes(message.as_bytes())
    return [a.name for a in extract_eml(tmp_path / "m.eml", tmp_path / "out")[1]]


@pytest.mark.parametrize("build", SHAPES.values(), ids=SHAPES.keys())
def test_a_pdf_in_a_part_that_makes_the_body_is_found(tmp_path, build):
    assert attachment_names(tmp_path, build(PDF, "bevestiging.pdf")) == ["bevestiging.pdf"]          # and the picture of the related is not


def test_a_version_of_the_body_is_no_attachment_even_when_it_is_not_text_you_read(tmp_path):
    invite = text_part("BEGIN:VCALENDAR\nEND:VCALENDAR", "calendar")                   # a meeting request is a version of the body in an alternative
    message = multipart("alternative", text_part("Uitnodiging"), text_part("<p>Uitnodiging</p>", "html"), invite)
    assert attachment_names(tmp_path, message) == []


def test_a_pdf_that_is_all_there_is_of_a_related_is_found(tmp_path):
    message = multipart("alternative", text_part("Zie bijlage."), multipart("related", file_part(PDF, "application", "pdf", "bevestiging.pdf", "inline")))
    assert attachment_names(tmp_path, message) == ["bevestiging.pdf"]


@pytest.mark.parametrize("build, expected", [
    (lambda d, n: multipart("mixed", multipart("alternative", text_part("tekst"), text_part("<p>tekst</p>", "html")), file_part(d, "application", "pdf", n)),
     ["bevestiging.pdf"]),                                                                                        # Gmail
    (lambda d, n: multipart("mixed", multipart("related", multipart("alternative", text_part("tekst"), text_part("<p>tekst</p>", "html")),
                                               file_part(b"1", "image", "png", "image001.png", "inline", "<a>"),
                                               file_part(b"2", "image", "png", "image002.png", "inline", "<b>")), file_part(d, "application", "pdf", n)),
     ["bevestiging.pdf"]),                                                                                        # Outlook, with signature pictures
    (lambda d, n: multipart("related", multipart("alternative", text_part("tekst"), text_part("<p>tekst</p>", "html")),
                            file_part(b"1", "image", "png", "image001.png", "inline", "<a>")), []),               # Outlook, a signature picture and nothing else
    (lambda d, n: multipart("alternative", text_part("tekst"), text_part("<p>tekst</p>", "html")), []),           # plain alternative
    (lambda d, n: multipart("signed", multipart("mixed", text_part("tekst"), file_part(d, "application", "pdf", n)),
                            file_part(b"sig", "application", "pkcs7-signature", "smime.p7s")), ["bevestiging.pdf", "smime.p7s"]),   # signed
], ids=["gmail", "outlook", "logo-only", "plain-alternative", "signed"])
def test_the_usual_layouts_give_their_files_and_nothing_else(tmp_path, build, expected):
    assert attachment_names(tmp_path, build(PDF, "bevestiging.pdf")) == expected


def test_attachments_in_a_multipart_inside_a_multipart_are_found(tmp_path):
    eml = nested_eml(tmp_path / "m.eml", [("bevestiging.pdf", b"%PDF-1"), ("tweede.pdf", b"%PDF-2")])
    text, attachments = extract_eml(eml, tmp_path / "out")
    assert text == "Doorgestuurd\nZie de bijlage." and [a.name for a in attachments] == ["bevestiging.pdf", "tweede.pdf"]
    assert [a.read_bytes() for a in attachments] == [b"%PDF-1", b"%PDF-2"]


def test_attachments_in_a_signed_e_mail_are_found_and_so_is_the_signature_part(tmp_path):
    text, attachments = extract_eml(nested_eml(tmp_path / "m.eml", [("bevestiging.pdf", b"%PDF-1")], signed=True), tmp_path / "out")
    assert text == "Doorgestuurd\nZie de bijlage." and [a.name for a in attachments] == ["bevestiging.pdf", "smime.p7s"]


@pytest.mark.parametrize("name, content_type, expected", [
    ("Orderbevestiging", "application/pdf", "Orderbevestiging.pdf"), ("scan", "image/png", "scan.png"),
    ("Orderbevestiging.", "application/pdf", "Orderbevestiging.pdf"), ("Order 250101", "application/pdf", "Order 250101.pdf"),
    ("notities", "application/x-made-up", "notities"),                                   # a type that has no extension adds none
    ("Order 250101.v2", "application/pdf", "Order 250101.v2"), ("Voorwaarden.pdf", "image/png", "Voorwaarden.pdf"),     # a name with an extension keeps it
    (None, "application/pdf", "attachment_1.pdf"), (None, "image/png", "attachment_1.png"), (None, "message/rfc822", "attachment_1.eml"),
])
def test_an_attachment_without_an_extension_takes_one_from_its_content_type(tmp_path, name, content_type, expected):
    [attachment] = extract_eml(write_eml(tmp_path / "m.eml", attachments=[(name, b"made up", content_type)]), tmp_path / "out")[1]
    assert attachment.name == expected


def test_a_name_that_gets_an_extension_is_still_cut_to_its_size_and_kept_apart_from_its_namesakes(tmp_path):
    eml = write_eml(tmp_path / "m.eml", attachments=[("x" * 300, b"1", "application/pdf"), ("Orderbevestiging", b"2", "application/pdf"),
                                                      ("Orderbevestiging.", b"3", "application/pdf")])
    names = [a.name for a in extract_eml(eml, tmp_path / "out")[1]]
    assert len(names[0].encode()) <= 200 and names[0].endswith(".pdf") and names[1:] == ["Orderbevestiging.pdf", "Orderbevestiging_2.pdf"]


def test_an_attached_e_mail_is_one_attachment_under_its_own_name_and_is_not_opened(tmp_path, madeup_out):
    forwarded = EmailMessage()
    forwarded["Subject"] = "Doorgestuurd"
    forwarded.set_content("PO 250101")
    forwarded.add_attachment((madeup_out / "MU01_conf.pdf").read_bytes(), maintype="application", subtype="pdf", filename="MU01_conf.pdf")
    eml = write_eml(tmp_path / "m.eml", subject="Fwd", attachments=[("Fwd bevestiging.eml", forwarded), (None, forwarded)])
    attachments = extract_eml(eml, tmp_path / "out")[1]
    assert [a.name for a in attachments] == ["Fwd bevestiging.eml", "attachment_2.eml"]                       # not "MU01_conf.pdf"
    text, inner = extract_eml(attachments[0], tmp_path / "out2")
    assert text == "Doorgestuurd\nPO 250101" and [a.name for a in inner] == ["MU01_conf.pdf"]                 # the attached message is whole


def test_a_picture_of_the_body_is_no_attachment_when_the_e_mail_has_no_other(tmp_path):
    text, attachments = extract_eml(logo_eml(tmp_path / "m.eml"), tmp_path / "out")
    assert text == "Handtekening\nMet vriendelijke groet" and attachments == [] and not (tmp_path / "out").exists()


@pytest.mark.parametrize("maintype, subtype, disposition, name, is_attachment", [
    ("image", "png", "inline", "image001.png", False),                  # a picture of the body
    ("text", "css", "inline", "style.css", False),                      # its style sheet
    ("application", "pdf", "inline", "bevestiging.pdf", True),          # a document is no resource, however the sender packed it
    ("image", "png", "attachment", "scan.png", True),                   # a picture that says it is an attachment
    ("text", "plain", "attachment", "notities.txt", True),
])
def test_in_a_related_only_the_pictures_and_styles_of_the_body_are_resources(tmp_path, maintype, subtype, disposition, name, is_attachment):
    body = EmailMessage()
    body.set_content("Zie bijlage")
    part = EmailMessage()
    part.set_content(b"made up", maintype=maintype, subtype=subtype, disposition=disposition, filename=name, cid="<resource>")
    message = EmailMessage()
    message["Content-Type"] = "multipart/related"
    message.attach(body)
    message.attach(part)
    (tmp_path / "m.eml").write_bytes(message.as_bytes())
    assert [a.name for a in extract_eml(tmp_path / "m.eml", tmp_path / "out")[1]] == ([name] if is_attachment else [])


def test_text_after_an_inline_attachment_is_body_text_and_not_an_attachment(tmp_path):
    """Apple Mail writes the text before a PDF, the PDF, and the text after it as three parts of one multipart/mixed."""
    pdf = EmailMessage()
    pdf.set_content(b"%PDF-1", maintype="application", subtype="pdf", disposition="inline", filename="bevestiging.pdf", cid="<pdf>")
    message = EmailMessage()
    message["Content-Type"] = "multipart/mixed"
    for part in (text_part("Beste inkoper,"), pdf, text_part("Met vriendelijke groet"),                              # body text (the library leaves
                 text_part("<p>een stuk</p>", "html"), text_part("<p>nog een stuk</p>", "html"),                      # out only the first of each type)
                 text_part("tekst met een naam", disposition="inline", filename="inline.txt"),                        # a text with a file name is a file
                 text_part("tekst die zegt een bijlage te zijn", disposition="attachment"),                           # and so is one that says it is
                 text_part("losse notitie", disposition="attachment", filename="notities.txt")):
        message.attach(part)
    (tmp_path / "m.eml").write_bytes(message.as_bytes())
    assert [a.name for a in extract_eml(tmp_path / "m.eml", tmp_path / "out")[1]] == ["bevestiging.pdf", "inline.txt", "attachment_3.txt", "notities.txt"]


@pytest.mark.parametrize("maintype, subtype, disposition, name, expected", [
    ("application", "pdf", "attachment", "scan.pdf", ["scan.pdf"]),            # a PDF sent as the whole message
    ("application", "pdf", None, None, ["attachment_1.pdf"]),                  # also with no name and no disposition
    ("text", "plain", "attachment", "notities.txt", ["notities.txt"]),         # a text that says it is a file
    ("text", "plain", None, None, []),                                         # a text to read
    ("text", "html", None, None, []),
])
def test_a_message_of_one_part_is_an_attachment_unless_it_is_text_to_read(tmp_path, maintype, subtype, disposition, name, expected):
    message = EmailMessage()
    message["Subject"] = "Een deel"
    if maintype == "text":
        message.set_content("tekst", subtype=subtype, disposition=disposition, filename=name)
    else:
        message.set_content(b"%PDF-1", maintype=maintype, subtype=subtype, disposition=disposition, filename=name)
    (tmp_path / "m.eml").write_bytes(message.as_bytes())
    assert [a.name for a in extract_eml(tmp_path / "m.eml", tmp_path / "out")[1]] == expected


def test_a_pdf_sent_as_the_whole_message_is_its_attachment(tmp_path):
    message = EmailMessage()
    message["Subject"] = "Scan"
    message.set_content(b"%PDF-1.4 made up", maintype="application", subtype="pdf", filename="scan.pdf")
    (tmp_path / "m.eml").write_bytes(message.as_bytes())
    text, attachments = extract_eml(tmp_path / "m.eml", tmp_path / "out")
    assert text == "Scan" and [a.name for a in attachments] == ["scan.pdf"] and attachments[0].read_bytes() == b"%PDF-1.4 made up"


def test_reading_an_e_mail_again_writes_the_same_files_again(tmp_path, madeup_out):
    eml = write_eml(tmp_path / "m.eml", subject="S", attachments=[madeup_out / "MU01_conf.pdf"])
    first = extract_eml(eml, tmp_path / "out")
    assert extract_eml(eml, tmp_path / "out") == first and [p.name for p in first[1][0].parent.iterdir()] == ["MU01_conf.pdf"]


# --- scan_folder ---

def put(inbox: Path, source: Path, name: str | None = None) -> Path:
    """Copy the file into the inbox (made when it is not there yet), under its own name or under `name`."""
    inbox.mkdir(exist_ok=True)
    return Path(shutil.copy(source, inbox / (name or source.name)))


def scan(tmp_path: Path, inbox: Path, decider=None, now: datetime = NOW, settings=SETTINGS) -> ScanResult:
    """scan_folder with the store and the cases folder of this test."""
    return scan_folder(inbox, PoStore(tmp_path / "store"), tmp_path / "cases", settings, now, decider)


def review_items(tmp_path: Path) -> list[dict]:
    path = tmp_path / "cases" / "review_items.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def drawn_confirmation(path: Path, case_id: str = "MU01", drop: tuple[str, ...] = (), add: tuple[str, ...] = (), title: str | None = None) -> Path:
    """The made-up confirmation of `case_id`, drawn by the generator into `path` without the rows tagged in `drop` (the PO reference,
    for one) and with the text rows `add` below its heading. A different `title` gives a file with other bytes and the same text."""
    pages = confirmation_pages(SPECS[case_id])
    pages[0][:] = [row for row in pages[0] if row.ref not in drop]
    pages[0][2:2] = [Row([Text(0, text)]) for text in add]
    path.write_bytes(pdf_bytes(pages, title or path.name))
    return path


def drawn_po(path: Path, case_id: str = "MU01", heading: str | None = None) -> Path:
    """The first version of the made-up PO of `case_id`, drawn into `path` with another heading if one is given."""
    spec = SPECS[case_id]
    pages = po_pages(spec, spec.po.versions[0])
    if heading is not None:
        next(row for row in pages[0] if row.ref == "po_reference").texts[0].text = heading
    path.write_bytes(pdf_bytes(pages, path.name))
    return path


def inbox_of(tmp_path: Path) -> Path:
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    return inbox


def case_names(tmp_path: Path) -> list[str]:
    return sorted(p.name for p in (tmp_path / "cases").iterdir() if p.is_dir()) if (tmp_path / "cases").exists() else []


# the case, the file and the e-mail

def test_an_e_mail_with_a_confirmation_attached_opens_a_case_for_the_po_on_its_page(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Orderbevestiging", body="Bijgaand onze bevestiging.", attachments=[madeup_out / "MU01_conf.pdf"])
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.stored_pos == [] and r.skipped == [] and review_items(tmp_path) == []
    case = load_case(tmp_path / "cases", r.new_cases[0])
    assert (case.kind, case.po_number) == ("confirmation", "250101")
    assert [f.name for f in case.input_files] == ["MU01_conf.pdf"]                    # the document is the input, not the e-mail
    assert sha256_file(case.input_files[0]) == sha256_file(madeup_out / "MU01_conf.pdf")
    assert (inbox / "processed" / "m.eml").exists() and list(inbox.iterdir()) == [inbox / "processed"]


def test_an_e_mail_without_a_subject_or_body_opens_a_case_from_its_pdf(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    confirmation = (madeup_out / "MU01_conf.pdf").read_bytes()
    write_eml(inbox / "m.eml", subject=None, body=None, attachments=[("document.pdf", confirmation)])

    result = scan(tmp_path, inbox)

    [case_id] = result.new_cases
    case = load_case(tmp_path / "cases", case_id)
    [document] = case.input_files
    assert (case.kind, case.po_number) == ("confirmation", "250101")
    assert document.name == "document.pdf" and document.read_bytes() == confirmation
    assert result.skipped == [] and review_items(tmp_path) == []


def test_a_scan_in_an_e_mail_without_a_subject_or_body_is_listed_for_the_buyer(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    attachment = madeup_out / "MU05_conf.pdf"
    write_eml(inbox / "m.eml", subject=None, body=None, attachments=[attachment])
    label, reason = "m.eml/MU05_conf.pdf", "no text layer; class unknown"

    result = scan(tmp_path, inbox)

    assert result.new_cases == [] and case_names(tmp_path) == []
    assert result.skipped == [(label, reason)]
    [item] = review_items(tmp_path)
    assert (item["file"], item["reason"], item["sha256"]) == (label, reason, sha256_file(attachment))
    assert (inbox / "processed" / "m.eml").is_file()


@pytest.mark.parametrize("fields", [
    {"subject": "Bevestiging PO 250101"},                                                                      # in the subject
    {"body": "Uw inkooporder 250101 is bevestigd."},                                                           # in the plain-text body
    {"body": None, "html": "<p>Uw <b>inkooporder</b>&nbsp;250101 is bevestigd.</p>"},                          # in an HTML-only body
], ids=["subject", "body", "html"])
def test_the_po_number_in_the_e_mail_is_used_when_the_page_has_none(tmp_path, fields):
    inbox = inbox_of(tmp_path)
    pdf = drawn_confirmation(tmp_path / "conf.pdf", drop=("po_reference",))                                   # a confirmation that prints no PO number
    write_eml(inbox / "m.eml", attachments=[pdf], **fields)
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == []


def test_the_same_number_in_the_e_mail_and_on_the_page_counts_once(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging PO 250101", body="Ihre Bestellung 250101", attachments=[madeup_out / "MU01_conf.pdf"])
    assert scan(tmp_path, inbox).new_cases == ["250101_20261116T080000"]


def test_a_loose_confirmation_opens_a_case_and_its_file_moves_to_processed(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU04_conf.pdf")                                                                   # German: "Ihre Bestellung 250104"
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250104_20261116T080000"] and (inbox / "processed" / "MU04_conf.pdf").is_file() and not (inbox / "MU04_conf.pdf").exists()


def test_the_po_number_pattern_of_the_settings_is_used(tmp_path):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Ref REF-250199", attachments=[drawn_confirmation(tmp_path / "conf.pdf", drop=("po_reference",))])
    r = scan(tmp_path, inbox, settings=SETTINGS.model_copy(update={"po_number_pattern": r"REF-(\d{6})"}))
    assert r.new_cases == ["250199_20261116T080000"]


# two or more PO numbers

@pytest.mark.parametrize("make", [
    lambda inbox, tmp, out: write_eml(inbox / "m.eml", subject="Bevestiging PO 250102", attachments=[out / "MU01_conf.pdf"]),               # e-mail and page differ
    lambda inbox, tmp, out: write_eml(inbox / "m.eml", subject="Bevestiging", body="PO 250101\nPO 250102", attachments=[out / "MU01_conf.pdf"]),   # both in the body
    lambda inbox, tmp, out: write_eml(inbox / "m.eml", subject="Bevestiging", attachments=[drawn_confirmation(tmp / "c.pdf", add=("Ook inkooporder 250102",))]),  # both on the page
    lambda inbox, tmp, out: drawn_confirmation(inbox / "c.pdf", add=("Ook inkooporder 250102",)),                                           # a file, both on the page
], ids=["email-and-page", "body", "page-in-email", "page-in-file"])
def test_two_different_po_numbers_anywhere_make_no_case(tmp_path, madeup_out, make):
    inbox = inbox_of(tmp_path)
    make(inbox, tmp_path, madeup_out)
    r = scan(tmp_path, inbox)
    assert r.new_cases == [] and [reason for _, reason in r.skipped] == ["more than one PO number"] and case_names(tmp_path) == []
    assert [item["reason"] for item in review_items(tmp_path)] == ["more than one PO number"]
    assert [p.name for p in (inbox / "processed").iterdir()] == [r.skipped[0][0].partition("/")[0]]            # the file was handled, so it is filed


# review items

def test_a_review_item_is_a_json_line_with_the_time_the_file_the_reason_and_the_sha256_of_the_document(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging PO 250101 en PO 250102", attachments=[madeup_out / "MU01_conf.pdf"])
    scan(tmp_path, inbox)
    digest = sha256_file(madeup_out / "MU01_conf.pdf")                                                        # the attachment's own bytes
    assert (tmp_path / "cases" / "review_items.jsonl").read_text(encoding="utf-8") == (
        f'{{"time": "2026-11-16T08:00:00", "file": "m.eml/MU01_conf.pdf", "reason": "more than one PO number", "sha256": "{digest}"}}\n')


def test_a_review_item_names_its_document_by_the_sha256_of_its_bytes(tmp_path, madeup_out):
    """The sha256 of a review item is that of the document's own bytes: of the file, which keeps them in processed/, and of an
    attachment as attachment_of gives it from its e-mail there, so that the review page tells the document from another of the same
    name."""
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf", "scan.pdf")                                                       # a scan: no class
    write_eml(inbox / "m.eml", subject="Bevestiging PO 250101 en PO 250102", attachments=[madeup_out / "MU01_conf.pdf"])
    scan(tmp_path, inbox)
    processed = inbox / "processed"
    by_file = {item["file"]: item["sha256"] for item in review_items(tmp_path)}
    assert by_file == {"scan.pdf": sha256_file(processed / "scan.pdf"),
                       "m.eml/MU01_conf.pdf": hashlib.sha256(mailbox.attachment_of(processed / "m.eml", "MU01_conf.pdf")).hexdigest()}
    assert list(by_file.values()) == [sha256_file(madeup_out / name) for name in ("MU01_conf.pdf", "MU05_conf.pdf")]


def test_review_items_are_appended_and_a_name_is_kept_as_it_is(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf", "bevestiging é.pdf")                                              # a scan: no class
    scan(tmp_path, inbox)
    drawn_confirmation(inbox / "twee.pdf", add=("Ook inkooporder 250102",))
    scan(tmp_path, inbox, now=datetime(2026, 11, 16, 9, 30))
    items = review_items(tmp_path)
    assert items == [{"time": "2026-11-16T08:00:00", "file": "bevestiging é.pdf", "reason": "no text layer; class unknown",
                      "sha256": sha256_file(madeup_out / "MU05_conf.pdf")},
                     {"time": "2026-11-16T09:30:00", "file": "twee.pdf", "reason": "more than one PO number",
                      "sha256": sha256_file(inbox / "processed" / "twee.pdf")}]
    assert "é" in (tmp_path / "cases" / "review_items.jsonl").read_text(encoding="utf-8")                      # not escaped


def test_a_review_item_after_a_cut_off_line_starts_a_line_of_its_own(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    (tmp_path / "cases").mkdir()
    (tmp_path / "cases" / "review_items.jsonl").write_text('{"time": "2026-11-15T08:00:00", "fi', encoding="utf-8")     # a crash cut the line off
    put(inbox, madeup_out / "MU05_conf.pdf")
    scan(tmp_path, inbox)
    lines = (tmp_path / "cases" / "review_items.jsonl").read_text(encoding="utf-8").splitlines()
    assert lines[0] == '{"time": "2026-11-15T08:00:00", "fi' and json.loads(lines[1])["file"] == "MU05_conf.pdf" and len(lines) == 2


def test_a_review_item_that_cannot_be_written_is_an_error_and_not_also_a_skip(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")                                                                   # a scan: its skip comes with a review item
    (tmp_path / "cases").write_text("not a folder")                                                            # so the review file cannot be made
    r = scan(tmp_path, inbox)
    assert [name for name, _ in r.skipped] == ["MU05_conf.pdf"] and r.skipped[0][1].startswith("error: ")      # one entry, and it is the error
    assert (inbox / "MU05_conf.pdf").exists() and not (inbox / "processed").exists()


# PO PDFs

def test_po_pdfs_are_filed_in_the_store_whether_loose_or_in_an_e_mail(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU03_po_v1.pdf")
    write_eml(inbox / "m.eml", subject="Inkooporder", attachments=[madeup_out / "MU03_po_v2.pdf", madeup_out / "MU01_po_v1.pdf"])
    r = scan(tmp_path, inbox)
    assert r.stored_pos == ["250103", "250103", "250101"] and r.new_cases == [] and r.skipped == []
    assert [v.version for v in PoStore(tmp_path / "store").versions("250103")] == [1, 2] and len(PoStore(tmp_path / "store").versions("250101")) == 1
    assert sorted(p.name for p in (inbox / "processed").iterdir()) == ["MU03_po_v1.pdf", "m.eml"]


def test_a_po_pdf_that_the_store_holds_already_is_filed_as_the_version_it_is(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU03_po_v1.pdf")
    assert scan(tmp_path, inbox).stored_pos == ["250103"]
    put(inbox, madeup_out / "MU03_po_v1.pdf", "again.pdf")                                                     # the same bytes under another name
    assert scan(tmp_path, inbox).stored_pos == ["250103"] and len(PoStore(tmp_path / "store").versions("250103")) == 1


def test_a_po_pdf_that_arrives_with_its_confirmation_is_filed_before_the_confirmation_is_matched(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    drawn_confirmation(inbox / "a_confirmation.pdf", drop=("po_reference",))                                   # sorts before the PO and names no PO
    put(inbox, madeup_out / "MU01_po_v1.pdf", "z_po.pdf")
    r = scan(tmp_path, inbox)
    assert r.stored_pos == ["250101"] and r.new_cases == ["250101_20261116T080000"]


def test_a_po_pdf_that_the_store_refuses_stays_in_the_folder_as_an_error(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    drawn_po(inbox / "geen_nummer.pdf", heading="Inkooporder")                                                 # a PO that prints no PO number
    put(inbox, madeup_out / "MU01_po_v1.pdf")
    r = scan(tmp_path, inbox)
    assert r.stored_pos == ["250101"] and r.skipped == [("geen_nummer.pdf", "error: geen_nummer.pdf: no PO number found, so the PDF cannot be filed")]
    assert (inbox / "geen_nummer.pdf").exists() and not (inbox / "processed" / "geen_nummer.pdf").exists() and (inbox / "processed" / "MU01_po_v1.pdf").exists()


# the other classes

@pytest.mark.parametrize("lines, reason", [
    (("S01", "Adres", "Telefoon", "Pakbon 5", "Uw inkooporder 250101"), "packing_slip"), (("Rechnung 77",), "invoice"), (("Offerte 12",), "quotation"),
    (("Algemene voorwaarden",), "other")])
def test_a_document_of_another_class_is_skipped_with_its_class(tmp_path, lines, reason):
    inbox = inbox_of(tmp_path)
    drawn(inbox / "doc.pdf", page_of(*lines))
    r = scan(tmp_path, inbox, FakeDecider(None, 0.0))
    assert r == ScanResult(new_cases=[], stored_pos=[], skipped=[("doc.pdf", reason)], events=[("doc.pdf", "skipped", reason)])
    assert review_items(tmp_path) == []
    assert (inbox / "processed" / "doc.pdf").exists() and case_names(tmp_path) == [] and not (tmp_path / "store").exists()


def test_an_attachment_of_another_class_is_skipped_by_its_place_in_the_e_mail(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", attachments=[drawn(tmp_path / "pakbon.pdf", page_of("Pakbon 5")), madeup_out / "MU01_conf.pdf"])
    r = scan(tmp_path, inbox)
    assert r.skipped == [("m.eml/pakbon.pdf", "packing_slip")] and r.new_cases == ["250101_20261116T080000"]


# a file without a text layer

def test_a_scan_and_a_png_without_a_decider_are_skipped_and_left_to_the_buyer(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")
    put(inbox, madeup_out / "CART02.png")
    for decider in (None, NoDecider()):
        r = scan(tmp_path, inbox, decider)
        assert r.new_cases == [] and r.skipped == [("CART02.png", "no text layer; class unknown"), ("MU05_conf.pdf", "no text layer; class unknown")]
        for name in ("CART02.png", "MU05_conf.pdf"):
            shutil.move(inbox / "processed" / name, inbox / name)                                              # put them back for the second decider
    assert [item["file"] for item in review_items(tmp_path)] == ["CART02.png", "MU05_conf.pdf"] * 2
    assert {item["reason"] for item in review_items(tmp_path)} == {"no text layer; class unknown"}


def test_a_scan_that_the_decider_knows_is_handled_by_its_class(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging PO 250105", body="Bijgaand onze bevestiging.", attachments=[madeup_out / "MU05_conf.pdf"])
    decider = FakeDecider("confirmation", 0.9)
    r = scan(tmp_path, inbox, decider)
    assert r.new_cases == ["250105_20261116T080000"] and r.skipped == [] and review_items(tmp_path) == []
    [decision] = decider.decisions
    assert decision.kind == "document_type" and decision.context["file_name"] == "MU05_conf.pdf"
    assert decision.context["email_text"] == "Bevestiging PO 250105\nBijgaand onze bevestiging."


def test_a_png_that_the_decider_classes_as_a_confirmation_gets_a_case_without_a_po_number_when_nothing_names_one(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "CART02.png")                                                                      # a PNG: the quick read has nothing to read
    decider = FakeDecider("confirmation", 1.0)
    r = scan(tmp_path, inbox, decider)
    [case_id] = r.new_cases
    assert case_id == "unknown_20261116T080000" and load_case(tmp_path / "cases", case_id).po_number is None and r.skipped == []
    assert [f.name for f in load_case(tmp_path / "cases", case_id).input_files] == ["CART02.png"]
    assert set(decider.decisions[0].context) == {"file_name", "what_the_options_mean"}                         # a file that is no e-mail has no e-mail text


def test_a_scan_that_the_decider_is_unsure_about_is_skipped_for_review(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")
    r = scan(tmp_path, inbox, FakeDecider("confirmation", 0.5))
    assert r.new_cases == [] and r.skipped == [("MU05_conf.pdf", "no text layer; class unknown")]
    assert [item["file"] for item in review_items(tmp_path)] == ["MU05_conf.pdf"]


def test_a_scan_that_the_decider_knows_to_be_something_else_is_skipped_with_that_class_and_no_review_item(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "CART02.png")
    put(inbox, madeup_out / "MU05_conf.pdf")
    assert scan(tmp_path, inbox, FakeDecider("other", 0.95)).skipped == [("CART02.png", "other"), ("MU05_conf.pdf", "other")]
    assert review_items(tmp_path) == []
    put(inbox, madeup_out / "MU05_conf.pdf", "again.pdf")
    assert scan(tmp_path, inbox, FakeDecider("invoice", 0.95)).skipped == [("again.pdf", "invoice")]


class UnreachableDecider:
    """A decider whose service cannot be reached: it raises, as the client of a real one does."""
    name = "unreachable"

    def decide(self, d):
        raise ConnectionError("no connection")


def test_a_decider_that_cannot_be_reached_leaves_the_file_for_the_next_scan(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging PO 250105", attachments=[madeup_out / "MU05_conf.pdf"])
    r = scan(tmp_path, inbox, UnreachableDecider())
    assert r.new_cases == [] and r.skipped == [("m.eml/MU05_conf.pdf", "error: no connection")] and (inbox / "m.eml").exists() and review_items(tmp_path) == []
    assert scan(tmp_path, inbox, FakeDecider("confirmation", 0.9), now=datetime(2026, 11, 16, 8, 1)).new_cases == ["250105_20261116T080100"]
    assert (inbox / "processed" / "m.eml").exists()


@pytest.mark.parametrize("error, reason", [
    (RuntimeError("the model said:\n   no   answer"), "error: the model said: no answer"),             # one line, with single spaces
    (ValueError(), "error: ValueError"),                                                                # no message: the name of the exception
])
def test_the_message_of_an_error_is_one_line_and_never_empty(tmp_path, madeup_out, error, reason):
    class Failing:
        name = "failing"
        def decide(self, d): raise error

    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "CART02.png")
    assert scan(tmp_path, inbox, Failing()).skipped == [("CART02.png", reason)] and (inbox / "CART02.png").exists()


# the duplicate check

def test_a_confirmation_that_is_resent_in_an_e_mail_is_a_duplicate_of_the_case_it_opened(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_conf.pdf")
    assert len(scan(tmp_path, inbox).new_cases) == 1
    write_eml(inbox / "again.eml", subject="Nogmaals onze bevestiging", attachments=[madeup_out / "MU01_conf.pdf"])
    r = scan(tmp_path, inbox, now=datetime(2026, 11, 17, 8, 0))
    assert r.new_cases == [] and r.skipped == [("again.eml/MU01_conf.pdf", "duplicate")] and len(case_names(tmp_path)) == 1
    assert (inbox / "processed" / "again.eml").exists() and review_items(tmp_path) == []


def test_a_copy_in_the_same_scan_is_a_duplicate_of_the_case_opened_a_moment_before(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_conf.pdf", "a.pdf")
    put(inbox, madeup_out / "MU01_conf.pdf", "b.pdf")
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [("b.pdf", "duplicate")]
    assert find_case_by_hash(tmp_path / "cases", sha256_file(madeup_out / "MU01_conf.pdf")).case_id == r.new_cases[0]


def test_a_resent_file_is_a_duplicate_before_it_is_classed_so_it_costs_no_decision_and_needs_no_decider(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")                                                                   # a scan: only the decider can class it
    assert len(scan(tmp_path, inbox, FakeDecider("confirmation", 0.9)).new_cases) == 1
    put(inbox, madeup_out / "MU05_conf.pdf", "again.pdf")
    write_eml(inbox / "again.eml", attachments=[madeup_out / "MU05_conf.pdf"])
    decider = FakeDecider("invoice", 1.0)
    r = scan(tmp_path, inbox, decider, now=datetime(2026, 11, 17, 8, 0))
    assert r.new_cases == [] and r.skipped == [("again.eml/MU05_conf.pdf", "duplicate"), ("again.pdf", "duplicate")]
    assert decider.decisions == [] and review_items(tmp_path) == []                                            # not asked, and nothing for the buyer to look at
    put(inbox, madeup_out / "MU05_conf.pdf", "third.pdf")
    r = scan(tmp_path, inbox, UnreachableDecider(), now=datetime(2026, 11, 18, 8, 0))                         # and not even a decider that is down matters
    assert r.skipped == [("third.pdf", "duplicate")] and (inbox / "processed" / "third.pdf").exists()


def test_a_copy_of_a_scan_in_the_same_scan_is_a_duplicate_too_but_costs_its_decision(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf", "a.pdf")
    put(inbox, madeup_out / "MU05_conf.pdf", "b.pdf")
    decider = FakeDecider("confirmation", 0.9)
    r = scan(tmp_path, inbox, decider)
    assert r.new_cases == ["unknown_20261116T080000"] and r.skipped == [("b.pdf", "duplicate")]               # b was classed before a had its case
    assert [d.context["file_name"] for d in decider.decisions] == ["a.pdf", "b.pdf"]


def test_the_cases_are_searched_for_a_hash_once_for_each_file_of_a_scan(tmp_path, madeup_out, monkeypatch):
    asked = []
    real = find_case_by_hash
    monkeypatch.setattr("aid.sources.mailbox.find_case_by_hash", lambda root, digest: asked.append(digest) or real(root, digest))
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_conf.pdf", "a.pdf")
    put(inbox, madeup_out / "MU01_conf.pdf", "b.pdf")                                                           # a copy in the same scan
    put(inbox, madeup_out / "MU02_conf.pdf")
    put(inbox, madeup_out / "MU01_po_v1.pdf")
    drawn(inbox / "pakbon.pdf", page_of("Pakbon 5"))
    (inbox / "notities.docx").write_bytes(b"made up")                                                           # a type that is not read is not hashed
    r = scan(tmp_path, inbox)
    assert len(r.new_cases) == 2 and r.skipped == [("b.pdf", "duplicate"), ("notities.docx", "unsupported file type: .docx"), ("pakbon.pdf", "packing_slip")]
    assert len(asked) == 5 and sorted(set(asked)) == sorted({sha256_file(p) for p in inbox.glob("processed/*.pdf")})


def test_the_same_attachment_twice_in_one_e_mail_is_a_duplicate(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", attachments=[madeup_out / "MU01_conf.pdf", ("kopie.pdf", (madeup_out / "MU01_conf.pdf").read_bytes())])
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [("m.eml/kopie.pdf", "duplicate")]


def test_the_review_items_in_the_cases_folder_do_not_disturb_the_duplicate_check(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")                                                                   # a scan: a review item, so a file in cases/
    assert scan(tmp_path, inbox).new_cases == [] and review_items(tmp_path) != []
    put(inbox, madeup_out / "MU01_conf.pdf")
    assert len(scan(tmp_path, inbox).new_cases) == 1
    put(inbox, madeup_out / "MU01_conf.pdf", "again.pdf")
    assert scan(tmp_path, inbox).skipped == [("again.pdf", "duplicate")]


def test_the_same_text_in_another_file_is_not_a_duplicate(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_conf.pdf")
    drawn_confirmation(inbox / "other_bytes.pdf", title="another title")                                       # the same text, other bytes
    r = scan(tmp_path, inbox)
    assert len(r.new_cases) == 2 and r.skipped == []


# the quick read of a confirmation that names no PO

def test_a_confirmation_without_a_po_number_goes_to_the_one_po_that_holds_its_lines(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    PoStore(tmp_path / "store").add(madeup_out / "MU01_po_v1.pdf")
    drawn_confirmation(inbox / "conf.pdf", drop=("po_reference",))
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and load_case(tmp_path / "cases", r.new_cases[0]).po_number == "250101" and r.skipped == []


def test_a_confirmation_without_a_po_number_that_no_po_holds_gets_a_case_without_one(tmp_path):
    inbox = inbox_of(tmp_path)
    drawn_confirmation(inbox / "conf.pdf", drop=("po_reference",))                                             # the store holds nothing
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["unknown_20261116T080000"] and load_case(tmp_path / "cases", r.new_cases[0]).po_number is None
    assert r.skipped == [] and review_items(tmp_path) == []                                                     # the routing, not the source, sends it to review


def test_a_confirmation_whose_lines_two_pos_hold_gets_a_case_without_a_po_number(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    store = PoStore(tmp_path / "store")
    store.add(madeup_out / "MU01_po_v1.pdf")
    store.add(drawn_po(tmp_path / "twin.pdf", heading="Inkooporder 250199"))                                   # another PO with the same lines
    drawn_confirmation(inbox / "conf.pdf", drop=("po_reference",))
    assert scan(tmp_path, inbox).new_cases == ["unknown_20261116T080000"]


def test_a_confirmation_in_a_layout_that_no_template_knows_gets_a_case_without_a_po_number(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    PoStore(tmp_path / "store").add(madeup_out / "MU01_po_v1.pdf")
    drawn(inbox / "conf.pdf", page_of("Orderbevestiging", "Wij bevestigen uw bestelling van 10 slangen KM-1001 en 4 klemmen KM-1002."))
    assert scan(tmp_path, inbox).new_cases == ["unknown_20261116T080000"]


def test_the_layout_templates_are_loaded_once_per_scan_and_only_when_needed(tmp_path, madeup_out, monkeypatch):
    loads = []
    real = load_templates
    monkeypatch.setattr("aid.sources.mailbox.load_templates", lambda: loads.append(1) or real())
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_conf.pdf")                                                                   # names its PO: no quick read
    scan(tmp_path, inbox)
    assert loads == []
    for name in ("a.pdf", "b.pdf", "c.pdf"):
        drawn_confirmation(inbox / name, drop=("po_reference",), title=name)
    scan(tmp_path, inbox, now=datetime(2026, 11, 16, 9, 0))
    assert loads == [1]


def test_a_template_that_does_not_fit_the_pdf_is_no_error_but_no_lines(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    PoStore(tmp_path / "store").add(madeup_out / "MU01_po_v1.pdf")
    drawn(inbox / "conf.pdf", page_of("S01", "Orderbevestiging", "Pos Artikel Omschrijving Pos", "1 KM-1001 slang 1"))     # table_nl detects it, cannot read it
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["unknown_20261116T080000"] and r.skipped == [] and (inbox / "processed" / "conf.pdf").exists()


# case ids

def test_cases_of_one_po_opened_in_one_scan_get_ids_of_their_own(tmp_path):
    inbox = inbox_of(tmp_path)
    for name in ("a.pdf", "b.pdf", "c.pdf"):
        drawn_confirmation(inbox / name)                                                                       # three different files naming PO 250101
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000", "250101_20261116T080001", "250101_20261116T080002"] and r.skipped == []
    assert [load_case(tmp_path / "cases", c).input_files[0].name for c in r.new_cases] == ["a.pdf", "b.pdf", "c.pdf"]


def test_cases_without_a_po_number_opened_in_one_scan_get_ids_of_their_own(tmp_path):
    inbox = inbox_of(tmp_path)
    for name in ("a.pdf", "b.pdf"):
        drawn_confirmation(inbox / name, drop=("po_reference",))
    assert scan(tmp_path, inbox).new_cases == ["unknown_20261116T080000", "unknown_20261116T080001"]


def test_a_case_that_exists_is_not_touched_by_a_later_scan_at_the_same_time(tmp_path):
    inbox = inbox_of(tmp_path)
    drawn_confirmation(inbox / "first.pdf")
    [first] = scan(tmp_path, inbox).new_cases
    before = (tmp_path / "cases" / first / "case.json").read_bytes()
    drawn_confirmation(inbox / "second.pdf", title="second")
    assert scan(tmp_path, inbox).new_cases == ["250101_20261116T080001"] and (tmp_path / "cases" / first / "case.json").read_bytes() == before


def test_when_no_id_is_free_the_file_stays_as_an_error(tmp_path, monkeypatch):
    tried = []
    def taken(cases_root, kind, files, po_number, now, found_by=None, sender=None):
        tried.append(now)
        raise FileExistsError("the case exists")
    monkeypatch.setattr("aid.sources.mailbox.open_case", taken)
    inbox = inbox_of(tmp_path)
    drawn_confirmation(inbox / "conf.pdf")
    r = scan(tmp_path, inbox)
    assert r.new_cases == [] and r.skipped == [("conf.pdf", "error: the case exists")] and (inbox / "conf.pdf").exists()
    assert len(tried) == CASE_ID_TRIES and tried[-1] - tried[0] == timedelta(seconds=CASE_ID_TRIES - 1)


# filing

def test_processed_files_keep_their_name_and_a_taken_name_gets_a_number_before_the_extension(tmp_path):
    inbox = inbox_of(tmp_path)
    processed = inbox / "processed"
    processed.mkdir()
    for name in ("doc.pdf", "doc_2.pdf", "a.b.pdf"):
        drawn(processed / name, page_of("old"))
    for name in ("doc.pdf", "a.b.pdf"):
        drawn(inbox / name, page_of("Pakbon 5"))
    scan(tmp_path, inbox)
    assert sorted(p.name for p in processed.iterdir()) == ["a.b.pdf", "a.b_2.pdf", "doc.pdf", "doc_2.pdf", "doc_3.pdf"]
    assert (processed / "doc_3.pdf").read_bytes() != (processed / "doc.pdf").read_bytes()                      # the new one, not the old one, got the number
    drawn(inbox / "doc.pdf", page_of("Pakbon 6"))
    scan(tmp_path, inbox)
    assert (processed / "doc_4.pdf").exists()


def test_the_scan_sorts_file_names_as_text_even_with_windows_paths(tmp_path, monkeypatch):
    inbox = inbox_of(tmp_path)

    class WindowsEntry(type(inbox)):
        def __lt__(self, other):
            return PureWindowsPath(self.name) < PureWindowsPath(other.name)

        def is_file(self):
            return True

    # These two names cannot coexist in a normal Windows folder. Give the scan both without writing them to disk.
    entries = [WindowsEntry(inbox / name) for name in ("note.txt", "Note.txt")]
    monkeypatch.setattr(Path, "iterdir", lambda _: iter(entries))
    monkeypatch.setattr(mailbox, "to_processed", lambda _: None)

    assert scan(tmp_path, inbox).skipped == [
        ("Note.txt", "unsupported file type: .txt"),
        ("note.txt", "unsupported file type: .txt"),
    ]


def test_folders_in_the_folder_are_not_scanned(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    for folder in ("processed", "archive"):
        (inbox / folder).mkdir()
        put(inbox / folder, madeup_out / "MU01_conf.pdf", "old.pdf")
    r = scan(tmp_path, inbox)
    assert r == ScanResult(new_cases=[], stored_pos=[], skipped=[]) and sorted(p.name for p in inbox.iterdir()) == ["archive", "processed"]
    assert [p.name for p in (inbox / "processed").iterdir()] == ["old.pdf"] and [p.name for p in (inbox / "archive").iterdir()] == ["old.pdf"]


def test_an_empty_folder_gives_an_empty_result_and_creates_nothing(tmp_path):
    inbox = inbox_of(tmp_path)
    assert scan(tmp_path, inbox) == ScanResult(new_cases=[], stored_pos=[], skipped=[])
    assert list(inbox.iterdir()) == [] and list(tmp_path.iterdir()) == [inbox]


def test_a_folder_that_does_not_exist_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        scan(tmp_path, tmp_path / "nothing")


def test_the_result_is_new_for_every_scan(tmp_path):
    inbox = inbox_of(tmp_path)
    drawn(inbox / "doc.pdf", page_of("Pakbon 5"))
    first = scan(tmp_path, inbox)
    assert first.skipped == [("doc.pdf", "packing_slip")] and scan(tmp_path, inbox).skipped == [] and ScanResult().skipped == []


# files that cannot be handled

def test_a_file_that_raises_stays_where_it_is_and_the_others_are_handled(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    (inbox / "a_broken.pdf").write_bytes(b"this is not a PDF")
    put(inbox, madeup_out / "MU01_conf.pdf")
    r = scan(tmp_path, inbox)
    assert len(r.new_cases) == 1 and len(r.skipped) == 1 and r.skipped[0][0] == "a_broken.pdf" and r.skipped[0][1].startswith("error: ")
    assert "\n" not in r.skipped[0][1] and len(r.skipped[0][1]) > len("error: ")
    assert (inbox / "a_broken.pdf").read_bytes() == b"this is not a PDF" and sorted(p.name for p in inbox.iterdir()) == ["a_broken.pdf", "processed"]
    assert review_items(tmp_path) == []
    assert scan(tmp_path, inbox, now=datetime(2026, 11, 16, 8, 1)).skipped == r.skipped                      # tried again, and failed again


def test_an_attachment_that_raises_keeps_its_e_mail_and_the_other_attachments_are_handled(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", attachments=[("kapot.pdf", b"not a PDF"), madeup_out / "MU01_conf.pdf"])
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and [name for name, _ in r.skipped] == ["m.eml/kapot.pdf"] and r.skipped[0][1].startswith("error: ")
    assert (inbox / "m.eml").exists() and not (inbox / "processed").exists()
    again = scan(tmp_path, inbox, now=datetime(2026, 11, 16, 8, 1))                                           # the case is not opened twice
    assert again.new_cases == [] and again.skipped == [("m.eml/kapot.pdf", r.skipped[0][1]), ("m.eml/MU01_conf.pdf", "duplicate")]
    assert len(case_names(tmp_path)) == 1


def test_a_file_that_cannot_be_moved_stays_after_its_case_was_opened(tmp_path, madeup_out, monkeypatch):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_conf.pdf")
    monkeypatch.setattr(Path, "rename", lambda self, target: (_ for _ in ()).throw(PermissionError("file in use")))
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [("MU01_conf.pdf", "error: file in use")] and (inbox / "MU01_conf.pdf").exists()
    monkeypatch.undo()
    assert scan(tmp_path, inbox, now=datetime(2026, 11, 16, 8, 1)).skipped == [("MU01_conf.pdf", "duplicate")] and (inbox / "processed" / "MU01_conf.pdf").exists()


def test_an_e_mail_that_cannot_be_opened_stays(tmp_path, monkeypatch):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="S")
    def broken(path, out_dir): raise OSError("disk full")
    monkeypatch.setattr("aid.sources.mailbox.extract_eml", broken)
    assert scan(tmp_path, inbox).skipped == [("m.eml", "error: disk full")] and (inbox / "m.eml").exists()


# e-mails that pack their attachments deeper

def test_a_confirmation_in_a_nested_e_mail_opens_its_case(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    nested_eml(inbox / "m.eml", [("MU01_conf.pdf", (madeup_out / "MU01_conf.pdf").read_bytes())])
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [] and (inbox / "processed" / "m.eml").exists()


def test_a_confirmation_in_a_signed_e_mail_opens_its_case_and_the_signature_is_listed_as_a_file_not_read(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    nested_eml(inbox / "m.eml", [("MU01_conf.pdf", (madeup_out / "MU01_conf.pdf").read_bytes())], signed=True)
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [("m.eml/smime.p7s", "unsupported file type: .p7s")] and review_items(tmp_path) == []


@pytest.mark.parametrize("build", SHAPES.values(), ids=SHAPES.keys())
def test_a_confirmation_in_a_part_that_makes_the_body_opens_its_case_and_is_not_filed_away_unseen(tmp_path, madeup_out, build):
    inbox = inbox_of(tmp_path)
    message = build((madeup_out / "MU01_conf.pdf").read_bytes(), "MU01_conf.pdf")
    message["Subject"] = "Bevestiging"
    (inbox / "m.eml").write_bytes(message.as_bytes())
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [] and (inbox / "processed" / "m.eml").exists()


def test_a_confirmation_without_an_extension_is_read_as_a_pdf(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", attachments=[("Orderbevestiging", (madeup_out / "MU01_conf.pdf").read_bytes(), "application/pdf")])
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and [f.name for f in load_case(tmp_path / "cases", r.new_cases[0]).input_files] == ["Orderbevestiging.pdf"]


def test_an_attached_e_mail_is_skipped_under_its_own_name_and_the_pdf_in_it_is_not_taken(tmp_path, madeup_out):
    forwarded = EmailMessage()
    forwarded["Subject"] = "Doorgestuurd"
    forwarded.set_content("Zie bijlage")
    forwarded.add_attachment((madeup_out / "MU01_conf.pdf").read_bytes(), maintype="application", subtype="pdf", filename="MU01_conf.pdf")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", attachments=[("Fwd bevestiging.eml", forwarded), madeup_out / "MU02_conf.pdf"])
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250102_20261116T080000"] and r.skipped == [("m.eml/Fwd bevestiging.eml", "unsupported file type: .eml")]


def test_a_mail_with_only_a_picture_in_its_body_is_an_e_mail_without_attachments_and_gives_no_review_item(tmp_path):
    inbox = inbox_of(tmp_path)
    logo_eml(inbox / "m.eml")
    assert scan(tmp_path, inbox).skipped == [("m.eml", "no attachment")] and review_items(tmp_path) == [] and (inbox / "processed" / "m.eml").exists()


# files of other types, and e-mails without documents

def test_files_and_attachments_of_other_types_are_skipped_and_filed(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    (inbox / "notities.docx").write_bytes(b"made up")
    (inbox / "README").write_bytes(b"made up")
    write_eml(inbox / "m.eml", attachments=[("logo.jpg", b"made up"), madeup_out / "MU01_conf.pdf", ("Voorwaarden.DOCX", b"made up")])
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"]
    assert r.skipped == [("README", "unsupported file type: no extension"), ("m.eml/logo.jpg", "unsupported file type: .jpg"),
                         ("m.eml/Voorwaarden.DOCX", "unsupported file type: .docx"), ("notities.docx", "unsupported file type: .docx")]
    assert sorted(p.name for p in (inbox / "processed").iterdir()) == ["README", "m.eml", "notities.docx"] and review_items(tmp_path) == []


def test_an_e_mail_without_attachments_is_skipped_and_filed(tmp_path):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging PO 250101", body="Alles akkoord.")
    assert scan(tmp_path, inbox).skipped == [("m.eml", "no attachment")] and (inbox / "processed" / "m.eml").exists()


def test_an_extension_in_capitals_is_the_same_type(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_conf.pdf", "BEVESTIGING.PDF")
    write_eml(tmp_path / "x.eml", subject="S")
    put(inbox, tmp_path / "x.eml", "MAIL.EML")
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [("MAIL.EML", "no attachment")]


def test_what_is_skipped_is_listed_by_file_and_the_attachments_of_an_e_mail_in_their_order(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", attachments=[drawn(tmp_path / "pakbon.pdf", page_of("Pakbon 5")), ("logo.jpg", b"made up"),
                                            drawn(tmp_path / "factuur.pdf", page_of("Factuur 7")), ("kapot.pdf", b"not a PDF"),
                                            (None, b"made up", "application/x-made-up"), madeup_out / "MU05_conf.pdf"])
    (inbox / "a.docx").write_bytes(b"made up")
    drawn(inbox / "z.pdf", page_of("Offerte 3"))
    skipped = scan(tmp_path, inbox).skipped
    assert [name for name, _ in skipped] == ["a.docx", "m.eml/pakbon.pdf", "m.eml/logo.jpg", "m.eml/factuur.pdf", "m.eml/kapot.pdf",
                                             "m.eml/attachment_5", "m.eml/MU05_conf.pdf", "z.pdf"]
    assert [reason for _, reason in skipped if "pakbon" in _ or "factuur" in _ or "logo" in _] == ["packing_slip", "unsupported file type: .jpg", "invoice"]
    assert skipped[4][1].startswith("error: ") and skipped[5][1] == "unsupported file type: no extension" and skipped[6][1] == "no text layer; class unknown"


def test_what_is_skipped_is_listed_in_the_order_of_the_files(tmp_path, madeup_out):
    inbox = inbox_of(tmp_path)
    (inbox / "a.docx").write_bytes(b"made up")
    drawn(inbox / "b.pdf", page_of("Pakbon 5"))
    (inbox / "c.docx").write_bytes(b"made up")
    put(inbox, madeup_out / "MU01_conf.pdf", "d.pdf")
    put(inbox, madeup_out / "MU01_conf.pdf", "e.pdf")
    assert [name for name, _ in scan(tmp_path, inbox).skipped] == ["a.docx", "b.pdf", "c.docx", "e.pdf"]


def test_a_dot_file_is_neither_read_nor_skipped_nor_moved(tmp_path, madeup_out):
    inbox = tmp_path / "inbox"; inbox.mkdir(); shutil.copy(madeup_out / "MU01_conf.pdf", inbox)
    (inbox / ".DS_Store").write_bytes(b"made-up"); (inbox / ".hidden.pdf").write_bytes((madeup_out / "MU02_conf.pdf").read_bytes())
    r = scan_folder(inbox, PoStore(tmp_path / "store"), tmp_path / "cases", SETTINGS, datetime(2026, 11, 16, 8, 0))
    assert len(r.new_cases) == 1 and r.skipped == [] and (inbox / "processed" / "MU01_conf.pdf").exists()
    assert (inbox / ".DS_Store").read_bytes() == b"made-up" and (inbox / ".hidden.pdf").exists()
    assert not (inbox / "processed" / ".DS_Store").exists() and not (inbox / "processed" / ".hidden.pdf").exists()


# --- the answers to the aid's questions (final review, finding 9) ---

QUESTION_ID = "0123456789abcdef0123456789abcdef"            # the made-up id of a question the aid sent


def asked_case(tmp_path: Path, madeup_out):
    """A case under tmp_path/cases that sent a question (QUESTION_ID) and waits for the supplier."""
    from aid.case import open_case
    from aid.messaging import SentRecord, record_sent
    from aid.tests.fakes import case_result
    c = open_case(tmp_path / "cases", "confirmation", [madeup_out / "MU17_conf.pdf"], "250117", NOW)
    record_sent(c, SentRecord(message_id=QUESTION_ID, to=["sales@s17.example.com"], subject="Vraag over orderbevestiging PO 250117",
                              sent_at=NOW.isoformat(), template="line_missing_extra"))
    c.write_step(8, "result", case_result(c.case_id, "waiting"))
    return c


def answer_eml(path: Path, subject: str, sender: str = "sales@s17.example.com", attachments: list = ()) -> Path:
    """An e-mail that answers the question QUESTION_ID (In-Reply-To), with these attachments."""
    from email import message_from_bytes, policy
    message = message_from_bytes(write_eml(path, subject=subject, body="De hoeveelheid klopt.", attachments=attachments).read_bytes(),
                                 policy=policy.default)
    message.replace_header("From", sender)
    message["In-Reply-To"] = f"<{QUESTION_ID}@example.com>"
    path.write_bytes(message.as_bytes())
    return path


def test_a_reply_to_a_question_is_filed_into_its_case_and_opens_nothing(tmp_path, madeup_out):
    c = asked_case(tmp_path, madeup_out)
    inbox = inbox_of(tmp_path)
    answer_eml(inbox / "antwoord.eml", "Re: Vraag over orderbevestiging PO 250117", attachments=[madeup_out / "MU17_conf.pdf"])
    r = scan(tmp_path, inbox)
    assert r.replies == [("antwoord.eml", c.case_id)] and r.answered == [c.case_id] and r.new_cases == [] and r.skipped == []
    assert (c.root / "messages" / "replies" / "antwoord.eml").exists() and (inbox / "processed" / "antwoord.eml").exists()
    result = load_case(tmp_path / "cases", c.case_id).read_step("result")
    assert result["status"] == "review" and [i["reason"] for i in result["review_items"]] == ["supplier answered: read the reply"]


def test_a_bounce_of_a_question_is_filed_under_bounces_and_the_result_is_left(tmp_path, madeup_out):
    c = asked_case(tmp_path, madeup_out)
    before = c.read_step("result")
    inbox = inbox_of(tmp_path)
    answer_eml(inbox / "bounce.eml", "Undeliverable: Vraag over orderbevestiging PO 250117", sender="postmaster@example.com")
    r = scan(tmp_path, inbox)
    assert r.replies == [("bounce.eml", c.case_id)] and r.answered == [] and r.skipped == []
    assert (c.root / "messages" / "bounces" / "bounce.eml").exists() and c.read_step("result") == before


def test_an_e_mail_that_answers_no_question_is_handled_as_before(tmp_path, madeup_out):
    c = asked_case(tmp_path, madeup_out)
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "nieuw.eml", subject="Orderbevestiging", attachments=[madeup_out / "MU01_conf.pdf"])
    write_eml(inbox / "leeg.eml", subject="Re: iets anders")
    r = scan(tmp_path, inbox)
    assert r.replies == [] and len(r.new_cases) == 1 and r.skipped == [("leeg.eml", "no attachment")]
    assert not (c.root / "messages" / "replies").exists() and c.read_step("result")["status"] == "waiting"


# --- a PO layout in the settings: a PDF that fits it is a PO PDF ---

LAYOUT = SETTINGS.model_copy(update={"po_layout": MADEUP_LAYOUT})          # the made-up layout as the layout of the settings
EXACT = "inkoop@example.org"                                               # the made-up address the PO e-mails come from
ASKING = "Graag ontvangen wij uw orderbevestiging per e-mail."             # what a PO may say to its supplier


def asking_po(path: Path, case_id: str = "MU01") -> Path:
    """The first version of the made-up PO of `case_id` with a last row that asks the supplier for a confirmation."""
    spec = SPECS[case_id]
    pages = po_pages(spec, spec.po.versions[0])
    pages[0] += page_of(ASKING)
    return drawn(path, *pages)


def returned_po(path: Path, case_id: str = "MU08", title: tuple[str, ...] = ("S08", "Orderbevestiging")) -> Path:
    """A supplier's document that repeats the first page of the made-up PO of `case_id`, its PO label and title row included, below
    rows of its own (by default the supplier's name and the title of a confirmation)."""
    spec = SPECS[case_id]
    pages = po_pages(spec, spec.po.versions[0])
    pages[0][0:0] = page_of(*title)
    return drawn(path, *pages)


def test_with_a_layout_a_po_that_mentions_a_confirmation_is_filed_as_a_po(tmp_path):
    """A PO that asks for an order confirmation below its lines holds a keyword of a confirmation, which ranks first: without a layout
    it is taken for a confirmation and opens a case. With the layout of the settings it fits, and its header (the lines above the
    column titles) holds no such keyword, so it is a PO: it is filed, read with the layout, and no case is opened. A PO whose header
    holds the keyword is taken for a confirmation, as a supplier's confirmation that repeats the PO's page is."""
    inbox = inbox_of(tmp_path)
    po = asking_po(inbox / "po.pdf")
    assert classify_attachment(po, None) == "confirmation" and not titled_confirmation(first_page(po), MADEUP_LAYOUT)
    r = scan(tmp_path, inbox, settings=LAYOUT)
    assert r.stored_pos == ["250101"] and r.new_cases == [] and r.skipped == [] and case_names(tmp_path) == []
    [version] = PoStore(tmp_path / "store").versions("250101")
    assert (version.version, version.document.reader, len(version.document.lines)) == (1, "po_pdf:layout", 3)
    assert (inbox / "processed" / "po.pdf").exists()
    decider = FakeDecider("confirmation", 1.0)                              # a fitting PDF costs no decision
    asking_po(inbox / "po2.pdf", "MU02")
    assert scan(tmp_path, inbox, decider, settings=LAYOUT).stored_pos == ["250102"] and decider.decisions == []
    pages = po_pages(SPECS["MU03"], SPECS["MU03"].po.versions[0])
    pages[0][6:6] = page_of("Orderbevestiging verplicht binnen 2 werkdagen")     # in the header, right above the column titles
    asks_in_its_header = drawn(inbox / "po3.pdf", *pages)
    assert fits(first_page(asks_in_its_header), MADEUP_LAYOUT) and titled_confirmation(first_page(asks_in_its_header), MADEUP_LAYOUT)
    r = scan(tmp_path, inbox, settings=LAYOUT, now=datetime(2026, 11, 16, 9, 0))
    assert r.stored_pos == [] and r.new_cases == ["250103_20261116T090000"]


def test_a_document_titled_as_a_confirmation_opens_a_case_though_it_fits(tmp_path, madeup_out):
    """A supplier's confirmation that repeats the PO's own label and title row fits the layout, but a line above its title row holds a
    keyword of a confirmation: it is classed by the keywords, as without a layout, and opens a case. So does one whose title stands
    on its fourth line, below a letterhead of three lines. The made-up confirmations, which do not fit, open their cases as before."""
    inbox = inbox_of(tmp_path)
    returned = returned_po(inbox / "bevestiging.pdf")
    assert fits(first_page(returned), MADEUP_LAYOUT) and titled_confirmation(first_page(returned), MADEUP_LAYOUT)
    put(inbox, madeup_out / "MU01_conf.pdf")
    r = scan(tmp_path, inbox, settings=LAYOUT)
    assert r.new_cases == ["250101_20261116T080000", "250108_20261116T080000"] and r.stored_pos == [] and r.skipped == []
    assert [f.name for f in load_case(tmp_path / "cases", r.new_cases[1]).input_files] == ["bevestiging.pdf"]
    assert not (tmp_path / "store").exists()
    low = returned_po(inbox / "laag.pdf", title=("S08", "Postbus 1", "1234 AB Voorbeeldstad", "Orderbevestiging"))
    assert fits(first_page(low), MADEUP_LAYOUT) and titled_confirmation(first_page(low), MADEUP_LAYOUT)     # the title is its fourth line
    r = scan(tmp_path, inbox, settings=LAYOUT, now=datetime(2026, 11, 16, 9, 0))
    assert r.stored_pos == [] and r.new_cases == ["250108_20261116T090000"] and not (tmp_path / "store").exists()


TITLES = "Regel Artikel Omschrijving Aantal Eenheid Prijs Per Leverdatum"     # the title row of the made-up layout
LINE = "1 KM-1001 Kogelkraan 10 st 12,50 1 16-11-2026"


@pytest.mark.parametrize("header, titled", [
    ("S01\nOrderbevestiging\nUw inkooporder 250101", True), ("ORDER CONFIRMATION 4500123\nACME Ltd", True),
    ("Proefleverancier\nPostbus 1\n1234 AB Voorbeeldstad\nOrderbevestiging\nUw inkooporder 250101", True),   # below a letterhead
    ("Purchase order confirmation 4500123", True), ("Uw inkooporder 250101: orderbevestiging", True),        # anywhere on its line
    ("S04\n\n  \nAdres\nAuftragsbestätigung Nr. 7", True), ("AUFTRAGSBESTATIGUNG 7", True),                  # case and accents
    ("Inkooporder 250101\nVersie 1", False), ("Orderbevestigingen 2026\nS01", False),                       # no keyword as a word
    ("", False),
])
def test_a_header_that_holds_a_confirmation_keyword(header, titled):
    """With a layout set a PDF counts as titled as a confirmation when a line of its first page above its first title row holds a
    keyword of a confirmation as a whole word or phrase. Below the title row a keyword counts for nothing."""
    assert titled_confirmation(f"{header}\n{TITLES}\n{LINE}", MADEUP_LAYOUT) is titled
    assert titled_confirmation(f"Inkooporder 250101\n{TITLES}\n{LINE}\n{header}", MADEUP_LAYOUT) is False
    assert titled_confirmation(header, MADEUP_LAYOUT) is titled                 # a page without the title row: all its lines


def test_sender_of_gives_the_address_of_the_from_header_in_lower_case(tmp_path):
    assert sender_of(write_eml(tmp_path / "a.eml", sender="Inkoop <Inkoop@Example.ORG>")) == "inkoop@example.org"
    assert sender_of(write_eml(tmp_path / "b.eml", sender="sales@s01.example.com")) == "sales@s01.example.com"
    assert sender_of(write_eml(tmp_path / "c.eml", sender=None)) is None
    (tmp_path / "d.eml").write_bytes(b"From: not an address\r\nSubject: S\r\n\r\ntekst\r\n")
    assert sender_of(tmp_path / "d.eml") is None


def test_a_fitting_pdf_from_another_sender_opens_a_case(tmp_path, madeup_out):
    """With senders in the settings, a PDF that fits and came in an e-mail from anyone else is a confirmation, also when its title
    makes it a PO by the keywords, as a supplier's copy of the PO is: it opens a case and is not filed. From a listed address or
    domain it is filed, and so is a file that lies in the folder by itself, which has no sender."""
    listed = LAYOUT.model_copy(update={"po_senders": [EXACT]})
    po = madeup_out / "MU01_po_v1.pdf"
    assert classify_attachment(po, None) == "po_pdf"
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "a_supplier.eml", subject="Uw order", attachments=[po], sender="sales@s01.example.com")
    write_eml(inbox / "b_no_sender.eml", subject="Order", attachments=[madeup_out / "MU02_po_v1.pdf"], sender=None)
    r = scan(tmp_path, inbox, settings=listed)
    assert r.new_cases == ["250101_20261116T080000", "250102_20261116T080000"] and r.stored_pos == [] and r.skipped == []
    assert [f.name for f in load_case(tmp_path / "cases", r.new_cases[0]).input_files] == ["MU01_po_v1.pdf"]
    assert not (tmp_path / "store").exists()
    write_eml(inbox / "c_exact.eml", attachments=[madeup_out / "MU03_po_v1.pdf"], sender=f"Inkoop <{EXACT.upper()}>")
    put(inbox, madeup_out / "MU04_po_v1.pdf", "d_loose.pdf")
    r = scan(tmp_path, inbox, settings=listed, now=datetime(2026, 11, 16, 9, 0))
    assert r.stored_pos == ["250103", "250104"] and r.new_cases == [] and r.skipped == []
    # The supplier sends the same e-mail again: a fitting PDF that the sender list makes a confirmation is searched for as any
    # confirmation is, so it is a duplicate of the case it opened and opens no second one.
    write_eml(inbox / "e_supplier_again.eml", subject="Uw order", attachments=[po], sender="sales@s01.example.com")
    r = scan(tmp_path, inbox, settings=listed, now=datetime(2026, 11, 16, 10, 0))
    assert r.skipped == [("e_supplier_again.eml/MU01_po_v1.pdf", "duplicate")] and r.new_cases == [] and r.stored_pos == []
    assert len(case_names(tmp_path)) == 2
    for number, (senders, sender, filed) in enumerate([
            (["example.org"], "erp@example.org", True), (["@Example.org "], "erp@example.org", True),      # a domain, with or without "@"
            (["example.org"], "erp@mail.example.org", False), (["example.org"], "erp@example.org.example.com", False),
            (["other@example.org", EXACT], EXACT, True), ([], "sales@s01.example.com", True)]):             # an empty list: any sender
        folder = tmp_path / f"run{number}"
        folder.mkdir()
        write_eml(inbox_of(folder) / "m.eml", attachments=[madeup_out / "MU05_po_v1.pdf"], sender=sender)
        r = scan(folder, folder / "inbox", settings=LAYOUT.model_copy(update={"po_senders": senders}))
        assert (r.stored_pos, len(r.new_cases)) == ((["250105"], 0) if filed else ([], 1)), (senders, sender)


def test_a_fitting_pdf_is_filed_though_a_case_holds_its_bytes(tmp_path, madeup_out):
    """Before the layout was set, a PO that asks for a confirmation opened a case, which holds its bytes. Given again with the layout
    set it is filed as a PO: the fit is tested before the cases are searched for a duplicate. A PDF that does not fit is still a
    duplicate of the case that holds it."""
    inbox = inbox_of(tmp_path)
    po = asking_po(tmp_path / "po.pdf")
    put(inbox, po)
    put(inbox, madeup_out / "MU02_conf.pdf")
    first = scan(tmp_path, inbox)
    assert first.new_cases == ["250102_20261116T080000", "250101_20261116T080000"] and first.stored_pos == []
    assert find_case_by_hash(tmp_path / "cases", sha256_file(po)).case_id == "250101_20261116T080000"
    put(inbox, po, "again.pdf")
    put(inbox, madeup_out / "MU02_conf.pdf", "conf_again.pdf")
    assert scan(tmp_path, inbox, now=datetime(2026, 11, 16, 9, 0)).skipped == [("again.pdf", "duplicate"), ("conf_again.pdf", "duplicate")]
    put(inbox, po, "again.pdf")
    put(inbox, madeup_out / "MU02_conf.pdf", "conf_again.pdf")
    r = scan(tmp_path, inbox, settings=LAYOUT, now=datetime(2026, 11, 16, 10, 0))
    assert r.stored_pos == ["250101"] and r.new_cases == [] and r.skipped == [("conf_again.pdf", "duplicate")]
    assert [v.version for v in PoStore(tmp_path / "store").versions("250101")] == [1] and len(case_names(tmp_path)) == 2


def test_with_a_layout_a_po_pdf_that_does_not_fit_stays_as_an_error(tmp_path, madeup_out):
    """With a layout set no PDF is read with the made-up template: a made-up PO, which the keywords still class as a PO, is refused
    by the store under the second layout and stays in the folder, and the second made-up PO is filed. Without a layout the second
    made-up PO has no keyword and is skipped as before."""
    anders = SETTINGS.model_copy(update={"po_layout": ANDERS_LAYOUT})
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_po_v1.pdf")
    put(inbox, ANDERS_PO)
    r = scan(tmp_path, inbox, settings=anders)
    assert r.stored_pos == ["IB-2600417"] and r.new_cases == [] and [name for name, _ in r.skipped] == ["MU01_po_v1.pdf"]
    assert r.skipped[0][1].startswith("error: MU01_po_v1.pdf: the PDF does not fit the purchase order layout")
    assert "250101" not in r.skipped[0][1] and "Inkooporder" not in r.skipped[0][1]                     # no text of the PDF in the reason
    assert (inbox / "MU01_po_v1.pdf").exists() and (inbox / "processed" / "ANDERS_po_v1.pdf").exists()
    assert PoStore(tmp_path / "store").versions("250101") == []
    other = tmp_path / "other"
    other.mkdir()
    put(inbox_of(other), ANDERS_PO)
    assert scan(other, other / "inbox", FakeDecider(None, 0.0)).skipped == [("ANDERS_po_v1.pdf", "other")]


def test_a_po_number_that_cannot_be_a_folder_name_is_skipped_without_the_number(tmp_path):
    """A PO PDF that fits and whose PO number holds a slash is refused by the store: it stays in the folder as an error, and the reason,
    which the digest and runner.log repeat, names the setting and not the number."""
    inbox = inbox_of(tmp_path)
    drawn_po(inbox / "po.pdf", heading="Inkooporder PO/2026/0417")
    r = scan(tmp_path, inbox, settings=LAYOUT)
    [(name, reason)] = r.skipped
    assert name == "po.pdf" and reason.startswith("error: po.pdf: the PO number") and "po_layout.po_label" in reason
    assert "PO/2026/0417" not in reason and "2026" not in reason and (inbox / "po.pdf").exists() and r.stored_pos == []


def test_title_words_printed_close_together_are_held_against_the_layout_as_its_reader_cuts_them(tmp_path):
    """The scan tests the fit on the first page as the layout reader reads it, with cells printed close together cut apart: a PO whose
    titles Prijs and Per stand 2 points apart fits and is filed."""
    pages = po_pages(SPECS["MU01"], SPECS["MU01"].po.versions[0])
    prijs, per = (next(t for t in pages[0][6].texts if t.text == word) for word in ("Prijs", "Per"))
    per.x = prijs.x + stringWidth(prijs.text, prijs.font, prijs.size) + 2
    inbox = inbox_of(tmp_path)
    drawn(inbox / "po.pdf", *pages)
    assert "PrijsPer" in "\n".join(line.text for line in extract_lines(inbox / "po.pdf"))
    r = scan(tmp_path, inbox, settings=LAYOUT)
    assert r.stored_pos == ["250101"] and r.skipped == [] and r.new_cases == []


# --- an export of the ERP in the folder or on an e-mail (Task 40) ---

EXPORTS = SETTINGS.model_copy(update={"export_columns": EXPORT_COLUMNS})      # the column titles of the made-up export, as a map
EXPORT_NL = REPO_ROOT / "aid" / "madeup" / "tryout" / "EXPORT_nl.csv"           # the made-up export in a Dutch form


class Recording(PoStore):
    """The PO store, noting the name of each file it is given to file, in the order it gets them."""

    def __init__(self, root: Path):
        super().__init__(root)
        self.given: list[str] = []

    def add(self, pdf, *args, **kwargs):
        self.given.append(Path(pdf).name)
        return super().add(pdf, *args, **kwargs)

    def from_export(self, path, *args, **kwargs):
        self.given.append(Path(path).name)
        return super().from_export(path, *args, **kwargs)


def export_workbook(path: Path, case_id: str, quantity: str) -> Path:
    """The ERP export of the made-up PO of `case_id` saved as a workbook, the quantity of its first line given as `quantity`."""
    rows = list(csv.reader(io.StringIO(export_csv(SPECS[case_id]))))
    rows[1][rows[0].index("quantity")] = quantity
    workbook = Workbook()
    for row in rows:
        workbook.active.append(row)
    workbook.save(path)
    return path


def test_an_export_in_the_folder_or_on_an_e_mail_is_filed_first_and_listed(tmp_path, madeup_out):
    """With export_columns set, a .csv or .xlsx file one of whose rows holds every column title of the map is an export of the ERP. In
    the folder or as an attachment of an e-mail it is filed before the PO PDFs and the confirmations of the same scan, whatever its
    name, listed in stored_exports with the PO numbers of the file and those whose look it filed, and moved to processed/. So a
    confirmation that names no PO number finds the PO of an export of the same scan by its lines. The same rows again file nothing,
    and other rows are the next look."""
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU03_po_v1.pdf", "a_po.pdf")
    drawn_confirmation(inbox / "b_conf.pdf", drop=("po_reference",))                     # MU01's confirmation without its PO number
    (inbox / "z_export.csv").write_text(export_csv(SPECS["MU01"]), encoding="utf-8")      # PO 250101 as the ERP exports it, the last file
    store = Recording(tmp_path / "store")
    r = scan_folder(inbox, store, tmp_path / "cases", EXPORTS, NOW)
    assert store.given == ["z_export.csv", "a_po.pdf"]
    assert r.stored_exports == [("z_export.csv", ["250101"], ["250101"])] and r.stored_pos == ["250103"]
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == []
    assert sorted(p.name for p in (inbox / "processed").iterdir()) == ["a_po.pdf", "b_conf.pdf", "z_export.csv"]
    [look] = store.snapshots("250101")
    assert (look.document.reader, store.versions("250101")) == ("export:z_export.csv", [])
    write_eml(inbox / "m.eml", subject="Export uit Exact", attachments=[inbox / "processed" / "z_export.csv"])
    write_eml(inbox / "n.eml", subject="Export uit Exact", attachments=[export_workbook(tmp_path / "Orderregels.xlsx", "MU01", "12")])
    r = scan_folder(inbox, store, tmp_path / "cases", EXPORTS, NOW + timedelta(hours=1))
    assert r.stored_exports == [("m.eml/z_export.csv", ["250101"], []), ("n.eml/Orderregels.xlsx", ["250101"], ["250101"])]
    assert r.skipped == [] and r.new_cases == [] and r.stored_pos == []
    assert [look.document.lines[0].quantity.value for look in store.snapshots("250101")] == ["10", "12"]
    assert sorted(p.name for p in (inbox / "processed").iterdir()) == ["a_po.pdf", "b_conf.pdf", "m.eml", "n.eml", "z_export.csv"]


def test_another_spreadsheet_is_skipped_as_before(tmp_path, madeup_out):
    """A spreadsheet that is not an export is skipped and filed away, as before Task 40, and puts nothing into the store; the reason
    says why (ruling E8). With export_columns set, a .csv or .xlsx file that is_export does not take, because no row of it holds every
    column title of the map (a price list, an export with a title renamed) or because it cannot be read as a table (a damaged
    workbook), is skipped as a spreadsheet without the export's column titles, so the buyer sees in the digest why his file was not
    read. With export_columns empty every spreadsheet, the export itself included, is an unsupported file type, and an old .xls always
    is."""
    for name, settings in (("set", EXPORTS), ("empty", SETTINGS)):
        folder = tmp_path / name
        folder.mkdir()
        inbox = inbox_of(folder)
        (inbox / "export.csv").write_text(export_csv(SPECS["MU01"]), encoding="utf-8")
        (inbox / "titles.csv").write_text(export_csv(SPECS["MU01"]).replace("delivery_date", "leverdatum", 1), encoding="utf-8")
        (inbox / "kapot.xlsx").write_bytes(b"PK\x03\x04 a workbook cut off in the mail")
        (inbox / "prijslijst.csv").write_text("artikel;prijs\nKM-1001;12,50\n", encoding="utf-8")
        workbook = Workbook()
        workbook.active.append(["artikel", "prijs"])
        workbook.active.append(["KM-1001", 12.5])
        workbook.save(inbox / "prijslijst.xlsx")
        (inbox / "oud.xls").write_bytes(b"made up")
        r = scan(folder, inbox, settings=settings)
        names = ["kapot.xlsx", "oud.xls", "prijslijst.csv", "prijslijst.xlsx", "titles.csv"]
        if name == "set":
            assert r.stored_exports == [("export.csv", ["250101"], ["250101"])]
            assert r.skipped == [(file, "unsupported file type: .xls" if file == "oud.xls" else NOT_AN_EXPORT) for file in names]
            assert NOT_AN_EXPORT == "spreadsheet without the export's column titles"
            assert [p.name for p in (folder / "store").iterdir()] == ["250101"]          # the export's look and nothing else
        else:
            assert r.stored_exports == [] and not (folder / "store").exists()
            assert r.skipped == [(file, f"unsupported file type: {Path(file).suffix}") for file in ["export.csv", *names]]
        assert sorted(p.name for p in (inbox / "processed").iterdir()) == ["export.csv", *names] and list(inbox.glob("*.*")) == []
        assert r.new_cases == [] and r.stored_pos == [] and review_items(folder) == []


def test_a_refused_export_stays_as_an_error(tmp_path, madeup_out):
    """An export that the store refuses stays in the folder as an error, as a refused PO PDF does: here the Dutch export with
    export_fill_down off, whose second line has no PO number. The reason is the store's, which names the file and the row and no
    value; nothing of the export is filed, and the rest of the scan goes on. An e-mail that carries it stays as well. With the
    setting right it is filed at the next scan, and the same rows on the e-mail file nothing more."""
    inbox = inbox_of(tmp_path)
    shutil.copy(EXPORT_NL, inbox / EXPORT_NL.name)
    put(inbox, madeup_out / "MU01_po_v1.pdf")
    write_eml(inbox / "m.eml", subject="Export uit Exact", attachments=[EXPORT_NL])
    dutch = SETTINGS.model_copy(update={"export_columns": TRYOUT_EXPORT_COLUMNS, "export_decimal_comma": True})
    r = scan(tmp_path, inbox, settings=dutch)
    refused = "error: EXPORT_nl.csv, row 5: an item code without a PO number"
    assert r.skipped == [("EXPORT_nl.csv", refused), ("m.eml/EXPORT_nl.csv", refused)]
    assert r.stored_exports == [] and r.stored_pos == ["250101"] and r.new_cases == []
    assert (inbox / "EXPORT_nl.csv").exists() and (inbox / "m.eml").exists() and [p.name for p in (inbox / "processed").iterdir()] == ["MU01_po_v1.pdf"]
    assert not (tmp_path / "store" / "250301").exists() and not (tmp_path / "store" / "250302").exists()
    r = scan(tmp_path, inbox, settings=dutch.model_copy(update={"export_fill_down": True}), now=NOW + timedelta(hours=1))
    assert r.stored_exports == [("EXPORT_nl.csv", ["250301", "250302"], ["250301", "250302"]),
                                ("m.eml/EXPORT_nl.csv", ["250301", "250302"], [])]
    assert r.skipped == [] and sorted(p.name for p in (inbox / "processed").iterdir()) == ["EXPORT_nl.csv", "MU01_po_v1.pdf", "m.eml"]
    store = PoStore(tmp_path / "store")
    assert [look.supplier for number in ("250301", "250302") for look in store.snapshots(number)] == ["S21", "S22"]
    first = store.snapshots("250301")[0].document.lines[0]
    assert (first.quantity.text, first.quantity.value) == ("1.000", "1000")      # the scan passes the decimal comma (ruling E6)
    # A title of the map that stands twice in the title row, all the others there too: is_export takes the file and the store refuses
    # it, so it stays as an error, as the refusals of the rows do (ruling E8).
    text = EXPORT_NL.read_text(encoding="utf-8")
    (inbox / "dubbel.csv").write_text(text.replace(";Bedrag", ";Prijs", 1), encoding="utf-8")
    r = scan(tmp_path, inbox, settings=dutch.model_copy(update={"export_fill_down": True}), now=NOW + timedelta(hours=2))
    assert r.skipped == [("dubbel.csv", "error: dubbel.csv, row 3: the column 'Prijs' stands twice")] and (inbox / "dubbel.csv").exists()


def cart_export(price: str) -> str:
    """The ERP export of CART01's PO 250201 (export_csv of the generator), the price of its first line given as `price`."""
    return export_csv(SPECS["CART01"]).replace(",0.95,", f",{price},", 1)


def first_prices(store: PoStore) -> list[str]:
    """The price of the first line of each look at PO 250201, in the order of filing."""
    return [look.document.lines[0].unit_price.value for look in store.snapshots("250201")]


def test_a_kept_e_mail_does_not_file_its_export_again(tmp_path):
    """Ruling E1, the reviewers' kept e-mail: an e-mail stays in the folder while one of its attachments raises, here a PDF that only
    the decider can class while the decider cannot be reached, and every pass handles it again, its export included. Its export is
    filed once: after a newer export of the same PO, the kept e-mail's older export files nothing at the passes that follow, and the
    newer one stays the PO as it stands."""
    inbox = inbox_of(tmp_path)
    (tmp_path / "Inkooporderregels.csv").write_text(cart_export("0.95"), encoding="utf-8")
    note = drawn(tmp_path / "notitie.pdf", page_of("Hallo, zie de bijlage."))                    # no keyword: only the decider
    kept = write_eml(inbox / "20261116T075500_aaaa.eml", subject="Export", attachments=[tmp_path / "Inkooporderregels.csv", note])
    label = f"{kept.name}/Inkooporderregels.csv"
    store = PoStore(tmp_path / "store")
    filed = {1: [(label, ["250201"], ["250201"])], 2: [(label, ["250201"], []), ("Inkooporderregels.csv", ["250201"], ["250201"])],
             3: [(label, ["250201"], [])], 4: [(label, ["250201"], [])]}
    for number in range(1, 5):
        if number == 2:
            (inbox / "Inkooporderregels.csv").write_text(cart_export("0.99"), encoding="utf-8")      # a newer export, dropped
        r = scan_folder(inbox, store, tmp_path / "cases", EXPORTS, NOW + timedelta(minutes=number), UnreachableDecider())
        assert r.stored_exports == filed[number] and kept.exists(), number
        assert first_prices(store) == (["0.95"] if number == 1 else ["0.95", "0.99"]), number
        assert store.as_it_stands("250201").document.lines[0].unit_price.value == ("0.95" if number == 1 else "0.99"), number


def test_a_locked_export_file_is_not_filed_again(tmp_path, monkeypatch):
    """Ruling E1, the reviewers' locked file: two exports that cannot be moved to processed/ (on Windows a file still open in Excel;
    here a rename that raises PermissionError), the newer one saved under another name because the first is still open. Every pass
    handles both again: each is filed once, and after each pass the newer one is the PO as it stands."""
    locked = {"Inkooporderregels.csv", "Inkooporderregels 2.csv"}
    rename = Path.rename

    def refused(self, target):
        if self.name in locked:
            raise PermissionError(13, "the file is open in another program")
        return rename(self, target)
    monkeypatch.setattr(Path, "rename", refused)
    inbox = inbox_of(tmp_path)
    store = PoStore(tmp_path / "store")
    (inbox / "Inkooporderregels.csv").write_text(cart_export("0.95"), encoding="utf-8")
    for number in range(1, 5):
        if number == 2:
            (inbox / "Inkooporderregels 2.csv").write_text(cart_export("0.99"), encoding="utf-8")
        r = scan_folder(inbox, store, tmp_path / "cases", EXPORTS, NOW + timedelta(minutes=number))
        assert sum(len(new) for _, _, new in r.stored_exports) == (1 if number <= 2 else 0), number
        assert sorted(name for name, reason in r.skipped if reason.startswith("error: ")) == sorted(locked & {p.name for p in inbox.iterdir()})
        assert first_prices(store) == (["0.95"] if number == 1 else ["0.95", "0.99"]), number
        assert store.as_it_stands("250201").document.lines[0].unit_price.value == ("0.95" if number == 1 else "0.99"), number
    assert sorted(p.name for p in inbox.iterdir() if p.is_file()) == sorted(locked)


def test_a_file_that_stays_in_the_folder_is_given_once_and_one_put_there_anew_again(tmp_path, madeup_out):
    """Task 43, W16 with ruling E1: an export or a PO PDF that files nothing is still a look at the order at the time it was given
    (PoStore.given_at), and the list of changes to enter in Exact judges a tick against that time. A kept e-mail is handled again
    at every pass, its export and its PO PDF included: they were given once, so the passes that follow note nothing, and no tick
    made meanwhile is ended by a file that only lay there. The same export put into the folder anew is given again."""
    inbox = inbox_of(tmp_path)
    (tmp_path / "Inkooporderregels.csv").write_text(cart_export("0.95"), encoding="utf-8")
    note = drawn(tmp_path / "notitie.pdf", page_of("Hallo, zie de bijlage."))                    # no keyword: the e-mail stays
    kept = write_eml(inbox / "20261116T075500_aaaa.eml", subject="Export en order",
                     attachments=[tmp_path / "Inkooporderregels.csv", madeup_out / "MU01_po_v1.pdf", note])
    store = PoStore(tmp_path / "store")
    for number in range(1, 4):
        scan_folder(inbox, store, tmp_path / "cases", EXPORTS, NOW + timedelta(minutes=number), UnreachableDecider())
        assert kept.exists() and len(store.snapshots("250201")) == len(store.versions("250101")) == 1, number
        for po_number, name in (("250201", "e1"), ("250101", "v1")):
            assert store.given_at(po_number, name) == store.filed_at(po_number, name), (number, name)
            assert not (store.root / po_number / name / "given.txt").exists(), (number, name)
    anew = inbox / "Inkooporderregels van vandaag.csv"                                           # the same rows, saved anew
    anew.write_text(cart_export("0.95"), encoding="utf-8")
    after = store.filed_at("250201", "e1").timestamp() + 60
    os.utime(anew, (after, after))
    r = scan_folder(inbox, store, tmp_path / "cases", EXPORTS, NOW + timedelta(minutes=5), UnreachableDecider())
    assert (anew.name, ["250201"], []) in r.stored_exports and len(store.snapshots("250201")) == 1
    assert store.given_at("250201", "e1") > store.filed_at("250201", "e1") and store.given_at("250101", "v1") == store.filed_at("250101", "v1")


def test_the_exports_of_a_pass_are_filed_in_the_order_of_their_times(tmp_path):
    """Ruling E3: the exports of one pass are filed in the order of the modification times of their files in the folder, for an
    attachment that of its e-mail, the name breaking a tie only. So the newest export stands also when its name sorts first, as
    'Inkooporderregels (1).csv', the usual name of a second copy, sorts before 'Inkooporderregels.csv', and an export put into the
    folder under a name that begins with a letter sorts after every e-mail, whose name begins with its date."""
    ten = datetime(2026, 11, 16, 10, 0).timestamp()

    def saved(path: Path, text: str, minute: int) -> Path:
        path.write_text(text, encoding="utf-8")
        os.utime(path, (ten + 60 * minute, ten + 60 * minute))
        return path

    for number, (older, newer) in enumerate([("Inkooporderregels.csv", "Inkooporderregels (1).csv"),
                                              ("Inkooporderregels (1).csv", "Inkooporderregels.csv"), ("b.csv", "a.csv")]):
        folder = tmp_path / f"pass{number}"
        folder.mkdir()
        inbox = inbox_of(folder)
        saved(inbox / older, cart_export("0.95"), 0)
        saved(inbox / newer, cart_export("0.99"), 5)
        store = PoStore(folder / "store")
        r = scan_folder(inbox, store, folder / "cases", EXPORTS, NOW)
        assert [label for label, _, _ in r.stored_exports] == [older, newer] and first_prices(store) == ["0.95", "0.99"], (older, newer)
        assert store.as_it_stands("250201").document.lines[0].unit_price.value == "0.99"
    folder = tmp_path / "mail"
    folder.mkdir()
    inbox = inbox_of(folder)
    saved(inbox / "Orderregels.csv", cart_export("0.95"), 0)                                    # a loose export of 10:00
    attached = saved(folder / "Inkooporderregels.csv", cart_export("0.99"), 5)
    mail = write_eml(inbox / "20261116T100500_bbbb.eml", subject="Export", attachments=[attached])
    os.utime(mail, (ten + 300, ten + 300))                                                      # the e-mail of 10:05
    store = PoStore(folder / "store")
    r = scan_folder(inbox, store, folder / "cases", EXPORTS, NOW)
    assert [label for label, _, _ in r.stored_exports] == ["Orderregels.csv", f"{mail.name}/Inkooporderregels.csv"]
    assert store.as_it_stands("250201").document.lines[0].unit_price.value == "0.99"
    folder = tmp_path / "tie"                                                                   # the same time: the name decides
    folder.mkdir()
    inbox = inbox_of(folder)
    saved(inbox / "a.csv", cart_export("0.99"), 0)
    saved(inbox / "b.csv", cart_export("0.95"), 0)
    store = PoStore(folder / "store")
    r = scan_folder(inbox, store, folder / "cases", EXPORTS, NOW)
    assert [label for label, _, _ in r.stored_exports] == ["a.csv", "b.csv"] and first_prices(store) == ["0.99", "0.95"]


# --- the PO numbers the store holds (Task 36) ---

def worded(path: Path, case_id: str = "MU01", reference: str = "Uw referentie 250101", title: str | None = None) -> Path:
    """The made-up confirmation of `case_id` with the text of its PO reference row replaced: the number under a word that the default
    pattern does not know, for one."""
    pages = confirmation_pages(SPECS[case_id])
    next(row for row in pages[0] if row.ref == "po_reference").texts[0].text = reference
    path.write_bytes(pdf_bytes(pages, title or path.name))
    return path


def unreadable_lines(path: Path, *lines: str) -> Path:
    """A confirmation whose lines no layout template reads, so that the quick read by lines finds no PO: a title and free text."""
    return drawn(path, page_of("S01", "Orderbevestiging", *lines))


def test_of_several_numbers_the_one_the_store_holds_is_the_po(tmp_path, madeup_out):
    """Rule 2: the pattern finds two numbers, one in the e-mail and one on the page; the one the store holds is the PO, and no review
    item is written. A PO the store knows from an export only is held as well."""
    inbox = inbox_of(tmp_path)
    store = PoStore(tmp_path / "store")
    store.add(madeup_out / "MU01_po_v1.pdf")
    write_eml(inbox / "m.eml", subject="Bevestiging PO 250199", attachments=[madeup_out / "MU01_conf.pdf"])      # the page names 250101
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [] and review_items(tmp_path) == []
    (tmp_path / "export.csv").write_text(export_csv(SPECS["MU02"]), encoding="utf-8")
    store.from_export(tmp_path / "export.csv", EXPORT_COLUMNS)                                       # PO 250102, a look and no PDF
    write_eml(inbox / "n.eml", subject="Uw PO 250102", body="Onze order 250188", attachments=[madeup_out / "MU02_conf.pdf"])
    write_eml(inbox / "o.eml", subject="Bevestiging", body="PO 250188 en PO 250102",
              attachments=[drawn_confirmation(tmp_path / "c.pdf", "MU02", drop=("po_reference",))])
    r = scan(tmp_path, inbox, now=NOW + timedelta(hours=1))
    assert r.new_cases == ["250102_20261116T090000", "250102_20261116T090001"] and r.skipped == [] and review_items(tmp_path) == []


def test_several_numbers_none_or_two_of_them_held_are_skipped_as_before(tmp_path, madeup_out):
    """Rule 2 and ruling N5: when the store holds none of the numbers, or more than one with an item code of its PO on the first page,
    the document is skipped with its review item, as before. (A held number without an item code of its PO on the page does not count:
    test_of_several_pattern_numbers_a_held_one_counts_only_with_an_item_code_on_the_page.)"""
    both = unreadable_lines(tmp_path / "both.pdf", "Wij leveren 10 stuks KM-1001 en 2 stuks KM-0201.")
    for name, held, page in (("none", (), madeup_out / "MU01_conf.pdf"), ("both", ("MU01_po_v1.pdf", "MU02_po_v1.pdf"), both)):
        folder = tmp_path / name
        folder.mkdir()
        inbox = inbox_of(folder)
        for pdf in held:
            PoStore(folder / "store").add(madeup_out / pdf)
        write_eml(inbox / "m.eml", subject="Bevestiging PO 250101 en PO 250102", attachments=[page])
        r = scan(folder, inbox)
        assert r.new_cases == [] and r.skipped == [(f"m.eml/{page.name}", "more than one PO number")] and case_names(folder) == [], name
        assert [item["reason"] for item in review_items(folder)] == ["more than one PO number"], name


def test_a_number_under_another_word_is_found_when_the_store_holds_it_and_an_item_code_agrees(tmp_path, madeup_out):
    """Rule 3: the pattern finds no number, as "Uw referentie" is no word of it. A number the store holds that stands in the e-mail's
    text or on the first page as a word of its own gives the case its PO, when one of that PO's item codes stands on the first page
    as a word of its own. The quick read by lines cannot read these pages, so the number alone decides; a number with letters, as an
    ERP may give one, is held as well."""
    inbox = inbox_of(tmp_path)
    store = PoStore(tmp_path / "store")
    store.add(madeup_out / "MU01_po_v1.pdf")
    store.add(ANDERS_PO, ANDERS_LAYOUT)                                                             # PO IB-2600417, item KM-2301 among them
    on_page = unreadable_lines(tmp_path / "a.pdf", "Uw referentie: 250101", "Wij leveren 10 stuks KM-1001 op 16-11-2026.")
    assert find_po_numbers(first_page(on_page), SETTINGS.po_number_pattern) == []
    assert held_numbers(first_page(on_page), first_page(on_page), store) == ["250101"]
    put(inbox, on_page)
    write_eml(inbox / "m.eml", subject="Bevestiging", body="Uw referentie 250101", attachments=[
        unreadable_lines(tmp_path / "b.pdf", "Wij leveren 4 stuks KM-1002.")])                       # the number in the e-mail, the code on the page
    put(inbox, unreadable_lines(tmp_path / "c.pdf", "Uw ordernummer: IB-2600417", "10 st KM-2301 Kogelkraan DN25 messing"))
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000", "IB-2600417_20261116T080000", "250101_20261116T080001"] and r.skipped == []
    assert [load_case(tmp_path / "cases", case).input_files[0].name for case in r.new_cases] == ["a.pdf", "c.pdf", "b.pdf"]
    # the made-up confirmation itself with the number under another word: the same PO as with "Uw inkooporder"
    put(inbox, worded(tmp_path / "d.pdf"))
    assert scan(tmp_path, inbox, now=NOW + timedelta(hours=1)).new_cases == ["250101_20261116T090000"]


def test_a_held_number_without_an_item_code_of_that_po_decides_nothing(tmp_path, madeup_out):
    """Rule 3: a held number counts only with an item code of its own PO on the first page, as a word of its own; a code in the e-mail
    does not count, nor a code that is part of a longer word. A number that is part of a longer word, and a held number of fewer than
    four characters, count for nothing. Two held numbers decide nothing either. Each document then goes to the quick read by lines,
    which cannot read these pages: the case is opened without a PO number, as before."""
    store = PoStore(tmp_path / "store")
    store.add(madeup_out / "MU01_po_v1.pdf")
    store.add(madeup_out / "MU02_po_v1.pdf")
    (tmp_path / "short.csv").write_text(export_csv(SPECS["MU01"]).replace("250101", "123"), encoding="utf-8")
    store.from_export(tmp_path / "short.csv", EXPORT_COLUMNS)                                         # PO 123, with MU01's item codes
    pages = {"other code": ("Uw referentie: 250101", "Wij leveren 10 stuks KM-9999."),
             "code in a word": ("Uw referentie: 250101", "Wij leveren 10 stuks KM-10011."),
             "number in a word": ("Uw referentie: 2501019", "Wij leveren 10 stuks KM-1001."),
             "short number": ("Uw referentie: 123", "Wij leveren 10 stuks KM-1001."),
             "two numbers": ("Uw referenties: 250101 en 250102", "Wij leveren KM-1001 en KM-0201.")}
    inbox = inbox_of(tmp_path)
    for n, (what, lines) in enumerate(pages.items()):
        pdf = unreadable_lines(tmp_path / f"{n}.pdf", *lines)
        assert held_numbers(first_page(pdf), first_page(pdf), store) == (["250101", "250102"] if what == "two numbers" else []), what
        put(inbox, pdf)
    write_eml(inbox / "m.eml", subject="Uw referentie 250101", body="Artikel KM-1001",
              attachments=[unreadable_lines(tmp_path / "e.pdf", "Wij leveren 10 stuks.")])
    assert held_numbers("Uw referentie 250101\nArtikel KM-1001\nS01", "S01\nWij leveren 10 stuks.", store) == []
    r = scan(tmp_path, inbox)
    assert r.new_cases == [f"unknown_20261116T08000{n}" for n in range(6)] and r.skipped == [] and review_items(tmp_path) == []
    assert all(load_case(tmp_path / "cases", case).po_number is None for case in r.new_cases)


def test_a_held_number_counts_only_as_a_token_of_its_own(tmp_path, madeup_out):
    """Rulings N4 and N16: a held number counts only where it stands apart, not joined to letters or digits by "-", ".", "/" or "," on
    either side. So the year of a date ("21-10-2026"), the digits of an article code ("KM-1001") and those of an amount ("1250,00")
    never count, while a number before a full stop or a comma that a space or the end follows ("Uw referentie 250101.", "250101,
    250102") does. The colon is no joiner: a number that a label and a colon stand before counts ("Ref:250101", "Uw
    referentie:250101"), as a time never gives four digits on one side of its colon. The reviewers' year_word.py: MU01's confirmation
    that names its new order 2040, not filed yet, and is dated
    21-10-2026 holds no held number when the store holds PO 2026 with MU01's item codes (the quick read by lines still finds that PO by
    its item codes, as before Task 36); a page the quick read cannot read is opened without a PO number."""
    store = PoStore(tmp_path / "store")
    store.add(madeup_out / "MU01_po_v1.pdf")
    store.add(madeup_out / "MU02_po_v1.pdf")
    for number in ("2026", "1001", "1250"):                                     # POs of four digits with MU01's item codes
        (tmp_path / f"{number}.csv").write_text(export_csv(SPECS["MU01"]).replace("250101", number), encoding="utf-8")
        store.from_export(tmp_path / f"{number}.csv", EXPORT_COLUMNS)
    for text, numbers in (("Datum: 21-10-2026", []), ("Leverdatum 2026-10-21", []), ("Artikel KM-1001", []), ("Totaal 1250,00", []),
                          ("Bedrag 1250.00", []), ("Periode 2026/27", []), ("Ref:250101", ["250101"]), ("Uw ref.:2026", ["2026"]),
                          ("Uw referentie:250101", ["250101"]), ("Levering om 12:30, 2026-11-23", []),
                          ("Uw referentie 250101.", ["250101"]), ("Uw referenties 250101, 250102", ["250101", "250102"]),
                          ("Uw ref.: 2026", ["2026"]), ("Uw referentie 1250, levering in week 47", ["1250"]), ("(2026)", ["2026"]),
                          ("Uw referentie: 250101.\nMet vriendelijke groet", ["250101"]), ("Uw referentie 250101", ["250101"])):
        page = f"{text}\nWij leveren 10 stuks KM-1001 en KM-0201."                # KM-1001 holds the held number 1001 too
        assert held_numbers(page, page, store) == numbers, text
    year = worded(tmp_path / "year.pdf", reference="Uw referentie 2040")
    assert "Datum: 21-10-2026" in first_page(year) and held_numbers(first_page(year), first_page(year), store) == []
    inbox = inbox_of(tmp_path)
    put(inbox, unreadable_lines(tmp_path / "a.pdf", "Uw referentie 2040", "Datum: 21-10-2026", "Wij leveren 10 stuks KM-1002."))
    put(inbox, unreadable_lines(tmp_path / "b.pdf", "Totaal 1250,00", "Wij leveren 10 stuks KM-1002."))
    assert scan(tmp_path, inbox).new_cases == ["unknown_20261116T080000", "unknown_20261116T080001"]


def test_of_several_pattern_numbers_a_held_one_counts_only_with_an_item_code_on_the_page(tmp_path, madeup_out):
    """Ruling N5: a held number among several numbers the pattern finds counts only when one of the item codes of its PO as it stands
    stands on the first page as a word of its own, as held_numbers requires; exactly one such number gives the case its PO, otherwise
    the document is skipped with its review item, as before Task 36. "Uw inkooporder 250121 (vervangt 250101)" on MU02's page, with
    250101 held and none of its item codes on the page, is skipped; on MU01's page, with the item codes of 250101, it is a case of
    250101. (The default pattern finds 250101 only after one of its words, so the default's page says "vervangt inkooporder 250101";
    a pattern of the fields that knows "vervangt" finds it in the ruling's own words.)"""
    store = PoStore(tmp_path / "store")
    store.add(madeup_out / "MU01_po_v1.pdf")
    replacing = SETTINGS.model_copy(update={"po_number_pattern": r"(?i:Uw\s+inkooporder|vervangt)[\s:#.-]*(\d{6,8})(?!\d)"})
    for n, (settings, reference) in enumerate(((SETTINGS, "Uw inkooporder 250121 (vervangt inkooporder 250101)"),
                                               (replacing, "Uw inkooporder 250121 (vervangt 250101)"))):
        folder = tmp_path / f"pattern{n}"
        shutil.copytree(store.root, folder / "store")
        inbox = inbox_of(folder)
        assert find_po_numbers(reference, settings.po_number_pattern) == ["250121", "250101"]
        put(inbox, worded(tmp_path / "other.pdf", "MU02", reference))                    # MU02's item codes: none of 250101
        r = scan(folder, inbox, settings=settings)
        assert r.new_cases == [] and r.skipped == [("other.pdf", "more than one PO number")], reference
        assert [item["reason"] for item in review_items(folder)] == ["more than one PO number"], reference
        put(inbox, worded(tmp_path / "same.pdf", "MU01", reference))                     # MU01's item codes, those of 250101
        assert scan(folder, inbox, now=NOW + timedelta(hours=1), settings=settings).new_cases == ["250101_20261116T090000"], reference
    both = tmp_path / "both"                                                             # two held numbers, each with its item codes
    shutil.copytree(store.root, both / "store")
    (tmp_path / "repeat.csv").write_text(export_csv(SPECS["MU01"]).replace("250101", "250121"), encoding="utf-8")
    PoStore(both / "store").from_export(tmp_path / "repeat.csv", EXPORT_COLUMNS)
    put(inbox_of(both), worded(tmp_path / "same.pdf", "MU01", "Uw inkooporder 250121 (vervangt inkooporder 250101)"))
    r = scan(both, both / "inbox")
    assert r.new_cases == [] and r.skipped == [("same.pdf", "more than one PO number")]


def test_a_number_that_a_digit_follows_is_never_cut_short(tmp_path, madeup_out):
    """Rulings N7 and N26: find_po_numbers passes over a number that a digit follows directly in the text, at the end of the pattern's
    group, whatever the pattern: the default, an own pattern and the pattern of the fields alike. So under the default and the fields'
    form, whose match starts after a word, a longer number is taken whole or not at all; an own pattern whose match can start inside a
    number may still take a number's tail. The reviewers' run: MU01's confirmation whose reference reads "Order 1234567890" opens no case
    of a PO 12345678; with PO 250101 in the store the quick read by lines links it to that PO, as it links a confirmation without a
    number."""
    default = SETTINGS.po_number_pattern
    assert default == r"(?i:PO|Inkooporder|Bestelling|Bestellung|Order)[\s:#-]*(\d{6,8})"         # the default stays as it is
    for text, numbers in (("Order 1234567890", []), ("Uw inkooporder 1234567890", []), ("PO 123456789", []), ("Order 12345678", ["12345678"]),
                          ("Order 12345678.", ["12345678"]), ("Order 1234567890 en PO 250101", ["250101"]), ("PO 250101-2", ["250101"]),
                          ("PO 250101/1", ["250101"]), ("Order 250101AB", ["250101"])):
        assert find_po_numbers(text, default) == numbers, text
    fields = r"(?i:Order)[\s:#.-]*(\d{6,8})(?!\d)"
    assert find_po_numbers("Order 1234567890", fields) == [] and find_po_numbers("Order. 250101", fields) == ["250101"]
    assert find_po_numbers("Order. 250101", default) == []                     # the one difference: the fields' form passes a full stop
    own = r"REF-(\d{6})"
    assert find_po_numbers("REF-2501019 en REF-250102", own) == ["250102"] and find_po_numbers("REF-250101-9", own) == ["250101"]
    assert find_po_numbers("nr 1234567 en 250101", r"\d{6}") == ["250101"]                            # no group: the whole match
    assert find_po_numbers("Factuur 1234567", r"(\d{6})(?!\d)") == ["234567"]          # a match that starts inside a number: its tail
    inbox = inbox_of(tmp_path)
    PoStore(tmp_path / "store").add(madeup_out / "MU01_po_v1.pdf")
    put(inbox, worded(tmp_path / "cut.pdf", reference="Order 1234567890"))
    assert scan(tmp_path, inbox).new_cases == ["250101_20261116T080000"]


# What the scan gave each made-up confirmation before Task 36 (the code of ee7b12b): with its PO reference the PO the reference names,
# whatever the store holds, and the scans none; without it (the row of the reference taken out and the page drawn again, the scans
# with a text layer then) the PO the quick read by lines finds in a store of every made-up PO, which is none for MU19, whose merged
# line leaves one item code of its PO, and none in an empty store. A decider classes the two scans as confirmations.
GOT = {case_id: f"2501{case_id[2:]}" for case_id in (f"MU{n:02d}" for n in range(1, 21))}
GOT_WITHOUT_REFERENCE = GOT | {"MU19": None}


def test_every_made_up_confirmation_gets_the_po_it_got(tmp_path, madeup_out):
    """Rule 4: for every made-up confirmation the scan gives the PO it gave before, with its PO reference and without it, with the
    store empty and with every made-up PO in it."""
    specs = [spec for spec in SPECS.values() if spec.confirmation is not None]
    assert len(specs) == 20
    full = PoStore(tmp_path / "full")
    for pdf in sorted(madeup_out.glob("*_po_v*.pdf")):
        full.add(pdf)
    for reference in ("with", "without"):
        for stored in ("empty", "full"):
            folder = tmp_path / f"{reference}_{stored}"
            folder.mkdir()
            inbox = inbox_of(folder)
            for spec in specs:
                name = f"{spec.case_id}_conf.pdf"
                if reference == "with":
                    put(inbox, madeup_out / name)
                else:
                    drawn_confirmation(inbox / name, spec.case_id, drop=("po_reference",))
            if stored == "full":
                shutil.copytree(full.root, folder / "store")
            r = scan(folder, inbox, decider=FakeDecider("confirmation", 0.9))
            got = {load_case(folder / "cases", case).input_files[0].name[:4]: load_case(folder / "cases", case).po_number for case in r.new_cases}
            if reference == "with":
                expected = GOT | {"MU05": None, "MU16": None}
            else:
                expected = GOT_WITHOUT_REFERENCE if stored == "full" else dict.fromkeys(GOT)
            assert got == expected and r.skipped == [], (reference, stored)


# --- the events of a scan: what the tab 'Bestanden' shows of each file (Task 37) ---

def test_the_scan_records_an_event_for_each_outcome(tmp_path, madeup_out):
    """ScanResult.events holds (the file as the skipped list names it, the outcome, the detail) for each document the scan handled, in
    the order of the files and of the attachments of an e-mail: a PO PDF filed ("po", its number and version), a confirmation's case
    ("case", its id), an answer to a question of the aid ("answer", its case), a duplicate, a file of another type, a document of
    another class and an e-mail without an attachment ("skipped", the scan's reason), and an error ("error", never with its text). The
    fields the result had before stay as they were."""
    c = asked_case(tmp_path, madeup_out)
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_po_v1.pdf", "a_po.pdf")
    put(inbox, madeup_out / "MU01_conf.pdf", "b_conf.pdf")
    answer_eml(inbox / "c_antwoord.eml", "Re: Vraag over orderbevestiging PO 250117")
    put(inbox, madeup_out / "MU17_conf.pdf", "d_again.pdf")                       # the document of the asked case: a duplicate
    (inbox / "e_notes.docx").write_bytes(b"made-up")
    drawn(inbox / "f_factuur.pdf", page_of("Factuur 77", "Factuurdatum 16-11-2026"))
    (inbox / "g_bad.pdf").write_bytes(b"not a PDF")
    write_eml(inbox / "h_mail.eml", subject="Orderbevestiging", attachments=[madeup_out / "MU02_conf.pdf"])
    write_eml(inbox / "i_leeg.eml", subject="Re: iets anders")
    r = scan(tmp_path, inbox)
    assert r.events == [("a_po.pdf", "po", "250101 v1"), ("b_conf.pdf", "case", "250101_20261116T080000"),
                        ("c_antwoord.eml", "answer", c.case_id), ("d_again.pdf", "skipped", "duplicate"),
                        ("e_notes.docx", "skipped", "unsupported file type: .docx"), ("f_factuur.pdf", "skipped", "invoice"),
                        ("g_bad.pdf", "error", ""), ("h_mail.eml/MU02_conf.pdf", "case", "250102_20261116T080000"),
                        ("i_leeg.eml", "skipped", "no attachment")]
    # rule 8: the fields of the result as they were
    assert r.new_cases == ["250101_20261116T080000", "250102_20261116T080000"] and r.stored_pos == ["250101"]
    assert r.replies == [("c_antwoord.eml", c.case_id)] and r.answered == [c.case_id] and r.stored_exports == []
    assert [(name, "error" if reason.startswith("error: ") else reason) for name, reason in r.skipped] == [
        ("d_again.pdf", "duplicate"), ("e_notes.docx", "unsupported file type: .docx"), ("f_factuur.pdf", "invoice"), ("g_bad.pdf", "error"),
        ("i_leeg.eml", "no attachment")]
    assert list(ScanResult.model_fields) == ["new_cases", "stored_pos", "skipped", "replies", "answered", "stored_exports", "events"]
    assert (inbox / "g_bad.pdf").exists() and ScanResult().events == []


def test_a_file_the_scan_filed_before_is_received_before(tmp_path, madeup_out):
    """Amendment 1: a file the scan has filed before records "skipped" with the reason "duplicate", which the tab shows as 'Al eerder
    ontvangen: niets gedaan': a confirmation by the duplicate rule, a PO PDF that the store holds already (filed as the version it is,
    which files nothing) and an export file that the store has taken before (ruling E1: it files nothing more). The fields the result
    had before are as they were: the PO PDF is listed in stored_pos and the export in stored_exports all the same, and neither is in the
    skipped list. A new file with the rows of the latest look is an export filed with no PO new or changed."""
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_po_v1.pdf", "a_po.pdf")
    put(inbox, madeup_out / "MU02_conf.pdf", "b_conf.pdf")
    (inbox / "c_export.csv").write_text(export_csv(SPECS["MU01"]), encoding="utf-8")
    r = scan(tmp_path, inbox, settings=EXPORTS)
    assert r.events == [("a_po.pdf", "po", "250101 v1"), ("b_conf.pdf", "case", "250102_20261116T080000"), ("c_export.csv", "export", "1 1")]
    for name in ("a_po.pdf", "b_conf.pdf", "c_export.csv"):
        shutil.copy(inbox / "processed" / name, inbox / name)
    (inbox / "d_export.csv").write_text(export_csv(SPECS["MU01"]) + "\n", encoding="utf-8")       # the same rows in another file
    r = scan(tmp_path, inbox, settings=EXPORTS, now=NOW + timedelta(hours=1))
    assert r.events == [("a_po.pdf", "skipped", "duplicate"), ("b_conf.pdf", "skipped", "duplicate"), ("c_export.csv", "skipped", "duplicate"),
                        ("d_export.csv", "export", "1 0")]
    assert r.stored_pos == ["250101"] and r.new_cases == [] and r.skipped == [("b_conf.pdf", "duplicate")]
    assert sorted(r.stored_exports) == [("c_export.csv", ["250101"], []), ("d_export.csv", ["250101"], [])]
    assert [look.document.reader for look in PoStore(tmp_path / "store").snapshots("250101")] == ["export:c_export.csv"]
    # a PO PDF and an export that came before in an e-mail are received before as attachments too
    write_eml(inbox / "m.eml", subject="Inkooporder en export", attachments=[madeup_out / "MU01_po_v1.pdf", inbox / "processed" / "c_export.csv"])
    r = scan(tmp_path, inbox, settings=EXPORTS, now=NOW + timedelta(hours=2))
    assert r.events == [("m.eml/MU01_po_v1.pdf", "skipped", "duplicate"), ("m.eml/c_export.csv", "skipped", "duplicate")]


def test_an_export_in_a_workbook_with_two_filled_sheets_is_refused_and_not_filed(tmp_path):
    """Ruling Z17 of the second review round of the price list: an export of order lines that comes through the inbox as a workbook
    with more than one visible sheet with data is refused, by the outcome an export that cannot be read has, with this reason; no
    export is filed and the file stays. The same rows on a hidden first sheet are never read: the sheet that is seen is filed."""
    from aid.review import intake
    from aid.tests.test_po_export import NL as COLUMNS
    from aid.tests.test_po_export import ROWS, TITLES, sheets
    inbox = inbox_of(tmp_path)
    sheets(inbox / "twee.xlsx", [("Open", [TITLES, ROWS[0]], "visible"), ("Geleverd", [TITLES, ROWS[2]], "visible")])
    with_columns = SETTINGS.model_copy(update={"export_columns": COLUMNS})
    r = scan(tmp_path, inbox, settings=with_columns)
    assert r.events == [("twee.xlsx", "error", "export: several_sheets")] and r.stored_exports == []
    assert r.skipped == [("twee.xlsx", "error: twee.xlsx has more than one visible sheet with data")]
    assert (inbox / "twee.xlsx").exists() and not (tmp_path / "store").exists()
    assert intake.ERRORS["export: several_sheets"] == "files_error:sheets"                     # ruling Z31: a line of its own
    (inbox / "twee.xlsx").unlink()
    sheets(inbox / "verborgen.xlsx", [("vorige week", [TITLES, ROWS[2]], "hidden"), ("Orderregels", [TITLES, ROWS[0]], "visible")])
    r = scan(tmp_path, inbox, settings=with_columns, now=NOW + timedelta(hours=1))
    assert r.stored_exports == [("verborgen.xlsx", ["250301"], ["250301"])] and r.skipped == []
    [look] = PoStore(tmp_path / "store").snapshots("250301")
    assert [line.item_code.value for line in look.document.lines] == ["KM-3101"]
    # ruling Z16, through the inbox: a comma file with a row of more cells than its titles is refused the same way, by its reason
    (inbox / "komma.csv").write_text(",".join(TITLES) + "\n250302,1,KM-3102,Slangklem,1000,st,12,50,100,2026-11-24\n", encoding="utf-8")
    r = scan(tmp_path, inbox, settings=with_columns, now=NOW + timedelta(hours=2))
    assert r.events == [("komma.csv", "error", "export: cell_count")] and r.stored_exports == []
    assert r.skipped == [("komma.csv", "error: komma.csv, row 2: another number of cells than the row of column titles")]
    assert (inbox / "komma.csv").exists() and not (tmp_path / "store" / "250302").exists()
    assert intake.ERRORS["export: surplus_cells"] == intake.ERRORS["export: cell_count"] == "files_error:cells"
    # ruling Z30 through the inbox: a row with room at its end (the check's c16b) is refused as well
    (inbox / "komma.csv").write_text(",".join(TITLES) + ",Opmerking\n250302,1,KM-3102,Slangklem,1000,st,12,50,100,2026-11-24,\n", encoding="utf-8")
    r = scan(tmp_path, inbox, settings=with_columns, now=NOW + timedelta(hours=3))
    assert r.events == [("komma.csv", "error", "export: cell_count")] and not (tmp_path / "store" / "250302").exists()
    (inbox / "komma.csv").unlink()
    # ruling Z33 through the inbox: the order lines stand on a hidden sheet only
    sheets(inbox / "alleen verborgen.xlsx", [("vorige week", [TITLES, ROWS[2]], "hidden"), ("Blad2", [], "visible")])
    r = scan(tmp_path, inbox, settings=with_columns, now=NOW + timedelta(hours=4))
    assert r.events == [("alleen verborgen.xlsx", "error", "export: hidden_sheet")] and r.stored_exports == []
    assert (inbox / "alleen verborgen.xlsx").exists() and intake.ERRORS["export: hidden_sheet"] == "files_error:hidden_sheet"


def test_a_refused_export_records_the_reason_of_its_refusal_and_no_text(tmp_path):
    """Amendment 1: an export that the store refuses stays in the folder as an error, and its event names the reason of the export
    reader (ExportRefused.reason, one of REFUSALS), by which the tab shows its label, and never the text of the error."""
    inbox = inbox_of(tmp_path)
    shutil.copy(EXPORT_NL, inbox / EXPORT_NL.name)
    write_eml(inbox / "m.eml", subject="Export uit Exact", attachments=[EXPORT_NL])
    dutch = SETTINGS.model_copy(update={"export_columns": TRYOUT_EXPORT_COLUMNS, "export_decimal_comma": True})
    r = scan(tmp_path, inbox, settings=dutch)
    assert r.events == [("EXPORT_nl.csv", "error", "export: no_po_number"), ("m.eml/EXPORT_nl.csv", "error", "export: no_po_number")]
    assert r.skipped == [("EXPORT_nl.csv", "error: EXPORT_nl.csv, row 5: an item code without a PO number"),
                         ("m.eml/EXPORT_nl.csv", "error: EXPORT_nl.csv, row 5: an item code without a PO number")]
    (inbox / "dubbel.csv").write_text(EXPORT_NL.read_text(encoding="utf-8").replace(";Bedrag", ";Prijs", 1), encoding="utf-8")
    r = scan(tmp_path, inbox, settings=dutch.model_copy(update={"export_fill_down": True}), now=NOW + timedelta(hours=1))
    assert ("dubbel.csv", "error", "export: double_column") in r.events
    assert ("EXPORT_nl.csv", "export", "2 2") in r.events and ("m.eml/EXPORT_nl.csv", "skipped", "duplicate") in r.events


def test_a_try_out_outside_the_test_mode_and_a_guessed_link_record_their_own_outcome(tmp_path, madeup_out):
    """Amendment 9: a try-out document while the settings take none is skipped with the reason of Task 33, and a case whose PO the scan
    found otherwise than by the one number of the pattern (po_found_by in its case.json, Task 36's ruling N18) records the outcome
    "guess". A try-out in the test mode opens its case as any file does."""
    from aid.tryout import confirmation_pdf, made_from
    store = PoStore(tmp_path / "store")
    store.add(madeup_out / "MU01_po_v1.pdf")
    store.add(madeup_out / "MU08_po_v1.pdf")
    inbox = inbox_of(tmp_path)
    (inbox / "proef.pdf").write_bytes(confirmation_pdf(made_from(store, "250108"), "none", NOW))
    worded(inbox / "referentie.pdf")                                                 # "Uw referentie 250101": a held number
    r = scan(tmp_path, inbox)
    assert r.events == [("proef.pdf", "skipped", TRYOUT_OUTSIDE), ("referentie.pdf", "guess", "250101_20261116T080000")]
    assert load_case(tmp_path / "cases", "250101_20261116T080000").po_found_by == FOUND_HELD_NUMBER
    (inbox / "proef2.pdf").write_bytes(confirmation_pdf(made_from(store, "250108"), "none", NOW + timedelta(minutes=1)))
    r = scan(tmp_path, inbox, now=NOW + timedelta(hours=1), settings=SETTINGS.model_copy(update={"test_mode": True, "authorization_limit": None}))
    assert r.events == [("proef2.pdf", "case", "250108_20261116T090000")]


# --- the review round of the events (rulings O5, O6, O7 and O11) ---

def test_a_bounce_and_an_automatic_reply_are_recorded_as_what_they_are(tmp_path, madeup_out):
    """Ruling O5 (findings 5 and 9): an e-mail that file_answer files into its case is recorded by what file_reply makes of it (is_bounce
    and is_auto_reply tell them apart): a bounce as "bounce", an automatic reply as "auto" and a real reply as "answer", each with the
    id of its case. The fields of the result as before."""
    from email import message_from_bytes, policy
    c = asked_case(tmp_path, madeup_out)
    inbox = inbox_of(tmp_path)
    answer_eml(inbox / "a_bounce.eml", "Mail delivery failed: returning message to sender", sender="MAILER-DAEMON@example.com")
    auto = message_from_bytes(answer_eml(inbox / "b_afwezig.eml", "Automatisch antwoord: afwezig").read_bytes(), policy=policy.default)
    auto["Auto-Submitted"] = "auto-replied"
    (inbox / "b_afwezig.eml").write_bytes(auto.as_bytes())
    answer_eml(inbox / "c_antwoord.eml", "Re: Vraag over orderbevestiging PO 250117")
    r = scan(tmp_path, inbox)
    assert r.events == [("a_bounce.eml", "bounce", c.case_id), ("b_afwezig.eml", "auto", c.case_id), ("c_antwoord.eml", "answer", c.case_id)]
    assert r.replies == [("a_bounce.eml", c.case_id), ("b_afwezig.eml", c.case_id), ("c_antwoord.eml", c.case_id)]
    assert r.answered == [c.case_id] and r.skipped == []
    assert [sorted(p.name for p in (c.root / "messages" / sub).iterdir()) for sub in ("bounces", "auto", "replies")] == [
        ["a_bounce.eml"], ["b_afwezig.eml"], ["c_antwoord.eml"]]


def test_a_message_of_the_aids_own_side_is_recorded_as_such(tmp_path, madeup_out):
    """Ruling S21 of the review round of Task 44: an e-mail that names a question and whose sender is the buyer's address, the
    aid's, the mailbox's of the settings or one the caller adds (the signed-in account's) is filed with its case under own/ and
    recorded as "own": it is no supplier's answer, so its case is not among the answered ones and keeps its result."""
    c = asked_case(tmp_path, madeup_out)
    before = c.read_step("result")
    inbox = inbox_of(tmp_path)
    settings = SETTINGS.model_copy(update={"mailbox": "orders@example.com"})
    for name, sender in (("a.eml", "buyer@example.com"), ("b.eml", "De assistent <AID@example.com>"), ("c.eml", "orders@example.com"),
                         ("d.eml", "inkoop@example.com")):
        answer_eml(inbox / name, "RE: Vraag over orderbevestiging PO 250117", sender=sender)
    r = scan_folder(inbox, PoStore(tmp_path / "store"), tmp_path / "cases", settings, NOW, None, own=["Inkoop@example.com", None])
    assert r.events == [(name, "own", c.case_id) for name in ("a.eml", "b.eml", "c.eml", "d.eml")]
    assert r.answered == [] and r.skipped == [] and c.read_step("result") == before
    assert sorted(p.name for p in (c.root / "messages" / "own").iterdir()) == ["a.eml", "b.eml", "c.eml", "d.eml"]
    assert not (c.root / "messages" / "replies").exists() and [p.name for p in inbox.iterdir()] == ["processed"]
    answer_eml(inbox / "d.eml", "RE: Vraag over orderbevestiging PO 250117", sender="inkoop@example.com")       # without the caller's address
    r = scan(tmp_path, inbox, settings=settings)
    assert r.events == [("d.eml", "answer", c.case_id)] and r.answered == [c.case_id]


def test_a_version_the_store_holds_from_another_file_is_an_error_of_its_own(tmp_path, madeup_out):
    """Ruling O6 (finding 11): a PO PDF that prints the version number of a version the store holds from another file, the same order
    printed again with other bytes, is refused by the store with VersionHeld, and the scan records it as an error with the detail
    "version", without a layout in the settings and with one; it stays in the folder, as any error does, and the skipped list names it
    as before. Any other error keeps the empty detail."""
    reprint = (madeup_out / "MU03_po_v1.pdf").read_bytes() + b"\n% printed again\n"
    for name, settings in (("plain", SETTINGS), ("layout", SETTINGS.model_copy(update={"po_layout": MADEUP_LAYOUT}))):
        folder = tmp_path / name
        folder.mkdir()
        inbox = inbox_of(folder)
        put(inbox, madeup_out / "MU03_po_v1.pdf", "Inkooporder 250103.pdf")
        assert scan(folder, inbox, settings=settings).events == [("Inkooporder 250103.pdf", "po", "250103 v1")], name
        (inbox / "Inkooporder 250103 opnieuw.pdf").write_bytes(reprint)
        (inbox / "kapot.pdf").write_bytes(b"not a PDF")
        r = scan(folder, inbox, settings=settings, now=NOW + timedelta(minutes=1))
        assert r.events == [("Inkooporder 250103 opnieuw.pdf", "error", "version"), ("kapot.pdf", "error", "")], name
        assert [reason.startswith("error: ") for _, reason in r.skipped] == [True, True] and r.stored_pos == [], name
        assert (inbox / "Inkooporder 250103 opnieuw.pdf").exists() and (inbox / "kapot.pdf").exists(), name


def test_a_file_that_cannot_be_moved_has_no_event_of_an_error(tmp_path, madeup_out, monkeypatch):
    """Ruling O7 (finding 6): a file that the scan handled and cannot move to processed/ (on Windows another program holds it) keeps the
    event of what it became as its only event, so that the tab never says that it could not be read; it stays in the folder, and the
    skipped list names the failure of the move as before, for the digest and runner.log. The next scan finds it received before and
    moves it once it can."""
    rename = Path.rename

    def refused(self, target):
        if self.name == "po.pdf" and self.parent.name == "inbox":
            raise PermissionError(13, "made-up: the file is in use by another program")
        return rename(self, target)
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_po_v1.pdf", "po.pdf")
    monkeypatch.setattr(Path, "rename", refused)
    r = scan(tmp_path, inbox)
    assert r.events == [("po.pdf", "po", "250101 v1")] and r.stored_pos == ["250101"]
    assert [(name, reason.startswith("error: ")) for name, reason in r.skipped] == [("po.pdf", True)] and (inbox / "po.pdf").exists()
    monkeypatch.setattr(Path, "rename", rename)
    r = scan(tmp_path, inbox, now=NOW + timedelta(minutes=1))
    assert r.events == [("po.pdf", "skipped", "duplicate")] and (inbox / "processed" / "po.pdf").exists() and r.skipped == []


def test_an_export_without_order_lines_is_skipped_with_a_reason_of_its_own(tmp_path):
    """Ruling O11 (finding 16): an export that holds the column titles of the map and no order line (an overview exported with a filter
    that matches nothing) files nothing: it is skipped with the reason NO_ORDER_LINES, which the digest lists, and moved to
    processed/ as any skipped file; stored_exports lists it as before, with no PO."""
    inbox = inbox_of(tmp_path)
    (inbox / "leeg.csv").write_text(",".join(EXPORT_COLUMNS.values()) + "\n", encoding="utf-8")
    r = scan(tmp_path, inbox, settings=EXPORTS)
    assert r.events == [("leeg.csv", "skipped", NO_ORDER_LINES)] and r.skipped == [("leeg.csv", NO_ORDER_LINES)]
    assert r.stored_exports == [("leeg.csv", [], [])] and (inbox / "processed" / "leeg.csv").exists() and not (tmp_path / "store").exists()
    assert NO_ORDER_LINES == "export without order lines"


# --- the purchase orders of the folder for orders (sync_orders of aid/sources/microsoft_mail.py) ---

ORDER_STEM = "20261112T080030_0123456789ab"            # the time and the mark that sync_orders gives an order file before its code
MARKER = "MadeUpMarker0001"                            # a made-up word inside the PDFs that must never be said anywhere


def code(data: bytes) -> str:
    """The code of an order file: the first 8 hex digits of the sha256 of the PDF."""
    return hashlib.sha256(data).hexdigest()[:8]


def titled_anders() -> bytes:
    """The second made-up PO (aid/madeup/tryout) with "Orderbevestiging" as the first line of its page: it fits ANDERS_LAYOUT, and its
    header holds a word of a confirmation."""
    from aid.madeup.generate import tryout_po_pages
    pages = tryout_po_pages()
    pages[0][0:0] = page_of("Orderbevestiging")
    return pdf_bytes(pages, "made-up confirmation in the PO's layout")


def test_an_order_file_is_filed_as_a_purchase_order_and_never_classed_again(tmp_path, madeup_out):
    """A bare file named as the folder for orders names one (is_order_file) is a PO PDF whatever its page says: it is never searched
    as a duplicate of a case, never classed again and never given to the decider, and the store files it as any PO PDF. So a
    confirmation under such a name opens no case: the store, which reads no PO number from it, refuses it, and it stays in the
    folder as an error. The same confirmation under its own name opens a case, as before."""
    inbox, decider = inbox_of(tmp_path), FakeDecider(None, 0.0)
    po = (madeup_out / "MU01_po_v1.pdf").read_bytes()
    order = f"{ORDER_STEM}_{code(po)}.order.pdf"
    (inbox / order).write_bytes(po)
    r = scan(tmp_path, inbox, decider)
    assert r.stored_pos == ["250101"] and r.events == [(order, "po", "250101 v1")] and (inbox / "processed" / order).exists()
    conf = (madeup_out / "MU01_conf.pdf").read_bytes()
    named = f"{ORDER_STEM}_{code(conf)}.order.pdf"
    (inbox / named).write_bytes(conf)
    r = scan(tmp_path, inbox, decider, now=NOW + timedelta(minutes=1))
    assert r.new_cases == [] and r.stored_pos == [] and r.events == [(named, "error", "")] and (inbox / named).exists()
    assert case_names(tmp_path) == [] and decider.decisions == []
    put(inbox, madeup_out / "MU01_conf.pdf")                                     # the control: its own name
    r = scan(tmp_path, inbox, decider, now=NOW + timedelta(minutes=2))
    assert r.new_cases == ["250101_20261116T080200"] and decider.decisions == []


def test_an_attachment_named_like_an_order_file_is_judged_as_any_attachment(tmp_path, madeup_out):
    """Only a bare file of the watched folder can be a purchase order of the folder for orders: an attachment of an e-mail under such
    a name came in a message and is judged as any attachment, the senders of the purchase orders included."""
    inbox = inbox_of(tmp_path)
    conf = (madeup_out / "MU01_conf.pdf").read_bytes()
    write_eml(inbox / "bevestiging.eml", "Orderbevestiging", attachments=[(f"{ORDER_STEM}_{code(conf)}.order.pdf", conf)],
              sender="s01@example.com")
    r = scan(tmp_path, inbox)
    assert r.new_cases == ["250101_20261116T080000"] and r.stored_pos == []
    anders = ANDERS_PO.read_bytes()
    other = tmp_path / "other"
    other.mkdir()
    write_eml(other / "bestelling.eml", "Bestelling", attachments=[(f"{ORDER_STEM}_{code(anders)}.order.pdf", anders)], sender="s01@example.com")
    senders = SETTINGS.model_copy(update={"po_layout": ANDERS_LAYOUT, "po_senders": ["inkoop@example.org"]})
    r = scan_folder(other, PoStore(tmp_path / "store2"), tmp_path / "cases2", senders, NOW)
    assert r.stored_pos == [] and [outcome for _, outcome, _ in r.events] in (["case"], ["guess"]) and len(r.new_cases) == 1


def test_is_po_pdf_follows_the_layout_when_one_is_saved_and_else_the_title_words(tmp_path, madeup_out, monkeypatch):
    """is_po_pdf classes the bytes of a PDF from memory, as the folder for orders reads them: with the layout of the settings, a first
    page that fits it and whose header names no confirmation; without one, the title words of the made-up purchase orders. A PDF
    without text, a damaged PDF and bytes that are no PDF are none, whatever the settings, and nothing is written anywhere. Only the
    first page is read, so a long PDF holds the folder for a moment only."""
    from aid.tests.helpers import damaged_encrypt_pdf, damaged_info_pdf, empty_page_pdf
    layout = SETTINGS.model_copy(update={"po_layout": ANDERS_LAYOUT})
    po, conf, anders, titled = ((madeup_out / "MU01_po_v1.pdf").read_bytes(), (madeup_out / "MU01_conf.pdf").read_bytes(), ANDERS_PO.read_bytes(),
                                titled_anders())
    check = tmp_path / "titled.pdf"
    check.write_bytes(titled)
    assert fits(first_page(check), ANDERS_LAYOUT) and titled_confirmation(first_page(check), ANDERS_LAYOUT)
    check.unlink()
    table = [(layout, anders, True), (layout, po, False), (SETTINGS, po, True), (SETTINGS, conf, False), (SETTINGS, anders, False),
             (layout, titled, False)]
    for settings in (SETTINGS, layout):
        table += [(settings, data, False) for data in (empty_page_pdf(), damaged_info_pdf(MARKER), damaged_encrypt_pdf(MARKER),
                                                       b"no PDF at all " + MARKER.encode())]
    for number, (settings, data, expected) in enumerate(table):
        assert mailbox.is_po_pdf(data, settings) is expected, number
    # only the first page is read: a purchase order of thirty pages is classed by the words of page 1 alone
    import pdfplumber
    long_order = pdf_bytes([[Row([Text(0, "Inkooporder 250101")]), Row([Text(0, "Artikel 1")])],
                            *[[Row([Text(0, f"Artikel {number}")])] for number in range(2, 31)]], "made-up order")
    read, words = [], pdfplumber.page.Page.extract_words
    monkeypatch.setattr(pdfplumber.page.Page, "extract_words", lambda page, *args, **kwargs: read.append(page.page_number) or words(page, *args,
                                                                                                                              **kwargs))
    assert mailbox.is_po_pdf(long_order, SETTINGS) is True and read == [1]
    monkeypatch.setattr(mailbox, "extract_rows", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("made-up: the reader failed")))
    assert mailbox.is_po_pdf(po, SETTINGS) is False and mailbox.is_po_pdf(anders, layout) is False
    assert list(tmp_path.iterdir()) == []


def test_is_order_file_takes_the_aids_own_names_only():
    """An order file is named <time>_<mark>_<code>.order.pdf, as order_file_name makes it: a time, the 12 hex digits of the mark of the
    message and the 8 hex digits of the code of the PDF, in lower case, and nothing of the e-mail."""
    assert mailbox.is_order_file("20261112T080030_0123456789ab_89abcdef.order.pdf")
    for name in ("20261112T080030_0123456789ab_3.order.pdf", "Inkooporder 250101.pdf", "x.order.pdf", "20261112T080030_0123456789ab.eml",
                 "20261112T080030_0123456789AB_89ABCDEF.order.pdf", "inbox/20261112T080030_0123456789ab_89abcdef.order.pdf",
                 "20261112T080030_0123456789ab_89abcdef.order.pdf.eml", "x.eml/20261112T080030_0123456789ab_89abcdef.order.pdf"):
        assert not mailbox.is_order_file(name), name
    data = b"%PDF-1.4 made-up"
    assert mailbox.order_file_name(ORDER_STEM, data) == f"{ORDER_STEM}_{code(data)}.order.pdf" and mailbox.ORDER_SUFFIX == ".order.pdf"
    assert mailbox.is_order_file(mailbox.order_file_name(ORDER_STEM, data))


def test_is_po_pdf_keeps_the_pdf_readers_lines_to_itself(tmp_path, caplog):
    """The reader of PDFs logs what it finds odd in a PDF and can quote the PDF's own objects, a word of its page among them. Read as
    the scan reads a PDF of the folder (_first_page_text), such a line reaches the log; read by is_po_pdf, none does, and the two
    loggers of the reader have their handlers and their propagation as before."""
    import logging

    from aid.tests.helpers import damaged_info_pdf, warning_pdf
    caplog.set_level(logging.WARNING)
    warned = warning_pdf(MARKER)
    path = tmp_path / "warn.pdf"
    path.write_bytes(warned)
    mailbox._first_page_text(path)
    assert any(MARKER in record.getMessage() for record in caplog.records)     # the control: the test sees such lines
    caplog.clear()
    loggers = {name: (list(logging.getLogger(name).handlers), logging.getLogger(name).propagate) for name in ("pdfminer", "pdfplumber")}
    for settings in (SETTINGS, SETTINGS.model_copy(update={"po_layout": ANDERS_LAYOUT})):
        for data in (warned, damaged_info_pdf(MARKER)):
            assert mailbox.is_po_pdf(data, settings) is False
    assert [record.getMessage() for record in caplog.records if MARKER in record.getMessage()] == []
    assert {name: (list(logging.getLogger(name).handlers), logging.getLogger(name).propagate) for name in loggers} == loggers


# --- P26: the sender of the e-mail as the supplier's address (design of 4 December 2026) ---

SENDING = SETTINGS.model_copy(update={"sender_as_supplier_address": True})


def test_reply_address_gives_the_reply_to_address_else_the_from_address_in_lower_case(tmp_path):
    assert reply_address(write_eml(tmp_path / "a.eml", sender="Noreply <NoReply@S01.example.com>",
                                   reply_to="Verkoop S01 <Verkoop@S01.Example.com>")) == "verkoop@s01.example.com"
    assert reply_address(write_eml(tmp_path / "b.eml", sender="Sales <Sales@S02.example.com>")) == "sales@s02.example.com"
    assert reply_address(write_eml(tmp_path / "c.eml", sender=None)) is None
    (tmp_path / "d.eml").write_bytes(b"From: sales@s03.example.com\r\nReply-To: not an address\r\nSubject: S\r\n\r\ntekst\r\n")
    assert reply_address(tmp_path / "d.eml") == "sales@s03.example.com"


def test_with_the_switch_on_a_confirmation_in_an_e_mail_keeps_its_sender_with_its_case(tmp_path, madeup_out):
    """P26, point 4: with sender_as_supplier_address the case of a confirmation that came in an e-mail keeps the address a reply
    goes to: the Reply-To address, else the From address. Off, no case keeps one, as today."""
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "a.eml", attachments=[madeup_out / "MU01_conf.pdf"], sender="Verkoop <Verkoop@S01.example.com>")
    write_eml(inbox / "b.eml", attachments=[madeup_out / "MU02_conf.pdf"], sender="noreply@s02.example.com",
              reply_to="orders@s02.example.com")
    r = scan(tmp_path, inbox, settings=SENDING)
    assert [load_case(tmp_path / "cases", case_id).sender for case_id in r.new_cases] == ["verkoop@s01.example.com", "orders@s02.example.com"]
    write_eml(inbox / "c.eml", attachments=[madeup_out / "MU03_conf.pdf"], sender="sales@s03.example.com")
    [off] = scan(tmp_path, inbox, now=NOW + timedelta(hours=1)).new_cases
    assert load_case(tmp_path / "cases", off).sender is None
    assert "sender" not in json.loads((tmp_path / "cases" / off / "case.json").read_text(encoding="utf-8"))


def test_no_sender_is_kept_of_an_e_mail_of_the_aids_own_side_or_of_the_erp_or_of_a_bare_file(tmp_path, madeup_out):
    """A confirmation the buyer forwards comes from the buyer: no sender is kept, whatever its Reply-To says, and none from the aid's
    own address, the mailbox, the signed-in account (scan's `own`), a sender of po_senders, or a Reply-To on the aid's own side. A
    file that lies in the folder by itself has no sender."""
    settings = SENDING.model_copy(update={"mailbox": "inkoop@example.com", "po_senders": ["example.org"]})
    inbox = inbox_of(tmp_path)
    for number, (sender, reply_to) in enumerate([("Inkoop <Buyer@Example.com>", "sales@s01.example.com"), ("aid@example.com", None),
                                                 ("inkoop@example.com", None), ("signed.in@example.com", None), ("erp@example.org", None),
                                                 ("sales@s06.example.com", "buyer@example.com")], 1):
        case = ("MU01", "MU02", "MU03", "MU04", "MU06", "MU08")[number - 1]                   # MU05 is a scan without a text layer
        write_eml(inbox / f"m{number}.eml", attachments=[madeup_out / f"{case}_conf.pdf"], sender=sender, reply_to=reply_to)
    put(inbox, madeup_out / "MU07_conf.pdf", "z_loose.pdf")
    r = scan_folder(inbox, PoStore(tmp_path / "store"), tmp_path / "cases", settings, NOW, None, own=["Signed.In@example.com"])
    assert len(r.new_cases) == 7 and [load_case(tmp_path / "cases", case_id).sender for case_id in r.new_cases] == [None] * 7


def test_open_free_passes_the_sender_on(tmp_path, madeup_out):
    first = open_free(tmp_path / "cases", "confirmation", [madeup_out / "MU01_conf.pdf"], "250101", NOW, sender="sales@s01.example.com")
    second = open_free(tmp_path / "cases", "confirmation", [madeup_out / "MU01_conf.pdf"], "250101", NOW, None, "sales@s01.example.com")
    assert (first.sender, second.sender) == ("sales@s01.example.com", "sales@s01.example.com") and first.case_id != second.case_id


def test_a_sender_that_cannot_be_written_or_is_no_single_address_is_not_kept_and_the_case_still_opens(tmp_path, madeup_out):
    """Found by the second reader of P26: a From address in raw 8-bit bytes is read with escape characters that case.json cannot hold,
    and a quoted Reply-To may hold a comma or a colon. No sender is kept then, not even the From address, since the supplier asked
    for the answer elsewhere, and the case opens as it does with the switch off."""
    inbox = inbox_of(tmp_path)
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = "placeholder@example.com", "aid@example.com", "Orderbevestiging"
    message.set_content("Bijgaand.")
    message.add_attachment((madeup_out / "MU01_conf.pdf").read_bytes(), maintype="application", subtype="pdf", filename="MU01_conf.pdf")
    raw = message.as_bytes().replace(b"From: placeholder@example.com", "From: Jürgen <jürgen@s01.example.com>".encode("utf-8"), 1)
    (inbox / "a.eml").write_bytes(raw)
    write_eml(inbox / "b.eml", attachments=[madeup_out / "MU02_conf.pdf"], sender="sales@s02.example.com",
              reply_to='"verkoop,inkoop"@s02.example.com')
    write_eml(inbox / "c.eml", attachments=[madeup_out / "MU03_conf.pdf"], sender="sales@s03.example.com", reply_to='"g:x"@s03.example.com')
    r = scan(tmp_path, inbox, settings=SENDING)
    assert len(r.new_cases) == 3 and r.skipped == []
    assert [load_case(tmp_path / "cases", case_id).sender for case_id in r.new_cases] == [None, None, None]


def test_sender_of_still_raises_on_a_from_header_the_parser_cannot_read(tmp_path):
    """sender_of reads the From header as it did before P26, also where the standard library's parser raises on a malformed header,
    so that the check of po_senders keeps such an e-mail in the folder as an error, as before."""
    raw = b"From: ([.):)\xff\xffB\xc3<b[[\txQ:\r\nSubject: s\r\n\r\nb"
    (tmp_path / "m.eml").write_bytes(raw)
    with pytest.raises(IndexError):
        sender_of(tmp_path / "m.eml")
    assert reply_address(tmp_path / "m.eml") is None


# --- scans: a page that is a picture, read with text recognition on the PC when scan_reading is on (package P31, Task 4) ---

PRACTICE = REPO_ROOT / "aid" / "practice" / "scans"
SCAN_ON = SETTINGS.model_copy(update={"scan_reading": True})
SUPPLIERS = {"S01": "sales@s01.example.com", "S02": "sales@s02.example.com"}
UNSURE = "scan: PO number without an item code of its order"          # the reason of a review item for a number nothing else supports
OTHER_SUPPLIER = "scan: order of another supplier than the sender's"    # the reason of one for an order of another supplier than the sender's


class Replaying:
    """The real engine of aid/readers/ocr_text.py, asked once for each picture in the test session and answering from memory after
    that: a page takes seconds to read, and these tests read the same practice scans again and again. What it gives back is what the
    real engine said, so nothing is made up but the speed. `engine` is the function that makes the real one."""

    def __init__(self, said: dict, engine):
        self.said, self.engine = said, engine

    def read(self, image):
        key = (image.size, hashlib.sha1(image.tobytes()).hexdigest())
        if key not in self.said:
            self.said[key] = self.engine().read(image)
        return self.said[key]


@pytest.fixture(scope="session")
def said() -> dict:
    return {}


@pytest.fixture
def ocr(monkeypatch, said) -> Replaying:
    """The real engine, replayed (Replaying): the aid reads the practice scans and MU05 with it as it would with the real one."""
    engine = Replaying(said, ocr_text._engine)
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    return engine


class Forbidden:
    """A stand-in for the engine that fails the test when a page is read with it. The intake catches the error of a file that raises
    and lists it as an error, so a test also holds `reads` at 0: a reading cannot go unseen."""

    def __init__(self):
        self.reads = 0

    def read(self, image):
        self.reads += 1
        raise AssertionError("a page was read with OCR")


def forbid(monkeypatch) -> Forbidden:
    """The engine of the test is a Forbidden one."""
    engine = Forbidden()
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    return engine


class Misreading:
    """An engine that reads as another does, with some text wrong, as a blurred digit is read wrong: in every box, each text of
    `wrong` is replaced by the one it maps to."""

    def __init__(self, engine, wrong: dict[str, str]):
        self.engine, self.wrong = engine, wrong

    def read(self, image):
        reading = self.engine.read(image)
        texts = []
        for segment in reading.segments:
            text = segment.text
            for right, wrong in self.wrong.items():
                text = text.replace(right, wrong)
            texts.append(segment._replace(text=text))
        return reading._replace(segments=texts)


class Says:
    """A stand-in for the engine that reads the lines a test chose, one box to a line from the top of the picture down, whatever
    the picture holds, each at a confidence of 0.99."""

    def __init__(self, *lines: str):
        self.lines, self.reads = lines, 0

    def read(self, image):
        self.reads += 1
        boxes = [((100, 150 + 60 * n), (100 + 20 * len(text), 150 + 60 * n), (100 + 20 * len(text), 190 + 60 * n), (100, 190 + 60 * n))
                 for n, text in enumerate(self.lines)]
        return Reading([Segment(corners, text, 0.99) for corners, text in zip(boxes, self.lines, strict=True)], 0, 0)


def blank_picture(path: Path) -> Path:
    """A white picture of a page at 200 dpi that has nothing on it, for an engine that says what it reads (Says)."""
    Image.new("RGB", (1200, 1600), "white").save(path)
    return path


def store_with(folder: Path, madeup_out: Path, *cases: str) -> PoStore:
    """The PO store of the test (the folder `store` in `folder`, where scan() looks) holding the first PDF version of the made-up PO
    of each case."""
    store = PoStore(folder / "store")
    for case_id in cases:
        store.add(madeup_out / f"{case_id}_po_v1.pdf")
    return store


def logo_confirmation(path: Path, source: Path) -> Path:
    """The text of the first page of a made-up confirmation drawn again with a small picture (a logo of 40 by 20 points) in the
    corner: a PDF with a text layer on its page and a picture on it, which is no scan."""
    canvas, logo = Canvas(str(path), invariant=1), io.BytesIO()
    Image.new("RGB", (80, 40), (20, 30, 120)).save(logo, format="PNG")
    canvas.drawImage(ImageReader(logo), 40, 790, width=40, height=20)
    top = 760
    for line in extract_lines(source):
        if line.page == 1:
            canvas.drawString(40, top, line.text)
            top -= 14
    canvas.save()
    return path


def test_a_scan_opens_its_case_with_its_copy_when_scan_reading_is_on(tmp_path, madeup_out, ocr):
    """The made-up scan MU05, a picture without a text layer, for its PO 250105, which the store holds: with scan_reading on the intake
    makes the searchable copy (aid/readers/ocr_text.py) in the work folder, the keywords class the copy, and its PO number places it,
    since an item code of that PO stands on the copy as well. The case opens with the copy first and the original second, and the
    record of the copy stands beside the copy in the case, so that every later step knows the copy for what it is. The PO is found as
    any one number is (no po_found_by), the original moves to processed/, the copy and its folder are gone with the scan, and
    nothing is left to the buyer. A case opened again from the files of this one, as the runner does for a case that waited for its
    PO, keeps the record."""
    store_with(tmp_path, madeup_out, "MU05")
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == ["250105_20261116T080000"] and r.skipped == [] and review_items(tmp_path) == []
    assert r.events == [("MU05_conf.pdf", "case", "250105_20261116T080000")]
    case = load_case(tmp_path / "cases", r.new_cases[0])
    assert (case.kind, case.po_number, case.po_found_by) == ("confirmation", "250105", None)
    copy, original = case.input_files
    assert (copy.name, original.name) == ("MU05_conf.searchable.pdf", "MU05_conf.pdf")
    assert sha256_file(original) == sha256_file(madeup_out / "MU05_conf.pdf")
    record = ocr_record(copy)
    assert record is not None and (record.original, record.sha256) == ("MU05_conf.pdf", sha256_file(original))
    assert "Uw inkooporder 250105" in [line.text for line in extract_lines(copy)]
    assert (inbox / "processed" / "MU05_conf.pdf").is_file() and not (tmp_path / "cases" / "tmp").exists()
    again = open_free(tmp_path / "cases", "confirmation", case.input_files, "250105", NOW + timedelta(hours=1))
    assert [path.name for path in again.input_files] == [copy.name, original.name] and ocr_record(again.input_files[0]) == record


def test_a_scan_stays_with_the_buyer_when_scan_reading_is_off(tmp_path, madeup_out, monkeypatch):
    """With scan_reading off nothing of the intake changes: a scan is a review item ("no text layer; class
    unknown"), a JPEG file is a file of a type that is not read, no document is looked at for pictures, and no page is read with OCR."""
    def looked_at(path):
        raise AssertionError("a document was looked at for pictures")
    monkeypatch.setattr("aid.sources.mailbox.picture_pages", looked_at)
    engine = forbid(monkeypatch)
    store_with(tmp_path, madeup_out, "MU05", "MU01", "MU10")
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")
    put(inbox, PRACTICE / "s01_sharp_MU01.pdf")
    put(inbox, PRACTICE / "s05_photo_MU10.jpg")
    r = scan(tmp_path, inbox)
    assert r.new_cases == [] and r.skipped == [("MU05_conf.pdf", "no text layer; class unknown"),
                                               ("s01_sharp_MU01.pdf", "no text layer; class unknown"),
                                               ("s05_photo_MU10.jpg", "unsupported file type: .jpg")]
    assert [item["file"] for item in review_items(tmp_path)] == ["MU05_conf.pdf", "s01_sharp_MU01.pdf"] and case_names(tmp_path) == []
    assert sorted(path.name for path in (inbox / "processed").iterdir()) == ["MU05_conf.pdf", "s01_sharp_MU01.pdf", "s05_photo_MU10.jpg"]
    assert not (tmp_path / "cases" / "tmp").exists() and engine.reads == 0


def test_a_pc_without_text_recognition_leaves_a_scan_to_the_buyer_with_the_setting_on(tmp_path, madeup_out, monkeypatch):
    """scan_reading is on by default (22 December 2026). A PC that lacks the packages of the text recognition works as with the setting off: a scan
    is a review item and a photo a file of a type that is not read, never an error that comes back at each pass."""
    monkeypatch.setattr("aid.readers.ocr_text.installed", lambda: False)
    engine = forbid(monkeypatch)
    store_with(tmp_path, madeup_out, "MU05", "MU10")
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")
    put(inbox, PRACTICE / "s05_photo_MU10.jpg")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == [] and r.skipped == [("MU05_conf.pdf", "no text layer; class unknown"), ("s05_photo_MU10.jpg", "unsupported file type: .jpg")]
    assert list(inbox.glob("*.*")) == [] and engine.reads == 0


def test_text_recognition_that_does_not_start_leaves_a_scan_to_the_buyer(tmp_path, madeup_out, monkeypatch):
    """The packages are there and Windows refuses one of their files (a blocked DLL): the import fails. That too is a PC without the text
    recognition, and no scan stays in the inbox as an error at each pass."""
    import builtins
    real = builtins.__import__

    def refused(name, *args, **kwargs):
        if name.split(".")[0] == "onnxruntime":
            raise ImportError("DLL load failed while importing onnxruntime_pybind11_state")
        return real(name, *args, **kwargs)
    ocr_text.starts.cache_clear()
    monkeypatch.setattr(builtins, "__import__", refused)
    try:
        assert ocr_text.installed() and not ocr_text.starts() and not ocr_text.reads_scans(SCAN_ON)
        store_with(tmp_path, madeup_out, "MU05")
        inbox = inbox_of(tmp_path)
        put(inbox, madeup_out / "MU05_conf.pdf")
        r = scan(tmp_path, inbox, settings=SCAN_ON)
        assert r.skipped == [("MU05_conf.pdf", "no text layer; class unknown")] and [item["file"] for item in review_items(tmp_path)] == ["MU05_conf.pdf"]
        assert list(inbox.glob("*.*")) == []
    finally:
        ocr_text.starts.cache_clear()


def test_a_small_picture_beside_a_confirmation_is_skipped_quietly_and_a_picture_alone_is_not(tmp_path, madeup_out, monkeypatch):
    """The logo under an e-mail is too small to be a page: no text recognition, no item for the buyer. When it is all the e-mail holds, the
    buyer looks at it, and so at a small picture that somebody gives by hand."""
    engine = forbid(monkeypatch)
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    logo = tmp_path / "image001.jpg"
    Image.new("RGB", (260, 90), "white").save(logo)
    png = tmp_path / "logo.png"
    Image.new("RGB", (780, 300), "white").save(png)
    write_eml(inbox / "m.eml", attachments=[madeup_out / "MU01_conf.pdf", logo, png])
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert len(r.new_cases) == 1 and r.skipped == [("m.eml/image001.jpg", SMALL_PICTURE), ("m.eml/logo.png", SMALL_PICTURE)]
    assert review_items(tmp_path) == [] and engine.reads == 0


@pytest.mark.parametrize("other", ["logo", "logo and terms"])
def test_a_confirmation_sent_as_a_small_screenshot_beside_a_logo_is_read(tmp_path, madeup_out, ocr, other):
    """A buyer of the supplier pastes a screenshot of the confirmation in the e-mail, 700 pixels wide, above the logo of the signature. No other part
    of the e-mail can be the confirmation, so the screenshot is read as any picture is, and the logo is skipped. A Word file beside them is no
    document the aid reads and changes nothing."""
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    page = pdfium.PdfDocument(str(madeup_out / "MU01_conf.pdf"))[0].render(scale=1.6).to_pil().convert("RGB")
    shot = page.crop((0, 0, 790, 560))
    assert max(shot.size) < 800
    shot.save(tmp_path / "image002.png")
    Image.new("RGB", (260, 90), "white").save(tmp_path / "image001.png")
    files = [tmp_path / "image002.png", tmp_path / "image001.png"]
    if other == "logo and terms":
        (tmp_path / "terms.docx").write_bytes(b"x")
        files.append(tmp_path / "terms.docx")
    write_eml(inbox / "m.eml", subject="Orderbevestiging 250101", attachments=files)
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert len(r.new_cases) == 1 and r.new_cases[0].startswith("250101_") and review_items(tmp_path) == []
    assert ("m.eml/image001.png", SMALL_PICTURE) in r.skipped and "m.eml/image002.png" not in [name for name, _ in r.skipped]


def terms_pdf(path: Path) -> Path:
    from reportlab.pdfgen import canvas

    page = canvas.Canvas(str(path))
    for n, text in enumerate(("Algemene voorwaarden", "Artikel 1. Toepasselijkheid", "Deze voorwaarden gelden voor elke levering.", "Artikel 2. Betaling binnen 30 dagen.")):
        page.drawString(50, 780 - 20 * n, text)
    page.save()
    return path


@pytest.mark.parametrize("beside", ["terms", "banner"])
def test_a_confirmation_on_a_small_screenshot_is_read_when_no_other_part_of_the_e_mail_is_one(tmp_path, madeup_out, ocr, beside):
    """790 pixels wide, beside a PDF of terms or the wide banner of a signature: neither is the confirmation, so the screenshot is read."""
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    page = pdfium.PdfDocument(str(madeup_out / "MU01_conf.pdf"))[0].render(scale=1.6).to_pil().convert("RGB")
    page.crop((0, 0, 790, 560)).save(tmp_path / "image001.png")
    if beside == "terms":
        other = terms_pdf(tmp_path / "voorwaarden.pdf")
    else:
        other = tmp_path / "image002.png"
        Image.new("RGB", (1000, 160), "navy").save(other)
    write_eml(inbox / "m.eml", subject="Orderbevestiging 250101", attachments=[tmp_path / "image001.png", other])
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert [name[:7] for name in r.new_cases] == ["250101_"] and "m.eml/image001.png" not in [name for name, _ in r.skipped]


@pytest.mark.parametrize("words, item", [("", False), ("S01 b.v. www.example.com", False), ("tekst " * 40, True)], ids=["a logo", "a logo with words", "a page of text"])
def test_a_larger_logo_beside_terms_is_no_work_for_the_buyer_and_a_page_of_text_is(tmp_path, madeup_out, ocr, words, item):
    """600 pixels wide beside a PDF that is no confirmation: it is read, and what holds a few words is the logo it looks like."""
    from PIL import ImageDraw, ImageFont

    inbox = inbox_of(tmp_path)
    logo = Image.new("RGB", (600, 500), "white")
    for n in range(0, len(words.split()), 5):
        ImageDraw.Draw(logo).text((20, 20 + 10 * n), " ".join(words.split()[n:n + 5]), fill="black", font=ImageFont.load_default(24))
    logo.save(tmp_path / "image001.png")
    write_eml(inbox / "m.eml", subject="Voorwaarden", attachments=[tmp_path / "image001.png", terms_pdf(tmp_path / "voorwaarden.pdf")])
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == [] and ("m.eml/voorwaarden.pdf", "other") in r.skipped
    assert ("m.eml/image001.png", "no text layer; class unknown" if item else SMALL_PICTURE) in r.skipped and len(review_items(tmp_path)) == item


def test_a_screenshot_beside_a_confirmation_that_is_known_already_is_skipped(tmp_path, madeup_out, monkeypatch):
    """The same confirmation sent once more, with a logo of 600 pixels: the document of the e-mail is the one a case holds."""
    engine = forbid(monkeypatch)
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    Image.new("RGB", (600, 200), "white").save(tmp_path / "image001.png")
    write_eml(inbox / "a.eml", attachments=[madeup_out / "MU01_conf.pdf"])
    assert len(scan(tmp_path, inbox, settings=SCAN_ON).new_cases) == 1
    write_eml(inbox / "b.eml", attachments=[tmp_path / "image001.png", madeup_out / "MU01_conf.pdf"])
    r = scan(tmp_path, inbox, settings=SCAN_ON, now=NOW + timedelta(hours=1))
    assert sorted(r.skipped) == [("b.eml/MU01_conf.pdf", "duplicate"), ("b.eml/image001.png", SMALL_PICTURE)] and engine.reads == 0


def test_a_scan_with_the_line_of_a_scanner_at_its_edge_is_read(tmp_path, madeup_out, ocr):
    """A scanner or a fax server lays a line of text over the top of the page: "Ontvangen 21-10-2026 om 09:14 uur, pagina 1"."""
    from reportlab.pdfgen import canvas

    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    pdfium.PdfDocument(str(madeup_out / "MU01_conf.pdf"))[0].render(scale=200 / 72).to_pil().convert("L").save(tmp_path / "page.png")
    page = canvas.Canvas(str(inbox / "scan.pdf"))
    page.drawImage(str(tmp_path / "page.png"), 0, 0, 595, 842)
    page.setFont("Helvetica", 7)
    page.drawString(20, 830, "Ontvangen 21-10-2026 om 09:14 uur, pagina 1")
    page.save()
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert [name[:7] for name in r.new_cases] == ["250101_"] and r.skipped == []


@pytest.mark.parametrize("wrong", ["250102", "259999"], ids=["another held order", "no order held"])
def test_a_scan_whose_number_has_no_item_code_of_its_order_stays_with_the_buyer(tmp_path, madeup_out, ocr, monkeypatch, wrong):
    """Review focus 2. The practice scan of MU01 (order 250101, its item codes KM-1001 to KM-1003), read with one digit wrong in the
    number: 250102, the order of another supplier that the store holds with other item codes, or 259999, which no order is. OCR may
    misread a digit, and a case on the order a misread number names would be handled, and perhaps written to, as that order's. The
    number counts only when an item code of that order stands on the page as well, so the scan is a review item with a reason of its
    own and opens no case. Read right, the same scan places on 250101."""
    store_with(tmp_path, madeup_out, "MU01", "MU02")
    inbox = inbox_of(tmp_path)
    scan_file = put(inbox, PRACTICE / "s01_sharp_MU01.pdf")
    monkeypatch.setattr(ocr_text, "_engine", lambda: Misreading(ocr, {"250101": wrong}))
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == [] and r.skipped == [(scan_file.name, UNSURE)] and case_names(tmp_path) == []
    assert r.events == [(scan_file.name, "skipped", UNSURE)]
    [item] = review_items(tmp_path)
    assert (item["file"], item["reason"], item["sha256"]) == (scan_file.name, UNSURE, sha256_file(PRACTICE / scan_file.name))
    assert (inbox / "processed" / scan_file.name).is_file()
    monkeypatch.setattr(ocr_text, "_engine", lambda: ocr)                                              # the same scan, read right
    shutil.move(inbox / "processed" / scan_file.name, inbox / scan_file.name)
    assert scan(tmp_path, inbox, settings=SCAN_ON, now=NOW + timedelta(hours=1)).new_cases == ["250101_20261116T090000"]


@pytest.mark.parametrize("lines, placed", [
    (("S05", "Orderbevestiging", "1 KM-0501 Filterelement 10 micron 6 st 27,90"), True),         # an item code of 250105 on the page
    (("S05", "Orderbevestiging", "1 KM-9999 Filterelement 10 micron 6 st 27,90"), False),        # none of them
], ids=["with an item code", "without one"])
def test_the_number_in_the_e_mail_places_a_scan_only_with_an_item_code_of_its_order_on_the_page(tmp_path, madeup_out, monkeypatch, lines, placed):
    """A scan with no number on it, in an e-mail that names the PO: the one number counts as for any confirmation, but for a scan
    only when an item code of that PO as the store holds it stands on the copy of the scan."""
    monkeypatch.setattr(ocr_text, "_engine", lambda: Says(*lines))
    store_with(tmp_path, madeup_out, "MU05")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging PO 250105", attachments=[blank_picture(tmp_path / "bevestiging.png")])
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    if placed:
        assert r.new_cases == ["250105_20261116T080000"] and r.skipped == [] and review_items(tmp_path) == []
        assert [path.name for path in load_case(tmp_path / "cases", r.new_cases[0]).input_files] == ["bevestiging.searchable.pdf", "bevestiging.png"]
    else:
        assert r.new_cases == [] and r.skipped == [("m.eml/bevestiging.png", UNSURE)] and [i["reason"] for i in review_items(tmp_path)] == [UNSURE]


def test_a_jpeg_photo_is_taken_with_scan_reading_on_only(tmp_path, madeup_out, ocr):
    """The practice photo of MU10 (a JPEG, order 250110): with scan_reading off a file of a type that is not read, as today; with it on
    a picture file like a PNG, whatever the case of its extension, whose copy is a PDF of one page (the case's first file) beside
    the photo as it came."""
    photo = PRACTICE / "s05_photo_MU10.jpg"
    off = tmp_path / "off"
    off.mkdir()
    store_with(off, madeup_out, "MU10")
    r = scan(off, put(inbox_of(off), photo).parent)
    assert r.new_cases == [] and r.skipped == [("s05_photo_MU10.jpg", "unsupported file type: .jpg")] and review_items(off) == []
    on = tmp_path / "on"
    on.mkdir()
    store_with(on, madeup_out, "MU10")
    r = scan(on, put(inbox_of(on), photo, "foto.JPEG").parent, settings=SCAN_ON)
    assert r.new_cases == ["250110_20261116T080000"] and r.skipped == [] and review_items(on) == []
    copy, original = load_case(on / "cases", r.new_cases[0]).input_files
    assert (copy.name, original.name) == ("foto.searchable.pdf", "foto.JPEG") and original.read_bytes() == photo.read_bytes()
    assert "Ihre Bestellung 250110" in [line.text for line in extract_lines(copy)]


def test_a_text_pdf_is_never_read_with_ocr(tmp_path, madeup_out, monkeypatch):
    """With scan_reading on, a PDF with a text layer, a confirmation with a small logo on it among them, is a document as it is with
    the setting off: no page is read with OCR, no copy is made, no work folder is made for one, and the case holds the file alone.
    The outcome of the pass is the same as with the setting off."""
    def never(*args, **kwargs):
        raise AssertionError("a copy was made")
    engine = forbid(monkeypatch)
    monkeypatch.setattr("aid.sources.mailbox.searchable_copy", never)
    logo = logo_confirmation(tmp_path / "logo.pdf", madeup_out / "MU01_conf.pdf")
    outcomes = []
    for name, settings in (("off", SETTINGS), ("on", SCAN_ON)):
        folder = tmp_path / name
        folder.mkdir()
        inbox = inbox_of(folder)
        for source in (madeup_out / "MU01_po_v1.pdf", madeup_out / "MU02_conf.pdf", logo):
            put(inbox, source)
        r = scan(folder, inbox, settings=settings)
        assert len(r.new_cases) == 2 and r.stored_pos == ["250101"] and r.skipped == [] and not (folder / "cases" / "tmp").exists()
        outcomes.append((r.new_cases, r.events, [[path.name for path in load_case(folder / "cases", case).input_files] for case in r.new_cases]))
    assert outcomes[0] == outcomes[1] and outcomes[1][2] == [["MU02_conf.pdf"], ["logo.pdf"]] and engine.reads == 0


def test_a_packing_slip_scan_is_skipped_as_a_packing_slip(tmp_path, madeup_out, ocr):
    """The practice scan of a packing slip of S01 for 250101: the copy has "Pakbon" in its title line, so the keywords class it as a
    packing slip, which the intake leaves alone as it does one with a text layer: skipped with its class, no review item, no case."""
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    put(inbox, PRACTICE / "s09_packing_slip_S01.pdf")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == [] and r.skipped == [("s09_packing_slip_S01.pdf", "packing_slip")] and review_items(tmp_path) == []
    assert r.events == [("s09_packing_slip_S01.pdf", "skipped", "packing_slip:ocr")] and case_names(tmp_path) == []      # OCR gave the class (row 1.4)
    assert (inbox / "processed" / "s09_packing_slip_S01.pdf").is_file() and not (tmp_path / "cases" / "tmp").exists()


@pytest.mark.parametrize("sender, reply_to, placed", [
    ("Verkoop <Sales@S02.example.com>", None, False),                  # the address of S02, which is not the supplier of order 250101
    ("someone@example.com", "sales@s02.example.com", False),           # a reply to it goes to the address of S02
    ("sales@s01.example.com", None, True),                             # the address of S01 itself
    ("someone@example.com", None, True),                               # an address that names no supplier of the settings
    (None, None, True),                                                # no e-mail: a file in the folder has no sender
], ids=["from S02", "reply to S02", "from S01", "from nobody known", "no e-mail"])
def test_a_scan_is_not_placed_on_an_order_of_another_supplier_than_the_one_the_senders_address_names(tmp_path, madeup_out, ocr, sender, reply_to, placed):
    """Plan amendment 5. The settings know which supplier writes from which address (supplier_emails). The practice scan of MU01 reads
    as 250101, an order of S01 that the store holds, and its item codes stand on it, so the number alone would place it. When the
    e-mail came from the address of S02, or asks for a reply to it, the scan is not placed: it is a review item with a reason of its
    own, for the buyer to look at. From the address of S01, from an address the settings do not know (nothing is known then) and as a
    file with no e-mail (no sender), it is placed as before."""
    settings = SCAN_ON.model_copy(update={"supplier_emails": SUPPLIERS})
    store_with(tmp_path, madeup_out, "MU01", "MU02")
    inbox, scan_file = inbox_of(tmp_path), PRACTICE / "s01_sharp_MU01.pdf"
    if sender is None:
        put(inbox, scan_file)
    else:
        write_eml(inbox / "m.eml", subject="Bevestiging", attachments=[scan_file], sender=sender, reply_to=reply_to)
    name = scan_file.name if sender is None else f"m.eml/{scan_file.name}"
    r = scan(tmp_path, inbox, settings=settings)
    if placed:
        assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [] and review_items(tmp_path) == []
    else:
        assert r.new_cases == [] and r.skipped == [(name, OTHER_SUPPLIER)] and r.events == [(name, "skipped", OTHER_SUPPLIER)]
        [item] = review_items(tmp_path)
        assert (item["file"], item["reason"], item["sha256"]) == (name, OTHER_SUPPLIER, sha256_file(scan_file)) and case_names(tmp_path) == []


def test_a_confirmation_with_a_text_layer_is_placed_whoever_sent_it(tmp_path, madeup_out, ocr):
    """The check of the sender's supplier is for a scan, whose number is a reading and may be wrong. A confirmation with a text layer
    prints its number as it is: from the address of S02 it is placed on the order of S01 that it names, as before, while the scan of
    the same order from the same address is not."""
    settings = SCAN_ON.model_copy(update={"supplier_emails": SUPPLIERS})
    store_with(tmp_path, madeup_out, "MU01", "MU02")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "a.eml", subject="Bevestiging", attachments=[madeup_out / "MU01_conf.pdf"], sender="sales@s02.example.com")
    write_eml(inbox / "b.eml", subject="Bevestiging", attachments=[PRACTICE / "s01_sharp_MU01.pdf"], sender="sales@s02.example.com")
    r = scan(tmp_path, inbox, settings=settings)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [("b.eml/s01_sharp_MU01.pdf", OTHER_SUPPLIER)]
    assert [path.name for path in load_case(tmp_path / "cases", r.new_cases[0]).input_files] == ["MU01_conf.pdf"]


def test_every_practice_scan_of_a_confirmation_is_placed_on_its_order(tmp_path, madeup_out, ocr):
    """aid/practice/scans/expected.csv says which PO each practice scan belongs to. With scan_reading on, the intake places each scan
    of a confirmation on that PO by what the real engine reads on it (a sharp scan, one turned a quarter, one slanted, a blurred one,
    a photo, two pages, a head of text over a picture, one cut off, one under a copier's own text layer, a phone photo, one cropped close
    under its last line) and opens its case with the copy and the original, whose record stands beside the copy; the scan whose first
    page is text and whose second is a picture is placed by its text as before, and gets a copy too. The PO of each case was found as
    any one number is."""
    wanted = {row["file"]: row["po_number"] for row in expected(SCANS) if row["class"] == "confirmation"}
    assert len(wanted) == 12
    store_with(tmp_path, madeup_out, "MU01", "MU04", "MU10")
    inbox = inbox_of(tmp_path)
    for name in wanted:
        put(inbox, PRACTICE / name)
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.skipped == [] and review_items(tmp_path) == [] and len(r.new_cases) == len(wanted)
    got = {}
    for case_id in r.new_cases:
        case = load_case(tmp_path / "cases", case_id)
        copy, original = case.input_files
        record = ocr_record(copy)
        assert copy.name == f"{original.stem}.searchable.pdf" and record is not None and record.original == original.name
        assert sorted(path.name for path in (case.root / "input").iterdir()) == sorted([original.name, copy.name, f"{original.stem}.searchable.ocr.json"])
        assert case.po_found_by is None
        got[original.name] = case.po_number
    assert got == wanted


def test_a_scan_that_reads_as_a_purchase_order_is_never_filed_in_the_store(tmp_path, monkeypatch):
    """A purchase order is filed from a PDF with a text layer, and what OCR read from a picture proves nothing: a scan whose copy the
    keywords class as a purchase order (its title line begins with "Inkooporder") is left to the buyer as a scan nobody could class,
    and the store holds nothing of it."""
    engine = Says("S05", "Inkooporder 250105", "Pos Artikel Omschrijving Aantal Eenheid Prijs", "1 KM-0501 Filterelement 10 micron 6 st 27,90")
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    inbox = inbox_of(tmp_path)
    blank_picture(inbox / "order.png")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert engine.reads == 1                                                      # the picture was read, and its copy classed as a purchase order
    assert r.stored_pos == [] and r.new_cases == [] and r.skipped == [("order.png", "no text layer; class unknown")]
    assert [item["file"] for item in review_items(tmp_path)] == ["order.png"] and PoStore(tmp_path / "store").versions("250105") == []


@pytest.mark.parametrize("decider", [None, FakeDecider(None, 0.0)], ids=["no decider", "a decider that cannot tell"])
def test_a_scan_that_nothing_classes_stays_a_review_item_though_its_copy_has_text(tmp_path, monkeypatch, decider):
    """A scan whose copy no keyword classes, and that the decider cannot class either, is left to the buyer as it is with the setting
    off, and not skipped as "other" as a PDF with text that nobody could class is: the scan is a picture the aid cannot read."""
    engine = Says("Wij bevestigen uw bestelling", "Uw referentie 250105")
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    inbox = inbox_of(tmp_path)
    blank_picture(inbox / "bevestiging.png")
    r = scan(tmp_path, inbox, decider, settings=SCAN_ON)
    assert engine.reads == 1                                                      # the picture was read: its copy has text, no keyword in it
    assert r.new_cases == [] and r.skipped == [("bevestiging.png", "no text layer; class unknown")]
    assert [item["file"] for item in review_items(tmp_path)] == ["bevestiging.png"]


def test_a_scan_that_the_decider_classes_goes_to_it_with_the_name_of_the_file_and_the_text_of_its_copy(tmp_path, monkeypatch):
    """The decider is asked for a scan that no keyword classes, with the name the sender gave the file (not the copy's) and the first
    page of the copy as the page, where a scan had none before; its answer opens the case, which holds the copy and the original."""
    monkeypatch.setattr(ocr_text, "_engine", lambda: Says("Wij bevestigen uw bestelling", "Uw referentie 250105"))
    inbox = inbox_of(tmp_path)
    blank_picture(inbox / "bevestiging.png")
    decider = FakeDecider("confirmation", 0.9)
    r = scan(tmp_path, inbox, decider, settings=SCAN_ON)
    [decision] = decider.decisions
    assert decision.context["file_name"] == "bevestiging.png" and decision.context["first_page"] == "Wij bevestigen uw bestelling\nUw referentie 250105"
    assert r.new_cases == ["unknown_20261116T080000"] and r.skipped == []
    assert [path.name for path in load_case(tmp_path / "cases", r.new_cases[0]).input_files] == ["bevestiging.searchable.pdf", "bevestiging.png"]


def test_a_scan_that_is_sent_again_is_a_duplicate_before_it_is_read(tmp_path, madeup_out, ocr, monkeypatch):
    """The cases are searched for the hash of the original before any copy is made, so a scan that is sent again, as a file and in an
    e-mail, costs no reading: it is skipped as a duplicate of the case that holds the original."""
    store_with(tmp_path, madeup_out, "MU05")
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")
    assert len(scan(tmp_path, inbox, settings=SCAN_ON).new_cases) == 1
    engine = forbid(monkeypatch)
    put(inbox, madeup_out / "MU05_conf.pdf", "again.pdf")
    write_eml(inbox / "again.eml", attachments=[madeup_out / "MU05_conf.pdf"])
    r = scan(tmp_path, inbox, settings=SCAN_ON, now=NOW + timedelta(hours=1))
    assert r.new_cases == [] and r.skipped == [("again.eml/MU05_conf.pdf", "duplicate"), ("again.pdf", "duplicate")] and review_items(tmp_path) == []
    assert engine.reads == 0


def test_two_copies_of_a_scan_in_one_pass_are_read_once(tmp_path, madeup_out, ocr, monkeypatch):
    """A copy of a scan that has no case yet when it is classed is read once: the second file takes the copy of the first, and is
    found a duplicate when its turn comes."""
    made, make = [], mailbox.searchable_copy
    monkeypatch.setattr("aid.sources.mailbox.searchable_copy", lambda src, dest: made.append(src.name) or make(src, dest))
    store_with(tmp_path, madeup_out, "MU05")
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf", "a.pdf")
    put(inbox, madeup_out / "MU05_conf.pdf", "b.pdf")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == ["250105_20261116T080000"] and r.skipped == [("b.pdf", "duplicate")] and made == ["a.pdf"]


def test_a_scan_that_cannot_be_read_stays_in_the_folder_as_an_error(tmp_path, madeup_out, monkeypatch):
    """A scan that OCR cannot read (the models missing from the package, a fault of the engine) is an error like any file that
    raises: it stays in the folder, nothing is left to the buyer, the copy's folder is gone, and the next pass tries it again."""
    class Broken:
        def read(self, image):
            raise RuntimeError("the OCR models are not whole")
    monkeypatch.setattr(ocr_text, "_engine", lambda: Broken())
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == [] and r.skipped == [("MU05_conf.pdf", "error: the OCR models are not whole")]
    assert r.events == [("MU05_conf.pdf", "error", "")] and (inbox / "MU05_conf.pdf").is_file() and review_items(tmp_path) == []
    assert not (tmp_path / "cases" / "tmp").exists()


@pytest.mark.parametrize("sender, placed", [("sales@s01.example.com", True), ("sales@s02.example.com", False)], ids=["from S01", "from S02"])
def test_a_scan_placed_by_a_held_number_is_held_to_the_suppliers_rule_too(tmp_path, madeup_out, monkeypatch, sender, placed):
    """The rule of the sender's supplier is for a scan placed however it is placed. The page here names its PO by a word the pattern
    does not know ("Uw referentie 250101"), so the PO is the held number that stands on it with an item code of its PO, a guess of
    the aid (po_found_by "held number"): placed when the e-mail came from the address of S01, not placed from that of S02."""
    monkeypatch.setattr(ocr_text, "_engine", lambda: Says("S01", "Orderbevestiging", "Uw referentie 250101", "1 KM-1001 Hydraulische slang 10 st 12,50"))
    settings = SCAN_ON.model_copy(update={"supplier_emails": SUPPLIERS})
    store_with(tmp_path, madeup_out, "MU01", "MU02")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging", attachments=[blank_picture(tmp_path / "bevestiging.png")], sender=sender)
    r = scan(tmp_path, inbox, settings=settings)
    if placed:
        assert r.new_cases == ["250101_20261116T080000"] and r.events == [("m.eml/bevestiging.png", "guess", "250101_20261116T080000")]
        assert load_case(tmp_path / "cases", r.new_cases[0]).po_found_by == FOUND_HELD_NUMBER
    else:
        assert r.new_cases == [] and r.skipped == [("m.eml/bevestiging.png", OTHER_SUPPLIER)] and case_names(tmp_path) == []


def test_two_suppliers_with_one_address_name_no_supplier(tmp_path, madeup_out, ocr):
    """An address that two suppliers of the settings have names none of them: nothing is known of the sender's supplier, and the scan
    is placed on the order its number and its item codes name."""
    settings = SCAN_ON.model_copy(update={"supplier_emails": {"S01": "orders@example.com", "S02": "orders@example.com"}})
    store_with(tmp_path, madeup_out, "MU01", "MU02")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging", attachments=[PRACTICE / "s01_sharp_MU01.pdf"], sender="orders@example.com")
    assert scan(tmp_path, inbox, settings=settings).new_cases == ["250101_20261116T080000"]


def text_and_picture(path: Path, lines: tuple[str, ...] = ("S05", "Orderbevestiging", "Uw inkooporder 250105", "Datum: 21-10-2026")) -> Path:
    """A PDF of two pages: the first holds `lines` as text (by default those of a confirmation, a PO number and no item code), the
    second is a picture of a page and nothing else."""
    canvas, picture = Canvas(str(path), invariant=1), io.BytesIO()
    for number, line in enumerate(lines):
        canvas.drawString(40, 780 - 14 * number, line)
    canvas.showPage()
    Image.new("RGB", (1240, 1754), "white").save(picture, format="PNG")
    canvas.drawImage(ImageReader(picture), 0, 0, width=595, height=842)
    canvas.showPage()
    canvas.save()
    return path


def test_a_document_whose_first_page_has_text_is_placed_by_it_and_gets_a_copy_for_its_scanned_page(tmp_path, monkeypatch):
    """A document with text on its first page and a picture behind it is no scan: its PO number is the text of its first page, which
    places the case as it places any PDF with a text layer, whether the store holds that PO or not (it holds none here); and the case
    holds a copy for the page that is a picture, read with OCR, beside the document."""
    engine = Says("1 KM-0501 Filterelement 10 micron 6 st 27,90")
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    inbox = inbox_of(tmp_path)
    text_and_picture(inbox / "bevestiging.pdf")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == ["250105_20261116T080000"] and r.skipped == [] and review_items(tmp_path) == []
    assert engine.reads == 1                                                          # the page that is a picture, and no other
    case = load_case(tmp_path / "cases", r.new_cases[0])
    copy, original = case.input_files
    assert (copy.name, original.name) == ("bevestiging.searchable.pdf", "bevestiging.pdf")
    assert sorted(path.name for path in (case.root / "input").iterdir()) == ["bevestiging.pdf", "bevestiging.searchable.ocr.json", "bevestiging.searchable.pdf"]
    assert ocr_record(copy) is not None
    lines = extract_lines(copy)
    assert [line.text for line in lines if line.page == 2] == ["1 KM-0501 Filterelement 10 micron 6 st 27,90"]
    assert "Uw inkooporder 250105" in [line.text for line in lines if line.page == 1]


def test_an_order_file_is_never_read_with_ocr(tmp_path, monkeypatch):
    """A bare file named as a purchase order of the folder for orders is a PO PDF whatever its page says, and is never classed again:
    with scan_reading on it is not read with OCR either, though its page is a picture. The store refuses it as it refuses a scan with
    the setting off, and it stays in the folder as an error."""
    engine = forbid(monkeypatch)
    inbox = inbox_of(tmp_path)
    data = (PRACTICE / "s01_sharp_MU01.pdf").read_bytes()
    name = mailbox.order_file_name("20261116T080000_0123456789ab", data)
    (inbox / name).write_bytes(data)
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == [] and r.stored_pos == [] and [file for file, _ in r.skipped] == [name] and r.skipped[0][1].startswith("error: ")
    assert (inbox / name).is_file() and review_items(tmp_path) == [] and not (tmp_path / "cases" / "tmp").exists() and engine.reads == 0


def test_a_picture_file_that_cannot_be_opened_is_left_to_the_buyer_as_before(tmp_path, monkeypatch):
    """A .jpg file that is no picture has no picture page, so no copy is made and nothing is read: it is a file with no text that
    nobody could class, a review item, as a damaged PNG is with the setting off."""
    engine = forbid(monkeypatch)
    inbox = inbox_of(tmp_path)
    (inbox / "foto.jpg").write_bytes(b"this is no picture")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == [] and r.skipped == [("foto.jpg", "no text layer; class unknown")] and engine.reads == 0
    assert [item["file"] for item in review_items(tmp_path)] == ["foto.jpg"]


def test_a_po_that_arrives_with_its_scan_is_filed_before_the_scan_is_placed(tmp_path, madeup_out, ocr):
    """The PO PDFs of a pass are filed before its confirmations are matched, a scan among them: the store is empty when the pass
    starts, and the scan of MU05 is placed on 250105 by the number it shows and the item code of that PO that stands on it, though
    the PO came in the same pass."""
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_po_v1.pdf")
    put(inbox, madeup_out / "MU05_conf.pdf")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.stored_pos == ["250105"] and r.new_cases == ["250105_20261116T080000"] and r.skipped == [] and review_items(tmp_path) == []


# --- the decider is shown the scan (design section 6.2) ---

PNG = b"\x89PNG\r\n\x1a\n"                                   # how a PNG file begins


class DecidingClient:
    """The client of a decider that answers each question "confirmation" with a confidence of 0.9 and keeps the requests it is given.
    `takes_images` says whether its route takes pictures, as the Azure OpenAI and Foundry clients do and the Copilot client does not."""
    name = "fake-client"

    def __init__(self, takes_images: bool):
        self.takes_images, self.requests = takes_images, []

    def complete(self, req):
        self.requests.append(req)
        answer = {"choice": "confirmation", "confidence": 0.9, "rationale": "the made-up answer"}
        return LlmResponse(text=json.dumps(answer), model="fake-model", input_tokens=1, output_tokens=1, seconds=0.0)


class Watching:
    """A decider that keeps the Decisions it is asked and hands each on to another decider."""

    def __init__(self, decider):
        self.decider, self.name, self.decisions = decider, decider.name, []

    def decide(self, decision):
        self.decisions.append(decision)
        return self.decider.decide(decision)


def test_a_scans_document_type_question_carries_the_picture_of_its_first_page_over_a_route_that_takes_pictures(tmp_path, monkeypatch):
    """With scan_reading on, the decider that is asked about a scan is shown the scan: the practice scan of MU01, read as a text that
    no keyword classes (the stand-in for the engine says so), goes to the decider, and over a route that takes pictures its request
    holds one image, the PNG of the first page as its copy shows it: the page at 150 dpi, and the pixels of the scan to the loss of
    a JPEG. The text of the copy goes with it as the first page, and the file's name is the one it came with."""
    monkeypatch.setattr(ocr_text, "_engine", lambda: Says("Wij bevestigen uw bestelling", "Uw referentie 250105"))
    client, scan_file = DecidingClient(takes_images=True), PRACTICE / "s01_sharp_MU01.pdf"
    inbox = inbox_of(tmp_path)
    put(inbox, scan_file)
    r = scan(tmp_path, inbox, LlmDecider(client), settings=SCAN_ON)
    assert r.new_cases == ["unknown_20261116T080000"] and r.skipped == []
    [request] = client.requests
    [picture] = request.images
    assert picture.startswith(PNG) and request.pdf is None
    seen, page = Image.open(io.BytesIO(picture)), Image.open(io.BytesIO(render_page(scan_file, 1, 150)))
    assert seen.size == page.size
    difference = ImageChops.difference(seen.convert("L"), page.convert("L")).histogram()
    assert sum(level * count for level, count in enumerate(difference)) / (page.width * page.height) < 3
    assert "Wij bevestigen uw bestelling\\nUw referentie 250105" in request.user_text and "s01_sharp_MU01.pdf" in request.user_text


@pytest.mark.parametrize("scenario", ["setting off", "text pdf", "text page and picture page"])
def test_the_question_of_a_document_that_is_no_scan_carries_no_picture(tmp_path, monkeypatch, scenario):
    """Over a route that takes pictures, the question of a scan with scan_reading off is as it was (by its name, with no page), that
    of a PDF with a text layer that no keyword classes holds its first page as text and no picture, and so does that of a PDF whose
    first page is text and whose second is a picture, since its first page is in the question as text: the picture is of a first page
    that is a picture."""
    lines = ("Wij bevestigen uw bestelling", "Uw referentie 250105")
    engine = Says(*lines)
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    client, inbox = DecidingClient(takes_images=True), inbox_of(tmp_path)
    settings = SETTINGS if scenario == "setting off" else SCAN_ON
    if scenario == "setting off":
        put(inbox, PRACTICE / "s01_sharp_MU01.pdf")
    elif scenario == "text pdf":
        drawn(inbox / "tekst.pdf", page_of(*lines))
    else:
        text_and_picture(inbox / "tekst.pdf", lines)
    decider = Watching(LlmDecider(client))
    r = scan(tmp_path, inbox, decider, settings=settings)
    [request], [decision] = client.requests, decider.decisions
    assert request.images == [] and decision.images == [] and r.skipped == []
    assert ("first_page" in request.user_text) == (scenario != "setting off") and (engine.reads == 1) == (scenario == "text page and picture page")


def test_a_decider_over_a_route_without_pictures_gets_the_text_of_the_copy_only(tmp_path, monkeypatch):
    """Copilot's route takes no picture: the decider asked about a scan gets the text of its copy and no image, which is what it
    gets for a PDF with text. The Decision of the intake holds the picture all the same, since which route takes it is the decider's
    own business: a decider that records the question sees it with the setting on, and none with the setting off."""
    monkeypatch.setattr(ocr_text, "_engine", lambda: Says("Wij bevestigen uw bestelling", "Uw referentie 250105"))
    blind, seeing, off = DecidingClient(takes_images=False), FakeDecider("confirmation", 0.9), FakeDecider("confirmation", 0.9)
    for name, decider, settings in (("blind", LlmDecider(blind), SCAN_ON), ("seeing", seeing, SCAN_ON), ("off", off, SETTINGS)):
        folder = tmp_path / name
        folder.mkdir()
        scan(folder, put(inbox_of(folder), PRACTICE / "s01_sharp_MU01.pdf").parent, decider, settings=settings)
    [request] = blind.requests
    assert request.images == [] and "Wij bevestigen uw bestelling" in request.user_text
    [decision] = seeing.decisions
    assert len(decision.images) == 1 and decision.images[0].startswith(PNG) and decision.context["first_page"].startswith("Wij bevestigen")
    assert [decision.images for decision in off.decisions] == [[]]


def test_the_picture_of_a_scan_is_made_smaller_while_it_is_too_big(monkeypatch):
    """The picture of a scan's first page, which a decider is shown, is made at 150 dpi, and at the first of 100, 70 and 50 dpi at which
    its PNG is no larger than PICTURE_BYTES, so that a big photo does not outgrow what a service takes of an image; when none is small
    enough, the smallest is the picture."""
    sizes, asked = {150: 4_000_000, 100: 3_600_000, 70: 3_000_000, 50: 2_000_000}, []

    def render(copy, page, dpi):
        asked.append((page, dpi))
        return b"x" * sizes[dpi]
    monkeypatch.setattr("aid.sources.mailbox.render_page", render)
    assert mailbox.PICTURE_DPI == (150, 100, 70, 50) and mailbox.PICTURE_BYTES == 3_500_000
    assert len(mailbox._first_page_picture(Path("copy.pdf"))) == 3_000_000 and asked == [(1, 150), (1, 100), (1, 70)]
    asked.clear()
    sizes.update({70: 4_000_000, 50: 4_000_000})
    assert len(mailbox._first_page_picture(Path("copy.pdf"))) == 4_000_000 and asked == [(1, 150), (1, 100), (1, 70), (1, 50)]


def test_the_picture_of_a_scan_is_made_only_when_the_decider_is_asked(tmp_path, madeup_out, ocr, monkeypatch):
    """A scan that a keyword classes (MU05 prints "Orderbevestiging") never reaches the decider, and no picture is made of it."""
    def render(*args):
        raise AssertionError("a picture was made")
    monkeypatch.setattr("aid.sources.mailbox.render_page", render)
    client, inbox = DecidingClient(takes_images=True), inbox_of(tmp_path)
    store_with(tmp_path, madeup_out, "MU05")
    put(inbox, madeup_out / "MU05_conf.pdf")
    r = scan(tmp_path, inbox, LlmDecider(client), settings=SCAN_ON)
    assert r.new_cases == ["250105_20261116T080000"] and r.skipped == [] and client.requests == []


def test_the_case_folder_of_a_placed_scan_holds_the_copy_the_original_and_the_record_side_by_side(tmp_path, madeup_out, ocr):
    """The reader finds the record of a scan's OCR by the file beside the copy in the case's own input folder, and the original by the
    name the record gives, beside it: the case of a placed scan holds all three in input/, the copy, the original and the record, so
    that ocr_record of the case's copy is a record and the copy is never read as a PDF with a text layer of its own. case.json lists
    the copy and the original only, and a case opened again from the files of this one (the runner's check of a case that waited for
    its PO) holds all three as well."""
    store_with(tmp_path, madeup_out, "MU05")
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU05_conf.pdf")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    case = load_case(tmp_path / "cases", r.new_cases[0])
    names = ["MU05_conf.pdf", "MU05_conf.searchable.ocr.json", "MU05_conf.searchable.pdf"]
    assert sorted(path.name for path in (case.root / "input").iterdir()) == names
    copy, original = case.input_files
    record = ocr_record(copy)
    assert record is not None and record.original == original.name and record.lines
    assert (copy.parent / record.original).is_file() and sha256_file(copy.parent / record.original) == record.sha256
    assert [entry["name"] for entry in json.loads((case.root / "case.json").read_text(encoding="utf-8"))["files"]] == [copy.name, original.name]
    again = open_free(tmp_path / "cases", "confirmation", case.input_files, "250105", NOW + timedelta(hours=1))
    assert sorted(path.name for path in (again.root / "input").iterdir()) == names and ocr_record(again.input_files[0]) == record


# --- P31, Task 12a, row 1.5: a TIFF file is a picture document while scan_reading is on ---

def tiff_scan(path: Path, source: Path = PRACTICE / "s01_sharp_MU01.pdf") -> Path:
    """The first page of a practice scan drawn at 200 dpi and saved as a TIFF file (LZW, one frame), as a scanner or a fax machine
    saves a page: the same picture as the scan, so that the real engine reads it as it reads the scan."""
    Image.open(io.BytesIO(render_page(source, 1, dpi=200))).convert("RGB").save(path, compression="tiff_lzw")
    return path


def test_a_tiff_file_is_taken_as_a_picture_document_with_scan_reading_on_only(tmp_path, madeup_out, ocr, monkeypatch):
    """A .tif or .tiff file, in whatever case its extension is written: with scan_reading off a file of a type that is not read, as
    today (no page is read, nothing is left to the buyer); with it on a picture file like a PNG or a JPEG, whose copy is a PDF of
    one page (the case's first file) beside the TIFF file as it came. The picture is the scan s01 of the practice documents, which
    the engine reads as it reads that scan: order 250101 by its number and the item codes of its order."""
    assert mailbox.PICTURE_DOCUMENTS == (".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff") and mailbox.DOCUMENT_SUFFIXES == (".pdf", ".png")
    off = tmp_path / "off"
    off.mkdir()
    store_with(off, madeup_out, "MU01")
    engine = forbid(monkeypatch)                                 # the setting is off: not one page may be read
    inbox = inbox_of(off)
    tiff_scan(inbox / "scan.tif")
    tiff_scan(inbox / "scan2.TIFF")
    r = scan(off, inbox)
    assert r.new_cases == [] and r.skipped == [("scan.tif", "unsupported file type: .tif"), ("scan2.TIFF", "unsupported file type: .tiff")]
    assert review_items(off) == [] and engine.reads == 0 and sorted(p.name for p in (inbox / "processed").iterdir()) == ["scan.tif", "scan2.TIFF"]
    monkeypatch.setattr(ocr_text, "_engine", lambda: ocr)
    on = tmp_path / "on"
    on.mkdir()
    store_with(on, madeup_out, "MU01")
    inbox = inbox_of(on)
    tiff_scan(inbox / "bevestiging.TIFF")
    r = scan(on, inbox, settings=SCAN_ON)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [] and review_items(on) == []
    assert r.events == [("bevestiging.TIFF", "case", "250101_20261116T080000")]
    case = load_case(on / "cases", r.new_cases[0])
    copy, original = case.input_files
    assert (copy.name, original.name, case.po_found_by) == ("bevestiging.searchable.pdf", "bevestiging.TIFF", None)
    assert sha256_file(original) == sha256_file(inbox / "processed" / "bevestiging.TIFF")
    record = ocr_record(copy)
    assert record is not None and (record.original, record.sha256) == ("bevestiging.TIFF", sha256_file(original))
    lines = [line.text for line in extract_lines(copy)]
    assert "Uw inkooporder 250101" in lines and any("KM-1001" in line for line in lines) and not (on / "cases" / "tmp").exists()


def test_a_tiff_of_several_pages_is_one_document_whose_copy_has_every_page(tmp_path, madeup_out, monkeypatch):
    """A scanner saves a document of several pages as one TIFF file with a frame for each. The copy of such a file has a page for each
    frame, and the lines of every page are the text of the document: the confirmation is placed by its number and an item code on its
    first page, as any scan is, and the case holds the copy of both pages."""
    pages = [("S05", "Orderbevestiging", "Uw inkooporder 250105", "1 KM-0501 Filterelement 10 micron 6 st 27,90"), ("Totaal 167,40",)]
    seen = []

    class PerPage:
        def read(self, image):
            seen.append(image.size)
            return Says(*pages[len(seen) - 1]).read(image)

    monkeypatch.setattr(ocr_text, "_engine", lambda: PerPage())
    store_with(tmp_path, madeup_out, "MU05")
    inbox = inbox_of(tmp_path)
    frames = [Image.new("RGB", (1200, 1600), "white"), Image.new("RGB", (1000, 1400), "white")]
    frames[0].save(inbox / "twee.tif", save_all=True, append_images=frames[1:], compression="tiff_lzw")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert seen == [(1200, 1600), (1000, 1400)] and r.new_cases == ["250105_20261116T080000"] and r.skipped == []
    copy, original = load_case(tmp_path / "cases", r.new_cases[0]).input_files
    assert [(line.page, line.text) for line in extract_lines(copy)] == [
        (1, "S05"), (1, "Orderbevestiging"), (1, "Uw inkooporder 250105"), (1, "1 KM-0501 Filterelement 10 micron 6 st 27,90"),
        (2, "Totaal 167,40")]
    assert original.name == "twee.tif" and ocr_record(copy).original == "twee.tif"


def test_a_tiff_attached_to_an_e_mail_is_a_picture_document_too(tmp_path, madeup_out, monkeypatch):
    """A TIFF attachment is told apart by its name or by its type (image/tiff, which gives it a name with an extension of its own when
    the e-mail names none), and handled as any picture: with scan_reading on it opens its case under the label "<e-mail>/<attachment>",
    with it off it is a file of a type that is not read."""
    monkeypatch.setattr(ocr_text, "_engine", lambda: Says("S05", "Orderbevestiging", "Uw inkooporder 250105", "1 KM-0501 Filterelement 10 micron 6 st 27,90"))
    store_with(tmp_path, madeup_out, "MU05")
    inbox = inbox_of(tmp_path)
    picture = tmp_path / "scan.tiff"
    Image.new("RGB", (1200, 1600), "white").save(picture, compression="tiff_lzw")
    write_eml(inbox / "off.eml", subject="Bevestiging", attachments=[picture])
    r = scan(tmp_path, inbox)
    assert r.new_cases == [] and r.skipped == [("off.eml/scan.tiff", "unsupported file type: .tiff")]
    write_eml(inbox / "on.eml", subject="Bevestiging", attachments=[(None, picture.read_bytes(), "image/tiff")])
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    [label] = [label for label, outcome, detail in r.events if outcome == "case"]
    assert label.startswith("on.eml/attachment_1.") and label.rpartition(".")[2] in ("tif", "tiff") and r.skipped == []
    assert r.new_cases == ["250105_20261116T080000"]


def test_a_damaged_tiff_is_left_to_the_buyer_as_a_damaged_jpeg_is(tmp_path, monkeypatch):
    """A .tif file that is no picture has no picture page, so no copy is made and nothing is read: it is a file with no text that
    nobody could class, a review item (the damage of the file makes no warning of the picture library reach the aid)."""
    engine = forbid(monkeypatch)
    inbox = inbox_of(tmp_path)
    (inbox / "scan.tif").write_bytes(b"II*\x00\x08\x00\x00\x00 this is no picture")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == [] and r.skipped == [("scan.tif", "no text layer; class unknown")] and engine.reads == 0
    assert [item["file"] for item in review_items(tmp_path)] == ["scan.tif"]


# --- P31, Task 12a, row 1.6: the body of an e-mail without an attachment read as the confirmation (body_as_confirmation) ---

BODY_ON = SETTINGS.model_copy(update={"body_as_confirmation": True})
BODY_250101 = ("Beste inkoper,\n"
               "Hierbij bevestigen wij uw order 250101.\n"
               "1 KM-1001 Hydraulische slang 10 mm, 2 m 10 st 12,50 16-11-2026\n"
               "2 KM-1002 Klephuis DN25 4 st 12,50 16-11-2026\n"
               "3 KM-1003 O-ringset 6 st 12,50 16-11-2026\n"
               "Met vriendelijke groet,\n"
               "Verkoop S01")


def test_the_body_of_an_e_mail_that_names_a_held_order_and_an_item_code_of_it_is_read_as_its_confirmation(tmp_path, madeup_out, monkeypatch):
    """Row 1.6. With body_as_confirmation on, an e-mail without an attachment whose body names an order the PO store holds (as a token
    of its own) and an item code of that order is read as the confirmation: its body is written as a PDF with a text layer, one text
    line for each line of the body, in the work folder of the scan (under <cases_root>/tmp/work, which goes with the scan), named
    <e-mail>.body.pdf, and a case opens for that order as it would for the same text in an attachment: the e-mail is the file in the
    folder, the PDF its document, listed as "<e-mail>/<e-mail>.body.pdf", and the e-mail moves to processed/ like any handled file."""
    seen = []
    real = mailbox.open_free
    monkeypatch.setattr(mailbox, "open_free", lambda root, kind, files, *args: (seen.append(list(files)), real(root, kind, files, *args))[1])
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging", body=BODY_250101)
    r = scan(tmp_path, inbox, settings=BODY_ON)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [] and review_items(tmp_path) == []
    assert r.events == [("m.eml/m.body.pdf", "case", "250101_20261116T080000")]
    case = load_case(tmp_path / "cases", r.new_cases[0])
    assert (case.kind, case.po_number, case.po_found_by) == ("confirmation", "250101", None)
    [document] = case.input_files
    assert document.name == "m.body.pdf" and [line.text for line in extract_lines(document)] == BODY_250101.splitlines()
    assert {line.page for line in extract_lines(document)} == {1} and (inbox / "processed" / "m.eml").is_file()
    [[written]] = seen                                                   # the file the case was opened from stood in the work folder
    assert written.parents[2].parts[-3:] == ("cases", "tmp", "work") and written.name == "m.body.pdf"
    assert not (tmp_path / "cases" / "tmp").exists() and not written.exists()          # the work folder went with the scan
    assert list(inbox.iterdir()) == [inbox / "processed"]


@pytest.mark.parametrize("body, found_by", [
    ("Uw referentie 250101.\n1 KM-1001 Hydraulische slang 10 mm, 2 m 10 st 12,50", "held number"),     # a number the pattern does not find
    ("Wij leveren op order 250101: KM-1002 Klephuis DN25, 4 st.", None),                                  # the pattern's one number
], ids=["a held number", "the one number"])
def test_a_body_is_placed_as_any_confirmation_is(tmp_path, madeup_out, body, found_by):
    """The body is a confirmation like any: the PO number the pattern finds as the one number gives a case with no po_found_by, and a
    held number that the pattern does not find (a reference under another word) the aid's guess, with how it was found, as for a
    document: the pipeline then sends it to the buyer."""
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bericht", body=body)
    r = scan(tmp_path, inbox, settings=BODY_ON)
    assert r.new_cases == ["250101_20261116T080000"]
    assert load_case(tmp_path / "cases", r.new_cases[0]).po_found_by == found_by
    assert r.events == [("m.eml/m.body.pdf", "case" if found_by is None else "guess", "250101_20261116T080000")]


def test_the_html_body_of_an_e_mail_is_read_as_its_text(tmp_path, madeup_out):
    """An e-mail with an HTML body only is read as its text with the tags taken off, as extract_eml reads it: a row of a table is a
    line of the PDF."""
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    html = ("<html><body><p>Uw <b>order</b> 250101 is bevestigd.</p><table><tr><td>1</td><td>KM-1001</td><td>10 st</td><td>12,50</td></tr>"
            "<tr><td>2</td><td>KM-1002</td><td>4 st</td><td>12,50</td></tr></table></body></html>")
    write_eml(inbox / "m.eml", subject="Bevestiging", body=None, html=html)
    r = scan(tmp_path, inbox, settings=BODY_ON)
    [document] = load_case(tmp_path / "cases", r.new_cases[0]).input_files
    assert [line.text for line in extract_lines(document)] == ["Uw order 250101 is bevestigd.", "1 KM-1001 10 st 12,50", "2 KM-1002 4 st 12,50"]


@pytest.mark.parametrize("body", [
    "Uw order 250101 is bevestigd.",                                                       # a held order, no item code
    "KM-1001 en KM-1002 zijn op voorraad.",                                                # item codes, no order
    "Uw order 250199 is bevestigd: 1 KM-1001 10 st.",                                      # an order the store does not hold
    "Uw order 250101 is bevestigd: 1 KM-0501 6 st.",                                       # an item code of another held order only
    "Uw order 2501011 is bevestigd: 1 KM-1001 10 st.",                                     # a number inside a longer number is none
    "Uw order 250101 en 250105 zijn bevestigd: 1 KM-1001 10 st en 2 KM-0501 6 st.",        # two held orders, each with an item code
    "Factuur bij uw order 250101: 1 KM-1001 10 st 12,50.",                                 # the words of an invoice
    "Pakbon bij uw order 250101: 1 KM-1001 10 st.",                                        # the words of a packing slip
    "Inkooporder 250101\n1 KM-1001 10 st 12,50",                                            # the words of a purchase order: never filed
    "",                                                                                    # no body at all
], ids=["no item code", "no order", "order not held", "code of another order", "longer number", "two orders", "invoice", "packing slip",
        "purchase order", "empty"])
def test_a_body_that_does_not_meet_the_rule_is_skipped_as_before(tmp_path, madeup_out, body):
    """The e-mail body that names no held order, or no item code of the held order it names, is skipped as "no attachment", as today,
    with the setting on: no case, no review item, no PO in the store, nothing written in the work folder that stays, the e-mail in
    processed/. So are the body that names two held orders (nobody can say which it confirms), and the body whose words are those of
    another kind of document (an invoice, a packing slip, a purchase order, which is never filed from a body)."""
    store_with(tmp_path, madeup_out, "MU01", "MU05")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bericht", body=body)
    r = scan(tmp_path, inbox, settings=BODY_ON)
    assert r.new_cases == [] and r.skipped == [("m.eml", "no attachment")] and r.events == [("m.eml", "skipped", "no attachment")]
    assert review_items(tmp_path) == [] and case_names(tmp_path) == [] and r.stored_pos == []
    assert (inbox / "processed" / "m.eml").is_file() and not (tmp_path / "cases" / "tmp").exists()


def test_the_same_body_with_the_setting_off_is_skipped_as_it_is_today(tmp_path, madeup_out, monkeypatch):
    """body_as_confirmation is off by default: the e-mail that the setting would read is skipped as "no attachment", nothing is
    written in the work folder, and the body is never even looked at for an order."""
    def never(*args, **kwargs):
        raise AssertionError("the body was looked at")
    monkeypatch.setattr(mailbox, "held_numbers", never)
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging", body=BODY_250101)
    r = scan(tmp_path, inbox)                                                          # the default settings
    assert r.new_cases == [] and r.skipped == [("m.eml", "no attachment")] and r.events == [("m.eml", "skipped", "no attachment")]
    assert case_names(tmp_path) == [] and not (tmp_path / "cases" / "tmp").exists() and (inbox / "processed" / "m.eml").is_file()


def test_an_e_mail_with_an_attachment_is_handled_as_before_whatever_its_body_says(tmp_path, madeup_out):
    """The body counts only for an e-mail without an attachment: one whose only attachment is of a type that is not read is skipped
    for that attachment, with the body naming a held order and an item code, and one with a confirmation attached opens the case of
    that attachment and no case for its body."""
    store_with(tmp_path, madeup_out, "MU01", "MU02")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "a.eml", subject="Bevestiging", body=BODY_250101, attachments=[("lijst.docx", b"made-up", "application/msword")])
    write_eml(inbox / "b.eml", subject="Bevestiging", body=BODY_250101, attachments=[madeup_out / "MU02_conf.pdf"])
    r = scan(tmp_path, inbox, settings=BODY_ON)
    assert r.skipped == [("a.eml/lijst.docx", "unsupported file type: .docx")] and r.new_cases == ["250102_20261116T080000"]
    assert [load_case(tmp_path / "cases", case).input_files[0].name for case in r.new_cases] == ["MU02_conf.pdf"]


def test_the_pdf_of_a_body_is_written_whole_and_the_same_body_is_the_same_document(tmp_path, madeup_out, monkeypatch):
    """The PDF is made in reportlab's invariant mode, so that a body gives the same bytes at every pass and in every e-mail: the same
    body sent twice is a duplicate of the case it opened ("a document whose sha256 is already an input file of a case"), also under
    the name of another e-mail. A long line is wrapped at the page's width on word boundaries, a body of many lines runs over more
    pages, a character the standard font cannot write is written as its letter, and every line stays one text line."""
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    long_line = " ".join(["Hierbij bevestigen wij met genoegen uw order 250101 en de levering van"] * 3) + " KM-1001"
    many = [f"Regel {n} van de brief" for n in range(80)]
    body = "\n".join([long_line, "Łódź, café: 1 KM-1001 10 st 12,50", *many])
    write_eml(inbox / "a.eml", subject="Bevestiging", body=body)
    write_eml(inbox / "b.eml", subject="Anders", body=body)
    r = scan(tmp_path, inbox, settings=BODY_ON)
    assert r.new_cases == ["250101_20261116T080000"] and r.skipped == [("b.eml/b.body.pdf", "duplicate")]
    [document] = load_case(tmp_path / "cases", r.new_cases[0]).input_files
    lines = extract_lines(document)
    assert max(line.page for line in lines) == 2
    assert all(stringWidth(line.text, "Helvetica", 10) <= 595.28 - 2 * 40 + 0.01 for line in lines)       # none wider than A4 less its margins
    assert len([line for line in lines if line.page == 1]) == 54 and len([line for line in lines if line.line == 1]) == 2
    assert " ".join(line.text for line in lines if line.page == 1)[:200].startswith("Hierbij bevestigen wij met genoegen uw order 250101")
    assert "Lódz, café: 1 KM-1001 10 st 12,50" in [line.text for line in lines]       # Ł and ź come out as L and z, ó and é stay
    assert [line.text for line in lines][-1] == "Regel 79 van de brief"
    assert " ".join(" ".join(line.text for line in lines).split()).count("KM-1001") == 2
    again = tmp_path / "again.pdf"
    mailbox._write_body_pdf(body, again)
    assert again.read_bytes() == document.read_bytes()


def test_a_word_wider_than_a_row_is_cut_into_rows_in_one_pass(tmp_path):
    """A body may hold a word that no row holds (a link, an encoded blob of a hundred thousand letters): it is cut into rows of full
    width in one pass over its letters, so that it costs no more than its length, every row is within the page, and no letter is lost."""
    import time
    blob = "x" * 100_000
    started = time.monotonic()
    path = tmp_path / "blob.pdf"
    mailbox._write_body_pdf(f"Uw order 250101: KM-1001 {blob} einde", path)
    assert time.monotonic() - started < 60
    lines = [line.text for line in extract_lines(path)]
    assert all(stringWidth(text, "Helvetica", 10) <= 595.28 - 2 * 40 + 0.01 for text in lines)
    assert "".join(lines).count("x") == 100_000 and lines[0] == "Uw order 250101: KM-1001" and lines[-1].endswith("einde")
    assert mailbox._wrapped("", 100.0) == [] and mailbox._wrapped("aa bb", 1000.0) == ["aa bb"]
    assert mailbox._chunks("abc", 1000.0) == ["abc"] and "".join(mailbox._chunks("a" * 500, 100.0)) == "a" * 500


def test_a_body_is_never_read_with_ocr_and_asks_no_decider(tmp_path, madeup_out, monkeypatch):
    """The PDF of a body has a text layer of its own, so with scan_reading on as well no page of it is read with OCR and no copy is
    made; and it is a confirmation by the rule, not by a question: the decider is never asked about it."""
    engine = forbid(monkeypatch)
    asked = []

    class Deciding:
        name = "made-up"

        def decide(self, decision):
            asked.append(decision)
            raise AssertionError("the decider was asked about the body of an e-mail")
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    write_eml(inbox / "m.eml", subject="Bevestiging", body=BODY_250101)
    r = scan(tmp_path, inbox, settings=BODY_ON.model_copy(update={"scan_reading": True}), decider=Deciding())
    assert r.new_cases == ["250101_20261116T080000"] and engine.reads == 0 and asked == []
    assert [path.name for path in load_case(tmp_path / "cases", r.new_cases[0]).input_files] == ["m.body.pdf"]


# --- P31, Task 12a, row 1.4: a document skipped by its class says whether OCR or the decider gave the class ---

def test_the_event_of_a_document_skipped_by_its_class_says_when_ocr_or_the_decider_gave_the_class(tmp_path, madeup_out, ocr, monkeypatch):
    """The event of a document that is skipped by its class (an invoice, a packing slip, a quotation, anything else) holds the class,
    and behind it ":ocr" when the keywords found the class in the text that OCR read from a scan (scan_reading on), or ":decider" when
    the decider chose it: the keywords of a text layer, and a document that nobody could class (the decider gave none, or too
    unsure: the class "other" by default), have the class alone, as before. The list of skipped items, which the digest shows, holds
    the class alone in every case: the digest has no words for more. Only with scan_reading on: with it off the detail is the class
    alone, as it was before P31 (test_the_event_of_a_skip_by_class_has_no_decider_mark_while_scan_reading_is_off)."""
    inbox = inbox_of(tmp_path)
    drawn(inbox / "a_factuur.pdf", page_of("S01", "Factuur 123"))                           # the keywords of a text layer
    drawn(inbox / "b_blad.pdf", page_of("Blad met gegevens", "Afmetingen"))                  # no keyword: the decider is asked
    drawn(inbox / "c_blad.pdf", page_of("Ander blad", "Kleuren"))
    drawn(inbox / "d_blad.pdf", page_of("Derde blad", "Maten"))
    decider = FakeDecider("quotation", 0.9)
    r = scan(tmp_path, inbox, decider, settings=SCAN_ON)
    assert r.skipped == [("a_factuur.pdf", "invoice"), ("b_blad.pdf", "quotation"), ("c_blad.pdf", "quotation"), ("d_blad.pdf", "quotation")]
    assert r.events == [("a_factuur.pdf", "skipped", "invoice"), ("b_blad.pdf", "skipped", "quotation:decider"),
                        ("c_blad.pdf", "skipped", "quotation:decider"), ("d_blad.pdf", "skipped", "quotation:decider")]
    assert [decision.context["file_name"] for decision in decider.decisions] == ["b_blad.pdf", "c_blad.pdf", "d_blad.pdf"]
    for name in ("b_blad.pdf", "c_blad.pdf"):                                                # again, with other deciders
        shutil.move(inbox / "processed" / name, inbox / name)
    r = scan(tmp_path, inbox, FakeDecider("other", 0.95), settings=SCAN_ON, now=NOW + timedelta(minutes=1))
    assert r.events == [("b_blad.pdf", "skipped", "other:decider"), ("c_blad.pdf", "skipped", "other:decider")]
    for name in ("b_blad.pdf", "c_blad.pdf"):
        shutil.move(inbox / "processed" / name, inbox / name)
    r = scan(tmp_path, inbox, FakeDecider("invoice", 0.5), settings=SCAN_ON, now=NOW + timedelta(minutes=2))      # asked, and too unsure
    assert r.skipped == [("b_blad.pdf", "other"), ("c_blad.pdf", "other")]
    assert r.events == [("b_blad.pdf", "skipped", "other"), ("c_blad.pdf", "skipped", "other")]
    for name in ("b_blad.pdf", "c_blad.pdf"):
        shutil.move(inbox / "processed" / name, inbox / name)
    assert scan(tmp_path, inbox, None, settings=SCAN_ON, now=NOW + timedelta(minutes=3)).events == [("b_blad.pdf", "skipped", "other"), ("c_blad.pdf", "skipped", "other")]


def test_the_event_of_a_skip_by_class_has_no_decider_mark_while_scan_reading_is_off(tmp_path, madeup_out):
    """With scan_reading off the event of a document skipped by its class holds the class alone, also for a document that the decider
    classed, as it did before P31: a run's analysis may count these details. The mark ":decider" belongs to scan_reading on."""
    inbox = inbox_of(tmp_path)
    drawn(inbox / "b_blad.pdf", page_of("Blad met gegevens", "Afmetingen"))
    drawn(inbox / "c_blad.pdf", page_of("Ander blad", "Kleuren"))
    r = scan(tmp_path, inbox, FakeDecider("quotation", 0.9))
    assert r.skipped == [("b_blad.pdf", "quotation"), ("c_blad.pdf", "quotation")]
    assert r.events == [("b_blad.pdf", "skipped", "quotation"), ("c_blad.pdf", "skipped", "quotation")]
    off = tmp_path / "off"
    off.mkdir()
    put(inbox_of(off), madeup_out / "CART02.png")
    r = scan(off, off / "inbox", FakeDecider("other", 0.95))
    assert r.events == [("CART02.png", "skipped", "other")]


def test_the_class_of_a_scan_is_marked_ocr_when_its_keywords_found_it_and_decider_when_the_decider_chose_it(tmp_path, madeup_out, ocr, monkeypatch):
    """With scan_reading on the practice scan of a packing slip is classed by the keywords in its copy (the words OCR read from it):
    its event says "packing_slip:ocr". A scan whose copy holds no keyword goes to the decider, and a class it chooses is the
    decider's: "invoice:decider". With scan_reading off the event holds the class alone (the next test).
    The list of skipped items holds the class alone."""
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    put(inbox, PRACTICE / "s09_packing_slip_S01.pdf")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.skipped == [("s09_packing_slip_S01.pdf", "packing_slip")] and r.events == [("s09_packing_slip_S01.pdf", "skipped", "packing_slip:ocr")]
    monkeypatch.setattr(ocr_text, "_engine", lambda: Says("Gegevensblad", "Afmetingen en gewicht"))
    blank_picture(inbox / "blad.png")
    r = scan(tmp_path, inbox, FakeDecider("invoice", 0.9), settings=SCAN_ON, now=NOW + timedelta(minutes=1))
    assert r.skipped == [("blad.png", "invoice")] and r.events == [("blad.png", "skipped", "invoice:decider")]
    off = tmp_path / "off"
    off.mkdir()
    put(inbox_of(off), madeup_out / "CART02.png")
    r = scan(off, off / "inbox", FakeDecider("other", 0.95))
    assert r.skipped == [("CART02.png", "other")] and r.events == [("CART02.png", "skipped", "other")]


def test_a_document_with_text_on_its_first_page_and_a_scanned_page_behind_it_is_classed_by_its_text(tmp_path, monkeypatch):
    """A document whose first page has text is classed by the keywords of that text, as any PDF with text is: its class is no
    reading of OCR, which reads its scanned page behind it for its copy only."""
    monkeypatch.setattr(ocr_text, "_engine", lambda: Says("Achterkant", "Algemene voorwaarden"))
    inbox = inbox_of(tmp_path)
    put(inbox, PRACTICE / "s10_text_and_scan_MU04.pdf")
    drawn(inbox / "x.pdf", page_of("Pakbon 5"))
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert ("x.pdf", "skipped", "packing_slip") in r.events and not [event for event in r.events if event[2].endswith(":ocr")]


# --- P31, fix A, finding 1 of the second reader: a number read by OCR places a scan only when it is firm ---

class SaysAt(Says):
    """Says, with a confidence of its own for the lines whose text holds a word of `weak`: `weak` maps a word to the confidence of the line."""

    def __init__(self, weak: dict[str, float], *lines: str):
        super().__init__(*lines)
        self.weak = weak

    def read(self, image):
        reading = super().read(image)
        return reading._replace(segments=[segment._replace(score=next((score for word, score in self.weak.items() if word in segment.text), segment.score))
                                          for segment in reading.segments])


UNFIRM = "scan: PO number read without enough certainty"          # the reason of a review item for a number that may be a misreading


def number_page(number: str) -> tuple[str, ...]:
    """The lines of a scan of the made-up confirmation of order 250105, with `number` as the PO number it prints."""
    return ("S05", "Orderbevestiging", f"Uw inkooporder {number}", "1 KM-0501 Filterelement 10 micron 6 st 27,90")


def store_of_orders(folder: Path, madeup_out: Path, *others: tuple[str, str]) -> PoStore:
    """The store of the test, holding the made-up order 250105 (item code KM-0501) and, for each (case, number) of `others`, the first version of that
    case's made-up PO drawn with `number` as its PO number: with MU05 for the case, an order of one supplier that holds KM-0501 too."""
    store = store_with(folder, madeup_out, "MU05")
    for case_id, number in others:
        store.add(drawn_po(folder / f"{case_id}_{number}.pdf", case_id, f"Inkooporder {number}"))
    return store


def placed_by_scan(tmp_path: Path, monkeypatch, engine) -> ScanResult:
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    inbox = inbox_of(tmp_path)
    blank_picture(inbox / "bevestiging.png")
    return scan(tmp_path, inbox, settings=SCAN_ON)


@pytest.mark.parametrize("printed", ["first", "second"], ids=["prints the first", "prints the second"])
@pytest.mark.parametrize("first, second", [("250105", "250106"), ("250105", "250104"), ("250105", "250115"), ("250105", "250005"),
                                           ("250105", "2501055"), ("250105", "2501005")],
                         ids=["next number", "number before", "other tens", "other hundreds", "digit added at the end", "digit added inside"])
def test_a_number_that_another_order_with_the_same_item_code_nearly_has_does_not_place_a_scan(tmp_path, madeup_out, monkeypatch, printed, first, second):
    """Review focus 2, the case the reader found. A supplier gets many orders for one article: the store holds the orders `first` and `second`, both with
    KM-0501, and the scan prints KM-0501. A page that prints one number that OCR read as the other is placed on the wrong order when the number and any item
    code of its order are enough. When another order of the store, whose number differs from the number the scan gives in one digit (one digit replaced,
    dropped or added), also has an item code that stands on the page, the number does not place the scan: it stays with the buyer, with a review item, and
    opens no case. This holds for the number as the page prints it as well, since a reading cannot tell the right number from the misread one."""
    store_of_orders(tmp_path, madeup_out, ("MU05", second))
    r = placed_by_scan(tmp_path, monkeypatch, Says(*number_page(first if printed == "first" else second)))
    assert r.new_cases == [] and case_names(tmp_path) == [] and r.skipped == [("bevestiging.png", UNFIRM)]
    assert [item["reason"] for item in review_items(tmp_path)] == [UNFIRM]


@pytest.mark.parametrize("other, case_id, why", [
    ("250106", "MU02", "the other order has no item code of the page"),
    ("250206", "MU05", "the number differs by two digits"),
    ("260205", "MU05", "the number differs by two other digits"),
], ids=["other codes", "two digits", "two digits again"])
def test_a_number_without_a_near_order_that_shares_an_item_code_still_places_a_scan(tmp_path, madeup_out, monkeypatch, other, case_id, why):
    """The guard is no more than it says: an order one digit away places the scan when no item code of that order stands on the page, and an order two
    digits away is not near. (`why` is the reason of the case.)"""
    store_of_orders(tmp_path, madeup_out, (case_id, other))
    r = placed_by_scan(tmp_path, monkeypatch, Says(*number_page("250105")))
    assert r.new_cases == ["250105_20261116T080000"] and r.skipped == [] and review_items(tmp_path) == [], why


@pytest.mark.parametrize("score, placed", [(0.99, True), (0.95, True), (0.90, True), (0.85, False), (0.46, False)])
def test_a_number_read_below_the_confidence_does_not_place_a_scan(tmp_path, madeup_out, monkeypatch, score, placed):
    """The line that holds the PO number must have been read at MIN_CONFIDENCE (0.90) or more, though the store holds the order and its item code stands
    on the page: a number read at 0.85 is a guess, and a scan is not placed by a guess. A scan with such a number stays with the buyer."""
    store_of_orders(tmp_path, madeup_out)
    r = placed_by_scan(tmp_path, monkeypatch, SaysAt({"inkooporder": score}, *number_page("250105")))
    if placed:
        assert r.new_cases == ["250105_20261116T080000"] and review_items(tmp_path) == []
    else:
        assert r.new_cases == [] and r.skipped == [("bevestiging.png", UNFIRM)] and [item["reason"] for item in review_items(tmp_path)] == [UNFIRM]


def test_a_text_pdf_is_placed_by_its_number_beside_an_order_one_digit_away(tmp_path, madeup_out, monkeypatch):
    """A PDF with a text layer prints its number exactly, so the guard against a misread number is for a scan alone: the made-up confirmation of order
    250101 is placed on it, though the store holds 250102 with the same item codes."""
    store = store_with(tmp_path, madeup_out, "MU01")
    store.add(drawn_po(tmp_path / "MU01_250102.pdf", "MU01", "Inkooporder 250102"))
    inbox = inbox_of(tmp_path)
    put(inbox, madeup_out / "MU01_conf.pdf")
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == ["250101_20261116T080000"] and review_items(tmp_path) == []


# --- P31, fix A, finding 3 of the second reader: a document of too many scanned pages is left to the buyer ---

TOO_MANY = "scan: too many scanned pages to read"          # the reason of a review item for a document of more than MAX_PICTURE_PAGES picture pages


def tiff_pages(path: Path, pages: int) -> Path:
    """A TIFF file of `pages` white pictures, as a scanner saves a document of several pages."""
    frames = [Image.new("RGB", (100, 120), "white") for _ in range(pages)]
    frames[0].save(path, save_all=True, append_images=frames[1:])
    return path


def test_a_document_of_too_many_scanned_pages_is_left_to_the_buyer_and_is_not_read(tmp_path, madeup_out, monkeypatch):
    """A scanned document of 200 pages would hold the intake thread for many minutes. With scan_reading on, a document with more than MAX_PICTURE_PAGES
    (20) picture pages is not read by OCR at all: it is skipped with a reason of its own, "scan: too many scanned pages to read", a review item is
    written with the sha256 of the document, it moves to processed like any document that is left to the buyer, and nothing else changes: the document
    of exactly 20 pages is read (here nobody can class its blank pages, so it is left to the buyer for that reason)."""
    engine = forbid(monkeypatch)
    store_with(tmp_path, madeup_out, "MU01")
    inbox = inbox_of(tmp_path)
    many = tiff_pages(inbox / "boek.tif", 21)
    r = scan(tmp_path, inbox, settings=SCAN_ON)
    assert r.new_cases == [] and r.skipped == [("boek.tif", TOO_MANY)] and r.events == [("boek.tif", "skipped", TOO_MANY)] and engine.reads == 0
    [item] = review_items(tmp_path)
    assert (item["file"], item["reason"], item["sha256"]) == ("boek.tif", TOO_MANY, sha256_file(inbox / "processed" / "boek.tif"))
    assert (inbox / "processed" / "boek.tif").is_file() and not many.exists() and case_names(tmp_path) == []
    exactly = tiff_pages(inbox / "twintig.tif", 20)
    engine = Says("S01", "Gegevensblad", "Afmetingen en gewicht")
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    r = scan(tmp_path, inbox, settings=SCAN_ON, now=NOW + timedelta(minutes=1))
    assert r.skipped == [("twintig.tif", "no text layer; class unknown")] and engine.reads == 20 and exactly.name == "twintig.tif"      # read, but nobody classed it
