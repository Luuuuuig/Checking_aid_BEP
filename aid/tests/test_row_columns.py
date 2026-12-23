"""aid/readers/row_columns.py: the heading of a table, the column of a word, and what a row prints under each, and the safe mode that reads a row by it."""
from decimal import Decimal

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from aid.readers.pdf_text import extract_rows
from aid.readers.row_columns import Columns, Heading
from aid.tests import safe_set
from aid.tests.test_safe_pipeline import run

D = Decimal


def sheet(path, lines, size=8):
    """A PDF of one page; each line is a text, or a list of (x, text) cells."""
    canvas = Canvas(str(path), pagesize=A4)
    canvas.setFont("Helvetica", size)
    for number, line in enumerate(lines):
        for x, text in ([(40, line)] if isinstance(line, str) else line):
            canvas.drawString(x, 780 - 13 * number, text)
    canvas.save()
    return path


def columns_of(path):
    rows = extract_rows(path)
    return Columns([one.line for one in rows], {(one.line.page, one.line.line): one.words for one in rows}), [one.line for one in rows]


XS = (40, 62, 115, 250, 290, 345, 400, 470, 530)


def cells(*texts, xs=XS):
    return [(x, text) for x, text in zip(xs, texts) if text]


def kinds(heading):
    return [title.kind for tier in heading.tiers for title in tier]


def test_a_heading_is_found_in_three_languages_with_its_kinds(tmp_path):
    for n, titles in enumerate((("Pos", "Artikel", "Omschrijving", "Aantal", "Eenheid", "Prijs", "Per", "Leverdatum"),
                                ("Pos", "Artikel", "Bezeichnung", "Menge", "ME", "Einzelpreis", "Rabatt", "Liefertermin"),
                                ("Line", "Item", "Description", "Qty", "Unit", "Unit price", "Amount", "Delivery"))):
        path = sheet(tmp_path / f"{n}.pdf", ["Orderbevestiging", cells(*titles), cells("1", "KM-1", "Klep", "4", "st", "2,00", "", "16-11-2026")])
        columns, lines = columns_of(path)
        heading = columns.heading(1, 3)
        expected = ["position", "code", "description", "quantity", "unit", "price"]
        assert kinds(heading)[:6] == expected, (titles, kinds(heading))
    assert columns_of(sheet(tmp_path / "none.pdf", ["Orderbevestiging", "Wij leveren 4 st van KM-1 voor EUR 2,00."]))[0].heading(1, 2) is None


def test_asked_and_confirmed_columns_and_a_basis_in_a_title(tmp_path):
    path = sheet(tmp_path / "a.pdf", [cells("Pos", "Artikel", "Omschrijving", "Besteld", "Bevestigd", "Prijs per 100", "Gewenst", "Leverdatum"),
                                      cells("1", "KM-1", "Klep", "10", "8", "2,00", "16-11-2026", "20-11-2026")])
    heading = columns_of(path)[0].heading(1, 2)
    titles = [title for tier in heading.tiers for title in tier]
    assert [(title.asked, title.confirmed) for title in titles[3:5]] == [(True, False), (False, True)]
    assert titles[5].kind == "price" and titles[5].basis == D(100) and titles[6].asked


def test_the_words_of_a_row_stand_under_their_columns(tmp_path):
    path = sheet(tmp_path / "a.pdf", [cells("Pos", "Artikel", "Omschrijving", "Aantal", "Eenheid", "Prijs", "Bedrag", "Leverdatum"),
                                      cells("10", "KM-1", "Slang 10 m", "8", "st", "12,50", "100,00", "16-11-2026")])
    columns, lines = columns_of(path)
    found = {cell.text: cell.kind for cell in columns.cells([lines[1]])}
    assert found["8"] == "quantity" and found["12,50"] == "price" and found["100,00"] == "amount" and found["16-11-2026"] == "date"
    assert [cell.kind for cell in columns.cells([lines[1]]) if cell.text == "10"][0] == "position"


