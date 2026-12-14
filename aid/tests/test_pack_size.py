"""Tests of the pack size of a confirmation line (aid/readers/pack_size.py): the forms in which a document prints it, its settlement on
the made-up confirmations in packs of aid/practice/packs, and the conversion of a line stated in packs to the unit of its purchase
order line. A confirmation is read here as the LLM reader's answer is read: each value with its text as printed and the text row of its
PDF as its source (extract_rows), its price basis per one as price_basis.settle leaves a document that states none; where a case needs
rows the practice files do not have, a few rows are drawn in the test. No test runs a reader, the pipeline or a model. Made-up data
only."""
import json
import re
from decimal import Decimal
from fractions import Fraction

import pytest

from aid.comparison import Findings, compare
from aid.decider import NoDecider
from aid.matching import match_lines
from aid.practice.make import PACK_CASES, PACKS, PackCase, expected
from aid.readers import price_basis
from aid.readers.pack_size import convert, in_pieces, pack_unit_of, parse_pack, refusal, settle, settle_file
from aid.readers.pdf_text import TextLine, TextRow, TextWord, extract_rows
from aid.schema import DocLine, DocValue, Document, PackSize, SourceRef, normalize_number, normalize_unit
from aid.tests.fakes import confirmation, line, po

DAY = "2026-11-16"                               # the delivery date every practice confirmation and order states


# --- the practice confirmations, as a reader's answer ---

def case_named(name: str) -> PackCase:
    return next(case for case in PACK_CASES if case.name == name)


def rows_of(name: str) -> list[TextRow]:
    """The text rows of the practice confirmation `name` (extract_rows)."""
    return extract_rows(PACKS / f"{name}.pdf")


def row_at(rows: list[TextRow], number: int, page: int = 1) -> TextRow:
    return next(row for row in rows if row.line.page == page and row.line.line == number)


def source_of(row: TextRow) -> SourceRef:
    return SourceRef(page=row.line.page, line=row.line.line, text=row.line.text)


def printed(text: str | None, normal: str | None, row: TextRow) -> DocValue:
    """A value as the reader gives it: its text as printed and its normal form, with the text row it stands on as its source."""
    return DocValue(value=normal, text=text, source=source_of(row))


def read_line(rows: list[TextRow], number: int, line_id: str, code: str, quantity: str, unit: str, price: str,
              description: str | None = None, basis: str | None = "1", page: int = 1, **more: DocValue) -> DocLine:
    """The line printed on row `number` of page `page` of `rows`, each value with its text and that row as its source; the quantity and the price in
    the numbers of a Dutch confirmation ("4,5", "50,00"), the unit as printed. The price basis is per one, assumed, as price_basis.settle
    leaves a line that states none and whose title and amount say none."""
    row = row_at(rows, number, page)
    return DocLine(line_id=line_id, item_code=printed(code, code, row),
                   description=printed(description, description, row) if description else DocValue(),
                   quantity=printed(quantity, normalize_number(quantity), row), unit=printed(unit, normalize_unit(unit), row),
                   unit_price=printed(price, normalize_number(price), row),
                   price_basis=DocValue(value=basis, origin="assumed") if basis else DocValue(),
                   delivery_date=printed("16-11-2026", DAY, row), **more)


def reading_of(case: PackCase) -> tuple[Document, list[TextRow]]:
    """The confirmation of a practice case as the reader gives it, with the text rows of its PDF: each line on the row that holds its
    item code (the nth line of one article on the nth row that holds it), its description as printed."""
    rows, taken, lines = rows_of(case.name), {}, []
    for number, packed_line in enumerate(case.lines, 1):
        holding = [row for row in rows if packed_line.item_code in row.line.text]
        row = holding[taken.get(packed_line.item_code, 0)]
        taken[packed_line.item_code] = taken.get(packed_line.item_code, 0) + 1
        lines.append(read_line(rows, row.line.line, str(number), packed_line.item_code, packed_line.quantity, packed_line.unit,
                               packed_line.price, description=packed_line.description))
    return Document(kind="confirmation", lines=lines, source_file=f"{case.name}.pdf", pages=1, reader="llm:test:v2"), rows


def order_line(case: PackCase, number: int = 0) -> DocLine:
    """The line of the practice order for the `number`th line of the confirmation: in pieces, its price per piece, per one."""
    packed_line = case.lines[number]
    return line(packed_line.item_code, packed_line.po_quantity, packed_line.po_price, unit="pc", basis="1", date=DAY)


def places_of(order: DocLine) -> int:
    """The precision the comparison reads the order's price at: the decimals it prints, at least the cent."""
    return max(2, -Decimal(order.unit_price.value).as_tuple().exponent)


def findings(read: DocLine, order: DocLine) -> Findings:
    """What the frozen comparison finds when the confirmation line `read` answers the order line `order`."""
    document, purchase = confirmation([read]), po([order])
    return compare(match_lines(document, purchase, NoDecider()), document, purchase, "confirmation")


# --- lines and rows made in the test ---

def drawn(*texts: str, page: int = 1) -> list[TextRow]:
    """The text rows of page `page` whose lines are `texts`, from the top down, as extract_rows gives them: each word stands where its
    letters would stand at 6 points a letter, so that a word is right of another when its text is."""
    rows = []
    for number, text in enumerate(texts, 1):
        words = [TextWord(text=found.group(), x0=found.start() * 6.0, x1=found.end() * 6.0) for found in re.finditer(r"\S+", text)]
        rows.append(TextRow(line=TextLine(page=page, line=number, text=" ".join(word.text for word in words), x0=words[0].x0,
                                          top=20.0 * number), words=words))
    return rows


def document_of(*lines: DocLine) -> Document:
    return Document(kind="confirmation", lines=list(lines), source_file="drawn.pdf", pages=1, reader="llm:test:v2")


def pack(count: str = "25", text: str = "1 BOX = 25 PCS", pack_unit: str = "box", source: SourceRef | None = None,
         doubt: str | None = None) -> PackSize:
    return PackSize(count=count, pack_unit=pack_unit, unit="pc", text=text, source=source, doubt=doubt)


def value_of(given: str | DocValue | None) -> DocValue:
    """A value from its normal form (also its text), or as it is when it is one, or none."""
    if isinstance(given, DocValue):
        return given
    return DocValue(value=given, text=given) if given is not None else DocValue()


def in_boxes(pack_size: PackSize | None = None, **fields: str | DocValue | None) -> DocLine:
    """A confirmation line of 4 boxes at 50,00 a box, built from normal forms, with the pack size it is given (25 to a box unless
    another is given); a field named is that value instead (None leaves it out, as the reader does for what is not printed)."""
    values = {"item_code": "KM-1", "quantity": "4", "unit": "box", "unit_price": "50.00",
              "price_basis": DocValue(value="1", origin="assumed")} | fields
    return DocLine(line_id="1", pack=pack_size if pack_size is not None else pack(), **{name: value_of(each) for name, each in values.items()})


def pieces_order(price: str = "2.00", quantity: str = "100") -> DocLine:
    return line("KM-1", quantity, price, unit="pc", basis="1")


# --- the forms of a pack size ---

