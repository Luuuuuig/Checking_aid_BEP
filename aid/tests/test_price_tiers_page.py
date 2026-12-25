"""The question "which price applies to you" on the tab "Prijslijst" (aid/review/page.py, _pricelist_tab; aid/review/price_tiers.py): shown only for a
list with more than one price, answered with one click, and no price offered before the answer. The handlers run here in the order in which the
browser fires them. Made-up lists only: no real supplier, article or price."""
from pathlib import Path

import pytest
from openpyxl import Workbook

from aid import pricelist as pl
from aid.review.i18n import STRINGS
from aid.tests.test_pdf_columns import printed
from aid.tests.test_price_lists_real import Form, cells, pdf_list
from aid.tests.test_price_tiers import LEVELS, N, PAID, book, money, paper
from aid.tests.test_pricelist_page import CARRIED_OUT, PRICELIST_SHOWN, called, filed, handler, inside, pricelist_page, pricelist_tab

ASKED = "Deze lijst heeft 4 prijskolommen. Welke geldt voor u?"
OFFERS = ["Prijs: 28,7% hoger dan in Exact", "Brons: 14,4% hoger dan in Exact", "Zilver: 3,0% hoger dan in Exact (ligt het dichtst bij)",
          "Goud: 7,3% lager dan in Exact"]


class Tab(Form):
    """The tab with the two questions, and the steps chained after each press."""

    def __init__(self, page, d, clock, path: Path, supplier: str = "S01", language: str = "nl"):
        super().__init__(page, path)
        self.d, self.clock, self.supplier, self.language, self.viewed, self.table = d, clock, supplier, language, None, None
        self.questions = {"tier": {}, "quantity": {}}
        self.detailed = True                     # the tick for the full comparison

    def columns(self) -> list:
        return [self.values[name] for name in self.COLUMNS]

    def asked(self, name: str) -> dict:
        """The question as the browser shows it: its label, the texts of its choices and the one chosen; {} while it is not there."""
        return self.questions[name] if self.questions[name].get("visible") else {}

    def ask(self, handler_name: str) -> None:
        out = self.run(handler_name, self.path, self.supplier, self.language, *self.columns(), *self.extras())
        for name, update in zip(("tier", "quantity"), out, strict=True):
            self.questions[name] = {**self.questions[name], **update}

    def choose_file(self, path: Path | None = None) -> None:
        self.path = str(path or self.path)
        out = self.run("pricelist_file_chosen", self.path, self.supplier, self.language, True)
        self.take(self.COLUMNS, out[:5])
        self.note = out[6]
        self.take((*self.OFFERED, "at_qty", "fixed", "day"), self.run("pricelist_list_options", self.path, self.supplier, self.language, True))
        self.ask("pricelist_tiers_shown")

    def view(self) -> dict:
        shown = called(self.page, "pricelist_shown", PRICELIST_SHOWN, self.path, self.supplier, *self.columns(), self.language, self.detailed, *self.extras())
        self.note, self.viewed, self.table = shown["note"], shown["viewed"], shown["table"]
        self.ask("pricelist_tiers_viewed")
        return shown

    def answer(self, title: str) -> None:
        self.take(("price", "discount", "kept"), self.run("pricelist_tier_chosen", title, self.path, self.language))
        self.take(("list_from", "list_to", "put"), self.run("pricelist_days_offered", self.path, self.values["price"], *self.more()))
        self.view()

    def answer_quantity(self, asked: str) -> None:
        self.take(("qty", "at_qty", "kept"), self.run("pricelist_quantity_chosen", asked, self.path, self.supplier, *self.columns(), *self.extras()))
        self.view()

    def carry_out(self, picks: list) -> str:
        self.clock.later(1)
        done = called(self.page, "pricelist_carried_out", CARRIED_OUT, self.path, self.supplier, *self.columns(), self.viewed, self.language, picks,
                      [], True, *self.extras())
        return done["note"]

    def texts(self, name: str) -> list[str]:
        return [text for text, _ in self.asked(name).get("choices", [])]


@pytest.fixture
def tab(tmp_path, madeup_out):
    page, d, clock = pricelist_page(tmp_path, madeup_out)
    filed(page, tmp_path, "S01", rows=[[f"KM-{i:04d}", "Lager", f"{PAID[i]},00"] for i in N])
    clock.later(1)
    return Tab(page, d, clock, tmp_path / "none.xlsx")


# --- the question of the columns ---

def test_a_sheet_with_levels_asks_as_soon_as_it_is_chosen(tab, tmp_path):
    tab.choose_file(book(tmp_path / "l.xlsx", LEVELS))
    question = tab.asked("tier")
    assert (question["label"], tab.texts("tier"), question["value"]) == (ASKED, OFFERS, None)
    assert tab.values["price"] == "" and tab.asked("quantity") == {}
    field = tab.run("pricelist_file_chosen", tab.path, "S01", "nl", True)[1]
    assert field["choices"][0] == ("(kies welke voor u geldt)", "") and field["value"] == ""


