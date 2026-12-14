"""Tests of the settlement of a confirmation's price bases and of the PO's fill (aid/readers/price_basis.py). The confirmations are
drawn here with the made-up generator's drawing primitives (aid/madeup/generate.py: Row, Text, pdf_bytes) in the forms the review
of P29 found, and read as the LLM reader reads an answer (supplier_llm._document, with its check of the quoted lines). Made-up data
only; no test calls a model."""
import pytest
from reportlab.pdfbase.pdfmetrics import stringWidth

from aid import schema
from aid.madeup.generate import BODY, BOLD, GAP, REGULAR, Row, Text, load_specs, pdf_bytes
from aid.readers.pdf_text import TextRow, extract_rows
from aid.readers.price_basis import _stands_in, fill_po_basis, settle
from aid.readers.supplier_llm import DECIMAL_COMMA, Reading, _document
from aid.readers.supplier_parser import detect_template, load_templates, read_with_template
from aid.schema import BasisDoubt, DocLine, DocValue, Document, SourceRef
from aid.tests.conftest import REPO_ROOT
from aid.tests.helpers import answer_from_spec

NOTHING = {"text": None, "source": None, "uncertain": False}            # a value the answer does not give
HEADER = ("po_reference", "version_hint", "supplier", "document_date", "currency", "incoterm", "capture_date")
FIELDS = ("item_code", "description", "quantity", "unit", "unit_price", "price_basis", "discount_pct", "net_price", "delivery_date")
DUTCH = ("Proefleverancier B.V.", "Orderbevestiging", "Uw inkooporder 250401", "Datum: 04-12-2026", "Valuta: EUR")
DUTCH_100 = ("Proefleverancier B.V.", "Orderbevestiging 100734", "Uw inkooporder 250401", "Datum: 04-12-2026", "Valuta: EUR")   # "100" in a number
GERMAN = ("Probelieferant GmbH", "Auftragsbestätigung", "Ihre Bestellung 250402", "Datum: 04.12.2026", "Währung: EUR")
ENGLISH = ("Trial Supplier Ltd", "Order confirmation", "Your PO 250403", "Date: 2026-12-04", "Currency: EUR")
SENTENCE = "All prices are in EUR per 1,000 pcs unless stated otherwise, delivery as of 15-12-2026."
ASSUMED = DocValue(value="1", origin="assumed")


# --- the confirmations, as rows of text ---

def right(x_end: float, text: str, font: str = REGULAR) -> Text:
    """A text whose right edge stands at x_end (from the left margin), as a table prints its numbers."""
    return Text(x_end - stringWidth(text, font, BODY), text, font)


def header(supplier: str, title: str, reference: str, date: str, currency: str) -> list[Row]:
    """Rows 1 to 5 of a confirmation's first page."""
    return [Row([Text(0, supplier, BOLD, 14)]), Row([Text(0, title, BOLD, 12)]), Row([Text(0, reference)]), Row([Text(0, date)]),
            Row([Text(0, currency)])]


def p29_form(junk: bool = False) -> list[list[Row]]:
    """A made-up form of the kind P29 describes, a basis only in the title of the price column: "Prijs/eenh." beside the unit
    column "Eenh.", over prices printed flush right, with the line amounts under "Bedrag". Row 6 holds the titles and rows 7 to 9 the
    lines; with junk, a row of other words lies between them ("Deellevering ... Levering per 15-12-2026", row 7) and the lines are
    rows 8 to 10."""
    titles = Row([Text(0, "Pos", BOLD), Text(25, "Artikel", BOLD), Text(85, "Omschrijving", BOLD), right(260, "Aantal", BOLD),
                  Text(270, "Eenh.", BOLD), Text(305, "Prijs/eenh.", BOLD), Text(375, "Bedrag", BOLD), Text(430, "Leverdatum", BOLD)],
                 gap=GAP, rule=True)
    between = [Row([Text(25, "Deellevering"), Text(280, "Levering per 15-12-2026")])] if junk else []
    lines = [Row([Text(0, pos), Text(25, code), Text(85, description), right(260, quantity), Text(270, "st"), right(365, price),
                  right(420, amount), Text(430, "15-12-2026")])
             for pos, code, description, quantity, price, amount in (("10", "PB-0101", "Bout M8x1,25", "100", "12,50", "1.250,00"),
                                                                     ("20", "PB-0102", "Moer M8", "250", "0,85", "212,50"),
                                                                     ("30", "PB-0103", "Ring 8,4 mm", "1.000", "0,12", "120,00"))]
    return [header(*DUTCH) + [titles, *between, *lines]]


def title_of_two_lines(amounts: tuple[str, str] = ("24,00", "22,50"), price: str = "Prijs") -> list[list[Row]]:
    """A title of two text lines, "Prijs" (row 6, or as given) over "per 100" (row 7): short words that do not reach over the prices
    printed flush right under them, with the unit column "Eenheid" close on their left. The lines are rows 8 and 9, their amounts per
    100 (or as given)."""
    titles = Row([Text(0, "Pos", BOLD), Text(25, "Artikel", BOLD), Text(85, "Omschrijving", BOLD), right(255, "Aantal", BOLD),
                  Text(262, "Eenheid", BOLD), Text(310, price, BOLD), Text(380, "Bedrag", BOLD), Text(430, "Leverdatum", BOLD)],
                 gap=GAP, rule=True)
    lines = [Row([Text(0, pos), Text(25, code), Text(85, description), right(255, quantity), Text(262, "st"), right(368, price),
                  right(425, amount), Text(430, "15-12-2026")])
             for (pos, code, description, quantity, price), amount in zip((("10", "PB-0701", "Kabelbinder 200 mm", "500", "4,80"),
                                                                            ("20", "PB-0702", "Kabelschoen 6 mm", "200", "11,25")), amounts)]
    return [header(*DUTCH) + [titles, Row([Text(310, "per 100", BOLD)]), *lines]]


TABLES = {"nl": (DUTCH, ("Pos", "Artikel", "Omschrijving", "Aantal", "Eenheid", "Bedrag", "Leverdatum"), "st", "15-12-2026"),
          "de": (GERMAN, ("Pos.", "Artikel-Nr.", "Bezeichnung", "Menge", "ME", "Betrag", "Termin"), "Stk", "KW 51"),
          "en": (ENGLISH, ("Line", "Item", "Description", "Qty", "Unit", "Amount", "Delivery"), "pcs", "week 51")}
UNIT_PRICE_LINES = [("10", "PB-2301", "Bout M8", "500", "4,80", "24,00"), ("20", "PB-2302", "Moer M8", "200", "11,25", "22,50")]   # per 100


def in_language(number: str, language: str) -> str:
    """A number of UNIT_PRICE_LINES as a confirmation in the language prints it: a decimal point in English."""
    return number.replace(",", ".") if language == "en" else number


def a_unit_price_over_a_number(language: str, price: str, second: str, amounts: bool) -> list[list[Row]]:
    """A title of two text lines in `language`: `price`, a word for the price of one unit ("Unit price", "Prijs/eenh."), in the row
    of the titles (row 6) over `second`, which states a number ("(per 100)", "je 100 Stk", row 7), over prices printed flush right;
    the lines of UNIT_PRICE_LINES in rows 8 and 9, priced per 100, with their amounts or without amounts."""
    head, words, unit, day = TABLES[language]
    titles = Row([Text(0, words[0], BOLD), Text(28, words[1], BOLD), Text(90, words[2], BOLD), right(255, words[3], BOLD),
                  Text(262, words[4], BOLD), Text(310, price, BOLD), *([Text(390, words[5], BOLD)] if amounts else []),
                  Text(445, words[6], BOLD)], gap=GAP, rule=True)
    lines = [Row([Text(0, pos), Text(28, code), Text(90, description), right(255, quantity), Text(262, unit),
                  right(368, in_language(each, language)), *([right(435, in_language(amount, language))] if amounts else []),
                  Text(445, day)])
             for pos, code, description, quantity, each, amount in UNIT_PRICE_LINES]
    return [header(*head) + [titles, Row([Text(310, second, BOLD)]), *lines]]


def german_under_a_row(over: Row, price_title: str = "Preis", amounts: bool = False, gap: float = 0) -> list[list[Row]]:
    """German, a row `over` right above the column titles (row 6), as close to them as the titles stand to the first line, or with
    `gap` above the titles and under them; the titles (row 7), the price column `price_title` over prices printed flush right; and
    two lines priced per one (rows 8 and 9), with their amounts under "Betrag" or without amounts."""
    titles = Row([Text(0, "Pos.", BOLD), Text(28, "Artikel-Nr.", BOLD), Text(90, "Bezeichnung", BOLD), right(250, "Menge", BOLD),
                  Text(258, "ME", BOLD), Text(300, price_title, BOLD), *([Text(395, "Betrag", BOLD)] if amounts else []),
                  Text(450, "Termin", BOLD)], gap=gap, rule=True)
    lines = [Row([Text(0, pos), Text(28, code), Text(90, description), right(250, quantity), Text(258, "Stk"), right(380, price),
                  *([right(440, amount)] if amounts else []), Text(450, "KW 51")], gap=gap if pos == "10" else 0)
             for pos, code, description, quantity, price, amount in (("10", "PB-1901", "Schraube M6", "250", "4,80", "1.200,00"),
                                                                     ("20", "PB-1902", "Mutter M6", "2.000", "0,85", "1.700,00"))]
    return [header(*GERMAN) + [over, titles, *lines]]


def dutch_under_a_sentence(sentence: str, word: str, amounts: bool) -> list[list[Row]]:
    """Dutch, a sentence right above the column titles (row 6), as close to them as the titles stand to the first line, with its
    `word` printed over the price column "Prijs"; the titles (row 7) and two lines priced per 100 (rows 8 and 9), with their amounts
    under "Bedrag" or without amounts."""
    titles = Row([Text(0, "Pos", BOLD), Text(25, "Artikel", BOLD), Text(85, "Omschrijving", BOLD), right(260, "Aantal", BOLD),
                  Text(270, "Eenheid", BOLD), Text(310, "Prijs", BOLD), *([Text(395, "Bedrag", BOLD)] if amounts else []),
                  Text(450, "Leverdatum", BOLD)], rule=True)
    lines = [Row([Text(0, pos), Text(25, code), Text(85, description), right(260, quantity), Text(270, "st"), right(385, price),
                  *([right(440, amount)] if amounts else []), Text(450, "15-12-2026")])
             for pos, code, description, quantity, price, amount in (("10", "PB-1903", "Bout M8", "250", "12,50", "31,25"),
                                                                     ("20", "PB-1904", "Moer M8", "2.000", "0,85", "17,00"))]
    start = 312 - stringWidth(sentence[:sentence.index(word)], REGULAR, BODY)
    return [header(*DUTCH) + [Row([Text(start, sentence)], gap=GAP), titles, *lines]]


def unit_beside_the_price(unit_title: str, price_title: str, title_align: str, prices: str = "left", amounts: bool = False,
                          description: str = "Schroef M6", unit: str = "st") -> list[list[Row]]:
    """A unit column titled `unit_title` (from 262) right beside the price column (from 300 to 400), whose title `price_title` is
    printed from the column's left edge, centred or right-aligned, over prices printed flush left or flush right; the titles in row 6
    and two lines priced per 100 in rows 7 and 8 (the first described as `description`, the unit printed as `unit`), with their
    amounts under "Bedrag" or without amounts."""
    start, end = 300, 400
    width = stringWidth(price_title, BOLD, BODY)
    x = {"left": start, "centre": start + (end - 10 - start - width) / 2, "right": end - 10 - width}[title_align]
    titles = Row([Text(0, "Pos.", BOLD), Text(28, "Artikel", BOLD), Text(90, "Omschrijving", BOLD), right(250, "Aantal", BOLD),
                  Text(262, unit_title, BOLD), Text(x, price_title, BOLD), *([Text(end, "Bedrag", BOLD)] if amounts else []),
                  Text(460, "Datum", BOLD)], gap=GAP, rule=True)
    lines = [Row([Text(0, pos), Text(28, code), Text(90, text), right(250, quantity), Text(262, unit),
                  Text(start, price) if prices == "left" else right(end - 10, price), *([Text(end, amount)] if amounts else []),
                  Text(460, "KW 51")])
             for pos, code, text, quantity, price, amount in (("10", "PB-2101", description, "250", "4,80", "12,00"),
                                                              ("20", "PB-2102", "Moer M6", "2.000", "0,85", "17,00"))]
    return [header(*DUTCH) + [titles, *lines]]


