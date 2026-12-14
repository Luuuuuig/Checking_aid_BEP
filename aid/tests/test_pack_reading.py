"""Tests of the pack size in the reading of a confirmation (aid/readers/supplier_llm.py, package P31, Task 6b): the field of the reading schema and its
paragraph of the instructions, which a request holds only when the reader is asked for the pack size, so that every other request is what it always was;
the pack size the reader builds from the answer and proves, on a PDF with text and on the searchable copy of a scan; and what the reader settles
(aid/readers/pack_size.py). The answers are made-up: a model that reads a made-up confirmation of aid/practice/packs as the document prints it. The real
text recognition reads the scan of one of those confirmations and of one made in a test, once per test session; a stand-in for the engine makes the line
it cannot be made to read badly. No test calls an AI service."""
import hashlib
import json

import pytest

from aid.practice.make import PACK_CASES, PACKS, PackCase, PackLine, _confirmation_pdf, _picture_pdf, _rendered, expected
from aid.readers.llm_client import LlmResponse
from aid.readers.ocr_text import searchable_copy
from aid.readers.pack_size import convert, parse_pack
from aid.readers.pdf_text import TextRow, extract_rows
from aid.readers.supplier_llm import (SCAN_MARKER, Reading, ReadValue, read_missing_lines, read_supplier_document, reading_request,
                                      reading_schema)
from aid.schema import DocLine, DocValue, Document, PackSize, SourceRef
from aid.tests.fakes import line
from aid.tests.fixtures.make_synthetic_recorded import write_synthetic_answers
from aid.tests.helpers import answer_from_spec
from aid.tests.test_supplier_llm import PLAIN_SYSTEM, RECORDED, SET, cells, made

DAY = "2026-11-16"
NOTHING = {"text": None, "source": None, "uncertain": False}
FIELDS = [name for name, field in DocLine.model_fields.items() if field.annotation is DocValue]
LINE_FIELDS = ("item_code", "description", "quantity", "unit", "unit_price", "price_basis", "discount_pct", "net_price", "delivery_date")
HEADER = ("po_reference", "version_hint", "supplier", "document_date", "currency", "incoterm", "capture_date")


# --- a model that reads a practice confirmation as it is printed ---

class Says:
    """A model client that answers every request with the same answer, and keeps the requests."""
    name = "says"

    def __init__(self, answer: dict | str):
        self.text, self.requests = answer if isinstance(answer, str) else json.dumps(answer), []

    def complete(self, request):
        self.requests.append(request)
        return LlmResponse(text=self.text, model="says", input_tokens=1, output_tokens=1, seconds=0.0)


def case_named(name: str) -> PackCase:
    return next(case for case in PACK_CASES if case.name == name)


def said(text: str | None, row: TextRow | None, uncertain: bool = False) -> dict:
    """One value of an answer: its text and the whole text line it quotes, as a model that copies the printed line exactly gives it."""
    if text is None or row is None:
        return dict(NOTHING)
    return {"text": text, "source": {"page": row.line.page, "line": row.line.line, "text": row.line.text}, "uncertain": uncertain}


def row_holding(rows: list[TextRow], needle: str, nth: int = 0) -> TextRow:
    return [row for row in rows if needle in row.line.text][nth]


def printed_pack(case: PackCase, packed: PackLine, rows: list[TextRow]) -> tuple[str | None, TextRow | None]:
    """The pack size a model that reads the document as it is printed gives for a line, with the row it stands on: the cell of the column of its own,
    else the sentence that states it for the whole document, else the words of the description; none when the document prints none."""
    row = row_holding(rows, packed.item_code)
    if packed.pack:
        return packed.pack, row
    if case.sentence:
        words = case.sentence.rstrip(".")                      # the words that state it, as a model copies them; a full stop is easily dropped
        return words, row_holding(rows, words)
    if parse_pack(packed.description) is not None:
        return packed.description.partition(", ")[2], row
    return None, None


