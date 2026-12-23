"""Tests of the repairs of the standard charges after a second reader (aid/charges.py, rule X01): two charge lines of one confirmation are two rows,
a credit is no cost, an amount that is not what the page prints is a point, more words are charges and goods on the order are not, a confirmation that
is checked again or that takes the place of an older one takes the older row with it, a document in doubt keeps its freight a point, an item that
cannot be taken at the close comes back to the buyer, and a row is seen in Exact only when the newer print holds one line more. Made-up documents;
nothing is sent and no model is asked."""
import json
from datetime import datetime
from pathlib import Path

import pytest

from aid.case import load_case
from aid.charges import is_charge_text, is_credit, kinds_of, order_has_one, read_amount
from aid.execution.by_hand import ADD_KIND, changes, mark, open_changes, reconcile
from aid.pipeline import read_with_parser, run_case
from aid.practice import make as m
from aid.review.app import decide, load_case_view
from aid.review.close import close_case
from aid.review.recheck import recheck_case
from aid.schema import DocLine, DocValue, SourceRef
from aid.tests.test_charge_twice import SECOND, TWO, another
from aid.tests.test_p32_together import confirmed, everything, rows, shown
from aid.tests.test_standard_charges import FIRST, ORDER, carriage, made, prepared_of

DEAR = m.Shown("1", "KM-3140", "Koppeling 3/8", "10", "st", "14,00", "", m.DAY)


def listed(prepared: Path) -> list[tuple]:
    return sorted((c.description, c.new_value, c.line_id) for c in open_changes(prepared) if c.kind == ADD_KIND)


def total_only(total: str, description: str = "Transportkosten", pos: str = "90") -> m.Shown:
    return m.Shown(pos, "", description, "", "", "", total, m.DAY)


# --- 1: two charge lines of one confirmation ---

@pytest.mark.parametrize("one, two", [(("Transportkosten", "45,00"), ("Transporttoeslag", "5,00")),
                                      (("Vrachtkosten zending 1", "45,00"), ("Vrachtkosten zending 2", "60,00")),
                                      (("Vrachtkosten zending 1", "45,00"), ("Vrachtkosten zending 2", "45,00"))])
def test_two_charge_lines_of_one_confirmation_are_two_rows_that_stay_when_the_case_is_checked_again(tmp_path, one, two):
    d, case = made(tmp_path, shown=(FIRST, carriage(one[1], description=one[0]), carriage(two[1], description=two[0], pos="91")))
    result = run_case(case, d)
    prepared = prepared_of(tmp_path)
    wanted = sorted([(one[0], one[1].replace(",", "."), None), (two[0], two[1].replace(",", "."), "2")])
    assert result.status == "closed" and listed(prepared) == wanted
    run_case(case, d, rerun=True)
    assert listed(prepared) == wanted
    again = recheck_case(d.settings.cases_root, case.case_id, datetime(2026, 11, 12, 10, 0))
    assert run_case(again, d).status == "closed" and listed(prepared) == wanted


def test_two_charge_lines_of_a_case_that_goes_whole_to_the_buyer_are_both_added_at_the_close(tmp_path):
    d, case = made(tmp_path, shown=(DEAR, carriage(), carriage("45,00", description="Transporttoeslag", pos="91")), first_cases_review=50)
    result = run_case(case, d)
    for item in result.review_items:
        if not item.settled:
            decide(case, item.item_id, "keep")
    assert close_case(case, d).status == "closed"
    assert listed(prepared_of(tmp_path)) == [("Transportkosten", "45.00", None), ("Transporttoeslag", "45.00", "2")]


# --- 2 and 3 and 9: a credit, and an amount that is not what the page prints ---

def line(row: str, value: str | None = None, printed: str | None = None) -> DocLine:
    source = SourceRef(page=1, line=9, text=row)
    price = DocValue(value=value, text=printed, source=source) if value is not None else DocValue()
    return DocLine(line_id="1", description=DocValue(value="Transportkosten", text="Transportkosten", source=source), unit_price=price)


