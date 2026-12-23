"""Tests of the orders without a confirmation (aid/unconfirmed.py): which orders of the store no case folder names, how long they wait,
the buyer's notes, the reminder e-mail and its mailto link, and that nothing is written into a case or the store. All files are made
up under tmp_path."""
import hashlib
import json
import os
import time
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

from aid import unconfirmed
from aid.case import load_case, open_case
from aid.madeup.generate import BOLD, Row, Text, pdf_bytes
from aid.messaging import _deadline
from aid.messaging.working_days import days_off
from aid.order_reads import Named
from aid.po_store import PoStore, PoVersion
from aid.review.status import item_id
from aid.review.close import finish_replaced
from aid.schema import DocLine, DocValue, Document
from aid.tests.conftest import SETTINGS
from aid.tests.fakes import case_result
from aid.tryout_mark import FIRST_ROW
from aid.unconfirmed import MARKS_FILE, OpenOrder, OpenOrders, mark, mark_all_back, open_orders, reminder

TODAY = date(2026, 12, 22)                           # a Tuesday
WAIT = SETTINGS.model_copy(update={"ask_wait_working_days": 3, "supplier_emails": {"S07": "inkoop@example.com"}, "buyer_name": "Jan"})
FILED = datetime(2026, 11, 2, 10, 0)                 # the time every made-up po.json is given unless a test says otherwise


def put_order(root: Path, po: str, *, supplier: str | None = "S07", printed: str | None = "2026-12-01", days: tuple[str | None, ...] = ("2027-01-15",),
              folder: str = "v1", filed: datetime = FILED) -> Path:
    """The po.json of a made-up version (v<n>) or look (e<n>) of the order, one line to each delivery date, filed at `filed`."""
    lines = [DocLine(line_id=str(n), delivery_date=DocValue(value=day)) for n, day in enumerate(days, 1)]
    doc = Document(kind="po", po_reference=DocValue(value=po), supplier=DocValue(value=supplier), lines=lines)
    version = PoVersion(po_number=po, version=int(folder[1:]), version_date=printed, pdf_path=root / po / folder / "po.pdf", document=doc,
                        supplier=supplier, total=None, above_authorization=None)
    path = root / po / folder / "po.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(version.model_dump_json(indent=1) + "\n", encoding="utf-8")
    os.utime(path, (filed.timestamp(), filed.timestamp()))
    return path


def put_case(cases: Path, po: str | None, *, kind: str = "confirmation", at: datetime = datetime(2026, 12, 2, 9, 0), name: str = "conf.pdf",
             content: bytes = b"%PDF-1.4\n% made up\n", found_by: str | None = None) -> Path:
    """A case folder opened by open_case for the PO, with a made-up document; returns its folder."""
    source = cases.parent / "docs" / f"{po}_{at:%H%M%S}" / name
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(content)
    return open_case(cases, kind, [source], po, at, found_by=found_by).root


def listed(tmp_path: Path, settings=WAIT, today: date = TODAY):
    return open_orders(PoStore(tmp_path / "store"), tmp_path / "cases", settings, today)


def numbers(result) -> list[str]:
    return [order.po_number for order in result.orders]


@pytest.fixture
def folders(tmp_path):
    (tmp_path / "store").mkdir()
    (tmp_path / "cases").mkdir()
    return tmp_path / "store", tmp_path / "cases"


def snapshot(*roots: Path) -> dict[str, tuple[int, int, bytes]]:
    """Every file under the roots with its size, its modification time and its bytes, and every folder."""
    found = {}
    for root in roots:
        for path in sorted(root.rglob("*")):
            found[str(path)] = (path.stat().st_size, path.stat().st_mtime_ns, path.read_bytes() if path.is_file() else b"")
    return found


# --- which orders have no confirmation ---

def test_an_order_without_a_case_is_listed_with_its_facts(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", printed="2026-12-01", days=("2026-12-20", "2027-01-15", None))
    [order] = listed(tmp_path).orders
    assert order == OpenOrder(po_number="250106", supplier="S07", sent=date(2026, 12, 1), sent_by="printed", waited=15,
                              first_delivery=date(2026, 12, 20), overdue=True, address="inkoop@example.com", asked=None,
                              delivery_text="2026-12-20")


def test_each_kind_of_case_that_names_the_order_confirms_it(folders, tmp_path):
    store, cases = folders
    for po in ("250101", "250102", "250103", "250104", "250105", "250106"):
        put_order(store, po)
    put_case(cases, "250101")                                           # not read yet: no result
    review = put_case(cases, "250102")
    waiting = put_case(cases, "250103")
    failed = put_case(cases, "250104")
    closed = put_case(cases, "250105")
    for folder, status in ((review, "review"), (waiting, "waiting"), (failed, "failed"), (closed, "closed")):
        (folder / "steps").mkdir(exist_ok=True)
        (folder / "steps" / "08_result.json").write_text(json.dumps({"status": status}), encoding="utf-8")
    assert numbers(listed(tmp_path)) == ["250106"]


def test_a_cart_a_case_without_a_number_and_a_trial_do_not_confirm(folders, tmp_path):
    store, cases = folders
    for po in ("250101", "250102", "250103", "250104"):
        put_order(store, po)
    put_case(cases, "250101", kind="cart", name="cart.html")
    put_case(cases, None)                                               # unknown_<time>: names no order
    put_case(cases, "250103", content=pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "made-up try-out order confirmation"))
    put_case(cases, "250104", name="PROEF orderbevestiging 250104 20261201-090000.pdf",
             content=pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "x"))
    assert numbers(listed(tmp_path)) == ["250101", "250102", "250103", "250104"]


