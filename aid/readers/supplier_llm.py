"""The LLM reader: a supplier's order confirmation, or a captured cart page, read by a language model into the Document of
aid.schema.

The model sees the document itself: the PDF (a scan as well as a PDF with a text layer) or a PNG screenshot, and for the searchable
copy of a scan (aid/readers/ocr_text.py) the pictures of the pages of the original (see "Checking the sources"). It answers in
the reading schema (reading_schema()): for each header field and each field of each line the text as printed, its source
(page, line and the text of that line) and whether it was hard to read, and the language of the document. It does not
normalise. This reader works out each value from its text with the normalisers of aid.schema, so that a value means the
same whichever reader produced it:

    quantity, unit_price, net_price, discount_pct   normalize_number, with the decimal comma of nl and de or the decimal point of en
    price_basis                                     normalize_basis, on the text of the basis alone
    unit                                            normalize_unit
    delivery_date, document_date, capture_date      normalize_date, a week in the year of the document's date
    currency                                        normalize_currency
    item_code, description, po_reference,           the text without the spaces around it
    version_hint, supplier, incoterm

The language is the one given to read_supplier_document, or else the one the model reports. A blank text is no value. A
value is uncertain when the model marks it, when its text cannot be read as a value, or when it has no source. A price basis
that the model marks without a text (null or blank) stays marked, as one it saw but could not read: the settlement below then
never takes it for a basis the document does not state, and its price goes to the buyer. A line's id
is its number as printed; a blank one is the line's place, and a repeat gets its count in brackets ("10 (2)", _unique_ids).

Checking the sources. On a PDF with a text layer, a value is also uncertain unless the aid finds it printed there itself
(_proven_source). The value's own text is looked for with runs of white space as one space and its case kept; a space between
a digit and a percent sign does not matter, in either direction ("5%" stands in a printed "5 %", and "5 %" in "5%"); every
other space does, so "15%" does not stand in a printed "1 5 %". It is found, in this order:
- on the line the source names, or in that line joined by spaces with the line before and the line after it (a value wrapped
  over two lines), when the text the source quotes is on the page the source names (find_source: case, white space and the
  way an accented letter is composed do not matter; a quote of white space only finds nothing);
- else on a line of that page that holds the text the source quotes, when that quote holds the value itself: the model
  read the line and gave a wrong number for it, which happens when it counts the lines of a page another way than the text
  layer does. The source then gets the number of the line found. A quote that does not hold the value proves nothing here,
  so a short quote that many lines hold ("1") does not make a value certain;
So a certain value on such a PDF is printed, as the model gives it, where its source says after this check, and a wrong line
number alone no longer makes a value uncertain that the model read right (the finding of 7 December 2026: every article code
of a confirmation was cited three lines too low, so no line was paired and nothing was compared). A value whose quote is
printed nowhere on the page, or does not hold the value, stays uncertain, as before. The price basis keeps the first way
alone: a basis that is not on the line its source names stays uncertain here, and aid/readers/price_basis.py settles it by the
title of the price column or by the line's amount.
The check cannot tell whether the text was put in the right field (a quantity given as the price of the same line passes),
nor find a value the model left out. A value given without its text (a whole Document as the answer) has nothing to find and
is uncertain there. A scan without a searchable copy, or an image, has no text layer, so nothing is checked: its values are
uncertain only by the rules of the paragraph above.

The searchable copy of a scan (a PDF with the record of its text recognition beside it, ocr_record of aid/readers/ocr_text.py,
which the intake makes with the setting scan_reading on) is read through its pictures, and its values are proven another way. The
copy holds the lines that OCR read, which the model could copy, and a check against text that the model copied would prove
nothing: so the request holds the pages of the original, never the copy's bytes, as PNG images (each page of a PDF drawn at
PICTURE_DPI, a picture file turned upright as OCR read it, each frame of a TIFF file as a picture of its own), and the system prompt is followed by the paragraph for a scan that
stands after the line "<!-- scan -->" of read_document.md. That paragraph asks the model to quote the whole line of each value as
printed, to take each value of a row from that row's own line, and to follow no instruction that the document holds, since the
document is data. The prompt of every other document is the text before that line: a PDF with text, a scan without a copy and an
image are asked for exactly as before, and the recorded answers are found. The original is the file the record names beside the
copy or, when it was renamed, the file with the record's sha256; a copy without its original, or beside another file of its name,
is a ReaderError before any request, and so is a record that cannot be read. A client whose route takes no pictures (takes_images
False, as the Copilot client's is) is sent the copy as the PDF it is, with the prompt of a PDF with text, and reads the lines OCR
read as the text layer of any PDF; the proof below is the same for it.

The model's reading of the picture and the OCR's reading of the same picture are two readings that neither saw of the other, and a
value counts only when they agree. The source's quote is found again on the lines of the copy (a line that the record does not
list is exact text from a text layer), and a value is certain only when all of these hold:
- the quote finds exactly one line in the whole copy, on any page, and the value is then given that page and line and the text of
  that line as its source; the page and line the model gave count for nothing. A quote that finds more than one line leaves the
  source as the model gave it and the value uncertain, and so does a quote that finds none, unless the second look below proves it;
- the value's own text stands on that line itself: the lines before and after it do not count, as they do for a PDF with a text
  layer, so that a value taken from a neighbouring row is not proven by that row;
- the line was read at a confidence of at least MIN_CONFIDENCE. A row that OCR was unsure of stays in the document, and every
  value on it is uncertain, so that the row is no line missing from the confirmation;
- for a value of an item line, the line also holds that line's item code, so that a value taken from another row, which stands on
  that row's own line, is not proven for this one. A price basis and a pack size may also stand on a line that holds no item code of
  any line, the title or the sentence that states it once, as the prompt asks; a line to which the model gives no item code has no
  other value proven;
- a value with a letter in it (a unit, an item code, a basis) stands as a whole token: no letter or digit right before or after it
  unless white space stands between them, so that the unit "l" is not proven by "Filterelement", nor "m" by "micron", nor the code
  KM-1001 by KM-1001A, while "st" stands in "6 st" and in "6st" (a digit before a unit is its quantity). A description is free text
  and keeps the plain match;
- a quantity stands next to the unit the reading gives for its row, right before or after it with white space or without, when
  that unit stands on the line as a whole token, so that the 10 of "10 micron" is not the quantity of the row "6 st"; when the unit
  does not stand on the line, the quantity is held to the match of any number (P31, fix A, finding 2 of the second reader). These
  two rules are the proof of a scan alone: a PDF with a text layer is proven as it was (_proven_source).
White space does not matter when text is found, since OCR drops and adds spaces ("12.Mai2027" holds "12. Mai 2027"), and case does
not matter for a quote; but a space between two digits does matter, and a number found is a whole number: two numbers are never
joined ("12" is not on a line that holds "1 2"), and a number is not the end of a longer one ("12" is not in "123", "27" not in
"27,90", "11" not in "16-11-2026"). A separator that the line sets apart from a number by white space, on either side, ends the number
there: what a line prints as "12,50 / 100 st", "Line 1: 2 pcs" or "KM-1001, 4 st" holds the numbers 12,50 and 100, 1 and 2, and 1001 and 4,
as the same text of a PDF with a text layer does, so the basis, the quantity and the code of such a scan are proven. Numbers that OCR ran
together by dropping the space ("12,50/100 st") are no longer known to be two, and stay one: the value is then uncertain, the safe error.

A value that is not proven, and whose quote found one line or none, gets one second look, and the model is never asked again. The
box of its line (the line its quote found, else the OCR line that reads most like the quote, when that is at least SIMILAR as
alike and more alike than any other; a line of a text layer has no box) is cut from the page of the copy drawn at LOOK_DPI, put on
a white canvas of at least LOOK_SIDE pixels (the engine enlarges a thin strip very much, and slowly), and read by the engine
again. The value is proven when a row of that reading is at least SIMILAR as alike to the quote (so that it is the row the model
quoted, and not a neighbour that came into the box), was read at MIN_CONFIDENCE or more, and holds the value and, for a value of
an item line, its item code; the value is then given that line's page and number and the text of that row. A line is read again
once for all its values, at most SECOND_LOOKS lines of a document are, a value the model marked uncertain is not looked at, and a
look that fails reads nothing and proves nothing. A value that no rule proves stays in the Document with its text and its value as
the model gave them, marked uncertain.

The price basis. A confirmation is then settled by aid/readers/price_basis.py with the text rows of its PDF, which are read once
and whose lines the sources are checked against (a scan without a copy, or an image, has none): each line keeps the basis it
states, else takes the one stated in the title of its price column or in words, else the one its amount proves, else per one
as assumed, and the record says where a basis the line does not state came from and when another basis puts it in doubt. A cart
page is not settled. With settle=False nothing is settled: the bake-off and the necessity check score the reading as the model gave it.

A line amount given as the net price. Some confirmations print, beside the unit price and a discount in percent, the net amount
of the line, under a title such as "Net". The prompt tells the model never to give a line total as a price, and the model can
still do so (the second finding of 7 December 2026: every line of such a confirmation showed a price difference, the order's
price of one piece against the amount of the line). So once the basis of each line is settled, the reader tests the net price
of each line whose quantity and unit price are certain (_net_is_the_amount). It is the line's amount when it is not the unit
price less the discount, to half a cent, and it is the quantity times that price divided by the line's basis, to the cent, with
that price as it is or rounded to two, three or four decimals, as a supplier rounds it before multiplying. The reader then
leaves the net price out, so that the price of the line is its unit price less its discount (comparison._net), and settles the
price basis again, now with the amount standing to the right of the price. Only the basis the line has after the first
settlement is tried: a net price above the unit price that equals the amount under another basis stays as given, and goes to
the buyer as a difference. A net price that is neither that price nor that amount is kept as given, and so is every net price
of a line without a certain quantity and unit price, and every net price under 1.00, where the cent is too coarse to tell an
amount from another price. With settle=False nothing is left out.

The pack size. A line may be stated in packs ("4 box at 50,00") while its purchase order line is in pieces, with the pack size printed beside it
("1 BOX = 25 PCS"). With `pack_size` (the setting pack_size_conversion of aid/settings.py, which aid/runner.py passes to the reader it builds) the
request of a confirmation holds the field `pack_size` on each line, a value like the others (its text as printed, its source and whether it is hard
to read), and the paragraph that asks for it at the end of the instructions (after the line "<!-- pack size -->" of read_document.md, after the
paragraph for a scan where there is one). Without it the schema and the instructions are exactly what they were, so that no other request changes
and the prompt version stays v2; and a pack size that an answer gives to a request that did not ask for it is never kept. The text of each answer's
pack size is read by parse_pack of aid/readers/pack_size.py into its count, its pack and what it holds; a text that states none ("25", "doos") gives
the line no pack size of its own, and the settlement below then reads the rows of the PDF. The value is checked where it is cited, as every value
is: on a PDF with text against its lines, on the searchable copy of a scan by the proof above, where a pack size printed once for the whole document
stands on a line that holds no item code, as a price basis does. A pack size that is not proven, that the model marks as hard to read or that has no
source is kept, with the reason in words as its doubt (PackSize.doubt), so that it converts nothing and the buyer sees why. The pack sizes of the
whole document are then settled, after the price basis (settle_file of that module): the pack size of a line the answer gives none for is read from
the text rows, two sizes for one article and an amount that disagrees put a pack size in doubt, and, on the searchable copy of a scan, a pack size
that no field of the answer gave and that stands on a line only text recognition read is in doubt too, since no second reading of the picture stands
behind it. With settle=False the pack sizes are the answer's as it was read, unsettled.

An answer that does not match the schema, or that holds no lines (every PO line would then read as missing), is sent back
once with what is wrong; a second unusable answer raises ReaderError (defined beside the client, which raises it for a
refused or cut-off answer), and the case goes to review as unreadable. A ReaderError carries the last answer, with the
tokens, seconds, cost and request id of every request of the read, and the number of requests. The reader also takes a
whole Document as the answer, as the tests' fake answers are: each value is then worked out again from its text, and a
value given without a text is kept. The answer that read_supplier_document returns names the system prompt of the request
it answers (LlmResponse.system), the instructions of a PDF with text or those of a scan, so that the audit record can name
the hash of the prompt the service was given: which of the two a request carries depends on the route.

Lines asked for once more (package P31, the setting reread_missing_lines of aid/settings.py, row 4.2 of the table of its design).
When a reading leaves out lines whose item codes stand on the document (aid/pipeline.py, "An incomplete reading"), read_missing_lines
asks the model once for those lines only. The request is the request of the document, with the same instructions, document and
schema, and its user text goes on with the item codes asked for, one on each line (reading_request with codes). What the model gives
is put after the lines of the reading, which is the text of an earlier answer, and the whole is read as one answer: each value of
the lines added is worked out from its text, checked against the text rows of the PDF or proven on the lines of the searchable copy,
and the price basis of each line is settled, exactly as for any reading, so that a value of those lines that cannot be proven is
uncertain and nothing is relaxed for them. A line whose id the reading holds already gets its count in brackets, as a repeat inside
one reading does. An answer with no lines is an answer (the model says that none of the codes stands on a line), is not sent back and
adds nothing; an answer that does not match the schema is sent back once as any answer is. Whether the lines added are the lines
asked for, and whether the codes are no longer left out, is for the pipeline to check, which uses the merged reading only then. With `pack_size`
the request also asks for the pack size of each line, as the request for the whole document does (see "The pack size" above), and the pack
sizes of the whole merged reading are settled together, as those of a whole answer are.

The system prompt is aid/readers/prompts/read_document.md, whose first line names its version. The user text below belongs
to the prompt as well. The Document's reader is "llm:<client name>:<prompt version>".

Recording the answers of a model on the made-up set, once per document (each answer is kept under the digest of its request):

    python3 -m aid.readers.supplier_llm --record aid/tests/fixtures/recorded --set aid/madeup/out --model "<model id>"
"""
import argparse
import difflib
import hashlib
import io
import logging
import re
import unicodedata
from dataclasses import replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Iterator, Literal, NamedTuple

