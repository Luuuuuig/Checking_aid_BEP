"""How suppliers print a price list as a PDF, and what the tab Prijslijst may offer of it: each price under its own title and with its own article, and none
where that is not certain (docs/superpowers/specs/2026-12-22-price-columns-and-scans-design.md). Made-up lists only: no real supplier, article or price."""
from decimal import Decimal as D
from pathlib import Path

import pytest

from aid.review import price_review as r, price_tiers as t, pricelist_page as pp
from aid.tests.test_price_lists_real import NOW, world

N = range(1, 25)
PAID = {i: D(str(round(4 + (i * 7.37) % 95 + (1100 if i % 11 == 0 else 0), 2))) for i in N}      # what Exact holds, two of them above a thousand
CODE, TEXT = ("Artikelnummer", 80, "l", "l"), ("Omschrijving", 130, "l", "l")


def code(i: int) -> str:
    return f"KM-{i:04d}"


def price(i: int, factor: float = 1.03) -> D:
    return (PAID[i] * D(str(factor))).quantize(D("0.01"))


def shown(value: D, thousands: str = ".") -> str:
    return f"{value:,.2f}".replace(",", "#").replace(".", ",").replace("#", thousands)


def P(factor: float = 1.03):
    return lambda i: shown(price(i, factor))


def right(title: str, width: int = 60):
    return title, width, "r", "r"


def rows(*of, numbers=N, text="Kogellager") -> list:
    return [[code(i), text, *(one(i) for one in of)] for i in numbers]


