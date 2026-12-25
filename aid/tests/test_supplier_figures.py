"""Tests of the figures for the yearly talk with a supplier (aid/review/supplier_figures.py), worked out by hand for a small made-up history:
five suppliers, seventeen cases and nineteen orders in all, among them an undo, a replaced case, a try-out, two confirmations of one order, a
week as a date and a price per 100. Every figure is written down here before the code gave it; the comments show how. All files are made up
under tmp_path (aid/tests/figures_fixture.py).

The period is 2 November to 20 December 2026, the day is Tuesday 22 December, and the wait is three working days. Calendar: Mondays are
2, 9, 16, 23 and 30 November and 7, 14 and 21 December. The working days from the day an order was sent are counted as the aid counts the
wait on an answer (Saturday and Sunday skipped, aid/unconfirmed.py).
"""
import os
import re
from datetime import date, datetime
from decimal import Decimal

import pytest
from bs4 import BeautifulSoup

from aid.case import load_case
from aid.madeup.generate import BOLD, Row, Text, pdf_bytes
from aid.order_reads import append_note
from aid.po_store import PoStore
from aid.review import supplier_figures
from aid.review.close import finish_replaced
from aid.review.i18n import STRINGS
from aid.review.supplier_figures import FEW, SupplierFigures
from aid.tests.conftest import SETTINGS
from aid.tests.figures_fixture import (answer, close_record, flag, mark, match, price_write, put_case, put_order, question, undo_record)
from aid.tryout_mark import FIRST_ROW

FIRST, LAST, TODAY = date(2026, 11, 2), date(2026, 12, 20), date(2026, 12, 22)
WAIT = SETTINGS.model_copy(update={"ask_wait_working_days": 3})
NL, EN = STRINGS["nl"], STRINGS["en"]
TRYOUT = pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "made-up try-out order confirmation")


def at(month: int, day: int, hour: int = 9, minute: int = 0) -> datetime:
    return datetime(2026, month, day, hour, minute)


def one(line: str, qty: str, price: str, day: str = "2026-11-16", basis: str | None = None) -> tuple:
    return (line, f"KM-{line}", qty, price, basis, day)


