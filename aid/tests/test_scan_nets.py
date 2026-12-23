"""Tests of the three safety nets of a whole scan besides a page cut off at its edge (aid/readers/scan_nets.py, and the pipeline's rules C02,
C03 and C04 of aid/pipeline.py, "More nets of a scan"; package P31, Task 16; section 6.4 of the design of 7 December 2026).

With the setting scan_reading on, the intake places a scan by the text of its searchable copy, and its case reads the copy as it reads a PDF
with a text layer. A value that cannot be proven on a line of the copy goes to the buyer by itself already; these tests hold the three cases in
which the whole case goes to the buyer, with a reason of its own in both languages, nothing asked of the supplier and nothing prepared:

- C02, a page read badly: more than half of the lines of a page that holds item lines were read by text recognition at a confidence below
  MIN_CONFIDENCE (a dark or blurred scan), so that the page as a whole cannot be trusted;
- C03, lines that do not reach the total: the amounts printed on the lines found, added up, are not the total that the document prints, to the
  cent (the lines found disagree with the total the document states), when it prints the amount of every line and a total;
- C04, a photo that text recognition cannot turn upright: it read no line, or most of its boxes still stand on their side after the turns of
  aid/readers/ocr_text.py, or its rows slope by more than the slant that module straightens (MAX_SLANT), which the record of the copy says.

The rules are held on copies made with a stand-in for the engine (so that the boxes, the confidences and the slopes are exact), on the practice
documents of aid/practice/nets read with the real engine (asked once for each picture in the test session, Replaying of
aid/tests/test_scan_checks.py), and end to end through the intake and the pipeline: the whole case to the buyer under its rule with the evidence in the
case folder and in the audit, the setting off, a PDF with text and a scan that no net holds back as before, the reasons on the page and in the digest in
both languages and in the table of the manual. No test calls an AI service or the network.
"""
import io
import json
from datetime import date, datetime
from pathlib import Path

import pytest
from PIL import Image

from aid import pipeline
from aid.case import open_case
from aid.comparison import Findings
from aid.notify import build_digest
from aid.pipeline import (SCAN_ALONE, SCAN_ALONE_RULE, SCAN_ALONE_STEP, SCAN_CUT_RULE, SCAN_DARK, SCAN_DARK_RULE, SCAN_DARK_STEP, SCAN_TOTAL, SCAN_TOTAL_RULE, SCAN_TOTAL_STEP, SCAN_UPRIGHT,
                          SCAN_UPRIGHT_RULE, SCAN_UPRIGHT_STEP, run_case)
from aid.practice import make
from aid.practice.make import NETS, NETS_CASES, SCANS, expected
from aid.readers import ocr_text
from aid.readers.ocr_text import MAX_SLANT, MIN_CONFIDENCE, OcrPage, OcrRecord, Reading, Segment, ocr_record, searchable_copy
from aid.readers.pdf_text import TextLine, extract_lines
from aid.readers.scan_nets import (MIN_LONG, NotUpright, ReadBadly, TotalDisagrees, not_upright, read_badly,
                                   total_disagrees)
from aid.review.app import load_case_view, page_rows
from aid.review.i18n import STRINGS, reason_label
from aid.schema import DocLine, DocValue, Document, SourceRef
from aid.tests.conftest import REPO_ROOT, SETTINGS, deps
from aid.tests.helpers import answer_from_spec
from aid.tests.test_cut_off import two_pages
from aid.tests.test_ocr_text import box, slanted_page, with_stand_in
from aid.tests.test_ocr_text import made_from as made_in_folder
from aid.runner import llm_reader
from aid.tests.test_proven_amounts import NOTHING
from aid.tests.test_proven_amounts import said as value_said
from aid.tests.test_scan_checks import Printing, ocr, outcome, run, said  # noqa: F401  (ocr and said are fixtures of that module)
from aid.tests.test_supplier_llm import cells, made

# The label of each reason of the pipeline in the two languages, as the page and the digest say it and the table of the manual quotes it.
LABELS = {
    SCAN_DARK: {"nl": ("De scan is slecht te lezen: de tekstherkenning las de meeste regels van een pagina met te weinig zekerheid. De assistent vroeg de "
                       "leverancier niets en bereidde niets voor: controleer de orderbevestiging zelf, of vraag de leverancier om een scherpere scan."),
                "en": ("The scan is hard to read: text recognition read most lines of a page with too little certainty. The assistant asked the supplier "
                       "nothing and prepared nothing: check the confirmation yourself, or ask the supplier for a sharper scan.")},
    SCAN_TOTAL: {"nl": ("De regels van de scan tellen niet op tot het totaal dat erop staat. De assistent vroeg de leverancier niets en bereidde niets "
                        "voor: controleer de orderbevestiging zelf, of vraag de leverancier om een volledige scan."),
                 "en": ("The lines of the scan do not add up to the total printed on it. The assistant asked the supplier nothing and prepared "
                        "nothing: check the confirmation yourself, or ask the supplier for a complete scan.")},
    SCAN_UPRIGHT: {"nl": ("De foto kon niet recht worden gezet: de tekstherkenning kon de regels van de pagina niet recht lezen. De assistent vroeg de "
                          "leverancier niets en bereidde niets voor: controleer de orderbevestiging zelf, of vraag de leverancier om een rechte scan."),
                   "en": ("The photo could not be turned upright: text recognition could not read the rows of the page level. The assistant asked "
                          "the supplier nothing and prepared nothing: check the confirmation yourself, or ask the supplier for an upright scan.")},
    SCAN_ALONE: {"nl": ("Deze scan is één keer gelezen in plaats van twee keer: geen AI-dienst zag de afbeelding. De assistent vroeg de leverancier "
                        "niets en bereidde niets voor: vergelijk elke waarde met de scan."),
                 "en": ("This scan was read once instead of twice: no AI service saw the picture. The assistant asked the supplier nothing and "
                        "prepared nothing: compare each value with the scan.")},
}
RULES = {"C02": (SCAN_DARK_RULE, SCAN_DARK, SCAN_DARK_STEP), "C03": (SCAN_TOTAL_RULE, SCAN_TOTAL, SCAN_TOTAL_STEP),
         "C04": (SCAN_UPRIGHT_RULE, SCAN_UPRIGHT, SCAN_UPRIGHT_STEP)}
NOW = datetime(2026, 11, 16, 8, 0)
DARK, TOTAL_REACHED, TOTAL_SHORT, PHOTO = (NETS / "n01_dark_MU01.pdf", NETS / "n02_total_reached.pdf", NETS / "n03_total_not_reached.pdf",
                                           NETS / "n04_turned_photo_MU01.jpg")
CODES = [f"KM-000{n}" for n in range(1, 6)]


# --- the record says how each picture page was turned and how its boxes stood ---

def made_from(folder: Path, monkeypatch, segments: list[Segment], size: tuple[int, int] = (1000, 1200)) -> tuple[Path, OcrRecord]:
    """The searchable copy, in `folder`, of a blank picture that the stand-in engine reads as `segments` (upright, no turn asked for)."""
    folder.mkdir(parents=True, exist_ok=True)
    return made_in_folder(folder, monkeypatch, segments, size)


def test_the_record_says_how_a_page_was_turned_and_how_its_boxes_and_rows_stood(tmp_path, monkeypatch):
    """The record of a copy holds, for each picture page, what the turns of aid/readers/ocr_text.py found when the page was read, so that a
    judge need not read the picture again: the degrees the picture was turned clockwise to stand upright, the boxes of the engine after the
    turns, how many of them are long enough to tell the slant, how many stand on their side (taller than 1.5 times their width) and how many stand
    level, and the slant of the rows in degrees as the boxes measure it (positive: down to the right), before the limit that module straightens
    up to. A level page: no turn, 24 boxes, all long and level, no slant; a page slanted by 20 degrees says 20, where the module itself, which
    straightens 15 at most, takes that page as level."""
    _, level = made_from(tmp_path / "level", monkeypatch, slanted_page(0.0, 0.0))
    assert level.pages == [OcrPage(page=1, turned=0, boxes=24, long=24, sideways=0, level=24, slant=0.0)]
    _, slanted = made_from(tmp_path / "slanted", monkeypatch, slanted_page(20.0, 20.0))
    [page] = slanted.pages
    assert (page.turned, page.boxes, page.long, page.sideways, page.level) == (0, 24, 24, 0, 24) and page.slant == pytest.approx(20.0, abs=0.3)
    assert ocr_text._slant(slanted_page(20.0, 20.0), 1000) == 0.0 and ocr_text._measured_slant(slanted_page(20.0, 20.0), 1000) == pytest.approx(20.0, abs=0.3)


