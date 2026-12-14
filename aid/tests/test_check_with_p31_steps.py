"""Tests of the check with the order in hand (aid/readers/order_check.py, the reviewer's) beside the steps of package P31 that stand between
the reading and the comparison (aid/pipeline.py), for the case in which the checker gives the Document and the pairs.

When the checker gave them, the model has read the confirmation with the order in hand: it reports each line in the terms of the order line
(its unit, its price basis), converts packs, and divides a line that combines several order lines over them, and the ids of its lines are the
ids its pairs name. The steps of P31 then stand as follows, which these tests hold, each on a practice confirmation of aid/practice and a
checker whose answers are chosen (no model is asked, nothing leaves the PC):

- Task 13's split of a combined line (setting combined_lines) is not made: it would give the line other ids than its pair names, and the
  model has divided the line itself. A step file 04_combined.json that an earlier attempt of the case left is removed.
- the pack size (setting pack_size_conversion) is not settled on the document, as its price basis is not, since the model converted the
  pack and its lines stand in the unit of the order; nothing is converted twice, and the step 05_pack_size is not written.
- the check of a line total (setting proven_by_amounts) runs on the document as it runs on any reading: a line that prints a total and
  that the model gave no price is given the price of its order line when the total proves it, and the case closes.
- the pairs are not paired again in the supplier's own words (pair_own_words, which asks the decider): the model has done that itself.
"""
import json
import shutil
from datetime import datetime

from aid.pipeline import run_case
from aid.readers.order_check import order_checker
from aid.schema import Document
from aid.sources.upload import open_upload_case
from aid.tests.conftest import REPO_ROOT, SETTINGS, deps
from aid.tests.fakes import FakeDecider
from aid.tests.test_order_check import NONE, StandIn, value

NOW = datetime(2026, 11, 16, 8, 0)
PRACTICE = REPO_ROOT / "aid" / "practice"
DAY = value("2026-11-16", "16-11-2026")


def line(po_line, quote, quantity, price, date=DAY, *, pieces=None, code=None, status="confirmed", from_total=False):
    """One entry of the check's answer: the order line it answers, the row of the confirmation it quotes, and what it confirms; `from_total`
    says that the model worked the price out of the line total, which is then the printed text of the price (version 2 of the form)."""
    return {"po_line": po_line, "status": status, "confirmation_text": quote, "page": 1, "item_code": code, "description": None,
            "quantity": quantity, "pieces_per_unit": pieces, "unit_price": price, "discount_pct": None, "printed_price_per": None,
            "price_from_total": from_total, "line_total": NONE, "delivery_date": date, "unsure": False, "note": None}


def answer_of(po_reference, supplier, *lines) -> str:
    """The answer of the form, as the model gives it, for a practice confirmation of the Dutch layout (21-10-2026, EUR, DAP Rotterdam)."""
    return json.dumps({"language": "nl", "po_reference": po_reference, "supplier": supplier, "document_date": value("2026-10-21", "21-10-2026"),
                       "currency": value("EUR", "EUR"), "incoterm": value("DAP Rotterdam", "DAP Rotterdam"), "lines": list(lines)})


def checked_case(tmp_path, madeup_out, folder, name, po_number, answer, **settings):
    """The practice confirmation `name` of `folder` opened as a case against its own practice order, with a checker whose model answers the
    question in a few words and the form with `answer`, and the settings as given: the dependencies, the case (not run) and the model."""
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update=settings))
    d.store.add(PRACTICE / folder / f"po_{po_number}.pdf")
    model = StandIn(json.dumps({"answer": "As asked."}), answer)
    d = d.model_copy(update={"checker": order_checker(model)})
    return d, open_upload_case(d.settings.cases_root, [PRACTICE / folder / name], po_number, "confirmation", NOW), model


def read_document(case) -> Document:
    return Document.model_validate(case.read_step("read_document"))


# c01 prints one line of 30 for the order lines 1 and 2 (10 and 20 of KM-3110 at 12,50): a model that does not divide it gives one entry
UNDIVIDED = answer_of("253110", "S40", line("1", "1 KM-3110 Kogelkraan DN25 30 st 12,50 1 16-11-2026", value("30", "30"), value("12.50", "12,50"),
                                            code="KM-3110"))


