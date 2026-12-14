import json
from datetime import date

import pytest
from pydantic import ValidationError

from aid.schema import (BasisDoubt, DocLine, DocValue, Document, SourceRef, document_schema, normalize_basis,
                        normalize_currency, normalize_date, normalize_number, normalize_unit)


@pytest.mark.parametrize("text,expected", [("1.234,50", "1234.50"), ("12,5", "12.5"), ("1,234.50", "1234.50"), ("€ 12,50", "12.50"), ("12.50", "12.50"), ("abc", None)])
def test_normalize_number(text, expected): assert normalize_number(text) == expected

@pytest.mark.parametrize("text,expected", [("per 100", "100"), ("/100 st", "100"), ("per stuk", "1"), ("pro Stück", "1"), ("per 1000", "1000")])
def test_normalize_basis(text, expected): assert normalize_basis(text) == expected

def test_week_number_at_year_boundary():
    assert normalize_date("KW 1", date(2026, 12, 28)) == "2027-W01"
    assert normalize_date("week 47", date(2026, 11, 3)) == "2026-W47"
    assert normalize_date("16.11.2026 - 20.11.2026", None) == "2026-11-16/2026-11-20"
    assert normalize_date("16-11-2026", None) == "2026-11-16"

def test_missing_is_not_zero():
    v = DocValue(); assert v.missing and v.value is None

def test_schema_is_strict():
    s = document_schema(); assert s["additionalProperties"] is False and "lines" in s["properties"]


# The tests below cover what the brief's rulings add to the five above.

# --- the document model ---

def test_a_value_is_missing_when_it_has_no_normalised_value():
    assert DocValue(value=None, text="about 12", uncertain=True).missing     # found on the document, but not readable as a value
    assert not DocValue(value="0", text="0").missing                         # zero is a value
    assert "missing" not in DocValue().model_dump()                         # a property, not a stored field


def test_default_values_are_not_shared_between_instances():
    a, b = DocLine(line_id="1"), DocLine(line_id="2")
    a.quantity.value = "5"
    assert a.quantity is not b.quantity and b.quantity.missing
    d, e = Document(kind="po"), Document(kind="po")
    d.currency.value = "EUR"
    d.lines.append(a)
    assert e.currency.missing and e.lines == []


def test_document_defaults_and_kinds():
    d = Document(kind="cart")
    assert (d.lines, d.source_file, d.pages, d.reader) == ([], "", 0, "")
    header = ("po_reference", "version_hint", "supplier", "document_date", "currency", "incoterm", "capture_date")
    assert all(getattr(d, name).missing for name in header)
    line = ("item_code", "description", "quantity", "unit", "unit_price", "price_basis", "discount_pct", "net_price", "delivery_date")
    assert all(getattr(DocLine(line_id="1"), name).missing for name in line)
    for kind in ("po", "confirmation", "cart"):
        assert Document(kind=kind).kind == kind
    with pytest.raises(ValidationError):
        Document(kind="invoice")


def test_document_round_trips_through_json():
    src = SourceRef(page=1, line=7, text="KM-1001  3 st  12,50")
    doc = Document(kind="confirmation", source_file="MU01_conf.pdf", pages=1, reader="parser:table_nl",
                   po_reference=DocValue(value="250101", text="250101", source=src),
                   lines=[DocLine(line_id="1", item_code=DocValue(value="KM-1001", text="KM-1001", source=src),
                                  unit_price=DocValue(value="12.50", text="12,50", source=src, uncertain=True))])
    assert Document.model_validate_json(doc.model_dump_json()) == doc


# --- where a confirmation's price basis came from (aid/readers/price_basis.py) ---

ROW = SourceRef(page=1, line=7, text="10 PB-0101 Bout M8 100 st 12,50 1.250,00 15-12-2026")


def test_a_value_without_an_origin_or_a_doubt_is_written_as_before():
    """origin and doubt are left out of the JSON while they are None, so that a record written before them, and every value they do
    not concern, stays byte for byte as it was; such a record reads back with neither."""
    value = DocValue(value="12.50", text="12,50", source=ROW)
    written = ('{"value":"12.50","text":"12,50","source":{"page":1,"line":7,"text":"10 PB-0101 Bout M8 100 st 12,50 1.250,00 15-12-2026"},'
               '"uncertain":false}')
    assert value.model_dump_json() == written
    assert list(value.model_dump()) == list(value.model_dump(mode="json")) == ["value", "text", "source", "uncertain"]
    assert list(Document(kind="confirmation", lines=[DocLine(line_id="1")]).model_dump()["lines"][0]["price_basis"]) == [
        "value", "text", "source", "uncertain"]
    read = DocValue.model_validate_json(written)
    assert read == value and (read.origin, read.doubt) == (None, None)


