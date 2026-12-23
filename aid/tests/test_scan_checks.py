"""Tests of the checks of a reading on a scan (package P31, Task 10; rows 4.1, 4.6 and 4.32 of the survey of 7 December 2026).

With the setting scan_reading on, the intake places a scan by the text of its searchable copy (aid/readers/ocr_text.py) and opens its case
with the copy and the original, and every later step reads the copy as it reads a PDF with a text layer. Three checks of the pipeline need
text, and a scan had none for them: the check of the sources of a reading (4.1, which marks a value uncertain when it does not stand where
it says), the pairing of the lines of the confirmation with the lines of the order by their item codes (4.6, which pairs by code only a
line whose code is certain), and the settling of the price basis from the rows of the document (4.32, which reads the title of the price
column and the amount of a line). These tests hold, end to end, that a scan's case gets from the same steps what the case of a PDF with
text gets:

- the practice scans s01, s03, s05 (the photo) and s06 and the made-up confirmations MU09 and MU02 scanned in the test as make.py scans
  them, each placed by the intake from the watched folder with the store holding its order, read by the LLM reader over a fake client that
  answers as the scan prints (the answer of a perfect reader of the made-up confirmation the scan is a picture of: each value as printed
  and the whole line it stands on as its quote), and run through run_case. The outcome of that case is held equal to the outcome of the
  made-up text PDF of the same confirmation, read with the same answer through the same intake and pipeline: its status, its review items,
  its actions, the pairs of its lines, its findings, every value and every mark of a value that is not certain;
- what the checks do on a scan, each on its own: every value of a sharp scan read as printed is certain and stands where its source says,
  on a line of the copy that OCR read at 0.90 or more; a value read otherwise is uncertain and goes to the buyer as that one item; a line
  whose item code OCR did not read as the service did is no pair by code, goes to the buyer as that one line, and the others pair; the
  price basis printed in the title of the price column is settled from the rows of the copy, so that it is settled and not assumed, the
  title scans being the practice set of the price basis (aid/basis_practice) scanned in the test.

The check with the order in hand (aid/readers/order_check.py, the reviewer's) is not given a scan. The owner chose on 7 December 2026 that a scan
is read by the AI service from its picture and every value is checked by text recognition on the PC, and the check has no such proof: with
scan_reading on the case of a scan holds the searchable copy first, with its record beside it, and aid/pipeline.py gives the checker no file that
has such a record. A PDF with a text layer has none, and still goes to the checker as the reviewer built it (the last tests of this file).

No test calls an AI service or the network. The engine of aid/readers/ocr_text.py is the real one, asked once for each picture in the test
session and answering from memory after that (Replaying), as the tests of the intake do; nothing is made up but the speed.
"""
import hashlib
import json
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pytest

from aid import pipeline
from aid.basis_practice.generate import load_specs as load_basis_specs
from aid.basis_practice.generate import perfect_reading
from aid.case import Case, load_case, open_case
from aid.pipeline import ORDER_CHECK_STEP, ORDER_CHECK_TEXT, CaseResult, Deps, run_case
from aid.practice import make
from aid.practice.make import SCANS as PRACTICE
from aid.practice.make import expected
from aid.readers import ocr_text
from aid.readers.llm_client import LlmResponse, ReaderError
from aid.readers.ocr_text import MIN_CONFIDENCE, ocr_record
from aid.readers.order_check import VERSION, order_checker
from aid.readers.pdf_text import extract_lines, extract_rows, page_count
from aid.readers.supplier_llm import DECIMAL_COMMA, _document
from aid.runner import llm_reader
from aid.schema import DocLine, DocValue, Document
from aid.sources.mailbox import SCAN_NUMBER_UNFIRM, scan_folder
from aid.tests.conftest import REPO_ROOT, SETTINGS, deps
from aid.tests.helpers import answer_from_spec, po_number_of
from aid.tests.test_order_check import StandIn, mu01_check

NOW = datetime(2026, 11, 16, 8, 0)               # the time of the intake
BASIS = REPO_ROOT / "aid" / "basis_practice"
BASIS_SPECS = {spec.case_id: spec for spec in load_basis_specs(BASIS / "spec")}
LINE_FIELDS = [name for name, field in DocLine.model_fields.items() if field.annotation is DocValue]
HEADER_FIELDS = [name for name, field in Document.model_fields.items() if field.annotation is DocValue]
# The practice scans these tests read, each with the made-up confirmation it is a picture of: a sharp scan, a slanted one, a photo (taken
# slanted and sideways, with a shadow, in a poor JPEG) and a scan of two pages.
PRACTICE_SCANS = [("s01_sharp_MU01.pdf", "MU01"), ("s03_slant_MU10.pdf", "MU10"), ("s05_photo_MU10.jpg", "MU10"),
                  ("s06_two_pages_MU04.pdf", "MU04")]
