"""The pack size of each line of a supplier's order confirmation, and the conversion of a line stated in packs to the unit of its
purchase order line (the setting pack_size_conversion of aid/settings.py).

A supplier may state a line in packs while the purchase order states it in pieces: "4 box at 50,00" against "100 st at 2,00", with the
pack size printed beside it, "1 BOX = 25 PCS". The comparison (aid/comparison.py) compares a price and a quantity only when both lines
state the same unit, and has no place for a conversion that a document states, so the conversion is made before it, as the price basis is
settled before it (aid/readers/price_basis.py): a line that converts is given to the comparison in the order's unit, and the comparison
then compares pieces with pieces, as for a line stated in pieces. Nothing here rounds: a conversion that would need a rounded price is
not made, so that no rounding can turn a different price into the same one.

The forms. parse_pack(text) reads the pack size that a text states as (count, pack unit, unit) in normal form: the count a whole number
above zero ("25"), the pack unit "box" or "pack" (PACK_UNITS: box, doos, karton, carton are a "box"; pack, pak, Packung, VE are a
"pack"; the words of the plural and a few abbreviations too), and the unit as aid.schema.normalize_unit gives it for a word for pieces
(st, stuk, stuks, pc, pcs, piece, Stk, Stück, ea: "pc"). "x" is no unit. A pack size has one of these forms, the words in any case, with
or without spaces around "=" and "/":
- the pack, a word that joins it to the count, the count and a word for pieces: "1 BOX = 25 PCS", "doos à 25 st", "box of 25 pcs",
  "Karton mit 24 Stück", "Verpackungseinheit: 25 Stück" (the joining words: à, a, van, von, of, met, mit, with, zu, "=" and ":"), or with
  nothing between the pack and the count, "VE 25 Stk", "Doos 25 st";
- the count, a word for pieces and the pack: "25 st/doos", "25 pcs per box", "25 Stück pro Karton" (joined by "/", per, pro, je or "=");
- a sentence about the packing, with the pack named after it ("Verpakt per doos van 25 st") or not ("Verpakt per 25 st", the pack of
  which is then a "pack"; the words that begin it: verpakt, verpackt, packed, packaged).
A text gives no pack size, None, when it states none, two different ones, a count that is no whole number of pieces above zero (more than
nine digits is none), a unit that is no word for pieces ("1 BOX = 25 M"), a pack that is no box or pack ("1 ROL = 25 st", "dozen à 12
st"), or a price basis ("Prijs per 25 st": no pack word, and no lead word such as "verpakt"). A whole number before the pack word makes
some forms say something else, and they give none: "2 BOX = 50 PCS" and "4 doos = 100 st" are about several packs, and "4 doos 100 st"
is a quantity in packs and a total in pieces; only "1" is no such number. A pack word after an apostrophe is none ("we've 25 st").

Where a line's pack size comes from. settle(doc, rows) gives each line of a confirmation its PackSize (aid.schema), in this order:
1. the line's own field, DocLine.pack, as the reader gave it (the reader of aid/readers/supplier_llm.py, asked for the pack size, gives each
   line the pack size the model read from the picture or the text, with the page and line it quoted);
2. the text rows its own values stand on (the rows of rows where the quotes of its item code, quantity, unit price and net price are
   found, as price_basis finds the rows of a line), searched for the forms above: the Verpakking column of a table, the description;
3. its description, as the reader read it, when the description has a source and is not marked uncertain and the text of the pack size
   stands on a row beside that source (its own, or the row before or after it, since a description wraps);
4. a title or a sentence of the document, for each line stated in that pack unit: a row that is no row of a line and does not stand
   between the first and the last row of the lines of its page (the rest of a wrapped description or a note between two lines says
   nothing for the whole document; a row above the table or below it does). A sentence that gives a "pack" (the pack not named) counts for
   lines stated in a "pack" (pak, VE), never for lines in boxes.
The pack size keeps the text as printed and the page and the text line it is printed on as its source. Without text rows (a picture file,
or a scan that has no searchable copy) nothing is read from a row or a description.

The searchable copy of a scan (settle's ocr_lines). The text rows of a copy are the lines that text recognition read, which the record beside
the copy lists (OcrRecord of aid/readers/ocr_text.py). A pack size that the reader's field gave counts as one of a document with text: the reader
proved it against those lines and the picture (the proof of a scan in aid/readers/supplier_llm.py). A pack size that no field gave and that stands
on one of those lines (found in the row of the line's values, in its description or in a sentence) was read by text recognition alone: no second
reading of the picture stands behind it, and a count misread as another one could turn a price that differs into one that matches. It is in
doubt, and says so. A line the record does not list is exact text of the page (a head that stayed as text), and counts as in any PDF.

The proof. A pack size is proven where it is printed: one found by settle is read from a text row of the document, so it stands there; the
pack size of the reader's field counts only when it reads as its text (the same count, pack unit and unit), has a source, the document
has text rows, and its text stands on the row its source names or the row before or after it (case and white space aside, as find_source
compares). Otherwise the pack size is in doubt: PackSize.doubt says why, in words.

When a pack size is in doubt, and then no line converts by it:
- the line prints two different pack sizes for the same pack unit (two rows of it, or its row and its description, or the reader's field
  and its row); the size of another kind of pack on the same line (a box of 25 and a pack of 5) is no doubt, and the line takes the size
  of the pack unit it is stated in, else the first it prints;
- two lines of one article (the same item code, not marked uncertain) state different pack sizes for the same pack unit: each of them is
  in doubt and names both sizes; the same size twice is none, and nor are two kinds of pack for one article;
- the line and a title or sentence of the document state different pack sizes for its pack unit: the line, and every line that takes the
  sentence's size, is in doubt; two sentences that disagree put every line that would take one in doubt;
- the line prints an amount that disagrees with its quantity times its price in packs, so that the quantity may be a number of pieces under
  a pack unit. The line's amount is a money word (an amount with two decimals, as price_basis reads one) right of its price on its row,
  not a percentage, not a day, and not its quantity or discount; the expected amount is its net price (its net price, else its unit price
  less its discount) times its quantity, divided by its price basis when that is certain, rounded half up to the cent. A line whose row
  prints such a word that none of them is the expected amount is in doubt; a line that prints no amount, or whose quantity, price,
  discount or price basis is uncertain, has nothing to check. Only a line stated in its pack unit is checked.
- the pack size stands on a line of a searchable copy that only text recognition read and no field of the reader gave it (above).
A pack size that was in doubt before is left as it is, so that a settled Document settles to itself. settle gives a new Document and never
changes the one it is given; a Document of another kind than a confirmation is returned as it is. settle_file(doc, path) is settle with the rows
of the PDF at path (none for a picture file) and, for a searchable copy, the lines its record lists: the call of the reader and of the pipeline.

The conversion. convert(po_line, line, places) gives the line in the unit of the order's line, or None. It converts only when all of these
hold, and returns None, so that the line goes to the comparison as it is and its units stay a point for the buyer, as without the
conversion, otherwise:
- the line has a pack size, which is not in doubt, whose count is a whole number above zero, and whose unit and the order's unit are
  both units of pieces ("pc" as normalize_unit gives it: the order is stated in pieces), and the line's unit is certain and is the pack
  unit of the pack size (a line in "doos" for a pack size of a "box"; not a line already in pieces, nor in another kind of pack);
- the quantity times the count is a whole number of pieces (4,5 boxes of 25 are not; 0,5 box of 24 is 12);
- no price of the line is stated per piece: no text of its price basis, unit price or net price names a word for pieces ("per st", "/ st",
  "per 100 stuks"), since a price per piece under a quantity in boxes would be divided by the count a second time;
- the price basis of the line, when it states one, is a number above zero: a line with the basis "0", a negative one or a text that is no
  number stays as it was read (the frozen comparison divides by the basis, and would raise for 0 once the unit no longer kept the line out
  of the price comparison);
- each price the line states, its unit price and its net price, divided by the count, is exact at `places` decimals, the precision at which
  the comparison reads the order's price (the decimals the order prints, at least two): nothing is rounded, ever, so 50,00 for a box of 3
  is no price per piece, and 1,00 for a box of 8 is 0,125, a price at three decimals and none at two. A line that states no price
  converts its quantity and its unit only.
How the converted line looks. It is the line as it is, a new DocLine, but for its quantity, its unit, its unit price and its net price
(each only when it has a value): the quantity is the quantity times the count, a whole number ("100"); the unit is the order's, as the
order's line states it ("pc"); a price is the price divided by the count, with at least the decimals it was printed with ("50.00" gives
"2.00"); the price basis, the discount, the other values and the pack size stay as they are, since a price for a number of boxes divided
by the count is the price for that number of pieces, and a discount is a percentage. Each converted value has the origin "pack"
(DocValue.origin), keeps the text and the source of the value as printed ("4", "doos", "50,00" on the row it stands on) and keeps its mark
when the reader marked it uncertain, so that the comparison leaves it to the buyer, as it leaves any value it cannot rely on. So the
printed values are not lost: the printed quantity is the converted quantity divided by the pack's count, the printed price the converted
price times it, the printed unit and the texts stand in the converted values, and the pipeline keeps the printed line beside the converted
one. The comparison then compares pieces with pieces: a converted price that differs from the order's is a flag with both prices, and one
that equals it is the same.

Why a line does not convert, and the lines the comparison reads in pieces. refusal(po_line, line, places) says in plain words why a line stated in
its pack unit, with a pack size, against an order line in pieces, does not convert (the pack size is in doubt, a price is stated per piece, the
quantity is missing or comes to no whole number of pieces, a price is no exact price per piece at the precision of the order); it is None for a
line that converts and for a line there is nothing to convert (no pack size, a line in pieces or in another kind of pack, an order that is not in
pieces). in_pieces(doc, match, po) is what the pipeline gives the comparison (aid/pipeline.py): after the lines are paired and before each pair
is compared, the line of each matched or split pair that convert gives a line for is that line, with the precision of the order's own price
(the decimals it prints, at least two, as the comparison reads it), and every other line is as it was; a merged pair and an uncertain pair are
never compared by value, and are left alone. Besides the new document it returns the notes the pipeline keeps in the case's step
05_pack_size.json: for each line converted its id, its order line's id, the precision, the printed line (with its pack size) and the converted
line, and for each line with a pack size that did not convert its id, its order line's id, the reason and the pack size.

Known limits. A pack size that a document prints only on a row under a line (a continuation row) is not the line's. A sentence about the
packing that does not name the pack counts for packs only, so a confirmation that states "Verpakt per 25 st" over lines in boxes is left to
the buyer. A price that is stated per piece, with no word that says so, under a quantity in boxes is found only by the line amount, when
the line prints one. The line amount is checked against the net price without rounding the net price first, as the comparison and
price_basis do, so a supplier that rounds each net price to the cent before it multiplies can put a pack size in doubt that is right: the
buyer then looks at the line. A pack size printed as "BOX = 25 PCS" right after another number of the same row (a price) is not read from
the row, since the number could be a quantity of packs ("2 BOX = 50 PCS"); the reader's own field, which holds the cell alone, has no such
limit.
"""
import re
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from fractions import Fraction
from math import floor
from pathlib import Path
from typing import NamedTuple

