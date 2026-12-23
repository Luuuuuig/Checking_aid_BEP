"""Layouts of price lists that suppliers send and that gave a wrong price without a word: a second row of titles inside the list, rows for a quantity
without an item code, prices without a title, a price with tax, quantities in other words (aid/review/price_tiers.py, pricelist_page.py, price_review.py;
docs/superpowers/specs/2026-12-22-price-columns-and-scans-design.md). Each list goes through the tab as the browser does it. Made-up lists only: no
real supplier, article or price."""
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest
from openpyxl import Workbook

from aid.review import price_tiers as t, pricelist_page as pp
from aid.tests.test_price_lists_real import cells
from aid.tests.test_price_tiers import N, PAID, money
from aid.tests.test_price_tiers_page import tab  # noqa: F401  (the fixture)
from aid.tests.test_pricelist_page import filed

H = ["Artikelnummer", "Omschrijving"]
P, S, G = 1.3, 1.03, .92                                              # the price for all, that of the buyer, and the best one
HALF, REST = [i for i in N if i <= 6], [i for i in N if i > 6]


def code(i: int) -> str:
    return f"KM-{i:04d}"


def part(ids, *factors) -> list:
    return [[code(i), "Kogellager 12 mm", *(f(i) if callable(f) else money(i, f) for f in factors)] for i in ids]


def steps(quantities, factors=(P, S, G), text=None) -> list:
    """A row for each quantity, with the item code on the first row of an article alone."""
    return [[code(i) if not n else None, "Kogellager 12 mm" if not n else text, q, money(i, f)] for i in N for n, (q, f) in enumerate(zip(quantities, factors))]


def answers(tab, path: Path) -> dict:
    """What the tab offers: by the title or quantity that the buyer answers with, or by "" when it asks nothing, the price of each article."""
    def offered() -> dict:
        return {} if not isinstance(tab.viewed, dict) else {int(one[3:]): D(row[1]) for one, row in tab.viewed["eligible"].items()}

    for name in tab.questions:
        tab.questions[name] = {}
    tab.choose_file(path)
    tab.view()
    before = offered()
    titles, quantities = ([value for _, value in tab.asked(name).get("choices", [])] for name in ("tier", "quantity"))
    if not titles and not quantities:
        return {"": before}
    assert before == {}, "a price before the answer"
    out = {}
    for one in titles or quantities:
        tab.choose_file(path)
        tab.view()
        (tab.answer if titles else tab.answer_quantity)(one)
        out[one] = offered()
    return out


def at(factor, ids=N) -> dict:
    return {i: D(f"{money(i, factor):.2f}") for i in ids}


def close(found: dict, wanted: dict) -> bool:
    return found.keys() == wanted.keys() and all(found[one].keys() == wanted[one].keys() and all(abs(found[one][i] - wanted[one][i]) < D("0.005") for i in wanted[one])
                                                 for one in wanted)


def check(tab, path: Path, wanted: dict) -> None:
    found = answers(tab, path)
    assert close(found, wanted), {one: {i: str(price) for i, price in list(prices.items())[:3]} | {"n": len(prices)} for one, prices in found.items()}


# --- a second row of titles inside the list ---

@pytest.mark.parametrize("row", [[*H, "1-4", "5-24", "25+"], ["Assen", None, "1-4", "5-24", "25+"]], ids=["titles again", "a group with its own quantities"])
def test_the_prices_under_other_quantities_are_not_taken_for_the_first_ones(tab, tmp_path, row):
    path = cells(tmp_path / "l.xlsx", [[*H, "1-9", "10-99", "100+"], ["Lagers"], *part(HALF, P, S, G), row, *part(REST, P, S, G)])
    check(tab, path, {"1-9": at(P, HALF), "10-99": at(S, HALF), "100+": at(G, HALF), "1-4": at(P, REST), "5-24": at(S, REST), "25+": at(G, REST)})


def test_a_second_row_of_titles_in_another_order_moves_its_prices(tab, tmp_path):
    path = cells(tmp_path / "l.xlsx", [[*H, "Brons", "Zilver", "Goud"], *part(HALF, P, S, G), ["Assen"], [*H, "Goud", "Zilver", "Brons"], *part(REST, G, S, P)])
    check(tab, path, {"Brons": at(P), "Zilver": at(S), "Goud": at(G)})


def test_a_net_and_a_gross_price_that_change_places_are_followed(tab, tmp_path):
    path = cells(tmp_path / "l.xlsx", [[*H, "Netto", "Bruto"], *part(HALF, S, P), ["Assen"], [*H, "Bruto", "Netto"], *part(REST, P, S)])
    check(tab, path, {"": at(S)})


