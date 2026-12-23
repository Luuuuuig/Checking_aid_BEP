"""The text layer of a PDF, numbered the way every reader and every source reference counts it, and the page images.

A PDF page has no lines of its own, only words at positions. extract_lines groups the words of a page into lines by their
top coordinate (words whose tops are within 3 points belong to one line), numbers the lines of each page from 1, from the top
down, and joins the words of a line by single spaces from left to right. The made-up document set (aid/madeup) names its
sources the same way, and so does every reader: "page 2, line 5" is the fifth line that extract_lines gives for page 2.
A PDF that holds only a scanned image has no words and so no lines.

Page and line numbers start at 1 everywhere in the aid (SourceRef.page, SourceRef.line, TextLine, render_page).

PDFium, the library that draws a page (render_page here, the readers of aid/readers/ocr_text.py), is not safe across threads: the intake,
the reader and the review page each run in a thread of their own. RENDER_LOCK is the one lock that every call into PDFium holds in
this package, so that two threads never use it at the same moment. The text layer is read with pdfplumber, which needs no lock.

Words. pdfplumber joins characters less than 3 points apart into one word, so two cells that a PDF prints close together, a price
and its basis for one, are one word. extract_rows(cut_cells=True), which the PO layout reader uses, cuts such a word again: where
the gap between two of its characters is wider than the spacing of its letters (the lower median of its gaps) by more than CELL_GAP.
A word printed with ordinary letter spacing, or with its letters spread evenly, stays whole, and so does a word of two characters,
which has one gap only. The other readers keep pdfplumber's words.
"""
import io
import threading
import unicodedata
from pathlib import Path
from typing import BinaryIO

import pdfplumber
import pypdfium2 as pdfium
from pydantic import BaseModel

LINE_TOLERANCE = 3.0         # points: a word joins the line of the first word above it when their tops differ by at most this
CELL_GAP = 1.0               # points: with cut_cells, a gap this much wider than the spacing of a word's letters cuts the word
RENDER_LOCK = threading.RLock()   # held by every call into PDFium, which is not safe across threads (see the module docstring)


class TextLine(BaseModel):
    page: int                # 1-based
    line: int                # 1-based on its page, counted from the top
    text: str                # the words of the line from left to right, joined by single spaces
    x0: float                # left edge of the line, in points from the left edge of the page
    top: float               # top edge of the line, in points from the top of the page


class TextWord(BaseModel):
    text: str
    x0: float                # left and right edge of the word, in points from the left edge of the page
    x1: float


class TextRow(BaseModel):
    """A TextLine with the words it was joined from, left to right: what a reader needs to cut a line into table cells."""
    line: TextLine
    words: list[TextWord]


def extract_rows(pdf: Path | BinaryIO, cut_cells: bool = False, pages: list[int] | None = None) -> list[TextRow]:
    """The lines of every page with the words they hold, ordered by page and then from the top down. A PDF without a text layer gives [].
    With cut_cells a word is cut where two cells printed close together meet (see the module docstring). `pdf` is a PDF file, or a
    binary stream of one (is_po_pdf of aid/sources/mailbox.py reads the PDFs of the folder for purchase orders from memory), which
    gives the same rows. With `pages` (numbers from 1) only those pages are read, each with its number in the PDF, and their rows are
    those of a reading of every page; the words of the other pages are never read."""
    rows = []
    with pdfplumber.open(pdf, pages=pages) as document:
        for page in document.pages:
            number = page.page_number
            words = page.extract_words(return_chars=cut_cells)
            if cut_cells:
                words = [part for word in words for part in _cut(word)]
            for line_number, words in enumerate(_group_into_lines(words), 1):
                line = TextLine(page=number, line=line_number, text=" ".join(w["text"] for w in words),
                                x0=words[0]["x0"], top=min(w["top"] for w in words))
                rows.append(TextRow(line=line, words=[TextWord(text=w["text"], x0=w["x0"], x1=w["x1"]) for w in words]))
    return rows