def sheet(path: Path, columns: list, lines: list, per_page: int = 0, repeat: bool = True, lead=(), foot=(), beside: str = "bottom") -> Path:
    """A table as a spreadsheet or a report prints it. A column is (title, width, side of its title, side of its cells: l, r or c), a title can have more
    lines, which stand at the bottom, the top or the middle (`beside`) of the row of titles; a line is a list of cells, or a text over the whole row."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    page, edges = canvas.Canvas(str(path), pagesize=A4), [40]
    for column in columns:
        edges.append(edges[-1] + column[1])

    def put(n: int, y: float, text: str, side: str) -> None:
        if side == "l":
            page.drawString(edges[n] + 2, y, text)
        elif side == "r":
            page.drawRightString(edges[n + 1] - 2, y, text)
        else:
            page.drawCentredString((edges[n] + edges[n + 1]) / 2, y, text)

    def titles(y: float) -> float:
        most = max(len(column[0].split("\n")) for column in columns)
        for n, (title, _, side, _) in enumerate(columns):
            parts = title.split("\n")
            down = {"bottom": most - len(parts), "top": 0, "middle": (most - len(parts)) / 2}[beside]
            for k, part in enumerate(parts):
                put(n, y - 10.8 * (down + k), part, side)
        return y - 10.8 * (most - 1) - 13.5

    y, done = 792.0, 0
    page.setFont("Helvetica", 9)
    for text in lead:
        page.drawString(42, y, text)
        y -= 13.5
    y = titles(y)
    for line in lines:
        if per_page and done == per_page or y < 60:
            page.showPage()
            page.setFont("Helvetica", 9)
            y, done = 792.0, 0
            y = titles(y) if repeat else y
        if isinstance(line, str):
            page.drawString(42, y, line)
        else:
            for n, text in enumerate(line):
                put(n, y, str(text), columns[n][3])
        y, done = y - 13.5, done + 1
    for text in foot:
        page.drawString(42, y, text)
        y -= 13.5
    page.save()
    return path


class Tab:
    """The steps of the tab Prijslijst with a PDF, against one Exact export."""
    def __init__(self, root: Path):
        self.root = root
        self.holds({i: code(i) for i in N})

    def holds(self, codes: dict, paid: dict = PAID) -> None:
        self.codes = codes
        self.held = world(self.root, [f"E{i};{codes[i]};{shown(paid[i], '')};EUR;ST" for i in codes])

    def asks(self, path: Path, level: str = "") -> t.Asked:
        return t.asked(path, pp.ListOptions(), {"price": level}, self.held["Kmart"])

    def columns(self, path: Path) -> list[str]:
        return [one.name for one in self.asks(path).columns]

    def view(self, path: Path, level: str = "", at: tuple = ()):
        options = pp.ListOptions(quantity_column=at[0], at_quantity=at[1]) if at else pp.ListOptions()
        return r.inspect_list(path, "Kmart", self.held, {"price": level} if level else {}, self.root, NOW, "nl", options=options)

    def offers(self, path: Path, level: str = "", at: tuple = ()) -> dict:
        """What the tab offers, by the item code in Exact."""
        state = self.view(path, level, at)[2]
        return {self.codes[int(entry[1:])]: D(row[1]) for entry, row in state["eligible"].items()}


@pytest.fixture
def tab(tmp_path, monkeypatch) -> Tab:
    monkeypatch.setattr(r, "rates", lambda: ("2026-12-21", {"EUR": D(1), "USD": D("1.10"), "GBP": D("0.85")}))
    return Tab(tmp_path)


def all_at(factor: float = 1.03, numbers=N) -> dict:
    return {code(i): price(i, factor) for i in numbers}


# --- the number of one column beside the text of the next ---

@pytest.mark.parametrize("last, text", [("Eenheid", "stuk"), ("Merk", "SKF"), ("Valuta", "EUR")])
def test_a_text_close_behind_the_prices_takes_no_column_away(tab, tmp_path, last, text):
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, ("Prijs", 60, "l", "r"), ("Netto", 60, "l", "r"), (last, 45, "l", "l")], rows(P(1.2), P(), lambda i: text))
    assert tab.columns(path) == ["Prijs", "Netto"]
    assert tab.offers(path, "Prijs") == all_at(1.2) and tab.offers(path, "Netto") == all_at()


def test_levels_with_a_unit_close_behind_them_are_all_asked(tab, tmp_path):
    levels = {"Brons": 1.14, "Zilver": 1.03, "Goud": .93}
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, *((one, 60, "l", "r") for one in levels), ("Eenheid", 45, "l", "l")], rows(*map(P, levels.values()), lambda i: "stuk"))
    assert tab.columns(path) == list(levels)
    for level, factor in levels.items():
        assert tab.offers(path, level) == all_at(factor)


@pytest.mark.parametrize("title, value", [("Gewicht", lambda i: shown(D(i) * D("2.35") + D("0.12"))), ("VPE", lambda i: [10, 25, 50, 100][i % 4]), ("Voorraad", lambda i: i * 7)])
def test_the_number_of_the_column_before_the_price_is_never_the_price(tab, tmp_path, title, value):
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, (title, 60, "l", "r"), ("Prijs", 92, "l", "r")], rows(value, P()))
    assert tab.columns(path) == [] and tab.offers(path) == all_at()


def test_the_number_behind_a_missing_price_is_never_the_price(tab, tmp_path):
    gone = {3, 7, 12, 18}
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Prijs"), right("VPE", 30)],
                 rows(lambda i: "op aanvraag" if i in gone else P()(i), lambda i: [10, 20, 50, 100][i % 4]))
    assert tab.offers(path) == all_at(numbers=[i for i in N if i not in gone])


def test_a_space_for_the_thousands_is_no_end_of_the_price(tab, tmp_path):
    paid = {i: D(1500 + 20 * i) for i in range(1, 13)}
    tab.holds({i: code(i) for i in paid}, paid)
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Prijs", 70)], rows(lambda i: shown(paid[i] * D("1.03"), " "), numbers=paid, text="Motor"))
    assert tab.offers(path) == {code(i): paid[i] * D("1.03") for i in paid}


# --- more tables, more pages ---

@pytest.mark.parametrize("extra", ["Adviesprijs", "Gewicht"])
@pytest.mark.parametrize("title, known", [("Artikelnummer", True), ("Bestelcode", True), ("Type", False), ("Materiaal", False), ("Model", False)])
def test_a_second_table_is_read_under_its_own_titles_or_not_at_all(tab, tmp_path, title, known, extra):
    from reportlab.pdfgen import canvas

    path = tmp_path / "l.pdf"
    page = canvas.Canvas(str(path))
    page.setFont("Helvetica", 9)

    def line(y, *cells):
        for x, text in cells:
            (page.drawRightString if x >= 400 else page.drawString)(x, y, text)
    line(800, (40, "Artikelnummer"), (150, "Omschrijving"), (400, "Nettoprijs"))
    for i in range(1, 13):
        line(800 - 14 * i, (40, code(i)), (150, "Kogellager"), (400, P()(i)))
    line(600, (40, "Lagerhuizen"))
    line(586, (40, title), (150, "Omschrijving"), (400, extra), (480, "Nettoprijs"))
    for i in range(13, 25):
        line(586 - 14 * (i - 12), (40, code(i)), (150, "Lagerhuis"), (400, P(1.6)(i)), (480, P()(i)))
    page.save()
    assert tab.offers(path) == (all_at() if known else all_at(numbers=range(1, 13)))
    assert ("niet gelezen" in tab.view(path)[1]) is not known


@pytest.mark.parametrize("per_page", [5, 7, 10])
def test_a_list_with_titles_on_its_first_page_alone_is_read_whole(tab, tmp_path, per_page):
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Brons"), right("Zilver")], rows(P(1.14), P()), per_page=per_page, repeat=False)
    assert tab.columns(path) == ["Brons", "Zilver"]
    assert tab.offers(path, "Zilver") == all_at() and "niet gelezen" not in tab.view(path, "Zilver")[1]


# --- a row for each quantity, the item code on the first one alone ---

STEPS = {1: 1.03, 10: .95, 100: .85}
TWELVE = range(1, 13)


def stepped(says=str, text=("Kogellager", "", ""), unit: bool = False) -> list:
    return [[code(i) if k == 0 else "", text[k], says(step), *(["st"] if unit else []), P(factor)(i)] for i in TWELVE for k, (step, factor) in enumerate(STEPS.items())]


def each_step(tab, path: Path) -> None:
    asked = tab.asks(path)
    assert [one.name for one in asked.quantities] == ["1", "10", "100"]
    assert tab.offers(path) == {}
    for step, factor in STEPS.items():
        assert tab.offers(path, at=(asked.quantity_title, str(step))) == all_at(factor, TWELVE), step


@pytest.mark.parametrize("per_page, repeat", [(5, True), (7, True), (10, True), (7, False)])
def test_the_quantities_of_an_article_go_on_on_the_next_page(tab, tmp_path, per_page, repeat):
    """The last page can hold one row alone, that of the largest quantity."""
    each_step(tab, sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Aantal"), right("Prijs")], stepped(), per_page=per_page, repeat=repeat))


@pytest.mark.parametrize("says", [lambda n: {1: "1-9", 10: "10-99", 100: "100+"}[n], lambda n: {1: "1 - 9", 10: "10 - 99", 100: "> 99"}[n], lambda n: f"vanaf {n}",
                                  lambda n: f"{n} st"], ids=["1-9", "1 - 9", "vanaf 1", "1 st"])
def test_the_quantities_of_a_pdf_are_read_as_suppliers_write_them(tab, tmp_path, says):
    each_step(tab, sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Aantal"), right("Prijs")], stepped(says)))


def test_a_text_beside_a_quantity_does_not_take_its_row_away(tab, tmp_path):
    each_step(tab, sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Aantal"), right("Prijs")], stepped(text=("Kogellager", "afgedicht", ""))))
    each_step(tab, sheet(tmp_path / "l2.pdf", [CODE, TEXT, right("Aantal"), ("Eenheid", 40, "l", "l"), right("Prijs")], stepped(unit=True)))


def test_a_price_under_an_article_that_cannot_be_placed_holds_the_article(tab, tmp_path):
    """The quantities stand in the description: which price is which cannot be told."""
    lines = [[code(i) if k == 0 else "", ("Kogellager", "zwaar belast", "speciaal")[k], P(factor)(i)] for i in TWELVE for k, factor in enumerate(STEPS.values())]
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Prijs")], lines)
    table, note, state = tab.view(path)
    assert not state["eligible"] and "Onder 12 artikelen staat een prijs zonder artikelcode" in note


def test_a_total_far_under_the_list_holds_no_article(tab, tmp_path):
    lines = [*rows(P(), numbers=TWELVE), "", "", "", ["", "Transport per zending", "45,00"]]
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Prijs")], lines)
    assert tab.offers(path) == all_at(numbers=TWELVE)
    assert "1 regel met een prijs heeft geen artikelcode" in tab.view(path)[1]


# --- the item code ---

def test_a_word_behind_an_item_code_belongs_to_it(tab, tmp_path):
    """"KM-0004 RVS" is another article than KM-0004, and a supplier can write "6204 2RS" with a space."""
    other = {4, 9, 15}
    path = sheet(tmp_path / "l.pdf", [("Artikelnummer", 90, "l", "l"), TEXT, right("Prijs")],
                 [[code(i) + (" RVS" if i in other else ""), "Kogellager", P(1.8 if i in other else 1.03)(i)] for i in N])
    assert tab.offers(path) == all_at(numbers=[i for i in N if i not in other])
    codes = {i: f"{6200 + i} 2RS" if i % 4 == 0 else str(6200 + i) for i in N}
    tab.holds(codes)
    path = sheet(tmp_path / "l2.pdf", [CODE, TEXT, right("Prijs")], [[codes[i], "Kogellager", P()(i)] for i in N])
    assert tab.offers(path) == {codes[i]: price(i) for i in N}


@pytest.mark.parametrize("mark", ["{}*", "*{}", "{}(1)", "NIEUW {}"])
def test_a_mark_at_an_item_code_is_no_part_of_it(tab, tmp_path, mark):
    path = sheet(tmp_path / "l.pdf", [("Artikelnummer", 95, "l", "l"), TEXT, right("Prijs")],
                 [[mark.format(code(i)) if i % 6 == 0 else code(i), "Kogellager", P()(i)] for i in N])
    assert tab.offers(path) == all_at()


@pytest.mark.parametrize("columns", [[("Artikelnr", 43, "l", "r")], [("Artikelnummer", 90, "c", "l")], [("Artikelnummer", 70, "c", "c")]],
                         ids=["at the right", "under a centred title", "centred"])
def test_item_codes_are_found_wherever_they_stand_in_their_column(tab, tmp_path, columns):
    codes = {i: str(100200 + i) if i % 4 else str(1000200 + i) for i in N}
    tab.holds(codes)
    path = sheet(tmp_path / "l.pdf", [*columns, TEXT, right("Prijs")], [[codes[i], "Kogellager", P()(i)] for i in N])
    assert tab.offers(path) == {codes[i]: price(i) for i in N}


def test_of_two_titles_the_one_with_the_codes_counts(tab, tmp_path):
    path = sheet(tmp_path / "l.pdf", [("Artikel", 130, "l", "l"), ("Artikelnummer", 90, "l", "l"), right("Prijs")], [[f"Lager {6200 + i}", code(i), P()(i)] for i in N])
    assert tab.offers(path) == all_at()


# --- titles over more lines ---

@pytest.mark.parametrize("titles, names", [
    (["Prijs\n1-9", "Prijs\n10-99", "Prijs\n100+"], ["Prijs / 1-9", "Prijs / 10-99", "Prijs / 100+"]),
    (["Prijs bij\nafname\n1-9", "Prijs bij\nafname\n10-99", "Prijs bij\nafname\n100+"], ["Prijs bij / afname / 1-9", "Prijs bij / afname / 10-99", "Prijs bij / afname / 100+"]),
    (["Prijs vanaf\n1", "Prijs vanaf\n10", "Prijs vanaf\n100"], ["Prijs vanaf / 1", "Prijs vanaf / 10", "Prijs vanaf / 100"])])
def test_a_quantity_under_its_price_title_is_part_of_the_choice(tab, tmp_path, titles, names):
    factors = [1.14, 1.03, .93]
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, *(right(title, 62) for title in titles)], rows(*map(P, factors)), beside="top")
    assert tab.columns(path) == names
    for name, factor in zip(names, factors):
        assert tab.offers(path, name) == all_at(factor), name


def test_gross_and_net_over_the_word_price_keep_their_own_name(tab, tmp_path):
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Bruto\nprijs"), right("Netto\nprijs")], rows(P(1.6), P()), beside="middle")
    assert tab.columns(path) == [] and tab.offers(path) == all_at()


def test_the_word_for_price_breaks_above_the_table_holds_nothing_after_the_answer(tab, tmp_path):
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("1-9"), right("10-99"), right("100+")], rows(P(1.14), P(), P(.93)), lead=("Staffelprijzen",))
    assert tab.offers(path, "10-99") == all_at()


@pytest.mark.parametrize("beside, asked", [(P(1.2), ["Prijs"]), (lambda i: i * 7, [])], ids=["amounts", "whole numbers"])
def test_a_column_of_amounts_without_a_title_beside_the_price_is_asked_about(tab, tmp_path, beside, asked):
    """It can be another price. A stock or a weight in whole numbers is none, and asks nothing."""
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Prijs"), right("", 80)], rows(P(), beside))
    assert tab.columns(path) == asked
    if asked:
        with pytest.raises(t.ColumnAsked):
            tab.view(path)
    assert tab.offers(path, "Prijs" if asked else "") == all_at()


# --- what the list says of its prices beside them ---

@pytest.mark.parametrize("title, lead, foot", [("Prijs incl. btw", (), ()), ("Prijs", ("Prijslijst 2027, alle prijzen inclusief 9% btw",), ()),
                                               ("Prijs", (), ("Alle prijzen zijn inclusief 21% btw.",))], ids=["title", "above", "under"])
def test_prices_with_tax_are_not_offered(tab, tmp_path, title, lead, foot):
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right(title, 80)], rows(P(1.12)), lead=lead, foot=foot)
    table, note, state = tab.view(path)
    assert not state["eligible"] and "met btw" in note


@pytest.mark.parametrize("where", ["lead", "foot"])
def test_a_currency_named_above_or_under_the_table_counts(tab, tmp_path, where):
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Prijs")], rows(P(1.03 * 1.1)), **{where: ("All prices in USD, ex works.",)})
    found = tab.offers(path)
    assert found.keys() == all_at().keys() and all(abs(found[code(i)] - price(i)) <= D("0.011") for i in N)


def test_a_currency_named_between_the_rows_holds_every_row_without_one(tab, tmp_path):
    lines = rows(P())
    lines.insert(12, "Bearings (prices in USD)")
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Prijs")], lines)
    table, note, state = tab.view(path)
    assert not state["eligible"] and "Halverwege de lijst staat een andere valuta (USD)" in note


@pytest.mark.parametrize("line", ["Alle prijzen zijn per 100 stuks.", "Prijzen per 100 stuks, exclusief btw."])
def test_a_price_per_hundred_said_under_the_table_holds_the_list(tab, tmp_path, line):
    assert tab.offers(sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Prijs")], rows(P()), foot=(line,))) == {}


def test_a_row_with_another_unit_than_a_piece_is_held(tab, tmp_path):
    pairs = {i for i in N if i % 6 == 0}
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Prijs"), ("", 10, "l", "l"), ("Eenheid", 50, "l", "l")],
                 [[code(i), "Handschoen", P(2.06 if i in pairs else 1.03)(i), "", "paar" if i in pairs else "stuk"] for i in N])
    assert tab.offers(path) == all_at(numbers=[i for i in N if i not in pairs])
    path = sheet(tmp_path / "l2.pdf", [CODE, TEXT, right("Prijs"), right("per", 30), ("EH", 30, "l", "l")],
                 [[code(i), "Kogellager", P(1.2 if i in pairs else 1.03)(i), "100" if i in pairs else "1", "ST"] for i in N])
    assert tab.offers(path) == all_at(numbers=[i for i in N if i not in pairs])


@pytest.mark.parametrize("title", ["Prijs per paar", "Prijs per verpakking", "Prijs per VPE"])
def test_a_price_per_pair_or_per_pack_is_not_offered(tab, tmp_path, title):
    assert tab.offers(sheet(tmp_path / "l.pdf", [CODE, TEXT, right(title, 95)], rows(P(2.06)))) == {}


def test_a_discount_that_is_in_the_net_price_is_not_asked(tab, tmp_path):
    lines = [[code(i), "Kogellager", shown(gross := (PAID[i] * D("1.5")).quantize(D("0.01"))), "20%", shown((gross * D("0.8")).quantize(D("0.01")))] for i in N]
    path = sheet(tmp_path / "l.pdf", [CODE, TEXT, right("Brutoprijs"), right("Korting"), right("Nettoprijs")], lines)
    assert tab.offers(path) == {code(i): ((PAID[i] * D("1.5")).quantize(D("0.01")) * D("0.8")).quantize(D("0.01")) for i in N}
