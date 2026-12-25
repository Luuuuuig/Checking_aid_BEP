"""Tests of what the review page says of a value that was read from a scan, of a line that was converted by its pack size, of a price that a
line total proved, and of a part of a combined line (package P31, Task 8 of its plan, with amendment 7 of 7 December 2026; aid/review/row_notes.py,
aid/review/app.py, aid/review/page.py).

The page says each of them beside the row it belongs to, in the decision panel and in the column Reden of the lists, in both languages, and as text:
what a document or a record holds is never read as Markdown or as HTML. A value read from a scan is marked "gelezen uit een scan", and its line on the
picture of the document is marked by the box that text recognition (OCR) found for it; a value that the proof of Task 5 refused shows both readings,
"OCR: 12,50, gelezen: 12,58", the text of the OCR line against what the AI service read. The made-up scans are the practice scans of aid/practice and
made-up confirmations scanned in the test, read by the real engine (Replaying of aid/tests/test_scan_checks.py, once per test session); the AI service
is a fake that gives the reading of a perfect reader. No test calls an AI service or the network."""
import io
import json
import re
from html import unescape
from pathlib import Path

import pytest
from PIL import Image

from aid.combined_lines import Combined, Part
from aid.comparison import Findings
from aid.pipeline import BASIS_DOUBT, ReviewItem, run_case
from aid.readers import ocr_text
from aid.readers.ocr_text import MIN_CONFIDENCE, OcrLine, ocr_record, searchable_copy
from aid.readers.pdf_text import line_boxes, render_page
from aid.review import row_notes, view_case
from aid.review.app import DPI, FlagRow, LineBasis, _bases, _doubted_lines, _marks, build_app, load_case_view, page_rows
from aid.review.i18n import STRINGS
from aid.review.page import PointGroup, _group_html, _point_html
from aid.schema import DocLine, DocValue, Document, SourceRef
from aid.sources.upload import open_upload_case
from aid.tests.conftest import deps
from aid.tests.helpers import answer_from_spec
from aid.tests.test_pack_pipeline import run_practice
from aid.tests.test_pipeline import amounts_run
from aid.tests.test_price_basis_page import ASSUMED, DOUBT_AMOUNT, made_case
from aid.tests.test_review import decision_rows, shown_state
from aid.tests.test_round2_frame import ONE_COLUMN, _rule
from aid.tests.test_scan_checks import PRACTICE, Misreading, ocr, run, said, scanned  # noqa: F401  (ocr and said are fixtures)

SCALE = DPI / 72                       # the pixels of a page image at DPI to a point
NL, EN = STRINGS["nl"], STRINGS["en"]
READ = {"nl": "De waarde van de leverancier is gelezen uit een scan", "en": "The supplier's value was read from a scan"}
SAID_DOUBT = "Het regelbedrag past bij prijseenheid per 100, maar de lezing gaf per 1"
NOT_CONFIRMED = {"nl": READ["nl"] + ", maar niet bevestigd door tekstherkenning (OCR)", "en": READ["en"] + ", but not confirmed by text recognition (OCR)"}
UNCHECKED = {"nl": READ["nl"] + ", maar kon niet worden gecontroleerd", "en": READ["en"] + ", but could not be checked"}
SENTENCE = {"nl": "4 box × 25 = 100 st, omgerekend met de verpakking op regel 8 (1 BOX = 25 PCS)",
            "en": "4 box × 25 = 100 pc, converted with the pack size on line 8 (1 BOX = 25 PCS)"}


def paragraphs(html: str, name: str) -> list[str]:
    """The text of each paragraph of the class ia-point-<name> of a point's block, with its tags taken off and its escapes undone."""
    return [unescape(re.sub(r"<[^>]+>", "", part)) for part in re.findall(rf'<p class="ia-point-{name}">(.*?)</p>', html)]


def blocks(d, case, language: str = "nl") -> dict[str, str]:
    """The HTML of each point as the review page of the dependencies `d` renders the case in the language, by item id: its block and its
    notes under the choices."""
    page = build_app(d)
    return {item_id: found.text for item_id, found in decision_rows(page, shown_state(page, case, language), language).items()}


def ocr_box(copy: Path, page: int, line: int) -> tuple[float, float, float, float]:
    """The box that OCR found for a line of the copy, in pixels of the page image at DPI."""
    found = next(one for one in ocr_record(copy).lines if (one.page, one.line) == (page, line))
    return tuple(value * SCALE for value in found.box)


def a_row(field: str = "price", line: str = "1", reason: str = "", **notes) -> FlagRow:
    """A row of a list without values, with these notes."""
    return FlagRow(item_id="RI1", field=field, line=line, po_value="", doc_value="", po_source="", doc_source="", thumbnail=None, reason=reason, **notes)


# --- a value read from a scan says so, and its line is marked by its OCR box ---

def test_a_value_read_from_a_scan_says_so(tmp_path, madeup_out, ocr):
    """MU07 as a sharp scan: the price of its one line is 14,00 against the order's 12,50, a difference that the buyer decides. The price was read
    from a scan, whose document is a searchable copy (ocr_record), so the row of the difference says so: the view holds a note of the value, and the
    decision panel and the column Reden of the list of the differences say that the supplier's value is "gelezen uit een scan" ("read from a scan"), as a paragraph of its own
    under the choices of the point in the panel. The same confirmation as a PDF with text says nothing of the kind."""
    scan = run(tmp_path / "scan", madeup_out, scanned(madeup_out / "MU07_conf.pdf", tmp_path / "scans" / "MU07_scan.pdf"), answer_from_spec("MU07"))
    view = load_case_view(scan.case, scan.deps.store)
    [flag] = view.flags
    assert (flag.item_id, flag.field, flag.reason) == ("RI1", "price", "price above threshold")
    [note] = flag.scans
    assert (note.line_id, note.name, note.read, note.why) == ("1", "price", "14,00", "read")
    assert (note.source.page, note.source.line) == (1, 8) and "14,00" in note.source.text
    assert page_rows([flag], "nl")[0][5] == f"{NL['reason:price above threshold']} · {READ['nl']}"
    assert page_rows([flag], "en")[0][5] == f"{EN['reason:price above threshold']} · {READ['en']}"
    for language in ("nl", "en"):
        html = blocks(scan.deps, scan.case, language)["RI1"]
        assert paragraphs(html, "scan") == [READ[language]]
        assert html.index('class="ia-point-reason"') < html.index('class="ia-point-values"') < html.index('class="ia-point-scan"')
    text = run(tmp_path / "text", madeup_out, madeup_out / "MU07_conf.pdf", answer_from_spec("MU07"))
    [plain] = load_case_view(text.case, text.deps.store).flags
    assert plain.scans == [] and page_rows([plain], "nl")[0][5] == NL["reason:price above threshold"]
    assert paragraphs(blocks(text.deps, text.case)["RI1"], "scan") == []


