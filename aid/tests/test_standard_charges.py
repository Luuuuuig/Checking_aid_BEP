"""Tests of rule X01 of the pipeline (aid/pipeline.py, aid/charges.py): a carriage or packing line of a confirmation that the order lacks is
prepared as a new line for the list "In Exact invoeren" and asks the supplier nothing, with the setting standard_charges on. The documents are
made up with the helpers of the practice generator and read by the parser; no model is asked and nothing is sent. With the setting off every
record is as it was."""
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from aid.decider import NoDecider
from aid.execution.by_hand import ADD_KIND, open_changes
from aid.execution.writer import PreparedWriter
from aid.pipeline import Deps, read_with_parser, run_case
from aid.po_store import PoStore
from aid.practice import make as m
from aid.sources.upload import open_upload_case
from aid.tests.conftest import SETTINGS

ORDER = (m.Ordered("1", "KM-3140", "Koppeling 3/8", "10", "12.50"),)
FIRST = m.Shown("1", "KM-3140", "Koppeling 3/8", "10", "st", "12,50", "", m.DAY)


def carriage(price: str = "45,00", quantity: str = "", unit: str = "", description: str = "Transportkosten", pos: str = "90") -> m.Shown:
    return m.Shown(pos, "", description, quantity, unit, price, "", m.DAY)