def test_nothing_is_offered_before_the_answer_and_one_click_compares(tab, tmp_path):
    tab.choose_file(book(tmp_path / "l.xlsx", LEVELS))
    tab.view()
    assert tab.viewed is None and tab.table["data"] == []
    assert tab.note == "**Kies eerst welke prijskolom voor u geldt.** De vraag staat bij stap 3. Tot dan biedt de assistent geen prijs aan."
    tab.answer("Zilver")
    assert tab.values["price"] == "Zilver" and tab.viewed["eligible"]["KM-0002"][1] == f"{money(2, 1.03):.2f}" and len(tab.viewed["eligible"]) == 12
    assert tab.asked("tier")["value"] == "Zilver"                                      # the question stays, to choose another


@pytest.mark.parametrize("extra", [(), (("Brutoprijs", 1.6),), (("Gewicht", lambda i: i * 1.5),)])
def test_a_sheet_with_one_price_asks_nothing_and_is_filled_as_before(tab, tmp_path, extra):
    tab.choose_file(book(tmp_path / "l.xlsx", {"Nettoprijs": 1.03}, extra))
    assert tab.asked("tier") == tab.asked("quantity") == {} and tab.values["price"] == "Nettoprijs"
    tab.view()
    assert len(tab.viewed["eligible"]) == 12 and tab.asked("tier") == {}


def test_a_pdf_asks_after_view_and_is_compared_at_the_level_chosen(tab, tmp_path):
    tab.choose_file(paper(tmp_path / "l.pdf", LEVELS))
    assert tab.asked("tier") == {} and tab.note == ""             # "Bekijken" is the one press there, and needs no sentence
    tab.view()
    assert tab.viewed is None and "Kies eerst welke prijskolom voor u geldt" in tab.note
    assert (tab.asked("tier")["label"], tab.texts("tier")) == (ASKED, OFFERS)
    tab.answer("Goud")
    assert tab.viewed["eligible"]["KM-0002"][1] == f"{money(2, 1.03 * .9):.2f}" and tab.asked("tier")["value"] == "Goud"


def test_a_column_without_a_title_is_named_under_the_question(tab, tmp_path):
    tab.choose_file(printed(tmp_path / "l.pdf", {"Prijs": 1.3, " ": 1.1, "Zilver": 1.03}, 75))
    tab.view()
    assert "1 kolom met getallen heeft geen titel" in tab.asked("tier")["info"] and len(tab.texts("tier")) == 2
    tab.choose_file(printed(tmp_path / "m.pdf", {"Prijs": 1.3, "Zilver": 1.03}, 75))
    tab.view()
    assert "geen titel" not in tab.asked("tier")["info"]


def test_a_pdf_with_one_price_asks_nothing(tab, tmp_path):
    tab.choose_file(paper(tmp_path / "l.pdf", {"Prijs": 1.03}))
    tab.view()
    assert len(tab.viewed["eligible"]) == 12 and tab.asked("tier") == tab.asked("quantity") == {}


def test_the_next_list_of_the_supplier_shows_the_last_answer_and_asks_again(tab, tmp_path):
    for first, second, article in (("a.xlsx", "b.xlsx", "KM-0002"), ("a.pdf", "b.pdf", "KM-0003")):
        make = book if first.endswith("xlsx") else paper
        tab.choose_file(make(tmp_path / first, LEVELS))
        tab.view()
        tab.answer("Zilver")
        assert tab.carry_out([article]) == "1 prijswijziging staat op de lijst In Exact invoeren."
        assert pl.kept_columns(tab.d.settings.cases_root)["S01"]["price"] == "Zilver"
        tab.choose_file(make(tmp_path / second, {name: k * 1.02 for name, k in LEVELS.items()}))
        tab.view()
        assert tab.viewed is None and tab.asked("tier")["value"] is None
        assert tab.texts("tier")[2] == "Zilver: 5,1% hoger dan in Exact (ligt het dichtst bij, vorige keer)" and "vorige keer" not in tab.texts("tier")[3]


def test_a_supplier_known_from_a_pdf_has_the_other_columns_of_a_sheet_filled(tab, tmp_path):
    pl.keep_columns(tab.d.settings.cases_root, "S01", {"price": "Zilver"})
    tab.choose_file(book(tmp_path / "l.xlsx", LEVELS))
    assert tab.values["code"] == "Artikelnummer"


def test_the_column_chosen_in_the_field_answers_the_question_too(tab, tmp_path):
    tab.choose_file(book(tmp_path / "l.xlsx", LEVELS))
    tab.values["price"] = "Brons"
    tab.ask("pricelist_tiers_shown")
    assert tab.asked("tier")["value"] == "Brons"
    tab.view()
    assert len(tab.viewed["eligible"]) == 12


def test_another_list_or_supplier_asks_afresh(tab, tmp_path):
    tab.choose_file(paper(tmp_path / "l.pdf", LEVELS))
    tab.view()
    tab.answer("Goud")
    tab.choose_file(paper(tmp_path / "m.pdf", {"Prijs": 1.03}))
    assert tab.values["price"] == "" and tab.asked("tier") == {}
    tab.view()
    assert len(tab.viewed["eligible"]) == 12


