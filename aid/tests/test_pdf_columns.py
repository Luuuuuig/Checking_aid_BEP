"""The columns of a table in a PDF: each number under the title of its own column, whatever side of the column it stands on (aid/review/pdf_columns.py;
docs/superpowers/specs/2026-12-22-price-columns-and-scans-design.md). Made-up lists only: no real supplier, article or price."""
from pathlib import Path

import pytest

from aid.review import pdf_columns as c, price_review as r, price_tiers as t, pricelist_page as pp
from aid.tests.test_price_lists_real import NOW
from aid.tests.test_price_tiers import N, asks, held_in, money, names

LEVELS = {"Prijs": 1.03 / .8, "Brons": 1.03 / .9, "Zilver": 1.03, "Goud": 1.03 * .9}


def drawn(path: Path, lines: list) -> Path:
    """A page with the lines, each (y, [(x, text) or (x, text, "r") for a text that ends at x])."""
    from reportlab.pdfgen import canvas
    sheet = canvas.Canvas(str(path))
    for y, words in lines:
        for x, text, *right in words:
            (sheet.drawRightString if right else sheet.drawString)(x, y, text)
    sheet.save()
    return path


def printed(path: Path, titles: dict, width: float, last: str = "", gaps: dict | None = None) -> Path:
    """A sheet as a spreadsheet prints it: each column `width` points wide, its title at the left and its amounts at the right. `last` is the title
    of an empty column behind them; `gaps` gives the text of a cell by its article and its title."""
    names_ = [*titles, *([last] if last else [])]
    edge = {title: 200 + width * n for n, title in enumerate(names_)}
    lines = [(780, [(50, "Artikelnummer"), *((edge[title] + 2, title) for title in names_)])]
    for i in N:
        cells = []
        for title, factor in titles.items():
            text = (gaps or {}).get((i, title), f"{money(i, factor):.2f}")
            cells.append((edge[title] + width - 2, text, "r") if text[:1].isdigit() else (edge[title] + 2, text))
        lines.append((780 - 20 * i, [(50, f"KM-{i:04d}"), *(cell for cell in cells if cell[1])]))
    return drawn(path, lines)


def offered(path: Path, held, root: Path, level: str) -> dict:
    state = r.inspect_list(path, "Kmart", held, {"price": level}, root, NOW, "nl")[2]
    return {code: row[1] for code, row in state["eligible"].items()}


@pytest.mark.parametrize("width", [48, 62, 75, 92])
def test_titles_at_the_left_and_numbers_at_the_right_of_their_columns(tmp_path, width):
    held = held_in(tmp_path)
    path = printed(tmp_path / "l.pdf", LEVELS, width)
    assert names(asks(path, held).columns) == list(LEVELS)
    for level in ("Prijs", "Zilver", "Goud"):
        assert offered(path, held, tmp_path, level) == {f"E{i}": f"{money(i, LEVELS[level]):.2f}" for i in N}


def test_two_columns_beside_each_other_ask_and_the_first_is_not_lost(tmp_path):
    held = held_in(tmp_path)
    path = printed(tmp_path / "l.pdf", {"Prijs": 1.3, "Zilver": 1.03}, 80)
    assert [(one.name, str(one.middle)) for one in asks(path, held).columns] == [("Prijs", "30.0"), ("Zilver", "3.0")]


def test_an_empty_column_behind_the_prices_moves_nothing(tmp_path):
    held = held_in(tmp_path)
    path = printed(tmp_path / "l.pdf", LEVELS, 75, last="Opmerking")
    assert offered(path, held, tmp_path, "Zilver") == {f"E{i}": f"{money(i, 1.03):.2f}" for i in N}


def test_a_price_that_is_missing_or_is_a_text_never_gives_that_of_the_next_column(tmp_path):
    held = held_in(tmp_path)
    path = printed(tmp_path / "l.pdf", LEVELS, 75, gaps={(1, "Zilver"): "", (4, "Zilver"): "op aanvraag", (7, "Goud"): "", (9, "Prijs"): ""})
    got = offered(path, held, tmp_path, "Zilver")
    assert got == {f"E{i}": f"{money(i, 1.03):.2f}" for i in N if i not in (1, 4)}