@pytest.mark.parametrize("row", ["90 Transportkosten -45,00 16-11-2026", "90 Transportkosten - 45,00", "90 Transportkosten 45,00- 16-11-2026",
                                 "90 Transportkosten \u221245,00", "90 Transportkosten (45,00)", "90 Transportkosten 45,00 CR",
                                 "90 Transportkosten EUR -45,00", "90 Transportkosten 45,00 credit"])
def test_a_credit_in_the_total_column_or_the_price_column_is_negative(row):
    printed = row.split("Transportkosten ")[1].split(" 16-")[0]
    for found in (line(row), line(row, "45.00", printed)):
        assert read_amount(found)[1] is None and is_credit(found), found


@pytest.mark.parametrize("price", ["45,00-", "(45,00)", "45,00 CR", "- 45,00"])
def test_a_credit_is_a_point_for_the_buyer(tmp_path, price):
    d, case = made(tmp_path, shown=(FIRST, carriage(price)))
    result = run_case(case, d)
    assert result.status == "review" and open_changes(prepared_of(tmp_path)) == []
    assert [a.reason for a in result.actions if a.rule_id == "X01"] == ["standard charge to check: negative"]


def test_a_date_or_a_dash_in_the_words_is_no_minus():
    for row in ("90 Vracht- en verpakkingskosten 45,00 16-11-2026", "90 Transportkosten 16-11-2026 45,00", "90 Transportkosten 45,00 (zie bijlage)",
                "90 Transportkosten 45,- 16-11-2026"):
        assert not is_credit(line(row, "45.00", "45,00")), row


@pytest.mark.parametrize("row, value, printed", [("90 Transportkosten 45,00", "4.50", "45,00"), ("90 Transportkosten 2 st 22,50 45,00", "22.50", "22,50"),
                                                 ("90 Transportkosten 1 st 22,50 45,00", "22.50", "22,50"),
                                                 ("90 Transportkosten 0,00 45,00", "0.00", "0,00"), ("90 Transportkosten 1 250,00", "250.00", "250,00")])
def test_an_amount_that_the_row_does_not_print_is_in_doubt(row, value, printed):
    assert read_amount(line(row, value, printed))[1] == "amount"


@pytest.mark.parametrize("row, value, printed", [
    ("90 Transportkosten 45,00 45,00 16-11-2026", "45.00", "45,00"), ("90 Transportkosten 1,00 st 45,00 45,00", "45.00", "45,00"),
    ("90 Transportkosten 25,00 kg 45,00 21,00 % 16.11.2026", "45.00", "45,00"), ("90 Transportkosten EUR 45,- ", "45.00", "45,-"),
    ("90 Transportkosten 1 250,00", "1250.00", "1 250,00"), ("90 Transportkosten 1.250,00 1.250,00", "1250.00", "1.250,00"),
    ("90 Vrachtkosten zending 1 45,00", "45.00", "45,00")])
def test_an_amount_that_every_figure_of_the_row_repeats_is_read(row, value, printed):
    assert read_amount(line(row, value, printed)) == (value, None)


@pytest.mark.parametrize("total", ["1 250,00", "12\u00a0500,00"])
def test_a_space_as_thousands_mark_in_the_total_column_alone_is_in_doubt(total):
    assert read_amount(line(f"90 Transportkosten {total} 16-11-2026")) == (None, "amount")


@pytest.mark.parametrize("unit_price, total", [("22,50", "45,00"), ("0,00", "45,00")])
def test_a_unit_price_beside_another_total_is_a_point(tmp_path, unit_price, total):
    d, case = made(tmp_path, shown=(FIRST, m.Shown("90", "", "Transportkosten", "1", "st", unit_price, total, m.DAY)))
    result = run_case(case, d)
    assert result.status == "review" and open_changes(prepared_of(tmp_path)) == []
    assert [a.reason for a in result.actions if a.rule_id == "X01"] == ["standard charge to check: amount"]


