"""A scan whose page is cut off at its bottom edge (package P31, Task 15; section 6.4 of the design of 7 December 2026).

A scan can end where its picture ends and not where its table does: a sheet that the scanner cut short, a photo whose frame stopped in the
middle of the table, a page printed on a smaller sheet. The item lines then stop at the edge of the picture and the lines below the edge
are not on the document. Compared as it stands, such a scan leaves the order lines below the edge unmatched, and the rules ask the supplier
about "a line missing" that the supplier did confirm (rule R07). So a page that is cut off is judged once the document is read, and the
pipeline gives the whole case to the buyer under its own rule C01 ("scan cut off: lines below the edge are not on it", aid/pipeline.py,
"A scan cut off at its edge"), with nothing asked and nothing prepared.

cut_off(copy, codes) judges the searchable copy of a scan (aid/readers/ocr_text.py) by its record, the OCR lines with their boxes, and by the
size of its pages. It needs no reading of the document by a service and no text layer of the original: an item line is a line of the record
that holds, as a word of its own, one of the item codes the caller names (the codes of the order, and of the lines the reading gave), and the
rest is geometry.

The rule, for each page that has an item line, from the first page on. Let L be the lowest item line of the page, and the pitch the median
distance between the tops of the item lines of the page (of all the lines of the page when it has one item line only, and 1.2 heights of L
when it has no other line either). The next line of the table, at the table's own pitch, would end one pitch below the end of L. The page
is cut off when the picture ends before that, that is, when less than NEXT_ROW pitches (1.25: a quarter of a pitch more than needed, for
the measuring and for a sliver of the next line that OCR cannot read) are left between the bottom of the box of L and the bottom edge of
the page picture. So the rule holds whichever way the cut falls: between two lines, where less than a pitch is left under L, or through a
line, whose upper part is then an OCR line that touches the edge, or one that OCR cannot read, and L stands above it (a line cut through
that holds an item code is L itself, with nothing under it). A page whose item lines end with room under them is never cut off, a footer or
a total under the table or a blank page after it included, and a page without an item line is not judged: the check cannot tell where its
table is. A page that is no picture page of the scan (the text page of a file whose second page was scanned) has no OCR line and is not
judged.

What it cannot tell. A page whose table ends at the foot of a sheet scanned with less than a pitch and a quarter (about 19 points at 10
point text, two thirds of a centimetre) of paper under its last line is cut off by this rule, and goes to the buyer: the error is on the
safe side. A table that goes on under the edge but whose cut leaves a pitch and a quarter or more under the last item line, as when the
lines under it are wrapped rows of its description, is not found. The edge of the picture is taken as the edge of the page: a picture
smaller than its page, with white added under it, has that white under it. Only the bottom edge is looked at, for the lines that stay
below the edge are the point; a page cut at its right edge loses columns, which the proof of each value catches.
"""
import re
import statistics
import unicodedata
from collections.abc import Callable, Iterable
from pathlib import Path

import pdfplumber
from pydantic import BaseModel

from aid.readers.ocr_text import OcrLine, ocr_record

NEXT_ROW = 1.25          # pitches of picture that the next line of the table needs under the last item line
SINGLE_LINE = 1.2        # the pitch of a lone line, in heights of its own box (the line pitch of the practice documents)


class CutOff(BaseModel):
    """Why a page counts as cut off: its lowest item line and where it stands, in points from the top of the page."""
    page: int                # 1-based, as extract_lines numbers it
    line: int                # of that item line on its page
    text: str                # the item line as the copy holds it
    bottom: float            # the bottom of the box of that line
    height: float            # the height of the page
    gap: float               # the room under the line: the height less the bottom
    pitch: float             # the distance from one item line to the next
    limit: float             # NEXT_ROW pitches: the room that the next line would need


def cut_off(copy: Path, codes: Iterable[str]) -> CutOff | None:
    """The first page of the searchable copy whose item lines stop at its bottom edge (see the module docstring), or None: a PDF that is
    no copy, a copy with no OCR line, a page without an item line, and a page whose item lines end with room under them. An item line is
    a line of the record that holds one of `codes` as a word of its own. A record that cannot be read is a ValueError, as ocr_record
    raises it."""
    record = ocr_record(copy)
    if record is None or not record.lines:
        return None
    holds_a_code = _holding(codes)
    heights = _heights(copy)
    for page in sorted({line.page for line in record.lines}):
        lines = [line for line in record.lines if line.page == page]
        items = [line for line in lines if holds_a_code(line.text)]
        if not items or page not in heights:
            continue
        last, pitch = max(items, key=lambda line: line.box[3]), _pitch(items, lines)
        gap = heights[page] - last.box[3]
        if gap < NEXT_ROW * pitch:
            return CutOff(page=page, line=last.line, text=last.text, bottom=round(last.box[3], 2), height=round(heights[page], 2),
                          gap=round(gap, 2), pitch=round(pitch, 2), limit=round(NEXT_ROW * pitch, 2))
    return None


def _holding(codes: Iterable[str]) -> Callable[[str], bool]:
    """A test of a line's text for an item code: one of the codes stands in it as a word of its own, with no letter or digit right before
    or after it (KM-1 is not in KM-12), case, accents composed and white space aside, as the pipeline's check of an incomplete reading
    looks for a code in a text layer."""
    wanted = sorted({_squashed(code) for code in codes if code and _squashed(code)}, key=len, reverse=True)
    if not wanted:
        return lambda text: False
    pattern = re.compile(r"(?<![^\W_])(?:" + "|".join(re.escape(code) for code in wanted) + r")(?![^\W_])")
    return lambda text: pattern.search(_squashed(text)) is not None


def _squashed(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split()).casefold()


def _pitch(items: list[OcrLine], lines: list[OcrLine]) -> float:
    """The distance from one line of the table to the next on a page: the median distance between the tops of the item lines, else of
    all the lines of the page, else SINGLE_LINE heights of the one line there is."""
    for rows in (items, lines):
        tops = sorted(line.box[1] for line in rows)
        steps = [after - before for before, after in zip(tops, tops[1:], strict=False) if after > before]
        if steps:
            return statistics.median(steps)
    return SINGLE_LINE * (items[0].box[3] - items[0].box[1])


def _heights(copy: Path) -> dict[int, float]:
    """The height of each page of the copy in points, by page number from 1."""
    with pdfplumber.open(copy) as document:
        return {number: float(page.height) for number, page in enumerate(document.pages, 1)}