def test_a_column_that_comes_in_before_the_price_is_no_price(tab, tmp_path):
    path = cells(tmp_path / "l.xlsx", [[*H, "Prijs"], *part(HALF, S), ["Assen"], [*H, "Doosinhoud", "Prijs"], *part(REST, lambda i: 25, S)])
    check(tab, path, {"": at(S)})


def test_the_same_titles_again_change_nothing(tab, tmp_path):
    path = cells(tmp_path / "l.xlsx", [[*H, "Brons", "Zilver"], *part(HALF, P, S), [], [*H, "Brons", "Zilver"], *part(REST, P, S)])
    assert pp.list_table(path)[0] == [*H, "Brons", "Zilver"]
    check(tab, path, {"Brons": at(P), "Zilver": at(S)})


# --- a row for each quantity, with the item code on the first row alone ---

@pytest.mark.parametrize("title", ["Hoeveelheid", "Stuks", "Abnahmemenge", "Break qty", "Vanaf (stuks)", "Bij afname van", "Staffelaantal"])
def test_the_words_for_a_quantity(tab, tmp_path, title):
    check(tab, cells(tmp_path / "l.xlsx", [[*H, title, "Prijs"], *steps((1, 10, 100))]), {"1": at(P), "10": at(S), "100": at(G)})


def test_an_empty_first_quantity_is_the_lowest(tab, tmp_path):
    check(tab, cells(tmp_path / "l.xlsx", [[*H, "Vanaf aantal", "Prijs"], *steps((None, 10, 100))]), {"1": at(P), "10": at(S), "100": at(G)})


@pytest.mark.parametrize("title, quantities, text", [
    ("Aantal", ("los", 10, 100), None), ("Vanaf aantal", (100, 10, 1), None), ("Niveau", ("Brons", "Zilver", "Goud"), None), ("Iets", (1, 10, 100), None),
    ("Kleur", ("rood", None, None), "vanaf 10 stuks")])
def test_an_article_with_more_prices_under_it_is_not_offered_at_the_first(tab, tmp_path, title, quantities, text):
    """What stands under an article without an item code of its own, and with a price, may be a price of that article."""
    found = answers(tab, cells(tmp_path / "l.xlsx", [[*H, title, "Prijs"], *steps(quantities, text=text)]))
    assert all(prices == {} for prices in found.values())
    assert "zonder artikelcode" in tab.table["data"][0][4] or found.keys() != {""}


def test_a_line_without_an_item_code_and_without_a_price_holds_nothing_back(tab, tmp_path):
    rows = part(N, S)
    check(tab, cells(tmp_path / "l.xlsx", [[*H, "Prijs"], *rows[:4], [None, "Lagers met flens"], [], *rows[4:], ["Prijzen onder voorbehoud"]]), {"": at(S)})


# --- titles that were left out ---

@pytest.mark.parametrize("titles", [("Prijs per m", "vanaf 50 m", "vanaf 100 m"), ("Prijs", "vanaf 25 kg", "vanaf 100 kg"), ("Prijs", "Contract 1 jaar", "Contract 3 jaar"),
                                    ("1-49 m", "50-99 m", "100+ m"), ("Prijs", "Prijs klantnummer 10234", "Klant 10235")])
def test_quantities_in_metres_and_terms_are_choices(tab, tmp_path, titles):
    check(tab, cells(tmp_path / "l.xlsx", [[*H, *titles], *part(N, P, S, G)]), dict(zip(titles, (at(P), at(S), at(G)))))


@pytest.mark.parametrize("titles", [("Prijs", "Uw prijs excl. toeslag"), ("Prijs", "Prijs incl. statiegeld")])
def test_a_price_with_a_word_on_a_surcharge_is_a_choice(tab, tmp_path, titles):
    check(tab, cells(tmp_path / "l.xlsx", [[*H, *titles], *part(N, P, S)]), dict(zip(titles, (at(P), at(S)))))


def test_a_net_price_with_its_first_day_is_the_price(tab, tmp_path):
    check(tab, cells(tmp_path / "l.xlsx", [[*H, "Brutoprijs", "Nettoprijs geldig vanaf 01-10-2026"], *part(N, P, S)]), {"": at(S)})


