"""Tests of the file for Excel that the overviews give (aid/review/excel_file.py): cut at semicolons, a decimal comma, UTF-8 with a byte order
mark, a cell that Excel would read as a formula made text, a negative number left a number, the file written whole or not at all in a folder of its
own; and the two files of the tab "Overzicht", the one of what the assistant did and the one of the figures per supplier, read back with the csv
module and turned into a workbook with openpyxl. All made up under tmp_path."""
import codecs
import csv
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import openpyxl
import pytest

from aid import patient_replace
from aid.review import activity, excel_file, supplier_figures
from aid.review.activity import Period
from aid.review.excel_file import write_table
from aid.review.i18n import STRINGS
from aid.review.supplier_figures import SupplierFigures

NL, EN = STRINGS["nl"], STRINGS["en"]


def read_back(path: Path) -> list[list[str]]:
    """The file as Excel's own reader of a CSV file in Dutch reads it: UTF-8 with the mark, semicolons, the line ends of Windows."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f, delimiter=";"))


# --- the file ---

def test_a_table_is_cut_at_semicolons_with_a_decimal_comma_and_starts_with_the_byte_order_mark(tmp_path):
    path = write_table(tmp_path / "overzichten", "t.csv", ["Naam", "Aantal", "Bedrag", "Dag", "Tijd", "Leeg"],
                       [["S01", 3, Decimal("1234.50"), date(2026, 12, 22), datetime(2026, 12, 22, 9, 30, 15), None],
                        ["S\u00fcd", 0, 2.5, date(2027, 1, 1), datetime(2027, 1, 1, 0, 0), ""]])
    assert path == tmp_path / "overzichten" / "t.csv"
    data = path.read_bytes()
    assert data.startswith(codecs.BOM_UTF8) and data.count(codecs.BOM_UTF8) == 1
    assert data.decode("utf-8-sig") == ("Naam;Aantal;Bedrag;Dag;Tijd;Leeg\r\n"
                                        "S01;3;1234,50;2026-12-22;2026-12-22 09:30:15;\r\n"
                                        "S\u00fcd;0;2,5;2027-01-01;2027-01-01 00:00:00;\r\n")


def test_every_number_is_written_in_full_with_its_decimals_and_without_a_power_of_ten(tmp_path):
    path = write_table(tmp_path, "t.csv", ["x"], [[Decimal("1E+3")], [Decimal("0.00001")], [1e-7], [12345678.9], [Decimal("-0.50")], [True], [10 ** 20]])
    assert [row[0] for row in read_back(path)[1:]] == ["1000", "0,00001", "0,0000001", "12345678,9", "-0,50", "1", str(10 ** 20)]


def test_a_number_that_is_no_number_is_text(tmp_path):
    path = write_table(tmp_path, "t.csv", ["x"], [[float("nan")], [Decimal("Infinity")], [float("-inf")]])
    assert [row[0] for row in read_back(path)[1:]] == ["nan", "Infinity", "'-inf"]


def test_a_text_that_excel_would_read_as_a_formula_is_made_text_and_a_negative_number_stays_a_number(tmp_path):
    cells = ["=1+1", "+31 6 12345678", "-abc", "@SUM(A1)", "\tx", "\rx", "-1,50", "-1.234,50", "-12", "- 5", "-", "a=b", " =1", "1-2"]
    path = write_table(tmp_path, "t.csv", ["=head", "-title"], [[cell, -3] for cell in cells] + [[Decimal("-2.50"), -0.5]])
    rows = read_back(path)
    assert rows[0] == ["'=head", "'-title"]                                            # the titles are text as well
    assert [row[0] for row in rows[1:-1]] == ["'=1+1", "'+31 6 12345678", "'-abc", "'@SUM(A1)", "'\tx", "'\rx", "-1,50", "-1.234,50", "-12", "'- 5", "'-",
                                              "a=b", " =1", "1-2"]
    assert {row[1] for row in rows[1:-1]} == {"-3"} and rows[-1] == ["-2,50", "-0,5"]       # a typed negative number is no text


def test_a_cell_with_a_semicolon_a_quote_or_a_line_break_is_read_back_whole(tmp_path):
    cells = ['a;b', 'say "hi"', "two\nlines", "three\r\nlines", "semi;colon;and \"quote\"", "\u20ac 12,50"]
    path = write_table(tmp_path, "t.csv", ["x"], [[cell] for cell in cells])
    assert [row[0] for row in read_back(path)[1:]] == cells


def test_rows_of_other_lengths_are_written_as_they_are(tmp_path):
    path = write_table(tmp_path, "t.csv", ["a", "b"], [[1], [], ["note"], [1, 2, 3]])
    assert path.read_bytes().decode("utf-8-sig") == "a;b\r\n1\r\n\r\nnote\r\n1;2;3\r\n"


def test_a_table_without_rows_is_its_titles(tmp_path):
    assert write_table(tmp_path, "t.csv", ["a", "b"], []).read_bytes().decode("utf-8-sig") == "a;b\r\n"


def test_a_table_given_again_replaces_the_file_whole(tmp_path):
    write_table(tmp_path, "t.csv", ["a"], [[1], [2], [3]])
    assert read_back(write_table(tmp_path, "t.csv", ["b"], [[9]])) == [["b"], ["9"]]
    assert [path.name for path in tmp_path.iterdir()] == ["t.csv"]


# --- whole or not at all, and where ---

def test_the_folder_is_made_and_nothing_else_is_left_in_it(tmp_path):
    folder = tmp_path / "cases" / excel_file.FOLDER
    write_table(folder, "t.csv", ["a"], [[1]])
    assert [path.name for path in folder.iterdir()] == ["t.csv"] and excel_file.folder_of(tmp_path / "cases") == folder


def test_a_file_that_cannot_be_written_is_not_there_and_the_old_one_stays(tmp_path, monkeypatch):
    write_table(tmp_path, "t.csv", ["old"], [[1]])
    before = (tmp_path / "t.csv").read_bytes()

    def refused(source, target):
        raise PermissionError("held by Excel")
    monkeypatch.setattr(excel_file, "patient_replace", refused)
    with pytest.raises(PermissionError):
        write_table(tmp_path, "t.csv", ["new"], [[2]])
    assert (tmp_path / "t.csv").read_bytes() == before and [path.name for path in tmp_path.iterdir()] == ["t.csv"]
    with pytest.raises(PermissionError):
        write_table(tmp_path, "other.csv", ["new"], [[2]])
    assert [path.name for path in tmp_path.iterdir()] == ["t.csv"]                        # nothing of it: no file, no temporary file


def test_a_table_that_cannot_be_made_into_text_leaves_no_file(tmp_path):
    class Broken:
        def __str__(self):
            raise RuntimeError("no text")
    with pytest.raises(RuntimeError):
        write_table(tmp_path, "t.csv", ["a"], [[1], [Broken()]])
    assert list(tmp_path.iterdir()) == []


def test_a_refused_rename_is_tried_again_for_a_moment_as_the_aid_does_for_its_other_files(tmp_path, monkeypatch):
    tries = []
    real = patient_replace.os.replace

    def once_refused(source, target):
        tries.append(1)
        if len(tries) == 1:
            raise PermissionError("held for a moment")
        real(source, target)
    monkeypatch.setattr(patient_replace.os, "replace", once_refused)
    monkeypatch.setattr(patient_replace, "sleep", lambda seconds: None)
    assert write_table(tmp_path, "t.csv", ["a"], [[1]]).is_file() and len(tries) == 2


@pytest.mark.parametrize("name", ["", ".", "..", "../t.csv", "a/b.csv", "a\\b.csv", ".hidden.csv", "t\x00.csv", "C:t.csv"])
def test_a_name_that_is_no_plain_file_name_is_refused_before_anything_is_written(tmp_path, name):
    folder = tmp_path / "overzichten"
    with pytest.raises(ValueError):
        write_table(folder, name, ["a"], [[1]])
    assert not folder.exists() and list(tmp_path.iterdir()) == []


# --- the two files of the tab "Overzicht" ---

def activity_periods() -> list[Period]:
    return [Period(date(2026, 12, 21), "week", 2, 1, 0, 0, 0, 0, 1, 0, (), ()), Period(date(2026, 12, 14), "week", 6, 0, 0, 1, 1, 2, 2, 3, (), ()),
            Period(date(2026, 12, 7), "week", 0, 0, 0, 0, 0, 0, 0, 1, (), ())]


def figures() -> list[SupplierFigures]:
    based = {"confirmed": 6, "confirm_days": 6, "differed": 6, "prices": 2, "late": 3, "asked": 2, "answers": 1}
    two = {"confirmed": 3, "confirm_days": 2, "differed": 2, "prices": 2, "late": 0, "asked": 0, "answers": 0}
    return [SupplierFigures("S01", 6, 6, 0, 0, Decimal("2.5"), 7, 7, 6, 4, 4, 1, 1, (("EUR", Decimal("-35.005")),), 2, 0, 4, Decimal("8.5"), 3, 2,
                            Decimal("3"), based),
            SupplierFigures("=S02 <b>", 3, 2, 0, 0, Decimal("1.5"), 2, 2, 2, 2, 0, 0, 0, (("EUR", Decimal("10.00")), ("USD", Decimal("5.00"))), 2, 0, 0,
                            None, 0, 0, None, two)]


def as_cell(text: str):
    """What a person's spreadsheet makes of a cell of a CSV file in Dutch: a number with a decimal comma is a number, a day with its dashes a date."""
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+,\d+", text):
        return float(text.replace(",", "."))
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return datetime.strptime(text, "%Y-%m-%d").date()
    return text or None