def test_the_line_of_a_value_from_a_scan_is_marked_by_its_ocr_box(tmp_path, madeup_out, ocr):
    """The page marks the line a difference was read from on the picture of the document. For a searchable copy the mark is the box that OCR found
    for that line, from the record beside the copy, and no longer the box of the invisible text that stands under the picture (which is level and as
    tall as its font): the mark lies on the line as it is printed on the picture, whatever the slant of the page. Without the OCR lines the same
    line is marked as any line of a PDF is."""
    scan = run(tmp_path / "scan", madeup_out, scanned(madeup_out / "MU07_conf.pdf", tmp_path / "scans" / "MU07_scan.pdf"), answer_from_spec("MU07"))
    view = load_case_view(scan.case, scan.deps.store)
    copy = scan.case.input_files[0]
    [mark] = view.doc_marks
    assert (mark.page, mark.item_id, mark.dashed) == (1, "RI1", False) and mark.box == pytest.approx(ocr_box(copy, 1, 8), abs=0.01)
    assert mark.box != pytest.approx(tuple(value * SCALE for value in line_boxes(copy).lines[1, 8]), abs=1.0)      # the text line's box is another
    slanted = tmp_path / "slanted.pdf"
    record = searchable_copy(PRACTICE / "s03_slant_MU10.pdf", slanted)
    pages, boxes = [render_page(slanted, 1, DPI)], line_boxes(slanted)
    marked = [(f"I{one.line}", DocValue(source=SourceRef(page=1, line=one.line, text=one.text))) for one in record.lines]
    found = {mark.item_id: mark.box for mark in _marks(slanted, pages, marked, {(one.page, one.line): one for one in record.lines})}
    assert len(found) == len(record.lines) > 3
    assert all(found[f"I{one.line}"] == pytest.approx(ocr_box(slanted, 1, one.line), abs=0.01) for one in record.lines)
    assert any(found[f"I{one.line}"] != pytest.approx(tuple(value * SCALE for value in boxes.lines[1, one.line]), abs=2.0) for one in record.lines)
    plain = _marks(slanted, pages, marked[:1], None)
    assert plain[0].box == pytest.approx(tuple(value * SCALE for value in boxes.lines[1, record.lines[0].line]), abs=0.01)


def test_a_line_of_a_text_layer_that_stayed_in_the_copy_is_marked_by_its_own_box(tmp_path, ocr):
    """A page with a text layer for its head and a picture for its table (the practice scan s07): the head stayed as text, and OCR has no line for
    it, so its mark is the box of its text line; a line of the table is an OCR line and gets its OCR box."""
    copy = tmp_path / "copy.pdf"
    record = searchable_copy(PRACTICE / "s07_head_text_MU01.pdf", copy)
    ocr_lines = {(one.page, one.line): one for one in record.lines}
    boxes = line_boxes(copy)
    head = next(number for page, number in sorted(boxes.lines) if (page, number) not in ocr_lines)
    table = min(number for page, number in ocr_lines)
    reads = [("RI1", DocValue(source=SourceRef(page=1, line=head, text="head"))), ("RI2", DocValue(source=SourceRef(page=1, line=table, text="row")))]
    found = {mark.item_id: mark.box for mark in _marks(copy, [render_page(copy, 1, DPI)], reads, ocr_lines)}
    assert found["RI1"] == pytest.approx(tuple(value * SCALE for value in boxes.lines[1, head]), abs=0.01)
    assert found["RI2"] == pytest.approx(ocr_box(copy, 1, table), abs=0.01)


def test_an_ocr_box_never_leaves_the_page(tmp_path):
    """The box of an OCR line can reach a point or two over the edge of the page (the engine's boxes are of a picture, which a rounding or a slant puts
    over its border): the mark is cut to the page image, never dropped and never drawn outside it. A box with nothing left on the page is no mark."""
    copy = tmp_path / "copy.pdf"
    Image.new("RGB", (800, 1000), "white").save(tmp_path / "page.png")
    searchable_copy(tmp_path / "page.png", copy)
    width, height = 800 * 72 / ocr_text.DPI, 1000 * 72 / ocr_text.DPI
    pages = [render_page(copy, 1, DPI)]
    lines = {(1, 1): OcrLine(page=1, line=1, text="over the edge", box=(-3.0, height - 6.0, width + 4.0, height + 5.0), confidence=0.99),
             (1, 2): OcrLine(page=1, line=2, text="off the page", box=(width + 10.0, 5.0, width + 40.0, 15.0), confidence=0.99)}
    reads = [(f"RI{n}", DocValue(source=SourceRef(page=1, line=n, text="x"))) for n in (1, 2)]
    [mark] = _marks(copy, pages, reads, lines)
    image_width, image_height = Image.open(io.BytesIO(pages[0])).size
    assert mark.item_id == "RI1" and mark.box == pytest.approx((0.0, (height - 6.0) * SCALE, image_width, image_height), abs=1.0)


# --- a value the proof refused shows both readings ---

def refused(tmp_path, madeup_out, field: str = "unit_price", read: str = "12,58"):
    """The practice scan s01 of MU01 (the order 250101, whose lines print 12,50 each), read by a service that gives the right reading but for one
    value of line 2, which it gives as `read` where the scan prints another (the technique of aid/tests/test_scan_checks.py): the engine reads the line
    as printed, the proof refuses the value, and the buyer gets that one item."""
    given = json.loads(answer_from_spec("MU01"))
    given["lines"][1][field]["text"] = read
    return run(tmp_path, madeup_out, PRACTICE / "s01_sharp_MU01.pdf", json.dumps(given))


def test_a_value_the_proof_refused_shows_both_readings(tmp_path, madeup_out, ocr):
    """Amendment 7. The scan prints 12,50 for line 2 and the service says 12,58 (a digit misread, or a digit OCR misread: only the two readings tell).
    The value is uncertain and the buyer gets that one item, "Bron onleesbaar of niet gecontroleerd". The page shows both readings, the part of the OCR
    line that reads like the value and what the service read: "OCR: 12,50, gelezen: 12,58" in Dutch, "OCR: 12,50, read: 12,58" in English, under the
    reason in the decision panel and after it in the column Reden, and marks the line of the value on the picture by its OCR box, with the number of
    its point."""
    ran = refused(tmp_path, madeup_out)
    view = load_case_view(ran.case, ran.deps.store)
    [row] = view.uncompared
    assert (row.item_id, row.field, row.line, row.reason) == ("RI1", "price", "2", "unreadable or unverified source") and row.po_value == row.doc_value == ""
    [note] = row.scans
    assert (note.line_id, note.name, note.read, note.why, note.ocr) == ("2", "unit_price", "12,58", "differs", "12,50")
    assert note.confidence >= MIN_CONFIDENCE and "12,50" in note.source.text and (note.source.page, note.source.line) == (1, 9)
    both = {"nl": "OCR: 12,50, gelezen: 12,58", "en": "OCR: 12,50, read: 12,58"}
    for language in ("nl", "en"):
        said_in = f"{NOT_CONFIRMED[language]}. {both[language]}"
        assert paragraphs(blocks(ran.deps, ran.case, language)["RI1"], "scan") == [said_in]
        assert page_rows(view.uncompared, language)[0][5] == f"{STRINGS[language]['reason:unreadable or unverified source']} · {said_in}"
    [mark] = [mark for mark in view.doc_marks if mark.item_id == "RI1"]
    assert mark.page == 1 and mark.box == pytest.approx(ocr_box(ran.case.input_files[0], 1, 9), abs=0.01)
    assert view.flags == [] and all(row.scans == [] for row in view.matches)       # what agrees says nothing of a scan: the page would say it on every row