def made(tmp_path: Path, order=ORDER, shown=(FIRST, carriage()), on: bool = True, po: str = "253140", **settings):
    """The dependencies and the case of this confirmation against this order: (deps, case)."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    case = m.AmountsCase("x", po, "S70", order, tuple(shown), ())
    (tmp_path / "po.pdf").write_bytes(m._amounts_po_pdf(case))
    (tmp_path / "conf.pdf").write_bytes(m._amounts_confirmation_pdf(case))
    s = SETTINGS.model_copy(update={"cases_root": tmp_path / "cases", "standard_charges": on} | settings)
    store = PoStore(tmp_path / "store", s.authorization_limit)
    store.add(tmp_path / "po.pdf")
    d = Deps(settings=s, store=store, reader=read_with_parser, decider=NoDecider(), writer=PreparedWriter(tmp_path / "cases" / "prepared"), mailer=None,
             clock=lambda: datetime(2026, 11, 12, 9, 0))
    return d, open_upload_case(s.cases_root, [tmp_path / "conf.pdf"], po, "confirmation", datetime(2026, 11, 12, 8, 0))


def prepared_of(folder: Path) -> Path:
    """The folder of the list that the case under `folder` prepares into: <cases root>/prepared."""
    return folder / "cases" / "prepared"


def kinds(result) -> list[tuple[str, str]]:
    return [(entry.op.kind, entry.status) for entry in result.write_entries]


def test_the_carriage_line_of_the_finding_closes_the_case_by_itself_with_one_prepared_line(tmp_path):
    d, case = made(tmp_path)
    result = run_case(case, d)
    assert result.error is None and result.status == "closed" and result.review_items == [] and result.messages == []
    assert [(a.rule_id, a.route) for a in result.actions] == [("X01", "AUTO"), ("R01", "AUTO")]
    assert kinds(result) == [("po_line_add", "prepared"), ("attach_document", "prepared"), ("set_status", "prepared")]
    [add] = [entry for entry in result.write_entries if entry.op.kind == "po_line_add"]
    assert (add.rule_id, add.op.description, add.op.quantity, add.op.new_value, add.op.old_value, add.op.line_id) == (
        "X01", "Transportkosten", "1", "45.00", None, None)
    [change] = open_changes(prepared_of(tmp_path))
    assert (change.kind, change.po_number, change.description, change.new_value, change.state) == (ADD_KIND, "253140", "Transportkosten", "45.00", "open")
    assert "3 voorbereide wijzigingen" in result.digest_line
    assert result.actions[0].setting == "standard_charges" and "standard_charges" in case.read_step("route")["actions"][0]["setting"]


def test_with_the_setting_off_the_line_is_asked_as_it_always_was(tmp_path):
    d, case = made(tmp_path, on=False)
    result = run_case(case, d)
    assert result.status == "waiting" and [(a.route, a.rule_id) for a in result.actions] == [("ASK", "R07")]
    assert open_changes(prepared_of(tmp_path)) == [] and "setting" not in case.read_step("route")["actions"][0]


def test_a_case_without_a_charge_is_the_same_with_the_setting_on_or_off(tmp_path):
    results = []
    for on in (False, True):
        d, case = made(tmp_path / str(on), shown=(FIRST,), on=on)
        result = run_case(case, d)
        folder = json.dumps(str(tmp_path / str(on)))[1:-1]          # as JSON holds it: on Windows with each backslash doubled
        results.append((result.status, [a.model_dump_json().replace(folder, "") for a in result.actions], result.findings,
                        [e.op.kind for e in result.write_entries], result.digest_line))
    assert results[0] == results[1] and results[0][0] == "closed"


def test_a_price_difference_beside_it_is_all_that_is_left(tmp_path):
    d, case = made(tmp_path, shown=(m.Shown("1", "KM-3140", "Koppeling 3/8", "10", "st", "14,00", "", m.DAY), carriage()))
    result = run_case(case, d)
    assert result.status == "review" and [(a.rule_id, a.route) for a in result.actions] == [("X01", "AUTO"), ("R05", "REVIEW"), ("R01", "AUTO")]
    assert [(item.field, item.reason) for item in result.review_items] == [("price", "price above threshold")]
    assert result.messages == [] and kinds(result) == [("po_line_add", "prepared"), ("attach_document", "prepared")]      # no status: not all AUTO


def test_the_question_keeps_its_other_items_and_is_not_sent_without_them(tmp_path):
    other = m.Shown("91", "KM-9999", "Filter 3/4 inch", "2", "st", "5,00", "", m.DAY)
    d, case = made(tmp_path, shown=(FIRST, carriage(), other))
    result = run_case(case, d)
    ask = next(a for a in result.actions if a.route == "ASK")
    assert len(ask.finding_ids) == 1 and len(ask.message.items) == 1 and ask.message.items[0]["doc_value"] == "KM-9999"
    assert [a.rule_id for a in result.actions] == ["R07", "X01", "R01"] and result.status == "waiting"
    assert [(m_["template"], len(m_["items"])) for m_ in result.messages] == [("line_missing_extra", 1)]


def test_a_line_of_zero_needs_nothing_and_a_negative_one_is_a_point_for_the_buyer(tmp_path):
    d, case = made(tmp_path / "zero", shown=(FIRST, carriage("0,00")))
    result = run_case(case, d)
    assert result.status == "closed" and [a.rule_id for a in result.actions] == ["R01"] and open_changes(prepared_of(tmp_path / "zero")) == []
    d, case = made(tmp_path / "negative", shown=(FIRST, carriage("-45,00")))
    result = run_case(case, d)
    assert result.status == "review" and result.messages == [] and result.actions[0].reason == "standard charge to check: negative"      # the buyer, not the supplier


def test_a_product_or_a_bare_ambiguous_word_with_a_code_stays_a_question(tmp_path):
    for name, line in (("goods", carriage(description="Transportband op maat")),
                       ("bare, with a code", m.Shown("90", "ART-9", "Packing", "", "", "45,00", "", m.DAY)), ("gasket", carriage(description="Pakking DN25")),
                       ("part", carriage(description="Packing set"))):
        d, case = made(tmp_path / name, shown=(FIRST, line))
        result = run_case(case, d)
        assert result.status == "waiting" and [a.rule_id for a in result.actions] == ["R07"], name


def test_a_bare_ambiguous_word_is_a_charge_when_the_line_prints_no_item_code(tmp_path):
    for word in ("Transport", "Handling", "Packing", "Levering"):
        d, case = made(tmp_path / word, shown=(FIRST, carriage(description=word)))
        result = run_case(case, d)
        assert result.status == "closed" and [a.rule_id for a in result.actions] == ["X01", "R01"], word


def test_a_quantity_of_one_is_a_charge(tmp_path):
    d, case = made(tmp_path, shown=(FIRST, carriage(quantity="1", unit="st", description="Carriage and packing")))
    result = run_case(case, d)
    assert result.status == "closed" and open_changes(prepared_of(tmp_path))[0].description == "Carriage and packing"


def test_the_order_that_has_a_line_for_transport_is_not_given_a_second_one(tmp_path):
    held = m.Ordered("2", "KM-3199", "Transportkosten", "1", "30.00")
    d, case = made(tmp_path, order=(*ORDER, held), shown=(FIRST, m.Shown("2", "KM-3199", "Transportkosten", "1", "st", "30,00", "", m.DAY),
                                                         carriage("45,00", description="Vracht en verpakking")))
    result = run_case(case, d)
    assert [(a.rule_id, a.route, a.reason) for a in result.actions if a.rule_id == "X01"] == [("X01", "REVIEW", "standard charge to check: order line")]
    assert open_changes(prepared_of(tmp_path)) == []                 # the aid adds no second line itself; the buyer decides (test_charge_doubts.py)


def test_a_highest_amount_sends_a_dearer_line_to_the_buyer(tmp_path):
    d, case = made(tmp_path, standard_charge_max=Decimal("40"))
    result = run_case(case, d)
    assert result.status == "review" and [(a.rule_id, a.route) for a in result.actions] == [("X01", "REVIEW")]     # no AUTO action: no R01, as the routing has it
    assert result.actions[0].reason == "standard charge above the highest amount" and open_changes(prepared_of(tmp_path)) == []
    d, case = made(tmp_path / "within", standard_charge_max=Decimal("45"))
    assert run_case(case, d).status == "closed"


def test_the_amount_must_stand_in_the_currency_of_the_order(tmp_path):
    d, case = made(tmp_path)
    case_doc = tmp_path / "conf.pdf"
    assert case_doc.exists()
    d2 = d.model_copy(update={"reader": lambda path, kind: _in_dollars(read_with_parser(path, kind))})
    result = run_case(case, d2)
    assert [(a.route, a.reason) for a in result.actions if a.rule_id == "X01"] == [("REVIEW", "standard charge to check: currency")]
    assert open_changes(prepared_of(tmp_path)) == []                  # the currency differs: the buyer sees it


def _in_dollars(document):
    from aid.schema import DocValue
    return document.model_copy(update={"currency": DocValue(value="USD", text="USD")})


def test_a_po_above_the_authorization_asks_the_approver_and_names_the_new_line(tmp_path):
    big = (m.Ordered("1", "KM-3140", "Koppeling 3/8", "100", "60.00"),)
    d, case = made(tmp_path, order=big, shown=(m.Shown("1", "KM-3140", "Koppeling 3/8", "100", "st", "60,00", "", m.DAY), carriage()))
    result = run_case(case, d)
    assert [(a.rule_id, a.base_rule_id) for a in result.actions] == [("R10", "X01"), ("R01", None)]
    [message] = result.messages
    assert message["template"] == "reapproval" and message["items"][0]["description"] == "Transportkosten" and message["items"][0]["new_value"] == "45.00"
    assert len(open_changes(prepared_of(tmp_path))) == 1


def test_a_po_of_unknown_total_with_a_limit_goes_to_the_buyer_without_the_line(tmp_path):
    """The rule on the actions of a run with the setting off, for a context whose total is unknown: as the routing does for a price, the action
    is a REVIEW action of R10 with the reason "PO total unknown" and no operation, and the base rule is X01."""
    from aid.charges import standard_charges
    from aid.routing import CaseContext
    from aid.schema import Document
    d, case = made(tmp_path, on=False)
    result = run_case(case, d)
    ctx = CaseContext.model_validate(case.read_step("route")["context"]).model_copy(update={"po_above_authorization": None})
    doc = Document.model_validate(case.read_step("read_document"))
    po = {line.line_id: line for line in __import__("aid.po_store", fromlist=["x"]).PoStore(tmp_path / "store").versions("253140")[-1].document.lines}
    settings = d.settings.model_copy(update={"standard_charges": True})
    [ask] = result.actions
    actions = standard_charges([ask], result.findings, ctx, settings, {line.line_id: line for line in doc.lines}, po, "EUR", "EUR")
    assert [(a.rule_id, a.route, a.base_rule_id, a.ops, a.reason) for a in actions] == [("R10", "REVIEW", "X01", [], "PO total unknown")]


def test_the_same_charge_of_two_confirmations_is_one_row_and_the_second_case_closes_with_nothing_to_add(tmp_path):
    d, case = made(tmp_path)
    run_case(case, d)
    second = open_upload_case(d.settings.cases_root, [tmp_path / "conf.pdf"], "253140", "confirmation", datetime(2026, 11, 13, 8, 0))
    result = run_case(second, d)
    assert result.status == "closed" and [e.op.kind for e in result.write_entries] == ["attach_document", "set_status"]
    [change] = open_changes(prepared_of(tmp_path))
    assert len(change.ids) == 1 and change.case_ids == [case.case_id]            # see aid/tests/test_charge_twice.py for the rest


def test_a_whole_case_rule_leaves_the_charge_alone(tmp_path):
    d, case = made(tmp_path, first_cases_review=5)           # a new supplier: R11 takes every finding
    result = run_case(case, d)
    assert [a.rule_id for a in result.actions] == ["R11"] and open_changes(prepared_of(tmp_path)) == []


def test_a_try_out_writes_only_what_a_try_out_writes(tmp_path):
    from aid.tryout_mark import tryout_writer
    d, case = made(tmp_path)
    assert callable(tryout_writer)                           # the same prepared writer serves the try-out: the row is prepared, never made
    result = run_case(case, d)
    assert all(entry.status == "prepared" for entry in result.write_entries)


def test_the_request_to_the_approver_names_the_new_line_and_reads_as_before_for_other_changes():
    from aid.execution.ops import WriteOp
    from aid.messaging import render_reapproval
    from aid.routing import CaseContext
    ctx = CaseContext(supplier="S70", po_number="253140", version=1, po_date={}, po_above_authorization=True, supplier_lead_time_days=None,
                      cases_seen_for_supplier=9, document_path="x.pdf", kind="confirmation")
    add = WriteOp(kind="po_line_add", po_number="253140", version=1, new_value="45.00", description="Transportkosten", quantity="1")
    price = WriteOp(kind="po_line_price", po_number="253140", version=1, line_id="1", old_value="12.50", new_value="12.70")
    for language, words in (("nl", "Nieuwe regel op de order: Transportkosten, aantal 1, bedrag 45.00"),
                            ("en", "New line on the order: Transportkosten, quantity 1, amount 45.00")):
        body = render_reapproval([price, add], ctx, SETTINGS.model_copy(update={"language": language})).body
        assert words in body
    only = render_reapproval([price], ctx, SETTINGS).body
    assert "- Prijs van de orderregel, regel 1: oude waarde 12.50, nieuwe waarde 12.70\n" in only


def test_the_charge_is_taken_over_on_the_document_of_the_check_with_the_order_in_hand(tmp_path):
    """The model reports the freight row as an extra line (status "extra") and everything else as confirmed; the document and the pairs are the
    model's, and the rule X01 reads the same lines: the case closes with the prepared line. No model is asked, nothing leaves the PC."""
    import json
    from aid.readers.order_check import order_checker
    from aid.tests.test_check_with_p31_steps import answer_of, line
    from aid.tests.test_order_check import NONE, StandIn, value
    d, case = made(tmp_path)
    freight = line(None, "90 Transportkosten 45,00 16-11-2026", NONE, value("45.00", "45,00"), status="extra")
    freight["description"] = "Transportkosten"
    answer = answer_of("253140", "S70", line("1", "1 KM-3140 Koppeling 3/8 10 st 12,50 16-11-2026", value("10", "10"), value("12.50", "12,50"), code="KM-3140"),
                       freight)
    model = StandIn(json.dumps({"answer": "As asked."}), answer)
    result = run_case(case, d.model_copy(update={"checker": order_checker(model)}))
    assert case.read_step("order_check")["used"] is True and result.error is None
    assert result.status == "closed" and [a.rule_id for a in result.actions] == ["X01", "R01"]
    assert [change.new_value for change in open_changes(prepared_of(tmp_path))] == ["45.00"]