def test_a_page_that_was_turned_says_by_how_many_degrees_and_what_stands_after_the_turn(tmp_path, monkeypatch):
    """A page that lies on its side is turned a quarter, to the side its angle votes name, and read again: the record says 90 degrees clockwise
    when most long lines were found upside down (the page lay counter-clockwise), and the boxes it holds are those of the reading after the turn,
    level. A page whose lines are mostly upside down is turned a half and says 180."""
    tall = [Segment(box(100 + 60 * n, 100, 130 + 60 * n, 300), f"c{n}", 0.99) for n in range(6)]                 # six boxes on their side
    level = [Segment(box(100, 100 + 60 * n, 400, 130 + 60 * n), f"r{n}", 0.99) for n in range(6)]
    with_stand_in(monkeypatch, Reading(tall, 0, 5), Reading(level, 5, 0))
    (tmp_path / "quarter").mkdir()
    quarter = searchable_copy(_picture(tmp_path / "quarter" / "page.png"), tmp_path / "quarter" / "copy.pdf")
    assert quarter.pages == [OcrPage(page=1, turned=90, boxes=6, long=6, sideways=0, level=6, slant=0.0)]
    with_stand_in(monkeypatch, Reading(level, 0, 5), Reading(level, 5, 0))
    (tmp_path / "half").mkdir()
    half = searchable_copy(_picture(tmp_path / "half" / "page.png"), tmp_path / "half" / "copy.pdf")
    assert half.pages[0].turned == 180 and half.pages[0].sideways == 0


def _picture(path: Path) -> Path:
    Image.new("RGB", (1000, 1200), "white").save(path)
    return path


def test_a_page_that_still_stands_on_its_side_after_the_turns_is_recorded_so(tmp_path, monkeypatch):
    """The stand-in reads six boxes on their side at every reading, so the page is turned a quarter (counter-clockwise, the angle votes being
    equal: 270 degrees clockwise) and is still on its side: the record says six boxes on their side, none level."""
    tall = [Segment(box(100 + 60 * n, 100, 130 + 60 * n, 300), f"c{n}", 0.99) for n in range(6)]
    _, record = made_from(tmp_path, monkeypatch, tall)
    assert record.pages == [OcrPage(page=1, turned=270, boxes=6, long=0, sideways=6, level=0, slant=0.0)]


def test_the_pages_are_in_the_sidecar_and_an_older_record_without_them_still_reads(tmp_path, monkeypatch, madeup_out):
    """The record beside a copy holds its pages (one line of the file for each), reads back as it was written, and a record that an earlier
    version wrote, with no pages, reads as a record with none, which the judge of the turns takes as "cannot tell" and not as an upright
    page. A copy of a file with no picture page is the file as it is, with a record that has no lines and no pages (and no key for them)."""
    copy, record = made_from(tmp_path, monkeypatch, slanted_page(0.0, 0.0))
    saved = json.loads(copy.with_suffix(".ocr.json").read_text(encoding="utf-8"))
    assert saved["pages"] == [page.model_dump(mode="json") for page in record.pages] and list(saved["pages"][0]) == [
        "page", "turned", "boxes", "long", "sideways", "level", "slant"]
    assert OcrRecord.model_validate_json(copy.with_suffix(".ocr.json").read_text(encoding="utf-8")) == record == ocr_record(copy)
    assert OcrRecord.model_validate_json('{"original": "a.pdf", "sha256": "0", "lines": []}').pages == []
    plain = searchable_copy(madeup_out / "MU01_conf.pdf", tmp_path / "plain.pdf")
    assert plain.lines == [] and plain.pages == [] and "pages" not in json.loads((tmp_path / "plain.ocr.json").read_text(encoding="utf-8"))


# --- C02: a page whose lines are mostly below the confidence threshold ---

def page_rows_of(*kinds: str) -> list[list[Segment]]:
    """The rows of a page as the engine reads them, top to bottom, 80 pixels apart: "item" is an item line (KM-0001, KM-0002, ...), "head" a line
    with no item code; a "!" after the kind reads the row at 0.46 in its last box, below the threshold."""
    rows, item = [], 0
    for n, kind in enumerate(kinds):
        words = ["Orderbevestiging", f"blad{n}"]
        if kind.startswith("item"):
            item += 1
            words = [str(item), f"KM-000{item}", "Bout", "6", "st", "12,50"]
        rows.append(cells(100 + 80 * n, *words, weak=(len(words) - 1,) if kind.endswith("!") else ()))
    return rows


def page_of(folder: Path, monkeypatch, *kinds: str) -> Path:
    return made(folder, monkeypatch, page_rows_of(*kinds))[0]


@pytest.mark.parametrize("kinds, low, found", [
    (("head", "head!", "item!", "item!", "item!", "item", "item"), 4, True),            # 4 of 7 lines are below the threshold: more than half
    (("head", "head!", "item!", "item!", "item", "item", "item"), 3, False),            # 3 of 7
    (("head", "head!", "item!", "item!", "item", "item"), 3, False),                    # 3 of 6: half, not more than half
    (("head!", "head!", "item!", "item!", "item", "item"), 4, True),                    # 4 of 6
    (("item!",), 1, True),                                                              # a page of one item line, read badly
    (("head", "item!"), 1, False),                                                      # 1 of 2: half
    (("head!", "item!"), 2, True),                                                      # 2 of 2
])
def test_a_page_with_more_than_half_of_its_lines_below_the_threshold_is_read_badly(tmp_path, monkeypatch, kinds, low, found):
    """A page that holds item lines is read badly when more than half of its lines, all the lines of the record of that page, were read by text
    recognition at a confidence below the threshold of the proof (0.90): the lowest box of a line gives its confidence. Exactly half is not
    more than half. The evidence says the page, its lines, those below the threshold, the lowest confidence and the item lines."""
    result = read_badly(page_of(tmp_path, monkeypatch, *kinds), CODES)
    assert (result is not None) is found
    if found:
        assert result == ReadBadly(page=1, lines=len(kinds), low=low, threshold=MIN_CONFIDENCE, lowest=0.46, items=sum(kind.startswith("item") for kind in kinds))


def test_the_threshold_is_the_one_of_the_proof_and_a_line_at_exactly_that_confidence_is_not_below_it(tmp_path, monkeypatch):
    """A line is below the threshold when its confidence is less than MIN_CONFIDENCE, which is also the least confidence that proves a value: a
    page of three lines read at 0.90 is not read badly, one read at 0.89 is."""
    for score, found in ((0.90, False), (0.89, True)):
        rows = [cells(100 + 80 * n, "1", f"KM-000{n + 1}", "Bout", score=score) for n in range(3)]
        assert (read_badly(made(tmp_path / f"s{score}", monkeypatch, rows)[0], CODES) is not None) is found, score


def test_a_page_that_holds_no_item_line_is_not_judged_and_the_codes_decide_what_an_item_line_is(tmp_path, monkeypatch):
    """The page of a table is told by its item codes (a line that holds one as a word of its own, as for a page cut off at its edge): a page of
    terms and conditions that was read at a poor confidence all through is no page of the confirmation and holds nothing back, and the same page
    is judged once a code of the order or of the reading stands on it."""
    copy = page_of(tmp_path, monkeypatch, "head!", "head!", "head!", "item!")
    assert read_badly(copy, CODES) is not None and read_badly(copy, []) is None and read_badly(copy, ["KM-9999"]) is None
    assert read_badly(copy, ["km-0001"]).items == 1


def test_every_page_is_judged_and_the_first_that_is_read_badly_is_named(tmp_path, monkeypatch):
    """A scan of two pages: the second page, read badly, is named; a first page read badly is named before it; a terms page behind a table
    that was read well, with no item line on it, holds nothing back."""
    good, bad = [box for row in page_rows_of("head", "item", "item") for box in row], [box for row in page_rows_of("head!", "item!", "item!") for box in row]
    assert read_badly(two_pages(tmp_path / "a", monkeypatch, (good, 400), (bad, 400)), CODES).page == 2
    assert read_badly(two_pages(tmp_path / "b", monkeypatch, (bad, 400), (good, 400)), CODES).page == 1
    terms = [box for row in page_rows_of("head!", "head!", "head!") for box in row]
    assert read_badly(two_pages(tmp_path / "c", monkeypatch, (good, 400), (terms, 400)), CODES) is None


def test_a_pdf_that_is_no_copy_and_a_copy_without_a_line_are_judged_by_none_of_the_nets(tmp_path, monkeypatch, madeup_out):
    """A made-up PDF with a text layer has no record, a copy of a blank page has a record without lines, a copy made before the record said how
    its pages were turned has no pages: none of the judges that read the record finds anything on them."""
    assert read_badly(madeup_out / "MU01_conf.pdf", CODES) is None and not_upright(madeup_out / "MU01_conf.pdf") is None
    blank, _ = made_from(tmp_path, monkeypatch, [])
    assert read_badly(blank, CODES) is None
    copy, record = made_from(tmp_path / "old", monkeypatch, [Segment(box(100, 100 + 300 * n, 700, 130 + 300 * n), "x", 0.99) for n in range(4)])
    copy.with_suffix(".ocr.json").write_text(record.model_copy(update={"pages": []}).model_dump_json(), encoding="utf-8")
    assert ocr_record(copy).pages == [] and not_upright(copy) is None


# --- C04: a photo that text recognition cannot turn upright ---

