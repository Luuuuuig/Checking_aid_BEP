"""A price list with more than one price: a column for each customer level or each quantity, or a row for each quantity (aid/review/price_tiers.py,
docs/superpowers/specs/2026-12-22-price-columns-and-scans-design.md). The buyer chooses, and only when there is something to choose: no price
is offered before the answer. Made-up lists only: no real supplier, article or price."""
from decimal import Decimal as D
from pathlib import Path

import pytest

from aid import pricelist as pl
from aid.review import price_review as r, price_tiers as t, pricelist_page as pp
from aid.tests.test_price_lists_real import NOW, cells, pdf_list, world

N = range(1, 13)
PAID = {i: 10 + i for i in N}                                       # what Exact holds: the silver price of the year before
LEVELS = {"Prijs": 1.03 / .8, "Brons": 1.03 / .9, "Zilver": 1.03, "Goud": 1.03 * .9}
XS = (50, 180, 260, 340, 420)


def money(i: int, factor: float) -> float:
    return round(PAID[i] * factor, 2)


def held_in(folder: Path):
    return world(folder, [f"E{i};KM-{i:04d};{PAID[i]},00;EUR;ST" for i in N])


def book(path: Path, titles: dict, extra: tuple = ()) -> Path:
    """A workbook with an item code, a description, a column for each title (its factor of the price in Exact, or a function of the number
    of the article) and the `extra` titles with their functions."""
    columns = {**titles, **dict(extra)}
    rows = [[f"KM-{i:04d}", "Kogellager 12 mm", *(f(i) if callable(f) else money(i, f) for f in columns.values())] for i in N]
    return cells(path, [["Artikelnummer", "Omschrijving", *columns], *rows])


def paper(path: Path, titles: dict, header: list[str] | None = None) -> Path:
    return pdf_list(path, header or ["Artikelnummer", *titles], [[f"KM-{i:04d}", *(f"{money(i, f):.2f}" for f in titles.values())] for i in N], xs=XS)


def asks(path: Path, held, options=None, **chosen) -> t.Asked:
    return t.asked(path, options, chosen, held["Kmart"])


def names(offered) -> list[str]:
    return [one.name for one in offered]


# --- which columns are prices ---

@pytest.mark.parametrize("titles", [("Prijs", "Brons", "Zilver", "Goud"), ("Brons", "Zilver", "Goud"), ("1-9", "10-99", "100+"),
                                    ("vanaf 1", "vanaf 10", "vanaf 100"), ("1", "10", "100"), ("Prijs A", "Prijs B"), ("A", "B", "C"),
                                    ("Dealer", "Eindklant"), ("Prijs 2026", "Prijs 2027"), ("Staffel 1", "Staffel 2"), ("Prijs", "Uw prijs"),
                                    ("Price", "Silver", "Gold"), ("Klant Noord", "Klant Zuid"), ("Nettoprijs Brons", "Nettoprijs Zilver")])
def test_the_price_columns_of_a_sheet_are_found_in_their_order(tmp_path, titles):
    held = held_in(tmp_path)
    path = book(tmp_path / "l.xlsx", {title: 1.2 - n / 10 for n, title in enumerate(titles)})
    assert names(asks(path, held).columns) == list(titles)


@pytest.mark.parametrize("title, value", [
    ("Gewicht", lambda i: round(i * 1.37, 2)), ("Gewicht kg", lambda i: round(PAID[i] * 1.01, 2)), ("Aantal per doos", lambda i: 10), ("VPE", lambda i: 5 * i),
    ("Lengte", lambda i: round(PAID[i] * 1.1, 2)), ("EAN", lambda i: 8712345000000 + i), ("Korting %", lambda i: 10), ("BTW", lambda i: money(i, .21)),
    ("Toeslag", lambda i: money(i, .3)), ("Prijs per", lambda i: 100), ("Prijsverschil", lambda i: money(i, .3)), ("Levertijd", lambda i: 14),
    ("Kw", lambda i: round(i ** 2 * 0.37, 2)), ("Klasse", lambda i: i % 3 + 1), ("Iets", lambda i: round((i * 7 % 11) * 3.3 + .1, 2)), ("Datum", lambda i: 2027),
    ("Brutoprijs", 1.6), ("Adviesprijs", 1.6), ("Prijsgroep", lambda i: 12), ("Per 100 kg", lambda i: money(i, 1.1))])
