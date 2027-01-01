"""The tab "Prijslijst" with its listeners as the page binds them: what the buyer does is fired as the browser fires it, with the chains and the State behind
it, so that a step that is not bound, or bound in the wrong order, fails here. No price may be offered that does not hold, whatever is changed after
what. Made-up lists only: no real supplier, article or price."""
from datetime import datetime
from pathlib import Path

import pytest

from aid.review.i18n import STRINGS
from aid.review.page import import_gradio
from aid.tests.test_price_lists_real import cells
from aid.tests.test_price_tiers import LEVELS, N, PAID, money, paper
from aid.tests.test_pricelist_page import filed, inside, pricelist_page, pricelist_tab

LATE = STRINGS["nl"]["pricelist_view_late"]
FIELD = {"list": "pricelist-list", "supplier": "pricelist-supplier", "code": "pricelist-column-item_code", "price": "pricelist-column-price",
         "header": "pricelist-header-row", "sheet": "pricelist-sheet", "quantity": "pricelist-qty-col", "at": "pricelist-at-qty",
         "fixed": "pricelist-disc-fixed", "on": "pricelist-compare-on", "from": "pricelist-list-from", "to": "pricelist-list-to",
         "discount": "pricelist-discount-choice", "tier": "pricelist-tier-choice", "number": "pricelist-quantity-choice", "view": "pricelist-view",
         "remember": "pricelist-remember", "compare": "pricelist-compare-day", "open": "pricelist-open-waiting", "carry": "pricelist-carry-out",
         "note": "pricelist-note", "table": "pricelist-table"}


class Browser:
    """The page without a screen: an event takes the values of the fields as they stand when it is fired, and a chained step those of the moment at which the
    step before it ended. A State is kept by the server and is read when the step is carried out."""

    def __init__(self, tmp_path: Path, madeup_out: Path):
        gr = import_gradio()
        self.page, self.d, self.clock = pricelist_page(tmp_path, madeup_out)
        self.root, self.pending, self.state = tmp_path, [], gr.State
        self.ids = {block.elem_id: block._id for block in inside(pricelist_tab(self.page)) if getattr(block, "elem_id", None)}
        self.values = {number: getattr(block, "value", None) for number, block in self.page.blocks.items()}
        self.visible = {number: getattr(block, "visible", True) for number, block in self.page.blocks.items()}
        [self.view_kept] = {block._id for f in self.page.fns.values() if getattr(f.fn, "__name__", "") == "pricelist_carried_out"
                            for block in f.outputs if isinstance(block, gr.State)}
        [self.language] = [block._id for block in self.page.blocks.values() if isinstance(block, gr.Radio) and block.value == "nl"
                           and block.elem_id != "texts-language"]                            # that of the set texts is not the page's

    def __getitem__(self, name: str):
        return self.values[self.ids[FIELD[name]]]

    def shown(self, name: str) -> bool:
        return bool(self.visible[self.ids[FIELD[name]]])

    @property
    def offered(self) -> dict | None:
        """The prices the view offers for the list "In Exact invoeren"; None while there is no view."""
        view = self.values[self.view_kept]
        if not view:
            return None
        return {row[0]: float(row[2]) for row in view["plan"] if len(row) == 3} if "plan" in view else {
            code: float(row[1]) for code, row in view["eligible"].items()}

    def fire(self, number: int, event: str) -> None:
        self.pending += [(f, [self.values[block._id] for block in f.inputs]) for f in self.page.fns.values()
                         if not getattr(f, "renderable", None) and (number, event) in [tuple(target) for target in f.targets]]

    def step(self, place: int = 0) -> None:
        """One step that waits, carried out, and those that it starts put behind the others."""
        self.lands(*self.answer(place))

    def answer(self, place: int) -> tuple:
        """What the server does with a step that waits: (the step, its answers, the State that it changed). The page shows them once they land there."""
        f, taken = self.pending.pop(place)
        if f.fn is None:                                                           # a step of the page's own script
            return f, [], []
        given = f.fn(*(self.values[block._id] if isinstance(block, self.state) else value for block, value in zip(f.inputs, taken, strict=True)))
        given, changed = [given] if len(f.outputs) == 1 else given, []
        for block, output in zip(f.outputs, given, strict=True):
            kept = isinstance(output, dict) and output.get("__type__") == "update"            # gr.update(): the State stays as it is
            if isinstance(block, self.state) and not kept and self.values[block._id] != output:
                self.values[block._id] = output
                changed.append(block._id)
        return f, given, changed

    def lands(self, f, given: list, changed: list) -> None:
        for block, output in zip(f.outputs, given):
            if isinstance(block, self.state):
                continue
            if isinstance(output, dict) and output.get("__type__") == "update":
                self.visible[block._id] = output.get("visible", self.visible[block._id])
                if "value" not in output:
                    continue
                output = output["value"]
            if self.values[block._id] != output:
                self.values[block._id] = output
                self.fire(block._id, "change")
        for number in changed:
            self.fire(number, "change")
        self.pending += [(g, [self.values[block._id] for block in g.inputs]) for g in self.page.fns.values() if g.trigger_after == f._id]

    def waiting(self) -> list[str]:
        return [getattr(f.fn, "__name__", "") for f, _ in self.pending]

    def settle(self, slow: str = "", until: str = "") -> "Browser":
        """Every step that waits, in the order asked, and those that they start; the one named `slow` ends after all the others. With `until`: up to
        where that one runs."""
        for _ in range(500):
            if not self.pending or until and until in self.waiting():
                return self
            self.step(next((place for place, name in enumerate(self.waiting()) if name != slow), 0))
        raise AssertionError("the steps of the page do not end")

    def does(self, name: str | int, value, *events: str) -> "Browser":
        """The buyer gives a field a value (nothing carried out yet: settle does)."""
        number = name if isinstance(name, int) else self.ids[FIELD[name]]
        self.values[number] = str(value) if isinstance(value, Path) else value
        for event in events or ("change", "input", "blur"):
            self.fire(number, event)
        return self

    def set(self, name: str | int, value) -> "Browser":
        return self.does(name, value).settle()

    def press(self, name: str) -> "Browser":
        self.fire(self.ids[FIELD[name]], "click")
        return self.settle()