def test_texts_at_the_left_and_numbers_at_the_right_are_one_column(tmp_path):
    held = held_in(tmp_path)
    path = printed(tmp_path / "l.pdf", LEVELS, 80, gaps={(i, "Goud"): "n.v.t." for i in (2, 3, 5, 8)})
    assert offered(path, held, tmp_path, "Goud") == {f"E{i}": f"{money(i, LEVELS['Goud']):.2f}" for i in N if i not in (2, 3, 5, 8)}


def test_a_currency_sign_at_the_left_of_each_column_changes_nothing(tmp_path):
    held = held_in(tmp_path)
    lines = [(780, [(50, "Artikelnummer"), (202, "Prijs"), (272, "Zilver")])]
    lines += [(780 - 20 * i, [(50, f"KM-{i:04d}"), (202, "€"), (268, f"{money(i, 1.3):.2f}", "r"), (272, "€"), (338, f"{money(i, 1.03):.2f}", "r")]) for i in N]
    assert offered(drawn(tmp_path / "l.pdf", lines), held, tmp_path, "Zilver") == {f"E{i}": f"{money(i, 1.03):.2f}" for i in N}


def test_a_column_of_numbers_without_a_title_holds_back_what_is_not_certain(tmp_path):
    """The title Zilver is not there: which of the three columns belongs to Prijs and which to Goud cannot be seen, so nothing is offered."""
    held = held_in(tmp_path)
    path = printed(tmp_path / "l.pdf", {"Prijs": 1.3, " ": 1.03, "Goud": .93}, 75)
    [table] = t.pdf_tables(path)
    assert table.titles == ["Artikelnummer", "Prijs", "Goud"] and table.untitled == 1
    assert offered(path, held, tmp_path, "Goud") == {} and asks(path, held).untitled == 1


def test_percentages_without_a_title_are_a_discount_to_ask_about(tmp_path):
    """The title Korting is not there, or lies under a stain on a scan: the price with a discount of 30% beside it is not offered without a word."""
    held = held_in(tmp_path)
    lines = [(780, [(50, "Artikelnummer"), (180, "Prijs")])]
    lines += [(780 - 20 * i, [(50, f"KM-{i:04d}"), (180, f"{money(i, 1.5):.2f}"), (300, "30%")]) for i in N]
    path = drawn(tmp_path / "l.pdf", lines)
    note, state = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")[1:]
    assert state["eligible"] == {} and "noemt een korting" in note
    state = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl", options=pp.ListOptions(discount_choice="apply"))[2]
    assert state["eligible"]["E2"][1] == f"{round(money(2, 1.5) * .7, 2):.2f}" and len(state["eligible"]) == 12


def test_a_column_that_leans_is_followed_down_the_page(tmp_path):
    """In a photo of a page the lower rows can stand up to a whole column further to the left."""
    held = held_in(tmp_path)
    lines = [(780, [(50, "Artikelnummer"), (300, "Brons"), (350, "Zilver"), (400, "Goud")])]
    for i in N:
        aside = -4.2 * i
        lines.append((780 - 20 * i, [(50, f"KM-{i:04d}"), *((x + aside, f"{money(i, k):.2f}") for x, k in ((300, 1.144), (350, 1.03), (400, .927))
                                                             if (i, x) not in ((6, 350), (11, 300)))]))
    assert offered(drawn(tmp_path / "l.pdf", lines), held, tmp_path, "Zilver") == {f"E{i}": f"{money(i, 1.03):.2f}" for i in N if i != 6}


def test_a_line_of_text_between_the_rows_makes_no_column(tmp_path):
    path = printed(tmp_path / "l.pdf", LEVELS, 75)
    whole = t.pdf_tables(path)[0]
    lines = [(780, [(50, "Artikelnummer"), *((202 + 75 * n, title) for n, title in enumerate(LEVELS))]),
             (766, [(50, "Lagers en toebehoren voor alle machines van 2027, tenzij anders vermeld in de tabel op bladzijde 12 van deze lijst")])]
    lines += [(760 - 20 * i, [(50, f"KM-{i:04d}"), *((273 + 75 * n, f"{money(i, k):.2f}", "r") for n, k in enumerate(LEVELS.values()))]) for i in N]
    table = t.pdf_tables(drawn(tmp_path / "m.pdf", lines))[0]
    assert table.titles == whole.titles and [row.cells for row in table.rows[1:]] == [row.cells for row in whole.rows]


