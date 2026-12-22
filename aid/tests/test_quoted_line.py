"""Tests of the check of a quoted line and of a value's own text (aid/readers/supplier_llm.py, "Checking the sources", and find_source
in aid/readers/pdf_text.py). The AI service once quoted line 8 of MU10 with "5%" where the text layer prints "5 %", and gave the
discount's text as "5%"; every value of line 1 became unsure and the buyer got five points "match uncertain" in place of one point
"price above threshold". White space in a quoted line does not matter, nor a space between a digit and a percent sign in a value's own
text. Made-up data only; the AI service is a stand-in client, and nothing leaves the PC."""
import json

from aid.pipeline import run_case
from aid.readers.llm_client import LlmResponse, RecordedClient
from aid.readers.pdf_text import TextLine, find_source
from aid.readers.supplier_llm import _stands_where_cited, read_supplier_document, reading_request
from aid.schema import DocLine, DocValue, SourceRef
from aid.sources.upload import open_upload_case
from aid.tests.conftest import REPO_ROOT, deps

RECORDED = REPO_ROOT / "aid" / "tests" / "fixtures" / "recorded"
FIELDS = [name for name, field in DocLine.model_fields.items() if field.annotation is DocValue]
PRINTED = "1 KM-0101 Rückschlagventil DN20 6 Stk 20,00 1 5 % 16.11.2026"       # line 8 of MU10_conf.pdf, as its text layer gives it
QUOTED = "1 KM-0101 Rückschlagventil DN20 6 Stk 20,00 1 5% 16.11.2026"         # the same line as the service quoted it


class StandIn:
    """A stand-in for the AI service: it answers every request with the given text and calls no model."""
    name = "stand-in"

    def __init__(self, answer: str):
        self.answer = answer

    def complete(self, req):
        return LlmResponse(text=self.answer, model="stand-in-model", input_tokens=1, output_tokens=1, seconds=0.0)


def recorded_answer(madeup_out) -> dict:
    """The recorded answer of the tests to the reading of MU10_conf.pdf."""
    return json.loads(RecordedClient(RECORDED).complete(reading_request(madeup_out / "MU10_conf.pdf")).text)


def quoting_line_1(answer: dict, quote: str, discount: str) -> str:
    """The answer with every source of line 1 quoting `quote` and the discount's text `discount`."""
    row = answer["lines"][0]
    for name in FIELDS:
        if row[name]["source"] is not None:
            row[name]["source"]["text"] = quote
    row["discount_pct"]["text"] = discount
    return json.dumps(answer)


def read(madeup_out, answer: str):
    return read_supplier_document(madeup_out / "MU10_conf.pdf", StandIn(answer))[0]


def run(tmp_path, madeup_out, client):
    d = deps(tmp_path, madeup_out)
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU10_conf.pdf"], "250110", "confirmation", d.clock())
    reader = lambda path, kind: read_supplier_document(path, client, kind)
    return run_case(c, d.model_copy(update={"reader": reader}))


def outcome(r) -> tuple:
    return (r.status, [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions], [(m["rule_id"], m["template"]) for m in r.messages],
            [(e.rule_id, e.op.kind, e.status) for e in r.write_entries], [(i.finding_id, i.reason) for i in r.review_items])


# --- a quote without the space before the percent sign, from the reading to the actions ---

def test_the_recorded_answer_quotes_the_line_as_printed(madeup_out):
    """The ground of the tests below: the recorded answer quotes line 8 with the space, as the text layer prints it."""
    row = recorded_answer(madeup_out)["lines"][0]
    assert row["item_code"]["source"] == {"page": 1, "line": 8, "text": PRINTED} and row["discount_pct"]["text"] == "5 %"


def test_a_quote_without_the_space_before_the_percent_sign_leaves_line_1_certain(madeup_out):
    doc = read(madeup_out, quoting_line_1(recorded_answer(madeup_out), QUOTED, "5%"))
    first = doc.lines[0]
    assert first.item_code.source.text == QUOTED and first.discount_pct.text == "5%"
    assert [name for name in FIELDS if getattr(first, name).uncertain] == []
    assert (first.item_code.value, first.discount_pct.value) == ("KM-0101", "5")


def test_the_live_case_gives_the_actions_of_the_recorded_answer(tmp_path, madeup_out):
    """Through the pipeline, the answer with the quote as the service once gave it gives what the recorded answer gives: one action,
    rule R05 "price above threshold", on line 1, and no "match uncertain"."""
    recorded = run(tmp_path / "recorded", madeup_out, RecordedClient(RECORDED))
    live = run(tmp_path / "live", madeup_out, StandIn(quoting_line_1(recorded_answer(madeup_out), QUOTED, "5%")))
    assert outcome(live) == outcome(recorded)
    assert [a.rule_id for a in live.actions] == ["R05"]
    flags = {flag.flag_id: flag for flag in live.findings.flags}
    assert [(flags[i].field, flags[i].po_line_ids) for i in live.actions[0].finding_ids] == [("price", ["1"])]
    assert "match uncertain" not in {item.reason for item in live.review_items}
    assert "match uncertain" not in json.dumps([a.reason for a in live.actions])


# --- the quoted line ---

