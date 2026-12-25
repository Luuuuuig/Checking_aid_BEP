"""Tests of the price-list work for real supplier files: the way out of each refusal, the look at the list as a whole, the day, a
discount, the export's columns, codes written differently, what the table says, a PDF, the file to type from and a large list.
Every list is made up (aid/tests/pricelist_shapes.py); nothing is sent anywhere."""
import json
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest
from openpyxl import Workbook
from reportlab.pdfgen import canvas

from aid import pricelist as pl
from aid.execution.by_hand import Change
from aid.review import hand_list, list_files
from aid.review import price_review as r
from aid.review import pricelist_page as pp
from aid.tests import pricelist_shapes as shapes
from aid.tests import shapes_run
from aid.tests.test_pricelist_page import CARRIED_OUT, PRICELIST_SHOWN, PRICES_FILED, called, filed, handler, pricelist_page

NOW = shapes_run.NOW


@pytest.fixture
def lists(tmp_path):
    """The made-up lists by name, and the stored prices of the supplier."""
    made = {shape.name: shape for shape in shapes.make_all(tmp_path / "lists")}
    return made, shapes_run.start(tmp_path / "root"), tmp_path / "root"


def cells(path: Path, rows: list[list]) -> Path:
    book = Workbook()
    for row in rows:
        book.active.append(row)
    book.save(path)
    return path


# --- part 1: a refusal comes with its way out ---

def test_titles_in_a_later_row_are_refused_with_the_row_to_take(lists):
    made, _, _ = lists
    with pytest.raises(pp.ListRefused) as refused:
        pp.list_table(made["title_block"].path)
    assert (refused.value.reason, refused.value.row) == ("title_row", 4)
    assert pp.guess_header_row(made["title_block"].path) == 4
    table = pp.list_table(made["title_block"].path, pp.ListOptions(header_row=4))
    assert table[:3] == [[], [], []] and table[3][:3] == ["Artikelnummer", "Omschrijving", "Nettoprijs"] and len(table) == 14
    assert pp.list_titles(made["title_block"].path, pp.ListOptions(header_row=4)) == ["Artikelnummer", "Omschrijving", "Nettoprijs"]


def test_a_list_whose_first_row_holds_the_titles_is_read_as_before(lists):
    made, _, _ = lists
    assert pp.guess_header_row(made["german"].path) is None
    assert pp.list_table(made["german"].path)[0][0] == "Artikelnummer"


def test_a_heading_of_one_cell_names_the_row_when_titles_are_known_below(tmp_path):
    path = cells(tmp_path / "kop.xlsx", [["Prijslijst 2027"], [], ["Artikelnummer", "Nettoprijs"], ["KM-1", 1.5]])
    with pytest.raises(pp.ListRefused) as refused:
        pp.list_table(path)
    assert (refused.value.reason, refused.value.row) == ("title_row", 3)
    unknown = cells(tmp_path / "kop2.xlsx", [["Prijslijst 2027"], [], ["Kenmerk", "Waarde"], ["KM-1", 1.5]])
    with pytest.raises(pp.ListRefused) as refused:
        pp.list_table(unknown)
    assert (refused.value.reason, refused.value.row) == ("heading", None)


def test_the_titles_of_a_csv_in_a_later_row(tmp_path):
    path = tmp_path / "kop.csv"
    path.write_text("Prijslijst 2027;Kmart\n\nArtikelnummer;Nettoprijs\nKM-1;1,50\n", encoding="utf-8")
    with pytest.raises(pp.ListRefused) as refused:
        pp.list_table(path)
    assert refused.value.row == 3
    assert pp.list_table(path, pp.ListOptions(header_row=3))[:2] == [[], []]


def test_the_row_of_titles_the_buyer_names_must_exist(tmp_path):
    path = cells(tmp_path / "kort.xlsx", [["Artikelnummer", "Nettoprijs"], ["KM-1", 1.5]])
    with pytest.raises(pp.ListRefused) as refused:
        pp.list_table(path, pp.ListOptions(header_row=9))
    assert refused.value.reason == "title_row_none"


def test_two_sheets_are_read_when_the_buyer_names_one(lists):
    made, _, _ = lists
    path = made["cover_sheet"].path
    with pytest.raises(pp.ListRefused) as refused:
        pp.list_table(path)
    assert refused.value.reason == "sheets" and refused.value.names == ["Voorblad", "Prijzen"]
    assert pp.list_table(path, pp.ListOptions(sheet="Prijzen"))[0] == ["Artikelnummer", "Omschrijving", "Nettoprijs"]
    with pytest.raises(pp.ListRefused):
        pp.list_table(path, pp.ListOptions(sheet="Bestaat niet"))
    assert pp.list_titles(path, pp.ListOptions(sheet="Prijzen"))[0] == "Artikelnummer"


def test_titles_over_two_rows_are_joined_when_the_buyer_takes_the_group_row(lists):
    made, _, _ = lists
    path = made["two_row_titles"].path
    table = pp.list_table(path, pp.ListOptions(header_row=1))
    assert table[0] == ["Artikelnummer", "Omschrijving", "Prijs 2027 / netto", "Prijs 2027 / bruto"] and table[1] == []
    plain = pp.list_table(path, pp.ListOptions(header_row=2))
    assert plain[1][:3] == ["Artikelnummer", "Omschrijving", "netto"] and plain[0] == []
    # a first data row of text only is no second row of titles
    text = cells(path.parent / "text.xlsx", [["Artikelnummer", "Naam", "Nettoprijs"], ["KM-1", "Slang", "op aanvraag"]])
    assert pp.list_table(text, pp.ListOptions(header_row=1))[0] == ["Artikelnummer", "Naam", "Nettoprijs"]


def test_xlsm_is_read_like_xlsx_and_xls_and_xlsb_are_refused_with_the_way_out(tmp_path):
    book = cells(tmp_path / "a.xlsx", [["Artikelnummer", "Nettoprijs"], ["KM-1", 1.5]])
    macro = tmp_path / "a.xlsm"
    macro.write_bytes(book.read_bytes())
    assert pp.list_table(macro)[1] == ["KM-1", "1.5"] and pp.list_titles(macro) == ["Artikelnummer", "Nettoprijs"]
    for suffix in (".xls", ".xlsb"):
        old = tmp_path / f"a{suffix}"
        old.write_bytes(b"x")
        with pytest.raises(pp.ListRefused) as refused:
            pp.list_table(old)
        assert refused.value.reason == "old_excel"
        text = pp.refusal_text(refused.value, old.name, "nl")
        assert ".xlsx" in text and "Opslaan als" in text


def test_a_number_cell_is_read_with_the_zeros_its_format_shows(tmp_path):
    book = Workbook()
    book.active.append(["Artikelnummer", "Nettoprijs"])
    book.active.append([123, 1.5])
    book.active.append([45, 2.5])
    book.active["A2"].number_format = "000000"
    book.active.append([7, 3.5])
    book.active["A4"].number_format = "00.0"
    book.save(tmp_path / "n.xlsx")
    table = pp.list_table(tmp_path / "n.xlsx")
    assert [row[0] for row in table[1:]] == ["000123", "45", "7"]


# --- a small world for the parts below: an Exact export with chosen rows, and a list as csv text ---

EXPORT_HEAD = "Artikel;{vendor};Inkoopprijs;Valuta;Eenheid\n"


def world(folder: Path, rows: list[str], vendor_title: str = "Artikelcode leverancier"):
    """Store an Exact export (rows of 'E1;KM-1;10,00;EUR;ST') for the supplier and return its stored prices."""
    folder.mkdir(parents=True, exist_ok=True)
    export = folder / "exact.csv"
    export.write_text(EXPORT_HEAD.format(vendor=vendor_title) + "\n".join(rows) + "\n", encoding="utf-8")
    columns = {"item_code": "Artikel", "price": "Inkoopprijs"}
    pl.store_current(folder, export, columns, True, NOW, "Kmart")
    r.keep_export_codes(folder, export, columns, True, "Kmart")
    return pl.stored_prices(folder)


def view(folder: Path, held, text: str, lang="nl", name="list.csv", **kwargs):
    """The full comparison of a csv list with the columns SKU and Price."""
    path = folder / name
    path.write_text(text, encoding="utf-8")
    columns = kwargs.pop("columns", {"item_code": "SKU", "price": "Price"})
    return r.inspect_list(path, "Kmart", held, columns, folder, NOW, lang, **kwargs)


def rows_of(table) -> dict[str, list[str]]:
    return {row[0]: row for row in table["data"]}


# --- part 5: what the export of Exact gave ---

@pytest.mark.parametrize("unit", ["Stk", "STK", "Stück", "Stueck", "pcs", "ST", "Pc.", "each", ""])
def test_every_unit_of_the_units_table_is_a_piece(unit):
    assert r.piece(unit)


@pytest.mark.parametrize("unit", ["doos", "m", "kg", "100 st"])
def test_other_units_are_no_piece(unit):
    assert not r.piece(unit)


@pytest.mark.parametrize("title", ["Art.code Lev.", "Lev. artikelcode", "Artikelnr. lev.", "Supplier part no", "Leverancier artikelnummer"])
def test_the_suppliers_code_is_recognised_by_its_words(tmp_path, title):
    held = world(tmp_path, ["E1;KM-1;10,00;EUR;ST"], title)
    assert held["Kmart"].codes["E1"][1] == "KM-1"
    table, note, state = view(tmp_path, held, "SKU;Price\nKM-1;10,40\n")
    assert state["eligible"].keys() == {"E1"}


def test_two_columns_for_the_suppliers_code_are_used_by_neither(tmp_path):
    tmp_path.mkdir(exist_ok=True)
    export = tmp_path / "exact.csv"
    export.write_text("Artikel;Art.code Lev.;Lev. artikelcode;Inkoopprijs;Valuta;Eenheid\nE1;KM-1;KM-1;10,00;EUR;ST\n", encoding="utf-8")
    columns = {"item_code": "Artikel", "price": "Inkoopprijs"}
    pl.store_current(tmp_path, export, columns, True, NOW, "Kmart")
    line = r.export_columns_line(export, columns, True, "Kmart", "nl")
    assert "Twee kolommen voor de code van de leverancier (Art.code Lev., Lev. artikelcode): geen van beide gebruikt." in line
    assert "valuta (Valuta)" in line and "eenheid (Eenheid)" in line


def test_the_sentence_names_what_was_found_and_what_was_not(tmp_path):
    tmp_path.mkdir(exist_ok=True)
    export = tmp_path / "exact.csv"
    export.write_text("Artikel;Omschrijving;Inkoopprijs\nE1;Slang;10,00\n", encoding="utf-8")
    columns = {"item_code": "Artikel", "price": "Inkoopprijs"}
    line = r.export_columns_line(export, columns, True, "Kmart", "nl")
    assert line == "Niet gevonden in de export: code van de leverancier, valuta, eenheid."
    bare = tmp_path / "bare.csv"                    # an export of the two columns of the map has nothing else to find
    bare.write_text("Artikel;Inkoopprijs\nE1;10,00\n", encoding="utf-8")
    assert r.export_columns_line(bare, columns, True, "Kmart", "nl") == ""
    full = tmp_path / "full.csv"
    full.write_text("Artikel;Artikelcode leverancier;Inkoopprijs;Valuta;Eenheid\nE1;K1;10,00;EUR;ST\n", encoding="utf-8")
    assert r.export_columns_line(full, columns, True, "Kmart", "en") == (
        "Found in the export: supplier's code (Artikelcode leverancier), currency (Valuta), unit (Eenheid).")