def test_a_digit_ocr_read_otherwise_in_an_item_code_is_shown_in_the_block_of_the_line_it_could_not_pair(tmp_path, madeup_out, ocr, monkeypatch):
    """The service reads the item code KM-1002 on line 2 of s01 and OCR reads KM-1082 (a blurred digit): the code is not proven, the line is no pair
    by code and is one point, "Regel 2: niet gekoppeld", of the case. Its block shows both readings of the code, "OCR: KM-1082, gelezen: KM-1002",
    once for the whole point though five items belong to it, and marks the line on the picture, dashed, by its OCR box."""
    monkeypatch.setattr(ocr_text, "_engine", lambda: Misreading(ocr, {"KM-1002": "KM-1082"}))
    ran = run(tmp_path, madeup_out, PRACTICE / "s01_sharp_MU01.pdf", answer_from_spec("MU01"))
    view = load_case_view(ran.case, ran.deps.store)
    assert sorted(view.unpaired) == ["RI1", "RI2", "RI3", "RI4", "RI5"] and all(row.scans for row in view.uncompared)
    group = PointGroup(number=1, item_ids=tuple(view.unpaired), line=2, cause="unsure")
    for language, said_in in (("nl", "OCR: KM-1082, gelezen: KM-1002"), ("en", "OCR: KM-1082, read: KM-1002")):
        html = _group_html(group, {}, language, view.uncompared)
        assert [unescape(part) for part in re.findall(r'<p class="ia-point-scan">(.*?)</p>', html)] == [f"{NOT_CONFIRMED[language]}. {said_in}"]
    [mark] = view.doc_marks                                                  # the line once, by the OCR line that holds the code
    assert (mark.item_id, mark.dashed) == ("RI1", True) and mark.box == pytest.approx(ocr_box(ran.case.input_files[0], 1, 9), abs=0.01)


@pytest.mark.parametrize("read, line, found", [
    ("20457", "1 KM-0501 6 st 20657 1 16-11-2026", "20657"),                   # one digit: the amendment's own example
    ("27,98", "1 KM-0501 Filterelement 6 st 27,90 1 16-11-2026", "27,90"),
    ("KM-1002", "2 KM-1082 Filterelement 4 st 12,50", "KM-1082"),
    ("18-11-2026", "1 KM-0501 6 st 27,90 1 16-11-2026", "16-11-2026"),
    ("1 000,00", "1 KM-0501 6 st 1 080,00 16-11-2026", "1 080,00"),             # a value of two words is looked for in windows of two
    ("40", "2 KM-1002 Filterelement 4 st 12,50", "4"),
    ("4", "2 KM-1002 Filterelement 6 st 12,50", None),                         # nothing on the line reads like it
    ("12,58", "2 KM-1002 Filterelement 4 st 12,50 12,59", None),               # two parts read as much like it: no guess
    ("12,50", "", None), ("", "2 KM-1002 4 st", None)])
def test_ocr_reading_finds_the_part_of_the_line_that_reads_like_the_value(read, line, found):
    """The OCR line is one text, and the value is a part of it. The part that reads like the value is the window of as many words as the value has
    whose letters are the most alike (at least half), as it was read; where nothing reads like it, or two different parts read as much like it, there
    is none and the page shows the whole line instead of a guess."""
    assert row_notes.ocr_reading(read, line) == found


def test_a_part_of_the_line_that_is_another_value_of_the_line_is_never_the_ocr_reading_of_the_value():
    """The position of the line is "4" and the service read the quantity as "4", while OCR read the quantity as another number: the position is not the
    OCR reading of the quantity, which no part of the line reads like then. The texts of the other values of the line are left out of the search."""
    others = {"4", "km-1004", "muffe", "12,50"}
    assert row_notes.ocr_reading("4", "4 KM-1004 Muffe 6 st 12,50", others) is None
    assert row_notes.ocr_reading("4", "4 KM-1004 Muffe 4 st 12,50", others) is None
    assert row_notes.ocr_reading("4", "4 KM-1004 Muffe 4 st 12,50") == "4"


def test_a_line_ocr_was_unsure_of_says_how_unsure_it_was():
    """A value that stands on a line OCR read below MIN_CONFIDENCE is refused though the readings may agree: the note keeps the confidence, and the
    page says how unsure OCR was after the two readings."""
    line = OcrLine(page=1, line=9, text="3 KM-1003 Filterelement 6 s 12,50", box=(48.0, 200.0, 400.0, 212.0), confidence=0.46)
    value = DocValue(value="pc", text="st", source=SourceRef(page=1, line=9, text=line.text), uncertain=True)
    note = row_notes.refused_note("3", "unit", value, {(1, 9): line}, set())
    assert (note.read, note.ocr, note.why, note.confidence) == ("st", "s", "differs", 0.46)
    row = a_row("unit", "3", "unreadable or unverified source", scans=[note])
    assert page_rows([row], "nl")[0][5].endswith(f"{NOT_CONFIRMED['nl']}. OCR: s, gelezen: st. OCR was niet zeker van deze regel (46%)")
    assert page_rows([row], "en")[0][5].endswith(f"{NOT_CONFIRMED['en']}. OCR: s, read: st. OCR was not sure of this line (46%)")
    same = value.model_copy(update={"text": "s"})                                   # both read "s": the readings agree and the line is unsure
    agreeing = row_notes.refused_note("3", "unit", same, {(1, 9): line}, set())
    assert (agreeing.ocr, agreeing.why) == ("s", "unproven")
    for language, unsure in (("nl", "OCR was niet zeker van deze regel (46%)"), ("en", "OCR was not sure of this line (46%)")):
        assert page_rows([row.model_copy(update={"scans": [agreeing]})], language)[0][5].endswith(f"{UNCHECKED[language]}. {unsure}")
    sure = row_notes.refused_note("3", "unit", same, {(1, 9): line.model_copy(update={"confidence": 0.99})}, set())      # sure of the line, the same text
    assert sure.why == "unproven" and page_rows([row.model_copy(update={"scans": [sure]})], "nl")[0][5].endswith(f" · {UNCHECKED['nl']}")


