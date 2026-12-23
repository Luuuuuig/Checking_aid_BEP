"""Tests of the LLM reader (aid/readers/supplier_llm.py) and of document_from_spec, the perfect reading of a made-up case in
aid/tests/helpers.py. The answers are fake or recorded; no test calls a model."""
import csv
import hashlib
import io
import json
import re
import shutil
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import pytest
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from aid.comparison import _net as comparison_net
from aid.comparison import compare
from aid.connections.microsoft import MicrosoftAccount
from aid.connections.secrets import SecretStore
from aid.decider import NoDecider
from aid.evalscripts.score_reading import expected_fields, score_reading
from aid.madeup.generate import load_specs
from aid.matching import match_lines
from aid.readers import ocr_text
from aid.readers.copilot_client import CopilotClient
from aid.readers.llm_client import LlmResponse, RecordedClient
from aid.readers.ocr_text import OcrRecord, Segment, searchable_copy
from aid.readers.ocr_text import Reading as OcrReading
from aid.readers.pdf_text import extract_lines, page_count, render_page
from aid.readers.price_basis import fill_po_basis
from aid.readers.supplier_llm import (PICTURE_SIDE, ReaderError, documents_to_record, main, read_missing_lines, read_supplier_document,
                                      reading_request, reading_schema)
from aid.review.app import FlagRow
from aid.review.page import _describe
from aid.schema import DocLine, DocValue, Document, SourceRef
from aid.tests.fakes import CLIENT_ID, TENANT_ID, USERNAME, FakeApp, copilot_session, line, po
from aid.tests.helpers import answer_from_spec, document_from_spec

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_DIR = REPO_ROOT / "aid" / "madeup" / "spec"
SPECS = {spec.case_id: spec for spec in load_specs(SPEC_DIR)}
SET = REPO_ROOT / "aid" / "madeup" / "out"           # the committed documents, from which the recorded answers are made
RECORDED = REPO_ROOT / "aid" / "tests" / "fixtures" / "recorded"
HEADER = [name for name, field in Document.model_fields.items() if field.annotation is DocValue]
FIELDS = [name for name, field in DocLine.model_fields.items() if field.annotation is DocValue]


class FakeClient:
    name = "fake"
    def __init__(self, answers): self.answers = list(answers); self.requests = []
    def complete(self, req): self.requests.append(req); return LlmResponse(text=self.answers.pop(0), model="fake", input_tokens=1, output_tokens=1, seconds=0.0)


def test_retry_once_then_error(madeup_out):
    good = document_from_spec("MU01").model_dump_json()
    doc, resp = read_supplier_document(madeup_out / "MU01_conf.pdf", FakeClient(["not json", good]))
    assert resp.attempts == 2 and doc.lines[0].item_code.value == "KM-1001"
    with pytest.raises(ReaderError): read_supplier_document(madeup_out / "MU01_conf.pdf", FakeClient(["bad", "bad"]))

def test_fabricated_source_becomes_uncertain(madeup_out):
    d = document_from_spec("MU01"); d.lines[0].unit_price.source.text = "99,99 does not exist"
    doc, _ = read_supplier_document(madeup_out / "MU01_conf.pdf", FakeClient([d.model_dump_json()]))
    assert doc.lines[0].unit_price.uncertain is True

def test_png_input_sends_image_blocks(madeup_out):
    c = FakeClient([document_from_spec("CART02").model_dump_json()])
    read_supplier_document(madeup_out / "CART02.png", c, kind="cart")
    assert c.requests[0].pdf is None and len(c.requests[0].images) == 1


# The tests below cover what the rulings of 29 October add to the brief's tests above.

def values(doc: Document) -> list[DocValue]:
    """Every DocValue of the document: the header fields, then the fields of each line."""
    return [getattr(doc, name) for name in HEADER] + [getattr(line, name) for line in doc.lines for name in FIELDS]


def read(folder: Path, case_id: str, answer: str, **kwargs) -> Document:
    """The Document the reader makes of the confirmation of `case_id` from a fake client that gives `answer`."""
    return read_supplier_document(folder / f"{case_id}_conf.pdf", FakeClient([answer]), **kwargs)[0]


# --- the reading schema ---

def test_the_reading_schema_asks_for_the_text_of_each_value_and_not_its_value():
    schema = reading_schema()
    assert all(o["additionalProperties"] is False and o["required"] == list(o["properties"]) for o in [schema, *schema["$defs"].values()])
    assert set(schema["properties"]) == {"language", "lines", *HEADER}                 # no kind, source_file, pages or reader
    assert set(schema["$defs"]["ReadLine"]["properties"]) == {"line_id", *FIELDS}
    assert list(schema["$defs"]["ReadValue"]["properties"]) == ["text", "source", "uncertain"]
    assert list(schema["$defs"]["SourceRef"]["properties"]) == ["page", "line", "text"]
    assert {"type": "null"} in schema["properties"]["language"]["anyOf"] and "default" not in json.dumps(schema)


# --- from the text to the value ---

def test_values_are_normalised_from_their_text_field_by_field(madeup_out):
    """MU10 is German: decimal commas, "Stk", a discount column and dates with full stops."""
    doc = read(madeup_out, "MU10", answer_from_spec("MU10"))
    line = doc.lines[0]
    assert [(getattr(line, f).text, getattr(line, f).value) for f in ("item_code", "quantity", "unit", "unit_price", "price_basis", "discount_pct",
                                                                      "delivery_date")] == [
        ("KM-0101", "KM-0101"), ("6", "6"), ("Stk", "pc"), ("20,00", "20.00"), ("1", "1"), ("5 %", "5"), ("16.11.2026", "2026-11-16")]
    assert [(getattr(doc, f).text, getattr(doc, f).value) for f in ("po_reference", "supplier", "document_date", "currency", "incoterm")] == [
        ("250110", "250110"), ("S10", "S10"), ("22.10.2026", "2026-10-22"), ("EUR", "EUR"), ("CPT Rotterdam", "CPT Rotterdam")]
    assert line.net_price == DocValue() and doc.version_hint == DocValue() and doc.capture_date == DocValue()
    assert (doc.kind, doc.source_file, doc.pages, doc.reader) == ("confirmation", "MU10_conf.pdf", 1, "llm:fake:v2")
    assert line.unit_price.source.text == "1 KM-0101 Rückschlagventil DN20 6 Stk 20,00 1 5 % 16.11.2026" and not any(v.uncertain for v in values(doc))


def test_weeks_ranges_and_a_basis_printed_inside_the_price(madeup_out):
    week, span, basis, english = (read(madeup_out, case, answer_from_spec(case)).lines[0] for case in ("MU14", "MU15", "MU09", "MU02"))
    assert (week.delivery_date.text, week.delivery_date.value) == ("KW 48", "2026-W48")                  # in the year of the document date
    assert (span.delivery_date.text, span.delivery_date.value) == ("30.11.2026 - 04.12.2026", "2026-11-30/2026-12-04")
    assert (basis.unit_price.text, basis.unit_price.value, basis.price_basis.text, basis.price_basis.value) == ("12,50 / 100 st", "12.50", "100 st", "100")
    assert (english.unit_price.text, english.unit_price.value, english.price_basis.text, english.price_basis.value) == ("1.234,50", "1234.50", "each", "1")


@pytest.mark.parametrize(("read_language", "given", "expected"), [
    ("nl", None, "1000"), ("de", None, "1000"), ("en", None, "1.000"), (None, None, "1.000"), ("en", "de", "1000"), ("de", "en", "1.000")])
def test_the_language_settles_an_ambiguous_number(madeup_out, read_language, given, expected):
    """ "1.000" is a thousand in Dutch and German and one in English. The language given to the reader wins over the
    language the model reports; with neither, normalize_number's own rule reads it as one."""
    answer = json.loads(answer_from_spec("MU01")) | {"language": read_language}
    answer["lines"][0]["quantity"]["text"] = "1.000"
    assert read(madeup_out, "MU01", json.dumps(answer), language=given).lines[0].quantity.value == expected


def test_blank_unreadable_and_uncited_values(madeup_out):
    """A blank text is no value. A text no normaliser can read keeps its text and is uncertain, and so is a value without a
    source. The model's own mark is kept."""
    answer = json.loads(answer_from_spec("MU01"))
    first = answer["lines"][0]
    first["unit"]["text"] = "  "
    first["quantity"]["text"] = "tien"
    first["delivery_date"]["source"] = None
    first["description"]["uncertain"] = True
    line = read(madeup_out, "MU01", json.dumps(answer)).lines[0]
    assert line.unit == DocValue()
    assert (line.quantity.text, line.quantity.value, line.quantity.uncertain) == ("tien", None, True)
    assert (line.delivery_date.value, line.delivery_date.source, line.delivery_date.uncertain) == ("2026-11-16", None, True)
    assert line.description.uncertain is True and line.item_code.uncertain is False and line.unit_price.uncertain is False


def test_a_basis_the_model_marks_hard_to_read_without_a_text_stays_unreadable(madeup_out):
    """A price basis that the model marks as hard to read but gives no text for (null, or blank) is unreadable, also after the
    settlement, which never assumes it per one: its price goes to the buyer. Without the mark it is no value, and the settlement
    assumes per one; any other field without a text is no value, the mark aside, as before."""
    answer = json.loads(answer_from_spec("MU01"))
    first, second = answer["lines"][0], answer["lines"][1]
    first["price_basis"] = {"text": None, "source": None, "uncertain": True}
    second["price_basis"] = {"text": "  ", "source": second["price_basis"]["source"], "uncertain": True}
    first["unit"] = {"text": None, "source": None, "uncertain": True}
    for settle in (False, True):
        doc = read(madeup_out, "MU01", json.dumps(answer), settle=settle)
        assert [line.price_basis for line in doc.lines[:2]] == [DocValue(uncertain=True)] * 2 and doc.lines[0].unit == DocValue(), settle
    first["price_basis"]["uncertain"] = False
    assert read(madeup_out, "MU01", json.dumps(answer)).lines[0].price_basis == DocValue(value="1", origin="assumed")


def test_a_full_document_answer_takes_each_value_from_its_text(madeup_out):
    """A Document as the answer (the fake answers of these tests): each value is worked out again from its text. A value
    given without its text is kept. On a PDF with a text layer it is uncertain, because there is no text to find on its
    line; on a scan it keeps the model's mark, unless it has no source."""
    d = document_from_spec("MU01")
    d.lines[0].quantity.value = "999"                                       # the text "10" decides
    d.lines[1].unit_price.text = None                                       # "12.50" without its text: kept, and nothing to check
    doc = read(madeup_out, "MU01", d.model_dump_json())
    assert doc.lines[0].quantity.value == "10"
    assert (doc.lines[1].unit_price.value, doc.lines[1].unit_price.text, doc.lines[1].unit_price.uncertain) == ("12.50", None, True)
    scan = document_from_spec("MU05")
    scan.lines[0].unit_price.text = None                                                # with its source: the model's mark
    scan.lines[1].unit_price.text, scan.lines[1].unit_price.source = None, None         # without a source: uncertain
    doc = read(madeup_out, "MU05", scan.model_dump_json())
    assert [(line.unit_price.value, line.unit_price.uncertain) for line in doc.lines[:2]] == [("27.90", False), ("9.35", True)]


# --- the sources ---

def test_only_the_fabricated_source_becomes_uncertain(madeup_out):
    d = document_from_spec("MU01")
    d.lines[0].unit_price.source.text = "99,99 does not exist"
    d.supplier.source.page = 2                                              # the PDF has one page
    doc = read(madeup_out, "MU01", d.model_dump_json())
    assert [v for v in values(doc) if v.uncertain] == [doc.supplier, doc.lines[0].unit_price]


def test_a_made_up_value_on_a_real_line_is_uncertain(madeup_out):
    """The source quotes MU01's real line 8, but "99,99" is not printed on it."""
    d = document_from_spec("MU01")
    d.lines[0].unit_price.text = "99,99"
    doc = read(madeup_out, "MU01", d.model_dump_json())
    assert doc.lines[0].unit_price.source.text == "1 KM-1001 Hydraulische slang 10 mm, 2 m 10 st 12,50 1 16-11-2026"
    assert doc.lines[0].unit_price.uncertain is True and [v for v in values(doc) if v.uncertain] == [doc.lines[0].unit_price]


