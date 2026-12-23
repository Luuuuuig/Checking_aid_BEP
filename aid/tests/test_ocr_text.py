"""Tests of text recognition on the PC and the searchable copy of a scan (aid/readers/ocr_text.py).

Two kinds of test. The first kind reads real pages with the real engine: the made-up scan MU05 of aid/madeup/out and the practice
documents of aid/practice/scans (the copies are made once per test session, a page takes about a second and a half). The second kind
gives the module a stand-in for the engine, which answers with the boxes a test chose: that holds the rules of the copy (rows, slant,
turns, the confidence kept with each line) exactly, and holds that no text page is ever read with OCR. Nothing here reaches the
network, and nothing here is a real document."""
import hashlib
import io
import json
import math
import re
import threading
import time
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from PIL import Image, ImageDraw, ImageOps
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from aid.practice import make
from aid.practice.make import SCANS, expected
from aid.readers import ocr_text
from aid.readers.ocr_text import DPI, MIN_CONFIDENCE, OcrLine, OcrRecord, Reading, Segment, ocr_record, picture_pages, searchable_copy
from aid.readers.pdf_text import extract_lines, extract_rows, render_page
from aid.readers.price_basis import _titles_of

REPO_ROOT = Path(__file__).resolve().parents[2]
MADEUP = REPO_ROOT / "aid" / "madeup" / "out"
MU05 = MADEUP / "MU05_conf.pdf"
BASIS_OUT = REPO_ROOT / "aid" / "basis_practice" / "out"       # the practice set of the price basis


# --- the real engine, once per session ---

@pytest.fixture(scope="session")
def copies(tmp_path_factory):
    """copy(source) gives (the searchable copy, its record) of a scan, made with the real engine the first time it is asked for in the
    test session and kept for the tests after it: the engine reads about one page in a second and a half."""
    folder = tmp_path_factory.mktemp("copies")
    made: dict[Path, tuple[Path, OcrRecord]] = {}

    def copy(source: Path) -> tuple[Path, OcrRecord]:
        if source not in made:
            dest = folder / f"{len(made):02d}_{source.stem}.pdf"
            made[source] = (dest, searchable_copy(source, dest))
        return made[source]
    return copy


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows_of(file: str) -> list[dict[str, str]]:
    """The rows of aid/practice/scans/expected.csv of a file that the aid should read without the buyer."""
    return [row for row in expected(SCANS) if row["file"] == file and row["to_buyer"] == "no"]


def holds_the_row(line_text: str, row: dict[str, str]) -> bool:
    """Whether a text line holds a row of expected.csv as the document prints it: the quantity, the unit in the document's own word,
    and the price with its comma, one after the other (a packing slip has no price)."""
    price = row["price"].replace(".", ",")
    pattern = rf"(?<!\S){re.escape(row['quantity'])} \S+" + (rf" {re.escape(price)}" if price else "") + r"(?!\S)"
    return re.search(pattern, line_text) is not None


def line_of(copy: Path, code: str) -> str:
    """The text of the one line of the copy that holds an item code."""
    found = [line.text for line in extract_lines(copy) if code in line.text]
    assert len(found) == 1, (code, found)
    return found[0]


# --- the stand-in for the engine ---

class StandIn:
    """A stand-in for the engine: it answers each call with the next reading it was made with (the last one again after that), and
    keeps the pictures it was given, so that a test can count the readings and see how each picture was turned."""

    def __init__(self, *readings: Reading):
        self.readings = list(readings)
        self.pictures: list[Image.Image] = []

    @property
    def sizes(self) -> list[tuple[int, int]]:
        return [picture.size for picture in self.pictures]

    def read(self, image: Image.Image) -> Reading:
        self.pictures.append(image.copy())
        return self.readings[min(len(self.pictures), len(self.readings)) - 1] if self.readings else Reading([], 0, 0)


def box(x0: float, y0: float, x1: float, y1: float, tilt: float = 0.0) -> tuple[tuple[float, float], ...]:
    """The four corners of a text box as the engine gives them, clockwise from the top left, in pixels with y downward. A tilt in
    degrees turns the box about its top left corner, clockwise on the page: its text then slopes down to the right."""
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    w, h = x1 - x0, y1 - y0
    return tuple((x0 + dx * c - dy * s, y0 + dx * s + dy * c) for dx, dy in ((0, 0), (w, 0), (w, h), (0, h)))


def blank_picture(path: Path, size: tuple[int, int] = (1000, 1200), format: str = "PNG") -> Path:
    Image.new("RGB", size, "white").save(path, format=format)
    return path


def with_stand_in(monkeypatch, *readings: Reading) -> StandIn:
    stand_in = StandIn(*readings)
    monkeypatch.setattr(ocr_text, "_engine", lambda: stand_in)
    return stand_in


def made_from(tmp_path, monkeypatch, segments: list[Segment], size: tuple[int, int] = (1000, 1200)) -> tuple[Path, OcrRecord]:
    """The searchable copy of a blank picture that the stand-in reads as `segments` (upright, no turn asked for)."""
    with_stand_in(monkeypatch, Reading(segments, 0, 0))
    dest = tmp_path / "copy.pdf"
    return dest, searchable_copy(blank_picture(tmp_path / "page.png", size), dest)


def slanted_page(slope_degrees: float, tilt: float) -> list[Segment]:
    """Four rows of six boxes on a page 1000 pixels wide, the rows sloping by `slope_degrees` about the middle of the page, while the
    engine says the boxes are tilted by `tilt` degrees, which comes out too low on real scans."""
    slope = math.tan(math.radians(slope_degrees))
    segments = []
    for row in range(4):
        for col in range(6):
            x0 = 100 + 140 * col
            y0 = 200 + 55 * row + (x0 - 500) * slope
            segments.append(Segment(box(x0, y0, x0 + 120, y0 + 32, tilt=tilt), f"r{row}c{col}", 0.99))
    return segments


# --- the copy of a scan reads back like a text layer ---

def test_the_copy_of_mu05_reads_back_line_for_line(copies):
    """The made-up scan MU05, a picture without a text layer: the lines of its copy, as extract_lines numbers them, are the lines of
    the confirmation, each table row one line (the first trial of 7 December split each row in two), and the record keeps the same
    numbering with the confidence of each line."""
    dest, record = copies(MU05)
    lines = extract_lines(dest)
    assert [line.text for line in lines] == [
        "S05", "Orderbevestiging", "Uw inkooporder 250105", "Datum: 21-10-2026", "Valuta: EUR", "Leveringsvoorwaarden: DAP Rotterdam",
        "Pos Artikel Omschrijving Aantal Eenheid Prijs Per Leverdatum",
        "1 KM-0501 Filterelement 10 micron 6 st 27,90 1 16-11-2026",
        "2 KM-0502 Snelkoppeling 1/2 inch 12 st 9,35 1 16-11-2026",
        "3 KM-0503 Kogellager 6204 20 st 4,10 1 16-11-2026"]
    assert (lines[2].page, lines[2].line) == (1, 3)
    assert "6 st 27,90 1 16-11-2026" in lines[7].text
    assert record.original == "MU05_conf.pdf" and record.sha256 == sha256(MU05)
    assert [(line.page, line.line, line.text) for line in record.lines] == [(line.page, line.line, line.text) for line in lines]
    assert all(line.confidence >= MIN_CONFIDENCE for line in record.lines)
    assert ocr_record(dest) == record


def test_every_practice_scan_reads_its_numbers(copies):
    """Each item code, quantity and price of expected.csv stands in the copy of its scan, on the line of the item code and in the order
    the document prints them, for every line that the aid should read without the buyer (the cut-off scan keeps its third line out)."""
    names = sorted({row["file"] for row in expected(SCANS)})
    assert len(names) >= 12
    for name in names:
        dest, _ = copies(SCANS / name)
        for row in rows_of(name):
            assert holds_the_row(line_of(dest, row["item_code"]), row), (name, row)


