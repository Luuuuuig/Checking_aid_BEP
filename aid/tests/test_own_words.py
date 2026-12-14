"""Tests of aid/own_words.py: a free-text PO line and the document line that answers it in the supplier's own words."""
import pytest

from aid.comparison import compare
from aid.decider import MIN_CONFIDENCE, Decision, DecisionAnswer, NoDecider
from aid.matching import match_lines
from aid.own_words import FREE_TEXT_CODES, pair_own_words
from aid.readers.price_basis import fill_po_basis
from aid.tests.fakes import FakeDecider, confirmation, line, po

DAY = "2027-02-03"


def order(*more):
    """A made-up PO: an article, a free-text line (INK) for work on site, and what `more` adds."""
    return po([line("KM-7001", "40", "3.38", desc="Spiraalboor HSS 4 mm", date=DAY, unit="pc", basis="1"),
               line("INK", "1", "250.00", desc="Montage en inbedrijfstelling op locatie", date=DAY, unit="pc", basis="1"), *more], currency="EUR")


def answer(*more, price: str = "250.00"):
    """The supplier's answer: the article under its code, the free-text line in the supplier's own words under its own number."""
    return confirmation([line("KM-7001", "40", "3.38", desc="HSS twist drill 4 mm", date=DAY, unit="pc", basis="1"),
                         line("SRV-2210", "1", price, desc="On-site installation and commissioning", date=DAY, unit="pc", basis="1"), *more],
                        currency="EUR")


class Chooser:
    """A decider that answers each question by the document line's own code: {code: (choice, confidence)}; None for any other."""
    name = "chooser"

    def __init__(self, answers: dict[str, tuple[str | None, float]]):
        self.answers, self.decisions = answers, []

    def decide(self, d: Decision) -> DecisionAnswer:
        self.decisions.append(d)
        choice, confidence = self.answers.get(d.context["document_line"]["item_code"], (None, 0.0))
        return DecisionAnswer(choice=choice, confidence=confidence, rationale="the chooser's rationale", source=self.name)


def test_the_rules_leave_a_free_text_line_missing_and_its_answer_extra():
    """What aid/matching.py does with the two lines, also with a decider that would pair them: it is not asked."""
    decider = FakeDecider("2", 1.0)
    match = match_lines(answer(), order(), decider)
    assert (match.unmatched_po, match.extra_doc, decider.decisions) == (["2"], ["2"], [])


def test_the_decider_pairs_a_free_text_line_with_the_line_in_the_supplier_s_own_words():
    """The finding of 7 December 2026. The decider is asked about the extra document line, with the unanswered free-text PO line
    as its only option; its choice makes the two one pair, which the comparison then compares as any other."""
    doc, ordered = answer(), order()
    decider = FakeDecider("2", 0.95)
    match = pair_own_words(match_lines(doc, ordered, NoDecider()), doc, ordered, decider)
    assert (match.unmatched_po, match.extra_doc) == ([], [])
    assert [(pair.po_line_ids, pair.doc_line_ids, pair.basis, pair.confidence, pair.kind) for pair in match.pairs][-1] == (
        ["2"], ["2"], "model", 0.95, "matched")
    [asked] = decider.decisions
    assert (asked.kind, asked.options, asked.context["own_words"]) == ("line_match", ["2"], True)
    assert asked.context["document_line"] == {"item_code": "SRV-2210", "description": "On-site installation and commissioning",
                                              "quantity": "1", "unit": "pc", "unit_price": "250.00"}
    [candidate] = asked.context["candidates"]
    assert {key: candidate[key] for key in ("line_id", "item_code", "description", "quantity", "unit", "unit_price")} == {
        "line_id": "2", "item_code": "INK", "description": "Montage en inbedrijfstelling op locatie", "quantity": "1", "unit": "pc",
        "unit_price": "250.00"}
    findings = compare(match, doc, fill_po_basis(ordered)[0], "confirmation")
    assert findings.flags == [] and findings.uncompared == []
    assert sorted({(m.field, tuple(m.po_line_ids)) for m in findings.matches if m.po_line_ids == ["2"]}) == [
        (field, ("2",)) for field in ("delivery_date", "line_presence", "price", "quantity", "unit")]


def test_a_pair_the_decider_made_is_compared_and_a_difference_in_it_is_flagged():
    """The pair is never accepted on the decider's word: a price that differs in it is a difference."""
    doc, ordered = answer(price="275.00"), order()
    match = pair_own_words(match_lines(doc, ordered, NoDecider()), doc, ordered, FakeDecider("2", 1.0))
    findings = compare(match, doc, fill_po_basis(ordered)[0], "confirmation")
    assert [(flag.field, flag.po_line_ids, flag.po_value.value, flag.doc_value.value) for flag in findings.flags] == [
        ("price", ["2"], "250.00", "275.00")]


