"""Text recognition on the PC, and the searchable copy of a scan.

A scan is a page that is a picture: the PDF of a scanner, a PNG file, a JPEG file from a phone. It has no text layer, so no keyword and no
number can be found on it, and no value read from it can be proven by the text it quotes. OCR, text recognition, turns the picture into
lines of text with the place of each on the page, here by rapidocr over onnxruntime, on the PC, without the network: the models come
inside the rapidocr package, and the engine is told where they are, so that nothing is downloaded at the first reading. The engine is made
once per process, when it is first needed, and reads one page at a time.

Which pages are pictures (picture_pages). A page is a picture page when its images cover at least half its area and at most 5 visible
words stand over them. A text PDF with a small logo is none, nor is a text page over a scanned letterhead. The words of a scanner's own
text layer are invisible (text render mode 3, or 7 to clip): they do not count, so a scan with such a layer is a picture page too, and is
read anew, because that layer is the copier's own OCR, unchecked, and a value proven against it would prove nothing. A page with a text
layer for its head and a picture for its table is a picture page; the words of its text layer are visible and stay. A PNG, a JPEG and an MPO
(a phone's JPEG with extra pictures) file is one picture page, and a TIFF file (.tif or .tiff, as a scanner or a fax machine saves a document)
is one picture page for each of its frames, since a TIFF file of several pages is the usual way a scanner saves them (package P31, Task 12a).
A file that cannot be read has none. The page test reads page objects with
PDFium and reads no text, so no PDF with text is slowed down by it, and OCR is never run on a page that is not a picture page.

The copy (searchable_copy). Each picture page of the file is drawn at 200 dpi (DPI), turned upright, read, and written into the copy as the
picture of the page as it is seen, with every line OCR read written under it as invisible text at the place where it stands, as a scanner
makes a "searchable PDF" (reportlab, text render mode 3). The other pages of the file are taken over as they are, so a file with one text
page and one scanned page keeps its text page line for line. Every later step reads the copy as it reads any PDF with text: extract_lines
numbers its lines ("page 1, line 5"), find_source finds a quoted text on them, and the marks of the review page stand on them.

- Upright. A page whose boxes are mostly taller than wide stands on its side and gets a quarter turn; the engine's own angle step, which
  turns a line that stands upside down, votes for the way: clockwise when it found most long lines upside down after its own quarter
  turn, else counter-clockwise. A page whose long lines are mostly upside down gets a half turn. After each turn the page is read again,
  at most three times. A PNG or JPEG gets first the turn its orientation tag names (a phone stores a photo sideways). The copy of a
  picture file has one page of the picture's size at 200 dpi, for each frame of a TIFF file; a PDF page keeps its own size, swapped after a
  quarter turn. Pillow turns a TIFF by its orientation tag itself, once, as it loads it. A picture of
  more than MAX_PIXELS, 40 million pixels, is scaled down first, a page rendered for OCR too.
- Rows. The first trial of 7 December wrote each box at its own top, and a table row split into two lines, because OCR gives the boxes of
  one row slightly different heights and extract_lines joins only words whose tops lie within 3 points. The boxes are turned back by the
  slant of the page (a slant of 3 degrees drifts a row of 400 points by 21 points), grouped into rows by their middles, a box joining the
  row when its middle lies within half a box height of the row's median middle, and the boxes of a row are written at one common top, in
  one size, left to right. The slant is first the median angle of the long boxes, which the engine gives lower than the truth (60 to 80
  percent of it, as measured on the practice scans), and then read again from the rows: the median slope of the middles of each row of at
  least three boxes over a quarter of the page, when it lies within 3 degrees of the first. Rows are put in the order of their straightened
  middles, which is the order of reading, and are never written closer than ROW_PITCH, so that two rows that lie close are still two lines.
  The picture itself is not straightened. A row is written centred where its boxes stand on the page, so that a short row of a slanted
  page stands where its picture stands; a long row of a slanted page is level through the middle of its slope, and its ends lie off the
  picture's line by up to half its length times the tangent of the slant (about 20 points for a row across the page at 3 degrees).
- Words. Each box is written as one run of invisible text, as wide as the print it holds (a horizontal scale on the standard font),
  followed by a space, so that two boxes that stand closer than the 3 points that join characters into one word are still two words
  ("27,90" and "1" do not become "27,901"). A character that the standard font cannot write is written as its plain letter, or "?"
  (_writable): the font would garble it. A word of a text layer that stays is written the same way, from its place.
- The width of a word. The engine's box is wider than the print in it, by its padding: 2 or 3 points on each side of a line of 10 point
  text (measured on the practice documents against the words of the PDFs they are pictures of). Written as wide as the box, two column
  titles that a table sets 10 points apart stand 5 points apart, and whatever cuts a row into cells by the gap between its words reads
  them as one cell (the title of the price column of aid/readers/price_basis.py: "Aantal Eenheid Prijs Levering" for four titles, which
  put the price basis of PB04 in doubt). So each box is written at the width of its print: the left and the right edge of the ink that
  the picture holds inside the box (_print_edges), widened by BEARING of the height of the box on each side, as the side bearings of a
  PDF's own letters widen its words. The ink is told from the paper by the contrast of the box itself, whatever the colour of the page,
  light print on a dark ground included, and a rule or a border that crosses the box (dark over most of its width or its height) is
  no print. Where the print cannot be told (a picture with no ink in the box, too little contrast, or print that covers less than
  PRINT_SHARE of the box once widened) the word is written as wide as the engine's box, as before. Only the written width changes: the
  box of a line in the record, which Task 8 marks on the picture, is still the engine's.
- Where OCR and a text layer meet. On a picture page that has visible words, those words stay, and an OCR line that lies for the most part
  over them is not added a second time. The copy of a page that was turned loses the visible words: OCR reads them from the picture.
- Every line is kept, also one read at a low confidence (FLOOR, 0.3, lower than the engine's own 0.5): a row left out would read as a line
  missing from the confirmation, and the rules would then ask the supplier about a row that is printed on the scan. A value on such a line
  is refused by the proof instead (design 6.4).

The record (OcrRecord, kept in <copy>.ocr.json beside the copy). The name of the original, its sha256, the sha256 of the copy itself (copy_sha256;
ocr_record raises a ValueError when the PDF it is asked for has other bytes, so that a changed copy, or the sidecar of another run, cannot give
the confidences of another file; a record of an earlier version has none and is not held to it), and an OcrLine for each line of the
copy that has OCR text: its page and number as extract_lines gives them (read back from the copy, so they cannot differ), its text, its
box (x0, top, x1, bottom in points, the union of the OCR boxes of the line, so it holds the whole line where it stands on the picture,
also a slanted one, and is taller than the line then) and its confidence, the lowest of its boxes, since a line is as sure as its least
sure part. A line of a text layer that stayed is not in the record, so a line of
the copy with no OcrLine is exact text. ocr_record(pdf) reads the record beside a copy, and is None for a PDF that is no copy; a sidecar that
cannot be read is an error and not a PDF with text. A copy of a file with no picture page is the file as it is, with a record without
lines, and no OCR is run for it.

How a page was read (OcrPage, in the record). Beside its lines the record keeps, for each picture page, what the turns of the page found
when it was read, so that nothing has to read the picture again: the degrees the picture was turned clockwise to stand upright (0, 90, 180 or
270), the boxes the engine read after the turns, how many of them are long enough to tell the slant, how many still stand on their side and how
many stand level, and the slant of the rows in degrees as the boxes measure it, whatever its size (the slant that is straightened is at most
MAX_SLANT; a page that slopes more is taken as level, and its rows break up). The judge of a photo that cannot be turned upright
(aid/readers/scan_nets.py, package P31, Task 16) reads these; a record that an earlier version wrote has no pages, and the judge then cannot tell.

The most pages (MAX_PICTURE_PAGES, 20). A page takes seconds to read, and the intake waits for the copy: a scanned PDF or a TIFF of 200 pages
would hold it for many minutes. searchable_copy raises TooManyPicturePages, a ValueError, for a document with more than 20 picture pages, before
any page is drawn and with nothing written; only picture pages count (a PDF of 30 pages of which 3 are pictures is read). The intake leaves such
a document to the buyer (aid/sources/mailbox.py, TOO_MANY_PAGES).

Threads. PDFium is not safe across threads: every call into it holds RENDER_LOCK of aid/readers/pdf_text.py, which render_page holds too.
Engine readings are taken one at a time.

Limits. Handwriting, and scripts other than the Latin one, are not read.
"""
import functools
import hashlib
import importlib.util
import io
import json
import math
import os
import statistics
import threading
import unicodedata
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image, ImageChops, ImageDraw, ImageOps
from pydantic import BaseModel
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import getDescent, stringWidth
from reportlab.pdfgen.canvas import Canvas