def test_a_quote_with_another_character_leaves_the_values_of_its_line_unsure(madeup_out):
    """One digit changed ("20,00" quoted as "21,00"): not the line, so every value of line 1 is unsure."""
    doc = read(madeup_out, quoting_line_1(recorded_answer(madeup_out), PRINTED.replace("20,00", "21,00"), "5 %"))
    first = doc.lines[0]
    assert all(getattr(first, name).uncertain for name in FIELDS if getattr(first, name).value is not None)
    assert not any(getattr(doc.lines[1], name).uncertain for name in FIELDS)


def test_a_quote_of_white_space_only_finds_nothing():
    lines = [TextLine(page=1, line=1, text="Datum: 22.10.2026", x0=50.0, top=60.0)]
    assert find_source(lines, 1, " ") is None and find_source(lines, 1, " \t\n ") is None and find_source(lines, 1, "") is None


def test_a_quote_with_spaces_added_removed_or_doubled_finds_the_line():
    lines = [TextLine(page=1, line=n, text=text, x0=50.0, top=60.0 + 15 * n)
             for n, text in enumerate(["Pos Artikel-Nr. Bezeichnung", PRINTED], 1)]
    for quote in (QUOTED, "1 KM-0101 Rückschlagventil DN 20 6 Stk 20,00 1 5 % 16.11.2026", "1KM-0101Rückschlagventil DN20",
                  "1  KM-0101   Rückschlagventil  DN20", " 5 %16.11. 2026 ", "Stk\t20,00 1"):
        assert find_source(lines, 1, quote) is lines[1], quote
    assert find_source(lines, 1, "PosArtikel-Nr.") is lines[0]


def test_a_quote_reads_case_and_composed_letters_as_before():
    lines = [TextLine(page=1, line=1, text="1 KM-0101 Rückschlagventil DN20", x0=50.0, top=60.0)]   # "u" and a combining diaeresis
    assert find_source(lines, 1, "km-0101 RÜCKSCHLAGVENTIL dn20") is lines[0]
    assert find_source(lines, 1, "km-0101RÜCKSCHLAGVENTILdn20") is lines[0]
    assert find_source(lines, 1, "km-0101 Ruckschlagventil") is None            # a letter without its mark is another letter


# --- the value's own text ---

def text_lines(*texts: str) -> list[TextLine]:
    return [TextLine(page=1, line=n, text=text, x0=50.0, top=60.0 + 15 * n) for n, text in enumerate(texts, 1)]


def stands(text: str, line: int, lines: list[TextLine]) -> bool:
    return _stands_where_cited(text, SourceRef(page=1, line=line, text=lines[line - 1].text), lines)


def test_a_space_between_a_digit_and_a_percent_sign_does_not_matter_either_way():
    spaced, joined = text_lines(PRINTED), text_lines(PRINTED.replace("5 %", "5%"))
    assert stands("5%", 1, spaced) and stands("5 %", 1, spaced)
    assert stands("5 %", 1, joined) and stands("5%", 1, joined)


def test_two_numbers_side_by_side_never_count_as_one():
    lines = text_lines(PRINTED)
    assert not stands("15%", 1, lines) and not stands("15 %", 1, lines)
    assert not stands("2000", 1, lines) and not stands("16112026", 1, lines)


def test_a_quantity_that_is_not_on_the_cited_line_or_its_neighbours_stays_unsure():
    lines = text_lines("S10", "Datum: 22.10.2026", "Pos Artikel-Nr.", PRINTED, "2 KM-0102 Kugellager 6204 10 Stk 4,10 1 16.11.2026")
    assert stands("6", 4, lines) and not stands("7", 4, lines)
    assert not stands("22.10.2026", 4, lines)                                  # two lines up
    assert not stands("6 %", 4, lines) and not stands("5", 1, lines)


def test_a_value_wrapped_over_two_lines_still_stands():
    lines = text_lines("1 KM-9901 Hydraulische slang", "10 mm, 2 m 4 st")
    assert stands("Hydraulische slang 10 mm, 2 m", 1, lines) and stands("Hydraulische slang 10 mm, 2 m", 2, lines)
    assert stands("Hydraulische  slang\n10 mm, 2 m", 1, lines)
    assert not stands("Hydraulischeslang 10 mm, 2 m", 1, lines)               # a value's own spaces still count


def test_only_a_space_between_a_digit_and_a_percent_sign_is_let_go():
    """A space before another sign after a digit still counts, and so does a space before a percent sign after a letter."""
    assert not stands("20,00€", 1, text_lines("6 Stk 20,00 € netto")) and not stands("1-5", 1, text_lines("Pos 1 -5 Stk"))
    assert not stands("16.11.2026", 1, text_lines("Liefertermin 16 .11.2026"))
    assert not stands("netto%", 1, text_lines("Rabatt netto % 5"))


def test_the_value_keeps_its_case_and_its_cited_line_must_be_on_the_page():
    lines = text_lines(PRINTED)
    assert stands("KM-0101", 1, lines) and not stands("km-0101", 1, lines)
    assert not _stands_where_cited("6", SourceRef(page=1, line=2, text=PRINTED), lines)       # line 2 is not on the page
