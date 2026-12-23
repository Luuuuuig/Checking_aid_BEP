"""Closing a case in the safe mode: another order's document writes nothing (rule S02), and the supplier is not asked about a line the AI service
invented (rule S03)."""
import pytest

from aid.review.app import NotOnPage, decide
from aid.review.close import ask_now, close_case
from aid.review.effects import approval_needed, sentences
from aid.review.facts_data import load_data
from aid.review.i18n import STRINGS, reason_label
from aid.review.page import decision_text
from aid.tests import safe_set
from aid.tests.conftest import deps
from aid.tests.test_safe_order_check import pdf
from aid.tests.test_safe_pipeline import SETTINGS, run


def other_order(tmp_path, madeup_out):
    """The confirmation of order 250101 filed with a case of order 250105 that prints another price, so that there is something to take over."""
    path = safe_set.MADEUP / "MU02_conf.pdf"
    form = safe_set.perfect("MU02")
    for n, entry in enumerate(form["lines"]):
        entry["po_line"] = str(n + 1)
    case, result, _ = run(tmp_path, madeup_out, "o", path, "250101", form, True)
    assert result.actions[0].rule_id == "S02" and result.review_items
    return case, result


def test_another_orders_document_writes_nothing_also_when_taken_over(tmp_path, madeup_out):
    case, result = other_order(tmp_path, madeup_out)
    d = deps(tmp_path / "c", madeup_out, settings=SETTINGS.model_copy(update={"safety_mode": True}))
    for item in result.review_items:
        decide(case, item.item_id, "confirm", article_update=True)
    after = close_case(case, d)
    assert after.write_entries == [] and after.messages == [] and after.status == "closed", (after.status, after.write_entries, after.error)


def test_the_page_says_that_nothing_is_written(tmp_path, madeup_out):
    case, result = other_order(tmp_path, madeup_out)
    data = load_data(case)
    for language in ("nl", "en"):
        for item_id in data.items:
            said = sentences(data, item_id, STRINGS[language], language, None, True)
            if said["confirm"] != STRINGS[language]["effect_same"]:
                assert said["confirm"] == said["confirm+article"] == STRINGS[language]["effect_other_order"]
        assert "Exact" in reason_label(result.actions[0].reason, STRINGS[language])
    assert not approval_needed(data, {item_id: {"decision": "confirm"} for item_id in data.items}, True)


def invented(tmp_path, madeup_out):
    """Order 250101 as confirmed, with an extra line in the answer that stands nowhere on the page."""
    form = safe_set.honest(safe_set.printed_of({}))
    form["lines"].append(form["lines"][2] | {"po_line": None, "status": "extra", "item_code": "ZZ-9999", "confirmation_text": "9 ZZ-9999 verzonnen",
                                             "unit_price": {"value": "99.00", "printed": "99,00"}})
    rows = [*safe_set.HEAD, "1 KM-1001 Hydraulische slang 10 mm, 2 m 10 st 12,50 1 16-11-2026", "2 KM-1002 Klephuis DN25 4 st 12,50 1 16-11-2026",
            "3 KM-1003 O-ringset 6 st 12,50 1 16-11-2026"]
    case, result, _ = run(tmp_path, madeup_out, "i", pdf(tmp_path / "i.pdf", rows), "250101", form, True)
    assert any(action.rule_id == "S03" for action in result.actions), [a.reason for a in result.actions]
    return case, result


def test_the_supplier_is_not_asked_about_an_invented_line(tmp_path, madeup_out):
    case, result = invented(tmp_path, madeup_out)
    data = load_data(case)
    theirs = [item_id for item_id, (_, finding) in data.items.items() if finding is not None and "4" in finding.doc_line_ids]
    assert theirs
    d = deps(tmp_path / "c", madeup_out, settings=SETTINGS.model_copy(update={"safety_mode": True}))
    askable = ask_now(case, d).askable
    for item_id in theirs:
        assert item_id not in askable
        with pytest.raises(NotOnPage):
            decide(case, item_id, "ask")
        said, saved = decision_text(case, item_id, "ask", False, "nl")
        assert not saved and said == STRINGS["nl"]["s03_nothing_asked"]