def test_every_row_of_the_slanted_and_the_photo_scan_is_one_line(copies):
    """A page that is slanted by a few degrees drifts a row of 400 points by about 14 points, so boxes of one row that are written at
    their own tops fall into several lines. The slanted scan (2 degrees), the phone photo (3 degrees, a shadow, grain, specks) and the
    large phone photo (3 degrees) keep every row of the confirmation in one line: as many lines as the text layer of the made-up
    confirmation that was scanned, and the quantity and price on the line of each item code."""
    for name, original in (("s03_slant_MU10.pdf", "MU10_conf.pdf"), ("s05_photo_MU10.jpg", "MU10_conf.pdf"),
                           ("s12_phone_photo_MU01.jpg", "MU01_conf.pdf")):
        dest, _ = copies(SCANS / name)
        assert len(extract_lines(dest)) == len(extract_lines(MADEUP / original)), name
        for row in rows_of(name):
            assert holds_the_row(line_of(dest, row["item_code"]), row), (name, row)


def test_a_row_of_the_copy_starts_and_ends_where_the_printed_row_does(copies):
    """The engine's box is wider than the print in it, 2 or 3 points on each side of a line of 10 point text, and the copy used to write each
    word as wide as its box. Each word is now written at the width of its print: the first word of each row of the copy of the sharp
    scan, the blurred scan and the scan of two pages starts, and its last word ends, where the first and the last word of the row of the
    made-up PDF that was scanned do, to within a point on average and two and a half at most (the bold 14 point "S01" is the widest), and
    not 2 or 3 points outside it on average."""
    for name, original in (("s01_sharp_MU01.pdf", "MU01"), ("s04_blurred_MU01.pdf", "MU01"), ("s06_two_pages_MU04.pdf", "MU04")):
        printed, copied = extract_rows(MADEUP / f"{original}_conf.pdf"), extract_rows(copies(SCANS / name)[0])
        assert len(printed) == len(copied) > 5, name
        starts = [after.words[0].x0 - before.words[0].x0 for before, after in zip(printed, copied, strict=True)]
        ends = [after.words[-1].x1 - before.words[-1].x1 for before, after in zip(printed, copied, strict=True)]
        for gaps in (starts, ends):
            assert abs(sum(gaps) / len(gaps)) < 1.0 and max(abs(gap) for gap in gaps) < 2.5, (name, gaps)


# The practice confirmations of the price basis whose title row the engine reads box by box, as the print stands. PB05 is left out: the
# engine reads its last two titles, "Preis/50 Stk." and "Liefertermin", as "Preis/50 Stk.L" and "iefertermin", so that the letter L,
# which stands in the first box, leaves no gap before the second, and no width of a word can give it back.
TITLES_AS_PRINTED = ["PB01", "PB02", "PB03", "PB04", "PB06", "PB07", "PB08", "PB09", "PB10"]


@pytest.mark.parametrize("case", TITLES_AS_PRINTED)
def test_the_titles_of_a_scan_are_cut_where_the_pdf_cuts_them(copies, tmp_path, case):
    """The titles of a row are its words cut where two stand further apart than an average character of theirs (what the price basis
    reads the title of the price column by). The practice confirmations of the price basis put their column titles 10 points apart: a
    copy that writes each word as wide as the box stands the titles 5 points apart, and "Aantal Eenheid Prijs Levering", four titles
    of PB04, came out as one. The row of titles of the copy of each scan has the titles of the PDF's row, the same words in the same
    cuts."""
    pdf = BASIS_OUT / f"{case}_conf.pdf"
    scan = tmp_path / f"{case}.pdf"
    scan.write_bytes(make._picture_pdf(make._rendered(pdf), scan.stem))

    def titles_of_the_row_above_the_items(path: Path) -> list[str]:
        rows = extract_rows(path)
        first = next(number for number, row in enumerate(rows) if "PB-" in row.line.text)
        return ["".join(" ".join(word.text for word in title).split()).casefold() for title in _titles_of(rows[first - 1])]

    cuts = titles_of_the_row_above_the_items(pdf)
    assert len(cuts) >= 6
    assert titles_of_the_row_above_the_items(copies(scan)[0]) == cuts


def test_a_photo_with_an_orientation_tag_reads_upright(copies):
    """A phone stores a photo sideways and says in its orientation tag how to turn it: the copy is of the photo as it is seen, a page
    of the picture's size at 200 dpi, with the first line of the confirmation first."""
    path = SCANS / "s05_photo_MU10.jpg"
    with Image.open(path) as stored:
        assert stored.width > stored.height and stored.getexif().get(0x0112) == 6       # stored sideways, tag 6
        upright = ImageOps.exif_transpose(stored).size
    dest, _ = copies(path)
    with pdfplumber_page(dest) as page:
        assert (page.width, page.height) == pytest.approx((upright[0] * 72 / DPI, upright[1] * 72 / DPI), abs=0.01)
        assert page.width < page.height
    assert extract_lines(dest)[0].text == "S10" and extract_lines(dest)[2].text == "Ihre Bestellung 250110"


def pdfplumber_page(path: Path, number: int = 1):
    import pdfplumber

    class Held:
        def __enter__(self):
            self.document = pdfplumber.open(path)
            return self.document.pages[number - 1]

        def __exit__(self, *_):
            self.document.close()
    return Held()


def test_a_copier_text_layer_is_read_again(copies):
    """A scan with the text layer of a copier is a picture page too: the layer is the copier's own unchecked OCR, and a value proven
    against it would prove nothing. The practice scan has one wrong digit in that layer (12,58 for 12,50 on the line of KM-1002): the
    copy is made from the picture, so it reads 12,50, and the wrong layer is gone."""
    path = SCANS / "s11_copier_layer_MU01.pdf"
    assert "12,58" in " ".join(line.text for line in extract_lines(path))              # the copier's layer, as it is
    assert picture_pages(path) == [1]
    dest, record = copies(path)
    text = " ".join(line.text for line in extract_lines(dest))
    assert "12,58" not in text and "12,50" in line_of(dest, "KM-1002")
    assert record.lines and all(line.page == 1 for line in record.lines)


def test_a_quarter_turned_scan_is_made_upright(copies, tmp_path):
    """A page whose text stands on its side gets a quarter turn, the right way: the practice scan turned a quarter counter-clockwise,
    and the cut-off scan (a landscape page when upright) turned clockwise and upside down. The copy of each is upright and reads like
    the page."""
    dest, _ = copies(SCANS / "s02_quarter_MU01.pdf")
    with pdfplumber_page(dest) as page:
        assert page.width < page.height
    assert [line.text for line in extract_lines(dest)] == [line.text for line in extract_lines(MADEUP / "MU01_conf.pdf")]
    page = Image.open(io.BytesIO(render_page(SCANS / "s08_cut_MU01.pdf", 1, dpi=150))).convert("RGB")
    for name, turned in (("clockwise", page.transpose(Image.Transpose.ROTATE_270)), ("upside_down", page.transpose(Image.Transpose.ROTATE_180))):
        path, made = tmp_path / f"{name}.png", tmp_path / f"{name}.pdf"
        turned.save(path)
        searchable_copy(path, made)
        assert [line.text for line in extract_lines(made)][:3] == ["S01", "Orderbevestiging", "Uw inkooporder 250101"], name
        with pdfplumber_page(made) as upright:
            assert upright.width > upright.height, name                     # the cut-off page is wider than tall when it stands upright