def test_a_line_that_the_check_gave_is_not_split_when_combined_lines_is_on(tmp_path, madeup_out):
    """The model gave one entry for the printed line of 30, which is the sum of the order lines 1 and 2, as it may when it does not divide the
    line. Split by combined_lines (the sum of the quantities of two order lines of one article, at one price), the line would be "1.1" and
    "1.2" and the pair that the model gave, whose document line is "1", would name a line that is no more. With the check's pairs in hand the
    line is not split: step 04_combined is not written, and a file of it that an earlier attempt of the case left is removed; the line is
    "1" in the document and in the pair, as the model gave it, and the comparison reads that. The findings and the actions are those of the
    same answer with the setting off: 30 against the 10 of order line 1 is a quantity that differs and order line 2 is unanswered, so that the
    supplier is asked about both (R06 and R07) and the case waits for the answer."""
    d, case, model = checked_case(tmp_path / "on", madeup_out, "combined", "c01_matches.pdf", "253110", UNDIVIDED, combined_lines=True)
    (case.root / "steps" / "04_combined.json").write_text('{"combined": []}', encoding="utf-8")
    result = run_case(case, d)
    assert result.error is None and result.status == "waiting" and len(model.requests) == 2 and case.read_step("order_check")["used"] is True
    assert not (case.root / "steps" / "04_combined.json").exists() and [line.line_id for line in read_document(case).lines] == ["1"]
    assert [(pair["po_line_ids"], pair["doc_line_ids"], pair["basis"]) for pair in case.read_step("match")["pairs"]] == [(["1"], ["1"], "model")]
    assert case.read_step("match")["unmatched_po"] == ["2"] and sorted(flag.field for flag in result.findings.flags) == ["line_presence", "quantity"]
    assert [action.rule_id for action in result.actions] == ["R07", "R06"]
    d, other, _ = checked_case(tmp_path / "off", madeup_out, "combined", "c01_matches.pdf", "253110", UNDIVIDED)
    plain = run_case(other, d)
    assert (result.findings, result.actions) == (plain.findings, plain.actions) and not (other.root / "steps" / "04_combined.json").exists()


def test_the_pack_size_is_not_settled_on_the_document_of_the_check_and_nothing_is_converted_twice(tmp_path, madeup_out):
    """p01 prints "4 box at 50,00" and, in a column of its own, "1 BOX = 25 PCS", against an order of 100 pieces at 2,00. The model reports
    in the terms of the order: 100 pieces at 2,00, with the printed 4 and 50,00. With pack_size_conversion on, the reading of a service that
    reads alone gets the pack size of the line from its row and converts it; the check's document is not given a pack size (its lines are
    in the unit of the order already): no line has one, no step 05_pack_size is written, the quantity and the price are the model's, and
    the case closes, as the same confirmation does when the pack size converts it."""
    answer = answer_of("253101", "S31", line("1", "1 KM-3101 Bout M8 x 30 4 box 50,00 1 BOX = 25 PCS 16-11-2026", value("100", "4"), value("2.00", "50,00"),
                                            pieces="25", code="KM-3101"))
    d, case, model = checked_case(tmp_path, madeup_out, "packs", "p01_column.pdf", "253101", answer, pack_size_conversion=True)
    result = run_case(case, d)
    assert result.error is None and result.status == "closed" and result.review_items == []
    assert case.read_step("order_check")["used"] is True and len(model.requests) == 2
    [first] = read_document(case).lines
    assert first.pack is None and (first.quantity.value, first.quantity.text, first.unit.value, first.unit_price.value) == ("100", "4", "pc", "2.00")
    assert not (case.root / "steps" / "05_pack_size.json").exists() and result.findings.flags == [] and result.findings.uncompared == []


def test_a_total_is_still_proven_on_the_document_of_the_check_when_the_model_gave_no_price(tmp_path, madeup_out):
    """a01 prints a total and no unit price: "1 KM-3120 Kogelkraan DN25 6 st 167,40", against an order of 6 at 27,90. A model that gives the
    line no price leaves it as "total only" for the comparison, as a reading does. With proven_by_amounts on, the step of aid/pipeline.py
    that stands before the comparison for any document looks at the check's document as it looks at a reading: 6 times 27,90 is the printed
    167,40 to the cent, the line is given the order's price, and the case closes; step 05_amounts records it. With the setting off the line
    is left to the buyer."""
    rows = ["1 KM-3120 Kogelkraan DN25 6 st 167,40 16-11-2026", "2 KM-3121 Sluitring M8 500 st 22,50 16-11-2026"]
    answer = answer_of("253120", "S50", line("1", rows[0], value("6", "6"), NONE, code="KM-3120"),
                       line("2", rows[1], value("500", "500"), value("4.50", "22,50"), code="KM-3121", from_total=True))
    d, case, model = checked_case(tmp_path / "on", madeup_out, "amounts", "a01_total_equals.pdf", "253120", answer, proven_by_amounts=True)
    result = run_case(case, d)
    assert result.error is None and result.status == "closed" and result.review_items == []
    assert [(total["line_id"], total["po_line_id"]) for total in case.read_step("amounts")["totals"]] == [("1", "1")]
    first, second = read_document(case).lines
    assert first.unit_price.value is None and second.unit_price.value == "4.50"
    d, case, model = checked_case(tmp_path / "off", madeup_out, "amounts", "a01_total_equals.pdf", "253120", answer)
    result = run_case(case, d)
    assert result.status == "review" and [(left.field, left.reason) for left in result.findings.uncompared] == [("price", "total only")]
    assert not (case.root / "steps" / "05_amounts.json").exists()