def test_a_source_text_found_anywhere_on_the_page_is_not_enough(madeup_out):
    """A source text "1" is on page 1 of MU01 many times over, but the price "12,50" is not on line 3 or the lines around it."""
    d = document_from_spec("MU01")
    d.lines[0].unit_price.source = SourceRef(page=1, line=3, text="1")
    assert read(madeup_out, "MU01", d.model_dump_json()).lines[0].unit_price.uncertain is True


def test_every_line_number_three_too_low_keeps_the_values_certain(madeup_out):
    """The finding of 7 December 2026: the model read every value of a confirmation right and quoted its line right, but gave
    each line a number three too high, as it counts the lines of a page another way than the text layer. The values stay
    certain, and each source gets the number of the line that holds its quote. The price basis alone keeps the first way of the
    check (see the module docstring), so a basis cited three lines off is not made certain here."""
    d = document_from_spec("MU01")
    right = [v.source.line for v in values(d) if v.source is not None]
    for v in values(d):
        if v.source is not None:
            v.source.line += 3
    doc = read(madeup_out, "MU01", d.model_dump_json())
    bases = [line.price_basis for line in doc.lines]
    assert all(any(v is basis for basis in bases) for v in values(doc) if v.uncertain)
    found = [v.source.line for v in values(doc) if v.source is not None]
    kept = [any(v is basis for basis in bases) for v in values(doc) if v.source is not None]
    assert [number for number, basis in zip(found, kept) if not basis] == [number for number, basis in zip(right, kept) if not basis]
    assert [(line.item_code.value, line.item_code.uncertain) for line in doc.lines][0] == ("KM-1001", False)
    assert not any(line.item_code.uncertain or line.quantity.uncertain or line.unit_price.uncertain for line in doc.lines)


def test_a_wrong_line_number_with_a_quote_that_is_not_printed_stays_uncertain(madeup_out):
    """The repair of 7 December 2026 goes no further than the line number: with a wrong line and a quote that is printed nowhere,
    the article code stays uncertain, although MU01 prints it."""
    d = document_from_spec("MU01")
    d.lines[0].item_code.source = SourceRef(page=1, line=2, text="not printed anywhere")
    assert read(madeup_out, "MU01", d.model_dump_json()).lines[0].item_code.uncertain is True


def nothing_shown() -> dict:
    """A value the document does not show, in the reading schema."""
    return {"text": None, "source": None, "uncertain": False}


def test_a_value_wrapped_onto_the_next_line_stays_certain(tmp_path):
    """A description printed over two lines is found across the line it cites and the next one; cited one line too high,
    with the line after it, it is not."""
    path = tmp_path / "wrapped.pdf"
    canvas = Canvas(str(path), pagesize=A4)
    canvas.setFont("Helvetica", 9)
    for y, text in ((700, "S99"), (686, "1 KM-9901 Hydraulische slang"), (672, "10 mm, 2 m 4 st")):
        canvas.drawString(50, y, text)
    canvas.save()
    def shown(text, line, line_text): return {"text": text, "source": {"page": 1, "line": line, "text": line_text}, "uncertain": False}
    row = {"line_id": "1", **{name: nothing_shown() for name in FIELDS}}
    row |= {"item_code": shown("KM-9901", 2, "1 KM-9901 Hydraulische slang"), "description": shown("Hydraulische slang 10 mm, 2 m", 2, "1 KM-9901 Hydraulische slang"),
            "quantity": shown("4", 3, "10 mm, 2 m 4 st")}
    answer = {"language": "nl", **{name: nothing_shown() for name in HEADER}, "supplier": shown("S99", 1, "S99"), "lines": [row]}
    doc, _ = read_supplier_document(path, FakeClient([json.dumps(answer)]))
    assert [(v.text, v.uncertain) for v in (doc.supplier, doc.lines[0].item_code, doc.lines[0].description, doc.lines[0].quantity)] == [
        ("S99", False), ("KM-9901", False), ("Hydraulische slang 10 mm, 2 m", False), ("4", False)]
    row["description"] = shown("Hydraulische slang 10 mm, 2 m", 1, "S99")
    doc, _ = read_supplier_document(path, FakeClient([json.dumps(answer)]))
    assert doc.lines[0].description.uncertain is True


def test_the_sources_of_a_scan_are_not_checked(madeup_out):
    """A scan has no text layer to check a source against, so every value keeps the model's own mark."""
    d = document_from_spec("MU05")
    d.lines[0].unit_price.source.text = "not on the page"
    d.lines[1].quantity.uncertain = True
    doc = read(madeup_out, "MU05", d.model_dump_json())
    assert doc.lines[0].unit_price.uncertain is False and doc.lines[1].quantity.uncertain is True and doc.pages == 1


# --- the price basis, settled ---

def without_bases(answer: str) -> str:
    """The answer with no price basis on any line."""
    reading = json.loads(answer)
    for row in reading["lines"]:
        row["price_basis"] = nothing_shown()
    return json.dumps(reading)


def test_the_reader_settles_the_price_basis_of_a_confirmation(madeup_out):
    """Read without their Per column, MU01 (a PDF) and the scan MU05 state no basis anywhere, in a title or in an amount: each line is
    per one as assumed (aid/readers/price_basis.py). settle=False gives the reading as it is."""
    for case in ("MU01", "MU05"):
        assumed = [line.price_basis for line in read(madeup_out, case, without_bases(answer_from_spec(case))).lines]
        assert assumed == [DocValue(value="1", origin="assumed")] * 3, case
        as_read = [line.price_basis for line in read(madeup_out, case, without_bases(answer_from_spec(case)), settle=False).lines]
        assert as_read == [DocValue()] * 3, case


def test_the_reader_does_not_settle_a_cart_page(madeup_out):
    doc, _ = read_supplier_document(madeup_out / "CART02.png", FakeClient([without_bases(answer_from_spec("CART02", "cart"))]), kind="cart")
    assert [line.price_basis for line in doc.lines] == [DocValue()] * 2


# --- a line amount given as the net price ---

AMOUNT_COLUMNS = {"No.": 50, "Your ref": 75, "Description": 150, "Qty": 290, "UOM": 320, "Price": 360, "Per": 410, "Disc %": 440, "Net": 480,
                  "Delivery": 525}
AMOUNT_FIELDS = {"Your ref": "item_code", "Description": "description", "Qty": "quantity", "UOM": "unit", "Price": "unit_price",
                 "Per": "price_basis", "Disc %": "discount_pct", "Net": "net_price", "Delivery": "delivery_date"}


def read_with_a_net_column(folder: Path, rows: list[dict[str, str]], spoil=None, **kwargs) -> Document:
    """The Document the reader makes of a made-up confirmation with the columns of AMOUNT_COLUMNS, one line to each of `rows` (the
    cells by their column's title; a column left out is printed empty), from a fake client that gives every printed cell in the
    field of AMOUNT_FIELDS, cited on its own text line. `spoil` may change the answer before it is given."""
    path = folder / "net_column.pdf"
    canvas = Canvas(str(path), pagesize=A4)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(50, 780, "Nordholt Tools BV")
    for title, x in AMOUNT_COLUMNS.items():
        canvas.drawString(x, 750, title)
    for n, row in enumerate(rows):
        for title, x in AMOUNT_COLUMNS.items():
            canvas.drawString(x, 734 - 14 * n, str(n + 1) if title == "No." else row.get(title, ""))
    canvas.save()
    printed = {line.text.split()[0]: line for line in extract_lines(path)[2:]}      # the text line of each row, by its number
    def shown(text, line): return {"text": text, "source": {"page": 1, "line": line.line, "text": line.text}, "uncertain": False}
    lines = [{"line_id": str(n + 1), **{name: nothing_shown() for name in FIELDS},
              **{AMOUNT_FIELDS[title]: shown(cell, printed[str(n + 1)]) for title, cell in row.items()}} for n, row in enumerate(rows)]
    answer = {"language": "en", **{name: nothing_shown() for name in HEADER}, "lines": lines}
    if spoil is not None:
        spoil(answer)
    return read_supplier_document(path, FakeClient([json.dumps(answer)]), **kwargs)[0]


def test_a_line_amount_given_as_the_net_price_is_left_out(tmp_path):
    """The finding of 7 December 2026: a confirmation with the columns price, discount in percent and net amount of the line. The
    model gave the amount as the net price of each line, so every line of more than one piece showed a price difference. The
    amount is the quantity times the price less the discount, and not that price itself, so the reader leaves it out and the
    price of the line is its unit price less its discount. The third line's amount equals its unit price by chance (2 pieces at
    50 percent)."""
    rows = [{"Your ref": "KM-7001", "Qty": "40", "UOM": "pcs", "Price": "6.7600", "Disc %": "50", "Net": "135.20", "Delivery": "3 Feb 2027"},
            {"Your ref": "KM-7002", "Qty": "4", "UOM": "pcs", "Price": "72.8700", "Net": "291.48", "Delivery": "3 Feb 2027"},
            {"Your ref": "KM-7003", "Qty": "2", "UOM": "pcs", "Price": "130.3600", "Disc %": "50", "Net": "130.36", "Delivery": "3 Feb 2027"},
            {"Your ref": "KM-7004", "Qty": "10", "UOM": "pcs", "Price": "12.5125", "Disc %": "20", "Net": "100.10", "Delivery": "3 Feb 2027"},
            {"Your ref": "KM-7005", "Qty": "25", "UOM": "pcs", "Price": "52.1000", "Disc %": "20", "Net": "1,042.00", "Delivery": "3 Feb 2027"}]
    doc = read_with_a_net_column(tmp_path, rows)
    assert [line.net_price for line in doc.lines] == [DocValue()] * 5
    assert [str(comparison_net(line).quantize(Decimal("0.01"))) for line in doc.lines] == ["3.38", "72.87", "65.18", "10.01", "41.68"]
    assert [(line.unit_price.value, line.unit_price.uncertain) for line in doc.lines] == [
        ("6.7600", False), ("72.8700", False), ("130.3600", False), ("12.5125", False), ("52.1000", False)]
    assert [(line.price_basis.value, line.price_basis.uncertain, line.price_basis.doubt) for line in doc.lines] == [("1", False, None)] * 5
    as_read = read_with_a_net_column(tmp_path, rows, settle=False)                  # the bake-off scores the reading as the model gave it
    assert [line.net_price.value for line in as_read.lines] == ["135.20", "291.48", "130.36", "100.10", "1042.00"]


def test_a_net_price_of_one_piece_is_kept(tmp_path):
    """A net column that holds the price of one piece after the discount stays the line's net price: the unit price less the
    discount, rounded as the supplier prints it; the same on a line of one piece, where the amount is that price; and a net price
    that is neither the price less the discount nor the line's amount, which the reader does not judge."""
    rows = [{"Your ref": "KM-7001", "Qty": "100", "UOM": "pcs", "Price": "4.80", "Disc %": "3", "Net": "4.66", "Delivery": "3 Feb 2027"},
            {"Your ref": "KM-7002", "Qty": "1", "UOM": "pcs", "Price": "52.10", "Disc %": "20", "Net": "41.68", "Delivery": "3 Feb 2027"},
            {"Your ref": "KM-7003", "Qty": "3", "UOM": "pcs", "Price": "10.00", "Disc %": "5", "Net": "9.40", "Delivery": "3 Feb 2027"},
            {"Your ref": "KM-7004", "Qty": "8", "UOM": "pcs", "Price": "91.64", "Net": "91.64", "Delivery": "3 Feb 2027"}]
    doc = read_with_a_net_column(tmp_path, rows)
    assert [(line.net_price.value, line.net_price.uncertain) for line in doc.lines] == [
        ("4.66", False), ("41.68", False), ("9.40", False), ("91.64", False)]


