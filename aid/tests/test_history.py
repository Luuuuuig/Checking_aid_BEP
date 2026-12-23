"""Tests of the facts of a case that the figures count (aid/review/history.py): the state, the reasons and the differences of each case,
the questions with the time of their first answer, the prices taken over less what was undone, the buyer's decisions, and the changes
entered in Exact by the last mark of each entry; which cases are left out; and that a case is read once and again only when one of its
files changed. All files are made up under tmp_path (aid/tests/figures_fixture.py)."""
import json
import os
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from aid.case import load_case
from aid.madeup.generate import BOLD, Row, Text, pdf_bytes
from aid.review import history
from aid.review.close import finish_replaced
from aid.review.history import Decision, Entered, Facts, Price, Question
from aid.tests.figures_fixture import (answer, close_record, flag, item, mark, match, prepare, price_write, put_case, put_order, question,
                                       undo_record)
from aid.tryout_mark import FIRST_ROW

NOW = datetime(2026, 12, 22, 9, 0)
D = datetime(2026, 11, 3, 9, 0)                  # a Tuesday
TRYOUT = pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "made-up try-out order confirmation")


@pytest.fixture
def roots(tmp_path):
    (tmp_path / "store").mkdir()
    (tmp_path / "cases").mkdir()
    return tmp_path / "store", tmp_path / "cases"


def facts_of(cases: Path, case_id: str) -> Facts:
    [found] = [facts for facts in history.history(cases, NOW).cases if facts.case_id == case_id]
    return found


# --- what a case holds ---

def test_a_case_gives_its_state_its_reasons_and_its_differences(roots):
    store, cases = roots
    folder = put_case(cases, "250101", D, status="review", supplier="S01", items=(
        item(1, "price above threshold", "price", "12.50", "14.00"), item(2, "price above threshold", "price", "9.00", "9.90"),
        item(3, "messages off for this supplier", "required_info", "FCA Rotterdam"),
        item(4, "no answer in 3 working days", None, settled=True)),
        flags=(flag(1, "price", "different", "1", "12.50", "14.00"), flag(2, "quantity", "different", "2", "10", "8"),
               flag(3, "line_presence", "missing line", "3"), flag(4, "required_info", "missing on the document", None, "FCA Rotterdam")))
    facts = facts_of(cases, folder.name)
    assert (facts.po_number, facts.supplier, facts.opened, facts.state, facts.fail) == ("250101", "S01", D, "review", None)
    assert facts.compared is True
    assert facts.reasons == ("price above threshold", "messages off for this supplier")          # each once; a settled item is none
    assert facts.differences == ("price", "quantity", "lines")                                    # the Incoterm is not one of the four


def test_a_reason_is_its_first_line(roots):
    store, cases = roots
    folder = put_case(cases, "250101", D, status="review", items=(item(1, "write failed: po_line_price\nthe system said no", None),))
    assert facts_of(cases, folder.name).reasons == ("write failed: po_line_price",)


def test_only_a_flag_that_differs_counts_as_a_difference(roots):
    store, cases = roots
    folder = put_case(cases, "250101", D, flags=(
        flag(1, "price", "missing on the document", "1", "12.50"), flag(2, "delivery_date", "missing on the document", "1", "2026-11-16"),
        flag(3, "unit", "different", "2", "pc", "m"), flag(4, "delivery_date", "earlier", "3", "2026-11-16", "2026-11-09"),
        flag(5, "line_presence", "extra line", None, None, "KM-9")))
    assert facts_of(cases, folder.name).differences == ("date", "quantity", "lines")              # a unit counts as the quantity does


def test_a_case_that_failed_says_why_and_a_case_not_read_yet_holds_nothing_else(roots):
    store, cases = roots
    failed = put_case(cases, "250102", D, status="failed", error="ReaderError: no template for conf.pdf", compared=False)
    waiting = put_case(cases, "250103", D + timedelta(hours=1), status=None)
    facts, other = facts_of(cases, failed.name), facts_of(cases, waiting.name)
    assert (facts.state, facts.fail, facts.compared, facts.differences, facts.reasons) == ("failed", "parser", False, (), ())
    assert (other.state, other.fail, other.compared, other.supplier, other.questions, other.prices, other.decisions) == (
        "reading", None, False, None, (), (), ())


