"""Tests of what a choice will do (aid/review/effects.py): the one rule of "Overnemen" shared by the close and the page, the line of each
choice, and the banner of the approval that shows only when a choice that is made would cause it."""
from datetime import timedelta


from aid.review.app import close_case, decide
from aid.review.close import charges_now
from aid.review.effects import approval_needed, confirm_writes, sentences
from aid.review.facts_data import load_data
from aid.review.i18n import STRINGS
from aid.tests.conftest import deps
from aid.tests.helpers import po_number_of
from aid.tests.test_review import NOW, build_app, decision_rows, handler_of, run

CASES = [f"MU{n:02d}" for n in range(1, 23)]


def test_the_page_rule_and_the_close_write_the_same_changes(tmp_path, madeup_out):
    """On every review item of the made-up set: decide "confirm" on all of them and close; the lines the close changed are those of the
    items for which confirm_writes is true, and no other."""
    d = deps(tmp_path, madeup_out)
    checked = 0
    for number, name in enumerate(CASES):
        if not (madeup_out / f"{name}_conf.pdf").exists():
            continue
        c, result = run(d, madeup_out, name, po_number_of(name), now=NOW + timedelta(minutes=number))
        if result.status != "review":
            continue
        data = load_data(c)
        expected = set()
        for item_id, (item, finding) in data.items.items():
            decide(c, item_id, "confirm", False)
            if confirm_writes(finding):
                expected.add((finding.po_line_ids[0], finding.field))
        written = {(entry.op.line_id, {"po_line_price": "price", "po_line_date": "delivery_date", "po_line_quantity": "quantity"}[entry.op.kind])
                   for entry in close_case(c, d).write_entries if entry.op.kind.startswith("po_line_")}
        assert written == expected, name
        checked += len(data.items)
    assert checked >= 15