# --- part 6: a code written differently ---

def test_a_code_written_differently_is_hinted_on_both_rows_and_makes_no_task_and_no_price(tmp_path):
    held = world(tmp_path, ["E1;KM-0001;10,00;EUR;ST", "E2;KM-0002;5,00;EUR;ST"])
    table, note, state = view(tmp_path, held, "SKU;Price\nKM 0001;10,40\nKM-0002;5,20\n")
    rows = rows_of(table)
    assert "lijkt op E1" in " ".join(rows["KM 0001"]) or any("lijkt op" in cell for cell in rows["KM 0001"])
    exact = next(row for row in table["data"] if row[0].startswith("E1"))
    assert "KM 0001" in exact[4] and "rij 2" in exact[4]
    assert state["eligible"].keys() == {"E2"} and state["checks"] == {}


def test_an_ambiguous_loose_match_gives_no_hint(tmp_path):
    held = world(tmp_path, ["E1;KM-0001;10,00;EUR;ST", "E2;KM0001;5,00;EUR;ST"])
    table, note, state = view(tmp_path, held, "SKU;Price\nKM 0001;10,40\n")
    assert not any("lijkt op" in cell for row in table["data"] for cell in row)
    assert len(state["checks"]) == 3            # one new article and two missing prices, as before


# --- part 7: the table says what it knows ---

def test_a_row_names_its_real_reason(tmp_path):
    held = world(tmp_path, ["E1;KM-1;2,85;EUR;ST", "E2;KM-2;10,00;EUR;ST"])
    table, note, state = view(tmp_path, held, "SKU;Price\nKM-1;28,50\nKM-2;11,00\n")
    status = rows_of(table)
    assert "wijkt sterk af" in status["E1 / KM-1"][4] and "Controleer leverancier, prijs of eerdere keuze" not in status["E1 / KM-1"][4]
    assert "Hoger" in status["E2 / KM-2"][4] and "wijkt" not in status["E2 / KM-2"][4]


def test_the_suppliers_own_text_stands_where_a_price_could_not_be_read(tmp_path):
    held = world(tmp_path, ["E1;KM-1;10,00;EUR;ST"])
    table, note, state = view(tmp_path, held, "SKU;Price\nKM-1;auf Anfrage\n")
    row = rows_of(table)["E1 / KM-1"]
    assert row[2] == "auf Anfrage" and "Prijs onleesbaar" in row[4]


def test_a_row_without_a_code_stands_in_the_table(tmp_path):
    held = world(tmp_path, ["E1;KM-1;10,00;EUR;ST"])
    table, note, state = view(tmp_path, held, "SKU;Price\nKM-1;10,40\n;12,00\n")
    row = rows_of(table)["(geen code)"]
    assert row[2] == "12,00" and "Geen artikelcode · rij 3" in row[4]
    assert "Eronder staat een prijs zonder artikelcode" in rows_of(table)["E1 / KM-1"][4]         # it can be a second price of that article
    assert "Te controleren** 2" in note


def test_a_line_of_text_is_no_article_and_makes_no_task(tmp_path):
    held = world(tmp_path, ["E1;KM-1;10,00;EUR;ST"])
    text = "SKU;Price\nKM-1;10,40\nPrijzen excl. BTW, franco vanaf EUR 500;\nTotaal;\n"
    table, note, state = view(tmp_path, held, text)
    row = rows_of(table)["Prijzen excl. BTW, franco vanaf EUR 500"]
    assert "Tekstregel, geen artikel" in row[4]
    assert not any(v["code"].startswith("Prijzen") for v in state["checks"].values())


def test_a_converted_price_keeps_the_decimals_of_a_cheap_part(tmp_path, monkeypatch):
    held = world(tmp_path, ["E1;KM-1;0,0370;EUR;ST"])
    monkeypatch.setattr(r, "rates", lambda: ("2026-12-22", {"EUR": D(1), "USD": D("1.08108")}))
    table, note, state = view(tmp_path, held, "SKU;Price;Currency\nKM-1;0.0400;USD\n")
    row = rows_of(table)["E1 / KM-1"]
    assert "0,0370" in row[2] and "Gelijk" in row[4]


def test_the_tick_list_shows_two_decimals(tmp_path):
    held = world(tmp_path, ["E1;KM-1;1,24;EUR;ST"])
    table, note, state = view(tmp_path, held, "SKU;Price\nKM-1;1,30\n")

    class Gr:
        @staticmethod
        def update(**kw):
            return kw
    labels = r.choices(Gr, state, "nl")[1]["choices"]
    assert labels[0][0] == "E1 · 1,24 → 1,30 EUR (+4,8%)"


# --- part 10: the order of the tasks ---

def test_tasks_come_in_the_order_of_the_view_every_time(tmp_path):
    held = world(tmp_path, ["E1;KM-1;10,00;EUR;ST"])
    text = "SKU;Price\n" + "".join(f"ZZ-{n:03d};1,00\n" for n in (5, 1, 9, 3, 7)) + "KM-1;10,40\n"
    table, note, state = view(tmp_path, held, text)
    found = [v["code"] for v in state["checks"].values()]
    assert found == ["ZZ-005", "ZZ-001", "ZZ-009", "ZZ-003", "ZZ-007"]
    path = tmp_path / "list.csv"
    r.prepare(path, tmp_path, state, [], list(state["checks"]), False, NOW, "nl")
    assert [v["code"] for v in r.tasks(tmp_path).values()] == found


# --- parts 1, 3 and 4 in the full comparison: price breaks, the day, a discount ---

def answer(lists, name, lang="nl", **extra):
    """Run a made-up list as its buyer would, with `extra` options added to those of the shape: (the table, the note, the view)."""
    made, held, root = lists
    shape = made[name]
    options = pp.ListOptions(**{**shape.options, **extra})
    columns = dict(shape.columns) or r.auto(pp.list_titles(shape.path, options), {})
    return r.inspect_list(shape.path, "Kmart", held, columns, root, NOW, lang, options=options)


def prices_of(table) -> dict[str, str]:
    """code -> the third cell of the table row of each article of the made-up export."""
    return {code: row[2] for row in table["data"] for code in shapes.CODES if row[0].endswith(code)}


def test_price_breaks_as_rows_are_compared_at_the_quantity_asked(lists):
    table, note, state = answer(lists, "breaks_rows")
    assert all(prices_of(table)[c].startswith(shapes.SAME[c].replace(".", ",").rstrip("0").rstrip(",")) for c in shapes.CODES)
    lowest = prices_of(answer(lists, "breaks_rows", at_quantity="")[0])
    assert lowest["KM-0001"].startswith("11,44")                 # the price from 1 piece: 10.40 * 1.1
    between = prices_of(answer(lists, "breaks_rows", at_quantity="50")[0])
    assert between["KM-0001"].startswith("10,40")                # the break that holds at 50 is the one from 10
    below = answer(lists, "breaks_rows", at_quantity="0.5")[0]
    row = rows_of(below)["E0001 / KM-0001"]
    assert "Geen prijs bij deze afname" in row[4] and row[2] == ""


def test_without_a_quantity_column_price_breaks_are_still_refused(lists):
    table, note, state = answer(lists, "breaks_rows", quantity_column="", at_quantity="")
    assert not state["eligible"] and "Meerdere prijzen of voorwaarden" in table["data"][0][4] + table["data"][-1][4] + " ".join(r_[4] for r_ in table["data"])


def test_a_discount_column_gives_the_net_price_and_shows_how(lists):
    table, note, state = answer(lists, "discount_column")
    row = rows_of(table)["E0001 / KM-0001"]
    assert row[2].startswith("14,86 min 30 % = 10,40") and "Hoger" in row[4]
    assert state["eligible"]["E0001"][1] == "10.40"


def test_a_discount_is_never_applied_by_itself(lists):
    table, note, state = answer(lists, "discount_column", discount_column="")
    assert rows_of(table)["E0001 / KM-0001"][2].startswith("14,86")
    assert "min" not in rows_of(table)["E0001 / KM-0001"][2]


def test_a_fixed_discount_and_rounding_half_up(tmp_path):
    held = world(tmp_path, ["E1;KM-1;8,00;EUR;ST", "E2;KM-2;0,0370;EUR;ST"])
    table, note, state = view(tmp_path, held, "SKU;Price\nKM-1;12,35\nKM-2;0,0500\n", options=pp.ListOptions(fixed_discount="30"))
    rows = rows_of(table)
    assert rows["E1 / KM-1"][2].startswith("12,35 min 30 % = 8,65")
    assert state["eligible"]["E1"][1] == "8.65"
    assert rows["E2 / KM-2"][2].startswith("0,05 min 30 % = 0,0350")           # the decimals Exact's price has
    with pytest.raises(LookupError, match="korting"):
        view(tmp_path, held, "SKU;Price\nKM-1;12,35\n", options=pp.ListOptions(fixed_discount="130"), name="b.csv")


def test_a_list_valid_from_a_later_day_says_from_which_day(lists):
    table, note, state = answer(lists, "valid_from")
    row = rows_of(table)["E0001 / KM-0001"]
    assert "nog niet geldig: vanaf 01-01-2027" in row[4]
    assert "**10 prijzen gelden pas vanaf 01-01-2027.**" in note
    assert state["start"] == "2027-01-01" and not state["eligible"]
    assert [line.key for line in state["notices"]] == ["pricelist_from_many"]                 # the notice that has the presses about that day


def test_comparing_on_the_start_day_shows_the_differences_of_that_day_but_cannot_put_them_on_the_list(lists):
    table, note, state = answer(lists, "valid_from", compare_on="01-01-2027")
    row = rows_of(table)["E0001 / KM-0001"]
    assert "Hoger" in row[4] and "pas vanaf 01-01-2027" in row[4]
    assert state["eligible"] == {} and state["start"] == "2027-01-01"
    assert "Vergeleken per 01-01-2027" in note and "gelden pas vanaf" not in note             # once, and not that it can be compared on that day
    assert [line.key for line in state["notices"]] == ["pricelist_compared_on"]
    en = answer(lists, "valid_from", "en", compare_on="2027-01-01")[1]
    assert "Compared on 01-01-2027" in en


@pytest.mark.parametrize("field, words", (("compare_on", "Vergelijken per is geen datum."), ("list_from", "De eerste of laatste dag van de lijst is geen datum."),
                                          ("list_to", "De eerste of laatste dag van de lijst is geen datum.")))
def test_a_wrong_day_is_told_with_its_own_field(lists, field, words):
    """The sentence names the field that the buyer filled in, and how a day is written."""
    with pytest.raises(LookupError) as told:
        answer(lists, "valid_from", **{field: "morgen"})
    assert words in str(told.value) and "01-01-2027" in str(told.value)


def test_expired_rows_say_until_when(tmp_path):
    held = world(tmp_path, ["E1;KM-1;10,00;EUR;ST"])
    table, note, state = view(tmp_path, held, "SKU;Price;Geldig tot\nKM-1;10,40;31-12-2025\n",
                              columns={"item_code": "SKU", "price": "Price", "valid_to": "Geldig tot"})
    assert "verlopen: tot 31-12-2025" in table["data"][0][4]
    assert "**1 rij is verlopen: tot 31-12-2025.** Vraag de leverancier om een actuele lijst." in note


# --- part 2: the list as a whole ---

def warnings_of(note: str) -> list[str]:
    """The bold warning lines of a note (the information lines carry no 'Controleer' or 'Let op')."""
    return [line for line in note.split("\n\n") if line.startswith(("**Is dit de prijslijst van deze", "**Dit bestand is al", "**Mogelijk een oudere",
                                                                    "**Alle prijzen", "**Let op", "**Er staat een kolom met korting"))]


