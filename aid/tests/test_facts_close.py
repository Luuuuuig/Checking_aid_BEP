"""Tests of the answer of a close with open points (point 9 of the facts round): how many are left, not only the status word."""
from aid.review.app import decide
from aid.review.page import close_text
from aid.tests.conftest import deps
from aid.tests.test_review import run


def test_a_close_with_open_points_says_how_many_are_left(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU06", "250106")                     # three points
    assert close_text(c, d, "nl") == ("De zaak blijft ter beoordeling: nog 3 punten te besluiten.", True)
    decide(c, "RI1", "keep")
    decide(c, "RI2", "keep")
    assert close_text(c, d, "en") == ("The case stays in review: 1 point still to decide.", True)
    decide(c, "RI3", "keep")
    assert close_text(c, d, "nl")[0].startswith("De zaak is nu: afgesloten")


def test_a_close_that_leaves_the_case_in_review_for_another_reason_keeps_its_words(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU06", "250106")
    for item in ("RI1", "RI2", "RI3"):
        decide(c, item, "unresolved")
    assert close_text(c, d, "nl") == ("De zaak is nu: ter beoordeling.", True)