@pytest.fixture
def history(tmp_path):
    """The history of the module docstring. The store and the cases root are returned.

    S01  six orders in the period and one before it (P100), seven confirmations
      P101 sent Mon 2 Nov, confirmed Tue 3 Nov: 1 working day, as ordered
      P102 sent Mon 2 Nov, line 1: 10 at 12.50 in EUR. Confirmed Thu 5 Nov (3 working days) at 14.00 for the 25th of November, taken over by
           the buyer; confirmed again Mon 9 Nov, now at 13.00 for the 18th, taken over too (the first change was not entered yet, so it
           was written against 12.50 again)
      P103 sent Tue 3 Nov, two lines for the 16th. Confirmed Fri 6 Nov (3 working days): line 1 for the 23rd, line 2 for the week 48
           (a week counts by its Friday, the 27th). The aid asked about a missing item, nobody answered, and the question bounced
      P104 sent Wed 4 Nov, confirmed Fri 6 Nov (2 working days) with 8 where 10 was ordered and without line 2. Two questions that day at
           14:00 and 14:01; the first answered Tue 10 Nov, the second by an answer to a reminder of Tue 10 Nov, filed Thu 12 Nov
      P105 sent Thu 5 Nov, confirmed Wed 11 Nov (4 working days): 2000 at 125.00 per 100 became 126.50 per 100, taken over by the aid, and
           the date of the 20th became the 30th
      P106 sent Fri 6 Nov, confirmed Mon 9 Nov (1 working day) at 5.20 where 5.00 was ordered: the aid took it over and the buyer undid it
    S02  three orders, two confirmed: P201 10.00 to 10.50 for 20 pieces in EUR, P202 20.00 to 21.00 for 5 in USD; P203 never
    S03  three orders: P301 has a try-out as its only confirmation, P302 a case that was replaced and the case that replaced it, P303
         was confirmed the day it was sent
    S04  P401 sent Fri 30 Oct (before the period) and P404 on Mon 21 Dec (after it) are not in it; P402 sent Mon 7 Dec was never confirmed,
         P403 sent Sun 20 Dec, the last day of the period, waits within the wait
    S05  two orders; P501 was confirmed by a document that could not be read, P502 by one with an extra line and another Incoterm
    """
    store, cases = tmp_path / "store", tmp_path / "cases"
    store.mkdir()
    cases.mkdir()
    # S01
    put_order(store, "250100", "S01", "2026-10-30")
    p101 = put_order(store, "250101", "S01", "2026-11-02", lines=(one("1", "10", "12.50"),))
    p102 = put_order(store, "250102", "S01", "2026-11-02", lines=(one("1", "10", "12.50"),))
    p103 = put_order(store, "250103", "S01", "2026-11-03", lines=(one("1", "5", "20.00"), one("2", "5", "20.00")))
    p104 = put_order(store, "250104", "S01", "2026-11-04", lines=(one("1", "10", "3.00"), one("2", "4", "8.00")))
    p105 = put_order(store, "250105", "S01", "2026-11-05", lines=(one("1", "2000", "125.00", "2026-11-20", "100"),))
    p106 = put_order(store, "250106", "S01", "2026-11-06", lines=(one("1", "50", "5.00"),))
    put_case(cases, "250100", at(11, 2), version=put_order(store, "250100", "S01", "2026-10-30"))             # before the period: not counted
    put_case(cases, "250101", at(11, 3), version=p101, matches=(match("price"), match("delivery_date")))
    w102a = price_write("c", "250102", "1", "12.50", "14.00", "w102a", at(11, 5, 11), rule="B01")
    w102b = price_write("c", "250102", "1", "12.50", "13.00", "w102b", at(11, 9, 11), rule="B01")
    put_case(cases, "250102", at(11, 5, 10), version=p102, writes=(w102a,), records=[close_record(at(11, 5, 11), {"RI1": ("confirm", False)}, (w102a,))],
             flags=(flag(1, "price", "different", "1", "12.50", "14.00"), flag(2, "delivery_date", "later", "1", "2026-11-16", "2026-11-25")))
    put_case(cases, "250102", at(11, 9, 10), version=p102, writes=(w102b,), records=[close_record(at(11, 9, 11), {"RI1": ("confirm", False)}, (w102b,))],
             flags=(flag(1, "price", "different", "1", "12.50", "13.00"), flag(2, "delivery_date", "later", "1", "2026-11-16", "2026-11-18")))
    put_case(cases, "250103", at(11, 6), status="waiting", version=p103, sent=(question("q3", at(11, 6, 15), "missing_info"),),
             answers=[answer("q3", at(11, 9), "bounces")],
             flags=(flag(1, "delivery_date", "later", "1", "2026-11-16", "2026-11-23"), flag(2, "delivery_date", "later", "2", "2026-11-16", "2026-W48")))
    put_case(cases, "250104", at(11, 6), status="waiting", version=p104, sent=(
        question("q1", at(11, 6, 14, 0)), question("q2", at(11, 6, 14, 1), "line_missing_extra"), question("r1", at(11, 10, 9), "reminder", reminds=["q2"])),
        answers=[answer("q1", at(11, 10, 10)), answer("r1", at(11, 12, 10))],
        flags=(flag(1, "quantity", "different", "1", "10", "8"), flag(2, "line_presence", "missing line", "2")))
    w105 = price_write("c", "250105", "1", "125.00", "126.50", "w105", at(11, 11, 9, 1))
    put_case(cases, "250105", at(11, 11), version=p105, writes=(w105,),
             flags=(flag(1, "price", "different", "1", "125.00", "126.50"), flag(2, "delivery_date", "later", "1", "2026-11-20", "2026-11-30")))
    w106 = price_write("c", "250106", "1", "5.00", "5.20", "w106", at(11, 9, 9, 1))
    put_case(cases, "250106", at(11, 9), version=p106, writes=(w106,), records=[undo_record(at(11, 9, 10), "w106")],
             flags=(flag(1, "price", "different", "1", "5.00", "5.20"),))
    # S02
    p201 = put_order(store, "250201", "S02", "2026-11-09", lines=(one("1", "20", "10.00", "2026-11-23"),))
    p202 = put_order(store, "250202", "S02", "2026-11-09", currency="USD", lines=(one("1", "5", "20.00", "2026-11-23"),))
    put_order(store, "250203", "S02", "2026-11-10")
    put_case(cases, "250201", at(11, 10), version=p201, writes=(price_write("c", "250201", "1", "10.00", "10.50", "w201", at(11, 10, 9, 1)),),
             flags=(flag(1, "price", "different", "1", "10.00", "10.50"),))
    put_case(cases, "250202", at(11, 11), version=p202, writes=(price_write("c", "250202", "1", "20.00", "21.00", "w202", at(11, 11, 9, 1)),),
             flags=(flag(1, "price", "different", "1", "20.00", "21.00"),))
    # S03
    for number, day in (("250301", "2026-11-16"), ("250302", "2026-11-17"), ("250303", "2026-11-18")):
        put_order(store, number, "S03", day)
    put_case(cases, "250301", at(11, 16), name="PROEF orderbevestiging 250301.pdf", content=TRYOUT)
    guess = put_case(cases, "250302", at(11, 17), found_by="guess", status="review")
    new = put_case(cases, "250302", at(11, 18), found_by="buyer")
    finish_replaced(load_case(cases, guess.name), new.name, at(11, 18, 9, 5), "nl")
    put_case(cases, "250303", at(11, 18, 14))
    # S04
    for number, day in (("250401", "2026-10-30"), ("250402", "2026-12-07"), ("250403", "2026-12-20"), ("250404", "2026-12-21")):
        put_order(store, number, "S04", day)
    put_case(cases, "250401", at(11, 2))
    # S05
    for number in ("250501", "250502"):
        put_order(store, number, "S05", "2026-11-23")
    put_case(cases, "250501", at(11, 24), status="failed", error="ReaderError: no template for conf.pdf", compared=False)
    put_case(cases, "250502", at(11, 24, 10), status="review", flags=(flag(1, "line_presence", "extra line", None, None, "KM-9"),
                                                                       flag(2, "required_info", "different", None, "FCA", "EXW")))
    return store, cases