def stock(folder: Path, n=30, rate=1.04):
    """An Exact export of n articles and a yearly list that raises each price by `rate`."""
    rows = [f"E{i};KM-{i:04d};{10 + i},00;EUR;ST" for i in range(1, n + 1)]
    held = world(folder, rows)
    text = "SKU;Price\n" + "".join(f"KM-{i:04d};{(10 + i) * rate:.2f}\n".replace(".", ",") for i in range(1, n + 1))
    return held, text


@pytest.mark.parametrize("rate", [1.03, 1.05, 1.08, 0.97])
def test_an_ordinary_yearly_list_has_no_warning(tmp_path, rate):
    held, text = stock(tmp_path, rate=rate)
    table, note, state = view(tmp_path, held, text)
    assert warnings_of(note) == [] and state["warnings"] == 0
    assert "Vergeleken kolom: **Price**." in note


def test_a_list_of_changes_only_a_full_range_and_five_articles_warn_of_nothing(tmp_path):
    held, _ = stock(tmp_path, n=40)
    changes = "SKU;Price\n" + "".join(f"KM-{i:04d};{(10 + i) * 1.05:.2f}\n".replace(".", ",") for i in range(1, 7))
    table, note, state = view(tmp_path, held, changes)
    assert warnings_of(note) == [] and "lijst met alleen wijzigingen" in note
    full = "SKU;Price\n" + "".join(f"KM-{i:04d};{(10 + i) * 1.05:.2f}\n".replace(".", ",") for i in range(1, 41))
    full += "".join(f"ZZ-{i:04d};1,00\n" for i in range(300))
    table, note, state = view(tmp_path, held, full, name="full.csv")
    assert warnings_of(note) == [] and "hele assortiment" in note and "300 artikelen" in note
    five = "SKU;Price\n" + "".join(f"KM-{i:04d};{(10 + i) * 1.05:.2f}\n".replace(".", ",") for i in range(1, 6))
    held5, _ = stock(tmp_path / "five", n=6)
    note5 = view(tmp_path / "five", held5, five)[1]
    assert warnings_of(note5) == []


def test_the_list_of_another_supplier_is_told(lists):
    table, note, state = answer(lists, "other_supplier")
    assert "**Is dit de prijslijst van deze leverancier?**" in note and state["warnings"] == 1
    en = answer(lists, "other_supplier", "en")[1]
    assert "**Is this the price list of this supplier?**" in en


def test_all_prices_moved_the_same_way_is_told(tmp_path):
    held, text = stock(tmp_path, rate=1.4)
    table, note, state = view(tmp_path, held, text)
    # the factor of three still lets +40% through; the warning says so
    assert any(line.startswith("**Alle prijzen liggen hoger.**") and "40,0%" in line for line in note.split("\n\n")) and state["warnings"] == 1
    assert "(+40" in table["data"][0][3] or "40" in table["data"][0][3]


def test_the_same_file_twice_and_an_older_list_are_told(tmp_path):
    held, text = stock(tmp_path, rate=1.05)
    path = tmp_path / "list.csv"
    table, note, state = view(tmp_path, held, text)
    r.prepare(path, tmp_path, state, list(state["eligible"]), [], True, NOW, "nl")
    # the same file again: the prices are on the list already
    again = view(tmp_path, pl.stored_prices(tmp_path), text)[1]
    assert any(line.startswith("**Dit bestand is al op de lijst gezet**") for line in again.split("\n\n"))
    # the prices are entered in Exact; then an older list asks the old prices back
    from datetime import timedelta
    from aid.execution.by_hand import mark, open_changes
    for change in open_changes(tmp_path / "prepared"):
        mark(tmp_path / "prepared", change.ids, "entered", NOW + timedelta(hours=1))
    old = "SKU;Price\n" + "".join(f"KM-{i:04d};{10 + i},00\n" for i in range(1, 31))
    held2 = pl.stored_prices(tmp_path)
    note2 = view(tmp_path, held2, old, name="old.csv")[1]
    assert any(line.startswith("**Mogelijk een oudere lijst.**") for line in note2.split("\n\n")), note2


def test_a_column_of_a_later_year_and_a_discount_column_are_told(tmp_path):
    held = world(tmp_path, [f"E{i};KM-{i:04d};{10 + i},00;EUR;ST" for i in range(1, 12)])
    text = "SKU;Prijs 2026;Prijs 2027;Korting %\n" + "".join(f"KM-{i:04d};{10 + i},00;{(10 + i) * 1.05:.2f};10\n".replace(".", ",", 1) for i in range(1, 12))
    columns = {"item_code": "SKU", "price": "Prijs 2026"}
    table, note, state = view(tmp_path, held, text, columns=columns)
    assert "**De kolom Prijs 2027 lijkt van een later jaar** dan de gekozen kolom Prijs 2026." in note.split("\n\n")
    assert "Deze lijst noemt een korting (kolom Korting %)" in note and "Geldt de gekozen prijs" not in note          # one sentence about it
    columns = {"item_code": "SKU", "price": "Prijs 2027"}
    note2 = view(tmp_path, held, text, columns=columns, name="b.csv")[1]
    assert "Deze lijst noemt een korting" in note2 and "Er staat een kolom met korting" not in note2
    assert state["warnings"] == 1


def test_the_approval_tick_says_how_many_warnings():
    class Gr:
        @staticmethod
        def update(**kw):
            return kw
    state = {"eligible": {"E1": ["E1", "1.30"]}, "checks": {}, "current": {"E1": "1.24"}, "sources": {"E1": {"target": "EUR"}}, "warnings": 2}
    assert r.choices(Gr, state, "nl")[3]["label"].endswith("Let op: 2 waarschuwingen boven de tabel.")
    state["warnings"] = 0
    assert r.choices(Gr, state, "nl")[3]["label"] == "Ik keur de geselecteerde prijswijzigingen goed."


# --- part 8: a PDF ---

def pdf_list(path: Path, header: list[str], rows: list[list[str]], xs=(50, 155, 330, 420), pages: int = 1) -> Path:
    from reportlab.pdfgen import canvas
    sheet = canvas.Canvas(str(path))
    for _ in range(pages):
        for y, values in [(780, header)] + [(760 - 20 * k, row) for k, row in enumerate(rows)]:
            for x, value in zip(xs, values):
                sheet.drawString(x, y, value)
        sheet.showPage()
    sheet.save()
    return path


@pytest.mark.parametrize("title", ["Netto prijs", "Prijs netto", "Prijs/stuk", "Inkoop prijs", "Nettoprijs", "Prijs excl. BTW", "Net price"])
def test_a_pdf_with_a_title_of_two_words_is_read(tmp_path, title):
    held = world(tmp_path, [f"E{i};KM-{i:04d};{10 + i},00;EUR;ST" for i in range(1, 9)])
    path = pdf_list(tmp_path / "l.pdf", ["Artikelnummer", "Omschrijving", title], [[f"KM-{i:04d}", "Iets", f"{(10 + i) * 1.05:.2f}"] for i in range(1, 9)])
    table, note, state = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")
    assert len(state["eligible"]) == 8


def test_a_pdf_with_a_gross_and_a_net_column_compares_the_net_one(tmp_path):
    held = world(tmp_path, [f"E{i};KM-{i:04d};{10 + i},00;EUR;ST" for i in range(1, 9)])
    rows = [[f"KM-{i:04d}", f"{(10 + i) * 1.6:.2f}", f"{(10 + i) * 1.05:.2f}"] for i in range(1, 9)]
    path = pdf_list(tmp_path / "l.pdf", ["Artikelnummer", "Brutoprijs", "Nettoprijs"], rows, xs=(50, 200, 330))
    table, note, state = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")
    assert len(state["eligible"]) == 8 and state["eligible"]["E1"][1] == "11.55"
    two_net = pdf_list(tmp_path / "m.pdf", ["Artikelnummer", "Nettoprijs", "Netto prijs 2"], rows, xs=(50, 200, 330))
    with pytest.raises(ValueError):
        r.inspect_list(two_net, "Kmart", held, {}, tmp_path, NOW, "nl")


def test_a_pdf_over_the_limits_says_so(tmp_path):
    held = world(tmp_path, ["E1;KM-1;10,00;EUR;ST"])
    path = pdf_list(tmp_path / "l.pdf", ["Artikelnummer", "Omschrijving", "Prijs"], [["KM-1", "x", "10.40"]], pages=151)
    with pytest.raises(LookupError, match="150"):
        r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")


def test_auto_prefers_the_net_price_beside_a_gross_one():
    assert r.auto(["Artikelnummer", "Brutoprijs", "Nettoprijs"], {}) == {"item_code": "Artikelnummer", "price": "Nettoprijs"}
    assert "price" not in r.auto(["Artikelnummer", "Nettoprijs", "Inkoopprijs"], {})
    assert r.auto(["Artikelnummer", "Prijs"], {})["price"] == "Prijs"


# --- parts 3 and 7: the start day and two decimals on the tab "In Exact invoeren" ---

def test_the_start_day_goes_with_the_change_and_prices_have_two_decimals(tmp_path):
    from aid.execution.by_hand import open_changes
    from aid.review import hand_list
    held = world(tmp_path, ["E1;KM-1;1,24;EUR;ST", "E2;KM-2;2,00;EUR;ST"])
    path = tmp_path / "list.csv"
    path.write_text("SKU;Price;Geldig vanaf\nKM-1;1,30;01-12-2026\nKM-2;2,10;\n", encoding="utf-8")
    columns = {"item_code": "SKU", "price": "Price", "valid_from": "Geldig vanaf"}
    table, note, state = r.inspect_list(path, "Kmart", held, columns, tmp_path, NOW, "nl")
    r.prepare(path, tmp_path, state, list(state["eligible"]), [], True, NOW, "nl")
    texts = {change.article_code: hand_list.row_text(change, tmp_path, "nl") for change in open_changes(tmp_path / "prepared")}
    assert texts["E1"] == "artikel E1: inkoopprijs 1,24 → 1,30 · per 01-12-2026"
    assert texts["E2"] == "artikel E2: inkoopprijs 2,00 → 2,10"
    assert hand_list.row_text(next(c for c in open_changes(tmp_path / "prepared") if c.article_code == "E1"), tmp_path, "en").endswith("from 01-12-2026")


# --- part 9: after the comparison ---

def put_on_the_list(tmp_path, keep_copy=False):
    held = world(tmp_path, ["E1;KM-1;1,24;EUR;ST", "E2;KM-2;2,00;EUR;ST", "E3;KM-3;3,00;EUR;ST"])
    path = tmp_path / "list.csv"
    path.write_text("SKU;Price;Geldig vanaf\nKM-1;1,30;01-12-2026\nKM-2;2,10;\nKM-3;3,15;\n", encoding="utf-8")
    columns = {"item_code": "SKU", "price": "Price", "valid_from": "Geldig vanaf"}
    table, note, state = r.inspect_list(path, "Kmart", held, columns, tmp_path, NOW, "nl")
    picks = ["E1", "E2"]
    r.prepare(path, tmp_path, state, picks, [], True, NOW, "nl", keep_copy=keep_copy)
    return path


