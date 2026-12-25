"""Tests of what the assistant did, per week and per month (aid/review/activity.py): how many cases came in, what became of them, the
changes entered in Exact, the reasons why cases came to the buyer and why reading failed, and the HTML and the table of it. The files are
made up under tmp_path (aid/tests/figures_fixture.py); the figures are worked out by hand in the comments."""
import json
import re
from datetime import date, datetime, timedelta

import pytest
from bs4 import BeautifulSoup

from aid.madeup.generate import BOLD, Row, Text, pdf_bytes
from aid.review import activity, status
from aid.review.activity import Period
from aid.review.i18n import STRINGS
from aid.tests.figures_fixture import WAITS, close_record, item, mark, prepare, put_case
from aid.tryout_mark import FIRST_ROW

NOW = datetime(2026, 12, 22, 9, 0)               # a Tuesday
NL, EN = STRINGS["nl"], STRINGS["en"]
PRICE, NO_DATE, MESSAGES_OFF = "price above threshold", "no delivery date on the document", "messages off for this supplier"
TRYOUT = pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "made-up try-out order confirmation")


def at(month: int, day: int, hour: int = 9) -> datetime:
    return datetime(2026, month, day, hour, 0)


def counts(period: Period) -> tuple[int, ...]:
    """came in, closed by the assistant, closed by the buyer, waiting for the supplier, still with the buyer, failed, in progress, entered"""
    return (period.came_in, period.closed_by_assistant, period.closed_by_buyer, period.waiting_supplier, period.with_buyer, period.failed,
            period.in_progress, period.entered)


@pytest.fixture
def cases(tmp_path):
    """Seventeen cases in three weeks, the weeks of Monday 30 November, 14 December and 21 December, and none in the week of 7 December:

    week of 30 November   A1 closed by the assistant (Mon), A2 the same (Tue), A3 still with the buyer: the price and a missing date (Wed),
                          A4 failed, the layout is not known (Fri), A5 closed by the buyer, one point, the price (Sat)
    week of 7 December    none
    week of 14 December   C1 waits for the supplier: the aid asks nothing by itself for this supplier (Mon), C2 waits for its order (Tue),
                          C3 failed: a scan (Wed), C4 failed and handled by the buyer (Thu), C5 not read yet (Fri), C6 with the buyer,
                          the price (Sat); and a try-out (Wed), which counts nowhere
    week of 21 December   D1 waits for Copilot (Mon), D2 closed by the assistant (Tue)
    """
    root = tmp_path / "cases"
    root.mkdir()
    made = {
        "A1": put_case(root, "250101", at(11, 30)),
        "A2": put_case(root, "250102", at(12, 1)),
        "A3": put_case(root, "250103", at(12, 2), status="review",
                       items=(item(1, PRICE, "price", "12.50", "14.00"), item(2, NO_DATE, "delivery_date"))),
        "A4": put_case(root, "250104", at(12, 4), status="failed", error="ReaderError: no template for conf.pdf", compared=False),
        "A5": put_case(root, "250105", at(12, 5), items=(item(1, PRICE, "price", "1.00", "1.30"),),
                       records=[close_record(at(12, 5, 10), {"RI1": ("confirm", False)})]),
        "C1": put_case(root, "250111", at(12, 14), status="waiting", items=(item(1, MESSAGES_OFF, "required_info", "FCA"),)),
        "C2": put_case(root, "250112", at(12, 15), status="review", choice=WAITS),
        "C3": put_case(root, "250113", at(12, 16), status="failed", error=f"{status.UNREAD_SCAN}: no text on page 1", compared=False),
        "C4": put_case(root, "250114", at(12, 17), status="failed", error="ReaderError: something else", compared=False),
        "C5": put_case(root, "250115", at(12, 18), status=None),
        "C6": put_case(root, "250116", at(12, 19), status="review", items=(item(1, PRICE, "price", "2.00", "2.10"),)),
        "T": put_case(root, "250117", at(12, 16, 10), name="PROEF orderbevestiging 250117.pdf", content=TRYOUT, status="review",
                      items=(item(1, PRICE, "price"),)),
        "D1": put_case(root, "250121", at(12, 21), status=None),
        "D2": put_case(root, "250122", at(12, 22, 8)),
    }
    (made["C4"] / status.HANDLED_FILE).write_text(json.dumps({"at": at(12, 18).isoformat()}), encoding="utf-8")
    (root / "digest_state.json").write_text(json.dumps({"copilot_cases": {made["D1"].name: {"refused": True}}}), encoding="utf-8")
    # changes entered in Exact, by the time of the mark: two in the first week, one in the week of 7 December, three in the week of 14 December
    for when in (at(12, 2), at(12, 4), at(12, 9), at(12, 14, 9), at(12, 14, 11), at(12, 18)):
        mark(root, prepare(root, made["A1"].name, "250101", "1", "1.00", "2.00", at(11, 30, 12)), "entered", when)
    mark(root, prepare(root, made["A1"].name, "250101", "2", "1.00", "2.00", at(11, 30, 12)), "seen", at(12, 3))          # seen is no entering
    mark(root, prepare(root, made["T"].name, "250117", "1", "1.00", "2.00", at(12, 16, 12)), "entered", at(12, 17))      # a try-out's change
    return root