def quantity_beside_the_price(quantity: str) -> list[list[Row]]:
    """German, no unit column: the quantity column titled "Menge (Stk)" (from 200, its numbers flush right at 280) right beside the
    price column, whose title "Preis/100" is centred over prices printed flush left (from 300); the titles in row 6 and line 10 in
    row 7, with `quantity` pieces and no amount."""
    width = stringWidth("Preis/100", BOLD, BODY)
    titles = Row([Text(0, "Pos.", BOLD), Text(28, "Artikel-Nr.", BOLD), Text(90, "Bezeichnung", BOLD), Text(200, "Menge (Stk)", BOLD),
                  Text(300 + (90 - width) / 2, "Preis/100", BOLD), Text(460, "Termin", BOLD)], gap=GAP, rule=True)
    return [header(*GERMAN) + [titles, Row([Text(0, "10"), Text(28, "PB-2103"), Text(90, "Schraube M6"), right(280, quantity),
                                            Text(300, "4,80"), Text(460, "KW 51")])]]


def a_price_cell_with_its_basis(quantity: str) -> list[list[Row]]:
    """German, the short title "Preis/100" printed from the left edge of the price column (row 6) over a price printed flush right
    that overlaps no title and prints its basis after it, "4,80 / 100"; line 10 (row 7) is of `quantity` pieces, without an
    amount."""
    titles = Row([Text(0, "Pos.", BOLD), Text(28, "Artikel-Nr.", BOLD), Text(90, "Bezeichnung", BOLD), right(250, "Menge", BOLD),
                  Text(262, "ME", BOLD), Text(300, "Preis/100", BOLD), Text(440, "Termin", BOLD)], gap=GAP, rule=True)
    return [header(*GERMAN) + [titles, Row([Text(0, "10"), Text(28, "PB-2401"), Text(90, "Schraube M6"), right(250, quantity),
                                            Text(262, "Stk"), right(380, "4,80"), Text(384, "/ 100"), Text(440, "KW 51")])]]


def a_price_title_last() -> list[list[Row]]:
    """Dutch, the short title "Prijs/100", the last title of its row, printed from the left edge of the price column (row 6) over
    prices printed flush right that overlap no title; right of each price, without a title, its delivery day "15-12-2026". Line 10
    (row 7) is of 15 pieces and line 20 (row 8) of 12, without amounts."""
    titles = Row([Text(0, "Pos.", BOLD), Text(28, "Artikel", BOLD), Text(90, "Omschrijving", BOLD), right(250, "Aantal", BOLD),
                  Text(262, "Eenh.", BOLD), Text(300, "Prijs/100", BOLD)], gap=GAP, rule=True)
    return [header(*DUTCH) + [titles] + [Row([Text(0, pos), Text(28, code), Text(90, description), right(250, quantity), Text(262, "st"),
                                              right(385, price), Text(460, "15-12-2026")])
                                         for pos, code, description, quantity, price in (("10", "PB-2402", "Pomp DN15", "15", "4,80"),
                                                                                          ("20", "PB-2403", "Klep DN15", "12", "0,85"))]]


def german_on_two_pages() -> list[list[Row]]:
    """German, over two pages: the price column's title "Preis je 100 Stück" (row 6), a discount and a net price on each line (rows 7
    and 8). Page 2 does not repeat the titles: its first row is a page header whose "Seite 2/2" stands over the price column, and its
    second the line."""
    titles = Row([Text(0, "Pos.", BOLD), Text(28, "Artikel-Nr.", BOLD), Text(90, "Bezeichnung", BOLD), right(250, "Menge", BOLD),
                  Text(258, "ME", BOLD), Text(285, "Preis je 100 Stück", BOLD), Text(375, "Rabatt", BOLD), Text(412, "Netto", BOLD),
                  Text(450, "Termin", BOLD)], gap=GAP, rule=True)

    def line(pos: str, code: str, description: str, quantity: str, price: str, net: str, day: str) -> Row:
        return Row([Text(0, pos), Text(28, code), Text(90, description), right(250, quantity), Text(258, "Stk"), right(355, price),
                    right(400, "3 %"), right(440, net), Text(450, day)])
    first = header(*GERMAN) + [titles, line("10", "PB-0201", "Sechskantschraube M6", "1.000", "4,80", "4,66", "KW 51"),
                               line("20", "PB-0202", "Unterlegscheibe 6,4", "2.000", "1,20", "1,16", "KW 51")]
    second = [Row([Text(0, "Auftragsbestätigung 250402"), Text(300, "Seite 2/2")]), line("30", "PB-0203", "Mutter M6", "500", "2,10", "2,04",
                                                                                        "18.12.2026")]
    return [first, second]


def english_with_a_sentence(sentence: str = SENTENCE, amounts: tuple[str, str] | None = ("72.50", "92.00"),
                            price_title: str = "Price") -> list[list[Row]]:
    """English: a sentence over the table that states the basis for every line (row 6), the price column's title "Price" (or as
    given, row 7) left of prices printed flush right, the lines in rows 8 and 9, with their amounts (per 1,000, or as given) under
    "Amount" or without amounts."""
    titles = Row([Text(0, "Line", BOLD), Text(30, "Item", BOLD), Text(90, "Description", BOLD), right(255, "Qty", BOLD), Text(262, "Unit", BOLD),
                  Text(300, price_title, BOLD), *([Text(380, "Amount", BOLD)] if amounts else []), Text(440, "Delivery", BOLD)], gap=GAP, rule=True)
    lines = [Row([Text(0, pos), Text(30, code), Text(90, description), right(255, quantity), Text(262, "pcs"), right(360, price),
                  *([right(430, amount)] if amount else []), Text(440, day)])
             for (pos, code, description, quantity, price, day), amount in zip(
                 (("1", "PB-0301", "Spring washer M5", "5,000", "14.50", "2026-12-18"),
                  ("2", "PB-0302", "Hex nut M5", "10,000", "9.20", "week 51")), amounts or (None, None))]
    return [header(*ENGLISH) + [Row([Text(0, sentence)], gap=GAP), titles, *lines]]


def english_with_a_wrapped_note() -> list[list[Row]]:
    """The table of english_with_a_sentence without its sentence (the titles in row 6, the lines with their amounts per 1,000 in rows
    7 and 8), and under it a note that states the basis, wrapped over two rows: "All prices are in EUR per" (row 9) and "1,000 pcs
    unless stated otherwise." (row 10)."""
    [page] = english_with_a_sentence()
    return [page[:5] + page[6:] + [Row([Text(0, "All prices are in EUR per")], gap=GAP), Row([Text(0, "1,000 pcs unless stated otherwise.")])]]


def no_title_row(over: str = "Levering per 15-12-2026") -> list[list[Row]]:
    """No row of titles: right above the line (row 7) a row with a label and other words over the price column (row 6). The
    description holds "M8x1,25"; the line prints no amount."""
    return [header(*DUTCH) + [Row([Text(0, "Referentie: PB04"), Text(280, over)], gap=GAP),
                              Row([Text(0, "10"), Text(25, "PB-0401"), Text(85, "Draadeind M8x1,25"), right(255, "10"), Text(262, "st"),
                                   right(350, "12,50"), Text(430, "15-12-2026")])]]


def german_net_price() -> list[list[Row]]:
    """German, "Preis" (row 6) over a unit price, then a discount and the net price 4,66 that 100 pieces at 4,80 less 3 % make per
    piece (row 7); no amount."""
    titles = Row([Text(0, "Pos.", BOLD), Text(28, "Artikel-Nr.", BOLD), Text(90, "Bezeichnung", BOLD), right(250, "Menge", BOLD),
                  Text(258, "ME", BOLD), Text(290, "Preis", BOLD), Text(345, "Rabatt", BOLD), Text(390, "Netto", BOLD),
                  Text(450, "Termin", BOLD)], gap=GAP, rule=True)
    return [header(*GERMAN) + [titles, Row([Text(0, "10"), Text(28, "PB-0501"), Text(90, "Schraube M5"), right(250, "100"),
                                            Text(258, "Stk"), right(330, "4,80"), right(370, "3 %"), right(420, "4,66"), Text(450, "KW 51")])]]


def german_short_date() -> list[list[Row]]:
    """German, a delivery day without its year right of the price, "18.12." (row 7) and "18.12" (row 8), which is what 151 at 12,00
    make per 100; no amount."""
    titles = Row([Text(0, "Pos.", BOLD), Text(28, "Artikel-Nr.", BOLD), Text(90, "Bezeichnung", BOLD), right(250, "Menge", BOLD),
                  Text(258, "ME", BOLD), Text(290, "Preis", BOLD), Text(360, "Liefertermin", BOLD)], gap=GAP, rule=True)
    return [header(*GERMAN) + [titles] + [Row([Text(0, pos), Text(28, code), Text(90, "Federring A6"), right(250, "151"), Text(258, "Stk"),
                                               right(330, "12,00"), Text(360, day)])
                                          for pos, code, day in (("10", "PB-0601", "18.12."), ("20", "PB-0602", "18.12"))]]


def german_net_and_amount() -> list[list[Row]]:
    """German, a net price that prints the unit price again (no discount) between the price and the line amount 480,00 of 100 at
    4,80 per one (row 7)."""
    titles = Row([Text(0, "Pos.", BOLD), Text(28, "Artikel-Nr.", BOLD), Text(90, "Bezeichnung", BOLD), right(250, "Menge", BOLD),
                  Text(258, "ME", BOLD), Text(285, "Preis", BOLD), Text(330, "Netto", BOLD), Text(380, "Betrag", BOLD),
                  Text(450, "Termin", BOLD)], gap=GAP, rule=True)
    return [header(*GERMAN) + [titles, Row([Text(0, "10"), Text(28, "PB-0502"), Text(90, "Schraube M6"), right(250, "100"),
                                            Text(258, "Stk"), right(320, "4,80"), right(365, "4,80"), right(430, "480,00"),
                                            Text(450, "KW 51")])]]


def dutch_with_vat() -> list[list[Row]]:
    """A VAT column between the price and the line amount: "21,00 %" (row 7) and "21,00%" (row 8), which is what 100 at 0,21 make per
    one, while the amounts 0,21 are per 100."""
    titles = Row([Text(0, "Pos", BOLD), Text(25, "Artikel", BOLD), Text(85, "Omschrijving", BOLD), right(255, "Aantal", BOLD),
                  Text(262, "Eenheid", BOLD), Text(310, "Prijs", BOLD), Text(370, "Btw", BOLD), Text(410, "Bedrag", BOLD),
                  Text(460, "Leverdatum", BOLD)], gap=GAP, rule=True)
    return [header(*DUTCH) + [titles] + [Row([Text(0, pos), Text(25, code), Text(85, "Afdichtring 12 mm"), right(255, "100"), Text(262, "st"),
                                              right(360, "0,21"), right(400, vat), right(455, "0,21"), Text(460, "15-12-2026")])
                                         for pos, code, vat in (("10", "PB-1501", "21,00 %"), ("20", "PB-1502", "21,00%"))]]