def figures_of(history, settings=WAIT, first=FIRST, last=LAST, today=TODAY) -> dict:
    store, cases = history
    return {found.supplier: found for found in supplier_figures.figures(PoStore(store), cases, settings, first, last, today)}


def d(text: str) -> Decimal:
    return Decimal(text)


# --- the figures ---

def test_the_suppliers_with_an_order_in_the_period_each_have_their_figures(history):
    found = figures_of(history)
    assert list(found) == ["S01", "S02", "S03", "S04", "S05"]


def test_the_figures_of_the_supplier_with_most_orders_are_worked_out_by_hand(history):
    s01 = figures_of(history)["S01"]
    # six orders sent in the period (P100 was sent before it), all confirmed: 1, 3, 3, 2, 4 and 1 working days, in order 1 1 2 3 3 4: middle 2.5
    assert (s01.orders, s01.confirmed, s01.not_yet, s01.left_out, s01.confirm_days) == (6, 6, 0, 0, d("2.5"))
    # seven confirmations (two of P102), all compared; all differ but P101's: price in P102 (twice), P105 and P106; date in P102 (twice),
    # P103 and P105; quantity in P104; lines in P104
    assert (s01.confirmations, s01.compared, s01.differed) == (7, 7, 6)
    assert (s01.in_price, s01.in_date, s01.in_quantity, s01.in_lines) == (4, 4, 1, 1)
    # P102: 13.00 less 12.50, for 10 pieces, 5.00 (not 15.00 and 5.00: the second confirmation changes the price the first one changed);
    # P105: 1.50 per 100 for 2000 pieces, 30.00; P106 was undone. In EUR, 35.00 over two lines
    assert (s01.price_sums, s01.price_lines, s01.price_unvalued) == ((("EUR", d("35.00")),), 2, 0)
    # later than asked, by line, the newest confirmation of a line counting: P102 line 1 two days (the first confirmation said nine), P103
    # line 1 seven days and line 2 eleven (the week of the 23rd, by its Friday the 27th), P105 line 1 ten: 2 7 10 11, middle 8.5
    assert (s01.late_lines, s01.late_days) == (4, d("8.5"))
    # three questions (P104 two, P103 one), two answered after 2 working days (Fri to Tue) and 4 (Fri to Thu, by the reminder): middle 3
    assert (s01.questions, s01.answered, s01.answer_days) == (3, 2, d("3"))
    # the orders each rests on: six sent and confirmed and compared; two with a price taken over (P102, P105); three with a later line (P102,
    # P103, P105); two with a question (P103, P104) and one with an answered question (P104)
    assert s01.based_on == {"confirmed": 6, "confirm_days": 6, "differed": 6, "prices": 2, "late": 3, "asked": 2, "answers": 1}
    assert s01.few == ("prices", "late", "asked", "answers")


def test_a_supplier_with_two_currencies_counts_them_apart(history):
    s02 = figures_of(history)["S02"]
    # three orders, two confirmed after 1 and 2 working days (middle 1.5); both differ in the price: 0.50 for 20 pieces in EUR, 1.00 for 5 in USD
    assert (s02.orders, s02.confirmed, s02.not_yet, s02.left_out, s02.confirm_days) == (3, 2, 0, 0, d("1.5"))
    assert (s02.confirmations, s02.compared, s02.differed, s02.in_price, s02.in_date, s02.in_quantity, s02.in_lines) == (2, 2, 2, 2, 0, 0, 0)
    assert s02.price_sums == (("EUR", d("10.00")), ("USD", d("5.00"))) and s02.price_lines == 2
    assert (s02.late_lines, s02.late_days, s02.questions, s02.answered, s02.answer_days) == (0, None, 0, 0, None)
    assert s02.based_on == {"confirmed": 3, "confirm_days": 2, "differed": 2, "prices": 2, "late": 0, "asked": 0, "answers": 0}
    assert s02.few == ("confirmed", "confirm_days", "differed", "prices")                      # a figure of no order says nothing: none of the others