from aid.comparison import _AMOUNT, _decimals, _printed_price
from aid.matching import MatchResult, norm_code
from aid.readers.ocr_text import ocr_record
from aid.readers.pdf_text import TextRow, _squash, extract_rows
from aid.readers.price_basis import _span
from aid.schema import _NUMBER, _SPACES, DocLine, DocValue, Document, PackSize, SourceRef, normalize_number, normalize_unit

PIECE = "pc"                                        # the unit of pieces, as normalize_unit gives it
PACK_UNITS = {**dict.fromkeys(("box", "boxes", "doos", "karton", "kartons", "carton", "cartons", "ctn"), "box"),
              **dict.fromkeys(("pack", "packs", "pak", "pakken", "packung", "packungen", "ve", "vpe", "pck", "verpakking", "verpakkingseenheid",
                               "verpackung", "verpackungseinheit"), "pack")}
MAX_DIGITS = 9                                      # a count of more digits is no pack size
SANE_DIGITS = 60                                    # a number of more digits is left alone: no document prints one
_SHORT_DATE = re.compile(r"[0-9]{1,2}\.[0-9]{1,2}\.")       # a day without its year: "18.12."
_WHOLE = re.compile(r"[0-9]+(?:[.,][0-9]{3})*")             # a whole number, with thousands marks
_TOKEN = re.compile(r"[0-9]+(?:[.,][0-9]{3})*(?:[.,][0-9]+)?|[^\W\d_]+|\S")      # a number, a word of letters, or any other mark

