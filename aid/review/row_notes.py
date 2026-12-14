"""What the review page says beside a row of how its values were found (package P31, Task 8 of its plan, with its amendment 7). It does not
import the page library, so that it is tested on its own (aid/tests/test_row_notes.py).

A case holds three kinds of record that explain a value to the buyer and that the page did not say: the searchable copy of a scan with the record of
what text recognition read (OCR; aid/readers/ocr_text.py), step 05_pack_size.json of a case whose lines were converted by their pack size
(aid/readers/pack_size.py), and step 05_amounts.json of a case whose prices were proven by a line total (aid/proven_amounts.py). The view
(aid/review/app.py) gives each row of its lists the notes that belong to it, the page (aid/review/page.py) says them in the language, as text.

A value read from a scan (ScanNote). The document of a case from a scan is a searchable copy, and the record beside it lists the lines of the
copy that OCR read (ocr_record). A value whose source is one of those lines was read from a scan. Two things are said of it:
- A value of a difference (a Flag) was proven by Task 5's check, the service's reading of the picture and the OCR line agreeing, and is "read from
  a scan" (why "read"). Nothing is said of a value that matched: the page would say it on every row of every case from a scan.
- A value that check refused is the one the buyer cannot rely on: it is uncertain, and its item is "unreadable or unverified source" (the item of
  the field, its comparison cannot be made) or "match uncertain" (the item code, so that the line cannot be paired). When the check found one line
  for the value's quote, the value's source is that line, with the line's own text, and both readings are known: what the service read (the text it
  gave) and the part of the OCR line that reads like it (ocr_reading), which the page shows as "OCR: 20657, gelezen: 20457" (why "differs"). A quote
  that finds no line, because OCR read a digit of the very row the service quoted otherwise, leaves the source as the model gave it; the line the proof
  would look at again for it, the OCR line that reads at least SAME_LINE like the quote and more like it than any other (_line_of), is the line of the
  note then, whose page and number are the OCR line's own. Where the readings are the same text (why "unproven"), the value was refused for another
  reason: the line was read below the confidence the proof asks for, or the value does not stand on its own row, or the service itself marked it hard
  to read, or its text is no value; the page says that the assistant could not check the value, and with the confidence when OCR was unsure of the
  line, and does not claim that OCR contradicted it. A value whose quote is no line's, nor like one line's, has no OCR reading to show and no note.
ocr_reading(read, line) is the part of the OCR line that reads like the value the service read: of the windows of as many words as the value has,
the one whose letters are the most alike (difflib's ratio of the texts without white space and case, at least READS_LIKE); none when no window is that
alike or when two different windows are equally alike, since a guess would put a number beside the value that is not its reading. The texts of the other
values of the same line (`others`, as keys: the position, the item code, the description's words) are never the reading of a value, so that the
position "4" of a line is not taken for its quantity "4". Where there is none, the page shows the whole OCR line.

A line converted by its pack size (PackNote). The pipeline writes step 05_pack_size.json when it converted a line or left a line with a pack size
unconverted: {"version", "converted": [{"line_id", "po_line_id", "places", "printed", "converted"}], "left": [{"line_id", "po_line_id", "reason",
"pack"}]}. A converted line is said as "4 doos x 25 = 100 st, omgerekend met de verpakking op regel 3 (1 BOX = 25 PCS)": the quantity and the unit as
the document printed them, the pieces in a pack, the quantity in the unit of the order, the pack size as printed and the text line it is printed on,
all from the printed line and the converted one. A line left is said with its reason, the English sentence the step holds, which quotes the document.

A price proven by a line total (TotalNote). Step 05_amounts.json, {"version", "totals", "charges"}: of each line whose total the step looked at, the
ones it gave the order's price. The price of such a line matches the order's, and the row of that match says "bewezen met het regelbedrag 167,40".

Where a note goes. A pack note goes to the rows of the price, the quantity and the unit of a line that was converted or left (the values the
conversion changes), whichever list the row is in; a total note to the row of the price of such a line; a scan note to a row of the differences, for the
price, quantity, unit or delivery date a Flag shows, and to a row "unreadable or unverified source" or "match uncertain" for each refused value that
the row rests on (FIELD_VALUES). The parts of a combined line (step 04_combined) have the values of their line: a part's id stands for its line where
the reading is looked up (RowNotes.line).

Nothing here raises into the page: a step or a record that cannot be read, or whose entries are not what the pipeline writes, gives no note.
"""
import difflib
import json
from collections.abc import Collection
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from aid.case import Case
from aid.comparison import Flag, Match, Uncompared
from aid.proven_amounts import Total
from aid.readers.ocr_text import OcrLine, ocr_record
from aid.readers.supplier_llm import SIMILAR as SAME_LINE        # how alike a quote and an OCR line must read to be the same line
from aid.readers.supplier_llm import _alike, _key as _proof_key  # as the proof of a scan compares them
from aid.schema import DocLine, DocValue, Document, PackSize, SourceRef