# --- 4, 10 and 12: words ---

@pytest.mark.parametrize("text", ["Vervoer", "Vervoerskosten", "Afleverkosten", "Koerierskosten", "Courier charges", "Kurierkosten", "Zustellgebuehr",
                                  "Zustellung", "Anlieferung", "Expeditiekosten", "Verschepingskosten", "Beforderungskosten", "Frais d'affranchissement",
                                  "Frais d'acheminement"])
def test_more_words_for_carriage_are_charges(text):
    assert is_charge_text(text, has_code=False) and kinds_of(text) == {"transport"}


def doc(text: str, code: str | None = None) -> DocLine:
    return DocLine(line_id="1", description=DocValue(value=text, text=text), item_code=DocValue(value=code, text=code))


def test_goods_on_the_order_are_no_line_of_that_kind_and_a_charge_line_is():
    for text in ("3-port valve G1/4", "Slotbout Carriage M8 x 40", "Carriage bolt M8 x 40", "Delivery hose 2 m", "Transport roller 50 mm"):
        assert not order_has_one("Transportkosten", [doc(text, "KM-7001")]), text
    for text, code in (("Transportkosten", "INK"), ("Vervoerskosten", "INK"), ("Transport", "INK"), ("Delivery costs zone 2", "KM-1"),
                       ("Carriage", None)):
        assert order_has_one("Vrachtkosten", [doc(text, code)]), text
    assert not order_has_one("Vrachtkosten", [doc("Carriage", "HGH20CA")])


def test_carriage_alone_with_an_article_code_of_its_own_stays_a_question(tmp_path):
    full = m.Shown("1", "KM-3140", "Koppeling 3/8", "10", "st", "12,50", "", m.DAY)
    d, case = made(tmp_path, shown=(full, m.Shown("2", "HGH20CA", "Carriage", "1", "st", "45,00", "", m.DAY)))
    result = run_case(case, d)
    assert result.status == "waiting" and [a.rule_id for a in result.actions] == ["R07"]


# --- 5: a row that is outdated ---

def misread(path, kind):
    """The first reading of the freight line as 54,00 where the page prints 45,00."""
    read = read_with_parser(path, kind)
    changed = []
    for one in read.lines:
        if one.description.value == "Transportkosten":
            price = one.unit_price
            source = price.source.model_copy(update={"text": price.source.text.replace("45,00", "54,00")})
            one = one.model_copy(update={"unit_price": price.model_copy(update={"value": "54.00", "text": "54,00", "source": source}),
                                         "description": one.description.model_copy(update={"source": source})})
        changed.append(one)
    return read.model_copy(update={"lines": changed})


def checked_again(d, case, hour: int = 10):
    again = recheck_case(d.settings.cases_root, case.case_id, datetime(2026, 11, 12, hour, 0))
    return again, run_case(again, d)


def test_a_case_checked_again_with_another_amount_replaces_its_own_open_row(tmp_path):
    d, case = made(tmp_path, shown=(DEAR, carriage()))
    run_case(case, d.model_copy(update={"reader": misread}))
    again, result = checked_again(d, case)
    assert listed(prepared_of(tmp_path)) == [("Transportkosten", "45.00", None)]
    assert not [item for item in result.review_items if item.reason.startswith("standard charge")]
    step = again.read_step("linked")
    assert [(one["kind"], one["new_value"], one["cases"]) for one in step["withdrawn"]] == [("po_line_add", "54.00", [case.case_id])]


def test_a_case_checked_again_without_the_charge_takes_its_open_row_off(tmp_path):
    d, case = made(tmp_path, shown=(DEAR, carriage()))
    run_case(case, d)
    without = lambda path, kind: (lambda read: read.model_copy(update={"lines": read.lines[:1]}))(read_with_parser(path, kind))
    again = recheck_case(d.settings.cases_root, case.case_id, datetime(2026, 11, 12, 10, 0))
    run_case(again, d.model_copy(update={"reader": without}))
    assert listed(prepared_of(tmp_path)) == [] and again.read_step("linked")["withdrawn"][0]["new_value"] == "45.00"


