"""Tests of the finder of cases (aid/review/finder.py): which cases a text finds in their order number, supplier, file names and item
codes, over each period, newest first with the number of cases left out, the state of each case in the page's own words, whether the
page has it open, the folders that cannot be read, the cache, the HTML of the list and that nothing is written. All files are made up
under tmp_path."""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path

import pytest

from aid.case import open_case
from aid.execution.writer import PreparedWriter, WriteLog
from aid.madeup.generate import BOLD, Row, Text, pdf_bytes
from aid.pipeline import run_case
from aid.review import finder, look, status
from aid.review.finder import KINDS, LIMIT, Found, FoundCase, find, html
from aid.review.i18n import STRINGS
from aid.review.status import HANDLED_FILE
from aid.sources.upload import open_upload_case
from aid.tests.conftest import deps
from aid.tests.css_rules import check_bans
from aid.tests.fakes import case_result, entry
from aid.tests.test_unconfirmed import snapshot
from aid.tryout_mark import FIRST_ROW

NOW = datetime(2026, 12, 22, 12, 0)
HOUR, DAY = timedelta(hours=1), timedelta(days=1)
NL, EN = STRINGS["nl"], STRINGS["en"]
# The statuses of the result and the records of steps/09_close.json that make each state of a case that has a result.
RESULT = {"closed_itself": "closed", "closed_by_you": "closed", "replaced": "closed", "review": "review", "failed": "failed",
          "handled": "failed", "waiting": "waiting"}
UNREAD_SCAN = "ReaderError: no text layer; class unknown"


def put_case(cases: Path, po: str | None, *, ago: timedelta = HOUR, supplier: str | None = "S07", state: str = "closed_itself", name: str = "conf.pdf",
             more: tuple[str, ...] = (), order: tuple[str, ...] = (), reading: tuple[str, ...] = (), kind: str = "confirmation",
             content: bytes = b"%PDF-1.4\n% made up\n") -> Path:
    """A case folder for the PO, opened `ago` before NOW with the document `name` (and the other documents `more`), in the state `state`
    (a key of STATES, or "replaced", or "reading" for a case without a result), and with the item codes `order` in its step 01 and
    `reading` in its step 02, as the pipeline writes the two; returns its folder."""
    at = NOW - ago
    folder = cases.parent / "docs" / f"{po}_{at:%Y%m%dT%H%M%S}"
    files = []
    for each in (name, *more):
        (folder / each).parent.mkdir(parents=True, exist_ok=True)
        (folder / each).write_bytes(content)
        files.append(folder / each)
    case = open_case(cases, kind, files, po, at)
    if order:
        lines = [{"line_id": str(number), "item_code": {"value": code, "text": code}} for number, code in enumerate(order, 1)]
        case.write_step(1, "po_versions", {"versions": [{"version": 1, "po_number": po, "document": {"kind": "po", "lines": lines}}]})
    if reading:
        lines = [{"line_id": str(number), "item_code": {"value": code, "text": code}} for number, code in enumerate(reading, 1)]
        case.write_step(2, "read_document", {"kind": "confirmation", "lines": lines})
    if state != "reading":
        result = case_result(case.case_id, RESULT[state], supplier=None if state == "replaced" else supplier)
        case.write_step(8, "result", result.model_copy(update={"error": UNREAD_SCAN} if RESULT[state] == "failed" else {}))
    if state == "handled":
        (case.root / HANDLED_FILE).write_text(json.dumps({"at": NOW.isoformat()}), encoding="utf-8")
    if state in ("closed_by_you", "replaced"):
        action = "close" if state == "closed_by_you" else "replaced"
        case.write_step(9, "close", {"records": [{"action": action, "at": NOW.isoformat()}]})
    return case.root


def numbers(found: Found) -> list[str | None]:
    return [case.po_number for case in found.cases]


def text_of(markup: str) -> str:
    """The words of the markup as a browser shows them: its tags gone, its escapes undone, its white space folded."""
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]*>", " ", markup))).strip()


@pytest.fixture
def cases(tmp_path):
    (tmp_path / "cases").mkdir()
    return tmp_path / "cases"


# --- the text ---

def test_an_empty_text_gives_the_newest_cases_of_the_period(cases):
    put_case(cases, "250103", ago=10 * DAY)
    put_case(cases, "250102", ago=3 * DAY)
    put_case(cases, "250101", ago=HOUR)
    assert numbers(find(cases, "", 7, NOW)) == ["250101", "250102"]
    assert numbers(find(cases, "  \t ", None, NOW)) == ["250101", "250102", "250103"]
    assert numbers(find(cases, " - / ", 30, NOW)) == ["250101", "250102", "250103"]       # no letter or digit: nothing to look for
    assert find(cases, "", 7, NOW).cases[0].matched == ()


def test_a_search_on_the_order_number(cases):
    put_case(cases, "250107", supplier="S01")
    put_case(cases, "250108", supplier="S02")
    found = find(cases, "250107", None, NOW)
    assert numbers(found) == ["250107"] and found.cases[0].matched == ("po",) and found.more == 0 and found.unread == 0
    assert numbers(find(cases, "0108", None, NOW)) == ["250108"]                          # a part of a number finds it too
    assert numbers(find(cases, "250109", None, NOW)) == []