# --- the periods ---

def test_the_weeks_stand_newest_first_each_case_in_the_week_it_came_in_and_the_changes_in_the_week_of_their_mark(cases):
    weeks = activity.periods(cases, NOW, "week")
    assert [period.start for period in weeks] == [date(2026, 12, 21), date(2026, 12, 14), date(2026, 12, 7), date(2026, 11, 30)]
    assert {period.by for period in weeks} == {"week"}
    #       came in, by the assistant, by the buyer, waiting, with the buyer, failed, in progress, entered
    assert [counts(period) for period in weeks] == [
        (2, 1, 0, 0, 0, 0, 1, 0),                # D1 waits for Copilot; D2 closed
        (6, 0, 0, 1, 1, 2, 2, 3),                # C1; C6; C3 and C4 (handled counts as failed); C2 and C5 are not finished
        (0, 0, 0, 0, 0, 0, 0, 1),                # nothing came in, one change was entered
        (5, 2, 1, 0, 1, 1, 0, 2)]                # A1 and A2; A5; A3; A4


def test_the_months_add_the_weeks_by_the_day_a_case_came_in(cases):
    months = activity.periods(cases, NOW, "month")
    assert [period.start for period in months] == [date(2026, 12, 1), date(2026, 11, 1)]
    assert [counts(period) for period in months] == [(12, 2, 1, 1, 2, 3, 3, 6), (1, 1, 0, 0, 0, 0, 0, 0)]      # A1 came in on 30 November


@pytest.mark.parametrize("by", ["week", "month"])
def test_the_parts_add_up_to_what_came_in(cases, by):
    for period in activity.periods(cases, NOW, by):
        assert (period.closed_by_assistant + period.closed_by_buyer + period.waiting_supplier + period.with_buyer + period.failed
                + period.in_progress) == period.came_in


def test_the_reasons_and_the_failures_are_counted_for_each_case_once(cases):
    weeks = {period.start: period for period in activity.periods(cases, NOW, "week")}
    assert weeks[date(2026, 11, 30)].reasons == ((PRICE, 2), (NO_DATE, 1))       # A3 and A5 for the price, A3 for the date
    assert weeks[date(2026, 12, 14)].reasons == ((MESSAGES_OFF, 1), (PRICE, 1))
    assert weeks[date(2026, 12, 7)].reasons == () and weeks[date(2026, 12, 21)].reasons == ()
    assert weeks[date(2026, 11, 30)].failures == (("parser", 1),)
    assert weeks[date(2026, 12, 14)].failures == (("other", 1), ("unread", 1))     # C4, handled by the buyer, failed as well


def test_every_state_of_a_case_is_in_a_column():
    assert set(activity.PART) == set(status.STATES) and set(activity.PART.values()) <= set(activity.COLUMNS)


