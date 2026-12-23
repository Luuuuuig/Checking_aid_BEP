"""The other safety nets of a scan, beside the page cut off at its edge (package P31, Task 16; section 6.4 of the design of 7 December 2026).

A value that cannot be proven on a line of the searchable copy of a scan (aid/readers/ocr_text.py) goes to the buyer by itself already: it is
uncertain, and the comparison leaves it. That is not enough when the scan as a whole cannot be trusted, for the lines that are left would then be
compared on a picture the aid could not read, and the rules would ask the supplier about "lines missing" that are printed. Section 6.4 of the design
names the cases in which the whole case goes to the buyer with the reason in words; the page cut off at its edge is judged by aid/readers/cut_off.py
(rule C01), and these three by the judges below, which the pipeline calls once the document is read (aid/pipeline.py, "More nets of a scan"; rules
C02, C03 and C04; one_reading, rule C05, stands last). Each judge reads the searchable copy of a scan and its record, and nothing else but what it is given: none reads a picture again,
none calls a service, and a PDF that is no copy has no record and is never judged.

read_badly(copy, codes), rule C02: a page read badly. A page that holds item lines, a line of its record that holds an item code as a word of its own
(the codes of the order and of the lines the reading gave, as for a page cut off at its edge), is read badly when MORE THAN HALF of the lines OCR read
on it were read at a confidence below MIN_CONFIDENCE, the least confidence that proves a value (a line is as sure as its least sure box). Exactly half
is not more than half. Such a page is a blurred or a dark scan: a value on any of its lines is refused already, but the page as a whole cannot be
trusted, since the lines that OCR dropped on it, and the digits it misread at a confidence it was sure of, cannot be told from the lines that are right.
Every page is judged, the first that is read badly is named, and a page that holds no item line (the terms and conditions behind a table) is not
judged, since it is no page of the confirmation. What it cannot tell: a page so dark that OCR misreads the item codes themselves holds no item line
for it, and is left to the proof of each value, which refuses them.

total_disagrees(copy, doc), rule C03: lines that do not reach the total. A confirmation can print the amount of each line and the total of the order;
the lines found by the reading, added up to the cent, must then be that total. When they are not, a line is missing or misread, or a figure is wrong,
and the whole case goes to the buyer. The reading holds no field for a total, so the judge finds what the document prints on the lines of the copy:
- The amount of a line is its quantity times its price per its price basis, rounded half up to the cent (the net price after a discount), and it is
  proven only when it is printed on the line's own row of the copy, the row of the text line that holds what the quantity's source quotes (_row_of of
  aid/proven_amounts.py), read at a confidence of at least MIN_CONFIDENCE, among the amounts of that row that are not its quantity or its discount or a
  percentage (the amounts of a row are found as that module finds them: two decimals, not after a minus sign). A line that prints a total and no price
  (a confirmation of Task 14's kind) has no price to work the amount out from, and the one amount on its row is its amount; two are none. A line whose
  quantity, price or price basis the reading marks unreadable, whose price basis is in doubt, or whose quantity is missing (a transport charge) leaves
  the document unjudged, as does any line whose amount is not so proven: both must be printed, and the lines found must be all of the amounts.
  One line is counted without its proof, on a scan: a row that prints other amounts than the price of the line, and none that is the quantity times
  the price. That is what a wrong price from the same row looks like (the old price beside the new one), so the amount worked out counts in the sum
  and the total decides. When the row prints an amount that the rounding of the printed price can make of it (10.000 pieces at 0,02 for 177,00),
  that printed amount counts (_line_amount). With such a line on the document the total need not stand beside a word of a total: when the words give
  none, the amounts under the table decide (_without_words).
- The total is an amount on a row of the copy, a row that is no row of a line, that holds a word of a total in Dutch, German or English (TOTAL_WORDS:
  totaal, eindtotaal, Gesamtbetrag, Summe, total, ...; a subtotal counts as one, since the lines may be all there is to a subtotal), and no word of
  a tax (TAX_WORDS) unless the row says that the total excludes it (EXCLUDING_WORDS: "Totaal excl. BTW", "Totaal ex BTW", "ohne MwSt"), no word of a total that
  includes tax (INCLUDING_WORDS: "incl. BTW", "brutto", "gross") and none of something that is no money (NOT_MONEY_WORDS: a weight, a count); its
  amount is the last amount on the row. A row with a word of a tax and no word of a total (or "Totaal BTW") is the amount of tax. A column title with no amount, "Totaalfilter" (a word
  that only begins like a total) and a row read at a confidence below MIN_CONFIDENCE are no total, and a row of a total or of a tax that is read
  below it leaves the document unjudged, since the figure that decides may be the one that OCR misread. The total is read by OCR alone, with no second
  reading of the picture behind it.
- The lines disagree when the document prints a total and NO total it prints is the sum of the line amounts or the sum and the tax the document prints
  on rows of its own: a document with a subtotal that the lines reach, or whose total is the lines and the tax, is not held back; one whose total is
  50,00 above the lines is. The evidence is the sum, the tax, the difference of the last total from the sum, the amount of each line with its row and
  every total with its row.
What it cannot tell: a document whose total includes what the lines do not hold (a charge in a row of its own without a quantity, a discount at the foot,
a rounding) and says so in no word of INCLUDING_WORDS is held back as well, and the buyer decides; a document that prints no amount for some line, or
no total, is never judged; and a line combined by combined_lines or converted by a pack size is looked at as the reading gives it (its printed amount
is that of the quantity in boxes at the price per box, which is what the row prints).

not_upright(copy), rule C04: a photo that text recognition cannot turn upright. ocr_text turns a page by a quarter or a half turn when its boxes stand
on their side or its lines are upside down, and straightens a slant of MAX_SLANT degrees at most; a page that lies at another angle (a photo of a sheet
lying 40 degrees off, upside down and slanted) reads its words, but its rows break up, since boxes that are no row are grouped as one, and nothing on it
can be proven. The record of the copy says how each page was read (OcrPage), and the judge finds the first page that
- stands on its side after the turns: at least three of its boxes are on their side and more of them than are level, the module's own test for a quarter
  turn, still true when the turns are done; or
- slopes by more than MAX_SLANT degrees, as its long boxes measure it (at least MIN_LONG of them, so that a stamp or a line of handwriting does not
  decide), which is the angle that "the engine does not turn back"; or
- is, with every other page, a page from which text recognition read no box at all: a photo of nothing, or of a page too dark or too small to read. A
  blank page among pages that were read is no fault (the back of a sheet), so the judge does not name it.
A record without pages (one an earlier version wrote) says nothing, and the judge cannot tell.

one_reading(copy, doc, codes, seen), rule C05: a scan read once. The reader of an AI service proves each value of a scan by two readings, its own of the
picture and that of the text recognition (aid/readers/supplier_llm.py). A layout template reads the text of the copy as the text of any PDF: one
reading, whose sureness it does not know. A service whose route takes no pictures (Microsoft 365 Copilot) is sent the text of the text recognition, so
its answer is that same reading. The case of such a reading goes to the buyer whole when a picture page holds an item line, or is the first page, which
holds the numbers and the dates of the order. A picture page behind a table of text (terms, a folder) holds nothing back.
"""
import re
import unicodedata
from collections.abc import Iterable
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from aid.proven_amounts import DocumentText, _amounts, _cents, _decimal, _money, _priced, _row_of, _stated, document_text
from aid.readers.pdf_text import TextLine
from aid.readers.cut_off import _holding
from aid.readers.ocr_text import MAX_SLANT, MIN_CONFIDENCE, OcrPage, ocr_record
from aid.schema import DocLine, Document, SourceRef