# Two made-up confirmations that no practice scan is a picture of, scanned in the test: MU09 prints its price basis in the price cell
# ("12,50 / 100 st") and MU02 is English sentences ("Line 1: 2 pcs of KM-0201 ...").
SCANNED_IN_THE_TEST = [("MU09_scan.pdf", "MU09"), ("MU02_scan.pdf", "MU02")]


# --- the engine, the fake reader and the cases ---

class Replaying:
    """The real engine of aid/readers/ocr_text.py, asked once for each picture in the test session and answering from memory after that: a
    page takes seconds to read, and these tests read the same pages again and again. What it gives back is what the real engine said."""

    def __init__(self, said: dict, engine):
        self.said, self.engine = said, engine

    def read(self, image):
        key = (image.size, hashlib.sha1(image.tobytes()).hexdigest())
        if key not in self.said:
            self.said[key] = self.engine().read(image)
        return self.said[key]


class Misreading:
    """An engine that reads as another does, with some text wrong, as a blurred digit is read wrong: in every box, each text of `wrong`
    is replaced by the one it maps to."""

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


@pytest.fixture(scope="session")
def said() -> dict:
    return {}


@pytest.fixture
def ocr(monkeypatch, said) -> Replaying:
    """The real engine, replayed (Replaying): the intake reads the scans of these tests with it as it would with the real one."""
    engine = Replaying(said, ocr_text._engine)
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    return engine


class Printing:
    """A client that answers as the scan prints: it gives the answer it was made with to every request, which is the reading of a perfect
    reader of the picture, and keeps the requests, so that a test can see what the service was sent. takes_images False makes it a
    route that takes no pictures, as the Copilot client is."""
    name = "printing"

    def __init__(self, answer: str, takes_images: bool = True):
        self.answer, self.takes_images, self.requests = answer, takes_images, []

    def complete(self, request) -> LlmResponse:
        self.requests.append(request)
        return LlmResponse(text=self.answer, model="printing", input_tokens=1, output_tokens=1, seconds=0.0)


@dataclass
class Ran:
    """A case that the intake opened for a file and that run_case ran: the dependencies it ran with, the case, its result and the fake client
    that read it (None when the template parser read it)."""
    deps: Deps
    case: Case
    result: CaseResult
    client: Printing | None


def run(folder: Path, madeup_out: Path, source: Path, answer: str | None, orders: tuple[Path, ...] = (), takes_images: bool = True,
        reader=None, checker=None, by_hand: bool = False) -> Ran:
    """Put `source` into a watched folder, let the intake place it with scan_reading on (with the store of the made-up set, and `orders`
    besides it) and open its case, and run that case through the pipeline: with the LLM reader over a Printing client that gives `answer`,
    or, when `answer` is None, with `reader` if one is given, else with the template parser, the reader of the settings by default; with
    `checker` as the checker of the Deps (the check with the order in hand) when one is given, none otherwise. `folder` holds the case of
    this run alone. With `by_hand` the intake is expected to leave the scan to the buyer because its PO number was read below the
    confidence (SCAN_NUMBER_UNFIRM; P31, fix A: a page that is read that badly does not place itself), and the case is opened for it by
    hand, on the order 250101, with the copy and the original as the intake opens one, as the buyer places a document of the review page."""
    folder.mkdir(parents=True, exist_ok=True)
    d = deps(folder, madeup_out, settings=SETTINGS.model_copy(update={"scan_reading": True}))
    for order in orders:
        d.store.add(order)
    inbox = folder / "inbox"
    inbox.mkdir()
    shutil.copy(source, inbox / source.name)
    found = scan_folder(inbox, d.store, d.settings.cases_root, d.settings, NOW, d.decider)
    if by_hand:
        assert found.skipped == [(source.name, SCAN_NUMBER_UNFIRM)] and found.new_cases == [], (found.skipped, found.new_cases)
        copy = folder / "work" / f"{source.stem}.searchable.pdf"
        ocr_text.searchable_copy(source, copy)
        case = open_case(d.settings.cases_root, "confirmation", [copy, inbox / "processed" / source.name], "250101", NOW, "held number")
    else:
        assert found.skipped == [] and len(found.new_cases) == 1, (found.skipped, found.new_cases)
        case = load_case(d.settings.cases_root, found.new_cases[0])
    client = Printing(answer, takes_images) if answer is not None else None
    if client is not None:
        d = d.model_copy(update={"reader": llm_reader(client)})
    elif reader is not None:
        d = d.model_copy(update={"reader": reader})
    if checker is not None:
        d = d.model_copy(update={"checker": checker})
    return Ran(d, case, run_case(case, d), client)