def test_a_text_head_over_a_picture_table_keeps_its_words(copies):
    """A page with a text layer for its head and a picture for its table: the words of the text layer stay, and the OCR lines are
    added only where the picture holds no words. The copy reads as the made-up confirmation does, the head from the text layer, the
    column titles and the three lines from OCR, and the record holds those four lines only."""
    path = SCANS / "s07_head_text_MU01.pdf"
    assert picture_pages(path) == [1]
    dest, record = copies(path)
    assert [line.text for line in extract_lines(dest)] == [line.text for line in extract_lines(MADEUP / "MU01_conf.pdf")]
    assert [line.line for line in record.lines] == [7, 8, 9, 10]


def test_a_text_page_stays_as_it_is_beside_a_scanned_page(copies):
    """A file with one page of text and one scanned page: only the scanned page is read with OCR. The text page of the copy is the
    text page of the file, line for line, and the record holds lines of page 2 only."""
    path = SCANS / "s10_text_and_scan_MU04.pdf"
    assert picture_pages(path) == [2]
    dest, record = copies(path)
    page_one = [line for line in extract_lines(dest) if line.page == 1]
    assert [(line.line, line.text, round(line.top, 1)) for line in page_one] == [
        (line.line, line.text, round(line.top, 1)) for line in extract_lines(path) if line.page == 1]
    assert record.lines and {line.page for line in record.lines} == {2}
    scanned = [line for line in extract_lines(dest) if line.page == 2]
    assert len(scanned) == 8 and all("KM-04" in line.text for line in scanned[1:])


def test_the_record_numbers_its_lines_as_the_copy_does(copies):
    """Task 5 finds a value's line with extract_lines and reads its confidence from the record by the same page and line: for every
    practice copy made in this session, each line of the record is the line of the copy with that page and number, with its text."""
    for name in ("s01_sharp_MU01.pdf", "s03_slant_MU10.pdf", "s06_two_pages_MU04.pdf", "s07_head_text_MU01.pdf", "s10_text_and_scan_MU04.pdf",
                 "s12_phone_photo_MU01.jpg"):
        dest, record = copies(SCANS / name)
        lines = {(line.page, line.line): line for line in extract_lines(dest)}
        assert record.lines, name
        for line in record.lines:
            assert (line.page, line.line) in lines and lines[line.page, line.line].text == line.text, (name, line)
            x0, top, x1, bottom = line.box
            assert 0 <= x0 < x1 and 0 <= top < bottom and 0.0 <= line.confidence <= 1.0, (name, line)
        assert [(line.page, line.line) for line in record.lines] == sorted((line.page, line.line) for line in record.lines)


def test_a_low_line_is_kept_with_its_confidence(copies, tmp_path, monkeypatch):
    """A row that the engine reads at a low confidence stays in the copy and in the record with that confidence: dropping it would
    read as a line missing from the confirmation. A Gaussian blur on one row makes the engine drop the boxes rather than lower their
    confidence (measured), so the real case is the practice phone photo, where a speck makes the engine read the unit of the line of
    KM-1003 as "s" at 0.46; the rule itself, that the confidence of a line is the lowest of its boxes, is held with a stand-in."""
    dest, record = copies(SCANS / "s12_phone_photo_MU01.jpg")
    low = [line for line in record.lines if "KM-1003" in line.text]
    assert len(low) == 1 and low[0].confidence < MIN_CONFIDENCE and "KM-1003" in line_of(dest, "KM-1003")
    assert all(line.confidence >= MIN_CONFIDENCE for line in record.lines if "KM-1001" in line.text)
    # the rule, exactly
    segments = [Segment(box(100, 100, 300, 130), "KM-1002", 0.99), Segment(box(400, 101, 700, 131), "Klephuis DN25", 0.62),
                Segment(box(800, 99, 900, 129), "12,50", 1.0)]
    dest, record = made_from(tmp_path, monkeypatch, segments)
    assert [line.text for line in extract_lines(dest)] == ["KM-1002 Klephuis DN25 12,50"]
    assert [(line.page, line.line, line.text, line.confidence) for line in record.lines] == [(1, 1, "KM-1002 Klephuis DN25 12,50", 0.62)]