def test_the_days_later_than_asked_come_from_the_flags_and_the_matches_by_line(roots):
    store, cases = roots
    folder = put_case(cases, "250101", D, flags=(
        flag(1, "delivery_date", "later", "1", "2026-11-16", "2026-11-23"),                      # a day: 7 days later
        flag(2, "delivery_date", "later", "2", "2026-11-16", "2026-W48"),                        # a week counts by its Friday, 27 November: 11
        flag(3, "delivery_date", "earlier", "3", "2026-11-16", "2026-11-09"),                    # earlier: not later
        flag(4, "delivery_date", "later", "4", "2026-11-16", "2026-11-23/2026-11-30"),           # a range by its last day: 14
        flag(5, "delivery_date", "later", "5", "2026-W47", "2026-11-18"),                        # inside the week of the order: not later
        flag(6, "delivery_date", "missing on the document", "6", "2026-11-16")),                 # no date: says nothing
        matches=(match("delivery_date", "7", "2026-11-16"), match("price", "8"), match("delivery_date", "1", "2026-11-16")))
    assert facts_of(cases, folder.name).dates == (("1", 7), ("2", 11), ("3", 0), ("4", 14), ("5", 0), ("7", 0))


# --- the questions and their answers ---

def test_a_question_has_the_time_of_its_first_answer_and_a_reply_to_a_reminder_answers_what_it_reminds_of(roots):
    store, cases = roots
    t = datetime(2026, 11, 4, 14, 0)
    folder = put_case(
        cases, "250101", D, status="waiting",
        sent=(question("q1", t), question("q2", t + timedelta(hours=1), "missing_info"), question("q3", t + timedelta(hours=2), "line_missing_extra"),
              question("q4", t + timedelta(hours=3)), question("r1", t + timedelta(days=1), "reminder", reminds=["q2", "q3"]),
              question("ra", t + timedelta(days=1), "reapproval")),
        answers=[answer("q1", t + timedelta(days=2)), answer("q1", t + timedelta(days=1)),         # two answers: the first counts
                 answer("r1", t + timedelta(days=3)),                                               # an answer to the reminder: q2 and q3
                 answer("q4", t + timedelta(days=1), "bounces")])                                  # a bounce is no answer
    facts = facts_of(cases, folder.name)
    assert facts.questions == (Question("q1", t, t + timedelta(days=1)),
                               Question("q2", t + timedelta(hours=1), t + timedelta(days=3)),
                               Question("q3", t + timedelta(hours=2), t + timedelta(days=3)),
                               Question("q4", t + timedelta(hours=3), None))                       # a reminder and a request are no questions


def test_a_case_without_questions_never_reads_its_audit_record(roots, monkeypatch):
    store, cases = roots
    folder = put_case(cases, "250101", D, answers=[answer("q1", D)])
    monkeypatch.setattr(history, "_answers", lambda *args: pytest.fail("the audit record of a case without questions was read"))
    assert facts_of(cases, folder.name).questions == ()


def test_an_audit_record_that_cannot_be_read_leaves_the_questions_unanswered(roots):
    store, cases = roots
    folder = put_case(cases, "250101", D, status="waiting", sent=(question("q1", D),))
    (folder / "audit.json").write_text('{"answers": [', encoding="utf-8")
    assert facts_of(cases, folder.name).questions == (Question("q1", D, None),)


# --- the prices taken over ---

def test_a_price_taken_over_stands_once_whether_the_result_and_the_close_hold_it_and_less_what_was_undone(roots):
    store, cases = roots
    version = put_order(store, "250101", lines=(("1", "KM-1", "10", "12.50", None, "2026-11-16"), ("2", "KM-2", "4", "9.00", None, "2026-11-16")))
    at = D + timedelta(hours=1)
    # closed by the buyer: the result holds the close's writes as well as the run's, and so does the close record
    taken = price_write("c", "250101", "1", "12.50", "14.00", "w1", at, rule="B01")
    also = price_write("c", "250101", "2", "9.00", "9.90", "w2", at + timedelta(minutes=1), rule="B01")
    by_you = put_case(cases, "250101", D, supplier="S01", version=version, writes=(taken, also),
                      records=[close_record(at, {"RI1": ("confirm", False)}, (taken, also)), undo_record(at + timedelta(hours=1), "w2")])
    assert facts_of(cases, by_you.name).prices == (Price("w1", "1", Decimal("12.50"), Decimal("14.00"), at, Decimal("10"), Decimal("1"), "EUR"),)