def scanned(pdf: Path, to: Path) -> Path:
    """A made-up confirmation as paper is scanned, sharp, with the helpers that make the practice scans (aid/practice/make.py): each page
    drawn at 200 dpi in grey and put into a PDF of pictures, which has no text layer."""
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_bytes(make._picture_pdf(make._rendered(pdf), to.stem))
    return to


def the_scan(folder: Path, madeup_out: Path, name: str, case_id: str) -> Path:
    """The practice scan of that name, or the scan of the made-up confirmation of `case_id` made in the test under that name."""
    return PRACTICE / name if (PRACTICE / name).is_file() else scanned(madeup_out / f"{case_id}_conf.pdf", folder / "scans" / name)


def read_document(case: Case) -> Document:
    """What step 02 of the case holds: the reading, with the price basis of each line settled."""
    return Document.model_validate(case.read_step("read_document"))


def basis_of(line: DocLine) -> tuple[str | None, str | None, bool, tuple[str, str] | None]:
    """A line's settled price basis as the practice set of the price basis states it: the value, its origin (None for a basis on the line
    itself), whether it is uncertain, and the basis of its doubt with what gives it."""
    basis = line.price_basis
    return basis.value, basis.origin, basis.uncertain, (basis.doubt.basis, basis.doubt.by) if basis.doubt is not None else None


def held_apart(found: dict) -> dict:
    """An outcome without what a rule that holds the whole case changes: its status, its actions, its items and its messages."""
    return {name: value for name, value in found.items() if name not in ("status", "actions", "items", "messages")}


def doubted(ran: Ran) -> list[str]:
    """The fields of the review items of a case, in their order; an item about the whole case has none."""
    return [item.field for item in ran.result.review_items if item.field]


def outcome(ran: Ran) -> dict:
    """What the pipeline made of the case, in a form that two cases can be held equal in: its status, actions, review items and messages;
    the pairs of its lines, what is left of the lines and the uncertain pairs; its findings; every value of the reading and each value
    that is marked uncertain; and the settled price basis of each line. It holds no text and no source, which differ between the lines of a
    PDF and the lines of a copy."""
    doc, match, found = read_document(ran.case), ran.case.read_step("match"), ran.result.findings
    return {
        "status": ran.result.status,
        "actions": [(action.rule_id, action.route, action.reason) for action in ran.result.actions],
        "items": [(item.field, item.reason) for item in ran.result.review_items],
        "messages": [(message["rule_id"], message["template"]) for message in ran.result.messages],
        "pairs": [(pair["po_line_ids"], pair["doc_line_ids"], pair["basis"], pair["kind"], pair["confidence"]) for pair in match["pairs"]],
        "unmatched_po": match["unmatched_po"],
        "extra_doc": match["extra_doc"],
        "uncertain_pairs": [(pair["po_line_ids"], pair["doc_line_ids"], pair["basis"], pair["confidence"]) for pair in match["uncertain"]],
        "flags": [(flag.field, flag.detail, flag.po_line_ids, flag.doc_line_ids, flag.po_value.value if flag.po_value else None,
                   flag.doc_value.value if flag.doc_value else None) for flag in found.flags],
        "uncompared": [(item.field, item.po_line_ids, item.doc_line_ids, item.reason) for item in found.uncompared],
        "matches": [(item.field, item.po_line_ids, item.doc_line_ids, item.value) for item in found.matches],
        "header": [(name, getattr(doc, name).value) for name in HEADER_FIELDS],
        "values": [(line.line_id, name, getattr(line, name).value) for line in doc.lines for name in LINE_FIELDS],
        "uncertain": [("", name) for name in HEADER_FIELDS if getattr(doc, name).uncertain]
                     + [(line.line_id, name) for line in doc.lines for name in LINE_FIELDS if getattr(line, name).uncertain],
        "bases": [(line.line_id, *basis_of(line)) for line in doc.lines],
    }


def cited(doc: Document) -> list[tuple[str, DocValue]]:
    """Every value of the reading that holds a text, with its name ("supplier", "2 unit_price")."""
    return [(name, getattr(doc, name)) for name in HEADER_FIELDS if getattr(doc, name).text is not None] + [
        (f"{line.line_id} {name}", getattr(line, name)) for line in doc.lines for name in LINE_FIELDS if getattr(line, name).text is not None]


def squashed(text: str) -> str:
    return "".join(text.split())


# --- a scan gets what a PDF with text gets ---