FORMS = [
    # the forms of the plan
    ("1 BOX = 25 PCS", ("25", "box", "pc")),
    ("doos à 25 st", ("25", "box", "pc")),
    ("25 st/doos", ("25", "box", "pc")),
    ("VE 25 Stk", ("25", "pack", "pc")),
    ("Verpakt per 25 st", ("25", "pack", "pc")),
    ("Verpakt per doos van 25 st", ("25", "box", "pc")),
    # a pack size beside an equals sign
    ("1 box = 25 pcs", ("25", "box", "pc")),
    ("1BOX=25PCS", ("25", "box", "pc")),
    ("BOX = 25 PCS", ("25", "box", "pc")),
    ("1 DOOS = 25 STUKS", ("25", "box", "pc")),
    ("1 Karton = 24 Stück", ("24", "box", "pc")),
    ("1 carton = 12 pieces", ("12", "box", "pc")),
    ("1 VE = 10 Stk", ("10", "pack", "pc")),
    ("VE = 10 Stk", ("10", "pack", "pc")),
    ("VPE: 10 Stk", ("10", "pack", "pc")),
    ("1 pak = 6 stuks", ("6", "pack", "pc")),
    ("1 pack = 10 ea", ("10", "pack", "pc")),
    ("25 st = 1 doos", ("25", "box", "pc")),
    # a pack word, a word that joins it to the count, the count and a word for pieces
    ("doos a 25 st", ("25", "box", "pc")),
    ("doos á 25 stuks", ("25", "box", "pc")),
    ("Moer M8, doos à 25 st", ("25", "box", "pc")),
    ("4 doos à 25 st", ("25", "box", "pc")),
    ("4 doos van 25 stuks", ("25", "box", "pc")),
    ("box of 25 pcs", ("25", "box", "pc")),
    ("boxes of 25 pcs", ("25", "box", "pc")),
    ("carton of 24 pieces", ("24", "box", "pc")),
    ("Karton à 24 Stück", ("24", "box", "pc")),
    ("Karton mit 24 Stk", ("24", "box", "pc")),
    ("Packung à 25 Stück", ("25", "pack", "pc")),
    ("Packung zu 25 Stück", ("25", "pack", "pc")),
    ("pak met 10 stuks", ("10", "pack", "pc")),
    ("Verpackungseinheit: 25 Stück", ("25", "pack", "pc")),
    # a pack word and the count with nothing between, when no whole number but 1 stands before the pack word
    ("Doos 25 st", ("25", "box", "pc")),
    ("VE 25 Stück", ("25", "pack", "pc")),
    ("VPE 25 Stk", ("25", "pack", "pc")),
    ("50,00 VE 25 Stk", ("25", "pack", "pc")),
    ("1 doos 25 st", ("25", "box", "pc")),
    # the count first, then a word for pieces, then the pack
    ("25 st / doos", ("25", "box", "pc")),
    ("25 pcs per box", ("25", "box", "pc")),
    ("25 stuks per doos", ("25", "box", "pc")),
    ("25 Stück pro Karton", ("25", "box", "pc")),
    ("25 Stück je Packung", ("25", "pack", "pc")),
    ("25 pcs/ctn", ("25", "box", "pc")),
    # a sentence about the packing, with or without the pack named
    ("Verpakt per doos van 25 st.", ("25", "box", "pc")),
    ("Verpakt in doos à 25 stuks", ("25", "box", "pc")),
    ("Verpakt doos à 25 st", ("25", "box", "pc")),
    ("Verpakt per 25 stuks.", ("25", "pack", "pc")),
    ("Packed per 10 pcs", ("10", "pack", "pc")),
    ("Packed in boxes of 20 pcs", ("20", "box", "pc")),
    ("Verpakking: 25 st", ("25", "pack", "pc")),
    # a thousands mark in the count, white space of every kind, and the way an accent is composed
    ("1 BOX = 1.000 PCS", ("1000", "box", "pc")),
    ("doos à 1,000 st", ("1000", "box", "pc")),
    ("1 BOX = 25 PCS", ("25", "box", "pc")),
    ("doos  \t à   25 st", ("25", "box", "pc")),
    ("doos à 25 st", ("25", "box", "pc")),
    # a size stated twice the same way is one size
    ("doos à 25 st (25 st/doos)", ("25", "box", "pc")),
    ("1 BOX = 1 PC", ("1", "box", "pc")),
]


def test_the_forms_of_a_pack_size_are_parsed():
    """The forms the plan names and the like give the pack size in its normal form: the count, the pack unit ("box" or "pack", amendment 6
    of the plan) and the unit as normalize_unit gives it, with a word for pieces ("st", "stuks", "pcs", "Stk", "Stück", "ea") read as "pc"."""
    wrong = [(text, parse_pack(text), wanted) for text, wanted in FORMS if parse_pack(text) != wanted]
    assert wrong == []


NOT_FORMS = [
    "", "   ", "x", "pack",
    "Bout M8 x 30",                              # "x" is no unit, and the size of a bolt is no pack size
    "4 x 25 st",
    "Moer M8 4 box 50,00",
    "Prijs per 25 st",                           # a price basis, not a pack
    "Prijzen per 100 stuks",
    "per 100 st",
    "50 st per 100",
    "doos à 25",                                 # the unit is not named
    "Verpakt per 25",
    "VE 25",
    "doos à 2,5 st",                             # no whole number of pieces
    "doos à 0 st",
    "doos à 12.5 st",
    "1 BOX = 25 M",                              # a pack of metres is no pack of pieces
    "1 ROL = 25 st",                             # a roll is no box or pack
    "bag of 25 pcs",
    "dozen à 12 st",
    "2 BOX = 50 PCS",                            # several packs in one equation: not the size of one
    "21 BOX = 50 PCS",
    "0,5 BOX = 12 PCS",
    "4 doos = 100 st",
    "4 doos 100 st",                             # a quantity in packs and a total in pieces
    "4 VE 25 Stk",
    "100 st = 4 doos",
    "doos à 25 st, doos à 20 st",                # two sizes in one text
    "1 BOX = 25 PCS en 1 BOX = 20 PCS",
    "doos à 1234567890 st",                      # more pieces than any pack holds
    "we've 25 st",                               # "ve" in a contraction is no pack
    "1/2 inch",
    "KM-3101 Bout M8 x 30 4 box 50,00 16-11-2026",
]


def test_what_is_no_pack_size_is_not_parsed():
    """A text that states no pack size gives None, and so does a text that states two sizes, a size that is no whole number of pieces and
    a size of something else than pieces: the aid never guesses."""
    assert [(text, parse_pack(text)) for text in NOT_FORMS if parse_pack(text) is not None] == []


@pytest.mark.parametrize("text", ["\x00", "\n", "\U0001F600", "9" * 5000, "1." * 3000, "box " * 3000, "doos à " * 2000, "25 st/" * 2000,
                                  "VE " * 1000 + "25 Stk", "1" * 5000 + " BOX = 25 PCS", "doos à " + "9" * 5000 + " st", "٣٢"])
def test_odd_text_gives_a_pack_size_or_none_never_an_error(text):
    result = parse_pack(text)
    assert result is None or len(result) == 3 and all(isinstance(part, str) for part in result)


def test_a_unit_as_a_line_states_it_is_a_pack_unit_when_it_is_a_pack_word():
    """The unit of a line, as normalize_unit gives it, is a pack unit when it is one of the pack words: box, doos, karton, carton for "box",
    pack, pak, Packung, VE for "pack"; the unit of a line in pieces or metres, or any other, is none."""
    assert [pack_unit_of(unit) for unit in ("box", "Doos", "karton", "Carton.", "pack", "pak", "Packung", "VE", "ve ")] == [
        "box", "box", "box", "box", "pack", "pack", "pack", "pack", "pack"]
    assert [pack_unit_of(unit) for unit in (None, "", "pc", "st", "m", "kg", "x", "doosje", "set")] == [None] * 9


# --- the settlement and the conversion, on the practice confirmations ---

def test_a_line_in_boxes_converts_to_pieces():
    """Each practice confirmation whose pack size is printed in a column ("1 BOX = 25 PCS"), in the description ("doos à 25 st") or in a
    sentence above the table ("Verpakt per doos van 25 st") is given its pack size, with the text row it stands on as its source, and the
    line of 4 boxes at 50,00 converts to the order's 100 pieces at 2,00: the quantity times the count, the price divided by it, the
    unit the order's, each converted value with the origin "pack" and the text and source of the value as printed. The printed line is
    not changed, and the frozen comparison finds nothing to flag or leave to the buyer."""
    for name, text, number in (("p01_column", "1 BOX = 25 PCS", 8), ("p02_description", "doos à 25 st", 8),
                               ("p03_sentence", "Verpakt per doos van 25 st", 7)):
        case = case_named(name)
        doc, rows = reading_of(case)
        before = doc.model_dump_json()
        settled = settle(doc, rows)
        assert doc.model_dump_json() == before, name                   # a new Document
        in_packs = settled.lines[0]
        assert in_packs.pack == PackSize(count="25", pack_unit="box", unit="pc", text=text, source=source_of(row_at(rows, number)), doubt=None), name
        assert (in_packs.quantity.value, in_packs.unit.value, in_packs.unit_price.value) == ("4", normalize_unit(case.lines[0].unit), "50.00")
        order = order_line(case)
        converted = convert(order, in_packs, places_of(order))
        assert converted is not None, name
        assert (converted.quantity.value, converted.unit.value, converted.unit_price.value) == ("100", "pc", "2.00"), name
        for now, then in ((converted.quantity, in_packs.quantity), (converted.unit, in_packs.unit), (converted.unit_price, in_packs.unit_price)):
            assert now.origin == "pack", name
            assert (now.text, now.source, now.uncertain) == (then.text, then.source, then.uncertain), name
        assert (converted.quantity.text, converted.unit_price.text) == ("4", "50,00"), name
        assert converted.pack == in_packs.pack and converted.item_code == in_packs.item_code, name
        assert converted.price_basis == in_packs.price_basis and converted.delivery_date == in_packs.delivery_date, name
        assert in_packs.quantity.origin is None and in_packs.unit_price.origin is None, name      # the printed line stands as it was
        found = findings(converted, order)
        assert (found.flags, found.uncompared) == ([], []), name
        assert {match.field for match in found.matches} == {"price", "quantity", "unit", "delivery_date", "line_presence"}, name
        assert [match.value for match in found.matches if match.field in ("price", "quantity", "unit")] == ["2.00", "100", "pc"], name