def test_a_basis_in_doubt_is_the_settlements_and_no_refusal_of_the_proof_of_the_scan():
    """A price basis that the line amount or the column title contradicts is marked uncertain by the settlement of the price basis (it is "in doubt"),
    not refused by the proof of the scan: it has a note of its own on the page (basis_text), and no "OCR: ..., gelezen: ..." of the scan."""
    from aid.tests.test_price_basis_page import DOUBT_TITLE
    line = OcrLine(page=1, line=3, text=DOUBT_TITLE.source.text, box=(48.0, 200.0, 400.0, 212.0), confidence=0.99)
    assert DOUBT_TITLE.uncertain and DOUBT_TITLE.doubt is not None
    assert row_notes.refused_note("1", "price_basis", DOUBT_TITLE, {(1, 3): line}, set()) is None
    assert row_notes.refused_note("1", "price_basis", DOUBT_TITLE.model_copy(update={"doubt": None}), {(1, 3): line}, set()) is not None


def test_the_language_switch_says_the_notes_of_the_lists_in_the_other_language(tmp_path, madeup_out, ocr):
    """The tables of the lists are made again by the switch from the rows the page keeps for the case (their notes included), so that the column Reden
    says what the scan, the pack size and the line total say in the language the page is switched to, with no listener added for it."""
    ran = refused(tmp_path, madeup_out)
    page = build_app(ran.deps)
    state = shown_state(page, ran.case, "nl")
    [relabel] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "relabel"]
    said_in = {language: relabel.fn(language, ran.case.case_id, state)[13]["data"][0][5] for language in ("nl", "en")}
    assert said_in["nl"].endswith(f"{NOT_CONFIRMED['nl']}. OCR: 12,50, gelezen: 12,58")
    assert said_in["en"].endswith(f"{NOT_CONFIRMED['en']}. OCR: 12,50, read: 12,58")


def test_a_value_that_stands_on_no_line_ocr_read_has_no_ocr_reading_to_show():
    """A value whose source is no line that OCR read (a line of a text layer that stayed, or the line the model named when its quote found none or
    several lines, whose text is none of the lines') has nothing to put beside it: no note, and the item says what it said before."""
    line = OcrLine(page=1, line=9, text="2 KM-1002 Filterelement 4 st 12,50", box=(48.0, 200.0, 400.0, 212.0), confidence=0.99)
    own = {(1, 9): line}
    elsewhere = DocValue(value="12.58", text="12,58", source=SourceRef(page=1, line=3, text="Datum: 22.10.2026"), uncertain=True)
    quoted = DocValue(value="12.58", text="12,58", source=SourceRef(page=1, line=9, text="Filterelement 4 st 12,58"), uncertain=True)    # the model's quote
    assert row_notes.refused_note("2", "unit_price", elsewhere, own, set()) is None
    assert row_notes.refused_note("2", "unit_price", quoted, own, set()) is None
    assert row_notes.refused_note("2", "unit_price", quoted.model_copy(update={"source": None}), own, set()) is None
    assert row_notes.refused_note("2", "unit_price", quoted.model_copy(update={"uncertain": False}), own, set()) is None      # a certain value is no refusal
    assert row_notes.read_note("2", "unit_price", quoted, own) is None and row_notes.read_note("2", "unit_price", elsewhere, own) is None
    assert row_notes.read_note("2", "unit_price", quoted.model_copy(update={"uncertain": False}), own).why == "read"


def test_the_words_of_a_scan_are_shown_as_text_and_never_as_markup():
    """The text of an OCR line, the value the service read and the part of the line that reads like it come from a document: the point's block escapes
    them as HTML and the column Reden shows them as they are, whatever marks they hold."""
    note = row_notes.ScanNote(line_id="1", name="unit_price", read="<b>*12,58*</b>", source=SourceRef(page=1, line=9, text="[x](y) <i>1</i> `2`"),
                              why="differs", ocr=None, confidence=0.99)
    row = a_row(reason="unreadable or unverified source", scans=[note])
    html = _point_html(row, "nl", 1)
    assert "<b>" not in html and "<i>" not in html and "&lt;b&gt;*12,58*&lt;/b&gt;" in html and "&lt;i&gt;1&lt;/i&gt;" in html
    assert paragraphs(html, "scan") == [f"{NOT_CONFIRMED['nl']}. OCR-regel: [x](y) <i>1</i> `2`; gelezen: <b>*12,58*</b>"]
    assert page_rows([row], "en")[0][5].endswith("OCR line: [x](y) <i>1</i> `2`; read: <b>*12,58*</b>")


# --- a line converted by its pack size ---

def test_a_converted_line_shows_its_conversion_in_both_languages(tmp_path, madeup_out):
    """p09 of the practice set: 4 boxes at 52,50 with "1 BOX = 25 PCS" on the row of the line (text line 8), against the order's 100 pieces at 2,00.
    The price per piece is 2,10, a difference the buyer decides. The row of that difference says how the line was read in pieces, as the design has it,
    "4 box × 25 = 100 st, omgerekend met de verpakking op regel 8 (1 BOX = 25 PCS)": in the point's block as a paragraph of its own under the choices,
    and in the column Reden of the list, in Dutch and in English. What the line printed (4, box) and the pack size (25, its text, its line) come
    from step 05_pack_size.json, the pieces from the converted line. The quantity and the unit of that line, which matched in pieces, say it too."""
    c, result, _ = run_practice(tmp_path, madeup_out, "p09_differs")
    view = load_case_view(c, None)
    [flag] = view.flags
    [note] = flag.packs
    assert (note.line_id, note.po_line_id, note.converted, note.printed_quantity, note.printed_unit, note.count, note.quantity, note.unit,
            note.pack_text, note.pack_line) == ("1", "1", True, "4", "box", "25", "100", "pc", "1 BOX = 25 PCS", 8)
    page = deps(tmp_path, madeup_out)
    for language in ("nl", "en"):
        assert page_rows([flag], language)[0][5].endswith(f" · {SENTENCE[language]}")
        html = blocks(page, c, language)["RI1"]
        assert paragraphs(html, "pack") == [SENTENCE[language]]
        assert html.index('class="ia-point-reason"') < html.index('class="ia-point-values"') < html.index('class="ia-point-pack"')
    assert [(row.field, row.packs) for row in view.matches] == [("quantity", [note]), ("unit", [note]), ("delivery_date", []), ("line_presence", []),
                                                                ("required_info", [])]
    assert [page_rows([row], "nl")[0][5] for row in view.matches[:2]] == [SENTENCE["nl"]] * 2