def test_the_question_is_in_the_language_of_the_page(tab, tmp_path):
    tab.language = "en"
    tab.choose_file(book(tmp_path / "l.xlsx", LEVELS))
    assert tab.asked("tier")["label"] == "This list has 4 price columns. Which one applies to you?"
    assert tab.texts("tier")[2:] == ["Zilver: 3.0% higher than in Exact (the nearest)", "Goud: 7.3% lower than in Exact"]
    tab.view()
    assert tab.note.startswith("**First choose the price column that applies to you.**")


def test_a_column_equal_to_exact_and_one_without_a_known_article_say_so(tab, tmp_path):
    tab.choose_file(book(tmp_path / "l.xlsx", {"Prijs A": 1, "Prijs B": 1.1}))
    assert tab.texts("tier") == ["Prijs A: gelijk aan Exact (ligt het dichtst bij)", "Prijs B: 10,0% hoger dan in Exact"]
    rows = [[f"ZZ-{i}", 10 + i, 12 + i] for i in range(1, 9)]
    tab.choose_file(cells(tmp_path / "z.xlsx", [["Artikelnummer", "Prijs A", "Prijs B"], *rows]))
    assert tab.texts("tier") == ["Prijs A: geen artikel van deze lijst staat in Exact", "Prijs B: geen artikel van deze lijst staat in Exact"]


def test_a_list_that_cannot_be_read_asks_nothing(tab, tmp_path):
    path = tmp_path / "broken.xlsx"
    path.write_bytes(b"no workbook")
    tab.choose_file(path)
    assert tab.asked("tier") == {}
    tab.view()
    assert tab.viewed is None and tab.note


def point_out(tab, title: str) -> None:
    """The buyer chooses the column of the item code in its field, with the steps that the browser fires after it."""
    tab.values["code"] = title
    tab.take(("price",), [handler(tab.page, "pricelist_code_pointed")(tab.path, tab.supplier, tab.language, *tab.columns(), *tab.extras())])
    tab.ask("pricelist_tiers_shown")


@pytest.mark.parametrize("titles", [("Artikelnummer", "Referentie"), ("Art. nr. van ons", "Omschrijving")])
def test_a_price_filled_in_before_the_item_code_was_known_is_no_answer(tab, tmp_path, titles):
    """Two titles that can be the item code, or none: the price columns are found once the buyer points out the code, and then the question is new."""
    rows = [[f"KM-{i:04d}", f"R{i}00", *(money(i, k) for k in LEVELS.values())] for i in N]
    tab.choose_file(cells(tmp_path / "l.xlsx", [[*titles, *LEVELS], *rows]))
    point_out(tab, titles[0])
    assert tab.values["price"] == "" and tab.texts("tier") == OFFERS and tab.asked("tier")["value"] is None
    tab.view()
    assert tab.viewed is None
    tab.answer("Zilver")
    assert tab.viewed["eligible"]["KM-0002"][1] == f"{money(2, 1.03):.2f}"


def test_an_item_code_pointed_out_leaves_the_one_price_as_it_is(tab, tmp_path):
    rows = [[f"KM-{i:04d}", f"R{i}00", money(i, 1.03)] for i in N]
    tab.choose_file(cells(tmp_path / "l.xlsx", [["Artikelnummer", "Referentie", "Prijs"], *rows]))
    point_out(tab, "Artikelnummer")
    assert tab.values["price"] == "Prijs" and tab.asked("tier") == {}
    tab.view()
    assert len(tab.viewed["eligible"]) == 12


@pytest.mark.parametrize("titles, only", [(("Oude prijs", "Nieuwe prijs"), "Nieuwe prijs"), (("Preis alt", "Preis neu"), "Preis neu"),
                                          (("Catalogusprijs", "Uw prijs"), "Uw prijs"), (("Prijs incl. BTW", "Prijs excl. BTW"), "Prijs excl. BTW")])
def test_the_one_column_that_can_be_the_price_is_filled_in_under_any_title(tab, tmp_path, titles, only):
    tab.choose_file(book(tmp_path / "l.xlsx", {titles[0]: 1.3, titles[1]: 1.03}))
    assert tab.asked("tier") == {} and tab.values["price"] == only
    tab.view()
    assert tab.viewed["eligible"]["KM-0002"][1] == f"{money(2, 1.03):.2f}" and len(tab.viewed["eligible"]) == 12


def test_a_title_that_stands_twice_asks_and_is_refused_when_it_is_chosen(tab, tmp_path):
    rows = [[f"KM-{i:04d}", money(i, 1.3), money(i, 1.1), money(i, 1.03)] for i in N]
    tab.choose_file(cells(tmp_path / "l.xlsx", [["Artikelnummer", "Prijs", "Zilver", "Zilver"], *rows]))
    assert len(tab.texts("tier")) == 2 and tab.values["price"] == ""
    tab.view()
    assert tab.viewed is None
    tab.answer("Zilver")
    assert tab.viewed is None and "Zilver" in tab.note and "twee" in tab.note
    tab.answer("Prijs")
    assert float(tab.viewed["eligible"]["KM-0002"][1]) == float(money(2, 1.3))


