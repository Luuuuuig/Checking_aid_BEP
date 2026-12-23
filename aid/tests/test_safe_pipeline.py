"""The safe mode through the whole pipeline (run_case with a stand-in model): the wrong answers of aid/tests/safe_set.py stop, the right ones stay
as they are, and the rules S01 to S03 and C03 send a case to the buyer with the reason, per line and per value. Made-up documents only."""
import json

import pytest

from aid.pipeline import run_case
from aid.readers.order_check import order_checker
from aid.sources.upload import open_upload_case
from aid.tests import safe_set
from aid.tests.conftest import SETTINGS, deps
from aid.tests.test_order_check import StandIn
from datetime import datetime

NOW = datetime(2026, 11, 16, 8, 0)
CHANGED_BY_DESIGN = {"P-MU05", "P-MU12", "P-MU13", "P-MU16"}     # the two scans (no text layer), a unit that differs, a unit that is missing


def run(tmp_path, madeup_out, name, path, po_number, form, safe, free="As asked.", settings=None, extra=None):
    """Run one case; returns the case, its result and the model. `extra` is the PDF of an order to file first."""
    folder = tmp_path / name
    d = deps(folder, madeup_out, settings=(settings or SETTINGS).model_copy(update={"safety_mode": safe}))
    if extra is not None:
        d.store.add(extra)
    model = StandIn(json.dumps({"answer": free}), json.dumps(form))
    d = d.model_copy(update={"checker": order_checker(model, safe)})
    case = open_upload_case(d.settings.cases_root, [path], po_number, "confirmation", NOW)
    return case, run_case(case, d), model


def outcome(result) -> dict:
    return {"status": result.status, "actions": [(a.rule_id, a.route) for a in result.actions],
            "writes": [(e.op.kind, e.op.line_id or e.op.article_code, e.previous, e.new) for e in result.write_entries],
            "messages": [(m["rule_id"], m["template"]) for m in result.messages]}


@pytest.fixture(scope="module")
def the_set(tmp_path_factory):
    return safe_set.build(tmp_path_factory.mktemp("own"))


def test_the_whole_set_with_both_modes_stops_the_wrong_answers_and_leaves_the_right_ones(tmp_path, madeup_out, the_set, capsys):
    """The wrong answers: none closes in the safe mode except the three that are out of reach (a model that silently drops an extra line). The right
    answers: each comes out as it does without the mode, except the scans and the two documents whose unit differs or is missing, which the mode sends
    to the buyer; it never closes more. The tally is printed (pytest -s)."""
    closed_off, closed_safe, changed, to_buyer, right_closed = [], [], {}, [], 0
    for n, (name, path, po_number, form, extra) in enumerate(the_set[1]):
        _, plain, _ = run(tmp_path, madeup_out, f"wo{n}", path, po_number, form, False, extra=extra)
        _, safe, _ = run(tmp_path, madeup_out, f"ws{n}", path, po_number, form, True, extra=extra)
        closed_off += [name] if plain.status == "closed" else []
        closed_safe += [name] if safe.status == "closed" else []
    for n, (name, path, po_number, form, extra) in enumerate(the_set[0]):
        _, plain, _ = run(tmp_path, madeup_out, f"p{n}", path, po_number, form, False, extra=extra)
        _, safe, _ = run(tmp_path, madeup_out, f"s{n}", path, po_number, form, True, extra=extra)
        if outcome(plain) != outcome(safe):
            changed[name] = (plain.status, safe.status)
            assert safe.status != "closed" or plain.status == "closed"
        right_closed += plain.status == "closed"
        if plain.status == "closed" and safe.status != "closed":
            to_buyer.append(name)
    with capsys.disabled():
        print(f"\nTALLY wrong answers {len(the_set[1])}: close without the mode {len(closed_off)}, with it {len(closed_safe)} ({sorted(closed_safe)})")
        print(f"TALLY right answers {len(the_set[0])}: close without the mode {right_closed},"
              f" sent to the buyer by the mode {len(to_buyer)} ({to_buyer}); changed otherwise {sorted(set(changed) - set(to_buyer))}")
    assert set(closed_safe) == safe_set.OUT_OF_REACH
    assert set(changed) <= CHANGED_BY_DESIGN, changed
    assert {"P-MU12", "P-MU13"} <= set(changed)


def test_the_unit_that_differs_goes_to_the_supplier_as_the_reading_does(tmp_path, madeup_out):
    form = safe_set.perfect("MU12")
    _, result, _ = run(tmp_path, madeup_out, "u", safe_set.MADEUP / "MU12_conf.pdf", "250112", form, True)
    assert result.status != "closed" and any(f.field == "unit" for f in result.findings.flags)


# --- the rules and their reasons ---

def test_a_value_not_found_comes_as_s01_with_a_reason_per_line_and_per_value(tmp_path, madeup_out):
    form = safe_set.hidden("MU07", "texts")
    case, result, _ = run(tmp_path, madeup_out, "a", safe_set.MADEUP / "MU07_conf.pdf", "250107", form, True)
    s01 = [a for a in result.actions if a.rule_id == "S01"]
    assert result.status == "review" and s01 and all(len(a.finding_ids) == 1 for a in s01)
    step = json.loads((case.root / "steps" / "02_unproven.json").read_text(encoding="utf-8"))
    assert step and {"line_id", "po_line", "item_code", "field", "printed", "why"} <= set(step[0])
    assert all(a.reason.split(":")[0] in {"value not on the row of the confirmation", "row not found on the confirmation"} for a in s01)
    assert case.read_step("order_check")["safety_mode"] is True and "unproven" not in case.read_step("order_check")