from aid.durable import write_bytes
from aid.patient_replace import patient_replace
from aid.readers.pdf_text import LINE_TOLERANCE, RENDER_LOCK, TextLine, extract_rows

MIN_CONFIDENCE = 0.90        # a line OCR read at less than this proves no value (design 6.4)
DPI = 200                    # the resolution a page is drawn at for OCR, and the resolution of the pages of a picture file's copy
MAX_PIXELS = 40_000_000      # a picture, or a page drawn for OCR, of more pixels is scaled down first
MAX_PICTURE_PAGES = 20       # a document with more picture pages is not read: a page takes seconds, and the intake waits for it (TooManyPicturePages)
FLOOR = 0.3                  # the lowest score the engine still gives back; its own default is 0.5
PICTURE_COVER = 0.5          # a picture page: its images cover at least this part of the page...
PICTURE_WORDS = 5            # ...and at most this many visible words stand over them
PAGE_EDGE = 0.06             # but for those in this part of the page at its top and its foot, where a scanner or a fax server adds a line
PICTURE_SUFFIXES = (".png", ".jpg", ".jpeg", ".tif", ".tiff")
PICTURE_FORMATS = ("PNG", "JPEG", "MPO", "TIFF")
ROW_PITCH = LINE_TOLERANCE + 0.5      # points: rows are written at least this far apart, so that extract_lines tells them apart
KEPT_COVER = 0.4             # an OCR box this much covered by words of a text layer is not added
LONG = 2.5                   # a box this many times as long as wide holds a line that the angle step can judge
SIDEWAYS = 1.5               # a box this many times as tall as wide stands on its side (the engine's own rule for its quarter turn)
ANGLE_SURE = 0.9             # the score above which the engine itself turns a line, and above which its vote counts here
SLANT_EDGE = 3.0             # boxes this many times as long as high give the first reading of the slant
SLANT_SPAN = 0.25            # a row of at least three boxes over this part of the page's width reads the slant again
SLANT_AGREE = 3.0            # degrees: the second reading counts when it lies within this of the first
MAX_SLANT = 15.0             # degrees: a page said to be slanted more than this is taken as not slanted
MIN_SIZE = 2.0               # points: the smallest size a word is written at
JPEG_QUALITY = 90            # the quality of the picture of a page in the copy
INK_CONTRAST = 64            # grey levels: the print of a box must differ from its paper by this much, or the box is written as the engine gave it
RULE_COVER = 0.85            # a row or a column of a box that is dark over this part of it is a rule or a border, and no print
INK_RUN = 2                  # columns: print is at least this wide, so that a speck of one column is none
BEARING = 0.06               # of the height of a box: a word is written this much wider than its ink on each side (the side bearing of a letter)
PRINT_SHARE = 0.4            # of the width of its box: a word whose widened print is narrower than this is written as wide as the box
FONT = "Helvetica"           # a standard font, which a PDF needs no embedding for
DESCENT = getDescent(FONT) / 1000       # of that font, in sizes (negative): where PDFium and pdfplumber put the top of a letter
MODELS = {"Det": "PP-OCRv6_det_small.onnx", "Cls": "ch_ppocr_mobile_v2.0_cls_mobile.onnx", "Rec": "PP-OCRv6_rec_small.onnx"}


class OcrLine(BaseModel):
    """A line of the copy that OCR read: its place in the copy, its text, where it stands on the picture, and how sure OCR was."""
    page: int                # 1-based, as extract_lines numbers it
    line: int                # 1-based on its page, from the top, as extract_lines numbers it
    text: str                # the line as extract_lines gives it: its words joined by single spaces
    box: tuple[float, float, float, float]      # x0, top, x1, bottom in points, from the top left corner of the page
    confidence: float        # the lowest score of the OCR boxes in the line