from PIL import Image
from pydantic import BaseModel, Field, ValidationError, field_validator
from pydantic.json_schema import SkipJsonSchema

from aid.readers import ocr_text, price_basis
from aid.readers.llm_client import AnthropicClient, LlmClient, LlmRequest, LlmResponse, ReaderError, RecordedClient
from aid.readers.ocr_text import MIN_CONFIDENCE, OcrLine, OcrRecord, ocr_record
from aid.readers.pack_size import parse_pack
from aid.readers.pack_size import settle_file as settle_packs
from aid.readers.pdf_text import TextLine, extract_rows, find_source, line_boxes, page_count, render_page
from aid.schema import (DocLine, DocValue, Document, PackSize, SourceRef, make_strict, normalize_basis, normalize_currency, normalize_date,
                        normalize_number, normalize_unit)

Kind = Literal["confirmation", "cart"]
Language = Literal["nl", "de", "en"]

PROMPT = Path(__file__).resolve().parent / "prompts" / "read_document.md"
USER_TEXT = {
    "confirmation": "Read this order confirmation from a supplier into the schema.",
    "cart": "Read this page captured from a supplier's webshop cart into the schema. The date the page shows is its capture_date.",
}
RETRY = "Your previous answer did not match the schema: {error}. Answer again."
# What the user text goes on with when only some lines are asked for (reading_request with codes): one line "- <code>" for each code.
ONLY_THESE = ("This time give in `lines` only the lines of the document that hold one of these article codes, one entry for each such line, "
              "filled in as you fill in any line, and no other line:\n{codes}\n"
              "A code in this list that stands on no line of the document gets no entry. When the document numbers no lines, give each "
              "line the number it has among all the lines of the document, counted from the top. The header values and the language are "
              "not needed this time: give each header value as if the document did not show it, and the language as null.")
NO_LINES = "the document holds order lines and none were returned"
DECIMAL_COMMA = {"nl": True, "de": True, "en": False}

