"""Tests of what the aid would have done without the rule of a new or marked supplier (aid/review/verdict.py)."""
from datetime import timedelta

from aid.review.facts_data import load_data
from aid.review.i18n import STRINGS
from aid.review.verdict import verdicts
from aid.tests.conftest import deps
from aid.tests.test_review import NEW_SUPPLIER, NOW, run

TODAY = NEW_SUPPLIER


def said(tmp_path, madeup_out, name, po, language="nl", settings=NEW_SUPPLIER, minutes=0):
    """The verdicts of a made-up case by item: (in few words, as a whole sentence)."""
    d = deps(tmp_path, madeup_out, settings=settings)
    c, _ = run(d, madeup_out, name, po, now=NOW + timedelta(minutes=minutes))
    return verdicts(load_data(c), TODAY, STRINGS[language], language)


def test_a_price_the_aid_would_have_taken_says_so(tmp_path, madeup_out):
    found = said(tmp_path, madeup_out, "MU08", "250108")
    assert list(found.values()) == [("Nieuwe leverancier. Anders had de assistent dit zelf overgenomen.",
                                     "Zonder deze regel had de assistent de nieuwe prijs zelf overgenomen: het verschil blijft binnen 2 % en 25,00 per regel.")]


def test_a_difference_that_would_have_come_to_the_buyer_names_the_reason(tmp_path, madeup_out):
    assert said(tmp_path, madeup_out, "MU07", "250107") == {"RI1": (
        "Nieuwe leverancier. Ook anders kwam dit bij u: prijsverschil boven de drempel.", "Ook zonder deze regel was dit bij u gekomen: Prijsverschil boven de drempel.")}
    assert said(tmp_path, madeup_out, "MU15", "250115", "en", minutes=1)["RI1"].whole == (
        "Even without this rule this would have come to you: Delivery date later than the lead time plus the margin.")


def test_a_question_the_aid_would_have_asked_names_the_supplier(tmp_path, madeup_out):
    found = said(tmp_path, madeup_out, "MU12", "250112", minutes=2)
    assert "RI1" in found and all(v.whole.startswith(("Zonder deze regel had de assistent S12 hierover gemaild", "Ook zonder")) for v in found.values())


def test_a_case_without_a_difference_says_there_is_none(tmp_path, madeup_out):
    [only] = said(tmp_path, madeup_out, "MU01", "250101", minutes=3).values()
    assert only.whole.startswith("De assistent vond geen verschillen (") and only.whole.endswith("Dit punt staat er alleen omdat de leverancier nieuw is.")
    assert only.short.startswith("Geen verschillen gevonden (")


def test_the_thresholds_are_those_of_the_run(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=NEW_SUPPLIER)
    c, _ = run(d, madeup_out, "MU08", "250108")
    audit = c.root / "audit.json"
    audit.write_text(audit.read_text(encoding="utf-8").replace('"price_pct": "2.0"', '"price_pct": "0.1"'), encoding="utf-8")
    assert list(verdicts(load_data(c), TODAY, STRINGS["nl"], "nl").values())[0].whole.startswith("Ook zonder deze regel was dit bij u gekomen")


def test_the_point_of_a_new_supplier_says_it_once_with_the_limit(tmp_path, madeup_out):
    """In the place of the reason stands why the case came to the buyer and what the aid would have done, with the limit that the difference
    passes; the whole sentence is its title. A case without a difference is a point named after the supplier."""
    from aid.tests.test_row_notes import blocks
    d = deps(tmp_path, madeup_out, settings=NEW_SUPPLIER)
    c, _ = run(d, madeup_out, "MU07", "250107")
    html = blocks(d, c)["RI1"]
    assert '">Nieuwe leverancier. Ook anders kwam dit bij u: boven uw grens van 2 %.</p>' in html and html.count("ia-point-reason") == 1
    assert 'title="Ook zonder deze regel was dit bij u gekomen: Prijsverschil boven de drempel."' in html
    c, _ = run(d, madeup_out, "MU01", "250101", now=NOW + timedelta(minutes=1))
    html = next(iter(blocks(d, c).values()))
    assert "<strong>Nieuwe leverancier</strong>" in html and ">Geen verschillen gevonden (" in html


def test_a_case_that_is_not_new_has_no_verdict(tmp_path, madeup_out):
    assert said(tmp_path, madeup_out, "MU07", "250107", settings=deps(tmp_path, madeup_out).settings, minutes=4) == {}