class OcrPage(BaseModel):
    """How a picture page was read: what the turns of the page found and how its rows slope (see "How a page was read" in the module
    docstring). It is kept in the record for the judge of a photo that cannot be turned upright."""
    page: int                # 1-based, as in the copy
    turned: int              # the degrees the picture was turned clockwise to stand upright: 0, 90, 180 or 270
    boxes: int               # the OCR boxes of the page after the turns, those with text
    long: int                # of them the boxes at least SLANT_EDGE times as long as high, which tell the slant
    sideways: int            # the boxes that stand on their side after the turns: taller than SIDEWAYS times their width
    level: int               # the boxes that stand level: wider than SIDEWAYS times their height
    slant: float             # the slant of the rows in degrees as the boxes measure it after the turns, positive when the text slopes down to the
                             # right, whatever its size, 0.0 when no long box tells


class TooManyPicturePages(ValueError):
    """A document has more than MAX_PICTURE_PAGES picture pages, so no page of it is read. `pages` is how many it has."""

    def __init__(self, name: str, pages: int):
        super().__init__(f"{name} has {pages} picture pages, more than the {MAX_PICTURE_PAGES} that are read")
        self.pages = pages


class OcrRecord(BaseModel):
    """What OCR read on a file: kept beside its searchable copy."""
    original: str            # the file name of the scan the copy was made from
    sha256: str              # of that file
    copy_sha256: str | None = None   # of the copy the record was written with; none in a record of an earlier version (ocr_record holds the copy to it)
    lines: list[OcrLine]     # the lines of the copy that OCR read, by page and number; the lines of a text layer that stayed are not here
    pages: list[OcrPage] = []    # how each picture page was read (OcrPage); none in a record of an earlier version, and for a file with no picture page


class Segment(NamedTuple):
    """A piece of text with the four corners of its box, clockwise from the top left, x to the right and y downward, in the unit of the
    picture it was read from (pixels) and, once it is placed on a page, in points. An OCR box has ocr True; a word of a text layer that
    stays has ocr False and a score of 1."""
    corners: tuple[tuple[float, float], ...]
    text: str
    score: float
    ocr: bool = True


class Reading(NamedTuple):
    """What the engine gave for one picture: its boxes with their text and score, and the votes of its angle step: how many long lines
    it found right side up and how many upside down, of those it was sure of."""
    segments: list[Segment]
    upright: int = 0
    upside_down: int = 0


# --- the engine ---


def installed() -> bool:
    """Whether text recognition is on this PC: its two packages are installed and its three models are in the package of the engine. Looked
    for without importing them (importlib.util.find_spec), so that it takes no time."""
    try:
        rapid = importlib.util.find_spec("rapidocr")
        if rapid is None or importlib.util.find_spec("onnxruntime") is None or not rapid.origin:
            return False
        models = Path(rapid.origin).resolve().parent / "models"
        return all((models / name).is_file() for name in MODELS.values())
    except Exception:
        return False


@functools.lru_cache(maxsize=1)
def starts() -> bool:
    """Whether the engine can be loaded: Windows may refuse a file of a package that is there. Tried once in a process, in under a second."""
    try:
        import onnxruntime  # noqa: F401
        from rapidocr import RapidOCR  # noqa: F401
    except Exception:
        return False
    return True


def usable() -> bool:
    """Whether text recognition is on this PC and starts."""
    return installed() and starts()


def reads_scans(settings) -> bool:
    """Whether the aid reads scans now: the setting scan_reading is on, as it is by default, and text recognition is on this PC and starts.
    Without it a scan goes to the buyer, as with the setting off."""
    return bool(settings.scan_reading) and usable()


_ENGINE = None
_ENGINE_LOCK = threading.Lock()          # one engine is made, whichever thread asks first
_READING = threading.Lock()              # one picture is read at a time: the engine uses every core, and keeps state between its calls


class _Engine:
    """rapidocr over onnxruntime with the three models that come inside the package: found, checked, and handed over by path, so that
    the engine never goes looking for a model, and so never downloads one. A missing model is an error that says so."""

    def __init__(self) -> None:
        import rapidocr

        models = Path(rapidocr.__file__).resolve().parent / "models"
        missing = [name for name in MODELS.values() if not (models / name).is_file()]
        if missing:
            raise RuntimeError(f"the OCR models {', '.join(missing)} are not in {models}: the rapidocr package is not whole, install it again")
        params = {f"{part}.model_path": str(models / name) for part, name in MODELS.items()}
        params |= {"Global.log_level": "error", "Global.text_score": FLOOR}
        self._rapid = rapidocr.RapidOCR(params=params)

    def read(self, image: Image.Image) -> Reading:
        """The text of a picture (a PIL image) as boxes, and the votes of the engine's angle step. Takes the engine's three steps by
        hand, as its own call does, to keep the answers of the angle step that the call leaves out."""
        with _READING:
            rapid = self._rapid
            original = rapid.load_img(image)
            resized, record = rapid.preprocess_img(original)
            detected, angles, recognised, crops = rapid.run_ocr_steps(resized, record)
            votes = _votes(detected, angles)
            output = rapid.build_final_output(original, detected, angles, recognised, crops, record)
        return Reading(_segments(output), *votes)


def _engine() -> _Engine:
    """The engine of this process: made at the first call, and the same one after it."""
    global _ENGINE
    if _ENGINE is None:
        with _ENGINE_LOCK:
            if _ENGINE is None:
                _ENGINE = _Engine()
    return _ENGINE


def _segments(output) -> list[Segment]:
    """The boxes of the engine's answer as Segments, in the order the engine gave them; none for a picture with no text."""
    if getattr(output, "boxes", None) is None or getattr(output, "txts", None) is None:
        return []
    return [Segment(tuple((float(x), float(y)) for x, y in corners), text, float(score))
            for corners, text, score in zip(output.boxes, output.txts, output.scores, strict=True)]


def _votes(detected, angles) -> tuple[int, int]:
    """How many long lines the engine's angle step found right side up and upside down, of those it was sure of. A short box (a digit, a
    unit) says nothing about its way up, and a line that is not long enough is left out."""
    if detected.boxes is None or not angles.cls_res:
        return 0, 0
    upright = upside_down = 0
    for corners, (label, score) in zip(detected.boxes, angles.cls_res, strict=False):      # a missing answer is no vote
        width, height = _sides(tuple((float(x), float(y)) for x, y in corners))
        if max(width, height) < LONG * min(width, height) or score <= ANGLE_SURE:
            continue
        if "180" in label:
            upside_down += 1
        else:
            upright += 1
    return upright, upside_down