def _cut(word: dict) -> list[dict]:
    """The word as pdfplumber gives it with its characters, cut where a gap between two of them is wider than the spacing of its
    letters, the lower median of its gaps, by more than CELL_GAP. A word with fewer than two gaps is kept whole."""
    chars = word["chars"]
    gaps = [after["x0"] - before["x1"] for before, after in zip(chars, chars[1:])]
    if len(gaps) < 2:
        return [word]
    spacing = sorted(gaps)[(len(gaps) - 1) // 2]
    cuts = [n for n, gap in enumerate(gaps, 1) if gap > spacing + CELL_GAP]
    if not cuts:
        return [word]
    return [{"text": "".join(c["text"] for c in part), "x0": min(c["x0"] for c in part), "x1": max(c["x1"] for c in part),
             "top": min(c["top"] for c in part)} for part in (chars[start:end] for start, end in zip([0, *cuts], [*cuts, len(chars)]))]


def _group_into_lines(words: list[dict]) -> list[list[dict]]:
    """The words of one page as lines. Taken from the top down, a word starts a new line when its top is more than
    LINE_TOLERANCE below the top of the first word of the line before it. Each line is returned from left to right."""
    lines: list[list[dict]] = []
    for word in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if lines and word["top"] - lines[-1][0]["top"] <= LINE_TOLERANCE:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def extract_lines(pdf: Path) -> list[TextLine]:
    """The text lines of the PDF, ordered by page and then from the top down, numbered from 1 on each page.
    A PDF without a text layer (a scan) gives []."""
    return [row.line for row in extract_rows(pdf)]


class LineBoxes(BaseModel):
    """Where the lines of a PDF stand on its pages (line_boxes), in points, in the coordinates in which extract_lines gives the left
    edge and the top of a line (pdfplumber's): to the right and down from the top left corner of a page whose MediaBox starts at
    0 0, and from the corner that `origins` gives for a page whose MediaBox does not."""
    lines: dict[tuple[int, int], tuple[float, float, float, float]]     # (page, line) -> (x0, top, x1, bottom) of the line's words
    pages: dict[int, tuple[float, float]]                              # page -> (width, height)
    origins: dict[int, tuple[float, float]]                            # page -> (x0, top) of its top left corner; (0, 0) for most
    turns: dict[int, int]                                              # page -> the degrees its /Rotate turns it: 0, 90, 180 or 270


def line_boxes(pdf: Path) -> LineBoxes:
    """The box of every line of the PDF, by its page and its number as extract_lines numbers it: the least left edge and top and
    the greatest right edge and bottom of the words of the line; and the width and the height of every page, where its top left
    corner stands in the coordinates of the boxes, and by how many degrees the page is turned. That corner is (0, 0) where the page's
    MediaBox starts at 0 0; where it does not, pdfplumber keeps the PDF's own coordinates, and the corner is the MediaBox's left edge
    and minus its bottom edge, so that a box less its page's corner is the line's place from the corner of an upright page, where an
    image of the page (render_page) starts. The words are taken with the same extract_words call as extract_rows without cut_cells
    and grouped by the same _group_into_lines, so that the numbering is that of extract_lines, line for line. A PDF without a text
    layer (a scan) has no boxes, and still its pages."""
    lines, pages, origins, turns = {}, {}, {}, {}
    with pdfplumber.open(pdf) as document:
        for number, page in enumerate(document.pages, 1):
            pages[number] = (float(page.width), float(page.height))
            origins[number] = (float(page.bbox[0]), float(page.bbox[1]))
            turns[number] = int(page.rotation)
            for line_number, words in enumerate(_group_into_lines(page.extract_words(return_chars=False)), 1):
                lines[number, line_number] = (min(w["x0"] for w in words), min(w["top"] for w in words),
                                              max(w["x1"] for w in words), max(w["bottom"] for w in words))
    return LineBoxes(lines=lines, pages=pages, origins=origins, turns=turns)


def page_count(pdf: Path) -> int:
    """The number of pages of the PDF, which Document.pages holds."""
    with pdfplumber.open(pdf) as document:
        return len(document.pages)


def first_page_text(pdf: Path) -> str | None:
    """The text layer of the first page as PDFium gives it, "" for a page without one: about a tenth of the time of extract_lines, for
    a caller that only wants to know whether a document may hold certain words. It has none of the lines that a source is counted by.
    None for a file that PDFium cannot read, which says nothing about its text. PDFium is used under RENDER_LOCK."""
    try:
        with RENDER_LOCK, pdfium.PdfDocument(str(pdf)) as document:
            return document[0].get_textpage().get_text_range()
    except (pdfium.PdfiumError, OSError, IndexError, ValueError):
        return None


def render_page(pdf: Path, page: int, dpi: int = 150) -> bytes:
    """Page `page` (counted from 1) of the PDF as the bytes of a PNG image at `dpi` dots per inch. A scanned PDF renders like any other.
    Raises ValueError for a page the PDF does not have. PDFium is used under RENDER_LOCK."""
    with RENDER_LOCK, pdfium.PdfDocument(pdf) as document:
        if not 1 <= page <= len(document):
            raise ValueError(f"{Path(pdf).name} has no page {page}: its pages are 1 to {len(document)}")
        image = document[page - 1].render(scale=dpi / 72).to_pil()
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def find_source(lines: list[TextLine], page: int, needle: str) -> TextLine | None:
    """The first line of `page` whose text holds `needle`, or None. Case, white space and the way an accented letter is composed
    do not matter: the needle and the line are compared without their white space, so a space added, removed or doubled anywhere
    in the needle still finds the line. A needle with no text in it, or with white space only, finds nothing, because it would
    verify nothing."""
    wanted = _squash(needle)
    if not wanted:
        return None
    return next((line for line in lines if line.page == page and wanted in _squash(line.text)), None)


def _squash(text: str) -> str:
    """The text in the form that find_source compares: composed letters, no white space, no case."""
    return "".join(unicodedata.normalize("NFC", text).split()).casefold()