def test_a_write_that_is_no_price_taken_over_is_not_counted(roots):
    store, cases = roots
    at = D + timedelta(hours=1)
    undo = price_write("c", "250102", "1", "14.00", "12.50", "u1", at, rule="undo").model_copy(update={"undo_of": "w1"})
    writes = (price_write("c", "250102", "1", "12.50", "14.00", "w1", at), undo,                   # an undo entry is no price taken over
              price_write("c", "250102", "1", "12.50", "13.00", "w2", at, status="failed"),         # a write that failed made no change
              price_write("c", "250102", "1", "12.50", "13.00", "w3", at, kind="article_price"),    # the article's price is another price
              price_write("c", "250102", "2", "12.50", "13.50", "w4", at, status="done"))           # a write made counts as one prepared
    folder = put_case(cases, "250102", D, writes=writes)
    assert [price.entry_id for price in facts_of(cases, folder.name).prices] == ["w1", "w4"]


def test_a_price_knows_the_quantity_the_basis_and_the_currency_of_its_order(roots):
    store, cases = roots
    at = D + timedelta(hours=1)
    per_hundred = put_order(store, "250103", "S03", currency="USD", lines=(("1", "KM-3", "200", "125.00", "100", "2026-11-16"),))
    folder = put_case(cases, "250103", D, supplier="S03", version=per_hundred, writes=(price_write("c", "250103", "1", "125.00", "130.00", "w1", at),))
    assert facts_of(cases, folder.name).prices == (Price("w1", "1", Decimal("125.00"), Decimal("130.00"), at, Decimal("200"), Decimal("100"), "USD"),)
    bare = put_case(cases, "250104", D + timedelta(hours=2), writes=(price_write("c", "250104", "1", "1.00", "1.10", "w2", at),))   # no step 01
    assert facts_of(cases, bare.name).prices == (Price("w2", "1", Decimal("1.00"), Decimal("1.10"), at, None, Decimal("1"), None),)


def test_a_price_that_is_no_number_is_passed_over(roots):
    store, cases = roots
    folder = put_case(cases, "250105", D, writes=(price_write("c", "250105", "1", "twelve", "14.00", "w1", D),
                                                  price_write("c", "250105", "2", "1.00", "1.10", "w2", D)))
    assert [price.entry_id for price in facts_of(cases, folder.name).prices] == ["w2"]


# --- the decisions of the buyer ---

def test_the_decisions_carried_out_are_one_for_each_kind_of_point_by_the_time_of_the_last_close(roots):
    store, cases = roots
    first, second = D + timedelta(hours=1), D + timedelta(days=2)
    items = (item(1, "price above threshold", "price", "12.50", "14.00"), item(2, "price above threshold", "price", "10.00", "10.40"),
             item(3, "messages off for this supplier", "required_info", "FCA Rotterdam", None), item(4, "match uncertain", "price", "1.00", "1.20"))
    folder = put_case(cases, "250101", D, status="waiting", items=items, records=[
        close_record(first, {"RI1": ("confirm", False), "RI2": ("confirm", False), "RI3": ("keep", False)}),
        close_record(second, {"RI4": ("keep", False)})])
    facts = facts_of(cases, folder.name)
    assert facts.closed == second and facts.undone is False
    assert facts.decisions == (
        Decision("price above threshold", "price", "confirm", False, False, Decimal("12")),       # the larger of 12 and 4 percent of the PO's price
        Decision("messages off for this supplier", "required_info", "keep", False, True, None),    # no Incoterm on the document
        Decision("match uncertain", "price", "keep", False, False, Decimal("20")))