def _sides(corners: tuple[tuple[float, float], ...]) -> tuple[float, float]:
    """The width and the height of a box: the mean lengths of its top and bottom edges, and of its left and right edges."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = corners
    return (math.dist((x0, y0), (x1, y1)) + math.dist((x3, y3), (x2, y2))) / 2, (math.dist((x0, y0), (x3, y3)) + math.dist((x1, y1), (x2, y2))) / 2


# --- which pages are pictures ---

class _Page(NamedTuple):
    """What the page test learns of one page of a PDF."""
    size: tuple[float, float]                # width and height in points, as the page is shown
    picture: bool
    kept: list[Segment]                      # the visible words of a picture page, in points from its top left corner (upright pages only)


def picture_pages(path: Path) -> list[int]:
    """The pages (counted from 1) of the file that are pictures: see the module docstring. A PNG, JPEG or MPO file is [1], a TIFF file the
    numbers of its frames; a PDF gives the numbers of its picture pages, which is [] for a PDF with text on every page. A file that is
    none of these, or that cannot be read (damaged, with a password), gives []; a file that is not there raises FileNotFoundError. No OCR
    is run: a page is judged by its page objects, and the words of a page are read only when its images already cover half of it."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    suffix = path.suffix.lower()
    if suffix in PICTURE_SUFFIXES:
        return list(range(1, _picture_frames(path) + 1))
    if suffix != ".pdf":
        return []
    try:
        pages = _pdf_pages(path)
    except ValueError:
        return []
    return [number for number, page in enumerate(pages, 1) if page.picture]