def test_a_try_out_and_a_replaced_case_confirm_nothing_but_the_case_that_replaced_it_does(history):
    s03 = figures_of(history)["S03"]
    # P301 has only a try-out; P302 was confirmed by the replacing case the next day (1 working day), P303 the day it was sent (0): middle 0.5
    assert (s03.orders, s03.confirmed, s03.confirm_days, s03.confirmations, s03.compared, s03.differed) == (3, 2, d("0.5"), 2, 2, 0)
    assert (s03.price_sums, s03.late_lines, s03.questions) == ((), 0, 0)


def test_an_order_sent_before_or_after_the_period_is_left_out_and_one_on_its_last_day_waits_within_the_wait(history):
    s04 = figures_of(history)["S04"]
    # P402 (7 December) waited 11 working days, never confirmed; P403 (the 20th, a Sunday) waited 2 of the 3; P401 and P404 are outside
    assert (s04.orders, s04.confirmed, s04.not_yet, s04.left_out, s04.unconfirmed, s04.confirm_days, s04.confirmations) == (2, 0, 1, 0, 1, None, 0)
    assert s04.based_on == {"confirmed": 2, "confirm_days": 0, "differed": 0, "prices": 0, "late": 0, "asked": 0, "answers": 0}
    assert s04.few == ("confirmed",)


def test_a_document_that_could_not_be_read_confirms_the_order_but_is_not_compared(history):
    s05 = figures_of(history)["S05"]
    # both orders confirmed the next working day; of the two documents only P502's was compared, and it differs in its lines (the Incoterm is no
    # difference of the four)
    assert (s05.orders, s05.confirmed, s05.confirm_days, s05.confirmations, s05.compared, s05.differed, s05.in_lines) == (2, 2, d("1"), 2, 1, 1, 1)
    assert (s05.in_price, s05.in_date, s05.in_quantity) == (0, 0, 0)


def test_the_parts_of_the_orders_add_up(history):
    for found in figures_of(history).values():
        assert found.confirmed + found.not_yet + found.left_out + found.unconfirmed == found.orders


def test_an_order_whose_day_of_sending_is_unknown_counts_by_its_first_delivery_for_the_old_orders(history):
    store, cases = history
    put_order(store, "250405", "S04", None, lines=(one("1", "1", "1.00", "2026-11-10"),))
    os.utime(store / "250405" / "v1" / "po.json", (at(11, 20).timestamp(), at(11, 20).timestamp()))       # read on the 20th
    append_note(cases, [{"what": "all_until", "day": "2026-11-16", "at": "2026-12-01T09:01:00"}])
    s04 = {one.supplier: one for one in figures_of(history).values()}["S04"]
    assert (s04.orders, s04.not_yet, s04.left_out, s04.unconfirmed) == (3, 1, 1, 1)


def test_an_order_the_buyer_left_out_of_the_orders_without_a_confirmation_is_left_out_here_too(history):
    store, cases = history
    append_note(cases, [{"what": "not_needed", "po": "250402", "at": "2026-12-01T09:00:00"},
                        {"what": "all_until", "day": "2026-11-16", "at": "2026-12-01T09:01:00"}])
    found = figures_of(history)
    # P402 needs no confirmation; every order up to the 16th is known: P203 (the 10th) and P301 (the 16th, with only a try-out) are left out, and
    # P201, P202, P302 and P303 are still confirmed. P403 (the 20th) waits within the wait as before
    assert (found["S02"].orders, found["S02"].confirmed, found["S02"].left_out, found["S02"].unconfirmed) == (3, 2, 1, 0)
    assert (found["S03"].orders, found["S03"].confirmed, found["S03"].left_out, found["S03"].unconfirmed) == (3, 2, 1, 0)
    assert (found["S04"].orders, found["S04"].confirmed, found["S04"].not_yet, found["S04"].left_out, found["S04"].unconfirmed) == (2, 0, 1, 1, 0)
    assert found["S01"].left_out == 0 and found["S01"].confirmed == 6                                   # orders with a confirmation count as ever
    s04 = cells(supplier_figures.html(list(found.values()), NL))["S04"][1]
    assert s04 == ["0 van 2", "Nog wachtend: 1", "Weggelaten: 1"]


def test_a_note_that_is_taken_back_leaves_the_order_where_it_was(history):
    store, cases = history
    append_note(cases, [{"what": "not_needed", "po": "250402", "at": "2026-12-01T09:00:00"}, {"what": "back", "po": "250402", "at": "2026-12-02T09:00:00"}])
    assert (figures_of(history)["S04"].left_out, figures_of(history)["S04"].unconfirmed) == (0, 1)