def test_a_ticked_row_is_never_touched_and_the_buyer_gets_the_point(tmp_path):
    d, case = made(tmp_path, shown=(DEAR, carriage()))
    run_case(case, d.model_copy(update={"reader": misread}))
    prepared = prepared_of(tmp_path)
    mark(prepared, open_changes(prepared)[0].ids, "entered", datetime(2026, 11, 12, 9, 30))
    _, result = checked_again(d, case)
    assert [item.reason for item in result.review_items if item.reason.startswith("standard charge")] == [
        f"standard charge already on the order: 54.00 | Transportkosten | {case.case_id}"]
    assert [(c.new_value, c.state) for c in changes(prepared)[0]] == [("54.00", "entered")]


def linked_world(tmp_path, madeup_out, first, second):
    world = everything(tmp_path, madeup_out, order=TWO if any(one == SECOND for one in (*first, *second)) else ORDER)
    order = TWO if any(one == SECOND for one in (*first, *second)) else ORDER
    world.put("first.pdf", confirmed(*first, order=order))
    world.run()
    world.put("second.pdf", confirmed(*second, order=order))
    world.run()
    return world


@pytest.mark.parametrize("second, wanted", [((shown(), carriage("50,00")), ["50.00"]), ((shown(),), [])])
def test_a_confirmation_that_takes_the_place_of_an_older_one_replaces_its_row(tmp_path, madeup_out, second, wanted):
    world = linked_world(tmp_path, madeup_out, (shown(quantity="8"), carriage("45,00")), second)
    assert [value for kind, value, _ in rows(world) if kind == ADD_KIND] == wanted
    if not wanted or wanted == ["50.00"]:
        cases = [load_case(world.root, case_id) for case_id in world.cases()]
        assert [one["new_value"] for case in cases if (case.root / "steps" / "06_linked.json").exists()
                for one in case.read_step("linked").get("withdrawn", [])] == ["45.00"]


def test_two_confirmations_for_parts_of_the_order_each_keep_their_freight(tmp_path, madeup_out):
    world = linked_world(tmp_path, madeup_out, (shown(), carriage("45,00")), (SECOND, carriage("50,00")))
    assert [value for kind, value, _ in rows(world) if kind == ADD_KIND] == ["45.00"]
    assert not any((load_case(world.root, case_id).root / "steps" / "06_linked.json").exists() and
                   load_case(world.root, case_id).read_step("linked").get("withdrawn") for case_id in world.cases())


# --- 6: a document in doubt ---

@pytest.mark.parametrize("more", [{"safety_mode": True}, {}])
def test_a_case_whose_document_is_in_doubt_keeps_its_freight_a_point(tmp_path, more):
    d, case = made(tmp_path, shown=(DEAR, carriage()), **more)
    if more:
        pdf = m._amounts_confirmation_pdf(m.AmountsCase("x", "253199", "S70", ORDER, (DEAR, carriage()), ()))
        case.input_files[0].write_bytes(pdf)
    else:
        case.root.joinpath("case.json").write_text(json.dumps(json.loads(case.root.joinpath("case.json").read_text()) | {"po_found_by": "guess"}))
        case = load_case(d.settings.cases_root, case.case_id)
    result = run_case(case, d)
    assert result.status == "review" and not [item for item in result.review_items if item.settled]
    for item in result.review_items:
        decide(case, item.item_id, "keep")
    assert close_case(case, d).status == "closed" and open_changes(prepared_of(tmp_path)) == []


# --- 7: a case that can never be closed ---

def whole(tmp_path, price, name, d=None, hour=9):
    if d is None:
        d, _ = made(tmp_path, shown=(DEAR, carriage()), first_cases_review=50)
    case, result = another(tmp_path, d, (DEAR, carriage(price)), hour)
    return d, case, result