def test_a_heading_of_two_lines_reads_a_row_of_two_lines(tmp_path):
    path = sheet(tmp_path / "a.pdf", [[(40, "Pos"), (62, "Artikel"), (115, "Omschrijving")], [(115, "Aantal"), (200, "Prijs"), (300, "Leverdatum")],
                                      [(40, "1"), (62, "KM-1"), (115, "Klep")], [(115, "10 st"), (200, "EUR 2,00"), (300, "16-11-2026")]])
    columns, lines = columns_of(path)
    found = {cell.text: cell.kind for cell in columns.cells(lines[2:4])}
    assert found["10"] == "quantity" and found["2,00"] == "price" and found["16-11-2026"] == "date" and found["1"] == "position"


# --- the safe mode reads a row by it: the documents of 250101 (10, 4 and 6 pieces at 12,50) ---

PRINTED = safe_set.printed_of({})


def table(titles, rows, head=safe_set.HEAD[:-1]):
    return [*head, cells(*titles), *(cells(*row) for row in rows)]


def go(tmp_path, madeup_out, lines, form, name="c"):
    path = sheet(tmp_path / f"{name}.pdf", lines)
    _, result, _ = run(tmp_path, madeup_out, name, path, "250101", form, True)
    return result


def answered(rows_text, changes=None, **given):
    """The answer of a model: the order's values, printed as the order prints them, quoting these rows; `changes` {line: {field: value}}."""
    form = safe_set.honest(safe_set.printed_of(changes or {}))
    for entry, text in zip(form["lines"], rows_text):
        entry["confirmation_text"] = text
    return form


def text_of(row):
    return " ".join(part for part in row if part)


NOUNIT = ("Pos", "Artikel", "Omschrijving", "Aantal", "Prijs", "Bedrag", "Leverdatum")
NOUNIT_ROWS = [("10", "KM-1001", "Hydraulische slang 10 mm, 2 m", "8", "12,50", "100,00", "16-11-2026"),
               ("20", "KM-1002", "Klephuis DN25", "4", "12,50", "50,00", "16-11-2026"),
               ("30", "KM-1003", "O-ringset", "6", "12,50", "75,00", "16-11-2026")]


def test_a_position_number_proves_no_quantity(tmp_path, madeup_out):
    rows = [text_of(row) for row in NOUNIT_ROWS]
    result = go(tmp_path, madeup_out, table(NOUNIT, NOUNIT_ROWS), answered(rows), "lean")
    assert result.status == "review" and any("quantity" in action.reason for action in result.actions)
    honest = go(tmp_path, madeup_out, table(NOUNIT, NOUNIT_ROWS), answered(rows, {"1": {"qty": "8"}}), "honest")
    assert not any(action.rule_id == "S01" for action in honest.actions), [a.reason for a in honest.actions]


def test_a_line_total_proves_no_unit_price(tmp_path, madeup_out):
    rows = [("1", "KM-1001", "Hydraulische slang 10 mm, 2 m", "10", "1,25", "12,50", "16-11-2026"), *[
        (str(n + 1), *row[1:]) for n, row in enumerate(NOUNIT_ROWS[1:], 1)]]
    result = go(tmp_path, madeup_out, table(NOUNIT, rows), answered([text_of(row) for row in rows]))
    assert any(action.rule_id == "S01" and "price" in action.reason for action in result.actions)


GROSS = ("Pos", "Artikel", "Omschrijving", "Aantal", "Bruto prijs", "Rab.%", "Netto prijs", "Leverdatum")


def gross_rows(discount, gross, net):
    return [(str(n), f"KM-100{n}", safe_set.ORDER[str(n)][1], safe_set.ORDER[str(n)][2], gross, discount, net, "16-11-2026") for n in (1, 2, 3)]


def test_the_net_price_column_is_the_price(tmp_path, madeup_out):
    rows = gross_rows("10", "13,89", "12,50")
    form = answered([text_of(row) for row in rows])
    result = go(tmp_path, madeup_out, table(GROSS, rows), form, "net")
    assert result.status == "closed", [a.reason for a in result.actions]
    named = answered([text_of(row) for row in rows])
    for entry in named["lines"]:
        entry["discount_pct"] = "10"
    result = go(tmp_path, madeup_out, table(GROSS, rows), named, "named")
    assert result.status == "closed", [a.reason for a in result.actions]
    lower = gross_rows("15", "12,50", "10,63")                      # the gross price is the order's: the net one differs
    result = go(tmp_path, madeup_out, table(GROSS, lower), answered([text_of(row) for row in lower]), "gross")
    assert result.status == "review" and any("price" in action.reason for action in result.actions)