def test_the_engine_is_made_once_and_nothing_is_downloaded(monkeypatch):
    """The engine is made once per process, with the models that come inside the package: with every way to the network shut, a new
    engine still reads a page, and the second ask for the engine gives the same one."""
    import socket

    import requests
    from rapidocr.utils.download_file import DownloadFile

    def refuse(*args, **kwargs):
        raise AssertionError("the OCR engine reached for the network")

    monkeypatch.setattr(ocr_text, "_ENGINE", None)
    monkeypatch.setattr(DownloadFile, "run", classmethod(lambda cls, parameters: refuse()))
    monkeypatch.setattr(requests, "get", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    engine = ocr_text._engine()
    assert ocr_text._engine() is engine
    page = Image.open(io.BytesIO(render_page(MADEUP / "MU01_conf.pdf", 1, dpi=DPI))).convert("RGB").crop((0, 140, 1654, 330))
    assert [segment.text for segment in engine.read(page).segments][:2] == ["S01", "Orderbevestiging"]


# --- which pages are pictures ---

def test_the_picture_pages_of_the_practice_scans():
    """The pages of a file that are pictures, without any OCR: a scan, the page of a picture file, a scan under a copier's text
    layer, a text head over a picture table, and the second page of a file whose first page is text; a text PDF has none."""
    assert {path.name: picture_pages(path) for path in sorted(SCANS.iterdir()) if path.suffix in (".pdf", ".jpg")} == {
        "s01_sharp_MU01.pdf": [1], "s02_quarter_MU01.pdf": [1], "s03_slant_MU10.pdf": [1], "s04_blurred_MU01.pdf": [1],
        "s05_photo_MU10.jpg": [1], "s06_two_pages_MU04.pdf": [1, 2], "s07_head_text_MU01.pdf": [1], "s08_cut_MU01.pdf": [1],
        "s09_packing_slip_S01.pdf": [1], "s10_text_and_scan_MU04.pdf": [2], "s11_copier_layer_MU01.pdf": [1], "s12_phone_photo_MU01.jpg": [1],
        "s13_low_last_line_MU01.pdf": [1]}
    assert picture_pages(MU05) == [1] and picture_pages(MADEUP / "MU01_conf.pdf") == [] and picture_pages(MADEUP / "MU04_po_v1.pdf") == []


def test_a_pdf_with_text_and_a_logo_is_no_picture_page(tmp_path, monkeypatch):
    """A confirmation with text on its page and a small logo picture is no picture page: it is never read with OCR and no PDF with
    text gets slower. Counted with a stand-in for the engine: not one reading, for the page test or for the copy, which is the file
    as it is."""
    path = tmp_path / "with_logo.pdf"
    canvas = Canvas(str(path), pagesize=(595.28, 841.89), invariant=1)
    canvas.drawImage(ImageReader(Image.new("RGB", (80, 40), "navy")), 50, 770, width=60, height=30)
    for number in range(1, 13):
        canvas.drawString(50, 740 - number * 15, f"Regel {number} KM-10{number:02d} {number * 4} st 12,50")
    canvas.showPage()
    canvas.save()
    stand_in = with_stand_in(monkeypatch)
    assert picture_pages(path) == []
    record = searchable_copy(path, tmp_path / "copy.pdf")
    assert stand_in.sizes == [] and record.lines == [] and (tmp_path / "copy.pdf").read_bytes() == path.read_bytes()
    assert ocr_record(tmp_path / "copy.pdf") == record                      # it has a record, with no lines


def test_a_page_with_a_big_picture_and_many_words_is_no_picture_page(tmp_path):
    """The words over a picture count: a page that has a scanned letterhead over its whole area and a text of its own over it is a
    text page, not a picture page. The words of a copier's layer, which are invisible, do not count."""
    path = tmp_path / "letterhead.pdf"
    canvas = Canvas(str(path), pagesize=(595.28, 841.89), invariant=1)
    canvas.drawImage(ImageReader(Image.new("RGB", (200, 280), "ivory")), 0, 0, width=595.28, height=841.89)
    for number in range(1, 9):
        canvas.drawString(50, 740 - number * 15, f"Regel {number} KM-10{number:02d}")
    canvas.showPage()
    canvas.save()
    assert picture_pages(path) == []


@pytest.mark.parametrize("places, picture", [((830,), True), ((8,), True), ((830, 822, 8), True), ((700,), False), ((830, 700), False)],
                         ids=["the top", "the foot", "both", "the middle", "the top and the middle"])
def test_words_at_the_edge_of_a_scanned_page_do_not_make_it_a_page_of_text(tmp_path, places, picture):
    """A scanner or a fax server adds a line at the top or the foot of the page; the words of a text stand in the middle."""
    path = tmp_path / "stamped.pdf"
    canvas = Canvas(str(path), pagesize=(595.28, 841.89), invariant=1)
    canvas.drawImage(ImageReader(Image.new("RGB", (200, 280), "ivory")), 0, 0, width=595.28, height=841.89)
    canvas.setFont("Helvetica", 7)
    for place in places:
        canvas.drawString(20, place, "Ontvangen 21-10-2026 om 09:14 uur, pagina 1")
    canvas.save()
    assert picture_pages(path) == ([1] if picture else [])


def test_a_png_and_a_jpeg_are_one_picture_page(tmp_path):
    """A PNG file and a JPEG file are each one picture page, found without any reading; a file that is no picture and no PDF has none,
    and nor has a file that cannot be read."""
    assert picture_pages(MADEUP / "CART02.png") == [1] and picture_pages(SCANS / "s05_photo_MU10.jpg") == [1]
    text, broken, nameless = tmp_path / "letter.txt", tmp_path / "broken.pdf", tmp_path / "broken.png"
    text.write_text("not a picture", encoding="utf-8")
    broken.write_bytes(b"%PDF-1.7 this is not a PDF")
    nameless.write_bytes(b"not a picture either")
    assert picture_pages(text) == [] and picture_pages(broken) == [] and picture_pages(nameless) == []
    with pytest.raises(FileNotFoundError):
        picture_pages(tmp_path / "missing.pdf")


def tiff_of(path: Path, *sizes: tuple[int, int], compression: str = "tiff_lzw") -> Path:
    """A TIFF file of white pictures, a frame (a page) for each size, as a scanner or a fax machine saves a document."""
    mode = "1" if compression == "group4" else "RGB"                           # a fax's Group 4 coding is for one bit per pixel
    frames = [Image.new(mode, size, "white" if mode == "RGB" else 1) for size in sizes]
    frames[0].save(path, save_all=True, append_images=frames[1:], compression=compression)
    return path


def test_a_tiff_file_is_one_picture_page_for_each_of_its_frames(tmp_path):
    """Row 1.5 of the table of the design (Task 12a): a TIFF file, .tif or .tiff, is a picture file like a PNG or a JPEG, found without
    any reading: one picture page for a file of one frame, and one for each frame of a file that holds several, as a scanner saves a
    document of several pages in one TIFF file. A file with the name of a TIFF that holds something else, and a file that cannot be read,
    has none."""
    assert ocr_text.PICTURE_SUFFIXES == (".png", ".jpg", ".jpeg", ".tif", ".tiff") and "TIFF" in ocr_text.PICTURE_FORMATS
    assert picture_pages(tiff_of(tmp_path / "one.tif", (1000, 1200))) == [1]
    assert picture_pages(tiff_of(tmp_path / "two.TIFF", (1000, 1200), (1000, 1200))) == [1, 2]
    assert picture_pages(tiff_of(tmp_path / "three.tiff", (500, 600), (1000, 1200), (600, 500))) == [1, 2, 3]
    assert picture_pages(tiff_of(tmp_path / "fax.tif", (800, 1100), (800, 1100), compression="group4")) == [1, 2]
    fake, broken = tmp_path / "fake.tif", tmp_path / "broken.tiff"
    fake.write_bytes(b"not a picture")
    broken.write_bytes(b"II*\x00\x08\x00\x00\x00 broken")
    assert picture_pages(fake) == [] and picture_pages(broken) == []
    (tmp_path / "letter.png").write_bytes((tmp_path / "one.tif").read_bytes())          # a TIFF under another name is still a picture
    assert picture_pages(tmp_path / "letter.png") == [1]


def test_the_copy_of_a_tiff_has_a_page_for_each_frame_at_200_dpi(tmp_path, monkeypatch):
    """The copy of a TIFF of three frames is a PDF of three pages, each the size of its frame at 200 dpi, each read by the engine
    in turn, with its lines on its own page in the copy and in the record (page 1, page 2, page 3): a page of the document is never
    lost, since a confirmation of several pages is as often a TIFF as it is a PDF."""
    stand_in = with_stand_in(monkeypatch, Reading([Segment(box(100, 150, 500, 190), "Uw inkooporder 250105", 0.99)], 0, 0),
                             Reading([Segment(box(100, 150, 500, 190), "1 KM-0501 6 st 27,90", 0.99)], 0, 0),
                             Reading([Segment(box(100, 150, 500, 190), "Totaal 167,40", 0.99)], 0, 0))
    source = tiff_of(tmp_path / "scan.tif", (1000, 1500), (1000, 1300), (1200, 1000))
    dest = tmp_path / "copy.pdf"
    record = searchable_copy(source, dest)
    assert stand_in.sizes == [(1000, 1500), (1000, 1300), (1200, 1000)] and picture_pages(dest) == [1, 2, 3]
    for number, size in enumerate(((1000, 1500), (1000, 1300), (1200, 1000)), 1):
        with pdfplumber_page(dest, number) as page:
            assert (page.width, page.height) == pytest.approx((size[0] * 72 / DPI, size[1] * 72 / DPI), abs=0.01)
    assert [(line.page, line.line, line.text) for line in extract_lines(dest)] == [
        (1, 1, "Uw inkooporder 250105"), (2, 1, "1 KM-0501 6 st 27,90"), (3, 1, "Totaal 167,40")]
    assert [(line.page, line.line, line.text) for line in record.lines] == [
        (1, 1, "Uw inkooporder 250105"), (2, 1, "1 KM-0501 6 st 27,90"), (3, 1, "Totaal 167,40")]
    assert record.original == "scan.tif" and record.sha256 == sha256(source) and ocr_record(dest) == record


def test_a_tiff_is_turned_as_its_orientation_tag_says_and_made_rgb(tmp_path):
    """A TIFF is loaded as the other picture files are: turned as its orientation tag says (3: half a turn, 6: a quarter clockwise, 8:
    a quarter counter-clockwise; Pillow turns a TIFF itself on loading, and the turn is made once), made RGB (a fax's one bit per pixel,
    a print's CMYK), and its second frame is the second picture. A frame a file does not have is a ValueError."""
    for tag, size, corner in ((1, (60, 40), "tl"), (3, (60, 40), "br"), (6, (40, 60), "tr"), (8, (40, 60), "bl")):
        picture = Image.new("RGB", (60, 40), "white")
        picture.paste((255, 0, 0), (0, 0, 10, 10))
        exif = Image.Exif()
        exif[0x0112] = tag
        path = tmp_path / f"tag{tag}.tif"
        picture.save(path, exif=exif)
        loaded = ocr_text._load_picture(path)
        assert loaded.mode == "RGB" and loaded.size == size and red_corner_of(loaded) == corner, tag
    one_bit, print_run = tmp_path / "fax.tif", tmp_path / "print.tiff"
    Image.new("1", (40, 30), 1).save(one_bit, compression="group4")
    Image.new("CMYK", (40, 30), (0, 0, 0, 0)).save(print_run)
    for path in (one_bit, print_run):
        loaded = ocr_text._load_picture(path)
        assert loaded.mode == "RGB" and loaded.getpixel((1, 1)) == (255, 255, 255), path.name
    two = tmp_path / "two.tif"
    first, second = Image.new("RGB", (60, 40), "white"), Image.new("RGB", (30, 50), "white")
    second.paste((255, 0, 0), (0, 0, 10, 10))
    first.save(two, save_all=True, append_images=[second])
    assert ocr_text._load_picture(two).size == (60, 40) and ocr_text._load_picture(two, 1).size == (30, 50)
    assert red_corner_of(ocr_text._load_picture(two, 1)) == "tl"
    with pytest.raises(ValueError):
        ocr_text._load_picture(two, 2)


def test_the_copy_of_a_picture_file_has_a_page_of_the_pictures_size_at_200_dpi(tmp_path, monkeypatch):
    """A page of a PDF has a size of its own; a picture file has none, so its copy gets one page of the picture's size at 200 dpi:
    1000 by 1500 pixels are 360 by 540 points."""
    with_stand_in(monkeypatch)
    for suffix, format in ((".png", "PNG"), (".jpg", "JPEG")):
        path = blank_picture(tmp_path / f"page{suffix}", (1000, 1500), format)
        dest = tmp_path / f"copy{suffix}.pdf"
        record = searchable_copy(path, dest)
        with pdfplumber_page(dest) as page:
            assert (page.width, page.height) == pytest.approx((360.0, 540.0), abs=0.01)
        assert record.original == path.name and record.lines == [] and picture_pages(dest) == [1]


def test_a_picture_larger_than_the_cap_is_scaled_down_first(tmp_path, monkeypatch):
    """A picture of more than 40 million pixels is scaled down before it is read (the cap, here lowered to 1.2 million pixels so
    that the test is quick): the engine is given the scaled picture, and the page is the scaled picture's size at 200 dpi."""
    monkeypatch.setattr(ocr_text, "MAX_PIXELS", 1_200_000)
    stand_in = with_stand_in(monkeypatch)
    dest = tmp_path / "copy.pdf"
    searchable_copy(blank_picture(tmp_path / "huge.png", (2000, 1500)), dest)
    [(width, height)] = stand_in.sizes
    assert width * height <= 1_200_000 and width / height == pytest.approx(2000 / 1500, abs=0.01) and width >= 1000
    with pdfplumber_page(dest) as page:
        assert (page.width, page.height) == pytest.approx((width * 72 / DPI, height * 72 / DPI), abs=0.01)


def test_the_cap_the_threshold_and_the_resolution_are_the_plans():
    """40 million pixels for a picture, 0.90 for a line that may prove a value, 200 dpi for the reading and for the copy."""
    assert (ocr_text.MAX_PIXELS, ocr_text.MIN_CONFIDENCE, ocr_text.DPI) == (40_000_000, 0.90, 200)


def test_pictures_of_every_kind_become_upright_and_rgb(tmp_path):
    """A picture file is turned as its orientation tag says (3: half a turn, 6: a quarter clockwise, 8: a quarter counter-clockwise),
    and made RGB: a transparent part becomes white as on paper, a palette picture, a 16 bit grey scale and a CMYK picture are brought
    to RGB. A file that is no picture is a ValueError."""
    for tag, size, corner in ((1, (60, 40), "tl"), (3, (60, 40), "br"), (6, (40, 60), "tr"), (8, (40, 60), "bl")):
        picture = Image.new("RGB", (60, 40), "white")
        picture.paste((255, 0, 0), (0, 0, 10, 10))
        exif = Image.Exif()
        exif[0x0112] = tag
        path = tmp_path / f"tag{tag}.png"
        picture.save(path, exif=exif)
        loaded = ocr_text._load_picture(path)
        assert loaded.mode == "RGB" and loaded.size == size and red_corner_of(loaded) == corner, tag
    see_through = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
    see_through.putpixel((0, 0), (10, 20, 30, 255))
    assert ocr_text._rgb(see_through).getpixel((0, 0)) == (10, 20, 30) and ocr_text._rgb(see_through).getpixel((1, 1)) == (255, 255, 255)
    palette = Image.new("P", (4, 4), 0)
    palette.putpalette([0, 0, 0, 200, 0, 0])
    palette.info["transparency"] = 0
    assert ocr_text._rgb(palette).getpixel((2, 2)) == (255, 255, 255)
    assert ocr_text._rgb(Image.new("I;16", (4, 4), 65535)).getpixel((1, 1)) == (255, 255, 255)
    assert ocr_text._rgb(Image.new("I;16", (4, 4), 32768)).getpixel((1, 1)) == (128, 128, 128)
    assert ocr_text._rgb(Image.new("CMYK", (4, 4), (0, 0, 0, 0))).getpixel((1, 1)) == (255, 255, 255)
    assert ocr_text._rgb(Image.new("1", (4, 4), 1)).getpixel((1, 1)) == (255, 255, 255)
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"\x89PNG\r\n\x1a\n broken")
    with pytest.raises(ValueError):
        ocr_text._load_picture(broken)
    with pytest.raises(ValueError):
        searchable_copy(broken, tmp_path / "broken_copy.pdf")