@pytest.mark.parametrize("name, case_id", PRACTICE_SCANS + SCANNED_IN_THE_TEST, ids=lambda one: one.removesuffix(".pdf").removesuffix(".jpg"))
def test_a_scan_gets_from_the_pipeline_what_a_pdf_with_text_gets(tmp_path, madeup_out, ocr, name, case_id):
    """The scan and the made-up PDF with text that it is a picture of go through the same intake (scan_reading on) and the same steps of
    the pipeline, read with the same answer, which is what a perfect reader gives for the printed document. The scan has its case opened
    with its searchable copy (the copy first, the original second, its record beside the copy), the service is sent the original and not
    the copy, and the outcome of the two cases is the same: no value is uncertain on the scan that is certain on the PDF, the lines pair
    as they pair, the price basis is settled as it is settled, and the buyer gets the same items or none. MU09 prints its basis in the
    price cell, "12,50 / 100 st", and MU02 prints "Line 1: 2 pcs of KM-0201 ..." with the number after a colon and a space."""
    answer = answer_from_spec(case_id)
    text = run(tmp_path / "text", madeup_out, madeup_out / f"{case_id}_conf.pdf", answer)
    scan = run(tmp_path / "scan", madeup_out, the_scan(tmp_path, madeup_out, name, case_id), answer)
    copy, original = scan.case.input_files
    record = ocr_record(copy)
    assert scan.case.po_number == text.case.po_number == po_number_of(case_id)
    assert (copy.name, record.original) == (f"{original.stem}.searchable.pdf", original.name) and text.case.input_files[0].name == f"{case_id}_conf.pdf"
    [request] = scan.client.requests
    if original.suffix == ".pdf":
        assert request.pdf == original.read_bytes() and request.images == []
    else:
        assert request.pdf is None and len(request.images) == 1
    assert request.pdf != copy.read_bytes()
    assert outcome(scan) == outcome(text)


# --- 4.1: the sources of a reading are checked on the copy ---

@pytest.mark.parametrize("name, case_id", PRACTICE_SCANS, ids=lambda one: one.split("_")[0])
def test_the_sources_of_a_scan_are_checked_and_not_uncertain(tmp_path, madeup_out, ocr, name, case_id):
    """Every value of a sharp practice scan that the reader gives as the scan prints it is certain, and its source has been checked on the
    copy: the quote of the source is found again on a line of the copy, whose page and number the value is given, and the value's own text
    stands on it. Where OCR read that line at 0.90 or more, the text of the line is the source's text; a line it read below that proves a value
    only by the second look at 400 dpi, whose row then is the source's text. What the reader gave is what aid/practice/scans/expected.csv
    says the scan holds: each line's item code, quantity, unit, price and date, in their normal forms."""
    scan = run(tmp_path, madeup_out, PRACTICE / name, answer_from_spec(case_id))
    copy = scan.case.input_files[0]
    doc, lines = read_document(scan.case), {(line.page, line.line): line.text for line in extract_lines(copy)}
    confidence = {(one.page, one.line): one.confidence for one in ocr_record(copy).lines}
    assert scan.result.error is None and outcome(scan)["uncertain"] == []
    shown = cited(doc)
    assert {field for field, _ in shown} >= {f"{line.line_id} {name}" for line in doc.lines
                                              for name in ("item_code", "quantity", "unit", "unit_price", "delivery_date")}
    for field, value in shown:
        where = (value.source.page, value.source.line)
        assert not value.uncertain and where in lines and squashed(value.text) in squashed(value.source.text), field
        if confidence.get(where, 1.0) >= MIN_CONFIDENCE:
            assert lines[where] == value.source.text, field
    rows = [row for row in expected(PRACTICE) if row["file"] == name]
    assert [(line.item_code.value, line.quantity.value, line.unit.value, line.unit_price.value, line.delivery_date.value) for line in doc.lines] == [
        (row["item_code"], row["quantity"], row["unit"], row["price"], row["date"]) for row in rows]


@pytest.mark.parametrize("field, read, item", [("unit_price", "12,58", "price"), ("quantity", "40", "quantity"),
                                                ("delivery_date", "18-11-2026", "delivery_date")])
def test_a_value_read_otherwise_goes_to_the_buyer_as_that_one_item(tmp_path, madeup_out, ocr, field, read, item):
    """The service reads the sharp scan s01 right but for one value of line 2, which it gives as another number: the scan prints 12,50
    and it says 12,58 (a digit misread), prints 4 and it says 40, or prints 16-11-2026 and it says 18-11-2026. The quote is the line as
    printed, and the value does not stand on it, so that value only is uncertain, kept as the service gave it and never changed to what
    OCR read, and the buyer gets that one item, the field of that value on line 2 "unreadable or unverified source". Every other value
    is compared and agrees: nothing is written, nothing is asked of the supplier, and the case is in review for that one item."""
    given = json.loads(answer_from_spec("MU01"))
    given["lines"][1][field]["text"] = read
    scan = run(tmp_path, madeup_out, PRACTICE / "s01_sharp_MU01.pdf", json.dumps(given))
    made = outcome(scan)
    assert made["uncertain"] == [("2", field)] and read_document(scan.case).lines[1].model_dump()[field]["text"] == read
    assert made["items"] == [(item, "unreadable or unverified source")] and made["flags"] == []
    assert made["uncompared"] == [(item, ["2"], ["2"], "unreadable or unverified source")]
    assert (made["status"], made["messages"], scan.result.write_entries) == ("review", [], [])
    assert len(made["pairs"]) == 3 and made["uncertain_pairs"] == [] and len(made["matches"]) == 15