@pytest.mark.parametrize("choice,confidence", [(None, 1.0), ("2", MIN_CONFIDENCE - 0.01), ("1", 1.0), ("9", 1.0)])
def test_no_choice_a_low_confidence_or_a_choice_outside_the_options_leaves_the_lines_for_the_buyer(choice, confidence):
    doc, ordered = answer(), order()
    before = match_lines(doc, ordered, NoDecider())
    assert pair_own_words(before, doc, ordered, FakeDecider(choice, confidence)) is before


def test_a_missing_article_is_never_paired_with_another_line():
    """A PO line with an article code of its own that the confirmation leaves out stays missing, and the line that stands in its
    place stays extra: the decider is not asked, so an article replaced by another one is never paired away."""
    ordered = po([line("KM-7001", "40", "3.38", desc="Spiraalboor HSS 4 mm", date=DAY, unit="pc", basis="1"),
                  line("KM-7002", "4", "72.87", desc="Frees HM 12 mm", date=DAY, unit="pc", basis="1")], currency="EUR")
    doc = confirmation([line("KM-7001", "40", "3.38", desc="HSS twist drill 4 mm", date=DAY, unit="pc", basis="1"),
                        line("GT-90412", "4", "72.87", desc="Carbide drill 12 mm", date=DAY, unit="pc", basis="1")], currency="EUR")
    decider = FakeDecider("2", 1.0)
    before = match_lines(doc, ordered, NoDecider())
    assert (before.unmatched_po, before.extra_doc) == (["2"], ["2"])
    assert pair_own_words(before, doc, ordered, decider) is before and decider.decisions == []


def test_only_the_free_text_lines_are_offered_and_each_extra_line_is_asked_once():
    """Two free-text lines and a missing article, against two lines in the supplier's own words and a line that was not ordered:
    the options are the two free-text lines only; the line not ordered stays extra and the missing article stays missing."""
    ordered = order(line("INK", "2", "40.00", desc="Voorrijkosten monteur", date=DAY, unit="pc", basis="1"),
                    line("KM-7009", "8", "91.64", desc="Frees HM 3 mm", date=DAY, unit="pc", basis="1"))
    doc = answer(line("SRV-0101", "2", "40.00", desc="Call-out charge engineer", date=DAY, unit="pc", basis="1"),
                 line("GT-55555", "5", "12.00", desc="Cutting fluid 1 l", date=DAY, unit="pc", basis="1"))
    decider = Chooser({"SRV-2210": ("2", 0.9), "SRV-0101": ("3", 0.85), "GT-55555": (None, 0.9)})
    match = pair_own_words(match_lines(doc, ordered, NoDecider()), doc, ordered, decider)
    assert [decision.options for decision in decider.decisions] == [["2", "3"]] * 3
    assert sorted((pair.po_line_ids, pair.doc_line_ids, pair.basis) for pair in match.pairs)[1:] == [(["2"], ["2"], "model"), (["3"], ["3"], "model")]
    assert (match.unmatched_po, match.extra_doc) == (["4"], ["4"])


def test_two_document_lines_that_choose_one_free_text_line_are_both_left_for_the_buyer():
    doc, ordered = answer(line("SRV-0101", "1", "250.00", desc="Installation on site", date=DAY, unit="pc", basis="1")), order()
    before = match_lines(doc, ordered, NoDecider())
    assert pair_own_words(before, doc, ordered, Chooser({"SRV-2210": ("2", 0.9), "SRV-0101": ("2", 0.9)})) is before


def test_a_match_without_such_lines_asks_nothing_and_another_code_can_be_named():
    doc = confirmation([line("KM-7001", "40", "3.38", desc="HSS twist drill 4 mm", date=DAY, unit="pc", basis="1")], currency="EUR")
    ordered = po([line("KM-7001", "40", "3.38", desc="Spiraalboor HSS 4 mm", date=DAY, unit="pc", basis="1")], currency="EUR")
    decider = FakeDecider("1", 1.0)
    before = match_lines(doc, ordered, NoDecider())
    assert pair_own_words(before, doc, ordered, decider) is before and decider.decisions == []
    assert FREE_TEXT_CODES == ("INK",)
    doc, ordered = answer(), order()
    before = match_lines(doc, ordered, NoDecider())
    assert pair_own_words(before, doc, ordered, decider, codes=("VRIJ",)) is before and decider.decisions == []     # INK is no free-text code here
    assert pair_own_words(before, doc, ordered, FakeDecider("2", 1.0), codes=("ink",)).unmatched_po == []           # a code in any case
