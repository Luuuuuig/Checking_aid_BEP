"""Tests of the orders that changed after they were confirmed (aid/changed_orders.py): which version a case was compared with, what
counts as a change, the changes the aid prepared from the confirmation, the notes, the e-mail and its mailto link, and that nothing is
written into a case or the store. All files are made up under tmp_path."""
import json
import os
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

from aid import changed_orders as co
from aid.case import load_case
from aid.changed_orders import ChangedOrders, changed_orders, mark_back, mark_seen, update_request
from aid.comparison import compare
from aid.execution.writer import PREPARED_COLUMNS, PREPARED_FILE
from aid.madeup.generate import BOLD, Row, Text, pdf_bytes
from aid.matching import MatchResult, Pair
from aid.order_reads import MARKS_FILE
from aid.po_store import PoStore, PoVersion
from aid.review.close import finish_replaced
from aid.schema import DocLine, DocValue, Document
from aid.tests.conftest import SETTINGS
from aid.tests.fakes import case_result
from aid.tests.test_unconfirmed import put_case, snapshot
from aid.tryout_mark import FIRST_ROW
from aid.unconfirmed import mark as unconfirmed_mark
from aid.unconfirmed import open_orders, sentence
from aid.versioning import VersionChoice

TODAY = date(2026, 12, 22)
SETTINGS_ = SETTINGS.model_copy(update={"supplier_emails": {"S07": "inkoop@example.com"}, "buyer_name": "Jan"})
FILED = datetime(2026, 11, 2, 10, 0)                  # the time of the first print of every made-up order
RAN = datetime(2026, 11, 5, 9, 0)                     # the time a made-up case ran: after the first print, before the second
SECOND = datetime(2026, 11, 20, 10, 0)                # the time of a second print


def line(line_id: str, code: str, quantity: str = "4", unit: str = "pc", price: str | None = "12.50", basis: str | None = "1",
         day: str | None = "2026-12-10", **update) -> DocLine:
    """A made-up order line; `update` replaces a value by its field name (net_price="..." and so on)."""
    made = DocLine(line_id=line_id, item_code=DocValue(value=code), quantity=DocValue(value=quantity), unit=DocValue(value=unit),
                   unit_price=DocValue(value=price), price_basis=DocValue(value=basis), delivery_date=DocValue(value=day))
    return made.model_copy(update={name: DocValue(value=value) for name, value in update.items()})


LINES = [line("1", "KM-0301", "10"), line("2", "KM-0302", "4", price="38.75"), line("3", "KM-0303", "2", "pc", "8.00", "1", "2026-12-14")]


def print_of(po: str, number: int, lines: list[DocLine], *, supplier: str | None = "S07", sha: str | None = None, reader: str = "") -> PoVersion:
    doc = Document(kind="po", po_reference=DocValue(value=po), lines=lines, reader=reader)
    digest = hash(tuple(made.model_dump_json() for made in lines)) & 0xffff
    return PoVersion(po_number=po, version=number, version_date="2026-11-01", pdf_path=Path(f"{po}/v{number}/po.pdf"), document=doc, supplier=supplier,
                     total=None, above_authorization=None, sha256=sha or f"{po}-{number}-{len(lines)}-{digest:04x}")


def put(root: Path, version: PoVersion, folder: str | None = None, filed: datetime = FILED) -> PoVersion:
    """File the version or look in the store (folder "v2", "e1"; by default v<its number>) with the time `filed`."""
    path = root / version.po_number / (folder or f"v{version.version}") / "po.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(version.model_dump_json(indent=1) + "\n", encoding="utf-8")
    os.utime(path, (filed.timestamp(), filed.timestamp()))
    return version


def run(cases: Path, po: str | None, compared: PoVersion | None, *, at: datetime = datetime(2026, 11, 5, 8, 0), ran: datetime = RAN, status: str = "closed",
        printed: str | None = None, **options) -> Path:
    """A case folder for the PO, opened at `at`, with its step 01 holding the compared version and its result (status) selecting it, its
    result written at `ran`; no result and no step 01 for compared None, no selected version for a version that is None in the result."""
    folder = put_case(cases, po, at=at, **options)
    case = load_case(cases, folder.name)
    if compared is not None:
        path = case.write_step(1, "po_versions", {"versions": [compared.model_dump(mode="json")]})
        os.utime(path, (ran.timestamp(), ran.timestamp()))
        result = case_result(case.case_id, status, supplier="S07").model_copy(update={
            "version": VersionChoice(version=compared.version, method="reference", reason="", confidence=1.0)})
        path = case.write_step(8, "result", result)
        os.utime(path, (ran.timestamp(), ran.timestamp()))
        if printed is not None:
            case.write_step(2, "read_document", Document(kind="confirmation", document_date=DocValue(value=printed)))
    return folder


def prepare(cases: Path, rows: list[tuple]) -> None:
    """prepared_changes.csv with rows (case id, line id, kind, new value[, description[, rule]]) of the made-up order 250103; the time of a
    row is a minute after that of the row before."""
    path = cases / "prepared" / PREPARED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(",".join(PREPARED_COLUMNS) + "\n")
        for n, (case_id, line_id, kind, new, *more) in enumerate(rows):
            description, rule = (*more, "", "")[:2]
            values = {"entry_id": f"e{n}abc", "case_id": case_id, "po_number": "250103", "version": "1", "line_id": line_id, "article_code": "",
                      "kind": kind, "old_value": "1", "new_value": new, "document": description, "rule_id": rule or "G01",
                      "timestamp": f"2026-11-05T09:{n:02d}:00"}
            f.write(",".join(values[column] for column in PREPARED_COLUMNS) + "\n")


@pytest.fixture
def folders(tmp_path):
    (tmp_path / "store").mkdir()
    (tmp_path / "cases").mkdir()
    return tmp_path / "store", tmp_path / "cases"


def result_of(tmp_path: Path, settings=SETTINGS_):
    return changed_orders(PoStore(tmp_path / "store"), tmp_path / "cases", settings, TODAY)


def changed(tmp_path: Path, v2_lines: list[DocLine], v1_lines: list[DocLine] = LINES, **options):
    """The changes listed for an order whose version 1 was confirmed and whose version 2 holds v2_lines."""
    store, cases = tmp_path / "store", tmp_path / "cases"
    v1 = put(store, print_of("250103", 1, v1_lines))
    run(cases, "250103", v1, **options)
    put(store, print_of("250103", 2, v2_lines), filed=SECOND)
    return result_of(tmp_path)


def fields(result) -> list[tuple]:
    return [(c.line, c.item_code, c.field, c.old, c.new) for order in result.orders for c in order.changes]


# --- which orders are listed ---

def test_a_raised_quantity_in_a_new_version_is_listed(folders, tmp_path):
    result = changed(tmp_path, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]])
    [order] = result.orders
    assert fields(result) == [("2", "KM-0302", "quantity", "4", "6")]
    assert (order.po_number, order.supplier, order.compared_version, order.version) == ("250103", "S07", 1, 2)
    assert (order.compared_day, order.day, order.address) == (date(2026, 11, 5), SECOND.date(), "inkoop@example.com")
    assert order.case_id.startswith("250103_")


def test_a_print_with_the_same_values_is_no_change(folders, tmp_path):
    result = changed(tmp_path, [l.model_copy(update={"unit_price": DocValue(value=l.unit_price.value + "0")}) for l in LINES])
    assert result.orders == [] and result.skipped == 0


