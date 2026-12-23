"""The safe mode's rule S06: a row of the confirmation that no entry of the answer read sends the whole case to the buyer."""
import json

import pytest

from aid.review.i18n import STRINGS, reason_label
from aid.safe_mode import unread_reason
from aid.tests import safe_set
from aid.tests.test_safe_pipeline import run

PRINTED = safe_set.printed_of({})
ROWS = [safe_set.row(n, *PRINTED[n]) for n in "123"]
ADDED = "4 KM-1009 Afdichtring 5 st 3,00 1 16-11-2026"
SENTENCE = "Daarnaast leveren wij 5 st van KM-1009 voor EUR 3,00 op 16-11-2026."


@pytest.fixture(scope="module")
def the_set(tmp_path_factory):
    return safe_set.build(tmp_path_factory.mktemp("own"))


def go(tmp_path, madeup_out, lines=ROWS, pages=None, form=None, name="c", safe=True):
    """The case of a confirmation of 250101 with these lines under the usual head, answered as a model that copies rows 1 to 3 does."""
    pages = pages or [[*safe_set.HEAD, *lines]]
    path = safe_set.pdf(tmp_path / f"{name}.pdf", pages=pages)
    case, result, _ = run(tmp_path, madeup_out, name, path, "250101", form or safe_set.honest(PRINTED), safe)
    return case, result


def rules(result) -> list:
    return [action.rule_id for action in result.actions]


@pytest.mark.parametrize("mode", ["values", "texts", "quote"])
def test_the_line_the_supplier_added_to_mu18_stops_the_case(tmp_path, madeup_out, the_set, mode):
    name, path, number, form, extra = next(one for one in the_set[1] if one[0] == f"WM-MU18-{mode}")
    case, result, _ = run(tmp_path, madeup_out, "mu18", path, number, form, True, extra=extra)
    assert result.status == "review" and "S06" in rules(result) and result.write_entries == [] and result.messages == []
    reason = next(action.reason for action in result.actions if action.rule_id == "S06")
    assert "KM-1803" in reason
    for language in ("nl", "en"):
        assert "KM-1803" in reason_label(reason, STRINGS[language]) and STRINGS[language]["reason_help:row of the confirmation not read: *"]


@pytest.mark.parametrize("added", [ADDED, SENTENCE])
def test_an_added_line_as_a_row_and_as_a_sentence(tmp_path, madeup_out, added):
    _, result = go(tmp_path, madeup_out, [*ROWS, "Met vriendelijke groet", added])
    assert rules(result) == ["S06"] and result.status == "review" and "KM-1009" in result.actions[0].reason


def test_an_added_line_on_page_two_and_two_added_lines_give_one_point(tmp_path, madeup_out):
    _, result = go(tmp_path, madeup_out, pages=[[*safe_set.HEAD, *ROWS], ["Vervolg van de orderbevestiging", ADDED]], name="two_pages")
    assert rules(result) == ["S06"]
    _, result = go(tmp_path, madeup_out, [*ROWS, "Met vriendelijke groet", ADDED, ADDED.replace("KM-1009", "KM-1010")], name="two")
    assert rules(result) == ["S06"] and result.actions[0].reason.endswith("(+1)")


def test_a_table_without_dates_counts_a_row_with_code_quantity_and_price(tmp_path, madeup_out):
    head = [*safe_set.HEAD[:-1], "Pos Artikel Omschrijving Aantal Eenheid Prijs", "Leverdatum voor alle regels: 16-11-2026"]
    lines = [row.rsplit(" 1 ", 1)[0] for row in ROWS]
    form = safe_set.honest(PRINTED)
    for entry, line in zip(form["lines"], lines):
        entry["confirmation_text"] = line
    _, result = go(tmp_path, madeup_out, pages=[[*head, *lines, "Verder", "4 KM-1009 Afdichtring 5 st 3,00"]], form=form)
    assert "S06" in rules(result)


def test_what_does_not_count(tmp_path, madeup_out):
    terms = ["Algemene voorwaarden", "Voorbeeld: 5 st KM-1009 tegen EUR 3,00 op 16-11-2026."]
    _, result = go(tmp_path, madeup_out, pages=[[*safe_set.HEAD, *ROWS], terms], name="terms")
    assert result.status == "closed", rules(result)
    _, result = go(tmp_path, madeup_out, pages=[[*safe_set.HEAD, *ROWS], ["Overzicht", *ROWS]], name="overview")
    assert result.status == "closed", rules(result)
    under = [ROWS[0], "art. KM-1001-A netto 10 st 11,00 16-11-2026", *ROWS[1:]]
    _, result = go(tmp_path, madeup_out, under, name="block")
    assert "S06" not in rules(result)
    short = [*ROWS, "Met vriendelijke groet", "Transportkosten 45,00 16-11-2026", "Totaal 20 st 250,00"]
    _, result = go(tmp_path, madeup_out, short, name="charges")
    assert "S06" not in rules(result)


def test_your_order_above_our_confirmation_is_no_unread_row_and_an_unread_confirmed_row_is(tmp_path, madeup_out):
    late = safe_set.printed_of({n: {"date": "20-12-2026"} for n in "123"})
    ours = [safe_set.row(n, *late[n]) for n in "123"]
    _, result = go(tmp_path, madeup_out, ["Uw bestelling:", *ROWS, "Onze bevestiging:", *ours], form=safe_set.honest(late), name="ours")
    assert "S06" not in rules(result), rules(result)
    _, result = go(tmp_path, madeup_out, ["Uw bestelling:", *ROWS, "Onze bevestiging:", *ours], name="asked")
    assert "S06" in rules(result)


def test_a_line_the_answer_calls_missing_is_the_reason_of_i01_alone(tmp_path, madeup_out):
    form = safe_set.honest(PRINTED)
    form["lines"][2] = safe_set.entry("3", None, status="missing")
    _, result = go(tmp_path, madeup_out, form=form)
    assert "I01" in rules(result) and "S06" not in rules(result)


def test_a_scan_keeps_s05_alone(tmp_path, madeup_out):
    path = safe_set.MADEUP / "MU05_conf.pdf"
    _, result, _ = run(tmp_path, madeup_out, "scan", path, "250105", safe_set.perfect("MU05"), True)
    assert rules(result) == ["S05"]


def test_with_the_setting_off_nothing_changes(tmp_path, madeup_out):
    case, result = go(tmp_path, madeup_out, [*ROWS, "Met vriendelijke groet", ADDED], safe=False)
    record = json.loads((case.root / "steps" / "02_order_check.json").read_text(encoding="utf-8"))
    assert result.status == "closed" and "unread_rows" not in record and "safety_mode" not in record


def test_the_reason_holds_one_row_cut_and_without_bars():
    reason = unread_reason(["KM-1009 | " + "x" * 200, "tweede"])
    text = reason.split(": ", 1)[1]
    assert "|" not in text and text.endswith("(+1)") and len(text) <= 90 + len(" (+1)")
    assert reason_label(reason, STRINGS["en"]).startswith("A line on the confirmation that the AI service did not name: KM-1009 /")
    assert reason_label(unread_reason(["KM-1009"]), STRINGS["nl"]) == "Een regel op de bevestiging die de AI-dienst niet noemde: KM-1009"