# --- the question of the quantities ---

def steps(folder: Path, name: str, factors=((1, 1.1), (10, 1.03), (100, .93)), more: dict | None = None) -> Path:
    titles = {"Prijs": 1.0} if more is None else more
    rows = [[f"KM-{i:04d}", n, *(money(i, k * f) for f in titles.values())] for i in N for n, k in factors]
    return cells(folder / name, [["Artikelnummer", "Vanaf aantal", *titles], *rows])


def test_a_list_with_a_row_for_each_quantity_asks_for_the_quantity(tab, tmp_path):
    tab.choose_file(steps(tmp_path, "l.xlsx"))
    question = tab.asked("quantity")
    assert question["label"] == "Deze lijst heeft prijzen per aantal. Welke afname geldt voor u?" and tab.asked("tier") == {}
    assert tab.texts("quantity") == ["Vanaf 1: 10,0% hoger dan in Exact", "Vanaf 10: 3,0% hoger dan in Exact (ligt het dichtst bij)",
                                     "Vanaf 100: 7,0% lager dan in Exact"]
    tab.view()
    assert tab.viewed is None and tab.note.startswith("**Kies eerst welke afname voor u geldt.**")
    tab.answer_quantity("10")
    assert (tab.values["qty"], tab.values["at_qty"]) == ("Vanaf aantal", "10")
    assert tab.viewed["eligible"]["KM-0002"][1] == f"{money(2, 1.03):.2f}" and len(tab.viewed["eligible"]) == 12
    assert tab.asked("quantity")["value"] == "10" and "Vergeleken kolom: **Prijs**. De prijs bij een afname van **10**." in tab.note


def test_the_quantity_is_remembered_beside_the_column(tab, tmp_path):
    tab.choose_file(steps(tmp_path, "l.xlsx"))
    tab.answer_quantity("100")
    tab.carry_out(["KM-0002"])
    tab.choose_file(steps(tmp_path, "m.xlsx"))
    assert tab.texts("quantity")[2].endswith("lager dan in Exact (vorige keer)") and tab.asked("quantity")["value"] is None


def test_a_list_with_levels_and_quantities_asks_the_one_after_the_other(tab, tmp_path):
    tab.choose_file(steps(tmp_path, "l.xlsx", more={"Brons": 1.1, "Zilver": 1.0}))
    assert len(tab.texts("tier")) == 2 and tab.asked("quantity") == {}
    tab.answer("Zilver")
    assert tab.viewed is None and tab.note.startswith("**Kies eerst welke afname voor u geldt.**") and len(tab.texts("quantity")) == 3
    tab.answer_quantity("10")
    assert tab.viewed["eligible"]["KM-0002"][1] == f"{money(2, 1.03):.2f}"


def test_a_quantity_typed_by_the_buyer_answers_the_question(tab, tmp_path):
    tab.choose_file(steps(tmp_path, "l.xlsx"))
    tab.values.update(qty="Vanaf aantal", at_qty="50")
    tab.view()
    assert tab.viewed["eligible"]["KM-0002"][1] == f"{money(2, 1.03):.2f}" and tab.asked("quantity")["value"] is None


def by_quantity(path: Path, rows: list) -> Path:
    return pdf_list(path, ["Artikelnummer", "Aantal", "Nettoprijs"], [[f"KM-{i:04d}", str(q), f"{money(i, k):.2f}"] for i, q, k in rows], xs=(50, 200, 320))


def test_the_column_of_the_quantities_of_the_last_list_does_not_count_for_the_next(tab, tmp_path):
    """The field of the column stands under "Meer keuzes" and is hidden for a PDF: left as it was, two articles would lose their second price unseen."""
    tab.choose_file(by_quantity(tmp_path / "a.pdf", [(i, q, k) for i in N for q, k in ((1, 1.2), (10, 1.03))]))
    tab.view()
    tab.answer_quantity("10")
    assert tab.values["qty"] == "Aantal" and len(tab.viewed["eligible"]) == 12
    tab.choose_file(by_quantity(tmp_path / "b.pdf", [(i, q, k) for i in N for q, k in (((1, 1.25), (50, 1.03)) if i in (3, 4) else ((1, 1.03),))]))
    assert (tab.values["qty"], tab.values["at_qty"], tab.values["disc"]) == ("", "", "")
    tab.view()
    assert not {"KM-0003", "KM-0004"} & set((tab.viewed or {"eligible": {}})["eligible"])


