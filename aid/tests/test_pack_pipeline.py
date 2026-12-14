"""Tests of the pack size in the pipeline (aid/pipeline.py, package P31, Task 6b): with the setting pack_size_conversion on, the comparison reads the
confirmation line in the unit of its purchase order line wherever the pack size converts it, after the matching has paired the lines, and the case
keeps the printed line, its pack size and the converted line (step 05_pack_size.json, the audit); with the setting off nothing changes. The made-up
confirmations in boxes of aid/practice/packs are read by a model that copies what is printed (aid/tests/test_pack_reading.py), their made-up orders in
pieces are filed in the store, and the real text recognition reads the scan of one of them. No test calls an AI service."""
import hashlib
import json
from datetime import datetime

import pytest

from aid.pipeline import read_with_parser, run_case
from aid.practice.make import PACK_CASES, PACKS, PackCase, PackLine, _confirmation_pdf, _po_pdf, expected
from aid.readers.llm_client import LlmResponse
from aid.readers.pdf_text import extract_rows
from aid.readers.supplier_llm import read_supplier_document, reading_request
from aid.runner import llm_lines_reader, llm_reader
from aid.schema import BasisDoubt, DocValue
from aid.sources.upload import open_upload_case
from aid.tests.conftest import SETTINGS, deps
from aid.tests.fakes import FakeDecider
from aid.tests.test_pack_reading import Says, case_named, printed_answer, row_holding, scans  # noqa: F401  (scans is a fixture)
from aid.tests.test_pack_size import reading_of

NOW = datetime(2026, 11, 12, 9, 0)
ON = SETTINGS.model_copy(update={"pack_size_conversion": True})
STEP_FILES = ["01_po_versions.json", "02_read_document.json", "03_version.json", "04_match.json", "05_compare.json", "06_route.json",
              "07_execute.json", "08_result.json"]
PACK_STEP = "05_pack_size.json"


def run_practice(tmp_path, madeup_out, name: str, on: bool = True, asked: bool | None = None, answer: dict | None = None):
    """The practice confirmation `name` run through the pipeline as an upload for its order, which is filed in the store, read by a model that copies
    what is printed (or gives `answer`), asked for the pack size when `asked` (as the reader built from the settings is, when the setting is on); the
    case, its result and the model."""
    case = case_named(name)
    d = deps(tmp_path, madeup_out, settings=ON if on else SETTINGS)
    d.store.add(PACKS / f"po_{case.po_number}.pdf")
    client = Says(answer if answer is not None else printed_answer(case, extract_rows(PACKS / f"{name}.pdf")))
    reader = lambda path, kind: read_supplier_document(path, client, kind, pack_size=on if asked is None else asked)
    c = open_upload_case(d.settings.cases_root, [PACKS / f"{name}.pdf"], case.po_number, "confirmation", NOW)
    return c, run_case(c, d.model_copy(update={"reader": reader})), client


def audit(c) -> dict:
    return json.loads((c.root / "audit.json").read_text(encoding="utf-8"))


def names(c) -> list[str]:
    return sorted(path.name for path in (c.root / "steps").iterdir())


# --- the three cases of the plan ---

def test_a_confirmation_in_boxes_matches_its_order_in_pieces_with_pack_size_conversion_on(tmp_path, madeup_out):
    """p01_column: 4 boxes at 50,00 with "1 BOX = 25 PCS" in a column of its own, against the order of 100 pieces at 2,00. With the setting on, the
    comparison reads the line as 100 pieces at 2,00: the price, the quantity and the unit match, there is no flag and no review item for the unit, the
    price or the quantity, and the case closes by itself as any confirmation that matches its order does. The model was asked for the pack size."""
    c, result, client = run_practice(tmp_path, madeup_out, "p01_column")
    assert result.error is None and (result.findings.flags, result.findings.uncompared, result.review_items) == ([], [], [])
    assert {(m.field, m.value) for m in result.findings.matches if m.field in ("price", "quantity", "unit")} == {
        ("price", "2.00"), ("quantity", "100"), ("unit", "pc")}
    assert result.status == "closed" and [(a.rule_id, a.route) for a in result.actions] == [("R01", "AUTO")]
    assert client.requests == [reading_request(PACKS / "p01_column.pdf", pack_size=True)] and "`pack_size`" in client.requests[0].system
    printed = c.read_step("read_document")["lines"][0]
    assert (printed["quantity"]["value"], printed["unit"]["value"], printed["unit_price"]["value"]) == ("4", "box", "50.00")
    assert printed["pack"]["count"] == "25" and printed["pack"]["text"] == "1 BOX = 25 PCS" and printed["pack"]["doubt"] is None