def test_a_page_whose_rows_slope_by_more_than_the_module_straightens_cannot_be_turned_upright(tmp_path, monkeypatch):
    """Four rows of six boxes, the rows sloping by 14, then by 16 degrees (the boxes tilted as much as the rows): the module straightens a slant of
    15 degrees at most, and takes a page that is said to be slanted more as level, so its rows then break up. A page sloping by 14 degrees is
    read as rows and holds nothing back, a page sloping by 16 degrees cannot be turned upright, and so cannot one that slopes the other way
    or that was turned a half and is slanted still."""
    for slope, found in ((14.0, False), (16.0, True), (-16.0, True), (-14.0, False)):
        copy, _ = made_from(tmp_path / f"s{slope}", monkeypatch, slanted_page(slope, slope))
        result = not_upright(copy)
        assert (result is not None) is found, slope
        if found:
            assert (result.page, result.why, result.turned, result.boxes, result.sideways, result.limit) == (1, "slanted", 0, 24, 0, MAX_SLANT)
            assert result.slant == pytest.approx(slope, abs=0.3)
    with_stand_in(monkeypatch, Reading(slanted_page(30.0, 30.0), 0, 5), Reading(slanted_page(30.0, 30.0), 5, 0))
    (tmp_path / "half").mkdir()
    searchable_copy(_picture(tmp_path / "half" / "page.png"), tmp_path / "half" / "copy.pdf")
    half = not_upright(tmp_path / "half" / "copy.pdf")
    assert half is not None and half.why == "slanted" and half.turned == 180 and half.slant == pytest.approx(30.0, abs=0.5)


def test_a_page_with_few_long_boxes_is_not_judged_by_its_slant(tmp_path, monkeypatch):
    """The slant is the median angle of the long boxes of the page; a page with fewer than MIN_LONG of them (a stamp, a logo, a line of
    handwriting) tells nothing, so a slope of 40 degrees on three boxes holds nothing back, and the same on MIN_LONG boxes does."""
    assert MIN_LONG == 4
    for count, found in ((MIN_LONG - 1, False), (MIN_LONG, True)):
        boxes = [Segment(box(100, 100 + 70 * n, 300, 130 + 70 * n, tilt=40.0), f"b{n}", 0.99) for n in range(count)]
        copy, _ = made_from(tmp_path / f"n{count}", monkeypatch, boxes)
        assert (not_upright(copy) is not None) is found, count


def test_a_page_that_stands_on_its_side_after_the_turns_cannot_be_turned_upright(tmp_path, monkeypatch):
    """The stand-in reads six boxes on their side at every reading: at least three boxes taller than 1.5 times their width, and more of them than
    boxes that are level (the module's own rule for a quarter turn) stay after the quarter turn. Two on their side and four level do not count,
    nor do three on their side among six that are level (a page with a few vertical titles)."""
    tall = [Segment(box(100 + 60 * n, 100, 130 + 60 * n, 300), f"c{n}", 0.99) for n in range(6)]
    result = not_upright(made_from(tmp_path / "tall", monkeypatch, tall)[0])
    assert result == NotUpright(page=1, why="on its side", turned=270, boxes=6, sideways=6, level=0, slant=0.0, limit=MAX_SLANT)
    level = [Segment(box(100, 400 + 60 * n, 400, 430 + 60 * n), f"r{n}", 0.99) for n in range(6)]
    assert not_upright(made_from(tmp_path / "mixed", monkeypatch, [*tall[:2], *level[:4]])[0]) is None
    copy, record = made_from(tmp_path / "titles", monkeypatch, [*tall[:3], *level])
    assert (record.pages[0].sideways, record.pages[0].level) == (3, 6) and not_upright(copy) is None


def test_a_copy_that_read_no_line_cannot_be_turned_upright_but_a_blank_page_among_pages_that_were_read_is_no_fault(tmp_path, monkeypatch):
    """A photo, or a scan, from which text recognition read nothing at all says so: no boxes on any page. A blank page behind a page that was
    read (the back of a sheet scanned with it) is no reason to hold the case back."""
    result = not_upright(made_from(tmp_path / "nothing", monkeypatch, [])[0])
    assert result == NotUpright(page=1, why="nothing read", turned=0, boxes=0, sideways=0, level=0, slant=0.0, limit=MAX_SLANT)
    read = [Segment(box(100 + 140 * col, 200 + 55 * row, 220 + 140 * col, 232 + 55 * row), f"r{row}c{col}", 0.99) for row in range(4) for col in range(6)]
    assert not_upright(two_pages(tmp_path / "blank", monkeypatch, (read, 400), ([], 400))) is None
    assert not_upright(two_pages(tmp_path / "none", monkeypatch, ([], 400), ([], 400))).why == "nothing read"


def test_every_page_is_judged_for_its_turn_and_the_first_that_cannot_be_turned_upright_is_named(tmp_path, monkeypatch):
    """A level page behind a page slanted by 30 degrees names the first page; a slanted page behind a level one names the second."""
    level, slanted = slanted_page(0.0, 0.0), slanted_page(30.0, 30.0)
    assert not_upright(two_pages(tmp_path / "a", monkeypatch, (slanted, 800), (level, 800))).page == 1
    assert not_upright(two_pages(tmp_path / "b", monkeypatch, (level, 800), (slanted, 800))).page == 2


# --- C03: lines that do not add up to the total the document prints ---

def copy_of(folder: Path, monkeypatch, *rows: tuple[str, ...], weak: dict[int, tuple[int, ...]] | None = None) -> Path:
    """The searchable copy of a page whose rows, each a tuple of words, top to bottom 80 pixels apart, the stand-in engine reads as they are; the
    boxes of a row that `weak` gives (counting rows from 0, boxes from 0) are read at 0.46."""
    weak = weak or {}
    return made(folder, monkeypatch, [cells(100 + 80 * n, *words, weak=weak.get(n, ())) for n, words in enumerate(rows)])[0]


def printed(copy: Path, line_id: str, code: str, quantity: str, price: str | None = "", unit: str = "st", basis: str | None = "1",
            discount: str | None = None, **changes) -> DocLine:
    """The line of a confirmation as a perfect reader reads the row of `code` of the copy: each value as the row prints it, citing the whole row; no
    unit price when `price` is None, the price basis settled to `basis` (None: not stated), a discount in percent when `discount` is given."""
    row = next(one for one in extract_lines(copy) if code in one.text)

    def cite(text: str, value: str | None = None) -> DocValue:
        return DocValue(value=text if value is None else value, text=text, source=SourceRef(page=row.page, line=row.line, text=row.text))
    values = {"item_code": cite(code), "description": cite("Bout"), "quantity": cite(quantity), "unit": cite(unit, "pc"),
              "unit_price": cite(price, price.replace(",", ".")) if price else DocValue(),
              "price_basis": DocValue(value=basis, origin="assumed") if basis else DocValue()}
    if discount:
        values["discount_pct"] = cite(discount)
    return DocLine(line_id=line_id, **(values | changes))


def reading(*lines: DocLine) -> Document:
    return Document(kind="confirmation", currency=DocValue(value="EUR", text="EUR"), lines=list(lines))


ROWS = [("1", "KM-3120", "Kogelkraan", "6", "st", "27,90", "167,40"), ("2", "KM-3121", "Klep", "4", "st", "18,30", "73,20"),
        ("3", "KM-3122", "Slangklem", "8", "st", "3,15", "25,20")]               # the line amounts add up to 265,80


def three_lines(copy: Path) -> Document:
    return reading(printed(copy, "1", "KM-3120", "6", "27,90"), printed(copy, "2", "KM-3121", "4", "18,30"), printed(copy, "3", "KM-3122", "8", "3,15"))


def test_lines_that_do_not_add_up_to_the_printed_total_are_found(tmp_path, monkeypatch):
    """Three lines of 167,40, 73,20 and 25,20 print a total of 315,80, 50,00 more than they add up to: the evidence says the sum, the total with
    the row it stands on, the difference, and the amount of each line with its row."""
    copy = copy_of(tmp_path, monkeypatch, *ROWS, ("Totaal", "315,80"))
    found = total_disagrees(copy, three_lines(copy))
    rows = {one.line: one.text for one in extract_lines(copy)}
    assert isinstance(found, TotalDisagrees) and (found.sum, found.tax, found.difference) == ("265.80", "0.00", "50.00")
    assert [(one.line_id, one.item_code, one.amount, one.source.text) for one in found.lines] == [
        ("1", "KM-3120", "167.40", rows[1]), ("2", "KM-3121", "73.20", rows[2]), ("3", "KM-3122", "25.20", rows[3])]
    assert [(one.amount, one.source.page, one.source.line, one.source.text) for one in found.totals] == [("315.80", 1, 4, "Totaal 315,80")]


@pytest.mark.parametrize("total, found", [("265,80", False), ("265,81", True), ("265,79", True), ("1.265,80", True), ("265,8", False)])
def test_the_lines_must_add_up_to_the_cent(tmp_path, monkeypatch, total, found):
    """To the cent: a total of one cent more or less is a disagreement. A total with a thousands mark is read as the comparison reads an amount;
    a figure with one decimal is no amount of money and no total at all."""
    copy = copy_of(tmp_path, monkeypatch, *ROWS, ("Totaal", total))
    assert (total_disagrees(copy, three_lines(copy)) is not None) is found