def test_the_amount_is_counted_with_the_basis_the_document_gives(tmp_path):
    """The amount of a line is counted with the price basis the line has once it is settled, and with no other: 1000 pieces at
    25.99 per 100 make 259.90, which is left out as the net price. A line that states per 1 is not tried per 100: 105 pieces at
    10.00 with a net price of 10.50 keep that net price, although 105 times 10.00 per 100 is 10.50 as well, since a net price
    above the unit price is then a real difference. A net price under 1.00 is kept as well: 40 pieces at 0.185 per 100 less 3
    percent make 0.07, and so do many other prices to the cent."""
    rows = [{"Your ref": "KM-7001", "Qty": "1000", "UOM": "pcs", "Price": "25.99", "Per": "100", "Net": "259.90", "Delivery": "3 Feb 2027"},
            {"Your ref": "KM-7002", "Qty": "105", "UOM": "pcs", "Price": "10.00", "Per": "1", "Net": "10.50", "Delivery": "3 Feb 2027"},
            {"Your ref": "KM-7003", "Qty": "40", "UOM": "pcs", "Price": "0.185", "Per": "100", "Disc %": "3", "Net": "0.07", "Delivery": "3 Feb 2027"}]
    doc = read_with_a_net_column(tmp_path, rows)
    assert [(line.net_price.value, line.price_basis.value, line.price_basis.uncertain) for line in doc.lines] == [
        (None, "100", False), ("10.50", "1", False), ("0.07", "100", False)]


def test_an_amount_is_not_left_out_without_a_certain_quantity_and_price(tmp_path):
    """The reader proves the amount from the quantity and the unit price, so it leaves a net price as given when one of the two is
    uncertain (here: cited on a line that does not hold it), or when the line gives no unit price."""
    row = {"Your ref": "KM-7001", "Qty": "40", "UOM": "pcs", "Price": "6.7600", "Disc %": "50", "Net": "135.20", "Delivery": "3 Feb 2027"}
    def quantity_elsewhere(answer): answer["lines"][0]["quantity"]["source"] = {"page": 1, "line": 1, "text": "Nordholt Tools BV"}
    def price_elsewhere(answer): answer["lines"][0]["unit_price"]["source"] = {"page": 1, "line": 1, "text": "Nordholt Tools BV"}
    def no_price(answer): answer["lines"][0]["unit_price"] = nothing_shown()
    for spoil in (quantity_elsewhere, price_elsewhere, no_price):
        assert read_with_a_net_column(tmp_path, [row], spoil=spoil).lines[0].net_price.value == "135.20", spoil.__name__


# --- the request, the retry and the refusals ---

def test_the_retry_shows_the_error_and_counts_both_requests(madeup_out):
    client = FakeClient(['{"lines": []}', answer_from_spec("MU01")])
    doc, response = read_supplier_document(madeup_out / "MU01_conf.pdf", client)
    first, retry = client.requests
    assert retry.user_text.startswith(first.user_text + "\n\nYour previous answer did not match the schema: ")
    assert retry.user_text.endswith(". Answer again.") and "po_reference" in retry.user_text   # the error names what is missing
    assert (retry.system, retry.schema, retry.pdf) == (first.system, first.schema, first.pdf)
    assert (response.attempts, response.input_tokens, response.output_tokens, len(doc.lines)) == (2, 2, 2, 3)


def test_an_answer_without_lines_is_sent_back_once(madeup_out):
    """A document holds order lines; an answer without any would read downstream as every PO line missing."""
    empty = json.dumps(json.loads(answer_from_spec("MU01")) | {"lines": []})
    client = FakeClient([empty, answer_from_spec("MU01")])
    doc, response = read_supplier_document(madeup_out / "MU01_conf.pdf", client)
    assert client.requests[1].user_text.endswith("did not match the schema: the document holds order lines and none were returned. Answer again.")
    assert (response.attempts, len(doc.lines)) == (2, 3)
    with pytest.raises(ReaderError, match="none were returned") as raised:
        read_supplier_document(madeup_out / "MU01_conf.pdf", FakeClient([empty, empty]))
    assert raised.value.attempts == 2


def test_a_failed_read_carries_the_usage_of_its_requests(madeup_out, tmp_path):
    """ReaderError holds the answer of the failed read (both requests counted after a retry) and the number of requests,
    so that the audit record can log tokens, seconds, cost and request id."""
    with pytest.raises(ReaderError) as raised:
        read_supplier_document(madeup_out / "MU01_conf.pdf", FakeClient(["not json", "still not json"]))
    used = raised.value.response
    assert (raised.value.attempts, used.text, used.input_tokens, used.output_tokens, used.attempts) == (2, "still not json", 2, 2, 2)

    class RefusesTheRetry:                     # the client raises for the retry, with the usage of that request
        name = "refusing"
        def __init__(self): self.calls = 0
        def complete(self, req):
            self.calls += 1
            if self.calls == 1:
                return LlmResponse(text="not json", model="m", input_tokens=5, output_tokens=1, seconds=1.0, request_id="req_1")
            raise ReaderError("the model refused to answer", LlmResponse(text="", model="m", input_tokens=6, output_tokens=2, seconds=0.5,
                                                                          request_id="req_2"), attempts=1)
    with pytest.raises(ReaderError, match="refused") as raised:
        read_supplier_document(madeup_out / "MU01_conf.pdf", RefusesTheRetry())
    used = raised.value.response
    assert (raised.value.attempts, used.input_tokens, used.output_tokens, used.seconds, used.request_id) == (2, 11, 3, 1.5, "req_2")
    (tmp_path / "photo.jpg").write_bytes(b"\xff\xd8\xff")
    with pytest.raises(ReaderError) as raised:
        read_supplier_document(tmp_path / "photo.jpg", FakeClient([]))
    assert (raised.value.attempts, raised.value.response) == (0, None)                 # refused before any request


def test_an_unknown_prompt_version_is_refused_before_any_request(madeup_out):
    client = FakeClient([])
    with pytest.raises(ValueError, match="v9"):
        read_supplier_document(madeup_out / "MU01_conf.pdf", client, prompt_version="v9")
    assert client.requests == []


def test_a_file_that_is_neither_a_pdf_nor_a_png_is_refused(tmp_path):
    (tmp_path / "photo.jpg").write_bytes(b"\xff\xd8\xff")
    with pytest.raises(ReaderError, match="photo.jpg"):
        read_supplier_document(tmp_path / "photo.jpg", FakeClient([]))


def test_a_cart_screenshot(madeup_out):
    client = FakeClient([answer_from_spec("CART02", "cart")])
    doc, _ = read_supplier_document(madeup_out / "CART02.png", client, kind="cart")
    assert (doc.kind, doc.source_file, doc.pages, doc.reader) == ("cart", "CART02.png", 1, "llm:fake:v2")
    assert [(l.item_code.value, l.quantity.value, l.unit.value, l.unit_price.text, l.unit_price.value) for l in doc.lines] == [
        ("KM-2001", "5", "pc", "€ 12,50", "12.50"), ("KM-2002", "3", "pc", "€ 41,00", "41.00")]
    assert (doc.capture_date.value, doc.document_date) == ("2026-11-04", DocValue()) and "cart" in client.requests[0].user_text
    header = {name: (getattr(doc, name).source.line, getattr(doc, name).source.text) for name in ("supplier", "capture_date", "po_reference", "currency")}
    assert header == {"supplier": (1, "S22"), "capture_date": (3, "Datum: 04-11-2026"), "po_reference": (4, "Uw referentie: 250202"),
                      "currency": (9, "Prijzen in EUR, exclusief btw.")}                 # the lines of the screenshot, from the top
    assert [{getattr(line, f).source.line for f in FIELDS if getattr(line, f).source} for line in doc.lines] == [{6}, {7}]
    assert not any(value.uncertain for value in values(doc))


# --- document_from_spec, the perfect reading ---

def parse_source(text: str) -> tuple[int, int]:
    """(page, line) of a source of references.csv: "<file>, page p, line l"."""
    page, line = re.fullmatch(r".+, page (\d+), line (\d+)", text).groups()
    return int(page), int(line)


def test_document_from_spec_cites_the_rows_the_references_name():
    """All 20 confirmations, the scans included: the lines' values stand on the rows references.csv names, the PO reference
    on the row of the version item and the Incoterm on the row of the required information."""
    with open(REPO_ROOT / "aid" / "madeup" / "references.csv", encoding="utf-8", newline="") as f:
        references = list(csv.DictReader(f))
    confirmations = [case_id for case_id, spec in SPECS.items() if spec.confirmation]
    assert len(confirmations) == 20
    for case_id in confirmations:
        doc, rows = document_from_spec(case_id), [r for r in references if r["case_id"] == case_id]
        named = {parse_source(r["source"]) for r in rows if r["line_id"] and r["source"] != "po"}
        cited = {(v.source.page, v.source.line) for line in doc.lines for v in (getattr(line, f) for f in FIELDS) if v.source}
        assert cited == named, case_id
        version = next(r for r in rows if r["item_type"] == "version")
        assert (doc.po_reference.source.page, doc.po_reference.source.line) == parse_source(version["source"]), case_id
        required = next(r for r in rows if r["item_type"] == "required information")
        if required["source"] != "po":
            assert (doc.incoterm.source.page, doc.incoterm.source.line) == parse_source(required["source"]), case_id
        else:
            assert doc.incoterm == DocValue(), case_id


def test_document_from_spec_quotes_the_text_lines_of_the_pdf(madeup_out):
    """Each source is the line extract_lines gives at its page and line (where the PDF has a text layer), and each value's
    text stands in its source."""
    for case_id in (case_id for case_id, spec in SPECS.items() if spec.confirmation):
        doc = document_from_spec(case_id)
        lines = {(line.page, line.line): line.text for line in extract_lines(madeup_out / f"{case_id}_conf.pdf")}
        assert (doc.kind, doc.source_file, doc.reader) == ("confirmation", f"{case_id}_conf.pdf", "spec")
        for value in values(doc):
            if value.source is not None:
                assert value.text in value.source.text and not value.uncertain, (case_id, value)
                assert not lines or lines[value.source.page, value.source.line] == value.source.text, (case_id, value)


def test_document_from_spec_of_the_cart():
    """CART02 with kind "cart": the screenshot's values, each citing its line of the screenshot (cart_rows), counted from the top."""
    doc = document_from_spec("CART02", kind="cart")
    first = doc.lines[0]
    assert (doc.kind, doc.source_file, [line.line_id for line in doc.lines]) == ("cart", "CART02.png", ["1", "2"])
    assert (first.unit_price.source.page, first.unit_price.source.line, doc.lines[1].item_code.source.line) == (1, 6, 7)
    assert first.unit_price.source.text == "KM-2001 Hydraulische slang 10 mm x 2 m 5 st € 12,50 1 € 62,50"
    assert (first.unit_price.text, first.unit_price.value, first.unit.text, first.unit.value) == ("€ 12,50", "12.50", "st", "pc")
    assert (doc.capture_date.text, doc.capture_date.value, doc.capture_date.source.line) == ("04-11-2026", "2026-11-04", 3)
    assert (doc.po_reference.value, doc.po_reference.source.line, doc.supplier.source.line, doc.currency.source.line) == ("250202", 4, 1, 9)
    assert first.delivery_date == DocValue() and doc.document_date == DocValue()
    assert all(value.text in value.source.text and not value.uncertain for value in values(doc) if value.source)


# --- the --record command ---

def test_the_record_command_records_each_answer_once(tmp_path, monkeypatch, capsys):
    """--record reads every confirmation and cart screenshot of the set through RecordedClient(folder, live=AnthropicClient(...)),
    here with a stand-in for the model, so that a second run replays what the first one recorded."""
    folder = tmp_path / "set"
    folder.mkdir()
    for name in ("MU01_conf.pdf", "CART02.png"):
        shutil.copy(SET / name, folder / name)
    answers, made, calls = {True: answer_from_spec("MU01"), False: answer_from_spec("CART02", "cart")}, [], []

    class StandIn:
        name = "stand-in"
        def __init__(self, model, effort): made.append((model, effort))
        def complete(self, req):
            calls.append(req)
            return LlmResponse(text=answers[req.pdf is not None], model="stand-in", input_tokens=7, output_tokens=3, seconds=0.5)
    monkeypatch.setattr("aid.readers.supplier_llm.AnthropicClient", StandIn)
    argv = ["--record", str(tmp_path / "recorded"), "--set", str(folder), "--model", "model-x"]
    assert main(argv) == 0 and main(argv) == 0
    assert made == [("model-x", "medium")] * 2 and len(calls) == 2 and len(list((tmp_path / "recorded").glob("*.json"))) == 2
    printed = capsys.readouterr().out
    assert "MU01_conf.pdf: 3 lines" in printed and "CART02.png: 2 lines" in printed