def red_corner_of(picture: Image.Image) -> str:
    """Which corner of a small picture holds the red square of ten pixels: tl, tr, bl or br."""
    corners = {"tl": (3, 3), "tr": (picture.width - 4, 3), "bl": (3, picture.height - 4), "br": (picture.width - 4, picture.height - 4)}
    [corner] = [name for name, place in corners.items() if picture.getpixel(place) == (255, 0, 0)]
    return corner


# --- the rules of the copy, with a stand-in for the engine ---

def test_the_boxes_of_one_row_are_written_at_one_top(tmp_path, monkeypatch):
    """The engine gives the boxes of one table row slightly different heights, so their tops lie several points apart, and
    extract_lines joins only words whose tops lie within 3 points. The boxes of a row, middles within half a box height, are written
    at one common top: two rows of six boxes with tops 12 pixels (4.3 points) apart make two lines, not four or more."""
    shape = [(100, 30), (94, 34), (106, 28), (99, 32), (103, 29), (97, 33)]               # top and height of each box of a row
    segments = [Segment(box(60 + 150 * k, top + shift, 180 + 150 * k, top + shift + height), letter, 0.99)
                for shift in (0, 45) for k, ((top, height), letter) in enumerate(zip(shape, "ABCDEF", strict=True))]
    dest, record = made_from(tmp_path, monkeypatch, segments)
    assert [line.text for line in extract_lines(dest)] == ["A B C D E F", "A B C D E F"]
    with pdfplumber_page(dest) as page:
        words = page.extract_words()
    assert len(words) == 12 and [len({round(word["top"], 3) for word in words if word["top"] < 44}),
                                 len({round(word["top"], 3) for word in words if word["top"] >= 44})] == [1, 1]     # 44 points: between the rows
    assert [(line.page, line.line) for line in record.lines] == [(1, 1), (1, 2)]