@pytest.mark.parametrize("kept", [False, True])
def test_a_refused_list_is_compared_the_same_whether_the_last_columns_stay_or_go(tab, tmp_path, kept):
    """A list that is refused empties the columns of the quantity and of the discount, so that "Meer keuzes" counts none that the list
    does not have. That changes what is seen only: with the columns of the last list left in the fields (kept, as before) the same
    list is refused in the same words, and its way out, a sheet or a row of titles, gives the same prices, choices and note."""
    titles = ["Artikelnummer", "Vanaf aantal", "Nettoprijs", "Korting %"]
    rows = [[f"KM-{i:04d}", 1, money(i, 1.03), 5] for i in N]
    choices = {"qty": "Vanaf aantal", "at_qty": "10", "disc": "Korting %"}

    def refused(path: Path) -> dict:
        tab.choose_file(cells(tmp_path / "last.xlsx", [titles, *rows]))
        tab.values |= choices
        tab.choose_file(path)
        assert (tab.values["qty"], tab.values["disc"], tab.values["at_qty"]) == ("", "", "")
        if kept:
            tab.values |= {"qty": choices["qty"], "disc": choices["disc"]}
        return tab.view()

    def state(shown: dict) -> tuple:
        return shown["note"], shown["table"]["data"], tab.viewed and (tab.viewed["eligible"], tab.viewed["cols"]), {**tab.values}

    made = Workbook()
    for sheet in (made.active, made.create_sheet("Oud")):
        for row in [titles, *rows]:
            sheet.append(row)
    made.active.title = "Prijzen"
    made.save(tmp_path / "sheets.xlsx")
    first = refused(tmp_path / "sheets.xlsx")
    assert tab.viewed is None and "meer dan één werkblad" in first["note"] and state(first)[1] == []
    tab.choose_sheet("Prijzen")
    assert (tab.values["qty"], tab.values["disc"]) == ("", "")
    opened = tab.view()
    assert len(opened["table"]["data"]) == 12 and tab.viewed["cols"]["price"] == "Nettoprijs"
    apart = state(opened)
    tab.choose_file(tmp_path / "sheets.xlsx")
    tab.choose_sheet("Prijzen")
    assert state(tab.view()) == apart                                     # as when no list was there before it

    none = refused(cells(tmp_path / "words.xlsx", [["Een lijst zonder kolommen"], ["Bel ons voor de prijzen"]]))
    assert tab.viewed is None and state(none)[1] == [] and none["note"] == tab.note != ""


def test_an_article_with_one_row_keeps_its_price_at_any_quantity(tab, tmp_path):
    """Its one price is the only one that the list gives, also where the row says "vanaf 25"."""
    rows = [[f"KM-{i:04d}", q, money(i, k)] for i in N for q, k in (((1, 1.2), (10, 1.03)) if i > 3 else ((25, 1.05),))]
    tab.choose_file(cells(tmp_path / "l.xlsx", [["Artikelnummer", "Vanaf aantal", "Prijs"], *rows]))
    tab.answer_quantity("10")
    got = {code: float(row[1]) for code, row in tab.viewed["eligible"].items()}
    assert got["KM-0002"] == float(money(2, 1.05)) and got["KM-0005"] == float(money(5, 1.03)) and len(got) == 12


def test_quantities_written_as_ranges_are_asked_and_compared(tab, tmp_path):
    rows = [[f"KM-{i:04d}", q, money(i, k)] for i in N for q, k in (("1-9", 1.2), ("10-99", 1.03), ("100+", .95))]
    tab.choose_file(cells(tmp_path / "l.xlsx", [["Artikelnummer", "Aantal", "Prijs"], *rows]))
    assert [text.split(":")[0] for text in tab.texts("quantity")] == ["Vanaf 1", "Vanaf 10", "Vanaf 100"]
    tab.answer_quantity("10")
    assert tab.viewed["eligible"]["KM-0002"][1] == f"{money(2, 1.03):.2f}"


def test_a_quantity_that_cannot_be_read_holds_its_article(tab, tmp_path):
    rows = [[f"KM-{i:04d}", "zie blad 2" if (i, q) == (5, 10) else q, money(i, k)] for i in N for q, k in ((1, 1.2), (10, 1.03))]
    tab.choose_file(cells(tmp_path / "l.xlsx", [["Artikelnummer", "Aantal", "Prijs"], *rows]))
    tab.answer_quantity("10")
    assert set(tab.viewed["eligible"]) == {f"KM-{i:04d}" for i in N if i != 5}


# --- what the buyer typed, a late answer, and lists on paper ---

@pytest.mark.parametrize("make, name", [(book, "l.xlsx"), (paper, "l.pdf")])
@pytest.mark.parametrize("field, day", [("list_from", "01-01-2027"), ("list_to", "31-10-2026")])
def test_a_day_typed_by_the_buyer_stays_when_the_question_is_answered(tab, tmp_path, make, name, field, day):
    """Wiped, the prices of next year would be offered as if they held today, and no sentence would say so."""
    tab.choose_file(make(tmp_path / name, LEVELS))
    tab.values[field] = day
    for title in ("Zilver", "Brons"):
        tab.answer(title)
        assert tab.values[field] == day and not tab.viewed["eligible"], title