def test_with_nothing_unproven_there_is_no_step_file_and_with_the_mode_off_the_record_is_as_before(tmp_path, madeup_out):
    case, result, _ = run(tmp_path, madeup_out, "b", safe_set.MADEUP / "MU01_conf.pdf", "250101", safe_set.perfect("MU01"), True)
    assert result.status == "closed" and not (case.root / "steps" / "02_unproven.json").exists()
    off, _, _ = run(tmp_path, madeup_out, "c", safe_set.MADEUP / "MU07_conf.pdf", "250107", safe_set.hidden("MU07", "texts"), False)
    assert not (off.root / "steps" / "02_unproven.json").exists() and "safety_mode" not in off.read_step("order_check")
    assert "safety_mode" not in json.loads((off.root / "audit.json").read_text(encoding="utf-8"))["settings"]


def test_a_line_the_answer_leaves_out_while_its_code_stands_on_the_page_goes_to_the_buyer_and_the_supplier_is_not_asked(tmp_path, madeup_out):
    form = safe_set.perfect("MU04")
    form["lines"] = form["lines"][:5]
    _, plain, _ = run(tmp_path, madeup_out, "d", safe_set.MADEUP / "MU04_conf.pdf", "250104", form, False)
    _, safe, _ = run(tmp_path, madeup_out, "e", safe_set.MADEUP / "MU04_conf.pdf", "250104", form, True)
    assert plain.messages or plain.status == "waiting"
    assert safe.status == "review" and safe.messages == [] and safe.actions[0].rule_id == "I01"
    right = safe_set.perfect("MU17")
    _, still, _ = run(tmp_path, madeup_out, "f", safe_set.MADEUP / "MU17_conf.pdf", "250117", right, True)
    assert still.status == "waiting" and still.messages                         # a line that is really not on the document is still asked about


def test_an_extra_line_that_stands_nowhere_goes_to_the_buyer_not_to_the_supplier(tmp_path, madeup_out):
    form = safe_set.perfect("MU01")
    form["lines"].append(safe_set.entry(None, "9 ZZ-9 Spookartikel 1 st 5,00", safe_set.value("1", "1"), safe_set.value("5.00", "5,00"),
                                        status="extra", code="ZZ-9"))
    _, plain, _ = run(tmp_path, madeup_out, "g", safe_set.MADEUP / "MU01_conf.pdf", "250101", form, False)
    _, safe, _ = run(tmp_path, madeup_out, "h", safe_set.MADEUP / "MU01_conf.pdf", "250101", form, True)
    assert plain.messages and safe.messages == [] and safe.status == "review" and safe.actions[0].rule_id == "S03"


@pytest.mark.parametrize("printed,case_number,different", [("250102", "250101", True), ("PO 250.101", "250101", False), ("PO250101-1", "250101", False),
                                                           ("Order 250102 (your ref 250101)", "250101", True), (None, "250101", False),
                                                           ("250101", "250101", False), ("", "250101", False)])
def test_another_order_s_document_is_told_by_the_number_as_the_project_recognises_it(printed, case_number, different):
    from aid.safe_mode import other_order
    from aid.settings import Settings
    pattern = Settings.model_fields["po_number_pattern"].default
    assert (other_order(printed, case_number, pattern) is not None) is different


def test_the_document_of_another_order_sends_the_whole_case_to_the_buyer(tmp_path, madeup_out):
    form = safe_set.perfect("MU02")
    _, result, _ = run(tmp_path, madeup_out, "i", safe_set.MADEUP / "MU02_conf.pdf", "250101", form, True)
    assert result.status == "review" and result.actions[0].rule_id == "S02" and result.messages == [] and result.write_entries == []
    assert result.actions[0].reason.startswith("document names another order: 250102")


def test_the_runner_gives_the_setting_to_the_check_as_an_argument(monkeypatch, tmp_path):
    """build_deps passes settings.safety_mode to order_checker, for an AI service chosen on the settings tab; the module has no global for it."""
    import types
    import aid.runner as runner
    seen = []
    monkeypatch.setattr(runner.exploration, "settings_client", lambda *args, **kwargs: types.SimpleNamespace(complete=None))
    monkeypatch.setattr(runner, "llm_reader", lambda client, **kwargs: (lambda path, kind: None))
    monkeypatch.setattr(runner, "llm_lines_reader", lambda client: None)
    monkeypatch.setattr(runner, "scan_text_reader", lambda client: None)
    monkeypatch.setattr(runner, "order_checker", lambda client, safe=False: seen.append(safe) or (lambda path, ordered: None))
    base = SETTINGS.model_copy(update={"reader": "azure_openai", "cases_root": tmp_path / "c", "po_store_root": tmp_path / "s"})
    for safe in (False, True):
        runner.build_deps(base.model_copy(update={"safety_mode": safe}), {})
    assert seen == [False, True]
    from aid.readers import order_check
    assert not hasattr(order_check, "SAFE") and order_check.CHECKS is False