def test_the_pairs_of_the_check_are_not_paired_again_in_the_supplier_s_own_words(tmp_path, madeup_out):
    """t01 prints a freight row, "90 Transportkosten 45,00", that the order holds as its free-text line (INK, quantity 1). The model gave the
    row as an extra line and left order line 2 unanswered. For a reading the pipeline asks the decider whether an extra row answers an
    unanswered free-text line (pair_own_words, aid/own_words.py); in the check it is the model that pairs in the supplier's own words, so with
    its pairs in hand the decider is never asked, and the pairs stay as the model gave them: order line 2 unanswered, the row an extra line."""
    rows = ["1 KM-3127 Koppeling 3/8 10 st 12,50 16-11-2026", "90 Transportkosten 45,00 16-11-2026"]
    answer = answer_of("253124", "S54", line("1", rows[0], value("10", "10"), value("12.50", "12,50"), code="KM-3127"),
                       line(None, rows[1], NONE, value("45.00", "45,00"), status="extra"))
    decider = FakeDecider("2", 0.95)
    d, case, model = checked_case(tmp_path, madeup_out, "amounts", "t01_transport_of_one.pdf", "253124", answer)
    result = run_case(case, d.model_copy(update={"decider": decider}))
    assert result.error is None and case.read_step("order_check")["used"] is True and decider.decisions == []
    match = case.read_step("match")
    assert [(pair["po_line_ids"], pair["doc_line_ids"], pair["basis"]) for pair in match["pairs"]] == [(["1"], ["1"], "model")]
    assert (match["unmatched_po"], match["extra_doc"]) == (["2"], ["2"])


# --- the record of the text recognition beside the file, read by the check only with scan_reading on (second reading of P31, finding 2) ---


TOTAL_ANSWER = answer_of("253120", "S41", line("1", "1 KM-3120 Kogelkraan DN32 10 st 12,50 1 16-11-2026", value("10", "10"), value("12.50", "12,50"),
                                                code="KM-3120"))


def case_with_sidecar(tmp_path, madeup_out, sidecar: str, **settings):
    """The practice confirmation a01_total_equals.pdf copied to a folder of its own with a record of text recognition beside it that holds
    `sidecar` (the reviewer's probe_ocr_off.py), opened as a case with a checker whose model answers the question and the form (the
    answers are those of any reading: the tests look at whether the checker was asked and at what the case does)."""
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update=settings))
    d.store.add(PRACTICE / "amounts" / "po_253120.pdf")
    model = StandIn(json.dumps({"answer": "As asked."}), TOTAL_ANSWER)
    d = d.model_copy(update={"checker": order_checker(model)})
    work = tmp_path / "in"
    work.mkdir()
    shutil.copy(PRACTICE / "amounts" / "a01_total_equals.pdf", work / "a01.pdf")
    (work / "a01.ocr.json").write_text(sidecar, encoding="utf-8")
    return d, open_upload_case(d.settings.cases_root, [work / "a01.pdf"], "253120", "confirmation", NOW), model


def test_with_scan_reading_off_the_check_never_reads_a_record_beside_the_file(tmp_path, madeup_out):
    """With scan_reading off a record of text recognition beside a PDF means nothing: a PDF with a `<name>.ocr.json` next to it, whatever
    that file holds (here one that cannot be read), is checked with the order in hand as any PDF is, as before package P31 (the reviewer's
    probe_ocr_off.py: at the first build of the package the case failed and the checker was asked 0 times). The checker is asked
    (the question and the form), the step 02_order_check says it was used, and the case does not fail on the record."""
    d, case, model = case_with_sidecar(tmp_path, madeup_out, "{}", scan_reading=False)
    result = run_case(case, d)
    assert result.error is None and result.status != "failed" and len(model.requests) == 2
    assert case.read_step("order_check")["used"] is True


def test_with_scan_reading_on_a_record_that_cannot_be_read_is_a_copy_the_check_leaves_to_the_reader(tmp_path, madeup_out):
    """With scan_reading on a record that cannot be read marks a copy whose record is unreadable (ruling of the second reading of P31):
    the order check is left out for it, as for any searchable copy of a scan, since a model's reading of it could not be proven against
    the record that it must be proven against; the checker is not asked, no step 02_order_check stands, and the check itself does not
    fail the case. What becomes of the copy is the reader's and the nets' own matter (they read the record again and a copy whose
    record cannot be read is a case the aid could not finish, listed for the buyer as every failed case is), as before this fix."""
    d, case, model = case_with_sidecar(tmp_path, madeup_out, "{}", scan_reading=True)
    result = run_case(case, d)
    assert model.requests == [] and not (case.root / "steps" / "02_order_check.json").exists()
    assert result.status == "failed" and "OcrRecord" in result.error     # said by the nets, which read the record, not by the check
    assert (case.root / "steps" / "02_read_document.json").is_file()      # the reader read the file first: the check did not pre-empt it