def test_no_pack_size_means_no_conversion():
    """A confirmation in boxes that prints no pack size anywhere is given none and does not convert: the frozen comparison then leaves
    its price and its quantity as "unknown unit conversion", as it does today."""
    case = case_named("p04_none")
    doc, rows = reading_of(case)
    settled = settle(doc, rows)
    assert settled.lines[0].pack is None and settled == doc
    order = order_line(case)
    assert convert(order, settled.lines[0], 2) is None
    found = findings(settled.lines[0], order)
    assert sorted((item.field, item.reason) for item in found.uncompared) == [("price", "unknown unit conversion"),
                                                                             ("quantity", "unknown unit conversion")]
    assert [(flag.field, flag.detail) for flag in found.flags] == [("unit", "different")]
    assert [match.field for match in found.matches if match.field in ("price", "quantity", "unit")] == []


def test_two_pack_sizes_for_one_article_are_in_doubt():
    """Two lines of one article that state different pack sizes for the same pack unit (the practice file with 1 BOX = 25 PCS and
    1 BOX = 20 PCS) both keep what they print and are in doubt, each naming both sizes, so that neither converts. Two lines that state
    the same size are not in doubt, nor are two articles with different sizes, nor one article in two kinds of pack."""
    case = case_named("p05_two_sizes")
    doc, rows = reading_of(case)
    settled = settle(doc, rows)
    first, second = (one.pack for one in settled.lines)
    assert (first.count, second.count) == ("25", "20")
    for size in (first, second):
        assert size.doubt is not None and "1 BOX = 25 PCS" in size.doubt and "1 BOX = 20 PCS" in size.doubt and "KM-3105" in size.doubt, size.doubt
    order = order_line(case)
    assert [convert(order, one, 2) for one in settled.lines] == [None, None]
    rows = drawn("1 KM-1 4 box 50,00 1 BOX = 25 PCS", "2 KM-1 2 box 50,00 1 BOX = 25 PCS", "3 KM-2 2 box 40,00 1 BOX = 20 PCS",
                 "4 KM-1 2 pak 10,00 1 PAK = 5 PCS")
    lines = [read_line(rows, number, str(number), code, quantity, unit, price)
             for number, code, quantity, unit, price in ((1, "KM-1", "4", "box", "50,00"), (2, "KM-1", "2", "box", "50,00"),
                                                         (3, "KM-2", "2", "box", "40,00"), (4, "KM-1", "2", "pak", "10,00"))]
    settled = settle(document_of(*lines), rows)
    assert [(one.pack.count, one.pack.pack_unit, one.pack.doubt) for one in settled.lines] == [
        ("25", "box", None), ("25", "box", None), ("20", "box", None), ("5", "pack", None)]


def test_half_a_box_is_not_converted():
    """4,5 boxes of 25 are 112,5 pieces: no whole number of pieces, so the practice line is not converted and goes to the buyer as it is.
    The pack size itself is not in doubt: another quantity of the same line converts. A half box of a pack of 24 is 12 whole pieces and
    does convert."""
    case = case_named("p06_half_box")
    doc, rows = reading_of(case)
    half = settle(doc, rows).lines[0]
    assert half.quantity.value == "4.5" and half.pack is not None and half.pack.count == "25" and half.pack.doubt is None
    order = order_line(case)
    assert convert(order, half, places_of(order)) is None
    whole = half.model_copy(update={"quantity": half.quantity.model_copy(update={"value": "4"})})
    assert convert(order, whole, places_of(order)).quantity.value == "100"
    for quantity, count, pieces in (("0.5", "25", None), ("1.5", "25", None), ("0.5", "24", "12"), ("4.5", "24", "108"), ("0.4", "25", "10"),
                                    ("2.50", "10", "25"), ("4.00", "25", "100"), ("0.04", "25", "1"), ("0.01", "25", None), ("0", "25", "0")):
        read = convert(pieces_order(), in_boxes(pack(count=count), quantity=quantity, unit_price=f"{count}.00"), 2)
        assert (read.quantity.value if read is not None else None) == pieces, (quantity, count)


def test_a_price_that_does_not_divide_exactly_is_not_converted():
    """50,00 for a box of 3 pieces is 16,666... a piece: the practice line is not converted at the two decimals of the order's price
    16,67 nor at any other precision, so that no rounding can ever turn a different price into the same one. A price that divides at
    the precision of the order converts, at the cent or beyond it."""
    case = case_named("p07_not_exact")
    doc, rows = reading_of(case)
    settled = settle(doc, rows)
    assert settled.lines[0].pack is not None and settled.lines[0].pack.count == "3" and settled.lines[0].pack.doubt is None
    order = order_line(case)
    assert order.unit_price.value == "16.67" and places_of(order) == 2
    for places in (0, 1, 2, 3, 4, 8, 20):
        assert convert(order, settled.lines[0], places) is None, places
    found = findings(settled.lines[0], order)                                            # so the buyer sees what it is today
    assert sorted(item.reason for item in found.uncompared) == ["unknown unit conversion", "unknown unit conversion"]
    for price, count, places, converted in (("50.00", "8", 2, "6.25"), ("1.00", "8", 2, None), ("1.00", "8", 3, "0.125"), ("10.00", "4", 2, "2.50"),
                                            ("50.00", "25", 2, "2.00"), ("50", "25", 2, "2"), ("0.30", "3", 2, "0.10"), ("0.10", "3", 2, None),
                                            ("0.10", "3", 20, None), ("100.00", "7", 2, None), ("7.00", "7", 0, "1.00"), ("7.5", "5", 1, "1.5"),
                                            ("7.5", "5", 0, None), ("12.3456", "1", 4, "12.3456"), ("12.3456", "1", 2, None)):
        read = convert(pieces_order(), in_boxes(pack(count=count), unit_price=price), places)
        assert (read.unit_price.value if read is not None else None) == converted, (price, count, places)


def test_a_conversion_never_rounds():
    """Whenever a line converts, its converted price times the count is the printed price exactly, and its decimals fit the precision of
    the order; whenever it does not, the printed price divided by the count is not exact at that precision. Checked on every count from 1
    to 60 and on prices with up to four decimals, for each precision from 0 to 4."""
    prices = ["0.01", "0.10", "0.30", "1.00", "2.50", "7.5", "12.34", "50.00", "99.99", "100", "1234.56", "0.125", "3.3333", "48.00", "0"]
    for count in range(1, 61):
        for price in prices:
            for places in range(5):
                read = convert(pieces_order(), in_boxes(pack(count=str(count)), unit_price=price), places)
                exact = Fraction(Decimal(price)) / count * 10 ** places
                if read is None:
                    assert exact.denominator != 1, (price, count, places)
                else:
                    assert exact.denominator == 1, (price, count, places)
                    assert Decimal(read.unit_price.value) * count == Decimal(price), (price, count, places)
                    assert "e" not in read.unit_price.value.lower(), read.unit_price.value
                    decimals = -Decimal(read.unit_price.value).as_tuple().exponent
                    assert decimals <= max(places, -Decimal(price).as_tuple().exponent), (price, count, places, read.unit_price.value)


def test_an_amount_that_disagrees_puts_the_pack_size_in_doubt():
    """The practice line prints 100 boxes at 50,00 and an amount of 200,00, which is 4 boxes at 50,00: the amount disagrees with the
    quantity times the price in boxes (5000,00), so the pack size is in doubt, says so, and the line is not converted. A line whose
    amount agrees (4 boxes, 200,00), also with a discount or a price basis, is not in doubt, nor is a line that prints no amount."""
    case = case_named("p08_amount")
    doc, rows = reading_of(case)
    settled = settle(doc, rows)
    size = settled.lines[0].pack
    assert size is not None and size.count == "25" and size.doubt is not None
    assert "200,00" in size.doubt and "5000.00" in size.doubt and "amount" in size.doubt, size.doubt
    assert convert(order_line(case), settled.lines[0], 2) is None
    rows = drawn("Pos Artikel Aantal Eenheid Prijs Verpakking Bedrag", "1 KM-1 4 box 50,00 1 BOX = 25 PCS 200,00",
                 "2 KM-2 4 box 50,00 1 BOX = 25 PCS 190,00", "3 KM-3 400 box 0,50 per 100 1 BOX = 25 PCS 2,00",
                 "4 KM-4 4 box 60,00 5 % 1 BOX = 25 PCS 228,00", "5 KM-5 4 box 50,00 1 BOX = 25 PCS")
    discount = DocValue(value="5", text="5 %", source=source_of(row_at(rows, 5)))
    lines = [read_line(rows, number, str(number - 1), f"KM-{number - 1}", quantity, "box", price, basis=basis,
                       **({"discount_pct": discount} if number == 5 else {}))
             for number, quantity, price, basis in ((2, "4", "50,00", "1"), (3, "4", "50,00", "1"), (4, "400", "0,50", "100"),
                                                    (5, "4", "60,00", "1"), (6, "4", "50,00", "1"))]
    settled = settle(document_of(*lines), rows)
    assert [one.pack.doubt is None for one in settled.lines] == [True, False, True, True, True], [one.pack.doubt for one in settled.lines]
    assert "190,00" in settled.lines[1].pack.doubt and "200.00" in settled.lines[1].pack.doubt
    assert [convert(pieces_order(), one, 2) is not None for one in settled.lines] == [True, False, True, True, True]