def quantity_again() -> list[list[Row]]:
    """A column "Geleverd" right of the price that prints the quantity again, with two decimals (row 7): 12 at 100,00 make 12,00 per
    100."""
    titles = Row([Text(0, "Pos", BOLD), Text(25, "Artikel", BOLD), Text(85, "Omschrijving", BOLD), right(255, "Aantal", BOLD),
                  Text(262, "Eenheid", BOLD), Text(310, "Prijs", BOLD), Text(375, "Geleverd", BOLD), Text(440, "Leverdatum", BOLD)],
                 gap=GAP, rule=True)
    return [header(*DUTCH) + [titles, Row([Text(0, "10"), Text(25, "PB-1601"), Text(85, "Pomp DN15"), right(255, "12"), Text(262, "st"),
                                           right(360, "100,00"), right(415, "12,00"), Text(440, "15-12-2026")])]]


def per_100_under_another_column() -> list[list[Row]]:
    """A second title line "per 100" (row 7) under the column "Verpakking", nothing under "Prijs" (row 6); the line is row 8."""
    titles = Row([Text(0, "Pos", BOLD), Text(25, "Artikel", BOLD), Text(85, "Omschrijving", BOLD), right(250, "Aantal", BOLD),
                  Text(258, "Verpakking", BOLD), Text(320, "Prijs", BOLD), Text(390, "Leverdatum", BOLD)], gap=GAP, rule=True)
    return [header(*DUTCH) + [titles, Row([Text(258, "per 100", BOLD)]),
                              Row([Text(0, "10"), Text(25, "PB-1001"), Text(85, "Pen 6x30"), right(250, "500"), Text(258, "doos"),
                                   right(375, "0,35"), Text(390, "15-12-2026")])]]


def two_price_titles(price: str = "Prijs/100") -> list[list[Row]]:
    """Two price columns whose titles state two bases: "Prijs/100" (or as given) over the unit price and "Netto/1000" over the net
    price (row 6); the line is row 7."""
    titles = Row([Text(0, "Pos", BOLD), Text(25, "Artikel", BOLD), Text(85, "Omschrijving", BOLD), right(255, "Aantal", BOLD),
                  Text(262, "Eenheid", BOLD), Text(305, price, BOLD), Text(355, "Korting", BOLD), Text(400, "Netto/1000", BOLD),
                  Text(460, "Leverdatum", BOLD)], gap=GAP, rule=True)
    return [header(*DUTCH) + [titles, Row([Text(0, "10"), Text(25, "PB-1101"), Text(85, "Bout M12"), right(255, "50"), Text(262, "st"),
                                           right(345, "12,50"), right(390, "10 %"), right(450, "11,25"), Text(460, "15-12-2026")])]]


def per_column(lines: list[tuple[str, ...]], amounts: bool, head: tuple[str, ...] = DUTCH) -> list[list[Row]]:
    """A Dutch table with a Per column, its cell left empty where a line prints no basis, and with amounts the line amounts under
    "Bedrag": the header rows of `head`, the titles in row 6 and the lines from row 7, each (number, code, description, quantity,
    price, Per cell, amount)."""
    titles = Row([Text(0, "Pos", BOLD), Text(25, "Artikel", BOLD), Text(85, "Omschrijving", BOLD), right(255, "Aantal", BOLD),
                  Text(262, "Eenheid", BOLD), Text(310, "Prijs", BOLD), Text(375, "Per", BOLD),
                  *([Text(400, "Bedrag", BOLD)] if amounts else []), Text(450, "Leverdatum", BOLD)], gap=GAP, rule=True)
    rows = [Row([Text(0, pos), Text(25, code), Text(85, description), right(255, quantity), Text(262, "st"), right(360, price),
                 *([Text(375, per)] if per else []), *([right(445, amount)] if amounts else []), Text(450, "15-12-2026")])
            for pos, code, description, quantity, price, per, amount in lines]
    return [header(*head) + [titles, *rows]]


def german_title_100() -> list[list[Row]]:
    """German, the price column titled "Preis je 100 Stück" (row 6) over two lines without amounts (rows 7 and 8), the first of 100
    pieces: "100" stands on the title row and on the first line's row."""
    titles = Row([Text(0, "Pos.", BOLD), Text(28, "Artikel-Nr.", BOLD), Text(90, "Bezeichnung", BOLD), right(250, "Menge", BOLD),
                  Text(258, "ME", BOLD), Text(285, "Preis je 100 Stück", BOLD), Text(410, "Termin", BOLD)], gap=GAP, rule=True)
    return [header(*GERMAN) + [titles] + [Row([Text(0, pos), Text(28, code), Text(90, description), right(250, quantity), Text(258, "Stk"),
                                               right(355, price), Text(410, "KW 51")])
                                          for pos, code, description, quantity, price in (
                                              ("10", "PB-1701", "Sechskantschraube M6", "100", "4,80"),
                                              ("20", "PB-1702", "Unterlegscheibe 6,4", "2.000", "1,20"))]]


CARRIED = [("10", "PB-0801", "Bout M10", "200", "18,40", "100", "36,80"), ("20", "PB-0802", "Moer M10", "200", "0,22", "", "0,44"),
           ("30", "PB-0803", "Ring M10", "300", "1,10", "", "330,00")]      # 0,44 is 200 x 0,22 per 100, 330,00 is 300 x 1,10 per 1
ON_THE_LINE = [("10", "PB-1301", "Bout M6", "100", "4,80", "1", "4,80"), ("20", "PB-1302", "Moer M6", "100", "4,80", "", "4,80")]
QUANTITY_IS_BASIS = [("10", "PB-1801", "Bout M6", "100", "4,80", "100", "4,80"), ("20", "PB-1802", "Moer M6", "100", "4,80", "", "4,80")]


# --- reading them as the LLM reader does ---

def drawn(tmp_path, name: str, pages: list[list[Row]]) -> list[TextRow]:
    """The rows of the confirmation drawn as name.pdf under tmp_path."""
    pdf = tmp_path / f"{name}.pdf"
    pdf.write_bytes(pdf_bytes(pages, name))
    return extract_rows(pdf)


def source(rows: list[TextRow], row: int, page: int = 1, line: int | None = None) -> SourceRef:
    """The source that cites row `row` of `page` with its text, and with the line number `line` (the row's own by default)."""
    found = next(r for r in rows if (r.line.page, r.line.line) == (page, row))
    return SourceRef(page=page, line=line or row, text=found.line.text)


def cited(rows: list[TextRow], text: str, row: int, page: int = 1, line: int | None = None) -> dict:
    """A value of the answer: its text, and as its source the text of row `row` of `page` with the line number `line` the model gives."""
    return {"text": text, "source": source(rows, row, page, line).model_dump(), "uncertain": False}


def short(text: str, line: int, page: int = 1) -> dict:
    """A value of the answer quoted short: its source quotes the value's own text instead of the whole line, with the line number
    `line` the model gives."""
    return {"text": text, "source": SourceRef(page=page, line=line, text=text).model_dump(), "uncertain": False}


def line(rows: list[TextRow], line_id: str, row: int, code: str, quantity: str, price: str, *, page: int = 1, unit: str = "st",
         **given: dict) -> dict:
    """A line of the answer: its code, quantity, unit and unit price cited on its own row, and any other field as `given`."""
    values = {name: cited(rows, text, row, page) for name, text in (("item_code", code), ("quantity", quantity), ("unit", unit),
                                                                     ("unit_price", price))} | given
    return {"line_id": line_id, **{name: values.get(name, NOTHING) for name in FIELDS}}


def read(rows: list[TextRow], lines: list[dict], language: str = "nl") -> Document:
    """The confirmation as the LLM reader makes it of an answer with these lines before the settlement: each value worked out from
    its text and checked against the text lines of `rows` (none for a scan)."""
    reading = Reading.model_validate({"language": language, **{name: NOTHING for name in HEADER}, "lines": lines})
    return _document(reading, "confirmation", DECIMAL_COMMA[language], [row.line for row in rows], source_file="drawn.pdf", pages=1,
                     reader="llm:test:v2")


def bases(doc: Document) -> list[DocValue]:
    return [line.price_basis for line in doc.lines]


@pytest.fixture
def eenh(monkeypatch):
    """"eenh" read as a word for one unit, as the branch of the practice documents adds it to aid/schema.py."""
    monkeypatch.setattr(schema, "_PER_ONE", schema._PER_ONE | {"eenh"})


# --- where a value stands ---

def test_a_short_quote_stands_on_the_row_nearest_the_line_it_cites(tmp_path):
    """A model that quotes a value's own text instead of its line: of the rows of the page that hold the quote, the value stands on
    the one nearest the line it cites, that line itself first. Line 20's basis "100", carried from line 10 and quoted short on its
    own line, stands on line 10's row, not on the document's title "Orderbevestiging 100734" higher up: it is not placed, and stays
    uncertain. A quantity of 100 quoted short stands on its own row, not on the title row "Preis je 100 Stück", which so still
    holds the titles: its basis counts for every line, also for one the reader gave it to."""
    rows = drawn(tmp_path, "carried", per_column(CARRIED, amounts=False, head=DUTCH_100))
    doc = read(rows, [line(rows, "10", 7, "PB-0801", "200", "18,40", price_basis=cited(rows, "100", 7)),
                      line(rows, "20", 8, "PB-0802", "200", "0,22", price_basis=short("100", 8))])
    assert not doc.lines[1].price_basis.uncertain                       # the quote check finds "100" around line 20's row
    assert bases(settle(doc, rows)) == [doc.lines[0].price_basis, doc.lines[1].price_basis.model_copy(update={"uncertain": True})]
    rows = drawn(tmp_path, "title_100", german_title_100())
    title = DocValue(value="100", text="Preis je 100 Stück", source=source(rows, 6), origin="title")
    hundred = line(rows, "10", 7, "PB-1701", "100", "4,80", unit="Stk") | {"quantity": short("100", 7)}
    doc = read(rows, [hundred, line(rows, "20", 8, "PB-1702", "2.000", "1,20", unit="Stk")], "de")
    assert bases(settle(doc, rows)) == [title, title]
    read_title = cited(rows, "Preis je 100 Stück", 6)
    doc = read(rows, [hundred | {"price_basis": read_title}, line(rows, "20", 8, "PB-1702", "2.000", "1,20", unit="Stk", price_basis=read_title)],
               "de")
    assert bases(settle(doc, rows)) == [title, title]


def unfound(text: str, line: int, quote: str) -> dict:
    """A value of the answer whose source quotes a text that no row of the page holds, with the line number `line` the model gives."""
    return {"text": text, "source": SourceRef(page=1, line=line, text=quote).model_dump(), "uncertain": False}


@pytest.mark.parametrize("cited_line", [6, 4])
def test_a_value_whose_quote_no_row_holds_marks_no_line_row(tmp_path, cited_line):
    """Line 10's item code quotes a text that no row holds, and the model cites it on the row of the titles (6) or on a header row
    above them (4). That number is the model's own count: it marks no line row, so the titles are still found right above the first
    line and an empty reading takes their basis."""
    rows = drawn(tmp_path, "title_100", german_title_100())
    code = unfound("PB-1701", cited_line, "10 PB 1701 Sechskantschraube M6 (100 Stk)")
    doc = read(rows, [line(rows, "10", 7, "PB-1701", "100", "4,80", unit="Stk", item_code=code),
                      line(rows, "20", 8, "PB-1702", "2.000", "1,20", unit="Stk")], "de")
    assert doc.lines[0].item_code.uncertain                             # the reader's check finds no row that holds the quote
    title = DocValue(value="100", text="Preis je 100 Stück", source=source(rows, 6), origin="title")
    assert bases(settle(doc, rows)) == [title, title]