def test_the_period_of_now_is_there_without_a_case_and_nothing_gives_no_period(cases, tmp_path):
    later = activity.periods(cases, datetime(2026, 12, 30, 9, 0), "week")
    assert later[0] == Period(date(2026, 12, 28), "week", 0, 0, 0, 0, 0, 0, 0, 0, (), ()) and len(later) == 5
    assert activity.periods(tmp_path / "empty", NOW, "week") == [] and activity.periods(tmp_path / "empty", NOW, "month") == []


def test_a_kind_of_period_that_is_none_is_refused(cases):
    with pytest.raises(ValueError):
        activity.periods(cases, NOW, "year")


def test_a_week_that_ends_in_the_next_month_belongs_to_its_monday_and_a_month_to_its_first_day(tmp_path):
    root = tmp_path / "cases"
    put_case(root, "250101", datetime(2026, 11, 30, 23, 0))                    # Monday
    put_case(root, "250102", datetime(2026, 12, 1, 0, 0))                      # Tuesday of that week, in the next month
    put_case(root, "250103", datetime(2027, 1, 1, 12, 0))                      # Friday 1 January 2027, in the week of Monday 28 December
    weeks = activity.periods(root, datetime(2027, 1, 2, 9, 0), "week")
    assert [(period.start, period.came_in) for period in weeks if period.came_in] == [(date(2026, 12, 28), 1), (date(2026, 11, 30), 2)]
    months = activity.periods(root, datetime(2027, 1, 2, 9, 0), "month")
    assert [(period.start, period.came_in) for period in months] == [(date(2027, 1, 1), 1), (date(2026, 12, 1), 1), (date(2026, 11, 1), 1)]


def test_nothing_is_written(cases):
    before = {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for path in cases.rglob("*") if path.is_file()}
    activity.periods(cases, NOW, "week")
    activity.periods(cases, NOW, "month")
    assert {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for path in cases.rglob("*") if path.is_file()} == before


# --- the HTML ---

def periods_of(*rows) -> list[Period]:
    return [Period(date(2026, 12, 21) - timedelta(days=7 * n), "week", *row) for n, row in enumerate(rows)]


def page(text: str) -> BeautifulSoup:
    return BeautifulSoup(text, "html.parser")


def test_the_table_has_a_row_for_each_period_with_the_words_of_the_language(cases):
    weeks = activity.periods(cases, NOW, "week")
    soup = page(activity.html(weeks, NL))
    assert [th.get_text() for th in soup.select("thead th")] == [
        "Week van", "Binnen", "Vanzelf afgesloten", "Door u afgesloten", "Wacht op leverancier", "Nog bij u", "Mislukt", "Nog in behandeling",
        "In Exact ingevoerd"]
    rows = [[cell.get_text() for cell in row.select("th, td")] for row in soup.select("tbody tr")]
    assert rows == [["21-12-2026", "2", "1", "0", "0", "0", "0", "1", "0"], ["14-12-2026", "6", "0", "0", "1", "1", "2", "2", "3"],
                    ["07-12-2026", "0", "0", "0", "0", "0", "0", "0", "1"], ["30-11-2026", "5", "2", "1", "0", "1", "1", "0", "2"]]
    english = page(activity.html(weeks, EN))
    assert [th.get_text() for th in english.select("thead th")] == [
        "Week of", "Received", "Closed by the assistant", "Closed by you", "Waiting for supplier", "Still with you", "Failed", "Still in progress",
        "Entered in Exact"]


def test_a_month_is_named_by_its_month_and_year(cases):
    months = activity.periods(cases, NOW, "month")
    assert [row.th.get_text() for row in page(activity.html(months, NL)).select("tbody tr")] == ["december 2026", "november 2026"]
    assert [row.th.get_text() for row in page(activity.html(months, EN)).select("tbody tr")] == ["December 2026", "November 2026"]
    assert page(activity.html(months, NL)).select("thead th")[0].get_text() == "Maand"