_LEADS = frozenset({"verpakt", "verpackt", "packed", "packaged"})                  # the words that begin a sentence about the packing
_STRONG = frozenset({"à", "á", "a", "van", "von", "of", "met", "mit", "with", "zu"})   # joining words that say "this many in a pack"
_CONNECTORS = _STRONG | {"=", ":"}                  # the words and marks that may stand between the pack and the count
_PER = frozenset({"/", "per", "pro", "je", "="})    # the words and marks that may stand between a word for pieces and the pack
_AFTER_LEAD = frozenset({"per", "in", "à", "á", "a", "van", "of", "by", ":", "="})      # between a lead word and the count
_BEFORE_PACK = frozenset({"per", "in", "by"})       # between a lead word and the pack word it leads to

Place = tuple[int, int]                             # (page, line), as extract_lines numbers the lines


# --- the forms of a pack size ---

class _Token(NamedTuple):
    text: str
    start: int
    end: int

    @property
    def low(self) -> str:
        return self.text.casefold()

    @property
    def number(self) -> bool:
        """Whether the token is a number (digits 0 to 9, with thousands marks or decimals)."""
        return self.text[0] in "0123456789"

    @property
    def word(self) -> bool:
        return self.text[0].isalpha()


def pack_unit_of(unit: str | None) -> str | None:
    """The normal form of the pack unit that a unit names ("box" for box, doos, karton, carton; "pack" for pack, pak, Packung, VE: the
    words of PACK_UNITS, in any case and with a full stop behind them), or None for any other unit and for no unit: the unit of a line in
    pieces, in metres, or a pack that is neither a box nor a pack."""
    cleaned = normalize_unit(unit) if unit is not None else None
    return PACK_UNITS.get(cleaned) if cleaned is not None else None


def parse_pack(text: str) -> tuple[str, str, str] | None:
    """The pack size that `text` states, as (count, pack unit, unit) in normal form: ("25", "box", "pc") for "1 BOX = 25 PCS", "doos à 25 st"
    and "25 st/doos", ("25", "pack", "pc") for "VE 25 Stk" and "Verpakt per 25 st", ("25", "box", "pc") for "Verpakt per doos van 25 st".
    None when the text states no pack size, or states two different ones (the module docstring lists the forms and what gives none)."""
    sizes = {parts for parts, _ in _found_in(text)}
    return next(iter(sizes)) if len(sizes) == 1 else None


def _found_in(text: str) -> list[tuple[tuple[str, str, str], str]]:
    """Every pack size that a text states, in the order it stands: its parts and the text as printed, from the first word of the form to
    the last (a size stated twice the same way is found twice)."""
    text = unicodedata.normalize("NFC", text).translate(_SPACES)
    tokens = [_Token(found.group(), found.start(), found.end()) for found in _TOKEN.finditer(text)]
    sizes = []
    for index, token in enumerate(tokens):
        form = None
        if token.number:
            form = _count_first(tokens, index)
        elif token.word and token.low in _LEADS:
            form = _after_lead(tokens, index)
        elif token.word and token.low in PACK_UNITS:
            form = _pack_first(tokens, index)
        if form is not None:
            parts, first, last = form
            sizes.append((parts, text[tokens[first].start:tokens[last].end]))
    return sizes


def _pack_first(tokens: list[_Token], index: int) -> tuple[tuple[str, str, str], int, int] | None:
    """A pack size that begins at the pack word `tokens[index]`: the pack, a joining word or none, the count and a word for pieces
    ("doos à 25 st", "VE 25 Stk", "1 BOX = 25 PCS"); its parts and where it begins and ends, as indexes of tokens."""
    if index and tokens[index - 1].text == "'" and tokens[index - 1].end == tokens[index].start:
        return None                                                     # "we've 25 st": a contraction, no pack
    at = index + 1
    connector = tokens[at].low if at < len(tokens) and tokens[at].low in _CONNECTORS else None
    if connector is not None:
        at += 1
    if at + 1 >= len(tokens) or not tokens[at].number or not _is_piece(tokens[at + 1]) or (count := _count(tokens[at].text)) is None:
        return None
    before = tokens[index - 1] if index else None
    one = before is not None and before.number and before.text == "1"
    if before is not None and before.number and not one:
        if connector == "=":
            return None                                                 # "2 BOX = 50 PCS": several packs, not the size of one
        if connector in (None, ":") and _whole(before.text) is not None:
            return None                                                 # "4 doos 100 st": a quantity in packs, then a total
    first = index - 1 if one and connector == "=" else _lead_start(tokens, index)
    return (count, PACK_UNITS[tokens[index].low], PIECE), first, at + 1