@pytest.mark.parametrize("level", ["Dealer", "Zilver", "Contract"])
def test_a_level_with_a_discount_per_group_is_a_choice(tab, tmp_path, level):
    group = [.95, .8, .6, .45]
    path = cells(tmp_path / "l.xlsx", [[*H, "Prijs", level], *part(N, lambda i: round(money(i, S) / group[i % 4], 2), S)])
    assert answers(tab, path).keys() == {"Prijs", level}


@pytest.mark.parametrize("titles", [("Brons", "Zilver", "Goud"), ("10-49", "50-99", "100+")])
def test_percentages_under_levels_are_discounts_to_settle_first(tab, tmp_path, titles):
    path = cells(tmp_path / "l.xlsx", [[*H, "Prijs", *titles], *part(N, P, lambda i: "5%", lambda i: "10%", lambda i: "20%")])
    check(tab, path, {"": {}})
    assert titles[0] in tab.note and "korting" in tab.note


# --- prices without a title of their own ---

def merged(path: Path, rows: list, areas: tuple) -> Path:
    from openpyxl import load_workbook
    book = load_workbook(cells(path, rows))
    for area in areas:
        book.active.merge_cells(area)
    book.save(path)
    return path


def test_titles_over_three_rows(tab, tmp_path):
    path = merged(tmp_path / "l.xlsx", [[*H, "Nettoprijzen", None, None], [None, None, "bij afname vanaf (stuks)", None, None], [None, None, 1, 10, 100],
                                        *part(N, P, S, G)], ("C1:E1", "C2:E2"))
    found = answers(tab, path)
    assert [one.rsplit(" / ")[-1] for one in found] == ["1", "10", "100"] and close(dict(zip("abc", found.values())), dict(a=at(P), b=at(S), c=at(G)))


def test_levels_and_quantities_above_one_title(tab, tmp_path):
    path = merged(tmp_path / "a.xlsx", [[None, None, "1-9", "10-99", "100+"], [*H, "Prijs", None, None], *part(N, P, S, G)], ("C2:E2",))
    check(tab, path, {"1-9 / Prijs": at(P), "10-99 / Prijs": at(S), "100+ / Prijs": at(G)})
    path = merged(tmp_path / "b.xlsx", [[None, None, None, "Brons", "Zilver"], [*H, "Prijs", None, None], *part(N, P, S, G)], ("C2:E2",))
    check(tab, path, {"Prijs": at(P), "Brons / Prijs": at(S), "Zilver / Prijs": at(G)})


def test_a_price_column_without_a_title_is_a_choice_by_its_letter(tab, tmp_path):
    path = cells(tmp_path / "l.xlsx", [[*H, "Prijs", None, None], *part(N, P, S, lambda i: i * 7 % 5)])
    check(tab, path, {"Prijs": at(P), "Kolom D": at(S)})


# --- the answer gives a price ---

@pytest.mark.parametrize("group, below", [("Aantal", ("1-9", "10-99", "100+")), ("Staffelprijzen", ("1 st", "10 st", "100 st")), ("Prijs vanaf", (1, 25, 250))])
def test_a_quantity_under_a_title_is_offered_when_it_is_chosen(tab, tmp_path, group, below):
    path = merged(tmp_path / "l.xlsx", [[*H, group, None, None], [None, None, *below], *part(N, P, S, G)], ("C1:E1",))
    check(tab, path, {f"{group} / {one}": at(f) for one, f in zip(below, (P, S, G))})


def test_a_title_that_says_staffel_with_a_row_for_each_quantity(tab, tmp_path):
    rows = [[code(i), "Kogellager", q, money(i, f)] for i in N for q, f in ((1, P), (10, S), (100, G))]
    check(tab, cells(tmp_path / "l.xlsx", [[*H, "Vanaf aantal", "Staffelprijs"], *rows]), {"1": at(P), "10": at(S), "100": at(G)})


def test_a_price_per_hundred_is_still_held(tab, tmp_path):
    found = answers(tab, cells(tmp_path / "l.xlsx", [[*H, "Prijs per 100"], *part(N, S)]))
    assert found == {"": {}}


# --- quantities in words ---

@pytest.mark.parametrize("quantities", [("< 10", "10 - 99", ">= 100"), ("t/m 9", "10 t/m 99", "vanaf 100"), ("1 t/m 9", "10 t/m 99", "100 en meer"),
                                        ("1 tot 10", "10 tot 100", "100 of meer"), ("up to 9", "10 to 99", "100 and more"), ("bis 9", "10 bis 99", "100 und mehr")])