Place = tuple[int, int]                        # (page, line), as extract_lines numbers the lines of a PDF
READS_LIKE = 0.5                               # how alike (0 to 1) a part of an OCR line must read to a value to be its reading
PACK_FIELDS = ("price", "quantity", "unit")    # the values a conversion by the pack size changes
UNVERIFIED, UNPAIRED = "unreadable or unverified source", "match uncertain"       # the reasons of an uncompared item that rests on a refused value
# The values of a line that the comparison of each field reads (aid/comparison.py): one of them marked uncertain makes the field "unreadable or
# unverified source".
FIELD_VALUES = {"price": ("unit_price", "net_price", "discount_pct", "price_basis", "unit"), "quantity": ("quantity", "unit"), "unit": ("unit",),
                "delivery_date": ("delivery_date",)}


class PackNote(BaseModel):
    """A line of the supplier's confirmation that the pack size converted to the unit of its order line, or that has a pack size and was left (the
    module docstring). A converted line holds what the document printed and what the conversion made of it; a line left holds its reason."""
    line_id: str                               # the line of the document
    po_line_id: str                            # the order line it answers
    converted: bool
    printed_quantity: str = ""                 # as printed ("4"), converted lines only
    printed_unit: str = ""                     # as printed ("doos")
    count: str = ""                            # the pieces in one pack ("25")
    quantity: str = ""                         # the quantity in the unit of the order ("100")
    unit: str = ""                             # that unit in normal form ("pc")
    pack_text: str = ""                        # the pack size as printed ("1 BOX = 25 PCS")
    pack_line: int | None = None               # the text line of its page that the pack size is printed on; None without a source
    reason: str = ""                           # why a line was left, in English, with the document's own words in it; lines left only


class TotalNote(BaseModel):
    """A line whose price a line total proved (the module docstring)."""
    line_id: str
    po_line_id: str
    amount: str                                # the total, to the cent, in normal form ("167.40")


class ScanNote(BaseModel):
    """A value that was read from a scan (the module docstring): the line it stands on and, for a value the proof refused, the two readings."""
    line_id: str                               # the line of the document the value is of
    name: str                                  # the value: a field of a line ("unit_price", "item_code"), or the field of a difference ("price")
    read: str                                  # what the AI service read, as printed
    source: SourceRef                          # the OCR line the value stands on; for a refused value the line's own text is its text
    why: Literal["read", "differs", "unproven"]
    ocr: str | None = None                     # the part of the OCR line that reads like the value, as OCR read it; refused values only
    confidence: float | None = None            # how sure OCR was of the line; refused values only


# --- the OCR lines of a scan, and the two readings of a value ---

def scan_lines(document: Path | None) -> dict[Place, OcrLine]:
    """The lines OCR read, by (page, line), of a document that is a searchable copy (the record beside it, ocr_record); {} for any other document,
    and for a copy whose record cannot be read, which is no fault of the page."""
    if document is None or Path(document).suffix.lower() != ".pdf":
        return {}
    try:
        record = ocr_record(Path(document))
    except (OSError, ValueError):
        return {}
    return {(one.page, one.line): one for one in record.lines} if record is not None else {}


def _key(text: str) -> str:
    """The text as the readings are compared: no white space and no case."""
    return "".join(text.split()).casefold()