@pytest.fixture
def browser(tmp_path, madeup_out):
    found = Browser(tmp_path, madeup_out)
    for supplier, mine in (("S01", N), ("S02", ())):
        filed(found.page, tmp_path, supplier, rows=[[f"KM-{i:04d}", "Lager", f"{PAID[i]},00"] for i in mine] or [["KM-9999", "Slang", "5,00"]],
              name=f"art{supplier}.csv")
        found.clock.later(1)
    return found.set("supplier", "S01")


def rows(titles: dict, line: str = "") -> list:
    return [*([[line]] if line else []), ["Artikelnummer", *titles], *([f"KM-{i:04d}", *(money(i, k) for k in titles.values())] for i in N)]


def workbook(path: Path, pages: dict) -> Path:
    from openpyxl import Workbook

    made = Workbook()
    made.remove(made.active)
    for name, lines in pages.items():
        sheet = made.create_sheet(name)
        for line in lines:
            sheet.append(line)
    made.save(path)
    return path


# --- the days of the list: whose they are ---

@pytest.mark.parametrize("sheets", [False, True])
def test_the_day_of_the_last_list_does_not_stay_for_a_list_that_waits_for_an_answer(browser, tmp_path, sheets):
    """The list of 2027 is refused first, for its sheets or for the row of its titles. The first day of 2026 would let its prices count today."""
    browser.set("list", cells(tmp_path / "2026.xlsx", rows({"Nettoprijs": 1.02}, "Geldig vanaf 01-01-2026")))
    assert browser["from"] == "01-01-2026"
    late = rows({"Nettoprijs": 1.1}, "Geldig vanaf 01-01-2027")
    browser.set("list", workbook(tmp_path / "2027.xlsx", {"Lagers": late, "Snaren": late} if sheets else {"Lagers": [["Kaskade", "x", "y"], *late]}))
    assert (browser["from"], browser["to"]) == ("", "") or browser["from"] == "01-01-2027"
    if sheets:
        browser.set("sheet", "Lagers")
    else:
        browser.set("header", "3").set("code", "Artikelnummer").set("price", "Nettoprijs")
    assert browser["from"] == "01-01-2027"
    assert not browser.press("view").offered