def _count_first(tokens: list[_Token], index: int) -> tuple[tuple[str, str, str], int, int] | None:
    """A pack size that begins at the count `tokens[index]`: the count, a word for pieces, a joining word and the pack ("25 st/doos",
    "25 pcs per box", "25 st = 1 doos"); its parts and where it begins and ends, as indexes of tokens."""
    if index + 3 >= len(tokens) or not _is_piece(tokens[index + 1]) or tokens[index + 2].low not in _PER:
        return None
    count = _count(tokens[index].text)
    at = index + 3
    if at < len(tokens) and tokens[at].number and tokens[at].text == "1":
        at += 1                                                         # "25 st = 1 doos"
    if count is None or at >= len(tokens) or not tokens[at].word or tokens[at].low not in PACK_UNITS:
        return None
    return (count, PACK_UNITS[tokens[at].low], PIECE), index, at


def _after_lead(tokens: list[_Token], index: int) -> tuple[tuple[str, str, str], int, int] | None:
    """A pack size that begins at a lead word `tokens[index]`, the pack not named: "Verpakt per 25 st", a "pack"; its parts and where it
    begins and ends, as indexes of tokens."""
    at = index + 1
    if at < len(tokens) and tokens[at].low in _AFTER_LEAD:
        at += 1
    if at + 1 >= len(tokens) or not tokens[at].number or not _is_piece(tokens[at + 1]) or (count := _count(tokens[at].text)) is None:
        return None
    return (count, "pack", PIECE), index, at + 1


def _lead_start(tokens: list[_Token], index: int) -> int:
    """Where a pack size at the pack word `tokens[index]` begins when a sentence about the packing leads to it ("Verpakt per doos van 25
    st"), else the pack word itself."""
    if index >= 1 and tokens[index - 1].low in _LEADS:
        return index - 1
    if index >= 2 and tokens[index - 1].low in _BEFORE_PACK and tokens[index - 2].low in _LEADS:
        return index - 2
    return index


def _is_piece(token: _Token) -> bool:
    """Whether a token is a word for pieces, as normalize_unit reads one ("st", "stuks", "pcs", "Stk", "Stück", "ea"); "x" is none."""
    return token.word and normalize_unit(token.text) == PIECE


def _whole(text: str) -> int | None:
    """A whole number as a number, with a thousands mark ("1.000" is 1000); None for a number with decimals and for more than MAX_DIGITS
    digits."""
    if _WHOLE.fullmatch(text) is None:
        return None
    digits = text.replace(".", "").replace(",", "")
    return int(digits) if len(digits) <= MAX_DIGITS else None


def _count(text: str) -> str | None:
    """The count of a pack size in normal form: a whole number above zero ("25"); None for any other."""
    number = _whole(text)
    return str(number) if number is not None and number > 0 else None


def _names_pieces(text: str | None) -> bool:
    """Whether a text holds a word for pieces ("per st", "50,00 / stuk", "per 100 stuks")."""
    return text is not None and any(_is_piece(_Token(found.group(), found.start(), found.end())) for found in _TOKEN.finditer(text))


# --- the settlement ---

def settle(doc: Document, rows: list[TextRow], ocr_lines: Collection[Place] | None = None) -> Document:
    """The confirmation `doc` with the pack size of each line settled by the rules of the module docstring, as a new Document: the pack
    size from the line's own field, its text rows, its description, or a title or sentence of the document, each proven where it is
    printed, and in doubt (PackSize.doubt) where the document gives two sizes or the line's amount disagrees. `rows` are the text rows
    of its PDF (extract_rows), [] for a picture file or a scan without a searchable copy. `ocr_lines` are the (page, line) of the rows of a
    searchable copy that text recognition read (its record's lines), None for any other document: a pack size that no field of the reader gave and
    that stands on one of them is in doubt. A Document of another kind is returned as it is."""
    if doc.kind != "confirmation":
        return doc
    settled = doc.model_copy(deep=True)
    for line, size in zip(settled.lines, _Settling(settled, rows, frozenset(ocr_lines or ())).sizes()):
        if size is not None:
            line.pack = size
    return settled


def settle_file(doc: Document, path: Path) -> Document:
    """settle for the document read from the file at `path`: the text rows of the PDF (none for a picture file) and, when the PDF is a searchable
    copy of a scan (ocr_record of aid/readers/ocr_text.py), the lines its record lists. A document that is no confirmation is returned as it is.
    Raises ValueError for a record beside a copy that cannot be read, as ocr_record does."""
    if doc.kind != "confirmation":
        return doc
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        return settle(doc, [])
    record = ocr_record(path)
    return settle(doc, extract_rows(path), None if record is None else {(one.page, one.line) for one in record.lines})


@dataclass(frozen=True)
class _Printed:
    """A pack size as a document prints it: its parts, its text as printed and the text row it stands on."""
    parts: tuple[str, str, str]
    text: str
    source: SourceRef


@dataclass
class _Entry:
    """What settle has found for one line: its pack size, what puts it in doubt, whether the line states it itself (its field, its rows,
    its description) or takes it from a sentence of the document, and whether it was in doubt before (and is left as it is)."""
    size: PackSize | None = None
    reasons: list[str] = field(default_factory=list)
    own: bool = False
    done: bool = False