def test_titles_that_stand_close_are_taken_apart_by_the_columns_under_them(tmp_path):
    held = held_in(tmp_path)
    lines = [(780, [(50, "Artikelnummer Omschrijving"), (300, "Brons Zilver Goud")])]
    lines += [(780 - 20 * i, [(50, f"KM-{i:04d}"), (128, "Lager"), (292, f"{money(i, 1.144):.2f}"), (328, f"{money(i, 1.03):.2f}"), (364, f"{money(i, .927):.2f}")])
              for i in N]
    lines[0][1].append((420, "Voorraad"))
    path = drawn(tmp_path / "l.pdf", lines)
    assert names(asks(path, held).columns) == ["Brons", "Zilver", "Goud"]
    assert offered(path, held, tmp_path, "Zilver") == {f"E{i}": f"{money(i, 1.03):.2f}" for i in N}


@pytest.mark.parametrize("above", [False, True])
def test_two_tables_side_by_side_are_read_whole_and_ask_nothing(tmp_path, above):
    held = held_in(tmp_path)
    lines = [(800, [(50, "Lagers"), (170, "Netto"), (300, "Slangen"), (420, "Netto")])] if above else []
    lines += [(780, [(50, "Artikelnummer"), (200, "Prijs", "r"), (300, "Artikelnummer"), (450, "Prijs", "r")])]
    lines += [(780 - 20 * i, [(50, f"KM-{i:04d}"), (200, f"{money(i, 1.03):.2f}", "r"), (300, f"KM-{i + 6:04d}"), (450, f"{money(i + 6, 1.03):.2f}", "r")])
              for i in range(1, 7)]
    path = drawn(tmp_path / "l.pdf", lines)
    assert not asks(path, held).columns
    assert offered(path, held, tmp_path, "") == {f"E{i}": f"{money(i, 1.03):.2f}" for i in N}


def test_numbers_that_run_into_each_other_are_no_price_of_the_next_column(tmp_path):
    lines = [(780, [(50, "Artikelnummer"), (300, "Brons Zilver Goud"), (420, "Voorraad")])]
    lines += [(780 - 20 * i, [(50, f"KM-{i:04d}"), (292, f"{money(i, 1.144):.2f}"), (331, f"{money(i, 1.03):.2f}"), (362, f"{money(i, .927):.2f}")]) for i in N]
    path = drawn(tmp_path / "l.pdf", lines)
    [table] = t.pdf_tables(path)
    assert not any("Voorraad" in table.titles and row.cells.get(table.titles.index("Voorraad")) for row in table.rows)


@pytest.mark.parametrize("second", ["Prijs per meter", "Nettoprijs", "Prijs EUR", "Prijs excl. BTW", "Uw tarief"])
def test_two_tables_with_one_price_each_under_other_titles_are_read_whole(tmp_path, second):
    held = held_in(tmp_path)
    row = lambda y, i: (y, [(50, f"KM-{i:04d}"), (150, "Lager"), (460, f"{money(i, 1.03):.2f}", "r")])     # noqa: E731
    lines = [(790, [(50, "Artikelnummer"), (150, "Omschrijving"), (460, "Prijs per stuk", "r")]), *(row(790 - 18 * i, i) for i in range(1, 8)),
             (600, [(50, "Artikelnummer"), (150, "Omschrijving"), (460, second, "r")]), *(row(726 - 18 * i, i) for i in range(8, 13))]
    path = drawn(tmp_path / "l.pdf", lines)
    asked = asks(path, held)
    assert not asked.columns and not asked.quantities
    assert offered(path, held, tmp_path, "") == {f"E{i}": f"{money(i, 1.03):.2f}" for i in N}