def test_an_order_without_a_supplier_is_the_last_row(history):
    store, cases = history
    put_order(store, "250600", None, "2026-11-12")
    found = supplier_figures.figures(PoStore(store), cases, WAIT, FIRST, LAST, TODAY)
    assert [row.supplier for row in found] == ["S01", "S02", "S03", "S04", "S05", None] and found[-1].orders == 1


def test_a_period_without_orders_gives_no_row(history):
    assert figures_of(history, first=date(2027, 1, 1), last=date(2027, 12, 31)) == {}
    assert figures_of(history, first=date(2026, 12, 20), last=date(2026, 11, 2)) == {}               # a last day before the first


def test_the_first_and_the_last_day_are_in_the_period(history):
    only = figures_of(history, first=date(2026, 11, 2), last=date(2026, 11, 2))
    assert {name: found.orders for name, found in only.items()} == {"S01": 2}                      # P101 and P102, sent on the 2nd


def test_a_time_does_as_the_first_and_the_last_day_of_the_period(history):
    store, cases = history
    found = supplier_figures.figures(PoStore(store), cases, WAIT, datetime(2026, 11, 2, 15, 0), datetime(2026, 12, 20, 8, 0), datetime(2026, 12, 22, 9, 0))
    assert {row.supplier: row.orders for row in found} == {name: row.orders for name, row in figures_of(history).items()}


def test_the_day_of_the_clock_is_the_default_day_of_the_wait(history, monkeypatch):
    store, cases = history
    monkeypatch.setattr(supplier_figures, "_today", lambda: date(2027, 6, 1))
    found = {row.supplier: row for row in supplier_figures.figures(PoStore(store), cases, WAIT, FIRST, LAST)}
    assert found["S04"].not_yet == 0 and found["S04"].unconfirmed == 2                              # long after the orders: none waits any more


def test_the_days_on_which_nobody_works_count_for_none_as_in_the_list_of_orders_without_a_confirmation(history):
    # P402 (sent Monday 7 December, no confirmation) waited 11 working days on the 22nd; with the 8th to the 18th off it waited 2, within the wait of 3.
    # P102 was confirmed three working days after the 2nd, two with the 4th off; the answer to the first question of P104 (Friday 6 November to Tuesday
    # the 10th) took two, one with the Monday off
    plain = figures_of(history)
    off = figures_of(history, settings=WAIT.model_copy(update={"non_working_days": ["04-11-2026", "09-11-2026", "08-12-2026 t/m 18-12-2026"]}))
    assert (plain["S04"].not_yet, plain["S04"].unconfirmed) == (1, 1) and (off["S04"].not_yet, off["S04"].unconfirmed) == (2, 0)
    assert (plain["S01"].confirm_days, off["S01"].confirm_days) == (d("2.5"), d("2"))
    assert (plain["S01"].answer_days, off["S01"].answer_days) == (d("3"), d("2"))


# --- one thing at a time ---

def test_two_confirmations_of_one_order_are_one_order_two_confirmations_and_one_price_change_by_its_last_value(tmp_path):
    store, cases = tmp_path / "store", tmp_path / "cases"
    version = put_order(store, "250102", "S01", "2026-11-02", lines=(one("1", "10", "12.50"),))
    first = price_write("c", "250102", "1", "12.50", "14.00", "a", at(11, 5, 11))
    second = price_write("c", "250102", "1", "14.00", "13.00", "b", at(11, 9, 11))                      # the first change was entered: the price is 14.00
    put_case(cases, "250102", at(11, 5), version=version, writes=(first,), flags=(flag(1, "price", "different", "1", "12.50", "14.00"),))
    put_case(cases, "250102", at(11, 9), version=version, writes=(second,), flags=(flag(1, "price", "different", "1", "14.00", "13.00"),))
    [found] = supplier_figures.figures(PoStore(store), cases, WAIT, FIRST, LAST, TODAY)
    assert (found.orders, found.confirmed, found.confirmations, found.confirm_days) == (1, 1, 2, d("3"))
    assert found.price_sums == (("EUR", d("5.00")),) and found.price_lines == 1                      # 13.00 less 12.50, for 10 pieces


def test_a_later_confirmation_that_agrees_with_the_order_takes_the_late_date_back(tmp_path):
    store, cases = tmp_path / "store", tmp_path / "cases"
    version = put_order(store, "250102", "S01", "2026-11-02", lines=(one("1", "10", "12.50"),))
    put_case(cases, "250102", at(11, 5), version=version, flags=(flag(1, "delivery_date", "later", "1", "2026-11-16", "2026-11-25"),))
    put_case(cases, "250102", at(11, 9), version=version, matches=(match("delivery_date", "1", "2026-11-16"),))
    [found] = supplier_figures.figures(PoStore(store), cases, WAIT, FIRST, LAST, TODAY)
    assert (found.in_date, found.late_lines, found.late_days) == (1, 0, None)                         # the first confirmation differed in the date