class _Settling:
    """One confirmation with the text rows of its PDF: where each line's values stand, and which rows speak for the whole document."""

    def __init__(self, doc: Document, rows: list[TextRow], ocr_lines: frozenset[Place] = frozenset()):
        self.lines = doc.lines
        self.rows = rows
        self.ocr_lines = ocr_lines                                     # the rows that only text recognition read, of a searchable copy
        self.at_place = {(row.line.page, row.line.line): row for row in rows}
        self.squashed = [_squash(row.line.text) for row in rows]       # each row's text as find_source compares it, once
        self.places = [self._places(line) for line in self.lines]
        self.document_rows = self._document_rows({place for places in self.places for place in places})

    def sizes(self) -> list[PackSize | None]:
        """The pack size of each line, in doubt where a rule of the module docstring says so."""
        entries = [self._entry(line, self._printed(n, line)) for n, line in enumerate(self.lines)]
        sentences = self._sentences()
        for n, entry in enumerate(entries):
            if entry.size is None:
                self._take(n, entry, sentences)
        self._by_recognition_alone(entries)
        self._against_the_sentences(entries, sentences)
        self._against_each_other(entries)
        for n, entry in enumerate(entries):
            if entry.size is not None and not entry.done and (reason := self._amount(self.lines[n], entry.size)) is not None:
                entry.reasons.append(reason)
        return [self._finished(entry) for entry in entries]

    # where a line stands

    def _places(self, line: DocLine) -> list[Place]:
        """The rows the values of a line stand on, as price_basis finds the rows of a line: the row of its item code, quantity, unit price
        and net price, where the quote of each is found."""
        found: list[Place] = []
        for value in (line.item_code, line.quantity, line.unit_price, line.net_price):
            place = self._found(value.source) if value.source is not None else None
            if place is not None and place not in found:
                found.append(place)
        return sorted(found)

    def _found(self, source: SourceRef) -> Place | None:
        """The row of the source's page that holds the text it quotes nearest the line it names, that line itself first and the upper of two
        rows as near; None without rows, and when no row holds the quote."""
        wanted = _squash(source.text)
        if not self.rows or not wanted:
            return None
        holding = [row.line.line for row, text in zip(self.rows, self.squashed) if row.line.page == source.page and wanted in text]
        if not holding:
            return None
        return source.page, min(holding, key=lambda number: (abs(number - source.line), number))

    def _document_rows(self, data: set[Place]) -> list[TextRow]:
        """The rows that speak for the whole document: no row of a line, and not between the first and the last row of the lines of its
        page. None when no row of any line is found, since the table cannot be told then."""
        if not data:
            return []
        span: dict[int, tuple[int, int]] = {}
        for page, number in data:
            low, high = span.get(page, (number, number))
            span[page] = (min(low, number), max(high, number))
        return [row for row in self.rows if (row.line.page, row.line.line) not in data
                and not (row.line.page in span and span[row.line.page][0] < row.line.line < span[row.line.page][1])]

    # what a line prints

    def _printed(self, n: int, line: DocLine) -> list[_Printed]:
        """The pack sizes a line prints, each different one once, in the order of its rows and then its description."""
        found: list[_Printed] = []
        for place in self.places[n]:
            found += self._on(self.at_place[place], _found_in(self.at_place[place].line.text))
        found += self._described(line)
        distinct: list[_Printed] = []
        for one in found:
            if all(one.parts != other.parts for other in distinct):
                distinct.append(one)
        return distinct

    def _described(self, line: DocLine) -> list[_Printed]:
        """The pack sizes in the description of a line that stand on a row beside the description's source (its row, or the one before
        or after it); none for a description the reader marked uncertain or gave no source, or without rows."""
        description = line.description
        text = description.value or description.text
        if not text or description.uncertain or description.source is None or not self.rows:
            return []
        source = description.source
        window = [row for shift in (-1, 0, 1) if (row := self.at_place.get((source.page, source.line + shift))) is not None]
        found = []
        for parts, printed in _found_in(text):
            row = next((row for row in window if _squash(printed) in _squash(row.line.text)), None)
            if row is not None:
                found.append(_Printed(parts, printed, _source(row)))
        return found

    @staticmethod
    def _on(row: TextRow, sizes: list[tuple[tuple[str, str, str], str]]) -> list[_Printed]:
        return [_Printed(parts, printed, _source(row)) for parts, printed in sizes]

    def _sentences(self) -> dict[str, list[_Printed]]:
        """The pack sizes that the rows for the whole document print, by pack unit, each different one once, in the order of the rows."""
        sentences: dict[str, list[_Printed]] = {}
        for row in self.document_rows:
            for one in self._on(row, _found_in(row.line.text)):
                known = sentences.setdefault(one.parts[1], [])
                if all(one.parts != other.parts for other in known):
                    known.append(one)
        return sentences

    # the pack size of a line

    def _entry(self, line: DocLine, printed: list[_Printed]) -> _Entry:
        """The pack size of a line from its own field, its rows or its description (module docstring, 1 to 3), with what puts it in doubt."""
        given = line.pack
        if given is not None and given.doubt is not None:
            return _Entry(size=given, own=True, done=True)
        entry = _Entry(own=True)
        if given is not None:
            entry.size = given.model_copy()
            if (why := self._unproven(given)) is not None:
                entry.reasons.append(why)
            others = [one for one in printed if one.parts[1] == pack_unit_of(given.pack_unit) and one.parts != _parts_of(given)]
            if others:
                entry.reasons.append(f"the line also states {others[0].text}, not {given.text}")
        elif printed:
            unit = _unit_of(line)
            first = next((one for one in printed if one.parts[1] == unit), printed[0])      # the size of the line's own pack unit first
            entry.size = PackSize(count=first.parts[0], pack_unit=first.parts[1], unit=first.parts[2], text=first.text, source=first.source)
            same = [one for one in printed if one.parts[1] == first.parts[1]]
            if len(same) > 1:
                entry.reasons.append(f"the line states two pack sizes for the {first.parts[1]}: {same[0].text} and {same[1].text}")
        else:
            entry.own = False
        return entry

    def _take(self, n: int, entry: _Entry, sentences: dict[str, list[_Printed]]) -> None:
        """Give a line that states no pack size the one a sentence of the document states for its pack unit (module docstring, 4)."""
        unit = _unit_of(self.lines[n])
        found = sentences.get(unit, []) if unit is not None else []
        if not found:
            return
        first = found[0]
        entry.size = PackSize(count=first.parts[0], pack_unit=first.parts[1], unit=first.parts[2], text=first.text, source=first.source)
        if len(found) > 1:
            entry.reasons.append(f"the document states two pack sizes for the {unit}: {_said(found[0])} and {_said(found[1])}")

    def _unproven(self, size: PackSize) -> str | None:
        """Why the pack size of the reader's field is not proven where it is printed, or None when it is."""
        if _parts_of(size) != parse_pack(size.text):
            return f"the pack size {size.count} {size.pack_unit} does not read as its text {size.text!r}"
        if size.source is None:
            return "the pack size has no source"
        if not self.rows:
            return "the document has no text to prove the pack size against"
        beside = (self.at_place.get((size.source.page, size.source.line + shift)) for shift in (-1, 0, 1))
        around = " ".join(row.line.text for row in beside if row is not None)
        if _squash(size.text) not in _squash(around):
            return f"the pack size text {size.text!r} does not stand on the line its source names (page {size.source.page}, line {size.source.line})"
        return None

    def _by_recognition_alone(self, entries: list[_Entry]) -> None:
        """On the searchable copy of a scan, a pack size that no field of the reader gave and that stands on a row that only text recognition
        read is in doubt (module docstring): the picture was not read for it by anyone else."""
        for n, entry in enumerate(entries):
            size = entry.size
            if size is None or entry.done or self.lines[n].pack is not None or size.source is None:
                continue
            if (size.source.page, size.source.line) in self.ocr_lines:
                entry.reasons.append(f"the pack size {size.text} stands on a line that only text recognition read (page {size.source.page}, "
                                     f"line {size.source.line}), and the AI service did not give it for this line")

    def _against_the_sentences(self, entries: list[_Entry], sentences: dict[str, list[_Printed]]) -> None:
        """A line that states a pack size other than the one a sentence of the document states for its pack unit is in doubt, and so is
        every line that takes the sentence's size."""
        for unit, found in sentences.items():
            if len(found) != 1:
                continue                                    # two sentences that disagree: the lines that take one are in doubt already
            sentence = found[0]
            against = [number for number, entry in enumerate(entries) if entry.own and entry.size is not None and not entry.done
                       and _unit_of(self.lines[number]) == unit == pack_unit_of(entry.size.pack_unit) and _parts_of(entry.size) != sentence.parts]
            for number in against:
                entries[number].reasons.append(f"the line states {entries[number].size.text} and the document states {_said(sentence)}")
            if not against:
                continue
            for entry in entries:
                if not entry.own and entry.size is not None and not entry.done and pack_unit_of(entry.size.pack_unit) == unit:
                    entry.reasons.append(f"the document states {_said(sentence)}, but line {self.lines[against[0]].line_id} states "
                                         f"{entries[against[0]].size.text}")

    def _against_each_other(self, entries: list[_Entry]) -> None:
        """Lines of one article that state different pack sizes for the same pack unit are in doubt, each naming both."""
        groups: dict[tuple[str, str], list[int]] = {}
        for n, entry in enumerate(entries):
            line = self.lines[n]
            code = norm_code(line.item_code.value) if not line.item_code.uncertain else None
            unit = _unit_of(line)
            if entry.size is None or entry.done or code is None or unit is None or unit != pack_unit_of(entry.size.pack_unit):
                continue
            groups.setdefault((code, unit), []).append(n)
        for numbers in groups.values():
            for n in numbers:
                other = next((m for m in numbers if _parts_of(entries[m].size) != _parts_of(entries[n].size)), None)
                if other is not None:
                    entries[n].reasons.append(f"two pack sizes for article {self.lines[n].item_code.value}: {entries[n].size.text} on line "
                                              f"{self.lines[n].line_id} and {entries[other].size.text} on line {self.lines[other].line_id}")

    @staticmethod
    def _finished(entry: _Entry) -> PackSize | None:
        """The pack size of a line with its doubt: the reasons joined, none repeated; as it was when it was in doubt before."""
        if entry.size is None or entry.done or not entry.reasons:
            return entry.size
        return entry.size.model_copy(update={"doubt": "; ".join(dict.fromkeys(entry.reasons))})

    # the amount of a line

    def _amount(self, line: DocLine, size: PackSize) -> str | None:
        """Why the line amount disagrees with the quantity times the price in packs, or None: the line is not stated in its pack unit, it
        prints no amount, a value it rests on is uncertain, or an amount it prints is the expected one."""
        price, basis, unit = _printed_price(line), line.price_basis, _unit_of(line)
        if unit is None or unit != pack_unit_of(size.pack_unit) or price.value is None or price.uncertain or not price.text or price.source is None:
            return None
        if line.quantity.uncertain or line.discount_pct.uncertain or line.net_price.uncertain or line.unit_price.uncertain or basis.uncertain:
            return None
        quantity, net = _decimal(line.quantity.value), _net(line)
        divisor = _decimal(basis.value) if basis.value is not None else Decimal(1)
        row = self.at_place.get(self._found(price.source) or (price.source.page, price.source.line))
        span = _span(row, price.text) if row is not None else None
        if span is None or quantity is None or net is None or divisor is None or divisor <= 0:
            return None
        money = self._money(row, span, line, price)
        if not money:
            return None
        expected = _cents(net * Fraction(quantity) / Fraction(divisor))
        if any(amount * 100 == expected for _, amount in money):
            return None
        return (f"the line amount {money[0][0]} is not the quantity {line.quantity.text or line.quantity.value} times the price {price.text} "
                f"(that is {_cents_text(expected)}), so the quantity or the price may not be per {size.pack_unit}")

    @staticmethod
    def _money(row: TextRow, span: tuple[float, float], line: DocLine, price: DocValue) -> list[tuple[str, Fraction]]:
        """The money of a line: each word right of the price on its row that holds an amount with two decimals written with the price's own
        decimal mark, as price_basis reads the money of a line; not a percentage, a day without its year, nor the line's quantity or
        discount. Each with the word as printed."""
        mark = _decimal_mark(price.text)
        quantity, discount = _decimal(line.quantity.value), _decimal(line.discount_pct.value)
        left_out = {Fraction(0) if discount is None else Fraction(abs(discount))} | ({Fraction(quantity)} if quantity is not None else set())
        right = [word for word in row.words if word.x0 >= span[1]]
        money = []
        for n, word in enumerate(right):
            if "%" in word.text or n + 1 < len(right) and right[n + 1].text.startswith("%") or _SHORT_DATE.fullmatch(word.text):
                continue
            amount = _AMOUNT.search(word.text)
            if amount is None or mark is not None and amount.group()[-3] != mark:
                continue
            value = _decimal(normalize_number(amount.group()))
            if value is not None and Fraction(value) not in left_out:
                money.append((word.text, Fraction(value)))
        return money