def test_a_subtotal_that_the_lines_add_up_to_and_a_tax_row_make_a_document_whose_total_is_explained(tmp_path, monkeypatch):
    """The sum of the lines is the subtotal, 265,80, and the total prints 321,62 with a row of tax of 55,82 between them: no disagreement,
    since the document prints a total that the lines reach (the subtotal) and one that the lines and the tax reach. With the subtotal left out
    the total 321,62 is the lines plus the tax, which the row of tax explains; with the tax row left out as well it is 55,82 more than the
    lines add up to, and the lines disagree."""
    with_all = copy_of(tmp_path / "all", monkeypatch, *ROWS, ("Subtotaal", "265,80"), ("BTW", "21%", "55,82"), ("Totaal", "321,62"))
    assert total_disagrees(with_all, three_lines(with_all)) is None
    no_subtotal = copy_of(tmp_path / "tax", monkeypatch, *ROWS, ("BTW", "21%", "55,82"), ("Totaal", "321,62"))
    assert total_disagrees(no_subtotal, three_lines(no_subtotal)) is None
    no_tax = copy_of(tmp_path / "none", monkeypatch, *ROWS, ("Totaal", "321,62"))
    assert total_disagrees(no_tax, three_lines(no_tax)).difference == "55.82"
    wrong = copy_of(tmp_path / "wrong", monkeypatch, *ROWS, ("BTW", "21%", "55,82"), ("Totaal", "321,63"))
    found = total_disagrees(wrong, three_lines(wrong))
    assert (found.sum, found.tax, found.difference) == ("265.80", "55.82", "55.83")


@pytest.mark.parametrize("words", [("Totaal", "incl.", "BTW", "321,62"), ("Total", "incl.", "VAT", "321,62"), ("Gesamtbetrag", "brutto", "321,62"),
                                   ("Totaal", "inclusief", "BTW", "321,62"), ("Total", "gross", "321,62")])
def test_a_total_that_includes_tax_is_no_total_of_the_lines(tmp_path, monkeypatch, words):
    """A total that says it includes the tax ("incl. BTW", "inclusief", "brutto", "gross") is more than the lines by the tax and says so: it is no
    total of the lines, and with no other total on the document nothing is judged."""
    copy = copy_of(tmp_path, monkeypatch, *ROWS, words)
    assert total_disagrees(copy, three_lines(copy)) is None


@pytest.mark.parametrize("words", [("Totaal", "excl.", "BTW", "315,80"), ("Total", "excl.", "VAT", "315,80"), ("Gesamtbetrag", "ohne", "MwSt", "315,80"),
                                   ("Totaal", "exclusief", "BTW", "315,80"), ("Gesamtsumme", "exkl.", "MwSt.", "315,80"),
                                   ("Totaal", "ex", "BTW", "315,80"), ("Total", "zonder", "BTW", "315,80")])
def test_a_total_that_says_it_excludes_tax_is_a_total_of_the_lines_and_not_a_row_of_tax(tmp_path, monkeypatch, words):
    """"Totaal excl. BTW" is the lines and no tax: the commonest total of a confirmation. Though it holds the word of a tax it is a total, held
    against the lines, and it is no tax that would be added to them (a row that holds a tax and no word of a total is the tax, and "Bedrag excl. BTW"
    is neither)."""
    copy = copy_of(tmp_path / "net", monkeypatch, *ROWS, words)
    found = total_disagrees(copy, three_lines(copy))
    assert found is not None and (found.tax, found.difference) == ("0.00", "50.00") and [one.amount for one in found.totals] == ["315.80"]
    reached = copy_of(tmp_path / "reached", monkeypatch, *ROWS, (*words[:-1], "265,80"))
    assert total_disagrees(reached, three_lines(reached)) is None
    neither = copy_of(tmp_path / "neither", monkeypatch, *ROWS, ("Bedrag", *words[1:]))
    assert total_disagrees(neither, three_lines(neither)) is None


@pytest.mark.parametrize("word", ["Totaal", "Eindtotaal", "Totaalbedrag", "Gesamt", "Gesamtbetrag", "Gesamtsumme", "Summe", "Endsumme", "Total",
                                  "TOTAL", "Totaal:"])
def test_the_words_of_a_total_in_dutch_german_and_english(tmp_path, monkeypatch, word):
    """The words that name the total of an order in Dutch, German and English, in any case and with a colon."""
    copy = copy_of(tmp_path, monkeypatch, *ROWS, (word, "315,80"))
    assert [one.amount for one in total_disagrees(copy, three_lines(copy)).totals] == ["315.80"]


def test_two_words_make_a_total_and_a_word_that_is_none_does_not(tmp_path, monkeypatch):
    """"Grand total" and "Order total" are totals; "Totaalfilter" (a word that only begins like one), a column title with no amount, a weight and a
    quantity are not."""
    for words in (("Grand", "total", "315,80"), ("Order", "total", "315,80"), ("Netto", "Gesamtpreis", "315,80")):
        copy = copy_of(tmp_path / "-".join(words), monkeypatch, *ROWS, words)
        assert total_disagrees(copy, three_lines(copy)) is not None, words
    for words in (("Totaalfilter", "315,80"), ("Totaal", "gewicht", "12,50", "kg"), ("Total", "weight", "12,50", "kg"), ("Totaal", "aantal", "18,00"),
                  ("Pos", "Artikel", "Omschrijving", "Aantal", "Prijs", "Totaal"), ("Totaal", "18")):
        copy = copy_of(tmp_path / "-".join(words), monkeypatch, *ROWS, words)
        assert total_disagrees(copy, three_lines(copy)) is None, words


def test_a_document_that_prints_no_total_or_no_amount_for_a_line_is_not_judged(tmp_path, monkeypatch):
    """Both must be printed: with no total nothing is held against the lines; a line whose row prints no amount (here line 2 prints no amount
    column) leaves the document unjudged, since the lines found are then not all of the amounts that stand on it."""
    whole = copy_of(tmp_path / "whole", monkeypatch, *ROWS, ("Totaal", "315,80"))
    assert total_disagrees(whole, three_lines(whole)) is not None                          # the control: all printed, the lines disagree
    no_total = copy_of(tmp_path / "a", monkeypatch, *ROWS)
    assert total_disagrees(no_total, three_lines(no_total)) is None
    no_amount = copy_of(tmp_path / "b", monkeypatch, ROWS[0], ROWS[1][:-1], ROWS[2], ("Totaal", "315,80"))
    assert total_disagrees(no_amount, three_lines(no_amount)) is None


def test_the_amount_of_a_line_is_proven_by_its_own_arithmetic(tmp_path, monkeypatch):
    """The amount of a line is its quantity times its price, per its price basis, to the cent, and it must be printed on the line's own row. A
    price per 100 is worked out per 100 (500 at 4,50 per 100 are 22,50, which the row prints, so the lines add up to 215,10 and a total of 315,10
    is 100,00 more). Read per one it would be 2.250,00, which the row does not print: the calculated amount counts in the sum, and the lines miss
    the total."""
    rows = [ROWS[0], ("2", "KM-3121", "Sluitring", "500", "st", "4,50", "100", "22,50"), ROWS[2]]
    copy = copy_of(tmp_path / "ok", monkeypatch, *rows, ("Totaal", "315,10"))
    lines = [printed(copy, "1", "KM-3120", "6", "27,90"), printed(copy, "2", "KM-3121", "500", "4,50", basis="100"), printed(copy, "3", "KM-3122", "8", "3,15")]
    found = total_disagrees(copy, reading(*lines))
    assert (found.sum, found.difference) == ("215.10", "100.00")
    wrong = total_disagrees(copy, reading(lines[0], printed(copy, "2", "KM-3121", "500", "4,50", basis="1"), lines[2]))
    assert (wrong.sum, wrong.difference) == ("2442.60", "-2127.50")


OLD = [("1", "KM-3120", "Kogelkraan", "6", "st", "27,00", "27,90", "167,40"), ("2", "KM-3121", "Klep", "4", "st", "18,30", "19,30", "77,20"),
       ("3", "KM-3122", "Slangklem", "8", "st", "3,00", "3,15", "25,20")]           # the old price, the price and the amount: 269,80


def test_a_wrong_price_taken_from_the_row_misses_the_amount_and_the_total(tmp_path, monkeypatch):
    """The row of line 2 prints its old price, 18,30, beside its price, 19,30, and the amount of 77,20. A reading that takes the old price finds it on
    the row, and the order may hold the same price, so nothing else tells. 4 times 18,30 stands nowhere on the row, and with it the lines add up
    to 265,80 where 269,80 is printed: the document is held. With the right price it is not. Without a total, and on a row that prints no
    other amount than its price, there is nothing to hold against the line."""
    copy = copy_of(tmp_path / "a", monkeypatch, *OLD, ("Totaal", "269,80"))
    right = [printed(copy, "1", "KM-3120", "6", "27,90"), printed(copy, "2", "KM-3121", "4", "19,30"), printed(copy, "3", "KM-3122", "8", "3,15")]
    wrong = [right[0], printed(copy, "2", "KM-3121", "4", "18,30"), right[2]]
    assert total_disagrees(copy, reading(*right)) is None
    found = total_disagrees(copy, reading(*wrong))
    assert (found.sum, found.difference) == ("265.80", "4.00") and [one.amount for one in found.lines] == ["167.40", "73.20", "25.20"]
    no_total = copy_of(tmp_path / "b", monkeypatch, *OLD)
    assert total_disagrees(no_total, reading(*[line.model_copy() for line in wrong])) is None