def test_a_title_read_on_every_line_stays_placed_when_one_quote_is_cited_on_the_row_of_the_titles(tmp_path):
    """The reader gives the title "Prijs/eenh." on every line (version 2 of the prompt), and line 10's quantity quotes a text that no
    row holds, cited on line 6, the row of the titles. That row stays the row of the titles, not a line row: each basis read there is
    placed in the title and confirmed by it."""
    rows = drawn(tmp_path, "p29", p29_form())
    eenh = cited(rows, "Prijs/eenh.", 6)
    quantity = unfound("100", 6, "10 PB-0101 Bout M8x1,25 100 stuks 12,50")
    doc = read(rows, [line(rows, "10", 7, "PB-0101", "100", "12,50", price_basis=eenh) | {"quantity": quantity},
                      line(rows, "20", 8, "PB-0102", "250", "0,85", price_basis=eenh),
                      line(rows, "30", 9, "PB-0103", "1.000", "0,12", price_basis=eenh)])
    assert doc.lines[0].quantity.uncertain
    assert bases(settle(doc, rows)) == [DocValue(value="1", text="Prijs/eenh.", source=source(rows, 6), origin="title")] * 3


# --- 2. the title of the price column ---

@pytest.mark.parametrize("junk", [False, True])
def test_the_title_of_the_price_column_gives_the_basis_on_the_made_up_p29_form(tmp_path, eenh, junk):
    """The reader gives no basis: "Prijs/eenh." gives per one, not the unit column's "Eenh." beside it, and with a row of other words
    between the titles and the lines, not its "per 15-12-2026". The amounts agree, so nothing is in doubt."""
    rows = drawn(tmp_path, "p29", p29_form(junk))
    first = 8 if junk else 7
    doc = read(rows, [line(rows, "10", first, "PB-0101", "100", "12,50"), line(rows, "20", first + 1, "PB-0102", "250", "0,85"),
                      line(rows, "30", first + 2, "PB-0103", "1.000", "0,12")])
    title = DocValue(value="1", text="Prijs/eenh.", source=source(rows, 6), origin="title")
    assert bases(settle(doc, rows)) == [title] * 3


def test_a_title_of_two_lines_over_prices_flush_right(tmp_path):
    """"Prijs" over "per 100": the second title line counts inside the price column, which runs from "Prijs" to the next title, and
    the source is that lower row."""
    rows = drawn(tmp_path, "two_lines", title_of_two_lines())
    doc = read(rows, [line(rows, "10", 8, "PB-0701", "500", "4,80"), line(rows, "20", 9, "PB-0702", "200", "11,25")])
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="per 100", source=source(rows, 7), origin="title")] * 2


@pytest.mark.parametrize("amounts", [False, True])
@pytest.mark.parametrize("language,price,second", [("en", "Unit price", "(per 100)"), ("en", "Unit price", "per 100 pcs"),
                                                   ("nl", "Prijs/eenh.", "per 100"), ("de", "Einzelpreis", "je 100 Stk"),
                                                   ("de", "Preis/ME", "per 100")])
def test_a_word_for_one_unit_over_a_number_gives_way_to_the_number(tmp_path, language, price, second, amounts):
    """A title of two lines whose upper line names the price of one unit by a word only and whose lower line states a number
    ("Unit price" over "(per 100)", "Einzelpreis" over "je 100 Stk"): within the title of one price column the word gives way to the
    number, so the two lines are no titles that disagree. An empty reading takes per 100 from the second line, with its text and its
    row, which the amounts confirm; and a reading that gives the second line (version 2 of the prompt) is placed in the title and not
    put in doubt by the word above it."""
    rows = drawn(tmp_path, "unit_price_over_a_number", a_unit_price_over_a_number(language, price, second, amounts))

    def lines(**given: dict) -> list[dict]:
        return [line(rows, pos, 8 + n, code, quantity, in_language(each, language), unit=TABLES[language][2], **given)
                for n, (pos, code, _, quantity, each, _) in enumerate(UNIT_PRICE_LINES)]
    title = DocValue(value="100", text=second, source=source(rows, 7), origin="title")
    assert bases(settle(read(rows, lines(), language), rows)) == [title, title]
    assert bases(settle(read(rows, lines(price_basis=cited(rows, second, 7)), language), rows)) == [title, title]


@pytest.mark.parametrize("amounts", [False, True])
@pytest.mark.parametrize("language,price,second", [("nl", "Prijs/eenh.", "Pagina 1/2"), ("en", "Unit price", "Page 1 / 2"),
                                                   ("de", "Einzelpreis", "Seite 1/2")])
def test_a_page_number_under_a_word_for_one_unit_is_no_basis(tmp_path, language, price, second, amounts):
    """A page number in the row under the titles, between them and the first line ("Pagina 1/2" under "Prijs/eenh."): a "/" between
    two digits counts a page or a part, not the units a price is for, so it gives no basis and the line is never compared per 2. The
    word above it gives per one, read in the title; the amounts of these lines, priced per 100, put that in doubt."""
    rows = drawn(tmp_path, "page_number_under_a_word", a_unit_price_over_a_number(language, price, second, amounts))
    lines = [line(rows, pos, 8 + n, code, quantity, in_language(each, language), unit=TABLES[language][2])
             for n, (pos, code, _, quantity, each, _) in enumerate(UNIT_PRICE_LINES)]
    for basis in bases(settle(read(rows, lines, language), rows)):
        assert (basis.value, basis.text, basis.origin, basis.uncertain) == ("1", price, "title", amounts)
        assert basis.doubt is None if not amounts else basis.doubt.basis == "100" and basis.doubt.by == "amount"


@pytest.mark.parametrize("amounts", [False, True])
def test_a_page_number_under_a_title_that_states_no_basis_is_no_basis(tmp_path, amounts):
    """"Pagina 1/2" under "Prijs", which states no basis: the page number gives none either, so the lines, priced per 100, are proven
    per 100 by their amounts, or assumed per one without them; never per 2."""
    rows = drawn(tmp_path, "page_number_under_prijs", a_unit_price_over_a_number("nl", "Prijs", "Pagina 1/2", amounts))
    lines = [line(rows, pos, 8 + n, code, quantity, each, unit="st") for n, (pos, code, _, quantity, each, _) in enumerate(UNIT_PRICE_LINES)]
    settled = bases(settle(read(rows, lines, "nl"), rows))
    assert [(basis.value, basis.origin) for basis in settled] == ([("100", "amount")] * 2 if amounts else [("1", "assumed")] * 2)


@pytest.mark.parametrize("price,second,expected", [
    ("Prijs", "per 100 (01/2027)", "100"), ("Prijs/eenh.", "per 100 (01/2027)", "100"), ("Prijs/eenh.", "per 100 blad 1/2", "100"),
    ("Prijs", "1/100", "100"), ("Prijs/eenh.", "1/100", None)])
def test_a_month_and_year_or_a_page_number_beside_a_basis_leaves_the_basis(tmp_path, price, second, expected):
    """A month and year ("01/2027") or a page number ("blad 1/2") in a part of a title is left out before the part is read, so the
    basis beside it still counts ("per 100 (01/2027)" gives per 100, also under a word for one unit). A "/" between two digits that is
    neither ("1/100") is read as before, and never outweighs a word for one unit: "Prijs/eenh." over "1/100" stays two titles that
    disagree, uncertain, as under the first build of P29."""
    rows = drawn(tmp_path, "count_beside_a_basis", a_unit_price_over_a_number("nl", price, second, False))
    lines = [line(rows, pos, 8 + n, code, quantity, each, unit="st") for n, (pos, code, _, quantity, each, _) in enumerate(UNIT_PRICE_LINES)]
    for basis in bases(settle(read(rows, lines, "nl"), rows)):
        if expected is None:
            assert basis.value is None and basis.uncertain
        else:
            assert (basis.value, basis.origin, basis.uncertain) == (expected, "title", False)


def test_a_title_with_its_month_and_year_states_its_basis(tmp_path):
    """"Preis/100 St. (Stand 12/2026)" over the price column: the month and year are no page and no part counted, so the title states
    per 100, as normalize_basis reads it."""
    rows = drawn(tmp_path, "title_with_a_date", german_under_a_row(Row([Text(0, "Auftragsbestätigung 250402")], gap=GAP),
                                                                    "Preis/100 St. (Stand 12/2026)"))
    for basis in bases(settle(read(rows, german_lines(rows), "de"), rows)):
        assert (basis.value, basis.origin, basis.uncertain) == ("100", "title", False)


@pytest.mark.parametrize("language,price,second", [("de", "Einzelpreis", "€/100 Stk"), ("nl", "Prijs/eenh.", "/100 st")])
def test_a_word_for_one_unit_gives_way_to_a_number_after_a_slash(tmp_path, language, price, second):
    """A number after a "/" that follows no digit ("€/100 Stk" under "Einzelpreis") states a basis, so the word gives way to it, as to
    "per 100": an empty reading takes per 100 from the second line."""
    rows = drawn(tmp_path, "word_over_a_slash", a_unit_price_over_a_number(language, price, second, False))
    lines = [line(rows, pos, 8 + n, code, quantity, in_language(each, language), unit=TABLES[language][2])
             for n, (pos, code, _, quantity, each, _) in enumerate(UNIT_PRICE_LINES)]
    title = DocValue(value="100", text=second, source=source(rows, 7), origin="title")
    assert bases(settle(read(rows, lines, language), rows)) == [title, title]


PAGE_HEADERS =[Row([Text(0, "Auftragsbestätigung 250402"), Text(310, "Seite 1/2")], gap=GAP), Row([Text(300, "Seite 1/2")], gap=GAP)]


def german_lines(rows: list[TextRow], **given: dict) -> list[dict]:
    """The two lines of german_under_a_row, rows 8 and 9, as the reader gives them."""
    return [line(rows, "10", 8, "PB-1901", "250", "4,80", unit="Stk", **given),
            line(rows, "20", 9, "PB-1902", "2.000", "0,85", unit="Stk", **given)]


@pytest.mark.parametrize("gap", [0, GAP])
@pytest.mark.parametrize("amounts", [False, True])
@pytest.mark.parametrize("over", PAGE_HEADERS)
def test_a_page_header_right_above_the_titles_is_no_title(tmp_path, over, amounts, gap):
    """A page header right above the column titles, with "Seite 1/2" over the price column "Preis", which states no basis; as close
    to the titles as they stand to the first line, or with a gap above the titles and the same gap under them. A row above the
    titles is never a line of the titles, so "Seite 1/2" gives no basis of 2: the lines, priced per one, are proven per one by their
    amounts, or assumed per one."""
    rows = drawn(tmp_path, "page_header", german_under_a_row(over, amounts=amounts, gap=gap))
    amount = [DocValue(value="1", text=text, source=source(rows, row), origin="amount") for text, row in (("1.200,00", 8), ("1.700,00", 9))]
    assert bases(settle(read(rows, german_lines(rows), "de"), rows)) == (amount if amounts else [ASSUMED, ASSUMED])


@pytest.mark.parametrize("price_title,basis", [("Prijs/eenh.", "1"), ("Preis je 100 Stück", "100")])
def test_a_title_under_a_page_header_is_read_without_it(tmp_path, price_title, basis):
    """"Seite 1/2" right above the titles does not join the price column's title as its second line: an empty reading takes the
    title's basis, and a reading that gives the title (version 2 of the prompt) is not put in doubt by "Seite 1/2"."""
    rows = drawn(tmp_path, "title_under_header", german_under_a_row(PAGE_HEADERS[0], price_title))
    title = DocValue(value=basis, text=price_title, source=source(rows, 7), origin="title")
    assert bases(settle(read(rows, german_lines(rows), "de"), rows)) == [title, title]
    assert bases(settle(read(rows, german_lines(rows, price_basis=cited(rows, price_title, 7)), "de"), rows)) == [title, title]


@pytest.mark.parametrize("amounts", [False, True])
@pytest.mark.parametrize("sentence,word", [
    ("Wij bevestigen uw bestelling als volgt en alle prijzen zijn netto per 100 stuks, exclusief btw.", "stuks,"),
    ("Alle prijzen gelden per 100 stuks, minimale afname 50 st, levering franco huis.", "50 st,")])