MIN_LONG = 4             # the long boxes that tell the slant of a page: with fewer than this the page's slope tells nothing
SIDEWAYS_AT_LEAST = 3    # the boxes on their side that make a page stand on its side (the module's own test for a quarter turn)
TOTAL_WORDS = frozenset({"totaal", "totaalbedrag", "eindtotaal", "ordertotaal", "totaalprijs", "subtotaal", "tussentotaal",
                         "gesamt", "gesamtbetrag", "gesamtsumme", "gesamtpreis", "gesamtwert", "endsumme", "endbetrag", "summe", "nettosumme",
                         "zwischensumme", "auftragssumme",
                         "total", "subtotal", "sum"})
TAX_WORDS = frozenset({"btw", "vat", "mwst", "ust", "tax", "taxes", "steuer", "belasting", "mehrwertsteuer", "umsatzsteuer"})
INCLUDING_WORDS = frozenset({"incl", "inclusief", "including", "included", "inkl", "inklusive", "brutto", "bruto", "gross"})
EXCLUDING_WORDS = frozenset({"excl", "exclusief", "excluding", "excluded", "exclusive", "ex", "zonder", "exkl", "exklusive", "ohne"})
                         # "Totaal excl. BTW", "Totaal ex BTW": the lines, no tax
NOT_MONEY_WORDS = frozenset({"gewicht", "weight", "aantal", "quantity", "qty", "menge", "colli", "pallets", "paletten", "pakketten", "volume", "kg",
                             "pagina", "page", "seite", "blad", "stuks", "pieces", "artikelen", "items", "regels", "lines"})