def test_a_list_with_one_price_has_nothing_to_choose(tmp_path, title, value):
    held = held_in(tmp_path)
    path = book(tmp_path / "l.xlsx", {"Prijs": 1.03}, ((title, value),))
    assert asks(path, held) == t.Asked(only="Prijs")


def test_a_gross_price_is_left_out_beside_a_net_one_and_is_a_choice_beside_levels_alone(tmp_path):
    """Brutoprijs beside Zilver and Goud: a buyer without a level pays the gross price, so all three are asked about."""
    held = held_in(tmp_path)
    assert names(asks(book(tmp_path / "a.xlsx", {"Brutoprijs": 1.6, "Zilver": 1.03, "Goud": .93}), held).columns) == ["Brutoprijs", "Zilver", "Goud"]
    assert names(asks(book(tmp_path / "b.xlsx", {"Brutoprijs": 1.6, "Nettoprijs": 1.03, "Goud": .93}), held).columns) == ["Nettoprijs", "Goud"]


P, B, Z = 1.03 / .8, 1.03 / .9, 1.03


@pytest.mark.parametrize("titles", [("Prijs", "Brons (10%)", "Zilver (20%)"), ("Prijs", "Brons -10%", "Zilver -20%"), ("Prijs", "Groep A", "Groep B"),
                                    ("Prijs", "Klantgroep 1", "Klantgroep 2"), ("Prijsgroep A", "Prijsgroep B", "Prijsgroep C"),
                                    ("Preis", "Kundengruppe A", "Kundengruppe B"), ("Prijs", "Prijs na korting"), ("Prijs", "Na korting"),
                                    ("Prijs", "Kortingsprijs"), ("Basisprijs", "Zilver"), ("Basisprijs", "Partnerprijs"), ("Prijs", "Doos", "Pallet"),
                                    ("Prijs", "Per 10", "Per 100"), ("Price", "Volume 10", "Volume 100"), ("Preis", "Menge 10", "Menge 100"),
                                    ("Brutoprijs", "Zilver"), ("Adviesprijs", "Dealer"), ("Verkoopprijs", "Inkoopprijs"), ("Prijs", "Per 01-01-2027")])
def test_a_second_price_under_another_kind_of_title_is_asked_about(tmp_path, titles):
    held = held_in(tmp_path)
    assert names(asks(book(tmp_path / "l.xlsx", dict(zip(titles, (P, B, Z)))), held).columns) == list(titles)


@pytest.mark.parametrize("titles, only", [
    ({"Prijs": Z, "Prijs incl. BTW": Z * 1.21}, "Prijs"), ({"Prijs excl. BTW": Z, "Prijs incl. BTW": Z * 1.21}, "Prijs excl. BTW"),
    ({"Excl. BTW": Z, "Incl. BTW": Z * 1.21}, "Excl. BTW"), ({"Oude prijs": 1, "Nieuwe prijs": Z}, "Nieuwe prijs"), ({"Preis alt": 1, "Preis neu": Z}, "Preis neu"),
    ({"Prijs": Z, "Vorige prijs": 1}, "Prijs"), ({"Price": Z, "Previous price": 1}, "Price"), ({"Prijs": Z, "Prijs per 100": Z * 100}, "Prijs"),
    ({"Prijs per 100": Z * 100, "Prijs per stuk": Z}, "Prijs per stuk"), ({"Prijs per stuk": Z, "Prijs per doos": Z * 9.5}, "Prijs per stuk"),
    ({"Stuksprijs": Z, "Doosprijs": Z * 4}, "Stuksprijs"), ({"Bruto": P, "Netto": Z}, "Netto"), ({"Prijs bruto": P, "Prijs netto": Z}, "Prijs netto"),
    ({"Prijs": Z, "Totaal": Z}, "Prijs"), ({"Prijs": Z, "Douanetarief": lambda i: 84821010 + i}, "Prijs"), ({"Ah": lambda i: 13 + i, "Prijs": Z}, "Prijs"),
    ({"DN": lambda i: 11 + i, "Prijs": Z}, "Prijs"), ({"Boring": lambda i: 11 + i, "Prijs": Z}, "Prijs"), ({"Catalogusprijs": P, "Uw prijs": Z}, "Uw prijs"),
    ({"Prijs": Z, "Doos": Z * 10}, "Prijs"), ({"Prijs": Z, "Per 10": Z * 9.8}, "Prijs"), ({"Prijs per eenheid": Z, "Prijs per verpakking": Z * 10}, "Prijs per eenheid")])