# --- 4.6: the lines of a scan pair by their item codes ---

@pytest.mark.parametrize("name, case_id", PRACTICE_SCANS, ids=lambda one: one.split("_")[0])
def test_the_lines_of_a_scan_pair_by_their_item_codes(tmp_path, madeup_out, ocr, name, case_id):
    """Each line of a sharp practice scan is paired with the line of the order that has its item code, as the lines of the PDF with text
    are (the pairs are those of the PDF, in the same order): basis "code", kind matched, confidence 1.0, one line to one line, whichever
    way the scan lies (a slant, a photo, two pages). No line is left, none is extra, no pair is uncertain, and the buyer gets no "match
    uncertain"; the item codes that pair are those of aid/practice/scans/expected.csv. The orders are the ones the store holds."""
    scan = run(tmp_path / "scan", madeup_out, PRACTICE / name, answer_from_spec(case_id))
    text = run(tmp_path / "text", madeup_out, madeup_out / f"{case_id}_conf.pdf", answer_from_spec(case_id))
    match, doc = scan.case.read_step("match"), read_document(scan.case)
    ordered = {line.line_id: line.item_code.value for line in scan.deps.store.candidates(scan.case.po_number, "confirmation")[-1].document.lines}
    read = {line.line_id: line.item_code.value for line in doc.lines}
    codes = [row["item_code"] for row in expected(PRACTICE) if row["file"] == name]
    assert len(match["pairs"]) == len(doc.lines) == len(codes) > 1
    assert [(pair["basis"], pair["kind"], pair["confidence"]) for pair in match["pairs"]] == [("code", "matched", 1.0)] * len(codes)
    assert all(len(pair["po_line_ids"]) == len(pair["doc_line_ids"]) == 1 for pair in match["pairs"])
    assert [ordered[pair["po_line_ids"][0]] for pair in match["pairs"]] == codes == [read[pair["doc_line_ids"][0]] for pair in match["pairs"]]
    assert (match["unmatched_po"], match["extra_doc"], match["uncertain"]) == ([], [], [])
    assert "match uncertain" not in [reason for _, reason in outcome(scan)["items"]]
    assert match == text.case.read_step("match")


def test_a_line_whose_code_ocr_read_otherwise_is_no_pair_by_code_and_goes_to_the_buyer_as_that_line(tmp_path, madeup_out, ocr, monkeypatch):
    """The two readings of the picture must agree: the service reads KM-1002 on line 2 of s01, and the engine, as a blurred digit is read
    wrong, reads KM-1082 there (also at the second look at 400 dpi). The code is not proven, and a line whose code is a code of the order but
    not certain is not paired by code: it is an uncertain pair, "match uncertain" for that line, with the confidence of a code held
    only by its text. The other two lines pair by code and are compared and agree. Nothing is written, and the supplier is not asked
    about a line that is printed on the scan: the case is in review."""
    monkeypatch.setattr(ocr_text, "_engine", lambda: Misreading(ocr, {"KM-1002": "KM-1082"}))
    scan = run(tmp_path, madeup_out, PRACTICE / "s01_sharp_MU01.pdf", answer_from_spec("MU01"))
    made = outcome(scan)
    assert [(po, doc, basis, kind) for po, doc, basis, kind, _ in made["pairs"]] == [(["1"], ["1"], "code", "matched"), (["3"], ["3"], "code", "matched")]
    assert made["uncertain_pairs"] == [(["2"], ["2"], "code", 0.5)] and (made["unmatched_po"], made["extra_doc"]) == ([], [])
    assert ("2", "item_code") in made["uncertain"] and ("1", "item_code") not in made["uncertain"] and ("3", "item_code") not in made["uncertain"]
    assert {reason for _, reason in made["items"]} == {"match uncertain"} and {tuple(po) for _, po, _, _ in made["uncompared"]} == {("2",)}
    assert (made["status"], made["messages"], scan.result.write_entries) == ("review", [], []) and made["flags"] == []


# --- 4.32: the price basis is settled from the rows of the copy ---