def test_a_sentence_right_above_the_titles_is_no_title(tmp_path, sentence, word, amounts):
    """A sentence right above the column titles, as close to them as the titles stand to the first line, that states per 100 while
    its words over the price column read as per one ("stuks, exclusief btw.", "50 st, levering ..."): it is no line of the titles.
    An empty reading is proven per 100 by the amounts, or assumed per one without them, and a reading that gives the sentence's "per
    100 stuks" (version 2 of the prompt) is not put in doubt by it."""
    rows = drawn(tmp_path, "sentence_above", dutch_under_a_sentence(sentence, word, amounts))

    def lines(**given: dict) -> list[dict]:
        return [line(rows, "10", 8, "PB-1903", "250", "12,50", **given), line(rows, "20", 9, "PB-1904", "2.000", "0,85", **given)]
    amount = [DocValue(value="100", text=text, source=source(rows, row), origin="amount") for text, row in (("31,25", 8), ("17,00", 9))]
    assert bases(settle(read(rows, lines()), rows)) == (amount if amounts else [ASSUMED, ASSUMED])
    words = DocValue(value="100", text="per 100 stuks", source=source(rows, 6), origin="title")
    assert bases(settle(read(rows, lines(price_basis=cited(rows, "per 100 stuks", 6))), rows)) == [words, words]


def test_the_title_of_the_first_page_counts_on_the_next_page_and_the_net_price_s_title_states_nothing(tmp_path):
    """"Preis je 100 Stück" over the unit price; "Netto" over the net price states no basis. Page 2 has no titles of its own, and its
    "Seite 2/2" over the price column is no title: the first page's titles count for every line."""
    rows = drawn(tmp_path, "german", german_on_two_pages())
    doc = read(rows, [line(rows, "10", 7, "PB-0201", "1.000", "4,80", unit="Stk", discount_pct=cited(rows, "3 %", 7),
                           net_price=cited(rows, "4,66", 7)),
                      line(rows, "20", 8, "PB-0202", "2.000", "1,20", unit="Stk", discount_pct=cited(rows, "3 %", 8),
                           net_price=cited(rows, "1,16", 8)),
                      line(rows, "30", 2, "PB-0203", "500", "2,10", page=2, unit="Stk", discount_pct=cited(rows, "3 %", 2, page=2),
                           net_price=cited(rows, "2,04", 2, page=2))], "de")
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="Preis je 100 Stück", source=source(rows, 6), origin="title")] * 3


def test_no_title_from_a_row_with_a_label_or_from_another_column(tmp_path):
    """A row with a label is no row of titles, whatever it says over the price column ("Levering per 15-12-2026" does not give 15;
    words such as "Prijzen per 100 stuks" are the reader's to give, rule 2a), and "per 100" under the column "Verpakking" is not the
    price's: each line is assumed per one."""
    for over in ("Levering per 15-12-2026", "Prijzen per 100 stuks"):
        rows = drawn(tmp_path, "no_title", no_title_row(over))
        assert bases(settle(read(rows, [line(rows, "10", 7, "PB-0401", "10", "12,50")]), rows)) == [ASSUMED]
    rows = drawn(tmp_path, "packing", per_100_under_another_column())
    assert bases(settle(read(rows, [line(rows, "10", 8, "PB-1001", "500", "0,35", unit="doos")]), rows)) == [ASSUMED]


UNIT_BESIDE = [("ME", "Preis/100"), ("Eenh.", "Prijs per 100"), ("Einheit", "Preis/100"), ("Einh.", "Preis/100")]


def unit_lines(rows: list[TextRow], **given: dict) -> list[dict]:
    """The two lines of unit_beside_the_price, rows 7 and 8, as the reader gives them."""
    return [line(rows, "10", 7, "PB-2101", "250", "4,80", **given), line(rows, "20", 8, "PB-2102", "2.000", "0,85", **given)]


@pytest.mark.parametrize("description", ["Schroef M6", "Stelschroef M6"])
@pytest.mark.parametrize("title_align", ["centre", "right"])
@pytest.mark.parametrize("unit_title,price_title", UNIT_BESIDE)
def test_the_unit_column_s_title_is_not_taken_for_the_price_column_s(tmp_path, unit_title, price_title, title_align, description):
    """The price title is printed centred or right-aligned over prices printed flush left, so that a price lies left of its title,
    inside the unit column, whose title is a word for one unit ("ME", "Eenh.", "Einheit", "Einh."). A column that holds the line's own
    unit on the price's row is not the price's: an empty reading is assumed per one without amounts and proven per 100 by them, and a
    reading of the price title (version 2 of the prompt) is not put in doubt by the unit column's title; also where the description
    holds the unit's letters ("Stelschroef" holds "st")."""
    for amounts in (False, True):
        rows = drawn(tmp_path, "unit_beside", unit_beside_the_price(unit_title, price_title, title_align, amounts=amounts,
                                                                    description=description))
        amount = [DocValue(value="100", text=text, source=source(rows, row), origin="amount") for text, row in (("12,00", 7), ("17,00", 8))]
        assert bases(settle(read(rows, unit_lines(rows)), rows)) == (amount if amounts else [ASSUMED, ASSUMED])
        title = DocValue(value="100", text=price_title, source=source(rows, 6), origin="title")
        assert bases(settle(read(rows, unit_lines(rows, price_basis=cited(rows, price_title, 6))), rows)) == [title, title]


@pytest.mark.parametrize("quantity", ["250", "10"])
def test_the_quantity_column_s_title_is_not_taken_for_the_price_column_s(tmp_path, quantity):
    """The same with no unit column: the quantity column, titled with a unit ("Menge (Stk)"), stands right beside the price column,
    whose title "Preis/100" is centred over a price printed flush left. Its title gives that price no basis, also when the quantity
    prints as the line's number "10"."""
    rows = drawn(tmp_path, "quantity_beside", quantity_beside_the_price(quantity))
    doc = read(rows, [line(rows, "10", 7, "PB-2103", quantity, "4,80") | {"unit": NOTHING}], "de")
    assert bases(settle(doc, rows)) == [ASSUMED]


@pytest.mark.parametrize("title_align", ["left", "centre", "right"])
@pytest.mark.parametrize("unit_title,price_title", UNIT_BESIDE)
def test_prices_printed_flush_right_beside_a_unit_column_take_their_own_title(tmp_path, unit_title, price_title, title_align):
    """The same titles over prices printed flush right: each price stands under its own title, which gives per 100."""
    rows = drawn(tmp_path, "unit_beside", unit_beside_the_price(unit_title, price_title, title_align, prices="right"))
    title = DocValue(value="100", text=price_title, source=source(rows, 6), origin="title")
    assert bases(settle(read(rows, unit_lines(rows)), rows)) == [title, title]


@pytest.mark.parametrize("quantity", ["10", "1"])
def test_a_longer_number_in_the_price_s_own_column_is_not_the_line_s_quantity(tmp_path, quantity):
    """A price that overlaps no title falls to the last title that begins before it, here its own "Preis/100", whose column also
    prints "/ 100" after the price. The quantity and the unit count only as whole words of the column (case aside), so the "10" and
    the "1" inside "100" are not the quantity of a line of 10 or of 1 pieces: the column keeps its title, and an empty reading takes
    its per 100."""
    rows = drawn(tmp_path, "price_cell", a_price_cell_with_its_basis(quantity))
    doc = read(rows, [line(rows, "10", 7, "PB-2401", quantity, "4,80", unit="Stk")], "de")
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="Preis/100", source=source(rows, 6), origin="title")]


def test_a_date_in_the_price_s_own_column_is_not_the_line_s_quantity(tmp_path):
    """The same where the price title is the last title and its column runs on to the right edge, over each line's delivery day
    "15-12-2026", printed without a title: neither "15" nor "12" stands in it as a whole word, so lines of 15 and of 12 pieces take
    the title's per 100."""
    rows = drawn(tmp_path, "price_title_last", a_price_title_last())
    doc = read(rows, [line(rows, "10", 7, "PB-2402", "15", "4,80"), line(rows, "20", 8, "PB-2403", "12", "0,85")])
    title = DocValue(value="100", text="Prijs/100", source=source(rows, 6), origin="title")
    assert bases(settle(doc, rows)) == [title, title]


def test_the_unit_column_holds_the_unit_whatever_its_case(tmp_path):
    """The unit column "ME" prints "ST" where the reading gives "st": the whole words of the column are compared case aside, as the
    reader's check of a quote compares, so the column is still the unit's and the price lies in no column; an empty reading without
    amounts is assumed per one."""
    rows = drawn(tmp_path, "unit_beside", unit_beside_the_price("ME", "Preis/100", "centre", unit="ST"))
    assert bases(settle(read(rows, unit_lines(rows)), rows)) == [ASSUMED, ASSUMED]


def test_two_price_columns_whose_titles_disagree_leave_the_basis_uncertain_and_never_assumed(tmp_path):
    """The titles of the unit price and the net price on one row, also where the unit price's names the price of one unit by a word
    only ("Prijs/eenh."), which gives way to a number only within the title of its own column; and a title of two lines whose lines
    state two numbers: the texts are joined, the lower row first, and the source is the lower row."""
    for price in ("Prijs/100", "Prijs/eenh."):
        rows = drawn(tmp_path, "two_titles", two_price_titles(price))
        doc = read(rows, [line(rows, "10", 7, "PB-1101", "50", "12,50", discount_pct=cited(rows, "10 %", 7),
                               net_price=cited(rows, "11,25", 7))])
        assert bases(settle(doc, rows)) == [DocValue(text=f"{price} / Netto/1000", source=source(rows, 6), uncertain=True)]
    rows = drawn(tmp_path, "two_lines", title_of_two_lines(price="Prijs/1000"))
    doc = read(rows, [line(rows, "10", 8, "PB-0701", "500", "4,80")])
    assert bases(settle(doc, rows)) == [DocValue(text="per 100 / Prijs/1000", source=source(rows, 7), uncertain=True)]


# --- 2. a basis the reader read in a title or in words ---

def test_a_basis_read_in_words_is_kept_and_its_origin_is_the_title(tmp_path):
    """The sentence states per 1,000 for every line and no title states another; the amounts agree."""
    rows = drawn(tmp_path, "sentence", english_with_a_sentence())
    words = cited(rows, "per 1,000 pcs", 6)
    doc = read(rows, [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs", price_basis=words),
                      line(rows, "2", 9, "PB-0302", "10,000", "9.20", unit="pcs", price_basis=words)], "en")
    assert bases(settle(doc, rows)) == [DocValue(value="1000", text="per 1,000 pcs", source=source(rows, 6), origin="title")] * 2


def test_a_basis_read_in_a_title_or_in_words_stands_on_the_row_where_its_quote_is_found(tmp_path):
    """A basis on a row that holds no order line counts as read in a title or in words only where its text stands on the row of its
    quote, as whole words or right after a "/", or wrapped over that row and the next or the one before, whole on neither alone.
    Line 20's "100", carried from line 10 and cited on the row of the titles, or on line 3 with a short quote that is found on the
    document's title "Orderbevestiging 100734", stands on neither row: it is not placed, and stays uncertain. A note wrapped over two
    rows under the table states its basis on both together, and counts."""
    rows = drawn(tmp_path, "carried", per_column(CARRIED, amounts=False))
    doc = read(rows, [line(rows, "10", 7, "PB-0801", "200", "18,40", price_basis=cited(rows, "100", 7)),
                      line(rows, "20", 8, "PB-0802", "200", "0,22", price_basis=cited(rows, "100", 6))])
    assert not doc.lines[1].price_basis.uncertain                       # "100" stands on line 10's row, right under the titles
    assert bases(settle(doc, rows))[1] == DocValue(value="100", text="100", source=source(rows, 6), uncertain=True)
    rows = drawn(tmp_path, "carried_100", per_column(CARRIED, amounts=False, head=DUTCH_100))
    doc = read(rows, [line(rows, "10", 7, "PB-0801", "200", "18,40", price_basis=cited(rows, "100", 7)),
                      line(rows, "20", 8, "PB-0802", "200", "0,22", price_basis=short("100", 3))])
    assert not doc.lines[1].price_basis.uncertain                       # "100" stands in "100734" on the row above line 3
    assert bases(settle(doc, rows))[1] == DocValue(value="100", text="100", source=SourceRef(page=1, line=3, text="100"), uncertain=True)
    rows = drawn(tmp_path, "wrapped", english_with_a_wrapped_note())
    note = cited(rows, "per 1,000 pcs", 9)
    doc = read(rows, [line(rows, "1", 7, "PB-0301", "5,000", "14.50", unit="pcs", price_basis=note),
                      line(rows, "2", 8, "PB-0302", "10,000", "9.20", unit="pcs", price_basis=note)], "en")
    assert bases(settle(doc, rows)) == [DocValue(value="1000", text="per 1,000 pcs", source=source(rows, 9), origin="title")] * 2