def test_a_column_that_cannot_be_the_buyers_price_is_not_asked_about(tmp_path, titles, only):
    held = held_in(tmp_path)
    assert asks(book(tmp_path / "l.xlsx", titles), held) == t.Asked(only=only)


@pytest.mark.parametrize("mark", ["*", " /st", " per stuk", " ex"])
def test_amounts_with_a_mark_behind_them_are_still_a_price_column(tmp_path, mark):
    held = held_in(tmp_path)
    path = book(tmp_path / "l.xlsx", {"Prijs": 1.3, "Zilver": lambda i: f"{money(i, 1.03):.2f}{mark}" if i % 3 else "zie lijst 2"})
    assert [(one.name, str(one.middle)) for one in asks(path, held).columns] == [("Prijs", "30.0"), ("Zilver", "3.0")]


def test_amounts_in_whole_euros_lie_as_far_as_they_are(tmp_path):
    held = world(tmp_path, [f"E{i};KM-{i:04d};{300 + 100 * i},00;EUR;ST" for i in N])
    rows = [[f"KM-{i:04d}", *(f"{round((300 + 100 * i) * k):,}".replace(",", ".") for k in (1.5, 1.1))] for i in N]
    path = cells(tmp_path / "l.xlsx", [["Artikelnummer", "Prijs", "Zilver"], *rows])
    assert [str(one.middle) for one in asks(path, held).columns] == ["50.0", "10.0"]


def test_levels_are_found_without_a_word_for_price_and_without_exact(tmp_path):
    held = world(tmp_path, ["E1;ANDERS-1;10,00;EUR;ST"])
    asked = asks(book(tmp_path / "l.xlsx", {"Partner": 1.1, "Vast": 1.0}), held)
    assert names(asked.columns) == ["Partner", "Vast"] and all(one.middle is None and one.known == 0 for one in asked.columns)
    assert t.nearest(asked.columns) == ""


def test_a_hidden_column_is_not_offered(tmp_path):
    import openpyxl
    held = held_in(tmp_path)
    path = book(tmp_path / "l.xlsx", LEVELS)
    wb = openpyxl.load_workbook(path)
    wb.active.column_dimensions["C"].hidden = True
    wb.save(path)
    assert names(asks(path, held).columns) == ["Brons", "Zilver", "Goud"]


def test_quantities_under_one_title_are_columns_of_their_own(tmp_path):
    """The titles over two rows, the second with the quantities: "Aantal" merged over 1-9, 10-99 and 100+."""
    held = held_in(tmp_path)
    prices = [[f"KM-{i:04d}", "Lager", *(money(i, k) for k in (P, B, Z))] for i in N]
    for group, below in (("Aantal", ("1-9", "10-99", "100+")), ("Prijs per", ("1", "10", "100")), ("Prijs vanaf", (1, 25, 250)), ("Afname", ("vanaf 1", "vanaf 10", "vanaf 100"))):
        path = cells(tmp_path / f"{group}.xlsx", [["Artikelnummer", "Omschrijving", group, None, None], [None, None, *below], *prices])
        asked = asks(path, held)
        assert names(asked.columns) == [f"{group} / {one}" for one in below], group
        assert [str(one.middle) for one in asked.columns] == ["28.7", "14.4", "3.0"] and not asked.quantities
    path = cells(tmp_path / "beside.xlsx", [["Artikelnummer", "Omschrijving", "Prijs", "Aantal", None], [None, None, None, "10-99", "100+"], *prices])
    assert names(asks(path, held).columns) == ["Prijs", "Aantal / 10-99", "Aantal / 100+"]