def settled_part(case_id: str) -> list[tuple]:
    """The settled part of the spec of a case of the practice set of the price basis: each line's id, basis, origin, whether the basis is in
    doubt (its amount proves another basis) and the doubt's basis with what gives it."""
    return [(settled.line_id, settled.value, settled.origin, settled.proven is not None, (settled.proven, "amount") if settled.proven else None)
            for settled in BASIS_SPECS[case_id].settled]


@pytest.mark.parametrize("case_id, items", [
    ("PB03", [("price", "price above threshold")]),
    ("PB05", []),
    ("PB08", [("price", "price basis in doubt")]),
], ids=["PB03", "PB05", "PB08"])
def test_a_scan_with_a_price_basis_in_its_title_is_settled_from_the_copy(tmp_path, madeup_out, ocr, case_id, items):
    """The confirmation of a case of the practice set of the price basis, scanned in the test as make.py scans a confirmation, states its
    basis once, in the title of the price column ("Price per 1,000", "Preis/50 Stk.", "Prijs per stuk"), and the reader, as the printed reading
    of that set does, gives no basis on a line that prints none. The aid settles it from the rows of the copy: each line has the basis the
    title states, 1000, 50 or 1, with the origin "title", and not per one as assumed, and the line whose amount proves another basis (PB08,
    line 2: 20,00 for 500 at 4,00 proves 100) has it in doubt, as the spec of the case says and as the PDF of the case settles. With the basis
    settled the prices are compared after their conversion to the order's basis: PB05 agrees and closes, PB03 differs on line 3 (70,00
    per 1,000 is 0,07 a piece against 0,06), and PB08 sends line 2 to the buyer as a price basis in doubt, with the other prices agreeing."""
    answer = perfect_reading(BASIS_SPECS[case_id], basis_on_the_line_only=True).model_dump_json()
    orders = (BASIS / "out" / f"{case_id}_po_v1.pdf",)
    text = run(tmp_path / "text", madeup_out, BASIS / "out" / f"{case_id}_conf.pdf", answer, orders)
    scan = run(tmp_path / "scan", madeup_out, scanned(BASIS / "out" / f"{case_id}_conf.pdf", tmp_path / "scans" / f"{case_id}.pdf"), answer, orders)
    bases = [(line.line_id, *basis_of(line)) for line in read_document(scan.case).lines]
    assert bases == settled_part(case_id) and {origin for _, _, origin, _, _ in bases} == {"title"}
    assert outcome(scan)["items"] == items == outcome(text)["items"]
    assert outcome(scan) == outcome(text)


def test_a_scan_with_its_price_basis_in_words_above_the_table_is_settled_as_its_pdf_is(tmp_path, madeup_out, ocr):
    """PB04 states its basis once, in words above the table ("Alle prijzen zijn per 10 stuks."), and its price column is titled "Prijs",
    beside "Eenheid": two titles 10 points apart. The copy of its scan used to write each OCR word as wide as its box, 2 or 3 points
    wider than the print on each side, so that the two titles stood 5 points apart and ran together as one title, "Aantal Eenheid Prijs
    Levering", which gave the price column a title that states a basis of its own and put the words' 10 in doubt: the buyer got three prices
    as "price basis in doubt" where the PDF settles 10. With each word written at the width of its print the copy's titles are cut where
    the PDF's are: every line has the basis 10, from the words, as the spec of the case says, no price is in doubt, and the scan ends
    exactly as the PDF with text does. (The confirmation prints its PO number under a word that the number recognition does not know, so
    the case of the PDF and the case of the scan both go whole to the buyer for that, and for that only.)"""
    answer = perfect_reading(BASIS_SPECS["PB04"], basis_on_the_line_only=False).model_dump_json()
    orders = (BASIS / "out" / "PB04_po_v1.pdf",)
    text = run(tmp_path / "text", madeup_out, BASIS / "out" / "PB04_conf.pdf", answer, orders)
    scan = run(tmp_path / "scan", madeup_out, scanned(BASIS / "out" / "PB04_conf.pdf", tmp_path / "scans" / "PB04.pdf"), answer, orders)
    bases = [(line.line_id, *basis_of(line)) for line in read_document(scan.case).lines]
    assert bases == settled_part("PB04") == [(line.line_id, *basis_of(line)) for line in read_document(text.case).lines]
    assert {value for _, value, _, _, _ in bases} == {"10"} and {origin for _, _, origin, _, _ in bases} == {"title"}
    assert outcome(scan) == outcome(text) and [reason for _, reason in outcome(scan)["items"]] == ["PO found otherwise than by the number recognition"]
    assert outcome(scan)["uncertain"] == [] and outcome(scan)["uncompared"] == []