def test_the_saved_table_says_which_prices_were_chosen(tmp_path):
    put_on_the_list(tmp_path)
    saved = next((tmp_path / "pricelists").rglob("comparison_*.csv")).read_bytes().decode("utf-8-sig").split("\r\n")
    assert saved[0].endswith(";Gekozen")
    chosen = {line.split(";")[0]: line.split(";")[-1] for line in saved[1:] if line}
    assert chosen["E1 / KM-1"] == "ja" and chosen["E2 / KM-2"] == "ja" and chosen["E3 / KM-3"] == "nee"


def test_a_copy_of_the_list_is_kept_only_when_the_setting_is_on(tmp_path):
    put_on_the_list(tmp_path)
    record = (tmp_path / "pricelists" / "record.jsonl").read_text(encoding="utf-8")
    assert '"copy"' not in record and not list((tmp_path / "pricelists").rglob("pricelist_*list.csv"))
    other = tmp_path / "other"
    put_on_the_list(other, keep_copy=True)
    line = pl.compared(other)[0]
    assert line.copy.endswith("_list.csv") and (other / line.copy).read_bytes() == (other / "list.csv").read_bytes()


def test_the_setting_is_off_by_default_and_left_out_of_a_dump():
    from aid.settings import Settings
    assert Settings.model_fields["keep_pricelist_copy"].default is False


def test_the_sheet_to_type_from(tmp_path):
    from aid.execution.by_hand import open_changes
    from aid.review import hand_list, list_files
    put_on_the_list(tmp_path)
    lists = hand_list.price_lists(open_changes(tmp_path / "prepared"), tmp_path, "nl")
    label, case_id, values = lists[0]
    path, count = list_files.prices_file(tmp_path, case_id, values, NOW, "nl")
    text = path.read_bytes().decode("utf-8")
    assert text.startswith("\ufeff") and count == 2 and path.name == f"voor_exact_{case_id}.csv"
    rows = text.lstrip("\ufeff").split("\r\n")
    assert rows[0] == "Artikel (Exact);Artikelcode leverancier;Leverancier;Oude prijs;Nieuwe prijs;Per;Geldig vanaf;Prijslijst;Rij"
    assert rows[1] == "E1;KM-1;Kmart;1,24;1,30;1;01-12-2026;list.csv;2"
    assert rows[2] == "E2;KM-2;Kmart;2,00;2,10;1;;list.csv;3"


def test_a_list_that_waits_is_remembered_and_named_from_its_start_day(tmp_path):
    from datetime import date
    from aid.review import list_files, lists_view
    held = world(tmp_path, ["E1;KM-1;1,24;EUR;ST"])
    path = tmp_path / "list.csv"
    path.write_text("SKU;Price\nKM-1;1,30\n", encoding="utf-8")
    copy = list_files.remember_list(tmp_path, "Kmart", path, "2027-01-01", NOW)
    list_files.remember_list(tmp_path, "Kmart", path, "2027-01-01", NOW)            # once
    assert copy.read_bytes() == path.read_bytes() and copy.parent == tmp_path / "pricelists" / "waiting"
    assert list_files.waiting(tmp_path, date(2026, 12, 31)) == []
    entries = list_files.waiting(tmp_path, date(2027, 1, 1))
    assert len(entries) == 1 and entries[0].file == "list.csv"
    assert "Kmart: de lijst die vanaf 01-01-2027 geldt, staat klaar." in lists_view.title_html("", entries)      # where the page says so
    # once the same file is put on the list it no longer waits
    table, note, state = r.inspect_list(path, "Kmart", held, {"item_code": "SKU", "price": "Price"}, tmp_path, NOW, "nl")
    r.prepare(path, tmp_path, state, ["E1"], [], True, NOW, "nl")
    assert list_files.waiting(tmp_path, date(2027, 1, 1)) == []


@pytest.mark.parametrize("start", ["", "01-01-2026"])
def test_comparing_on_a_past_day_says_until_when_the_row_applied(tmp_path, start):
    held = world(tmp_path, ["E1;KM-1;10,00;EUR;ST"])
    text = f"SKU;Price;Geldig vanaf;Geldig tot\nKM-1;10,40;{start};30-11-2026\n"
    columns = {"item_code": "SKU", "price": "Price", "valid_from": "Geldig vanaf", "valid_to": "Geldig tot"}
    table, note, state = view(tmp_path, held, text, columns=columns, options=pp.ListOptions(compare_on="15-11-2026"))
    assert "gold tot 30-11-2026: niet op de lijst te zetten" in table["data"][0][4]
    assert "pas vanaf" not in table["data"][0][4] and state["eligible"] == {} and state["start"] == ""
    assert "**1 rij is verlopen: tot 30-11-2026.**" in note and "gelden pas vanaf" not in note
    en = view(tmp_path, held, text, "en", columns=columns, options=pp.ListOptions(compare_on="15-11-2026"), name="e.csv")[0]
    assert "applied until 30-11-2026: cannot be put on the list" in en["data"][0][4]


# --- part 10: a large list ---

def test_no_more_than_a_hundred_tasks_are_drawn_at_once_and_all_can_be_asked(tmp_path):
    held = world(tmp_path, [f"E{i};KM-{i:04d};10,00;EUR;ST" for i in range(1, 4)])
    text = "SKU;Price\nKM-0001;10,40\n" + "".join(f"ZZ-{i:04d};1,00\n" for i in range(250)) + "ZZ-T250;op aanvraag\n"
    table, note, state = view(tmp_path, held, text)

    class Gr:
        @staticmethod
        def update(**kw):
            return kw
    drawn = r.choices(Gr, state, "nl")[2]["choices"]
    assert len(drawn) == r.TASKS_DRAWN and len(state["checks"]) == 253       # 251 unknown articles and two prices the list lacks
    assert len(r.choices(Gr, state, "nl", True)[2]["choices"]) == 253
    order = r.ordered_checks(state)
    ranks = [0 if state["checks"][k]["kind"] == "new" and state["checks"][k].get("amount") else 1 if state["checks"][k]["kind"] == "new" else 2
             for k in order]
    assert ranks == sorted(ranks) and ranks.count(0) == 250 and ranks.count(1) == 1 and ranks.count(2) == 2


def test_a_file_the_page_serves_is_a_copy_in_the_page_librarys_temporary_folder(tmp_path, monkeypatch):
    from aid.review import page
    cache = tmp_path / "cache"
    monkeypatch.setenv("GRADIO_TEMP_DIR", str(cache))
    record = tmp_path / "cases" / "waiting" / "4ff2feec_list.csv"
    record.parent.mkdir(parents=True)
    record.write_text("a;b\n", encoding="utf-8")
    served = Path(page._served(record, "list.csv"))
    assert served.name == "list.csv" and cache in served.parents and served.read_bytes() == record.read_bytes() and record.exists()
    assert Path(page._served(record)).name == "4ff2feec_list.csv"


@pytest.mark.parametrize("lang, all_label, more, of", [("nl", "Alles selecteren (100)", "Toon nog 153 taken", "100 van 253"),
                                                       ("en", "Select all (100)", "Show 153 more tasks", "100 of 253")])
def test_the_numbers_say_what_is_drawn_and_what_there_is(tmp_path, madeup_out, lang, all_label, more, of):
    from aid.tests.test_hand_tab import pricelist_page
    from aid.tests.test_round2_other_tabs import handler
    page = pricelist_page(tmp_path / "page", madeup_out)[0]
    held = world(tmp_path, [f"E{i};KM-{i:04d};10,00;EUR;ST" for i in range(1, 4)])
    text = "SKU;Price\nKM-0001;10,40\n" + "".join(f"ZZ-{i:04d};1,00\n" for i in range(250)) + "ZZ-T250;op aanvraag\n"
    state = view(tmp_path, held, text, lang)[2]
    shown = handler(page, "pricelist_choices_shown")(state, lang)
    assert len(shown[2]["choices"]) == 100 and of in shown[2]["label"] and shown[6]["value"] == all_label
    assert handler(page, "pricelist_more_tasks")(state, lang)[0]["value"] == more
    ticked, carry = handler(page, "pricelist_tasks_all")(state, [], False, False)
    assert len(ticked) == 100                                                     # the number on the button is what a press ticks
    box, button, flag, every = handler(page, "pricelist_tasks_expanded")(state, lang)
    assert len(box["choices"]) == 253 and flag is True and button["visible"] is False and "253" in every["value"] and "100" not in every["value"]
    assert len(handler(page, "pricelist_tasks_all")(state, [], False, True)[0]) == 253


# --- prices per another quantity ---

PER_HEAD = "SKU;Price;Per\n"
PER_COLUMNS = {"item_code": "SKU", "price": "Price", "basis": "Per"}
PIECE = pp.ListOptions(per_piece=True)


def per_world(folder: Path, old: tuple = ("1,20", "0,50", "3,00")):
    return world(folder, [f"E{n};KM-{n};{price};EUR;ST" for n, price in enumerate(old, 1)])


def per_view(folder: Path, held, rows: str, options=None, lang="nl"):
    return view(folder, held, PER_HEAD + rows, lang, columns=PER_COLUMNS, options=options)


def test_without_the_tick_a_price_per_100_stays_refused_and_the_note_names_the_tick(tmp_path):
    held = per_world(tmp_path)
    table, note, state = per_view(tmp_path, held, "KM-1;125,00;100\nKM-2;55,00;100\nKM-3;3,10;\n")
    assert list(state["eligible"]) == ["E3"] and state["per_other"] == 2
    assert "**2 rijen met een prijs per ander aantal zijn niet vergeleken.**" in note
    assert "\"Prijzen per ander aantal (bijvoorbeeld per 100) omrekenen naar een prijs per stuk\" aan" in note
    assert "om deze rijen mee te nemen" in note
    english = per_view(tmp_path, held, "KM-1;125,00;100\n", lang="en")[1]
    assert "**1 row with a price per another quantity was not compared.**" in english
    assert "Tick \"Convert prices per another quantity (for example per 100) to a price per piece\"" in english


def test_with_the_tick_a_price_is_compared_per_piece_and_the_row_says_what_it_was(tmp_path):
    held = per_world(tmp_path)
    rows = "KM-1;125,00;100\nKM-2;550;per 1000\nKM-3;3,10;1\n"
    table, note, state = per_view(tmp_path, held, rows, PIECE)
    shown = rows_of(table)
    assert shown["E1 / KM-1"][2] == "1,25 EUR · omgerekend van 125,00 per 100"
    assert shown["E2 / KM-2"][2] == "0,55 EUR · omgerekend van 550,00 per 1000"
    assert shown["E3 / KM-3"][2] == "3,10 EUR" and state["per_other"] == 0 and "per ander aantal" not in note
    assert {code: row[1] for code, row in state["eligible"].items()} == {"E1": "1.25", "E2": "0.55", "E3": "3.10"}
    english = rows_of(per_view(tmp_path, held, rows, PIECE, "en")[0])
    assert english["E1 / KM-1"][2] == "1.25 EUR · converted from 125.00 per 100"


def test_a_price_that_does_not_come_out_in_five_decimals_or_a_basis_that_cannot_be_read_is_refused(tmp_path):
    held = per_world(tmp_path)
    table, _, state = per_view(tmp_path, held, "KM-1;1,00;3\nKM-2;0,123456;10\nKM-3;3,00;doos\n", PIECE)
    shown = rows_of(table)
    assert not state["eligible"]
    for code in ("E1 / KM-1", "E2 / KM-2"):
        assert shown[code][4].startswith("Prijs per stuk komt niet uit (meer dan vijf decimalen)"), shown[code]
    assert shown["E3 / KM-3"][4].startswith("prijs per ander aantal")
    # exactly five decimals come out, and nothing is rounded
    table, _, state = per_view(tmp_path, held, "KM-2;500,01;1000\n", PIECE)
    assert state["eligible"]["E2"][1] == "0.50001"