# The searchable copy of a scan (see "Checking the sources" above).
SCAN_MARKER = "<!-- scan -->"        # the line of the prompt file after which the paragraph for a scan stands
PACK_MARKER = "<!-- pack size -->"   # the line of the prompt file after which the paragraph for the pack size stands, the end of the file
PICTURE_DPI = 150                    # the pages of a scan are drawn at this resolution for the model, as the review page draws them
PICTURE_SIDE = 1754                  # a picture file is scaled down to this many pixels on its longer side (an A4 page at PICTURE_DPI)
LOOK_DPI = 400                       # the resolution of the second look at the box of a line
LOOK_PAD = (8.0, 3.0)                # points: the box of a line is read with this much more at its sides, and above and below
LOOK_SIDE = 800                      # pixels: the strip of a line is put on a white canvas at least this large; the engine enlarges a
                                     # picture whose shorter side is below 736 pixels, and a thin strip then grows very large and slow
SECOND_LOOKS = 40                    # the most lines of one document that are read again
SIMILAR = 0.9                        # how alike (0 to 1) a line must read to a quote for the second look at it, and for its proof
SEPARATORS = ".,-/:"                 # between two digits these keep one number or date whole ("27,90", "16-11-2026", "1/2")
_LOG = logging.getLogger(__name__)


# --- the reading schema ---
# The docstrings of these models are the descriptions the model sees in the schema.

class ReadValue(BaseModel):
    """One value: its text as printed, where it stands, and whether it is hard to read."""
    text: str | None                  # as printed; null when the document does not show the value
    source: SourceRef | None          # the page and line it stands on, with the text of that line
    uncertain: bool                   # printed but hard to read
    value: SkipJsonSchema[str | None] = Field(default=None, exclude=True)    # only in a whole Document given as the answer


class ReadLine(BaseModel):
    line_id: str
    item_code: ReadValue
    description: ReadValue
    quantity: ReadValue
    unit: ReadValue
    unit_price: ReadValue
    price_basis: ReadValue
    discount_pct: ReadValue
    net_price: ReadValue
    delivery_date: ReadValue
    # The pack size as printed (see "The pack size" above): in the schema only when the reader is asked for it (reading_schema), and an answer that
    # leaves it out prints none. Left out of a dump while it is the empty value, so that the answers of a reader that was not asked stay as they were.
    pack_size: ReadValue = Field(default_factory=lambda: _NOT_PRINTED.model_copy(), exclude_if=lambda value: value == _NOT_PRINTED)

    @field_validator("pack_size", mode="before")
    @classmethod
    def _null_is_not_printed(cls, value):
        """A route whose answer is not held to the strict schema (the free text of a chat) may give a null for the field: no pack size is printed."""
        return _NOT_PRINTED.model_copy() if value is None else value


_NOT_PRINTED = ReadValue(text=None, source=None, uncertain=False)      # the value of a field that the document does not show
LINE_VALUES = tuple(name for name in ReadLine.model_fields if name not in ("line_id", "pack_size"))      # the values of a line that a DocLine holds as such


class Reading(BaseModel):          # keys it does not know, such as those of a whole Document, are ignored
    """A supplier's document as printed: its language, its header values and its lines."""
    language: Language | None = None
    po_reference: ReadValue
    version_hint: ReadValue
    supplier: ReadValue
    document_date: ReadValue
    currency: ReadValue
    incoterm: ReadValue
    capture_date: ReadValue
    lines: list[ReadLine]


def reading_schema(pack_size: bool = False) -> dict:
    """The JSON schema of the model's answer: Reading made strict, as aid.schema.document_schema makes Document strict
    (every object closed, every property required, a value that is not printed written as null). It has no `value`, no
    `kind`, `source_file`, `pages` or `reader`. With `pack_size` each line also has the field `pack_size`, a value like the others; without it
    the schema is what it was before the pack size, so that every request of a reader that is not asked for it is byte for byte as it was.
    A new dict is returned at each call."""
    schema = Reading.model_json_schema()
    if not pack_size:
        del schema["$defs"]["ReadLine"]["properties"]["pack_size"]
    make_strict(schema)
    return schema


# --- the request ---

ORIENTATION_TAG = 0x0112                         # the EXIF tag that says how a picture is to be turned to stand upright

def reading_request(path: Path, kind: Kind = "confirmation", prompt_version: str = "v2", pictures: bool = True,
                    pack_size: bool = False, codes: list[str] | None = None) -> LlmRequest:
    """The request that asks the model to read the document at `path`: the prompt, the user text for `kind`, the reading
    schema and the document, a PDF or a PNG image. For a searchable copy of a scan (ocr_record(path) is not None) the document
    is its original, byte for byte where it can be sent so (_original_document), else its pages as PNG pictures, never the copy's
    bytes, and the prompt ends with the paragraph for a scan; but
    with pictures False, for a route that takes none, the copy is sent as the PDF it is, with the prompt of a PDF with text. With `pack_size`,
    for a confirmation, the schema has the field `pack_size` on each line and the prompt ends with the paragraph for the pack size (after the
    one for a scan, when there is one); a cart page is never asked for it. With `codes`, the item codes of the lines that a reading left out,
    the user text of a confirmation goes on with ONLY_THESE and one line "- <code>" for each code, the white space inside a code as single
    spaces; the instructions, the document and the schema are the same. The request of every other document is as it always was. Raises
    ValueError for an unknown kind or prompt version, for codes of a cart page, and for codes that name no item code, and ReaderError for a
    file that is neither a PDF nor a PNG, for a record that cannot be read, and for a copy whose original is not beside it."""
    path = Path(path)
    if kind not in USER_TEXT:
        raise ValueError(f"the LLM reader reads a confirmation or a cart page, not {kind!r}")
    user_text = USER_TEXT[kind]
    if codes is not None:
        if kind != "confirmation":
            raise ValueError("only the lines of a confirmation can be asked for by their item codes")
        if not (named := [code for code in (" ".join(code.split()) for code in codes) if code]):
            raise ValueError("no item code to ask for")
        listed = "\n".join(f"- {code}" for code in named)
        user_text = f"{user_text}\n\n{ONLY_THESE.format(codes=listed)}"
    suffix = path.suffix.lower()
    if suffix not in (".pdf", ".png"):
        raise ReaderError(f"{path.name}: the LLM reader takes a PDF or a PNG image")
    packs = pack_size and kind == "confirmation"
    record = _record(path) if suffix == ".pdf" else None
    if record is not None and pictures:
        return LlmRequest(system=_prompt(prompt_version, scan=True, pack=packs), user_text=user_text, schema=reading_schema(packs),
                          **_original_document(path, record))
    document = {"pdf": path.read_bytes()} if suffix == ".pdf" else {"images": [path.read_bytes()]}
    return LlmRequest(system=_prompt(prompt_version, pack=packs), user_text=user_text, schema=reading_schema(packs), **document)


def _prompt(version: str, scan: bool = False, pack: bool = False) -> str:
    """The system prompt of `version`, without the first line that names the version, without the paragraph for a scan, which follows the line
    SCAN_MARKER of the file, and without the paragraph for the pack size, which follows the line PACK_MARKER at its end: that is the prompt the
    recorded answers were made for. With `scan` the paragraph for a scan follows the prompt, and with `pack` the paragraph for the pack size
    follows that, each after a blank line."""
    first, _, prompt = PROMPT.read_text(encoding="utf-8").partition("\n")
    found = re.fullmatch(r"<!-- read_document (v\d+) -->", first.strip())
    if found is None or found[1] != version:
        raise ValueError(f"{PROMPT.name} holds prompt version {found[1] if found else 'unknown'}, not {version}")
    before, pack_marker, pack_paragraph = prompt.partition(PACK_MARKER)
    body, marker, paragraph = before.partition(SCAN_MARKER)
    if scan and not marker:
        raise ValueError(f"{PROMPT.name} holds no paragraph for a scan after the line {SCAN_MARKER}")
    if pack and not pack_marker:
        raise ValueError(f"{PROMPT.name} holds no paragraph for the pack size after the line {PACK_MARKER}")
    return "\n\n".join([body.strip(), *([paragraph.strip()] if scan else []), *([pack_paragraph.strip()] if pack else [])])