def test_a_day_in_the_title_follows_the_answer_and_goes_with_it(tab, tmp_path):
    """The field shows what the list says of the column chosen: filled by one title and emptied by the next, but never over what was typed."""
    tab.choose_file(book(tmp_path / "l.xlsx", {"Prijs per 01-01-2027": 1.05, "Prijs nu": 1.02, "Prijs per 01-02-2027": 1.07}))
    tab.answer("Prijs per 01-01-2027")
    assert tab.values["list_from"] == "01-01-2027" and not tab.viewed["eligible"]
    tab.answer("Prijs per 01-02-2027")
    assert tab.values["list_from"] == "01-02-2027"
    tab.answer("Prijs nu")
    assert tab.values["list_from"] == "" and len(tab.viewed["eligible"]) == 12
    tab.values["list_from"] = "15-01-2027"
    tab.answer("Prijs per 01-01-2027")
    assert tab.values["list_from"] == "15-01-2027"


def test_the_day_of_another_sheet_goes_with_that_sheet_and_a_typed_day_does_not(tab, tmp_path):
    rows = [["Artikelnummer", "Prijs"], *([f"KM-{i:04d}", money(i, 1.03)] for i in N)]
    workbook = Workbook()
    for name, day in (("Januari", "01-01-2027"), ("Maart", "01-03-2027")):
        sheet = workbook.create_sheet(name)
        for row in ([f"Prijslijst geldig vanaf {day}"], [], *rows):
            sheet.append(row)
    workbook.remove(workbook.active)
    workbook.save(tmp_path / "l.xlsx")
    tab.choose_file(tmp_path / "l.xlsx")
    for name, day in (("Januari", "01-01-2027"), ("Maart", "01-03-2027"), ("Januari", "01-01-2027")):
        tab.choose_sheet(name)
        assert tab.values["list_from"] == day
    tab.values["list_from"] = "15-01-2027"
    tab.choose_sheet("Maart")
    assert tab.values["list_from"] == "15-01-2027"


def test_a_day_above_the_table_that_the_buyer_emptied_stays_empty(tab, tmp_path):
    rows = [["Prijslijst geldig vanaf 01-01-2027"], [], ["Artikelnummer", *LEVELS], *([f"KM-{i:04d}", *(money(i, k) for k in LEVELS.values())] for i in N)]
    tab.choose_file(cells(tmp_path / "l.xlsx", rows))
    assert tab.values["list_from"] == "01-01-2027"
    tab.values["list_from"] = ""
    tab.answer("Zilver")
    assert tab.values["list_from"] == ""


def test_a_typed_day_stays_when_the_supplier_is_chosen_after_it(tab, tmp_path):
    tab.choose_file(book(tmp_path / "l.xlsx", LEVELS))
    tab.values["list_from"] = "01-01-2027"
    tab.take(tab.OFFERED, tab.run("pricelist_options_offered", tab.path, "S01", "nl", True, *tab.more()))
    assert tab.values["list_from"] == "01-01-2027"


@pytest.mark.parametrize("typed, factor", [("1.000", .9), ("2.500", .9), ("1000", .9), ("1 000", .9), ("100 st", 1.03), ("999", 1.03), ("2,5", 1.2)])
def test_a_quantity_with_a_mark_for_the_thousands_is_that_quantity(tab, tmp_path, typed, factor):
    tab.choose_file(steps(tmp_path, "l.xlsx", ((1, 1.2), (100, 1.03), (1000, .9))))
    tab.values.update(qty="Vanaf aantal", at_qty=typed)
    tab.view()
    assert float(tab.viewed["eligible"]["KM-0002"][1]) == float(money(2, factor))


@pytest.mark.parametrize("typed", ["honderd", "?", "-"])
def test_a_quantity_that_is_no_number_is_refused_with_a_sentence(tab, tmp_path, typed):
    tab.choose_file(steps(tmp_path, "l.xlsx"))
    tab.values.update(qty="Vanaf aantal", at_qty=typed)
    tab.view()
    assert tab.viewed is None and tab.note == "**Het aantal is geen getal.** Vul bij Prijs bij afname van een aantal in, zoals 100."
    assert tab.asked("quantity") and tab.asked("quantity")["value"] is None  # the question stays: one of its answers is a number


def waiting_list(tab, path: Path, **changes) -> dict:
    """The list remembered with "Onthoud deze lijst" after an answer, and what opening it again gives for its fields."""
    tab.choose_file(path)
    tab.answer("Prijs")
    out = handler(tab.page, "pricelist_remembered")(tab.path, tab.supplier, {"start": "2026-12-01"}, "nl", *tab.columns(), True, *tab.extras(), None)
    assert "onthou" in out.lower() or "bewaar" in out.lower(), out
    tab.clock.later(60 * 24 * 60)
    _, _, choices = handler(tab.page, "pricelist_reopened")(tab.supplier)
    return choices