def test_the_amount_is_checked_against_the_net_price_and_nothing_is_checked_on_a_value_that_cannot_be_relied_on():
    """A line that prints a net price beside its unit price has its amount checked against the net price (4 boxes at 57,00 are 228,00,
    not the 240,00 of the gross price); a line whose quantity is uncertain, or whose price is no number, has nothing to check, and a
    line stated in pieces is not checked against a pack at all (100 pieces at 2,00 are 200,00, and its 250,00 is no doubt of a pack size)."""
    rows = drawn("Pos Artikel Aantal Eenheid Prijs Netto Verpakking Bedrag", "1 KM-1 4 box 60,00 57,00 1 BOX = 25 PCS 228,00",
                 "2 KM-2 4 box 60,00 57,00 1 BOX = 25 PCS 240,00", "3 KM-3 4 box 50,00 1 BOX = 25 PCS 190,00",
                 "4 KM-4 4 box free 1 BOX = 25 PCS 190,00", "5 KM-5 100 st 2,00 1 BOX = 25 PCS 250,00")
    lines = [read_line(rows, number, str(number - 1), f"KM-{number - 1}", "100" if number == 6 else "4", "st" if number == 6 else "box", price,
                       **({"net_price": DocValue(value="57.00", text="57,00", source=source_of(row_at(rows, number)))} if number in (2, 3) else {}))
             for number, price in ((2, "60,00"), (3, "60,00"), (4, "50,00"), (5, "50,00"), (6, "2,00"))]
    lines[2].quantity.uncertain = True
    lines[3].unit_price.value = "free"
    settled = settle(document_of(*lines), rows)
    assert [one.pack.doubt is None for one in settled.lines] == [True, False, True, True, True], [one.pack.doubt for one in settled.lines]
    assert "240,00" in settled.lines[1].pack.doubt and "228.00" in settled.lines[1].pack.doubt


def test_a_value_whose_quote_stands_on_no_row_places_no_line():
    """A reading whose sources quote text that no row of the document holds places no line on a row, so nothing is read from a row for it,
    and with no line placed the table cannot be told, so a sentence is taken for no line either."""
    for name in ("p01_column", "p03_sentence"):
        doc, rows = reading_of(case_named(name))
        for value in (doc.lines[0].item_code, doc.lines[0].quantity, doc.lines[0].unit, doc.lines[0].unit_price):
            value.source = SourceRef(page=1, line=value.source.line, text="a line that is not on this page")
        assert settle(doc, rows).lines[0].pack is None, name


def test_a_converted_price_that_differs_is_still_seen_to_differ():
    """The practice line at 52,50 a box of 25 converts to 2,10 a piece, against the order's 2,00: the comparison flags the price as
    different, with both prices, and the converted value carries the printed text and its source. The quantity and the unit match."""
    case = case_named("p09_differs")
    doc, rows = reading_of(case)
    in_packs = settle(doc, rows).lines[0]
    order = order_line(case)
    converted = convert(order, in_packs, places_of(order))
    assert converted is not None and converted.unit_price.value == "2.10"
    [flag] = findings(converted, order).flags
    assert (flag.field, flag.detail, flag.po_value.value, flag.doc_value.value) == ("price", "different", "2.00", "2.10")
    assert (flag.doc_value.text, flag.doc_value.origin, flag.doc_value.source) == ("52,50", "pack", in_packs.unit_price.source)
    assert [match.field for match in findings(converted, order).matches if match.field in ("quantity", "unit")] == ["quantity", "unit"]


@pytest.mark.parametrize("case", PACK_CASES, ids=lambda case: case.name)
def test_every_practice_confirmation_ends_as_its_expected_rows_say(case):
    """The line that the comparison reads (the converted line when there is one, else the printed line) has the quantity, the unit and
    the price that aid/practice/packs/expected.csv gives for it: the three that convert to 100 pieces at 2,00, the one whose price
    differs at 2,10, and the five that stay in boxes as printed (no pack size, two sizes, half a box, a price that does not divide, an
    amount that disagrees); and a pack size is in doubt exactly where the expected reason says so."""
    wanted = [row for row in expected(PACKS) if row["file"] == f"{case.name}.pdf"]
    doc, rows = reading_of(case)
    settled = settle(doc, rows)
    for number, (settled_line, row) in enumerate(zip(settled.lines, wanted, strict=True)):
        order = order_line(case, number)
        read = convert(order, settled_line, places_of(order)) or settled_line
        assert (read.item_code.value, read.quantity.value, read.unit.value, read.unit_price.value) == (
            row["item_code"], row["quantity"], row["unit"], row["price"]), (case.name, number)
        assert (settled_line.pack is not None and settled_line.pack.doubt is not None) == ("in doubt" in row["reason"]), (case.name, number)


# --- units that do not fit, and the other values of a line ---

def test_units_that_do_not_fit_are_not_converted():
    """The pack size converts a line only when the line is stated in its pack unit and the order in pieces: a line in pieces, in another
    kind of pack, with no unit or an unreadable one, or an order in metres, in boxes or with no unit, gives None, and so does a price
    that is stated per piece (a basis such as "per st"). The same line with matching units converts."""
    order = pieces_order()
    assert convert(order, in_boxes(), 2) is not None                                             # the control: everything fits
    assert convert(order, in_boxes(unit="doos"), 2) is not None                                  # "doos" is a box
    unlisted = convert(line("KM-1", "100", "2.00", unit="st", basis="1"), in_boxes(), 2)         # an order whose unit is as printed, not "pc"
    assert unlisted is not None and unlisted.unit.value == "st"                                  # the converted unit is the order's own
    assert convert(order, in_boxes(unit="pc"), 2) is None                                        # already in pieces
    assert convert(order, in_boxes(unit="m"), 2) is None
    assert convert(order, in_boxes(unit="pak"), 2) is None                                       # a pack, where the pack size is of a box
    assert convert(order, in_boxes(pack(pack_unit="pack", text="VE 25 Stk")), 2) is None         # a box, where the pack size is of a pack
    assert convert(order, in_boxes(pack(pack_unit="pack", text="VE 25 Stk"), unit="ve"), 2) is not None
    assert convert(order, in_boxes(unit=None), 2) is None
    assert convert(order, in_boxes(unit=DocValue(value="box", uncertain=True)), 2) is None
    assert convert(order, in_boxes(quantity=None), 2) is None
    assert convert(line("KM-1", "100", "2.00", unit="m", basis="1"), in_boxes(), 2) is None      # an order in metres
    assert convert(line("KM-1", "100", "2.00", basis="1"), in_boxes(), 2) is None                # an order with no unit
    assert convert(line("KM-1", "100", "2.00", unit="doos", basis="1"), in_boxes(), 2) is None   # an order in boxes: nothing to convert to
    assert convert(order, in_boxes(PackSize(count="25", pack_unit="box", unit="m", text="1 BOX = 25 M")), 2) is None
    assert convert(order, in_boxes(price_basis=DocValue(value="1", text="per st")), 2) is None       # a price per piece, not per box
    assert convert(order, in_boxes(price_basis=DocValue(value="100", text="per 100 stuks")), 2) is None
    assert convert(order, in_boxes(unit_price=DocValue(value="50.00", text="50,00 / st")), 2) is None
    assert convert(order, in_boxes(price_basis=DocValue(value="1", text="per box")), 2) is not None
    assert convert(order, in_boxes().model_copy(update={"pack": None}), 2) is None
    assert convert(order, in_boxes(pack(doubt="two pack sizes")), 2) is None
    assert convert(order, in_boxes(quantity="many"), 2) is None                                  # numbers that are no numbers
    assert convert(order, in_boxes(unit_price="free"), 2) is None
    assert convert(order, in_boxes(quantity="1E+100"), 2) is None                                # and numbers no document prints
    assert convert(order, in_boxes(unit_price="1E+100"), 2) is None
    assert convert(order, in_boxes(pack(count="25.0")), 2) is None                               # a count that is no whole number
    assert convert(order, in_boxes(pack(count="0")), 2) is None
    for places in (-1, 61):
        with pytest.raises(ValueError):
            convert(order, in_boxes(), places)