def test_a_value_is_missing_on_the_document_only_where_the_order_has_one(roots):
    store, cases = roots
    items = (item(1, "messages off for this supplier", "required_info", "FCA Rotterdam", None), item(2, "unreadable or unverified source", "required_info"),
             item(3, "different", "required_info", "FCA Rotterdam", "EXW"))
    folder = put_case(cases, "250101", D, status="review", items=items, records=[close_record(D, {"RI1": ("keep", False), "RI2": ("keep", False),
                                                                                                    "RI3": ("keep", False)})])
    assert [(decision.reason, decision.missing) for decision in facts_of(cases, folder.name).decisions] == [
        ("messages off for this supplier", True), ("unreadable or unverified source", False), ("different", False)]


def test_points_decided_apart_are_mixed_and_a_kind_with_an_open_point_is_no_decision_yet(roots):
    store, cases = roots
    items = (item(1, "price above threshold", "price", "12.50", "14.00"), item(2, "price above threshold", "price", "10.00", "10.40"),
             item(3, "price above threshold", "price", "5.00", "5.50"), item(4, "match uncertain", "price", "1.00", "1.20"),
             item(5, "match uncertain", "price", "2.00", "2.20"))
    folder = put_case(cases, "250101", D, status="review", items=items, records=[close_record(D, {
        "RI1": ("confirm", False), "RI2": ("confirm", True), "RI3": ("confirm", False), "RI4": ("keep", False)})])      # RI5 not decided
    [only] = facts_of(cases, folder.name).decisions
    assert only == Decision("price above threshold", "price", "mixed", False, False, Decimal("12"))   # one of the three also took the article price


def test_a_case_with_an_undo_says_so_and_a_decision_with_the_article_price_is_its_own(roots):
    store, cases = roots
    folder = put_case(cases, "250101", D, items=(item(1, "price above threshold", "price", "12.50", "14.00"),),
                      records=[close_record(D, {"RI1": ("confirm", True)}), undo_record(D + timedelta(hours=2), "w1")])
    facts = facts_of(cases, folder.name)
    assert facts.undone is True and facts.decisions == (Decision("price above threshold", "price", "confirm", True, False, Decimal("12")),)


# --- what was entered in Exact ---

def test_a_price_marked_niet_invoeren_is_no_price_taken_over_and_the_marks_are_read_after_the_cache(roots):
    store, cases = roots
    version = put_order(store, "250101", lines=(("1", "KM-1", "10", "12.50", None, "2026-11-16"), ("2", "KM-2", "4", "9.00", None, "2026-11-16")))
    at = D + timedelta(hours=1)
    taken = (price_write("c", "250101", "1", "12.50", "14.00", "w1", at, rule="B01"), price_write("c", "250101", "2", "9.00", "9.90", "w2", at, rule="B01"))
    case = put_case(cases, "250101", D, supplier="S01", version=version, writes=taken)

    def read() -> tuple[list[str], bool]:
        found = facts_of(cases, case.name)
        return [price.line for price in found.prices], found.dropped

    assert read() == (["1", "2"], False)                                             # read once, so the cache holds the case
    mark(cases, "w2", "dropped", at + timedelta(hours=1))                            # the marks are no file of the case folder
    assert read() == (["1"], True)
    mark(cases, "w2", "puts_back", at + timedelta(hours=2), of="w1")                 # a link is no mark
    assert read() == (["1"], True)
    mark(cases, "w2", "reopened", at + timedelta(hours=3))
    assert read() == (["1", "2"], False)
    mark(cases, "w2", "dropped", at + timedelta(hours=4))
    mark(cases, "w2", "entered", at + timedelta(hours=5))                            # the last mark counts
    assert read() == (["1", "2"], False)