def test_a_search_on_the_supplier(cases):
    put_case(cases, "250101", supplier="Jansen Hydrauliek B.V.", name="a.pdf")
    put_case(cases, "250102", supplier="Müller GmbH", name="b.pdf")
    found = find(cases, "jansen hydrauliek", None, NOW)
    assert numbers(found) == ["250101"] and found.cases[0].supplier == "Jansen Hydrauliek B.V." and found.cases[0].matched == ("supplier",)
    assert numbers(find(cases, "BV", None, NOW)) == ["250101"]                            # the dots of "B.V." do not count
    assert numbers(find(cases, "muller", None, NOW)) == ["250102"]                        # nor does the dot over a letter


def test_a_search_on_a_file_name_of_the_case(cases):
    put_case(cases, "250101", name="Orderbevestiging 4711.pdf", more=("Pakbon voorblad.pdf",))
    put_case(cases, "250102", name="other.pdf")
    first = find(cases, "orderbevestiging", None, NOW)
    assert numbers(first) == ["250101"] and first.cases[0].file == "Orderbevestiging 4711.pdf" and first.cases[0].matched == ("file",)
    assert numbers(find(cases, "pakbon", None, NOW)) == ["250101"]                        # the second file of the case counts as well
    assert numbers(find(cases, "4711.PDF", None, NOW)) == ["250101"]


def test_a_search_on_an_item_code_of_the_order_or_of_the_confirmation(cases):
    put_case(cases, "250101", order=("KM-0701", "KM-0702"), reading=("KM-0701", "X-9"), name="a.pdf")
    put_case(cases, "250102", order=("KM-0801",), reading=("Z 1000",), name="b.pdf")
    both = find(cases, "km-0701", None, NOW)
    assert numbers(both) == ["250101"] and both.cases[0].matched == ("item",)
    assert numbers(find(cases, "KM-0702", None, NOW)) == ["250101"]                       # a code of the order only
    assert numbers(find(cases, "x9", None, NOW)) == ["250101"]                            # a code of the confirmation only
    assert numbers(find(cases, "z1000", None, NOW)) == ["250102"]
    assert numbers(find(cases, "km-08", None, NOW)) == ["250102"]
    assert numbers(find(cases, "KM-9999", None, NOW)) == []


@pytest.mark.parametrize("typed", ["km-0701", "KM 0701", "km0701", "K.M/0701", "  Km - 0701  ", "KM_0701", "(km)0701"])
def test_case_spaces_and_punctuation_inside_a_code_do_not_matter(cases, typed):
    put_case(cases, "250101", order=("KM-0701",))
    put_case(cases, "250102", order=("KM-0801",))
    assert numbers(find(cases, typed, None, NOW)) == ["250101"]


def test_the_codes_are_found_in_a_step_written_in_any_form(cases):
    folder = put_case(cases, "250107", name="a.pdf")
    (folder / "steps" / "01_po_versions.json").write_text(
        '{"versions":[{"document":{"lines":[{"line_id":"1","item_code":{"text":"Art. \\u00e9-12","value":"E-12","source":null}},'
        '{"item_code":{"value":null,"text":"Q \\"7\\""}},{"item_code":null},{"note":"no \\"item_code\\": here"}]}}]}\n', encoding="utf-8")
    (folder / "steps" / "02_read_document.json").write_text('{\n "lines": [\n  {\n   "item_code": {\n    "value": "KM-0701"\n   }\n  }\n ]\n}\n',
                                                            encoding="utf-8")
    assert numbers(find(cases, "e12", None, NOW)) == ["250107"] and numbers(find(cases, "art e 12", None, NOW)) == ["250107"]
    assert numbers(find(cases, "q7", None, NOW)) == ["250107"] and numbers(find(cases, "km0701", None, NOW)) == ["250107"]
    assert numbers(find(cases, "here", None, NOW)) == []                 # words inside another value are no item codes
    assert find(cases, "km0701", None, NOW).unread == 0


def test_a_code_printed_with_other_marks_is_found_all_the_same(cases):
    put_case(cases, "250101", reading=("KM 07/01",))
    assert numbers(find(cases, "KM-0701", None, NOW)) == ["250101"]


def test_every_word_of_the_text_must_be_found_somewhere_in_the_case(cases):
    put_case(cases, "250101", supplier="S07", name="conf.pdf", order=("KM-0701",))
    put_case(cases, "250102", supplier="S07", name="other.pdf", order=("KM-0801",))
    put_case(cases, "250103", supplier="S08", name="conf.pdf", order=("KM-0701",))
    found = find(cases, "S07 km-0701", None, NOW)                       # one word in the supplier, the other in an item code
    assert numbers(found) == ["250101"] and found.cases[0].matched == ("supplier", "item")
    assert numbers(find(cases, "km-0701 s08", None, NOW)) == ["250103"]
    assert numbers(find(cases, "S07 km-9999", None, NOW)) == []          # a word that is found nowhere finds nothing
    assert numbers(find(cases, "conf s07", None, NOW)) == ["250101"]
    assert find(cases, "conf s07", None, NOW).cases[0].matched == ("supplier", "file")


def test_a_word_found_in_two_places_names_both(cases):
    put_case(cases, "250107", supplier="S07", name="S07_conf.pdf")
    [case] = find(cases, "s07", None, NOW).cases
    assert case.matched == ("supplier", "file")
    assert case.matched == tuple(kind for kind in KINDS if kind in case.matched)         # in the order of the four


@pytest.mark.parametrize("typed", ["PO 250107", "PO250107", "po:250107", "order 250107", "Inkooporder 250107", "Purchase order 250107",
                                   "PO-250107", "  PO  250107  "])
def test_the_words_people_put_before_an_order_number_do_not_count(cases, typed):
    put_case(cases, "250107", supplier="Delta Pompen", name="a.pdf")
    put_case(cases, "250108", supplier="S02", name="b.pdf")
    assert numbers(find(cases, typed, None, NOW)) == ["250107"]


