"""The judge of the scans (total_disagrees) also looks at a PDF with a text layer in the safe mode: a total higher than the lines is a clear
contradiction; a document that prints no total, or whose VAT or subtotals explain it, is never judged."""
import json

import pytest

from aid.tests import safe_set
from aid.tests.test_safe_pipeline import run

AMOUNTS = {"1": "125,00", "2": "50,00", "3": "75,00"}


def document(folder, name, footer):
    rows = [safe_set.row(n, total=AMOUNTS[n]) for n in ("1", "2", "3")]
    path, _ = safe_set.own_document(folder, name, footer=footer, rows=rows)
    return path


def form():
    return safe_set.honest(safe_set.printed_of({}))


@pytest.mark.parametrize("name,footer,judged", [
    ("surcharge", ["Mindermengentoeslag 35,00", "Totaal 285,00"], True),
    ("above", ["Totaal 300,00"], True),
    ("equal", ["Totaal 250,00"], False),
    ("vat", ["Totaal excl. BTW 250,00", "BTW 21% 52,50", "Totaal incl. BTW 302,50"], False),
    ("none", [], False),
    ("subtotal", ["Subtotaal 250,00", "Verzendkosten 35,00", "Totaal 285,00"], False)])
def test_a_text_confirmation_with_a_total_that_does_not_fit_goes_to_the_buyer(tmp_path, madeup_out, name, footer, judged):
    path = document(tmp_path, name, footer)
    case, result, _ = run(tmp_path, madeup_out, name, path, "250101", form(), True)
    step = case.root / "steps" / "02_total_disagrees.json"
    if name == "surcharge":                          # the total is right with the surcharge in it: the surcharge itself is the point (S08)
        assert result.status == "review" and any(one.rule_id == "S08" and "Mindermengentoeslag" in one.reason for one in result.actions)
    elif judged:
        assert result.status == "review" and result.actions[0].rule_id == "C03" and result.actions[0].reason.startswith("lines do not add up")
        assert json.loads(step.read_text(encoding="utf-8"))["text_layer"] is True
    else:
        assert not step.exists() and (name == "subtotal" or result.status == "closed")


def test_without_the_mode_a_text_confirmation_is_not_judged_and_a_scan_record_is_as_before(tmp_path, madeup_out):
    path = document(tmp_path, "off", ["Mindermengentoeslag 35,00", "Totaal 285,00"])
    case, result, _ = run(tmp_path, madeup_out, "off", path, "250101", form(), False)
    assert result.status == "closed" and not (case.root / "steps" / "02_total_disagrees.json").exists()