def test_an_amount_worked_out_from_a_price_with_more_decimals_than_the_row_prints_holds_nothing_back(tmp_path, monkeypatch):
    """The supplier works with 0,0833 a piece and prints 0,08: 600 pieces are 49,98 on the row and 48,00 by the printed price. The difference is no
    more than the rounding of the price can make, so the document is not held against its total; a difference that is more is."""
    rows = [ROWS[0], ("2", "KM-3121", "Ring", "600", "st", "0,08", "49,98"), ROWS[2]]
    copy = copy_of(tmp_path / "a", monkeypatch, *rows, ("Totaal", "242,58"))
    lines = [printed(copy, "1", "KM-3120", "6", "27,90"), printed(copy, "2", "KM-3121", "600", "0,08"), printed(copy, "3", "KM-3122", "8", "3,15")]
    assert total_disagrees(copy, reading(*lines)) is None
    more = copy_of(tmp_path / "b", monkeypatch, ROWS[0], ("2", "KM-3121", "Ring", "600", "st", "0,08", "59,98"), ROWS[2], ("Totaal", "252,58"))
    lines = [printed(more, "1", "KM-3120", "6", "27,90"), printed(more, "2", "KM-3121", "600", "0,08"), printed(more, "3", "KM-3122", "8", "3,15")]
    assert total_disagrees(more, reading(*lines)).sum == "240.60"


@pytest.mark.parametrize("foot", [
    [("Netto", "BTW 21%", "Totaal"), ("269,80", "56,66", "326,46")], [("Totaal EUR",), ("269,80",)],
    [("BTW 21%", "56,66"), ("Totaal incl. BTW", "326,46")], [("Totaal excl. BTW 269,80", "BTW 56,66", "Totaal incl. BTW 326,46")]],
    ids=["titles above the amounts", "the word above the amount", "with tax only", "on one row"])
def test_a_wrong_price_misses_the_total_wherever_the_words_of_the_total_stand(tmp_path, monkeypatch, foot):
    """The same wrong price, 18,30 for 19,30, on a page whose total is not an amount beside the word of a total: the amounts under the table decide.
    Of the right price they say nothing. A page that prints a minimum order and no total is not judged."""
    copy = copy_of(tmp_path / "a", monkeypatch, *OLD, *foot)
    right = [printed(copy, "1", "KM-3120", "6", "27,90"), printed(copy, "2", "KM-3121", "4", "19,30"), printed(copy, "3", "KM-3122", "8", "3,15")]
    assert total_disagrees(copy, reading(*right)) is None
    assert total_disagrees(copy, reading(right[0], printed(copy, "2", "KM-3121", "4", "18,30"), right[2])).sum == "265.80"
    none = copy_of(tmp_path / "b", monkeypatch, *OLD, ("Minimum orderbedrag", "250,00"))
    assert total_disagrees(none, reading(right[0], printed(none, "2", "KM-3121", "4", "18,30"), right[2])) is None


def test_a_total_under_its_title_that_was_read_badly_decides_nothing(tmp_path, monkeypatch):
    copy = copy_of(tmp_path, monkeypatch, *OLD, ("Totaal EUR",), ("269,80",), weak={4: (0,)})
    assert total_disagrees(copy, reading(printed(copy, "1", "KM-3120", "6", "27,90"), printed(copy, "2", "KM-3121", "4", "18,30"), printed(copy, "3", "KM-3122", "8", "3,15"))) is None


def test_the_rounding_of_one_price_hides_no_wrong_price_on_another_line(tmp_path, monkeypatch):
    """10.000 rings of 0,0177 are printed at 0,02 and 177,00: the row prints the amount, so that amount counts. The line under it has the old price,
    18,30, where 10 pieces come to 208,00: 25,00 too little, which is less than the rounding of the rings can make."""
    copy = copy_of(tmp_path, monkeypatch, ("1", "KM-3120", "Ring", "10000", "st", "0,02", "177,00"), ("2", "KM-3121", "Klep", "10", "st", "18,30", "20,80", "208,00"),
                   ("Totaal", "385,00"))
    ring = printed(copy, "1", "KM-3120", "10000", "0,02")
    assert total_disagrees(copy, reading(ring, printed(copy, "2", "KM-3121", "10", "20,80"))) is None
    found = total_disagrees(copy, reading(ring, printed(copy, "2", "KM-3121", "10", "18,30")))
    assert (found.sum, found.difference) == ("360.00", "25.00") and [one.amount for one in found.lines] == ["177.00", "183.00"]


def test_a_price_without_decimals_is_a_price_to_the_cent(tmp_path, monkeypatch):
    """40 pieces at 18 are 720,00, and the row prints 740,00, of the price of 18,50: half a euro for each piece is no rounding."""
    copy = copy_of(tmp_path, monkeypatch, ROWS[0], ("2", "KM-3121", "Klep", "40", "st", "18", "18,50", "740,00"), ("Totaal", "907,40"))
    first = printed(copy, "1", "KM-3120", "6", "27,90")
    assert total_disagrees(copy, reading(first, printed(copy, "2", "KM-3121", "40", "18,50"))) is None
    assert total_disagrees(copy, reading(first, printed(copy, "2", "KM-3121", "40", "18"))).sum == "887.40"


def test_the_lines_and_the_total_may_stand_on_different_pages(tmp_path, monkeypatch):
    """A scan of two pages whose table goes on over the page break: two lines on page 1, the third and the total on page 2. The sum is over the
    lines of all pages and the total is found on the page it stands on, as the lines' own rows are, each by the page its quantity cites."""
    first = [box for n, row in enumerate(ROWS[:2]) for box in cells(100 + 80 * n, *row)]
    second = [box for n, row in enumerate((ROWS[2], ("Totaal", "315,80"))) for box in cells(100 + 80 * n, *row)]
    copy = two_pages(tmp_path, monkeypatch, (first, 400), (second, 400))
    found = total_disagrees(copy, three_lines(copy))
    assert (found.sum, found.difference) == ("265.80", "50.00")
    assert [one.source.page for one in found.lines] == [1, 1, 2] and [one.source.page for one in found.totals] == [2]


def test_two_lines_of_the_reading_that_stand_on_one_row_leave_the_document_unjudged(tmp_path, monkeypatch):
    """The amount of a row is counted once: a reading in which two lines cite the same row (a line read twice) cannot be added up, and the document
    is left unjudged and not held against a total."""
    copy = copy_of(tmp_path, monkeypatch, *ROWS, ("Totaal", "315,80"))
    document = three_lines(copy)
    twice = document.model_copy(update={"lines": [document.lines[0], document.lines[0].model_copy(update={"line_id": "9"}), *document.lines[1:]]})
    assert total_disagrees(copy, document) is not None and total_disagrees(copy, twice) is None


def test_a_line_that_prints_its_total_and_no_price_counts_by_the_only_amount_on_its_row(tmp_path, monkeypatch):
    """A confirmation that prints a line total and no unit price (Task 14): the line has no price to work the amount out from, and the one
    amount on its row, which is not its quantity, is the amount of the line. Two amounts on such a row are no one amount."""
    rows = [("1", "KM-3120", "Kogelkraan", "6", "st", "167,40"), ("2", "KM-3121", "Klep", "4", "st", "73,20")]
    copy = copy_of(tmp_path / "a", monkeypatch, *rows, ("Totaal", "250,00"))
    document = reading(printed(copy, "1", "KM-3120", "6", None), printed(copy, "2", "KM-3121", "4", None))
    found = total_disagrees(copy, document)
    assert (found.sum, found.difference) == ("240.60", "9.40")
    two = copy_of(tmp_path / "b", monkeypatch, rows[0], ("2", "KM-3121", "Klep", "4", "st", "73,20", "18,30"), ("Totaal", "250,00"))
    assert total_disagrees(two, reading(printed(two, "1", "KM-3120", "6", None), printed(two, "2", "KM-3121", "4", None))) is None


def test_a_discount_is_part_of_the_line_amount_and_a_percentage_is_no_amount(tmp_path, monkeypatch):
    """6 pieces at 20,00 less 5 percent are 114,00, which the row prints beside its "5 %", and 10 pieces at 4,10 are 41,00: the lines add up
    to 155,00, and a total of 160,00 is 5,00 more."""
    rows = [("1", "KM-0101", "Klep", "6", "st", "20,00", "5", "%", "114,00"), ("2", "KM-0102", "Lager", "10", "st", "4,10", "41,00")]
    copy = copy_of(tmp_path, monkeypatch, *rows, ("Totaal", "160,00"))
    document = reading(printed(copy, "1", "KM-0101", "6", "20,00", discount="5"), printed(copy, "2", "KM-0102", "10", "4,10"))
    found = total_disagrees(copy, document)
    assert found is not None and (found.sum, found.difference) == ("155.00", "5.00")


def test_a_row_that_text_recognition_read_below_the_threshold_proves_no_amount_and_no_total(tmp_path, monkeypatch):
    """The amounts are read by text recognition alone: a row read at less than 0.90 in any of its boxes proves nothing, and with the amount of a
    line or the total unproven the document is not judged. A weak row that is neither (the titles, the head) matters not."""
    for number, (weak, found) in enumerate((({0: (1,)}, True), ({1: (6,)}, False), ({3: (1,)}, False), ({4: (1,)}, False))):
        copy = copy_of(tmp_path / f"w{number}", monkeypatch, ("Pos", "Artikel"), *ROWS, ("Totaal", "315,80"), weak=weak)
        assert (total_disagrees(copy, three_lines(copy)) is not None) is found, weak