def test_the_same_confirmation_goes_to_the_buyer_with_the_setting_off(tmp_path, madeup_out):
    """The same confirmation, with the setting off: nothing is asked for and nothing is converted, as today. The comparison finds the unit different
    (a question to the supplier about the quantity or the unit, R06) and cannot compare the price and the quantity ("unknown unit conversion"), and
    each of those is a review item for the buyer. The case has the steps it always had, and its reading holds no pack size."""
    c, result, client = run_practice(tmp_path, madeup_out, "p01_column", on=False)
    assert sorted((flag.field, flag.detail) for flag in result.findings.flags) == [("unit", "different")]
    assert sorted((item.field, item.reason) for item in result.findings.uncompared) == [("price", "unknown unit conversion"),
                                                                                       ("quantity", "unknown unit conversion")]
    assert [(a.rule_id, a.route) for a in result.actions] == [("R06", "ASK"), ("R09", "REVIEW")]
    assert result.status == "review" and sorted(item.field for item in result.review_items) == ["price", "quantity"]
    assert names(c) == STEP_FILES and '"pack"' not in json.dumps(c.read_step("read_document"))
    assert client.requests[0] == reading_request(PACKS / "p01_column.pdf") and "pack_size" not in json.dumps(client.requests[0].schema)


def test_a_converted_price_that_differs_is_a_flag_with_both_prices(tmp_path, madeup_out):
    """p09_differs: 52,50 a box of 25 is 2,10 a piece, against the order's 2,00. The comparison flags the price as different: the order's value is
    2,00 per piece, the confirmation's is 2,10 per piece, and that value keeps the text and the source of the price as printed, "52,50" per box, with
    the origin "pack", so that both prices are there to be shown. The quantity and the unit match; the case goes to the buyer."""
    c, result, _ = run_practice(tmp_path, madeup_out, "p09_differs")
    [flag] = result.findings.flags
    assert (flag.field, flag.detail, flag.po_line_ids, flag.doc_line_ids) == ("price", "different", ["1"], ["1"])
    assert (flag.po_value.value, flag.doc_value.value, flag.doc_value.text, flag.doc_value.origin) == ("2.00", "2.10", "52,50", "pack")
    assert flag.doc_value.source.line == 8 and "52,50" in flag.doc_value.source.text
    assert {(m.field, m.value) for m in result.findings.matches if m.field in ("quantity", "unit")} == {("quantity", "100"), ("unit", "pc")}
    assert result.findings.uncompared == [] and (c.root / "steps" / PACK_STEP).is_file()
    assert [(a.rule_id, a.route, a.reason) for a in result.actions] == [("R05", "REVIEW", "price above threshold")]
    assert result.status == "review" and [(item.field, item.reason) for item in result.review_items] == [("price", "price above threshold")]


# --- every practice file ---

def line_as_compared(c, line_id: str) -> dict:
    """The line as the comparison read it, from the case's records: the converted line of step 05_pack_size when the line was converted, else the line
    as step 02 holds it."""
    converted = {item["line_id"]: item["converted"] for item in (c.read_step("pack_size")["converted"] if (c.root / "steps" / PACK_STEP).exists() else [])}
    return converted.get(line_id) or next(line for line in c.read_step("read_document")["lines"] if line["line_id"] == line_id)