def test_a_unit_or_a_title_that_says_the_same_basis_does_not_stop_the_conversion(tmp_path):
    held = per_world(tmp_path)
    text = "SKU;Prijs per 100;Per;Eenheid\nKM-1;125,00;100;100 st\nKM-2;55,00;100;doos\n"
    table, _, state = view(tmp_path, held, text, columns={"item_code": "SKU", "price": "Prijs per 100", "basis": "Per"}, options=PIECE)
    assert list(state["eligible"]) == ["E1"]
    assert rows_of(table)["E2 / KM-2"][4].startswith("Controleer eenheid of staffel")


def test_a_discount_is_taken_from_the_price_per_piece(tmp_path):
    held = per_world(tmp_path)
    table, _, state = per_view(tmp_path, held, "KM-1;125,00;100\n", pp.ListOptions(per_piece=True, fixed_discount="10"))
    assert state["eligible"]["E1"][1] == "1.13"
    assert rows_of(table)["E1 / KM-1"][2] == "1,25 min 10 % = 1,13 EUR · omgerekend van 125,00 per 100"


def test_the_record_and_the_evidence_hold_the_printed_price_the_basis_and_the_buyers_choice(tmp_path):
    held = per_world(tmp_path)
    path = tmp_path / "list.csv"
    path.write_text(PER_HEAD + "KM-1;125,00;100\nKM-3;3,10;\n", encoding="utf-8")
    table, _, state = r.inspect_list(path, "Kmart", held, PER_COLUMNS, tmp_path, NOW, "nl", options=PIECE)
    r.prepare(path, tmp_path, state, ["E1", "E3"], [], True, NOW, "nl")
    log = (tmp_path / "pricelists" / f"{NOW:%Y-%m-%d}" / "write_log.jsonl").read_text(encoding="utf-8").splitlines()
    evidence = {line["op"]["article_code"]: line["evidence"] for line in map(json.loads, log)}
    assert evidence["E1"]["per_piece"] == {"printed_price": "125.00", "basis": "100", "asked_by_buyer": True}
    assert "per_piece" not in evidence["E3"]
    record = pl.compared(tmp_path)[0]
    assert record.converted == {"E1": ["125.00", "100"]}
    saved = next((tmp_path / "pricelists").rglob("comparison_*.csv")).read_bytes().decode("utf-8-sig")
    assert "omgerekend van 125,00 per 100" in saved
    other = tmp_path / "other"
    put_on_the_list(other)
    assert '"converted"' not in (other / "pricelists" / "record.jsonl").read_text(encoding="utf-8")


def test_exact_that_holds_the_price_per_100_is_told_and_nothing_can_be_ticked(tmp_path):
    held = per_world(tmp_path, ("120,00", "50,00", "300,00"))
    rows = "KM-1;125,00;100\nKM-2;55,00;100\nKM-3;310,00;100\n"
    _, note, state = per_view(tmp_path, held, rows, PIECE)
    assert not state["eligible"] and note.count("Exact lijkt deze prijzen per 100 te bevatten") == 1 and state["warnings"] >= 1
    assert "Exact seems to hold these prices per 100" in per_view(tmp_path, held, rows, PIECE, "en")[1]
    # one article far off among others is no such list
    held = per_world(tmp_path / "one", ("1,20", "50,00", "3,00"))
    assert "Exact lijkt" not in per_view(tmp_path / "one", held, "KM-1;125,00;100\nKM-2;55,00;100\nKM-3;310,00;100\n", PIECE)[1]


def test_prices_per_100_in_the_made_up_lists(lists):
    made, held, root = lists
    for name in ("per_100_converted", "mixed_basis"):
        found, note = shapes_run.run_shape(made[name], root, held)
        counts = shapes_run.classify(made[name], found)
        assert (counts["right"], counts["wrong"]) == (10, 0), (name, found, note)


@pytest.mark.parametrize("price, told", [("1.255", True), ("1.2550", True), ("1.25", False), ("1.250", False), ("3", False)])
def test_a_row_to_enter_says_that_exact_may_round_three_decimals(tmp_path, price, told):
    change = Change(ids=["a"], kind="article_price", po_number="", version=None, line_id=None, article_code="E1", old_value="1.20", new_value=price,
                    case_ids=["c"], rule_id="P01", prepared_at="2026-12-22T10:00:00", asked_at="2026-12-22T10:00:00", state="open")
    for lang, words in (("nl", "Exact kan deze prijs afronden"), ("en", "Exact may round this price")):
        assert (words in hand_list.row_text(change, tmp_path, lang)) is told


# --- prices per another quantity, on the page ---

def on_page(tmp_path, madeup_out):
    """The page with the export of the supplier S01 filed, and a made-up list with prices per 100."""
    page, d, clock = pricelist_page(tmp_path, madeup_out)
    filed(page, tmp_path, "S01")
    clock.later(1)
    path = tmp_path / "per.csv"
    path.write_text("Artikel;Prijs;Per\nKM-1001;1270,00;100\nKM-1002;840,00;100\n", encoding="utf-8")
    return page, d, str(path)


FIELDS = ("Artikel", "Prijs", "Per", "", "")


def extras(per_piece=False, fixed=""):
    return ("", None, "", "", "", fixed, "", per_piece)


def shown_on_page(page, path, detailed, *more, language="nl"):
    return called(page, "pricelist_shown", PRICELIST_SHOWN, path, "S01", *FIELDS, language, detailed, *more)


def test_the_plain_comparison_names_the_tick_for_the_rows_it_left_out(tmp_path, madeup_out):
    page, _, path = on_page(tmp_path, madeup_out)
    note = shown_on_page(page, path, False, *extras())["note"]
    assert "**2 rijen met een prijs per ander aantal zijn niet vergeleken.**" in note


@pytest.mark.parametrize("more", [extras(per_piece=True), extras(fixed="10")])
def test_a_choice_that_only_the_full_comparison_knows_is_never_left_out(tmp_path, madeup_out, more):
    page, _, path = on_page(tmp_path, madeup_out)
    if not more[-1]:                                 # the fixed discount on a list with prices per piece
        Path(path).write_text("Artikel;Prijs;Per\nKM-1001;13,00;\n", encoding="utf-8")
    view = shown_on_page(page, path, False, *more)
    assert "eligible" in view["viewed"] and view["viewed"]["eligible"]["KM-1001"][1] == ("12.70" if more[-1] else "11.70")


def test_the_tick_is_offered_with_a_basis_column_and_remembered_for_the_supplier(tmp_path, madeup_out):
    page, d, path = on_page(tmp_path, madeup_out)

    def offered(basis, value=False, viewed=None, list_now=path):
        return handler(page, "pricelist_per_offered")(list_now, "S01", basis, value, viewed)

    def chosen(list_now=path):
        return handler(page, "pricelist_per_kept")(list_now, "S01", "Per")

    assert offered("Per") == {"__type__": "update", "visible": True} and offered("")["visible"] is False
    assert offered("", value=True)["visible"] is True and offered("", viewed={"per_other": 2})["visible"] is True
    assert offered("Per", list_now=str(tmp_path / "x.pdf"))["visible"] is False and offered("Per", list_now=None)["visible"] is False
    assert chosen() == {"__type__": "update", "value": False, "visible": True}
    view = shown_on_page(page, path, True, *extras(per_piece=True))
    done = called(page, "pricelist_carried_out", CARRIED_OUT, path, "S01", *FIELDS, view["viewed"], "nl",
                  list(view["viewed"]["eligible"]), [], True, *extras(per_piece=True))
    assert done["note"].startswith("2 prijswijzigingen"), done["note"]
    assert chosen() == {"__type__": "update", "value": True, "visible": True}
    assert pl.kept_columns(d.settings.cases_root)["S01"]["per_piece"] == "1"


# --- the handlers in the order the browser fires them ---

class Form:
    """The fields of the tab as the browser holds them: each handler's update of a value goes into them, and the next handler gets
    what they hold then. No handler of an input of a field is called for a value the page set itself, as in the browser."""
    COLUMNS = ("code", "price", "basis", "from", "to")
    OFFERED = (*COLUMNS, "header", "sheet", "more", "qty", "disc", "note", "remember", "list_from", "list_to", "put")
    EXTRAS = ("header", "sheet", "qty", "at_qty", "disc", "fixed", "day", "per", "list_from", "list_to")

    def __init__(self, page, path: Path):
        self.page, self.path, self.note = page, str(path), ""
        self.values = {name: "" for name in (*self.COLUMNS, *self.EXTRAS)} | {"sheet": None, "per": False, "put": ("", "")}

    def run(self, name: str, *args) -> list:
        return list(handler(self.page, name)(*args))

    def take(self, names: tuple, outputs: list) -> None:
        for name, output in zip(names, outputs, strict=True):
            if name == "note":
                if isinstance(output, str):
                    self.note = output
            elif isinstance(output, str):
                self.values[name] = output
            elif name == "put" and isinstance(output, tuple):
                self.values[name] = output
            elif isinstance(output, dict) and "value" in output:
                self.values[name] = output["value"]

    def extras(self) -> list:
        return [self.values[name] for name in self.EXTRAS]

    def more(self) -> list:
        """The fields, no answer about a discount, and the days that the page itself put in the two fields of the days."""
        return [*self.extras(), None, self.values["put"]]

    def choose_file(self) -> None:
        self.take(self.COLUMNS, self.run("pricelist_file_chosen", self.path, "S01", "nl", True)[:5])
        self.take((*self.OFFERED, "at_qty", "fixed", "day"), self.run("pricelist_list_options", self.path, "S01", "nl", True))

    def choose_sheet(self, name: str) -> None:
        self.values["sheet"] = name
        self.take(self.OFFERED, self.run("pricelist_sheet_chosen", self.path, "S01", "nl", True, *self.more()))

    def view(self) -> dict:
        columns = [self.values[name] for name in self.COLUMNS]
        return called(self.page, "pricelist_shown", PRICELIST_SHOWN, self.path, "S01", *columns, "nl", True, *self.extras())


def browser_form(tmp_path, madeup_out, name: str) -> tuple:
    page, d, clock = pricelist_page(tmp_path, madeup_out)
    made = {shape.name: shape for shape in shapes.make_all(tmp_path / "lists")}
    called(page, "prices_filed", PRICES_FILED, str(tmp_path / "lists" / "exact.csv"), "S01", "nl", None)
    clock.later(1)
    return Form(page, made[name].path), made


@pytest.mark.parametrize("name, sheet, header, price", [("title_block", None, "4", None), ("cover_sheet", "Prijzen", "", None),
                                                        ("two_row_titles", None, "2", "netto"), ("german", None, "", None)])
def test_the_list_is_viewed_with_the_values_the_page_filled(tmp_path, madeup_out, name, sheet, header, price):
    form, _ = browser_form(tmp_path, madeup_out, name)
    form.choose_file()
    if sheet:
        form.choose_sheet(sheet)
    assert form.values["header"] == header and form.values["code"] == "Artikelnummer", (form.values, form.note)
    if price:                                        # two columns of prices: the buyer points out which
        form.values["price"] = price
    view = form.view()
    assert len((view["viewed"] or {}).get("eligible", {})) == 10, view["note"]
    if header:
        assert "rij " + header in form.note