def keep_all(case, result):
    for item in result.review_items:
        if not item.settled:
            decide(case, item.item_id, "keep")


@pytest.mark.parametrize("how", ["held", "setting off"])
def test_an_item_that_cannot_be_taken_at_the_close_comes_back_with_its_choices(tmp_path, how):
    d, one, first = whole(tmp_path, "45,00", "first.pdf")
    deps = d
    if how == "held":
        _, two, second = whole(tmp_path, "60,00", "second.pdf", d, hour=10)
        keep_all(one, first)
        close_case(one, d)
    else:
        two, second = one, first
        deps = d.model_copy(update={"settings": d.settings.model_copy(update={"standard_charges": False})})
    keep_all(two, second)
    closed = close_case(two, deps)
    [point] = [item for item in closed.review_items if not item.settled and item.item_id not in {i.item_id for i in second.review_items if not i.settled}]
    assert closed.status == "review" and two.read_step("close")["records"][-1]["charges_reopened"]
    assert point.reason.startswith("standard charge already on the order" if how == "held" else "standard charge not taken over")
    assert load_case_view(two) and point.item_id in {row.item_id for row in load_case_view(two).flags}
    decide(two, point.item_id, "confirm" if how == "held" else "keep")
    assert close_case(two, deps).status == "closed"
    if how == "held":
        assert [c.new_value for c in open_changes(prepared_of(tmp_path))] == ["45.00", "60.00"]


# --- 8: after "Niet invoeren" ---

def test_after_niet_invoeren_the_freight_of_a_later_delivery_has_a_row_of_its_own(tmp_path):
    d, case = made(tmp_path, order=TWO)
    run_case(case, d)
    prepared = prepared_of(tmp_path)
    mark(prepared, open_changes(prepared)[0].ids, "dropped", datetime(2026, 11, 12, 9, 30))
    _, result = another(tmp_path, d, (SECOND, carriage()), order=TWO)
    assert [(c.new_value, c.state) for c in changes(prepared)[0]] == [("45.00", "dropped"), ("45.00", "open")]
    _, again = another(tmp_path, d, (FIRST, carriage()), hour=11, order=TWO)          # the same delivery once more stays dropped
    assert [c.state for c in changes(prepared)[0]] == ["dropped", "open"]


# --- 11: seen in Exact ---

def test_the_transport_line_of_the_order_does_not_tick_off_a_second_one(tmp_path):
    own = m.Ordered("90", "INK", "Transportkosten", "1", "45.00")
    d, case = made(tmp_path, order=(ORDER[0], own), shown=(FIRST, carriage("45,00"), carriage("45,00", description="Transportkosten zending 2", pos="91")))
    result = run_case(case, d)
    for item in result.review_items:
        if not item.settled:
            decide(case, item.item_id, "confirm")
    close_case(case, d)
    prepared = prepared_of(tmp_path)
    open_before = len(open_changes(prepared))
    assert open_before >= 1
    d.store.add(tmp_path / "po.pdf")
    assert reconcile(prepared, d.store, d.settings.cases_root, datetime(2026, 11, 13, 9, 0)) == 0 and len(open_changes(prepared)) == open_before


def test_a_print_with_one_line_more_shows_the_row_as_seen(tmp_path, monkeypatch):
    d, case = made(tmp_path)
    run_case(case, d)
    later = m.AmountsCase("x", "253140", "S70", (*ORDER, m.Ordered("90", "INK", "Transportkosten", "1", "45.00")), (), ())
    text = m.Text
    monkeypatch.setattr(m, "Text", lambda x, words, *more: text(x, words.replace("Versie 1", "Versie 2"), *more))
    (tmp_path / "po2.pdf").write_bytes(m._amounts_po_pdf(later))
    d.store.add(tmp_path / "po2.pdf")
    assert reconcile(prepared_of(tmp_path), d.store, d.settings.cases_root, datetime(2026, 11, 13, 9, 0)) == 1