def test_such_a_word_counts_where_no_order_number_follows_it(cases):
    put_case(cases, "250107", supplier="Delta Pompen", order=("PO-12",), name="a.pdf")
    assert numbers(find(cases, "po", None, NOW)) == ["250107"] and numbers(find(cases, "po 12", None, NOW)) == ["250107"]
    assert numbers(find(cases, "order delta", None, NOW)) == []


def test_a_word_is_never_found_across_two_places(cases):
    put_case(cases, "250107", supplier="S01", name="conf.pdf")
    assert numbers(find(cases, "7S01", None, NOW)) == []                 # the end of the number and the start of the supplier
    assert numbers(find(cases, "S01conf", None, NOW)) == []


def test_the_case_id_and_its_time_are_not_looked_in(cases):
    put_case(cases, "250107", ago=HOUR)
    assert numbers(find(cases, "20261222", None, NOW)) == []
    assert numbers(find(cases, "T11", None, NOW)) == []


# --- the period, the order and the limit ---

@pytest.mark.parametrize("days, expected", [(7, ["250101", "250102"]), (30, ["250101", "250102", "250103"]),
                                            (90, ["250101", "250102", "250103", "250104"]), (None, ["250101", "250102", "250103", "250104", "250105"]),
                                            (1, ["250101"]), (0, [])])
def test_over_each_period(cases, days, expected):
    for po, ago in (("250105", 400 * DAY), ("250104", 60 * DAY), ("250103", 20 * DAY), ("250102", 6 * DAY + 23 * HOUR), ("250101", 2 * HOUR)):
        put_case(cases, po, ago=ago)
    assert numbers(find(cases, "", days, NOW)) == expected
    assert numbers(find(cases, "s07", days, NOW)) == expected


def test_the_period_counts_cases_that_are_not_done_as_well(cases):
    put_case(cases, "250101", ago=40 * DAY, state="review")
    put_case(cases, "250102", ago=40 * DAY, state="failed")
    assert numbers(find(cases, "", 7, NOW)) == []                        # a case of the page's list, found only within its period
    assert numbers(find(cases, "", 90, NOW)) == ["250102", "250101"]


def test_newest_first_and_the_cases_left_out_over_the_limit(cases):
    for number in range(1, 8):
        put_case(cases, f"2501{number:02d}", ago=number * HOUR)
    found = find(cases, "", None, NOW, limit=3)
    assert numbers(found) == ["250101", "250102", "250103"] and found.more == 4 and found.unread == 0
    assert find(cases, "", None, NOW, limit=7).more == 0 and find(cases, "", None, NOW, limit=100).more == 0
    assert find(cases, "s07", None, NOW, limit=0) == Found([], 7, 0)


def test_whether_the_page_has_one_case_open_is_told_as_a_search_tells_it_by_its_own_files(cases, monkeypatch):
    """The press on a case of the start page asks it of that case alone, of any age and in any state, and looks at no other folder."""
    ids = [put_case(cases, f"2501{at:02}", ago=(1 + 40 * at) * DAY, state=state).name for at, state in enumerate((*RESULT, "reading"))]
    undone = put_case(cases, "250150", state="closed_itself")
    WriteLog(undone).append(entry("po_line_price", "12.50", "14.00", "e1").model_copy(update={"case_id": undone.name, "status": "done"}))
    found = {case.case_id: case.open for case in find(cases, "", None, NOW).cases}
    assert set(found) == {*ids, undone.name} and found[undone.name] and set(found.values()) == {True, False}
    monkeypatch.setattr(finder, "_cases", lambda *_: pytest.fail("every folder was looked at"))
    assert {case_id: finder.is_open(cases, case_id) for case_id in found} == found
    (cases / "empty").mkdir()
    (undone / "case.json").write_text("{", encoding="utf-8")
    assert not any(finder.is_open(cases, case_id) for case_id in (undone.name, "empty", "no-such-case", "", "..", "../cases", "."))


def test_the_default_limit_is_fifty(cases):
    assert LIMIT == 50
    for number in range(53):
        put_case(cases, f"{250200 + number}", ago=(number + 1) * HOUR, name=f"{number}.pdf")
    found = find(cases, "", None, NOW)
    assert len(found.cases) == 50 and found.more == 3 and found.cases[0].po_number == "250200"


def test_two_cases_that_came_at_one_moment_are_in_the_order_of_their_ids(cases):
    put_case(cases, "250102", ago=HOUR, name="a.pdf")
    put_case(cases, "250101", ago=HOUR, name="b.pdf")
    assert numbers(find(cases, "", None, NOW)) == ["250102", "250101"]    # as the page's list orders them: the later id first


def test_a_case_has_the_day_it_came_its_file_and_its_supplier(cases):
    put_case(cases, "250107", ago=3 * DAY + 2 * HOUR, supplier="S07", name="MU07_conf.pdf")
    [case] = find(cases, "", None, NOW).cases
    assert case == FoundCase(case_id=case.case_id, po_number="250107", supplier="S07", file="MU07_conf.pdf", day=datetime(2026, 12, 19, 10, 0).date(),
                             state="closed_itself", open=False, matched=(), tryout=False, cart=False)
    assert case.case_id == "250107_20261219T100000"


# --- the state of each case, in the page's own words ---

@pytest.mark.parametrize("state", ["closed_itself", "closed_by_you", "review", "failed", "handled", "waiting", "reading"])
def test_each_state_is_the_one_the_page_gives_the_case(cases, state):
    folder = put_case(cases, "250107", state=state)
    [case] = find(cases, "", None, NOW).cases
    [line] = status.case_lines(cases, NOW)
    assert case.state == state == line.state and Path(cases / case.case_id) == folder