@pytest.mark.parametrize("case", PACK_CASES, ids=lambda case: case.name)
def test_every_practice_confirmation_ends_as_its_expected_rows_say(tmp_path, madeup_out, case):
    """Each practice confirmation of aid/practice/packs, run with the setting on against its order, ends as its rows in expected.csv say: the line as
    the comparison reads it has the item code, the quantity, the unit and the price of its row (converted to the order's unit where it converts), and
    the line goes to the buyer, with a review item for it, exactly where the row says so; a case none of whose lines goes to the buyer closes."""
    c, result, _ = run_practice(tmp_path, madeup_out, case.name)
    wanted = [row for row in expected(PACKS) if row["file"] == f"{case.name}.pdf"]
    assert result.error is None
    for number, row in enumerate(wanted, 1):
        compared = line_as_compared(c, str(number))
        assert (compared["item_code"]["value"], compared["quantity"]["value"], compared["unit"]["value"], compared["unit_price"]["value"],
                compared["delivery_date"]["value"]) == (row["item_code"], row["quantity"], row["unit"], row["price"], row["date"]), (case.name, number)
        findings = result.findings
        noted = [item for item in [*findings.flags, *findings.uncompared] if str(number) in item.doc_line_ids]
        assert bool(noted) == (row["to_buyer"] == "yes"), (case.name, number, noted)
    assert result.status == ("review" if any(row["to_buyer"] == "yes" for row in wanted) else "closed"), (case.name, result.status)
    assert (c.root / "steps" / PACK_STEP).exists() == (case.name not in ("p04_none",)), case.name


def test_a_cart_is_compared_as_it_always_was_with_the_setting_on(tmp_path, madeup_out):
    """A cart page has no pack size and is not settled: with the setting on a cart is read, compared and routed as with it off, and its case has no
    step for the pack size."""
    results, cases = [], []
    for folder, settings in (("on", ON), ("off", SETTINGS)):
        d = deps(tmp_path / folder, madeup_out, settings=settings)
        c = open_upload_case(d.settings.cases_root, [madeup_out / "CART01.html"], "250103", "cart", NOW)
        results.append(run_case(c, d))
        cases.append(c)
    assert results[0].model_dump() == results[1].model_dump() and results[0].error is None and results[0].findings is not None
    assert names(cases[0]) == names(cases[1]) and PACK_STEP not in names(cases[0])


# --- what the case keeps ---

def test_the_case_keeps_the_printed_line_and_the_pack_size_beside_the_converted_line(tmp_path, madeup_out):
    """Step 05_pack_size.json, written only when it has something to say, holds for each line converted its id and its order line's, the precision, the
    line as printed with its pack size (the line of step 02) and the line as the comparison read it, whose quantity, unit and price are converted and keep
    the text of the value as printed: the page can say "4 doos x 25 = 100 st" from it. The audit record holds the step."""
    c, result, _ = run_practice(tmp_path, madeup_out, "p01_column")
    record = c.read_step("pack_size")
    [done] = record["converted"]
    assert (record["version"], record["left"]) == (1, []) and names(c) == sorted([*STEP_FILES, PACK_STEP])
    assert (done["line_id"], done["po_line_id"], done["places"]) == ("1", "1", 2)
    assert done["printed"] == c.read_step("read_document")["lines"][0] and done["printed"]["pack"]["text"] == "1 BOX = 25 PCS"
    converted = done["converted"]
    assert [(converted[name]["value"], converted[name]["text"], converted[name]["origin"]) for name in ("quantity", "unit", "unit_price")] == [
        ("100", "4", "pack"), ("pc", "box", "pack"), ("2.00", "50,00", "pack")]
    assert converted["pack"] == done["printed"]["pack"] and converted["item_code"] == done["printed"]["item_code"]
    assert [step["name"] for step in audit(c)["steps"]][3:6] == ["match", "pack_size", "compare"] and audit(c)["steps"][4]["payload"] == record
    assert result.findings == type(result.findings).model_validate(c.read_step("compare"))