def _parts_of(size: PackSize) -> tuple[str, str, str]:
    """The count, pack unit and unit of a pack size, each in its normal form, for comparing one with another."""
    return size.count, pack_unit_of(size.pack_unit) or size.pack_unit, normalize_unit(size.unit) or size.unit


def _unit_of(line: DocLine) -> str | None:
    """The pack unit a line is stated in: that of its unit when it is certain, else None (a line in pieces has none)."""
    unit = line.unit
    return pack_unit_of(unit.value) if unit.value is not None and not unit.uncertain else None


def _source(row: TextRow) -> SourceRef:
    return SourceRef(page=row.line.page, line=row.line.line, text=row.line.text)


def _said(one: _Printed) -> str:
    """A pack size of a sentence as a doubt names it: its text and where it stands."""
    return f"{one.text} (page {one.source.page}, line {one.source.line})"


def _decimal(text: str | None) -> Decimal | None:
    """A number in normal form as a number; None for none, for a text that is no number and for a number too long to be a quantity or a
    price (a reader's error, which settlement leaves to the comparison)."""
    if text is None:
        return None
    try:
        value = Decimal(text)
    except ArithmeticError:
        return None
    exponent = value.as_tuple().exponent
    if not value.is_finite() or not isinstance(exponent, int) or abs(exponent) > SANE_DIGITS or len(value.as_tuple().digits) > SANE_DIGITS:
        return None
    return value