def test_a_settled_basis_is_written_with_its_origin_and_its_doubt():
    title = SourceRef(page=1, line=6, text="Pos Artikel Omschrijving Aantal Eenh. Prijs/eenh. Bedrag Leverdatum")
    doubt = BasisDoubt(basis="100", by="amount", text="1.250,00", source=ROW)
    basis = DocValue(value="1", text="Prijs/eenh.", source=title, uncertain=True, origin="title", doubt=doubt)
    assert basis.model_dump(mode="json")["origin"] == "title"
    assert basis.model_dump(mode="json")["doubt"] == {"basis": "100", "by": "amount", "text": "1.250,00", "source": ROW.model_dump()}
    assert DocValue(value="1", origin="assumed").model_dump() == {"value": "1", "text": None, "source": None, "uncertain": False,
                                                                   "origin": "assumed"}
    doc = Document(kind="confirmation", lines=[DocLine(line_id="10", price_basis=basis)])
    assert Document.model_validate_json(doc.model_dump_json()) == doc


def test_an_origin_and_a_doubt_take_only_their_own_words():
    assert [DocValue(origin=origin).origin for origin in ("title", "amount", "assumed")] == ["title", "amount", "assumed"]
    assert BasisDoubt(basis="100", by="title") == BasisDoubt(basis="100", by="title", text=None, source=None)
    with pytest.raises(ValidationError):
        DocValue(origin="line")                              # a basis stated on the line has no origin
    with pytest.raises(ValidationError):
        BasisDoubt(basis="100", by="assumed")


# --- numbers ---

@pytest.mark.parametrize("text,expected", [
    ("1.234.567,89", "1234567.89"), ("1,234,567.89", "1234567.89"),          # either mark can be the thousands mark
    ("1.234,5", "1234.5"), ("1.234,567", "1234.567"), ("1,234.567", "1234.567"),
    ("€ 1.234,50", "1234.50"), ("12,50 €", "12.50"), ("EUR 12.50", "12.50"), ("$12.5", "12.5"), ("£ 1,234.50", "1234.50"),
    ("1234,5", "1234.5"), ("1234.5678", "1234.5678"), ("0,5", "0.5"), ("0.125", "0.125"),
    ("12", "12"), ("0", "0"), ("0,00", "0.00"),                                # zero is a value, and the printed decimals stay
    ("  12,50  ", "12.50"), ("Price: 12,50 each", "12.50"),
    ("1 234,50", "1234.50"), ("1\u00a0234,50", "1234.50"), ("1'234.50", "1234.50"), ("12 345", "12345"),   # a space or apostrophe is a thousands mark
    ("-12,50", "-12.50"), ("€ -12,50", "-12.50"), ("-€ 12,50", "-12.50"), ("-5 %", "-5"),
    ("12-14", "12"), ("KM-12", "12"),                                          # a hyphen after a digit or a letter is no minus sign
    ("€ 12,50 / 100 st", "12.50"), ("12,50 per 100", "12.50"), ("12,50\n/ 100 st", "12.50"),   # the first number is the one read
])
def test_normalize_number_formats(text, expected): assert normalize_number(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("1.234", "1.234"), ("1,234", "1.234"), ("12.345", "12.345"),              # one mark and three digits, no sign of money: a decimal mark
    ("€ 1.234", "1234"), ("1,234 EUR", "1234"), ("$1,234", "1234"), ("EUR 12.345", "12345"),   # a currency mark: a thousands mark
    ("1.234.567", "1234567"), ("1,234,567", "1234567"),                        # a second group: a thousands mark
    ("0.123", "0.123"), ("1.2345", "1.2345"), ("12.34", "12.34"),              # not a group of three: a decimal mark
])
def test_normalize_number_one_mark_followed_by_three_digits(text, expected): assert normalize_number(text) == expected