@pytest.mark.parametrize(("name", "reason", "uncompared"), [("p05_two_sizes", "in doubt", 3), ("p06_half_box", "no whole number of pieces", 2),
                                                           ("p07_not_exact", "not an exact price per piece", 2), ("p08_amount", "in doubt", 2)])
def test_a_line_with_a_pack_size_that_does_not_convert_is_kept_with_its_reason(tmp_path, madeup_out, name, reason, uncompared):
    """A line whose pack size is in doubt (two sizes for one article, an amount that disagrees), whose quantity is no whole number of pieces or whose
    price does not divide exactly stays as printed, and the case's record says why in words, with its pack size; it goes to the buyer as it does today
    (the price of each line and the quantity of the pair are left uncompared, "unknown unit conversion", the two lines of one article being one split
    pair)."""
    c, result, _ = run_practice(tmp_path, madeup_out, name)
    record = c.read_step("pack_size")
    assert record["converted"] == [] and len(record["left"]) == len(case_named(name).lines)
    assert all(reason in item["reason"] and item["pack"]["count"] for item in record["left"]), record["left"]
    assert result.status == "review" and sorted(item.reason for item in result.findings.uncompared) == ["unknown unit conversion"] * uncompared


def test_without_a_printed_pack_size_nothing_converts_and_one_the_model_made_up_changes_nothing(tmp_path, madeup_out):
    """p04_none prints no pack size: the line goes to the buyer as today, the case has no step for the pack size, and the audit no such step. A model
    that gives a pack size all the same (1 BOX = 25 PCS, which the document does not print) changes nothing about the comparison: the pack size is not
    proven where it is said to stand, so it is in doubt, the line is not converted and goes to the buyer as it did, and the record says why."""
    c, result, _ = run_practice(tmp_path, madeup_out, "p04_none")
    assert names(c) == STEP_FILES and "pack_size" not in [step["name"] for step in audit(c)["steps"]]
    assert sorted(item.reason for item in result.findings.uncompared) == ["unknown unit conversion", "unknown unit conversion"]
    assert result.status == "review"
    rows = extract_rows(PACKS / "p04_none.pdf")
    made_up = printed_answer(case_named("p04_none"), rows, {1: ("1 BOX = 25 PCS", row_holding(rows, "KM-3104"))})
    c, again, _ = run_practice(tmp_path / "made up", madeup_out, "p04_none", answer=made_up)
    record = c.read_step("pack_size")
    assert record["converted"] == [] and "in doubt" in record["left"][0]["reason"] and "does not stand" in record["left"][0]["reason"]
    assert again.status == "review" and again.findings == result.findings


def test_a_run_again_with_the_setting_off_removes_the_step_of_the_conversion(tmp_path, madeup_out):
    """The step file an earlier run left is removed when the run writes none, as the other optional steps are: a run of the same case with the setting
    off compares the line as printed and leaves no step file of a conversion."""
    c, result, _ = run_practice(tmp_path, madeup_out, "p01_column")
    assert (c.root / "steps" / PACK_STEP).is_file() and result.status == "closed"
    d = deps(tmp_path, madeup_out).model_copy(update={"reader": lambda path, kind: read_supplier_document(path, Says(printed_answer(
        case_named("p01_column"), extract_rows(PACKS / "p01_column.pdf"))), kind)})
    again = run_case(c, d, rerun=True)
    assert not (c.root / "steps" / PACK_STEP).exists() and again.status == "review"


def test_the_setting_decides_and_not_the_reader(tmp_path, madeup_out):
    """The pipeline converts when its setting is on and not otherwise, whatever the reader was asked: with the setting off, a reader that was asked for
    the pack size anyway gives the pack size to the record, but nothing is converted and no step is written; with it on, a reader that was not asked
    reads no pack size from the model, and the pipeline settles the row's own: the line converts from the row the pack size is printed on."""
    c, result, _ = run_practice(tmp_path, madeup_out, "p01_column", on=False, asked=True)
    assert c.read_step("read_document")["lines"][0]["pack"]["count"] == "25" and names(c) == STEP_FILES and result.status == "review"
    c, result, client = run_practice(tmp_path / "second", madeup_out, "p01_column", on=True, asked=False)
    assert "pack_size" not in json.dumps(client.requests[0].schema) and result.status == "closed"
    assert c.read_step("pack_size")["converted"][0]["printed"]["pack"]["source"]["line"] == 8