def test_a_sheet_whose_titles_stand_in_a_later_row_fills_them_too_and_a_typed_row_without_titles_is_still_refused(tmp_path, madeup_out):
    form, _ = browser_form(tmp_path, madeup_out, "german")
    rows = [["Artikelnummer", "Nettoprijs"], *[[code, price] for code, price in zip(shapes.CODES, shapes.NEW)]]
    path = shapes._book(tmp_path / "lists" / "later.xlsx", {"Voorblad": [["Kmart"]], "Prijzen": [["Prijslijst 2027"], [], *rows]})
    form.path = str(path)
    form.choose_file()
    form.choose_sheet("Prijzen")
    assert (form.values["header"], form.values["code"], form.values["price"]) == ("3", "Artikelnummer", "Nettoprijs")
    assert len(form.view()["viewed"]["eligible"]) == 10
    form.values["header"] = "2"                      # the buyer types a row himself that holds no titles
    form.take(Form.OFFERED, form.run("pricelist_options_offered", form.path, "S01", "nl", True, *form.more()))
    assert (form.values["header"], form.values["code"], form.values["price"]) == ("2", "", "") and "rij" in form.note
    assert form.view()["viewed"] is None
    form.values["header"] = "3"                      # the right row: the columns are filled, and the sentence that asked for the row is over
    form.take(Form.OFFERED, form.run("pricelist_options_offered", form.path, "S01", "nl", True, *form.more()))
    assert (form.values["code"], form.values["price"], form.note) == ("Artikelnummer", "Nettoprijs", "")


def test_a_list_whose_titles_are_not_found_keeps_no_column_of_the_list_before(tmp_path, madeup_out):
    """The link "Meer keuzes" says how many of its fields are filled: a column that the list before had is none of them."""
    form, _ = browser_form(tmp_path, madeup_out, "title_block")
    form.path = str(shapes._book(tmp_path / "lists" / "letter.xlsx", {"Blad1": [["Prijzen van Kmart"], [], ["Nummer", "Naam", "Bedrag"], ["KM-0001", "Lager", 4.2]]}))
    form.values.update(qty="Vanaf aantal", disc="Korting %")
    form.choose_file()
    assert "**" in form.note and (form.values["qty"], form.values["disc"]) == ("", "")


def test_the_two_presses_about_a_later_day_go_with_the_view(tmp_path, madeup_out):
    """To compare on the first day and to keep the list are about the comparison that is shown: once a field was changed there is none, and a
    press that would do nothing is not offered (the wiring is in test_pricelist_page.py)."""
    form, _ = browser_form(tmp_path, madeup_out, "title_block")
    gone = form.run("pricelist_buttons_gone", None)
    assert [one["visible"] for one in gone] == [False, False]
    assert all("visible" not in one for one in form.run("pricelist_buttons_gone", {"start": "2027-01-01"}))


def test_another_supplier_keeps_the_columns_of_a_list_with_its_titles_in_a_later_row(tmp_path, madeup_out):
    form, _ = browser_form(tmp_path, madeup_out, "title_block")
    form.choose_file()
    form.take(Form.COLUMNS, form.run("pricelist_supplier_chosen", "S02", form.path, "nl", True)[2:7])
    form.take(Form.OFFERED, form.run("pricelist_options_offered", form.path, "S02", "nl", True, *form.more()))      # chained after it
    assert (form.values["header"], form.values["code"], form.values["price"]) == ("4", "Artikelnummer", "Nettoprijs")


# --- the day of the list as a whole (the second reader, group 1) ---

PLAIN = ["Artikelnummer", "Omschrijving", "Nettoprijs"]
ARTICLE_ROWS = [[code, name, float(new)] for code, name, new in zip(shapes.CODES, shapes.NAMES, shapes.NEW)]


def ten(tmp_path, rows: list[list], columns: dict | None = None, options=None, name="x.xlsx"):
    """The full comparison of a made-up list of the ten articles, its columns filled as the page fills them: (table, note, state)."""
    held = shapes_run.start(tmp_path / "root")
    path = cells(tmp_path / name, rows) if isinstance(rows, list) else rows
    if columns is None:
        head = pp.list_titles(path, options)
        columns = r.auto(head, pp.columns_for(head, None))
        columns = {column: title for column, title in columns.items() if title}
    return r.inspect_list(path, "Kmart", held, columns, tmp_path / "root", NOW, "nl", options=options)


@pytest.mark.parametrize("title", ["Ingangsdatum", "Ingaande per", "Geldig per", "geldig van", "Per datum", "Gültig ab", "Gueltig ab",
                                   "Gültig von", "Effective date", "Start date", "Startdatum", "Valid as of", "Prijs per datum"])
def test_a_title_of_a_first_day_is_taken(tmp_path, title):
    _, note, state = ten(tmp_path, [[*PLAIN, title], *[[*row, "01-01-2027"] for row in ARTICLE_ROWS]])
    assert not state["eligible"] and "01-01-2027" in note


@pytest.mark.parametrize("title", ["Geldig t/m", "Geldig tot en met", "Geldig tm", "Einddatum", "Vervaldatum", "Gültig bis", "Gueltig bis",
                                   "Valid until", "Valid through", "End date", "Expiry date"])
def test_a_title_of_a_last_day_is_taken(tmp_path, title):
    _, note, state = ten(tmp_path, [[*PLAIN, title], *[[*row, "31-12-2025"] for row in ARTICLE_ROWS]])
    assert not state["eligible"] and "verlopen" in note


@pytest.mark.parametrize("line", ["Geldig vanaf 1 januari 2027", "Prijzen per 01-01-2027", "Gültig ab 01.01.2027", "Valid from 2027-01-01",
                                  "Effective January 2027", "Deze prijzen gaan in: ingaande 1-1-2027"])
def test_a_first_day_above_the_titles_counts_for_every_row_and_is_named(tmp_path, line):
    _, note, state = ten(tmp_path, [["Prijslijst"], [line], [], PLAIN, *ARTICLE_ROWS], options=pp.ListOptions(header_row=4))
    assert not state["eligible"] and "**Geldig vanaf 01-01-2027** (rij 2 van het bestand)" in note, note
    assert state["start"] == "2027-01-01"


@pytest.mark.parametrize("line", ["Datum: 01-03-2027", "Afgedrukt op 01-03-2027", "Offerte 2027-03-01", "Prijslijst 2027", "Prijzen per 100 stuks"])
def test_a_date_of_the_letter_counts_for_nothing(tmp_path, line):
    _, note, state = ten(tmp_path, [[line], [], PLAIN, *ARTICLE_ROWS], options=pp.ListOptions(header_row=3))
    assert len(state["eligible"]) == 10, note


def test_a_last_day_above_the_titles_that_has_passed_offers_nothing(tmp_path):
    _, note, state = ten(tmp_path, [["Deze prijzen zijn geldig t/m 31-12-2025"], [], PLAIN, *ARTICLE_ROWS], options=pp.ListOptions(header_row=3))
    assert not state["eligible"] and "31-12-2025" in note


@pytest.mark.parametrize("title, day", [("Prijs per 01-01-2027", "01-01-2027"), ("Nettoprijs 2027", "01-01-2027"),
                                        ("Prijs per 2027", "01-01-2027"), ("Prijs per 15-01-2027", "15-01-2027")])
def test_a_day_or_a_later_year_in_the_price_title_is_the_first_day_and_no_quantity(tmp_path, title, day):
    rows = [["Artikelnummer", "Omschrijving", title], *ARTICLE_ROWS]
    table, note, state = ten(tmp_path, rows, {"item_code": "Artikelnummer", "price": title})
    assert not state["eligible"] and day in note and all("eenheid of staffel" not in row[4] for row in table["data"]), note
    # the buyer sets it right: the list holds from today
    assert len(ten(tmp_path / "set", rows, {"item_code": "Artikelnummer", "price": title},
                   pp.ListOptions(list_from="22-12-2026"), name="y.xlsx")[2]["eligible"]) == 10


@pytest.mark.parametrize("title", ["Prijs per 30-11-2026", "Prijs per 1 januari 2026", "Nettoprijs 2026"])
def test_a_day_of_the_past_in_the_title_refuses_nothing(tmp_path, title):
    state = ten(tmp_path, [["Artikelnummer", "Omschrijving", title], *ARTICLE_ROWS], {"item_code": "Artikelnummer", "price": title})[2]
    assert len(state["eligible"]) == 10


@pytest.mark.parametrize("lead, column", [(["Geldig vanaf 01-01-2027"], False), ([], True)])
def test_a_pdf_has_its_first_day_from_above_the_table_or_from_its_column(tmp_path, lead, column):
    sheet = canvas.Canvas(str(tmp_path / "d.pdf"))
    for k, line in enumerate(lead):
        sheet.drawString(50, 810 - 14 * k, line)
    head = ["Artikelnummer", "Omschrijving", "Nettoprijs"] + (["Geldig vanaf"] if column else [])
    for y, values in [(760, head)] + [(740 - 20 * k, [c, n, p.replace(".", ",")] + (["01-01-2027"] if column else []))
                                      for k, (c, n, p) in enumerate(zip(shapes.CODES, shapes.NAMES, shapes.NEW))]:
        for x, value in zip([50, 160, 330, 440], values):
            sheet.drawString(x, y, value)
    sheet.save()
    _, note, state = ten(tmp_path, tmp_path / "d.pdf", {})
    assert not state["eligible"] and "01-01-2027" in note, note


def test_a_list_that_is_remembered_keeps_the_choices_and_opens_with_them(tmp_path):
    path = cells(tmp_path / "w.xlsx", [["Artikelnummer", "Prijs"], ["KM-1", 1.5]])
    choices = {"columns": {"code": "Artikelnummer", "price": "Prijs"}, "extras": {"fixed": "8"}, "detailed": True}
    list_files.remember_list(tmp_path, "Kmart", path, "2027-01-01", NOW, {"columns": {}, "extras": {}})
    list_files.remember_list(tmp_path, "Kmart", path, "2027-01-01", NOW, choices)
    [one] = list_files.waiting(tmp_path, date(2027, 1, 1))
    assert one.choices == choices
    old = {"at": "2026-12-22T10:00:00", "supplier": "Kmart", "file": "w.xlsx", "start": "2027-01-01", "sha256": "x", "copy": one.copy}
    (tmp_path / "pricelists" / "waiting" / "waiting.jsonl").write_text(json.dumps(old) + "\n", encoding="utf-8")
    assert list_files.waiting(tmp_path, date(2027, 1, 1))[0].choices is None


# --- before a discount (group 2) and another currency, cells for more rows, hidden ones (group 3) ---

DISCOUNTED = ["Artikelnummer", "Omschrijving", "Prijs", "Korting"]


def book(path: Path, rows: list[list], formats: dict | None = None, merges: tuple = (), hide: tuple = ()) -> Path:
    """A made-up workbook with number formats by cell, merged ranges and hidden rows or columns ("C", 3)."""
    made = Workbook()
    sheet = made.active
    for row in rows:
        sheet.append(row)
    for name, form in (formats or {}).items():
        sheet[name].number_format = form
    for area in merges:
        sheet.merge_cells(area)
    for one in hide:
        (sheet.column_dimensions if isinstance(one, str) else sheet.row_dimensions)[one].hidden = True
    made.save(path)
    return path


def offers(state: dict, price: str) -> bool:
    """Whether the first article of the made-up list is offered at `price`."""
    return D(price) in [D(row[1]) for row in state["eligible"].values()]


def test_a_percentage_format_is_read_as_the_percentage_it_shows(tmp_path):
    rows = [DISCOUNTED, *[[*row, 0.1] for row in ARTICLE_ROWS]]
    path = book(tmp_path / "p.xlsx", rows, {f"D{n}": "0%" for n in range(2, 12)})
    assert [row[3] for row in pp.list_table(path)[1:]] == ["10%"] * 10
    table, _, state = ten(tmp_path, path, {"item_code": "Artikelnummer", "price": "Prijs"}, pp.ListOptions(discount_column="Korting"))
    assert offers(state, "9.36") and len(state["eligible"]) == 10