@pytest.mark.parametrize("text,decimal_comma,expected", [
    ("1.000", True, "1000"), ("1,000", False, "1000"),                         # the convention names the thousands mark ...
    ("1.000", False, "1.000"), ("1,000", True, "1.000"),                       # ... and the decimal mark
    ("1.000,50", True, "1000.50"), ("1,000.50", False, "1000.50"),
    ("12,5", True, "12.5"), ("12.5", False, "12.5"),
    ("12,50", False, "12.50"), ("12.50", True, "12.50"),                       # a mark and two digits at the end is always a decimal mark
    ("12.345", True, "12345"), ("12,345", False, "12345"), ("12.345", False, "12.345"), ("12,345", True, "12.345"),
    ("1.234.567", True, "1234567"), ("1,234,567", False, "1234567"),
    ("1 000", True, "1000"), ("1 000,50", True, "1000.50"), ("1'000.50", False, "1000.50"),   # a space or apostrophe never was ambiguous
    ("€ 1.000", True, "1000"), ("€ 1.000", False, "1.000"),                   # given the convention, a currency sign decides nothing
    ("1.000 st", True, "1000"),
    ("-1.000,50", True, "-1000.50"), ("€ 12,50 / 1.000 st", True, "12.50"),
])
def test_normalize_number_with_the_convention_of_the_document(text, decimal_comma, expected):
    assert normalize_number(text, decimal_comma=decimal_comma) == expected


@pytest.mark.parametrize("text,decimal_comma,expected", [
    ("1,234.50", True, "1234.50"), ("1.234,50", False, "1234.50"),             # both marks: the last one is the decimal mark
    ("1.234.567", False, "1234567"), ("1,234,567", True, "1234567"),           # a mark that repeats is a thousands mark
    ("12,5", False, "12.5"), ("12.5", True, "12.5"), ("1.2345", True, "1.2345"), ("1,2345", False, "1.2345"),   # no grouping explains these
    ("0.123", True, "0.123"), ("0,123", False, "0.123"),
])
def test_a_text_that_only_one_reading_explains_keeps_it_whatever_the_convention(text, decimal_comma, expected):
    assert normalize_number(text, decimal_comma=decimal_comma) == expected


@pytest.mark.parametrize("text,expected", [("1.234", "1.234"), ("€ 1.234", "1234"), ("1,234 EUR", "1234"), ("1.234.567", "1234567"),
                                           ("12,5", "12.5"), ("1.234,50", "1234.50"), ("abc", None)])
def test_decimal_comma_none_is_the_rule_without_a_convention(text, expected):
    assert normalize_number(text, decimal_comma=None) == expected == normalize_number(text)


@pytest.mark.parametrize("text", ["abc", "", "   ", "€", "-", "1.234,56,7", "12.34.56", "1,234,56", "1.234,567.89", "1.23.456"])
def test_normalize_number_refuses_what_it_cannot_read(text): assert normalize_number(text) is None


@pytest.mark.parametrize("decimal_comma", [True, False])
@pytest.mark.parametrize("text", ["abc", "", "   ", "€", "-", "1.234,56,7", "12.34.56", "1,234,56", "1.234,567.89", "1.23.456"])
def test_normalize_number_refuses_the_same_texts_with_a_convention(text, decimal_comma):
    assert normalize_number(text, decimal_comma=decimal_comma) is None


# --- price basis and unit ---

@pytest.mark.parametrize("text,expected", [
    ("pro 100", "100"), ("100", "100"), ("100 st", "100"), ("per 100 Stück", "100"), ("per 10", "10"),
    ("€ 12,50 / 100 st", "100"), ("12,50 per 100", "100"), ("1.234,50 / 100", "100"), ("12,50\n/ 100 st", "100"),   # the price in front is not the basis
    ("€ 13 / 100 st", "100"), ("13 per 1000", "1000"),                          # not even a price that is a whole number
    ("per 1.000", "1000"), ("per 1,000 st", "1000"), ("per 1 000", "1000"),
    ("each", "1"), ("per piece", "1"), ("pro Einheit", "1"), ("per eenheid", "1"), ("€ 12,50 / stuk", "1"), ("per m", "1"), ("per kg", "1"),
])
def test_normalize_basis_other_forms(text, expected): assert normalize_basis(text) == expected


@pytest.mark.parametrize("text", ["", "abc", "per 0", "per 2,5", "12,50", "netto"])
def test_normalize_basis_refuses_what_it_cannot_read(text): assert normalize_basis(text) is None