def ocr_reading(read: str, line: str, others: Collection[str] = frozenset()) -> str | None:
    """The part of the OCR line `line` that reads like `read`, as it stands on the line (the module docstring); None when none does. `others` are the
    keys (white space and case taken off) of texts that are no reading of the value: the other values of its line."""
    wanted = _key(read)
    words = line.split()
    if not wanted or not words:
        return None
    size = max(1, len(read.split()))
    best, found = 0.0, {}
    for start in range(len(words) - size + 1):
        candidate = " ".join(words[start:start + size])
        key = _key(candidate)
        if key in others:
            continue
        score = difflib.SequenceMatcher(None, wanted, key, autojunk=False).ratio()
        if score < READS_LIKE or score < best:
            continue
        if score > best:
            best, found = score, {}
        found.setdefault(key, candidate)
    return next(iter(found.values())) if len(found) == 1 else None


def read_note(line_id: str, name: str, value: DocValue, lines: dict[Place, OcrLine]) -> ScanNote | None:
    """The note of a value that was proven (it is certain) and stands on a line OCR read, "read from a scan"; None for any other value."""
    if value.uncertain or value.source is None or (value.source.page, value.source.line) not in lines:
        return None
    return ScanNote(line_id=line_id, name=name, read=value.text or value.value or "", source=value.source, why="read")


def _line_of(source: SourceRef, lines: dict[Place, OcrLine]) -> OcrLine | None:
    """The OCR line that a refused value's source stands for: the line the source names when its text is that line's own, as the proof gives a value whose
    quote found that one line; else the line that reads most like the quote of the source, when that is at least SAME_LINE alike and more alike than every
    other (the line the proof looks at again for a quote that finds none, as the service's quote of a line whose digit OCR read otherwise does); else
    None. The page and the line the model gave count for nothing on a scan, as they do for the proof."""
    own = lines.get((source.page, source.line))
    if own is not None and own.text == source.text:
        return own
    wanted = _proof_key(source.text).casefold()
    ranked = sorted(((_alike(wanted, line.text), place) for place, line in lines.items()), reverse=True) if wanted else []
    if not ranked or ranked[0][0] < SAME_LINE or (len(ranked) > 1 and ranked[0][0] <= ranked[1][0]):
        return None
    return lines[ranked[0][1]]


def refused_note(line_id: str, name: str, value: DocValue, lines: dict[Place, OcrLine], others: Collection[str]) -> ScanNote | None:
    """The note of a value that the proof refused, with both readings: it is uncertain and its source stands for a line OCR read (_line_of), whose own
    text and place the note gives; None for any other value, which has no OCR reading beside it."""
    if not value.uncertain or value.source is None or value.doubt is not None:        # a basis in doubt is the settlement's, no refusal of the proof
        return None
    read = (value.text or value.value or "").strip()
    seen = _line_of(value.source, lines) if read else None
    if seen is None:
        return None
    ocr = ocr_reading(read, seen.text, others)
    why = "unproven" if ocr is not None and _key(ocr) == _key(read) else "differs"
    return ScanNote(line_id=line_id, name=name, read=read, source=SourceRef(page=seen.page, line=seen.line, text=seen.text), why=why, ocr=ocr,
                    confidence=seen.confidence)


# --- the steps of a case ---

def pack_notes(case: Case) -> dict[str, PackNote]:
    """The note of each line of step 05_pack_size.json, by the id of the document line (the last entry of an id, as the comparison takes the last line
    of an id); {} for a case without the step or whose step cannot be read, and an entry that is not what the pipeline writes is left out."""
    step = _step(case, "pack_size")
    notes: dict[str, PackNote] = {}
    for entry in (step.get("converted") if isinstance(step.get("converted"), list) else []):
        try:
            printed, converted = DocLine.model_validate(entry["printed"]), DocLine.model_validate(entry["converted"])
            pack = printed.pack
            if pack is None:
                continue
            notes[str(entry["line_id"])] = PackNote(
                line_id=str(entry["line_id"]), po_line_id=str(entry["po_line_id"]), converted=True,
                printed_quantity=printed.quantity.text or printed.quantity.value or "", printed_unit=printed.unit.text or printed.unit.value or "",
                count=pack.count, quantity=converted.quantity.value or "", unit=converted.unit.value or "", pack_text=pack.text,
                pack_line=pack.source.line if pack.source is not None else None)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    for entry in (step.get("left") if isinstance(step.get("left"), list) else []):
        try:
            pack = PackSize.model_validate(entry["pack"])
            notes[str(entry["line_id"])] = PackNote(line_id=str(entry["line_id"]), po_line_id=str(entry["po_line_id"]), converted=False,
                                                    pack_text=pack.text, pack_line=pack.source.line if pack.source is not None else None,
                                                    reason=str(entry["reason"]))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return notes