def test_a_case_that_waits_for_the_ai_service_has_that_state(cases):
    put_case(cases, "250107", state="reading")
    (cases / status.STATE_FILE).write_text(json.dumps({"last_sent": None, "reported": [], "skipped": [], status.COPILOT_DOWN: {"since": NOW.isoformat()}}),
                                           encoding="utf-8")
    assert [case.state for case in find(cases, "", None, NOW).cases] == ["copilot_wait"]


def test_a_replaced_case_is_found_and_says_that_it_is_replaced(cases):
    put_case(cases, "250107", state="replaced", name="MU07_conf.pdf")
    put_case(cases, "250108", state="closed_itself")
    assert status.case_lines(cases, NOW)[0].po_number == "250108" and len(status.case_lines(cases, NOW)) == 1      # the page's list leaves it out
    found = find(cases, "250107", None, NOW)
    assert [(case.po_number, case.state, case.supplier, case.file, case.open) for case in found.cases] == [("250107", "replaced", None, "MU07_conf.pdf", False)]
    assert numbers(find(cases, "", None, NOW)) == ["250108", "250107"] and found.unread == 0


def test_a_case_of_the_capture_server_marked_as_replaced_is_found_as_replaced(cases):
    folder = put_case(cases, "250107", state="review")
    (folder / "capture.json").write_text(json.dumps({"replaced_by": "250107_20261222T110000"}), encoding="utf-8")
    assert [(case.state, case.open) for case in find(cases, "", None, NOW).cases] == [("replaced", False)]


def test_a_trial_is_found_and_says_that_it_is_a_trial(cases):
    trial = pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "made-up try-out order confirmation")
    put_case(cases, "250103", name="PROEF orderbevestiging 250103.pdf", content=trial)
    put_case(cases, "250104", name="conf.pdf")
    found = {case.po_number: case.tryout for case in find(cases, "", None, NOW).cases}
    assert found == {"250103": True, "250104": False}


def test_a_cart_of_the_pre_check_is_found(cases):
    put_case(cases, "250201", kind="cart", name="CART01.html", content=b"<html><body><h1>Webshop</h1></body></html>", supplier="S21")
    put_case(cases, "250202", name="conf.pdf")
    found = {case.po_number: case.cart for case in find(cases, "s21", None, NOW).cases}
    assert found == {"250201": True}
    assert {case.po_number: case.cart for case in find(cases, "", None, NOW).cases} == {"250202": False, "250201": True}


def test_the_states_are_the_pages_states_and_nothing_but_replaced_is_added():
    assert finder.REPLACED == "replaced" and "replaced" not in status.STATES
    assert set(finder.TONE) == set(status.STATES) | {finder.REPLACED}
    for language in STRINGS.values():
        assert all(f"state:{state}" in language for state in status.STATES) and "find_state:replaced" in language


def test_a_case_is_open_on_the_page_while_the_page_offers_it(cases):
    for po, state in (("250101", "review"), ("250102", "failed"), ("250103", "handled"), ("250104", "closed_itself"), ("250105", "waiting"),
                      ("250106", "closed_by_you"), ("250107", "reading"), ("250108", "replaced")):
        put_case(cases, po, state=state, name=f"{po}.pdf")
    assert {case.po_number: case.open for case in find(cases, "", None, NOW).cases} == {
        "250101": True, "250102": True, "250103": False, "250104": False, "250105": False, "250106": False, "250107": False, "250108": False}


def test_a_closed_case_with_a_write_to_undo_is_open_on_the_page(cases):
    folder = put_case(cases, "250104", state="closed_itself")
    made = entry("po_line_price", "12.50", "14.00", "e1").model_copy(update={"case_id": folder.name, "status": "done"})
    WriteLog(folder).append(made)
    assert [case.open for case in find(cases, "", None, NOW).cases] == [True]
    WriteLog(folder).append(entry("po_line_price", "14.00", "12.50", "e2").model_copy(update={"case_id": folder.name, "status": "done", "undo_of": "e1"}))
    assert [case.open for case in find(cases, "", None, NOW).cases] == [False]        # undone: nothing left to undo
    prepared = put_case(cases, "250105", state="closed_itself", name="p.pdf")
    WriteLog(prepared).append(entry("po_line_price", "12.50", "14.00", "e3").model_copy(update={"case_id": prepared.name, "status": "prepared"}))
    assert {case.po_number: case.open for case in find(cases, "", None, NOW).cases} == {"250104": False, "250105": False}   # only prepared


# --- what cannot be read ---

def test_a_folder_without_a_result_is_found_as_a_case_that_is_being_read(cases):
    put_case(cases, "250107", state="reading", order=("KM-0701",), reading=("KM-0701",))
    found = find(cases, "km-0701", None, NOW)
    assert [(case.po_number, case.state, case.supplier) for case in found.cases] == [("250107", "reading", None)] and found.unread == 0


def test_a_folder_that_is_being_made_is_no_case_yet(cases):
    put_case(cases, "250107")
    (cases / "250108_20261222T110000" / "input").mkdir(parents=True)                      # open_case writes case.json last
    (cases / "250108_20261222T110000" / "input" / "conf.pdf").write_bytes(b"%PDF-1.4\n")
    (cases / "prepared").mkdir()
    (cases / "prepared" / "prepared_changes.csv").write_text("entry_id\n", encoding="utf-8")
    (cases / "outbox").mkdir()
    found = find(cases, "", None, NOW)
    assert numbers(found) == ["250107"] and found.unread == 0