def test_the_words_of_a_quantity(tab, tmp_path, quantities):
    rows = [[code(i), "Kogellager", q, money(i, f)] for i in N for q, f in zip(quantities, (P, S, G))]
    check(tab, cells(tmp_path / "l.xlsx", [[*H, "Aantal", "Prijs"], *rows]), {"1": at(P), "10": at(S), "100": at(G)})


@pytest.mark.parametrize("quantities, wanted", [(("100", "500", "1,000"), ("100", "500", "1000")), (("1", "100", "10,000"), ("1", "100", "10000")),
                                               (("1,000", "10,000", "100,000"), ("1", "10", "100")), (("1", "100", "1.000"), ("1", "100", "1000"))])
def test_a_comma_for_the_thousands_is_told_by_its_column(tab, tmp_path, quantities, wanted):
    """1,000 beside 100 is a thousand; a column in which every quantity has three decimals is one of Exact's own."""
    path = tmp_path / "l.csv"
    rows = [[code(i), "Bearing", q, f"{money(i, f):.2f}"] for i in N for q, f in zip(quantities, (P, S, G))]
    path.write_text("\n".join(";".join(row) for row in (["Item code", "Description", "Qty from", "Price"], *rows)) + "\n", encoding="utf-8")
    check(tab, path, dict(zip(wanted, (at(P), at(S), at(G)))))


def test_whole_reads_a_quantity_and_no_other_text():
    assert [t.whole(text) for text in ("10", "vanaf 10", "10+", "10 st", "< 10", "tot 10", "100 en meer", "1.000", "1,000")] == [10, 10, 10, 10, 1, 1, 100, 1000, 1]
    assert t.whole("1,000", True) == 1000 and [t.whole(text) for text in ("los", "zie blad 2", "", "M8", "1 doos van 10")] == [None] * 5


# --- a price that is not the buyer's ---

@pytest.mark.parametrize("title", ["Prijs incl. BTW", "Prijs incl. 21% btw", "Preis inkl. 19% MwSt.", "Price inc VAT"])
def test_a_price_with_tax_alone_is_not_offered(tab, tmp_path, title):
    check(tab, cells(tmp_path / "l.xlsx", [[*H, title], *part(N, S * 1.21)]), {"": {}})
    assert "btw" in tab.table["data"][0][4] and "**Prijzen met btw.**" in tab.note


@pytest.mark.parametrize("titles", [("Prijs excl. btw", "Prijs incl. 21% btw"), ("Preis", "Preis inkl. 19% MwSt."), ("Price ex VAT", "Price inc VAT")])
def test_a_price_with_tax_beside_one_without_asks_nothing(tab, tmp_path, titles):
    check(tab, cells(tmp_path / "l.xlsx", [[*H, *titles], *part(N, S, S * 1.2)]), {"": at(S)})


def test_a_line_that_says_all_prices_are_with_tax(tab, tmp_path):
    path = cells(tmp_path / "l.xlsx", [["Alle prijzen zijn inclusief 21% btw", None, None], [*H, "Prijs"], *part(N, S)])
    tab.choose_file(path)
    tab.view()
    assert not (tab.viewed or {}).get("eligible")


def test_a_catalogue_price_beside_one_from_ten_pieces_is_a_choice(tab, tmp_path):
    path = cells(tmp_path / "l.xlsx", [[*H, "Catalogusprijs", "vanaf 10 st"], *part(N, P, S)])
    check(tab, path, {"Catalogusprijs": at(P), "vanaf 10 st": at(S)})


# --- the currency of a price ---

@pytest.fixture
def dollars(tab, tmp_path, monkeypatch):
    """Day rates that stay the same, and an export that names the euro."""
    from aid.review import price_review

    filed(tab.page, tmp_path, "S01", rows=[[code(i), "Lager", f"{PAID[i]},00", "EUR"] for i in N], titles=("Artikel", "Omschrijving", "Inkoopprijs", "Valuta"))
    tab.clock.later(1)
    monkeypatch.setattr(price_review, "rates", lambda: ("2026-12-21", {"EUR": D(1), "USD": D("1.10"), "GBP": D("0.85")}))


def near(found: dict, wanted: dict) -> None:
    """As check, for prices that were converted: a cent of rounding is right."""
    assert found.keys() == wanted.keys(), found.keys()
    for one, prices in wanted.items():
        assert found[one].keys() == prices.keys(), (one, len(found[one]))
        assert all(abs(found[one][i] - prices[i]) <= D("0.011") for i in prices), (one, dict(list(found[one].items())[:3]))


