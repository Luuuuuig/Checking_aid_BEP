"""Tests of the check with the order in hand (aid/readers/order_check.py and its place in aid/pipeline.py): the model first answers
one free question, then puts its own answer into a form, and the aid's rules work on that. Made-up data only; the model is a
stand-in that returns chosen answers, and nothing leaves the PC."""
import json

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from aid.comparison import compare
from aid.pipeline import ORDER_CHECK_STEP, run_case
from aid.readers import order_check
from aid.readers.llm_client import LlmResponse, ReaderError
from aid.readers.order_check import (FREE_SCHEMA, QUESTION, Check, check_confirmation, check_document, check_schema, form_request,
                                     order_checker, question_request)
from aid.readers.pdf_text import extract_lines
from aid.readers.price_basis import fill_po_basis
from aid.readers.supplier_llm import read_supplier_document
from aid.sources.upload import open_upload_case
from aid.tests.conftest import deps
from aid.tests.fakes import line, po

DAY = "2027-02-03"
ROWS = ["Nordholt Tools BV", "Order acknowledgement for PO 990001", "Ack. date: 25 Jan 2027 Delivery terms: EXW Roosendaal Prices in EUR",
        "No. Your ref Our ref Description Qty UOM Price Disc % Net Delivery",
        "1 KM-7001 NT-58019 HSS twist drill 4 mm 40 pcs 6.7600 50 135.20 3 Feb 2027",
        "2 KM-7002 NT-74088 Carbide end mill 12 mm 4 pcs 72.8700 291.48 3 Feb 2027",
        "3 KM-7003 NT-45582 Hex bolt M8 5 BOX 12.00 60.00 wk 5-2027 1 BOX = 10 PCS",
        "4 KM-7004 NT-40846 Washer M8 1000 pcs 25.99 per 100 259.90 03.02.-05.02.2027",
        "5 NT-90001 On-site installation and commissioning 1 pcs 250.00 250.00 3 Feb 2027",
        "6 KM-7006 NT-11111 Cable tie 200 mm 50 pcs 0.50 25.00 3 Feb 2027",
        "9 Freight 35.00"]


def order():
    """The made-up purchase order: four articles, a free-text line (INK), and two lines of one article that the supplier combines."""
    return po([line("KM-7001", "40", "3.38", desc="Spiraalboor HSS 4 mm", date=DAY, unit="pc", basis="1"),
               line("KM-7002", "4", "72.87", desc="Frees HM 12 mm", date=DAY, unit="pc", basis="1"),
               line("KM-7003", "50", "1.20", desc="Zeskantbout M8", date=DAY, unit="pc", basis="1"),
               line("KM-7004", "1000", "25.99", desc="Ring M8", date=DAY, unit="pc", basis="100"),
               line("INK", "1", "250.00", desc="Montage en inbedrijfstelling op locatie", date=DAY, unit="pc", basis="1"),
               line("KM-7006", "20", "0.50", desc="Kabelbinder 200 mm", date=DAY, unit="pc", basis="1"),
               line("KM-7006", "30", "0.50", desc="Kabelbinder 200 mm", date=DAY, unit="pc", basis="1")], currency="EUR", incoterm="EXW Roosendaal")


def confirmation_pdf(folder, rows=ROWS):
    path = folder / "confirmation.pdf"
    canvas = Canvas(str(path), pagesize=A4)
    canvas.setFont("Helvetica", 8)
    for number, text in enumerate(rows):
        canvas.drawString(40, 790 - 14 * number, text)
    canvas.save()
    return path


def value(value, printed):
    return {"value": value, "printed": printed}


NONE = value(None, None)


def entry(po_line, row, quantity=NONE, price=NONE, date=NONE, *, status="confirmed", total=NONE, discount=None, per=None, pieces=None,
          from_total=False, unsure=False, code=None, note=None):
    return {"po_line": po_line, "status": status, "confirmation_text": ROWS[row] if row is not None else None, "page": 1 if row is not None else None,
            "item_code": code, "description": None, "quantity": quantity, "pieces_per_unit": pieces, "unit_price": price,
            "discount_pct": discount, "printed_price_per": per, "price_from_total": from_total, "line_total": total,
            "delivery_date": date, "unsure": unsure, "note": note}


def whole_check(*changes):
    """The answer of the form for the confirmation of ROWS, as a model gives it that checked well; `changes` replace entries by
    their place."""
    feb = value(DAY, "3 Feb 2027")
    lines = [entry("1", 4, value("40", "40"), value("3.38", "6.7600"), feb, total=value("135.20", "135.20"), discount="50", code="KM-7001"),
             entry("2", 5, value("4", "4"), value("72.87", "72.8700"), feb, total=value("291.48", "291.48"), code="KM-7002"),
             entry("3", 6, value("50", "5"), value("1.20", "12.00"), value("2027-W05", "wk 5-2027"), total=value("60.00", "60.00"), pieces="10",
                   code="KM-7003", note="5 boxes of 10 pieces"),
             entry("4", 7, value("1000", "1000"), value("25.99", "25.99"), value("2027-02-03/2027-02-05", "03.02.-05.02.2027"),
                   total=value("259.90", "259.90"), per="100", code="KM-7004"),
             entry("5", 8, value("1", "1"), value("250.00", "250.00"), feb, total=value("250.00", "250.00"), note="paired by meaning"),
             entry("6", 9, value("20", "50"), value("0.50", "0.50"), feb, code="KM-7006", note="one line for two order lines"),
             entry("7", 9, value("30", "50"), value("0.50", "0.50"), feb, code="KM-7006", note="one line for two order lines"),
             entry(None, 10, price=value("35.00", "35.00"), status="extra", note="a freight charge that the order does not hold")]
    for place, changed in changes:
        lines[place] = changed
    return {"language": "en", "po_reference": "990001", "supplier": "Nordholt Tools BV", "document_date": value("2027-01-25", "25 Jan 2027"),
            "currency": value("EUR", "EUR"), "incoterm": value("EXW Roosendaal", "EXW Roosendaal"), "lines": lines}


@pytest.fixture
def checks_on(monkeypatch):
    """The checks of the module, which are switched off in it (CHECKS), on for the tests that are about them."""
    monkeypatch.setattr(order_check, "CHECKS", True)


def checked(tmp_path, answer, rows=ROWS):
    """The Document, the pairs and the findings of an answer of the form, for the made-up order."""
    path = confirmation_pdf(tmp_path, rows)
    ordered = order()
    doc, match = check_document(Check.model_validate(answer), ordered, extract_lines(path), source_file=path.name, pages=1, reader="check:test:v1")
    return doc, match, compare(match, doc, fill_po_basis(ordered)[0], "confirmation")


class StandIn:
    """A stand-in for the AI service: it answers the requests with the given texts in turn and calls no model. An answer that is
    an exception is raised."""
    name = "stand-in"

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def complete(self, req):
        self.requests.append(req)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return LlmResponse(text=answer, model="stand-in-model", input_tokens=5000, output_tokens=900, seconds=1.0, request_id=f"r{len(self.requests)}")