def test_a_case_json_that_is_being_written_leaves_the_rest_alone(cases):
    put_case(cases, "250107")
    other = put_case(cases, "250108", ago=2 * HOUR, name="b.pdf")
    (other / "case.json.tmp").write_text('{"case_id": "250108_', encoding="utf-8")          # the file the next write makes first
    (other / "steps" / "08_result.json.tmp").write_text('{"case_id"', encoding="utf-8")
    assert numbers(find(cases, "", None, NOW)) == ["250107", "250108"] and find(cases, "", None, NOW).unread == 0


@pytest.mark.parametrize("damage", ["case.json", "steps/08_result.json"])
def test_a_folder_with_a_damaged_file_is_counted_and_the_others_are_found(cases, damage):
    put_case(cases, "250107", ago=2 * HOUR, name="a.pdf")
    broken = put_case(cases, "250108", ago=HOUR, name="b.pdf")
    (broken / damage).write_text('{"case_id": "250108_2026', encoding="utf-8")
    found = find(cases, "", None, NOW)
    assert numbers(found) == ["250107"] and found.unread == 1
    again = find(cases, "s07", 30, NOW)
    assert numbers(again) == ["250107"] and again.unread == 1


def test_a_folder_that_is_read_again_after_it_was_damaged_comes_back(cases):
    put_case(cases, "250107", ago=2 * HOUR)
    broken = put_case(cases, "250108", ago=HOUR, name="b.pdf")
    good = (broken / "steps" / "08_result.json").read_text(encoding="utf-8")
    (broken / "steps" / "08_result.json").write_text("{", encoding="utf-8")
    assert find(cases, "", None, NOW).unread == 1
    (broken / "steps" / "08_result.json").write_text(good, encoding="utf-8")
    again = find(cases, "", None, NOW)
    assert numbers(again) == ["250108", "250107"] and again.unread == 0


def test_a_damaged_step_is_counted_for_a_search_of_item_codes_only(cases):
    put_case(cases, "250107", ago=2 * HOUR, order=("KM-0701",), name="a.pdf")
    broken = put_case(cases, "250108", ago=HOUR, order=("KM-0801",), reading=("KM-0801",), name="b.pdf")
    (broken / "steps" / "02_read_document.json").write_text('{"lines": [{"item_code"', encoding="utf-8")
    assert find(cases, "", None, NOW).unread == 0                                          # no codes are asked for
    assert find(cases, "250108", None, NOW).unread == 1 and numbers(find(cases, "250108", None, NOW)) == ["250108"]
    found = find(cases, "km-0701", None, NOW)
    assert numbers(found) == ["250107"] and found.unread == 1                              # its codes could not be looked in


def test_a_step_that_a_case_does_not_have_is_no_fault(cases):
    put_case(cases, "250107", state="reading")
    put_case(cases, "250108", order=("KM-0801",), name="b.pdf")                            # no step 02: nothing was read
    found = find(cases, "km-0801", None, NOW)
    assert numbers(found) == ["250108"] and found.unread == 0 and find(cases, "km-0801 s07", None, NOW).unread == 0


def test_a_cases_root_that_is_not_there_holds_nothing(tmp_path):
    assert find(tmp_path / "nowhere", "", None, NOW) == Found([], 0, 0)
    assert find(tmp_path / "nowhere", "s07", 7, NOW, limit=5) == Found([], 0, 0)


def test_nothing_is_written(cases):
    put_case(cases, "250107", order=("KM-0701",), reading=("KM-0701",))
    put_case(cases, "250108", state="reading", name="b.pdf")
    before = snapshot(cases)
    find(cases, "km-0701", None, NOW)
    find(cases, "", 7, NOW)
    html(find(cases, "s07", None, NOW), NL)
    assert snapshot(cases) == before


# --- the cache ---

def test_a_second_search_reads_no_case_again(cases, monkeypatch):
    for number in range(1, 6):
        put_case(cases, f"2501{number:02d}", ago=number * HOUR, order=(f"KM-0{number}",), reading=(f"KM-0{number}",), name=f"{number}.pdf")
    read = []
    original = finder._read_codes
    monkeypatch.setattr(finder, "_read_codes", lambda folder: read.append(folder.name) or original(folder))
    assert numbers(find(cases, "km-03", None, NOW)) == ["250103"] and len(read) == 5
    read.clear()
    assert numbers(find(cases, "km-03", None, NOW)) == ["250103"] and numbers(find(cases, "km-04", None, NOW)) == ["250104"] and read == []


def test_a_search_without_a_word_reads_no_item_codes(cases, monkeypatch):
    for number in range(1, 4):
        put_case(cases, f"2501{number:02d}", ago=number * HOUR, order=("KM-01",), name=f"{number}.pdf")
    read = []
    monkeypatch.setattr(finder, "_read_codes", lambda folder: read.append(folder.name) or ())
    assert len(find(cases, "", None, NOW).cases) == 3 and len(find(cases, " - ", 7, NOW).cases) == 3 and read == []


def test_item_codes_are_read_only_for_the_cases_of_the_period(cases, monkeypatch):
    put_case(cases, "250101", ago=HOUR, order=("KM-01",), name="1.pdf")
    put_case(cases, "250102", ago=2 * HOUR, order=("KM-02",), name="2.pdf")
    put_case(cases, "250103", ago=30 * DAY, order=("KM-03",), name="3.pdf")
    read = []
    original = finder._read_codes
    monkeypatch.setattr(finder, "_read_codes", lambda folder: read.append(folder.name[:6]) or original(folder))
    assert numbers(find(cases, "km", 7, NOW)) == ["250101", "250102"] and sorted(read) == ["250101", "250102"]
    assert numbers(find(cases, "km", None, NOW)) == ["250101", "250102", "250103"] and sorted(read) == ["250101", "250102", "250103"]