def test_a_list_remembered_before_there_was_a_question_opens_with_the_question(tab, tmp_path):
    """The version before filled in "Prijs" by itself, and nobody chose it. Such a list has no mark that the buyer was asked."""
    choices = waiting_list(tab, book(tmp_path / "l.xlsx", LEVELS))
    assert choices["price"] == "Prijs"
    now = tab.run("pricelist_restored", tab.path, choices, "S01")
    assert now[1]["value"] == "Prijs"
    before = {key: value for key, value in choices.items() if key != "_asked"}
    old = tab.run("pricelist_restored", tab.path, before, "S01")
    assert old[0]["value"] == "Artikelnummer" and old[1]["value"] == ""


def test_a_list_with_one_price_remembered_by_the_version_before_keeps_its_column(tab, tmp_path):
    path = book(tmp_path / "l.xlsx", {"Prijs": 1.03})
    old = tab.run("pricelist_restored", str(path), {"_file": "l.xlsx", "item_code": "Artikelnummer", "price": "Prijs"}, "S01")
    assert old[1]["value"] == "Prijs"


def test_the_remembered_answer_is_put_back_after_the_steps_of_the_list_and_of_the_supplier(tab, tmp_path):
    """Opening the list that waits sets the list and the supplier, and each starts its own steps, which fill the fields afresh. Whichever ends last,
    the remembered answer stands there: both end with putting it back. Another supplier, or another list, gets none of it."""
    choices = waiting_list(tab, book(tmp_path / "l.xlsx", LEVELS))
    assert tab.run("pricelist_restored", tab.path, choices, "S01")[1]["value"] == "Prijs"
    assert tab.run("pricelist_restored", tab.path, choices, "S01")[-1] == choices                    # kept for the other chain
    for path, supplier in ((tab.path, "S02"), (str(book(tmp_path / "other.xlsx", LEVELS)), "S01")):
        assert all("value" not in one for one in tab.run("pricelist_restored", path, choices, supplier)[:5])
    by_id = {block.elem_id: block for block in inside(pricelist_tab(tab.page)) if getattr(block, "elem_id", None)}
    for start in ("pricelist-list", "pricelist-supplier"):
        ends = []
        for press in [f for f in tab.page.fns.values() if (by_id[start]._id, "change") in f.targets]:
            chain, last = [], press
            while following := [f for f in tab.page.fns.values() if f.trigger_after == last._id and f.fn]:       # what only tells the script aside
                last = following[0]
                chain.append(getattr(last.fn, "__name__", ""))
            ends.append(chain[-2:])
        assert ["pricelist_restored", "pricelist_tiers_shown"] in ends, (start, ends)


def test_the_other_choices_of_a_remembered_list_are_put_back_as_often_as_the_steps_run(tab, tmp_path):
    """The fixed discount, the quantity, the day to compare on and the days of the list are choices about the prices too: a list compared
    without them would offer wrong ones. The steps of the list and those of the supplier each empty the fields first, and both put them back."""
    tab.choose_file(book(tmp_path / "l.xlsx", LEVELS))
    tab.answer("Prijs")
    kept = {"fixed": "5", "at_qty": "10", "day": "01-02-2027", "list_from": "01-01-2027", "list_to": "31-12-2027"}
    tab.values.update(kept)
    handler(tab.page, "pricelist_remembered")(tab.path, tab.supplier, {"start": "2026-12-01"}, "nl", *tab.columns(), True, *tab.extras(), None)
    tab.clock.later(60 * 24 * 60)
    _, _, choices = handler(tab.page, "pricelist_reopened")(tab.supplier)
    for _ in ("the steps of the list", "those of the supplier"):
        tab.run("pricelist_list_options", tab.path, tab.supplier, tab.language, True)
        back = tab.run("pricelist_restored", tab.path, choices, "S01")
        assert {one.get("value") for one in back[:-2]} >= set(kept.values()) and back[-1] == choices


def test_the_last_press_or_answer_is_the_one_that_is_compared(tab):
    """While a comparison runs, a second answer must not be dropped: the prices of the first would stand under the second."""
    shown = [f for f in tab.page.fns.values() if getattr(f.fn, "__name__", "") == "pricelist_shown"]
    assert len(shown) == 4 and all(f.trigger_mode == "always_last" for f in shown)
    after = {getattr(f.fn, "__name__", "") for f in tab.page.fns.values() if f.trigger_after in {one._id for one in shown}}
    assert "pricelist_still" in after


@pytest.mark.parametrize("titles, asks", [
    (("Prijs vorig jaar", "Prijs"), False), (("Winkelprijs", "Prijs"), False), (("Buitendiam.", "Prijs"), False), (("Kostprijs vervoer", "Prijs"), False),
    (("Prijs", "Transportkosten"), False), (("Prijs incl. vervoer", "Prijs excl. vervoer"), True), (("Prijs 2025", "Prijs 2026"), True)])