def test_a_slanted_row_is_one_line_and_rows_stay_apart(tmp_path, monkeypatch):
    """A page slanted by 3 degrees: the boxes of a row of 800 pixels drift 42 pixels, more than a box. The engine's own box angles
    come out lower than the truth (2 degrees here for a slant of 3, as measured on the practice scans), so the slant is read again
    from the rows themselves. Four rows of six boxes make four lines, in order, whatever the order the boxes come in."""
    segments = slanted_page(3.0, 2.0)
    segments.reverse()
    dest, _ = made_from(tmp_path, monkeypatch, segments)
    assert [line.text for line in extract_lines(dest)] == [" ".join(f"r{row}c{col}" for col in range(6)) for row in range(4)]


def test_the_slant_is_read_again_from_the_rows():
    """The slant of a page is the median angle of the engine's long boxes, and then the median slope of the rows that this angle makes.
    The engine's box angles are too low (2 degrees here for rows that slope by 3), the rows tell the truth; a page with level rows is
    not slanted, one with no long box is not slanted, and a page said to be slanted by more than 15 degrees is taken as level."""
    assert ocr_text._slant(slanted_page(3.0, 2.0), 1000) == pytest.approx(3.0, abs=0.15)
    assert ocr_text._slant(slanted_page(-4.0, -2.5), 1000) == pytest.approx(-4.0, abs=0.15)
    assert ocr_text._slant(slanted_page(0.0, 0.0), 1000) == pytest.approx(0.0, abs=0.05)
    assert ocr_text._slant([Segment(box(100, 100, 130, 300), "tall", 0.99)], 1000) == 0.0 and ocr_text._slant([], 1000) == 0.0
    assert ocr_text._slant(slanted_page(20.0, 20.0), 1000) == 0.0


def test_two_rows_close_together_stay_two_lines(tmp_path, monkeypatch):
    """Rows are never written closer than extract_lines can tell apart: three rows of boxes 12 pixels high, 8 pixels apart (2.9
    points, inside the 3 points that join words into one line), are still three lines."""
    segments = [Segment(box(100 + 200 * col, 100 + 8 * row, 260 + 200 * col, 112 + 8 * row), f"{row}{col}", 0.99)
                for row in range(3) for col in range(2)]
    dest, _ = made_from(tmp_path, monkeypatch, segments)
    assert [line.text for line in extract_lines(dest)] == ["00 01", "10 11", "20 21"]


def test_a_line_is_written_with_its_boxes_apart_and_its_text_whole(tmp_path, monkeypatch):
    """Boxes that stand closer than pdfplumber's 3 points are still separate words ("27,90" and "1" must not become "27,901"), and
    each box of a picture in which no print can be told (this one is blank) is written as wide as the engine's box, so a word lies
    where its box stands."""
    segments = [Segment(box(100, 100, 200, 130), "27,90", 0.99), Segment(box(201, 100, 230, 130), "1", 0.99),
                Segment(box(231, 100, 400, 130), "16-11-2026", 0.99)]
    dest, _ = made_from(tmp_path, monkeypatch, segments)
    [row] = extract_rows(dest)
    assert [word.text for word in row.words] == ["27,90", "1", "16-11-2026"]
    assert [(round(word.x0 / 0.36, 0), round(word.x1 / 0.36, 0)) for word in row.words] == [(100, 200), (201, 230), (231, 400)]


def inked_page(path: Path, bars: list[tuple[int, int, int, int]], ground: int = 255, ink: int = 0, size: tuple[int, int] = (1000, 1200)) -> Path:
    """A picture of one grey ground with the print of each word drawn as a comb of stems, 3 pixels wide and 6 apart, which is dark over
    half of the width of its row as the letters of a line are (a solid bar would be a rule): (left, top, right, bottom) in pixels, the
    edges included. A bar one pixel wide or high is drawn solid, as the rules and the borders of a table are."""
    picture = Image.new("L", size, ground)
    draw = ImageDraw.Draw(picture)
    for left, top, right, bottom in bars:
        if right - left < 2 or bottom - top < 2:
            draw.rectangle((left, top, right, bottom), fill=ink)
            continue
        for x in [*range(left, right - 2, 6), right - 2]:
            draw.rectangle((x, top, x + 2, bottom), fill=ink)
    picture.convert("RGB").save(path)
    return path


def written_words(tmp_path, monkeypatch, bars, segments, **kind) -> list[tuple[str, float, float]]:
    """The words of the copy of an inked picture that the stand-in engine reads as `segments`, as (text, left, right) in points."""
    with_stand_in(monkeypatch, Reading(segments, 0, 0))
    dest = tmp_path / "copy.pdf"
    searchable_copy(inked_page(tmp_path / "page.png", bars, **kind), dest)
    return [(word.text, word.x0, word.x1) for row in extract_rows(dest) for word in row.words]


POINTS = 72 / DPI                    # the points of a pixel of a picture at 200 dpi


def test_a_word_is_written_at_the_width_of_its_print_and_not_of_its_box(tmp_path, monkeypatch):
    """Two titles whose print stands 30 pixels (10.8 points) apart, in boxes that stand 8 pixels wider than the print on each side, so
    that the boxes stand 14 pixels (5 points) apart. Written as wide as its box a word is 2.9 points wider than its print on each side;
    written at the width of its print it lies within a point of it (the letters' own side bearing is added), and the gap that the
    titles have in print, which decides whether they are one cell or two, is kept."""
    bars = [(100, 100, 190, 122), (220, 100, 330, 122)]                               # the print of "Aantal" and "Eenheid"
    segments = [Segment(box(92, 94, 198, 128), "Aantal", 0.99), Segment(box(212, 94, 338, 128), "Eenheid", 0.99)]
    words = written_words(tmp_path, monkeypatch, bars, segments)
    assert [text for text, _, _ in words] == ["Aantal", "Eenheid"]
    for (_, left, right), (bar_left, _, bar_right, _) in zip(words, bars, strict=True):
        assert left == pytest.approx(bar_left * POINTS, abs=1.0) and right == pytest.approx((bar_right + 1) * POINTS, abs=1.0)
    assert words[1][1] - words[0][2] > 8.0                                            # the print's gap, 10.4 points, less two side bearings


@pytest.mark.parametrize("ground, ink", [(255, 0), (200, 40), (30, 235)], ids=["black on white", "dark grey on grey", "light on dark"])
def test_the_print_is_told_from_the_paper_by_the_contrast_of_the_box(tmp_path, monkeypatch, ground, ink):
    """The print is what differs from the paper of its own box, whatever the colour of the page: black on white, dark grey on a grey
    paper (a photo in a poor light), and light print on a dark ground (a title cell in a dark colour). The word is written at the width
    of the print in each."""
    bars = [(300, 100, 420, 122)]
    words = written_words(tmp_path, monkeypatch, bars, [Segment(box(292, 94, 428, 128), "Omschrijving", 0.99)], ground=ground, ink=ink)
    [(_, left, right)] = words
    assert left == pytest.approx(300 * POINTS, abs=1.0) and right == pytest.approx(421 * POINTS, abs=1.0)


def test_a_rule_or_a_border_across_a_box_is_no_print(tmp_path, monkeypatch):
    """The rule under the titles of a table, and the border of a cell, lie inside the padded box of a word. A rule is dark over the whole
    width of its row of pixels and a border over the whole height of its column, which no letter is, so neither widens the print."""
    bars = [(100, 100, 190, 122),                                                       # the print
            (84, 94, 330, 95), (84, 126, 330, 127),                                     # a rule above and a rule below, across the box
            (86, 94, 87, 128), (203, 94, 204, 128)]                                     # a border at each side, inside the box
    words = written_words(tmp_path, monkeypatch, bars, [Segment(box(80, 90, 208, 130), "Aantal", 0.99)])
    [(_, left, right)] = words
    assert left == pytest.approx(100 * POINTS, abs=1.0) and right == pytest.approx(191 * POINTS, abs=1.0)