def test_a_basis_read_in_a_title_that_the_aid_reads_otherwise_is_in_doubt(tmp_path):
    """The reader took "Stück" of "Preis je 100 Stück" for the title: per one, while the title states per 100."""
    rows = drawn(tmp_path, "german", german_on_two_pages())
    doc = read(rows, [line(rows, "10", 7, "PB-0201", "1.000", "4,80", unit="Stk", price_basis=cited(rows, "Stück", 6))], "de")
    title = BasisDoubt(basis="100", by="title", text="Preis je 100 Stück", source=source(rows, 6))
    assert bases(settle(doc, rows)) == [DocValue(value="1", text="Stück", source=source(rows, 6), uncertain=True, origin="title", doubt=title)]


def test_a_basis_read_in_a_title_is_in_doubt_where_the_titles_of_the_price_columns_disagree(tmp_path):
    """The reader gave one of two titles that state two bases: "Prijs/100" over the unit price, while "Netto/1000" stands over the
    net price; and "per 100" under "Prijs/1000". The title that states the other basis puts it in doubt."""
    rows = drawn(tmp_path, "two_titles", two_price_titles())
    doc = read(rows, [line(rows, "10", 7, "PB-1101", "50", "12,50", discount_pct=cited(rows, "10 %", 7), net_price=cited(rows, "11,25", 7),
                           price_basis=cited(rows, "Prijs/100", 6))])
    other = BasisDoubt(basis="1000", by="title", text="Netto/1000", source=source(rows, 6))
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="Prijs/100", source=source(rows, 6), uncertain=True, origin="title",
                                                 doubt=other)]
    rows = drawn(tmp_path, "two_lines", title_of_two_lines(price="Prijs/1000"))
    doc = read(rows, [line(rows, "10", 8, "PB-0701", "500", "4,80", price_basis=cited(rows, "per 100", 7))])
    other = BasisDoubt(basis="1000", by="title", text="Prijs/1000", source=source(rows, 6))
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="per 100", source=source(rows, 7), uncertain=True, origin="title",
                                                 doubt=other)]


def test_a_basis_the_reader_could_not_read_is_replaced_by_the_title_when_it_stands_on_no_line(tmp_path):
    """"Prijs" names no basis; the title of the price column, "per 100" under it, does."""
    rows = drawn(tmp_path, "two_lines", title_of_two_lines())
    doc = read(rows, [line(rows, "10", 8, "PB-0701", "500", "4,80", price_basis=cited(rows, "Prijs", 6))])
    assert doc.lines[0].price_basis.uncertain and doc.lines[0].price_basis.value is None
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="per 100", source=source(rows, 7), origin="title")]


@pytest.mark.parametrize("amounts", [False, True])
def test_a_title_that_states_no_basis_given_as_the_basis_is_no_basis(tmp_path, amounts):
    """The reader gives the title of the price column, "Prijs", as the basis of every line, as the prompt lets it for a basis printed
    once for a column. "Prijs" states no basis and no other title does, so the document states none: the lines, priced per 100, are
    proven per 100 by their amounts, or assumed per one without them, as when the reader gives no basis at all. Found on 7 December
    2026 by reading every confirmation of the unseen set perfectly: such a price went to the buyer as unreadable."""
    rows = drawn(tmp_path, "prijs_as_the_basis", a_unit_price_over_a_number("nl", "Prijs", "Pagina 1/2", amounts))
    lines = [line(rows, pos, 8 + n, code, quantity, each, unit="st", price_basis=cited(rows, "Prijs", 6))
             for n, (pos, code, _, quantity, each, _) in enumerate(UNIT_PRICE_LINES)]
    doc = read(rows, lines, "nl")
    assert all(basis.uncertain and basis.value is None for basis in bases(doc))
    settled = bases(settle(doc, rows))
    assert [(basis.value, basis.origin, basis.uncertain) for basis in settled] == (
        [("100", "amount", False)] * 2 if amounts else [("1", "assumed", False)] * 2)


def test_a_text_that_states_no_basis_and_is_found_on_no_row_stays_as_it_is(tmp_path):
    """The same text with a quote that no row holds: the aid cannot tell where the reader saw it, so the basis stays uncertain and
    the price goes to the buyer, as before."""
    rows = drawn(tmp_path, "prijs_nowhere", a_unit_price_over_a_number("nl", "Prijs", "Pagina 1/2", True))
    nowhere = {"text": "Prijs", "source": SourceRef(page=1, line=6, text="not printed anywhere").model_dump(), "uncertain": False}
    lines = [line(rows, pos, 8 + n, code, quantity, each, unit="st", price_basis=nowhere)
             for n, (pos, code, _, quantity, each, _) in enumerate(UNIT_PRICE_LINES)]
    assert all(basis.uncertain and basis.value is None and basis.origin is None for basis in bases(settle(read(rows, lines, "nl"), rows)))


def test_a_basis_the_reader_could_not_read_on_its_own_line_stays_as_it_is(tmp_path):
    """"doos" in the Per column is no basis the aid reads: the price goes to the buyer as before, never assumed per one."""
    rows = drawn(tmp_path, "doos", per_column([("10", "PB-1201", "Plug 6 mm", "20", "8,40", "doos", "")], amounts=False))
    doc = read(rows, [line(rows, "10", 7, "PB-1201", "20", "8,40", price_basis=cited(rows, "doos", 7))])
    assert bases(settle(doc, rows)) == [DocValue(text="doos", source=source(rows, 7), uncertain=True)]