def test_a_converted_line_that_matched_says_how_in_the_list_of_what_agrees(tmp_path, madeup_out):
    """p01 of the practice set: 4 boxes at 50,00 with "1 BOX = 25 PCS" in a column of its own, 100 pieces at 2,00 on the order. Everything matches
    and the case closes, so the buyer has no point; the list of what agrees says, beside the price, the quantity and the unit of the line, how
    the line was read in pieces, and not beside its other values. The pack size that a title states for the whole document says it for every line in
    that pack (p03: "Verpakt per doos van 25 st" on text line 7)."""
    c, result, _ = run_practice(tmp_path, madeup_out, "p01_column")
    view = load_case_view(c, None)
    assert result.status == "closed" and view.flags == [] and view.uncompared == []
    said_on = {row.field: page_rows([row], "nl")[0][5] for row in view.matches}
    assert {field: said for field, said in said_on.items() if field in ("quantity", "unit")} == {"quantity": SENTENCE["nl"], "unit": SENTENCE["nl"]}
    assert said_on["price"] == f"{NL['basis:assumed'].format(basis='1', converted='')} · {SENTENCE['nl']}"      # after what it says of its price basis
    assert {said_on[field] for field in ("delivery_date", "line_presence", "required_info")} == {""}
    c, _, _ = run_practice(tmp_path / "title", madeup_out, "p03_sentence")
    price = next(row for row in load_case_view(c, None).matches if row.field == "quantity")
    assert page_rows([price], "nl")[0][5] == "4 doos × 25 = 100 st, omgerekend met de verpakking op regel 7 (Verpakt per doos van 25 st)"
    assert page_rows([price], "en")[0][5] == "4 doos × 25 = 100 pc, converted with the pack size on line 7 (Verpakt per doos van 25 st)"


@pytest.mark.parametrize("name, nl, en", [
    ("p06_half_box", "Niet omgerekend met de verpakking op regel 8 (1 BOX = 25 PCS): 4,5 doos van 25 is 112,5 stuks, wat geen heel aantal stuks is",
     "Not converted with the pack size on line 8 (1 BOX = 25 PCS): 4.5 box of 25 is 112.5 pieces, which is no whole number of pieces"),
    ("p07_not_exact", "Niet omgerekend met de verpakking op regel 8 (1 BOX = 3 PCS): de prijs per eenheid 50,00 per doos gedeeld door 3 is geen "
                      "exacte prijs per stuk met 2 decimalen, de precisie van de prijs op de inkooporder, en de assistent rondt nooit een prijs af",
     "Not converted with the pack size on line 8 (1 BOX = 3 PCS): the unit price 50.00 per box divided by 3 is not an exact price per piece at 2 "
     "decimals, the precision of the order's price, and the aid never rounds a price"),
    ("p08_amount", "Niet omgerekend met de verpakking op regel 8 (1 BOX = 25 PCS): de verpakking is in twijfel: het regelbedrag 200,00 is niet de "
                   "hoeveelheid 100 maal de prijs 50,00 (dat is 5000,00), dus de hoeveelheid of de prijs staat misschien niet per doos",
     "Not converted with the pack size on line 8 (1 BOX = 25 PCS): the pack size is in doubt: the line amount 200,00 is not the quantity 100 times "
     "the price 50,00 (that is 5000.00), so the quantity or the price may not be per box")])
def test_a_line_left_unconverted_shows_its_reason_in_words(tmp_path, madeup_out, name, nl, en):
    """A line with a pack size that did not convert goes to the buyer as it always did, with the unit, the price and the quantity as three items, and
    each of them now says why the aid did not convert it, in words: the reason that step 05_pack_size.json holds, which names the document's own
    text, put in Dutch where the reason has one of the fixed forms of aid/readers/pack_size.py (a half box, a price that does not divide exactly, a
    price stated per piece, no quantity, a count that is no number), and, behind a Dutch lead, where it is a doubt of the pack size, reason by reason
    in Dutch as well (pack_doubt; the document's own words as they stand),
    which names both sizes and where each stands. Every row of the unit, the price and the quantity of the line says it, once."""
    c, result, _ = run_practice(tmp_path, madeup_out, name)
    view = load_case_view(c, None)
    rows = [row for row in (*view.flags, *view.uncompared) if row.field in ("price", "quantity", "unit")]
    assert len(rows) == 3 and all([note.converted for note in row.packs] == [False] for row in rows)
    assert all(page_rows([row], "nl")[0][5].endswith(f" · {nl}") for row in rows) and all(page_rows([row], "en")[0][5].endswith(f" · {en}") for row in rows)
    page = deps(tmp_path, madeup_out)
    for language, said_in in (("nl", nl), ("en", en)):
        shown = blocks(page, c, language)
        assert {item_id: paragraphs(html, "pack") for item_id, html in shown.items()} == {"RI1": [said_in], "RI2": [said_in]}


def test_the_reasons_of_the_pack_size_are_put_in_dutch_by_their_form_and_left_as_they_stand_otherwise():
    """Every reason that refusal of aid/readers/pack_size.py gives, each of its forms, has its Dutch words; a reason that has none of them (one a later
    version gives) and a doubt stay as they stand, so that no reason is ever lost for want of a translation."""
    from aid.review.page import pack_reason
    cases = {
        "the count of the pack size, '25', is no whole number above zero": "het aantal van de verpakking, '25', is geen heel getal boven nul",
        "a price of the line is stated per piece ('per st'), so dividing it by the pack size would count the pack size twice":
            "een prijs van de regel staat per stuk ('per st'), dus delen door de verpakking zou de verpakking twee keer tellen",
        "the line states no quantity that can be converted": "de regel noemt geen hoeveelheid die kan worden omgerekend",
        "0.5 pack of 25 is 12.5 pieces, which is no whole number of pieces": "0,5 verpakking van 25 is 12,5 stuks, wat geen heel aantal stuks is",
        "the net price 2.50 per box divided by 4 is not an exact price per piece at 3 decimals, the precision of the order's price, and the aid "
        "never rounds a price": "de nettoprijs 2,50 per doos gedeeld door 4 is geen exacte prijs per stuk met 3 decimalen, de precisie van de prijs "
                                "op de inkooporder, en de assistent rondt nooit een prijs af",
        "the unit price 50.00 per box divided by 3 is not an exact price per piece at 1 decimal, the precision of the order's price, and the aid "
        "never rounds a price": "de prijs per eenheid 50,00 per doos gedeeld door 3 is geen exacte prijs per stuk met 1 decimaal, de precisie van de "
                                "prijs op de inkooporder, en de assistent rondt nooit een prijs af",
        "the pack size is in doubt: two pack sizes for article KM-3105: 1 BOX = 25 PCS on line 1 and 1 BOX = 20 PCS on line 2":
            "de verpakking is in twijfel: twee verpakkingen voor artikel KM-3105: 1 BOX = 25 PCS op regel 1 en 1 BOX = 20 PCS op regel 2",
        "something a later version says": "something a later version says"}
    for english, dutch in cases.items():
        assert pack_reason(english, "nl") == dutch and pack_reason(english, "en") == english