def test_marks_that_cannot_be_read_are_counted_and_no_takeover_counts_towards_a_rule(roots, monkeypatch):
    store, cases = roots
    at = D + timedelta(hours=1)
    case = put_case(cases, "250101", D, writes=(price_write("c", "250101", "1", "12.50", "14.00", "w1", at, rule="B01"),))
    other = put_case(cases, "250102", D, writes=())
    mark(cases, "w1", "dropped", at)

    def held(path):
        raise PermissionError(13, "held by another program")

    monkeypatch.setattr(history.by_hand, "mark_lines", held)
    found = history.history(cases, NOW)
    assert found.skipped == 1 and found.entered == []
    assert {facts.case_id: (len(facts.prices), facts.dropped) for facts in found.cases} == {case.name: (1, True), other.name: (0, False)}


def test_what_was_entered_is_told_by_the_last_mark_of_each_entry(roots):
    store, cases = roots
    t = datetime(2026, 12, 1, 10, 0)
    kept = put_case(cases, "250101", D)
    tryout = put_case(cases, "250102", D + timedelta(hours=1), name="PROEF orderbevestiging 250102.pdf", content=TRYOUT)
    ids = {name: prepare(cases, kept.name if name != "tryout" else tryout.name, "250101", str(n), "1.00", "2.00", t) for n, name in enumerate(
        ("entered", "reopened", "dropped_after", "seen", "dropped_then", "tryout"), 1)}
    ids["list"] = prepare(cases, "pricelist_S01_20261101T090000", "", "1", "1.00", "2.00", t)       # a price list has no case folder
    mark(cases, ids["entered"], "entered", t + timedelta(hours=1))
    mark(cases, ids["reopened"], "entered", t + timedelta(hours=1))
    mark(cases, ids["reopened"], "reopened", t + timedelta(hours=2))
    mark(cases, ids["dropped_after"], "entered", t + timedelta(hours=1))
    mark(cases, ids["dropped_after"], "dropped", t + timedelta(hours=2))
    mark(cases, ids["seen"], "seen", t + timedelta(hours=1), by="version 2")
    mark(cases, ids["dropped_then"], "dropped", t + timedelta(hours=1))
    mark(cases, ids["dropped_then"], "entered", t + timedelta(days=3))                              # the last mark counts
    mark(cases, ids["tryout"], "entered", t + timedelta(hours=1))
    mark(cases, ids["list"], "entered", t + timedelta(hours=5), by="exact")
    mark(cases, ids["entered"], "puts_back", t + timedelta(hours=9), of=ids["seen"])                # a link is no mark
    with open(cases / "prepared" / "marks.jsonl", "a", encoding="utf-8") as f:
        f.write("{torn\n")
    assert history.history(cases, NOW).entered == [
        Entered(ids["entered"], kept.name, t + timedelta(hours=1), "buyer"),
        Entered(ids["list"], "pricelist_S01_20261101T090000", t + timedelta(hours=5), "exact"),
        Entered(ids["dropped_then"], kept.name, t + timedelta(days=3), "buyer")]


def test_without_the_files_nothing_was_entered(roots):
    store, cases = roots
    assert history.history(cases, NOW).entered == []
    assert history.history(cases / "not there", NOW) == history.History([], [], 0)


# --- which cases are left out ---

def test_a_try_out_a_replaced_case_and_a_cart_are_left_out_and_a_case_without_a_number_counts(roots):
    store, cases = roots
    put_order(store, "250101")
    counted = [put_case(cases, "250101", D), put_case(cases, None, D + timedelta(hours=1))]
    put_case(cases, "250102", D + timedelta(hours=2), name="PROEF orderbevestiging 250102.pdf", content=TRYOUT)
    put_case(cases, "250103", D + timedelta(hours=3), kind="cart", name="cart.html", content=b"<html></html>", status=None)
    guess = put_case(cases, "250104", D + timedelta(hours=4), found_by="guess", status="review")
    finish_replaced(load_case(cases, guess.name), "250101_x", D + timedelta(hours=5), "nl")
    marked = put_case(cases, "250105", D + timedelta(hours=6), status="review")
    (marked / "capture.json").write_text(json.dumps({"replaced_by": "250101_x"}), encoding="utf-8")
    assert [facts.case_id for facts in history.history(cases, NOW).cases] == [folder.name for folder in counted]