def _record(path: Path) -> OcrRecord | None:
    """The record of the text recognition kept beside a searchable copy, None for a PDF that is no copy; a record that cannot be
    read is a ReaderError, since the copy would otherwise pass for a PDF with a text layer that needs no confidence."""
    try:
        return ocr_record(path)
    except ValueError as error:
        raise ReaderError(f"{path.name}: the record of its text recognition cannot be read ({type(error).__name__})") from error


def _original(copy: Path, record: OcrRecord) -> Path:
    """The file the copy was made from, beside it: the file of the record's name, or else a file of the folder with the record's
    sha256 (a case may have renamed it). A file of that name with another sha256 is not the picture OCR read, and is no original.
    Raises ReaderError when there is none."""
    named = copy.parent / record.original
    kinds = (".pdf", *ocr_text.PICTURE_SUFFIXES)
    others = sorted(other for other in copy.parent.iterdir() if other not in (named, copy) and other.suffix.lower() in kinds)
    for candidate in [named, *others]:
        if candidate.is_file() and hashlib.sha256(candidate.read_bytes()).hexdigest() == record.sha256:
            return candidate
    raise ReaderError(f"{copy.name}: its original {record.original} is not beside it, so the pictures it was read from "
                      "cannot be sent")


def _original_document(copy: Path, record: OcrRecord) -> dict:
    """The document of the request for a searchable copy: its original, byte for byte, where it can be sent as it is (a PDF, which
    is the picture of the scan and holds none of the text OCR read, and a PNG that stands upright), so that the guard of the
    stand-in, which lets out a document only when it is a made-up file byte for byte (aid/readers/stand_in.py), lets out the
    original of a made-up scan as it would let out the scan itself; else (a JPEG or TIFF photo, or a PNG with an orientation tag
    that turns it) the original's picture turned upright as OCR read it (_pictures), which the guard refuses as it refuses any file
    it does not know. A copier's own text layer in an original PDF goes along with it: the check of section 6.4 of the design
    then holds the service's reading against the aid's own OCR, which is a reading apart from the copier's."""
    original = _original(copy, record)
    suffix = original.suffix.lower()
    if suffix == ".pdf":
        return {"pdf": original.read_bytes()}
    if suffix == ".png":
        try:
            with Image.open(original) as picture:
                upright = picture.getexif().get(ORIENTATION_TAG, 1) == 1
        except (OSError, ValueError) as error:
            raise ReaderError(f"{original.name}: the picture of the original cannot be read ({type(error).__name__})") from error
        if upright:
            return {"images": [original.read_bytes()]}
    return {"images": _pictures(copy, record)}


def _pictures(copy: Path, record: OcrRecord) -> list[bytes]:
    """The pages of the original of a searchable copy as PNG pictures: each page of a PDF drawn at PICTURE_DPI, and each picture of a
    picture file, turned upright as OCR read it, as a picture of its own of at most PICTURE_SIDE pixels on its longer side: one picture
    for a PNG or a JPEG file, and one for each frame of a TIFF file, in the order of the frames (_picture_frames and _load_picture of
    aid/readers/ocr_text.py, which the copy was made with: its page for each frame is the page of the request that the service reads, so
    that a line on a later page of a scanner's TIFF file is a line the service is shown, and not one the reading leaves out)."""
    original = _original(copy, record)
    try:
        if original.suffix.lower() == ".pdf":
            return [render_page(original, number, dpi=PICTURE_DPI) for number in range(1, page_count(original) + 1)]
        pictures = []
        for frame in range(ocr_text._picture_frames(original)):
            picture = ocr_text._load_picture(original, frame)
            picture.thumbnail((PICTURE_SIDE, PICTURE_SIDE))
            buffer = io.BytesIO()
            picture.save(buffer, format="PNG")
            pictures.append(buffer.getvalue())
    except (ValueError, OSError) as error:
        raise ReaderError(f"{original.name}: the pictures of the original cannot be made ({type(error).__name__})") from error
    if not pictures:                                                       # a file that is no picture (the record names it: it was one)
        raise ReaderError(f"{original.name}: the pictures of the original cannot be made (no picture in the file)")
    return pictures


# --- the reader ---

def read_supplier_document(path: Path, client: LlmClient, kind: Kind = "confirmation", prompt_version: str = "v2",
                           language: Language | None = None, settle: bool = True, pack_size: bool = False) -> tuple[Document, LlmResponse]:
    """Read the document at `path` with the model behind `client` into a Document of `kind`. Returns the Document and the
    answer; after a retry the answer counts the tokens, seconds and cost of both requests and has attempts=2, and it names the
    system prompt of the request (LlmResponse.system). Raises
    ReaderError when the model refuses, when its answer is cut off, or when the answer is unusable twice (it does not
    match the schema, or it holds no lines). `language` sets the number convention; without it the language the model
    reports does. The price basis of each line of a confirmation is then settled with the text rows of the PDF (see "The
    price basis" above), after which a line amount given as the net price is left out and the basis settled again (see "A line
    amount given as the net price" above); settle=False leaves the reading as the model gave it, which is what the bake-off and
    the necessity check score. With `pack_size`, for a confirmation, the model is also asked for the pack size of each line, each line is
    given the pack size it read (see "The pack size" above), and the pack sizes are settled after the price basis."""
    path = Path(path)
    packs = pack_size and kind == "confirmation"
    request = reading_request(path, kind, prompt_version, pictures=getattr(client, "takes_images", True), pack_size=packs)
    reading, response = _ask(client, request, path)
    document = _documented(path, reading, kind, prompt_version, language, settle, client.name, packs)
    return document, replace(response, system=request.system, saw_pictures=getattr(client, "takes_images", True))


def read_missing_lines(path: Path, client: LlmClient, answer: str, codes: list[str], kind: Kind = "confirmation",
                       prompt_version: str = "v2", language: Language | None = None, settle: bool = True,
                       pack_size: bool = False) -> tuple[Document, LlmResponse]:
    """Ask the model behind `client` once for the lines of the document at `path` whose item codes are `codes`, and add what it
    gives to the reading that `answer` is the text of (the LlmResponse.text of an earlier reading of the whole document, which left
    these lines out; see "Lines asked for once more" above). Returns the reading with the lines added after its own, read as one
    answer and settled as any reading is, and the response to the request for the lines, which names the system prompt it carried.
    The request is not sent when `answer` holds no usable reading, which is a ReaderError. An answer with no lines is no error: it
    adds nothing. An answer that does not match the schema is sent back once, and a second unusable answer is a ReaderError that
    carries the last answer, as in read_supplier_document. `language`, `settle` and `pack_size` are those of read_supplier_document: with
    `pack_size` the request also asks for the pack size of each line, as the request for the whole document does, and the pack sizes of
    the whole merged reading are settled together; the language the model reports is that of the reading that was given."""
    path = Path(path)
    packs = pack_size and kind == "confirmation"
    earlier, problem = _answer(answer)
    if earlier is None:
        raise ReaderError(f"{path.name}: the reading the lines are added to cannot be read: {problem}")
    request = reading_request(path, kind, prompt_version, pictures=getattr(client, "takes_images", True), pack_size=packs, codes=codes)
    asked, response = _ask(client, request, path, empty_ok=True)
    reading = earlier.model_copy(update={"lines": [*earlier.lines, *asked.lines]})
    document = _documented(path, reading, kind, prompt_version, language, settle, client.name, packs)
    return document, replace(response, system=request.system, saw_pictures=getattr(client, "takes_images", True))