def workbook_of(rows: list[list[str]], path: Path) -> openpyxl.worksheet.worksheet.Worksheet:
    """The rows turned into a workbook as a spreadsheet would, saved and read back."""
    book = openpyxl.Workbook()
    sheet = book.active
    for row in rows:
        sheet.append([as_cell(text) for text in row])
    book.save(path)
    return openpyxl.load_workbook(path).active


def test_the_overview_of_what_the_assistant_did_reads_back_as_csv_and_as_a_workbook(tmp_path):
    head, rows = activity.table(activity_periods(), NL)
    path = write_table(tmp_path / "overzichten", "overzicht.csv", head, rows)
    cells = read_back(path)
    assert cells[0] == head and cells[1:] == [["2026-12-21", "2", "1", "0", "0", "0", "0", "1", "0"], ["2026-12-14", "6", "0", "0", "1", "1", "2", "2", "3"],
                                              ["2026-12-07", "0", "0", "0", "0", "0", "0", "0", "1"]]
    sheet = workbook_of(cells, tmp_path / "overzicht.xlsx")
    values = [[cell.value for cell in row] for row in sheet.iter_rows()]
    assert values[0] == head
    assert [[value.date() if isinstance(value, datetime) else value for value in row] for row in values[1:]] == [
        [date(2026, 12, 21), 2, 1, 0, 0, 0, 0, 1, 0], [date(2026, 12, 14), 6, 0, 0, 1, 1, 2, 2, 3], [date(2026, 12, 7), 0, 0, 0, 0, 0, 0, 0, 1]]
    assert {cell.data_type for row in sheet.iter_rows(min_row=2) for cell in row} <= {"n", "d"}          # numbers and days, and nothing else