def test_every_doubt_of_a_pack_size_is_said_in_dutch_on_the_dutch_page():
    """Second reader's finding 8. pack_reason gave "de verpakking is in twijfel: the line also states 12 PCS, ..." on the Dutch page: the lead
    was Dutch and the doubt English. Every reason that aid/readers/pack_size.py gives for a pack size in doubt (twelve forms, each quoting the
    document) is said in Dutch, with the document's own words, places and codes as they stand, and in English as the reason says itself. The doubts
    are the ones settle gives here (each form once, the ones that join several included), so that a form that settle gains and the page does not
    know shows as English in this test; and the keys of the forms are the same in both languages."""
    from aid.readers.pack_size import settle
    from aid.review.page import _PACK_DOUBTS, _pack_doubt_parts, pack_doubt, pack_reason
    from aid.tests.test_pack_size import (case_named, document_of, drawn, pack, read_line, reading_of, row_at, source_of)
    doubts = []

    def of(document, rows, **given) -> list[str]:
        return [one.pack.doubt for one in settle(document, rows, **given).lines if one.pack is not None and one.pack.doubt is not None]
    for name in ("p05_two_sizes", "p08_amount"):                        # two sizes of one article on two lines, and an amount that disagrees
        doubts += of(*reading_of(case_named(name)))
    doc, rows = reading_of(case_named("p01_column"))                    # the unproven sizes and the reader's size against the row's
    good = pack(source=source_of(row_at(rows, 8)))
    for size, shown in ((good.model_copy(update={"source": source_of(row_at(rows, 3))}), rows), (good.model_copy(update={"source": None}), rows),
                        (good, []), (good.model_copy(update={"count": "20"}), rows), (good.model_copy(update={"count": "20", "text": "1 BOX = 20 PCS"}), rows)):
        given = doc.model_copy(deep=True)
        given.lines[0].pack = size
        doubts += of(given, shown)
    doubts += of(doc, rows, ocr_lines={(1, 8)})                         # a size only text recognition read
    sentence = "Verpakt per doos van 25 st."                            # a sentence against a line, and two sentences against each other
    drawn_rows = drawn("Orderbevestiging", sentence, "Pos Artikel Aantal Eenheid Prijs Verpakking", "1 KM-1 4 box 50,00",
                       "2 KM-2 2 box 40,00 1 BOX = 20 PCS", "Verpakt per doos van 20 st.")
    lines = [read_line(drawn_rows, number, str(number - 3), code, quantity, "box", price)
             for number, code, quantity, price in ((4, "KM-1", "4", "50,00"), (5, "KM-2", "2", "40,00"))]
    doubts += of(document_of(*lines), drawn_rows)
    against = drawn("Orderbevestiging", sentence, "Pos Artikel Aantal Eenheid Prijs Verpakking", "1 KM-1 4 box 50,00",
                    "2 KM-2 2 box 40,00 1 BOX = 20 PCS", "3 KM-3 2 box 50,00 1 BOX = 25 PCS")
    doubts += of(document_of(*[read_line(against, number, str(number - 3), code, quantity, "box", price)
                               for number, code, quantity, price in ((4, "KM-1", "4", "50,00"), (5, "KM-2", "2", "40,00"), (6, "KM-3", "2", "50,00"))]), against)
    two_rows = drawn("Pos Artikel Aantal Eenheid Prijs Verpakking", "1 KM-1 4 box 50,00 1 BOX = 25 PCS doos à 20 st")   # a row that states two sizes
    doubts += of(document_of(read_line(two_rows, 2, "1", "KM-1", "4", "box", "50,00")), two_rows)
    forms = {form for doubt in doubts for form, _, _ in _pack_doubt_parts(doubt)}
    assert None not in forms and forms == {form for form, _ in _PACK_DOUBTS}, (forms, doubts)
    english = re.compile(r"\b(?:the|line|states|stands|stand|pack|size|sizes|does|not|only|text|page|price|amount|quantity|times|that"
                         r"|and|but|for|on|article)\b")
    for doubt in doubts:
        said = pack_doubt(doubt, "nl")
        assert not english.findall(re.sub(r"[A-Z][A-Z0-9 =.-]*", "", said)), (doubt, said)           # no English word is left outside the document's words
        assert pack_doubt(doubt, "en") == doubt and pack_reason(f"the pack size is in doubt: {doubt}", "nl") == f"de verpakking is in twijfel: {said}"
    assert all(STRINGS["nl"].keys() >= {f"pack_doubt:{form}"} and f"pack_doubt:{form}" in STRINGS["en"] for form, _ in _PACK_DOUBTS)
    unknown = "the pack size is in doubt: the line also states 12 PCS, not 1 BOX = 25 PCS; something a later version says"
    assert pack_reason(unknown, "nl") == ("de verpakking is in twijfel: de regel noemt ook 12 PCS, niet 1 BOX = 25 PCS; something a later version says")
    assert pack_reason("the pack size is in doubt: the line also states 12 PCS, not 1 BOX = 25 PCS", "en").endswith("not 1 BOX = 25 PCS")


def test_a_reason_and_a_pack_size_from_a_document_are_shown_as_text_and_never_as_markup():
    """The reason of a line that did not convert, and the text of its pack size, quote the document: the point's block escapes them as HTML and the
    column Reden shows them as they are, with the marks of Markdown and HTML in them."""
    note = row_notes.PackNote(line_id="1", po_line_id="1", converted=False, pack_text="1 BOX = <b>25</b> *PCS*", pack_line=8,
                              reason="the pack size is in doubt: <script>alert(1)</script> [x](y) `z`")
    row = a_row("quantity", reason="unknown unit conversion", packs=[note])
    html = _point_html(row, "nl", 1)
    assert "<script>" not in html and "<b>" not in html and "&lt;script&gt;" in html and "&lt;b&gt;25&lt;/b&gt;" in html
    assert paragraphs(html, "pack") == ["Niet omgerekend met de verpakking op regel 8 (1 BOX = <b>25</b> *PCS*): de verpakking is in twijfel: "
                                        "<script>alert(1)</script> [x](y) `z`"]
    assert page_rows([row], "en")[0][5].endswith("Not converted with the pack size on line 8 (1 BOX = <b>25</b> *PCS*): the pack size is in doubt: "
                                                "<script>alert(1)</script> [x](y) `z`")