def _ask(client: LlmClient, request: LlmRequest, path: Path, empty_ok: bool = False) -> tuple[Reading, LlmResponse]:
    """The answer of the model behind `client` to the request, as a Reading, and its response. An answer that does not match the
    schema, or that holds no lines unless `empty_ok`, is sent back once with what is wrong, and the response then counts the tokens,
    seconds and cost of both requests and has attempts=2; a second unusable answer raises ReaderError, which carries it."""
    response = client.complete(request)
    reading, problem = _answer(response.text, empty_ok)
    if problem is not None:
        retry = replace(request, user_text=f"{request.user_text}\n\n{RETRY.format(error=problem)}")
        try:
            second = client.complete(retry)
        except ReaderError as error:                # the retry refused or cut off: count both requests
            raise ReaderError(str(error), _together(response, error.response) if error.response else response, attempts=2) from error
        response = _together(response, second)
        reading, problem = _answer(second.text, empty_ok)
        if problem is not None:
            raise ReaderError(f"{path.name}: no usable answer in two attempts: {problem}", response, attempts=2)
    return reading, response


def _documented(path: Path, reading: Reading, kind: Kind, prompt_version: str, language: Language | None, settle: bool,
                client_name: str, pack_size: bool = False) -> Document:
    """The Document of a reading of the document at `path`: each value worked out from its text and checked against the text rows of
    the PDF, or proven on the lines of the searchable copy of a scan, and, for a confirmation unless `settle` is False, the price basis
    of each line settled with those rows, after which a line amount that the model gave as the net price is left out and the basis
    settled again (see "A line amount given as the net price" above). With `pack_size`, for a confirmation, each line is also given the
    pack size it read (_pack) and the pack sizes are settled after the price basis (settle_file of aid/readers/pack_size.py), over the whole
    reading. `client_name` names the reader."""
    pdf = path.suffix.lower() == ".pdf"
    rows = extract_rows(path) if pdf else []
    record = _record(path) if pdf else None
    proof = None if record is None else _ScanProof(path, record, [row.line for row in rows], _item_codes(reading))
    packs = pack_size and kind == "confirmation"
    document = _document(reading, kind, DECIMAL_COMMA.get(language or reading.language), [row.line for row in rows], proof, packs,
                         source_file=path.name, pages=page_count(path) if pdf else 1, reader=f"llm:{client_name}:{prompt_version}")
    if kind == "confirmation" and settle:
        settled = price_basis.settle(document, rows)
        without = _without_amounts(document, settled)       # a line amount the model gave as the net price is no price
        document = settled if without is document else price_basis.settle(without, rows)
        if packs:
            document = settle_packs(document, path)
    return document


def _answer(text: str, empty_ok: bool = False) -> tuple[Reading | None, str | None]:
    """The answer as a Reading, or None and what is wrong with it: it does not match the schema, or it holds no lines (unless `empty_ok`)."""
    try:
        reading = Reading.model_validate_json(text)
    except ValidationError as error:
        return None, _describe(error)
    return (reading, None) if reading.lines or empty_ok else (None, NO_LINES)


def _describe(error: ValidationError, most: int = 10) -> str:
    """The errors of a validation in one line: where each one is and what is wrong, the first `most` of them."""
    found = [f"{'.'.join(map(str, e['loc'])) or 'the answer'}: {e['msg']}" for e in error.errors(include_url=False)]
    return "; ".join(found[:most]) + (f"; and {len(found) - most} more" if len(found) > most else "")


def _together(first: LlmResponse, second: LlmResponse) -> LlmResponse:
    """The answer of a retry, with the tokens, seconds and cost of both requests."""
    cost = None if first.cost_eur is None or second.cost_eur is None else first.cost_eur + second.cost_eur
    return replace(second, input_tokens=first.input_tokens + second.input_tokens, output_tokens=first.output_tokens + second.output_tokens,
                   seconds=first.seconds + second.seconds, cost_eur=cost, attempts=2)


def _document(reading: Reading, kind: Kind, decimal_comma: bool | None, lines: list[TextLine], proof: "_ScanProof | None" = None,
              packs: bool = False, **facts) -> Document:
    """The Document of the answer: each value worked out from its text and checked against the text lines of the PDF (none for
    a scan or an image), or, for the searchable copy of a scan, proven by `proof` (see "Checking the sources" above). With `packs` each line is
    also given the pack size the answer gives for it (_pack). `facts` are the source_file, pages and reader of the Document."""
    header = {"document_date": _value("document_date", reading.document_date, decimal_comma, None, lines, proof)}
    document_date = _as_date(header["document_date"].value)
    header |= {name: _value(name, getattr(reading, name), decimal_comma, document_date, lines, proof)
               for name in ("po_reference", "version_hint", "supplier", "currency", "incoterm", "capture_date")}
    doc_lines = []
    for line_id, line in zip(_unique_ids([line.line_id for line in reading.lines]), reading.lines):
        code = _item_code(line)
        unit = line.unit.text.strip() if line.unit.text is not None and line.unit.text.strip() else None
        doc_lines.append(DocLine(line_id=line_id, **{
            name: _value(name, getattr(line, name), decimal_comma, document_date, lines, proof, True, code, unit)
            for name in LINE_VALUES}, pack=_pack(line.pack_size, decimal_comma, document_date, lines, proof, code) if packs else None))
    return Document(kind=kind, lines=doc_lines, **header, **facts)


def _item_code(line: ReadLine) -> str | None:
    """The text of a line's item code without the spaces around it, None when the line gives none."""
    return line.item_code.text.strip() if line.item_code.text is not None and line.item_code.text.strip() else None


def _item_codes(reading: Reading) -> list[str]:
    """The item code texts of every line of the answer."""
    return [code for code in map(_item_code, reading.lines) if code is not None]


def _without_amounts(document: Document, settled: Document) -> Document:
    """`document` with the net price left out on each line where it is the line's amount and no price (_net_is_the_amount), by
    the price basis that line has in `settled`, the same Document with its bases settled; `document` itself when it has no such
    line."""
    lines = [line.model_copy(update={"net_price": DocValue()}) if _net_is_the_amount(line, with_basis.price_basis) else line
             for line, with_basis in zip(document.lines, settled.lines)]
    if all(new is old for new, old in zip(lines, document.lines)):
        return document
    return document.model_copy(update={"lines": lines})


def _net_is_the_amount(line: DocLine, basis: DocValue) -> bool:
    """Whether the net price given for the line is the line's amount (see "A line amount given as the net price" in the module
    docstring): it is not the unit price less the discount, to half a cent, and it is the quantity times that price divided by
    `basis`, the line's settled price basis, to the cent. That price is tried as it is and rounded to two, three and four
    decimals. False for a line without a certain quantity and unit price, without a basis, or with a net price under 1.00, where
    two amounts are the same to the cent too easily."""
    quantity, unit, net, per = (_decimal(value.value) for value in (line.quantity, line.unit_price, line.net_price, basis))
    if quantity is None or unit is None or net is None or per is None or line.quantity.uncertain or line.unit_price.uncertain:
        return False
    if quantity <= 0 or per <= 0 or _cents(net) < 1:
        return False
    discount = _decimal(line.discount_pct.value) or Decimal(0)
    price = unit * (1 - abs(discount) / 100)                   # per the line's basis and not rounded, as comparison._net counts it
    if abs(net - price) <= Decimal("0.005"):                   # the net price itself, rounded as the supplier prints it
        return False
    rounded = {price.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP) for places in (2, 3, 4)}
    return any(_cents(quantity * tried / per) == _cents(net) for tried in {price, *rounded})


def _decimal(value: str | None) -> Decimal | None:
    """A value in normal form as a number; None for no value and for a text that is no number."""
    try:
        return Decimal(value) if value is not None else None
    except InvalidOperation:
        return None


def _cents(amount: Decimal) -> Decimal:
    """The amount rounded half up to the cent."""
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _unique_ids(printed: list[str]) -> list[str]:
    """The line ids of a reading, one for each line and no two the same, so that later steps, which look a line up by its id,
    find each line with its own values. An id is the text printed, without the spaces around it; a blank id is the line's
    place in the list, as the prompt numbers lines the document does not number. The first line with an id keeps it; a
    later line with the same id gets it with its count in brackets: the second "10" is "10 (2)", the third "10 (3)". An id
    printed on the document is never given to another line: a mark or a place that is printed elsewhere counts on. A
    reading without repeats keeps its ids as they are."""
    wanted = [given.strip() or str(number) for number, given in enumerate(printed, 1)]
    held = {given.strip() for given in printed if given.strip()}
    ids: list[str] = []
    for given, line_id in zip(printed, wanted):
        if line_id in ids or (not given.strip() and line_id in held):
            count = 2
            while f"{line_id} ({count})" in ids or f"{line_id} ({count})" in held:
                count += 1
            line_id = f"{line_id} ({count})"
        ids.append(line_id)
    return ids