def once(steps=((1, 1.2), (10, 1.03), (100, .95)), text: str | None = None) -> list:
    """A row for each quantity, with the item code on the first row of each article alone."""
    return [[f"KM-{i:04d}" if not n else None, "Lager" if not n else text, q, money(i, k)] for i in N for n, (q, k) in enumerate(steps)]


HEAD = ["Artikelnummer", "Omschrijving", "Vanaf aantal", "Prijs"]


def test_an_item_code_on_the_first_row_of_an_article_counts_for_the_quantities_under_it(tmp_path):
    held = held_in(tmp_path)
    sheet = cells(tmp_path / "l.xlsx", [HEAD, *once()])
    page = pdf_list(tmp_path / "l.pdf", HEAD, [["" if cell is None else str(cell) for cell in row] for row in once()][:33], xs=(50, 180, 300, 420))
    for path, articles in ((sheet, 12), (page, 11)):
        asked = asks(path, held)
        assert [(one.name, str(one.middle)) for one in asked.quantities] == [("1", "20.0"), ("10", "3.0"), ("100", "-5.0")], path
        cols = {"item_code": "Artikelnummer", "price": "Prijs"} if path is sheet else {}
        state = r.inspect_list(path, "Kmart", held, cols, tmp_path, NOW, "nl", options=pp.ListOptions(quantity_column="Vanaf aantal", at_quantity="10"))[2]
        assert float(state["eligible"]["E2"][1]) == float(money(2, 1.03)) and len(state["eligible"]) == articles


def test_a_row_without_an_item_code_belongs_to_no_article_when_it_may_be_another_one(tmp_path):
    """A description of its own, a quantity that does not go up, and an empty row between them."""
    first = ["KM-0001", "Lager", 1, 13.2]
    for rows in ([first, [None, "Slang", 10, 11.33]], [first, [None, None, 1, 11.33]], [first, [None] * 4, [None, None, 10, 11.33]], [first, [None, None, None, 11.33]]):
        path = cells(tmp_path / "l.xlsx", [HEAD, *rows])
        assert [row.code for row in t.grid(path).rows] == ["KM-0001"], rows


def test_a_first_row_without_an_item_code_is_no_row_of_titles(tmp_path):
    rows = [[f"KM-{i:04d}", money(i, Z), i] for i in N]
    for first in ([None, 12.5, 4], [None, 100, 10], [None, "10", "x"]):
        path = cells(tmp_path / "l.xlsx", [["Artikelnummer", "Prijs", None], first, *rows])
        assert t.grid(path).titles[:2] == ["Artikelnummer", "Prijs"], first


def test_levels_above_a_price_title_that_is_repeated_name_the_columns(tmp_path):
    held = held_in(tmp_path)
    prices = [[f"KM-{i:04d}", "Lager", *(money(i, k) for k in (P, B, Z))] for i in N]
    path = cells(tmp_path / "l.xlsx", [[None, None, "Basis", "Brons", "Zilver"], ["Artikelnummer", "Omschrijving", "Prijs", "Prijs", "Prijs"], *prices])
    two = pp.ListOptions(header_row=2)
    asked = asks(path, held, two)
    assert names(asked.columns) == ["Basis / Prijs", "Brons / Prijs", "Zilver / Prijs"]
    state = r.inspect_list(path, "Kmart", held, {"item_code": "Artikelnummer", "price": "Zilver / Prijs"}, tmp_path, NOW, "nl", options=two)[2]
    assert state["eligible"]["E2"][1] == f"{money(2, Z):.2f}" and len(state["eligible"]) == 12
    heading = cells(tmp_path / "m.xlsx", [["Prijslijst 2027"], ["Artikelnummer", "Omschrijving", "Prijs", "Prijs"], *[row[:4] for row in prices]])
    assert pp.list_table(heading, two)[1] == ["Artikelnummer", "Omschrijving", "Prijs", "Prijs"]       # one text above both tells them not apart


def test_a_title_that_stands_twice_is_one_choice_so_that_the_first_price_is_never_taken_unasked(tmp_path):
    held = held_in(tmp_path)
    path = cells(tmp_path / "l.xlsx", [["Artikelnummer", "Prijs", "Zilver", "Zilver"], *[[f"KM-{i:04d}", *(money(i, k) for k in (P, B, Z))] for i in N]])
    assert names(asks(path, held).columns) == ["Prijs", "Zilver"]