def test_a_price_taken_over_without_its_quantity_is_counted_and_left_out_of_the_sum(tmp_path):
    store, cases = tmp_path / "store", tmp_path / "cases"
    version = put_order(store, "250102", "S01", "2026-11-02", lines=(one("1", "10", "12.50"), one("2", "0", "1.00")))
    put_case(cases, "250102", at(11, 5), version=version, writes=(price_write("c", "250102", "1", "12.50", "14.00", "a", at(11, 5, 11)),
                                                                   price_write("c", "250102", "2", "1.00", "1.50", "b", at(11, 5, 11, 1))))
    put_case(cases, "250103", at(11, 5), writes=(price_write("c", "250103", "1", "2.00", "2.50", "c", at(11, 5, 11)),))      # no step 01 at all
    put_order(store, "250103", "S01", "2026-11-02")
    [found] = supplier_figures.figures(PoStore(store), cases, WAIT, FIRST, LAST, TODAY)
    assert found.price_sums == (("EUR", d("15.00")),) and (found.price_lines, found.price_unvalued) == (1, 2)       # 10 at 1.50; a quantity 0 and none


def test_a_price_marked_niet_invoeren_is_no_price_difference_taken_over(tmp_path):
    store, cases = tmp_path / "store", tmp_path / "cases"
    version = put_order(store, "250102", "S01", "2026-11-02", lines=(one("1", "10", "12.50"), one("2", "4", "9.00")))
    put_case(cases, "250102", at(11, 5), version=version, writes=(price_write("c", "250102", "1", "12.50", "14.00", "a", at(11, 5, 11)),
                                                                   price_write("c", "250102", "2", "9.00", "10.00", "b", at(11, 5, 11, 1))))
    [found] = supplier_figures.figures(PoStore(store), cases, WAIT, FIRST, LAST, TODAY)
    assert found.price_sums == (("EUR", d("19.00")),) and found.price_lines == 2
    mark(cases, "b", "dropped", at(11, 6))
    [found] = supplier_figures.figures(PoStore(store), cases, WAIT, FIRST, LAST, TODAY)
    assert found.price_sums == (("EUR", d("15.00")),) and (found.price_lines, found.price_unvalued) == (1, 0)


def test_the_sum_of_a_loss_is_negative(tmp_path):
    store, cases = tmp_path / "store", tmp_path / "cases"
    version = put_order(store, "250102", "S01", "2026-11-02", lines=(one("1", "10", "12.50"),))
    put_case(cases, "250102", at(11, 5), version=version, writes=(price_write("c", "250102", "1", "12.50", "12.00", "a", at(11, 5, 11)),))
    [found] = supplier_figures.figures(PoStore(store), cases, WAIT, FIRST, LAST, TODAY)
    assert found.price_sums == (("EUR", d("-5.00")),)


def test_a_median_of_an_even_number_is_the_middle_of_the_two_in_the_middle():
    assert supplier_figures.middle([]) is None
    assert supplier_figures.middle([3]) == d("3") and supplier_figures.middle([4, 1, 3, 2]) == d("2.5") and supplier_figures.middle([1, 1, 2]) == d("1")


def test_nothing_is_written(history):
    store, cases = history
    before = {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for root in (store, cases) for path in root.rglob("*") if path.is_file()}
    figures_of(history)
    assert {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for root in (store, cases) for path in root.rglob("*") if path.is_file()} == before


# --- the HTML ---

def cells(text: str) -> dict[str, list[list[str]]]:
    """For each supplier row of the HTML: its cells, each as the list of its lines, with the note of a thin figure after a "|"."""
    soup = BeautifulSoup(text, "html.parser")
    found = {}
    for row in soup.select("tbody tr"):
        found[row.th.get_text()] = [[line.get_text("|") for line in cell.select(".ia-fig-line")] for cell in row.select("td")]
    return found


def test_the_table_has_a_row_for_each_supplier_and_a_cell_for_each_figure_in_the_words_of_the_language(history):
    found = list(figures_of(history).values())
    soup = BeautifulSoup(supplier_figures.html(found, NL), "html.parser")
    assert [th.get_text() for th in soup.select("thead th")] == ["Leverancier", "Orders", "Bevestigd", "Afwijkend van de order",
                                                                "Prijsverschillen overgenomen", "Later dan gevraagd", "Vragen aan de leverancier"]
    s01 = cells(supplier_figures.html(found, NL))["S01"]
    assert s01 == [["6"], ["6 van 6", "Na 2,5 werkdagen"], ["6 van 7", "Prijs 4, datum 4, aantal 1, regels 1"], ["+35,00 EUR", "Op 2 regels"],
                   ["4 regels", "8,5 dagen later"], ["2 van 3 beantwoord", "Na 3 werkdagen"]]