def _picture_frames(path: Path) -> int:
    """How many pictures a picture file holds: the frames of a TIFF file, one for any other picture file, 0 for a file that is none or
    cannot be read. Pillow warns of a damaged TIFF before it raises its error; the warning is of no use here, the file simply is no
    picture."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with Image.open(path) as opened:
                if opened.format not in PICTURE_FORMATS:
                    return 0
                return max(1, getattr(opened, "n_frames", 1)) if opened.format == "TIFF" else 1
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return 0


def _is_picture_file(path: Path) -> bool:
    return _picture_frames(path) > 0


def _pdf_pages(path: Path) -> list[_Page]:
    """The pages of a PDF as the page test sees them, with PDFium under RENDER_LOCK. Raises ValueError for a PDF PDFium cannot open."""
    with RENDER_LOCK:
        try:
            with pdfium.PdfDocument(str(path)) as document:
                pages = []
                for index in range(len(document)):
                    page = document[index]
                    try:
                        pages.append(_page_of(page))
                    finally:
                        page.close()
                return pages
        except pdfium.PdfiumError as error:
            raise ValueError(f"{path.name} cannot be read as a PDF: {error}") from error


def _page_of(page) -> _Page:
    """One PDFium page: its size, whether it is a picture page, and the visible words that stay. The text is read only for a page whose
    images already cover enough of it, so a page of text costs one walk over its objects."""
    width, height = page.get_size()
    left, bottom, right, top = page.get_bbox()
    area = (right - left) * (top - bottom)
    images = []
    for image in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]):
        image_box = _clip(image.get_bounds(), (left, bottom, right, top))
        if image_box:
            images.append(image_box)
    if area <= 0 or _union_area(images) < PICTURE_COVER * area:
        return _Page((width, height), False, [])
    words_over, kept = 0, []
    textpage = page.get_textpage()
    try:
        for item in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_TEXT], textpage=textpage):
            if pdfium_c.FPDFTextObj_GetTextRenderMode(item) in (pdfium_c.FPDF_TEXTRENDERMODE_INVISIBLE, pdfium_c.FPDF_TEXTRENDERMODE_CLIP):
                continue                      # a copier's layer: its words are not read, they are read again
            try:
                text = " ".join(item.extract().split())
            except pdfium.PdfiumError:
                continue
            if not text:
                continue
            x0, y0, x1, y1 = item.get_bounds()
            middle, edge = (y0 + y1) / 2, PAGE_EDGE * (top - bottom)
            if bottom + edge <= middle <= top - edge and any(box[0] <= (x0 + x1) / 2 <= box[2] and box[1] <= middle <= box[3] for box in images):
                words_over += len(text.split())
            corners = ((x0 - left, top - y1), (x1 - left, top - y1), (x1 - left, top - y0), (x0 - left, top - y0))
            kept.append(Segment(corners, _writable(text), 1.0, False))
    finally:
        textpage.close()
    if words_over > PICTURE_WORDS:
        return _Page((width, height), False, [])
    return _Page((width, height), True, kept if page.get_rotation() == 0 else [])


def _clip(box: tuple[float, float, float, float], page: tuple[float, float, float, float]) -> tuple[float, float, float, float] | None:
    """The part of a box (left, bottom, right, top) that lies on the page, or None when none does."""
    left, bottom, right, top = max(box[0], page[0]), max(box[1], page[1]), min(box[2], page[2]), min(box[3], page[3])
    return (left, bottom, right, top) if left < right and bottom < top else None


def _union_area(boxes: list[tuple[float, float, float, float]]) -> float:
    """The area covered by boxes (left, bottom, right, top) that may overlap: each strip between two edges counts its covered height once."""
    area = 0.0
    edges = sorted({x for box in boxes for x in (box[0], box[2])})
    for left, right in zip(edges, edges[1:], strict=False):             # the strips between two edges
        covered, end = 0.0, -math.inf
        for low, high in sorted((box[1], box[3]) for box in boxes if box[0] < right and box[2] > left):
            low = max(low, end)
            if high > low:
                covered += high - low
                end = high
        area += covered * (right - left)
    return area


# --- the picture of a page ---

def _render(path: Path, index: int, dpi: float = DPI) -> Image.Image:
    """Page `index` (from 0) of a PDF drawn at `dpi` (DPI unless asked otherwise) as an RGB picture, scaled down to MAX_PIXELS when it
    would be larger."""
    with RENDER_LOCK, pdfium.PdfDocument(str(path)) as document:
        page = document[index]
        try:
            width, height = page.get_size()
            scale = dpi / 72
            pixels = width * scale * height * scale
            if pixels > MAX_PIXELS:
                scale *= math.sqrt(MAX_PIXELS / pixels)
            return page.render(scale=scale).to_pil().convert("RGB")
        finally:
            page.close()


def _load_picture(path: Path, frame: int = 0) -> Image.Image:
    """A PNG, JPEG, MPO or TIFF file as an RGB picture, turned as its orientation tag says, and scaled down to MAX_PIXELS when it is
    larger (a large JPEG is read at a smaller size at once). `frame` (from 0) is the frame of a TIFF file that holds several. Raises
    ValueError for a file that cannot be read, and for a frame the file does not have."""
    try:
        with Image.open(path) as opened:
            if frame:
                opened.seek(frame)
            width, height = opened.size
            if width * height > MAX_PIXELS and opened.format in ("JPEG", "MPO"):
                factor = math.sqrt(MAX_PIXELS / (width * height))
                opened.draft("RGB", (max(1, int(width * factor)), max(1, int(height * factor))))
            picture = ImageOps.exif_transpose(opened)
            picture.load()
    except (OSError, SyntaxError, ValueError, EOFError, Image.DecompressionBombError) as error:
        raise ValueError(f"{Path(path).name} cannot be read as a picture: {error}") from error
    return _within_cap(_rgb(picture))


def _rgb(picture: Image.Image) -> Image.Image:
    """The picture as RGB: a transparent part is white, as on paper, and a 16 bit grey scale is brought to 8 bits."""
    if picture.mode in ("RGBA", "LA") or (picture.mode == "P" and "transparency" in picture.info):
        picture = picture.convert("RGBA")
        return Image.alpha_composite(Image.new("RGBA", picture.size, (255, 255, 255, 255)), picture).convert("RGB")
    if picture.mode == "I" or picture.mode.startswith("I;16"):
        picture = picture.point(lambda value: value * (1 / 256)).convert("L")
    return picture.convert("RGB")


def _within_cap(picture: Image.Image) -> Image.Image:
    """The picture, or scaled down with its proportions to at most MAX_PIXELS pixels."""
    pixels = picture.width * picture.height
    if pixels <= MAX_PIXELS:
        return picture
    factor = math.sqrt(MAX_PIXELS / pixels)
    return picture.resize((max(1, int(picture.width * factor)), max(1, int(picture.height * factor))), Image.Resampling.LANCZOS)


class _Upright(NamedTuple):
    picture: Image.Image
    reading: Reading
    quarter: bool            # turned a quarter turn: its width and height changed places
    turned: bool             # turned at all
    degrees: int = 0         # the degrees the picture was turned clockwise: 0, 90, 180 or 270


def _upright(picture: Image.Image) -> _Upright:
    """Read the picture, turn it upright where its text stands on its side or upside down, and read it again after each turn (a quarter
    turn once, a half turn once, so at most three readings). The way of a quarter turn is the vote of the engine's angle step: it turned
    each tall box a quarter counter-clockwise to read it, so most long lines found upside down mean the page lies a quarter turned
    counter-clockwise, and has to be turned clockwise; most found right side up mean it lies clockwise, and has to be turned back."""
    reading = _engine().read(picture)
    quarter = half = False
    degrees = 0
    for _ in range(3):
        if not quarter and _on_its_side(reading):
            clockwise = reading.upside_down > reading.upright
            picture = picture.transpose(Image.Transpose.ROTATE_270 if clockwise else Image.Transpose.ROTATE_90)
            degrees = (degrees + (90 if clockwise else 270)) % 360
            quarter = True
        elif not half and reading.upside_down >= 3 and reading.upside_down > reading.upright:
            picture = picture.transpose(Image.Transpose.ROTATE_180)
            degrees = (degrees + 180) % 360
            half = True
        else:
            break
        reading = _engine().read(picture)
    return _Upright(picture, reading, quarter, quarter or half, degrees)


def _standing(segments) -> tuple[int, int]:
    """How many of the boxes stand on their side (clearly tall: at least SIDEWAYS times as high as wide) and how many stand level (clearly wide);
    a box that is neither counts for neither."""
    tall = wide = 0
    for segment in segments:
        width, height = _sides(segment.corners)
        if height >= SIDEWAYS * width:
            tall += 1
        elif width >= SIDEWAYS * height:
            wide += 1
    return tall, wide


def _on_its_side(reading: Reading) -> bool:
    """Whether most boxes of the reading that are clearly tall or clearly wide are tall, and at least three are."""
    tall, wide = _standing(reading.segments)
    return tall >= 3 and tall > wide


# --- rows ---

@dataclass
class _Placed:
    """A segment on its page, as rows are made of it: its left and right edge, its middle once the slant is turned back (by which rows
    are made and ordered), its height, and its middle where it stands on the page itself (where its row is written)."""
    segment: Segment
    x0: float
    x1: float
    mid: float
    height: float
    own: float


@dataclass
class _Row:
    """The boxes of one row of text, written at one common top and size, from the left."""
    top: float
    height: float
    items: list[_Placed]


def _place(segment: Segment, tangent: float, x_ref: float) -> _Placed:
    """A segment with the slant turned back: every corner is moved up or down by its distance from x_ref times the tangent of the slant,
    so that the boxes of a slanted row end level. A word of a text layer is level already and is left as it is."""
    shear = tangent if segment.ocr else 0.0
    xs = [x for x, _ in segment.corners]
    own = [y for _, y in segment.corners]
    ys = [y - (x - x_ref) * shear for x, y in segment.corners]
    return _Placed(segment, min(xs), max(xs), (min(ys) + max(ys)) / 2, max(ys) - min(ys), (min(own) + max(own)) / 2)


def _group(placed: list[_Placed]) -> list[list[_Placed]]:
    """The boxes in rows: from the top down, a box joins the row before it when its middle lies within half a box height of the median
    middle of the row, a box height being the greater of its own and the row's median."""
    rows: list[list[_Placed]] = []
    for item in sorted(placed, key=lambda one: (one.mid, one.x0)):
        if rows:
            row = rows[-1]
            if abs(item.mid - statistics.median(one.mid for one in row)) <= 0.5 * max(item.height, statistics.median(one.height for one in row)):
                row.append(item)
                continue
        rows.append([item])
    return rows


def _long_boxes(segments: list[Segment]) -> int:
    """How many of the OCR boxes are long enough to tell the slant: at least SLANT_EDGE times as long as high."""
    return sum(1 for s in segments if s.ocr and _sides(s.corners)[0] >= SLANT_EDGE * _sides(s.corners)[1])


def _slant(segments: list[Segment], width: float) -> float:
    """The slant of the page in degrees that the copy straightens, positive when its text slopes down to the right: the slant that
    _measured_slant gives, or 0.0 for a page slanted by more than MAX_SLANT, which is taken as not slanted."""
    slant = _measured_slant(segments, width)
    return slant if abs(slant) <= MAX_SLANT else 0.0