def test_a_row_of_several_document_lines_names_the_line_of_each_note():
    """A row that stands for several lines of the document (the parts of a split) names the line of each of its notes, as the sentences of the price
    basis do; a row of one line does not."""
    one = lambda line_id: row_notes.PackNote(line_id=line_id, po_line_id="1", converted=True, printed_quantity="2", printed_unit="doos", count="10",
                                            quantity="20", unit="pc", pack_text="doos à 10 st", pack_line=3)
    row = a_row("quantity", reason="", packs=[one("1"), one("2")])
    assert page_rows([row], "nl")[0][5] == ("Regel 1: 2 doos × 10 = 20 st, omgerekend met de verpakking op regel 3 (doos à 10 st) · "
                                           "Regel 2: 2 doos × 10 = 20 st, omgerekend met de verpakking op regel 3 (doos à 10 st)")
    assert page_rows([a_row("quantity", packs=[one("1")])], "nl")[0][5] == "2 doos × 10 = 20 st, omgerekend met de verpakking op regel 3 (doos à 10 st)"


def test_the_rows_of_a_case_without_a_conversion_say_nothing_of_one(tmp_path, madeup_out):
    """With pack_size_conversion off a case holds no step 05_pack_size and no row says anything of a pack size; a step that cannot be read, or whose
    entries are not what the pipeline writes, is no fault of the page: no note, and the rest of the case is shown as it was."""
    c, _, _ = run_practice(tmp_path, madeup_out, "p09_differs", on=False)
    view = load_case_view(c, None)
    assert all(row.packs == [] for row in (*view.flags, *view.matches, *view.uncompared))
    c, _, _ = run_practice(tmp_path / "on", madeup_out, "p09_differs")
    step = c.root / "steps" / "05_pack_size.json"
    view = load_case_view(c, None)
    assert [bool(row.packs) for row in (*view.flags, *view.matches)] == [True, True, True, False, False, False]
    for broken in ("", "{", "[]", "null", '{"converted": 3}', '{"converted": [{"line_id": "1"}], "left": [7]}'):
        step.write_text(broken, encoding="utf-8")
        view = load_case_view(c, None)
        assert all(row.packs == [] for row in (*view.flags, *view.matches)) and len(view.flags) == 1, broken


# --- a price that a line total proved ---

def test_a_price_proven_by_a_line_total_says_so_beside_its_row(tmp_path, madeup_out):
    """a01 of the practice set: two lines print a total and no price, 6 pieces at 27,90 (167,40) and 500 pieces at 4,50 per 100 (22,50). With
    proven_by_amounts on each price is the order's and matches, and the row of that match in the list of what agrees says how it was proven, beside the
    price of its line: "bewezen met het regelbedrag 167,40" ("proven by the line total 167.40"), with the amount in the form of the language. No other
    row says it. With the setting off the lines stay "total only" and no row says it; a total that is a cent beside the sum proves nothing and none says
    it either."""
    d, c, r = amounts_run(tmp_path, madeup_out, "a01_total_equals")
    view = load_case_view(c, d.store)
    price = {row.line: row for row in view.matches if row.field == "price"}
    assert [(note.line_id, note.po_line_id, note.amount) for row in price.values() for note in row.totals] == [("1", "1", "167.40"), ("2", "2", "22.50")]
    assert [page_rows([price[line]], "nl")[0][5] for line in ("1", "2")] == ["bewezen met het regelbedrag 167,40", "bewezen met het regelbedrag 22,50"]
    assert [page_rows([price[line]], "en")[0][5] for line in ("1", "2")] == ["proven by the line total 167.40", "proven by the line total 22.50"]
    assert all(row.totals == [] for row in view.matches if row.field != "price")
    d, c, r = amounts_run(tmp_path / "off", madeup_out, "a01_total_equals", on=False)
    assert all(row.totals == [] for row in (*load_case_view(c, d.store).uncompared, *load_case_view(c, d.store).matches))
    d, c, r = amounts_run(tmp_path / "cent", madeup_out, "a02_one_cent_off")
    view = load_case_view(c, d.store)
    assert [(row.field, row.line, [note.amount for note in row.totals]) for row in (*view.flags, *view.matches, *view.uncompared) if row.totals] == [
        ("price", "2", ["50.00"])]                                                    # line 2 prints 50,00 for 4 at 12,50; line 1 prints 167,41
    [left] = view.uncompared
    assert (left.field, left.line, left.reason, left.totals) == ("price", "1", "total only", []) and page_rows([left], "nl")[0][5] == NL["reason:total only"]


def test_a_step_of_the_amounts_that_cannot_be_read_gives_no_note(tmp_path, madeup_out):
    """A step 05_amounts that is not there, or cannot be read as the pipeline writes it, is no fault of the page: no row says anything of a total."""
    d, c, r = amounts_run(tmp_path, madeup_out, "a01_total_equals")
    step = c.root / "steps" / "05_amounts.json"
    assert [bool(row.totals) for row in load_case_view(c, d.store).matches if row.field == "price"] == [True, True]
    for broken in ("", "{", "[]", "null", '{"totals": 3}', '{"totals": [{"line_id": "1"}]}'):
        step.write_text(broken, encoding="utf-8")
        assert all(row.totals == [] for row in load_case_view(c, d.store).matches), broken


# --- the price rows of a part of a combined line ---

def parted_case(tmp_path):
    """A case in which the supplier's line 1, whose price basis the aid assumed (per one), was split into two parts for the order lines 1 and 2 (step
    04_combined, as the pipeline writes it): step 02 holds the line as it was read and not its parts. The price of the first part differs, the price of
    the second part is the same, and the price of the third line is uncompared."""
    from aid.comparison import Flag, Match
    po, doc = DocValue(value="12.50", text="12,50"), DocValue(value="13.00", text="13,00")
    findings = Findings(version=None, flags=[Flag(flag_id="F1", field="price", po_line_ids=["1"], doc_line_ids=["1.1"], po_value=po, doc_value=doc,
                                                  detail="different")],
                        matches=[Match(field="price", po_line_ids=["2"], doc_line_ids=["1.2"], value="12.50")], uncompared=[])
    items = [ReviewItem(item_id="RI1", finding_id="F1", reason="price above threshold", field="price", po_value=po, doc_value=doc)]
    case = made_case(tmp_path / "cases", [DocLine(line_id="1", price_basis=ASSUMED)], findings, items, {"1": "1", "2": "1"})
    parts = [Part(line_id="1.1", po_line_id="1", quantity="10"), Part(line_id="1.2", po_line_id="2", quantity="20")]
    case.write_step(4, "combined", {"combined": [Combined(line_id="1", item_code="KM-1", quantity="30", unit="pc", parts=parts).model_dump()]})
    return case