def test_a_supplier_with_nothing_to_count_says_none_and_a_supplier_with_two_currencies_two_lines(history):
    rows = cells(supplier_figures.html(list(figures_of(history).values()), NL))
    assert rows["S02"][1] == ["2 van 3", "Na 1,5 werkdagen"]                   # that the third got none says "2 van 3" by itself
    assert rows["S02"][3] == ["+10,00 EUR", "+5,00 USD", "Op 2 regels"]
    assert rows["S03"][2] == ["0 van 2"]                                       # no kind of difference is named when there is none
    assert rows["S04"] == [["2 |(weinig)"], ["0 van 2", "Nog wachtend: 1", "Niet bevestigd: 1"], ["geen"], ["geen"], ["geen"], ["geen"]]
    assert rows["S05"][2] == ["1 van 1", "Regels 1", "Niet vergeleken: 1"]


def test_the_figures_in_english_and_the_sentence_about_what_they_do_not_hold(history):
    found = list(figures_of(history).values())
    text = supplier_figures.html(found, EN)
    s01 = cells(text)["S01"]
    assert s01[1] == ["6 of 6", "After 2.5 working days"]
    assert s01[2] == ["6 of 7", "Price 4, date 4, quantity 1, lines 1"]
    assert s01[3] == ["+35.00 EUR", "On 2 lines"]
    assert s01[4] == ["4 lines", "8.5 days later"]
    assert s01[5] == ["2 of 3 answered", "After 3 working days"]
    assert BeautifulSoup(text, "html.parser").select_one(".ia-fig-note").get_text() == (
        "The figures do not show whether the goods came on the confirmed day: the assistant does not see receipts.")
    assert BeautifulSoup(supplier_figures.html(found, NL), "html.parser").select_one(".ia-fig-note").get_text() == (
        "De cijfers laten niet zien of de goederen op de bevestigde dag kwamen: de assistent ziet geen ontvangsten.")


def test_an_ordinary_row_is_two_lines_high_and_one_day_is_said_in_the_singular(history):
    found = figures_of(history)
    rows = cells(supplier_figures.html([found[name] for name in ("S01", "S03")], NL))
    assert [name for name, row in rows.items() for lines in row if len(lines) > 2] == []
    one = found["S02"]._replace(confirm_days=d("1"), late_lines=1, late_days=d("1"), questions=1, answered=1, answer_days=d("1"))
    row = cells(supplier_figures.html([one], NL))["S02"]
    assert [row[1][1], row[4], row[5]] == ["Na 1 werkdag", ["1 regel", "1 dag later"], ["1 van 1 beantwoord", "Na 1 werkdag"]]
    row = cells(supplier_figures.html([one], EN))["S02"]
    assert [row[1][1], row[4][1], row[5][1]] == ["After 1 working day", "1 day later", "After 1 working day"]


def test_few_orders_are_said_once_in_a_row_and_explained_once_under_the_table(history):
    found = list(figures_of(history).values())
    soup = BeautifulSoup(supplier_figures.html(found, NL), "html.parser")
    assert [(row.th.get_text(), len(row.select(".ia-fig-few"))) for row in soup.select("tbody tr")] == [
        ("S01", 0), ("S02", 1), ("S03", 1), ("S04", 1), ("S05", 1)]
    [key] = soup.select(".ia-fig-key")
    assert key.get_text() == "Weinig: minder dan 5 orders in deze periode, dus één order telt zwaar. Bij dagen staat de middelste waarde."
    [key] = BeautifulSoup(supplier_figures.html(found[:1], NL), "html.parser").select(".ia-fig-key")          # six orders: no "weinig"
    assert key.get_text() == "Bij dagen staat de middelste waarde."
    assert "ia-fig-key" not in supplier_figures.html([figures_of(history)["S04"]._replace(orders=FEW)], NL)        # nothing to explain
    [key] = BeautifulSoup(supplier_figures.html(found, EN), "html.parser").select(".ia-fig-key")
    assert key.get_text() == "Few: fewer than 5 orders in this period, so one order weighs heavily. For days the middle value is shown."


def test_the_period_is_named_when_it_is_given(history):
    found = list(figures_of(history).values())
    text = supplier_figures.html(found, NL, FIRST, LAST)
    assert BeautifulSoup(text, "html.parser").select_one(".ia-fig-period").get_text() == "Orders verstuurd van 02-11-2026 tot en met 20-12-2026."
    assert "ia-fig-period" not in supplier_figures.html(found, NL)