def printed_answer(case: PackCase, rows: list[TextRow], packs: dict[int, tuple[str | None, TextRow | None]] | None = None) -> dict:
    """The answer of a model that reads the practice confirmation `case`, whose text rows are `rows`, as the document prints it, in the reading
    schema with the field pack_size on each line; `packs` gives the pack size of a line number (from 1) as (text, row) in place of the printed one."""
    header = {"po_reference": said(case.po_number, row_holding(rows, "Uw inkooporder")), "supplier": said(case.supplier, rows[0]),
              "document_date": said("21-10-2026", row_holding(rows, "Datum:")), "currency": said("EUR", row_holding(rows, "Valuta:")),
              "incoterm": said("DAP Rotterdam", row_holding(rows, "Leveringsvoorwaarden:")), "version_hint": dict(NOTHING),
              "capture_date": dict(NOTHING)}
    lines, taken = [], {}
    for number, packed in enumerate(case.lines, 1):
        row = row_holding(rows, packed.item_code, taken.get(packed.item_code, 0))
        taken[packed.item_code] = taken.get(packed.item_code, 0) + 1
        text, where = (packs or {}).get(number) or printed_pack(case, packed, rows)
        lines.append({"line_id": str(number), "item_code": said(packed.item_code, row), "description": said(packed.description, row),
                      "quantity": said(packed.quantity, row), "unit": said(packed.unit, row), "unit_price": said(packed.price, row),
                      "price_basis": dict(NOTHING), "discount_pct": dict(NOTHING), "net_price": dict(NOTHING),
                      "delivery_date": said("16-11-2026", row), "pack_size": said(text, where)})
    return {"language": "nl", **header, "lines": lines}


def order_line(case: PackCase, number: int = 0) -> DocLine:
    """The line of the practice order for the `number`th line of the confirmation: in pieces, its price per piece, per one."""
    packed = case.lines[number]
    return line(packed.item_code, packed.po_quantity, packed.po_price, unit="pc", basis="1", date=DAY)


def read(name: str, **more) -> tuple[Document, Says]:
    """The practice confirmation `name` read, asked for its pack size, from a model that reads it as it is printed."""
    case, path = case_named(name), PACKS / f"{name}.pdf"
    client = Says(printed_answer(case, extract_rows(path)))
    return read_supplier_document(path, client, pack_size=True, **more)[0], client


def uncertain(doc: Document) -> list[str]:
    return [f"{one.line_id}.{name}" for one in doc.lines for name in FIELDS if getattr(one, name).uncertain]


# --- the request ---

def test_the_reading_schema_asks_for_the_pack_size_only_when_asked():
    """The pack size is one more value of a line (its text as printed, its source and whether it is hard to read, as every value), required in the strict
    schema that is sent when it is asked for. Without it the schema is what it always was: no `pack_size` among the properties of a line."""
    plain, asked = reading_schema(), reading_schema(pack_size=True)
    assert reading_schema(pack_size=False) == plain and "pack_size" not in json.dumps(plain)
    assert list(plain["$defs"]["ReadLine"]["properties"]) == ["line_id", *LINE_FIELDS]
    assert list(asked["$defs"]["ReadLine"]["properties"]) == ["line_id", *LINE_FIELDS, "pack_size"]
    assert asked["$defs"]["ReadLine"]["properties"]["pack_size"] == asked["$defs"]["ReadLine"]["properties"]["delivery_date"]
    assert all(o["additionalProperties"] is False and o["required"] == list(o["properties"]) for o in [asked, *asked["$defs"].values()])
    assert "default" not in json.dumps(asked) and set(asked["$defs"]) == set(plain["$defs"])
    assert {key: value for key, value in asked.items() if key != "$defs"} == {key: value for key, value in plain.items() if key != "$defs"}


