"""The safe mode on the reading path (aid/readers/reading_proof.py): the Document of the LLM reader held against its own page with the proof of the check
with the order in hand."""
import json
from datetime import timedelta

import pytest

from aid import safety_check
from aid.readers.llm_client import LlmResponse
from aid.runner import llm_reader
from aid.pipeline import run_case
from aid.sources.upload import open_upload_case
from aid.tests import safe_set
from aid.tests.conftest import deps
from aid.tests.test_safe_pipeline import NOW, SETTINGS

ROW = "{n} {code} {desc} {qty} st {price} 1 {date}"


class Client:
    name = "fake"

    def __init__(self, answer):
        self.answer = answer

    def complete(self, request):
        return LlmResponse(text=self.answer, model="fake", input_tokens=1, output_tokens=1, seconds=0.0)


def value(text, line=None, quoted=None):
    source = None if line is None else {"page": 1, "line": line, "text": quoted or text}
    return {"text": text, "source": source, "uncertain": False}


def reading(path, rows):
    """The answer of the reading path: `rows` are (line id, code, quantity text, price text, date text, needle of the row it cites)."""
    from aid.readers.pdf_text import extract_lines
    text = extract_lines(path)
    find = lambda needle: next(one for one in text if needle in one.text)      # noqa: E731
    lines = []
    for line_id, code, qty, price, day, needle in rows:
        row = find(needle)
        cited = lambda shown: value(shown, row.line, row.text)                  # noqa: E731
        lines.append({"line_id": line_id, "item_code": cited(code), "description": value(None), "quantity": cited(qty), "unit": cited("st"),
                      "unit_price": cited(price), "price_basis": value(None), "discount_pct": value(None), "net_price": value(None),
                      "delivery_date": cited(day)})
    head = lambda shown, needle: value(shown, find(needle).line, find(needle).text)      # noqa: E731
    return {"language": "nl", "po_reference": head("250101", "250101"), "version_hint": value(None), "supplier": head("S01", "S01"),
            "document_date": head("21-10-2026", "Datum"), "currency": head("EUR", "Valuta"), "incoterm": head("DAP Rotterdam", "DAP"),
            "capture_date": value(None), "lines": lines}


def honest_rows(printed):
    codes = {"1": "KM-1001", "2": "KM-1002", "3": "KM-1003"}
    return [(n, codes[n], printed[n][0], printed[n][1], printed[n][2], codes[n]) for n in ("1", "2", "3")]


def run_reading(tmp_path, madeup_out, name, path, answer, safe=True):
    d = deps(tmp_path / name, madeup_out, settings=SETTINGS.model_copy(update={"safety_mode": safe}))
    d = d.model_copy(update={"reader": llm_reader(Client(json.dumps(answer)))})
    case = open_upload_case(d.settings.cases_root, [path], "250101", "confirmation", NOW)
    return case, run_case(case, d), d


def rules(result):
    return {action.rule_id for action in result.actions}


def test_a_right_reading_closes_as_without_the_mode(tmp_path, madeup_out):
    path, printed = safe_set.own_document(tmp_path, "d")
    _, off, _ = run_reading(tmp_path, madeup_out, "off", path, reading(path, honest_rows(printed)), False)
    case, on, _ = run_reading(tmp_path, madeup_out, "on", path, reading(path, honest_rows(printed)))
    assert off.status == on.status == "closed" and not list(case.root.glob("steps/02_unproven.json"))


def test_a_value_that_stands_in_another_column_is_not_proven(tmp_path, madeup_out):
    path, printed = safe_set.own_document(tmp_path, "d", changes={"2": {"price": "12,70"}})
    rows = honest_rows(printed)
    rows[1] = ("2", "KM-1002", printed["2"][0], "12,50", printed["2"][2], "KM-1002")       # the order's price, cited on the row
    footer_path, _ = safe_set.own_document(tmp_path, "e", changes={"2": {"price": "12,70"}}, footer=["Prijslijst 12,50"])
    rows_footer = rows[:]
    case, result, _ = run_reading(tmp_path, madeup_out, "a", footer_path, reading(footer_path, rows_footer))
    assert result.status == "review"


def test_the_order_s_quantity_taken_from_the_position_column_is_s01(tmp_path, madeup_out):
    path, printed = safe_set.own_document(tmp_path, "d", rows=["1 KM-1001 Hydraulische slang 10 mm, 2 m 8 st 12,50 1 16-11-2026",
                                                              safe_set.row("2"), safe_set.row("3")])
    rows = honest_rows(printed)
    rows[0] = ("1", "KM-1001", "10", printed["1"][1], printed["1"][2], "KM-1001")        # the 10 of "10 mm"
    _, off, _ = run_reading(tmp_path, madeup_out, "off", path, reading(path, rows), False)
    case, on, _ = run_reading(tmp_path, madeup_out, "on", path, reading(path, rows))
    assert off.status == "closed" and on.status == "review" and "S01" in rules(on)
    assert json.loads((case.root / "steps" / "02_unproven.json").read_text(encoding="utf-8"))[0]["field"] == "quantity"