def test_a_list_taken_away_takes_its_days_with_it(browser, tmp_path):
    browser.set("list", cells(tmp_path / "2026.xlsx", rows({"Nettoprijs": 1.02}, "Geldig vanaf 01-01-2026"))).set("list", None)
    assert (browser["from"], browser["to"]) == ("", "")


def test_the_day_of_a_sheet_of_which_the_buyer_named_the_titles_goes_with_that_sheet(browser, tmp_path):
    """Titles that the aid does not know: the row is typed, and its first day was then taken for one that the buyer typed."""
    def page(day: str, k: float) -> list:
        return [["Prijslijst Kaskade"], [f"Geldig vanaf {day}"], ["Kenmerk", "Bedrag"], *([f"KM-{i:04d}", money(i, k)] for i in N)]
    browser.set("list", workbook(tmp_path / "l.xlsx", {"2026": page("01-01-2026", 1.03), "2027": page("01-01-2027", 1.1)}))
    for sheet, day in (("2026", "01-01-2026"), ("2027", "01-01-2027")):
        browser.set("sheet", sheet).set("header", "3").set("code", "Kenmerk").set("price", "Bedrag").press("view")
        assert browser["from"] == day, sheet
        assert len(browser.offered) == (12 if sheet == "2026" else 0)


@pytest.mark.parametrize("then", ["header", "supplier", "nothing"])
def test_a_typed_day_that_another_sheet_names_too_stays_typed(browser, tmp_path, then):
    browser.set("list", workbook(tmp_path / "l.xlsx", {"Lagers": rows({"Nettoprijs": 1.03}, "Geldig vanaf 01-01-2027"),
                                                       "Snaren": rows({"Prijs": 1.1, "Zilver": 1.05}, "Prijslijst snaren")}))
    browser.set("sheet", "Snaren").set("from", "01-01-2027")
    if then == "header":
        browser.set("header", "2")
    if then == "supplier":
        browser.set("supplier", "S02").set("supplier", "S01")
    browser.set("tier", "Zilver")
    assert browser["from"] == "01-01-2027" and not browser.offered


def test_a_typed_day_that_a_title_names_too_stays_when_another_column_is_chosen(browser, tmp_path):
    browser.set("list", cells(tmp_path / "l.xlsx", rows({"Prijs per 01-01-2027": 1.05, "Prijs nu": 1.02}))).set("from", "01-01-2027")
    browser.set("tier", "Prijs per 01-01-2027").set("tier", "Prijs nu")
    assert browser["from"] == "01-01-2027" and not browser.offered


def test_the_day_that_a_title_gave_goes_with_its_column(browser, tmp_path):
    browser.set("list", cells(tmp_path / "l.xlsx", rows({"Prijs per 01-01-2027": 1.05, "Prijs nu": 1.02})))
    assert not browser.set("tier", "Prijs per 01-01-2027").offered and browser["from"] == "01-01-2027"
    assert len(browser.set("tier", "Prijs nu").offered) == 12 and browser["from"] == ""


def test_a_day_that_the_buyer_took_away_stays_away_with_another_column(browser, tmp_path):
    browser.set("list", cells(tmp_path / "l.xlsx", rows(LEVELS, "Geldig vanaf 01-01-2027"))).set("from", "").set("tier", "Zilver")
    assert browser["from"] == "" and browser.set("tier", "Brons")["from"] == ""