def test_an_order_not_changed_since_the_confirmation_is_not_listed_and_its_step_is_not_read(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    case = run(cases, "250103", v1)                                       # run after the print was filed, and selected its version
    (case / "steps" / "01_po_versions.json").write_text("not json", encoding="utf-8")
    result = result_of(tmp_path)
    assert result.orders == [] and result.skipped == 0


def test_a_look_that_got_its_pdf_with_the_same_values_is_no_change(folders, tmp_path):
    store, cases = folders
    look = put(store, print_of("250103", 1, LINES, sha="look"), folder="e1")
    run(cases, "250103", look)
    put(store, print_of("250103", 1, [l.model_copy(update={"unit_price": DocValue(value=l.unit_price.value + "0")}) for l in LINES], sha="pdf"),
        folder="v1", filed=SECOND)
    assert result_of(tmp_path).orders == []


def test_a_case_compared_with_a_look_and_closed_after_the_pdf_came_in_shows_the_change(folders, tmp_path):
    """The close of a case writes its result again, so the time of the result says nothing of what the case was compared with."""
    store, cases = folders
    look = put(store, print_of("250103", 1, LINES, sha="look"), folder="e1")
    case = run(cases, "250103", look, status="review")
    put(store, print_of("250103", 1, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]], sha="pdf"), filed=SECOND)
    closed = (SECOND + timedelta(hours=3)).timestamp()
    os.utime(case / "steps" / "08_result.json", (closed, closed))
    assert fields(result_of(tmp_path)) == [("2", "KM-0302", "quantity", "4", "6")]


def test_a_look_that_shows_other_values_than_the_pdf_it_was_compared_with_is_a_change(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    put(store, print_of("250103", 1, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]], sha="look"), folder="e1", filed=SECOND)
    result = result_of(tmp_path)
    assert fields(result) == [("2", "KM-0302", "quantity", "4", "6")] and result.orders[0].version == 1


def test_a_later_confirmation_compared_with_the_newest_print_ends_the_change(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    v2 = put(store, print_of("250103", 2, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]), filed=SECOND)
    assert len(result_of(tmp_path).orders) == 1
    run(cases, "250103", v2, at=datetime(2026, 11, 25, 9, 0), ran=datetime(2026, 11, 25, 9, 5))
    assert result_of(tmp_path).orders == []


def test_the_newest_confirmation_with_a_selected_version_decides(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    v2 = put(store, print_of("250103", 2, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]), filed=SECOND)
    run(cases, "250103", v1, at=datetime(2026, 11, 5, 8, 0))
    run(cases, "250103", v2, at=datetime(2026, 11, 25, 8, 0), ran=datetime(2026, 11, 25, 9, 0))        # the newest, compared with the newest print
    run(cases, "250103", None, at=datetime(2026, 11, 26, 8, 0))                                          # no result: compared nothing
    assert result_of(tmp_path).orders == []
    failed = run(cases, "250103", v1, at=datetime(2026, 11, 27, 8, 0), status="failed")                 # a failed case that selected v1 still counts
    assert [o.case_id for o in result_of(tmp_path).orders] == [failed.name]