@pytest.mark.parametrize("title", ["Val.", "Cur.", "Munteenheid", "Geld", None])
def test_a_column_of_currency_codes_counts_whatever_its_title(tab, tmp_path, dollars, title):
    path = cells(tmp_path / "l.xlsx", [[*H, "Prijs", title], *part(N, S * 1.1, lambda i: "USD")])
    near(answers(tab, path), {"": at(S)})


@pytest.mark.parametrize("first", [False, True], ids=["behind its price", "before its price"])
def test_each_price_has_the_currency_beside_it(tab, tmp_path, dollars, first):
    titles, rows = [*H, "Prijs", "Valuta", "Prijs 2", "Valuta 2"], part(N, S, lambda i: "EUR", P * 1.1, lambda i: "USD")
    if first:
        titles, rows = [*H, "Valuta", "Prijs", "Valuta 2", "Prijs 2"], part(N, lambda i: "EUR", S, lambda i: "USD", P * 1.1)
    near(answers(tab, cells(tmp_path / "l.xlsx", [titles, *rows])), {"Prijs": at(S), "Prijs 2": at(P)})


def test_a_row_of_currencies_under_the_titles_counts_for_its_columns(tab, tmp_path, dollars):
    path = cells(tmp_path / "l.xlsx", [[*H, "Brons", "Zilver"], [None, None, "USD", "USD"], *part(N, P * 1.1, S * 1.1)])
    near(answers(tab, path), {"Brons": at(P), "Zilver": at(S)})


def test_a_group_that_names_a_currency_counts_for_its_rows(tab, tmp_path, dollars):
    path = cells(tmp_path / "l.xlsx", [[*H, "Prijs"], ["Lagers"], *part(HALF, S), ["Assen (USD)"], *part(REST, S * 1.1)])
    near(answers(tab, path), {"": at(S)})


def test_a_price_in_another_currency_is_not_compared_in_the_question(tab, tmp_path, dollars):
    tab.choose_file(cells(tmp_path / "l.xlsx", [[*H, "Prijs EUR", "Prijs GBP"], *part(N, 1.12, 1.12 * .85)]))
    assert tab.texts("tier") == ["Prijs EUR: 12,0% hoger dan in Exact", "Prijs GBP: in GBP, niet vergeleken met Exact"]


# --- a discount ---

def test_a_net_price_with_its_discount_taken_off_asks_nothing(tab, tmp_path):
    rows = part(N, lambda i: round(money(i, S) / .8, 2), lambda i: 20, S)
    check(tab, cells(tmp_path / "l.xlsx", [[*H, "Bruto", "Korting %", "Netto"], *rows]), {"": at(S)})


def test_a_net_price_with_a_discount_that_is_not_in_it_still_asks(tab, tmp_path):
    check(tab, cells(tmp_path / "l.xlsx", [[*H, "Bruto", "Korting %", "Netto"], *part(N, P, lambda i: 20, S)]), {"": {}})
    assert "Kies eerst wat met de korting gebeurt" in tab.table["data"][0][4]


def test_a_discount_per_level_is_not_taken_off_without_the_level(tab, tmp_path):
    path = cells(tmp_path / "l.xlsx", [[*H, "Prijs", "Korting Brons", "Korting Zilver"], *part(N, P, lambda i: 10, lambda i: 20)])
    tab.choose_file(path)
    tab.values["discount_choice"] = "apply"
    tab.view()
    assert not (tab.viewed or {}).get("eligible") and "Korting Brons, Korting Zilver" in tab.note


# --- no question where there is nothing to choose ---

@pytest.mark.parametrize("title, value", [("Preiseinheit", lambda i: 1 + i % 2 * 99), ("Prijscategorie", lambda i: i % 4 + 1), ("Netto kg", lambda i: round(i * .37, 2)),
                                          ("Prijsjaar", lambda i: 2026 + i % 2), ("Prijs vorig jaar", S * .97), ("Price unit", lambda i: 1)])
def test_a_column_beside_the_price_that_is_no_price(tab, tmp_path, title, value):
    tab.choose_file(cells(tmp_path / "l.xlsx", [[*H, "Prijs", title], *part(N, S, value)]))
    assert tab.asked("tier") == {} and tab.values["price"] == "Prijs"


def test_quantities_beside_their_prices_are_no_prices(tab, tmp_path):
    titles = [*H, "Aantal 1", "Prijs 1", "Aantal 2", "Prijs 2", "Aantal 3", "Prijs 3"]
    path = cells(tmp_path / "l.xlsx", [titles, *part(N, lambda i: 1, P, lambda i: 10, S, lambda i: 100, G)])
    check(tab, path, {"Prijs 1": at(P), "Prijs 2": at(S), "Prijs 3": at(G)})