def test_a_pdf_with_text_and_a_document_that_is_no_confirmation_are_never_judged(tmp_path, monkeypatch, madeup_out):
    """The nets read the record of a searchable copy: a PDF with a text layer is no copy, and a reading of another kind than a confirmation has
    no lines of a confirmation."""
    pdf = madeup_out / "MU01_conf.pdf"
    assert total_disagrees(pdf, reading(*[DocLine(line_id="1")])) is None
    copy = copy_of(tmp_path, monkeypatch, *ROWS, ("Totaal", "315,80"))
    assert total_disagrees(copy, three_lines(copy)) is not None                            # the control: a copy and a confirmation are judged
    assert total_disagrees(copy, three_lines(copy).model_copy(update={"kind": "cart"})) is None and total_disagrees(copy, reading()) is None


def test_a_line_whose_price_basis_or_quantity_is_in_doubt_leaves_the_document_unjudged(tmp_path, monkeypatch):
    """The amount is worked out from the values of the reading; one that the reading marks unreadable, or a price basis in doubt, is no ground for
    a sum: the document is left unjudged and the value goes to the buyer by itself."""
    copy = copy_of(tmp_path, monkeypatch, *ROWS, ("Totaal", "315,80"))
    plain = three_lines(copy)
    assert total_disagrees(copy, plain) is not None                                        # the control: the plain reading is judged
    for change in ({"quantity": plain.lines[0].quantity.model_copy(update={"uncertain": True})},
                   {"unit_price": plain.lines[0].unit_price.model_copy(update={"uncertain": True})},
                   {"price_basis": DocValue(value="1", uncertain=True)},
                   {"quantity": DocValue()}):
        broken = plain.model_copy(update={"lines": [plain.lines[0].model_copy(update=change), *plain.lines[1:]]})
        assert total_disagrees(copy, broken) is None, change


# --- the practice documents, read with the real engine ---

def codes_of(name: str, folder: Path = NETS) -> list[str]:
    return [row["item_code"] for row in expected(folder) if row["file"] == name]


def copy_with_real_engine(folder: Path, source: Path) -> Path:
    copy = folder / f"{source.stem}.searchable.pdf"
    searchable_copy(source, copy)
    return copy


def test_the_dark_scan_and_the_turned_photo_trip_their_own_net_and_the_scans_of_the_totals_trip_none_of_these_two(tmp_path, ocr):
    """The practice documents of aid/practice/nets read with the real engine, judged by the item codes expected.csv gives them: the dark scan has
    most lines of its page below the confidence threshold (8 of 10 in the committed picture) and is level; the photo that lies upside down and
    37 degrees slanted was turned a half and still slopes by 37 degrees, so it cannot be turned upright; the two scans of the totals are sharp and
    level and trip neither."""
    (tmp_path / "a").mkdir()
    dark = copy_with_real_engine(tmp_path / "a", DARK)
    found = read_badly(dark, codes_of(DARK.name))
    assert found is not None and found.page == 1 and 2 * found.low > found.lines and found.threshold == MIN_CONFIDENCE and not_upright(dark) is None
    (tmp_path / "b").mkdir()
    photo = copy_with_real_engine(tmp_path / "b", PHOTO)
    turned = not_upright(photo)
    assert turned is not None and turned.why == "slanted" and turned.turned == 180 and turned.slant == pytest.approx(-37.0, abs=1.5)
    assert read_badly(photo, codes_of(PHOTO.name)) is None
    for number, scan in enumerate((TOTAL_REACHED, TOTAL_SHORT)):
        (tmp_path / f"t{number}").mkdir()
        copy = copy_with_real_engine(tmp_path / f"t{number}", scan)
        assert read_badly(copy, codes_of(scan.name)) is None and not_upright(copy) is None


def test_no_practice_scan_of_the_other_folders_is_read_badly_or_cannot_be_turned_upright(tmp_path, ocr):
    """The thirteen scans of aid/practice/scans, the scan of the amounts (a03) and the scans of the other nets: a sharp scan, one turned a quarter,
    slanted by 2 degrees, blurred, photographed (a shadow, grain, specks and a poor JPEG, sideways with an orientation tag), over two pages, with
    a text head, cut off, a packing slip, a copier's text layer, a large phone photo and one cropped close under its last line: the engine reads
    each at a confidence of at least 0.90 but for a line or two, and every page lies level or is turned upright."""
    scans = [SCANS / name for name in sorted({row["file"] for row in expected(SCANS)})]
    scans.append(REPO_ROOT / "aid" / "practice" / "amounts" / "a03_scan.pdf")
    assert len(scans) == 14
    for number, scan in enumerate(scans):
        (tmp_path / str(number)).mkdir()
        copy = copy_with_real_engine(tmp_path / str(number), scan)
        folder = SCANS if scan.parent == SCANS else scan.parent
        assert read_badly(copy, codes_of(scan.name, folder)) is None, scan.name
        assert not_upright(copy) is None, scan.name


# --- the pipeline, end to end ---

def audit_of(ran) -> dict:
    return json.loads((ran.case.root / "audit.json").read_text(encoding="utf-8"))


def steps_of(ran) -> list[str]:
    return sorted(path.name for path in (ran.case.root / "steps").glob("02_*.json"))


def nets_answer(case: make.NetsCase) -> str:
    """The answer of a perfect reader to the confirmation of a case of the nets: each value as the row prints it, citing the whole row, no price
    basis and no net price (the confirmation prints neither), read from the text version of the same page."""
    lines = extract_lines(io.BytesIO(make._nets_confirmation_pdf(case)))

    def row_of(prefix: str) -> TextLine:
        return next(one for one in lines if one.text.startswith(prefix))
    header = {"supplier": value_said(case.supplier, row_of(case.supplier)), "po_reference": value_said(case.po_number, row_of("Uw inkooporder")),
              "version_hint": NOTHING, "document_date": value_said("21-10-2026", row_of("Datum:")), "currency": value_said("EUR", row_of("Valuta:")),
              "incoterm": value_said("DAP Rotterdam", row_of("Leveringsvoorwaarden:")), "capture_date": NOTHING}
    rows = []
    for shown in case.shown:
        row = row_of(f"{shown.pos} {shown.code}")
        texts = {"item_code": shown.code, "description": shown.description, "quantity": shown.quantity, "unit": shown.unit, "unit_price": shown.price,
                 "delivery_date": "16-11-2026"}
        rows.append({"line_id": shown.pos, "price_basis": NOTHING, "discount_pct": NOTHING, "net_price": NOTHING,
                     **{name: value_said(text, row) for name, text in texts.items()}})
    return json.dumps({"language": "nl", **header, "lines": rows})


def case_of(name: str) -> make.NetsCase:
    return next(case for case in NETS_CASES if case.name == name)


def test_a_scan_whose_lines_do_not_reach_its_total_goes_whole_to_the_buyer_and_the_supplier_is_asked_nothing(tmp_path, madeup_out, ocr):
    """The practice scan n03 prints three lines of 421,00, 50,00 and 16,00 and a total of 537,00, 50,00 above their sum. The reading is perfect
    and every line agrees with its order, so the rules find nothing to ask or to change, and the case would close; the lines found do not reach the
    total the document states, so the whole case goes to the buyer by the pipeline's own rule C03 with the reason of its own: one REVIEW action,
    no question, no message, nothing prepared or written. The evidence is a step of the case, 02_total_disagrees, and of the audit, and no other
    net wrote one."""
    case = case_of("n03_total_not_reached")
    ran = run(tmp_path, madeup_out, TOTAL_SHORT, nets_answer(case), (NETS / "po_253131.pdf",))
    r = ran.result
    assert r.error is None and r.status == "review" and (r.messages, r.write_entries) == ([], []) and r.findings.flags == [] and r.findings.uncompared == []
    assert SCAN_TOTAL_RULE == "C03" and SCAN_TOTAL == "scan lines do not add up to the printed total" and SCAN_TOTAL_STEP == "02_total_disagrees.json"
    assert [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions] == [("C03", "REVIEW", [], SCAN_TOTAL)]
    assert [(item.finding_id, item.field, item.reason) for item in r.review_items] == [(None, None, SCAN_TOTAL)]
    evidence = ran.case.read_step("total_disagrees")
    assert (evidence["sum"], evidence["difference"], evidence["tax"]) == ("487.00", "50.00", "0.00")
    assert [(one["line_id"], one["amount"]) for one in evidence["lines"]] == [("1", "421.00"), ("2", "50.00"), ("3", "16.00")]
    assert [(one["amount"], one["source"]["text"]) for one in evidence["totals"]] == [("537.00", "Totaal 537,00")]
    assert steps_of(ran) == ["02_read_document.json", SCAN_TOTAL_STEP]
    names = [step["name"] for step in audit_of(ran)["steps"]]
    assert names.count("total_disagrees") == 1 and names.index("total_disagrees") == names.index("read_document") + 1
    assert [decision["rule_id"] for decision in audit_of(ran)["decisions"]] == ["C03"]


def test_the_same_scan_with_a_total_that_its_lines_reach_closes_as_any_case_does(tmp_path, madeup_out, ocr):
    """The practice scan n02 is the same table with a total that is the sum of its lines, to the cent: no net holds it back, no step of a net is
    written, and the case ends as it would without the nets (every line agrees with its order)."""
    case = case_of("n02_total_reached")
    ran = run(tmp_path, madeup_out, TOTAL_REACHED, nets_answer(case), (NETS / "po_253130.pdf",))
    assert ran.result.error is None and ran.result.status == "closed" and steps_of(ran) == ["02_read_document.json"]
    assert not {a.rule_id for a in ran.result.actions} & set(RULES) and outcome(ran)["uncertain"] == []