def test_the_months_are_written_as_year_and_month(tmp_path):
    head, rows = activity.table([Period(date(2026, 12, 1), "month", 12, 2, 1, 1, 2, 3, 3, 6, (), ())], EN)
    assert read_back(write_table(tmp_path, "t.csv", head, rows))[1][:2] == ["2026-12", "12"] and head[0] == "Month"


def test_the_figures_per_supplier_read_back_as_csv_and_as_a_workbook_with_no_formula_in_it(tmp_path):
    head, rows = supplier_figures.table(figures(), NL)
    path = write_table(tmp_path / "overzichten", "leveranciers.csv", head, rows + [[], [supplier_figures.note(NL)]])
    cells = read_back(path)
    assert cells[0] == head and len(head) == 23 and head[13:15] == ["Prijsverschillen overgenomen (EUR)", "Prijsverschillen overgenomen (USD)"]
    assert cells[1][:14] == ["S01", "6", "6", "0", "0", "2,5", "7", "7", "6", "4", "4", "1", "1", "-35,01"]          # the sum at the cent, half up
    assert cells[1][14] == "" and cells[1][15:22] == ["2", "0", "4", "8,5", "3", "2", "3"]
    assert cells[2][0] == "'=S02 <b>" and cells[2][13:15] == ["10,00", "5,00"] and cells[2][17:22] == ["0", "", "0", "0", ""]
    assert cells[3] == [] and cells[4] == [NL["figures_not_held"]]
    sheet = workbook_of(cells, tmp_path / "leveranciers.xlsx")
    assert not [cell.coordinate for row in sheet.iter_rows() for cell in row if cell.data_type == "f"]          # no cell of it is a formula
    assert sheet["A3"].value == "'=S02 <b>" and sheet["F2"].value == 2.5 and sheet["N2"].value == -35.01 and sheet["B2"].value == 6
    assert sheet["O2"].value is None and sheet["S3"].value is None