# --- C02: a page read badly ---

class ReadBadly(BaseModel):
    """Why a page counts as read badly: the page, its lines in the record, those read below the threshold, the threshold, the lowest confidence of
    the page and the item lines that made it a page of the confirmation."""
    page: int                # 1-based, as extract_lines numbers it
    lines: int               # the lines of the record on that page
    low: int                 # of them the lines read at a confidence below the threshold
    threshold: float         # MIN_CONFIDENCE
    lowest: float            # the lowest confidence of a line of the page
    items: int               # the item lines of the page


def read_badly(copy: Path, codes: Iterable[str]) -> ReadBadly | None:
    """The first page of the searchable copy that holds item lines and whose lines OCR read, for more than half of them, at a confidence below
    MIN_CONFIDENCE, or None: a PDF that is no copy, a copy with no OCR line, a page without an item line, and a page with at most half of its
    lines below the threshold. An item line is a line of the record that holds one of `codes` as a word of its own. A record that cannot be read is a
    ValueError, as ocr_record raises it."""
    record = ocr_record(copy)
    if record is None or not record.lines:
        return None
    holds_a_code = _holding(codes)
    for page in sorted({line.page for line in record.lines}):
        lines = [line for line in record.lines if line.page == page]
        items = sum(1 for line in lines if holds_a_code(line.text))
        low = [line for line in lines if line.confidence < MIN_CONFIDENCE]
        if items and 2 * len(low) > len(lines):
            return ReadBadly(page=page, lines=len(lines), low=len(low), threshold=MIN_CONFIDENCE, lowest=min(line.confidence for line in lines), items=items)
    return None


# --- C05: a scan read once ---

class OneReading(BaseModel):
    """Why the reading of a scan has no second one beside it: the first picture page that counts, who read it, and the item lines on the picture pages."""
    page: int                # 1-based
    reader: str              # the reader of the Document: "parser:<template>"
    items: int               # the lines of the picture pages that hold an item code


def one_reading(copy: Path, doc: Document, codes: Iterable[str], seen: bool = True) -> OneReading | None:
    """The first page of the searchable copy whose lines stand on the text recognition alone, or None: a PDF that is no copy, a reading of an AI
    service (its reader "llm:...") that was sent the pictures of the scan (`seen`), and a copy whose picture pages hold no item line and are not its
    first page. A record that cannot be read is a ValueError, as ocr_record raises it."""
    record = ocr_record(copy)
    if record is None or not record.lines or doc.reader.startswith("llm:") and seen:
        return None
    holds_a_code = _holding(codes)
    pages = [line.page for line in record.lines if holds_a_code(line.text)]
    counted = pages + [line.page for line in record.lines if line.page == 1][:1]
    return OneReading(page=min(counted), reader=doc.reader, items=len(pages)) if counted else None


# --- C04: a photo that cannot be turned upright ---