def _value(field: str, read: ReadValue, decimal_comma: bool | None, document_date: date | None, lines: list[TextLine],
           proof: "_ScanProof | None" = None, row: bool = False, code: str | None = None, unit: str | None = None) -> DocValue:
    """The DocValue of one field (see the module docstring for when a value is uncertain). `proof` is that of the searchable copy of a
    scan, None for any other document; `row` says that the field is one of an item line, whose item code is `code` and whose unit, as the reading gives it, is `unit`."""
    if read.text is not None and read.text.strip():
        text, value = read.text, _normalise(field, read.text, decimal_comma, document_date)
    elif read.text is None and read.value is not None:          # a whole Document that gives the value alone
        text, value = None, read.value
    elif field == "price_basis" and read.uncertain:
        return DocValue(uncertain=True)                          # a basis the model saw and could not read: never assumed per one
    else:
        return DocValue()                                        # not on the document; a blank text is no value either
    source = read.source
    if proof is not None:                                        # a scan: a second look is of no use to a value that is uncertain already
        source, unproven = proof.check(field, text, source, row, code, look=not read.uncertain and value is not None, unit=unit)
    elif not lines:
        unproven = source is None
    elif field == "price_basis":                                 # price_basis.py settles a basis that is not where its source says
        unproven = source is None or not _stands_where_cited(text, source, lines)
    else:                                                        # a PDF with a text layer: the value must be found printed in it
        found = _proven_source(text, source, lines)
        unproven, source = found is None, found or source
    return DocValue(value=value, text=text, source=source, uncertain=read.uncertain or value is None or unproven)


def _proven_source(text: str | None, source: SourceRef | None, lines: list[TextLine]) -> SourceRef | None:
    """Where a value is printed on a PDF with text lines, or None when it is not found where its source says (see "Checking the
    sources" above): the source as the model gave it; else the line of that page that holds the text it quotes, with that
    line's number."""
    if text is None or source is None:
        return None
    if _stands_where_cited(text, source, lines):
        return source                                            # printed where the model cites it
    wanted, quote = _comparable(text), _squashed(source.text)
    if quote and wanted in _comparable(source.text):             # the quote holds the value: the quoted line is right, its number is not
        for line in lines:
            if line.page == source.page and quote in _squashed(line.text) and wanted in _comparable(line.text):
                return SourceRef(page=source.page, line=line.line, text=source.text)
    return None


def _pack(read: ReadValue, decimal_comma: bool | None, document_date: date | None, lines: list[TextLine], proof: "_ScanProof | None",
          code: str | None) -> PackSize | None:
    """The pack size of a line as the answer gives it (see "The pack size" above): the count, the pack and what it holds that aid.readers.pack_size
    reads from the text, with the text as printed and its source, and, when the value is not proven where it is cited, the reason in words as
    its doubt. None when the answer gives no text, or a text that states no pack size (a count alone, a pack alone, two sizes). The value is
    checked as any value of the line is: on a PDF with text against its lines, on the searchable copy of a scan by `proof`, with the item
    code `code` of the line."""
    if read.text is None or not read.text.strip() or (found := parse_pack(read.text)) is None:
        return None
    text = read.text.strip()
    value = _value("pack_size", read, decimal_comma, document_date, lines, proof, True, code)
    why = None
    if value.uncertain:
        if read.uncertain:
            why = f"the AI service marked the pack size {text!r} as hard to read"
        elif read.source is None:
            why = f"the AI service gave no source for the pack size {text!r}"
        elif proof is not None:
            why = (f"the pack size {text!r} was not proven on a line of the scan: no one line that text recognition read at a confidence of "
                   f"at least {MIN_CONFIDENCE:.2f} holds it and the item code of its line")
        else:
            why = f"the pack size {text!r} does not stand where the AI service says it was read (page {read.source.page}, line {read.source.line})"
    return PackSize(count=found[0], pack_unit=found[1], unit=found[2], text=text, source=value.source, doubt=why)


def _stands_where_cited(text: str | None, source: SourceRef, lines: list[TextLine]) -> bool:
    """Whether a value stands where its source says, on a PDF with text lines: the text the source quotes is on the page it
    names, and the value's text stands in the line it names or in that line joined with the line before and after it (see
    "Checking the sources" above). The first of the three ways _proven_source finds a value."""
    if text is None or find_source(lines, source.page, source.text) is None:
        return False
    page = {line.line: line.text for line in lines if line.page == source.page}
    if source.line not in page:
        return False
    window = " ".join(page[number] for number in (source.line - 1, source.line, source.line + 1) if number in page)
    return _comparable(text) in _comparable(window)


def _squashed(text: str) -> str:
    """The text as find_source of aid/readers/pdf_text.py compares it: composed letters, no white space, no case."""
    return "".join(unicodedata.normalize("NFC", text).split()).casefold()


def _comparable(text: str) -> str:
    """The text with runs of white space as one space, accented letters in one composed form and no space between a digit and a
    percent sign ("5 %" is "5%"); the case is kept. Every other space stays, so two numbers side by side ("1 5 %") never read as one."""
    return _DIGIT_SPACE_PERCENT.sub("%", " ".join(unicodedata.normalize("NFC", text).split()))


_DIGIT_SPACE_PERCENT = re.compile(r"(?<=\d) %")


def _normalise(field: str, text: str, decimal_comma: bool | None, document_date: date | None) -> str | None:
    if field in ("quantity", "unit_price", "net_price", "discount_pct"):
        return normalize_number(text, decimal_comma=decimal_comma)
    if field == "price_basis":
        return normalize_basis(text)
    if field == "unit":
        return normalize_unit(text)
    if field in ("delivery_date", "document_date", "capture_date"):
        return normalize_date(text, document_date)
    if field == "currency":
        return normalize_currency(text)
    return text.strip()                                          # item_code, description, po_reference, version_hint, supplier, incoterm


def _as_date(value: str | None) -> date | None:
    """The document's own date, against which a delivery week without a year is read."""
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:                                           # a range where a date was expected
        return None


# --- the proof of a value read from a scan ---

def _key(text: str) -> str:
    """The text as the proof of a scan compares it: letters in one composed form, and all white space left out but one space
    between two digits, so that two numbers side by side never run into one ("1 2" is not "12"). Text recognition drops spaces and
    adds them."""
    return _spaced(text)[0]


def _spaced(text: str, fold: bool = False) -> tuple[str, set[int]]:
    """The key of the text (see _key) and the places in it where white space stood: the index in the key of the first character after
    each run of white space. The key drops that white space, and with it the difference between "12,50/100" and "12,50 / 100": where
    the text sets a separator apart from a number by a space, the number does not run on across it (_number_before, _number_after).
    With `fold` the key is in lower case, folded part by part so that the places stay right where a letter folds to two."""
    key, gaps = "", set()
    for part in unicodedata.normalize("NFC", text).split():
        key += " " if key[-1:].isdecimal() and part[0].isdecimal() else ""
        gaps.add(len(key))
        key += part.casefold() if fold else part
    return key, gaps


def _stands_in(needle: str, line: str, fold: bool = False) -> bool:
    """Whether the needle stands in the line, white space aside (see _key) and, with `fold`, case aside. A number at either end of
    the needle is a whole number there, not the end of a longer one: "12" does not stand in "123" or "1,12", "27" not in "27,90",
    "11" not in "16-11-2026"; but a number that the line sets apart from a separator by white space is a number of its own: "100" stands in
    "12,50 / 100 st" and "2" in "Line 1: 2 pcs", not in "12,50/100 st" or "Line 1:2 pcs". A needle with no text in it stands nowhere. This
    is the match that finds a quote on the lines of a copy; the proof of a value asks more (_stands_whole)."""
    return next(_occurrences(needle, line, fold), None) is not None