def test_a_case_that_changed_is_read_again(cases):
    folder = put_case(cases, "250107", order=("KM-0701",), reading=("KM-0701",), state="review")
    assert [case.state for case in find(cases, "km-0701", None, NOW).cases] == ["review"]
    case = open_case.__globals__["load_case"](cases, folder.name)
    case.write_step(2, "read_document", {"lines": [{"line_id": "1", "item_code": {"value": "ZZ-1", "text": "ZZ-1"}}]})
    case.write_step(1, "po_versions", {"versions": []})
    assert numbers(find(cases, "km-0701", None, NOW)) == [] and numbers(find(cases, "zz1", None, NOW)) == ["250107"]
    case.write_step(8, "result", case_result(case.case_id, "closed", supplier="S99"))
    [closed] = find(cases, "zz1", None, NOW).cases
    assert (closed.state, closed.supplier, closed.open) == ("closed_itself", "S99", False)


def test_a_case_that_is_gone_is_gone_from_the_list(cases):
    folder = put_case(cases, "250107")
    put_case(cases, "250108", ago=2 * HOUR, name="b.pdf")
    assert len(find(cases, "", None, NOW).cases) == 2
    for path in sorted(folder.rglob("*"), reverse=True):
        path.rmdir() if path.is_dir() else path.unlink()
    folder.rmdir()
    assert numbers(find(cases, "", None, NOW)) == ["250108"]


def test_the_cache_is_kept_for_each_cases_root(tmp_path):
    one, two = tmp_path / "one" / "cases", tmp_path / "two" / "cases"
    one.mkdir(parents=True), two.mkdir(parents=True)
    put_case(one, "250101", order=("KM-0101",))
    put_case(two, "250202", order=("KM-0202",))
    assert numbers(find(one, "km-0101", None, NOW)) == ["250101"] and numbers(find(two, "km-0101", None, NOW)) == []
    assert numbers(find(two, "km-0202", None, NOW)) == ["250202"] and numbers(find(one, "km-0202", None, NOW)) == []


# --- records of a real run ---

def test_the_item_codes_of_a_real_run_are_found(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, writer=PreparedWriter(tmp_path))
    case = open_upload_case(d.settings.cases_root, [madeup_out / "MU07_conf.pdf"], "250107", "confirmation", datetime(2026, 11, 12, 9, 0))
    run_case(case, d)
    found = find(d.settings.cases_root, "km 0701", None, datetime(2026, 11, 12, 12, 0))
    assert [(c.po_number, c.supplier, c.file, c.state, c.matched, c.open) for c in found.cases] == [
        ("250107", "S07", "MU07_conf.pdf", "review", ("item",), True)]
    assert numbers(find(d.settings.cases_root, "s07 mu07 0701", None, datetime(2026, 11, 12, 12, 0))) == ["250107"]
    assert numbers(find(d.settings.cases_root, "km-0899", None, datetime(2026, 11, 12, 12, 0))) == []


# --- the list as HTML ---

def one_of_each(cases: Path) -> None:
    for number, state in enumerate(("review", "failed", "waiting", "closed_itself", "closed_by_you", "replaced", "reading"), 1):
        put_case(cases, f"25010{number}", ago=number * HOUR, state=state, name=f"MU0{number}_conf.pdf")


def rows(markup: str) -> list[str]:
    return re.findall(r'<tr class="is-press" data-case=.*?</tr>', markup, re.S)


def table_of(markup: str) -> str:
    """The words of the table alone, without the line above it and those under it."""
    return text_of(re.search(r"<table.*</table>", markup, re.S)[0])


def test_one_line_to_press_for_each_case(cases):
    one_of_each(cases)
    found = find(cases, "", None, NOW)
    markup = html(found, NL)
    lines = rows(markup)
    assert len(lines) == 7 == len(found.cases)
    for case, line in zip(found.cases, lines):
        assert f' data-case="{case.case_id}">' in line and line.count(f'data-case="{case.case_id}"') == 2
        assert re.search(rf'<button type="button" class="ia-ov-open" data-case="{case.case_id}" aria-label="Inkooporder {case.po_number}">'
                         rf'{case.po_number}</button>', line)
        assert case.file in line and "22-12-2026" in line
    assert markup.count("data-case=") == 14 and "<script" not in markup and "onclick" not in markup


def test_the_line_above_the_list_counts_the_cases_and_names_what_was_searched(cases):
    one_of_each(cases)
    found = find(cases, "conf", None, NOW)
    assert '<p class="ia-state"><span>7 zaken met conf.</span></p>' in html(found, NL, " conf ")
    assert '<p class="ia-state"><span>7 cases with conf.</span></p>' in html(found, EN, "conf")
    assert "<span>7 zaken.</span>" in html(found, NL) and "<span>7 zaken met conf.</span>" in html(find(cases, "conf", None, NOW, limit=2), NL, "conf")
    assert "<span>1 zaak met &lt;b&gt;x&lt;/b&gt;.</span>" in html(find(cases, "250101", None, NOW), NL, "<b>x</b>")
    assert "Gezocht op inkooporder, leverancier, artikel en bestandsnaam." in text_of(html(found, NL))
    assert "Searched by purchase order, supplier, article and file name." in text_of(html(found, EN))