FREE = "I checked all lines. Everything matches, apart from one more line for freight of 35.00 that the order does not hold."


# --- the two requests ---

def test_the_first_request_is_the_question_the_order_and_the_confirmation(tmp_path):
    """The question asks no form and gives no rule: the sentence, the order as a table and the confirmation, for an answer in the
    model's own words."""
    path = confirmation_pdf(tmp_path)
    request = question_request(path, order())
    assert request.user_text.startswith(QUESTION) and QUESTION == "Can you do the PO and order confirmation check for me?"
    assert "Line | Item | Description | Quantity | Unit | Price | Price per | Delivery date" in request.user_text
    assert "4 | KM-7004 | Ring M8 | 1000 | pc | 25.99 | 100 | 2027-02-03" in request.user_text
    assert request.schema == FREE_SCHEMA and list(FREE_SCHEMA["properties"]) == ["answer"] and request.pdf == path.read_bytes()
    assert len(request.system.strip().splitlines()) == 2 and "own words" in request.system
    with pytest.raises(ReaderError, match="takes a PDF"):
        question_request(tmp_path / "picture.png", order())


def test_the_second_request_gives_the_model_its_own_answer_to_put_into_the_form(tmp_path):
    path = confirmation_pdf(tmp_path)
    request = form_request(path, order(), FREE)
    assert request.user_text.endswith(FREE) and "The check, in the checker's own words" in request.user_text
    assert request.schema == check_schema() and request.pdf == path.read_bytes() and request.system.startswith("<!-- check_form v3 -->")
    schema = check_schema()
    assert schema["additionalProperties"] is False and schema["required"] == list(schema["properties"])


def test_the_check_asks_the_question_first_and_then_the_form_and_keeps_both_answers(tmp_path):
    path = confirmation_pdf(tmp_path)
    client = StandIn(json.dumps({"answer": FREE}), json.dumps(whole_check()))
    doc, match, responses, record = check_confirmation(path, order(), client)
    assert client.requests == [question_request(path, order()), form_request(path, order(), FREE)]
    assert [response.request_id for response in responses] == ["r1", "r2"]
    assert record["question"] == client.requests[0].user_text and record["free_answer"] == FREE and len(record["answer"]["lines"]) == 8
    assert (doc.reader, doc.kind, doc.source_file, len(doc.lines)) == ("check:stand-in:v3", "confirmation", "confirmation.pdf", 8)
    assert len(match.pairs) == 7 and match.extra_doc == ["8"]


def test_an_answer_outside_the_form_and_one_without_lines_raise_with_the_response(tmp_path):
    path = confirmation_pdf(tmp_path)
    with pytest.raises(ReaderError, match="does not follow its form") as caught:
        check_confirmation(path, order(), StandIn(json.dumps({"answer": FREE}), "no JSON at all"))
    assert caught.value.response.request_id == "r2"
    with pytest.raises(ReaderError, match="holds no line"):
        check_confirmation(path, order(), StandIn(FREE, json.dumps(whole_check() | {"lines": []})))      # a free answer that is no JSON is taken as it is
    refused = ReaderError("refused")
    with pytest.raises(ReaderError, match="refused"):
        check_confirmation(path, order(), StandIn(refused))


# --- what the aid makes of the answer ---

def test_a_good_check_gives_the_pairs_and_the_comparison_finds_only_the_extra_line(tmp_path):
    """The model took a discount off, converted boxes and a price per 100, kept a week and a range, paired the free-text line by
    meaning and divided a combined line over its two order lines. Every value passes the checks, and the comparison finds the
    freight line that the order does not hold and nothing else."""
    doc, match, findings = checked(tmp_path, whole_check())
    assert [(pair.po_line_ids, pair.doc_line_ids, pair.basis, pair.kind) for pair in match.pairs] == [
        ([str(n)], [str(n)], "model", "matched") for n in range(1, 8)]
    assert (match.unmatched_po, match.extra_doc, match.uncertain) == ([], ["8"], [])
    assert not any(value.uncertain for doc_line in doc.lines for value in (doc_line.quantity, doc_line.unit_price, doc_line.delivery_date))
    assert [(doc_line.quantity.value, doc_line.unit.value, doc_line.unit_price.value, doc_line.price_basis.value, doc_line.delivery_date.value)
            for doc_line in doc.lines[:4]] == [("40", "pc", "3.38", "1", DAY), ("4", "pc", "72.87", "1", DAY), ("50", "pc", "1.20", "1", "2027-W05"),
                                               ("1000", "pc", "25.99", "100", "2027-02-03/2027-02-05")]
    assert doc.lines[0].quantity.source.text == ROWS[4] and (doc.lines[0].quantity.source.page, doc.lines[0].quantity.source.line) == (1, 5)
    assert (doc.currency.value, doc.incoterm.value, doc.document_date.value, doc.po_reference.value) == ("EUR", "EXW Roosendaal", "2027-01-25", "990001")
    assert [(flag.field, flag.po_line_ids, flag.doc_line_ids, flag.detail) for flag in findings.flags] == [("line_presence", [], ["8"], "extra line")]
    assert findings.uncompared == []


def test_a_difference_that_the_model_reports_is_flagged_and_left_to_the_rules(tmp_path):
    """The supplier confirms 35 pieces at 7.00 less 50 percent on 10 February: the model reports it, and the comparison flags the
    three differences, which the routing then weighs by the buyer's tolerances."""
    changed = entry("1", 4, value("35", "35"), value("3.50", "7.0000"), value("2027-02-10", "10 Feb 2027"), discount="50", code="KM-7001")
    rows = [*ROWS[:4], "1 KM-7001 NT-58019 HSS twist drill 4 mm 35 pcs 7.0000 50 122.50 10 Feb 2027", *ROWS[5:]]
    changed["confirmation_text"] = rows[4]
    doc, match, findings = checked(tmp_path, whole_check((0, changed)), rows)
    assert sorted((flag.field, flag.po_value.value, flag.doc_value.value) for flag in findings.flags if flag.po_line_ids == ["1"]) == [
        ("delivery_date", DAY, "2027-02-10"), ("price", "3.38", "3.50"), ("quantity", "40", "35")]