# --- how far each lies from Exact ---

def test_each_level_says_how_far_it_lies_and_the_nearest_is_known(tmp_path):
    held = held_in(tmp_path)
    for path in (book(tmp_path / "l.xlsx", LEVELS), paper(tmp_path / "l.pdf", LEVELS)):
        asked = asks(path, held)
        assert [(one.name, one.middle) for one in asked.columns] == [("Prijs", D("28.7")), ("Brons", D("14.4")), ("Zilver", D("3.0")), ("Goud", D("-7.3"))]
        assert {one.known for one in asked.columns} == {12} and t.nearest(asked.columns) == "Zilver"


def test_two_levels_as_near_have_no_nearest():
    assert t.nearest((t.Offered("A", 3, D("5.0")), t.Offered("B", 3, D("-5.0")))) == ""
    assert t.nearest(()) == ""


def test_a_price_per_hundred_is_taken_per_piece(tmp_path):
    held = held_in(tmp_path)
    path = book(tmp_path / "l.xlsx", {"Brons": 114, "Zilver": 103}, (("Prijs per", lambda i: 100),))
    asked = asks(path, held, basis="Prijs per")
    assert [one.middle for one in asked.columns] == [D("14.0"), D("3.0")]


# --- a row for each quantity ---

def breaks(path: Path, title: str = "Vanaf aantal", steps=((1, 1.2), (10, 1.03), (100, .95)), articles=N) -> Path:
    return cells(path, [["Artikelnummer", "Omschrijving", title, "Prijs"],
                        *[[f"KM-{i:04d}", "Iets", q, money(i, k)] for i in articles for q, k in steps]])


@pytest.mark.parametrize("title", ["Vanaf aantal", "Aantal", "Vanaf", "Staffel", "Min. aantal", "Quantity", "Qty", "ab Menge", "Afname vanaf", "From"])
def test_the_quantities_of_a_list_with_rows_for_each_are_offered(tmp_path, title):
    held = held_in(tmp_path)
    asked = asks(breaks(tmp_path / "l.xlsx", title), held)
    assert not asked.columns and asked.quantity_title == title
    assert [(one.name, one.middle) for one in asked.quantities] == [("1", D("20.0")), ("10", D("3.0")), ("100", D("-5.0"))]
    assert t.nearest(asked.quantities) == "10"


def test_a_quantity_column_with_one_row_for_each_article_asks_nothing(tmp_path):
    held = held_in(tmp_path)
    assert asks(breaks(tmp_path / "l.xlsx", "Aantal", steps=((10, 1.03),)), held) == t.Asked(only="Prijs")


def test_the_quantities_wait_for_the_price_column(tmp_path):
    held = held_in(tmp_path)
    path = cells(tmp_path / "l.xlsx", [["Artikelnummer", "Vanaf aantal", "Brons", "Zilver"],
                                       *[[f"KM-{i:04d}", q, money(i, k * 1.1), money(i, k)] for i in N for q, k in ((1, 1.2), (10, 1.03))]])
    asked = asks(path, held)
    assert names(asked.columns) == ["Brons", "Zilver"] and not asked.quantities
    asked = asks(path, held, price="Zilver")
    assert names(asked.columns) == ["Brons", "Zilver"] and [(one.name, one.middle) for one in asked.quantities] == [("1", D("20.0")), ("10", D("3.0"))]


# --- a PDF ---

def test_a_pdf_with_levels_is_not_compared_before_the_buyer_chose(tmp_path):
    held = held_in(tmp_path)
    path = paper(tmp_path / "l.pdf", LEVELS)
    with pytest.raises(t.ColumnAsked) as asked:
        r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")
    assert asked.value.titles == ["Prijs", "Brons", "Zilver", "Goud"]


@pytest.mark.parametrize("level", list(LEVELS))
def test_a_pdf_is_compared_at_the_level_chosen(tmp_path, level):
    held = held_in(tmp_path)
    table, note, state = r.inspect_list(paper(tmp_path / "l.pdf", LEVELS), "Kmart", held, {"price": level}, tmp_path, NOW, "nl")
    assert {code: row[1] for code, row in state["eligible"].items()} == {f"E{i}": f"{money(i, LEVELS[level]):.2f}" for i in N}
    assert f"Vergeleken kolom: **{level}**" in note
    assert all(other in note for other in LEVELS if other != level)