def test_the_reasons_of_the_last_four_periods_are_the_six_most_frequent_in_the_words_of_the_page(cases):
    soup = page(activity.html(activity.periods(cases, NOW, "week"), NL))
    why, failed = soup.select(".ia-fig-why"), soup.select(".ia-fig-fail")
    assert [h.get_text() for h in soup.select(".ia-fig-block h4")] == ["Waarom kwamen zaken naar u? (laatste 4 weken)",
                                                                       "Waarom mislukte het lezen? (laatste 4 weken)"]
    assert [[span.get_text() for span in li.select("span")] for li in why[0].select("li")] == [
        ["Prijsverschil boven de drempel", "3"], ["De assistent stuurt deze leverancier uit zichzelf geen vragen", "1"],
        ["Geen leverdatum op het document", "1"]]
    assert [[span.get_text() for span in li.select("span")] for li in failed[0].select("li")] == [
        ["De assistent herkent de opmaak van dit document niet", "1"], ["Er ging iets mis bij het verwerken van de zaak", "1"],
        ["Het document is een scan zonder leesbare tekst", "1"]]


def test_a_reason_the_page_has_no_words_for_is_shown_as_another_reason_and_never_as_it_stands():
    labelled = Period(date(2026, 12, 21), "week", 3, 0, 0, 0, 3, 0, 0, 0, (("<b>no label</b>", 3), (PRICE, 1), ("write failed: po_line_price (R04)", 1)), ())
    text = activity.html([labelled], NL)
    assert [[span.get_text() for span in li.select("span")] for li in page(text).select(".ia-fig-why li")] == [
        ["Andere reden", "3"], ["Prijsverschil boven de drempel", "1"], ["Schrijfactie mislukt", "1"]]      # the last by the label of its start
    assert "<b>" not in text and "no label" not in text


def test_only_the_six_most_frequent_reasons_are_shown():
    reasons = ("price above threshold", "no delivery date on the document", "messages off for this supplier", "match uncertain",
               "delivery date beyond the lead time plus the tolerance", "no price on the document", "new supplier", "no version selected")
    shown = page(activity.html(periods_of((30, 0, 0, 0, 30, 0, 0, 0, tuple((reason, 10 - n) for n, reason in enumerate(reasons)), ())), NL))
    assert [li.select("span")[1].get_text() for li in shown.select(".ia-fig-why li")] == ["10", "9", "8", "7", "6", "5"]


def test_reasons_with_the_same_words_are_one_reason_and_the_last_periods_are_the_first_four_given():
    waits = ("no answer in 3 working days", "no answer in 2 working days")
    rows = [(1, 0, 0, 0, 1, 0, 0, 0, ((waits[0], 2), (PRICE, 1)), ())] * 2 + [(1, 0, 0, 0, 1, 0, 0, 0, ((waits[1], 5),), ())] * 3
    shown = page(activity.html(periods_of(*rows), NL))                       # five periods: the fifth is not among the last four
    assert [[span.get_text() for span in li.select("span")] for li in shown.select(".ia-fig-why li")] == [
        ["Geen antwoord binnen de wachttijd", "14"], ["Prijsverschil boven de drempel", "2"]]       # 2 + 2 + 5 + 5 for the one label


def test_a_reason_with_no_case_and_no_period_say_so(tmp_path):
    soup = page(activity.html(periods_of((0, 0, 0, 0, 0, 0, 0, 0, (), ())), EN))
    assert [p.get_text() for p in soup.select(".ia-fig-block p")] == ["No case came to you in this time.", "Reading did not fail in this time."]
    assert page(activity.html([], NL)).get_text() == "Er is nog geen zaak binnengekomen."
    assert page(activity.html([], EN)).get_text() == "No case has come in yet."


def test_the_last_periods_are_named_in_the_singular_when_there_is_one():
    one = page(activity.html(periods_of((1, 1, 0, 0, 0, 0, 0, 0, ((PRICE, 1),), ())), NL))
    assert [h.get_text() for h in one.select(".ia-fig-block h4")][0] == "Waarom kwamen zaken naar u? (laatste week)"
    month = Period(date(2026, 12, 1), "month", 1, 1, 0, 0, 0, 0, 0, 0, ((PRICE, 1),), ())
    assert [h.get_text() for h in page(activity.html([month], EN)).select(".ia-fig-block h4")][0] == "Why did cases come to you? (last month)"