def test_a_discount_stays_a_percentage_and_the_net_price_converts_too():
    """The discount stays what it is, a percentage of the unit price; a net price the line states converts like the unit price, and a
    line with a price that does not divide exactly, the unit price or the net price, is not converted."""
    read = convert(pieces_order(), in_boxes(pack(count="24"), unit_price="120.00", discount_pct=DocValue(value="5", text="5 %")), 2)
    assert (read.unit_price.value, read.discount_pct.value, read.net_price.value) == ("5.00", "5", None)
    both = in_boxes(pack(count="24"), unit_price="120.00", net_price=DocValue(value="114.00", text="114,00"))
    read = convert(pieces_order(), both, 2)
    assert (read.unit_price.value, read.net_price.value, read.net_price.origin, read.net_price.text) == ("5.00", "4.75", "pack", "114,00")
    assert convert(pieces_order(), in_boxes(pack(count="3"), unit_price="105.00", net_price=DocValue(value="100.00", text="100,00")), 2) is None
    assert convert(pieces_order(), in_boxes(pack(count="3"), unit_price="100.00", net_price=DocValue(value="90.00", text="90,00")), 2) is None


def test_a_value_the_reader_doubts_stays_doubted_after_the_conversion():
    """The converted values keep the mark of the printed ones: a quantity or a price the reader marked uncertain is uncertain still, so
    that the comparison leaves it to the buyer, and a line with nothing to convert (no price) converts its quantity and unit only."""
    doubted = in_boxes(quantity=DocValue(value="4", text="4", uncertain=True), unit_price=DocValue(value="50.00", uncertain=True))
    read = convert(pieces_order(), doubted, 2)
    assert (read.quantity.uncertain, read.unit_price.uncertain, read.unit.uncertain) == (True, True, False)
    no_price = convert(pieces_order(), in_boxes(unit_price=None), 2)
    assert (no_price.quantity.value, no_price.unit.value, no_price.unit_price.value) == ("100", "pc", None) and no_price.unit_price.origin is None


# --- where a pack size comes from, and when it counts ---

def test_a_pack_size_of_the_document_that_a_line_contradicts_is_in_doubt():
    """A sentence that states a pack size for every line in a pack unit counts for each of them, and is in doubt, for each, when a line of
    that pack unit states another (the line and the sentence both named); a line that states its own and agrees is not in doubt."""
    sentence = "Verpakt per doos van 25 st."
    rows = drawn("Orderbevestiging", sentence, "Pos Artikel Aantal Eenheid Prijs Verpakking", "1 KM-1 4 box 50,00",
                 "2 KM-2 2 box 40,00 1 BOX = 20 PCS", "3 KM-3 2 box 50,00 1 BOX = 25 PCS")
    lines = [read_line(rows, number, str(number - 3), code, quantity, "box", price)
             for number, code, quantity, price in ((4, "KM-1", "4", "50,00"), (5, "KM-2", "2", "40,00"), (6, "KM-3", "2", "50,00"))]
    settled = settle(document_of(*lines), rows)
    taken, own, agreeing = (one.pack for one in settled.lines)
    assert taken.text == "Verpakt per doos van 25 st" and taken.source == SourceRef(page=1, line=2, text=sentence)
    for size in (taken, own):
        assert size.doubt is not None and "Verpakt per doos van 25 st" in size.doubt and "1 BOX = 20 PCS" in size.doubt, size.doubt
    assert (own.count, agreeing.count, agreeing.doubt) == ("20", "25", None)
    assert [convert(pieces_order(), one, 2) is not None for one in settled.lines] == [False, False, True]
    # without the line that contradicts it, the sentence counts for every line in boxes, and for no line in another unit
    rows = drawn("Orderbevestiging", sentence, "Pos Artikel Aantal Eenheid Prijs", "1 KM-1 4 doos 50,00", "2 KM-2 6 st 2,00", "3 KM-3 2 pak 20,00")
    lines = [read_line(rows, number, str(number - 3), code, quantity, unit, price)
             for number, code, quantity, unit, price in ((4, "KM-1", "4", "doos", "50,00"), (5, "KM-2", "6", "st", "2,00"),
                                                         (6, "KM-3", "2", "pak", "20,00"))]
    settled = settle(document_of(*lines), rows)
    assert [(one.pack.count, one.pack.doubt) if one.pack else None for one in settled.lines] == [("25", None), None, None]


def test_a_sentence_on_another_page_counts_and_the_table_of_each_page_is_told_apart():
    """A page that holds no line speaks for the whole document, as the rows above and below the lines of any page do; a note between the
    lines of the second page (a row that no line owns, inside its table) does not, so that it cannot make a second size of the sentence."""
    rows = drawn("Orderbevestiging", "Pos Artikel Aantal Eenheid Prijs", "1 KM-1 4 doos 50,00") + drawn("Verpakt per doos van 25 st.", page=2)
    settled = settle(document_of(read_line(rows, 3, "1", "KM-1", "4", "doos", "50,00")), rows)
    assert settled.lines[0].pack == PackSize(count="25", pack_unit="box", unit="pc", text="Verpakt per doos van 25 st",
                                             source=SourceRef(page=2, line=1, text="Verpakt per doos van 25 st."), doubt=None)
    rows = (drawn("Orderbevestiging", "Pos Artikel Aantal Eenheid Prijs", "1 KM-1 4 doos 50,00")
            + drawn("Verpakt per doos van 20 st.", "2 KM-2 4 doos 40,00", "Let op: verpakt per doos van 25 st.", "3 KM-3 2 doos 40,00", page=2))
    lines = [read_line(rows, 3, "1", "KM-1", "4", "doos", "50,00"), read_line(rows, 2, "2", "KM-2", "4", "doos", "40,00", page=2),
             read_line(rows, 4, "3", "KM-3", "2", "doos", "40,00", page=2)]
    settled = settle(document_of(*lines), rows)
    assert [(one.pack.count, one.pack.source.page, one.pack.source.line, one.pack.doubt) for one in settled.lines] == [("20", 2, 1, None)] * 3


def test_two_sentences_with_different_pack_sizes_put_the_lines_in_doubt():
    rows = drawn("Verpakt per doos van 25 st.", "Pos Artikel Aantal Eenheid Prijs", "1 KM-1 4 doos 50,00", "Verpakt per doos van 20 st.")
    settled = settle(document_of(read_line(rows, 3, "1", "KM-1", "4", "doos", "50,00")), rows)
    size = settled.lines[0].pack
    assert size is not None and "doos van 25 st" in size.doubt and "doos van 20 st" in size.doubt, size
    assert convert(pieces_order(), settled.lines[0], 2) is None


def test_a_line_whose_row_states_two_sizes_is_in_doubt():
    rows = drawn("Pos Artikel Omschrijving Aantal Eenheid Prijs Verpakking", "1 KM-1 Moer, doos à 20 st 4 doos 50,00 1 BOX = 25 PCS")
    settled = settle(document_of(read_line(rows, 2, "1", "KM-1", "4", "doos", "50,00")), rows)
    size = settled.lines[0].pack
    assert size is not None and "doos à 20 st" in size.doubt and "1 BOX = 25 PCS" in size.doubt, size
    assert convert(pieces_order(), settled.lines[0], 2) is None


@pytest.mark.parametrize("case", PACK_CASES, ids=lambda case: case.name)
def test_the_price_basis_the_tests_assume_is_the_one_price_basis_settle_gives(case):
    """These tests give each practice line the price basis per one, assumed, as the LLM reader's settlement leaves a confirmation that
    states no basis. Here the reader's answer without a basis is settled by price_basis.settle itself, then by pack_size.settle, as
    read_supplier_document will chain them, and each line ends as it does in the tests above."""
    doc, rows = reading_of(case)
    for one in doc.lines:
        one.price_basis = DocValue()
    based = price_basis.settle(doc, rows)
    assert [one.price_basis for one in based.lines] == [DocValue(value="1", origin="assumed")] * len(case.lines)
    chained = settle(based, rows)
    direct = settle(reading_of(case)[0], rows)
    assert [one.pack for one in chained.lines] == [one.pack for one in direct.lines]
    for number, (one, other) in enumerate(zip(chained.lines, direct.lines)):
        order = order_line(case, number)
        assert convert(order, one, places_of(order)) == convert(order, other, places_of(order))