class NotUpright(BaseModel):
    """Why a copy counts as one that text recognition could not turn upright: the page, in what way, how the page was turned and what stood on it
    afterwards, the slant its rows have and the slant that is straightened."""
    page: int                # 1-based
    why: Literal["nothing read", "on its side", "slanted"]
    turned: int              # the degrees the picture was turned clockwise: 0, 90, 180 or 270
    boxes: int               # the OCR boxes of the page after the turns
    sideways: int            # of them the boxes that still stand on their side
    level: int               # and the boxes that stand level
    slant: float             # the slope of the rows in degrees as the boxes measure it (positive: down to the right)
    limit: float             # MAX_SLANT: the slope of the rows that ocr_text straightens at most


def not_upright(copy: Path) -> NotUpright | None:
    """The first page of the searchable copy that cannot be turned upright (see the module docstring), or None: a PDF that is no copy, a record without
    pages (made before the record said how a page was read), pages that stand level after their turns and slope by no more than MAX_SLANT (or that
    have fewer than MIN_LONG long boxes to tell it by), and a blank page among pages that were read. A copy from which no box at all was read names
    its first page. A record that cannot be read is a ValueError, as ocr_record raises it."""
    record = ocr_record(copy)
    if record is None or not record.pages:
        return None
    if not any(page.boxes for page in record.pages):
        return _not_upright(record.pages[0], "nothing read")
    for page in record.pages:
        if page.sideways >= SIDEWAYS_AT_LEAST and page.sideways > page.level:
            return _not_upright(page, "on its side")
        if page.long >= MIN_LONG and abs(page.slant) > MAX_SLANT:
            return _not_upright(page, "slanted")
    return None


def _not_upright(page: OcrPage, why: Literal["nothing read", "on its side", "slanted"]) -> NotUpright:
    return NotUpright(page=page.page, why=why, turned=page.turned, boxes=page.boxes, sideways=page.sideways, level=page.level, slant=page.slant,
                      limit=MAX_SLANT)


# --- C03: lines that do not add up to the total the document prints ---

class LineAmount(BaseModel):
    """The amount of a line of the reading as the document prints it, with the row it stands on."""
    line_id: str
    item_code: str | None
    amount: str              # in normal form with two decimals: "167.40"
    source: SourceRef        # the row of the copy that prints it


class PrintedTotal(BaseModel):
    """A total the document prints: its amount and the row of the copy it stands on."""
    amount: str
    source: SourceRef


class TotalDisagrees(BaseModel):
    """Why the lines found disagree with the total the document states: the sum of the amounts of the lines, the tax the document prints on rows of
    its own (0.00 when it prints none), the last total the document prints less the sum, the amount of each line and every total printed. With
    `text_layer` (the safe mode) the document is a PDF with a text layer and no scan; the field is left out of the record while it is false."""
    text_layer: bool = Field(default=False, exclude_if=lambda value: not value)
    sum: str
    tax: str
    difference: str
    totals: list[PrintedTotal]
    lines: list[LineAmount]