def test_a_plain_number_below_one_in_a_discount_column_is_refused_with_what_it_would_mean(tmp_path):
    rows = [DISCOUNTED, *[[*row, 0.1] for row in ARTICLE_ROWS]]
    table, note, state = ten(tmp_path, rows, {"item_code": "Artikelnummer", "price": "Prijs"}, pp.ListOptions(discount_column="Korting"))
    assert not state["eligible"] and "0,1 % of 10 %" in note


@pytest.mark.parametrize("cell, asks", [("10", True), ("10%", True), ("", False), ("0", False), ("0%", False), ("-", False)])
def test_a_discount_column_that_is_not_applied_offers_nothing_until_the_buyer_chose(tmp_path, cell, asks):
    rows = [DISCOUNTED, *[[*row, cell] for row in ARTICLE_ROWS]]
    table, note, state = ten(tmp_path, rows, {"item_code": "Artikelnummer", "price": "Prijs"})
    assert bool(state["discount_ask"]) is asks and len(state["eligible"]) == (0 if asks else 10), note
    if not asks:
        return
    assert note.count("Deze lijst noemt een korting") == 1 and "kolom Korting" in note
    for choice, price in (("net", "10.40"), ("apply", "9.36")):
        state = ten(tmp_path / choice, rows, {"item_code": "Artikelnummer", "price": "Prijs"}, pp.ListOptions(discount_choice=choice), name=choice + ".xlsx")[2]
        assert offers(state, price) and not state["discount_ask"]


def test_a_discount_line_above_the_titles_asks_the_same(tmp_path):
    rows = [["Op deze prijzen 10% korting"], [], PLAIN, *ARTICLE_ROWS]
    state = ten(tmp_path, rows, options=pp.ListOptions(header_row=3))[2]
    assert not state["eligible"] and state["discount_ask"]
    state = ten(tmp_path / "a", rows, options=pp.ListOptions(header_row=3, discount_choice="apply"), name="a.xlsx")[2]
    assert offers(state, "9.36")


def made_pdf(path: Path, head: list, values: list, lead: tuple = (), second_page: bool = False) -> Path:
    sheet = canvas.Canvas(str(path))
    for k, line in enumerate(lead):
        sheet.drawString(50, 810 - 14 * k, line)
    half = 5 if second_page else len(values)
    for page in (values[:half], values[half:]):
        if not page:
            continue
        for y, row in [(760, head), *[(740 - 20 * k, row) for k, row in enumerate(page)]]:
            for x, value in zip([50, 160, 330, 440], row):
                sheet.drawString(x, y, value)
        sheet.showPage()
    sheet.save()
    return path


def test_a_pdf_with_a_discount_column_asks_and_applies_it(tmp_path):
    values = [[c, n, p.replace(".", ","), "10%"] for c, n, p in zip(shapes.CODES, shapes.NAMES, shapes.NEW)]
    path = made_pdf(tmp_path / "k.pdf", DISCOUNTED, values)
    state = ten(tmp_path, path, {})[2]
    assert not state["eligible"] and state["discount_ask"]
    state = ten(tmp_path / "a", path, {}, pp.ListOptions(discount_choice="apply"))[2]
    assert offers(state, "9.36")


def test_the_currency_of_the_first_page_of_a_pdf_holds_for_the_later_pages(tmp_path, monkeypatch):
    monkeypatch.setattr(r, "rates", lambda: ("2026-12-21", {"EUR": D(1), "USD": D("1.10")}))
    values = [[c, n, p.replace(".", ",")] for c, n, p in zip(shapes.CODES, shapes.NAMES, shapes.NEW)]
    path = made_pdf(tmp_path / "u.pdf", PLAIN, values, lead=("All prices in USD",), second_page=True)
    table, note, state = ten(tmp_path, path, {})
    assert all("USD" in row[2] for row in table["data"])


@pytest.mark.parametrize("titles", [("Prijs", "Uw prijs"), ("Brutoprijs", "Netto prijs excl. BTW"), ("Preis", "Netto-Preis EUR/Stk"),
                                    ("Price", "Your price"), ("Prijs", "Nieuwe prijs excl.")])
def test_beside_a_net_or_new_title_no_price_is_chosen_by_itself(titles):
    assert not r.auto(["Artikelnummer", *titles], {}).get("price")
    assert r.auto(["Artikelnummer", "Nettoprijs", "Brutoprijs"], {})["price"] == "Nettoprijs"
    assert r.auto(["Artikelnummer", "Prijs", "Netto gewicht"], {})["price"] == "Prijs"


@pytest.mark.parametrize("header_row", [None, 1, 2])
def test_titles_over_two_rows_merged_downwards_keep_the_code_column(tmp_path, header_row):
    rows = [["Artikelnummer", "Omschrijving", "Prijs 2027", None], [None, None, "bruto", "netto"],
            *[[c, n, float(p) + 1, float(p)] for c, n, p in zip(shapes.CODES, shapes.NAMES, shapes.NEW)]]
    path = book(tmp_path / "m.xlsx", rows, merges=("A1:A2", "B1:B2", "C1:D1"))
    assert pp.list_titles(path, pp.ListOptions(header_row=header_row)) == ["Artikelnummer", "Omschrijving", "Prijs 2027 / bruto", "Prijs 2027 / netto"]


def test_a_value_merged_over_rows_counts_for_each_of_them(tmp_path):
    path = book(tmp_path / "g.xlsx", [DISCOUNTED, *[[*row, 10 if k == 0 else None] for k, row in enumerate(ARTICLE_ROWS)]], merges=("D2:D11",))
    assert [row[3] for row in pp.list_table(path)[1:]] == ["10"] * 10
    path = book(tmp_path / "c.xlsx", [PLAIN, ["KM-1", "a", 1.5], [None, "b", 2.5]], merges=("A2:A3",))
    assert [row[0] for row in pp.list_table(path)[1:]] == ["KM-1", "KM-1"]                       # two prices: refused, not guessed


@pytest.mark.parametrize("form", ["[$$-409]#,##0.00", "[$USD] #,##0.00", '"$"#,##0.00'])
def test_the_currency_of_the_number_format_counts(tmp_path, monkeypatch, form):
    monkeypatch.setattr(r, "rates", lambda: ("2026-12-21", {"EUR": D(1), "USD": D("1.10")}))
    path = book(tmp_path / "f.xlsx", [PLAIN, *ARTICLE_ROWS], {f"C{n}": form for n in range(2, 12)})
    table, note, _ = ten(tmp_path, path)
    assert all("USD" in row[2] for row in table["data"]), note


@pytest.mark.parametrize("line, title", [("All prices in USD", "Nettoprijs"), ("", "Prijs USD"), ("", "Price ($)")])
def test_the_currency_above_the_titles_or_in_the_price_title_counts(tmp_path, monkeypatch, line, title):
    monkeypatch.setattr(r, "rates", lambda: ("2026-12-21", {"EUR": D(1), "USD": D("1.10")}))
    rows = [*([[line], []] if line else []), ["Artikelnummer", "Omschrijving", title], *ARTICLE_ROWS]
    table, note, _ = ten(tmp_path, rows, {"item_code": "Artikelnummer", "price": title}, pp.ListOptions(header_row=3 if line else None))
    assert all("USD" in row[2] for row in table["data"]), note


def test_two_currencies_in_one_file_offer_nothing(tmp_path):
    path = book(tmp_path / "t.xlsx", [["All prices in USD"], [], PLAIN, *ARTICLE_ROWS], {f"C{n}": "£#,##0.00" for n in range(4, 14)})
    _, note, state = ten(tmp_path, path, options=pp.ListOptions(header_row=3))
    assert not state["eligible"] and "meer dan één valuta" in note


def test_a_line_that_names_two_currencies_at_once_is_told_without_empty_brackets(tmp_path):
    path = book(tmp_path / "t.xlsx", [["Alle prijzen in EUR of USD"], [], PLAIN, *ARTICLE_ROWS])
    _, note, state = ten(tmp_path, path, options=pp.ListOptions(header_row=3))
    assert not state["eligible"] and "**De lijst noemt meer dan één valuta.**" in note and "()" not in note


def test_hidden_columns_are_not_chosen_and_hidden_rows_not_offered(tmp_path, madeup_out):
    rows = [["Artikelnummer", "Omschrijving", "Nettoprijs", "Netto EUR"], *[[*row, row[2] + 1] for row in ARTICLE_ROWS]]
    path = book(tmp_path / "h.xlsx", rows, hide=("C", 11))
    _, note, state = ten(tmp_path, path, {"item_code": "Artikelnummer", "price": "Netto EUR"})
    assert len(state["eligible"]) == 9 and "**1 verborgen rij**" in note
    page, d, clock = pricelist_page(tmp_path / "page", madeup_out)
    fields = handler(page, "pricelist_file_chosen")(str(path), "S01", "nl", True)
    assert fields[1]["value"] != "Nettoprijs" and ("Nettoprijs (verborgen)", "Nettoprijs") in fields[1]["choices"]


# --- small things (group 4) ---


def test_a_row_without_a_price_and_without_a_digit_in_its_code_cell_is_text(tmp_path):
    rows = [PLAIN, *ARTICLE_ROWS, ["Artikelnummer", "Omschrijving", "Nettoprijs"], ["Voorwaarden"], ["Kmart BV"]]
    table, note, state = ten(tmp_path, rows)
    assert "**Niet in de Exact-export** 0" in note and not any(one["kind"] == "new" for one in state["checks"].values())


def test_a_workbook_with_a_password_says_so(tmp_path):
    path = tmp_path / "w.xlsx"
    path.write_bytes(bytes.fromhex("D0CF11E0A1B11AE1") + b"\0" * 600)
    with pytest.raises(pp.ListRefused) as refused:
        pp.list_titles(path)
    assert "wachtwoord" in pp.refusal_text(refused.value, "w.xlsx", "nl")


def formula_book(path: Path, form: str) -> Path:
    """The ten articles with a price that a formula gives, its cached value with more decimals than the format shows."""
    book(path, [PLAIN, *ARTICLE_ROWS], {f"C{n}": form for n in range(2, 12)})
    return cached(path, {f"C{n}": (f"{float(p) - 0.00025:.5f}*1", f"{float(p) - 0.00025:.5f}") for n, p in enumerate(shapes.NEW, 2)})


def cached(path: Path, cells_: dict) -> Path:
    """A formula with its last value in each cell, as Excel saves it (openpyxl writes a formula without one)."""
    import re
    import zipfile

    with zipfile.ZipFile(path) as old:
        parts = {name: old.read(name) for name in old.namelist()}
    text = parts["xl/worksheets/sheet1.xml"].decode()
    for name, (formula, value) in cells_.items():
        text, found = re.subn(rf'<c r="{name}"([^>]*?) t="n"><v>[^<]*</v></c>', rf'<c r="{name}"\1><f>{formula}</f><v>{value}</v></c>', text)
        assert found == 1, name
    parts["xl/worksheets/sheet1.xml"] = text.encode()
    with zipfile.ZipFile(path, "w") as new:
        for name, data in parts.items():
            new.writestr(name, data)
    return path