def test_the_pipeline_settles_the_reading_of_any_other_reader(tmp_path, madeup_out):
    """A confirmation read by the parser or by a layout template states no pack size of its own, and one read by a model that was not asked for it
    states none either: with the setting on, the pipeline settles its pack sizes from the text rows of the PDF, as it settles the price basis of a
    reading that is not the model's, and the line converts from the row it is printed on."""
    case = case_named("p01_column")
    doc, _ = reading_of(case)
    for reader_name in ("parser:test", "llm:test:v2"):
        d = deps(tmp_path / reader_name.partition(":")[0], madeup_out, settings=ON)
        d.store.add(PACKS / f"po_{case.po_number}.pdf")
        reader = lambda path, kind, name=reader_name: doc.model_copy(update={"reader": name, "currency": DocValue(value="EUR", text="EUR")})
        c = open_upload_case(d.settings.cases_root, [PACKS / "p01_column.pdf"], case.po_number, "confirmation", NOW)
        result = run_case(c, d.model_copy(update={"reader": reader}))
        assert c.read_step("pack_size")["converted"][0]["converted"]["quantity"]["value"] == "100", reader_name
        assert {(m.field, m.value) for m in result.findings.matches if m.field in ("price", "quantity", "unit")} == {
            ("price", "2.00"), ("quantity", "100"), ("unit", "pc")}, reader_name


def test_the_audit_names_the_instructions_the_reader_was_given(tmp_path, madeup_out):
    """The audit record keeps the hash of the system prompt of the reading: with the setting on it is the prompt that asks for the pack size, as the
    reader sent it; with it off, the plain one."""
    for on in (True, False):
        c, _, _ = run_practice(tmp_path / str(on), madeup_out, "p01_column", on=on)
        [reader] = [model for model in audit(c)["model"] if model["role"] == "reader"]
        system = reading_request(PACKS / "p01_column.pdf", pack_size=on).system
        assert reader["system_prompt_sha256"] == hashlib.sha256(system.encode("utf-8")).hexdigest(), on
        assert ("`pack_size`" in system) is on


# --- a scan ---

def scan_case(tmp_path, madeup_out, scans, answer_for, asked: bool = True):
    """The case of the scan of the practice confirmation with the pack size in a column, with its searchable copy first, then its original and the
    record of the copy, run with the setting on by a model that gives `answer_for(rows)` and, when `asked`, is asked for the pack size; the case, its
    result and the model."""
    original, copy, _ = scans("p01_column")
    case = case_named("p01_column")
    d = deps(tmp_path, madeup_out, settings=ON)
    d.store.add(PACKS / f"po_{case.po_number}.pdf")
    client = Says(answer_for(extract_rows(copy)))
    reader = lambda path, kind: read_supplier_document(path, client, kind, pack_size=asked)
    c = open_upload_case(d.settings.cases_root, [copy, original, copy.with_suffix(".ocr.json")], case.po_number, "confirmation", NOW)
    return c, run_case(c, d.model_copy(update={"reader": reader})), client


def test_a_scan_converts_when_the_model_and_text_recognition_agree_on_its_pack_size(tmp_path, madeup_out, scans):
    """The scan of the confirmation in boxes, read through its searchable copy: the model gave the pack size it read from the picture, text recognition
    read the same on the one line, so the pack size is proven and the line is compared in pieces: the case closes as the text confirmation does."""
    c, result, client = scan_case(tmp_path, madeup_out, scans, lambda rows: printed_answer(case_named("p01_column"), rows))
    assert client.requests[0].pdf is not None and "This document is a scan" in client.requests[0].system
    assert result.error is None and (result.findings.flags, result.findings.uncompared, result.review_items) == ([], [], [])
    assert result.status == "closed" and c.read_step("pack_size")["converted"][0]["converted"]["quantity"]["value"] == "100"