def test_every_state_of_a_case_counts(folders, tmp_path):
    for status in ("review", "waiting", "failed", "closed"):
        store, cases = tmp_path / status / "store", tmp_path / status / "cases"
        store.mkdir(parents=True)
        cases.mkdir()
        v1 = put(store, print_of("250103", 1, LINES))
        run(cases, "250103", v1, status=status)
        put(store, print_of("250103", 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=SECOND)
        assert len(changed_orders(PoStore(store), cases, SETTINGS_, TODAY).orders) == 1


def test_a_cart_a_try_out_a_replaced_case_and_a_case_without_a_number_do_not_count(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    put(store, print_of("250103", 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=SECOND)
    run(cases, "250103", v1, kind="cart", name="cart.html")
    run(cases, None, v1)
    run(cases, "250103", v1, content=pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "made-up try-out order confirmation"), at=datetime(2026, 11, 6, 8, 0))
    replaced = run(cases, "250103", v1, at=datetime(2026, 11, 7, 8, 0))
    new = run(cases, "250103", None, at=datetime(2026, 11, 8, 8, 0))
    finish_replaced(load_case(cases, replaced.name), new.name, datetime(2026, 11, 8, 9, 0), "nl")
    assert result_of(tmp_path).orders == []                      # nothing is left that was compared; the one without a result compared nothing


# --- what counts as a change ---

def test_a_price_is_compared_in_normal_form_and_per_basis(folders, tmp_path):
    assert changed(tmp_path, [LINES[0], line("2", "KM-0302", "4", price="38.750"), LINES[2]]).orders == []
    for name, v2, expected in (
            ("a", [LINES[0], line("2", "KM-0302", "4", price="40.00"), LINES[2]], [("2", "KM-0302", "price", "38.75", "40.00")]),
            ("b", [LINES[0], line("2", "KM-0302", "4", price="3875", basis="100"), LINES[2]], []),          # 38.75 per one is 3875 per 100
            ("c", [LINES[0], line("2", "KM-0302", "4", price="4000", basis="100"), LINES[2]], [("2", "KM-0302", "price", "38.75", "40.00")])):
        sub = tmp_path / name
        (sub / "store").mkdir(parents=True)
        (sub / "cases").mkdir()
        assert fields(changed(sub, v2)) == expected, name


def test_a_price_with_its_basis_and_a_net_price(folders, tmp_path):
    result = changed(tmp_path, [LINES[0], line("2", "KM-0302", "4", price="4000", basis="100"), LINES[2]],
                     [LINES[0], line("2", "KM-0302", "4", price="3000", basis="100"), LINES[2]])
    [change] = result.orders[0].changes
    assert (change.old, change.new, change.basis) == ("3000.00", "4000.00", "100")


def test_the_unit_and_the_delivery_date_and_a_missing_value(folders, tmp_path):
    result = changed(tmp_path, [line("1", "KM-0301", "10", "m", day="2026-12-11"), LINES[1], line("3", "KM-0303", "2", "pc", "8.00", "1", None)])
    assert fields(result) == [("1", "KM-0301", "unit", "pc", "m"), ("1", "KM-0301", "delivery_date", "2026-12-10", "2026-12-11"),
                              ("3", "KM-0303", "delivery_date", "2026-12-14", None)]


def test_a_line_added_and_a_line_taken_out(folders, tmp_path):
    result = changed(tmp_path, [LINES[0], LINES[1], line("4", "KM-0304", "7", "m", "1.20", "1", "2026-12-20")])
    assert fields(result) == [("3", "KM-0303", "line_removed", "2 pc, 8.00, 2026-12-14", None),
                              ("4", "KM-0304", "line_added", None, "7 m, 1.20, 2026-12-20")]


def test_lines_are_paired_by_id_and_code_and_then_by_a_code_that_is_one_on_each_side(folders, tmp_path):
    renumbered = [line("11", "KM-0301", "10"), line("12", "KM-0302", "4", price="38.75"), line("13", "KM-0303", "2", "pc", "8.00", "1", "2026-12-14")]
    assert changed(tmp_path, renumbered).orders == []
    sub = tmp_path / "other"
    (sub / "store").mkdir(parents=True)
    (sub / "cases").mkdir()
    swapped = [line("1", "KM-0999", "10"), *LINES[1:]]                       # the same line id, another article: one out and one in
    assert [f[2] for f in fields(changed(sub, swapped))] == ["line_removed", "line_added"]


def test_two_lines_of_one_article_are_not_mixed_up(folders, tmp_path):
    twins = [line("1", "KM-0301", "10"), line("2", "KM-0301", "5", day="2027-01-10")]
    assert changed(tmp_path, [twins[1].model_copy(update={"line_id": "1"}), twins[0].model_copy(update={"line_id": "2"})], twins).orders != []
    sub = tmp_path / "same"
    (sub / "store").mkdir(parents=True)
    (sub / "cases").mkdir()
    assert changed(sub, [twins[0], twins[1].model_copy(update={"quantity": DocValue(value="5.0")})], twins).orders == []


# --- what the aid prepared ---

def case_id_of(cases: Path) -> str:
    return next(path.name for path in sorted(cases.iterdir()) if path.name.startswith("250103_"))


def test_a_quantity_the_aid_prepared_from_the_confirmation_is_no_change(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    prepare(cases, [(case_id_of(cases), "2", "po_line_quantity", "6")])
    put(store, print_of("250103", 2, [LINES[0], line("2", "KM-0302", "6.0", price="38.75"), LINES[2]]), filed=SECOND)
    assert result_of(tmp_path).orders == []
    put(store, print_of("250103", 3, [LINES[0], line("2", "KM-0302", "7", price="38.75"), LINES[2]]), filed=SECOND + timedelta(days=1))
    assert fields(result_of(tmp_path)) == [("2", "KM-0302", "quantity", "4", "7")]


def test_a_price_and_a_date_the_aid_prepared_are_no_change_but_the_rest_is(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    me = case_id_of(cases)
    prepare(cases, [(me, "2", "po_line_price", "40.1"), (me, "3", "po_line_date", "2026-W51"), (me, "1", "po_line_quantity", "12")])
    put(store, print_of("250103", 2, [line("1", "KM-0301", "11"), line("2", "KM-0302", "4", price="40.10"),
                                      line("3", "KM-0303", "2", "pc", "8.00", "1", "2026-12-18")]), filed=SECOND)
    assert fields(result_of(tmp_path)) == [("1", "KM-0301", "quantity", "10", "11")]          # 12 was asked, 11 stands: not explained


def test_a_price_asked_per_the_basis_of_the_line_is_explained_at_its_decimals(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, [line("1", "KM-0301", "10", price="1000", basis="100")]))
    run(cases, "250103", v1)
    prepare(cases, [(case_id_of(cases), "1", "po_line_price", "1100")])
    put(store, print_of("250103", 2, [line("1", "KM-0301", "10", price="1100.0", basis="100")]), filed=SECOND)
    assert result_of(tmp_path).orders == []


def test_rows_of_another_case_or_another_line_or_another_kind_explain_nothing(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    me = case_id_of(cases)
    prepare(cases, [("250103_20200101T000000", "2", "po_line_quantity", "6"), (me, "3", "po_line_quantity", "6"), (me, "2", "po_line_date", "6")])
    put(store, print_of("250103", 2, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]), filed=SECOND)
    assert len(result_of(tmp_path).orders) == 1


def test_a_unit_change_and_a_line_change_are_never_explained(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    prepare(cases, [(case_id_of(cases), "1", "po_line_quantity", "10"), (case_id_of(cases), "3", "po_line_date", "2026-12-14")])
    put(store, print_of("250103", 2, [line("1", "KM-0301", "10", "m"), LINES[1]]), filed=SECOND)
    assert [f[2] for f in fields(result_of(tmp_path))] == ["unit", "line_removed"]


def test_a_prepared_list_that_cannot_be_read_explains_nothing_and_is_counted(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    path = cases / "prepared" / PREPARED_FILE
    path.parent.mkdir()
    path.write_bytes(b"a;b;c\n1;2;3\n")                                                      # saved from a spreadsheet with another separator
    put(store, print_of("250103", 2, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]), filed=SECOND)
    result = result_of(tmp_path)
    assert len(result.orders) == 1 and result.skipped == 1


# --- the notes ---

def test_seen_hides_the_order_at_its_version_and_a_next_version_shows_it_again(folders, tmp_path):
    store, cases = folders
    result = changed(tmp_path, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]])
    [order] = result.orders
    mark_seen(cases, order, datetime(2026, 12, 21, 9, 0))
    hidden = result_of(tmp_path)
    assert hidden.orders == [] and hidden.seen == 1
    put(store, print_of("250103", 3, [LINES[0], line("2", "KM-0302", "8", price="38.75"), LINES[2]]), filed=SECOND + timedelta(days=2))
    [again] = result_of(tmp_path).orders
    assert again.version == 3 and again.compared_version == 1


def test_the_orders_whose_change_the_buyer_has_seen_are_given_so_that_each_can_be_taken_back(folders, tmp_path):
    store, cases = folders
    [order] = changed(tmp_path, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]).orders
    assert result_of(tmp_path).noted == ()
    mark_seen(cases, order, datetime(2026, 12, 21, 9, 0))
    hidden = result_of(tmp_path)
    assert hidden.orders == [] and hidden.seen == 1 and hidden.noted == (order,)
    mark_back(cases, "250103", datetime(2026, 12, 21, 9, 5))
    shown = result_of(tmp_path)
    assert shown.orders == [order] and shown.seen == 0 and shown.noted == ()
    mark_seen(cases, order, datetime(2026, 12, 21, 9, 10))
    put(store, print_of("250103", 3, [LINES[0], line("2", "KM-0302", "8", price="38.75"), LINES[2]]), filed=SECOND + timedelta(days=2))
    again = result_of(tmp_path)                                  # the note belongs to the version before: the next version is listed
    assert [one.version for one in again.orders] == [3] and again.seen == 0 and again.noted == ()
    assert ChangedOrders([], 0, 0).noted == ()


def test_the_noted_orders_come_in_the_order_of_the_list(folders, tmp_path):
    store, cases = folders
    for po, filed in (("250110", datetime(2026, 11, 20, 9, 0)), ("250111", datetime(2026, 11, 22, 9, 0)), ("250105", datetime(2026, 11, 20, 9, 0))):
        v1 = put(store, print_of(po, 1, LINES))
        run(cases, po, v1)
        put(store, print_of(po, 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=filed)
    for order in result_of(tmp_path).orders:
        mark_seen(cases, order, datetime(2026, 12, 21, 9, 0))
    result = result_of(tmp_path)
    assert result.orders == [] and result.seen == 3 and [order.po_number for order in result.noted] == ["250111", "250105", "250110"]


def test_back_takes_the_last_seen_back_and_does_nothing_without_one(folders, tmp_path):
    store, cases = folders
    [order] = changed(tmp_path, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]).orders
    mark_back(cases, "250103", datetime(2026, 12, 20, 9, 0))
    assert len(result_of(tmp_path).orders) == 1
    mark_seen(cases, order, datetime(2026, 12, 21, 9, 0))
    mark_seen(cases, order, datetime(2026, 12, 21, 9, 5))
    mark_back(cases, "250103", datetime(2026, 12, 21, 9, 10))
    assert result_of(tmp_path).orders == []                      # one seen note is left
    mark_back(cases, "250103", datetime(2026, 12, 21, 9, 15))
    assert len(result_of(tmp_path).orders) == 1
    with pytest.raises(ValueError):
        mark_back(cases, " ", datetime(2026, 12, 21, 9, 15))


def test_the_notes_of_both_modules_share_one_file_and_do_not_touch_each_other(folders, tmp_path):
    store, cases = folders
    [order] = changed(tmp_path, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]).orders
    mark_seen(cases, order, datetime(2026, 12, 21, 9, 0))
    unconfirmed_mark(cases, "not_needed", ["250103"], datetime(2026, 12, 21, 9, 1))
    unconfirmed_mark(cases, "back", ["250103"], datetime(2026, 12, 21, 9, 2))          # takes the not_needed back, not the seen
    assert result_of(tmp_path).orders == [] and result_of(tmp_path).seen == 1
    assert open_orders(PoStore(store), cases, SETTINGS_, TODAY).left_out == 0
    lines = (cases / MARKS_FILE).read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["what"] for line in lines] == ["seen", "not_needed", "back"]