def _net(line: DocLine) -> Fraction | None:
    """The line's net price per its own price basis, as the comparison counts it (comparison._net, which raises for a text that is no
    number): its net price, else its unit price less its discount, worked out exactly; None when it states neither."""
    net, unit, discount = _decimal(line.net_price.value), _decimal(line.unit_price.value), _decimal(line.discount_pct.value)
    if net is not None:
        return Fraction(net)
    if unit is None:
        return None
    return Fraction(unit) * (1 - Fraction(abs(discount)) / 100) if discount is not None else Fraction(unit)


def _cents(amount: Fraction) -> int:
    """An amount of money in cents, rounded half up (half away from zero), as the comparison rounds a price."""
    cents = floor(abs(amount) * 100 + Fraction(1, 2))
    return -cents if amount < 0 else cents


def _cents_text(cents: int) -> str:
    """An amount in cents as a plain decimal string with two decimals: 500000 is "5000.00"."""
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def _decimal_mark(text: str) -> str | None:
    """The decimal mark of the number a price prints ("," in "50,00"); None when it prints no decimals."""
    number = _NUMBER.search(text.translate(_SPACES))
    return number["frac"][0] if number is not None and number["frac"] else None


# --- the conversion ---

def convert(po_line: DocLine, line: DocLine, places: int) -> DocLine | None:
    """The confirmation line `line`, stated in packs, as a line in the unit of the purchase order line `po_line`, or None when it does
    not convert (the module docstring lists when). `places` is the precision at which the comparison reads the order's price, the decimals
    the order prints and at least two; a price that is not exact at `places` decimals after the division by the pack size makes the line
    not convert, and nothing is ever rounded. Raises ValueError for a `places` that is no number of decimals of a price (below zero, or
    more than SANE_DIGITS). `line` is not changed."""
    done = _convert(po_line, line, places)
    return done if isinstance(done, DocLine) else None


def refusal(po_line: DocLine, line: DocLine, places: int) -> str | None:
    """Why `line`, stated in its pack unit with a pack size, does not convert to the unit of `po_line`, in plain words; None when it converts
    and when there is nothing to convert (no pack size, a line in pieces or in another kind of pack than its pack size's, an order line that is
    not in pieces). Raises ValueError for a `places` that convert refuses."""
    done = _convert(po_line, line, places)
    return done if isinstance(done, str) else None