def test_after_the_answer_a_table_with_one_price_is_read_too_and_one_with_other_levels_is_missed(tmp_path):
    held = held_in(tmp_path)
    level = lambda y, i: (y, [(50, f"KM-{i:04d}"), (380, f"{money(i, 1.2):.2f}", "r"), (460, f"{money(i, 1.03):.2f}", "r")])     # noqa: E731
    one = lambda y, i: (y, [(50, f"KM-{i:04d}"), (150, "Slang"), (380, f"{money(i, 1.03):.2f}", "r")])     # noqa: E731
    lines = [(790, [(50, "Artikelnummer"), (380, "Prijs", "r"), (460, "Zilver", "r")]), *(level(790 - 18 * i, i) for i in range(1, 8)),
             (600, [(50, "Artikelnummer"), (150, "Omschrijving"), (380, "Prijs", "r")]), *(one(726 - 18 * i, i) for i in range(8, 13))]
    assert set(offered(drawn(tmp_path / "l.pdf", lines), held, tmp_path, "Zilver")) == {f"E{i}" for i in N}
    lines[8:] = [(600, [(50, "Artikelnummer"), (380, "Prijs", "r"), (460, "Goud", "r")]), *(level(726 - 18 * i, i) for i in range(8, 13))]
    path = drawn(tmp_path / "m.pdf", lines)
    assert set(offered(path, held, tmp_path, "Zilver")) == {f"E{i}" for i in range(1, 8)}
    assert "niet gelezen" in r.inspect_list(path, "Kmart", held, {"price": "Zilver"}, tmp_path, NOW, "nl")[1]


def test_two_code_columns_with_one_title_and_a_line_above_them_are_read(tmp_path):
    held = held_in(tmp_path)
    lines = [(800, [(50, "Leverancier"), (150, "Fabrikant")]), (780, [(50, "Artikelnummer"), (150, "Artikelnummer"), (380, "Prijs", "r"), (460, "Zilver", "r")])]
    lines += [(780 - 20 * i, [(50, f"KM-{i:04d}"), (150, f"FAB{i}"), (380, f"{money(i, 1.3):.2f}", "r"), (460, f"{money(i, 1.03):.2f}", "r")]) for i in N]
    assert offered(drawn(tmp_path / "l.pdf", lines), held, tmp_path, "Zilver") == {f"E{i}": f"{money(i, 1.03):.2f}" for i in N}


@pytest.mark.parametrize("titles, level", [(("Valuta", "Prijs", "Zilver"), "Zilver"), (("Munt", "Prijs", "Zilver"), "Zilver"), (("Valuta", "Partnerprijs"), "")])
def test_the_currency_of_a_row_counts_for_the_column_chosen(tmp_path, monkeypatch, titles, level):
    """The rows say USD in a column of their own and Exact holds euros: no price is offered as euros, also not without a rate."""
    def without():
        raise ValueError
    monkeypatch.setattr(r, "rates", without)
    held = held_in(tmp_path)
    xs = (200, 380, 460)
    lines = [(780, [(50, "Artikelnummer"), *((x, title, "r") for x, title in zip(xs, titles))])]
    lines += [(780 - 20 * i, [(50, f"KM-{i:04d}"), (200, "USD", "r"), *((x, f"{money(i, 1.03):.2f}", "r") for x, _ in zip(xs[1:], titles[1:]))]) for i in N]
    assert offered(drawn(tmp_path / "l.pdf", lines), held, tmp_path, level) == {}


# --- the parts ---

def word(text: str, x0: float, x1: float | None = None) -> dict:
    return dict(text=text, x0=x0, x1=x1 if x1 is not None else x0 + 5 * len(text))


def test_two_amounts_that_stand_close_are_two_cells_and_a_spaced_number_is_one():
    assert [one["text"] for one in c.cells([word("12,50", 100, 125), word("11,20", 128, 153)])] == ["12,50", "11,20"]
    assert [one["text"] for one in c.cells([word("1", 100, 105), word("234,50", 107, 137), word("EUR", 141, 160)])] == ["1 234,50 EUR"]


@pytest.mark.parametrize("text, number", [("12,50", True), ("€ 12,50", True), ("1.250,-", True), ("12 mm", True), ("10+", True), ("M8", False),
                                          ("2-gats flens", False), ("op aanvraag", False), ("", False), ("zie lijst 2", False)])
def test_what_counts_as_a_number(text, number):
    assert c.numeric(text) is number