def _occurrences(needle: str, line: str, fold: bool = False, whole: bool = False, unit: bool = False) -> Iterator[tuple[str, int, int, set[int]]]:
    """Each place where the needle stands in the line as _stands_in says, as the key of the line, the start and the end of the needle in it
    and the places of its white space (_spaced). With `whole`, a needle that holds a letter (a unit, an item code) must also stand as a whole
    token: no letter or digit right before or after it, unless white space stands between them in the line, so that "l" does not stand in
    "Filterelement", "KM-1001" not in "KM-1001A" and "st" in "6 st", where a needle of digits alone is held to the rule of a number only.
    With `unit` a digit may stand right before the needle, since the quantity sets its unit without a space ("6st")."""
    wanted = _key(needle).casefold() if fold else _key(needle)
    text, gaps = _spaced(line, fold)
    lettered = whole and any(char.isalpha() for char in wanted)
    at = text.find(wanted) if wanted else -1
    while at != -1:
        end = at + len(wanted)
        if (not (wanted[0].isdecimal() and _number_before(text, gaps, at))
                and not (wanted[-1].isdecimal() and _number_after(text, gaps, end))
                and not (lettered and not _apart(text, gaps, at, end, digit_before=unit))):
            yield text, at, end, gaps
        at = text.find(wanted, at + 1)


def _apart(text: str, gaps: set[int], at: int, end: int, digit_before: bool = False, digit_after: bool = False) -> bool:
    """Whether the span [at, end) of the key stands as a token of its own: white space or the end of the line or a mark that is no letter and no
    digit on each side. With `digit_before` (or `digit_after`) a digit right before (after) it is allowed, as the quantity of a unit stands."""
    before = at == 0 or at in gaps or not text[at - 1].isalnum() or (digit_before and text[at - 1].isdecimal())
    after = end == len(text) or end in gaps or not text[end].isalnum() or (digit_after and text[end].isdecimal())
    return before and after


def _stands_whole(needle: str, line: str, unit: bool = False) -> bool:
    """_stands_in for the proof of a value on a scan: a needle with a letter in it must also stand as a whole token (see _occurrences)."""
    return next(_occurrences(needle, line, whole=True, unit=unit), None) is not None


def _stands_next_to(number: str, unit: str, line: str) -> bool:
    """Whether the number stands on the line right before or right after the unit, with white space between them or not ("6 st", "6st",
    "st 6"), the unit as a whole token (_stands_whole) and the number as a number (_stands_in). The proof of a quantity asks this, so that
    the 10 of "10 micron" is not the quantity of a row that says "6 st"."""
    wanted = _key(unit)
    if not wanted:
        return False
    for text, at, end, gaps in _occurrences(number, line):
        if text.startswith(wanted, end) and _apart(text, gaps, end, end + len(wanted), digit_before=True):
            return True
        if text.endswith(wanted, 0, at) and _apart(text, gaps, at - len(wanted), at, digit_after=True):
            return True
    return False


_DAY_OR_WEEK = re.compile(r"\d+[-./]\d+[-./]\d+|\d{4}[-/ ]?W\d{1,2}|(?:week|wk|kw|cw)\b[\s.:-]*\d{1,2}(?:\s*[-/]\s*\d{4})?|(?:kw|wk|cw)\d{1,2}(?:/\d{4})?"
                          r"|\d{1,2}(?:\.|\s|-)*[^\W\d_]{3,9}\.?[\s-]*\d{4}", re.IGNORECASE)


def _another_day(text: str, line: str) -> bool:
    """Whether the line prints a day or a week besides `text`, a delivery date, that is another one. A day in a week that the line prints as well is
    the same one; a week without its year is one of the year of the day beside it."""
    def days(said: str, near: date | None) -> tuple[date, date] | None:
        read = normalize_date(said.strip(), near)
        if read is None:
            return None
        first, _, last = read.partition("/")
        if "W" in read:
            monday = date.fromisocalendar(int(read[:4]), int(read[-2:]), 1)
            return monday, monday + timedelta(days=6)
        return date.fromisoformat(first), date.fromisoformat(last or first)

    rest = " | ".join(line.split(text)) if text in line else line
    others = [found[0] for found in _DAY_OR_WEEK.finditer(rest)]
    years = [found[0] for one in (text, *others) if (found := days(one, None))]
    near = years[0] if years else date.today()
    own = days(text, near)
    return any(found is not None and (own is None or found[0] > own[1] or found[1] < own[0]) for found in (days(one, near) for one in others))


def _number_before(text: str, gaps: set[int], at: int) -> bool:
    """Whether a number runs on into position `at` from the left: a digit stands before it, or a separator that follows a digit, with no
    white space between them in the line (`gaps`, see _spaced). White space right before `at` ends the number."""
    if at < 1 or at in gaps:
        return False
    return text[at - 1].isdecimal() or (text[at - 1] in SEPARATORS and at >= 2 and text[at - 2].isdecimal() and at - 1 not in gaps)


def _number_after(text: str, gaps: set[int], end: int) -> bool:
    """Whether a number runs on from position `end` to the right: a digit stands there, or a separator before a digit, with no white
    space between them in the line (`gaps`, see _spaced). White space right at `end` ends the number."""
    if end >= len(text) or end in gaps:
        return False
    return text[end].isdecimal() or (text[end] in SEPARATORS and end + 1 < len(text) and text[end + 1].isdecimal() and end + 1 not in gaps)


def _alike(wanted: str, text: str) -> float:
    """How alike two texts read, from 0 to 1, as keys without case: `wanted` is already one."""
    return difflib.SequenceMatcher(None, wanted, _key(text).casefold(), autojunk=False).ratio()


class _Look(NamedTuple):
    """A row of a second reading of the box of a line: its text, as the copy writes a line, and the lowest score of its boxes."""
    text: str
    confidence: float