def test_the_cases_stand_oldest_first_and_the_state_is_the_one_of_the_case_list(roots):
    store, cases = roots
    later = put_case(cases, "250102", D + timedelta(days=1), status="waiting")
    earlier = put_case(cases, "250101", D, status="closed", records=[close_record(D, {})])
    assert [(facts.case_id, facts.state) for facts in history.history(cases, NOW).cases] == [(earlier.name, "closed_by_you"), (later.name, "waiting")]


# --- the cache ---

def test_a_case_is_read_once_and_again_only_when_one_of_its_files_changed(roots, monkeypatch):
    store, cases = roots
    first = put_case(cases, "250101", D, status="review", items=(item(1, "price above threshold", "price", "1.00", "1.10"),))
    second = put_case(cases, "250102", D + timedelta(hours=1), status="review")
    reads = []
    real = history._read
    monkeypatch.setattr(history, "_read", lambda *args: (reads.append(args[1].name), real(*args))[1])
    history.history(cases, NOW)
    assert sorted(reads) == sorted([first.name, second.name])
    reads.clear()
    history.history(cases, NOW)
    assert reads == []
    path = first / "steps" / "08_result.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["review_items"] = []
    path.write_text(json.dumps(data), encoding="utf-8")
    os.utime(path, (NOW.timestamp() + 5, NOW.timestamp() + 5))
    found = history.history(cases, NOW)
    assert reads == [first.name] and [facts.reasons for facts in found.cases] == [(), ()]


def test_the_state_follows_the_runner_s_notes_without_a_read_of_the_case(roots, monkeypatch):
    store, cases = roots
    folder = put_case(cases, "250101", D, status=None)
    assert facts_of(cases, folder.name).state == "reading"
    (cases / "digest_state.json").write_text(json.dumps({"copilot_cases": {folder.name: {"refused": True}}}), encoding="utf-8")
    monkeypatch.setattr(history, "_read", lambda *args: pytest.fail("the case was read again"))
    assert facts_of(cases, folder.name).state == "copilot_wait"


def test_a_case_that_cannot_be_read_is_counted_and_not_kept(roots, monkeypatch):
    store, cases = roots
    folder = put_case(cases, "250101", D, status="review")
    real = history._read

    def broken(*args):
        raise OSError("held by another program")
    monkeypatch.setattr(history, "_read", broken)
    found = history.history(cases, NOW)
    assert (found.cases, found.skipped) == ([], 1)
    monkeypatch.setattr(history, "_read", real)
    found = history.history(cases, NOW)
    assert [facts.case_id for facts in found.cases] == [folder.name] and found.skipped == 0


def test_a_case_with_a_damaged_result_or_case_file_is_counted_as_skipped_and_not_kept(roots):
    store, cases = roots
    good = put_case(cases, "250101", D, status="review")
    torn = put_case(cases, "250102", D, status="closed")
    broken = put_case(cases, "250103", D, status="review")
    replaced = put_case(cases, "250104", D, status="review")
    finish_replaced(load_case(cases, replaced.name), good.name, D + timedelta(hours=1), "nl")
    cart = put_case(cases, "250105", D, status="review", kind="cart")          # a cart never counts, so a damaged one is none that is left out
    whole = (torn / "steps" / "08_result.json").read_bytes()
    (torn / "steps" / "08_result.json").write_bytes(whole[:20])                # cut off, as after a power cut
    (broken / "case.json").write_bytes(b"{")
    (cart / "steps" / "08_result.json").write_bytes(b"")
    (cases / "prepared").mkdir()                                               # a folder that is no case
    for _ in range(2):
        found = history.history(cases, NOW)
        assert [facts.case_id for facts in found.cases] == [good.name] and found.skipped == 2
    (torn / "steps" / "08_result.json").write_bytes(whole)
    found = history.history(cases, NOW)
    assert {facts.case_id for facts in found.cases} == {good.name, torn.name} and found.skipped == 1


def test_nothing_is_written(roots):
    store, cases = roots
    put_case(cases, "250101", D, status="review", sent=(question("q1", D),), answers=[answer("q1", D)])
    before = {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for path in cases.rglob("*") if path.is_file()}
    history.history(cases, NOW)
    history.history(cases, NOW)
    assert {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for path in cases.rglob("*") if path.is_file()} == before