def test_a_pdf_without_a_word_for_price_and_one_with_three_equal_titles_are_read(tmp_path):
    held = held_in(tmp_path)
    three = {name: LEVELS[name] for name in ("Brons", "Zilver", "Goud")}
    state = r.inspect_list(paper(tmp_path / "a.pdf", three), "Kmart", held, {"price": "Zilver"}, tmp_path, NOW, "nl")[2]
    assert state["eligible"]["E1"][1] == "11.33" and len(state["eligible"]) == 12
    equal = paper(tmp_path / "b.pdf", three, header=["Artikelnummer", "Prijs", "Prijs", "Prijs"])
    assert names(asks(equal, held).columns) == ["Prijs", "Prijs (2)", "Prijs (3)"]
    state = r.inspect_list(equal, "Kmart", held, {"price": "Prijs (2)"}, tmp_path, NOW, "nl")[2]
    assert state["eligible"]["E1"][1] == "11.33" and len(state["eligible"]) == 12


def drawn(path: Path, lines: list[tuple[float, list[tuple[float, str]]]], pages: int = 1) -> Path:
    from reportlab.pdfgen import canvas
    sheet = canvas.Canvas(str(path))
    for _ in range(pages):
        for y, words in lines:
            for x, text in words:
                sheet.drawString(x, y, text)
        sheet.showPage()
    sheet.save()
    return path


ROWS = [(740 - 20 * i, [(50, f"KM-{i:04d}"), *((x, f"{money(i, k):.2f}") for x, k in ((250, 1.14), (330, 1.03), (410, .93)))]) for i in N]


@pytest.mark.parametrize("head", [
    [(780, [(250, "Brons"), (330, "Zilver"), (410, "Goud")]), (765, [(50, "Artikelnummer"), (250, "Prijs"), (330, "Prijs"), (410, "Prijs")])],
    [(780, [(50, "Artikelnummer"), (250, "Prijs"), (330, "Prijs"), (410, "Prijs")]), (765, [(250, "Brons"), (330, "Zilver"), (410, "Goud")])]])
def test_titles_of_a_pdf_over_two_lines_are_joined(tmp_path, head):
    held = held_in(tmp_path)
    path = drawn(tmp_path / "l.pdf", [*head, *ROWS])
    asked = asks(path, held)
    assert len(asked.columns) == 3 and all(level in one.name for level, one in zip(("Brons", "Zilver", "Goud"), asked.columns))
    state = r.inspect_list(path, "Kmart", held, {"price": asked.columns[1].name}, tmp_path, NOW, "nl")[2]
    assert state["eligible"]["E1"][1] == "11.33" and len(state["eligible"]) == 12


def test_a_missing_level_in_a_pdf_never_takes_the_price_beside_it(tmp_path):
    held = held_in(tmp_path)
    head = [(780, [(50, "Artikelnummer"), (250, "Brons"), (330, "Zilver"), (410, "Goud")])]
    rows = [(y, [word for word in words if not (n == 0 and word[0] == 330)]) for n, (y, words) in enumerate(ROWS)]
    state = r.inspect_list(drawn(tmp_path / "l.pdf", head + rows), "Kmart", held, {"price": "Zilver"}, tmp_path, NOW, "nl")[2]
    assert "E1" not in state["eligible"] and len(state["eligible"]) == 11


def test_right_aligned_prices_and_numbers_in_a_description_are_kept_apart(tmp_path):
    from reportlab.pdfgen import canvas
    path = tmp_path / "l.pdf"
    sheet = canvas.Canvas(str(path))
    for x, title in ((50, "Artikelnummer"), (150, "Omschrijving")):
        sheet.drawString(x, 780, title)
    for x, title in ((340, "Brons"), (400, "Zilver"), (460, "Goud")):
        sheet.drawRightString(x, 780, title)
    for i in N:
        sheet.drawString(50, 760 - 20 * i, f"KM-{i:04d}")
        sheet.drawString(150, 760 - 20 * i, f"Buis {i} x 32 mm lang 250")
        for x, k in ((340, 114), (400, 103), (460, 93)):                    # from 1.133,00 to 2.266,00: wider than their titles
            sheet.drawRightString(x, 760 - 20 * i, f"{PAID[i] * k:,.2f}".replace(",", " ").replace(".", ",").replace(" ", "."))
    sheet.save()
    found = t.grid(path)
    assert [title for title in t.price_titles(found)] == ["Brons", "Zilver", "Goud"]
    assert [row.cells[found.titles.index("Zilver")] for row in found.rows[:2]] == ["1.133,00", "1.236,00"] and not any(row.unclear for row in found.rows)