def test_a_case_that_cannot_be_read_is_said_under_the_table(cases):
    assert "ia-fig-note" not in activity.html(activity.periods(cases, NOW, "week"), NL)
    [torn] = [folder for folder in cases.iterdir() if folder.name.startswith("250101_")]
    (torn / "steps" / "08_result.json").write_bytes(b'{"case_id": "25')
    weeks = activity.periods(cases, NOW, "week")
    assert counts(weeks[-1])[0] == 4                                        # the torn case is not counted
    soup = page(activity.html(weeks, NL))
    note = soup.select_one(".ia-fig-scroll").find_next_sibling().find()     # the first line of what stands under the table
    assert note.get("class") == ["ia-fig-note", "tone-attention"] and note.svg and note.get_text() == "1 map of bestand kon niet worden gelezen en telt niet mee."
    assert page(activity.html(weeks, EN)).select_one(".ia-fig-note").get_text() == "1 folder or file could not be read and is not counted."
    [other] = [folder for folder in cases.iterdir() if folder.name.startswith("250102_")]
    (other / "case.json").write_bytes(b"{")
    note = page(activity.html(activity.periods(cases, NOW, "week"), NL)).select_one(".ia-fig-note")
    assert note.get_text() == "2 mappen of bestanden konden niet worden gelezen en tellen niet mee."


def test_when_no_case_can_be_read_the_table_says_so(tmp_path):
    root = tmp_path / "cases"
    root.mkdir()
    folder = put_case(root, "250101", at(12, 1))
    (folder / "steps" / "08_result.json").write_bytes(b"")
    found = activity.periods(root, NOW, "week")
    assert [(period.start, counts(period)) for period in found] == [(date(2026, 12, 21), (0, 0, 0, 0, 0, 0, 0, 0))]   # the week of now
    assert page(activity.html(found, NL)).select_one(".ia-fig-note").get_text() == "1 map of bestand kon niet worden gelezen en telt niet mee."


def test_the_file_for_excel_says_under_the_table_what_could_not_be_read(cases):
    [torn] = [folder for folder in cases.iterdir() if folder.name.startswith("250101_")]
    (torn / "steps" / "08_result.json").write_bytes(b"{")
    text = activity.save(cases, activity.periods(cases, NOW, "week"), NL, NOW).read_text(encoding="utf-8-sig")
    assert text.rstrip().splitlines()[-1].startswith("1 map of bestand kon niet worden gelezen en telt niet mee.")


# --- the table for a file ---

def test_the_table_holds_the_numbers_of_each_period_under_the_titles_of_the_page(cases):
    head, rows = activity.table(activity.periods(cases, NOW, "week"), NL)
    assert head == ["Week van", "Binnen", "Vanzelf afgesloten", "Door u afgesloten", "Wacht op leverancier", "Nog bij u", "Mislukt", "Nog in behandeling",
                    "In Exact ingevoerd"]
    assert rows[0] == [date(2026, 12, 21), 2, 1, 0, 0, 0, 0, 1, 0] and rows[-1] == [date(2026, 11, 30), 5, 2, 1, 0, 1, 1, 0, 2]
    head, rows = activity.table(activity.periods(cases, NOW, "month"), EN)
    assert head[0] == "Month" and rows == [["2026-12", 12, 2, 1, 1, 2, 3, 3, 6], ["2026-11", 1, 1, 0, 0, 0, 0, 0, 0]]


def test_the_strings_of_the_figures_are_in_both_languages_with_the_same_parts():
    keys = sorted(key for key in NL if key.startswith("figures_"))
    assert keys and keys == sorted(key for key in EN if key.startswith("figures_"))
    for key in keys:
        assert NL[key].strip() and EN[key].strip(), key
        assert sorted(re.findall(r"\{(\w+)\}", NL[key])) == sorted(re.findall(r"\{(\w+)\}", EN[key])), key
        assert not any(char in NL[key] + EN[key] for char in "\u2014\u2013"), key