def printed_reader(case_id: str):
    """A reader that is no LLM reader and no parser of a layout, as the layouts of the practice set of the price basis are known to none: it
    gives the printed reading of the case (each value as printed, a basis only where the line prints one) as a Document of its own reader,
    "printed", whose sources are checked against the text lines of the file it is given, as a PDF's lines are. Only the pipeline settles
    such a reading (settle of aid/readers/price_basis.py, with the rows of the file)."""
    spec = BASIS_SPECS[case_id]

    def read(path: Path, kind: str) -> Document:
        lines = [row.line for row in extract_rows(path)]
        return _document(perfect_reading(spec, basis_on_the_line_only=True), kind, DECIMAL_COMMA[spec.confirmation.language], lines,
                         source_file=Path(path).name, pages=page_count(path), reader="printed")
    return read


@pytest.mark.parametrize("case_id, items", [("PB05", []), ("PB08", [("price", "price basis in doubt")])], ids=["PB05", "PB08"])
def test_a_reading_that_no_ai_service_made_is_settled_by_the_pipeline_with_the_rows_of_the_copy(tmp_path, madeup_out, ocr, case_id, items):
    """The pipeline settles the price basis of a reading that no LLM reader settled (the parser's, a layout's), with the rows of the file it
    reads, and the file of a scan's case is its copy: the title scans PB05 ("Preis/50 Stk.") and PB08 ("Prijs per stuk", line 2 in doubt by its
    amount) read by a reader of their own, with no AI service, are settled as the spec of the case says, by the title and not assumed per one."""
    scan = run(tmp_path, madeup_out, scanned(BASIS / "out" / f"{case_id}_conf.pdf", tmp_path / "scans" / f"{case_id}.pdf"), None,
               (BASIS / "out" / f"{case_id}_po_v1.pdf",), reader=printed_reader(case_id))
    doc = read_document(scan.case)
    assert doc.reader == "printed" and ocr_record(scan.case.input_files[0]) is not None
    assert [(line.line_id, *basis_of(line)) for line in doc.lines] == settled_part(case_id) and doubted(scan) == [field for field, _ in items if field]
    assert ("C05", "REVIEW", pipeline.SCAN_ALONE) in outcome(scan)["actions"]          # one reading of a scan: the whole case goes to the buyer


def test_a_basis_stated_in_the_price_cell_of_a_scan_is_a_certain_basis_and_the_price_is_compared(tmp_path, madeup_out, ocr):
    """MU09 prints "12,50 / 100 st" in the price cell of line 1, against a purchase order that has 12,50 a piece. As on the PDF with text,
    the basis the line states, 100, is certain (its text, "100 st", stands on the line, after the price and a slash and spaces), the price
    is compared per 100, and the buyer gets one item: the price, "price above threshold", the difference of the made-up case, and not an
    "unreadable or unverified source" for a basis that is printed."""
    scan = run(tmp_path, madeup_out, scanned(madeup_out / "MU09_conf.pdf", tmp_path / "scans" / "MU09_scan.pdf"), answer_from_spec("MU09"))
    first, second = read_document(scan.case).lines
    assert (basis_of(first), basis_of(second)) == (("100", None, False, None), ("1", None, False, None))
    assert outcome(scan)["items"] == [("price", "price above threshold")] and outcome(scan)["uncertain"] == []
    assert [(flag.field, flag.po_value.value, flag.doc_value.value) for flag in scan.result.findings.flags] == [("price", "12.50", "0.13")]


# --- the other readers of the aid read the copy as they read a text layer ---

def test_a_scan_read_by_the_template_parser_is_settled_from_its_copy_as_the_pdf_is(tmp_path, madeup_out, ocr):
    """With no AI service at all, the parser of the made-up Dutch layout reads the copy of the scan of MU09 as it reads the PDF with text,
    and the pipeline settles its price basis with the rows of the copy (settle of aid/readers/price_basis.py, called for a reading that no
    LLM reader settled): line 1 states 100 in its price cell, and the outcome is that of the PDF."""
    scan = run(tmp_path / "scan", madeup_out, scanned(madeup_out / "MU09_conf.pdf", tmp_path / "scans" / "MU09_scan.pdf"), None)
    text = run(tmp_path / "text", madeup_out, madeup_out / "MU09_conf.pdf", None)
    assert scan.client is None and read_document(scan.case).reader == read_document(text.case).reader
    assert [basis_of(line) for line in read_document(scan.case).lines] == [("100", None, False, None), ("1", None, False, None)]
    assert held_apart(outcome(scan)) == held_apart(outcome(text)) and outcome(text)["items"] == [("price", "price above threshold")]
    assert ("C05", "REVIEW", pipeline.SCAN_ALONE) in outcome(scan)["actions"]          # one reading of a scan: the whole case goes to the buyer