def test_an_unverified_basis_is_settled_by_the_title_or_the_amount_that_gives_the_same(tmp_path):
    """Each basis is cited two lines off, so its quote is not where the source says and the reader marks it uncertain. The title or
    the amount that gives the same basis settles it, with its own text and row."""
    rows = drawn(tmp_path, "two_lines", title_of_two_lines())
    doc = read(rows, [line(rows, "10", 8, "PB-0701", "500", "4,80", price_basis=cited(rows, "per 100", 7, line=9))])
    assert doc.lines[0].price_basis.uncertain
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="per 100", source=source(rows, 7), origin="title")]
    rows = drawn(tmp_path, "sentence", english_with_a_sentence())
    doc = read(rows, [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs", price_basis=cited(rows, "per 1,000 pcs", 6, line=8))], "en")
    assert doc.lines[0].price_basis.uncertain
    assert bases(settle(doc, rows)) == [DocValue(value="1000", text="72.50", source=source(rows, 8), origin="amount")]


def test_an_unverified_basis_that_the_amount_settles_is_in_doubt_where_a_title_states_another(tmp_path):
    """The title disagrees with the amount, and the price goes to the buyer. The sentence's per 1,000, cited two lines off, is
    unverified, and the amounts per 1,000 settle it, while the price column's title "Price/100" states per 100; and "per 100", cited
    two lines off, is settled by its amount per 100, while "Prijs/1000" over it states per 1000."""
    rows = drawn(tmp_path, "sentence_and_title", english_with_a_sentence(price_title="Price/100"))
    doc = read(rows, [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs", price_basis=cited(rows, "per 1,000 pcs", 6, line=8))], "en")
    assert doc.lines[0].price_basis.uncertain
    title = BasisDoubt(basis="100", by="title", text="Price/100", source=source(rows, 7))
    assert bases(settle(doc, rows)) == [DocValue(value="1000", text="72.50", source=source(rows, 8), uncertain=True, origin="amount",
                                                 doubt=title)]
    rows = drawn(tmp_path, "two_lines", title_of_two_lines(price="Prijs/1000"))
    doc = read(rows, [line(rows, "10", 8, "PB-0701", "500", "4,80", price_basis=cited(rows, "per 100", 7, line=9))])
    assert doc.lines[0].price_basis.uncertain
    title = BasisDoubt(basis="1000", by="title", text="Prijs/1000", source=source(rows, 6))
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="24,00", source=source(rows, 8), uncertain=True, origin="amount",
                                                 doubt=title)]


def test_an_unverified_basis_that_nothing_confirms_stays_uncertain_and_an_amount_that_proves_another_is_its_doubt(tmp_path):
    """Without amounts nothing confirms the sentence's basis cited two lines off; with amounts, a basis misread as per 100 meets an
    amount that proves per 1,000. Neither is ever assumed per one."""
    rows = drawn(tmp_path, "sentence", english_with_a_sentence(amounts=None))
    doc = read(rows, [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs", price_basis=cited(rows, "per 1,000 pcs", 6, line=8))], "en")
    assert bases(settle(doc, rows)) == [DocValue(value="1000", text="per 1,000 pcs", source=source(rows, 6, line=8), uncertain=True)]
    rows = drawn(tmp_path, "amounts", english_with_a_sentence())
    doc = read(rows, [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs", price_basis=cited(rows, "100", 8))], "en")
    amount = BasisDoubt(basis="1000", by="amount", text="72.50", source=source(rows, 8))
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="100", source=source(rows, 8), uncertain=True, doubt=amount)]


def test_a_basis_carried_from_another_line_is_not_on_the_line(tmp_path):
    """Line 20 prints no basis; the reader gives it line 10's "100", citing line 10's row or its own. Without amounts it stays
    uncertain; the amount that proves the same basis settles it, and one that proves another puts it in doubt (line 30). Line 10
    keeps its own basis, which its amount confirms."""
    rows = drawn(tmp_path, "carried", per_column(CARRIED, amounts=False))
    for row in (7, 8):
        doc = read(rows, [line(rows, "10", 7, "PB-0801", "200", "18,40", price_basis=cited(rows, "100", 7)),
                          line(rows, "20", 8, "PB-0802", "200", "0,22", price_basis=cited(rows, "100", row))])
        assert not doc.lines[1].price_basis.uncertain                    # "100" stands on the row above line 20's: the quote check passes
        carried = DocValue(value="100", text="100", source=source(rows, row), uncertain=True)
        assert bases(settle(doc, rows)) == [doc.lines[0].price_basis, carried]
    rows = drawn(tmp_path, "carried_amounts", per_column(CARRIED, amounts=True))
    doc = read(rows, [line(rows, "10", 7, "PB-0801", "200", "18,40", price_basis=cited(rows, "100", 7)),
                      line(rows, "20", 8, "PB-0802", "200", "0,22", price_basis=cited(rows, "100", 7)),
                      line(rows, "30", 9, "PB-0803", "300", "1,10", price_basis=cited(rows, "100", 7))])
    other = BasisDoubt(basis="1", by="amount", text="330,00", source=source(rows, 9))
    assert bases(settle(doc, rows)) == [doc.lines[0].price_basis, DocValue(value="100", text="0,44", source=source(rows, 8), origin="amount"),
                                        DocValue(value="100", text="100", source=source(rows, 7), uncertain=True, doubt=other)]


INSIDE = [("10", "PB-2201", "Bout M10", "250", "12,50", "100", ""), ("20", "PB-2202", "Pomp DN15", "12", "100,00", "", ""),
          ("30", "PB-2203", "Ring M10", "250", "1,25", "", "")]      # 100,00 starts with 100, 1,25 with 1


def test_a_basis_carried_onto_a_row_that_prints_it_inside_a_longer_number_is_not_on_the_line(tmp_path):
    """Line 10's "100" carried to line 20, whose row prints the price "100,00", and a "1" given to line 30, whose row prints "1,25":
    a basis stands on a row only as a whole number, not as the start of a longer one, so neither is on its line, and without an amount
    or a title to confirm it each stays uncertain. Words that end a sentence or a clause, "per 100." and "per 100, ...", still stand
    where they are printed."""
    rows = drawn(tmp_path, "inside_a_number", per_column(INSIDE, amounts=False))
    doc = read(rows, [line(rows, "10", 7, "PB-2201", "250", "12,50", price_basis=cited(rows, "100", 7)),
                      line(rows, "20", 8, "PB-2202", "12", "100,00", price_basis=cited(rows, "100", 8)),
                      line(rows, "30", 9, "PB-2203", "250", "1,25", price_basis=cited(rows, "1", 9))])
    assert bases(settle(doc, rows)) == [doc.lines[0].price_basis, DocValue(value="100", text="100", source=source(rows, 8), uncertain=True),
                                        DocValue(value="1", text="1", source=source(rows, 9), uncertain=True)]
    for sentence in ("All prices are per 100.", "All prices are per 100, delivery as of 15-12-2026."):
        rows = drawn(tmp_path, "sentence_end", english_with_a_sentence(sentence, amounts=None))
        doc = read(rows, [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs", price_basis=cited(rows, "per 100", 6))], "en")
        assert bases(settle(doc, rows)) == [DocValue(value="100", text="per 100", source=source(rows, 6), origin="title")]


@pytest.mark.parametrize("text,row,stands", [
    ("100", "20 PB-2202 Pomp DN15 12 st 100,00 15-12-2026", False), ("1", "30 PB-2203 Ring M10 250 st 1,25 15-12-2026", False),
    ("1", "Prijs per 1.000 stuks", False), ("100", "Alle prijzen zijn per 100.", True), ("per 100", "per 100, exclusief btw", True),
    ("Price per 1,000", "Line Item Description Qty Unit Price per 1,000 Amount Delivery", True), ("1,000", "Price per 1,000", True),
    ("100", "€ 12,50 / 100 st", True), ("100", "12,50/100", True)])
def test_a_basis_stands_on_a_row_as_a_whole_number(text, row, stands):
    """The text of a basis stands in a row as whole words or right after a "/", and never as the start of a longer number: "100" not
    in "100,00", "1" not in "1,25" or "1.000". A full stop or a comma that ends a sentence or a clause may follow it."""
    assert _stands_in(text, row) is stands


# --- 3. the line amount ---

def test_the_line_amount_gives_the_basis_of_a_line_that_states_none(tmp_path):
    """5,000 x 14.50 / 1,000 is the amount 72.50 printed on the line. 100 at 4,80 per 100 would be 4,80, the price itself, printed
    right of the price, but 100 is the line's quantity, which no amount proves: that line is assumed per one."""
    rows = drawn(tmp_path, "sentence", english_with_a_sentence())
    doc = read(rows, [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs"),
                      line(rows, "2", 9, "PB-0302", "10,000", "9.20", unit="pcs")], "en")
    assert bases(settle(doc, rows)) == [DocValue(value="1000", text="72.50", source=source(rows, 8), origin="amount"),
                                        DocValue(value="1000", text="92.00", source=source(rows, 9), origin="amount")]
    rows = drawn(tmp_path, "on_the_line", per_column(ON_THE_LINE, amounts=True))
    doc = read(rows, [line(rows, "20", 8, "PB-1302", "100", "4,80")])
    assert bases(settle(doc, rows)) == [ASSUMED]            # the amount fills no basis equal to the quantity (it was 100, by the amount)


def test_an_amount_that_proves_another_basis_puts_a_stated_basis_in_doubt(tmp_path):
    """On the line: Per "1", while 100 at 4,80 make the amount 4,80. In words: the sentence says per 100, while the amounts are per
    1,000. In a title: "per 100", while the amounts are per one."""
    rows = drawn(tmp_path, "on_the_line", per_column(ON_THE_LINE, amounts=True))
    doc = read(rows, [line(rows, "10", 7, "PB-1301", "100", "4,80", price_basis=cited(rows, "1", 7))])
    amount = BasisDoubt(basis="100", by="amount", text="4,80", source=source(rows, 7))
    assert bases(settle(doc, rows)) == [DocValue(value="1", text="1", source=source(rows, 7), uncertain=True, doubt=amount)]
    rows = drawn(tmp_path, "sentence", english_with_a_sentence("All prices are per 100 pcs."))
    doc = read(rows, [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs", price_basis=cited(rows, "per 100 pcs", 6))], "en")
    amount = BasisDoubt(basis="1000", by="amount", text="72.50", source=source(rows, 8))
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="per 100 pcs", source=source(rows, 6), uncertain=True, origin="title",
                                                 doubt=amount)]
    rows = drawn(tmp_path, "two_lines", title_of_two_lines(("2.400,00", "2.250,00")))
    doc = read(rows, [line(rows, "10", 8, "PB-0701", "500", "4,80")])
    amount = BasisDoubt(basis="1", by="amount", text="2.400,00", source=source(rows, 8))
    assert bases(settle(doc, rows)) == [DocValue(value="100", text="per 100", source=source(rows, 7), uncertain=True, origin="title",
                                                 doubt=amount)]


def test_no_amount_is_read_from_a_description_a_net_price_or_a_short_date(tmp_path):
    """"M8x1,25" stands left of the price, the net price 4,66 the reader read is the price itself, and "18.12." is a day: none is a
    line amount, so each line is assumed per one."""
    rows = drawn(tmp_path, "no_title", no_title_row())
    assert bases(settle(read(rows, [line(rows, "10", 7, "PB-0401", "10", "12,50")]), rows)) == [ASSUMED]
    rows = drawn(tmp_path, "net", german_net_price())
    doc = read(rows, [line(rows, "10", 7, "PB-0501", "100", "4,80", unit="Stk", discount_pct=cited(rows, "3 %", 7),
                           net_price=cited(rows, "4,66", 7))], "de")
    assert bases(settle(doc, rows)) == [ASSUMED]
    rows = drawn(tmp_path, "short_date", german_short_date())
    doc = read(rows, [line(rows, "10", 7, "PB-0601", "151", "12,00", unit="Stk"),
                      line(rows, "20", 8, "PB-0602", "151", "12,00", unit="Stk")], "de")
    assert bases(settle(doc, rows)) == [ASSUMED, ASSUMED]                   # "18.12" has a point where the price has a comma


def test_a_net_price_column_and_a_percentage_are_no_line_amount(tmp_path):
    """The net price printed right of the price (4,80 again) is left out by its place, so that 480,00 proves per one; and a VAT rate
    of 21,00 % is no amount, so that it does not prove per one, which 100 at 0,21 make: the amounts 0,21 fit per 100, the lines'
    quantity, which no amount proves, and each line is assumed per one."""
    rows = drawn(tmp_path, "net_and_amount", german_net_and_amount())
    doc = read(rows, [line(rows, "10", 7, "PB-0502", "100", "4,80", unit="Stk", net_price=cited(rows, "4,80", 7))], "de")
    assert bases(settle(doc, rows)) == [DocValue(value="1", text="480,00", source=source(rows, 7), origin="amount")]
    rows = drawn(tmp_path, "vat", dutch_with_vat())
    doc = read(rows, [line(rows, "10", 7, "PB-1501", "100", "0,21"), line(rows, "20", 8, "PB-1502", "100", "0,21")])
    assert bases(settle(doc, rows)) == [ASSUMED, ASSUMED]   # 100 is the quantity, which no amount fills (it was 100, by the amount)


def test_the_basis_stated_is_among_the_bases_the_amount_can_prove(tmp_path):
    """"per 50 pcs", cited two lines off, is unverified; the amounts per 50 settle it (5,000 x 14.50 / 50 is 1,450.00), although 50
    is none of 1, 100 and 1000."""
    rows = drawn(tmp_path, "per_50", english_with_a_sentence("All prices are per 50 pcs.", ("1,450.00", "1,840.00")))
    doc = read(rows, [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs", price_basis=cited(rows, "per 50 pcs", 6, line=8))], "en")
    assert doc.lines[0].price_basis.uncertain
    assert bases(settle(doc, rows)) == [DocValue(value="50", text="1,450.00", source=source(rows, 8), origin="amount")]


def test_a_number_equal_to_the_quantity_is_no_amount(tmp_path):
    """The quantity printed again right of the price ("Geleverd" 12,00) is left out by its value, though 12 at 100,00 make 12,00 per
    100: nothing proves a basis, and the line is assumed per one."""
    rows = drawn(tmp_path, "quantity_again", quantity_again())
    assert bases(settle(read(rows, [line(rows, "10", 7, "PB-1601", "12", "100,00")]), rows)) == [ASSUMED]


def test_a_net_price_the_reader_left_out_proves_nothing_on_a_line_of_100_pieces(tmp_path):
    """100 pieces at 4,80 less 3 % make 4,66 a piece, and per 100 also 4,66 for the line. A net price column that the reader leaves
    out reads as money, but the basis it fits, 100, is the line's quantity, which no amount proves (the module docstring): the line
    is assumed per one, as the document states no basis."""
    rows = drawn(tmp_path, "net", german_net_price())
    doc = read(rows, [line(rows, "10", 7, "PB-0501", "100", "4,80", unit="Stk", discount_pct=cited(rows, "3 %", 7))], "de")
    assert bases(settle(doc, rows)) == [ASSUMED]            # it proved per 100 while the quantity was among the bases the amount fills


def test_a_basis_equal_to_the_quantity_is_confirmed_by_no_amount_but_can_be_its_doubt(tmp_path):
    """100 pieces at 4,80 per 100 make 4,80, the price itself, which a net price column the reader left out prints as well. So the
    amount fills and confirms no basis equal to the line's quantity: line 20's "100", carried from line 10's row, stays uncertain,
    while line 10's own "100", on its line, stays as it is. It still puts another basis in doubt: a "1" on a line of 100 pieces whose
    amount is its price is in doubt by the amount, and that price goes to the buyer."""
    rows = drawn(tmp_path, "quantity_is_basis", per_column(QUANTITY_IS_BASIS, amounts=True))
    doc = read(rows, [line(rows, "10", 7, "PB-1801", "100", "4,80", price_basis=cited(rows, "100", 7)),
                      line(rows, "20", 8, "PB-1802", "100", "4,80", price_basis=cited(rows, "100", 7))])
    assert bases(settle(doc, rows)) == [doc.lines[0].price_basis, DocValue(value="100", text="100", source=source(rows, 7), uncertain=True)]
    rows = drawn(tmp_path, "on_the_line", per_column(ON_THE_LINE, amounts=True))
    doc = read(rows, [line(rows, "10", 7, "PB-1301", "100", "4,80", price_basis=cited(rows, "1", 7))])
    assert bases(settle(doc, rows))[0].doubt == BasisDoubt(basis="100", by="amount", text="4,80", source=source(rows, 7))


@pytest.mark.parametrize("amount", ["15,48", "15,49", "15,50"])
def test_a_line_amount_from_a_rounded_discounted_net_price_still_proves_the_basis(tmp_path, amount):
    """500 pieces at 3,33 less 7 % per 100: exact net is 3,0969 (amount 15,48), rounded to 3 decimals is 3,097 (15,49), and
    rounded to 2 decimals is 3,10 (15,50). Each proves per 100."""
    titles = Row([Text(0, "Pos", BOLD), Text(25, "Artikel", BOLD), Text(85, "Omschrijving", BOLD), right(255, "Aantal", BOLD),
                  Text(262, "Eenheid", BOLD), Text(310, "Prijs", BOLD), Text(360, "Korting", BOLD), Text(405, "Bedrag", BOLD),
                  Text(455, "Leverdatum", BOLD)], gap=GAP, rule=True)
    pages = [header(*DUTCH) + [titles, Row([Text(0, "10"), Text(25, "PB-2501"), Text(85, "Bout M8"), right(255, "500"),
                                            Text(262, "st"), right(350, "3,33"), right(395, "7 %"), right(445, amount),
                                            Text(455, "15-12-2026")])]]
    rows = drawn(tmp_path, f"rounded_{amount.replace(',', '_')}", pages)
    doc = read(rows, [line(rows, "10", 7, "PB-2501", "500", "3,33", discount_pct=cited(rows, "7 %", 7))])
    assert bases(settle(doc, rows)) == [DocValue(value="100", text=amount, source=source(rows, 7), origin="amount")]


def test_the_line_amount_proves_per_10_for_a_line_that_states_no_basis(tmp_path):
    """50 pieces at 12,50 per 10 make 62,50, which proves per 10 when no basis is stated."""
    rows = drawn(tmp_path, "per_10", per_column([("10", "PB-2502", "Klem M8", "50", "12,50", "", "62,50")], amounts=True))
    doc = read(rows, [line(rows, "10", 7, "PB-2502", "50", "12,50")])
    assert bases(settle(doc, rows)) == [DocValue(value="10", text="62,50", source=source(rows, 7), origin="amount")]


# --- 1. on the line, and lines left alone ---

def test_a_basis_on_the_line_that_its_amount_confirms_is_kept_as_it_is(tmp_path):
    rows = drawn(tmp_path, "carried_amounts", per_column(CARRIED, amounts=True))
    doc = read(rows, [line(rows, "10", 7, "PB-0801", "200", "18,40", price_basis=cited(rows, "100", 7))])
    assert settle(doc, rows) == doc


def test_a_line_without_a_price_or_with_an_unverified_one_is_left_alone(tmp_path):
    """Nothing to settle: the basis stays as read, empty, and is not assumed."""
    rows = drawn(tmp_path, "carried", per_column(CARRIED, amounts=False))
    doc = read(rows, [line(rows, "10", 7, "PB-0801", "200", "", unit_price=NOTHING),
                      line(rows, "20", 8, "PB-0802", "200", "0,22", unit_price=cited(rows, "0,22", 6))])   # quotes a row that does not hold it
    assert doc.lines[1].unit_price.uncertain
    assert bases(settle(doc, rows)) == [DocValue(), DocValue()]


def test_a_basis_marked_unreadable_without_a_text_is_never_filled_or_assumed(tmp_path):
    """A basis that the model saw but could not read and gave no text for (the reader keeps it as DocValue(uncertain=True)) is no
    empty basis: neither the title of the price column nor the line amount fills it, though both give per one here, and on a scan it
    is not assumed per one. Its price goes to the buyer, as a basis the reader cannot read."""
    rows = drawn(tmp_path, "p29", p29_form())
    doc = read(rows, [line(rows, "10", 7, "PB-0101", "100", "12,50"), line(rows, "20", 8, "PB-0102", "250", "0,85")])
    unreadable = doc.model_copy(update={"lines": [each.model_copy(update={"price_basis": DocValue(uncertain=True)}) for each in doc.lines]})
    assert bases(settle(unreadable, rows)) == [DocValue(uncertain=True)] * 2
    assert bases(settle(unreadable, [])) == [DocValue(uncertain=True)] * 2


def test_a_whole_document_without_sources_keeps_its_basis_and_a_line_without_one_is_assumed(tmp_path):
    """An answer that gives whole Documents may give values without sources: a basis and a price that both have none stand on the
    same line."""
    rows = drawn(tmp_path, "carried", per_column(CARRIED, amounts=False))
    doc = Document(kind="confirmation", lines=[
        DocLine(line_id="10", quantity=DocValue(value="200"), unit_price=DocValue(value="18.40"), price_basis=DocValue(value="100")),
        DocLine(line_id="20", quantity=DocValue(value="200"), unit_price=DocValue(value="0.22"))])
    assert bases(settle(doc, rows)) == [DocValue(value="100"), ASSUMED]
    assert bases(settle(doc, [])) == [DocValue(value="100"), ASSUMED]


# --- scans and images ---

def test_on_a_scan_only_the_lines_the_model_names_place_a_basis(tmp_path):
    """No text rows: the model's own page and line numbers say where a value stands, and nothing is read from titles or amounts. A
    basis on the price's line is kept, one cited on a line that holds no order line is from a title or words, one cited on another
    order line's row stays as read (the known limit of a scan), one the model marks or cannot read stays, and an empty one is
    assumed per one."""
    rows = drawn(tmp_path, "scan", per_column(CARRIED + [("40", "PB-0804", "Plug M10", "10", "2,50", "doos", ""),
                                                         ("50", "PB-0805", "Pen M10", "10", "3,50", "", "")], amounts=False))
    marked = cited(rows, "100", 11) | {"uncertain": True}
    doc = read([], [line(rows, "10", 7, "PB-0801", "200", "18,40", price_basis=cited(rows, "100", 7)),
                    line(rows, "20", 8, "PB-0802", "200", "0,22", price_basis=cited(rows, "100", 7)),
                    line(rows, "30", 9, "PB-0803", "300", "1,10"),
                    line(rows, "40", 10, "PB-0804", "10", "2,50", price_basis=cited(rows, "doos", 10)),
                    line(rows, "50", 11, "PB-0805", "10", "3,50", price_basis=marked)])
    settled = settle(doc, [])
    assert bases(settled) == [*bases(doc)[:2], ASSUMED, *bases(doc)[3:]]
    rows = drawn(tmp_path, "sentence", english_with_a_sentence())
    doc = read([], [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs", price_basis=cited(rows, "per 1,000 pcs", 6))], "en")
    assert bases(settle(doc, [])) == [DocValue(value="1000", text="per 1,000 pcs", source=source(rows, 6), origin="title")]


# --- what the settlement never does ---

def every_drawn_reading(tmp_path) -> list[tuple[Document, list[TextRow]]]:
    """The readings of the tests above that change in the settlement, each with its rows."""
    found = []
    rows = drawn(tmp_path, "two_lines", title_of_two_lines())
    found.append((read(rows, [line(rows, "10", 8, "PB-0701", "500", "4,80", price_basis=cited(rows, "Prijs", 6)),
                              line(rows, "20", 9, "PB-0702", "200", "11,25")]), rows))
    rows = drawn(tmp_path, "german", german_on_two_pages())
    found.append((read(rows, [line(rows, "10", 7, "PB-0201", "1.000", "4,80", unit="Stk", price_basis=cited(rows, "Stück", 6))], "de"), rows))
    rows = drawn(tmp_path, "two_titles", two_price_titles())
    found.append((read(rows, [line(rows, "10", 7, "PB-1101", "50", "12,50", discount_pct=cited(rows, "10 %", 7),
                                   net_price=cited(rows, "11,25", 7))]), rows))
    rows = drawn(tmp_path, "carried_amounts", per_column(CARRIED, amounts=True))
    found.append((read(rows, [line(rows, "10", 7, "PB-0801", "200", "18,40", price_basis=cited(rows, "1", 7)),
                              line(rows, "20", 8, "PB-0802", "200", "0,22", price_basis=cited(rows, "100", 7)),
                              line(rows, "30", 9, "PB-0803", "300", "1,10", price_basis=cited(rows, "100", 7))]), rows))
    rows = drawn(tmp_path, "sentence", english_with_a_sentence())
    found.append((read(rows, [line(rows, "1", 8, "PB-0301", "5,000", "14.50", unit="pcs"),
                              line(rows, "2", 9, "PB-0302", "10,000", "9.20", unit="pcs", price_basis=cited(rows, "per 100", 6))], "en"), rows))
    rows = drawn(tmp_path, "no_title", no_title_row())
    found.append((read(rows, [line(rows, "10", 7, "PB-0401", "10", "12,50")]), rows))
    return found


def test_the_settlement_gives_a_new_document_and_settles_each_line_once(tmp_path):
    """The reading is not changed, and a settled reading settles to itself: a basis with an origin or a doubt is left as it is, and
    every other one comes out the same way again."""
    for doc, rows in every_drawn_reading(tmp_path):
        read_before = doc.model_dump()
        settled = settle(doc, rows)
        assert settled != doc and doc.model_dump() == read_before
        assert settle(settled, rows) == settled
        assert settle(settled, []) == settled


def test_a_document_of_another_kind_is_not_settled(tmp_path):
    for doc, rows in every_drawn_reading(tmp_path):
        for kind in ("cart", "po"):
            other = doc.model_copy(update={"kind": kind})
            assert settle(other, rows) is other


def test_sources_that_point_nowhere_and_a_price_that_is_not_on_its_row_settle_without_an_error(tmp_path):
    """A source on a page or a line the PDF does not have (the reader's own numbers when its quote is not found, or a document made
    by hand), and a price whose text is not on the row it cites: nothing can be read from a title or an amount, so the empty basis
    is assumed per one and a basis cited on a line that holds no order line keeps its value."""
    rows = drawn(tmp_path, "carried_amounts", per_column(CARRIED, amounts=True))
    nowhere, first_row = SourceRef(page=3, line=99, text="not on any page"), SourceRef(page=1, line=1, text="?")
    doc = Document(kind="confirmation", lines=[
        DocLine(line_id="10", item_code=DocValue(value="PB-0801", text="PB-0801", source=nowhere),
                quantity=DocValue(value="200", text="200", source=nowhere), unit_price=DocValue(value="18.40", text="18,40", source=nowhere),
                price_basis=DocValue(value="100", text="100", source=first_row)),
        DocLine(line_id="20", quantity=DocValue(value="200", text="200", source=source(rows, 8)),
                unit_price=DocValue(value="0.22", text="9,99", source=source(rows, 8)))])
    assert bases(settle(doc, rows)) == [doc.lines[0].price_basis.model_copy(update={"origin": "title"}), ASSUMED]


# --- the made-up set ---

def test_the_made_up_confirmations_come_out_of_the_settlement_as_they_were_read(madeup_out):
    """Every priced line of the made-up set states its basis on its own row and none prints a line amount: the perfect readings of
    the 20 confirmations, as the reader makes them, and the parser's readings of the 18 with a text layer settle to themselves. The
    golden record of the made-up batch and the recorded answers rest on this."""
    templates, parsed = load_templates(), 0
    for spec in load_specs(REPO_ROOT / "aid" / "madeup" / "spec"):
        if spec.confirmation is None:
            continue
        pdf = madeup_out / f"{spec.case_id}_conf.pdf"
        rows = extract_rows(pdf)
        reading = Reading.model_validate_json(answer_from_spec(spec.case_id))
        doc = _document(reading, "confirmation", DECIMAL_COMMA[reading.language], [row.line for row in rows], source_file=pdf.name,
                        pages=1, reader="llm:test:v2")
        assert settle(doc, rows) == doc, spec.case_id
        template = detect_template(pdf, templates)
        if template is not None:
            parsed += 1
            by_parser = read_with_template(pdf, template)
            assert settle(by_parser, rows) == by_parser, spec.case_id
    assert parsed == 18


# --- 4. the PO's lines ---

def test_a_po_line_without_a_basis_is_filled_with_per_one_for_the_comparison():
    """The code counts a PO line without a basis as per one (routing.py, by_hand.py); the fill writes it down on a copy, so that a
    settled basis can be converted to it. A basis the PO states, or one it marks unreadable, is left as it is."""
    stated, unreadable = DocValue(value="100", text="100"), DocValue(text="doos", uncertain=True)
    po = Document(kind="po", lines=[DocLine(line_id="1", price_basis=stated), DocLine(line_id="2"),
                                    DocLine(line_id="3", price_basis=unreadable), DocLine(line_id="4")])
    filled, ids = fill_po_basis(po)
    assert ids == ["2", "4"]
    assert bases(filled) == [stated, DocValue(value="1"), unreadable, DocValue(value="1")]
    assert bases(po) == [stated, DocValue(), unreadable, DocValue()]
    assert fill_po_basis(filled) == (filled, [])