def _measured_slant(segments: list[Segment], width: float) -> float:
    """The slant of the page in degrees as its boxes measure it, whatever its size, positive when its text slopes down to the right. First
    the median angle of the top edges of the long OCR boxes, which the engine gives lower than the truth; then, with the rows that this
    angle makes, the median slope of the middles of each row of three boxes or more over a quarter of the page, which is close to the
    truth; the second counts when it lies within SLANT_AGREE of the first. 0.0 when no box is long enough to tell."""
    angles = [math.degrees(math.atan2(s.corners[1][1] - s.corners[0][1], s.corners[1][0] - s.corners[0][0]))
              for s in segments if s.ocr and _sides(s.corners)[0] >= SLANT_EDGE * _sides(s.corners)[1]]
    if not angles:
        return 0.0
    slant = statistics.median(angles)
    slopes = []
    for row in _group([_place(s, math.tan(math.radians(slant)), width / 2) for s in segments if s.ocr]):
        middles = [(sum(x for x, _ in one.segment.corners) / 4, sum(y for _, y in one.segment.corners) / 4) for one in row]
        if len(row) >= 3 and max(x for x, _ in middles) - min(x for x, _ in middles) >= SLANT_SPAN * width:
            slopes.append(math.degrees(math.atan(statistics.linear_regression([x for x, _ in middles], [y for _, y in middles]).slope)))
    if slopes and abs(statistics.median(slopes) - slant) <= SLANT_AGREE:
        slant = statistics.median(slopes)
    return slant


def _rows(segments: list[Segment], width: float, height: float) -> list[_Row]:
    """The rows of a page, from the top down. The boxes are turned back by the slant of the page and grouped, and the rows are put in
    the order of their straightened middles, which is the order of reading. A row is written with the median height of its boxes,
    centred on the median middle of the boxes where they stand on the page itself (a short row of a slanted page then stands where its
    picture stands, and a long row in the middle of its slope), kept on the page, and at least ROW_PITCH below the row before it."""
    tangent = math.tan(math.radians(_slant(segments, width)))
    groups = _group([_place(segment, tangent, width / 2) for segment in segments])
    groups.sort(key=lambda group: statistics.median(one.mid for one in group))
    rows = []
    below = -math.inf
    for group in groups:
        size = min(max(statistics.median(one.height for one in group), MIN_SIZE), 400.0)
        top = statistics.median(one.own for one in group) - size / 2
        top = max(min(max(top, 0.0), max(height - size, 0.0)), below + ROW_PITCH)
        rows.append(_Row(top, size, sorted(group, key=lambda one: one.x0)))
        below = top
    return rows


def _covered(segment: Segment, kept: list[Segment]) -> bool:
    """Whether the words of a text layer cover KEPT_COVER or more of the box of an OCR segment."""
    xs, ys = [x for x, _ in segment.corners], [y for _, y in segment.corners]
    area = (max(xs) - min(xs)) * (max(ys) - min(ys))
    if area <= 0:
        return False
    shared = 0.0
    for word in kept:
        wx, wy = [x for x, _ in word.corners], [y for _, y in word.corners]
        shared += max(0.0, min(max(xs), max(wx)) - max(min(xs), min(wx))) * max(0.0, min(max(ys), max(wy)) - max(min(ys), min(wy)))
    return shared >= KEPT_COVER * area


# --- the print inside a box ---

def _level(histogram: list[int], share: float) -> int:
    """The grey level below which `share` of the pixels of a histogram lie."""
    total, seen = sum(histogram), 0
    for level, count in enumerate(histogram):
        seen += count
        if seen >= share * total:
            return level
    return 255


def _print_edges(gray: Image.Image, corners: tuple[tuple[float, float], ...]) -> tuple[int, int] | None:
    """The left and the right edge, in pixels of the grey picture, of the print inside the box with these corners (pixels of that
    picture), or None where it cannot be told: the box has no ink, or too little contrast (INK_CONTRAST). Only the pixels inside the
    four corners count, so a slanted box does not take in the row above or below it. The ink is what is darker than halfway between the
    darkest pixels of the box (its 1st percentile) and its paper (its 90th), the other way round for light print on a dark ground,
    which is the case when the middle pixel of the box is nearer the dark end. A row of the box that is ink over RULE_COVER of its
    width is a rule, and a column that is ink over RULE_COVER of its height a border: neither is print. Print is a run of at least
    INK_RUN columns with ink, so that a speck of one column is none."""
    xs, ys = [x for x, _ in corners], [y for _, y in corners]
    left, top = max(math.floor(min(xs)), 0), max(math.floor(min(ys)), 0)
    right, bottom = min(math.ceil(max(xs)), gray.width), min(math.ceil(max(ys)), gray.height)
    width, height = right - left, bottom - top
    if width < 2 * INK_RUN or height < 3:
        return None
    crop = gray.crop((left, top, right, bottom))
    inside = Image.new("L", crop.size, 0)
    ImageDraw.Draw(inside).polygon([(x - left, y - top) for x, y in corners], fill=255)
    histogram = crop.histogram(inside)
    if not sum(histogram):
        return None
    dark, light = _level(histogram, 0.01), _level(histogram, 0.99)
    if light - dark < INK_CONTRAST:
        return None
    if _level(histogram, 0.5) < (dark + light) / 2:
        crop = ImageOps.invert(crop)
        histogram = crop.histogram(inside)
        dark = _level(histogram, 0.01)
    paper = _level(histogram, 0.90)
    if paper - dark < INK_CONTRAST:
        return None
    halfway = (paper + dark) / 2
    ink = ImageChops.multiply(crop.point(lambda value: 255 if value < halfway else 0), inside)
    # the rules and the borders are found in the ink as it is, both before either is taken out, so that a rule that crosses a border
    # does not make the border look shorter than it is
    rules, borders = _crossing(ink, inside, (1, height)), _crossing(ink, inside, (width, 1))
    draw = ImageDraw.Draw(ink)
    for row in rules:
        draw.rectangle((0, row, width, row), fill=0)
    for column in borders:
        draw.rectangle((column, 0, column, height), fill=0)
    columns = [value > 0 for value in ink.resize((width, 1), Image.Resampling.BOX).tobytes()]
    runs = [at for at in range(width - INK_RUN + 1) if all(columns[at:at + INK_RUN])]
    if not runs:
        return None
    return left + runs[0], left + runs[-1] + INK_RUN


def _crossing(ink: Image.Image, inside: Image.Image, size: tuple[int, int]) -> list[int]:
    """The rows (size (1, height)) or the columns (size (width, 1)) of a box that are ink over RULE_COVER of the part of them inside the
    box: its rules, or its borders."""
    covered = ink.resize(size, Image.Resampling.BOX).tobytes()
    room = inside.resize(size, Image.Resampling.BOX).tobytes()
    return [place for place, (dark_part, own_room) in enumerate(zip(covered, room, strict=True)) if own_room and dark_part >= RULE_COVER * own_room]