def test_the_code_column_of_two_that_say_article_holds_the_codes(tab, tmp_path):
    path = cells(tmp_path / "l.xlsx", [["Artikelnummer", "Artikel", "Prijs"], *part(N, S)])
    check(tab, path, {"": at(S)})
    assert tab.values[tab.COLUMNS[0]] == "Artikelnummer"


# --- what stands above the table, in every kind of file ---

def file_of(path: Path, kind: str, rows: list) -> Path:
    """The rows as a workbook with one sheet, as the second of two sheets with prices, or as a CSV file."""
    if kind == "csv":
        path = path.with_suffix(".csv")
        path.write_text("\n".join(";".join("" if one is None else str(one).replace(".", ",") if isinstance(one, (int, float)) else str(one) for one in row)
                                  for row in rows), encoding="utf-8")
        return path
    if kind == "one sheet":
        return cells(path, rows)
    workbook = Workbook()
    for name, held in (("Oud", [[*H, "Prijs"], *part(N, P)]), ("Nieuw", rows)):
        sheet = workbook.create_sheet(name)
        for row in held:
            sheet.append(row)
    workbook.remove(workbook.active)
    workbook.save(path)
    return path


@pytest.mark.parametrize("kind", ["one sheet", "two sheets", "csv"])
@pytest.mark.parametrize("line, said", [
    (None, None), ("Telefoon 010 123 45 67", None), ("Prijslijst geldig vanaf 01-03-2028", "Geldig vanaf 01-03-2028"), ("Prijslijst geldig tot en met 31-01-2020", "31-01-2020"),
    ("Alle prijzen in USD", "USD"), ("Op deze prijzen geldt 20% korting", "korting"), ("Alle prijzen inclusief 21% btw", "btw")])
def test_a_line_above_the_table_counts_in_every_kind_of_file(tab, tmp_path, kind, line, said):
    """The day, the currency, the discount and the tax above the table were read in a workbook with one sheet alone: in one with two sheets, and in a CSV
    file, the prices of a later year were offered as prices of today."""
    rows = [[*H, "Prijs"], *part(N, S)]
    tab.choose_file(file_of(tmp_path / "l.xlsx", kind, rows if line is None else [["Lagerhuis"], [line], [], *rows]))
    if kind == "two sheets":
        tab.choose_sheet("Nieuw")
    tab.view()
    offered = tab.viewed["eligible"] if isinstance(tab.viewed, dict) else {}
    if said is None:
        assert len(offered) == 12, tab.note
    else:
        assert not offered and (said in tab.note or any(said in str(cell) for row in tab.table["data"] for cell in row)), (tab.note, tab.table["data"][:2])


SAID = [("Alle prijzen in USD", "USD"), ("Alle prijzen inclusief 21% btw", "btw"), ("Prijslijst geldig vanaf 01-03-2028", "01-03-2028"),
        ("Op deze prijzen geldt 20% korting", "korting")]


def held_for(tab, said: str) -> None:
    """No price is offered, and the page says why."""
    offered = tab.viewed["eligible"] if isinstance(tab.viewed, dict) else {}
    assert not offered and (said in tab.note or any(said in str(cell) for row in tab.table["data"] for cell in row)), (tab.note, tab.table["data"][:2])


@pytest.mark.parametrize("place", ["under the table", "under the table, csv", "under the titles", "on a sheet of its own"])
@pytest.mark.parametrize("line, said", SAID)
def test_a_line_about_all_prices_counts_wherever_it_stands(tab, tmp_path, place, line, said):
    """The line was heeded above the table alone. Under the table, right under the titles and on a cover sheet the prices were offered as if it was not there."""
    rows = [[*H, "Prijs"], *part(N, S)]
    if place == "on a sheet of its own":
        workbook = Workbook()
        for name, held in (("Voorblad", [["Lagerhuis"], [line]]), ("Prijzen", rows)):
            sheet = workbook.create_sheet(name)
            for row in held:
                sheet.append(row)
        workbook.remove(workbook.active)
        workbook.save(tmp_path / "l.xlsx")
        tab.choose_file(tmp_path / "l.xlsx")
        tab.choose_sheet("Prijzen")
    else:
        rows = [rows[0], [line], *rows[1:]] if place == "under the titles" else [*rows, [], [line]]
        tab.choose_file(file_of(tmp_path / "l.xlsx", "csv" if place.endswith("csv") else "one sheet", rows))
    tab.view()
    held_for(tab, said)