def test_the_second_language_has_its_own_titles_and_the_same_numbers(tmp_path):
    head, rows = supplier_figures.table(figures(), EN)
    cells = read_back(write_table(tmp_path, "t.csv", head, rows))
    assert cells[0][:3] == ["Supplier", "Orders sent", "Confirmed"] and cells[1][5] == "2,5"          # the Excel of a Dutch PC: a comma in both files


# --- the files as the tab gives them ---

def test_the_overview_is_saved_in_the_folder_of_the_overviews_named_by_its_language_its_way_of_counting_and_the_day(tmp_path):
    now = datetime(2026, 12, 22, 9, 0)
    path = activity.save(tmp_path / "cases", activity_periods(), NL, now)
    assert path == tmp_path / "cases" / excel_file.FOLDER / "overzicht-week-2026-12-22.csv" and read_back(path)[0] == activity.table(activity_periods(), NL)[0]
    month = [Period(date(2026, 12, 1), "month", 1, 1, 0, 0, 0, 0, 0, 0, (), ())]
    assert activity.save(tmp_path / "cases", month, EN, now).name == "overview-month-2026-12-22.csv"
    assert activity.save(tmp_path / "cases", [], EN, now).name == "overview-week-2026-12-22.csv"
    assert sorted(path.name for path in (tmp_path / "cases" / excel_file.FOLDER).iterdir()) == ["overview-month-2026-12-22.csv", "overview-week-2026-12-22.csv",
                                                                                                  "overzicht-week-2026-12-22.csv"]


def test_the_figures_are_saved_with_the_sentence_about_what_they_do_not_hold_under_them(tmp_path):
    path = supplier_figures.save(tmp_path / "cases", figures(), NL, date(2026, 1, 1), date(2026, 12, 31))
    assert path == tmp_path / "cases" / excel_file.FOLDER / "leveranciers-2026-01-01-2026-12-31.csv"
    cells = read_back(path)
    assert [row[0] if row else "" for row in cells] == ["Leverancier", "S01", "'=S02 <b>", "", NL["figures_not_held"]] and len(cells) == 5
    assert supplier_figures.save(tmp_path / "cases", [], EN, date(2026, 1, 1), date(2026, 12, 31)).name == "suppliers-2026-01-01-2026-12-31.csv"


def test_the_words_of_a_file_that_could_not_be_saved_name_what_to_do(tmp_path):
    assert NL["figures_file_failed"] == ("Het bestand kon niet worden opgeslagen. Staat een bestand met deze naam open in Excel? Sluit het dan en probeer het "
                                         "opnieuw.")
    assert EN["figures_file_failed"] == "The file could not be saved. Is a file of this name open in Excel? Close it and try again."