def test_the_second_table_of_a_sheet_has_the_day_that_stands_above_it(browser, tmp_path):
    first, second = rows({"Nettoprijs": 1.03}, "Geldig vanaf 01-01-2026"), rows({"Nettoprijs": 1.1}, "Geldig vanaf 01-01-2027")
    browser.set("list", cells(tmp_path / "l.xlsx", [["Prijslijst"], *first, [], *second]))
    assert browser["from"] == "01-01-2026"
    browser.set("header", str(1 + len(first) + 1 + 2))
    assert browser["from"] == "01-01-2027" and not browser.press("view").offered


def test_the_refusal_goes_once_the_row_of_the_titles_is_named(browser, tmp_path):
    browser.set("list", cells(tmp_path / "l.xlsx", [["Kaskade"], ["Kenmerk", "Bedrag"], *([f"KM-{i:04d}", money(i, 1.03)] for i in N)]))
    assert "Titels in rij" in browser["note"]
    assert browser.set("header", "2")["note"] == ""


def test_a_line_above_titles_that_name_no_price_leaves_the_buyer_only_the_question(browser, tmp_path):
    browser.set("list", cells(tmp_path / "l.xlsx", rows({"Brons": 1.1, "Zilver": 1.03}, "Prijslijst voor het jaar 2026")))
    assert browser["header"] == "2" and browser.shown("tier") and browser["tier"] is None
    assert len(browser.set("tier", "Zilver").offered) == 12


# --- a quantity that is no number, and an answer after it ---

STEPS = {1: 1.2, 10: 1.03, 100: .9}


def by_quantity(path: Path, titles: dict) -> Path:
    return cells(path, [["Artikelnummer", "Vanaf aantal", *titles], *([f"KM-{i:04d}", q, *(money(i, k * k2) for k2 in titles.values())]
                                                                       for i in N for q, k in STEPS.items())])


def test_an_answer_counts_also_while_the_field_holds_a_quantity_that_is_no_number(browser, tmp_path):
    browser.set("list", by_quantity(tmp_path / "l.xlsx", {"Prijs": 1})).set("number", "10").set("at", "honderd").set("number", "100")
    assert browser["at"] == "100" and browser.offered["KM-0002"] == money(2, .9)


def test_the_day_of_the_column_answered_is_taken_also_then(browser, tmp_path):
    browser.set("list", by_quantity(tmp_path / "l.xlsx", {"Prijs per 01-07-2026": 1, "Prijs per 01-01-2027": 1.1}))
    browser.set("tier", "Prijs per 01-07-2026").set("number", "10").set("at", "tien").set("tier", "Prijs per 01-01-2027").set("at", "10").press("view")
    assert browser["from"] == "01-01-2027" and not browser.offered


def test_another_sheet_is_read_while_the_field_holds_a_quantity_that_is_no_number(browser, tmp_path):
    browser.set("list", workbook(tmp_path / "l.xlsx", {"2026": rows({"Prijs": 1.03}, "Geldig vanaf 01-01-2026"),
                                                       "2027": rows({"Prijs": 1.1}, "Geldig vanaf 01-01-2027")}))
    browser.set("sheet", "2026").set("at", "honderd").set("sheet", "2027")
    assert browser["from"] == "01-01-2027" and not browser.set("at", "").press("view").offered


# --- the answer about a discount holds for the column and the sheet it was given for ---

def test_the_answer_about_a_discount_does_not_pass_to_another_column(browser, tmp_path):
    lines = [["Artikelnummer", "Brutoprijs", "Korting %", "Zilver"], *([f"KM-{i:04d}", money(i, 1.4), "20%", money(i, 1.03)] for i in N)]
    browser.set("list", cells(tmp_path / "l.xlsx", lines)).set("tier", "Brutoprijs").set("discount", "apply")
    assert browser.offered["KM-0002"] == round(money(2, 1.4) * .8, 2)
    for name in ("tier", "price"):
        browser.set(name, "Zilver").press("view")
        assert browser["discount"] is None and browser.offered.get("KM-0002") in (None, money(2, 1.03)), name
        browser.set("tier", "Brutoprijs").set("discount", "apply")