@pytest.mark.parametrize("line", ["Bij betaling binnen 8 dagen 2% korting", "Kwantumkorting 5% bij 100 stuks", "Kogellagers met rubberen afdichting", "Nieuw in ons assortiment vanaf 01-03-2028",
                                  "Prijzen exclusief btw, in euro", "Telefoon 010 123 45 67"])
def test_a_line_under_the_table_that_says_nothing_of_the_prices_holds_nothing_back(tab, tmp_path, line):
    tab.choose_file(cells(tmp_path / "l.xlsx", [[*H, "Prijs"], *part(HALF, S), [line], *part(REST, S), [], [line]]))
    tab.view()
    assert len(tab.viewed["eligible"]) == 12, tab.note


def test_the_lines_of_another_sheet_with_a_table_say_nothing_of_this_one(tab, tmp_path):
    workbook = Workbook()
    for name, day in (("Januari", "01-01-2020"), ("Maart", "01-03-2028")):
        sheet = workbook.create_sheet(name)
        for row in ([f"Prijslijst geldig vanaf {day}"], [], [*H, "Prijs"], *part(N, S)):
            sheet.append(row)
    workbook.remove(workbook.active)
    workbook.save(tmp_path / "l.xlsx")
    tab.choose_file(tmp_path / "l.xlsx")
    tab.choose_sheet("Januari")
    tab.view()
    assert len(tab.viewed["eligible"]) == 12, tab.note


@pytest.mark.parametrize("above, said", [
    (["Op deze prijzen geldt 12,5% korting"], "12,5 %"), (["Korting op alle prijzen;12,5%"], "12,5 %"), (["Alle prijzen zijn inclusief 8,1% btw"], "btw"),
    (['"Lagerhuis\nHavenweg 12\n1234 AB Stad"', "Prijslijst geldig vanaf 01-03-2028"], "01-03-2028"),
    (['"Lagerhuis\nHavenweg 12\n1234 AB Stad"', "Alle prijzen in USD"], "USD")])
def test_the_lines_above_the_table_of_a_csv_file_are_cut_as_its_table_is(tab, tmp_path, above, said):
    """Cut at every comma, "12,5%" was a discount of 5%, and "8,1% btw" no tax. A line break inside quotes moved the row of titles."""
    path = tmp_path / "l.csv"
    path.write_text("\n".join([*above, "", ";".join([*H, "Prijs"]), *(";".join(map(str, row)).replace(".", ",") for row in part(N, S))]), encoding="utf-8")
    tab.choose_file(path)
    tab.view()
    held_for(tab, said)


def test_a_comma_in_the_first_line_of_a_csv_file_with_semicolons_changes_nothing(tab, tmp_path):
    """The file was cut at the comma, and the buyer read that he should save it with semicolons."""
    path = tmp_path / "l.csv"
    path.write_text("\n".join(["Prijslijst 2026, Lagerhuis", "", ";".join([*H, "Prijs"]), *(";".join(map(str, row)).replace(".", ",") for row in part(N, S))]), encoding="utf-8")
    assert pp.guess_header_row(path) == 3
    tab.choose_file(path)
    tab.view()
    assert close({"": {int(one[3:]): D(row[1]) for one, row in tab.viewed["eligible"].items()}}, {"": at(S)}), tab.note


@pytest.mark.parametrize("title", ["Prijs geldig tot 31-12-2020", "Prijs (geldig t/m 31-12-2020)", "Prijs t/m 31-12-2020", "Nettoprijs geldig van 01-01-2020 tot en met 31-12-2020",
                                   "Prijs 01-01-2020 - 31-12-2020"])
def test_the_last_day_in_the_title_of_the_price_column_counts(tab, tmp_path, title):
    """The first day in a title was read and the last day was not: prices that had ended were offered."""
    tab.choose_file(cells(tmp_path / "l.xlsx", [[*H, title], *part(N, S)]))
    tab.view()
    if not isinstance(tab.viewed, dict):
        tab.answer(title)
    held_for(tab, "31-12-2020")