def test_a_scan_goes_to_the_buyer_when_the_pack_text_is_not_on_the_line_text_recognition_read(tmp_path, madeup_out, scans):
    """The model read 20 pieces to the box where the picture, and text recognition, say 25: the pack size is in doubt (the case's record says why) and
    does not convert, so the price and the quantity go to the buyer in boxes, as they would for a document that prints no pack size. The same when the
    model gives no pack size and only text recognition read it."""
    case = case_named("p01_column")
    wrong = lambda rows: printed_answer(case, rows, {1: ("1 BOX = 20 PCS", row_holding(rows, "KM-3101"))})
    missing = lambda rows: printed_answer(case, rows, {1: (None, None)})
    for number, (answer, why) in enumerate(((wrong, "not proven"), (missing, "text recognition"))):
        c, result, _ = scan_case(tmp_path / str(number), madeup_out, scans, answer)
        record = c.read_step("pack_size")
        assert record["converted"] == [] and why in record["left"][0]["reason"] and result.status == "review"
        assert sorted(item.reason for item in result.findings.uncompared) == ["unknown unit conversion", "unknown unit conversion"]


# --- the settings ---

@pytest.mark.parametrize("on", [True, False])
def test_the_reader_of_the_runner_asks_for_the_pack_size_exactly_when_the_setting_is_on(tmp_path, madeup_out, on):
    """build_deps makes the reader of reader "llm" from the settings: with pack_size_conversion on the message that goes to the service holds the field
    pack_size in its schema and the paragraph that asks for it, with it off the message is the one it always was. The service is a made-up one."""
    from aid.runner import build_deps
    from aid.tests.fakes import copilot_session, sent_text
    from aid.tests.helpers import answer_from_spec
    from aid.tests.test_runner import copilot_account, settings_file
    from aid.tests.fakes import CLIENT_ID, TENANT_ID
    (tmp_path / "settings").mkdir()
    settings, _ = settings_file(tmp_path / "settings", reader="llm", ms_tenant_id=TENANT_ID, ms_client_id=CLIENT_ID, pack_size_conversion=on)
    assert settings.pack_size_conversion is on
    session = copilot_session(answer_from_spec("MU01"))
    reader = build_deps(settings, {}, account=copilot_account(tmp_path), session=session).reader
    doc, _ = reader(madeup_out / "MU01_conf.pdf", "confirmation")
    asked = sent_text(session.calls[-1])
    assert ("pack_size" in asked) is on and ("`pack_size`" in asked) is on and len(doc.lines) == 3
    assert (doc.lines[0].pack is None)


def test_a_scan_read_by_a_reader_that_was_not_asked_for_the_pack_size_is_never_converted_from_its_rows(tmp_path, madeup_out, scans):
    """A reader that was not asked (the setting is on, the reader was built another way) gives a scan no pack size, and the pipeline's own settlement
    finds the size on the line text recognition read: the only reading of it, so it is in doubt and the line goes to the buyer, as for a model that
    left it out. The rows of a text PDF, which are exact, convert in the same circumstances (test_the_setting_decides_and_not_the_reader)."""
    c, result, client = scan_case(tmp_path, madeup_out, scans, lambda rows: printed_answer(case_named("p01_column"), rows), asked=False)
    assert "pack_size" not in json.dumps(client.requests[0].schema) and result.status == "review"
    [left] = c.read_step("pack_size")["left"]
    assert "text recognition" in left["reason"] and left["pack"]["count"] == "25" and c.read_step("pack_size")["converted"] == []


# --- the lines a reading left out, asked once more (part 12e of P31), with the pack size ---

TWO_BOXES = PackCase("two_boxes", "253111", "S41", (PackLine("KM-3111", "Bout M6", "100", "2.00", "4", "box", "50,00", "1 BOX = 25 PCS"),
                                                    PackLine("KM-3112", "Moer M6", "100", "1.50", "5", "box", "30,00", "1 BOX = 20 PCS")))