@pytest.mark.parametrize("change", ["sheet", "header"])
def test_the_answer_about_a_discount_does_not_pass_to_another_sheet_or_table(browser, tmp_path, change):
    first, second = rows({"Nettoprijs": 1.03}, "Op deze prijzen 2% korting"), rows({"Nettoprijs": 1.45}, "Op deze prijzen 30% korting")
    if change == "sheet":
        browser.set("list", workbook(tmp_path / "l.xlsx", {"Lagers": first, "Snaren": second})).set("sheet", "Lagers")
    else:
        browser.set("list", cells(tmp_path / "l.xlsx", [*first, [], *second]))
    browser.press("view").set("discount", "net")
    browser.set(change, "Snaren" if change == "sheet" else str(len(first) + 3)).press("view")
    assert browser["discount"] is None and not browser.offered and browser.shown("discount")
    assert browser.set("discount", "apply").offered["KM-0002"] == pytest.approx(money(2, 1.45) * .7, abs=.006)      # 30%, not the 2% of the other


# --- a list kept until its first day ---

def test_what_the_buyer_corrects_on_a_kept_list_is_not_put_back(browser, tmp_path):
    browser.set("list", cells(tmp_path / "l.xlsx", rows(LEVELS, "Geldig vanaf 01-01-2027"))).set("tier", "Zilver").press("remember")
    browser.clock.now = datetime(2027, 1, 2, 9, 0)
    browser.press("open")
    assert (browser["price"], browser["from"]) == ("Zilver", "01-01-2027")
    browser.set("supplier", "S02").set("supplier", "S01")
    assert browser["price"] == "Zilver"                                        # nothing was corrected yet: the answer comes back with its supplier
    browser.set("tier", "Brons").set("from", "01-02-2027").set("fixed", "2")
    browser.set("supplier", "S02").set("supplier", "S01")
    assert browser["price"] != "Zilver" and browser["from"] == "01-02-2027" and not browser.press("view").offered


@pytest.mark.parametrize("name, value", [("number", "100"), ("fixed", "10")])
def test_one_corrected_field_is_enough(browser, tmp_path, name, value):
    browser.set("list", by_quantity(tmp_path / "l.xlsx", {"Prijs": 1})).set("from", "01-01-2027").set("number", "10").press("remember")
    browser.clock.now = datetime(2027, 1, 2, 9, 0)
    browser.press("open").set(name, value).set("supplier", "S02").set("supplier", "S01").press("view")
    assert browser["at"] != "10" if name == "number" else browser["fixed"] == value


# --- a comparison that ends after the buyer went on ---

@pytest.mark.parametrize("name, value", [("fixed", "10"), ("from", "01-01-2027"), ("on", "01-02-2027"), ("sheet", "2027"), ("price", ""), ("supplier", "S02"),
                                         ("at", "10")])
@pytest.mark.parametrize("start", ["view", "tier"])
def test_a_comparison_of_what_no_longer_stands_in_the_fields_is_not_shown(browser, tmp_path, name, value, start):
    browser.set("list", workbook(tmp_path / "l.xlsx", {"2026": rows(LEVELS), "2027": rows({title: k * 1.1 for title, k in LEVELS.items()})}))
    browser.set("sheet", "2026").set("tier", "Zilver")
    assert len(browser.offered) == 12
    browser.fire(browser.ids["pricelist-view"], "click") if start == "view" else browser.does("tier", "Goud")
    browser.settle(until="pricelist_shown").does(name, value).settle(slow="pricelist_shown")
    assert browser.offered is None and browser["table"]["data"] == [] and browser["note"] == LATE


def test_the_comparison_of_a_pdf_that_was_replaced_is_not_shown(browser, tmp_path):
    browser.set("list", paper(tmp_path / "l.pdf", LEVELS)).press("view")
    browser.does("tier", "Zilver").settle(until="pricelist_shown").does("list", paper(tmp_path / "m.pdf", LEVELS)).settle(slow="pricelist_shown")
    assert browser.offered is None and browser["note"] == LATE