def test_the_line_of_each_choice(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    data = load_data(c)
    nl = sentences(data, "RI1", STRINGS["nl"], "nl", "approver@example.com", True)
    assert nl["confirm"] == ("Bij afsluiten komt op het tabblad In Exact invoeren te staan: prijs regel 1, van 12,50 naar 14,00. "
                             "U voert dit zelf in Exact in. approver@example.com krijgt een verzoek om de inkooporder opnieuw te fiatteren.")
    assert "Ook de artikelprijs" in nl["confirm+article"]
    assert nl["keep"] == ("Er wordt niets gewijzigd en niets verstuurd. De inkooporder houdt 12,50; de leverancier hoort niet dat zijn "
                          "bevestiging afwijkt.")
    en = sentences(data, "RI1", STRINGS["en"], "en", None, False)
    assert en["confirm"].endswith("price line 1, from 12.50 to 14.00. You enter this in Exact yourself.")
    c6, _ = run(d, madeup_out, "MU06", "250106", now=NOW + timedelta(minutes=1))
    nothing = sentences(load_data(c6), "RI1", STRINGS["nl"], "nl", None, False)
    assert nothing["confirm"].startswith("Let op: hiervoor zet de assistent niets klaar.")


def test_a_whole_case_point_means_the_same_for_both(tmp_path, madeup_out):
    from aid.tests.test_review import NEW_SUPPLIER
    d = deps(tmp_path, madeup_out, settings=NEW_SUPPLIER)
    c, _ = run(d, madeup_out, "MU01", "250101")
    found = sentences(load_data(c), "RI1", STRINGS["nl"], "nl", None, False)
    assert found["confirm"] == found["keep"] == "Overnemen en Houden betekenen hier hetzelfde: gezien, akkoord. Er wordt niets gewijzigd of verstuurd."


def test_the_banner_shows_only_when_a_chosen_overnemen_would_cause_it(tmp_path, madeup_out):
    """The banner is out of sight (ia-hidden-carrier): the foot says the same in the same cases, so that no block pushes the points down."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")             # above the authorization limit, a price point
    page = build_app(d)
    shown = handler_of(page, "show").fn(c.case_id, "nl")
    assert shown[0] == {"__type__": "update", "visible": False}
    decision_rows(page, shown[7])                           # renders the points, which binds the handler of the banner
    [drawn] = [f for f in page.default_config.fns.values() if getattr(f.fn, "__name__", "") == "banner_changed"]
    banner, foot = drawn.fn, next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "closing_told")
    assert "ia-hidden-carrier" in drawn.outputs[0].elem_classes
    assert banner(c.case_id) == {"__type__": "update", "visible": False} and "fiatteren" not in foot(c.case_id, shown[7])
    decide(c, "RI1", "confirm", False)
    assert banner(c.case_id)["visible"] is True and "verzoek aan approver@example.com om opnieuw te fiatteren" in foot(c.case_id, shown[7])
    decide(c, "RI1", "keep", False)
    assert banner(c.case_id)["visible"] is False and "fiatteren" not in foot(c.case_id, shown[7])
    c6, _ = run(d, madeup_out, "MU06", "250106", now=NOW + timedelta(minutes=1))
    decide(c6, "RI1", "confirm", False)                       # writes nothing: no approval
    assert approval_needed(load_data(c6), {"RI1": {"decision": "confirm"}}, True) is False


# --- a freight or packing line that "Overnemen" adds to the order (the setting standard_charges) ---

def charge_case(tmp_path, **settings):
    """A confirmation with a carriage line of 45,00 that the pipeline sent to the buyer, above the highest amount of 40."""
    from decimal import Decimal
    from aid.tests.test_charge_list import ran
    d, _, case = ran(tmp_path, standard_charge_max=Decimal("40"), **settings)
    return d, case


def test_overnemen_on_a_freight_line_says_that_a_new_line_is_prepared(tmp_path):
    d, case = charge_case(tmp_path)
    data, now = load_data(case), charges_now(case, d)
    [item_id] = data.items
    finding = data.items[item_id][1]
    assert now.added == {finding.flag_id: ("Transportkosten", "45.00")} and now.at_close is False
    assert confirm_writes(finding) is False and confirm_writes(finding, now.added) is True
    nl = sentences(data, item_id, STRINGS["nl"], "nl", "approver@example.com", True, now.added)
    assert nl["confirm"] == nl["confirm+article"] == ("Bij afsluiten komt op het tabblad In Exact invoeren te staan: nieuwe regel Transportkosten, 45,00. "
                                                      "U voegt die zelf toe in Exact. approver@example.com krijgt een verzoek om de inkooporder opnieuw te fiatteren.")
    en = sentences(data, item_id, STRINGS["en"], "en", None, False, now.added)
    assert en["confirm"] == "On closing, the tab Enter in Exact will list: new line Transportkosten, 45.00. You add it in Exact yourself."
    chosen = {item_id: {"decision": "confirm"}}
    assert approval_needed(data, chosen, True, now.added) is True and approval_needed(data, chosen, False, now.added) is False
    assert approval_needed(data, {item_id: {"decision": "keep"}}, True, now.added) is False
    decide(case, item_id, "confirm", False)
    assert [entry.op.kind for entry in close_case(case, d).write_entries][0] == "po_line_add"         # the close does what the line said


def test_a_freight_line_taken_over_with_the_close_needs_the_approver_without_a_choice(tmp_path):
    """A case that came to the buyer as a whole: the charge is a settled item, and closing the case adds the line unless he chose Houden."""
    from aid.tests.test_charge_list import whole
    d, _, case = whole(tmp_path)
    data, now = load_data(case), charges_now(case, d)
    assert now.at_close is True and approval_needed(data, {}, True, now.added, now.at_close) is True
    assert approval_needed(data, {}, False, now.added, now.at_close) is False
    decide(case, "RI1", "keep", False)
    assert charges_now(case, d).at_close is False
    decide(case, "RI1", "confirm", False)                      # chosen by hand on its row: the close adds it all the same
    assert charges_now(case, d).at_close is True


def test_with_the_setting_off_a_freight_line_is_an_extra_line_as_before(tmp_path):
    from aid.tests.test_standard_charges import made
    from aid.pipeline import run_case
    d, case = made(tmp_path, on=False)
    run_case(case, d)
    assert charges_now(case, d) == ({}, False)