def test_a_request_that_is_not_asked_for_the_pack_size_is_what_it_always_was():
    """Without the pack size the request of every document is byte for byte what it was: a PDF with text keeps the instructions of 7 December and the
    digest that names its recorded answer, so do the scan MU05 without a copy and the cart screenshot, and a cart page is never asked for a pack size
    (it has none), whatever the reader is told."""
    plain = reading_request(SET / "MU01_conf.pdf")
    assert hashlib.sha256(plain.system.encode("utf-8")).hexdigest() == PLAIN_SYSTEM
    assert reading_request(SET / "MU01_conf.pdf", pack_size=False) == plain and plain.digest() == reading_request(SET / "MU01_conf.pdf").digest()
    assert (RECORDED / f"{plain.digest()}.json").is_file()
    cart = reading_request(SET / "CART02.png", "cart")
    assert reading_request(SET / "CART02.png", "cart", pack_size=True) == cart and (RECORDED / f"{cart.digest()}.json").is_file()
    assert reading_request(SET / "MU01_conf.pdf", pack_size=True).digest() != plain.digest()


def test_the_instructions_for_the_pack_size_follow_the_other_instructions():
    """The paragraph for the pack size stands in the prompt file after a marker of its own, after the paragraph for a scan, so that the text before
    it, which is the prompt of every other request, is untouched. A request asked for the pack size holds the plain instructions and then that
    paragraph, in plain words: what the pack size is, that it is never worked out, and where it is printed once for the whole document."""
    plain = reading_request(SET / "MU01_conf.pdf").system
    asked = reading_request(SET / "MU01_conf.pdf", pack_size=True)
    paragraph = asked.system.removeprefix(plain)
    assert asked.system.startswith(plain) and asked.pdf == (SET / "MU01_conf.pdf").read_bytes() and asked.schema == reading_schema(pack_size=True)
    assert "`pack_size`" in paragraph and "1 BOX = 25 PCS" in paragraph and "never work a pack size out" in paragraph
    assert "once for the whole document" in paragraph and "null" in paragraph and "\u2014" not in paragraph and "\u2013" not in paragraph
    assert SCAN_MARKER not in asked.system and "<!--" not in asked.system


def test_the_answers_of_a_reader_that_was_not_asked_are_written_as_before(tmp_path):
    """The reading models leave an empty pack_size out of a dump, so that the answer a perfect model gives for a made-up case (answer_from_spec) is the
    text it always was and reads back as itself; a pack size that is given stays in. The 21 synthetic answers of the made-up set are made again byte for
    byte under the digests of their requests, which are the names of the recorded files: the recorded answers of the made-up batch stay as they are."""
    answer = answer_from_spec("MU01")
    assert "pack_size" not in answer and Reading.model_validate_json(answer).model_dump_json() == answer
    reading = Reading.model_validate_json(answer)
    reading.lines[0].pack_size = ReadValue(text="1 BOX = 25 PCS", source=SourceRef(page=1, line=8, text="a line"), uncertain=False)
    assert json.loads(reading.model_dump_json())["lines"][0]["pack_size"]["text"] == "1 BOX = 25 PCS"
    assert all("pack_size" not in one for one in json.loads(reading.model_dump_json())["lines"][1:])
    written = write_synthetic_answers(SET, tmp_path)
    assert len(written) == 21
    for path in written:
        assert (RECORDED / path.name).read_bytes() == path.read_bytes(), path.name


# --- the pack size the reader builds ---

def test_a_model_that_is_asked_gives_each_line_its_pack_size_with_its_source():
    """The practice confirmation with the pack size in a column, read by a model that copies what is printed: the line gets the pack size as the text
    says it (25 pieces to the box), its text as printed and the text line it stands on as its source, with no doubt; the other values of the line are
    as they always were, none of them uncertain; and the request it was sent is the one that asks for the pack size."""
    doc, client = read("p01_column")
    rows = extract_rows(PACKS / "p01_column.pdf")
    assert doc.lines[0].pack == PackSize(count="25", pack_unit="box", unit="pc", text="1 BOX = 25 PCS",
                                         source=SourceRef(page=1, line=8, text=rows[7].line.text), doubt=None)
    assert uncertain(doc) == [] and (doc.lines[0].quantity.value, doc.lines[0].unit.value, doc.lines[0].unit_price.value) == ("4", "box", "50.00")
    assert client.requests == [reading_request(PACKS / "p01_column.pdf", pack_size=True)]
    order = order_line(case_named("p01_column"))
    converted = convert(order, doc.lines[0], 2)
    assert (converted.quantity.value, converted.unit.value, converted.unit_price.value) == ("100", "pc", "2.00")