def test_a_broken_line_of_the_notes_is_passed_over(folders, tmp_path):
    store, cases = folders
    [order] = changed(tmp_path, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]).orders
    with open(cases / MARKS_FILE, "ab") as f:
        f.write(b'{"what": "seen", "po": "250103", "version": 2, "at": "2026-12-2')
    mark_seen(cases, order, datetime(2026, 12, 21, 9, 0))
    with open(cases / MARKS_FILE, "ab") as f:
        f.write(b'{"what": "seen", "po": "250103", "version": "two", "at": "2026-12-21T09:00:00"}\n\xff\n')
    assert result_of(tmp_path).seen == 1


# --- the list, what cannot be read, what is not written ---

def test_the_newest_print_comes_first_then_the_number(folders, tmp_path):
    store, cases = folders
    for n, (po, filed) in enumerate((("250110", datetime(2026, 11, 20, 9, 0)), ("250111", datetime(2026, 11, 22, 9, 0)),
                                     ("250105", datetime(2026, 11, 20, 9, 0)))):
        v1 = put(store, print_of(po, 1, LINES))
        run(cases, po, v1)
        put(store, print_of(po, 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=filed)
    assert [order.po_number for order in result_of(tmp_path).orders] == ["250111", "250105", "250110"]


def test_what_cannot_be_read_is_passed_over_and_counted(folders, tmp_path):
    store, cases = folders
    for po in ("250101", "250102", "250103"):
        v1 = put(store, print_of(po, 1, LINES))
        run(cases, po, v1)
        put(store, print_of(po, 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=SECOND)
    (store / "250101" / "v2" / "po.json").write_text("{torn", encoding="utf-8")
    (cases / case_id_of_po(cases, "250102") / "steps" / "01_po_versions.json").write_text("[]", encoding="utf-8")
    result = result_of(tmp_path)
    assert [order.po_number for order in result.orders] == ["250103"] and result.skipped == 2


def case_id_of_po(cases: Path, po: str) -> str:
    return next(path.name for path in sorted(cases.iterdir()) if path.name.startswith(f"{po}_"))


def test_an_empty_store_and_no_cases_give_nothing(tmp_path):
    result = changed_orders(PoStore(tmp_path / "nothing"), tmp_path / "nowhere", SETTINGS_, TODAY)
    assert (result.orders, result.seen, result.skipped) == ([], 0, 0)


def test_calling_it_writes_nothing_into_a_case_or_the_store(folders, tmp_path):
    store, cases = folders
    changed(tmp_path, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]])
    prepare(cases, [(case_id_of(cases), "1", "po_line_quantity", "10")])
    before = snapshot(store, cases)
    result_of(tmp_path)
    result_of(tmp_path)
    assert snapshot(store, cases) == before