def test_a_route_that_takes_no_pictures_gets_the_same_checks_and_the_same_outcome(tmp_path, madeup_out, ocr):
    """The Copilot client takes no pictures: it is sent the copy as a PDF with a text layer, and every check is the same, so the sharp scan
    s01 is read as it is over a route that takes pictures and as the PDF with text is: no value uncertain, three pairs by code. The case goes to
    the buyer all the same, since the service was sent the text of text recognition and no picture (C05)."""
    answer = answer_from_spec("MU01")
    text_only = run(tmp_path / "text only", madeup_out, PRACTICE / "s01_sharp_MU01.pdf", answer, takes_images=False)
    pictures = run(tmp_path / "pictures", madeup_out, PRACTICE / "s01_sharp_MU01.pdf", answer)
    [request] = text_only.client.requests
    assert request.images == [] and request.pdf == text_only.case.input_files[0].read_bytes()
    assert held_apart(outcome(text_only)) == held_apart(outcome(pictures)) and outcome(text_only)["uncertain"] == [] and len(outcome(text_only)["pairs"]) == 3
    assert ("C05", "REVIEW", pipeline.SCAN_ALONE) in outcome(text_only)["actions"] and outcome(pictures)["status"] == "closed"


# --- the check with the order in hand is not given a scan, and still gets a PDF with text ---

class Checking:
    """A checker for the Deps (the check with the order in hand of aid/readers/order_check.py) that keeps every file it is given, so that a
    test can tell whether the pipeline gave it one. With `inside`, a checker, it answers as that does; without, it refuses (ReaderError),
    which leaves the case to the reader, as a service that refuses the question does."""

    def __init__(self, inside=None):
        self.inside, self.asked = inside, []

    def __call__(self, path, ordered):
        self.asked.append(Path(path))
        if self.inside is None:
            raise ReaderError("this checker answers nothing")
        return self.inside(path, ordered)


@pytest.mark.parametrize("name, case_id", [PRACTICE_SCANS[0], PRACTICE_SCANS[2]], ids=["a scan in a PDF", "a photo"])
def test_a_scan_with_a_checker_in_its_deps_is_read_by_the_reader_and_never_by_the_checker(tmp_path, madeup_out, ocr, name, case_id):
    """The owner chose on 7 December 2026 that a scan is read by the AI service from its picture and every value is checked by text
    recognition on the PC (the proof of Task 5), and the check with the order in hand has no such proof. With a checker in the Deps, the case
    of the sharp scan s01 and that of the photo s05 (whose original is a JPEG: its copy is the PDF) hold the searchable copy first with its
    record beside it, and the pipeline gives the checker no file: it is never asked, no step 02_order_check and no order_check.txt are
    written, the service is sent the one request of the reader (the original, byte for byte, or the picture), the reading is the LLM reader's
    with every value proven against the copy, and the case ends as the same scan ends in Deps that have no checker."""
    answer, checker = answer_from_spec(case_id), Checking()
    scan = run(tmp_path / "scan", madeup_out, PRACTICE / name, answer, checker=checker)
    plain = run(tmp_path / "plain", madeup_out, PRACTICE / name, answer)
    copy, original = scan.case.input_files
    assert ocr_record(copy) is not None and ocr_record(copy).original == original.name
    assert checker.asked == []
    assert not (scan.case.root / "steps" / ORDER_CHECK_STEP).exists() and not (scan.case.root / ORDER_CHECK_TEXT).exists()
    [request] = scan.client.requests
    assert request.pdf == (original.read_bytes() if original.suffix == ".pdf" else None) and request.pdf != copy.read_bytes()
    assert read_document(scan.case).reader.startswith("llm:") and scan.result.error is None
    assert outcome(scan) == outcome(plain) and outcome(scan)["uncertain"] == []


def test_a_pdf_with_text_is_still_given_to_the_checker_with_scan_reading_on(tmp_path, madeup_out, ocr):
    """With the same settings (scan_reading on, the made-up set in the store), the made-up confirmation MU01 as a PDF with a text layer has
    no searchable copy and no record: the pipeline gives its file to the checker as the reviewer built it, once. The Document and the pairs
    are the checker's, its step and its plain text are written, and the case ends closed, as it does in test_order_check.py."""
    checker = Checking(order_checker(StandIn(json.dumps({"answer": "All three lines match the order."}), mu01_check())))
    ran = run(tmp_path, madeup_out, madeup_out / "MU01_conf.pdf", None, checker=checker)
    [first] = ran.case.input_files
    assert ocr_record(first) is None and checker.asked == [first]
    assert ran.case.read_step("order_check")["used"] is True and (ran.case.root / ORDER_CHECK_TEXT).is_file()
    assert read_document(ran.case).reader == f"check:stand-in:{VERSION}" and [pair["basis"] for pair in ran.case.read_step("match")["pairs"]] == ["model"] * 3
    assert ran.result.status == "closed" and ran.result.error is None