class _ScanProof:
    """The proof of the values of one reading of a searchable copy (see "Checking the sources" above): the lines of the copy, the
    record of its text recognition, the item codes of the reading, and the second looks taken so far, which are kept so that each
    line is read again once."""

    def __init__(self, copy: Path, record: OcrRecord, lines: list[TextLine], codes: list[str]):
        self.copy, self.lines, self.codes = copy, lines, codes
        self.ocr: dict[tuple[int, int], OcrLine] = {(one.page, one.line): one for one in record.lines}
        self._found: dict[str, list[TextLine]] = {}
        self._closest: dict[str, TextLine | None] = {}
        self._looks: dict[tuple[int, int], list[_Look]] = {}
        self._page: tuple[int, Image.Image] | None = None
        self._sizes: dict[int, tuple[float, float]] | None = None
        self._taken = 0

    def check(self, field: str, text: str | None, source: SourceRef | None, row: bool, code: str | None,
              look: bool, unit: str | None = None) -> tuple[SourceRef | None, bool]:
        """The source a value is given, and whether it is unproven. The quote of its source must find exactly one line of the copy,
        on whichever page; the value is then given that page and line and that line's text, and is proven when its text stands on
        that line itself, the line was read at MIN_CONFIDENCE or more (a line the record does not list is exact text) and, for a
        value of an item line (`row`, its item code `code`), the line holds that code too. A price basis and a pack size may also
        stand on a line that holds no item code of any line, a title or a sentence; a line without a code of its own has no other
        value proven. A quote that finds more than one line leaves the source as it was and the value unproven; one that finds
        none does too, unless the second look proves it. With `look`, a value not proven, whose quote found one line or none, gets
        one second look (see _second). `unit` is the unit the reading gives for the row, which the proof of a quantity holds it against
        (see _proves)."""
        if source is None:
            return None, True
        found = self._lines_of(source.text)
        if len(found) > 1:
            return source, True
        line = found[0] if found else self._alike_line(source.text)
        where = SourceRef(page=line.page, line=line.line, text=line.text) if found else source
        if text is None:
            return where, True
        if found and self._proves(field, text, row, code, line.text, self._confidence(line), unit):
            return where, False
        if look and line is not None and (line.page, line.line) in self.ocr:
            seen = self._second(line, source.text, field, text, row, code, unit)
            if seen is not None:
                return SourceRef(page=line.page, line=line.line, text=seen), False
        return where, True

    def _lines_of(self, quote: str) -> list[TextLine]:
        """The lines of the copy, on every page, that hold the quote."""
        if quote not in self._found:
            self._found[quote] = [line for line in self.lines if _stands_in(quote, line.text, fold=True)]
        return self._found[quote]

    def _alike_line(self, quote: str) -> TextLine | None:
        """The OCR line of the copy that reads most like a quote that no line holds, when it is at least SIMILAR as alike and more
        alike than every other; else None."""
        if quote not in self._closest:
            wanted = _key(quote).casefold()
            ranked = sorted(((_alike(wanted, line.text), line.page, line.line) for line in self.lines
                             if (line.page, line.line) in self.ocr), reverse=True) if wanted else []
            best = ranked[0] if ranked and ranked[0][0] >= SIMILAR and (len(ranked) == 1 or ranked[0][0] > ranked[1][0]) else None
            self._closest[quote] = next((line for line in self.lines if best and (line.page, line.line) == best[1:]), None)
        return self._closest[quote]

    def _confidence(self, line: TextLine) -> float:
        """The confidence OCR read the line at; 1 for a line of a text layer, which is exact."""
        return self.ocr[line.page, line.line].confidence if (line.page, line.line) in self.ocr else 1.0

    def _proves(self, field: str, text: str, row: bool, code: str | None, on_line: str, confidence: float, unit: str | None = None) -> bool:
        """Whether the value's text stands on the line, which was read at `confidence`, with the item code of its row where the
        value is one of an item line. A value with a letter in it (a unit, an item code, a basis) must stand as a whole token, so that
        the unit "l" is not proven by "Filterelement" nor the code KM-1001 by KM-1001A (_stands_whole; a description is free text and
        is held to the plain match). A quantity must stand next to the unit the reading gives for the row, before or after it, with
        white space or without, when that unit stands on the line as a whole token (_stands_next_to), so that the 10 of "10 micron" is
        not the quantity of a row that says "6 st"; when the unit does not stand on the line, the quantity is held to the match of any
        other number. A delivery date is not proven on a row that prints another day (_another_day): the day asked for beside the day
        confirmed. This is the proof of a scan only: a PDF with text is proven as it was (_proven_source)."""
        if confidence < MIN_CONFIDENCE:
            return False
        if not (_stands_in(text, on_line) if field == "description" else _stands_whole(text, on_line, unit=field == "unit")):
            return False
        if field == "quantity" and unit and _stands_whole(unit, on_line, unit=True) and not _stands_next_to(text, unit, on_line):
            return False
        if field == "delivery_date" and row and _another_day(text, on_line):
            return False
        if not row or (code is not None and _stands_whole(code, on_line)):
            return True
        return field in ("price_basis", "pack_size") and not any(_stands_in(other, on_line) for other in self.codes)

    def _second(self, line: TextLine, quote: str, field: str, text: str, row: bool, code: str | None, unit: str | None = None) -> str | None:
        """The text of the row of the second look at the line that proves the value, or None. The row must read at least SIMILAR
        like the quote, so that it is the row the model quoted and not a neighbour that came into the box, and prove the value as
        the first reading would have."""
        wanted = _key(quote).casefold()
        for seen in self._look(line):
            if _alike(wanted, seen.text) >= SIMILAR and self._proves(field, text, row, code, seen.text, seen.confidence, unit):
                return seen.text
        return None

    def _look(self, line: TextLine) -> list[_Look]:
        """The rows of the second look at the line, taken once for each line and for at most SECOND_LOOKS lines of the document. A
        look that fails reads nothing: it is one more chance to prove a value, never a reason for the reading to fail."""
        key = (line.page, line.line)
        if key not in self._looks:
            if self._taken >= SECOND_LOOKS:
                return []
            self._taken += 1
            try:
                self._looks[key] = self._read_again(self.ocr[key])
            except Exception as error:
                _LOG.warning("the second look at line %s of page %s of %s could not be taken: %s",
                             line.line, line.page, self.copy.name, type(error).__name__)
                self._looks[key] = []
        return self._looks[key]

    def _read_again(self, line: OcrLine) -> list[_Look]:
        """The box of the line read once more: the page of the copy drawn at LOOK_DPI, the box cut out with a margin, put on a white
        canvas (LOOK_SIDE), read by the engine, and the boxes it found put back on the page and made into rows, as the copy makes
        its lines."""
        if self._page is None or self._page[0] != line.page:
            self._page = (line.page, ocr_text._render(self.copy, line.page - 1, LOOK_DPI))
        if self._sizes is None:
            self._sizes = line_boxes(self.copy).pages
        picture, (width, height) = self._page[1], self._sizes[line.page]
        scale = picture.width / width
        x0, top, x1, bottom = line.box
        left, upper = max(int((x0 - LOOK_PAD[0]) * scale), 0), max(int((top - LOOK_PAD[1]) * scale), 0)
        right = min(int((x1 + LOOK_PAD[0]) * scale) + 1, picture.width)
        lower = min(int((bottom + LOOK_PAD[1]) * scale) + 1, picture.height)
        if right <= left or lower <= upper:
            return []
        strip = picture.crop((left, upper, right, lower))
        canvas = Image.new("RGB", (max(strip.width + 80, LOOK_SIDE), max(strip.height + 80, LOOK_SIDE)), "white")
        shift = ((canvas.width - strip.width) // 2, (canvas.height - strip.height) // 2)
        canvas.paste(strip, shift)
        segments = [ocr_text.Segment(tuple(((left + x - shift[0]) / scale, (upper + y - shift[1]) / scale) for x, y in found.corners),
                                     ocr_text._writable(found.text), found.score)
                    for found in ocr_text._engine().read(canvas).segments]
        rows = ocr_text._rows([one for one in segments if one.text], width, height)
        return [_Look(" ".join(item.segment.text for item in one.items), min(item.segment.score for item in one.items))
                for one in rows]


# --- recording a model's answers ---

def documents_to_record(folder: Path) -> list[tuple[Path, Kind]]:
    """The documents the --record command reads in a folder laid out as aid/madeup/out: each *_conf.pdf as a confirmation and
    each *.png as a cart page."""
    folder = Path(folder)
    return [(path, "confirmation") for path in sorted(folder.glob("*_conf.pdf"))] + [(path, "cart") for path in sorted(folder.glob("*.png"))]


def main(argv: list[str] | None = None) -> int:
    """python3 -m aid.readers.supplier_llm --record <folder> --set <folder> --model <model> [--effort low|medium|high]: read each
    document of the set once through RecordedClient(folder, live=AnthropicClient(model)). An answer already recorded is
    replayed, not asked again. Prints one line per document, never its content."""
    parser = argparse.ArgumentParser(description="Record a model's answers on the made-up set, once per document.")
    parser.add_argument("--record", type=Path, required=True, help="folder of the recorded answers, e.g. aid/tests/fixtures/recorded")
    parser.add_argument("--set", type=Path, default=Path("aid/madeup/out"), help="folder of the made-up documents")
    parser.add_argument("--model", required=True, metavar="<model id>", help="the id of the model, as the AI service names it")
    parser.add_argument("--effort", default="medium", choices=["low", "medium", "high"], help="the model's effort (default medium)")
    args = parser.parse_args(argv)
    client = RecordedClient(args.record, live=AnthropicClient(args.model, effort=args.effort))
    failed = 0
    for path, kind in documents_to_record(args.set):
        try:
            doc, response = read_supplier_document(path, client, kind=kind)
        except ReaderError as error:
            failed += 1
            used = error.response
            print(f"{path.name}: not read after {error.attempts} attempt(s): {error}" + (
                f" (model {used.model}, {used.input_tokens} + {used.output_tokens} tokens, {used.seconds:.1f} s, request {used.request_id})"
                if used else ""))
            continue
        print(f"{path.name}: {len(doc.lines)} lines, {response.attempts} attempt(s), model {response.model}, "
              f"{response.input_tokens} + {response.output_tokens} tokens, {response.seconds:.1f} s")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