@pytest.mark.parametrize("field,given", [
    ("quantity", value("40", "35")),                 # the order's quantity, where the confirmation prints 35
    ("unit_price", value("3.38", "7.0000")),         # the order's price, where 7.00 less 50 percent is 3.50
    ("delivery_date", value(DAY, "10 Feb 2027")),    # the order's date, where the confirmation prints 10 February
])
def test_a_value_that_leans_to_the_order_against_what_is_printed_is_not_compared(checks_on, tmp_path, field, given):
    """A model that sees the order may give the order's value for a line that prints another. The printed text is on the page, so
    the aid reads it itself: the value does not agree with it, is uncertain, and the buyer gets the line."""
    rows = [*ROWS[:4], "1 KM-7001 NT-58019 HSS twist drill 4 mm 35 pcs 7.0000 50 122.50 10 Feb 2027", *ROWS[5:]]
    honest = {"quantity": value("35", "35"), "unit_price": value("3.50", "7.0000"), "delivery_date": value("2027-02-10", "10 Feb 2027")} | {field: given}
    changed = entry("1", 4, honest["quantity"], honest["unit_price"], honest["delivery_date"], discount="50", code="KM-7001")
    changed["confirmation_text"] = rows[4]
    doc, match, findings = checked(tmp_path, whole_check((0, changed)), rows)
    name = {"unit_price": "price"}.get(field, field)
    assert getattr(doc.lines[0], field).uncertain is True
    assert [(left.field, left.reason) for left in findings.uncompared if left.po_line_ids == ["1"] and left.field == name] == [
        (name, "unreadable or unverified source")]
    assert not any(match_.field == name and match_.po_line_ids == ["1"] for match_ in findings.matches)


def test_a_price_that_does_not_fit_the_printed_line_total_is_not_compared(checks_on, tmp_path):
    """A price that agrees with a printed price that is not the line's (40 pieces at 3.38 make 135.20, not 60.00)."""
    changed = entry("1", 4, value("40", "40"), value("3.38", "6.7600"), value(DAY, "3 Feb 2027"), total=value("60.00", "60.00"), discount="50")
    doc, _, findings = checked(tmp_path, whole_check((0, changed)))
    assert doc.lines[0].unit_price.uncertain is True and doc.lines[0].quantity.uncertain is False


def test_a_printed_text_that_stands_nowhere_and_a_value_out_of_form_are_uncertain(checks_on, tmp_path):
    changed = entry("2", 5, value("4", "four"), value("72.87", "72.8700"), value("early February", "3 Feb 2027"))
    doc, _, findings = checked(tmp_path, whole_check((1, changed)))
    assert (doc.lines[1].quantity.uncertain, doc.lines[1].unit_price.uncertain, doc.lines[1].delivery_date.uncertain) == (True, False, True)
    assert doc.lines[1].delivery_date.value is None


def test_a_date_the_aid_cannot_read_takes_the_model_s_value_and_a_day_in_a_printed_week_stays_a_week(checks_on, tmp_path):
    """No rule of the aid stands in the way of a way of printing a date that it does not know: the model's value counts. Where
    the aid reads the printed text itself, its own reading is kept, so that a week stays a week."""
    rows = [*ROWS[:5], "2 KM-7002 NT-74088 Carbide end mill 12 mm 4 pcs 72.8700 291.48 first week of February 2027", *ROWS[6:]]
    unknown = entry("2", 5, value("4", "4"), value("72.87", "72.8700"), value("2027-W05", "first week of February 2027"), code="KM-7002")
    unknown["confirmation_text"] = rows[5]
    in_week = entry("3", 6, value("50", "5"), value("1.20", "12.00"), value(DAY, "wk 5-2027"), pieces="10", code="KM-7003")
    doc, _, findings = checked(tmp_path, whole_check((1, unknown), (2, in_week)), rows)
    assert (doc.lines[1].delivery_date.value, doc.lines[1].delivery_date.uncertain) == ("2027-W05", False)
    assert (doc.lines[2].delivery_date.value, doc.lines[2].delivery_date.uncertain) == ("2027-W05", False)
    assert not [flag for flag in findings.flags if flag.field == "delivery_date"]


def test_a_missing_line_an_unsure_line_a_split_line_and_a_line_of_no_order_line(tmp_path):
    feb = value(DAY, "3 Feb 2027")
    answer = whole_check((1, entry("2", None, status="missing")), (4, entry("5", 8, value("1", "1"), value("250.00", "250.00"), feb, unsure=True)),
                         (5, entry("6", 9, value("50", "50"), value("0.50", "0.50"), feb)),
                         (6, entry("12", 9, value("50", "50"), value("0.50", "0.50"), feb)))        # the order has no line 12
    doc, match, findings = checked(tmp_path, answer)
    assert match.unmatched_po == ["2", "7"] and sorted(match.extra_doc) == ["6", "7"]
    assert [(pair.po_line_ids, pair.doc_line_ids, pair.confidence) for pair in match.uncertain] == [(["5"], ["4"], 0.5)]
    assert {(left.field, left.reason) for left in findings.uncompared if left.po_line_ids == ["5"]} >= {("price", "match uncertain")}
    assert ("line_presence", ["2"], "missing line") in [(flag.field, flag.po_line_ids, flag.detail) for flag in findings.flags]
    split = whole_check((5, entry("6", 9, value("20", "50"), value("0.50", "0.50"), feb)), (6, entry("6", 9, value("30", "50"), value("0.50", "0.50"), feb)))
    _, match, _ = checked(tmp_path, split)
    assert [(pair.po_line_ids, pair.doc_line_ids, pair.kind) for pair in match.pairs][-1] == (["6"], ["6", "7"], "split") and match.unmatched_po == ["7"]


def test_on_a_scan_the_printed_texts_cannot_be_told_and_the_values_count(tmp_path):
    ordered = order()
    doc, match = check_document(Check.model_validate(whole_check()), ordered, [], source_file="scan.pdf", pages=1, reader="check:test:v1")
    assert not any(doc_line.quantity.uncertain or doc_line.unit_price.uncertain or doc_line.delivery_date.uncertain for doc_line in doc.lines)
    assert all(doc_line.quantity.source is None for doc_line in doc.lines)


# --- in the pipeline ---

MU01 = ["1 KM-1001 Hydraulische slang 10 mm, 2 m 10 st 12,50 1 16-11-2026", "2 KM-1002 Klephuis DN25 4 st 12,50 1 16-11-2026",
        "3 KM-1003 O-ringset 6 st 12,50 1 16-11-2026"]


def mu01_check(price="12.50", printed="12,50"):
    lines = [{"po_line": str(n + 1), "status": "confirmed", "confirmation_text": row, "page": 1, "item_code": f"KM-100{n + 1}", "description": None,
              "quantity": value(quantity, quantity), "pieces_per_unit": None, "unit_price": value(price if n == 0 else "12.50", printed if n == 0 else "12,50"),
              "discount_pct": None, "printed_price_per": None, "price_from_total": False, "line_total": NONE,
              "delivery_date": value("2026-11-16", "16-11-2026"), "unsure": False, "note": None}
             for n, (row, quantity) in enumerate(zip(MU01, ("10", "4", "6")))]
    return json.dumps({"language": "nl", "po_reference": "250101", "supplier": "S01", "document_date": value("2026-10-21", "21-10-2026"),
                       "currency": value("EUR", "EUR"), "incoterm": value("DAP Rotterdam", "DAP Rotterdam"), "lines": lines})