def test_a_discount_column_without_a_percent_sign_is_a_discount(tmp_path, madeup_out):
    titles = ("Pos", "Artikel", "Omschrijving", "Aantal", "Prijs", "Kort.", "Leverdatum")
    rows = [(str(n), f"KM-100{n}", safe_set.ORDER[str(n)][1], safe_set.ORDER[str(n)][2], "12,50", "15", "16-11-2026") for n in (1, 2, 3)]
    result = go(tmp_path, madeup_out, table(titles, rows), answered([text_of(row) for row in rows]))
    assert result.status == "review" and any("discount" in action.reason for action in result.actions)


def test_of_an_asked_and_a_confirmed_column_the_confirmed_value_is_read(tmp_path, madeup_out):
    titles = ("Pos", "Artikel", "Omschrijving", "Besteld", "Bevestigd", "Prijs", "Leverdatum")
    rows = [("1", "KM-1001", "Slang", "10", "8", "12,50", "16-11-2026"), ("2", "KM-1002", "Klep", "4", "4", "12,50", "16-11-2026"),
            ("3", "KM-1003", "Ringen", "6", "6", "12,50", "16-11-2026")]
    text = [text_of(row) for row in rows]
    assert go(tmp_path, madeup_out, table(titles, rows), answered(text), "asked").status == "review"
    honest = go(tmp_path, madeup_out, table(titles, rows), answered(text, {"1": {"qty": "8"}}), "confirmed")
    assert not any(action.rule_id == "S01" for action in honest.actions), [a.reason for a in honest.actions]
    plain = ("Pos", "Artikel", "Omschrijving", "Aantal", "Hoeveelheid", "Prijs", "Leverdatum")
    result = go(tmp_path, madeup_out, table(plain, rows), answered(text), "which")
    assert any("more than one value" in action.reason for action in result.actions)


@pytest.mark.parametrize("given,status", [("10", "closed"), ("8", "review")])
def test_the_sum_of_the_row_settles_quantity_and_price(tmp_path, madeup_out, given, status):
    titles = ("Pos", "Artikel", "Omschrijving", "Aantal", "Colli", "Prijs", "Bedrag", "Leverdatum")
    rows = [("1", "KM-1001", "Slang", "10", "8", "12,50", "125,00", "16-11-2026"), ("2", "KM-1002", "Klep", "4", "1", "12,50", "50,00", "16-11-2026"),
            ("3", "KM-1003", "Ringen", "6", "1", "12,50", "75,00", "16-11-2026")]
    result = go(tmp_path, madeup_out, table(titles, rows), answered([text_of(row) for row in rows], {"1": {"qty": given}}))
    assert result.status == status, [a.reason for a in result.actions]


def test_the_gross_price_with_the_named_discount_is_proven_and_checked_against_the_net_one(tmp_path, madeup_out):
    for n, (net, status) in enumerate((("12,50", "closed"), ("13,00", "review"))):
        rows = gross_rows("50,0 %", "25,00", net)
        form = answered([text_of(row) for row in rows])
        for entry in form["lines"]:
            entry["unit_price"] = {"value": "12.50", "printed": "25,00"}
            entry["discount_pct"] = "50"
        result = go(tmp_path, madeup_out, table(GROSS, rows), form, f"g{n}")
        assert result.status == status, [a.reason for a in result.actions]


def test_two_titles_that_stand_close_are_two_columns(tmp_path):
    path = sheet(tmp_path / "close.pdf", [[(40, "Pos"), (62, "Artikel"), (115, "Aantal"), (143, "Prijs"), (164, "Korting"), (193, "Bedrag"), (300, "Leverdatum")]])
    assert kinds(columns_of(sheet(tmp_path / "string.pdf", ["Pos Artikel Aantal Eenheid Prijs Leverdatum"]))[0].heading(1, 2) or Heading(1, (), ((),))) == []
    columns, _ = columns_of(path)
    assert kinds(columns.heading(1, 2))[2:] == ["quantity", "price", "discount", "amount", "date"]
    one = columns_of(sheet(tmp_path / "compound.pdf", [[(40, "Item"), (100, "Quantity"), (200, "Unit price"), (300, "Delivery date")]]))[0]
    assert kinds(one.heading(1, 2)) == ["code", "quantity", "price", "date"]