@pytest.mark.parametrize("text,expected", [
    # A whole number that is not the basis (a price, a minimum, the 2 of m2) must not become the basis:
    # a wrong basis is not None, so it would reach the price comparison as if it had been read.
    ("€ 13 / stuk", "1"), ("40 EUR / pc", "1"), ("EUR 40 each", "1"), ("1,250 / stuk", "1"), ("2,345 EUR per st", "1"),
    ("per m2", "1"), ("€ 25,00 per m2", "1"), ("per 100 m2", "100"), ("per m3", "1"), ("pro Stück ab 5 St.", "1"),
])
def test_normalize_basis_takes_no_number_that_is_not_the_basis(text, expected): assert normalize_basis(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("/100st", "100"), ("12,50/100stk", "100"), ("per 100m", "100"), ("per 100m2", "100"),     # the unit may be glued to the basis
    ("je 100 Stück", "100"), ("à 100", "100"), ("p. 100 st", "100"), ("p.100", "100"), ("PER 100", "100"),   # more ways to say "per"
    ("per 100 / per 1000", "1000"),                                                         # of several, the last counts
    ("m2", "1"), ("100.", "100"), ("100 St.", "100"),
])
def test_normalize_basis_after_a_word_for_per_or_alone(text, expected): assert normalize_basis(text) == expected


@pytest.mark.parametrize("text,expected", [
    # A basis introduced by a preposition is still a basis: without these words the unit word behind the number
    # would turn it into "1", a wrong value that is not None and could hide a real basis difference.
    ("für 100 Stück", "100"), ("Preis für 100 Stück", "100"), ("for 100 pcs", "100"),
    ("voor 100 stuks", "100"), ("zu 100 Stück", "100"), ("bei 100 Stück", "100"),
    ("FÜR 100 STÜCK", "100"), ("Price for 1.000 pcs", "1000"), ("12,50 voor 1000 st", "1000"), ("€ 12,50 zu 100", "100"),
])
def test_normalize_basis_after_a_preposition(text, expected): assert normalize_basis(text) == expected


def test_a_basis_difference_between_the_po_and_the_confirmation_is_not_hidden():
    # both sides used to read "1": the confirmation's "für 100 St." was cut down to its unit word
    assert normalize_basis("12,50 per stuk") == "1"
    assert normalize_basis("12,50 für 100 St.") == "100"


@pytest.mark.parametrize("text", ["super 100", "stop. 100", "dafür 100", "ervoor 100", "dazu 100", "dabei 100", "therefor 100", "pk 100"])
def test_a_word_for_per_counts_only_as_a_whole_word(text):
    # each of these ends in a word for "per" or looks like "p." ("pk"), but is another word
    assert normalize_basis(text) is None


@pytest.mark.parametrize("text", ["40 EUR", "€ 13", "2,5 m", "per 2,5 m", "per 100,00", "x5"])
def test_normalize_basis_refuses_a_number_that_cannot_be_the_basis(text): assert normalize_basis(text) is None


@pytest.mark.parametrize("text,expected", [
    # A sentence that states the basis for the whole document often holds a date too (prompt version 2 asks the reader for such a
    # sentence): its day, month or year is never the basis.
    ("Prijzen per 100 stuks, levering per 15-12-2026", "100"), ("prices per 100 pcs as of 1/1/2027", "100"),
    ("Preis/100 St. (Stand 12/2026)", "100"), ("Preise gültig bis 31.12.2026, je 100 Stück", "100"), ("per 2026-12-18 per 100", "100"),
    ("per 15-12-2026", None), ("Prijzen geldig per 01-01-2027", None),
])
def test_normalize_basis_reads_no_date_as_the_basis(text, expected): assert normalize_basis(text) == expected


@pytest.mark.parametrize("text,expected", [
    # A price and its basis are no date, with a decimal point or without decimals as well: a day has the same mark twice and a year
    # of four digits, and a month a year from 1900 to 2099.
    ("12.50/100", "100"), ("€ 12.50/1000 pcs", "1000"), ("4.80/100 pcs", "100"), ("12,50/1000 st", "1000"), ("€ 13/1000 st", "1000"),
    ("€ 12/1000 st", "1000"),
])
def test_a_price_before_its_basis_is_no_date(text, expected): assert normalize_basis(text) == expected


@pytest.mark.parametrize("text", ["Stückpreis", "Stuksprijs", "Stukprijs", "Eenheidsprijs", "Einzelpreis", "Einheitspreis", "STÜCKPREIS",
                                  "Stückpreis", "Einzelpreis EUR"])
def test_a_word_for_the_price_of_one_piece_is_per_one(text): assert normalize_basis(text) == "1"


def test_normalize_basis_reads_a_decomposed_umlaut():
    # "Stück" with a combining diaeresis, as a PDF can give it
    assert normalize_basis("pro Stu\u0308ck") == "1"
    assert normalize_basis("100 Stu\u0308ck") == "100"