def run(d, madeup_out, case, po_number, checker=None, reader=None):
    c = open_upload_case(d.settings.cases_root, [madeup_out / f"{case}_conf.pdf"], po_number, "confirmation", d.clock())
    changes = {"checker": checker} | ({"reader": reader} if reader is not None else {})
    return c, run_case(c, d.model_copy(update=changes))


def outcome(r) -> tuple:
    return (r.status, [(a.rule_id, a.route) for a in r.actions], [(m["rule_id"], m["template"]) for m in r.messages],
            [(e.rule_id, e.op.kind, e.status) for e in r.write_entries], len(r.review_items))


def test_a_case_goes_through_the_check_and_ends_as_with_the_reading(tmp_path, madeup_out):
    """MU01, which agrees with its order: with the check the case ends as it does when the parser reads it. The step record holds
    the question, the model's own answer and the form; the audit holds the two calls."""
    client = StandIn(json.dumps({"answer": "All three lines match the order."}), mu01_check())
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU01", "250101", order_checker(client))
    _, plain = run(deps(tmp_path / "plain", madeup_out), madeup_out, "MU01", "250101")
    assert outcome(r) == outcome(plain) and r.status == "closed" and len(client.requests) == 2
    step = c.read_step("order_check")
    assert step["used"] is True and step["free_answer"] == "All three lines match the order." and step["question"].startswith(QUESTION)
    assert len(step["answer"]["lines"]) == 3 and c.read_step("read_document")["reader"] == "check:stand-in:v3"
    audit = json.loads((c.root / "audit.json").read_text(encoding="utf-8"))
    assert [(call["kind"], call["request_id"]) for call in audit["calls"]] == [("reader", "r1"), ("reader", "r2")]
    assert [model["prompt_version"] for model in audit["model"] if model["role"] == "reader"] == ["check_order:v3"]
    assert [pair["basis"] for pair in c.read_step("match")["pairs"]] == ["model"] * 3
    text = (c.root / "order_check.txt").read_text(encoding="utf-8")
    assert QUESTION in text and "All three lines match the order." in text and "KM-1001" in text


def test_a_price_difference_in_the_check_goes_to_the_rules_of_the_aid(checks_on, tmp_path, madeup_out):
    """The supplier confirms 13,50 where the order says 12,50: the check reports it, and the case does not close by itself."""
    client = StandIn(json.dumps({"answer": "Line 1 is confirmed at 13,50 instead of 12,50."}), mu01_check("13.50", "13,50"))
    rows = MU01                                    # the made-up confirmation prints 12,50: the printed text 13,50 stands nowhere
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU01", "250101", order_checker(client))
    assert r.status == "review" and rows
    assert [(left.field, left.reason) for left in r.findings.uncompared] == [("price", "unreadable or unverified source")]


def test_a_check_that_fails_leaves_the_case_to_the_reading(tmp_path, madeup_out):
    """The service refuses the question: the step says so, and the confirmation is read by the reader of the case, here the parser."""
    client = StandIn(ReaderError("refused"))
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU01", "250101", order_checker(client))
    _, plain = run(deps(tmp_path / "plain", madeup_out), madeup_out, "MU01", "250101")
    assert outcome(r) == outcome(plain) and c.read_step("order_check") == {"used": False, "reason": "ReaderError: refused"}
    assert not (c.root / "order_check.txt").exists()
    assert not c.read_step("read_document")["reader"].startswith("check:")


def test_without_a_checker_and_for_an_order_with_two_versions_nothing_is_asked(tmp_path, madeup_out):
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU01", "250101")
    assert not (c.root / "steps" / ORDER_CHECK_STEP).exists()
    client = StandIn()
    c, r = run(deps(tmp_path / "two", madeup_out), madeup_out, "MU03", "250103", order_checker(client))
    assert client.requests == [] and not (c.root / "steps" / ORDER_CHECK_STEP).exists() and r.status != "failed"


def test_a_failure_of_the_service_in_the_check_leaves_the_case_without_a_result(tmp_path, madeup_out):
    """The runner carries a failure of the AI service past run_case, for the check as for the reader: the case keeps no result and
    is run again at a later pass. A checker that answers is noted as an answer of the model, and a run without one has none."""
    from aid.readers.copilot_client import CopilotError
    from aid.runner import _carrying, _ServiceFailed

    def down(path, ordered):
        raise CopilotError("the service cannot be reached")
    d = deps(tmp_path, madeup_out)
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU01_conf.pdf"], "250101", "confirmation", d.clock())
    answered: list[bool] = []
    with pytest.raises(_ServiceFailed):
        run_case(c, _carrying(d.model_copy(update={"checker": down}), answered))
    assert not (c.root / "steps" / "08_result.json").exists() and answered == []
    client = StandIn(json.dumps({"answer": "All three lines match the order."}), mu01_check())
    r = run_case(c, _carrying(d.model_copy(update={"checker": order_checker(client)}), answered))
    assert r.status == "closed" and answered == [True]
    assert _carrying(d, []).checker is None


PER_1000 = [*ROWS[:4], "1 KM-7001 NT-58019 Abrasive cloth 125mm 300 m 2,050.00 615.00 March 4, 2027", *ROWS[5:]]


@pytest.mark.parametrize("per", ["1,000", "1000", "per 1,000", None])
def test_a_price_per_1000_agrees_however_the_answer_names_the_1000(checks_on, tmp_path, per):
    """A fault found in the afternoon of 7 December 2026, the second day of the evaluation run: a confirmation with the column "Price
    per 1,000". The model gave the price of one unit, 2.05, with the printed 2,050.00, and every price came out as not verified,
    since the check read no number in the "1,000" it was given. The 1,000 counts as printed, as a plain number, in words, or not
    named at all."""
    changed = entry("1", 4, value("300", "300"), value("2.05", "2,050.00"), value("2027-03-04", "March 4, 2027"), per=per, code="KM-7001")
    changed["confirmation_text"] = PER_1000[4]
    doc, _, findings = checked(tmp_path, whole_check((0, changed)), PER_1000)
    assert (doc.lines[0].unit_price.value, doc.lines[0].unit_price.uncertain) == ("2.05", False)
    assert [(flag.po_value.value, flag.doc_value.value) for flag in findings.flags if flag.field == "price" and flag.po_line_ids == ["1"]] == [
        ("3.38", "2.05")]


def test_a_price_that_the_printed_amount_confirms_agrees_and_one_that_nothing_confirms_does_not(checks_on, tmp_path):
    confirmed = entry("1", 4, value("300", "300"), value("2.05", "2,050.00"), value("2027-03-04", "March 4, 2027"), total=value("615.00", "615.00"))
    confirmed["confirmation_text"] = PER_1000[4]
    doc, _, _ = checked(tmp_path, whole_check((0, confirmed)), PER_1000)
    assert doc.lines[0].unit_price.uncertain is False
    leaning = entry("1", 4, value("300", "300"), value("3.38", "2,050.00"), value("2027-03-04", "March 4, 2027"))     # the order's price
    leaning["confirmation_text"] = PER_1000[4]
    doc, _, _ = checked(tmp_path, whole_check((0, leaning)), PER_1000)
    assert doc.lines[0].unit_price.uncertain is True