def test_a_pack_size_the_reader_was_not_asked_for_is_never_kept():
    """A model that gives a pack size all the same, in an answer to a request that did not ask for it, changes nothing: no line has a pack, so a
    document read without the setting has the records it always had."""
    path, case = PACKS / "p01_column.pdf", case_named("p01_column")
    answer = printed_answer(case, extract_rows(path))
    client = Says(answer)
    doc, _ = read_supplier_document(path, client)
    assert client.requests == [reading_request(path)] and doc.lines[0].pack is None
    assert "pack" not in doc.model_dump_json() and read_supplier_document(path, Says(answer), pack_size=True)[0].lines[0].pack is not None


def test_an_answer_without_the_field_gives_the_pack_size_from_the_row_and_one_that_is_no_pack_size_gives_none_itself():
    """An answer that leaves the field out altogether (as an answer to the old request does), or gives a null for it (as a route that is not held to
    the strict schema may), is read as an answer that prints no pack size; the reader's settlement then finds the size the row prints, as it does for
    any reading. A text that states no pack size ("25", "doos") is none: no line is built from it, and nothing else of the answer changes."""
    case, path = case_named("p01_column"), PACKS / "p01_column.pdf"
    rows = extract_rows(path)
    answer = printed_answer(case, rows)
    for given in (None, "null", "25", "doos"):
        changed = json.loads(json.dumps(answer))
        if given is None:
            del changed["lines"][0]["pack_size"]
        elif given == "null":
            changed["lines"][0]["pack_size"] = None
        else:
            changed["lines"][0]["pack_size"] = said(given, row_holding(rows, "KM-3101"))
        doc, _ = read_supplier_document(path, Says(changed), pack_size=True)
        assert doc.lines[0].pack == PackSize(count="25", pack_unit="box", unit="pc", text="1 BOX = 25 PCS",
                                             source=SourceRef(page=1, line=8, text=rows[7].line.text)), given
        assert uncertain(doc) == [], given


def test_a_pack_size_that_stands_nowhere_it_is_said_to_is_in_doubt():
    """The pack size is proven where it is printed, as every value is: the model's text must stand in the line it quotes, which must be on the page,
    and in the line it numbers or beside it. A text that stands in none of them, a line that is not on the page and a value without a source give a
    pack size in doubt, which says why, and the line does not convert; a pack size the model marks as hard to read is in doubt as well."""
    case, path = case_named("p01_column"), PACKS / "p01_column.pdf"
    rows = extract_rows(path)
    order = order_line(case)
    cases = {
        "elsewhere": (said("1 BOX = 20 PCS", row_holding(rows, "KM-3101")), "does not stand"),
        "no such line": ({"text": "1 BOX = 25 PCS", "source": {"page": 1, "line": 8, "text": "a line that is not on the page"}, "uncertain": False}, "does not stand"),
        "no source": ({"text": "1 BOX = 25 PCS", "source": None, "uncertain": False}, "no source"),
        "hard to read": (said("1 BOX = 25 PCS", row_holding(rows, "KM-3101"), uncertain=True), "hard to read"),
    }
    for name, (value, why) in cases.items():
        answer = printed_answer(case, rows)
        answer["lines"][0]["pack_size"] = value
        doc, _ = read_supplier_document(path, Says(answer), pack_size=True)
        size = doc.lines[0].pack
        assert size is not None and size.doubt is not None and why in size.doubt, (name, size)
        assert convert(order, doc.lines[0], 2) is None, name
        assert uncertain(doc) == [], name                                  # only the pack size is in doubt, no value of the line