def test_a_new_print_and_a_new_case_show_at_the_next_call(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    assert result_of(tmp_path).orders == []
    v2 = put(store, print_of("250103", 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=SECOND)
    assert len(result_of(tmp_path).orders) == 1
    run(cases, "250103", v2, at=datetime(2026, 11, 25, 9, 0), ran=datetime(2026, 11, 25, 9, 5))
    assert result_of(tmp_path).orders == []


def test_the_reading_of_the_store_agrees_with_the_store_on_a_real_order(folders, tmp_path, madeup_out):
    store_root, cases = folders
    store = PoStore(store_root)
    store.add(madeup_out / "MU03_po_v1.pdf")
    version = store.versions("250103")[0]
    run(cases, "250103", version)
    store.add(madeup_out / "MU03_po_v2.pdf")
    [order] = changed_orders(store, cases, SETTINGS_, TODAY).orders
    standing = store.as_it_stands("250103")
    assert (order.version, order.print_id, order.supplier) == (standing.version, standing.sha256, standing.supplier)
    assert [(c.item_code, c.field, c.old, c.new) for c in order.changes] == [("KM-0302", "quantity", "4", "6")]


def test_three_hundred_orders_are_listed_fast_and_again_faster(folders, tmp_path):
    store, cases = folders
    for n in range(300):
        po = str(250000 + n)
        v1 = put(store, print_of(po, 1, LINES))
        run(cases, po, v1, at=datetime(2026, 11, 5, 8, 0, n % 60, n))
        if n % 3 == 0:
            put(store, print_of(po, 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=SECOND)
    start = time.perf_counter()
    first = result_of(tmp_path)
    middle = time.perf_counter()
    second = result_of(tmp_path)
    end = time.perf_counter()
    assert second == first and len(first.orders) == 100
    assert (middle - start) < 3 and (end - middle) < 0.5


# --- a confirmation of an older version that came after the newest print ---

def test_a_confirmation_that_came_after_the_newest_print_is_for_the_older_version(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    put(store, print_of("250103", 2, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]), filed=SECOND)
    run(cases, "250103", v1, at=datetime(2026, 11, 25, 9, 0), ran=datetime(2026, 11, 25, 9, 5), printed="2026-11-24")
    [order] = result_of(tmp_path).orders
    assert order.older and (order.compared_version, order.version) == (1, 2) and fields(result_of(tmp_path)) == [("2", "KM-0302", "quantity", "4", "6")]


def test_a_confirmation_that_came_before_the_newest_print_is_not_for_an_older_one(folders, tmp_path):
    [order] = changed(tmp_path, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]).orders
    assert not order.older


def test_the_request_to_an_older_confirmation_says_which_version_it_was_for_and_which_holds():
    one = made_order(older=True, confirmed_day=date(2026, 11, 24), changes=made_order().changes[:1])
    nl, en, de = (update_request(one, SETTINGS_, language) for language in ("nl", "en", "de"))
    assert nl.subject == "Inkooporder 250103: uw bevestiging was voor versie 1, nu geldt versie 2"
    assert "Uw bevestiging van 24-11-2026 was voor versie 1 van inkooporder 250103, maar nu geldt versie 2. De verschillen:\n\n- Regel 2" in nl.text
    assert en.subject == "Purchase order 250103: your confirmation was for version 1, version 2 holds now"
    assert "Your confirmation of 24 November 2026 was for version 1 of purchase order 250103, but version 2 holds now. The differences:" in en.text
    assert de.subject == "Bestellung 250103: Ihre Bestätigung bezog sich auf Version 1, jetzt gilt Version 2"
    assert "Ihre Bestätigung vom 24.11.2026 bezog sich auf Version 1 der Bestellung 250103, inzwischen gilt jedoch die Version 2. Die Unterschiede:" in de.text
    for made in (nl, en, de):
        assert "Sindsdien" not in made.text and "since then" not in made.text and "Seitdem" not in made.text
    export_de = update_request(one._replace(export=True), SETTINGS_, "de")
    assert export_de.subject == "Bestellung 250103: Ihre Bestätigung bezog sich auf Version 1"
    assert "Ihre Bestätigung vom 24.11.2026 bezog sich auf Version 1 der Bestellung 250103, inzwischen lautet die Bestellung anders." in export_de.text
    export = update_request(one._replace(export=True, confirmed_day=None), SETTINGS_, "nl")
    assert export.subject == "Inkooporder 250103: uw bevestiging was voor versie 1"
    assert "Uw bevestiging was voor versie 1 van inkooporder 250103, maar de order luidt nu anders. De verschillen:" in export.text


# --- the e-mail ---

def made_order(**update) -> co.ChangedOrder:
    base = co.ChangedOrder("250103", "S07", "250103_x", 1, date(2026, 11, 5), 2, date(2026, 11, 20), "sha", [
        co.LineChange("2", "KM-0302", "quantity", "4", "6"), co.LineChange("1", "KM-0301", "price", "12.50", "13.75", "1"),
        co.LineChange("3", "KM-0303", "delivery_date", "2026-12-14", "2027-01-05"),
        co.LineChange("4", None, "line_added", None, "7 m, 1.20", None, ("7", "m", "1.20", None)),
        co.LineChange("5", "KM-0305", "line_removed", "2 pc", None, None, ("2", "pc", None, None)),
        co.LineChange("6", "KM-0306", "unit", "pc", None)], "inkoop@example.com",
        date(2026, 11, 5))
    return base._replace(**update)


def test_the_dutch_update_request_says_each_change_in_one_sentence():
    made = update_request(made_order(), SETTINGS_, "nl")
    assert made.text == (
        "Geachte heer, mevrouw,\n\nU bevestigde inkooporder 250103 op 05-11-2026. Sindsdien is de order gewijzigd (versie 2):\n\n"
        "- Regel 2 (KM-0302): de hoeveelheid is gewijzigd van 4 naar 6.\n"
        "- Regel 1 (KM-0301): de prijs is gewijzigd van 12,50 naar 13,75 (per 1).\n"
        "- Regel 3 (KM-0303): de leverdatum is gewijzigd van 14-12-2026 naar 05-01-2027.\n"
        "- Regel 4 is toegevoegd: 7 m, prijs 1,20.\n"
        "- Regel 5 (KM-0305) is vervallen (was: 2 stuks).\n"
        "- Regel 6 (KM-0306): de eenheid is gewijzigd van stuks naar niet vermeld.\n\n"
        "Wilt u ons een nieuwe orderbevestiging sturen, met per regel de prijs en de leverdatum?\n\nMet vriendelijke groet,\n\nInkoop\nJan")
    assert "250103" in made.subject and made.language == "nl"


def test_the_english_and_german_requests():
    en = update_request(made_order(), SETTINGS_, "en")
    de = update_request(made_order(), SETTINGS_, "de")
    assert en.text.startswith("Dear Sir or Madam,\n\nYou confirmed purchase order 250103 on 5 November 2026.")
    assert "- Line 2 (KM-0302): the quantity has changed from 4 to 6." in en.text and "from 12.50 to 13.75 (per 1)" in en.text
    assert "the delivery date was 14 December 2026 and is now 5 January 2027." in en.text and "new order confirmation" in en.text
    assert de.text.startswith("Sehr geehrte Damen und Herren,\n\nSie haben die Bestellung 250103 am 05.11.2026 bestätigt.")
    assert "- Position 2 (KM-0302): Die Menge wurde von 4 auf 6 geändert." in de.text and "von 12,50 auf 13,75 geändert (pro 1)" in de.text
    assert "Auftragsbestätigung" in de.text and de.text.endswith("Einkauf\nJan")
    for made in (en, de, update_request(made_order(), SETTINGS_, "nl")):
        assert "\u2013" not in made.text and "\u2014" not in made.text and made.text.count("\n- ") == 6
    with pytest.raises(ValueError):
        update_request(made_order(), SETTINGS_, "fr")


def test_the_mailto_link_decodes_to_the_very_text_and_is_none_without_an_address():
    for name in ("Jan", "Jan & Piet", "A+B 100% sure", "José €5 =?#"):
        for language in ("nl", "en", "de"):
            made = update_request(made_order(), SETTINGS_.model_copy(update={"buyer_name": name}), language)
            parts = urlsplit(made.mailto)
            fields_ = dict(part.split("=", 1) for part in parts.query.split("&"))
            assert "+" not in made.mailto and " " not in made.mailto and "%0D%0A" in made.mailto
            assert (unquote(parts.path), unquote(fields_["subject"])) == ("inkoop@example.com", made.subject)
            assert unquote(fields_["body"]).replace("\r\n", "\n") == made.text
    assert update_request(made_order(address=None), SETTINGS_, "nl").mailto is None
    assert update_request(made_order(address="no address"), SETTINGS_, "nl").mailto is None


def test_a_supplier_without_an_address(folders, tmp_path):
    result = changed(tmp_path, [line("1", "KM-0301", "11"), *LINES[1:]])
    assert result.orders[0].address == "inkoop@example.com"
    sub = tmp_path / "x"
    (sub / "store").mkdir(parents=True)
    (sub / "cases").mkdir()
    store, cases = sub / "store", sub / "cases"
    v1 = put(store, print_of("250103", 1, LINES, supplier=None))
    run(cases, "250103", v1)
    put(store, print_of("250103", 2, [line("1", "KM-0301", "11"), *LINES[1:]], supplier=None), filed=SECOND)
    [order] = changed_orders(PoStore(store), cases, SETTINGS_, TODAY).orders
    assert (order.supplier, order.address) == (None, None)


# --- the second reading: points of the reader ---

def look(po: str, number: int, lines: list[DocLine], sha: str) -> PoVersion:
    return print_of(po, number, lines, sha=sha, reader="export:orders.xlsx")


def test_a_value_missing_in_a_look_is_no_change_on_either_side(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    bare = [l.model_copy(update={"delivery_date": DocValue(), "unit": DocValue()}) for l in LINES]
    put(store, look("250103", 1, bare, "look"), folder="e1", filed=SECOND)                  # the export has no such columns
    assert result_of(tmp_path).orders == []
    sub = tmp_path / "other"
    (sub / "store").mkdir(parents=True)
    (sub / "cases").mkdir()
    compared = put(sub / "store", look("250103", 1, bare, "look"), folder="e1")              # compared with a look, then the PDF arrives
    run(sub / "cases", "250103", compared)
    put(sub / "store", print_of("250103", 1, LINES), folder="v1", filed=SECOND)
    assert changed_orders(PoStore(sub / "store"), sub / "cases", SETTINGS_, TODAY).orders == []
    other = tmp_path / "third"
    (other / "store").mkdir(parents=True)
    (other / "cases").mkdir()
    assert fields(changed(other, [line("1", "KM-0301", "10", day=None), *LINES[1:]])) == [("1", "KM-0301", "delivery_date", "2026-12-10", None)]


def test_a_look_that_shows_another_value_is_still_a_change_and_lines_added_stay(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    shown = [l.model_copy(update={"unit": DocValue()}) for l in LINES[:2]] + [line("3", "KM-0303", "9", "pc", "8.00", "1", "2026-12-14")]
    put(store, look("250103", 1, shown, "look"), folder="e1", filed=SECOND)
    assert fields(result_of(tmp_path)) == [("3", "KM-0303", "quantity", "2", "9")]
    put(store, look("250103", 1, shown[:2], "look2"), folder="e2", filed=SECOND + timedelta(days=1))
    assert [f[2] for f in fields(result_of(tmp_path))] == ["line_gone"]


def test_a_week_or_a_range_and_a_day_inside_it_are_one_date(folders, tmp_path):
    week = [line("1", "KM-0301", "10", day="2026-W50"), *LINES[1:]]
    assert changed(tmp_path, [line("1", "KM-0301", "10", day="2026-12-11"), *LINES[1:]], week).orders == []
    for name, old, new, expected in (("a", "2026-12-11", "2026-W50", []), ("b", "2026-12-08/2026-12-12", "2026-12-10", []),
                                     ("c", "2026-W50", "2026-12-18", [("1", "KM-0301", "delivery_date", "2026-W50", "2026-12-18")]),
                                     ("d", "2026-12-10", "2026-W51", [("1", "KM-0301", "delivery_date", "2026-12-10", "2026-W51")])):
        sub = tmp_path / name
        (sub / "store").mkdir(parents=True)
        (sub / "cases").mkdir()
        assert fields(changed(sub, [line("1", "KM-0301", "10", day=new), *LINES[1:]], [line("1", "KM-0301", "10", day=old), *LINES[1:]])) == expected, name


def test_the_lines_left_over_of_one_article_are_paired_in_order_equal_values_first(folders, tmp_path):
    old = [line("1", "KM-0301", "10", day="2026-12-10"), line("2", "KM-0301", "5", day="2027-01-10"), line("3", "KM-0301", "7", day="2027-02-10")]
    same = [line("11", "KM-0301", "7", day="2027-02-10"), line("12", "KM-0301", "10", day="2026-12-10"), line("13", "KM-0301", "5", day="2027-01-10")]
    assert changed(tmp_path, same, old).orders == []
    sub = tmp_path / "x"
    (sub / "store").mkdir(parents=True)
    (sub / "cases").mkdir()
    one = [line("11", "KM-0301", "7", day="2027-02-10"), line("12", "KM-0301", "11", day="2026-12-10"), line("13", "KM-0301", "5", day="2027-01-10")]
    assert [(f[2], f[3], f[4]) for f in fields(changed(sub, one, old))] == [("quantity", "10", "11")]


def test_any_confirmation_compared_with_the_newest_print_ends_the_change_also_when_a_later_case_quotes_an_older_version(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    v2 = put(store, print_of("250103", 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=SECOND)
    run(cases, "250103", v1, at=datetime(2026, 11, 5, 8, 0))
    run(cases, "250103", v2, at=datetime(2026, 11, 25, 8, 0), ran=datetime(2026, 11, 25, 9, 0))
    run(cases, "250103", v1, at=datetime(2026, 11, 26, 8, 0), ran=datetime(2026, 11, 26, 9, 0))      # a late duplicate of the first confirmation
    assert result_of(tmp_path).orders == []


def test_a_short_link_carries_the_whole_text_and_a_long_one_the_address_and_the_subject_only():
    short = update_request(made_order(changes=made_order().changes[:1]), SETTINGS_, "nl")
    assert short.whole and "body=" in short.mailto and len(short.mailto) < 1800
    many = [co.LineChange(str(n), f"KM-{n}", "quantity", "10", "12") for n in range(1, 40)]
    for language in ("nl", "en", "de"):
        long = update_request(made_order(changes=many), SETTINGS_, language)
        assert not long.whole and "body=" not in long.mailto and len(long.mailto) <= 1800
        assert unquote(urlsplit(long.mailto).query.split("=", 1)[1]) == long.subject
        assert long.text.count("\n- ") == 39


def test_a_week_and_a_range_are_written_as_such_in_three_languages():
    from aid.unconfirmed import sentence
    assert sentence("nl", "delivery_date", "1", "2026-W50", "2026-12-14").endswith("van week 50 (07-12-2026 t/m 11-12-2026) naar 14-12-2026.")
    assert sentence("en", "delivery_date", "1", "2026-W50", "2026-12-14").endswith("was week 50 (7 to 11 December 2026) and is now 14 December 2026.")
    assert sentence("de", "delivery_date", "1", "2026-W50", "2026-12-14").endswith("von KW 50 (07.12.2026 bis 11.12.2026) auf 14.12.2026 geändert.")
    assert sentence("nl", "delivery_date", "1", "2026-W50", "2027-W02").endswith("van week 50 (07-12-2026 t/m 11-12-2026) naar week 2 (11-01-2027 t/m 15-01-2027).")
    assert sentence("en", "delivery_date", "1", "2026-W50", "2027-W02").endswith("was week 50 (7 to 11 December 2026) and is now week 2 (11 to 15 January 2027).")
    assert sentence("de", "delivery_date", "1", "2026-W50", "2027-W02").endswith("von KW 50 (07.12.2026 bis 11.12.2026) auf KW 2 (11.01.2027 bis 15.01.2027) geändert.")
    assert sentence("nl", "delivery_date", "1", "2026-12-21/2026-12-24", "2026-12-28").endswith("van 21-12-2026 t/m 24-12-2026 naar 28-12-2026.")
    assert sentence("en", "delivery_date", "1", "2026-12-21/2026-12-24", None).endswith("was 21 to 24 December 2026 and is now not stated.")
    assert sentence("de", "delivery_date", "1", None, "2026-12-21/2026-12-24").endswith("von nicht angegeben auf 21.12.2026 bis 24.12.2026 geändert.")


def test_an_added_and_a_removed_line_are_written_in_the_language():
    from aid.unconfirmed import sentence
    facts = ("7", "m", "1.20", "2026-12-20")
    assert sentence("nl", "line_added", "4 (KM-0304)", None, "x", facts=facts) == "Regel 4 (KM-0304) is toegevoegd: 7 m, prijs 1,20, leverdatum 20-12-2026."
    assert sentence("en", "line_added", "4 (KM-0304)", None, "x", facts=facts) == (
        "Line 4 (KM-0304) has been added: 7 m, price 1.20, delivery date 20 December 2026.")
    assert sentence("de", "line_removed", "5", "x", None, facts=("2", "pc", None, None)) == "Position 5 entfällt (war: 2 Stück)."
    assert sentence("nl", "line_removed", "5", "x", None, facts=("2", "pc", "8.00", "2026-W51")) == (
        "Regel 5 is vervallen (was: 2 stuks, prijs 8,00, leverdatum week 51 (14-12-2026 t/m 18-12-2026)).")
    assert sentence("en", "unit", "5", "pc", "m") == "Line 5: the unit has changed from pieces to m."
    assert sentence("nl", "unit", "5", "pc", None) == "Regel 5: de eenheid is gewijzigd van stuks naar niet vermeld."


def test_the_request_leaves_out_the_version_the_supplier_confirmed_and_a_day_it_does_not_know():
    one = made_order(version=1, confirmed_day=None, changes=made_order().changes[:1])
    nl = update_request(one, SETTINGS_, "nl").text
    assert "U bevestigde inkooporder 250103. Sindsdien is de order gewijzigd:" in nl
    en = update_request(made_order(version=2, compared_version=1, confirmed_day=date(2026, 11, 3), changes=one.changes), SETTINGS_, "en").text
    assert "You confirmed purchase order 250103 on 3 November 2026. The order has changed since then (version 2):" in en


def test_the_day_of_the_confirmation_is_the_date_it_prints(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1, printed="2026-11-03")
    put(store, print_of("250103", 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=SECOND)
    [order] = result_of(tmp_path).orders
    assert order.confirmed_day == date(2026, 11, 3) and order.compared_day == date(2026, 11, 5)
    sub = tmp_path / "x"
    (sub / "store").mkdir(parents=True)
    (sub / "cases").mkdir()
    assert changed(sub, [line("1", "KM-0301", "11"), *LINES[1:]]).orders[0].confirmed_day is None


def test_a_notes_file_that_cannot_be_read_is_counted(folders, tmp_path, monkeypatch):
    store, cases = folders
    changed(tmp_path, [line("1", "KM-0301", "11"), *LINES[1:]])
    unconfirmed_mark(cases, "not_needed", ["250999"], datetime(2026, 12, 21, 9, 0))
    original = Path.read_bytes

    def held(self):
        if self.name == MARKS_FILE:
            raise PermissionError(13, "held")
        return original(self)
    monkeypatch.setattr(Path, "read_bytes", held)
    assert result_of(tmp_path).skipped == 1


# --- the caches ---

def count_reads(monkeypatch) -> list[str]:
    reads: list[str] = []
    original = Path.read_bytes

    def counting(self):
        if self.name != MARKS_FILE:
            reads.append(f"{self.parent.name}/{self.name}")
        return original(self)
    monkeypatch.setattr(Path, "read_bytes", counting)
    return reads


def test_a_second_call_reads_no_file_again(folders, tmp_path, monkeypatch):
    store, cases = folders
    for po in ("250101", "250102", "250103"):
        v1 = put(store, print_of(po, 1, LINES))
        run(cases, po, v1)
        if po != "250101":
            put(store, print_of(po, 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=SECOND)
    put_case(cases, "250104")                                                  # a case with no result
    prepare(cases, [(case_id_of_po(cases, "250102"), "1", "po_line_quantity", "11")])
    first = result_of(tmp_path)
    opened = open_orders(PoStore(store), cases, SETTINGS_, TODAY)
    reads = count_reads(monkeypatch)
    calls = []
    original = co._unexplained
    monkeypatch.setattr(co, "_unexplained", lambda *args: calls.append(1) or original(*args))
    assert result_of(tmp_path) == first and open_orders(PoStore(store), cases, SETTINGS_, TODAY) == opened
    assert reads == [] and calls == []


def test_a_seen_note_names_the_print_and_not_only_the_version_number(folders, tmp_path):
    store, cases = folders
    [order] = changed(tmp_path, [line("1", "KM-0301", "11"), *LINES[1:]]).orders
    mark_seen(cases, order, datetime(2026, 12, 21, 9, 0))
    assert result_of(tmp_path).orders == []
    put(store, print_of("250103", 2, [line("1", "KM-0301", "12"), *LINES[1:]], sha="another print of version two"), filed=SECOND + timedelta(hours=5))
    [again] = result_of(tmp_path).orders
    assert again.version == 2 and again.print_id == "another print of version two"


def test_a_prepared_row_added_after_a_first_call_counts_at_the_next(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    put(store, print_of("250103", 2, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]), filed=SECOND)
    assert len(result_of(tmp_path).orders) == 1
    prepare(cases, [(case_id_of(cases), "2", "po_line_quantity", "6")])
    assert result_of(tmp_path).orders == []


def test_the_step_cache_keeps_only_what_decides(folders, tmp_path):
    from aid import order_reads
    changed(tmp_path, [line("1", "KM-0301", "11"), *LINES[1:]])
    kept = [value for cache in order_reads._STEPS.values() for _, value in cache.values()]
    assert kept and all(value == {1: value[1]} and isinstance(value[1], (str, type(None))) for value in kept)


# --- what the aid did comes back in a new print ---

def freight(line_id: str = "4", quantity: str = "1", price: str = "45.00", words: str = "Transportkosten") -> DocLine:
    """A made-up line of carriage as a newer print of the order holds it."""
    return line(line_id, "INK-90", quantity, price=price, description=words)


ADDED = ("", "po_line_add", "45.00", "Transportkosten")           # (line id, kind, amount, description) of a prepared new line


def test_a_line_the_aid_prepared_as_a_new_line_is_no_change(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    prepare(cases, [(case_id_of(cases), *ADDED)])
    put(store, print_of("250103", 2, [*LINES, freight()]), filed=SECOND)
    assert result_of(tmp_path).orders == []


@pytest.mark.parametrize("added", [freight(price="46.00"), freight(quantity="2"), freight(words="Verpakkingskosten")])
def test_a_new_line_that_is_not_the_one_prepared_stays_a_change(folders, tmp_path, added):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    prepare(cases, [(case_id_of(cases), *ADDED)])
    put(store, print_of("250103", 2, [*LINES, added]), filed=SECOND)
    assert [f[2] for f in fields(result_of(tmp_path))] == ["line_added"]


def two_cases(folders, rows_of) -> None:
    """Two confirmations of version 1 of the order, the second the newer, and the prepared rows that rows_of(first, second) gives."""
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    first = run(cases, "250103", v1, at=datetime(2026, 11, 3, 9, 0)).name
    second = run(cases, "250103", v1, at=datetime(2026, 11, 4, 9, 0)).name
    prepare(cases, rows_of(first, second))


def v2(folders, *lines) -> None:
    put(folders[0], print_of("250103", 2, list(lines)), filed=SECOND)


def priced(price: str) -> DocLine:
    return line("2", "KM-0302", "4", price=price)


def test_one_prepared_new_line_explains_one_line_also_when_two_confirmations_asked_it(folders, tmp_path):
    two_cases(folders, lambda first, second: [(first, *ADDED), (second, *ADDED)])
    v2(folders, *LINES, freight("4"), freight("5"))
    assert [(f[0], f[2]) for f in fields(result_of(tmp_path))] == [("5", "line_added")]


def test_the_prepared_rows_of_an_earlier_confirmation_of_the_order_explain_a_change(folders, tmp_path):
    two_cases(folders, lambda first, second: [(first, "2", "po_line_price", "40.00"), (first, *ADDED)])
    v2(folders, LINES[0], priced("40.00"), LINES[2], freight())
    assert result_of(tmp_path).orders == []


@pytest.mark.parametrize("shown, listed", [("41.00", 0), ("40.00", 1)])
def test_the_newest_prepared_value_of_a_line_and_field_decides(folders, tmp_path, shown, listed):
    two_cases(folders, lambda first, second: [(first, "2", "po_line_price", "40.00"), (second, "2", "po_line_price", "41.00")])
    v2(folders, LINES[0], priced(shown), LINES[2])
    assert len(result_of(tmp_path).orders) == listed


@pytest.mark.parametrize("shown", ["40.00", "38.75"])
def test_a_value_put_back_does_not_hide_the_value_taken_over_before_it(folders, tmp_path, shown):
    two_cases(folders, lambda first, second: [(first, "2", "po_line_price", "40.00"), (first, "2", "po_line_price", "38.75", "", "undo")])
    v2(folders, LINES[0], priced(shown), LINES[2])
    assert result_of(tmp_path).orders == []


def test_a_row_of_a_confirmation_that_numbers_its_lines_otherwise_is_found_by_its_article(folders, tmp_path):
    store, cases = folders
    other = [LINES[0].model_copy(update={"line_id": "10"}), LINES[1].model_copy(update={"line_id": "20"}), LINES[2]]
    first = run(cases, "250103", print_of("250103", 1, other), at=datetime(2026, 11, 3, 9, 0)).name
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1, at=datetime(2026, 11, 4, 9, 0))
    prepare(cases, [(first, "20", "po_line_price", "40.00")])
    v2(folders, LINES[0], priced("40.00"), LINES[2])
    assert result_of(tmp_path).orders == []


def test_an_older_confirmation_that_shows_up_counts_at_the_next_call(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1, at=datetime(2026, 11, 4, 9, 0))
    prepare(cases, [("250103_20261103T090000", "2", "po_line_price", "40.00")])
    v2(folders, LINES[0], priced("40.00"), LINES[2])
    assert len(result_of(tmp_path).orders) == 1
    assert run(cases, "250103", v1, at=datetime(2026, 11, 3, 9, 0)).name == "250103_20261103T090000"
    assert result_of(tmp_path).orders == []


# --- a line that a newer export does not hold ---

def test_a_line_that_a_newer_export_does_not_hold_is_gone_and_not_taken_out(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    put(store, look("250103", 1, LINES[:2], "look"), folder="e1", filed=SECOND)
    result = result_of(tmp_path)
    assert fields(result) == [("3", "KM-0303", "line_gone", "2 pc, 8.00, 2026-12-14", None)] and result.orders[0].export
    assert update_request(result.orders[0], SETTINGS_, "nl") is None          # nothing to ask the supplier


def test_the_request_leaves_out_a_line_that_is_gone_from_the_export(folders, tmp_path):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    put(store, look("250103", 1, [line("1", "KM-0301", "12"), LINES[1]], "look"), folder="e1", filed=SECOND)
    [order] = result_of(tmp_path).orders
    text = update_request(order, SETTINGS_, "nl").text
    assert "Regel 1 (KM-0301)" in text and "KM-0303" not in text and "export" not in text


def test_a_gone_line_is_said_in_three_languages():
    assert [sentence(language, "line_gone", "3 (KM-0303)", "x", None) for language in ("nl", "en", "de")] == [
        "Regel 3 (KM-0303) staat niet meer in de export (geleverd of vervallen).",
        "Line 3 (KM-0303) is no longer in the export (delivered or cancelled).",
        "Position 3 (KM-0303) steht nicht mehr im Export (geliefert oder entfallen)."]


# --- what the supplier wrote himself ---

def confirm(cases: Path, compared: PoVersion, stated: list[DocLine], *, at: datetime = datetime(2026, 11, 5, 8, 0), uncertain: tuple = (),
            rules: tuple = ()) -> str:
    """A case that compared a confirmation with the lines `stated` against the version `compared`, with the steps 02, 04, 05 and 06 as the
    pipeline writes them. The lines pair by line id; those named in `uncertain` are an uncertain pair; `rules` are the rules of review
    actions of the route. Returns the case id."""
    folder = run(cases, "250103", compared, at=at)
    case = load_case(cases, folder.name)
    document = Document(kind="confirmation", lines=stated)
    ids, mine = {l.line_id for l in compared.document.lines}, {l.line_id for l in stated}
    pair = lambda line_id: Pair(po_line_ids=[line_id], doc_line_ids=[line_id], basis="code", confidence=1.0, kind="matched")   # noqa: E731
    match = MatchResult(pairs=[pair(i) for i in sorted(ids & mine - set(uncertain))], unmatched_po=sorted(ids - mine),
                        extra_doc=sorted(mine - ids), uncertain=[pair(i) for i in uncertain])
    case.write_step(2, "read_document", document)
    case.write_step(4, "match", match)
    case.write_step(5, "compare", compare(match, document, compared.document, "confirmation"))
    case.write_step(6, "route", {"actions": [{"route": "REVIEW", "rule_id": rule, "finding_ids": []} for rule in rules]})
    return folder.name


def stating(folders, stated: list[DocLine], new: list[DocLine], **options) -> list[tuple]:
    """The changes listed for an order whose version 1 a confirmation with the lines `stated` was compared with, and whose version 2 holds
    the lines `new`."""
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    confirm(cases, v1, stated, **options)
    put(store, print_of("250103", 2, new), filed=SECOND)
    return fields(changed_orders(PoStore(store), cases, SETTINGS_, TODAY))


RAISED = [line("1", "KM-0301", "12"), line("2", "KM-0302", "4", price="40.00", day="2026-12-17"), LINES[2]]      # what the supplier wrote


def test_the_values_the_confirmation_states_are_no_change(folders):
    assert stating(folders, RAISED, RAISED) == []


def test_a_value_changed_away_from_what_the_confirmation_states_is_a_change_again(folders):
    store, cases = folders
    assert stating(folders, RAISED, RAISED) == []
    put(store, print_of("250103", 3, [line("1", "KM-0301", "13"), RAISED[1], LINES[2]]), filed=SECOND + timedelta(days=1))
    assert fields(changed_orders(PoStore(store), cases, SETTINGS_, TODAY)) == [("1", "KM-0301", "quantity", "10", "13")]


def test_a_value_the_confirmation_states_as_the_order_had_it_never_comes_up(folders):
    assert stating(folders, LINES, LINES) == []


def test_a_unit_the_confirmation_states_is_no_change(folders):
    in_metres = [LINES[0], line("2", "KM-0302", "4", "m", price="38.75"), LINES[2]]
    assert stating(folders, in_metres, in_metres) == []


@pytest.mark.parametrize("options", [{"uncertain": ("3",)}, {"rules": ("G01",)}, {"rules": ("I01",)}, {"rules": ("S06",)}])
def test_a_confirmation_in_doubt_explains_nothing(folders, options):
    assert [f[2] for f in stating(folders, RAISED, RAISED, **options)] == ["quantity", "price", "delivery_date"]


def test_the_newest_confirmation_that_names_the_line_decides_and_an_earlier_one_for_the_other_lines(folders):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    confirm(cases, v1, RAISED[:2], at=datetime(2026, 11, 3, 9, 0))
    confirm(cases, v1, [line("1", "KM-0301", "14")], at=datetime(2026, 11, 4, 9, 0))
    put(store, print_of("250103", 2, [line("1", "KM-0301", "12"), RAISED[1], LINES[2]]), filed=SECOND)
    assert fields(result_of(cases.parent)) == [("1", "KM-0301", "quantity", "10", "12")]
    put(store, print_of("250103", 3, [line("1", "KM-0301", "14"), RAISED[1], LINES[2]]), filed=SECOND + timedelta(days=1))
    assert fields(result_of(cases.parent)) == []


EXTRA = line("4", "KM-0309", "2", price="3.00")


def test_an_extra_line_of_the_confirmation_explains_one_added_line(folders):
    again = line("5", "KM-0309", "2", price="3.00")
    assert [(f[0], f[2]) for f in stating(folders, [*LINES, EXTRA], [*LINES, EXTRA, again])] == [("5", "line_added")]


@pytest.mark.parametrize("added", [line("4", "KM-0308", "2", price="3.00"), line("4", "KM-0309", "3", price="3.00"),
                                   line("4", "KM-0309", "2", price="3.10")])
def test_an_added_line_that_the_confirmation_does_not_hold_stays_a_change(folders, added):
    assert [f[2] for f in stating(folders, [*LINES, EXTRA], [*LINES, added])] == ["line_added"]


def test_an_extra_line_without_a_code_is_told_by_its_description(folders):
    words = line("4", None, "1", price=None, description="Testcertificaat  3.1")
    assert stating(folders, [*LINES, words], [*LINES, line("4", None, "1", description="testcertificaat 3.1")]) == []


def test_a_prepared_new_line_and_the_extra_line_it_came_from_explain_one_line_together(folders):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    case_id = confirm(cases, v1, [*LINES, freight()])
    prepare(cases, [(case_id, *ADDED)])
    put(store, print_of("250103", 2, [*LINES, freight(), freight("5")]), filed=SECOND)
    assert [(f[0], f[2]) for f in fields(result_of(cases.parent))] == [("5", "line_added")]


def test_a_line_the_confirmation_did_not_hold_may_be_taken_out(folders):
    assert stating(folders, LINES[:2], LINES[:2]) == []


def test_a_line_that_another_confirmation_of_the_same_print_held_stays_a_change(folders):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    confirm(cases, v1, [LINES[2]], at=datetime(2026, 11, 3, 9, 0))
    confirm(cases, v1, LINES[:2], at=datetime(2026, 11, 4, 9, 0))
    put(store, print_of("250103", 2, LINES[:2]), filed=SECOND)
    assert [f[2] for f in fields(result_of(cases.parent))] == ["line_removed"]


def test_a_line_the_confirmation_held_stays_a_removal(folders):
    assert [f[2] for f in stating(folders, LINES, LINES[:2])] == ["line_removed"]


def test_the_steps_of_a_case_are_read_only_when_a_change_is_left(folders, monkeypatch):
    store, cases = folders
    v1 = put(store, print_of("250103", 1, LINES))
    case_id = confirm(cases, v1, LINES)
    prepare(cases, [(case_id, "1", "po_line_quantity", "11")])
    put(store, print_of("250103", 2, [line("1", "KM-0301", "11"), *LINES[1:]]), filed=SECOND)

    def refused(*args):
        raise AssertionError("read")

    monkeypatch.setattr(co, "_confirmation", refused)
    assert result_of(cases.parent).orders == []


@pytest.mark.parametrize("module", ["aid.order_reads", "aid.unconfirmed", "aid.changed_orders"])
def test_each_module_of_the_orders_can_be_imported_first(module):
    """They import aid/review/app.py, which imports the page at its end: a module that the page imports with itself may import none of them
    (the tab "Overzicht" is imported where the page builds it), or a program that begins with one of them does not start."""
    done = subprocess.run([sys.executable, "-B", "-c", f"import {module}"], cwd=Path(__file__).parents[2], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-600:]