def test_the_line_of_a_case_in_dutch(cases):
    put_case(cases, "250107", ago=3 * DAY, supplier="S07", state="closed_by_you", name="MU07_conf.pdf", order=("KM-0701",))
    markup = html(find(cases, "km-0701 mu07", None, NOW), NL)
    assert table_of(markup) == ("Inkooporder Leverancier Datum Bestand Stand 250107 S07 19-12-2026 MU07_conf.pdf "
                                "Gevonden in: bestandsnaam, artikelcode Door u afgesloten")


def test_the_line_of_a_case_in_english(cases):
    put_case(cases, "250107", ago=3 * DAY, supplier="S07", state="closed_by_you", name="MU07_conf.pdf", order=("KM-0701",))
    markup = html(find(cases, "km-0701 mu07", None, NOW), EN)
    assert table_of(markup) == ("Purchase order Supplier Date File Status 250107 S07 19-12-2026 MU07_conf.pdf "
                                "Found in: file name, item code Closed by you")


@pytest.mark.parametrize("state", ["review", "failed", "handled", "waiting", "reading", "closed_itself", "closed_by_you", "replaced"])
def test_each_state_has_its_words_and_its_tone(cases, state):
    put_case(cases, "250107", state=state)
    for strings in (NL, EN):
        words = strings["find_state:replaced"] if state == "replaced" else strings[f"state:{state}"]
        markup = html(find(cases, "", None, NOW), strings)
        tone = f" tone-{finder.TONE[state]}" if state in ("review", "failed") else ""            # a colour and a sign for what asks something only
        [cell] = re.findall(r'<td class="ia-find-state">(.*?)</td>', markup)
        assert f'<span class="ia-word{tone}">' in cell and text_of(cell) == words and ("<svg" in cell) == bool(tone), (state, cell)
    assert finder.TONE["review"] == "attention" and finder.TONE["failed"] == "problem" and finder.TONE["closed_itself"] == "done"
    assert finder.TONE["waiting"] == "waiting" and set(finder.TONE.values()) <= {"attention", "problem", "done", "waiting"}


def test_the_words_of_the_state_replaced(cases):
    put_case(cases, "250107", state="replaced")
    assert "Vervangen door een nieuwe zaak" in html(find(cases, "", None, NOW), NL)
    assert "Replaced by a new case" in html(find(cases, "", None, NOW), EN)


def test_only_a_case_that_asks_something_has_a_colour_in_the_list(cases):
    """The state says what still waits: "Ter beoordeling" and "Mislukt" with their sign, every other state as quiet words. The way to the tab
    "Beoordelen" stands with the file of the case (test_overview_find.py)."""
    one_of_each(cases)
    markup = html(find(cases, "", None, NOW), NL)
    assert [text_of(cell) for cell in re.findall(r'<td class="ia-find-state">(.*?<svg.*?)</td>', markup)] == ["Ter beoordeling", "Mislukt"]
    assert "Open op" not in text_of(markup)


def test_a_trial_and_a_cart_say_what_they_are(cases):
    trial = pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "made-up try-out order confirmation")
    put_case(cases, "250103", name="PROEF orderbevestiging 250103.pdf", content=trial)
    put_case(cases, "250201", kind="cart", name="CART01.html", content=b"<html><body><h1>Webshop</h1></body></html>", ago=2 * HOUR)
    first, second = rows(html(find(cases, "", None, NOW), NL))
    assert "(proefdocument)" in text_of(first) and "(voorcontrole)" in text_of(second) and "(proefdocument)" not in text_of(second)
    first, second = rows(html(find(cases, "", None, NOW), EN))
    assert "(try-out document)" in text_of(first) and "(pre-check)" in text_of(second)


def test_a_case_without_an_order_number_or_a_supplier(cases):
    put_case(cases, None, supplier=None, state="reading", name="scan.pdf")
    assert table_of(html(find(cases, "", None, NOW), NL)).endswith("Stand onbekend onbekend 22-12-2026 scan.pdf Wordt gelezen")
    assert 'aria-label="Inkooporder onbekend"' in html(find(cases, "", None, NOW), NL)
    assert table_of(html(find(cases, "", None, NOW), EN)).endswith("Status unknown unknown 22-12-2026 scan.pdf Being read")


def test_a_supplier_named_with_markup_is_shown_as_text(cases):
    name, shown = ("<i>conf.pdf", "&lt;i&gt;conf.pdf") if os.name != "nt" else ("i&conf.pdf", "i&amp;conf.pdf")     # Windows allows no < in a name
    put_case(cases, "250107", supplier="<b>x</b>", name=name, order=("<script>alert(1)</script>",))
    found = find(cases, "x", None, NOW)
    assert numbers(found) == ["250107"] and found.cases[0].supplier == "<b>x</b>"
    for strings in (NL, EN):
        markup = html(found, strings)
        assert "<b>" not in markup and "<i>" not in markup and "<script" not in markup
        assert "<td>&lt;b&gt;x&lt;/b&gt;</td>" in markup and shown in markup
    assert "<b>x</b>" in text_of(html(found, NL))


def test_a_case_id_with_marks_stays_in_its_attribute(cases):
    found = Found([FoundCase('x" onclick="alert(1)', "250107", "S07", "a.pdf", NOW.date(), "review", True, ())], 0, 0)
    markup = html(found, NL)
    assert 'data-case="x&quot; onclick=&quot;alert(1)"' in markup and ' onclick="' not in markup