def _at_print_width(rows: list[_Row], gray: Image.Image, scale: tuple[float, float]) -> None:
    """Narrow each OCR box of the rows to the print inside it (see "The width of a word" in the module docstring), in place: the left
    and the right edge of a word are those of its ink widened by BEARING of the box's height, never beyond the box. A box where the
    print cannot be told, or whose widened print covers less than PRINT_SHARE of it, keeps the width the engine gave it. `scale` is
    the points of a pixel of the picture, across and down."""
    for row in rows:
        for item in row.items:
            if not item.segment.ocr:
                continue
            edges = _print_edges(gray, tuple((x / scale[0], y / scale[1]) for x, y in item.segment.corners))
            if edges is None:
                continue
            bearing = BEARING * _sides(item.segment.corners)[1]
            x0, x1 = max(item.x0, edges[0] * scale[0] - bearing), min(item.x1, edges[1] * scale[0] + bearing)
            if x1 - x0 >= PRINT_SHARE * (item.x1 - item.x0):
                item.x0, item.x1 = x0, x1


# --- the text a PDF font can write ---

_OTHER_LETTERS = {"ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ħ": "h", "Ħ": "H", "ı": "i", "ŀ": "l", "Ŀ": "L", "ĸ": "k"}


def _writable(text: str) -> str:
    """The text as the standard font can write it (Western European, the characters of Windows code page 1252): a character it lacks is
    written as its letter without the mark, or as "?"; a control or zero width character is left out; white space of any kind is one space.
    The font would garble a character it lacks (an arrow came out as "fi" in a trial), and the proof compares the text."""
    letters = []
    for char in unicodedata.normalize("NFC", text):
        if char.isspace():
            letters.append(" ")
        elif not char.isprintable():
            continue
        elif _encodable(char):
            letters.append(char)
        else:
            plain = _OTHER_LETTERS.get(char) or "".join(c for c in unicodedata.normalize("NFKD", char) if not unicodedata.combining(c))
            letters.append(plain if plain and _encodable(plain) else "?")
    return " ".join("".join(letters).split())


def _encodable(text: str) -> bool:
    try:
        text.encode("cp1252")
    except UnicodeEncodeError:
        return False
    return True


# --- the copy ---

@dataclass
class _Made:
    """A picture page ready to be written: its size in points, its picture as JPEG bytes, its rows, and how it was read (its page number is
    set when the copy is made)."""
    size: tuple[float, float]
    jpeg: bytes
    rows: list[_Row]
    look: OcrPage


def searchable_copy(src: Path, dest: Path, dpi: float = DPI) -> OcrRecord:
    """Write the searchable copy of `src` to `dest` and its record beside it, to dest.with_suffix(".ocr.json"), and return the record.
    A PDF page that is a picture page is read and written as the picture of the page with its lines as invisible text; every other page
    is taken over as it is; a PNG, JPEG or MPO file becomes a PDF of one page, and a TIFF file a PDF of a page for each frame. A file
    with no picture page is copied as it is, with a record without lines, and no OCR is run. Raises FileNotFoundError for a file that is
    not there and ValueError for a file that cannot be read, or when dest is src. The record is written before the copy, so that a copy
    never stands without it. `dpi` is the resolution the pages are read at: a second reading of a price list takes another one
    (aid/review/list_scan.py)."""
    src, dest = Path(src), Path(dest)
    if not src.is_file():
        raise FileNotFoundError(src)
    if dest.exists() and os.path.samefile(src, dest):
        raise ValueError(f"the copy of {src.name} cannot be written over the file itself")
    digest = _sha256(src)
    is_file = src.suffix.lower() in PICTURE_SUFFIXES
    if is_file:
        frames = _picture_frames(src)
        if not frames:
            raise ValueError(f"{src.name} cannot be read as a picture")
        pages = [_Page((0.0, 0.0), True, []) for _ in range(frames)]
    else:
        pages = _pdf_pages(src)
    if (count := sum(page.picture for page in pages)) > MAX_PICTURE_PAGES:
        raise TooManyPicturePages(src.name, count)
    made: dict[int, _Made] = {}
    for number, page in enumerate(pages, 1):
        if page.picture:
            picture = _at(_load_picture(src, number - 1), dpi) if is_file else _render(src, number - 1, dpi)
            made[number] = _made_page(picture, page, is_file, dpi)
    if not made:
        data = src.read_bytes()
    elif len(made) == len(pages):
        data = _pdf_of(list(made.values()))
    else:
        data = _merged(src, _pdf_of(list(made.values())), sorted(made), len(pages))
    record = OcrRecord(original=src.name, sha256=digest, copy_sha256=hashlib.sha256(data).hexdigest(), lines=_lines(data, made),
                       pages=[made[number].look.model_copy(update={"page": number}) for number in sorted(made)])
    dest.parent.mkdir(parents=True, exist_ok=True)
    sidecar = dest.with_suffix(".ocr.json")
    _replace(sidecar, _dumped(record))
    _replace(dest, data)
    return record


def _at(picture: Image.Image, dpi: float) -> Image.Image:
    """The picture of a file, which stands for DPI, at another resolution."""
    return picture if dpi == DPI else _within_cap(picture.resize((round(picture.width * dpi / DPI), round(picture.height * dpi / DPI))))


def _made_page(picture: Image.Image, page: _Page, is_file: bool, dpi: float = DPI) -> _Made:
    """A picture page read and laid out: turned upright, its boxes in points on the page, the words of its text layer that stay put in
    and the OCR boxes over them left out, and the rows made."""
    upright = _upright(picture)
    picture = upright.picture
    if is_file:
        width, height = picture.width * 72 / dpi, picture.height * 72 / dpi
    else:
        width, height = page.size[::-1] if upright.quarter else page.size
    scale_x, scale_y = width / picture.width, height / picture.height
    segments = [Segment(tuple((x * scale_x, y * scale_y) for x, y in segment.corners), _writable(segment.text), segment.score)
                for segment in upright.reading.segments]
    segments = [segment for segment in segments if segment.text]
    if page.kept and not upright.turned:
        segments = [segment for segment in segments if not _covered(segment, page.kept)] + page.kept
    rows = _rows(segments, width, height)
    _at_print_width(rows, picture.convert("L"), (scale_x, scale_y))
    boxes = [segment for segment in segments if segment.ocr]
    tall, wide = _standing(boxes)
    look = OcrPage(page=0, turned=upright.degrees, boxes=len(boxes), long=_long_boxes(boxes), sideways=tall, level=wide,
                   slant=round(_measured_slant(segments, width), 2))
    return _Made((width, height), _jpeg(picture), rows, look)