@pytest.mark.parametrize("carried_out, landed", [(("check", "new"), ("check", "new")), (("new", "check"), ("new", "check")), (("check", "new"), ("new", "check"))])
def test_the_comparison_after_a_late_one_stays_whichever_ends_first(browser, tmp_path, carried_out, landed):
    """A scan is being read, and the buyer compares another list meanwhile: that one follows as soon as the scan was read, beside the check that the scan
    came too late. The page can show the answers of two steps in another order than the server gave them."""
    def comparison(name: str, k: float):
        browser.set("list", cells(tmp_path / name, rows({"Nettoprijs": k})))
        browser.fire(browser.ids[FIELD["view"]], "click")
        return browser.pending.pop()
    late, new = comparison("slow.xlsx", 1.2), comparison("new.xlsx", 1.03)
    browser.pending = [late]
    browser.step()
    check = browser.pending.pop(browser.waiting().index("pricelist_still"))
    answers = {}
    for name in carried_out:
        browser.pending.insert(0, dict(check=check, new=new)[name])
        answers[name] = browser.answer(0)
    for name in landed:
        browser.lands(*answers[name])
    browser.settle()
    assert browser.offered == {f"KM-{i:04d}": float(money(i, 1.03)) for i in N} and LATE not in browser["note"] and browser["table"]["data"]


def test_after_each_comparison_its_check_is_carried_out_and_never_beside_another(browser):
    """A step that is asked again while it runs is skipped by default: the check of the new comparison would be left out."""
    steps = [f for f in browser.page.fns.values() if getattr(f.fn, "__name__", "") in ("pricelist_shown", "pricelist_still")]
    assert len(steps) == 8 and {(f.concurrency_id, f.concurrency_limit) for f in steps} == {("pricelist", 1)}
    after = [f for f in browser.page.fns.values() if f.trigger_after is not None and getattr(f.fn, "__name__", "") in ("pricelist_still", "pricelist_after_view", "pricelist_per_offered",
                                                                                      "pricelist_per_opened", "pricelist_choice_shown", "pricelist_tiers_viewed")]
    assert len(after) == 20 and {f.trigger_mode for f in after} == {"always_last"}


def test_a_comparison_of_what_still_stands_in_the_fields_is_shown(browser, tmp_path):
    browser.set("list", cells(tmp_path / "l.xlsx", rows(LEVELS))).set("tier", "Zilver")
    assert len(browser.offered) == 12 and len(browser["table"]["data"]) == 12 and browser["note"] != LATE


# --- the two buttons under a list that starts later ---

@pytest.mark.parametrize("change", ["fixed", "language", "list", "supplier"])
def test_the_buttons_of_a_list_that_starts_later_go_with_its_view(browser, tmp_path, change):
    browser.set("list", cells(tmp_path / "l.xlsx", rows({"Nettoprijs": 1.03}, "Geldig vanaf 01-01-2027"))).press("view")
    assert browser.shown("remember") and browser.shown("compare")
    if change == "fixed":
        browser.set("fixed", "10")
    else:
        browser.set({"language": browser.language}.get(change, change), {"language": "en", "list": None, "supplier": "S02"}[change])
    assert not browser.shown("remember") and not browser.shown("compare")
    if change == "fixed":
        browser.press("view")
        assert browser.shown("remember") and browser.shown("compare")


def test_the_last_of_two_quick_answers_is_the_one_that_counts(browser):
    """The arrow keys walk through the answers of a question: the page would leave out an answer given while the one before is still on its way, and go
    back to that one. The same holds for the days of the column answered."""
    answers = [f for f in browser.page.fns.values() if getattr(f.fn, "__name__", "") in ("pricelist_tier_chosen", "pricelist_quantity_chosen")]
    days = [f for f in browser.page.fns.values() if getattr(f.fn, "__name__", "") == "pricelist_days_offered" and f.trigger_after in {f._id for f in answers}]
    assert len(answers) == 2 and len(days) == 1 and {f.trigger_mode for f in answers + days} == {"always_last"}