class InTurn:
    """A model client that gives its answers in turn, and keeps the requests; it calls no model."""
    name = "in-turn"

    def __init__(self, *answers: dict):
        self.answers, self.requests = [json.dumps(answer) for answer in answers], []

    def complete(self, request):
        self.requests.append(request)
        return LlmResponse(text=self.answers.pop(0), model="in-turn", input_tokens=1, output_tokens=1, seconds=0.0, request_id=f"r{len(self.requests)}")


def run_two_boxes(tmp_path, madeup_out, on: bool):
    """The confirmation of TWO_BOXES (two articles in boxes, against an order in pieces) run through the pipeline with reread_missing_lines on and
    pack_size_conversion as `on` says, read by the readers the runner builds (llm_reader and llm_lines_reader) over a model that leaves line 2 out of
    its first reading and of its second, and gives it when the lines are asked for: the client, the case and its result."""
    folder = tmp_path / "files"
    folder.mkdir()
    conf, order = folder / "two_boxes.pdf", folder / "po_253111.pdf"
    conf.write_bytes(_confirmation_pdf(TWO_BOXES))
    order.write_bytes(_po_pdf(TWO_BOXES))
    whole = printed_answer(TWO_BOXES, extract_rows(conf))
    if not on:                                   # a model that was not asked for the pack size does not give it
        whole = {**whole, "lines": [{key: value for key, value in line.items() if key != "pack_size"} for line in whole["lines"]]}
    first, rest = {**whole, "lines": whole["lines"][:1]}, {**whole, "lines": whole["lines"][1:]}
    client = InTurn(first, first, rest)
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"pack_size_conversion": on, "reread_missing_lines": True}))
    d.store.add(order)
    d = d.model_copy(update={"reader": llm_reader(client, pack_size=on), "lines_reader": llm_lines_reader(client)})
    c = open_upload_case(d.settings.cases_root, [conf], TWO_BOXES.po_number, "confirmation", NOW)
    return client, c, run_case(c, d), conf


def test_a_line_asked_for_once_more_converts_by_its_pack_size_as_a_line_read_at_once(tmp_path, madeup_out):
    """Both settings on. The model leaves KM-3112 out twice and gives it when its code is asked for: the request for it asks for the pack size as the
    reading did, the line comes back with its pack size, and the case goes on as one whose reading was whole: both lines are read in pieces (4 boxes of
    25 and 5 boxes of 20 against 100 pieces each), match their order lines, and the case closes, with step 05_pack_size holding both."""
    client, c, result, conf = run_two_boxes(tmp_path, madeup_out, True)
    assert len(client.requests) == 3 and client.requests[2] == reading_request(conf, pack_size=True, codes=["KM-3112"])
    assert client.requests[0] == client.requests[1] == reading_request(conf, pack_size=True) and "`pack_size`" in client.requests[2].system
    assert c.read_step("completeness")["lines_asked"]["merged"] is True and result.error is None
    assert [line["pack"]["count"] for line in c.read_step("read_document")["lines"]] == ["25", "20"]
    assert (result.status, result.findings.flags, result.findings.uncompared, result.review_items) == ("closed", [], [], [])
    assert [(item["line_id"], item["converted"]["quantity"]["value"]) for item in c.read_step("pack_size")["converted"]] == [("1", "100"), ("2", "100")]


def test_a_line_asked_for_once_more_is_not_asked_for_its_pack_size_while_the_setting_is_off(tmp_path, madeup_out):
    """The same case with pack_size_conversion off: the request for the line is the request it was before the pack size existed, nothing is read in
    pieces, no line has a pack size and the case has no step 05_pack_size."""
    client, c, result, conf = run_two_boxes(tmp_path, madeup_out, False)
    assert len(client.requests) == 3 and client.requests[2] == reading_request(conf, codes=["KM-3112"]) and client.requests[0] == reading_request(conf)
    assert "pack_size" not in json.dumps(client.requests[2].schema) and c.read_step("completeness")["lines_asked"]["merged"] is True
    assert ["pack" in line for line in c.read_step("read_document")["lines"]] == [False, False] and PACK_STEP not in names(c)
    assert result.status == "review"