def test_how_many_more_and_how_many_could_not_be_read(cases):
    for number in range(1, 5):
        put_case(cases, f"2501{number:02d}", ago=number * HOUR, name=f"{number}.pdf")
    broken = put_case(cases, "250199", ago=9 * HOUR, name="x.pdf")
    (broken / "case.json").write_text("{", encoding="utf-8")
    assert "Er zijn nog 2 zaken die ook passen. Zoek preciezer om ze te zien." in text_of(html(find(cases, "", None, NOW, limit=2), NL))
    assert "1 map kon niet worden gelezen en staat niet in deze lijst." in text_of(html(find(cases, "", None, NOW, limit=2), NL))
    assert "2 more cases match. Search more closely to see them." in text_of(html(find(cases, "", None, NOW, limit=2), EN))
    assert "1 folder could not be read and is not in this list." in text_of(html(find(cases, "", None, NOW, limit=2), EN))
    one = text_of(html(find(cases, "", None, NOW, limit=3), NL))
    assert "Er is nog 1 zaak die ook past. Zoek preciezer om haar te zien." in one
    assert "1 more case matches. Search more closely to see it." in text_of(html(find(cases, "", None, NOW, limit=3), EN))
    two = Found([], 0, 2)
    assert "2 mappen konden niet worden gelezen en staan niet in deze lijst." in text_of(html(two, NL))
    assert "2 folders could not be read and are not in this list." in text_of(html(two, EN))


def test_nothing_found_says_so(cases):
    put_case(cases, "250107")
    nothing = find(cases, "zzz", None, NOW)
    assert html(nothing, NL).startswith('<p class="ia-state"><span>Er is geen zaak gevonden.</span></p>') and "<table" not in html(nothing, NL)
    assert html(nothing, EN).startswith('<p class="ia-state"><span>No case was found.</span></p>')
    unread = html(Found([], 0, 1), NL)
    assert "Er is geen zaak gevonden." in unread and "1 map kon niet worden gelezen" in unread


def test_the_list_holds_no_other_markup_than_its_own(cases):
    one_of_each(cases)
    markup = html(find(cases, "", None, NOW), NL)
    assert set(re.findall(r"</?([a-z0-9]+)", markup)) <= {
        "div", "table", "thead", "tbody", "tr", "th", "td", "button", "span", "p", "small", "svg", "path", "circle"}
    assert 'aria-label="Gevonden zaken"' in markup and 'aria-label="Cases found"' in html(find(cases, "", None, NOW), EN)


# --- the CSS of the block ---

def classes_of(markup: str) -> set[str]:
    """The classes of the page's own that the markup uses: those of the list and of the case file."""
    return {name for found in re.findall(r'class="([^"]*)"', markup) for name in found.split() if name.startswith(("ia-find", "ia-dossier", "ia-nowrap"))}


def test_the_css_is_one_block_of_its_own_in_the_page_css():
    css, rest = look.FIND_CSS, re.sub(r"/\*.*?\*/", "", look.PAGE_CSS.replace(look.FIND_CSS, ""), flags=re.S)
    assert look.PAGE_CSS.count(css) == 1                                     # blocks of other builds may follow it
    assert ".ia-find" in css and ".ia-dossier" in css and ".ia-nowrap" in css
    assert not any(name in rest for name in (".ia-find-", ".ia-dossier", ".ia-nowrap"))      # no rule of the block stands outside it, but
    assert re.findall(r"\.ia-find[^\n{]*", rest) == [".ia-find small "]                                # the small lines of every table of the tab


def test_the_css_has_the_colours_and_the_sizes_that_the_page_has():
    css, rest = look.FIND_CSS, look.PAGE_CSS.replace(look.FIND_CSS, "")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", css), "colours come from the variables of the page"
    defined = set(re.findall(r"(--ia-[a-z0-9-]+)\s*:", look.PAGE_CSS))
    assert set(re.findall(r"var\((--ia-[a-z0-9-]+)", css)) <= defined
    sizes = set(re.findall(r"(?:font-size|line-height|border-radius): *(?:var\([^)]*\)|[0-9.]+px)", css))
    assert sizes <= set(re.findall(r"(?:font-size|line-height|border-radius): *(?:var\([^)]*\)|[0-9.]+px)", rest))
    check_bans(css)
    for banned in ("anywhere", "position: fixed"):
        assert banned not in css, banned


def test_every_class_the_list_uses_has_a_rule(cases):
    one_of_each(cases)
    names = classes_of(html(find(cases, "", None, NOW), NL)) | classes_of(html(find(cases, "250105 mu05", None, NOW), NL))
    names -= {"ia-find-mark", "ia-find-hit", "ia-find-note", "ia-find-state"}              # small lines of every table of the tab, and names for the tests
    assert {"ia-find", "ia-find-order", "ia-find-day"} == names
    for name in names:
        assert re.search(rf"\.{name}[ ,.:{{]", look.FIND_CSS), name


# --- the strings and the module ---

def test_the_strings_of_the_finder_are_in_both_languages_with_the_same_fields():
    keys = {key for key in NL if key.startswith("find_")}
    assert keys == {key for key in EN if key.startswith("find_")} and len(keys) >= 20
    for key in keys:
        assert re.findall(r"\{(\w+)\}", NL[key]) == re.findall(r"\{(\w+)\}", EN[key]), key
        assert "\u2014" not in NL[key] + EN[key] and "\u2013" not in NL[key] + EN[key], key
        assert NL[key].strip() and EN[key].strip() and NL[key] != EN[key], key


def test_the_finder_needs_no_page_library():
    found = subprocess.run([sys.executable, "-B", "-c", "import sys, aid.review.finder; print('gradio' in sys.modules)"], capture_output=True,
                           text=True, check=True)
    assert found.stdout.strip() == "False"