def test_the_reader_settles_the_pack_sizes_of_the_whole_document_and_settle_false_leaves_the_reading_as_given():
    """The two sizes one article is given in the practice file with 1 BOX = 25 PCS and 1 BOX = 20 PCS are in doubt, each naming both, once the reading
    is settled: the reader settles the pack sizes after the price basis, as a document is settled as a whole. With settle=False the reading is as
    the model gave it: each line its own pack size, none in doubt, as the bake-off and the necessity check score it."""
    doc, _ = read("p05_two_sizes")
    first, second = (one.pack for one in doc.lines)
    assert (first.count, second.count) == ("25", "20") and "1 BOX = 25 PCS" in first.doubt and "1 BOX = 20 PCS" in first.doubt
    assert "KM-3105" in second.doubt
    raw, _ = read("p05_two_sizes", settle=False)
    assert [one.pack.doubt for one in raw.lines] == [None, None] and [one.pack.count for one in raw.lines] == ["25", "20"]
    assert [one.price_basis for one in raw.lines] == [DocValue(), DocValue()]
    assert [one.price_basis for one in doc.lines] == [DocValue(value="1", origin="assumed")] * 2


@pytest.mark.parametrize("case", PACK_CASES, ids=lambda case: case.name)
def test_every_practice_confirmation_is_read_with_its_pack_size_as_expected_csv_says(case):
    """The nine made-up confirmations of aid/practice/packs, read by a model that copies what is printed and asked for the pack size: the line the
    comparison would read (the converted line where convert gives one, else the line as printed) has the quantity, unit and price of
    aid/practice/packs/expected.csv, no value of any line is uncertain, and a pack size is in doubt exactly where the expected reason says so."""
    doc, _ = read(case.name)
    wanted = [row for row in expected(PACKS) if row["file"] == f"{case.name}.pdf"]
    assert uncertain(doc) == []
    for number, (one, row) in enumerate(zip(doc.lines, wanted, strict=True)):
        order = order_line(case, number)
        places = max(2, len(order.unit_price.value.partition(".")[2]))
        read_line = convert(order, one, places) or one
        assert (read_line.item_code.value, read_line.quantity.value, read_line.unit.value, read_line.unit_price.value) == (
            row["item_code"], row["quantity"], row["unit"], row["price"]), (case.name, number)
        assert (one.pack is not None and one.pack.doubt is not None) == ("in doubt" in row["reason"]), (case.name, number)
        assert (one.pack is None) == (case.name == "p04_none"), (case.name, number)


# --- the pack size on a scan ---

MADE_SCANS: dict[str, tuple] = {}              # by name: the scans made so far, kept by the module so that the tests of the pipeline, which import the fixture, share them


@pytest.fixture(scope="session")
def scans(tmp_path_factory):
    """The made-up scan of a practice confirmation and its searchable copy, made once per test session with the real engine, lying side by side as a
    case holds them: a function from the name of a practice file (or of a case made in a test) to (original, copy, record)."""
    def scan(name: str, pdf: bytes | None = None):
        if name not in MADE_SCANS:
            folder = tmp_path_factory.mktemp(name)
            original = folder / f"{name}_scan.pdf"
            original.write_bytes(_picture_pdf(_rendered(pdf if pdf is not None else PACKS / f"{name}.pdf"), name))
            copy = folder / f"{name}_copy.pdf"
            MADE_SCANS[name] = (original, copy, searchable_copy(original, copy))
        return MADE_SCANS[name]
    return scan


def test_a_pack_size_read_from_a_scan_is_proven_on_the_line_of_the_copy_that_holds_it(scans):
    """The scan of the practice confirmation with the pack size in a column: the model reads the picture and gives the pack size with the whole line
    it stands on, and the copy's line holds it (text recognition read "1 BOX = 25 PCS" there at a confidence of 0.9 or more), so the pack size is
    proven, with that line of the copy as its source. It converts like the pack size of a PDF with text. The model is sent the original scan, byte
    for byte, with the instructions for a scan and then for the pack size."""
    original, copy, record = scans("p01_column")
    case, rows = case_named("p01_column"), extract_rows(copy)
    client = Says(printed_answer(case, rows))
    doc, _ = read_supplier_document(copy, client, pack_size=True)
    request = client.requests[0]
    assert request.pdf == original.read_bytes() and request.schema == reading_schema(pack_size=True)
    assert SCAN_MARKER not in request.system and "This document is a scan" in request.system and "`pack_size`" in request.system
    assert request.system.index("This document is a scan") < request.system.index("`pack_size`")
    size = doc.lines[0].pack
    assert size == PackSize(count="25", pack_unit="box", unit="pc", text="1 BOX = 25 PCS", source=SourceRef(page=1, line=8, text=rows[7].line.text))
    assert uncertain(doc) == [] and min(one.confidence for one in record.lines if one.line == 8) >= 0.9
    converted = convert(order_line(case), doc.lines[0], 2)
    assert (converted.quantity.value, converted.unit.value, converted.unit_price.value) == ("100", "pc", "2.00")