def test_a_line_that_prints_the_size_of_two_kinds_of_pack_takes_the_one_it_is_stated_in():
    """A row that prints the size of a box and of a pack (1 BOX = 25 PCS and 1 PAK = 5 PCS) states two sizes of two things, not two of
    one: the line takes the size of the pack unit it is stated in, a line in pieces takes the first, and none of them is in doubt."""
    rows = drawn("Pos Artikel Aantal Eenheid Prijs Verpakking", "1 KM-1 4 doos 50,00 1 PAK = 5 PCS 1 BOX = 25 PCS",
                 "2 KM-2 4 pak 10,00 1 PAK = 5 PCS 1 BOX = 25 PCS", "3 KM-3 4 st 2,00 1 PAK = 5 PCS 1 BOX = 25 PCS")
    lines = [read_line(rows, number, str(number - 1), f"KM-{number - 1}", "4", unit, price)
             for number, unit, price in ((2, "doos", "50,00"), (3, "pak", "10,00"), (4, "st", "2,00"))]
    settled = settle(document_of(*lines), rows)
    assert [(one.pack.pack_unit, one.pack.count, one.pack.doubt) for one in settled.lines] == [
        ("box", "25", None), ("pack", "5", None), ("pack", "5", None)]
    assert convert(pieces_order(), settled.lines[0], 2) is not None
    given = lines[0].model_copy(deep=True)                                     # the reader gives the box size of the same row as its field
    given.pack = pack(source=source_of(rows[1]))
    kept = settle(document_of(given), rows).lines[0].pack
    assert (kept.pack_unit, kept.count, kept.doubt) == ("box", "25", None)


def test_a_description_gives_the_pack_size_when_its_row_does_not_and_a_row_inside_the_table_is_no_sentence():
    """A pack size printed in the description of a line counts for that line, when the row it stands on is found beside its source, and
    a row that stands between two lines of the table (the rest of a description, a note) is no sentence for the whole document."""
    rows = drawn("Pos Artikel Omschrijving Aantal Eenheid Prijs", "1 KM-1 Moer M8, 4 doos 50,00", "doos à 25 st", "2 KM-2 Ring M8 4 doos 50,00")
    first = read_line(rows, 2, "1", "KM-1", "4", "doos", "50,00", description="Moer M8, doos à 25 st")
    second = read_line(rows, 4, "2", "KM-2", "4", "doos", "50,00", description="Ring M8")
    settled = settle(document_of(first, second), rows)
    assert settled.lines[0].pack == PackSize(count="25", pack_unit="box", unit="pc", text="doos à 25 st", source=source_of(rows[2]), doubt=None)
    assert settled.lines[1].pack is None
    uncertain = first.model_copy(deep=True)
    uncertain.description.uncertain = True                                                    # a description the reader doubts says nothing
    assert settle(document_of(uncertain, second), rows).lines[0].pack is None
    no_source = first.model_copy(deep=True)
    no_source.description.source = None
    assert settle(document_of(no_source, second), rows).lines[0].pack is None


def test_a_sentence_below_the_table_counts_and_a_generic_pack_is_for_packs_only():
    """A sentence under the last line counts as one above the table does. "Verpakt per 25 st" does not name the pack, so it is the pack
    size of lines stated in a "pack" (pak, VE), and never of lines in boxes."""
    rows = drawn("Pos Artikel Aantal Eenheid Prijs", "1 KM-1 4 doos 50,00", "2 KM-2 4 pak 10,00", "Verpakt per 25 st.", "Levering DAP Rotterdam")
    lines = [read_line(rows, 2, "1", "KM-1", "4", "doos", "50,00"), read_line(rows, 3, "2", "KM-2", "4", "pak", "10,00")]
    settled = settle(document_of(*lines), rows)
    assert settled.lines[0].pack is None
    assert settled.lines[1].pack == PackSize(count="25", pack_unit="pack", unit="pc", text="Verpakt per 25 st", source=source_of(rows[3]), doubt=None)
    rows = drawn("Pos Artikel Aantal Eenheid Prijs", "1 KM-1 4 doos 50,00", "Verpakt per doos van 25 st.")
    settled = settle(document_of(read_line(rows, 2, "1", "KM-1", "4", "doos", "50,00")), rows)
    assert settled.lines[0].pack.count == "25" and settled.lines[0].pack.source == source_of(rows[2])


def test_a_pack_size_of_the_reader_is_proven_where_it_is_printed():
    """The pack size the reader gives for a line (a later task adds the field to the reading) counts only when its text stands on the
    text row its source names (or the row before or after it), it reads as its parts, and the document has a text to prove it against;
    otherwise it is in doubt, with the reason in words, and never replaced by another."""
    case = case_named("p01_column")
    doc, rows = reading_of(case)
    good = pack(source=source_of(row_at(rows, 8)))

    def with_pack(size: PackSize) -> Document:
        given = doc.model_copy(deep=True)
        given.lines[0].pack = size
        return given

    assert settle(with_pack(good), rows).lines[0].pack == good
    above = good.model_copy(update={"source": source_of(row_at(rows, 7))})                       # the row above the one it stands on
    assert settle(with_pack(above), rows).lines[0].pack.doubt is None
    far = good.model_copy(update={"source": source_of(row_at(rows, 3))})
    assert "does not stand" in settle(with_pack(far), rows).lines[0].pack.doubt
    assert convert(order_line(case), settle(with_pack(far), rows).lines[0], 2) is None
    assert "no source" in settle(with_pack(good.model_copy(update={"source": None})), rows).lines[0].pack.doubt
    assert "no text" in settle(with_pack(good), []).lines[0].pack.doubt
    assert "does not read as" in settle(with_pack(good.model_copy(update={"count": "20"})), rows).lines[0].pack.doubt
    other = good.model_copy(update={"count": "20", "text": "1 BOX = 20 PCS"})                   # the reader's size against the row's
    doubt = settle(with_pack(other), rows).lines[0].pack.doubt
    assert "does not stand" in doubt and "1 BOX = 25 PCS" in doubt
    kept = good.model_copy(update={"doubt": "the supplier changed it"})
    assert settle(with_pack(kept), rows).lines[0].pack.doubt == "the supplier changed it"


def test_settle_gives_a_new_document_and_settles_to_itself():
    """settle never changes the document it is given, returns a document that is not a confirmation as it is, and settles a settled
    document to itself, with doubts, lines in other units and lines with no pack size alike."""
    for case in PACK_CASES:
        doc, rows = reading_of(case)
        before = doc.model_dump_json()
        once = settle(doc, rows)
        assert doc.model_dump_json() == before and once is not doc, case.name
        assert settle(once, rows) == once, case.name
    cart = Document(kind="cart", lines=[in_boxes()])
    assert settle(cart, []) is cart
    assert settle(document_of(), []) == document_of()


def test_a_document_without_text_rows_gives_no_pack_size():
    """Without text rows (a scan or a picture) nothing can be read from a row or proven: a line gets no pack size from its description."""
    doc, rows = reading_of(case_named("p02_description"))
    assert settle(doc, []) == doc and rows


# --- the schema ---

def test_a_line_without_a_pack_is_written_as_before():
    """DocLine.pack is left out of the JSON while it is None, as DocValue.origin is, so that a record written before the pack size, and
    every line that has none, stays byte for byte as it was."""
    plain = DocLine(line_id="1")
    assert plain.pack is None and "pack" not in plain.model_dump() and "pack" not in plain.model_dump(mode="json")
    assert "pack" not in json.loads(plain.model_dump_json())
    assert "pack" not in json.loads(Document(kind="confirmation", lines=[plain]).model_dump_json())["lines"][0]
    assert DocLine.model_validate(plain.model_dump(mode="json")) == plain


def test_a_pack_is_written_with_its_parts_and_read_back():
    size = PackSize(count="25", pack_unit="box", unit="pc", text="1 BOX = 25 PCS",
                    source=SourceRef(page=1, line=8, text="1 KM-3101 ... 1 BOX = 25 PCS"))
    written = DocLine(line_id="1", pack=size).model_dump(mode="json")
    assert written["pack"] == {"count": "25", "pack_unit": "box", "unit": "pc", "text": "1 BOX = 25 PCS",
                               "source": {"page": 1, "line": 8, "text": "1 KM-3101 ... 1 BOX = 25 PCS"}, "doubt": None}
    assert DocLine.model_validate(written) == DocLine(line_id="1", pack=size)
    assert PackSize(count="25", pack_unit="box", unit="pc", text="1 BOX = 25 PCS") == PackSize(
        count="25", pack_unit="box", unit="pc", text="1 BOX = 25 PCS", source=None, doubt=None)