def _jpeg(picture: Image.Image) -> bytes:
    buffer = io.BytesIO()
    picture.save(buffer, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return buffer.getvalue()


def _pdf_of(pages: list[_Made]) -> bytes:
    """The picture pages as one PDF: each page its size, the picture over all of it, and the words of its rows as invisible text (text
    render mode 3) over the picture, in the font and the way described in the module docstring. Each page is one text object; the top
    of a word is the top of its row, found with the descent of the font as PDFium and pdfplumber find it."""
    buffer = io.BytesIO()
    canvas = Canvas(buffer, invariant=1)
    for page in pages:
        width, height = page.size
        canvas.setPageSize((width, height))
        canvas.drawImage(ImageReader(io.BytesIO(page.jpeg)), 0, 0, width=width, height=height)
        words = canvas.beginText()
        words.setTextRenderMode(3)
        for row in page.rows:
            for item in row.items:
                text = item.segment.text
                natural = stringWidth(text, FONT, row.height)
                if not text or natural <= 0:
                    continue
                words.setFont(FONT, row.height)
                words.setHorizScale(min(max(100.0 * (item.x1 - item.x0) / natural, 10.0), 1000.0))
                words.setTextOrigin(item.x0, height - row.top - row.height * (1 + DESCENT))
                words.textOut(text + " ")
        canvas.drawText(words)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _merged(original: Path, made: bytes, numbers: list[int], count: int) -> bytes:
    """The pages of the original, with each picture page replaced by its made page (`numbers` are the pages that were made, in order,
    of the `made` PDF). PDFium imports the pages with their fonts and pictures, so a text page stays exactly as it was."""
    with RENDER_LOCK:
        source, added, merged = pdfium.PdfDocument(str(original)), pdfium.PdfDocument(made), pdfium.PdfDocument.new()
        try:
            for number in range(1, count + 1):
                if number in numbers:
                    merged.import_pages(added, [numbers.index(number)])
                else:
                    merged.import_pages(source, [number - 1])
            buffer = io.BytesIO()
            merged.save(buffer)
            return buffer.getvalue()
        finally:
            merged.close()
            added.close()
            source.close()


def _lines(data: bytes, made: dict[int, _Made]) -> list[OcrLine]:
    """The OcrLines of a copy, read back from the copy itself: each OCR row of each made page is the line of the copy whose top lies
    nearest the row's top (within LINE_TOLERANCE), so that the page and number are those extract_lines gives. Rows that end up in one
    line, by a word of a text layer on the same line, are one OcrLine: its text the line's, its box the union of the OCR boxes, its
    confidence the lowest. Raises RuntimeError when a row has no line, which would be a fault of this module."""
    found: dict[int, list[TextLine]] = {}
    if made:
        for row in extract_rows(io.BytesIO(data), pages=sorted(made)):
            found.setdefault(row.line.page, []).append(row.line)
    grouped: dict[tuple[int, int], tuple[TextLine, list[Segment]]] = {}
    for number, page in sorted(made.items()):
        for row in page.rows:
            ocr = [item.segment for item in row.items if item.segment.ocr]
            if not ocr:
                continue
            line = min(found.get(number, []), key=lambda one: abs(one.top - row.top), default=None)
            if line is None or abs(line.top - row.top) > LINE_TOLERANCE:
                raise RuntimeError(f"page {number} of the copy has no line for the row written at {row.top:.1f} points")
            grouped.setdefault((number, line.line), (line, []))[1].extend(ocr)
    lines = []
    for (number, line_number), (line, segments) in sorted(grouped.items()):
        xs = [x for segment in segments for x, _ in segment.corners]
        ys = [y for segment in segments for _, y in segment.corners]
        box = (round(min(xs), 2), round(min(ys), 2), round(max(xs), 2), round(max(ys), 2))
        lines.append(OcrLine(page=number, line=line_number, text=line.text, box=box, confidence=round(min(segment.score for segment in segments), 4)))
    return lines


def _dumped(record: OcrRecord) -> bytes:
    """The record as JSON for its sidecar, one line of the file for each OcrLine and each OcrPage, so that a page of forty lines is forty
    lines to read. The key "pages" is left out while there are none, so that the record of a file with no picture page is what it was."""
    head = json.dumps({"original": record.original, "sha256": record.sha256}
                      | ({"copy_sha256": record.copy_sha256} if record.copy_sha256 else {}), ensure_ascii=False)[:-1]
    lines = ",\n".join("  " + json.dumps(line.model_dump(mode="json"), ensure_ascii=False) for line in record.lines)
    pages = ", \"pages\": [\n" + ",\n".join("  " + json.dumps(page.model_dump(mode="json"), ensure_ascii=False) for page in record.pages) + "\n]" if record.pages else ""
    return f'{head}, "lines": [\n{lines}\n]{pages}}}\n'.encode("utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _replace(path: Path, data: bytes) -> None:
    """Write the file whole or not at all: to a name beside it first, then put in its place."""
    part = path.with_name(path.name + ".part")
    write_bytes(part, data)
    patient_replace(part, path)


def ocr_record(pdf: Path) -> OcrRecord | None:
    """The record kept beside a searchable copy, <pdf>.ocr.json read as an OcrRecord, or None for a PDF that has none, which is any
    PDF that is no copy made by searchable_copy. A sidecar that cannot be read is a ValueError, since the copy it belongs to would
    otherwise pass for a PDF with a text layer that needs no confidence. So is a sidecar that holds the sha256 of the copy it was written
    with when the PDF has other bytes: a copy that was changed, or the sidecar of another run laid beside it, would give the confidences of
    another file without an error (a record of an earlier version has no such field and is not held to it)."""
    pdf = Path(pdf)
    sidecar = pdf.with_suffix(".ocr.json")
    if not sidecar.is_file():
        return None
    record = OcrRecord.model_validate_json(sidecar.read_text(encoding="utf-8"))
    if record.copy_sha256 is not None and pdf.is_file() and _sha256(pdf) != record.copy_sha256:
        raise ValueError(f"{sidecar.name} was written for another copy than {pdf.name}")
    return record