def test_a_pack_text_that_the_ocr_line_does_not_hold_is_in_doubt_and_does_not_convert(scans):
    """The model reads "1 BOX = 20 PCS" where the picture, and text recognition on it, say 25: the two readings of the picture disagree, so the pack
    size is not proven. It is in doubt, says that it was not proven on a line of the scan, and the line does not convert; the 25 that text recognition
    read does not take its place. No other value of the line is uncertain."""
    _, copy, _ = scans("p01_column")
    case, rows = case_named("p01_column"), extract_rows(copy)
    answer = printed_answer(case, rows, {1: ("1 BOX = 20 PCS", row_holding(rows, "KM-3101"))})
    doc, _ = read_supplier_document(copy, Says(answer), pack_size=True)
    size = doc.lines[0].pack
    assert (size.count, size.text) == ("20", "1 BOX = 20 PCS") and size.doubt is not None and "not proven" in size.doubt and "scan" in size.doubt
    assert convert(order_line(case), doc.lines[0], 2) is None and uncertain(doc) == []


def test_a_pack_size_that_only_text_recognition_read_does_not_convert(scans):
    """The model leaves the pack size out, though the picture prints it, and the copy's line holds it: only text recognition read it, and no second
    reading of the picture stands behind it, so the line is in doubt, says so, and does not convert."""
    _, copy, _ = scans("p01_column")
    case, rows = case_named("p01_column"), extract_rows(copy)
    answer = printed_answer(case, rows, {1: (None, None)})
    doc, _ = read_supplier_document(copy, Says(answer), pack_size=True)
    size = doc.lines[0].pack
    assert size.count == "25" and size.source.line == 8 and size.doubt is not None and "text recognition" in size.doubt and "AI service" in size.doubt
    assert convert(order_line(case), doc.lines[0], 2) is None
    plain, _ = read_supplier_document(copy, Says(answer))
    assert plain.lines[0].pack is None                                     # not asked: no pack, and no doubt


def test_a_pack_size_on_a_line_text_recognition_was_unsure_of_is_in_doubt(tmp_path, monkeypatch):
    """A line of the scan that text recognition read at less than 0.90 proves no value on it, the pack size included: it is in doubt, and the line is
    not converted. The line stays in the document, as every line does."""
    rows = [cells(100, "S31"), cells(200, "1", "KM-3101", "Bout", "4", "box", "50,00", "1", "BOX", "=", "25", "PCS", weak=(7,))]
    copy, record, _ = made(tmp_path, monkeypatch, rows)
    text = extract_rows(copy)
    printed = row_holding(text, "KM-3101")
    assert record.lines[1].confidence < 0.9
    answer = {"language": "nl", **{name: dict(NOTHING) for name in HEADER},
              "lines": [{"line_id": "1", "item_code": said("KM-3101", printed), "description": dict(NOTHING), "quantity": said("4", printed),
                         "unit": said("box", printed), "unit_price": said("50,00", printed), "price_basis": dict(NOTHING),
                         "discount_pct": dict(NOTHING), "net_price": dict(NOTHING), "delivery_date": dict(NOTHING),
                         "pack_size": said("1 BOX = 25 PCS", printed)}]}
    doc, _ = read_supplier_document(copy, Says(answer), pack_size=True)
    size = doc.lines[0].pack
    assert size.count == "25" and size.doubt is not None and "not proven" in size.doubt
    assert convert(order_line(case_named("p01_column")), doc.lines[0], 2) is None