@pytest.mark.parametrize("text,expected", [
    # The title of a price column that states the basis of every line under it, as the practice set of the price basis prints it
    # (aid/basis_practice). The first three: "Prijs/eenh." is PB01's own made-up title, a title that states per one, with "eenh" short
    # for eenheid; before the practice set "eenh" was no word for one unit.
    ("Prijs/eenh.", "1"), ("eenh.", "1"), ("per eenh", "1"),
    ("Preis/Einh.", "1"), ("Preis je Einh.", "1"), ("Pr./Einh.", "1"),        # "Einh.", Einheit shortened: the German twin of "eenh"
    ("Preis je 100 Stück", "100"), ("Price per 1,000", "1000"), ("Preis/50 Stk.", "50"), ("Prijs per stuk", "1"),
    ("Alle prijzen zijn per 10 stuks.", "10"),                               # in words, for the whole document
])
def test_normalize_basis_reads_the_title_of_a_price_column(text, expected): assert normalize_basis(text) == expected


@pytest.mark.parametrize("text,expected", [
    # "ME", Mengeneinheit: the German abbreviation of the unit of quantity, as a price per unit is titled ("Preis/ME"). Before, such a
    # title read as no basis, the reader's basis was then uncertain and the price left uncompared.
    ("Preis/ME", "1"), ("Preis je ME", "1"), ("preis pro me", "1"), ("100 ME", "100"), ("Preis je 100 ME", "100"),
])
def test_normalize_basis_reads_me_as_one_unit(text, expected): assert normalize_basis(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("st", "pc"), ("stk", "pc"), ("stuk", "pc"), ("stuks", "pc"), ("pcs", "pc"), ("pc", "pc"), ("piece", "pc"), ("Stück", "pc"),
    ("St.", "pc"), ("PCS", "pc"), ("Stu\u0308ck", "pc"),                      # the last one is "Stück" with a combining diaeresis, as a PDF can give it
    ("m", "m"), ("mtr", "m"), ("meter", "m"), ("M", "m"),
    ("kg", "kg"), ("KG", "kg"), ("l", "l"), ("L", "l"), ("Liter", "l"),
    ("Doos", "doos"), ("  Set ", "set"), ("m2", "m2"), ("100  Stk", "100 stk"),   # anything else: the lower-cased text
])
def test_normalize_unit(text, expected): assert normalize_unit(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "."])
def test_normalize_unit_of_nothing_is_none(text): assert normalize_unit(text) is None


@pytest.mark.parametrize("text,expected", [
    # Two more forms of pieces, found by the screen of the practice set of the price basis (aid/basis_practice): the German "Stck"
    # (Stück shortened) and "EA" (each), which English documents print in a unit column.
    ("Stck", "pc"), ("Stck.", "pc"), ("STCK", "pc"), ("EA", "pc"), ("ea", "pc"),
])
def test_normalize_unit_reads_stck_and_ea_as_pieces(text, expected): assert normalize_unit(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("each", "pc"), ("Each", "pc"), ("EACH.", "pc"),
    ("meters", "m"), ("metres", "m"), ("Meters", "m"),
    ("kilo", "kg"), ("kilos", "kg"), ("Kilos", "kg"),
    ("liters", "l"), ("litres", "l"), ("Litres", "l"),
])
def test_normalize_unit_reads_plural_and_common_aliases(text, expected): assert normalize_unit(text) == expected


# --- dates ---

@pytest.mark.parametrize("text,expected", [
    ("16-11-2026", "2026-11-16"), ("16.11.2026", "2026-11-16"), ("2026-11-16", "2026-11-16"), ("16/11/2026", "2026-11-16"),
    ("6-1-2026", "2026-01-06"), ("  16.11.2026 ", "2026-11-16"), ("29.02.2028", "2028-02-29"), ("2026/11/16", "2026-11-16"),
    ("03/04/2026", "2026-04-03"),                                              # day first: the third of April
])
def test_normalize_date_numeric_formats(text, expected): assert normalize_date(text, None) == expected


@pytest.mark.parametrize("text", [
    "", "abc", "31.02.2026", "29.02.2027", "13-13-2026", "11/16/2026", "2026-13-01",       # not a date: day first, so 11/16 has no month 16
    "16.11.", "16-11.2026", "16.11.2026 10:30", "week",                                   # no year, mixed marks, a time, no number
    "week 100", "KW 47/26", "2026-W47-2025", "week 47 and more", "47",                    # three-digit week, two-digit year, two years, trailing words, no week word
])
def test_normalize_date_refuses_what_it_cannot_read(text): assert normalize_date(text, date(2026, 11, 3)) is None