@pytest.mark.parametrize("titles", [("Prijs 01-01-2026", "Prijs 01-01-2028"), ("Prijs 1.1.2026", "Prijs 1.1.2028"), (date(2026, 1, 1), date(2028, 1, 1))])
def test_a_day_alone_in_a_title_is_the_first_day_of_its_prices(tab, tmp_path, titles):
    """A day without a word before it said nothing: the prices of a later year were offered as those of today."""
    tab.choose_file(cells(tmp_path / "l.xlsx", [[*H, *titles], *part(N, 1.0, S)]))
    tab.view()
    [this, later] = [value for _, value in tab.asked("tier")["choices"]]
    assert "dichtst" not in dict((value, label) for label, value in tab.asked("tier")["choices"])[this]
    tab.answer(later)
    held_for(tab, "01-01-2028")
    tab.choose_file(cells(tmp_path / "m.xlsx", [[*H, titles[1]], *part(N, S)]))
    tab.view()
    if not isinstance(tab.viewed, dict):
        tab.answer(later)
    held_for(tab, "01-01-2028")


def test_days_under_a_title_that_is_merged_over_them_are_titles(tab, tmp_path):
    """"Prijs geldig vanaf" over two days: the question named "Prijs geldig vanaf" and "Kolom D", and the day was lost."""
    tab.choose_file(cells(tmp_path / "l.xlsx", [[*H, "Prijs geldig vanaf", None], [None, None, date(2026, 1, 1), date(2028, 1, 1)], *part(N, 1.0, S)]))
    tab.view()
    [this, later] = [value for _, value in tab.asked("tier")["choices"]]
    assert "2026" in this and "2028" in later, (this, later)
    tab.answer(later)
    held_for(tab, "01-01-2028")
    tab.answer(this)
    assert not isinstance(tab.viewed, dict) or tab.viewed["eligible"] == {}, "the prices of Exact itself"


def test_a_list_in_which_no_price_is_equal_is_not_called_equal(tab, tmp_path):
    tab.choose_file(cells(tmp_path / "l.xlsx", [[*H, "Zilver", "Goud"], *part([i for i in N if i % 2], 1.03, 1.2), *part([i for i in N if not i % 2], .97, 1.2)]))
    tab.view()
    [silver, _] = [label for label, _ in tab.asked("tier")["choices"]]
    assert silver.startswith("Zilver: ") and "gelijk aan Exact" not in silver and "0 van 12" in silver, silver


def test_a_workbook_with_more_sheets_is_read_once(tmp_path):
    """It was read again at each question of the page, 45 times for one answer, since the reading that names its sheets was not kept."""
    path = file_of(tmp_path / "l.xlsx", "two sheets", [[*H, "Prijs"], *part(N, S)])
    pp._read_book.cache_clear()
    for name in ("Oud", "Nieuw", "Nieuw"):
        assert len(pp.list_table(path, pp.ListOptions(sheet=name))) == 13
    with pytest.raises(pp.ListRefused) as refused:
        pp.list_table(path)
    assert refused.value.names == ["Oud", "Nieuw"] and pp._read_book.cache_info().misses == 1


@pytest.mark.parametrize("title, line", [("Prijs incl. 21% btw", None), ("Prijs", "Alle prijzen inclusief 21% btw")])
def test_a_price_with_tax_is_held_without_the_tick_for_the_full_comparison_too(tab, tmp_path, title, line):
    rows = [[*H, title], *part(N, S)]
    tab.choose_file(cells(tmp_path / "l.xlsx", rows if line is None else [[line], [], *rows]))
    tab.detailed = False
    tab.view()
    held_for(tab, "btw")


# --- the row of the titles when no title of a price is known ---

@pytest.mark.parametrize("above, titles, row", [
    ([["Geldig vanaf 01-01-2027"]], ["Artikelnummer", "Brons", "Zilver"], 2),
    ([["Kaskade BV", "", "Prijslijst"], [], ["Klant", "12345"]], ["Artikelnummer", "Omschrijving", "Brons", "Zilver"], 4),
    ([["Kaskade BV"], ["Artikelnummer", "staat links"]], ["Artikelnummer", "Brons", "Zilver"], 3),            # a line that names the code is no row of titles
    ([["Kaskade BV"]], ["Kenmerk", "Brons", "Zilver"], None),                                                 # no title of a code: the buyer names the row
    ([], ["Artikelnummer", "Brons", "Zilver"], None)])                                                        # the first row: nothing to name
def test_the_row_of_the_titles_is_found_by_the_code_alone(tmp_path, above, titles, row):
    rows = [[f"KM-{i:04d}", *(["Slang"] if "Omschrijving" in titles else []), 10.5 + i, 9.5 + i] for i in range(1, 6)]
    path = cells(tmp_path / "l.xlsx", [*above, titles, *rows])
    assert pp.guess_header_row(path) == row