def total_disagrees(copy: Path, doc: Document, text_layer: bool = False) -> TotalDisagrees | None:
    """The disagreement between the line amounts of the confirmation `doc`, the reading of the searchable copy `copy`, and the total that the copy
    prints (see the module docstring), or None: a PDF that is no copy, a document that is no confirmation or has no line, a document that prints no
    total, one with a line whose amount is not printed and proven, one whose total, or tax, was read below MIN_CONFIDENCE, and one whose total is the
    sum of the lines, or the sum and the tax. A record that cannot be read is a ValueError, as ocr_record raises it. With `text_layer` (the safe
    mode, setting safety_mode) a PDF with a text layer and no record is judged as well, its rows read with a confidence of 1. There the
    word of a total is only a first look: when the words give no total that the lines reach, the amounts under the table decide (_without_words)."""
    record = ocr_record(copy)
    if (record is None and not text_layer) or (record is not None and not record.lines) or doc.kind != "confirmation" or not doc.lines:
        return None
    text = document_text(copy)
    if not text.lines:
        return None
    amounts: list[tuple[LineAmount, int]] = []
    unproven = False                                 # a line of a scan that counts without its proof
    for line in doc.lines:
        try:
            found = _line_amount(line, text)
        except (ArithmeticError, TypeError, ValueError):
            return None
        if found is None and record is not None:
            found, unproven = _line_amount(line, text, unproven=True), True
        if found is None:
            return None
        cents, row = found
        amounts.append((LineAmount(line_id=line.line_id, item_code=line.item_code.value, amount=_money(cents),
                                   source=SourceRef(page=row.page, line=row.line, text=row.text)), cents))
    used = {(one.source.page, one.source.line) for one, _ in amounts}
    if len(used) != len(amounts):
        return None                                  # two lines on one row: whose amount is it
    totals, taxes = _printed(text, used)
    total_sum = sum(cents for _, cents in amounts)
    if record is None and (totals is None or taxes is None or not any(cents in (total_sum, total_sum + sum(one for _, one, _ in taxes)) for _, cents, _ in totals)):
        totals, taxes = _without_words(text, used, total_sum, totals, taxes or [])        # the safe mode: the amounts decide, not the word
    elif totals == [] and unproven and not _weak_under(text, used):
        totals, taxes = _without_words(text, used, total_sum, totals, taxes or [])        # "Totaal" above its amount, or "incl. BTW" beside it
    if totals is None or taxes is None or not totals:
        return None
    tax = sum(cents for _, cents, _ in taxes)
    if any(cents in (total_sum, total_sum + tax) for _, cents, _ in totals):
        return None
    last = max(totals, key=lambda one: (one[0].page, one[0].line))
    return TotalDisagrees(text_layer=record is None, sum=_money(total_sum), tax=_money(tax), difference=_money(last[1] - total_sum),
                          totals=[PrintedTotal(amount=_money(cents), source=SourceRef(page=row.page, line=row.line, text=row.text))
                                  for row, cents, _ in sorted(totals, key=lambda one: (one[0].page, one[0].line))],
                          lines=[one for one, _ in amounts])


# An amount under the table that is no total whatever it comes to: a minimum, a discount for paying early, a credit limit.
_NO_TOTAL = re.compile(r"(?i)minim|mindest|skonto|korting\s+bij|bij\s+betaling|cash\s+discount|kredie?t|credit|%\s*korting")
_UNDER_AMOUNT = re.compile(r"(?<![\w.,/-])(\d{1,3}(?:[.,' \u00a0]\d{3})+[.,]\d\d|\d+[.,]\d\d)(?![\d/-]|[.,]\d)(?!\s*%)")


def _without_words(text: DocumentText, used: set, total_sum: int, totals, taxes):
    """What the amounts under the table say about its total, whatever words stand by them: of those amounts one must be the sum of the lines, or that
    sum with other amounts that stand there (freight, tax). Then nothing is wrong (totals and taxes None). Else, when one of them could be a total (at
    least half of the sum), those are the totals that disagree; with none that could be, the totals as the words gave them."""
    last = max(used)
    found: list[tuple[TextLine, int]] = []
    for row in text.lines:
        if (row.page, row.line) <= last or _NO_TOTAL.search(row.text):
            continue
        for one in _UNDER_AMOUNT.finditer(row.text):
            digits = re.sub(r"[^0-9]", "", one[1])
            found.append((row, int(digits)))
    values = [cents for _, cents in found]
    for at, cents in enumerate(values):
        if cents < total_sum:
            continue
        reach = {total_sum}
        for number, other in enumerate(values):
            if number != at and 0 < other < cents:
                reach |= {one + other for one in reach if one + other <= cents} if len(reach) < 500 else set()
        if cents in reach:
            return None, None
    could = [(row, cents, None) for row, cents in found if cents * 2 >= total_sum]
    return (could, []) if could else (totals, taxes)


def _weak_under(text: DocumentText, used: set) -> bool:
    """Whether an amount under the table was read below MIN_CONFIDENCE: it may be the total."""
    last = max(used)
    return any((row.page, row.line) > last and _UNDER_AMOUNT.search(row.text) and text.confidence.get((row.page, row.line), 1.0) < MIN_CONFIDENCE for row in text.lines)