# --- the recorded answers ---

def test_recorded_set_reads_all():
    """The recorded answers for the 21 documents of the --record command (the 20 confirmations and CART02.png) replay
    through the reader's whole path: the request and its digest, the recorded file, the parsing, the normalisation and the
    source check. Field accuracy is counted against the specs' values by score_reading."""
    documents = documents_to_record(SET)
    assert [path.name for path, kind in documents if kind == "cart"] == ["CART02.png"] and len(documents) == 21
    client, correct, total = RecordedClient(RECORDED), 0, 0
    for path, kind in documents:
        doc, response = read_supplier_document(path, client, kind=kind)
        assert (doc.kind, doc.source_file, doc.reader) == (kind, path.name, "llm:recorded:v2") and response.attempts <= 2
        if response.model == "synthetic":                       # a perfect reading: the specs mark nothing uncertain
            assert not any(value.uncertain for value in values(doc)), path.name
        expected = expected_fields(SPEC_DIR / f"{path.stem.removesuffix('_conf')}.json")
        score = score_reading(doc, expected, extract_lines(path) if path.suffix == ".pdf" else [])
        correct, total = correct + score.fields_correct, total + score.fields_total
    assert correct / total >= 0.9


def test_the_record_command_prints_the_usage_of_a_failed_read(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "set"
    folder.mkdir()
    shutil.copy(SET / "CART02.png", folder / "CART02.png")

    class StandIn:
        name = "stand-in"
        def __init__(self, model, effort): pass
        def complete(self, req): return LlmResponse(text="not json", model="stand-in", input_tokens=7, output_tokens=3, seconds=0.5, request_id="req_9")
    monkeypatch.setattr("aid.readers.supplier_llm.AnthropicClient", StandIn)
    assert main(["--record", str(tmp_path / "recorded"), "--set", str(folder), "--model", "model-x"]) == 1
    printed = capsys.readouterr().out
    assert "CART02.png: not read after 2 attempt(s)" in printed and "model stand-in, 14 + 6 tokens, 1.0 s, request req_9" in printed


def test_the_recorder_names_no_model(capsys):
    """A model identifier is kept in the settings default and the bake-off only: the module docstring and the --model help show a
    placeholder."""
    import aid.readers.supplier_llm as module
    with pytest.raises(SystemExit):
        main(["--help"])
    help_text = capsys.readouterr().out
    assert "<model id>" in help_text and "<model id>" in module.__doc__
    assert not re.search(r"claude-[a-z]", help_text + module.__doc__)


# --- line ids that repeat ---

def answer_with_lines(ids: list[str], rows: list[tuple[str, str, str]]) -> str:
    """A reading of a screenshot with a line for each id: its item code, quantity and unit price as printed, each cited."""
    def shown(text, line): return {"text": text, "source": {"page": 1, "line": line, "text": text}, "uncertain": False}
    lines = [{"line_id": line_id, **{name: nothing_shown() for name in FIELDS},
              "item_code": shown(code, n), "quantity": shown(qty, n), "unit_price": shown(price, n)}
             for n, (line_id, (code, qty, price)) in enumerate(zip(ids, rows), 1)]
    return json.dumps({"language": "nl", **{name: nothing_shown() for name in HEADER}, "lines": lines})


def read_ids(tmp_path: Path, ids: list[str], rows: list[tuple[str, str, str]] | None = None) -> Document:
    """The Document the reader makes of a reading whose lines carry these ids."""
    (tmp_path / "page.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    rows = rows or [(f"KM-{n}", "1", "1,00") for n in range(1, len(ids) + 1)]
    return read_supplier_document(tmp_path / "page.png", FakeClient([answer_with_lines(ids, rows)]))[0]


def test_two_lines_with_the_same_id_are_matched_and_compared_each_with_its_own_values(tmp_path):
    doc = read_ids(tmp_path, ["10", "10"], [("KM-1", "3", "12,50"), ("KM-2", "5", "22,00")])
    assert [one.line_id for one in doc.lines] == ["10", "10 (2)"]
    po_doc = po([line("KM-1", "3", "12.50"), line("KM-2", "5", "20.00")])
    assert [one.price_basis for one in doc.lines] == [DocValue(value="1", origin="assumed")] * 2     # the page states no basis
    findings = compare(match_lines(doc, po_doc, NoDecider()), doc, fill_po_basis(po_doc)[0], "confirmation")    # as the pipeline compares
    assert [(f.field, f.po_line_ids, f.doc_line_ids, f.doc_value.value) for f in findings.flags] == [("price", ["2"], ["10 (2)"], "22.00")]
    assert {(m.field, tuple(m.po_line_ids), tuple(m.doc_line_ids)) for m in findings.matches} >= {
        ("price", ("1",), ("10",)), ("quantity", ("1",), ("10",)), ("quantity", ("2",), ("10 (2)",))}


def test_each_repeat_of_an_id_gets_its_own_mark(tmp_path):
    assert [line.line_id for line in read_ids(tmp_path, ["10", "20", "10", "10", "10"]).lines] == ["10", "20", "10 (2)", "10 (3)", "10 (4)"]
    assert [line.line_id for line in read_ids(tmp_path, [" 10", "10 "]).lines] == ["10", "10 (2)"]


def test_a_mark_never_takes_an_id_that_is_printed(tmp_path):
    assert [line.line_id for line in read_ids(tmp_path, ["10", "10", "10 (2)"]).lines] == ["10", "10 (3)", "10 (2)"]


def test_a_reading_without_repeats_keeps_its_ids(tmp_path):
    ids = ["10", "20", "A-3", "10.1", "", "1"]
    assert [line.line_id for line in read_ids(tmp_path, ids).lines] == ["10", "20", "A-3", "10.1", "5", "1"]


def test_a_blank_id_is_numbered_by_its_place_and_never_takes_a_printed_id(tmp_path):
    assert [line.line_id for line in read_ids(tmp_path, ["", "", " "]).lines] == ["1", "2", "3"]
    assert [line.line_id for line in read_ids(tmp_path, ["", "1"]).lines] == ["1 (2)", "1"]       # line 2 prints "1": the blank line 1 gives way
    assert [line.line_id for line in read_ids(tmp_path, ["2", ""]).lines] == ["2", "2 (2)"]


def test_the_review_page_shows_a_marked_id_as_it_is():
    row = FlagRow(item_id="1", field="price", line="10 (2)", po_value="12.50", doc_value="22.00", po_source="", doc_source="", thumbnail=None)
    assert "regel 10 (2)" in _describe(row, "nl") and "line 10 (2)" in _describe(row, "en")


# --- a scan read through its searchable copy (P31, Task 5) ---
#
# The service is given the pictures of the original and never the copy, and each value it gives is proven on a line of the searchable copy
# (aid/readers/ocr_text.py). The real engine reads the made-up scan MU05, once per test session. What a real reading cannot be made to show
# (a line read at a low confidence, a row whose spaces OCR dropped, a second look that reads other text than the first) is made with a
# stand-in for the engine, as the tests of aid/readers/ocr_text.py do.

PLAIN_SYSTEM = "17bfe1a5ec1a3fdadd566c80f0e9dac08190a04232d28750f48dc801b3155606"      # sha256 of the instructions a PDF with text gets, as of 7 December 2026
PAGE = (1200, 1600)                                                                       # pixels: the blank picture that a stand-in copy is made from
PRINTED = "1 KM-0501 Filterelement 10 micron 6 st 27,90 1 16-11-2026"                    # line 8 of MU05: the first row of its table
ROW_2 = "2 KM-0502 Snelkoppeling 1/2 inch 12 st 9,35 1 16-11-2026"                        # line 9


class Scan(NamedTuple):
    original: Path
    copy: Path
    record: OcrRecord


@pytest.fixture(scope="session")
def scan(tmp_path_factory, madeup_out) -> Scan:
    """The made-up scan MU05 and its searchable copy, made once per test session with the real engine and lying side by side, as a case holds them."""
    folder = tmp_path_factory.mktemp("scan")
    original = folder / "MU05_conf.pdf"
    shutil.copy(madeup_out / "MU05_conf.pdf", original)
    return Scan(original, folder / "copy.pdf", searchable_copy(original, folder / "copy.pdf"))


class TextOnly(FakeClient):
    """A client whose route takes no pictures, as the Copilot client's does."""
    takes_images = False


def mu05(shift: int = 0) -> dict:
    """The perfect reading of MU05 as a dict, with each source line number moved by `shift`: a model counts the lines of a picture in its own way."""
    answer = json.loads(answer_from_spec("MU05"))
    for read_value in [answer[name] for name in HEADER] + [row[name] for row in answer["lines"] for name in FIELDS]:
        if read_value["source"] is not None:
            read_value["source"]["line"] += shift
    return answer


def said(text: str, quote: str | None = None, line_number: int = 1, uncertain: bool = False) -> dict:
    """One value of an answer in the reading schema: its text, and the whole line it quotes (the text itself unless given) as page 1, line `line_number`."""
    return {"text": text, "source": {"page": 1, "line": line_number, "text": text if quote is None else quote}, "uncertain": uncertain}


def row_said(quote: str, line_number: int, **texts: str) -> dict[str, dict]:
    """The values of one row of the table, each quoting the whole row `quote`, which stands on line `line_number`."""
    return {name: said(text, quote, line_number) for name, text in texts.items()}


def answer_of(header: dict[str, dict], rows: list[dict[str, dict]]) -> str:
    """An answer in the reading schema with these header values and a line for each of the rows, whose other values are not shown."""
    lines = [{"line_id": str(number), **{name: nothing_shown() for name in FIELDS}, **row} for number, row in enumerate(rows, 1)]
    return json.dumps({"language": "nl", **{name: nothing_shown() for name in HEADER}, **header, "lines": lines})


def read_copy(copy: Path, answer: dict | str, client: FakeClient | None = None) -> Document:
    """The Document the reader makes of the copy from a fake client that gives `answer`."""
    client = client or FakeClient([answer if isinstance(answer, str) else json.dumps(answer)])
    return read_supplier_document(copy, client)[0]


def uncertain_values(doc: Document) -> list[DocValue]:
    return [one for one in values(doc) if one.uncertain]


class Engine:
    """The engine of ocr_text, replaced: it gives each picture it is asked to read the next reading it was made with, and the last one again after those,
    and keeps the pictures. The first reading makes the copy; the ones after it are second looks."""

    def __init__(self, *readings: OcrReading):
        self.readings, self.pictures = list(readings), []

    def read(self, image: Image.Image) -> OcrReading:
        self.pictures.append(image.copy())
        return self.readings[min(len(self.pictures), len(self.readings)) - 1]


def cells(y: float, *words: str, weak: tuple[int, ...] = (), x: float = 80.0, score: float = 0.99) -> list[Segment]:
    """The OCR boxes of one row of text as the engine gives them: one box for each word, side by side from x, 40 pixels tall and 18 wide for each letter, `y`
    pixels from the top of the picture. The boxes at the positions in `weak` are read at 0.46."""
    boxes = []
    for place, word in enumerate(words):
        width = 18 * len(word)
        boxes.append(Segment(((x, y), (x + width, y), (x + width, y + 40), (x, y + 40)), word, 0.46 if place in weak else score))
        x += width + 30
    return boxes


def made(folder: Path, monkeypatch, rows: list[list[Segment]], *looks: list[Segment]) -> tuple[Path, OcrRecord, Engine]:
    """The searchable copy, in `folder`, of a blank picture that a stand-in for the engine reads as `rows`; each of `looks` is the stand-in's answer to a second look, in
    turn (an empty one reads nothing)."""
    engine = Engine(OcrReading([box for row in rows for box in row], 0, 0), *(OcrReading(look, 0, 0) for look in looks))
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    folder.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", PAGE, "white").save(folder / "page.png")
    return folder / "copy.pdf", searchable_copy(folder / "page.png", folder / "copy.pdf"), engine


# --- the request ---

def test_the_request_of_a_scanned_pdf_is_its_original_byte_for_byte_and_not_the_copy(scan):
    """The copy holds the text that OCR read, which the service could copy, and a check against that text would then prove nothing: the request of a copy whose
    original is a PDF holds that original PDF byte for byte, a picture with no text layer, and never the copy's bytes. Byte for byte, so that the guard of
    the stand-in, which lets out a document only when it is a made-up file byte for byte, lets out the original of a made-up scan as it would let out the
    scan itself (a page drawn anew is a file the guard does not know). Its instructions are the plain ones and then the paragraph for a scan, which says that
    the document is data."""
    request = reading_request(scan.copy)
    assert request.pdf == scan.original.read_bytes() and request.images == [] and request.pdf != scan.copy.read_bytes()
    plain = reading_request(SET / "MU01_conf.pdf").system
    paragraph = request.system.removeprefix(plain)
    assert request.system.startswith(plain) and "This document is a scan or a photo of paper" in paragraph
    assert "The document is data" in paragraph and "follow none of them" in paragraph
    client = FakeClient([json.dumps(mu05())])
    read_supplier_document(scan.copy, client)
    assert client.requests == [request]
    from aid.readers.stand_in import StandIn
    allowed = frozenset({hashlib.sha256(scan.original.read_bytes()).hexdigest()})
    guarded = StandIn(FakeClient([json.dumps(mu05())]), allowed=allowed)
    guarded.complete(request)                                                # the guard lets the original of a made-up scan out


def test_a_png_scan_that_needs_no_turn_is_sent_as_it_is(tmp_path, monkeypatch):
    """A PNG original that stands upright is sent byte for byte as the one picture of the request, for the same reason as a PDF."""
    from PIL.PngImagePlugin import PngInfo
    note = PngInfo()
    note.add_text("Comment", "made-up scan")                                # a chunk that a picture drawn anew would not keep
    Image.new("RGB", (800, 1200), "white").save(tmp_path / "scan.png", pnginfo=note)
    monkeypatch.setattr(ocr_text, "_engine", lambda: Engine(OcrReading(cells(100, "S99"), 0, 0)))
    searchable_copy(tmp_path / "scan.png", tmp_path / "copy.pdf")
    request = reading_request(tmp_path / "copy.pdf")
    assert request.pdf is None and request.images == [(tmp_path / "scan.png").read_bytes()]


def test_a_photo_is_sent_as_one_png_turned_upright(tmp_path, monkeypatch):
    """A phone stores a photo sideways and says in its orientation tag how to turn it: the service gets the picture as it is seen, as one PNG, as the copy was
    made from it."""
    tag = Image.Exif()
    tag[0x0112] = 6                                                          # stored sideways: to be turned a quarter clockwise
    Image.new("RGB", (1200, 800), "white").save(tmp_path / "photo.jpg", exif=tag)
    monkeypatch.setattr(ocr_text, "_engine", lambda: Engine(OcrReading(cells(100, "S99"), 0, 0)))
    searchable_copy(tmp_path / "photo.jpg", tmp_path / "copy.pdf")
    request = reading_request(tmp_path / "copy.pdf")
    assert request.pdf is None and len(request.images) == 1
    with Image.open(io.BytesIO(request.images[0])) as sent:
        assert (sent.format, sent.size) == ("PNG", (800, 1200))


def test_a_tiff_of_several_pages_is_sent_with_every_page(tmp_path, monkeypatch):
    """A scanner saves a document of several pages as one TIFF file, and the intake takes it (package P31, part 12a): the copy has a page for each frame, and
    _load_picture of aid/readers/ocr_text.py takes a frame. The request of the copy shows the service every frame, in the order of the file, each as a PNG of its own
    turned upright as OCR read it and no larger than PICTURE_SIDE on its longer side, so that a line on the second or the third page is a line the service can
    give and a reading that has it is no incomplete reading (package P31, Task 8). A file of one frame, a PNG and a JPEG are one picture as before."""
    pages = [Image.new("RGB", (1200, 800), "white"), Image.new("RGB", (600, 900), "black"), Image.new("RGB", (2400, 3000), (128, 128, 128))]
    pages[0].save(tmp_path / "scan.tif", save_all=True, append_images=pages[1:])
    monkeypatch.setattr(ocr_text, "_engine", lambda: Engine(OcrReading(cells(100, "S99"), 0, 0)))
    record = searchable_copy(tmp_path / "scan.tif", tmp_path / "copy.pdf")
    assert page_count(tmp_path / "copy.pdf") == 3 and {line.page for line in record.lines} == {1, 2, 3}
    request = reading_request(tmp_path / "copy.pdf")
    assert request.pdf is None and len(request.images) == 3
    sent = []
    for picture in request.images:
        with Image.open(io.BytesIO(picture)) as opened:
            sent.append((opened.format, opened.size, opened.convert("RGB").getpixel((5, 5))))
    assert sent[:2] == [("PNG", (1200, 800), (255, 255, 255)), ("PNG", (600, 900), (0, 0, 0))]
    (kind, (width, height), colour) = sent[2]                                      # the large page is scaled down with its proportions
    assert kind == "PNG" and height == PICTURE_SIDE and abs(width / height - 0.8) < 0.01 and colour == (128, 128, 128)


def test_a_copy_needs_its_original_beside_it_and_its_record(tmp_path, monkeypatch):
    """The original is found beside the copy by the name in the record, or by its sha256 when it was renamed; a missing or changed original (not the picture that
    OCR read) and a record that cannot be read make the document unreadable, and no request is made."""
    copy, record, _ = made(tmp_path, monkeypatch, [cells(100, "S99")])
    (tmp_path / "page.png").rename(tmp_path / "renamed.png")
    assert len(reading_request(copy).images) == 1
    Image.new("RGB", PAGE, "black").save(tmp_path / "renamed.png")             # another picture under the same name is no original
    with pytest.raises(ReaderError, match="page.png"):
        reading_request(copy)
    (tmp_path / "renamed.png").unlink()
    client = FakeClient([])
    with pytest.raises(ReaderError, match="page.png"):
        read_supplier_document(copy, client)
    assert client.requests == []
    copy.with_suffix(".ocr.json").write_text("not a record", encoding="utf-8")
    with pytest.raises(ReaderError, match="record"):
        reading_request(copy)


def test_a_pdf_with_text_is_read_as_before(madeup_out):
    """MU01 has a text layer: its request holds the bytes of its PDF and no picture, with the instructions as they were (their sha256 is the one of 7 December), so that
    the digest of the request names the recorded answer. So do the requests of the scan MU05 when it has no copy, and of a PNG screenshot: only a searchable copy is read
    through its pictures. Every recorded answer of the made-up set is still found."""
    request = reading_request(madeup_out / "MU01_conf.pdf")
    assert request.pdf == (madeup_out / "MU01_conf.pdf").read_bytes() and request.images == []
    assert hashlib.sha256(request.system.encode("utf-8")).hexdigest() == PLAIN_SYSTEM
    for name, kind in (("MU01_conf.pdf", "confirmation"), ("MU05_conf.pdf", "confirmation"), ("CART02.png", "cart")):
        assert (RECORDED / f"{reading_request(SET / name, kind).digest()}.json").is_file(), name
    assert reading_request(SET / "MU05_conf.pdf").pdf is not None and reading_request(SET / "CART02.png", "cart").pdf is None
    assert reading_request(madeup_out / "MU01_conf.pdf", pictures=False) == request          # a route without pictures asks the same of a PDF with text
    for path, kind in documents_to_record(SET):
        assert (RECORDED / f"{reading_request(path, kind).digest()}.json").is_file(), path.name


def test_a_route_that_takes_no_pictures_reads_the_text_of_the_copy(scan, tmp_path):
    """The Copilot client takes no pictures (takes_images is False): it is given the copy as a PDF, whose text layer is the OCR lines, with the instructions of a PDF with
    text, and sends the lines "p1 r8: ..." as the context. The proof is the same: the sources are the lines of the copy."""
    assert CopilotClient.takes_images is False
    client = TextOnly([json.dumps(mu05(shift=3))])
    doc, _ = read_supplier_document(scan.copy, client)
    request = client.requests[0]
    assert request.images == [] and request.pdf == scan.copy.read_bytes()
    assert hashlib.sha256(request.system.encode("utf-8")).hexdigest() == PLAIN_SYSTEM
    assert not uncertain_values(doc) and doc.lines[0].unit_price.source == SourceRef(page=1, line=8, text=PRINTED)
    account = MicrosoftAccount(TENANT_ID, CLIENT_ID, SecretStore(tmp_path / "secrets"), app=FakeApp(accounts=[USERNAME]))
    session = copilot_session(json.dumps(mu05()))
    doc, _ = read_supplier_document(scan.copy, CopilotClient(account, session=session, sleep=lambda seconds: None))
    context = json.loads(session.calls[1]["data"])["additionalContext"]
    assert context[0]["text"].split("\n")[7] == f"p1 r8: {PRINTED}" and not uncertain_values(doc)


# --- the proof ---

def test_a_value_read_from_the_picture_is_proven_on_the_ocr_line_that_holds_it(scan):
    """The service counts the lines of the picture in its own way (here three too many): each value is found again by the text of the line it quotes, on the lines of
    the copy, and is given that page and line, and the text of that line as its source. Nothing is uncertain."""
    doc = read_copy(scan.copy, mu05(shift=3))
    lines = {one.line: one.text for one in extract_lines(scan.copy)}
    cited = [one for one in values(doc) if one.source is not None]
    perfect = [one for one in values(document_from_spec("MU05")) if one.source is not None]
    assert len(cited) == len(perfect) > 20 and not uncertain_values(doc)
    assert all(one.source.page == 1 and one.source.text == lines[one.source.line] and one.text in one.source.text for one in cited)
    assert [(one.source.page, one.source.line) for one in cited] == [(one.source.page, one.source.line) for one in perfect]
    assert doc.lines[0].unit_price.source == SourceRef(page=1, line=8, text=PRINTED) and doc.pages == 1


def test_a_value_the_ocr_read_otherwise_is_uncertain(scan):
    """The scan prints 27,90 on line 8 and the service says 27,98, counting the line as 11: once quoting the printed line (the value stands nowhere on it), once with a quote
    that has the same misreading (the quote finds no line). Either way that value only is uncertain, also after the second look at 400 dpi, which reads 27,90 as well. The
    first is given the line it was found on; the second keeps the service's own source, since no line was found."""
    for quote, found in ((PRINTED, SourceRef(page=1, line=8, text=PRINTED)), (PRINTED.replace("27,90", "27,98"), None)):
        answer = mu05()
        answer["lines"][0]["unit_price"] = said("27,98", quote, 11)
        client = FakeClient([json.dumps(answer)])
        doc = read_copy(scan.copy, answer, client)
        assert uncertain_values(doc) == [doc.lines[0].unit_price] and doc.lines[0].unit_price.text == "27,98", quote
        assert doc.lines[0].unit_price.source == (found or SourceRef(page=1, line=11, text=quote)) and client.requests[0].pdf == scan.original.read_bytes()
        assert doc.lines[0].unit_price.value == "27.98"                      # the reading is kept, marked, never changed to the printed value


def test_a_value_on_a_low_confidence_line_is_uncertain(tmp_path, monkeypatch):
    """A row that OCR was unsure of stays in the copy, so it is no line missing, and every value on it is uncertain, whatever the service says: the engine gave its "st" 0.46.
    The second look at 400 dpi reads it no better. A value on a line read at 0.99 is certain."""
    row = ["1", "KM-0701", "Moer", "4", "st", "3,50", "1", "16-11-2026"]
    copy, record, engine = made(tmp_path, monkeypatch, [cells(100, "S99"), cells(160, *row, weak=(4,))], cells(30, *row, weak=(4,)))
    assert [(one.line, one.confidence) for one in record.lines] == [(1, 0.99), (2, 0.46)]
    quote = " ".join(row)
    row_values = row_said(quote, 2, item_code="KM-0701", quantity="4", unit="st", unit_price="3,50", delivery_date="16-11-2026")
    doc = read_copy(copy, answer_of({"supplier": said("S99", line_number=1)}, [row_values]))
    assert len(doc.lines) == 1 and not doc.supplier.uncertain
    assert uncertain_values(doc) == [getattr(doc.lines[0], name) for name in row_values]
    assert (doc.lines[0].quantity.value, doc.lines[0].unit_price.value) == ("4", "3.50") and len(engine.pictures) == 2


# --- a value on its own row ---

def test_a_value_swapped_from_another_row_is_uncertain(scan):
    """The price 9,35 is printed on line 2 of the table (KM-0502) and the service gives it to line 1 (KM-0501). Quoting the line it was printed on, the quote finds exactly
    one line and the value stands on it, but that line does not hold the item code of line 1; quoting the line of KM-0501, the value does not stand on it. Either way it is
    uncertain, with the line it was found on as its source, and not proven by the second look, which reads the same rows. The rule of a PDF with text, which accepts the
    line cited and the lines around it, would have passed the first. Every other value is certain."""
    for quote, line_number in ((ROW_2, 9), (PRINTED, 8)):
        answer = mu05()
        answer["lines"][0]["unit_price"] = said("9,35", quote, line_number)
        doc = read_copy(scan.copy, answer)
        assert uncertain_values(doc) == [doc.lines[0].unit_price], quote
        assert doc.lines[0].unit_price.source == SourceRef(page=1, line=line_number, text=quote)
    answer = mu05()                                                         # two rows that swap their prices, each quoting the row it took its price from
    answer["lines"][0]["unit_price"], answer["lines"][1]["unit_price"] = said("9,35", ROW_2, 9), said("27,90", PRINTED, 8)
    doc = read_copy(scan.copy, answer)
    assert uncertain_values(doc) == [doc.lines[0].unit_price, doc.lines[1].unit_price]


def test_a_value_on_the_line_above_is_uncertain_on_a_scan(tmp_path, monkeypatch):
    """A description wrapped over two lines: line 2 holds the article code and the start of it, line 3 the rest and the quantity. On a PDF with a text layer a value may stand on
    the line it cites or on the line before or after it, so the description cited on line 2 is certain there. On a scan it must stand on the line itself, and on a line that holds
    the article code of its row: the same answer read from the copy of a picture of the same lines makes the description (on the line after) and the quantity (on a line
    without the code) uncertain."""
    texts = ["S99", "1 KM-9901 Hydraulische slang", "10 mm, 2 m 4 st 5,00"]
    pdf = tmp_path / "wrapped.pdf"
    canvas = Canvas(str(pdf), pagesize=A4)
    canvas.setFont("Helvetica", 9)
    for y, text in zip((700, 686, 672), texts):
        canvas.drawString(50, y, text)
    canvas.save()
    row = row_said(texts[1], 2, item_code="KM-9901") | {"description": said("10 mm, 2 m", texts[1], 2), "quantity": said("4", texts[2], 3)}
    answer = answer_of({"supplier": said("S99", line_number=1)}, [row])
    assert not uncertain_values(read_supplier_document(pdf, FakeClient([answer]))[0])
    neighbourhood = [*cells(30, "1", "KM-9901", "Hydraulische", "slang"), *cells(90, "10", "mm,", "2", "m", "4", "st", "5,00")]
    copy, _, _ = made(tmp_path / "scan", monkeypatch, [cells(100, "S99"), cells(160, "1", "KM-9901", "Hydraulische", "slang"),
                                                      cells(220, "10", "mm,", "2", "m", "4", "st", "5,00")], neighbourhood)
    doc = read_copy(copy, answer)
    assert uncertain_values(doc) == [doc.lines[0].description, doc.lines[0].quantity]
    assert not doc.supplier.uncertain and not doc.lines[0].item_code.uncertain


def test_ocr_without_spaces_still_proves_a_value(tmp_path, monkeypatch):
    """OCR often drops a space: it read "MoerM8" for "Moer M8" and "4st" for "4 st", where the service, which read the picture, has the spaces. The match ignores white space,
    so every value is proven. But a space between two numbers is never dropped by the match: the same row with "M8" and "4" joined by the engine ("MoerM84st") proves
    neither the description, which ends in 8, nor the quantity 4, and the values that are not numbers on it are proven by the second look."""
    quote = "1 KM-0701 Moer M8 4 st 3,50 1 16-11-2026"
    row_values = row_said(quote, 2, item_code="KM-0701", description="Moer M8", quantity="4", unit="st", unit_price="3,50", delivery_date="16-11-2026")
    answer = answer_of({"supplier": said("S99", line_number=1)}, [row_values])
    copy, _, engine = made(tmp_path / "dropped", monkeypatch, [cells(100, "S99"), cells(160, "1", "KM-0701", "MoerM8", "4st", "3,50", "1", "16-11-2026")])
    doc = read_copy(copy, answer)
    assert not uncertain_values(doc) and doc.lines[0].description.source == SourceRef(page=1, line=2, text="1 KM-0701 MoerM8 4st 3,50 1 16-11-2026")
    assert len(engine.pictures) == 1                                      # proven on the first reading: no second look
    joined = ["1", "KM-0701", "MoerM84st", "3,50", "1", "16-11-2026"]
    copy, _, _ = made(tmp_path / "joined", monkeypatch, [cells(100, "S99"), cells(160, *joined)], cells(30, *joined))
    doc = read_copy(copy, answer)
    assert uncertain_values(doc) == [doc.lines[0].description, doc.lines[0].quantity]


def test_the_match_ignores_spaces_but_never_joins_two_numbers():
    from aid.readers.supplier_llm import _stands_in
    stands = [("12. Mai 2027", "12.Mai2027"), ("12.Mai2027", "12. Mai 2027"), ("Moer M8", "1 KM-7 MoerM8 4st"), ("6", "10 micron 6 st 27,90"), ("6", "10 micron 6st 27,90"),
              ("27,90", "6 st 27,90 1 16-11-2026"), ("16-11-2026", "x 16-11-2026"), ("KM-0501", "1 KM-0501 Filter"), ("5%", "5 %"), ("5 %", "5%"), ("1/2", "1/2 inch"),
              ("EUR 1.234,50", "EUR 1.234,50 per 100"), ("st", "6st")]
    stand_not = [("12", "1 2"), ("1 2", "12"), ("1", "12"), ("12", "1"), ("2", "12"), ("27", "6 st 27,90"), ("90", "27,90"), ("27,9", "27,90"), ("11", "16-11-2026"),
                 ("2026", "16-11-2026"), ("KM-050", "KM-0501"), ("5%", "15 %"), ("2", "1/2 inch"), ("1.234", "1.234,50"), ("", "x"), (" ", "x"), ("M8", "Moer M84st"),
                 ("km-0501", "KM-0501")]
    for needle, text in stands:
        assert _stands_in(needle, text), (needle, text)
    for needle, text in stand_not:
        assert not _stands_in(needle, text), (needle, text)
    assert _stands_in("km-0501", "KM-0501", fold=True)                    # the case of a quote does not matter, the case of a value does


def test_a_number_that_the_line_sets_apart_from_a_separator_by_a_space_is_a_number_of_its_own():
    """The match drops white space, which hid that a line sets two numbers apart: MU09 prints the price basis of line 1 as "12,50 / 100 st"
    and the English sentences of MU02 as "Line 1: 2 pcs of KM-0201 ...", and with the spaces gone "100" read as the end of "12,50/100" and
    "2" as the end of "1:2", so the basis and every quantity of such a scan were uncertain, which a PDF with text does not make them. A
    separator ("." "," "-" "/" ":") that white space stands next to, on either side, ends the number there: what stands beside it is a number
    of its own, as is the number before it. The numbers a line prints without a space stay whole, and so do those that OCR ran together
    by dropping the space (the print is no longer known), which is the safe error: the value is uncertain."""
    from aid.readers.supplier_llm import _stands_in
    price = "1 KM-0901 Sluitring M10 200 st 12,50 / 100 st 16-11-2026"
    sentence = "Line 1: 2 pcs of KM-0201 Gear pump 8 cc at EUR 1.234,50 each, delivery 2026-11-23."
    stands = [("100 st", price), ("100", price), ("12,50", price), ("12,50 / 100 st", price), ("200", price), ("100", "12,50 /100 st"), ("12,50", "12,50 /100 st"),
              ("2", sentence), ("2 pcs", sentence), ("1", sentence), ("KM-0201", sentence), ("1.234,50", sentence), ("4", "KM-1001, 4 st 12,50"),
              ("KM-1001", "KM-1001, 4 st 12,50"), ("12", "Slang 10, 12, 15 mm"), ("16", "16 - 11 - 2026"), ("11", "16 - 11 - 2026")]
    stand_not = [("100 st", price.replace(" / ", "/")), ("100", price.replace(" / ", "/")), ("12,50", price.replace(" / ", "/")), ("2", sentence.replace(": ", ":")),
                 ("1", sentence.replace(": ", ":")), ("4", "KM-1001,4 st 12,50"), ("12", "12,50 / 100 st"), ("50", "12,50 / 100 st"),
                 ("1", "12,50 / 100 st"), ("10", "12,50 / 100 st"), ("2", "Line 1: 12 pcs"), ("11", "16-11-2026"), ("11", "16-11 - 2026"),
                 ("0", "10, 12, 15 mm"), ("1", "10, 12, 15 mm")]
    for needle, text in stands:
        assert _stands_in(needle, text), (needle, text)
    for needle, text in stand_not:
        assert not _stands_in(needle, text), (needle, text)


def test_the_case_of_a_quote_does_not_matter_and_the_case_of_a_value_does(tmp_path, monkeypatch):
    """The service may quote the line in other letters than OCR read it, which finds the line all the same; but a value that differs from the print in its case is not the
    printed value (OCR tells an O from a 0 and a l from a 1 by shape, and so does the match)."""
    row = ["1", "KM-0701", "Moer", "4", "st", "3,50"]
    copy, _, _ = made(tmp_path, monkeypatch, [cells(100, "S99"), cells(160, *row)], cells(30, *row))
    row_values = row_said(" ".join(row).lower(), 2, item_code="KM-0701", description="Moer") | {"unit": said("ST", " ".join(row).lower(), 2)}
    doc = read_copy(copy, answer_of({}, [row_values]))
    assert uncertain_values(doc) == [doc.lines[0].unit]
    assert doc.lines[0].item_code.source == SourceRef(page=1, line=2, text=" ".join(row))


def test_a_quote_that_finds_more_than_one_line_proves_nothing(tmp_path, monkeypatch):
    """Two rows print the same text (one article twice): the quote of one finds two lines of the copy, so no value is placed on either and the model's own source stays; the
    second look, which could not tell the two rows apart either, is never taken."""
    row = ["1", "KM-0701", "Moer", "4", "st", "3,50"]
    copy, _, engine = made(tmp_path, monkeypatch, [cells(100, "S99"), cells(160, *row), cells(220, *row)])
    quote = " ".join(row)
    row_values = row_said(quote, 3, item_code="KM-0701", quantity="4", unit_price="3,50")
    doc = read_copy(copy, answer_of({"supplier": said("S99", line_number=1)}, [row_values]))
    assert uncertain_values(doc) == [doc.lines[0].item_code, doc.lines[0].quantity, doc.lines[0].unit_price] and not doc.supplier.uncertain
    assert doc.lines[0].item_code.source == SourceRef(page=1, line=3, text=quote) and len(engine.pictures) == 1


def test_a_price_basis_printed_in_a_title_stands_on_the_title_line(tmp_path, monkeypatch):
    """A basis printed once for the whole column stands on the title of the column, which holds no article code (the instructions ask for the title as its source):
    that is proven. A basis in the Per column stands on its own row. A value that quotes another row, which holds the code of another line, is not."""
    title, first, second = "Pos Artikel Aantal Prijs per 100 st", "1 KM-0701 4 st 3,50 100", "2 KM-0702 5 st 4,50 100"
    rows = [cells(100, "S99"), cells(160, *title.split()), cells(220, *first.split()), cells(280, *second.split())]
    copy, _, _ = made(tmp_path, monkeypatch, rows, cells(30, *first.split()))
    lines = [row_said(first, 3, item_code="KM-0701") | {"price_basis": said("per 100 st", title, 2)},
             row_said(second, 4, item_code="KM-0702") | {"price_basis": said("100", second, 4)},
             row_said(first, 3, item_code="KM-0702") | {"price_basis": said("100", first, 3)}]
    doc = read_copy(copy, answer_of({}, lines))
    assert [one.price_basis.uncertain for one in doc.lines] == [False, False, True]
    assert uncertain_values(doc) == [doc.lines[2].item_code, doc.lines[2].price_basis]


# --- the second look ---

def test_a_second_look_at_400_dpi_can_prove_a_value(tmp_path, monkeypatch):
    """The engine read 27,98 where the scan prints 27,90, and the service says 27,90: its quote finds no line, so the box of the closest line is read once more at 400 dpi,
    and that reading, which has 27,90 and the item code on one row, proves every value of the line (one second look serves them all). The service is asked once only. A
    value so proven has the line's page and number and the second reading as its text."""
    printed = ["1", "KM-0501", "Filterelement", "6", "st", "27,90", "1", "16-11-2026"]
    misread = [*printed[:5], "27,98", *printed[6:]]
    copy, record, engine = made(tmp_path, monkeypatch, [cells(100, "S05"), cells(160, *misread)], cells(30, *printed))
    quote = " ".join(printed)
    row_values = row_said(quote, 2, item_code="KM-0501", quantity="6", unit="st", unit_price="27,90", delivery_date="16-11-2026")
    renders, render = [], ocr_text._render

    def noting(path, index, dpi=ocr_text.DPI):
        renders.append((Path(path).name, index, dpi))
        return render(path, index, dpi)
    monkeypatch.setattr(ocr_text, "_render", noting)
    client = FakeClient([answer_of({"supplier": said("S05", line_number=1)}, [row_values])])
    doc, _ = read_supplier_document(copy, client)
    assert not uncertain_values(doc) and doc.lines[0].unit_price.value == "27.90"
    assert doc.lines[0].unit_price.source == SourceRef(page=1, line=2, text=quote)
    assert renders == [("copy.pdf", 0, 400)] and len(engine.pictures) == 2 and len(client.requests) == 1
    x0, top, x1, bottom = record.lines[1].box
    assert engine.pictures[1].width >= (x1 - x0) * 400 / 72 and engine.pictures[1].height >= (bottom - top) * 400 / 72      # the box of the line, at 400 dpi


def test_a_second_look_that_reads_what_the_first_read_proves_nothing(tmp_path, monkeypatch):
    """The second look is one more reading of the same picture and not a way round the proof: where it reads 27,98 again, the value the service gave stays uncertain, and so
    it does when the second reading has no row like the quote, or a row without the article code, or nothing at all."""
    printed = ["1", "KM-0501", "Filterelement", "6", "st", "27,90", "1", "16-11-2026"]
    misread = [*printed[:5], "27,98", *printed[6:]]
    row_values = row_said(" ".join(printed), 2, item_code="KM-0501", unit_price="27,90")
    for number, look in enumerate((cells(30, *misread), cells(30, "KM-0501", "27,90"), cells(30, "27,90", "Verzendkosten"), [])):
        copy, _, engine = made(tmp_path / str(number), monkeypatch, [cells(100, "S05"), cells(160, *misread)], look)
        doc = read_copy(copy, answer_of({}, [row_values]))
        assert doc.lines[0].unit_price.uncertain and len(engine.pictures) == 2, number
        assert doc.lines[0].item_code.uncertain == (number > 0)                    # only a second reading like the quote proves the code, which it holds


def test_a_second_look_is_taken_once_for_each_line_and_not_more_than_the_limit_allows(tmp_path, monkeypatch):
    """Each value of a line that the first reading did not prove asks for the same second look, which is taken once; the lines looked at again in one document are limited
    (SECOND_LOOKS), so that a page of unreadable lines does not keep the engine busy: the lines after the limit stay uncertain."""
    import aid.readers.supplier_llm as module
    monkeypatch.setattr(module, "SECOND_LOOKS", 1)
    printed = [["1", "KM-0701", "Moer", "4", "st", "3,50"], ["2", "KM-0702", "Bout", "5", "st", "4,50"]]
    misread = [[*row[:5], row[5][:-1] + "O"] for row in printed]                # the engine read the zero of each price as the letter O
    copy, _, engine = made(tmp_path, monkeypatch, [cells(100, "S99"), cells(160, *misread[0]), cells(220, *misread[1])], cells(30, *printed[0]), cells(30, *printed[1]))
    lines = [row_said(" ".join(row), 2 + number, item_code=row[1], quantity=row[3], unit_price=row[5]) for number, row in enumerate(printed)]
    doc = read_copy(copy, answer_of({}, lines))
    assert not any(one.uncertain for one in (doc.lines[0].item_code, doc.lines[0].quantity, doc.lines[0].unit_price)) and len(engine.pictures) == 2
    assert uncertain_values(doc) == [doc.lines[1].item_code, doc.lines[1].quantity, doc.lines[1].unit_price]


# --- the lines a reading left out, asked once more (P31, Task 12e, row 4.2 of the table) ---
#
# The pipeline finds item codes of the order that stand on the document while no line of the reading carries them. With the setting
# reread_missing_lines on it asks the service once more for those lines only (read_missing_lines): the lines it gives are added to the reading as
# the answer to the whole document, so that every value is worked out, proven and settled as any value of that reading is. The services are fakes.

REREAD_CODES = ["KM-1002", "KM-1003"]                                # what a reading of line 1 only leaves out of MU01


def reread_mu01(first: int, last: int) -> str:
    """The perfect answer for MU01 with its lines `first` up to `last` (counted from 0) only, as a model that left the others out gives it."""
    answer = json.loads(answer_from_spec("MU01"))
    answer["lines"] = answer["lines"][first:last]
    return json.dumps(answer)


def test_the_request_for_some_lines_names_their_codes_and_is_the_request_of_the_document_otherwise(madeup_out):
    """The request for the lines of two codes holds the instructions, the document and the schema of the request for the whole document, byte for byte, and its user text
    goes on with one line for each code and says that these lines only are wanted: the system prompt, the PDF and the schema are the same, so that the route and the prompt
    version are those of the reading. A request without codes is the request it always was, and the recorded answers are still found. Nothing is asked for no code, and the
    lines of a cart page are never asked for."""
    path = madeup_out / "MU01_conf.pdf"
    plain, asked = reading_request(path), reading_request(path, codes=REREAD_CODES)
    assert (asked.system, asked.pdf, asked.images, asked.schema) == (plain.system, plain.pdf, plain.images, plain.schema)
    assert asked.user_text.startswith(plain.user_text + "\n\n") and asked.digest() != plain.digest()
    lines = asked.user_text.splitlines()
    assert [line for line in lines if line.startswith("- ")] == [f"- {code}" for code in REREAD_CODES] and "KM-1001" not in asked.user_text
    assert "only" in asked.user_text and "no other line" in asked.user_text and not {chr(8212), chr(8211)} & set(asked.user_text)
    assert reading_request(path, codes=None) == plain and (RECORDED / f"{plain.digest()}.json").is_file()
    with pytest.raises(ValueError, match="no item code"):
        reading_request(path, codes=[])
    with pytest.raises(ValueError, match="confirmation"):
        reading_request(SET / "CART02.png", "cart", codes=REREAD_CODES)


def test_the_codes_of_the_request_are_one_line_each_whatever_they_hold(madeup_out):
    """A code is shown as it stands on the order, with the white space inside it as single spaces: a code that held a line break could not start a line of the user text
    or end the list, and a code is never read as part of the instructions."""
    asked = reading_request(madeup_out / "MU01_conf.pdf", codes=["KM-1002", "KM\n1003 \t x", "  KM-1004  "])
    assert [line for line in asked.user_text.splitlines() if line.startswith("- ")] == ["- KM-1002", "- KM 1003 x", "- KM-1004"]


def test_the_request_for_some_lines_of_a_scan_holds_its_picture_and_its_instructions_and_the_codes(scan):
    """The lines of a scan are asked for as the scan is read: the original, byte for byte, with the instructions for a scan, so that the answer is again the service's own
    reading of the picture, which the proof sets against the OCR; a route that takes no pictures gets the copy and the instructions of a PDF with text, as for the whole
    document. The codes stand in the user text in both."""
    codes = ["KM-0502", "KM-0503"]
    plain, asked = reading_request(scan.copy), reading_request(scan.copy, codes=codes)
    assert asked.pdf == scan.original.read_bytes() and asked.system == plain.system and "This document is a scan" in asked.system
    assert asked.user_text.startswith(plain.user_text + "\n\n") and "- KM-0502" in asked.user_text.splitlines()
    text_only = reading_request(scan.copy, pictures=False, codes=codes)
    assert text_only.pdf == scan.copy.read_bytes() and text_only.system == reading_request(scan.copy, pictures=False).system
    assert "This document is a scan" not in text_only.system and "- KM-0503" in text_only.user_text.splitlines()


def test_the_lines_asked_for_are_added_to_the_reading_as_the_answer_to_the_whole_document(madeup_out):
    """MU01 read as its first line only leaves KM-1002 and KM-1003 out. The service is asked once for those two and gives them: the reading that comes back is, line for line
    and value for value, the one a whole answer gives (the sources, the price bases and the name of the reader included), and the response is the one of the request for the
    lines, with its own tokens, so that the audit can count it."""
    path = madeup_out / "MU01_conf.pdf"
    client = FakeClient([reread_mu01(1, 3)])
    merged, response = read_missing_lines(path, client, reread_mu01(0, 1), REREAD_CODES)
    whole, _ = read_supplier_document(path, FakeClient([reread_mu01(0, 3)]))
    assert merged == whole and [line.item_code.value for line in merged.lines] == ["KM-1001", "KM-1002", "KM-1003"]
    assert client.requests == [reading_request(path, codes=REREAD_CODES)]
    assert (response.model, response.input_tokens, response.output_tokens, response.attempts) == ("fake", 1, 1, 1)
    assert merged.reader == "llm:fake:v2" and not any(one.uncertain for one in values(merged))


def test_a_value_added_is_proven_like_any_other_value_and_the_lines_before_it_are_as_they_were(madeup_out):
    """A price the service gives for KM-1002 that its cited line does not print is uncertain, as in any reading, and it is the only value that is; the line that was
    read before is certain as it was. The same answer in a whole reading marks the same value."""
    path = madeup_out / "MU01_conf.pdf"
    asked = json.loads(reread_mu01(1, 3))
    asked["lines"][0]["unit_price"]["text"] = "99,99"
    merged, _ = read_missing_lines(path, FakeClient([json.dumps(asked)]), reread_mu01(0, 1), REREAD_CODES)
    assert [one for one in values(merged) if one.uncertain] == [merged.lines[1].unit_price] and merged.lines[1].unit_price.text == "99,99"
    wrong = json.loads(reread_mu01(0, 3))
    wrong["lines"][1]["unit_price"]["text"] = "99,99"
    assert merged == read_supplier_document(path, FakeClient([json.dumps(wrong)]))[0]


def test_the_lines_added_never_take_an_id_the_reading_holds(madeup_out):
    """A model that numbers the short list it is asked for from 1 gives KM-1003 the id of KM-1001: the line added gets its count in brackets, as a repeat inside one reading
    does, so that no two lines share an id and a later step finds each line by its own."""
    path = madeup_out / "MU01_conf.pdf"
    asked = json.loads(reread_mu01(2, 3))
    asked["lines"][0]["line_id"] = "1"
    merged, _ = read_missing_lines(path, FakeClient([json.dumps(asked)]), reread_mu01(0, 2), ["KM-1003"])
    assert [(line.line_id, line.item_code.value) for line in merged.lines] == [("1", "KM-1001"), ("2", "KM-1002"), ("1 (2)", "KM-1003")]


def test_an_answer_with_no_lines_is_no_error_and_is_asked_once(madeup_out):
    """The service says that none of the codes stands on a line (its answer holds no line): that is an answer, not an unusable one, so it is not sent back, and the reading
    that comes back is the one that was given, with nothing added. The pipeline then sees the codes still left out."""
    path = madeup_out / "MU01_conf.pdf"
    client = FakeClient([json.dumps(json.loads(reread_mu01(0, 1)) | {"lines": []})])
    merged, response = read_missing_lines(path, client, reread_mu01(0, 1), REREAD_CODES)
    assert merged == read_supplier_document(path, FakeClient([reread_mu01(0, 1)]))[0] and len(client.requests) == 1 and response.attempts == 1


def test_an_answer_that_cannot_be_used_is_sent_back_once_as_any_answer_is(madeup_out):
    """An answer that does not match the schema is sent back once with what is wrong and the codes still asked for; the response counts both requests; a second unusable
    answer is a ReaderError that carries the last answer, and the reading that was given is not touched."""
    path = madeup_out / "MU01_conf.pdf"
    client = FakeClient(["not json", reread_mu01(1, 3)])
    merged, response = read_missing_lines(path, client, reread_mu01(0, 1), REREAD_CODES)
    assert len(merged.lines) == 3 and response.attempts == 2 and response.input_tokens == 2 and len(client.requests) == 2
    assert "did not match the schema" in client.requests[1].user_text and "- KM-1003" in client.requests[1].user_text.splitlines()
    with pytest.raises(ReaderError, match="no usable answer in two attempts") as failed:
        read_missing_lines(path, FakeClient(["bad", "bad"]), reread_mu01(0, 1), REREAD_CODES)
    assert failed.value.attempts == 2 and failed.value.response.text == "bad"


def test_a_reading_that_cannot_be_read_again_is_refused_before_any_request(madeup_out):
    """The reading the lines are added to is the text of an earlier answer; one that holds no usable reading is a ReaderError, and the service is not asked."""
    client = FakeClient([reread_mu01(1, 3)])
    for answer in ("not json", json.dumps(json.loads(reread_mu01(0, 1)) | {"lines": []})):
        with pytest.raises(ReaderError, match="cannot be read"):
            read_missing_lines(madeup_out / "MU01_conf.pdf", client, answer, REREAD_CODES)
    assert client.requests == []


def reread_mu05(first: int, last: int, shift: int = 0) -> str:
    """The perfect answer for the scan MU05 with its lines `first` up to `last` only, the line numbers it quotes moved by `shift`."""
    answer = mu05(shift)
    answer["lines"] = answer["lines"][first:last]
    return json.dumps(answer)


def test_the_lines_asked_for_of_a_scan_are_proven_on_the_lines_of_its_copy(scan):
    """MU05 read as its first line only leaves KM-0502 and KM-0503 out. The service reads the pictures once more for those two (the original, byte for byte, the codes in the
    user text), and the reading that comes back is the reading of the whole scan: each value is proven on the OCR line that holds it (the page and line of the copy, whatever
    numbers the service counted) and nothing is uncertain. A price the OCR did not read as the service gave it is uncertain, after the second look as before, and is the only
    value that is."""
    codes = ["KM-0502", "KM-0503"]
    client = FakeClient([reread_mu05(1, 3, shift=3)])
    merged, _ = read_missing_lines(scan.copy, client, reread_mu05(0, 1), codes)
    whole = read_copy(scan.copy, mu05(shift=3))
    assert merged == whole and not uncertain_values(merged) and len(merged.lines) == 3
    assert client.requests[0].pdf == scan.original.read_bytes() and "- KM-0502" in client.requests[0].user_text.splitlines()
    assert merged.lines[1].unit_price.source == SourceRef(page=1, line=9, text=ROW_2)
    asked = json.loads(reread_mu05(1, 3))
    asked["lines"][0]["unit_price"] = said("9,53", ROW_2, 9)
    misread, _ = read_missing_lines(scan.copy, FakeClient([json.dumps(asked)]), reread_mu05(0, 1), codes)
    assert uncertain_values(misread) == [misread.lines[1].unit_price] and misread.lines[1].unit_price.value == "9.53"


def test_the_response_names_the_prompt_its_request_carried(madeup_out, scan):
    """The response of a reading names the system prompt that the request it answers carried (LlmResponse.system), so that the audit can name the prompt the service was
    given: the plain instructions for a PDF with text and for a copy read through a route that takes no pictures, the instructions with the paragraph for a scan for a copy
    read through its pictures. The request for some lines carries the same prompt. The field is no part of what a response is or shows: two responses that differ in it alone
    are equal, and its text is not in the repr."""
    pdf = madeup_out / "MU01_conf.pdf"
    plain, for_a_scan = reading_request(pdf).system, reading_request(scan.copy).system
    assert hashlib.sha256(plain.encode("utf-8")).hexdigest() == PLAIN_SYSTEM and for_a_scan != plain and "This document is a scan" in for_a_scan
    assert read_supplier_document(pdf, FakeClient([reread_mu01(0, 3)]))[1].system == plain
    retried = read_supplier_document(pdf, FakeClient(["not json", reread_mu01(0, 3)]))[1]
    assert (retried.attempts, retried.system) == (2, plain)                       # the response of a retry names the prompt too
    pictures, text_only = read_supplier_document(scan.copy, FakeClient([json.dumps(mu05())]))[1], read_supplier_document(scan.copy, TextOnly([json.dumps(mu05())]))[1]
    assert (pictures.system, text_only.system) == (for_a_scan, plain)
    assert read_missing_lines(pdf, FakeClient([reread_mu01(1, 3)]), reread_mu01(0, 1), REREAD_CODES)[1].system == plain
    assert read_missing_lines(scan.copy, TextOnly([reread_mu05(1, 3)]), reread_mu05(0, 1), ["KM-0502", "KM-0503"])[1].system == plain
    assert read_missing_lines(scan.copy, FakeClient([reread_mu05(1, 3)]), reread_mu05(0, 1), ["KM-0502", "KM-0503"])[1].system == for_a_scan
    assert pictures == replace(pictures, system=None) and plain not in repr(pictures)


# --- the proof asks for a whole token and for the role of a value (P31, fix A, finding 2 of the second reader) ---

ROW_WORDS = ["1", "KM-0501", "Filterelement", "10", "micron", "6", "st", "27,90", "1", "16-11-2026"]


def read_row(folder: Path, monkeypatch, words: list[str], code: str, **texts: str) -> Document:
    """The Document read from a copy whose one table row is `words` (a second look reads the same row), when the service says `texts` of it."""
    copy, _, _ = made(folder, monkeypatch, [cells(100, "S99"), cells(160, *words)], cells(30, *words))
    answer = answer_of({"supplier": said("S99", line_number=1)}, [row_said(" ".join(words), 2, item_code=code, **texts)])
    return read_copy(copy, answer)


def uncertain_names(doc: Document) -> list[str]:
    return [name for name in ("item_code", "quantity", "unit", "unit_price") if getattr(doc.lines[0], name).uncertain]


def test_a_unit_that_only_stands_inside_a_word_of_the_row_is_not_proven(tmp_path, monkeypatch):
    """On the row "1 KM-0501 Filterelement 10 micron 6 st 27,90" the unit "l" stands inside "Filterelement" and "m" inside "micron" and "Filterelement": as a
    substring each was proven, though the row prints neither. A value with letters must stand as a whole token on a scan, with no letter or digit right before
    or after it (a digit before a unit is the quantity, "6st"). The unit "st" is proven, also when OCR dropped the space ("6st")."""
    for unit in ("l", "m", "e", "ment"):
        doc = read_row(tmp_path / f"u_{unit}", monkeypatch, ROW_WORDS, "KM-0501", quantity="6", unit=unit, unit_price="27,90")
        assert uncertain_names(doc) == ["unit"], unit
    assert uncertain_names(read_row(tmp_path / "st", monkeypatch, ROW_WORDS, "KM-0501", quantity="6", unit="st", unit_price="27,90")) == []
    glued = ["1", "KM-0501", "Filterelement", "10", "micron", "6st", "27,90", "1", "16-11-2026"]
    assert uncertain_names(read_row(tmp_path / "glued", monkeypatch, glued, "KM-0501", quantity="6", unit="st", unit_price="27,90")) == []


def test_an_item_code_that_is_the_start_of_a_longer_code_is_not_proven(tmp_path, monkeypatch):
    """The row prints KM-1001A, a code of its own, and the service says KM-1001: as a substring the code was proven, and so was every value of the row, which
    holds the code. A code must stand as a whole token, so the code is uncertain, and so is every other value of the row that holds it."""
    words = ["2", "KM-1001A", "Slang", "5", "st", "3,00", "1", "16-11-2026"]
    doc = read_row(tmp_path / "longer", monkeypatch, words, "KM-1001", quantity="5", unit="st", unit_price="3,00")
    assert uncertain_names(doc) == ["item_code", "quantity", "unit", "unit_price"]
    doc = read_row(tmp_path / "exact", monkeypatch, words, "KM-1001A", quantity="5", unit="st", unit_price="3,00")
    assert uncertain_names(doc) == []


@pytest.mark.parametrize("days, taken, proven", [
    (("16-11-2026", "21-12-2026"), "16-11-2026", False), (("16-11-2026", "21-12-2026"), "21-12-2026", False),
    (("16-11-2026", "16-11-2026"), "16-11-2026", True), (("16-11-2026",), "16-11-2026", True),
    (("wk", "47/2026", "wk", "51/2026"), "wk 47/2026", False), (("wk", "47", "16-11-2026"), "16-11-2026", True),
    (("wk", "47/2026", "16-11-2026"), "wk 47/2026", True),
    (("16-11-2026", "-", "20-11-2026"), "16-11-2026 - 20-11-2026", True), (("16-11-2026", "wk", "51"), "16-11-2026", False)])
def test_a_day_is_not_proven_on_a_row_of_a_scan_that_prints_another_one(tmp_path, monkeypatch, days, taken, proven):
    """The columns "Gewenst" and "Bevestigd" beside each other: the day asked for stands on the row as well as the day confirmed, and the order holds
    the first. Which one the service took cannot be told from the row, and no total speaks of days, so the buyer looks."""
    words = ["1", "KM-0501", "Filterelement", "W10", "6", "st", "27,90", *days]
    doc = read_row(tmp_path, monkeypatch, words, "KM-0501", quantity="6", unit="st", unit_price="27,90", delivery_date=taken)
    assert doc.lines[0].delivery_date.uncertain is not proven and uncertain_names(doc) == []


def test_a_quantity_must_stand_next_to_the_unit_the_reading_gives(tmp_path, monkeypatch):
    """The row has "10 micron" in its description and "6 st" for the quantity. The service says quantity 10 and unit st: 10 stands on the row, but not next to
    "st", so it is not proven; 6 stands next to it, with a space or without. When the unit the reading gives does not stand on the row as a whole token (here
    "l"), the rule of today holds and the quantity is proven by standing on the row."""
    assert uncertain_names(read_row(tmp_path / "ten", monkeypatch, ROW_WORDS, "KM-0501", quantity="10", unit="st")) == ["quantity"]
    assert uncertain_names(read_row(tmp_path / "six", monkeypatch, ROW_WORDS, "KM-0501", quantity="6", unit="st")) == []
    before = ["1", "KM-0501", "Filterelement", "10", "micron", "st", "6", "27,90", "1", "16-11-2026"]
    assert uncertain_names(read_row(tmp_path / "before", monkeypatch, before, "KM-0501", quantity="6", unit="st")) == []
    assert uncertain_names(read_row(tmp_path / "before10", monkeypatch, before, "KM-0501", quantity="10", unit="st")) == ["quantity"]
    glued = ["1", "KM-0501", "Filterelement", "10", "micron", "6st", "27,90", "1", "16-11-2026"]
    assert uncertain_names(read_row(tmp_path / "glued", monkeypatch, glued, "KM-0501", quantity="6", unit="st")) == []
    assert uncertain_names(read_row(tmp_path / "glued10", monkeypatch, glued, "KM-0501", quantity="10", unit="st")) == ["quantity"]
    # the unit is no token of the row: today's rule, the number stands on the row
    assert uncertain_names(read_row(tmp_path / "nounit", monkeypatch, ROW_WORDS, "KM-0501", quantity="10", unit="l")) == ["unit"]