def test_a_column_beside_the_price_that_is_no_price_for_the_buyer_raises_no_question(tab, tmp_path, titles, asks):
    tab.choose_file(book(tmp_path / "l.xlsx", {titles[0]: 1.0, titles[1]: 1.04}))
    assert bool(tab.asked("tier")) is asks and (asks or tab.values["price"] == "Prijs")


def test_the_column_of_an_earlier_year_is_not_marked_as_the_nearest(tab, tmp_path):
    """Exact holds the prices of last year, so the column of last year always lies nearest and is never the one to choose."""
    tab.choose_file(book(tmp_path / "l.xlsx", {"Prijs 2025": 1.0, "Prijs 2026": 1.04}))
    assert tab.texts("tier") == ["Prijs 2025: gelijk aan Exact", "Prijs 2026: 4,0% hoger dan in Exact (ligt het dichtst bij)"]


def test_a_column_of_which_most_prices_are_those_of_exact_says_how_many(tab, tmp_path):
    tab.choose_file(book(tmp_path / "l.xlsx", {"Prijs": 1.4, "Zilver": lambda i: PAID[i] * (1.2 if i > 7 else 1)}))
    assert tab.texts("tier")[1] == "Zilver: 7 van 12 prijzen gelijk aan Exact (ligt het dichtst bij)"


def test_a_column_that_is_empty_for_the_articles_of_exact_says_so(tab, tmp_path):
    rows = [[f"KM-{i:04d}", money(i, 1.3), None] for i in N] + [[f"NW-{i:04d}", money(i, 1.3), money(i, .9)] for i in N]
    tab.choose_file(cells(tmp_path / "l.xlsx", [["Artikelnummer", "Prijs", "Goud"], *rows]))
    assert tab.texts("tier")[1] == "Goud: leeg bij de artikelen die in Exact staan"


def test_the_field_of_the_price_asks_in_the_other_language_too(tab, tmp_path):
    tab.choose_file(book(tmp_path / "l.xlsx", LEVELS))
    price = tab.run("pricelist_relabel", "en", "S01", tab.path)[11]
    assert price["choices"][0] == ("(choose which applies to you)", "")
    tab.choose_file(book(tmp_path / "m.xlsx", {"Prijs": 1.03}))
    assert tab.run("pricelist_relabel", "en", "S01", tab.path)[11]["choices"][0] == ("(none)", "")


def test_the_question_of_the_quantity_follows_the_field_when_the_buyer_leaves_it(tab):
    by_id = {block.elem_id: block for block in inside(pricelist_tab(tab.page)) if getattr(block, "elem_id", None)}
    asked = [f for f in tab.page.fns.values() if getattr(f.fn, "__name__", "") == "pricelist_tiers_shown" and (by_id["pricelist-at-qty"]._id, "blur") in f.targets]
    assert len(asked) == 1


# --- a remembered list, the layout and the texts ---

def test_a_remembered_pdf_comes_back_with_its_level(tab, tmp_path):
    path = paper(tmp_path / "l.pdf", LEVELS)
    restored = tab.run("pricelist_restored", str(path), {"_file": "l.pdf", "price": "Goud", "detailed": True, "_asked": True}, "S01")
    assert restored[1]["value"] == "Goud" and ("Goud", "Goud") in restored[1]["choices"]


def test_the_questions_stand_above_the_table_and_answering_compares(tab):
    by_id = {block.elem_id: block for block in inside(pricelist_tab(tab.page)) if getattr(block, "elem_id", None)}
    step = [child.elem_id for child in inside(by_id["pricelist-step-3"]) if getattr(child, "elem_id", None)]
    assert step.index("pricelist-tier-choice") < step.index("pricelist-quantity-choice") < step.index("pricelist-table")
    assert not by_id["pricelist-tier-choice"].visible and not by_id["pricelist-quantity-choice"].visible
    for name, chained in (("pricelist_tier_chosen", "pricelist-tier-choice"), ("pricelist_quantity_chosen", "pricelist-quantity-choice")):
        [press] = [f for f in tab.page.fns.values() if getattr(f.fn, "__name__", "") == name]
        assert press.targets == [(by_id[chained]._id, "input")]
        chain, last = [], press
        while following := [f for f in tab.page.fns.values() if f.trigger_after == last._id]:
            last = following[0]
            chain.append(getattr(last.fn, "__name__", ""))
        assert "pricelist_shown" in chain, chain


def test_every_text_of_the_questions_is_there_in_both_languages():
    for key in ("ask", "ask_quantity", "higher", "lower", "same", "unknown", "nearest", "last", "from", "first", "first_quantity", "help", "help_quantity", "open"):
        assert STRINGS["nl"][f"pricelist_tier:{key}"] != STRINGS["en"][f"pricelist_tier:{key}"]


def test_the_old_handler_of_the_comparison_takes_a_column_as_the_answer(tab, tmp_path):
    path = book(tmp_path / "l.xlsx", LEVELS)
    shown = handler(tab.page, "pricelist_shown")(str(path), "S01", "Artikelnummer", "Zilver", "", "", "", "nl")
    assert shown[3] is not None
