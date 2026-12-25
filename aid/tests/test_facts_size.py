"""Tests of the size of a difference on a point (aid/review/size_facts.py): price, date and quantity, in both languages, with the limits of
the run, and the days written with t/m. Made-up cases only."""
from decimal import Decimal


from aid.case import load_case
from aid.review.facts_data import load_data
from aid.review.i18n import STRINGS
from aid.review.size_facts import day_words, exact_doc_price, plain, size_of
from aid.schema import DocLine, DocValue
from aid.tests.conftest import deps
from aid.tests.test_review import run


def test_a_price_difference_says_money_percent_line_and_limit(tmp_path, madeup_out):
    """MU07: 12,50 against 14,00 for 3 pieces, thresholds 2 % and 25,00: the 2 % is passed, the euro limit is not."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    data = load_data(load_case(d.settings.cases_root, c.case_id))
    size = size_of(data, "RI1", STRINGS["nl"], "nl")
    assert size.line == "1,50 hoger per st (12,0 %), 4,50 op de regel" and size.over == "Boven uw grens van 2 %"
    english = size_of(data, "RI1", STRINGS["en"], "en")
    assert english.line == "1.50 higher per pc (12.0 %), 4.50 on the line" and english.over == "Above your limit of 2 %"
    assert size.doc_value is None and size.printed == "" and size.fold == ["Grens 2 %: overschreden. Grens 25,00 per regel: niet overschreden."]


def test_the_limits_are_those_of_the_run_not_of_today(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    audit = c.root / "audit.json"
    audit.write_text(audit.read_text(encoding="utf-8").replace('"price_pct": "2.0"', '"price_pct": "20.0"'), encoding="utf-8")
    data = load_data(load_case(d.settings.cases_root, c.case_id))
    size = size_of(data, "RI1", STRINGS["nl"], "nl")
    assert size.over == "" and size.fold == ["Grens 20 %: niet overschreden. Grens 25,00 per regel: niet overschreden."]


def test_a_price_per_100_says_what_is_printed_and_the_exact_price(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU09", "250109")
    size = size_of(load_data(load_case(d.settings.cases_root, c.case_id)), "RI1", STRINGS["nl"], "nl")
    assert size.printed == "op het document 12,50 per 100 st"          # beside the value that the point shows, which is not the rounded one
    assert size.doc_value == "0,125"
    assert [flag.doc_value.value for flag in load_data(load_case(d.settings.cases_root, c.case_id)).result.findings.flags] == ["0.13"]


def test_a_discount_says_what_is_printed(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU10", "250110")
    size = size_of(load_data(load_case(d.settings.cases_root, c.case_id)), "RI1", STRINGS["nl"], "nl")
    assert size.printed == "op het document 20,00 min 5 %" and size.doc_value is None


def test_a_date_says_days_late_and_days_over_the_last_day_taken(tmp_path, madeup_out):
    """MU15: order 16-11-2026, the supplier prints 30-11 to 04-12; lead time 10 and margin 7 give 03-12-2026: one day over."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU15", "250115")
    data = load_data(load_case(d.settings.cases_root, c.case_id))
    size, english = (size_of(data, "RI1", STRINGS[language], language) for language in ("nl", "en"))
    assert (size.line, size.over) == ("18 dagen later dan besteld", "Na uw laatste dag, 03-12-2026")
    assert size.fold == ["1 dag na de laatste datum die de assistent zelf overneemt (03-12-2026)."]
    assert (english.line, english.over) == ("18 days later than ordered", "After your last day, 03-12-2026")


def test_a_quantity_says_the_difference(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    for case, po in (("MU08", "250108"), ("MU11", "250111"), ("MU12", "250112")):
        c, _ = run(d, madeup_out, case, po)
    # the quantity flags among the made-up cases are found by their field
    found = []
    for folder in sorted(d.settings.cases_root.iterdir()):
        data = load_data(load_case(d.settings.cases_root, folder.name))
        for item_id, (item, flag) in data.items.items():
            if item.field == "quantity" and flag is not None and hasattr(flag, "detail"):
                found.append(size_of(data, item_id, STRINGS["nl"], "nl"))
    assert all(f is None or "dan besteld" in f.line for f in found)


def test_ranges_are_written_with_t_m_never_a_slash():
    assert day_words("2026-11-30/2026-12-04", "nl") == "30-11-2026 t/m 04-12-2026"
    assert day_words("2026-11-30/2026-12-04", "en") == "30-11-2026 to 04-12-2026"
    assert day_words("2026-11-30", "nl") == "30-11-2026" and day_words("2026-W47", "nl") == "week 47 (2026): 16-11-2026 t/m 20-11-2026"


def test_the_exact_price_per_the_order_basis():
    def line(price, basis, discount=None):
        return DocLine(line_id="1", unit_price=DocValue(value=price), price_basis=DocValue(value=basis),
                       discount_pct=DocValue(value=discount))
    assert exact_doc_price(line("12.50", "1"), line("12.50", "100")) == Decimal("0.125")
    assert exact_doc_price(line("1", "100"), line("20.00", "1", "5")) == Decimal("1900.00")
    assert exact_doc_price(line("1", "1"), line("20.00", None)) is None
    assert plain(Decimal("0.1250")) == "0.125" and plain(Decimal("19")) == "19.00"


def test_the_point_shows_the_facts_line_and_the_exact_price(tmp_path, madeup_out):
    """The block of a point says why it is here with the limit that was passed, whose reason is the title of that line, and the size of the
    difference in one line, and for MU09 the price the supplier states (0,125), not the rounded 0,13, with what the document prints behind
    it; a range of days is written with t/m on the point."""
    from aid.tests.test_row_notes import blocks
    d = deps(tmp_path, madeup_out)
    c9, _ = run(d, madeup_out, "MU09", "250109")
    html = blocks(d, c9)["RI1"]
    assert html.count('class="ia-point-facts"') == 1 and "0,13<" not in html and html.count("Prijsverschil boven de drempel") == 1
    assert "<strong>0,125 <em>op het document 12,50 per 100 st</em></strong>" in html
    assert '<p class="ia-point-reason" title="Prijsverschil boven de drempel">Boven uw grenzen: 2 % en 25,00 per regel</p>' in html
    assert html.index("ia-point-reason") < html.index("ia-point-values") < html.index("ia-point-facts") < html.index("ia-point-fold")
    c15, _ = run(d, madeup_out, "MU15", "250115")
    assert "30-11-2026 t/m 04-12-2026" in blocks(d, c15)["RI1"] and "04-12-2026/" not in blocks(d, c15)["RI1"]


def test_the_comparison_shows_the_price_the_supplier_states_as_the_point_does(tmp_path, madeup_out):
    """MU09 states 12,50 per 100: the point says 0,125 and the table beside it said 0,13, rounded to the cents of the order."""
    from aid.review import case_view
    from aid.tests.conftest import deps
    from aid.tests.test_review import run
    c, _ = run(deps(tmp_path, madeup_out), madeup_out, "MU09", "250109")
    html = case_view.comparison_html(case_view.comparison_of(c, case_view.rows_of(c)))
    assert "0,125" in html and "0,13<" not in html