def test_the_price_rows_of_a_part_say_how_the_basis_of_their_line_was_found(tmp_path):
    """Task 13's finding. Step 02 holds the supplier's line as it was read; the parts of a combined line stand only in the records of the split (step
    04_combined), so the page took the basis of a part's price from nowhere and said nothing of how the basis of its line was found. A part now takes
    the basis of its line: the price rows of both parts say that the aid assumed per one, as the rows of the line itself would, in both languages."""
    case = parted_case(tmp_path)
    assert _bases(case) == {"1": ASSUMED, "1.1": ASSUMED, "1.2": ASSUMED}
    view = load_case_view(case)
    [flag], [match] = view.flags, [row for row in view.matches if row.field == "price"]
    assert flag.bases == [LineBasis(line_id="1.1", basis=ASSUMED, po_basis="1")] and match.bases == [LineBasis(line_id="1.2", basis=ASSUMED, po_basis="1")]
    said_in = {"nl": "Prijseenheid aangenomen: per 1; de assistent vond er geen op de regel, in de kolomtitel of in het regelbedrag",
               "en": "Price basis assumed: per 1; the assistant found none on the line, in the column title or in the line amount"}
    for language in ("nl", "en"):
        assert page_rows([flag], language)[0][5].endswith(f" · {said_in[language]}") and page_rows([match], language)[0][5] == said_in[language]
    assert paragraphs(_point_html(flag, "nl", 1), "basis") == [said_in["nl"]]


def test_a_part_whose_line_has_no_basis_in_step_02_or_whose_record_is_broken_has_none(tmp_path):
    """A part whose line step 02 does not hold takes nothing from nowhere, and a step 04 that cannot be read as the pipeline writes it gives no part a
    basis: the case is shown as it was before the parts took the basis of their line."""
    case = parted_case(tmp_path)
    step = case.root / "steps" / "04_combined.json"
    assert _bases(case) == {"1": ASSUMED, "1.1": ASSUMED, "1.2": ASSUMED}
    for broken in ("", "{", "[]", '{"combined": 3}', '{"combined": [{"line_id": "1"}]}',
                   json.dumps({"combined": [{"line_id": "9", "item_code": "K", "quantity": "1", "unit": None,
                                             "parts": [{"line_id": "9.1", "po_line_id": "1", "quantity": "1"}]}]})):
        step.write_text(broken, encoding="utf-8")
        assert _bases(case) == {"1": ASSUMED}, broken
        assert [row.bases for row in load_case_view(case).flags] == [[]], broken


def test_the_line_of_a_part_whose_basis_is_in_doubt_is_marked_as_the_line_itself_is():
    """The marks of the page find the supplier's line of a price item whose basis is in doubt by the id of the line; a part has the id of the split
    ("1.1"), which step 02 does not hold, so its line was not marked. It is marked by the line it is a part of."""
    price = DocValue(value="12.50", text="12,50", source=SourceRef(page=1, line=8, text="x"))
    reading = Document(kind="confirmation", lines=[DocLine(line_id="1", unit_price=price, price_basis=DOUBT_AMOUNT)])
    row = a_row("price", "1", BASIS_DOUBT, bases=[LineBasis(line_id="1.1", basis=DOUBT_AMOUNT, po_basis=None)])
    assert _doubted_lines(reading, [row], {"1.1": "1"}) == [("RI1", price)]
    assert _doubted_lines(reading, [row], {}) == []                                      # without the record of the split the part is unknown


def test_the_view_marks_the_line_of_a_part_whose_basis_is_in_doubt(tmp_path, monkeypatch):
    """The same through the view: a case whose line 1 was split into the parts 1.1 and 1.2, with the basis of the line in doubt, has its price item of the
    part 1.1 "price basis in doubt"; the lines the view asks _marks to mark include the line the part is a part of, by its unit price, as step 02
    read it, and the row of the part says the doubt (its basis is the line's)."""
    import aid.review.app as app
    from aid.comparison import Uncompared
    asked = []
    monkeypatch.setattr(app, "_marks", lambda path, pages, read, ocr=None: asked.append(list(read)) or [])
    price = DocValue(value="4.80", text="480,00", source=SourceRef(page=1, line=10, text="10 PB-0201 Klemme 500 Stck 480,00"))
    findings = Findings(version=None, flags=[], matches=[], uncompared=[Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1.1"],
                                                                                 reason="unreadable or unverified source")])
    items = [ReviewItem(item_id="RI1", finding_id="U1", reason=BASIS_DOUBT, field="price", po_value=None, doc_value=None)]
    case = made_case(tmp_path / "cases", [DocLine(line_id="1", price_basis=DOUBT_AMOUNT, unit_price=price)], findings, items, {"1": "1"})
    parts = [Part(line_id="1.1", po_line_id="1", quantity="10"), Part(line_id="1.2", po_line_id="2", quantity="20")]
    case.write_step(4, "combined", {"combined": [Combined(line_id="1", item_code="KM-1", quantity="30", unit="pc", parts=parts).model_dump()]})
    view = load_case_view(case)
    assert ("RI1", price) in asked[0] and view.uncompared[0].bases == [LineBasis(line_id="1.1", basis=DOUBT_AMOUNT, po_basis=None)]
    assert page_rows(view.uncompared, "nl")[0][5].endswith(" · " + SAID_DOUBT)


def test_the_view_of_a_case_that_holds_no_scan_is_what_it_was(tmp_path, madeup_out):
    """A case from a PDF with text, one whose sidecar cannot be read and one whose step 02 is gone have no note of any kind and the same marks as
    before: a note is a thing the page adds where it knows one."""
    d = deps(tmp_path, madeup_out)
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU07_conf.pdf"], "250107", "confirmation", d.clock())
    run_case(c, d)
    view = load_case_view(c, d.store)
    assert all(not (row.scans or row.packs or row.totals) for row in (*view.flags, *view.matches, *view.uncompared))
    [mark] = view.doc_marks
    (c.root / "input" / "MU07_conf.ocr.json").write_text("not a record", encoding="utf-8")        # a sidecar is looked for beside any document
    assert load_case_view(c, d.store).doc_marks == [mark]


def test_at_200_percent_the_comparison_keeps_the_height_of_its_table():
    """The sentences of a match (the pack size of a line, a price a line total proved) stand only in the comparison, which the buyer opens to read
    them. At 200 percent zoom (a window of 683 x 384, which the page lays out in one column) the column is as high as its content, so a part that
    fills it in a wide window (flex 1 1 0) has a height of nothing there: the lists were once 8 px high and cut off from the first row. In one
    column every part round the table is as high as its content, and the table as high as its rows up to three quarters of the window, as the
    frames of the documents are, and scrolls inside itself; in a wide window it fills the column."""
    wide = _rule(view_case.CSS, ".case-scroll")
    assert (wide["flex"], wide["min-height"], wide["overflow"]) == ("1 1 0", "0", "auto")
    for part in ("#review-compare", "#review-compare > .html-container", "#review-compare > .html-container > div", ".case-compare", ".case-scroll"):
        assert _rule(view_case.CSS, part, ONE_COLUMN)["flex"] == "none", part
    assert _rule(view_case.CSS, ".case-scroll", ONE_COLUMN)["max-height"] == "75vh"