def test_a_pack_size_that_the_answer_does_not_name_counts_when_the_line_prints_it(checks_on, tmp_path):
    unnamed = entry("3", 6, value("50", "5"), value("1.20", "12.00"), value("2027-W05", "wk 5-2027"), total=value("60.00", "60.00"), code="KM-7003")
    doc, _, _ = checked(tmp_path, whole_check((2, unnamed)))
    assert (doc.lines[2].quantity.uncertain, doc.lines[2].unit_price.uncertain) == (False, False)
    wrong = entry("3", 6, value("35", "5"), value("1.20", "12.00"), value("2027-W05", "wk 5-2027"), code="KM-7003")      # 7 is not on the line
    doc, _, _ = checked(tmp_path, whole_check((2, wrong)))
    assert doc.lines[2].quantity.uncertain is True


def test_the_checks_are_off_and_the_model_s_answer_goes_to_the_rules_as_it_is(tmp_path, madeup_out):
    """With the checks off no check of the aid stands between the model's answer and the rules. A value whose printed text
    stands nowhere, a quantity or a date that differs from what is printed, and a price that fits no printed amount are all
    taken as the model gives them; only a value that is no number or no date is uncertain."""
    assert order_check.CHECKS is False
    rows = [*ROWS[:4], "1 KM-7001 NT-58019 HSS twist drill 4 mm 35 pcs 7.0000 50 122.50 10 Feb 2027", *ROWS[5:]]
    leaning = entry("1", 4, value("40", "35"), value("3.38", "7.0000"), value(DAY, "10 Feb 2027"), total=value("60.00", "60.00"), discount="50")
    leaning["confirmation_text"] = rows[4]
    out_of_form = entry("2", 5, value("four", "four"), value("72.87", "nowhere on the page"), value("early February", "3 Feb 2027"))
    doc, match, findings = checked(tmp_path, whole_check((0, leaning), (1, out_of_form)), rows)
    first, second = doc.lines[0], doc.lines[1]
    assert [(v.value, v.uncertain) for v in (first.quantity, first.unit_price, first.delivery_date)] == [("40", False), ("3.38", False), (DAY, False)]
    assert not [flag for flag in findings.flags if flag.po_line_ids == ["1"]]
    assert [(v.value, v.uncertain) for v in (second.quantity, second.unit_price, second.delivery_date)] == [(None, True), ("72.87", False), (None, True)]
    client = StandIn(json.dumps({"answer": "Line 1 is confirmed at 13,50 instead of 12,50."}), mu01_check("13.50", "13,50"))
    c, r = run(deps(tmp_path / "case", madeup_out), madeup_out, "MU01", "250101", order_checker(client))
    assert [(flag.field, flag.po_value.value, flag.doc_value.value) for flag in r.findings.flags] == [("price", "12.50", "13.50")] and r.status == "review"


def test_the_mark_of_a_line_whose_quote_is_not_on_the_page_goes_to_the_row_that_prints_its_values(tmp_path):
    """A fault found in the afternoon of 7 December 2026, the second day of the evaluation run: the supplier split one order line into
    two rows with the same article code, and the model's quote of the first row was not on the page letter for letter. The mark of
    that line was drawn on the first row of the page that printed the same date. It goes to the one row that prints the most of the
    line's own values; a quote that fits no row, with values that two rows print alike, gives no mark."""
    rows = [*ROWS[:4], "1 KM-7001 NT-11111 Sanding disc 180mm 50 pcs 560.00 28.00 March 1, 2027",
            "2 KM-7006 NT-49081 Flap disc 115mm 13 pcs 1,330.00 17.29 March 1, 2027", "3 KM-7006 NT-49081 Flap disc 115mm 7 pcs 1,330.00 9.31 April 2, 2027"]
    first = entry("6", None, value("13", "13"), value("1.33", "1,330.00"), value("2027-03-01", "March 1, 2027"), total=value("17.29", "17.29"), code="KM-7006")
    first["confirmation_text"], first["page"] = "Flap disc 115mm P80 | KM-7006 | 13 pcs", 1                # not as the page prints it
    second = entry("6", None, value("7", "7"), value("1.33", "1,330.00"), value("2027-04-02", "April 2, 2027"), total=value("9.31", "9.31"), code="KM-7006")
    second["confirmation_text"], second["page"] = rows[6], 1
    answer = whole_check() | {"lines": [first, second]}
    doc, match, _ = checked(tmp_path, answer, rows)
    assert [(doc_line.quantity.source.line, doc_line.delivery_date.source.line) for doc_line in doc.lines] == [(6, 6), (7, 7)]
    assert [(pair.po_line_ids, pair.doc_line_ids, pair.kind) for pair in match.pairs] == [(["6"], ["1", "2"], "split")]
    vague = entry("6", None, value("13", "13"), value("1.33", "1,330.00"), NONE, code="KM-7006")
    vague["confirmation_text"], vague["page"] = "Flap disc", 1
    alike = [*rows[:5], "2 KM-7006 NT-49081 Flap disc 115mm 13 pcs 1,330.00 March 1, 2027", "3 KM-7006 NT-49081 Flap disc 115mm 13 pcs 1,330.00 April 2, 2027"]
    vague["confirmation_text"] = "Flap disc 115mm, 13 pieces"
    doc, _, _ = checked(tmp_path, whole_check() | {"lines": [vague]}, alike)
    assert doc.lines[0].quantity.source is None and doc.lines[0].quantity.value == "13"


# --- faults that a test with a model showed on 7 December 2026: a price for one piece, the delivery terms, a line marked unsure ---

RANGE = value("2027-02-03/2027-02-05", "03.02.-05.02.2027")
PER_PIECE = [*ROWS[:7], "4 KM-7004 NT-40846 Washer M8 1000 pcs 0.2599 1 259.90 03.02.-05.02.2027", *ROWS[8:]]


def washer(price, per=None, rows=ROWS, **more):
    """The entry of order line 4 (25.99 per 100) with a price as a model gave it."""
    changed = entry("4", 7, value("1000", "1000"), price, RANGE, per=per, code="KM-7004", **more)
    changed["confirmation_text"] = rows[7]
    return whole_check((3, changed))


@pytest.mark.parametrize("price, per, rows, more", [
    (value("0.2599", "25.99"), "100", ROWS, {}),                                    # the printed price per 100, given for one piece
    (value("0.2599", "0.2599"), None, PER_PIECE, {}),                               # a price that is printed for one piece
    (value("0.2599", "259.90"), None, ROWS, {"from_total": True})])                 # worked out of the printed amount, for one piece