def test_a_real_case_beside_a_trial_confirms(folders, tmp_path):
    store, cases = folders
    put_order(store, "250103")
    put_case(cases, "250103", content=pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "made-up try-out order confirmation"))
    put_case(cases, "250103", at=datetime(2026, 12, 3, 9, 0))
    assert numbers(listed(tmp_path)) == []


def test_a_case_the_buyer_placed_on_the_order_confirms_it(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    put_case(cases, "250106", found_by="buyer")
    assert listed(tmp_path).orders == []


def test_a_replaced_case_names_no_order_but_its_replacement_does(folders, tmp_path):
    store, cases = folders
    for po in ("250106", "250107", "250108"):
        put_order(store, po)
    old = put_case(cases, "250106", found_by="guess")                 # a guess at 250106, replaced by a case on 250107
    new = put_case(cases, "250107", at=datetime(2026, 12, 3, 9, 0), found_by="buyer")
    guess = load_case(cases, old.name)
    guess.write_step(8, "result", case_result(guess.case_id, "review", supplier="S07"))
    finish_replaced(guess, new.name, datetime(2026, 12, 3, 9, 5), "nl")
    marked = put_case(cases, "250108", found_by="guess")                 # the capture server marked it, its finish still missing
    (marked / "capture.json").write_text(json.dumps({"replaced_by": new.name}), encoding="utf-8")
    assert numbers(listed(tmp_path)) == ["250106", "250108"]


def test_a_case_named_twice_is_one_confirmation(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    put_case(cases, "250106")
    put_case(cases, "250106", at=datetime(2026, 12, 3, 9, 0))
    assert listed(tmp_path).orders == []


# --- the wait ---

def test_the_wait_is_counted_in_working_days_over_a_weekend(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", printed="2026-12-18")                    # a Friday: Monday 21 is the first working day after it
    assert listed(tmp_path, today=date(2026, 12, 21)).orders == []
    assert listed(tmp_path, today=date(2026, 12, 22)).orders == []      # the second
    assert listed(tmp_path, today=date(2026, 12, 23)).orders == []      # the third: the wait ends today, it is not over
    [order] = listed(tmp_path, today=date(2026, 12, 24)).orders
    assert order.waited == 4


def test_a_weekend_counts_for_no_day(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", printed="2026-12-18")
    assert open_orders(PoStore(store), cases, WAIT.model_copy(update={"ask_wait_working_days": 1}), date(2026, 12, 20)).orders == []   # Sunday
    [order] = open_orders(PoStore(store), cases, WAIT.model_copy(update={"ask_wait_working_days": 1}), date(2026, 12, 22)).orders
    assert order.waited == 2


def test_the_count_is_the_one_of_messaging():
    midnight = datetime.min.time()
    for sent in (date(2026, 12, 18), date(2026, 12, 19), date(2026, 12, 20), date(2026, 12, 21), date(2025, 1, 1)):
        for today in (sent + timedelta(days=n) for n in range(0, 120, 1)):
            k = 0
            while _deadline(datetime.combine(sent, midnight), k + 1) <= datetime.combine(today, midnight):
                k += 1
            assert unconfirmed.working_days_since(sent, today) == k


def test_a_day_off_is_no_day_of_the_wait(folders):
    """The days of the setting non_working_days, as in the wait for an answer: Christmas Day and New Year's Day are no working days, and one
    that falls on a Saturday or a Sunday changes nothing."""
    off = days_off(["2026-12-25", "2026-12-26", "2027-01-01"])
    midnight = datetime.min.time()
    for sent in (date(2026, 12, 18), date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 25)):
        for today in (sent + timedelta(days=n) for n in range(0, 30)):
            k = 0
            while _deadline(datetime.combine(sent, midnight), k + 1, off) <= datetime.combine(today, midnight):
                k += 1
            assert unconfirmed.working_days_since(sent, today, off) == k
    store, cases = folders
    put_order(store, "250106", printed="2026-12-23")
    closed = WAIT.model_copy(update={"ask_wait_working_days": 2, "non_working_days": ["2026-12-25", "2027-01-01"]})
    assert open_orders(PoStore(store), cases, closed, date(2026, 12, 28)).orders == []            # the 24th and the 28th: two working days
    assert [order.waited for order in open_orders(PoStore(store), cases, closed, date(2026, 12, 29)).orders] == [3]
    every = closed.model_copy(update={"non_working_days": []})
    assert [order.waited for order in open_orders(PoStore(store), cases, every, date(2026, 12, 28)).orders] == [3]     # Christmas Day counted


def test_orders_not_yet_waiting_long_enough_are_counted(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", printed="2026-12-21")
    put_order(store, "250107", printed="2026-12-01")
    result = listed(tmp_path)
    assert numbers(result) == ["250107"] and result.not_yet == 1 and result.left_out == 0


def test_the_day_the_store_filed_the_order_when_it_prints_no_date(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", printed=None, filed=datetime(2026, 12, 3, 23, 30))
    [order] = listed(tmp_path).orders
    assert (order.sent, order.sent_by) == (date(2026, 12, 3), "filed")


def test_the_first_filing_counts_when_a_version_prints_no_date(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", printed=None, folder="v1", filed=datetime(2026, 12, 2, 9, 0))
    put_order(store, "250106", printed=None, folder="v2", filed=datetime(2026, 12, 10, 9, 0))
    [order] = listed(tmp_path).orders
    assert (order.sent, order.sent_by) == (date(2026, 12, 2), "filed")


def test_an_order_with_a_new_version_stands_as_its_latest_version(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", printed="2026-11-20", days=("2026-12-01",), folder="v1", filed=datetime(2026, 11, 20, 9, 0))
    put_order(store, "250106", printed="2026-12-10", days=("2027-02-01",), supplier="S08", folder="v2", filed=datetime(2026, 12, 10, 9, 0))
    [order] = listed(tmp_path).orders
    # sent at the first print of the order
    assert (order.sent, order.first_delivery, order.supplier, order.overdue) == (date(2026, 11, 20), date(2027, 2, 1), "S08", False)


def test_an_order_known_only_from_an_export_is_a_look(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", printed=None, supplier=None, folder="e1", filed=datetime(2026, 12, 4, 9, 0))
    [order] = listed(tmp_path).orders
    assert (order.sent, order.sent_by, order.supplier, order.address) == (date(2026, 12, 4), "filed", None, None)


def test_a_look_without_a_supplier_takes_the_one_of_the_latest_version(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", supplier="S09", printed=None, folder="v1", filed=datetime(2026, 11, 2, 9, 0))
    put_order(store, "250106", supplier=None, printed=None, folder="e1", filed=datetime(2026, 12, 4, 9, 0))
    [order] = listed(tmp_path).orders
    assert (order.supplier, order.sent) == ("S09", date(2026, 11, 2))          # the first filing of the order


def test_the_store_and_the_listing_agree_on_the_order_as_it_stands(folders, tmp_path, madeup_out):
    store_root, cases = folders
    store = PoStore(store_root)
    store.add(madeup_out / "MU03_po_v1.pdf")
    store.add(madeup_out / "MU03_po_v2.pdf")
    standing = store.as_it_stands("250103")
    [order] = open_orders(store, cases, WAIT, TODAY).orders
    assert (order.po_number, order.supplier) == ("250103", standing.supplier)
    assert order.sent == date.fromisoformat(store.versions("250103")[0].version_date) and standing.version == 2


def test_the_earliest_delivery_counts_a_week_and_a_range_by_their_last_day(folders, tmp_path):
    store, cases = folders
    put_order(store, "250101", days=("2027-01-20", "2026-12-23"))
    put_order(store, "250102", days=("2026-12-21/2026-12-24", "not a date", "2027-03-01"))
    put_order(store, "250103", days=("2026-W52",))                      # Monday 21 to Friday 25 December
    put_order(store, "250104", days=("nonsense", None))
    put_order(store, "250105", days=("2026-12-22",))
    by = {order.po_number: order for order in listed(tmp_path).orders}
    assert by["250101"].first_delivery == date(2026, 12, 23) and not by["250101"].overdue
    assert by["250102"].first_delivery == date(2026, 12, 24) and not by["250102"].overdue
    assert by["250103"].first_delivery == date(2026, 12, 25) and not by["250103"].overdue
    assert by["250104"].first_delivery is None and not by["250104"].overdue
    assert by["250105"].first_delivery == date(2026, 12, 22) and not by["250105"].overdue          # today has not passed
    assert numbers(listed(tmp_path, today=date(2026, 12, 23))).count("250105") == 1
    assert {o.po_number: o.overdue for o in listed(tmp_path, today=date(2026, 12, 23)).orders}["250105"]


def test_the_order_of_the_list(folders, tmp_path):
    store, cases = folders
    put_order(store, "250120", printed="2026-11-01", days=("2027-03-01",))       # the longest wait, not late
    put_order(store, "250121", printed="2026-12-10", days=("2026-12-15",))       # late, shorter wait
    put_order(store, "250122", printed="2026-12-05", days=("2026-12-15",))       # late, longer wait
    put_order(store, "250103", printed="2026-11-01", days=(None,))               # same wait as 250120: by the number
    put_order(store, "2501234", printed="2026-12-02", days=("2027-03-01",))
    assert numbers(listed(tmp_path)) == ["250122", "250121", "250103", "250120", "2501234"]


def test_a_supplier_without_an_address(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", supplier="S99")
    put_order(store, "250107", supplier=None)
    put_order(store, "250108", supplier="S07")
    by = {o.po_number: o for o in listed(tmp_path).orders}
    assert (by["250106"].address, by["250107"].supplier, by["250107"].address, by["250108"].address) == (None, None, None, "inkoop@example.com")


# --- what cannot be read, and what is not written ---

def test_what_cannot_be_read_is_passed_over_and_counted(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    put_order(store, "250107")
    (store / "250107" / "v1" / "po.json").write_text("{not json", encoding="utf-8")
    (store / "250108").mkdir()                                           # a folder without a version: no order
    put_order(store, "250109")
    case = put_case(cases, "250109")
    (case / "case.json").write_text("torn", encoding="utf-8")
    (cases / "stray").mkdir()                                            # not a case
    (cases / "notes.txt").write_text("x", encoding="utf-8")
    result = listed(tmp_path)
    assert numbers(result) == ["250106", "250109"] and result.skipped == 2


def test_a_missing_store_and_a_missing_cases_folder_give_nothing(tmp_path):
    result = open_orders(PoStore(tmp_path / "nothing"), tmp_path / "nowhere", WAIT, TODAY)
    assert (result.orders, result.left_out, result.not_yet, result.skipped) == ([], 0, 0, 0)


def test_calling_it_writes_nothing_into_a_case_or_the_store(folders, tmp_path):
    store, cases = folders
    for n in range(6):
        put_order(store, f"25010{n}")
    for po in ("250100", "250101"):
        put_case(cases, po)
    mark(cases, "asked", ["250102"], datetime(2026, 12, 20, 9, 0))
    before = snapshot(store, cases)
    listed(tmp_path)
    listed(tmp_path)
    assert snapshot(store, cases) == before


# --- the notes ---

def left_to_you(tmp_path: Path, file: str, data: bytes, *, reason: str = "more than one PO number", at: str = "2026-12-03T11:00:00") -> str:
    """A document that the scan left to the buyer: the file in processed/ of the watched folder <tmp_path>/inbox (an e-mail for a name
    "<e-mail>/<attachment>") and its line of review_items.jsonl, as the scan writes it; returns the item's id."""
    attachment = file.partition("/")[2]
    path = tmp_path / "inbox" / "processed" / file.partition("/")[0]
    path.parent.mkdir(parents=True, exist_ok=True)
    if attachment:
        message = EmailMessage()
        message["Subject"] = "Bevestiging van uw inkooporders"
        message.set_content("Beste,\n\nIn de bijlage.\n")
        message.add_attachment(data, maintype="application", subtype="pdf", filename=attachment)
        path.write_bytes(message.as_bytes())
    else:
        path.write_bytes(data)
    line = {"time": at, "file": file, "reason": reason, "sha256": hashlib.sha256(data).hexdigest()}
    with open(tmp_path / "cases" / "review_items.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    return item_id(at, file)


def confirmation_pdf(*lines: str) -> bytes:
    """A made-up document of one page with these lines of text."""
    return pdf_bytes([[Row([Text(0, line, BOLD, 10)]) for line in lines]], "made-up confirmation")


def named(tmp_path: Path, today: date = TODAY) -> dict[str, Named | None]:
    settings = WAIT.model_copy(update={"watched_folder": str(tmp_path / "inbox")})
    return {order.po_number: order.named for order in listed(tmp_path, settings, today).orders}


def test_an_order_that_the_document_of_a_case_names_is_marked_with_that_case(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    put_order(store, "250107")
    put_order(store, "250108")
    first = put_case(cases, "250106", at=datetime(2026, 12, 2, 9, 0))
    (first / "steps").mkdir(exist_ok=True)
    (first / "steps" / "02_several_orders.json").write_text(json.dumps({"orders": ["250107"]}), encoding="utf-8")
    assert named(tmp_path) == {"250107": Named("case", "250106", date(2026, 12, 2)), "250108": None}
    (first / "steps" / "02_several_orders.json").write_text(json.dumps({"orders": ["250108", "250107"]}), encoding="utf-8")        # read again
    assert named(tmp_path)["250108"] == Named("case", "250106", date(2026, 12, 2))


def test_an_order_that_a_document_left_to_the_buyer_names_is_marked_and_one_he_handled_too(folders, tmp_path):
    store, cases = folders
    for po in ("250106", "250107", "250108"):
        put_order(store, po)
    item = left_to_you(tmp_path, "two.pdf", confirmation_pdf("Orderbevestiging", "Inkooporder 250106", "Inkooporder 250107", "Order 999999"))
    assert named(tmp_path) == {"250106": Named("waiting"), "250107": Named("waiting"), "250108": None}
    with open(cases / "review_items_handled.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"id": item, "at": "2026-12-04T09:00:00"}) + "\n")
    assert named(tmp_path) == {"250106": Named("looked"), "250107": Named("looked"), "250108": None}


def test_the_attachment_of_an_e_mail_left_to_the_buyer_names_its_orders_and_another_reason_names_none(folders, tmp_path):
    store, cases = folders
    for po in ("250106", "250107", "250108"):
        put_order(store, po)
    left_to_you(tmp_path, "m.eml/two.pdf", confirmation_pdf("Orderbevestiging", "Inkooporder 250106", "Inkooporder 250107"))
    left_to_you(tmp_path, "scan.pdf", confirmation_pdf("Inkooporder 250108"), reason="no text layer; class unknown")
    assert named(tmp_path) == {"250106": Named("waiting"), "250107": Named("waiting"), "250108": None}


def test_a_document_left_to_the_buyer_that_is_gone_or_another_names_nothing(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    put_order(store, "250107")
    left_to_you(tmp_path, "two.pdf", confirmation_pdf("Inkooporder 250106", "Inkooporder 250107"))
    (tmp_path / "inbox" / "processed" / "two.pdf").write_bytes(confirmation_pdf("Inkooporder 250106 en 250107, een andere"))
    assert named(tmp_path) == {"250106": None, "250107": None}
    (tmp_path / "inbox" / "processed" / "two.pdf").unlink()
    assert named(tmp_path) == {"250106": None, "250107": None}


def test_asked_gives_the_day_of_the_last_note(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    mark(cases, "asked", ["250106"], datetime(2026, 12, 10, 9, 0))
    mark(cases, "asked", ["250106"], datetime(2026, 12, 15, 17, 0))
    [order] = listed(tmp_path).orders
    assert order.asked == date(2026, 12, 15)


def test_not_needed_leaves_the_order_out_and_back_takes_it_back(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    put_order(store, "250107")
    mark(cases, "not_needed", ["250106", "250107"], datetime(2026, 12, 10, 9, 0))
    result = listed(tmp_path)
    assert result.orders == [] and result.left_out == 2
    mark(cases, "back", ["250107"], datetime(2026, 12, 11, 9, 0))
    result = listed(tmp_path)
    assert numbers(result) == ["250107"] and result.left_out == 1
    mark(cases, "not_needed", ["250107"], datetime(2026, 12, 12, 9, 0))
    assert listed(tmp_path).orders == []


def test_back_without_not_needed_changes_nothing(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    mark(cases, "back", ["250106"], datetime(2026, 12, 11, 9, 0))
    assert numbers(listed(tmp_path)) == ["250106"]


def test_an_order_whose_day_of_sending_is_unknown_stands_behind_those_with_one_and_by_its_first_delivery(folders, tmp_path):
    store, _ = folders
    put_order(store, "250101", printed="2026-12-01", days=("2027-01-15",))
    put_order(store, "250102", printed=None, filed=datetime(2026, 9, 1, 9, 0), days=("2027-03-01",))      # read long ago: no longer wait for it
    put_order(store, "250103", printed=None, filed=datetime(2026, 11, 2, 9, 0), days=("2027-02-01",))
    put_order(store, "250104", printed=None, filed=datetime(2026, 12, 1, 9, 0), days=("2026-09-14",))
    put_order(store, "250105", printed="2026-12-10", days=("2026-09-14",))
    assert numbers(listed(tmp_path)) == ["250105", "250104", "250101", "250103", "250102"]      # the passed ones first, as before


def test_the_day_of_the_old_orders_takes_the_first_delivery_of_an_order_whose_day_of_sending_is_unknown(folders, tmp_path):
    store, cases = folders
    put_order(store, "250101", printed=None, filed=datetime(2026, 12, 1, 9, 0), days=("2026-09-14",))
    put_order(store, "250102", printed=None, filed=datetime(2026, 12, 1, 9, 0), days=("2026-11-02",))
    put_order(store, "250103", printed=None, filed=datetime(2026, 12, 1, 9, 0), days=(None,))
    put_order(store, "250104", printed=None, filed=datetime(2026, 9, 1, 9, 0), days=("2027-01-01",))      # read before the day: sent before it
    mark(cases, "all_until", [], datetime(2026, 12, 2, 9, 0), day=date(2026, 10, 1))
    result = listed(tmp_path)
    assert numbers(result) == ["250102", "250103"] and result.left_out == 2


def test_all_until_leaves_out_every_order_sent_on_or_before_the_day(folders, tmp_path):
    store, cases = folders
    put_order(store, "250101", printed="2026-11-30")
    put_order(store, "250102", printed="2026-12-01")
    put_order(store, "250103", printed="2026-12-02")
    put_order(store, "250104", printed="2026-12-21")                     # not yet long enough, and sent after the day
    mark(cases, "all_until", [], datetime(2026, 12, 1, 14, 0))
    result = listed(tmp_path)
    assert numbers(result) == ["250103"] and result.left_out == 2 and result.not_yet == 1


def test_the_last_all_until_counts(folders, tmp_path):
    store, cases = folders
    put_order(store, "250101", printed="2026-11-30")
    mark(cases, "all_until", [], datetime(2026, 12, 5, 9, 0))
    mark(cases, "all_until", [], datetime(2026, 11, 1, 9, 0))
    assert numbers(listed(tmp_path)) == ["250101"]


def test_all_until_can_be_taken_back(folders, tmp_path):
    store, cases = folders
    put_order(store, "250101", printed="2026-11-30")
    put_order(store, "250102", printed="2026-12-02")
    mark(cases, "all_until", [], datetime(2026, 12, 1, 14, 0))
    mark(cases, "all_until", [], datetime(2026, 12, 3, 9, 0))
    assert numbers(listed(tmp_path)) == []
    mark_all_back(cases, datetime(2026, 12, 3, 9, 5))                    # takes the last day away: the one before it counts again
    assert numbers(listed(tmp_path)) == ["250102"]
    mark_all_back(cases, datetime(2026, 12, 3, 9, 6))
    assert numbers(listed(tmp_path)) == ["250101", "250102"]
    mark_all_back(cases, datetime(2026, 12, 3, 9, 7))                    # nothing left to take back: nothing changes
    assert numbers(listed(tmp_path)) == ["250101", "250102"]
    lines = [json.loads(line) for line in (cases / MARKS_FILE).read_text(encoding="utf-8").splitlines()]
    assert lines[2] == {"what": "back", "of": "all_until", "at": "2026-12-03T09:05:00"}


def test_taking_all_until_back_leaves_the_notes_on_single_orders(folders, tmp_path):
    store, cases = folders
    put_order(store, "250101", printed="2026-11-30")
    put_order(store, "250102", printed="2026-11-29")
    mark(cases, "not_needed", ["250102"], datetime(2026, 12, 1, 9, 0))
    mark(cases, "all_until", [], datetime(2026, 12, 1, 14, 0))
    mark_all_back(cases, datetime(2026, 12, 2, 9, 0))
    assert numbers(listed(tmp_path)) == ["250101"]


def test_the_orders_noted_as_not_needed_are_given_in_the_order_of_the_list_so_that_each_can_be_taken_back(folders, tmp_path):
    store, cases = folders
    put_order(store, "250101", printed="2026-11-30", days=("2027-01-15",))           # left out by the day below, not noted
    put_order(store, "250102", printed="2026-12-02", days=("2026-12-20",))           # noted, its delivery has passed
    put_order(store, "250103", printed="2026-12-03", days=("2027-01-15",))           # noted
    put_order(store, "250104", printed="2026-12-04", days=("2027-01-15",))           # listed
    put_order(store, "250105", printed="2026-12-21", days=("2027-01-15",))           # noted, and not waiting long enough: counted nowhere
    mark(cases, "not_needed", ["250103", "250102", "250105"], datetime(2026, 12, 10, 9, 0))
    mark(cases, "all_until", [], datetime(2026, 12, 1, 14, 0))
    result = listed(tmp_path)
    assert numbers(result) == ["250104"] and result.left_out == 3 and result.not_yet == 0
    assert [(o.po_number, o.supplier, o.sent, o.waited, o.overdue, o.address) for o in result.noted] == [
        ("250102", "S07", date(2026, 12, 2), 14, True, "inkoop@example.com"), ("250103", "S07", date(2026, 12, 3), 13, False, "inkoop@example.com")]
    mark(cases, "back", ["250102"], datetime(2026, 12, 11, 9, 0))
    result = listed(tmp_path)
    assert numbers(result) == ["250102", "250104"] and [o.po_number for o in result.noted] == ["250103"] and result.left_out == 2
    mark_all_back(cases, datetime(2026, 12, 12, 9, 0))
    result = listed(tmp_path)
    assert numbers(result) == ["250102", "250101", "250104"] and [o.po_number for o in result.noted] == ["250103"] and result.left_out == 1
    assert OpenOrders([], 0, 0, 0).noted == ()


def test_a_note_does_not_count_for_an_order_with_a_confirmation(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    put_case(cases, "250106")
    mark(cases, "not_needed", ["250106"], datetime(2026, 12, 10, 9, 0))
    result = listed(tmp_path)
    assert result.orders == [] and result.left_out == 0 and result.noted == ()


def test_a_broken_line_of_the_notes_is_passed_over(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    put_order(store, "250107")
    mark(cases, "not_needed", ["250106"], datetime(2026, 12, 10, 9, 0))
    path = cases / MARKS_FILE
    with open(path, "ab") as f:
        f.write(b'{"what": "not_needed", "po": "25')                      # a crash cut it off, without its line end
    mark(cases, "not_needed", ["250107"], datetime(2026, 12, 11, 9, 0))
    with open(path, "ab") as f:
        f.write(b'[1, 2]\n{"what": "asked", "po": 5, "at": "x"}\n{"what": "asked", "po": "250107", "at": "yesterday"}\n\xff\xfe\n')
    result = listed(tmp_path)
    assert result.orders == [] and result.left_out == 2


def test_a_mark_is_one_json_line_each_in_one_write(folders, tmp_path):
    store, cases = folders
    mark(cases, "asked", ["250106", "250107"], datetime(2026, 12, 10, 9, 30, 15))
    mark(cases, "all_until", [], datetime(2026, 12, 11, 8, 0))
    lines = [json.loads(line) for line in (cases / MARKS_FILE).read_text(encoding="utf-8").splitlines()]
    assert lines == [{"what": "asked", "po": "250106", "at": "2026-12-10T09:30:15"}, {"what": "asked", "po": "250107", "at": "2026-12-10T09:30:15"},
                     {"what": "all_until", "day": "2026-12-11", "at": "2026-12-11T08:00:00"}]


def test_a_mark_makes_the_cases_folder_and_refuses_what_it_does_not_know(tmp_path):
    mark(tmp_path / "new" / "cases", "asked", ["250106"], datetime(2026, 12, 10, 9, 0))
    assert (tmp_path / "new" / "cases" / MARKS_FILE).is_file()
    for what, pos in (("later", ["250106"]), ("asked", []), ("asked", [""]), ("back", [5])):
        with pytest.raises(ValueError):
            mark(tmp_path / "other", what, pos, datetime(2026, 12, 10, 9, 0))
    assert not (tmp_path / "other").exists()


def test_a_mark_touches_no_case_and_no_store(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106")
    put_case(cases, "250106")
    before = snapshot(store, cases)
    mark(cases, "not_needed", ["250106"], datetime(2026, 12, 10, 9, 0))
    after = snapshot(store, cases)
    assert {k: v for k, v in after.items() if not k.endswith(MARKS_FILE)} == before


# --- the cache ---

def test_a_changed_case_or_order_is_read_again(folders, tmp_path):
    store, cases = folders
    put_order(store, "250106", printed="2026-12-01")
    assert listed(tmp_path).orders[0].sent == date(2026, 12, 1)
    put_order(store, "250106", printed="2026-12-02", filed=FILED + timedelta(hours=1))        # another time
    assert listed(tmp_path).orders[0].sent == date(2026, 12, 2)
    folder = put_case(cases, "250106")
    assert listed(tmp_path).orders == []
    (folder / "case.json").write_text(json.dumps({"case_id": folder.name, "kind": "cart", "po_number": "250106", "opened_at": "2026-12-02T09:00:00",
                                                  "files": []}), encoding="utf-8")
    assert numbers(listed(tmp_path)) == ["250106"]


def test_a_new_order_and_a_new_case_show_at_the_next_call(folders, tmp_path):
    store, cases = folders
    assert listed(tmp_path).orders == []
    put_order(store, "250106")
    assert numbers(listed(tmp_path)) == ["250106"]
    put_case(cases, "250106")
    assert listed(tmp_path).orders == []


def test_three_hundred_orders_and_cases_are_listed_fast_and_again_faster(folders, tmp_path):
    store, cases = folders
    for n in range(300):
        put_order(store, str(250000 + n), printed="2026-11-01")
        if n % 2:
            put_case(cases, str(250000 + n))
    start = time.perf_counter()
    first = listed(tmp_path)
    middle = time.perf_counter()
    second = listed(tmp_path)
    end = time.perf_counter()
    assert second == first and len(first.orders) == 150
    assert (middle - start) < 3 and (end - middle) < 0.5            # a tenth of the size, so far inside both aims


# --- the reminder ---

def an_order(**update) -> OpenOrder:
    base = OpenOrder(po_number="250106", supplier="S07", sent=date(2026, 10, 19), sent_by="printed", waited=45, first_delivery=None, overdue=False,
                     address="inkoop@example.com", asked=None)
    return base._replace(**update)


def test_the_dutch_reminder_is_the_text_of_the_brief():
    made = reminder(an_order(), SETTINGS.model_copy(update={"buyer_name": "Jan de Vries"}), "nl")
    assert made.text == ("Geachte heer, mevrouw,\n\nOp 19-10-2026 stuurden wij u inkooporder 250106. Wij hebben daarvan nog geen orderbevestiging "
                         "ontvangen.\n\nWilt u ons de bevestiging sturen, met per regel de prijs en de leverdatum?\n\nMet vriendelijke groet,\n\n"
                         "Inkoop\nJan de Vries")
    assert "250106" in made.subject and made.language == "nl"


def test_without_a_buyer_name_the_text_ends_with_the_department():
    made = reminder(an_order(), SETTINGS.model_copy(update={"buyer_name": "  "}), "nl")
    assert made.text.endswith("Met vriendelijke groet,\n\nInkoop")


def test_the_first_delivery_and_an_earlier_request_are_told():
    order = an_order(first_delivery=date(2026, 11, 24), asked=date(2026, 12, 15))
    texts = {language: reminder(order, WAIT, language).text for language in ("nl", "en", "de")}
    assert "24-11-2026" in texts["nl"] and "15-12-2026" in texts["nl"]
    assert "24 November 2026" in texts["en"] and "15 December 2026" in texts["en"] and "19 October 2026" in texts["en"]
    assert "24.11.2026" in texts["de"] and "15.12.2026" in texts["de"] and "19.10.2026" in texts["de"]
    plain = {language: reminder(an_order(), WAIT, language).text for language in ("nl", "en", "de")}
    assert "24" not in plain["nl"] and plain["nl"].count("15-12") == 0


def test_the_three_languages_have_each_their_own_greeting_and_subject():
    made = {language: reminder(an_order(), WAIT, language) for language in ("nl", "en", "de")}
    assert made["nl"].text.startswith("Geachte heer, mevrouw,") and made["en"].text.startswith("Dear Sir or Madam,")
    assert made["de"].text.startswith("Sehr geehrte Damen und Herren,")
    assert "Auftragsbestätigung" in made["de"].text and "order confirmation" in made["en"].text
    assert len({m.subject for m in made.values()}) == 3 and all("250106" in m.subject for m in made.values())
    assert all(m.text.rstrip().endswith("Jan") for m in made.values())
    with pytest.raises(ValueError):
        reminder(an_order(), WAIT, "fr")


def decoded(link: str) -> tuple[str, str, str]:
    """The address, the subject and the text a mail program reads from the link: split at & and decoded by percent-encoding only."""
    assert link.startswith("mailto:") and "+" not in link and " " not in link and "\n" not in link
    parts = urlsplit(link)
    fields = dict(part.split("=", 1) for part in parts.query.split("&"))
    return unquote(parts.path), unquote(fields["subject"]), unquote(fields["body"]).replace("\r\n", "\n")


def test_the_mailto_link_decodes_to_the_very_text():
    for name in ("Jan", "Jan & Piet", "A+B 100% sure", "José Müller", "Jan van Dijk, €5 =?#", "Zoë\nline"):
        settings = WAIT.model_copy(update={"buyer_name": name})
        for language in ("nl", "en", "de"):
            made = reminder(an_order(first_delivery=date(2026, 11, 24)), settings, language)
            address, subject, text = decoded(made.mailto)
            assert address == "inkoop@example.com" and subject == made.subject
            assert text == made.text.replace("\r\n", "\n")
            assert "%0D%0A" in made.mailto and "\n" not in made.mailto


def test_the_link_encodes_the_address_and_is_none_without_a_good_one():
    assert decoded(reminder(an_order(address="a+b@example.org"), WAIT, "nl").mailto)[0] == "a+b@example.org"
    assert reminder(an_order(address=None), WAIT, "nl").mailto is None
    for bad in ("", "  ", "no address", "a@b", "a b@example.com", "two@example.com@example.org"):
        assert reminder(an_order(address=bad), WAIT, "nl").mailto is None
    assert reminder(an_order(address=None), WAIT, "nl").text.startswith("Geachte")


def test_the_reminder_has_no_dash_and_stays_short():
    for language in ("nl", "en", "de"):
        text = reminder(an_order(first_delivery=date(2026, 11, 24), asked=date(2026, 12, 15)), WAIT, language).text
        assert "\u2013" not in text and "\u2014" not in text and len(text) < 700


# --- the second reading: points of the reader ---

def test_a_case_whose_input_file_cannot_be_opened_is_no_try_out_and_still_confirms(folders, tmp_path):
    store, cases = folders
    for po in ("250101", "250102", "250103"):
        put_order(store, po)
    gone = put_case(cases, "250101")
    (gone / "input" / "conf.pdf").unlink()
    folder = put_case(cases, "250102")
    (folder / "input" / "conf.pdf").unlink()
    (folder / "input" / "conf.pdf").mkdir()
    named = put_case(cases, "250103", name="PROEF orderbevestiging.pdf")
    (named / "input" / "PROEF orderbevestiging.pdf").unlink()
    result = listed(tmp_path)
    assert result.orders == [] and result.skipped == 0


def test_the_day_an_order_was_sent_is_the_earliest_print_of_a_pdf_version_whatever_stands_now(folders, tmp_path):
    store, cases = folders
    put_order(store, "250601", printed="2026-11-02", folder="v1", filed=datetime(2026, 11, 2, 10, 0))
    put_order(store, "250601", printed="2026-12-21", folder="v2", filed=datetime(2026, 12, 21, 10, 0))
    put_order(store, "250602", printed="2026-11-10", folder="v1", filed=datetime(2026, 11, 10, 10, 0))
    put_order(store, "250602", printed=None, folder="e1", filed=datetime(2026, 12, 20, 10, 0))           # a look stands now
    put_order(store, "250603", printed=None, folder="v1", filed=datetime(2026, 11, 12, 10, 0))
    put_order(store, "250603", printed="2026-12-10", folder="v2", filed=datetime(2026, 12, 20, 10, 0))
    by = {o.po_number: o for o in listed(tmp_path).orders}
    assert (by["250601"].sent, by["250601"].sent_by) == (date(2026, 11, 2), "printed")
    assert (by["250602"].sent, by["250602"].sent_by) == (date(2026, 11, 10), "printed")
    assert (by["250603"].sent, by["250603"].sent_by) == (date(2026, 12, 10), "printed")


def test_a_case_without_a_time_of_opening_takes_it_from_its_id(folders, tmp_path):
    from aid.order_reads import confirmations
    store, cases = folders
    for hour in (9, 11):
        folder = put_case(cases, "250106", at=datetime(2026, 12, 2, hour, 0))
        meta = json.loads((folder / "case.json").read_text(encoding="utf-8"))
        del meta["opened_at"]
        (folder / "case.json").write_text(json.dumps(meta), encoding="utf-8")
    found, bad = confirmations(cases)
    assert bad == 0 and [ref.opened for ref in found["250106"]] == [datetime(2026, 12, 2, 9, 0), datetime(2026, 12, 2, 11, 0)]


def test_a_notes_file_that_cannot_be_read_is_counted_and_the_orders_are_listed(folders, tmp_path, monkeypatch):
    store, cases = folders
    put_order(store, "250106")
    mark(cases, "not_needed", ["250106"], datetime(2026, 12, 10, 9, 0))
    original = Path.read_bytes

    def held(self):
        if self.name == MARKS_FILE:
            raise PermissionError(13, "held")
        return original(self)
    monkeypatch.setattr(Path, "read_bytes", held)
    result = listed(tmp_path)
    assert numbers(result) == ["250106"] and result.skipped == 1


def test_all_until_takes_a_day_of_its_own(folders, tmp_path):
    store, cases = folders
    put_order(store, "250101", printed="2026-11-30")
    put_order(store, "250102", printed="2026-12-02")
    mark(cases, "all_until", [], datetime(2026, 12, 21, 9, 0), day=date(2026, 12, 1))
    assert numbers(listed(tmp_path)) == ["250102"]
    assert json.loads((cases / MARKS_FILE).read_text(encoding="utf-8"))["day"] == "2026-12-01"


def order_of(**update) -> OpenOrder:
    base = OpenOrder(po_number="250602", supplier="S07", sent=date(2026, 11, 2), sent_by="printed", waited=36, first_delivery=date(2026, 12, 4),
                     overdue=True, address="inkoop@example.com", asked=None)
    return base._replace(**update)


def test_a_look_sent_day_is_not_named_and_a_passed_first_delivery_is_in_the_past_tense():
    nl = reminder(order_of(sent_by="filed"), WAIT, "nl").text
    assert nl.split("\n\n")[1] == "Wij stuurden u inkooporder 250602. Wij hebben daarvan nog geen orderbevestiging ontvangen."
    assert "De eerste levering stond gepland voor 04-12-2026." in nl
    en = reminder(order_of(sent_by="filed"), WAIT, "en").text
    assert en.split("\n\n")[1] == "We sent you purchase order 250602. We have not yet received an order confirmation for it."
    assert "The first delivery was due on 4 December 2026." in en
    de = reminder(order_of(sent_by="filed"), WAIT, "de").text
    assert de.split("\n\n")[1] == "wir haben Ihnen die Bestellung 250602 gesendet. Dazu haben wir noch keine Auftragsbestätigung erhalten."
    assert "Die erste Lieferung war für den 04.12.2026 vorgesehen." in de
    assert "staat gepland voor 04-12-2026" in reminder(order_of(overdue=False), WAIT, "nl").text
    assert "Op 02-11-2026 stuurden wij u" in reminder(order_of(), WAIT, "nl").text


def test_a_first_delivery_the_order_prints_as_a_week_or_a_range_is_written_so():
    week = order_of(first_delivery=date(2026, 12, 11), delivery_text="2026-W50", overdue=False)
    assert "staat gepland voor week 50 (07-12-2026 t/m 11-12-2026)." in reminder(week, WAIT, "nl").text
    assert "is due in week 50 (7 to 11 December 2026)." in reminder(week, WAIT, "en").text
    assert "ist für KW 50 (07.12.2026 bis 11.12.2026) vorgesehen." in reminder(week, WAIT, "de").text
    span = order_of(first_delivery=date(2026, 12, 24), delivery_text="2026-12-21/2026-12-24", overdue=True)
    assert "stond gepland voor 21-12-2026 t/m 24-12-2026." in reminder(span, WAIT, "nl").text
    assert "was due between 21 and 24 December 2026." in reminder(span, WAIT, "en").text
    assert "war für die Zeit vom 21.12.2026 bis 24.12.2026 vorgesehen." in reminder(span, WAIT, "de").text


def test_the_link_is_cut_to_the_address_and_the_subject_when_it_is_too_long():
    from aid.unconfirmed import mailto
    long = "x" * 3000
    assert mailto("inkoop@example.com", "subject", long) == "mailto:inkoop@example.com?subject=subject"
    assert len(mailto("inkoop@example.com", "subject", "y" * 100)) < 1800
    assert reminder(order_of(), WAIT, "nl").whole is True
    asked = reminder(order_of(), WAIT.model_copy(update={"buyer_name": "Z" * 3000}), "nl")
    assert asked.whole is False and asked.text.endswith("Z" * 3000) and asked.mailto.startswith("mailto:inkoop@example.com?subject=")


def test_the_link_takes_the_addresses_of_the_settings_own_rule_only():
    from aid.unconfirmed import mailto
    for bad in ("<x@example.com>", "mailto:x@example.com", "x@example.com?cc=boss@example.com", "Jan <x@example.com>", "a@b.nl,c@d.nl",
                "x@example.com;y@example.com"):
        assert mailto(bad, "s", "b") is None, bad
    assert mailto("a+b@example.org", "s", "b").startswith("mailto:a%2Bb@example.org")