def _rounding(line: DocLine) -> int:
    """The cents by which the amount of a line can differ from its quantity times its printed price: half a unit of the last decimal of the price for
    each piece, and the rounding of the amount itself. A price of no or one decimal is a price to the cent."""
    price, per = _priced(line), _decimal(line.price_basis.value) or Decimal(1)
    half = Fraction(1, 2 * 10 ** max(2, -price.as_tuple().exponent))
    return int(Fraction(_decimal(line.quantity.value)) * half / Fraction(per) * 100) + 1


def _line_amount(line: DocLine, text: DocumentText, unproven: bool = False) -> tuple[int, TextLine] | None:
    """The amount of a line in cents and the row of the text of the document that prints it, or None when it is not proven: the line's values are
    marked unreadable or its price basis is in doubt, its row cannot be found (_row_of), was read below MIN_CONFIDENCE, or prints no amount that is
    the quantity times the price per the price basis to the cent (for a line that prints no price, one amount that is no quantity or discount).
    With `unproven` a row that prints another amount besides the prices of the line counts as well: by the printed amount that the rounding of the
    price can make of the one worked out (_rounding), else by the one worked out."""
    values = (line.quantity, line.unit_price, line.net_price, line.discount_pct, line.price_basis)
    if any(value.uncertain for value in values) or line.price_basis.doubt is not None:
        return None
    quantity = _decimal(line.quantity.value)
    if quantity is None or quantity <= 0 or (row := _row_of(line, text)) is None:
        return None
    if (sure := text.confidence.get((row.page, row.line))) is not None and sure < MIN_CONFIDENCE:
        return None
    kept = {value for one in (line.quantity, line.discount_pct) if (value := _decimal(one.value)) is not None}
    printed = _amounts(row.text, kept)
    price = _priced(line)
    if price is None:
        if _stated(line.unit_price) or _stated(line.net_price) or len(printed) != 1:
            return None                              # a price that is no number, or no one amount on a row that prints a total and no price
        return int(printed[0][1] * 100), row
    per = Decimal(1) if line.price_basis.value is None else _decimal(line.price_basis.value)
    if per is None or per <= 0 or not price.is_finite():
        return None
    cents = _cents(Fraction(quantity) * Fraction(price) / Fraction(per))
    prices = {value for one in (line.unit_price, line.net_price) if (value := _decimal(one.value)) is not None}
    if any(value * 100 == cents for _, value in printed):
        return cents, row
    others = [int(value * 100) for _, value in printed if value not in prices]
    if not unproven or not others:
        return None
    near = min(others, key=lambda one: abs(one - cents))
    return near if abs(near - cents) <= _rounding(line) else cents, row


def _words(text: str) -> set[str]:
    """The words of a row (letters only), folded: no case and no accents."""
    folded = "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))
    return set(re.findall(r"[^\W\d_]+", folded))


def _printed(text: DocumentText, used: set[tuple[int, int]]) -> tuple[list | None, list | None]:
    """The totals and the taxes that the rows of the document print, each as (the row, its last amount in cents, its confidence), the rows of the
    lines (`used`) left out. (None, None) when a row of a total or of a tax was read below MIN_CONFIDENCE. A row counts when it prints an amount:
    a row that holds a word of INCLUDING_WORDS or of NOT_MONEY_WORDS is none; one that holds a word of TOTAL_WORDS is a total, unless it holds a
    word of TAX_WORDS and none of EXCLUDING_WORDS (then it is a tax); one that holds a word of TAX_WORDS and none of EXCLUDING_WORDS is a tax;
    any other is none ("Bedrag excl. BTW" is no total and no tax)."""
    totals, taxes = [], []
    for row in text.lines:
        if (row.page, row.line) in used or not (money := _amounts(row.text, set())):
            continue
        words = _words(row.text)
        if words & (INCLUDING_WORDS | NOT_MONEY_WORDS):
            continue
        excludes = bool(words & EXCLUDING_WORDS)
        if words & TOTAL_WORDS and (excludes or not words & TAX_WORDS):
            kind = totals
        elif words & TAX_WORDS and not excludes:
            kind = taxes
        else:
            continue
        sure = text.confidence.get((row.page, row.line), 1.0)
        if sure < MIN_CONFIDENCE:
            return None, None
        kind.append((row, int(money[-1][1] * 100), sure))
    return totals, taxes