def test_a_price_given_for_one_unit_is_put_in_the_terms_of_the_order(tmp_path, price, per, rows, more):
    """An order line priced per 100. The model gave the price of one piece, where the form asks it per 100, and the aid showed a
    price difference that was none. The answer's own sum tells that the value is for one piece: it is multiplied, and it agrees."""
    doc, _, findings = checked(tmp_path, washer(price, per, rows, **more), rows)
    assert (doc.lines[3].unit_price.value, doc.lines[3].price_basis.value, doc.lines[3].unit_price.uncertain) == ("25.99", "100", False)
    assert not [flag for flag in findings.flags if flag.field == "price"]
    assert [match.po_line_ids for match in findings.matches if match.field == "price" and match.po_line_ids == ["4"]] == [["4"]]


@pytest.mark.parametrize("price, per, rows, given", [
    (value("25.99", "25.99"), "100", ROWS, "25.99"),                                # in the terms of the order, as printed
    (value("25.99", "0.2599"), None, PER_PIECE, "25.99"),                           # in the terms of the order, converted by the model
    (value("0.30", "25.99"), "100", ROWS, "0.30")])                                 # fits neither way: taken as it was given
def test_a_price_in_the_terms_of_the_order_and_one_that_fits_no_sum_stay_as_given(tmp_path, price, per, rows, given):
    """Nothing is refused and nothing is guessed: a value that is the price per 100 already stays, and so does a value that the
    answer's own sum explains in neither way. The second is then a difference for the rules."""
    doc, _, findings = checked(tmp_path, washer(price, per, rows), rows)
    assert doc.lines[3].unit_price.value == given
    assert [flag.doc_value.value for flag in findings.flags if flag.field == "price"] == (["0.30"] if given == "0.30" else [])


def test_a_price_for_one_unit_passes_the_checks_when_they_are_on(checks_on, tmp_path):
    doc, _, findings = checked(tmp_path, washer(value("0.2599", "25.99"), "100", total=value("259.90", "259.90")))
    assert (doc.lines[3].unit_price.value, doc.lines[3].unit_price.uncertain) == ("25.99", False)
    assert not [flag for flag in findings.flags if flag.field == "price"]


def test_the_delivery_terms_are_the_value_of_the_answer_and_not_the_whole_printed_text(tmp_path):
    """The model gave the terms as "EXW Roosendaal" and the printed text as "Delivery terms: EXW Roosendaal". An earlier
    version took the printed text as the value and showed a difference in the required information that was none."""
    answer = whole_check() | {"incoterm": value("EXW Roosendaal", "Delivery terms: EXW Roosendaal")}
    doc, _, findings = checked(tmp_path, answer)
    assert (doc.incoterm.value, doc.incoterm.text, doc.incoterm.source.line) == ("EXW Roosendaal", "Delivery terms: EXW Roosendaal", 3)
    assert not [flag for flag in findings.flags if flag.field == "required_info"]
    doc, _, _ = checked(tmp_path, whole_check() | {"incoterm": value(None, "EXW Roosendaal")})
    assert doc.incoterm.value == "EXW Roosendaal"


def test_with_the_checks_on_delivery_terms_that_are_not_in_their_printed_text_give_way_to_it(checks_on, tmp_path):
    doc, _, _ = checked(tmp_path, whole_check() | {"incoterm": value("EXW Rotterdam", "Delivery terms: EXW Roosendaal")})
    assert doc.incoterm.value == "Delivery terms: EXW Roosendaal"
    doc, _, _ = checked(tmp_path, whole_check() | {"incoterm": value("EXW Roosendaal", "Delivery terms: EXW Roosendaal")})
    assert doc.incoterm.value == "EXW Roosendaal"


def test_the_form_keeps_unsure_for_a_line_whose_pairing_is_in_doubt(tmp_path):
    """In a test with a model, a remark of the supplier, another wording and a week in place of a day made whole cases unsure,
    line by line, and every such line went to the buyer. So the form names what unsure is for; any other doubt goes into the
    note, and the rules decide on the values."""
    system = form_request(confirmation_pdf(tmp_path), order(), FREE).system
    assert "only when the check cannot tell which line of the confirmation answers the order line" in system
    assert "Another doubt of the check is no reason for `unsure`" in system and order_check.VERSION == "v3"


# --- version v3 of the check: the price basis converted both ways at full precision, parsers, pairing, dates, schema, the checks that are off ---

def _single_po(price: str, basis: str = "1", qty: str = "250", day: str = DAY):
    return po([line("KM-7004", qty, price, desc="Ring M8", date=day, unit="pc", basis=basis)],
              currency="EUR", incoterm="EXW Roosendaal")


def _single_check(entry_dict, *, language: str = "nl", doc_date=("2027-01-25", "25-01-2027"),
                  incoterm=("EXW Roosendaal", "EXW Roosendaal")):
    return {"language": language, "po_reference": "250101", "supplier": "Proefleverancier B.V.",
            "document_date": value(*doc_date), "currency": value("EUR", "EUR"), "incoterm": value(*incoterm),
            "lines": [entry_dict]}


def _run_single(po_doc, answer, text=None):
    doc, match = check_document(Check.model_validate(answer), po_doc, text or [],
                                source_file="conf.pdf", pages=1, reader=f"check:test:{order_check.VERSION}")
    return doc, match, compare(match, doc, fill_po_basis(po_doc)[0], "confirmation")


@pytest.mark.parametrize("given_val, printed, per, total, expected", [
    ("0.3475", "0,3475", None, NONE, "34.75"),                                # per-1 exact -> per-100
    ("0.35", "0,3475", None, NONE, "34.75"),                                  # rounded 0.35 -> full precision 34.75 (not 35.00!)
    ("0.35", "34,75", None, NONE, "34.75"),                                   # omitted printed_price_per (header per 100) + rounded
    ("0.3475", "34,75", None, NONE, "34.75"),                                 # omitted printed_price_per (header per 100)
    ("0.35", "0,3475", "100", value("86.88", "86,88"), "34.75"),              # confused printed_price_per="100" overridden by line_total
    ("0.3475", "0,3475", "100", value("86.88", "86,88"), "34.75"),            # confused printed_price_per="100", exact value
    ("0.35", "86,88", None, value("86.88", "86,88"), "34.752"),               # implicit price_from_total (flag left False)
])
def test_per_1_and_omitted_or_confused_basis_converts_at_full_precision_for_po_per_100(given_val, printed, per, total, expected):
    """PO priced at 34.75 per 100, confirmation prints 0,3475 per 1 (or 34,75 per 100 header, or line total 86,88 for 250 pcs):
    conversion uses full precision from the printed price, avoiding false 35.00 flags when the model rounded to 0.35."""
    po_doc = _single_po("34.75", basis="100", qty="250")
    item = entry("1", None, value("250", "250"), value(given_val, printed), value(DAY, "03-02-2027"),
                 per=per, total=total, code="KM-7004")
    doc, _, findings = _run_single(po_doc, _single_check(item))
    assert doc.lines[0].unit_price.value == expected
    assert not [flag for flag in findings.flags if flag.field == "price"]