# --- two order lines confirmed as one line (Task 13 of P31) with the pack size ---

def test_a_combined_line_is_split_as_before_and_the_pack_size_step_has_nothing_to_say_about_it(tmp_path, madeup_out):
    """c01 of the practice set of combined lines (the supplier confirms order lines 1 and 2 as one line of 30, in the order's own unit), run with both
    settings on: the line is split before the matching, each part matches its order line, the case closes, and the comparison of the pack sizes, which
    reads the split document, converts nothing and writes no step 05_pack_size, as with combined_lines alone."""
    from aid.tests.test_pipeline import combined_run
    d, c, result = combined_run(tmp_path, madeup_out, "c01_matches", decider=FakeDecider(None, 0.0), pack_size_conversion=True)
    assert (result.status, result.error, result.review_items) == ("closed", None, []) and result.findings.flags == [] and result.findings.uncompared == []
    assert [(m.po_line_ids, m.doc_line_ids) for m in result.findings.matches if m.field == "line_presence"] == [(["1"], ["1.1"]), (["2"], ["1.2"])]
    assert "04_combined.json" in names(c) and PACK_STEP not in names(c)


def test_a_price_basis_in_doubt_on_a_combined_line_still_finds_its_parts_with_the_pack_size_setting_on(tmp_path, madeup_out):
    """The case of Task 13 in which the split line has its price basis in doubt, with pack_size_conversion on as well: the lines of the document by
    id are those of the split document after the pack sizes were settled, so K01 finds both parts and its record holds the basis of each."""
    from aid.tests.test_pipeline import COMBINED_DIR

    def doubted_basis(path, kind):
        doc = read_with_parser(path, kind)
        [line] = doc.lines
        doubt = DocValue(value="1", text="1", source=line.price_basis.source, uncertain=True, doubt=BasisDoubt(basis="100", by="title", text="Prijs per 100 st"))
        return doc.model_copy(update={"reader": "llm:test:v2", "lines": [line.model_copy(update={"price_basis": doubt})]})

    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"combined_lines": True, "pack_size_conversion": True}))
    d = d.model_copy(update={"reader": doubted_basis})
    d.store.add(COMBINED_DIR / "po_253110.pdf")
    c = open_upload_case(d.settings.cases_root, [COMBINED_DIR / "c01_matches.pdf"], "253110", "confirmation", NOW)
    result = run_case(c, d)
    assert result.error is None and result.status == "review" and result.findings.flags == []
    assert [(a.rule_id, a.route, a.finding_ids) for a in result.actions] == [("K01", "REVIEW", ["U1", "U2"])]
    [decision] = [one for one in audit(c)["decisions"] if one["rule_id"] == "K01"]
    assert sorted(decision["inputs"]["price_basis"]) == ["1.1", "1.2"] and PACK_STEP not in names(c)


# --- the runner hands the pack size on ---

def test_the_runner_hands_what_the_pipeline_adds_on_to_the_reader_of_lines(tmp_path, madeup_out):
    """The reader of lines of a case's run is wrapped by the runner (_carrying of aid/runner.py), so that a failure of the AI service is carried past
    the run. The wrapper hands on the keyword that the pipeline adds to the call while pack_size_conversion is on, and calls the reader exactly as
    before when the pipeline adds none."""
    from aid.runner import _carrying
    seen = []

    def lines_reader(path, kind, answer, codes, **asked):
        seen.append(asked)
        return "merged", "response"

    carried = _carrying(deps(tmp_path, madeup_out).model_copy(update={"lines_reader": lines_reader}), [])
    assert carried.lines_reader("a.pdf", "confirmation", "answer", ["KM-1"]) == ("merged", "response")
    assert carried.lines_reader("a.pdf", "confirmation", "answer", ["KM-1"], pack_size=True) == ("merged", "response")
    assert seen == [{}, {"pack_size": True}]