def test_a_line_left_out_is_s06_and_a_sentence_that_changes_a_line_is_s08(tmp_path, madeup_out):
    path, printed = safe_set.own_document(tmp_path, "d", rows=[safe_set.row("1"), "4 KM-9999 Montagepasta 1 st 9,95 1 16-11-2026",
                                                              safe_set.row("2"), safe_set.row("3")])
    _, result, _ = run_reading(tmp_path, madeup_out, "a", path, reading(path, honest_rows(printed)))
    assert result.status == "review" and "S06" in rules(result)
    path, printed = safe_set.own_document(tmp_path, "e", rows=[safe_set.row("1"), safe_set.row("2"), "Deze regel is niet leverbaar en vervalt.",
                                                              safe_set.row("3")])
    case, result, _ = run_reading(tmp_path, madeup_out, "b", path, reading(path, honest_rows(printed)))
    (action,) = [one for one in result.actions if one.rule_id == "S08"]
    assert "niet leverbaar" in action.reason


def test_a_line_that_stands_nowhere_is_s03(tmp_path, madeup_out):
    path, printed = safe_set.own_document(tmp_path, "d")
    answer = reading(path, honest_rows(printed))
    ghost = json.loads(json.dumps(answer["lines"][0]))
    ghost["line_id"] = "9"
    for name in ghost:
        if name != "line_id" and ghost[name]["text"] is not None:
            ghost[name] = value({"item_code": "ZZ-9", "quantity": "1", "unit": "st", "unit_price": "5,00", "delivery_date": "16-11-2026"}[name])
    answer["lines"].append(ghost)
    _, result, _ = run_reading(tmp_path, madeup_out, "a", path, answer)
    assert result.status == "review" and "S03" in rules(result) and not result.messages


def test_a_scan_is_one_point(tmp_path, madeup_out):
    path = safe_set.MADEUP / "MU05_conf.pdf"
    printed = {"language": "nl", "po_reference": value("250105"), "version_hint": value(None), "supplier": value("S05"), "document_date": value(None),
               "currency": value("EUR"), "incoterm": value(None), "capture_date": value(None),
               "lines": [{"line_id": "1", "item_code": value("KM-0501"), "description": value(None), "quantity": value("1"), "unit": value("st"),
                          "unit_price": value("1,00"), "price_basis": value(None), "discount_pct": value(None), "net_price": value(None),
                          "delivery_date": value("16-11-2026")}]}
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"safety_mode": True}))
    d = d.model_copy(update={"reader": llm_reader(Client(json.dumps(printed)))})
    case = open_upload_case(d.settings.cases_root, [path], "250105", "confirmation", NOW)
    result = run_case(case, d)
    assert [one.rule_id for one in result.actions].count("S05") == 1


def test_the_safety_check_replays_a_case_of_the_reading_path(tmp_path, madeup_out):
    path, printed = safe_set.own_document(tmp_path, "d", rows=["1 KM-1001 Hydraulische slang 10 mm, 2 m 8 st 12,50 1 16-11-2026",
                                                              safe_set.row("2"), safe_set.row("3")])
    rows = honest_rows(printed)
    rows[0] = ("1", "KM-1001", "10", printed["1"][1], printed["1"][2], "KM-1001")
    case, result, d = run_reading(tmp_path, madeup_out, "a", path, reading(path, rows), False)
    assert result.status == "closed"
    report = safety_check.trial(d.settings, days=30, now=NOW + timedelta(days=1))
    (row,) = report.rows
    assert row.judged and row.comes_to_buyer and "S01" in row.rules


@pytest.mark.parametrize("field,text", [("currency", "USD"), ("incoterm", "EXW Rotterdam")])
def test_a_second_currency_or_delivery_term_on_the_page_goes_to_the_buyer(tmp_path, madeup_out, field, text):
    label = {"currency": "Factuurvaluta: USD", "incoterm": "Leveringsconditie: EXW Rotterdam"}[field]
    path, printed = safe_set.own_document(tmp_path, "d", footer=[label])
    _, off, _ = run_reading(tmp_path, madeup_out, "off", path, reading(path, honest_rows(printed)), False)
    _, on, _ = run_reading(tmp_path, madeup_out, "on", path, reading(path, honest_rows(printed)))
    assert off.status == "closed" and on.status == "review" and "S01" in rules(on), on.actions