@pytest.mark.parametrize("po_price, po_basis, given_val, printed, per, total, expected", [
    ("0.3475", "1", "34.75", "34,75", "100", NONE, "0.3475"),                             # 100 -> 1 explicit printed_price_per
    ("0.3475", "1", "34.75", "34,75", None, value("86.88", "86,88"), "0.3475"),           # 100 -> 1 proven by line_total
    ("0.3475", "1", "347.50", "347,50", "1000", NONE, "0.3475"),                          # 1000 -> 1 explicit printed_price_per
    ("34.75", "100", "347.50", "347,50", "1000", NONE, "34.75"),                          # 1000 -> 100 explicit
    ("34.75", "100", "347.50", "347,50", None, value("86.88", "86,88"), "34.75"),         # 1000 -> 100 proven by line_total
    ("347.50", "1000", "34.75", "34,75", "100", NONE, "347.50"),                          # 100 -> 1000 explicit
    ("34.75", "100", "3.48", "3,475", "10", NONE, "34.75"),                               # 10 -> 100 rounded unconverted
    ("3.475", "10", "34.75", "34,75", "100", NONE, "3.475"),                              # 100 -> 10 explicit
])
def test_bidirectional_price_basis_conversion_handles_reverse_and_cross_bases(po_price, po_basis, given_val, printed, per, total, expected):
    """Unconverted prices in 100->1, 1000->1, 1000->100, 100->1000 and 10<->100 are converted to the PO's basis at full precision."""
    po_doc = _single_po(po_price, basis=po_basis, qty="250")
    item = entry("1", None, value("250", "250"), value(given_val, printed), value(DAY, "03-02-2027"),
                 per=per, total=total, code="KM-7004")
    doc, _, findings = _run_single(po_doc, _single_check(item))
    assert doc.lines[0].unit_price.value == expected
    assert not [flag for flag in findings.flags if flag.field == "price"]


def test_real_100x_price_difference_is_never_hidden_without_basis_or_total():
    """PO is per 1 at 0.35; confirmation prints 35.00 with no printed_price_per and no line_total. The price stays 35.00 and is flagged."""
    po_doc = _single_po("0.35", basis="1", qty="250")
    item = entry("1", None, value("250", "250"), value("35.00", "35,00"), value(DAY, "03-02-2027"), code="KM-7004")
    doc, _, findings = _run_single(po_doc, _single_check(item))
    assert doc.lines[0].unit_price.value == "35.00"
    assert [(flag.field, flag.po_value.value, flag.doc_value.value) for flag in findings.flags] == [("price", "0.35", "35.00")]


def test_integer_value_does_not_falsely_match_within_half_a_unit():
    """With _near capped at 0.005 for integers, value='1' does not match printed='0,60'."""
    po_doc = _single_po("60.00", basis="100", qty="100")
    item = entry("1", None, value("100", "100"), value("1", "0,60"), value(DAY, "03-02-2027"), code="KM-7004")
    doc, _, findings = _run_single(po_doc, _single_check(item))
    assert doc.lines[0].unit_price.value == "1"
    assert [(flag.field, flag.doc_value.value) for flag in findings.flags] == [("price", "1.00")]


def test_pieces_per_unit_uses_line_total_to_tell_box_priced_from_piece_priced():
    """5 boxes of 10 pcs (counted=50, line_total=60.00): box-priced 12.00 and piece-priced 1.20 are both settled unambiguously."""
    # Box-priced (12.00 per box -> 1.20 per pc), PO per 1, model left box price unconverted
    po_one = _single_po("1.20", basis="1", qty="50")
    box_unconverted = entry("1", None, value("50", "5"), value("12.00", "12,00"), value(DAY, "03-02-2027"),
                            pieces="10", total=value("60.00", "60,00"), code="KM-7004")
    doc, _, findings = _run_single(po_one, _single_check(box_unconverted))
    assert doc.lines[0].unit_price.value == "1.20" and not [f for f in findings.flags if f.field == "price"]

    # Piece-priced (1.20 per piece on a 5-box line), PO per 100 (120.00), model gave per-piece 1.20
    po_100 = _single_po("120.00", basis="100", qty="50")
    piece_priced = entry("1", None, value("50", "5"), value("1.20", "1,20"), value(DAY, "03-02-2027"),
                         pieces="10", total=value("60.00", "60,00"), code="KM-7004")
    doc, _, findings = _run_single(po_100, _single_check(piece_priced))
    assert doc.lines[0].unit_price.value == "120.00" and not [f for f in findings.flags if f.field == "price"]

    # Without line_total, PO per 1, printed 12.00 with pieces=10: 12.00 is already valid as piece-priced, so untouched
    no_total = entry("1", None, value("50", "5"), value("12.00", "12,00"), value(DAY, "03-02-2027"),
                     pieces="10", code="KM-7004")
    doc, _, findings = _run_single(po_one, _single_check(no_total))
    assert doc.lines[0].unit_price.value == "12.00"
    assert [(f.field, f.doc_value.value) for f in findings.flags] == [("price", "12.00")]


def test_compound_discount_and_surcharge_in_price_conversion():
    """Compound discounts ('10% + 5%' -> 0.855) and surcharges ('+5%' -> 1.05) work in _in_order_terms and _price_agrees."""
    po_disc = _single_po("85.50", basis="100", qty="100")
    disc_entry = entry("1", None, value("100", "100"), value("0.86", "1,0000"), value(DAY, "03-02-2027"),
                       discount="10% + 5%", code="KM-7004")
    doc, _, findings = _run_single(po_disc, _single_check(disc_entry))
    assert doc.lines[0].unit_price.value == "85.50" and not [f for f in findings.flags if f.field == "price"]

    po_sur = _single_po("105.00", basis="100", qty="100")
    sur_entry = entry("1", None, value("100", "100"), value("1.05", "1,0000"), value(DAY, "03-02-2027"),
                      discount="+5%", code="KM-7004")
    doc, _, findings = _run_single(po_sur, _single_check(sur_entry))
    assert doc.lines[0].unit_price.value == "105.00" and not [f for f in findings.flags if f.field == "price"]