def test_a_dark_scan_goes_whole_to_the_buyer_under_its_rule(tmp_path, madeup_out, ocr):
    """The practice scan n01 is MU01 as a dark picture: text recognition reads 8 lines of its 10 at a confidence below 0.90, though it reads the
    codes of the order, so a reading that is perfect cannot be proven on it. The number of the order is read below 0.90 too (the words before the
    number are misread as well), so since fix A of P31 the intake leaves the scan to the buyer as a number that is not certain, and the case is
    opened by hand on the order as the review page opens one (a guess, rule G01). The whole case goes to the buyer by the pipeline's rule C02 with its
    own reason, before G01, and the evidence is the step 02_read_badly with the page, its lines, the lines below the threshold and the lowest
    confidence. Nothing is asked or prepared, and every finding has C02's reason."""
    ran = run(tmp_path, madeup_out, DARK, answer_from_spec("MU01"), by_hand=True)
    r = ran.result
    assert r.error is None and r.status == "review" and (r.messages, r.write_entries) == ([], [])
    assert SCAN_DARK_RULE == "C02" and SCAN_DARK == "scan read badly: most lines of a page are below the confidence threshold"
    assert SCAN_DARK_STEP == "02_read_badly.json" and ran.case.po_found_by == "held number"
    assert [(a.rule_id, a.route) for a in r.actions] == [("C02", "REVIEW"), ("G01", "REVIEW")] and r.actions[0].reason == SCAN_DARK
    assert r.actions[0].finding_ids and r.actions[1].finding_ids == []
    assert {item.reason for item in r.review_items if item.finding_id is not None} == {SCAN_DARK}
    assert [item.reason for item in r.review_items if item.finding_id is None] == [pipeline.GUESSED_PO]
    evidence = ran.case.read_step("read_badly")
    assert (evidence["page"], evidence["lines"], evidence["threshold"]) == (1, 10, MIN_CONFIDENCE) and 2 * evidence["low"] > evidence["lines"]
    assert evidence["items"] >= 1 and evidence["lowest"] < MIN_CONFIDENCE
    assert steps_of(ran) == sorted(["02_read_badly.json", "02_read_document.json"])
    assert [decision["rule_id"] for decision in audit_of(ran)["decisions"]] == ["C02", "G01"]


def test_a_scan_read_without_an_ai_service_goes_whole_to_the_buyer_with_its_values_filled_in(tmp_path, madeup_out, ocr):
    """A layout template reads the searchable copy of a scan as it reads any PDF, and asks nothing about how sure the text recognition was: no second
    reading stands against it. So the whole case goes to the buyer by the pipeline's rule C05 with its own reason, the lines filled in and compared,
    nothing asked and nothing prepared; the step 02_one_reading names the page and the reader."""
    ran = run(tmp_path, madeup_out, SCANS / "s01_sharp_MU01.pdf", answer_from_spec("MU01"))
    assert ran.result.status == "closed" and SCAN_ALONE_RULE not in {a.rule_id for a in ran.result.actions}      # an AI reader proves its values
    d = ran.deps.model_copy(update={"reader": pipeline.read_with_parser})
    r = run_case(ran.case, d, rerun=True)
    assert r.error is None and r.status == "review" and (r.messages, r.write_entries) == ([], []) and r.findings is not None
    assert SCAN_ALONE_RULE == "C05" and SCAN_ALONE == "scan read once: no AI service saw the picture" and SCAN_ALONE_STEP == "02_one_reading.json"
    assert [(a.rule_id, a.route) for a in r.actions][:1] == [("C05", "REVIEW")]
    evidence = ran.case.read_step("one_reading")
    assert evidence["page"] == 1 and evidence["reader"].startswith("parser:") and evidence["items"] >= 1
    again = run_case(ran.case, ran.deps, rerun=True)
    assert again.status == "closed" and not (ran.case.root / "steps" / SCAN_ALONE_STEP).exists()


def test_a_scan_read_by_a_service_that_was_sent_no_picture_goes_whole_to_the_buyer(tmp_path, madeup_out, ocr):
    """The route of Microsoft 365 Copilot takes no pictures: it is sent the text that text recognition read, so its answer is no second reading of
    the paper. A digit that text recognition misread stands in the answer and in the text the answer is proven on, and nothing disagrees. The case
    goes to the buyer under C05, as after a layout template; a service that sees the picture closes the same case."""
    ran = run(tmp_path / "text", madeup_out, SCANS / "s01_sharp_MU01.pdf", answer_from_spec("MU01"), takes_images=False)
    r = ran.result
    assert ran.client.requests[0].pdf == ran.case.input_files[0].read_bytes() and r.error is None and r.status == "review" and (r.messages, r.write_entries) == ([], [])
    assert [(a.rule_id, a.route) for a in r.actions][:1] == [("C05", "REVIEW")]
    assert ran.case.read_step("one_reading")["reader"].startswith("llm:")
    seen = run(tmp_path / "seen", madeup_out, SCANS / "s01_sharp_MU01.pdf", answer_from_spec("MU01"))
    assert seen.client.requests[0].pdf == (SCANS / "s01_sharp_MU01.pdf").read_bytes() and seen.result.status == "closed"


def test_a_scan_that_waits_stays_under_the_rule_when_the_reading_of_scans_is_turned_off(tmp_path, madeup_out, ocr):
    """A buyer who turns the reading of scans off expects a scan to come to him. A case opened before still holds its searchable copy, which the
    layout templates read as any text: it stays under C05."""
    ran = run(tmp_path, madeup_out, SCANS / "s01_sharp_MU01.pdf", None)
    assert ran.result.status == "review" and SCAN_ALONE_RULE in {a.rule_id for a in ran.result.actions}
    off = ran.deps.model_copy(update={"settings": ran.deps.settings.model_copy(update={"scan_reading": False})})
    r = run_case(ran.case, off, rerun=True)
    assert r.status == "review" and SCAN_ALONE_RULE in {a.rule_id for a in r.actions}
    assert (ran.case.root / "steps" / SCAN_ALONE_STEP).is_file()


def test_the_option_known_layouts_first_leaves_a_scan_to_the_ai_service(tmp_path, madeup_out, ocr):
    """The searchable copy of a scan has a text layer, and still it is a scan: a template would read it with no second reading beside it."""
    ran = run(tmp_path, madeup_out, SCANS / "s01_sharp_MU01.pdf", answer_from_spec("MU01"))
    first = ran.deps.model_copy(update={"settings": ran.deps.settings.model_copy(update={"template_first": True, "reader": "llm"})})
    r = run_case(ran.case, first, rerun=True)
    assert r.status == "closed" and not (ran.case.root / "steps" / pipeline.TEMPLATE_FIRST_STEP).exists()
    assert json.loads((ran.case.root / "steps" / "02_read_document.json").read_text(encoding="utf-8"))["reader"].startswith("llm:")
    assert pipeline.planned_reading(ran.case, first) is None                        # the case has run


def test_a_photo_that_cannot_be_turned_upright_goes_whole_to_the_buyer_under_its_rule(tmp_path, madeup_out):
    """The practice photo n04 lies upside down and slanted: the engine reads its words in every direction and the rows of its lines break up, so
    the scan is not placed by the intake (no number of an order stands in the lines of the copy), and a case opened by hand for it, with the
    copy and the original as the intake opens one, is held by rule C04: the reading of a perfect reader cannot be proven on the copy, and the
    buyer is told why. The step 02_not_upright says the page, that it was turned a half, how its rows slope and the limit."""
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"scan_reading": True}))
    copy = tmp_path / "work" / "n04.searchable.pdf"
    searchable_copy(PHOTO, copy)
    case = open_case(d.settings.cases_root, "confirmation", [copy, PHOTO], "250101", NOW)
    d = d.model_copy(update={"reader": llm_reader(Printing(answer_from_spec("MU01")))})
    r = run_case(case, d)
    assert r.error is None and r.status == "review" and (r.messages, r.write_entries) == ([], [])
    assert SCAN_UPRIGHT_RULE == "C04" and SCAN_UPRIGHT == "scan cannot be turned upright" and SCAN_UPRIGHT_STEP == "02_not_upright.json"
    assert SCAN_UPRIGHT_RULE in [a.rule_id for a in r.actions] and {a.route for a in r.actions} == {"REVIEW"}
    evidence = case.read_step("not_upright")
    assert (evidence["page"], evidence["why"], evidence["turned"], evidence["limit"]) == (1, "slanted", 180, MAX_SLANT)
    assert abs(evidence["slant"]) > MAX_SLANT and evidence["boxes"] > 0
    assert [decision["rule_id"] for decision in json.loads((case.root / "audit.json").read_text(encoding="utf-8"))["decisions"]][:1] == [SCAN_UPRIGHT_RULE]


@pytest.mark.parametrize("name", ["s01_sharp_MU01.pdf", "s02_quarter_MU01.pdf", "s03_slant_MU10.pdf", "s04_blurred_MU01.pdf", "s05_photo_MU10.jpg",
                                  "s06_two_pages_MU04.pdf", "s07_head_text_MU01.pdf", "s08_cut_MU01.pdf", "s10_text_and_scan_MU04.pdf",
                                  "s11_copier_layer_MU01.pdf", "s12_phone_photo_MU01.jpg", "s13_low_last_line_MU01.pdf"], ids=lambda one: one.split("_")[0])