@pytest.mark.parametrize("text,expected", [
    # The second finding of 7 December 2026: a confirmation printed each delivery date with the name of its month ("3 Feb 2027").
    # That read as no date, so no delivery date of the confirmation was compared and every line went to the buyer.
    ("3 Feb 2027", "2027-02-03"), ("10 February 2027", "2027-02-10"), ("03 feb 2027", "2027-02-03"), ("3 Feb. 2027", "2027-02-03"),
    ("3 FEB 2027", "2027-02-03"), ("  3  Feb   2027 ", "2027-02-03"), ("3-Feb-2027", "2027-02-03"), ("03FEB2027", "2027-02-03"),
    ("3 februari 2027", "2027-02-03"), ("3 febr. 2027", "2027-02-03"), ("3. Februar 2027", "2027-02-03"),          # Dutch and German
    ("1 jan 2027", "2027-01-01"), ("1 januari 2027", "2027-01-01"), ("1. Januar 2027", "2027-01-01"), ("1 January 2027", "2027-01-01"),
    ("3 mrt 2027", "2027-03-03"), ("3 maart 2027", "2027-03-03"), ("3 Mar 2027", "2027-03-03"), ("3 March 2027", "2027-03-03"),
    ("3. M\u00e4rz 2027", "2027-03-03"), ("3. Ma\u0308rz 2027", "2027-03-03"), ("3. Maerz 2027", "2027-03-03"),   # the a umlaut, composed or not
    ("4 apr 2027", "2027-04-04"), ("4 April 2027", "2027-04-04"), ("2 mei 2027", "2027-05-02"), ("2 May 2027", "2027-05-02"),
    ("2. Mai 2027", "2027-05-02"), ("6 jun 2027", "2027-06-06"), ("6 juni 2027", "2027-06-06"), ("6 June 2027", "2027-06-06"),
    ("7 jul 2027", "2027-07-07"), ("7 juli 2027", "2027-07-07"), ("7 July 2027", "2027-07-07"), ("8 aug 2027", "2027-08-08"),
    ("8 augustus 2027", "2027-08-08"), ("8 August 2027", "2027-08-08"), ("9 sep 2027", "2027-09-09"), ("9 Sept 2027", "2027-09-09"),
    ("9 september 2027", "2027-09-09"), ("7 okt 2027", "2027-10-07"), ("7 Oct 2027", "2027-10-07"), ("7 oktober 2027", "2027-10-07"),
    ("7 October 2027", "2027-10-07"), ("5 nov 2027", "2027-11-05"), ("5 November 2027", "2027-11-05"), ("24 dec 2027", "2027-12-24"),
    ("24 Dez 2027", "2027-12-24"), ("24 december 2027", "2027-12-24"), ("24. Dezember 2027", "2027-12-24"),
    ("Feb 3, 2027", "2027-02-03"), ("February 3 2027", "2027-02-03"), ("Sept. 9, 2027", "2027-09-09"),             # the month first
    ("3rd Feb 2027", "2027-02-03"), ("1st March 2027", "2027-03-01"), ("February 22nd, 2027", "2027-02-22"), ("29 Feb 2028", "2028-02-29"),
])
def test_normalize_date_reads_a_month_by_its_name(text, expected): assert normalize_date(text, None) == expected


@pytest.mark.parametrize("text", [
    "31 Feb 2027", "29 Feb 2027", "0 Feb 2027", "32 Jan 2027",          # a day that does not exist
    "3 Feb 27", "3 Feb", "Feb 2027", "Feb 3",                            # a two-digit year, no year, no day
    "3 Feber 2027", "3 Febx 2027", "3 M 2027", "3 Ma 2027",              # no name of a month
    "3 Feb 2027 10:30", "Wed 3 Feb 2027", "3 Feb 2027 - 5 Feb 2027",     # a time, a weekday, a range with names: not read
    "3 Feb/2027", "Feb 3 , 2027x",
])
def test_normalize_date_refuses_a_month_name_it_cannot_read(text): assert normalize_date(text, date(2026, 11, 3)) is None