@pytest.mark.parametrize("what, kind", [("a blank picture", {}), ("print too faint for the paper", {"ground": 255, "ink": 215})],
                         ids=["blank", "faint"])
def test_a_box_whose_print_cannot_be_told_keeps_the_width_of_the_box(tmp_path, monkeypatch, what, kind):
    """Where the box holds no ink, or ink that is too faint to tell from the paper (less than 64 grey levels apart), the print is not
    known and the word is written as wide as the engine's box, as before: the first trial of 7 December did so for every box."""
    bars = [(300, 100, 420, 122)] if kind else []
    words = written_words(tmp_path, monkeypatch, bars, [Segment(box(292, 94, 428, 128), "Omschrijving", 0.99)], **kind)
    [(_, left, right)] = words
    assert left == pytest.approx(292 * POINTS, abs=0.2) and right == pytest.approx(428 * POINTS, abs=0.2)


def test_a_speck_and_a_small_print_inside_a_box(tmp_path, monkeypatch):
    """A speck one column wide (dust on the scanner, noise) is no print, so it does not widen the word; a run of two columns is: the
    print of a full stop is that wide."""
    bars = [(100, 100, 190, 122), (96, 104, 96, 106)]                                 # the print, and a speck of one column left of it
    [(_, left, _)] = written_words(tmp_path, monkeypatch, bars, [Segment(box(88, 94, 198, 128), "Aantal", 0.99)])
    assert left == pytest.approx(100 * POINTS, abs=1.0)
    bars = [(100, 100, 190, 122), (94, 118, 95, 122)]                                 # the print, and a full stop two columns wide
    [(_, left, _)] = written_words(tmp_path, monkeypatch, bars, [Segment(box(88, 94, 198, 128), ".Aantal", 0.99)])
    assert left == pytest.approx(94 * POINTS, abs=1.0)


def test_text_the_font_cannot_write_is_made_writable():
    """The standard font writes the characters of Western European text. Any other character is not left to garble (the first try
    wrote an arrow as "fi"): a letter with a mark is written without it, a letter the font lacks is written as its plain letter, and
    the rest as "?". White space of any kind is one space, and a control or zero width character is left out."""
    assert ocr_text._writable("Bestätigung 12,50 € 10 µm 2×4 ½") == "Bestätigung 12,50 € 10 µm 2×4 ½"
    assert ocr_text._writable("Zażółć ł Ł ő") == "Zazólc l L o"
    assert ocr_text._writable("a  b\t\nc") == "a b c" and ocr_text._writable("→ ≥ 日本") == "? ? ??" and ocr_text._writable("  ") == ""
    assert ocr_text._writable("a\x81\x8d\u200bb") == "ab"                   # control and zero width characters are left out


def test_a_page_with_nothing_read_is_a_picture_with_no_lines(tmp_path, monkeypatch):
    """A blank page, or one whose text the engine found nowhere, still gets its page in the copy, with no lines and no record lines."""
    dest, record = made_from(tmp_path, monkeypatch, [])
    assert extract_lines(dest) == [] and record.lines == [] and picture_pages(dest) == [1]


def marked_picture(path: Path, size: tuple[int, int]) -> Path:
    """A white picture with a red square in its top left corner, so that a test can see which way it was turned."""
    picture = Image.new("RGB", size, "white")
    picture.paste((255, 0, 0), (0, 0, 40, 40))
    picture.save(path)
    return path


def red_corner(picture: Image.Image) -> str:
    """Which corner of the picture holds the red square: tl, tr, bl or br."""
    corners = {"tl": (10, 10), "tr": (picture.width - 10, 10), "bl": (10, picture.height - 10), "br": (picture.width - 10, picture.height - 10)}
    [corner] = [name for name, place in corners.items() if picture.getpixel(place) == (255, 0, 0)]
    return corner


def test_a_page_that_stands_on_its_side_is_turned_by_the_votes_of_the_engine(tmp_path, monkeypatch):
    """Most boxes taller than wide: a quarter turn, clockwise when the engine's angle step found most of its long lines upside down
    after its own quarter turn, else counter-clockwise; and a page whose lines are mostly upside down is turned half a turn. The page
    of the copy then has the turned picture's size. A reading is made again after each turn, at most three times."""
    tall = [Segment(box(100 + 60 * k, 100, 130 + 60 * k, 400), f"t{k}", 0.99) for k in range(6)]
    flat = Reading([Segment(box(100, 100 + 60 * k, 400, 130 + 60 * k), f"w{k}", 0.99) for k in range(6)], 6, 0)
    # most lines upside down after the engine's own quarter turn: the page lies counter-clockwise, and is turned clockwise
    stand_in = with_stand_in(monkeypatch, Reading(tall, 0, 5), flat)
    dest = tmp_path / "copy.pdf"
    searchable_copy(marked_picture(tmp_path / "side.png", (1200, 800)), dest)
    assert stand_in.sizes == [(1200, 800), (800, 1200)] and [red_corner(picture) for picture in stand_in.pictures] == ["tl", "tr"]
    with pdfplumber_page(dest) as page:
        assert (page.width, page.height) == pytest.approx((288.0, 432.0), abs=0.01)
    assert [line.text for line in extract_lines(dest)] == [f"w{k}" for k in range(6)]
    # most lines right side up after it: the page lies clockwise, and is turned counter-clockwise
    stand_in = with_stand_in(monkeypatch, Reading(tall, 5, 0), flat)
    searchable_copy(marked_picture(tmp_path / "side2.png", (1200, 800)), tmp_path / "copy2.pdf")
    assert stand_in.sizes == [(1200, 800), (800, 1200)] and [red_corner(picture) for picture in stand_in.pictures] == ["tl", "bl"]
    # wide boxes, most long lines upside down: half a turn, the same size
    stand_in = with_stand_in(monkeypatch, Reading(flat.segments, 0, 5), flat)
    searchable_copy(marked_picture(tmp_path / "flat.png", (800, 1200)), tmp_path / "copy3.pdf")
    assert stand_in.sizes == [(800, 1200), (800, 1200)] and [red_corner(picture) for picture in stand_in.pictures] == ["tl", "br"]
    # nothing is turned when the votes are too few, or when most lines are right side up
    for reading in (Reading(flat.segments, 0, 2), Reading(flat.segments, 6, 5), flat):
        stand_in = with_stand_in(monkeypatch, reading)
        searchable_copy(marked_picture(tmp_path / "upright.png", (800, 1200)), tmp_path / "copy4.pdf")
        assert len(stand_in.pictures) == 1


def test_a_picture_pages_words_over_a_text_layer_are_not_doubled(copies):
    """On the page with a text head the engine reads the head as well, from the picture of the page; those lines must not be added
    to the words of the text layer. The head of the copy holds each word once."""
    dest, _ = copies(SCANS / "s07_head_text_MU01.pdf")
    head = [line.text for line in extract_lines(dest)][:6]
    assert head == ["S01", "Orderbevestiging", "Uw inkooporder 250101", "Datum: 21-10-2026", "Valuta: EUR", "Leveringsvoorwaarden: DAP Rotterdam"]


# --- the record, the sidecar, and the lock ---