def test_a_formula_with_more_decimals_than_shown_is_offered_as_shown_and_the_table_names_both(tmp_path):
    table, note, state = ten(tmp_path, formula_book(tmp_path / "f.xlsx", "0.00"))
    assert offers(state, "10.40") and all(D(row[1]).as_tuple().exponent >= -2 for row in state["eligible"].values())
    assert any("10,39975 getoond als 10,40" in row[2] for row in table["data"]), table["data"]


def test_a_formula_shown_without_two_decimals_is_refused_with_both_values(tmp_path):
    table, note, state = ten(tmp_path, formula_book(tmp_path / "f.xlsx", "0"))
    assert not state["eligible"] and any("10,39975" in row[2] + row[4] and "10" in row[2] for row in table["data"])


def test_typed_prices_with_four_decimals_stay_as_they_are(tmp_path):
    path = book(tmp_path / "t.xlsx", [PLAIN, *[[c, n, p + 0.0025] for c, n, p in ARTICLE_ROWS]], {f"C{n}": "0.00" for n in range(2, 12)})
    assert offers(ten(tmp_path, path)[2], "10.4025")


def test_one_page_unread_is_said_in_the_singular(tmp_path):
    values = [[c, n, p.replace(".", ",")] for c, n, p in zip(shapes.CODES, shapes.NAMES, shapes.NEW)]
    sheet = canvas.Canvas(str(tmp_path / "two.pdf"))
    for y, row in [(760, PLAIN), *[(740 - 20 * k, row) for k, row in enumerate(values)]]:
        for x, value in zip([50, 160, 330], row):
            sheet.drawString(x, y, value)
    sheet.showPage()
    sheet.drawString(50, 760, "Voorwaarden 12,50")
    sheet.showPage()
    sheet.save()
    assert "1 pagina niet gelezen" in ten(tmp_path, tmp_path / "two.pdf", {})[1]


# --- one sentence about a discount, before and after the buyer's answer ---


@pytest.mark.parametrize("options, says", [
    (pp.ListOptions(), "die niet is afgetrokken"),
    (pp.ListOptions(discount_choice="apply"), "De korting uit de kolom Korting is afgetrokken."),
    (pp.ListOptions(discount_choice="net"), "U koos: de prijs is al netto."),
    (pp.ListOptions(discount_column="Korting"), "De korting uit de kolom Korting is afgetrokken."),
    (pp.ListOptions(discount_choice="net", fixed_discount="5"), "De vaste korting van 5 % is afgetrokken.")])
def test_the_note_says_one_thing_about_a_discount(tmp_path, options, says):
    note = ten(tmp_path, [DISCOUNTED, *[[*row, "10"] for row in ARTICLE_ROWS]], {"item_code": "Artikelnummer", "price": "Prijs"}, options)[1]
    assert says in note
    assert "vóór of na korting" not in note and "past een korting nooit zelf toe" not in note and "Andere kolommen" not in note


def test_other_price_columns_are_still_named_beside_the_answer_about_a_discount(tmp_path):
    rows = [[*DISCOUNTED, "Adviesprijs"], *[[*row, "10", 99] for row in ARTICLE_ROWS]]
    note = ten(tmp_path, rows, {"item_code": "Artikelnummer", "price": "Prijs"}, pp.ListOptions(discount_choice="net"))[1]
    assert "Andere kolommen met een prijs: Adviesprijs." in note and "vóór of na korting" not in note
    note = ten(tmp_path / "n", [[*PLAIN, "Adviesprijs"], *[[*row, 99] for row in ARTICLE_ROWS]], name="n.xlsx")[1]
    assert "Andere kolommen met een prijs of korting: Adviesprijs. Geldt de gekozen prijs vóór of na korting?" in note


@pytest.mark.parametrize("twice, says", [(1, "**1 artikel staat meer dan eens"), (2, "**2 artikelen staan meer dan eens")])
def test_articles_with_more_than_one_price_are_told_with_the_way_to_go_on(tmp_path, twice, says):
    rows = [PLAIN, *ARTICLE_ROWS, *[[row[0], row[1], row[2] - 1] for row in ARTICLE_ROWS[:twice]]]
    note = ten(tmp_path, rows)[1]
    assert says in note and "de kolom met het aantal" in note


# --- a price per pack or per pair is not offered as a price per piece ---


def per_pack(title: str, value, times: float = 2) -> list[list]:
    return [[*PLAIN, title], *[[row[0], row[1], round(row[2] * times, 2), value] for row in ARTICLE_ROWS]]


@pytest.mark.parametrize("title, value, says", [
    ("VPE", 2, "Prijs per verpakking?"), ("Verpakkingseenheid", 2, "Prijs per verpakking?"),
    ("Verkoopeenheid", "paar", "Prijs per paar?")])
def test_a_price_that_is_as_many_times_higher_as_the_pack_holds_is_not_offered(tmp_path, title, value, says):
    table, note, state = ten(tmp_path, per_pack(title, value))
    assert not state["eligible"] and says in str(table) and title in note and "2,00 stuks" not in str(table)


@pytest.mark.parametrize("title, value", [("VPE", 10), ("VPE", 1), ("Verkoopeenheid", "st"), ("Verkoopeenheid", "paar")])
def test_a_pack_column_beside_prices_per_piece_holds_nothing_back(tmp_path, title, value):
    assert len(ten(tmp_path, per_pack(title, value, 1))[2]["eligible"]) == 10


def test_the_pack_column_named_as_price_per_and_the_tick_give_the_price_per_piece(tmp_path):
    columns = {"item_code": "Artikelnummer", "price": "Nettoprijs", "basis": "VPE"}
    assert len(ten(tmp_path, per_pack("VPE", 2), columns, pp.ListOptions(per_piece=True))[2]["eligible"]) == 10


def test_the_column_with_the_price_per_is_no_other_price_column(tmp_path):
    rows = [[*PLAIN, "Prijs per"], *[[row[0], row[1], round(row[2] * 100, 2), 100] for row in ARTICLE_ROWS]]
    columns = {"item_code": "Artikelnummer", "price": "Nettoprijs", "basis": "Prijs per"}
    note = ten(tmp_path, rows, columns, pp.ListOptions(per_piece=True))[1]
    assert "Andere kolommen" not in note and "vóór of na korting" not in note


# --- what stands above the table of a PDF, a net column beside a price, a price of three decimals (the last second reader) ---

def lead_list(path: Path, lead: list[str], header: list[str], rows: list[list[str]], xs=(50, 160, 330, 420)) -> Path:
    sheet = canvas.Canvas(str(path))
    for k, line in enumerate(lead):
        sheet.drawString(50, 810 - 14 * k, line)
    for y, values in [(740, header)] + [(720 - 20 * k, row) for k, row in enumerate(rows)]:
        for x, value in zip(xs, values):
            sheet.drawString(x, y, value)
    sheet.save()
    return path


def eight(tmp_path, **more):
    return world(tmp_path, [f"E{i};KM-{i:04d};{10 + i},00;EUR;ST" for i in range(1, 9)])


ROWS_OF_EIGHT = [[f"KM-{i:04d}", "Iets", f"{(10 + i) * 1.05:.2f}".replace(".", ",")] for i in range(1, 9)]


@pytest.mark.parametrize("line", ["Telefon 0231 / 55667-0", "Tel. 010 / 234 56 78", "Tel.: +49 (0) 231 / 100", "Fax 0231 / 50", "Seite 1 / 2",
                                  "Pagina 1 / 10", "BTW NL0012 / 34", "Industrieweg 12 / 14", "Prijslijst 2026 / 2027"])
def test_a_slash_above_the_table_of_a_pdf_is_no_price_break(tmp_path, line):
    held = eight(tmp_path)
    path = lead_list(tmp_path / "l.pdf", ["Verzonnen Armaturen GmbH", line], ["Artikelnummer", "Omschrijving", "Prijs"], ROWS_OF_EIGHT)
    state = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")[2]
    assert len(state["eligible"]) == 8


@pytest.mark.parametrize("line", ["Alle prijzen in EUR / 100", "Preise EUR / 100 Stück", "Prijzen per 100 stuks", "Staffel 10 / 50 / 100", "Preise je Menge 1 / 10 / 25",
                                  "Tel. 010 / 234 56 78, prijzen per 100"])
def test_a_price_for_more_pieces_above_the_table_of_a_pdf_still_offers_nothing(tmp_path, line):
    held = eight(tmp_path)
    path = lead_list(tmp_path / "l.pdf", [line], ["Artikelnummer", "Omschrijving", "Prijs"], ROWS_OF_EIGHT)
    assert not r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")[2]["eligible"]


def test_a_row_of_a_pdf_says_a_thread_size_and_another_says_a_price_for_a_hundred(tmp_path):
    held = eight(tmp_path)
    rows = [[code, "Nippel 1 / 2 inch" if place else "Ring", f"{price} / 100" if not place else price]
            for place, (code, _, price) in enumerate(ROWS_OF_EIGHT)]
    path = lead_list(tmp_path / "l.pdf", [], ["Artikelnummer", "Omschrijving", "Prijs"], rows)
    assert sorted(r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")[2]["eligible"]) == [f"E{i}" for i in range(2, 9)]


@pytest.mark.parametrize("header", [["Item", "Description", "Price", "Net"], ["Artikelnummer", "Omschrijving", "Prijs", "Netto"],
                                    ["Artikelnummer", "Omschrijving", "Prijs", "Uw prijs"]])
def test_a_pdf_with_a_net_column_beside_the_price_never_offers_the_other_one(tmp_path, header):
    held = eight(tmp_path)
    rows = [[code, name, f"{float(price.replace(',', '.')) * 1.5:.2f}", price] for code, name, price in ROWS_OF_EIGHT]
    path = lead_list(tmp_path / "l.pdf", [], header, rows)
    with pytest.raises(ValueError):
        r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")


@pytest.mark.parametrize("title", ["Prijs EUR netto", "Prijs (netto)"])
def test_a_price_title_of_a_pdf_that_says_net_itself_is_read(tmp_path, title):
    held = eight(tmp_path)
    path = lead_list(tmp_path / "l.pdf", [], ["Artikelnummer", "Omschrijving", title], ROWS_OF_EIGHT)
    assert len(r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")[2]["eligible"]) == 8


def test_a_price_below_one_with_three_decimals_in_a_pdf_is_read(tmp_path):
    held = world(tmp_path, ["E1;KM-0001;0,012;EUR;ST", "E2;KM-0002;0,022;EUR;ST", "E3;KM-0003;1,20;EUR;ST"])
    path = lead_list(tmp_path / "l.pdf", [], ["Artikelnummer", "Omschrijving", "Prijs"],
                     [["KM-0001", "Ring", "0,013"], ["KM-0002", "Ring", "0.023"], ["KM-0003", "Ring", "1,250"]])
    eligible = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl")[2]["eligible"]
    assert {code: row[1] for code, row in eligible.items()} == {"E1": "0.013", "E2": "0.023"}            # 1,250 can be 1250


def test_the_sheet_to_type_from_is_offered_once_the_price_lists_stand_on_the_tab(tmp_path, madeup_out):
    """The browser draws no button in a row that does not stand there yet, so that a list put on the list a moment ago had no
    "Prijzen downloaden": the button is read again after the read that shows the row."""
    page = pricelist_page(tmp_path / "page", madeup_out)[0]
    chained = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "prices_downloadable" and f.trigger_after is not None]
    assert [getattr(page.fns[f.trigger_after].fn, "__name__", "") for f in chained] == ["pricelists_opened"]
    [first] = [page.fns[f.trigger_after] for f in chained]
    assert {event for _, event in first.targets} == {"load", "select", "click", "change"}