@pytest.mark.parametrize("text,expected", [
    # Found on 7 December 2026 by reading every confirmation of the unseen set perfectly: three more ways a supplier prints a
    # delivery date that read as no date. A year of two digits, day first, is a year of this century.
    ("03/02/27", "2027-02-03"), ("03.02.27", "2027-02-03"), ("16-11-26", "2026-11-16"), ("3/2/27", "2027-02-03"), ("29.02.28", "2028-02-29"),
    # A range whose first day has no year takes the year of its last day, and the year before when it would else come after it.
    ("03.02.-05.02.2027", "2027-02-03/2027-02-05"), ("03.02. - 05.02.2027", "2027-02-03/2027-02-05"),
    ("03-02 t/m 05-02-2027", "2027-02-03/2027-02-05"), ("3-2 t/m 5-2-2027", "2027-02-03/2027-02-05"), ("03.02 - 05.02.2027", "2027-02-03/2027-02-05"),
    ("29.12.-03.01.2027", "2026-12-29/2027-01-03"), ("03.02.-05.02.27", "2027-02-03/2027-02-05"), ("03/02 - 05/02/2027", "2027-02-03/2027-02-05"),
    # The words between the two days of a range, in Dutch, German and English.
    ("03-02-2027 t/m 05-02-2027", "2027-02-03/2027-02-05"), ("03-02-2027 tot en met 05-02-2027", "2027-02-03/2027-02-05"),
    ("03-02-2027 tot 05-02-2027", "2027-02-03/2027-02-05"), ("03.02.2027 bis 05.02.2027", "2027-02-03/2027-02-05"),
    ("03/02/2027 to 05/02/2027", "2027-02-03/2027-02-05"), ("03-02 tot en met 05-02-2027", "2027-02-03/2027-02-05"),
    ("03.02. bis 05.02.2027", "2027-02-03/2027-02-05"), ("03-02-27 t/m 05-02-27", "2027-02-03/2027-02-05"),
])
def test_normalize_date_reads_a_short_year_and_a_short_range(text, expected): assert normalize_date(text, None) == expected


@pytest.mark.parametrize("text", [
    "05.02.-03.02.2027x", "03.13.-05.02.2027", "31.02.-05.03.2027", "03.02.-05.02.", "03.02.-05.02",      # no date in it, or no year at all
    "05.02.-03.02.2027", "01.07.-30.06.2027",                                                              # the first after the last, and no short range over the new year
    "05-02-2027 t/m 03-02-2027", "03-02 t/m 05-02", "t/m 05-02-2027", "03-02 t/m", "03-02 and 05-02-2027",  # the first after the last, half a range, another word
    "16-11-2", "1-2-3", "16-11-026", "2026-11-6-1", "27-02-03 10:30", "KW 47/26",                          # no year of two or four digits; a week keeps its rule
])
def test_normalize_date_refuses_a_short_form_it_cannot_read(text): assert normalize_date(text, date(2026, 11, 3)) is None


@pytest.mark.parametrize("text", ["week 47", "Week 47", "wk 47", "wk47", "WK. 47", "KW 47", "kw47", "KW-47", "CW 47", "cw47", "W47", "w 47"])
def test_week_words(text): assert normalize_date(text, date(2026, 11, 3)) == "2026-W47"


def test_week_numbers_have_two_digits():
    assert normalize_date("week 1", date(2026, 1, 15)) == "2026-W01"
    assert normalize_date("KW 01", date(2026, 1, 15)) == "2026-W01"
    assert normalize_date("kw 9", date(2026, 2, 10)) == "2026-W09"


def test_a_week_more_than_182_days_before_the_document_date_is_next_year():
    # The Monday of week 19 of 2026 is 4 May: exactly 182 days before Monday 2 November, 183 days before Tuesday 3 November.
    assert normalize_date("week 19", date(2026, 11, 2)) == "2026-W19"
    assert normalize_date("week 19", date(2026, 11, 3)) == "2027-W19"
    assert normalize_date("week 18", date(2026, 11, 2)) == "2027-W18"
    assert normalize_date("week 20", date(2026, 11, 3)) == "2026-W20"


def test_a_week_number_needs_a_document_date_or_a_year():
    assert normalize_date("week 47", None) is None
    assert normalize_date("KW 47/2026", None) == "2026-W47"
    assert normalize_date("week 47 2026", None) == "2026-W47"
    assert normalize_date("W47-2026", None) == "2026-W47"
    assert normalize_date("2026-W47", None) == "2026-W47"
    assert normalize_date("2026W47", None) == "2026-W47"
    assert normalize_date("KW 47/2027", date(2026, 11, 3)) == "2027-W47"        # a given year is used as it stands


@pytest.mark.parametrize("text,document_date", [
    ("week 0", date(2026, 11, 3)), ("week 54", date(2026, 11, 3)),
    ("week 53", date(2027, 6, 1)), ("2027-W53", None),                  # 2027 has 52 weeks
])
def test_a_week_that_does_not_exist_is_none(text, document_date): assert normalize_date(text, document_date) is None


def test_week_53_exists_in_a_year_with_53_weeks():
    assert normalize_date("week 53", date(2026, 12, 14)) == "2026-W53"
    assert normalize_date("2026-W53", None) == "2026-W53"