def test_the_sidecar_stands_beside_the_copy_and_holds_the_original_by_its_sha256(copies, tmp_path):
    """The record is kept in <copy>.ocr.json beside the copy: the original's file name, the sha256 of the original, and every line
    with its page, number, text, box in points and confidence; and reading it gives the record back. A file that is no copy has
    none, and a sidecar that cannot be read is an error, not a PDF with text."""
    dest, record = copies(SCANS / "s01_sharp_MU01.pdf")
    sidecar = dest.with_suffix(".ocr.json")
    assert sidecar.is_file() and sidecar.name == dest.stem + ".ocr.json"
    saved = json.loads(sidecar.read_text(encoding="utf-8"))
    assert saved["original"] == "s01_sharp_MU01.pdf" and saved["sha256"] == sha256(SCANS / "s01_sharp_MU01.pdf")
    assert set(saved["lines"][0]) == {"page", "line", "text", "box", "confidence"}
    assert OcrRecord.model_validate_json(sidecar.read_text(encoding="utf-8")) == record == ocr_record(dest)
    assert all(isinstance(line, OcrLine) for line in record.lines)


def test_ocr_record_is_none_for_a_pdf_that_is_no_copy(tmp_path):
    """The made-up confirmation, a scan that was never copied, and a file that is not there have no record; a sidecar that does not
    hold a record is an error."""
    assert ocr_record(MADEUP / "MU01_conf.pdf") is None and ocr_record(SCANS / "s01_sharp_MU01.pdf") is None
    assert ocr_record(tmp_path / "nothing.pdf") is None
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.7")
    broken.with_suffix(".ocr.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError):
        ocr_record(broken)


def test_a_copy_is_never_written_over_its_original(tmp_path):
    original = tmp_path / "scan.pdf"
    original.write_bytes((SCANS / "s01_sharp_MU01.pdf").read_bytes())
    with pytest.raises(ValueError):
        searchable_copy(original, original)
    assert original.read_bytes() == (SCANS / "s01_sharp_MU01.pdf").read_bytes()


def test_rendering_never_runs_in_two_threads_at_once(monkeypatch):
    """PDFium is not safe across threads: every call into it holds the one lock, the page test and the rendering of the OCR and the
    page images of the review page alike. Each open document waits a moment inside a spy, so that two threads would overlap if
    nothing held them apart."""
    state = {"open": 0, "peak": 0}
    guard = threading.Lock()

    class Spy(pdfium.PdfDocument):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.counted = True
            with guard:
                state["open"] += 1
                state["peak"] = max(state["peak"], state["open"])
            time.sleep(0.05)

        def close(self, *args, **kwargs):
            if getattr(self, "counted", False):
                self.counted = False
                with guard:
                    state["open"] -= 1
            return super().close(*args, **kwargs)

    monkeypatch.setattr(pdfium, "PdfDocument", Spy)
    path = SCANS / "s01_sharp_MU01.pdf"
    errors: list[BaseException] = []

    def work(index: int) -> None:
        try:
            if index % 2:
                assert picture_pages(path) == [1]
            else:
                assert render_page(path, 1, dpi=50).startswith(b"\x89PNG")
        except BaseException as error:        # noqa: BLE001  (a failure in a thread is reported by the test)
            errors.append(error)

    threads = [threading.Thread(target=work, args=(index,)) for index in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == [] and state["peak"] == 1 and state["open"] == 0


# --- P31, fix A: a copy is tied to its record (finding 5 of the second reader) ---

def test_the_record_keeps_the_sha256_of_the_copy_it_was_written_with(copies):
    """Nothing tied a copy to its record: a copy that was changed, or a sidecar of another run laid beside it, gave wrong confidences without an error.
    The record keeps the sha256 of the copy, a new field `copy_sha256` of the sidecar, besides the sha256 of the original."""
    dest, record = copies(SCANS / "s01_sharp_MU01.pdf")
    saved = json.loads(dest.with_suffix(".ocr.json").read_text(encoding="utf-8"))
    assert saved["copy_sha256"] == record.copy_sha256 == sha256(dest) != sha256(SCANS / "s01_sharp_MU01.pdf")


def test_a_copy_that_is_not_the_one_its_record_was_written_with_is_an_error(tmp_path, monkeypatch):
    """When the record holds the sha256 of its copy and the copy has other bytes (changed, or the sidecar of another run beside it), reading the record is the
    error of a damaged sidecar, a ValueError, and not a PDF read with the confidences of another file. A record without the field, as an earlier version
    wrote it, still reads."""
    dest, record = made_from(tmp_path, monkeypatch, [Segment(box(100, 100, 400, 140), "Uw inkooporder 250105", 0.99)])
    assert ocr_record(dest) == record and record.copy_sha256 == sha256(dest)
    older = json.loads(dest.with_suffix(".ocr.json").read_text(encoding="utf-8"))
    del older["copy_sha256"]
    dest.with_suffix(".ocr.json").write_text(json.dumps(older), encoding="utf-8")
    assert ocr_record(dest).copy_sha256 is None and ocr_record(dest).lines == record.lines
    other = tmp_path / "other"
    other.mkdir()
    foreign, _ = made_from(other, monkeypatch, [Segment(box(100, 100, 400, 140), "Uw inkooporder 250106", 0.99)])
    dest.with_suffix(".ocr.json").write_bytes(foreign.with_suffix(".ocr.json").read_bytes())      # the sidecar of another run
    with pytest.raises(ValueError):
        ocr_record(dest)
    dest.with_suffix(".ocr.json").write_text(json.dumps(older | {"copy_sha256": record.copy_sha256 and "0" * 64}), encoding="utf-8")
    with pytest.raises(ValueError):
        ocr_record(dest)
    changed = tmp_path / "changed"
    changed.mkdir()
    again, _ = made_from(changed, monkeypatch, [Segment(box(100, 100, 400, 140), "Uw inkooporder 250105", 0.99)])
    again.write_bytes(again.read_bytes() + b"\n%edited")
    with pytest.raises(ValueError):
        ocr_record(again)


# --- P31, fix A: no more than MAX_PICTURE_PAGES pages are read (finding 3 of the second reader) ---

def test_a_document_of_more_than_the_most_picture_pages_is_not_read(tmp_path, monkeypatch):
    """A scanned PDF or a TIFF of 200 pages blocked the intake for many minutes. A document with more than MAX_PICTURE_PAGES (20) picture pages is not read:
    searchable_copy raises TooManyPicturePages, a ValueError that says how many pages there are, before any page is drawn or read and with nothing written;
    a document of exactly the most is read. Only picture pages count: a PDF of 30 pages of which 3 are pictures is read."""
    assert ocr_text.MAX_PICTURE_PAGES == 20
    engine = with_stand_in(monkeypatch, Reading([], 0, 0))
    many = tiff_of(tmp_path / "many.tif", *[(100, 120)] * 21)
    assert picture_pages(many) == list(range(1, 22))
    with pytest.raises(ocr_text.TooManyPicturePages, match="21") as caught:
        searchable_copy(many, tmp_path / "many.pdf")
    assert isinstance(caught.value, ValueError) and caught.value.pages == 21
    assert engine.pictures == [] and not (tmp_path / "many.pdf").exists() and not (tmp_path / "many.ocr.json").exists()
    exactly = tiff_of(tmp_path / "exactly.tif", *[(100, 120)] * 20)
    assert len(searchable_copy(exactly, tmp_path / "exactly.pdf").pages) == 20 and len(engine.pictures) == 20
    canvas = Canvas(str(tmp_path / "mixed.pdf"), invariant=1)
    for number in range(30):
        if number < 3:
            canvas.drawImage(ImageReader(Image.new("RGB", (200, 280), "ivory")), 0, 0, width=595.28, height=841.89)
        else:
            canvas.drawString(50, 780, f"Page {number} holds only words, a table, and no picture at all")
        canvas.showPage()
    canvas.save()
    assert picture_pages(tmp_path / "mixed.pdf") == [1, 2, 3]
    assert len(searchable_copy(tmp_path / "mixed.pdf", tmp_path / "mixed.copy.pdf").pages) == 3