def test_parser_helpers_whole_printed_percent_near_and_finite_decimals():
    from decimal import Decimal
    assert order_check._whole("100.00") == Decimal(100)
    assert order_check._whole("100,00") == Decimal(100)
    assert order_check._whole("1.000") == Decimal(1000)
    assert order_check._whole("1,000") == Decimal(1000)
    assert order_check._whole("per 1.000") == Decimal(1000)
    assert order_check._whole("1 BOX = 10 PCS") == Decimal(10)
    assert order_check._whole("2.5") is None and order_check._whole("0") is None and order_check._whole("-10") is None

    assert order_check._printed("€ 34,75", True) == Decimal("34.75")
    assert order_check._printed("EUR 1.234", None) == Decimal("1234")
    assert order_check._printed("per 100: 34,75", True) == Decimal("34.75")
    assert order_check._printed("KM-7004 34,75", True) == Decimal("34.75")
    assert order_check._printed("100 250,00", True) == Decimal("250.00")
    assert order_check._printed("100 250", True) is None

    assert order_check._percent("10% + 5%") == Decimal("14.5")
    assert order_check._net_factor("10% + 5%") == Decimal("0.855")
    assert order_check._percent("+5%") == Decimal("-5")
    assert order_check._net_factor("+5%") == Decimal("1.05")
    assert order_check._percent("-10%") == Decimal("10")
    assert order_check._net_factor("-10%") == Decimal("0.90")
    assert order_check._percent("10%") == Decimal("10")

    assert order_check._near(Decimal("1")) < Decimal("0.01")
    assert order_check._near(Decimal("10")) < Decimal("0.01")
    assert order_check._near(Decimal("0.34750")) >= Decimal("0.00005")

    for bad in ("NaN", "sNaN", "Infinity", "-Infinity", "inf", "-inf"):
        assert order_check._decimal(bad) is None
        assert order_check._decimal_text(bad) is None
    assert order_check._decimal_text("1,000", True) == "1.000"
    assert order_check._decimal_text("1,000", False) == "1000"

    # Non-finite model values become uncertain None instead of crashing comparison.
    po_doc = _single_po("12.50", basis="1", qty="10")
    bad_entry = entry("1", None, value("10", "10"), value("NaN", "12,50"), value(DAY, "03-02-2027"), code="KM-7004")
    doc, _, _ = _run_single(po_doc, _single_check(bad_entry))
    assert doc.lines[0].unit_price.value is None and doc.lines[0].unit_price.uncertain is True


def test_po_line_normalization_matches_labelled_and_zero_padded_ids(tmp_path):
    """Labels like 'Line 1', 'Regel 2', 'Pos 3', 'Pos. 4', '#5', '6.', '07' match PO lines 1..7."""
    answer = whole_check()
    variants = ["Line 1", "Regel 2", "Pos 3", "Pos. 4", "#5", "6.", "07"]
    for idx, label in enumerate(variants):
        answer["lines"][idx]["po_line"] = label
    _, match, findings = checked(tmp_path, answer)
    assert [(pair.po_line_ids, pair.doc_line_ids) for pair in match.pairs] == [([str(n)], [str(n)]) for n in range(1, 8)]
    assert match.unmatched_po == [] and match.extra_doc == ["8"]
    assert [(flag.field, flag.detail) for flag in findings.flags] == [("line_presence", "extra line")]


def test_printed_week_and_range_are_restored_even_with_checks_off_and_fallbacks_work():
    """With CHECKS=False, a day inside a printed week ('KW 5') or range restores the week/range, None values fall back to printed,
    and placeholder echoes like 'not stated' with printed=None are ignored."""
    assert order_check.CHECKS is False
    po_doc = _single_po("3.38", basis="1", qty="40", day=DAY)
    item = entry("1", None, value(None, "40"), value(None, "3,38"), value("2027-02-01", "KW 5"), code="KM-7004")
    doc, _, findings = _run_single(po_doc, _single_check(item, incoterm=("not stated", None)))
    assert doc.lines[0].delivery_date.value == "2027-W05"
    assert (doc.lines[0].quantity.value, doc.lines[0].unit_price.value) == ("40", "3.38")
    assert doc.incoterm.value is None and doc.incoterm.text is None
    assert not [flag for flag in findings.flags if flag.field in ("delivery_date", "price", "quantity")]

    range_item = entry("1", None, value("40", "40"), value("3.38", "3,38"), value("2027-02-04", "03.02.-05.02.2027"), code="KM-7004")
    doc_range, _, findings_range = _run_single(po_doc, _single_check(range_item))
    assert doc_range.lines[0].delivery_date.value == "2027-02-03/2027-02-05"
    assert not [flag for flag in findings_range.flags if flag.field == "delivery_date"]

    none_date = entry("1", None, value("40", "40"), value("3.38", "3,38"), value(None, "KW 5"), code="KM-7004")
    doc_none, _, _ = _run_single(po_doc, _single_check(none_date))
    assert doc_none.lines[0].delivery_date.value == "2027-W05"


def test_combined_confirmation_lines_pass_fits_when_checks_are_on(checks_on, tmp_path):
    """Lines 6 (qty 20) and 7 (qty 30) share confirmation line 9 (50 pcs x 0.50 = 25.00): _fits checks counted=50, not 20 or 30."""
    feb = value(DAY, "3 Feb 2027")
    l6 = entry("6", 9, value("20", "50"), value("0.50", "0.50"), feb, total=value("25.00", "25.00"), code="KM-7006")
    l7 = entry("7", 9, value("30", "50"), value("0.50", "0.50"), feb, total=value("25.00", "25.00"), code="KM-7006")
    doc, _, findings = checked(tmp_path, whole_check((5, l6), (6, l7)))
    assert doc.lines[5].unit_price.uncertain is False and doc.lines[6].unit_price.uncertain is False
    assert not [left for left in findings.uncompared if left.po_line_ids in (["6"], ["7"])]


def test_row_fallback_breaks_cross_page_ties_using_entry_page():
    """When identical lines appear on page 1 and page 2 and the quote is not verbatim, _Pages.row prefers entry.page."""
    from aid.readers.pdf_text import TextLine
    text = [
        TextLine(page=1, line=5, text="1 KM-7006 Cable tie 200 mm 50 pcs 0.50 25.00 3 Feb 2027", x0=40.0, top=100.0),
        TextLine(page=2, line=3, text="2 KM-7006 Cable tie 200 mm 50 pcs 0.50 25.00 3 Feb 2027", x0=40.0, top=80.0),
    ]
    pages = order_check._Pages(text)
    e = Check.model_validate(_single_check(entry("1", None, value("50", "50"), value("0.50", "0.50"), value(DAY, "3 Feb 2027"), code="KM-7006"))).lines[0]
    e = e.model_copy(update={"confirmation_text": "not verbatim quote", "page": 2})
    found = pages.row(e)
    assert found is not None and (found.page, found.line) == (2, 3)


def test_check_schema_has_field_descriptions_and_is_strict_and_prompt_uses_price_per(tmp_path):
    """Every object in check_schema() is strict without defaults, every field has a description, and check_form.md v3 uses Price per."""
    schema = check_schema()
    assert '"default"' not in json.dumps(schema)
    for name, obj in [("Check", schema), ("CheckLine", schema["$defs"]["CheckLine"]), ("CheckValue", schema["$defs"]["CheckValue"])]:
        assert obj["additionalProperties"] is False, name
        assert obj["required"] == list(obj["properties"]), name
        for prop, spec in obj["properties"].items():
            assert isinstance(spec.get("description"), str) and spec["description"].strip(), f"{name}.{prop}"
    system = form_request(confirmation_pdf(tmp_path), order(), FREE).system
    assert system.startswith("<!-- check_form v3 -->")
    assert "`Price per`" in system and "`price_per`" not in system
    assert "before rounding" in system and "never copy the purchase order's `Price per`" in system
    assert "copied exactly as shown in the order's `Line` column" in system