def test_pack_is_a_word_of_origin():
    assert DocValue(value="100", origin="pack").model_dump(mode="json")["origin"] == "pack"
    assert [DocValue(origin=origin).origin for origin in ("title", "amount", "assumed", "pack")] == ["title", "amount", "assumed", "pack"]
    with pytest.raises(ValueError):
        DocValue(origin="column")


# --- the pack size on the searchable copy of a scan, the reasons a line does not convert, and the lines the pipeline reads in pieces (Task 6b) ---

def test_a_pack_size_that_only_text_recognition_read_is_in_doubt():
    """On the searchable copy of a scan, a pack size that no field of the reader gave and that stands on a line that only text recognition read
    (ocr_lines: the (page, line) of each such line, which the record of the copy lists) is in doubt, says so and does not convert: no second
    reading of the picture stands behind it, and a count misread as another could turn a price that differs into one that matches. The size the
    reader's own field gives, which the proof of the scan has checked against the picture, is no such size, and neither is one on a line of a text
    layer that stayed (a line the record does not list), or on a page that is no copy at all (no ocr_lines). A size in the description or in a
    sentence of the document counts as one on its line."""
    case = case_named("p01_column")
    doc, rows = reading_of(case)
    alone = settle(doc, rows, ocr_lines={(1, 8)}).lines[0]
    assert alone.pack.count == "25" and alone.pack.text == "1 BOX = 25 PCS" and alone.pack.source == source_of(row_at(rows, 8))
    assert "text recognition" in alone.pack.doubt and "1 BOX = 25 PCS" in alone.pack.doubt and "page 1, line 8" in alone.pack.doubt, alone.pack.doubt
    assert convert(order_line(case), alone, 2) is None
    for lines in (set(), {(1, 7)}, {(2, 8)}, frozenset({(1, 9)})):
        assert settle(doc, rows, ocr_lines=lines).lines[0].pack.doubt is None, lines
    assert settle(doc, rows, ocr_lines=None) == settle(doc, rows)
    given = doc.model_copy(deep=True)
    given.lines[0].pack = pack(source=source_of(row_at(rows, 8)))
    assert settle(given, rows, ocr_lines={(1, 8)}).lines[0].pack.doubt is None
    for name, place in (("p02_description", 8), ("p03_sentence", 7)):
        doc, rows = reading_of(case_named(name))
        assert "text recognition" in settle(doc, rows, ocr_lines={(1, place)}).lines[0].pack.doubt, name
        assert settle(doc, rows, ocr_lines={(1, 3)}).lines[0].pack.doubt is None, name
    again = settle(doc, rows, ocr_lines={(1, 7)})
    assert settle(again, rows, ocr_lines={(1, 7)}) == again


def test_settle_file_reads_the_rows_of_the_pdf_and_nothing_of_a_picture(tmp_path):
    """settle_file(doc, path) is settle with the text rows of the PDF at path (none for a picture file) and, for a searchable copy, the lines its
    record lists; a document that is no confirmation is returned as it is. The searchable copy itself is tested with the reader, which makes one."""
    case = case_named("p02_description")
    doc, rows = reading_of(case)
    path = PACKS / "p02_description.pdf"
    assert settle_file(doc, path) == settle(doc, rows) and settle_file(doc, path).lines[0].pack.count == "25"
    picture = tmp_path / "scan.png"
    picture.write_bytes(b"\x89PNG\r\n\x1a\n")
    given = doc.model_copy(deep=True)
    given.lines[0].pack = pack(source=source_of(row_at(rows, 8)))
    assert settle_file(doc, picture) == doc and "no text" in settle_file(given, picture).lines[0].pack.doubt
    cart = Document(kind="cart", lines=[in_boxes()])
    assert settle_file(cart, path) is cart
    copy = tmp_path / "copy.pdf"
    copy.write_bytes(path.read_bytes())
    copy.with_suffix(".ocr.json").write_text("not a record", encoding="utf-8")
    with pytest.raises(ValueError):                                          # a copy whose record is lost is no PDF with text
        settle_file(doc, copy)


def test_a_line_in_packs_that_does_not_convert_says_why_in_words():
    """refusal(po_line, line, places) is None for a line that converts and for a line there is nothing to convert (no pack size, a line in pieces,
    in another kind of pack, an order that is not in pieces); else it says in plain words why a line in packs with a pack size does not: the pack
    size is in doubt (its doubt is named), a price is stated per piece, the quantity is missing or comes to no whole number of pieces, or a price
    does not divide exactly at the precision of the order. convert gives None exactly when refusal does, or when there is nothing to convert."""
    order = pieces_order()
    assert refusal(order, in_boxes(), 2) is None and refusal(order, in_boxes(pack(doubt=None)), 2) is None
    assert refusal(order, in_boxes(None, unit="pc"), 2) is None
    assert refusal(order, in_boxes(unit="pc"), 2) is None                                     # already in pieces
    assert refusal(order, in_boxes(unit="pak"), 2) is None                                    # another kind of pack than the pack size's
    assert refusal(line("KM-1", "100", "2.00", unit="box", basis="1"), in_boxes(), 2) is None       # the order is stated in boxes too
    assert refusal(order, DocLine(line_id="1", unit=value_of("box"), quantity=value_of("4")), 2) is None        # no pack size at all
    doubted = in_boxes(pack(doubt="two pack sizes for article KM-1: 1 BOX = 25 PCS and 1 BOX = 20 PCS"))
    assert refusal(order, doubted, 2) == "the pack size is in doubt: two pack sizes for article KM-1: 1 BOX = 25 PCS and 1 BOX = 20 PCS"
    half = refusal(order, in_boxes(quantity="4.5"), 2)
    assert "4.5 box" in half and "25" in half and "112.5" in half and "no whole number of pieces" in half, half
    inexact = refusal(order, in_boxes(pack(count="3", text="1 BOX = 3 PCS"), unit_price="50.00"), 2)
    assert "50.00" in inexact and "3" in inexact and "not an exact price per piece" in inexact and "2 decimals" in inexact, inexact
    assert "3 decimals" in refusal(order, in_boxes(pack(count="3", text="1 BOX = 3 PCS"), unit_price="50.00"), 3)
    assert "net price" in refusal(order, in_boxes(unit_price="50.00", net_price="40.01"), 2)
    per_piece = refusal(order, in_boxes(price_basis=DocValue(value="1", text="per st")), 2)
    assert "per piece" in per_piece and "per st" in per_piece, per_piece
    assert "no quantity" in refusal(order, in_boxes(quantity=None), 2)
    assert "no quantity" in refusal(order, in_boxes(quantity=DocValue(value="four", text="vier")), 2)
    for refused in (doubted, in_boxes(quantity="4.5"), in_boxes(price_basis=DocValue(value="1", text="per st"))):
        assert convert(order, refused, 2) is None
    with pytest.raises(ValueError):
        refusal(order, in_boxes(), 61)


def documents_in_boxes(**fields: str | DocValue | None) -> tuple[Document, Document]:
    """A confirmation of two lines, KM-1 in boxes (4 boxes of 25 at 50,00) and KM-2 in pieces, and the order of 100 and 50 pieces they answer, with
    the same delivery date on every line."""
    order = po([line("KM-1", "100", "2.00", unit="pc", basis="1", date=DAY), line("KM-2", "50", "1.00", unit="pc", basis="1", date=DAY)])
    answer = confirmation([in_boxes(delivery_date=DAY, **fields), line("KM-2", "50", "1.00", unit="pc", basis="1", date=DAY)])
    return answer, order


def test_a_matched_pair_in_boxes_is_read_in_pieces_and_what_was_printed_is_kept():
    """in_pieces(doc, match, po) gives the document as the comparison reads it: the line of each matched pair that convert gives a line for is that
    line, in the order's unit, and every other line is as it was. The document it is given is not changed. The notes keep, for each converted line,
    the printed line with its pack size and the converted line, and the precision the price was exact at; the comparison of the document it gives
    finds the line the same as its order, where the comparison of the printed document does not."""
    answer, order = documents_in_boxes()
    match = match_lines(answer, order, NoDecider())
    before = answer.model_dump_json()
    read, notes = in_pieces(answer, match, order)
    assert answer.model_dump_json() == before and read is not answer
    assert [(one.line_id, one.quantity.value, one.unit.value, one.unit_price.value) for one in read.lines] == [
        ("1", "100", "pc", "2.00"), ("2", "50", "pc", "1.00")]
    assert read.lines[1] == answer.lines[1]
    assert (answer.lines[0].quantity.value, answer.lines[0].unit.value, answer.lines[0].unit_price.value) == ("4", "box", "50.00")
    assert notes == {"converted": [{"line_id": "1", "po_line_id": "1", "places": 2, "printed": answer.lines[0].model_dump(mode="json"),
                                    "converted": read.lines[0].model_dump(mode="json")}], "left": []}
    assert notes["converted"][0]["printed"]["pack"]["count"] == "25"
    found = compare(match, read, order, "confirmation")
    assert (found.flags, found.uncompared) == ([], [])
    assert read.lines[0].pack == answer.lines[0].pack and read.lines[0].quantity.origin == "pack"
    printed = compare(match, answer, order, "confirmation")
    assert sorted(item.reason for item in printed.uncompared) == ["unknown unit conversion", "unknown unit conversion"]