@pytest.mark.parametrize("text,expected", [
    ("16.11.2026 - 20.11.2026", "2026-11-16/2026-11-20"), ("16.11.2026-20.11.2026", "2026-11-16/2026-11-20"),
    ("16.11.2026 \u2013 20.11.2026", "2026-11-16/2026-11-20"), ("16.11.2026 / 20.11.2026", "2026-11-16/2026-11-20"),   # the first one on this line has an en dash
    ("16-11-2026 - 20-11-2026", "2026-11-16/2026-11-20"), ("16-11-2026-20-11-2026", "2026-11-16/2026-11-20"),
    ("2026-11-16 - 2026-11-20", "2026-11-16/2026-11-20"), ("2026-11-16/2026-11-20", "2026-11-16/2026-11-20"),
    ("30.11.2026 - 04.12.2026", "2026-11-30/2026-12-04"), ("16.11.2026 - 16.11.2026", "2026-11-16/2026-11-16"),
])
def test_date_ranges(text, expected): assert normalize_date(text, None) == expected


@pytest.mark.parametrize("text", ["20.11.2026 - 16.11.2026", "16.11.2026 - 31.02.2026", "16.11.2026 -", "16.11.2026 - 20.11", "- 20.11.2026"])
def test_a_range_that_is_not_two_dates_in_order_is_none(text): assert normalize_date(text, None) is None


def test_normal_forms_are_unchanged_by_a_second_pass():
    for text in ("2026-11-16", "2026-W47", "2026-11-16/2026-11-20"):
        assert normalize_date(text, None) == text


# --- currency ---

@pytest.mark.parametrize("text,expected", [
    ("€", "EUR"), ("EUR", "EUR"), ("euro", "EUR"), ("Euro", "EUR"), ("euros", "EUR"), ("Euros.", "EUR"), (" eur ", "EUR"),
    ("$", "USD"), ("USD", "USD"), ("£", "GBP"), ("GBP", "GBP"), ("gbp.", "GBP"),
])
def test_normalize_currency(text, expected): assert normalize_currency(text) == expected


@pytest.mark.parametrize("text", ["", "abc", "12,50", "EUR USD"])
def test_normalize_currency_refuses_what_it_does_not_know(text): assert normalize_currency(text) is None


# --- any text ---

@pytest.mark.parametrize("text", ["\x00", "\n", "\U0001F600", "9" * 5000, "1." * 3000, "kw " * 100, "\u0663\u0662", "-" * 5000])
def test_odd_text_gives_a_value_or_none_never_an_error(text):
    results = [normalize_number(text), normalize_basis(text), normalize_unit(text), normalize_currency(text),
               normalize_date(text, date(2026, 11, 3)), normalize_date(text, None)]
    assert all(result is None or isinstance(result, str) for result in results)


# --- the schema for the AI ---

def objects(node):
    """Every object schema inside a JSON schema, however deep."""
    if isinstance(node, dict):
        if node.get("type") == "object":
            yield node
        for child in node.values():
            yield from objects(child)
    elif isinstance(node, list):
        for child in node:
            yield from objects(child)


def test_every_object_in_the_schema_is_strict():
    schema = document_schema()
    assert set(schema["$defs"]) == {"BasisDoubt", "DocLine", "DocValue", "PackSize", "SourceRef"}
    found = list(objects(schema))
    assert len(found) == 6                                      # Document, DocLine, DocValue, SourceRef, BasisDoubt, PackSize
    for obj in found:
        assert obj["additionalProperties"] is False
        assert obj["required"] == list(obj["properties"])       # every property is required, in the model's order
    assert schema["required"] == list(Document.model_fields)
    assert schema["$defs"]["DocLine"]["required"] == list(DocLine.model_fields)


def test_the_schema_asks_for_null_not_for_absence():
    schema = document_schema()
    assert '"default"' not in json.dumps(schema)                # every field is required, so a default has no meaning
    value = schema["$defs"]["DocValue"]["properties"]["value"]
    assert {"type": "null"} in value["anyOf"] and {"type": "string"} in value["anyOf"]
    assert {"type": "null"} in schema["$defs"]["DocValue"]["properties"]["source"]["anyOf"]
    assert schema["properties"]["kind"]["enum"] == ["po", "confirmation", "cart"]


def test_the_schema_is_plain_json_and_new_each_time():
    first = document_schema()
    assert json.loads(json.dumps(first)) == first
    first["required"].clear()
    assert document_schema()["required"]