def test_a_pack_size_printed_once_for_the_whole_document_is_proven_on_a_scan_by_the_line_that_states_it(scans):
    """A sentence above the table states the pack size for every line ("Packed per box of 25 pcs"): a model that gives it on each line, with the
    sentence as its source, is proven by the copy's line that holds the sentence, which holds no item code, as a price basis printed once is. The
    line converts."""
    case = PackCase("scan_sentence", "253110", "S40", (PackLine("KM-3110", "Ring M10", "100", "2.00", "4", "box", "50,00"),),
                    sentence="Packed per box of 25 pcs.")
    _, copy, _ = scans(case.name, _confirmation_pdf(case))
    rows = extract_rows(copy)
    assert any("Packed per box of 25 pcs" in row.line.text for row in rows), [row.line.text for row in rows]
    doc, _ = read_supplier_document(copy, Says(printed_answer(case, rows)), pack_size=True)
    size = doc.lines[0].pack
    assert (size.count, size.pack_unit, size.doubt) == ("25", "box", None) and "Packed per box of 25 pcs" in size.text
    assert uncertain(doc) == []
    converted = convert(order_line(case), doc.lines[0], 2)
    assert converted is not None and (converted.quantity.value, converted.unit_price.value) == ("100", "2.00")


# --- the lines a reading left out, asked once more (part 12e of P31), with the pack size (this task) ---

def halves(answer: dict) -> tuple[dict, dict]:
    """The answer of a model for a document of two lines as the two answers of a reading that left the second line out and of the request for it."""
    return {**answer, "lines": answer["lines"][:1]}, {**answer, "lines": answer["lines"][1:]}


def test_the_lines_asked_for_once_more_are_asked_for_their_pack_size_and_settled_with_the_reading():
    """p05_two_sizes holds one article on two lines, a box of 25 and a box of 20. The model's first reading has line 1 only, and the request for
    the lines of the article gives line 2. With `pack_size` the request is the request of the document with the pack size asked for (the same
    schema and instructions as the reading's, and the codes in the user text), and the reading that comes back is, line for line and value for
    value, the reading of a whole answer, with the pack sizes of both lines settled as in it: the two sizes for one article put both in doubt."""
    case, path = case_named("p05_two_sizes"), PACKS / "p05_two_sizes.pdf"
    whole = printed_answer(case, extract_rows(path))
    first, rest = halves(whole)
    client = Says(rest)
    merged, response = read_missing_lines(path, client, json.dumps(first), ["KM-3105"], pack_size=True)
    full, _ = read_supplier_document(path, Says(whole), pack_size=True)
    assert merged == full and [line.pack.count for line in merged.lines] == ["25", "20"]
    assert all(line.pack.doubt and "25" in line.pack.doubt and "20" in line.pack.doubt for line in merged.lines)
    [request] = client.requests
    assert request == reading_request(path, pack_size=True, codes=["KM-3105"]) and response.system == request.system
    assert "`pack_size`" in request.system and "pack_size" in json.dumps(request.schema) and "- KM-3105" in request.user_text.splitlines()


def test_the_lines_asked_for_once_more_are_not_asked_for_a_pack_size_that_the_reading_was_not_asked_for():
    """Without `pack_size` the request for the lines is the request it was before the pack size existed: its schema and instructions hold no pack
    size, and a pack size that the model gives all the same is never kept, as in a reading, so that no line of the merged reading has one."""
    case, path = case_named("p05_two_sizes"), PACKS / "p05_two_sizes.pdf"
    first, rest = halves(printed_answer(case, extract_rows(path)))
    client = Says(rest)
    merged, response = read_missing_lines(path, client, json.dumps(first), ["KM-3105"])
    [request] = client.requests
    assert request == reading_request(path, codes=["KM-3105"]) and "pack_size" not in json.dumps(request.schema)
    assert request.system == reading_request(path).system and response.system == request.system
    assert [line.pack for line in merged.lines] == [None, None]