def test_in_pieces_converts_every_part_of_a_split_pair_and_leaves_what_is_not_compared_alone():
    """The parts of a split pair (several lines of the confirmation for one line of the order) convert each on its own, so that the quantities
    the comparison sums are in pieces; an uncertain pair, which the comparison does not compare, a line that answers no order line, and a line
    of an order that is not in pieces are left as they are."""
    order = po([line("KM-1", "100", "2.00", unit="pc", basis="1", date=DAY)])
    answer = confirmation([in_boxes(delivery_date=DAY, quantity="2"), in_boxes(delivery_date=DAY, quantity="2")])
    match = match_lines(answer, order, NoDecider())
    assert [pair.kind for pair in match.pairs] == ["split"]
    read, notes = in_pieces(answer, match, order)
    assert [one.quantity.value for one in read.lines] == ["50", "50"] and [item["line_id"] for item in notes["converted"]] == ["1", "2"]
    found = compare(match, read, order, "confirmation")
    assert (found.flags, found.uncompared) == ([], []) and ("quantity", ["1"], "100") in [(m.field, m.po_line_ids, m.value) for m in found.matches]
    two = po([line("KM-1", "100", "2.00", unit="pc", basis="1"), line("KM-1", "200", "2.00", unit="pc", basis="1")])
    unsure = confirmation([in_boxes()])
    match = match_lines(unsure, two, NoDecider())
    assert match.pairs == [] and len(match.uncertain) == 1
    assert in_pieces(unsure, match, two) == (unsure, {"converted": [], "left": []})
    extra = confirmation([in_boxes(item_code="KM-9")])
    match = match_lines(extra, order, NoDecider())
    assert match.extra_doc == ["1"] and in_pieces(extra, match, order) == (extra, {"converted": [], "left": []})
    boxes = po([line("KM-1", "4", "50.00", unit="box", basis="1")])
    answer = confirmation([in_boxes()])
    assert in_pieces(answer, match_lines(answer, boxes, NoDecider()), boxes) == (answer, {"converted": [], "left": []})


def test_in_pieces_reads_the_precision_of_the_order_and_says_why_a_line_was_left():
    """The price of a line converts at the precision the order prints it at, at least the cent (the comparison's own rule): 1,00 a box of 8 is
    0,125 a piece for an order that prints 0,125, and no exact price for one that prints 0,13; an order line without a price reads at the cent. A
    line with a pack size that does not convert is left as it is, and the notes name the reason and keep its pack size."""
    for price, converts in (("0.125", True), ("0.13", False), ("0.1250", True)):
        order = po([line("KM-1", "800", price, unit="pc", basis="1")])
        answer = confirmation([in_boxes(pack(count="8", text="1 BOX = 8 PCS"), quantity="100", unit_price="1.00")])
        read, notes = in_pieces(answer, match_lines(answer, order, NoDecider()), order)
        assert bool(notes["converted"]) is converts and bool(notes["left"]) is not converts, price
        if converts:
            assert (read.lines[0].quantity.value, read.lines[0].unit_price.value) == ("800", "0.125")
        else:
            assert read == answer and "not an exact price per piece" in notes["left"][0]["reason"] and "2 decimals" in notes["left"][0]["reason"]
            assert notes["left"][0]["line_id"] == "1" and notes["left"][0]["po_line_id"] == "1" and notes["left"][0]["pack"]["count"] == "8"
    unpriced = po([line("KM-1", "100", None, unit="pc", basis="1")])
    answer = confirmation([in_boxes()])
    read, notes = in_pieces(answer, match_lines(answer, unpriced, NoDecider()), unpriced)
    assert notes["converted"][0]["places"] == 2 and read.lines[0].quantity.value == "100"
    half = confirmation([in_boxes(quantity="4.5")])
    read, notes = in_pieces(half, match_lines(half, unpriced, NoDecider()), unpriced)
    assert read == half and "no whole number of pieces" in notes["left"][0]["reason"]


def test_a_part_of_a_combined_line_in_the_orders_unit_is_left_alone_and_a_part_in_boxes_still_converts():
    """Package P31's step for two order lines that a supplier confirms as one line (Task 13) splits that line before the matching into parts with ids
    such as "1.1" and "1.2", each answering its own order line, and the pack size converts after the matching, so it works on whatever lines the matching
    paired, by their ids. A part that is already in the order's unit (pieces), also where the document prints a pack size beside it, is left alone and is
    no entry of the notes: nothing is converted, nothing is left, and the comparison finds it the same as its order line. A part in boxes, with its pack
    size, converts as any line does, under its own id."""
    order = po([line("KM-1", "100", "2.00", unit="pc", basis="1", date=DAY), line("KM-1", "200", "2.00", unit="pc", basis="1", date=DAY),
                line("KM-2", "100", "2.00", unit="pc", basis="1", date=DAY)])
    parts = [in_boxes(item_code="KM-1", quantity="100", unit="pc", unit_price="2.00", delivery_date=DAY).model_copy(update={"line_id": "1.1"}),
             in_boxes(item_code="KM-1", quantity="200", unit="pc", unit_price="2.00", delivery_date=DAY).model_copy(update={"line_id": "1.2"}),
             in_boxes(item_code="KM-2", delivery_date=DAY).model_copy(update={"line_id": "2.1"})]
    answer = document_of(*parts)
    match = match_lines(answer, order, NoDecider())
    assert sorted((pair.po_line_ids[0], pair.doc_line_ids[0], pair.kind) for pair in match.pairs) == [("1", "1.1", "matched"), ("2", "1.2", "matched"),
                                                                                                    ("3", "2.1", "matched")]
    assert all(one.pack is not None for one in answer.lines[:2])                                 # the pack size is printed beside the parts in pieces
    read, notes = in_pieces(answer, match, order)
    assert read.lines[0] is answer.lines[0] and read.lines[1] is answer.lines[1]
    assert [item["line_id"] for item in notes["converted"]] == ["2.1"] and notes["left"] == []
    assert [(one.line_id, one.quantity.value, one.unit.value, one.unit_price.value) for one in read.lines] == [
        ("1.1", "100", "pc", "2.00"), ("1.2", "200", "pc", "2.00"), ("2.1", "100", "pc", "2.00")]
    found = compare(match, read, order, "confirmation")
    assert (found.flags, found.uncompared) == ([], [])
    alone, nothing = in_pieces(document_of(*parts[:2]), match_lines(document_of(*parts[:2]), po(order.lines[:2]), NoDecider()), po(order.lines[:2]))
    assert nothing == {"converted": [], "left": []} and alone.lines == answer.lines[:2]


@pytest.mark.parametrize("basis", ["0", "0.00", "-1", "-100", "abc"])
def test_a_line_whose_price_basis_is_not_a_positive_number_is_never_converted(basis):
    """Second reading of P31, finding 4: a line in boxes with the price basis "0" (or below zero, or no number) was converted, and the frozen
    comparison then divided by the basis and raised DivisionByZero, so that the whole case failed, where before the conversion the
    unit mismatch kept the line out of the price comparison. A price per no quantity, or per a negative one, is no price to convert:
    the line is never converted, it stays as read, with the reason in words (refusal, and the notes of in_pieces), and the comparison
    reads it as it read it before the setting existed, without an error; the same line with the basis "1" or "100" converts."""
    answer = document_of(in_boxes(price_basis=basis))
    order = po([pieces_order()])
    assert convert(order.lines[0], answer.lines[0], 2) is None
    assert "price basis" in refusal(order.lines[0], answer.lines[0], 2) and repr(basis) in refusal(order.lines[0], answer.lines[0], 2)
    match = match_lines(answer, order, NoDecider())
    read, notes = in_pieces(answer, match, order)
    assert read == answer and notes["converted"] == [] and [entry["line_id"] for entry in notes["left"]] == ["1"]
    assert compare(match, read, order, "confirmation") == compare(match, answer, order, "confirmation")
    for good in ("1", "100"):
        assert convert(order.lines[0], document_of(in_boxes(price_basis=good)).lines[0], 2) is not None, good