def total_notes(case: Case) -> dict[str, TotalNote]:
    """The note of each line of step 05_amounts.json whose total gave it the order's price, by the id of the document line; {} for a case without the
    step or whose step cannot be read, and an entry that is not what the pipeline writes is left out."""
    step = _step(case, "amounts")
    notes: dict[str, TotalNote] = {}
    for entry in (step.get("totals") if isinstance(step.get("totals"), list) else []):
        try:
            total = Total.model_validate(entry)
        except (ValidationError, TypeError, ValueError):
            continue
        if total.given and (total.expected or total.text):
            notes[total.line_id] = TotalNote(line_id=total.line_id, po_line_id=total.po_line_id, amount=total.expected or total.text or "")
    return notes


def _step(case: Case, name: str) -> dict:
    """The JSON object of the case's step of that name; {} for a step that is not there, cannot be read or is no object."""
    try:
        step = case.read_step(name)
    except (OSError, ValueError):
        return {}
    return step if isinstance(step, dict) else {}


class RowNotes:
    """The notes of one case, to be given to its rows: the steps and the OCR lines are read once (the module docstring). `reading` is the case's step 02
    as the view reads it (None when it cannot be read), `document` its first input file and `parents` the line each part of a combined line is a part of."""

    def __init__(self, case: Case, reading: Document | None, document: Path | None, parents: dict[str, str] | None = None):
        self.packs, self.totals = pack_notes(case), total_notes(case)
        self.ocr = scan_lines(document)
        self.parents = parents or {}
        self.lines = {line.line_id: line for line in (reading.lines if reading is not None else [])}

    def line(self, line_id: str) -> DocLine | None:
        """The line of the reading with this id, or for a part of a combined line the line it is a part of."""
        return self.lines.get(line_id) or self.lines.get(self.parents.get(line_id, ""))

    def of(self, finding: Flag | Match | Uncompared | None, doc_value: DocValue | None = None) -> dict[str, list]:
        """The notes of a row for its finding (the module docstring: where a note goes), by the row's field name: packs, totals and scans. `doc_value` is
        the value a difference shows for the supplier's document. Nothing for a row without a finding."""
        if finding is None:
            return {}
        ids = list(finding.doc_line_ids)
        found: dict[str, list] = {}
        if finding.field in PACK_FIELDS:
            found["packs"] = [self.packs[one] for one in ids if one in self.packs]
        if finding.field == "price":
            found["totals"] = [self.totals[one] for one in ids if one in self.totals]
        if isinstance(finding, Flag) and doc_value is not None and ids:
            note = read_note(ids[0], finding.field, doc_value, self.ocr)
            found["scans"] = [note] if note is not None else []
        elif isinstance(finding, Uncompared):
            found["scans"] = self._refused(finding, ids)
        return {name: notes for name, notes in found.items() if notes}

    def code_source(self, line_id: str) -> SourceRef | None:
        """The OCR line that the item code of the line stands on when the proof of the scan refused it (refused_note); None for any other line."""
        line = self.line(line_id)
        found = refused_note(line_id, "item_code", line.item_code, self.ocr, self._others(line, "item_code")) if line is not None and self.ocr else None
        return found.source if found is not None else None

    def _refused(self, finding: Uncompared, ids: list[str]) -> list[ScanNote]:
        """The notes of the values that the proof refused on the lines of an item whose comparison rests on a refused value."""
        if not self.ocr:
            return []
        if finding.reason == UNVERIFIED:
            names = FIELD_VALUES.get(finding.field, ())
        elif finding.reason == UNPAIRED:
            names = ("item_code",)
        else:
            return []
        notes = []
        for line_id in ids:
            line = self.line(line_id)
            if line is None:
                continue
            for name in names:
                found = refused_note(line_id, name, getattr(line, name), self.ocr, self._others(line, name))
                if found is not None:
                    notes.append(found)
        return notes

    @staticmethod
    def _others(line: DocLine, name: str) -> set[str]:
        """The keys of the other values of the line, of its id and of each word of them, which are no reading of the value `name`."""
        texts = [line.line_id] + [value.text for other, value in line if other != name and isinstance(value, DocValue) and value.text]
        return {_key(part) for text in texts for part in (text, *text.split()) if _key(part)}