def _convert(po_line: DocLine, line: DocLine, places: int) -> DocLine | str | None:
    """The converted line, or why the line does not convert (a text), or None when there is nothing to convert. A line whose price basis
    is stated and is no number above zero ("0", "-100", a text) is never converted: the frozen comparison divides by the price basis, and
    a line that the conversion brought into the price comparison with a basis of 0 would make it raise DivisionByZero and the whole case
    fail, where without the conversion the unit mismatch keeps the line out of that comparison. The line stays as it was read, with the
    reason, so that the unit mismatch leaves it to the buyer, as without the conversion."""
    if not 0 <= places <= SANE_DIGITS:
        raise ValueError(f"places is the number of decimals of a price, from 0 to {SANE_DIGITS}, not {places}")
    size = line.pack
    if size is None:
        return None
    order_unit = po_line.unit.value
    if normalize_unit(size.unit) != PIECE or order_unit is None or normalize_unit(order_unit) != PIECE:
        return None                                                     # the order is not in pieces, or the pack holds no pieces
    if _unit_of(line) is None or _unit_of(line) != pack_unit_of(size.pack_unit):
        return None                                                     # the line is not in the pack unit of its pack size
    if (count := _count(size.count)) is None:
        return f"the count of the pack size, {size.count!r}, is no whole number above zero"
    if size.doubt is not None:
        return f"the pack size is in doubt: {size.doubt}"
    if (named := next((value.text for value in (line.price_basis, line.unit_price, line.net_price) if _names_pieces(value.text)), None)) is not None:
        return f"a price of the line is stated per piece ({named!r}), so dividing it by the pack size would count the pack size twice"
    if (basis := line.price_basis.value) is not None and ((each := _decimal(basis)) is None or each <= 0):
        return (f"the price basis of the line, {basis!r}, is no number above zero, so its price is no price per a quantity that can be "
                "converted, and the line stays as it was read")
    quantity = _decimal(line.quantity.value)
    if quantity is None:
        return "the line states no quantity that can be converted"
    pieces = Fraction(quantity) * int(count)
    if pieces.denominator != 1:
        with localcontext() as precise:
            precise.prec = 4 * SANE_DIGITS
            shown = format(quantity * int(count), "f")
        return f"{format(quantity, 'f')} {size.pack_unit} of {count} is {shown} pieces, which is no whole number of pieces"
    converted = line.model_copy(deep=True)
    for name, label in (("unit_price", "unit price"), ("net_price", "net price")):
        printed = getattr(line, name)
        if printed.value is None:
            continue
        price = _divided(printed.value, int(count), places)
        if price is None:
            return (f"the {label} {printed.value} per {size.pack_unit} divided by {count} is not an exact price per piece at {places} "
                    f"decimal{'' if places == 1 else 's'}, the precision of the order's price, and the aid never rounds a price")
        setattr(converted, name, printed.model_copy(update={"value": price, "origin": "pack"}))
    converted.quantity = line.quantity.model_copy(update={"value": str(pieces.numerator), "origin": "pack"})
    converted.unit = line.unit.model_copy(update={"value": order_unit, "origin": "pack"})        # the unit as the order states it
    return converted


def _divided(price: str, count: int, places: int) -> str | None:
    """A price divided by a count, as a plain decimal string with at least the decimals the price has, or None when the quotient has more
    than `places` decimals: the quotient is worked out exactly (never rounded) and kept only when it is a number with at most `places`
    decimals."""
    value = _decimal(price)
    if value is None:
        return None
    scaled = Fraction(value) / count * 10 ** places                    # the quotient in units of the last place that is allowed
    if scaled.denominator != 1:
        return None
    needed, digits = places, scaled.numerator
    while needed > 0 and digits % 10 == 0:                              # the decimals the quotient really has
        digits //= 10
        needed -= 1
    shown = max(needed, -value.as_tuple().exponent)                     # and at least those the price was printed with
    units = scaled.numerator * 10 ** (shown - places) if shown >= places else scaled.numerator // 10 ** (places - shown)    # exact: zeros only
    whole, fraction = divmod(abs(units), 10 ** shown)
    return f"{'-' if units < 0 else ''}{whole}" + (f".{fraction:0{shown}d}" if shown else "")


# --- the lines the comparison reads ---

def in_pieces(doc: Document, match: MatchResult, po: Document) -> tuple[Document, dict[str, list[dict]]]:
    """The confirmation `doc` as the comparison reads it, and the notes of the pipeline (module docstring): of each matched or split pair of
    `match` (the pairs of aid/matching.py of `doc` and `po`), each document line that convert gives a line for is replaced by that line, with
    `places` the precision the comparison reads its order line's price at (the decimals the order prints, at least two; two for an order line that
    states no price); every other line stays as it is, and so does a document line of a merged or an uncertain pair, which the comparison does not
    compare by value, and one that answers no order line. `doc` is not changed. The notes are {"converted": [...], "left": [...]}, each entry a
    dict of JSON values: for a line converted its line_id (of the document), po_line_id, places, printed (the line as read, with its pack size)
    and converted; for a line with a pack size that did not convert its line_id, po_line_id, reason (refusal) and pack."""
    order = {line.line_id: line for line in po.lines}
    where = {line.line_id: number for number, line in enumerate(doc.lines)}      # a repeated id is the last line that has it, as compare takes it
    lines = list(doc.lines)
    converted: list[dict] = []
    left: list[dict] = []
    for pair in match.pairs:
        if pair.kind == "merged" or len(pair.po_line_ids) != 1 or pair.po_line_ids[0] not in order:
            continue
        po_line = order[pair.po_line_ids[0]]
        places = _places_of(po_line)
        if places is None:
            continue
        for line_id in pair.doc_line_ids:
            if line_id not in where:
                continue
            printed = doc.lines[where[line_id]]
            done = _convert(po_line, printed, places)
            if isinstance(done, DocLine):
                lines[where[line_id]] = done
                converted.append({"line_id": line_id, "po_line_id": po_line.line_id, "places": places,
                                  "printed": printed.model_dump(mode="json"), "converted": done.model_dump(mode="json")})
            elif isinstance(done, str):
                left.append({"line_id": line_id, "po_line_id": po_line.line_id, "reason": done, "pack": printed.pack.model_dump(mode="json")})
    return (doc.model_copy(update={"lines": lines}) if converted else doc), {"converted": converted, "left": left}


def _places_of(po_line: DocLine) -> int | None:
    """The precision at which the comparison reads the price of an order line: the decimals the order prints it with, at least two (two for a
    line that states no price); None for a price that no precision can be told from, or one of more decimals than convert takes."""
    printed = _printed_price(po_line).value
    if printed is None:
        return 2
    try:
        places = max(2, _decimals(printed))
    except (ArithmeticError, TypeError, ValueError):
        return None
    return places if places <= SANE_DIGITS else None