def test_no_practice_scan_of_a_confirmation_is_held_back_by_a_net_but_the_cut_one_by_its_own(tmp_path, madeup_out, ocr, name):
    """Each of the twelve practice scans of a confirmation, placed by the intake and run with a perfect reading of the made-up confirmation it is a
    picture of, ends with none of the three rules of the nets and writes none of their steps; the cut scan s08 is held by its own rule C01 alone."""
    case_id = name.split("_")[-1].split(".")[0]
    ran = run(tmp_path, madeup_out, SCANS / name, answer_from_spec(case_id))
    rules = {a.rule_id for a in ran.result.actions}
    assert ran.result.error is None and not rules & set(RULES), (name, rules)
    assert (SCAN_CUT_RULE in rules) is (name == "s08_cut_MU01.pdf")
    assert not [step for step in steps_of(ran) if step in {SCAN_DARK_STEP, SCAN_TOTAL_STEP, SCAN_UPRIGHT_STEP}]


def test_with_the_setting_off_the_nets_hold_nothing_back_and_leave_no_step(tmp_path, madeup_out, ocr):
    """The case of the scan that does not reach its total, run again with scan_reading off, is what it is without the nets: no action of a net
    and no step of one, though the copy is still the first file of the case."""
    case = case_of("n03_total_not_reached")
    ran = run(tmp_path, madeup_out, TOTAL_SHORT, nets_answer(case), (NETS / "po_253131.pdf",))
    assert [a.rule_id for a in ran.result.actions] == ["C03"] and (ran.case.root / "steps" / SCAN_TOTAL_STEP).exists()
    off = ran.deps.model_copy(update={"settings": ran.deps.settings.model_copy(update={"scan_reading": False})})
    again = run_case(ran.case, off, rerun=True)
    assert not {a.rule_id for a in again.actions} & set(RULES) and again.status != "review" and not (ran.case.root / "steps" / SCAN_TOTAL_STEP).exists()


def test_a_pdf_with_text_is_never_judged_by_a_net(tmp_path, madeup_out, ocr):
    """The made-up confirmation MU04 as a PDF with a text layer, with scan_reading on, has no copy and no record: no net can hold it, whatever the
    page says, and no step of a net is written."""
    ran = run(tmp_path, madeup_out, madeup_out / "MU04_conf.pdf", answer_from_spec("MU04"))
    assert not {a.rule_id for a in ran.result.actions} & set(RULES) and steps_of(ran) == ["02_read_document.json"]


def test_a_step_that_an_earlier_attempt_left_is_removed_when_the_run_judges_the_net_not_to_apply(tmp_path, madeup_out, ocr):
    """The practice scan that reaches its total, run once more with a stale step file of each net in its case folder, ends with the files gone,
    as the other steps that are written only when they apply are removed when a run writes none."""
    case = case_of("n02_total_reached")
    ran = run(tmp_path, madeup_out, TOTAL_REACHED, nets_answer(case), (NETS / "po_253130.pdf",))
    stale = [ran.case.root / "steps" / name for name in (SCAN_DARK_STEP, SCAN_TOTAL_STEP, SCAN_UPRIGHT_STEP)]
    for path in stale:
        path.write_text("{}", encoding="utf-8")
    again = run_case(ran.case, ran.deps, rerun=True)
    assert not any(path.exists() for path in stale) and again.status == ran.result.status


def test_a_case_held_whole_by_a_net_takes_nothing_off_the_list_of_changes_to_enter_in_exact(tmp_path, madeup_out, monkeypatch):
    """The open changes of the list "In Exact invoeren" that a document names again as Exact holds them leave the list (withdrawn), but not for a
    case that goes whole to the buyer: with a stand-in for withdraw, a case with its findings and its list read asks for the withdrawal once, and a
    case held by any of the three nets does not ask."""
    d = deps(tmp_path, madeup_out)
    from aid.comparison import Match
    from aid.sources.upload import open_upload_case
    case = open_upload_case(d.settings.cases_root, [madeup_out / "MU01_conf.pdf"], "250101", "confirmation", d.clock())
    asked = []
    monkeypatch.setattr(pipeline, "withdraw", lambda *arguments, **named: asked.append(arguments[2]))
    findings = Findings(version=1, flags=[], matches=[Match(field="price", po_line_ids=["1"], doc_line_ids=["1"], value="12.50")], uncompared=[])
    evidence = {"scan_dark": ReadBadly(page=1, lines=4, low=3, threshold=0.9, lowest=0.4, items=1),
                "scan_total": TotalDisagrees(sum="1.00", tax="0.00", difference="1.00", totals=[], lines=[]),
                "scan_turned": NotUpright(page=1, why="nothing read", turned=0, boxes=0, sideways=0, level=0, slant=0.0, limit=MAX_SLANT)}
    for held in (None, *evidence):
        run_of_the_case = pipeline._Run(case, d)
        run_of_the_case.findings, run_of_the_case.listed = findings, True
        if held is not None:
            setattr(run_of_the_case, held, evidence[held])
        run_of_the_case.withdrawn(object())
    assert asked == [{("1", "price")}]


def test_the_nets_come_after_the_page_cut_off_and_before_a_guessed_order_in_the_order_of_their_rules(tmp_path, madeup_out, ocr, monkeypatch):
    """When more than one rule holds the whole case, the actions stand in the order I01, C01, C02, C03, C04, G01, L01: the first takes every
    finding and each of the others stands alone, so that the buyer reads every reason. With every judge made to find something, the cut
    scan s08 of MU01 has C01 first, then the three nets, and every reason has its own review item."""
    from aid.readers.cut_off import CutOff
    monkeypatch.setattr(pipeline, "cut_off", lambda copy, codes: CutOff(page=1, line=9, text="2 KM-1002", bottom=205.9, height=208.08, gap=2.18,
                                                                         pitch=15.1, limit=18.88))
    monkeypatch.setattr(pipeline, "read_badly", lambda copy, codes: ReadBadly(page=1, lines=4, low=3, threshold=0.9, lowest=0.4, items=1))
    monkeypatch.setattr(pipeline, "total_disagrees",
                        lambda copy, doc, *more: TotalDisagrees(sum="1.00", tax="0.00", difference="1.00", totals=[], lines=[]))
    monkeypatch.setattr(pipeline, "not_upright", lambda copy: NotUpright(page=1, why="slanted", turned=0, boxes=9, sideways=0, level=9, slant=20.0, limit=MAX_SLANT))
    ran = run(tmp_path, madeup_out, SCANS / "s01_sharp_MU01.pdf", answer_from_spec("MU01"))
    assert [(a.rule_id, a.route) for a in ran.result.actions] == [("C01", "REVIEW"), ("C02", "REVIEW"), ("C03", "REVIEW"), ("C04", "REVIEW")]
    assert [a.finding_ids for a in ran.result.actions[1:]] == [[], [], []]
    assert [item.reason for item in ran.result.review_items][-3:] == [SCAN_DARK, SCAN_TOTAL, SCAN_UPRIGHT]
    assert steps_of(ran) == sorted(["02_cut_off.json", SCAN_DARK_STEP, SCAN_TOTAL_STEP, SCAN_UPRIGHT_STEP, "02_read_document.json"])


# --- the reasons on the page, in the digest and in the manual ---

def test_each_reason_stands_on_the_page_and_in_the_digest_in_both_languages(tmp_path, madeup_out, ocr, monkeypatch):
    """The page and the digest say a reason by its label, in Dutch and in English, with the same keys in both languages; the label is the sentence
    of the table of the manual. The case is the dark scan, whose findings all carry its reason."""
    for reason, labels in LABELS.items():
        for language in ("nl", "en"):
            assert reason_label(reason, STRINGS[language]) == labels[language], (reason, language)
    assert set(STRINGS["nl"]) == set(STRINGS["en"])
    ran = run(tmp_path, madeup_out, DARK, answer_from_spec("MU01"), by_hand=True)
    view = load_case_view(ran.case)
    for language in ("nl", "en"):
        assert LABELS[SCAN_DARK][language] in str(page_rows(view.flags + view.uncompared, language)), language
        digest = build_digest([ran.result], [], ran.deps.settings.model_copy(update={"language": language}), date(2026, 12, 7))
        assert LABELS[SCAN_DARK][language] in digest.text, language


def test_the_three_reasons_are_in_the_manuals_tables_and_the_setting_names_them():
    """The table of reasons of the manual (2.4) holds each reason with its two labels, section 3.15 has a paragraph for the nets, the row of
    scan_reading (3.2) says that a scan read badly, a scan whose lines do not reach its total and a photo that cannot be turned upright stay
    with the buyer as whole cases, and the tree of a case folder (3.1) names the three step files."""
    manual = (REPO_ROOT / "aid" / "MANUAL.md").read_text(encoding="utf-8")
    for reason, labels in LABELS.items():
        assert f"| {reason} | {labels['nl']} | {labels['en']} |" in manual, reason
    for step in (SCAN_DARK_STEP, SCAN_TOTAL_STEP, SCAN_UPRIGHT_STEP, SCAN_ALONE_STEP):
        assert step in manual, step
    [row] = [line for line in manual.split("\n") if line.startswith("| `scan_reading` |")]
    assert "**Three more cases of a whole scan.**" in manual and "section 3.15" in row
    assert all(words in row for words in ("read badly", "do not add up", "cannot be turned upright"))