def test_a_supplier_s_name_is_escaped_and_a_missing_one_is_named(history):
    own = SupplierFigures("<b>S&1</b>", *figures_of(history)["S02"][1:])
    text = supplier_figures.html([own, SupplierFigures(None, *figures_of(history)["S02"][1:])], NL)
    assert "<b>" not in text and "&lt;b&gt;S&amp;1&lt;/b&gt;" in text and "Leverancier onbekend" in text


def test_no_figures_say_so_and_still_say_what_they_do_not_hold():
    soup = BeautifulSoup(supplier_figures.html([], NL), "html.parser")
    assert soup.select_one(".ia-fig-none").get_text() == "In deze periode is geen order naar een leverancier gegaan."
    assert soup.select_one(".ia-fig-note") is None


def test_a_case_that_cannot_be_read_is_said_under_the_table_and_in_the_file(history):
    store, cases = history
    [torn] = [folder for folder in cases.iterdir() if folder.name.startswith("250201_")]
    (torn / "steps" / "08_result.json").write_bytes(b'{"case_id": "25')
    found = supplier_figures.figures(PoStore(store), cases, WAIT, FIRST, LAST, TODAY)
    assert {one.supplier: one.confirmed for one in found}["S02"] == 1                   # one of its two orders lost its confirmation
    notes = [p.get_text() for p in BeautifulSoup(supplier_figures.html(found, NL), "html.parser").select(".ia-fig-note")]
    assert notes == ["1 map of bestand kon niet worden gelezen en telt niet mee.",
                     "De cijfers laten niet zien of de goederen op de bevestigde dag kwamen: de assistent ziet geen ontvangsten."]
    one = [figures for figures in found if figures.supplier == "S02"]                    # a part of the list says it too
    assert "1 map of bestand kon niet worden gelezen en telt niet mee." in supplier_figures.html(one, NL)
    text = supplier_figures.save(cases, found, NL, FIRST, LAST).read_text(encoding="utf-8-sig")
    assert text.rstrip().splitlines()[-2].startswith("1 map of bestand kon niet worden gelezen en telt niet mee.")


def test_nothing_is_called_good_or_bad():
    judging = re.compile(r"\b(?:goed|slecht|beter|slechter|best|slechtst|goede|slechte|good|bad|better|worse|best|worst|poor|excellent|problem|"
                         r"probleem|problemen|slow|traag|fast|snel|reliable|betrouwbaar|unreliable|onbetrouwbaar)\b")
    for words in (NL, EN):
        assert [found for key, value in words.items() if key.startswith("figures_") for found in judging.findall(value.lower())] == []


# --- the table for a file ---

def test_the_table_has_a_column_for_each_figure_and_for_each_currency(history):
    found = list(figures_of(history).values())
    head, rows = supplier_figures.table(found, NL)
    assert head == ["Leverancier", "Orders verstuurd", "Bevestigd", "Nog binnen de wachttijd", "Door u buiten beschouwing gelaten",
                    "Werkdagen tot bevestiging (middelste waarde)", "Bevestigingen", "Vergeleken met de order", "Afwijkend van de order",
                    "Afwijkend in prijs", "Afwijkend in datum", "Afwijkend in hoeveelheid of eenheid", "Afwijkend in regels",
                    "Prijsverschillen overgenomen (EUR)", "Prijsverschillen overgenomen (USD)", "Regels met een overgenomen prijs",
                    "Regels met een prijs zonder aantal", "Regels later dan gevraagd", "Dagen later dan gevraagd (middelste waarde)", "Vragen gesteld",
                    "Vragen beantwoord", "Werkdagen tot antwoord (middelste waarde)", "Cijfers op minder dan 5 orders"]
    by_name = {row[0]: row for row in rows}
    assert by_name["S01"] == ["S01", 6, 6, 0, 0, d("2.5"), 7, 7, 6, 4, 4, 1, 1, d("35.00"), None, 2, 0, 4, d("8.5"), 3, 2, d("3"),
                              "Prijsverschillen overgenomen; Later dan gevraagd; Vragen gesteld; Werkdagen tot antwoord"]
    assert by_name["S02"][13:15] == [d("10.00"), d("5.00")] and by_name["S03"][13:15] == [None, None]
    assert rows[-1][0] == "S05" and len(rows) == 5 and all(len(row) == len(head) for row in rows)
    english, _ = supplier_figures.table(found, EN)
    assert english[:3] == ["Supplier", "Orders sent", "Confirmed"] and english[13] == "Price differences taken over (EUR)"


def test_the_table_ends_with_the_sentence_about_what_the_figures_do_not_hold(history):
    assert supplier_figures.note(NL) == NL["figures_not_held"] and supplier_figures.note(EN) == EN["figures_not_held"]


def test_the_few_orders_a_figure_needs_are_five():
    assert FEW == 5