def test_a_page_of_a_pdf_without_the_level_chosen_is_named_as_missed(tmp_path):
    from pypdfium2 import PdfDocument
    held = held_in(tmp_path)
    first, second = paper(tmp_path / "a.pdf", LEVELS), paper(tmp_path / "b.pdf", {"Prijs": 1.2, "Partner": 1.1})
    both = PdfDocument.new()
    for one in (first, second):
        both.import_pages(PdfDocument(str(one)))
    both.save(str(tmp_path / "c.pdf"))
    note = r.inspect_list(tmp_path / "c.pdf", "Kmart", held, {"price": "Zilver"}, tmp_path, NOW, "nl")[1]
    assert "1 pagina niet gelezen" in note


def test_the_quantities_of_a_pdf_are_offered_and_compared(tmp_path):
    held = held_in(tmp_path)
    rows = [[f"KM-{i:04d}", str(q), f"{money(i, k):.2f}"] for i in N for q, k in ((1, 1.2), (10, 1.03), (100, .95))]
    path = pdf_list(tmp_path / "l.pdf", ["Artikelnummer", "Vanaf aantal", "Prijs"], rows, xs=(50, 200, 330))
    asked = asks(path, held)
    assert asked.quantity_title == "Vanaf aantal" and [one.middle for one in asked.quantities] == [D("20.0"), D("3.0"), D("-5.0")]
    options = pp.ListOptions(quantity_column="Vanaf aantal", at_quantity="50")
    state = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl", options=options)[2]
    assert state["eligible"]["E1"][1] == "11.33" and len(state["eligible"]) == 12


# --- what is kept for the supplier ---

def test_the_level_of_a_pdf_is_kept_and_the_next_list_says_so(tmp_path):
    held = held_in(tmp_path)
    path = paper(tmp_path / "l.pdf", LEVELS)
    state = r.inspect_list(path, "Kmart", held, {"price": "Zilver"}, tmp_path, NOW, "nl")[2]
    r.prepare(path, tmp_path, state, ["E1"], [], True, NOW, "nl")
    assert pl.kept_columns(tmp_path) == {"Kmart": {"price": "Zilver"}}
    other = paper(tmp_path / "m.pdf", {name: k * 1.01 for name, k in LEVELS.items()})
    assert "(zoals bij uw vorige lijst van deze leverancier)" in r.inspect_list(other, "Kmart", held, {"price": "Zilver"}, tmp_path, NOW, "nl")[1]


def test_the_level_of_a_pdf_leaves_the_other_columns_kept_for_the_supplier(tmp_path):
    held = held_in(tmp_path)
    pl.keep_columns(tmp_path, "Kmart", {"item_code": "Artikelnummer", "price": "Goud"})
    path = paper(tmp_path / "l.pdf", LEVELS)
    r.prepare(path, tmp_path, r.inspect_list(path, "Kmart", held, {"price": "Zilver"}, tmp_path, NOW, "nl")[2], ["E1"], [], True, NOW, "nl")
    assert pl.kept_columns(tmp_path) == {"Kmart": {"item_code": "Artikelnummer", "price": "Zilver"}}


def test_a_level_named_staffel_that_the_buyer_chose_is_compared(tmp_path):
    held = held_in(tmp_path)
    path = book(tmp_path / "l.xlsx", {"Staffel 1": 1.2, "Staffel 2": 1.03})
    state = r.inspect_list(path, "Kmart", held, {"item_code": "Artikelnummer", "price": "Staffel 2"}, tmp_path, NOW, "nl")[2]
    assert len(state["eligible"]) == 12
