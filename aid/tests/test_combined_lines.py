"""Tests of the step that splits a confirmation line which states the sum of the quantities of several order lines of one article
(aid/combined_lines.py; Task 13 of P31, Yijie's decision of 7 December 2026: the supplier "verdicht", combines our line 1 and line 2,
and when the price, the article and the unit agree the line is a match and no case for the buyer).

The step gives the confirmation with such a line split into one part for each order line, and the record of each split; the frozen
matching and comparison (aid/matching.py, aid/comparison.py) are run here as they are, on the split document and the order, so that
what the buyer would see is what they find. The documents are the fakes of aid/tests/fakes.py, and the made-up confirmations of
aid/practice/combined with their orders, read by the template parser and the PO reader. No test runs a reader that calls a service, a
model or the network. Made-up data only."""
import pytest

from aid.combined_lines import Combined, Part, match_parts, split_combined
from aid.comparison import compare
from aid.decider import NoDecider
from aid.matching import match_lines
from aid.pipeline import read_with_parser
from aid.practice.make import COMBINED, COMBINED_CASES, expected
from aid.readers.po_pdf import read_po_pdf
from aid.review.app import load_case_view
from aid.review.i18n import STRINGS
from aid.review.page import page_rows
from aid.schema import DocLine, DocValue, Document, SourceRef
from aid.tests.fakes import FakeDecider, confirmation, line, po
from aid.tests.test_pipeline import combined_run

DAY, LATER = "2026-11-16", "2026-12-21"


def order(quantities, code="KM-1", price="12.50", unit="pc", basis="1", date=DAY, **more) -> list[DocLine]:
    """The lines of an order for one article, one for each quantity, all with the same price, unit, price basis and delivery day."""
    return [line(code, quantity, price, unit=unit, basis=basis, date=date, **more) for quantity in quantities]


def confirmed(quantity, code="KM-1", price="12.50", unit="pc", basis="1", date=DAY, desc="Kogelkraan DN25", **more) -> DocLine:
    """A line of a confirmation, as a supplier prints it."""
    return line(code, quantity, price, unit=unit, basis=basis, date=date, desc=desc, **more)


def values(document) -> list[tuple]:
    """The id, quantity, code, unit, price, basis and day of each line of a document, in normal form."""
    return [(one.line_id, one.quantity.value, one.item_code.value, one.unit.value, one.unit_price.value, one.price_basis.value,
             one.delivery_date.value) for one in document.lines]


def findings_of(document, purchase, decider=None):
    """What the aid finds on a confirmation: the step, the pairs (the frozen matching on the lines the step leaves) and the frozen
    comparison; the split document, the records and the findings."""
    split, records = split_combined(document, purchase)
    match = match_parts(split, purchase, records, decider or NoDecider())
    return split, records, compare(match, split, purchase, "confirmation")


# --- what the step gives ---

def test_a_line_with_the_sum_of_two_order_lines_is_split_into_one_part_for_each():
    """One line of 30 against two order lines of 10 and 20 of one article, in the same unit and at the same price per the same price
    basis, is two parts, in the place of the line, each with its order line's quantity and every other value of the line; the record
    names the line, the sum it states, and each part with the order line it answers. The document given is not changed."""
    purchase, document = po(order(["10", "20"])), confirmation([confirmed("30")])
    split, records = split_combined(document, purchase)
    assert values(split) == [("1.1", "10", "KM-1", "pc", "12.50", "1", DAY), ("1.2", "20", "KM-1", "pc", "12.50", "1", DAY)]
    assert [one.description.value for one in split.lines] == ["Kogelkraan DN25"] * 2
    assert records == [Combined(line_id="1", item_code="KM-1", quantity="30", unit="pc",
                                parts=[Part(line_id="1.1", po_line_id="1", quantity="10"), Part(line_id="1.2", po_line_id="2", quantity="20")])]
    assert values(document) == [("1", "30", "KM-1", "pc", "12.50", "1", DAY)]
    assert (split.kind, split.pages, split.reader, split.source_file) == (document.kind, document.pages, document.reader, document.source_file)


def test_a_part_keeps_every_value_and_every_source_of_its_line_but_its_quantity():
    """Each part is the line as the reader gave it, with its own id and its order line's quantity: the quantity keeps the text and the
    source of the quantity the document printed, so that the proof of the value and the marks on the page work as for the line, and
    every other value keeps its text, its source, its mark and its origin."""
    source = lambda number: SourceRef(page=1, line=number, text=f"printed on row {number}")
    original = DocLine(
        line_id="7", item_code=DocValue(value="KM-1", text="KM-1", source=source(8)),
        description=DocValue(value="Kogelkraan", text="Kogelkraan", source=source(8)),
        quantity=DocValue(value="30", text="30 st", source=source(8)), unit=DocValue(value="pc", text="st", source=source(8)),
        unit_price=DocValue(value="12.50", text="12,50", source=source(8), uncertain=True),
        price_basis=DocValue(value="1", origin="assumed"), discount_pct=DocValue(value="2", text="2 %", source=source(8)),
        net_price=DocValue(value="12.25", text="12,25", source=source(9)),
        delivery_date=DocValue(value=DAY, text="16-11-2026", source=source(8)))
    purchase = po(order(["10", "20"]))
    split, [record] = split_combined(Document(kind="confirmation", lines=[original]), purchase)       # the id 7 is the reader's own
    assert [part.line_id for part in split.lines] == ["7.1", "7.2"] and record.line_id == "7"
    for part, quantity in zip(split.lines, ("10", "20"), strict=True):
        assert part.quantity == DocValue(value=quantity, text="30 st", source=source(8))
        assert part.model_copy(update={"line_id": "7", "quantity": original.quantity}) == original
    assert split.lines[0] is not split.lines[1] and split.lines[0].unit_price is not split.lines[1].unit_price


def test_three_order_lines_make_three_parts_in_the_order_of_the_order():
    purchase, document = po(order(["30", "10", "20"])), confirmation([confirmed("60")])
    split, [record] = split_combined(document, purchase)
    assert [(one.line_id, one.quantity.value) for one in split.lines] == [("1.1", "30"), ("1.2", "10"), ("1.3", "20")]
    assert [(part.line_id, part.po_line_id, part.quantity) for part in record.parts] == [("1.1", "1", "30"), ("1.2", "2", "10"), ("1.3", "3", "20")]


def test_the_other_lines_stay_as_they_are_and_where_they_are():
    """The parts take the place of their line; the lines before and after it are the very lines of the document."""
    first, last = confirmed("5", code="KM-2", desc="Pakking"), confirmed("8", code="KM-3", desc="Flens")
    purchase = po([line("KM-2", "5", "12.50"), *order(["10", "20"]), line("KM-3", "8", "12.50")])
    document = confirmation([first, confirmed("30"), last])
    split, records = split_combined(document, purchase)
    assert [one.line_id for one in split.lines] == ["1", "2.1", "2.2", "3"] and [record.line_id for record in records] == ["2"]
    assert split.lines[0] == document.lines[0] and split.lines[3] == document.lines[2]


def test_two_articles_are_split_each_by_its_own_sum():
    purchase = po([*order(["10", "20"], code="KM-1"), *order(["5", "5"], code="KM-2", price="3.20")])
    document = confirmation([confirmed("30"), confirmed("10", code="KM-2", price="3.20", desc="Pakking")])
    split, records = split_combined(document, purchase)
    assert [one.line_id for one in split.lines] == ["1.1", "1.2", "2.1", "2.2"]
    assert [(record.line_id, [part.po_line_id for part in record.parts]) for record in records] == [("1", ["1", "2"]), ("2", ["3", "4"])]


def test_an_article_that_does_not_fit_stays_beside_one_that_is_split():
    purchase = po([*order(["10", "20"], code="KM-1"), *order(["5", "5"], code="KM-2")])
    document = confirmation([confirmed("30"), confirmed("8", code="KM-2")])          # 8 is not 5 + 5
    split, records = split_combined(document, purchase)
    assert [one.line_id for one in split.lines] == ["1.1", "1.2", "2"] and [record.line_id for record in records] == ["1"]


def test_order_lines_of_one_article_may_differ_in_their_description_and_delivery_date():
    """Only the article, the unit and the price per the price basis have to be the same; the delivery day of each part is that of the
    line, to be compared with the day of its own order line."""
    lines = [line("KM-1", "10", "12.50", unit="pc", basis="1", date=DAY, desc="Kogelkraan DN25 messing"),
             line("KM-1", "20", "12.50", unit="pc", basis="1", date=LATER, desc="Kogelkraan DN25")]
    split, [record] = split_combined(confirmation([confirmed("30", date=LATER)]), po(lines))
    assert [(one.quantity.value, one.delivery_date.value) for one in split.lines] == [("10", LATER), ("20", LATER)] and record.parts


def test_order_lines_with_a_discount_are_the_same_in_price_when_their_net_prices_are():
    """The price of an order line is its net price, as the comparison reads it: its net price, else its unit price less its discount."""
    same = [line("KM-1", "10", "13.00", unit="pc", basis="1", discount="5"), line("KM-1", "20", "12.35", unit="pc", basis="1")]
    assert split_combined(confirmation([confirmed("30")]), po(same))[1]
    net = [line("KM-1", "10", "13.00", unit="pc", basis="1", net_price="12.35"), line("KM-1", "20", "12.35", unit="pc", basis="1")]
    assert split_combined(confirmation([confirmed("30")]), po(net))[1]
    different = [line("KM-1", "10", "12.50", unit="pc", basis="1", discount="2"), line("KM-1", "20", "12.50", unit="pc", basis="1")]
    document = confirmation([confirmed("30")])
    assert split_combined(document, po(different)) == (document, [])


def test_a_price_basis_an_order_line_does_not_state_is_per_one_as_the_comparison_reads_it():
    """An order line without a price basis counts as per one, as the comparison of a confirmation reads it (compared_po of
    aid/pipeline.py): one that states "1" and one that states none are the same, one that states "100" is not."""
    document = confirmation([confirmed("30")])
    assert split_combined(document, po([line("KM-1", "10", "12.50", unit="pc"), *order(["20"])]))[1]
    unstated = [line("KM-1", "10", "12.50", unit="pc"), line("KM-1", "20", "12.50", unit="pc", basis="100")]
    assert split_combined(document, po(unstated)) == (document, [])


def test_two_order_lines_of_the_same_quantity_are_split_too():
    """10 and 10 against 20: the lines are the same in everything but their place, and each part answers the line of its place."""
    purchase, document = po(order(["15", "15"])), confirmation([confirmed("30")])
    split, [record] = split_combined(document, purchase)
    assert [(one.line_id, one.quantity.value) for one in split.lines] == [("1.1", "15"), ("1.2", "15")]
    assert [(part.line_id, part.po_line_id) for part in record.parts] == [("1.1", "1"), ("1.2", "2")]


def test_the_code_of_an_article_is_read_as_the_matching_reads_it():
    """An article is its code without case and punctuation, as the matching reads it ("km-1" and "KM1" are the code KM1), the value
    of the code, else the text printed."""
    purchase = po([line("KM-1", "10", "12.50", unit="pc", basis="1"), line("km1", "20", "12.50", unit="pc", basis="1")])
    split, records = split_combined(confirmation([confirmed("30", code="KM 1")]), purchase)
    assert [one.line_id for one in split.lines] == ["1.1", "1.2"] and records[0].item_code == "KM 1"
    printed = DocLine(line_id="1", item_code=DocValue(text="KM-1"), quantity=DocValue(value="30"), unit=DocValue(value="pc"),
                      unit_price=DocValue(value="12.50"), price_basis=DocValue(value="1"))
    assert [one.line_id for one in split_combined(confirmation([printed]), purchase)[0].lines] == ["1.1", "1.2"]


def test_the_id_of_a_part_is_never_the_id_of_another_line():
    """The id of a part is the id of its line with the number of the part, and a line of the document that has that id already
    keeps it: a part never takes it."""
    document = confirmation([confirmed("30"), confirmed("4", code="KM-2")])
    document.lines[1].line_id = "1.1"
    purchase = po([*order(["10", "20"]), line("KM-2", "4", "12.50", unit="pc", basis="1")])
    split, [record] = split_combined(document, purchase)
    ids = [one.line_id for one in split.lines]
    assert len(set(ids)) == 3 and ids[-1] == "1.1" and [part.line_id for part in record.parts] == ids[:2]
    assert ids[0] != "1.1"


# --- what the step does not split ---

NOT_SPLIT = {
    "a part of the quantity": lambda: (confirmation([confirmed("25")]), po(order(["10", "20"]))),
    "more than the sum": lambda: (confirmation([confirmed("35")]), po(order(["10", "20"]))),
    "the sum of some of the order lines only": lambda: (confirmation([confirmed("30")]), po(order(["10", "20", "5"]))),
    "order lines at different prices": lambda: (confirmation([confirmed("30")]), po([*order(["10"]), *order(["20"], price="11.90")])),
    "order lines per different price bases": lambda: (confirmation([confirmed("30")]),
                                                      po([*order(["10"]), *order(["20"], price="1250.00", basis="100")])),
    "order lines in different units": lambda: (confirmation([confirmed("30")]), po([*order(["10"]), *order(["20"], unit="box")])),
    "a document line in another unit": lambda: (confirmation([confirmed("30", unit="box")]), po(order(["10", "20"]))),
    "a document line without a unit": lambda: (confirmation([confirmed("30", unit=None)]), po(order(["10", "20"]))),
    "a second line of the document with the same code": lambda: (confirmation([confirmed("30"), confirmed("5")]), po(order(["10", "20"]))),
    "a second line with the same code in another case": lambda: (confirmation([confirmed("30"), confirmed("5", code="km-1")]),
                                                                po(order(["10", "20"]))),
    "another line of the document that holds the code": lambda: (confirmation([confirmed("30"), confirmed("5", code="KM-1 alt")]),
                                                                 po(order(["10", "20"]))),
    "the one line that holds the code and has another": lambda: (confirmation([confirmed("30", code="KM-1 alt")]), po(order(["10", "20"]))),
    "a merged line that holds the code": lambda: (confirmation([confirmed("30"), confirmed("5", code="KM-1 / KM-2")]),
                                                  po([*order(["10", "20"]), line("KM-2", "5", "12.50", unit="pc", basis="1")])),
    "the article on one order line only": lambda: (confirmation([confirmed("30")]), po(order(["30"]))),
    "a document line whose code is no code of the order": lambda: (confirmation([confirmed("30", code="KM-9")]), po(order(["10", "20"]))),
    "a quantity the reader marked uncertain": lambda: (confirmation([confirmed("30").model_copy(update={
        "quantity": DocValue(value="30", text="30", uncertain=True)})]), po(order(["10", "20"]))),
    "an item code the reader marked uncertain": lambda: (confirmation([confirmed("30").model_copy(update={
        "item_code": DocValue(value="KM-1", text="KM-1", uncertain=True)})]), po(order(["10", "20"]))),
    "a unit the reader marked uncertain": lambda: (confirmation([confirmed("30").model_copy(update={
        "unit": DocValue(value="pc", text="st", uncertain=True)})]), po(order(["10", "20"]))),
    "a document line without a quantity": lambda: (confirmation([confirmed("", unit="pc")]), po(order(["10", "20"]))),
    "an order line without a quantity": lambda: (confirmation([confirmed("30")]), po([*order(["10"]), line("KM-1", "", "12.50", unit="pc", basis="1")])),
    "an order line of no quantity": lambda: (confirmation([confirmed("30")]), po(order(["30", "0"]))),
    "order lines without any price": lambda: (confirmation([confirmed("30")]), po([line("KM-1", "10", unit="pc", basis="1"),
                                                                                        line("KM-1", "20", unit="pc", basis="1")])),
    "an order line without a price": lambda: (confirmation([confirmed("30")]), po([*order(["10"]), line("KM-1", "20", unit="pc", basis="1")])),
    "an order price the reader marked uncertain": lambda: (confirmation([confirmed("30")]), po([*order(["10"]), line("KM-1", "20", unit="pc", basis="1")
        .model_copy(update={"unit_price": DocValue(value="12.50", text="12.50", uncertain=True)})])),
    "an order unit the reader marked uncertain": lambda: (confirmation([confirmed("30")]), po([*order(["10"]), order(["20"])[0]
        .model_copy(update={"unit": DocValue(value="pc", text="st", uncertain=True)})])),
}


@pytest.mark.parametrize("case", list(NOT_SPLIT))
def test_a_line_is_not_split_unless_everything_agrees(case):
    """The document comes back as it is, the very object, and with no record: the line goes to the matching as it did, so that its
    case goes to the buyer as it does today. This holds for each way in which the sum, the article, the unit or the price does not
    fit: the step does not guess which order line is short, nor which price is the right one."""
    document, purchase = NOT_SPLIT[case]()
    split, records = split_combined(document, purchase)
    assert split is document and records == []


def test_a_cart_is_never_split():
    """Only a confirmation is split: a cart page is the buyer's own list, whose lines no supplier combines."""
    cart = confirmation([confirmed("30")]).model_copy(update={"kind": "cart"})
    assert split_combined(cart, po(order(["10", "20"]))) == (cart, [])


def test_a_document_without_a_line_or_an_order_without_one_comes_back_as_it_is():
    document, empty = confirmation([confirmed("30")]), po([])
    assert split_combined(document, empty) == (document, []) and split_combined(confirmation([]), po(order(["10", "20"])))[1] == []


# --- what the frozen matching and comparison do with the split line ---

def test_the_frozen_matching_alone_leaves_the_combined_line_uncertain():
    """Today, without the step: rule 1 pairs a line with an order line of an article that stands on several of them only by a quantity
    that stands on no other of those lines, and 30 is the quantity of neither, so the line is one uncertain pair with both order
    lines, which the comparison leaves uncompared, "match uncertain": the case goes to the buyer."""
    purchase, document = po(order(["10", "20"])), confirmation([confirmed("30")])
    match = match_lines(document, purchase, NoDecider())
    assert match.pairs == [] and [(pair.po_line_ids, pair.doc_line_ids) for pair in match.uncertain] == [(["1", "2"], ["1"])]
    findings = compare(match, document, purchase, "confirmation")
    assert findings.flags == [] and {(item.field, item.reason) for item in findings.uncompared} == {
        (field, "match uncertain") for field in ("price", "quantity", "unit", "delivery_date", "line_presence")}


def test_a_split_line_is_matched_to_its_order_lines_one_for_one_and_compared_with_each():
    """With the step, each part is paired with its own order line, as the frozen matching pairs a line of one quantity by that
    quantity, and the frozen comparison compares each pair as any pair: the price, the quantity, the unit and the delivery day of the
    two order lines are all matches, and there is nothing to the buyer."""
    purchase = po(order(["10", "20"]))
    split, records, findings = findings_of(confirmation([confirmed("30")]), purchase)
    assert findings.flags == [] and findings.uncompared == []
    assert [(m.field, m.po_line_ids, m.doc_line_ids, m.value) for m in findings.matches] == [
        ("price", ["1"], ["1.1"], "12.50"), ("quantity", ["1"], ["1.1"], "10"), ("unit", ["1"], ["1.1"], "pc"),
        ("delivery_date", ["1"], ["1.1"], DAY), ("line_presence", ["1"], ["1.1"], "matched"),
        ("price", ["2"], ["1.2"], "12.50"), ("quantity", ["2"], ["1.2"], "20"), ("unit", ["2"], ["1.2"], "pc"),
        ("delivery_date", ["2"], ["1.2"], DAY), ("line_presence", ["2"], ["1.2"], "matched")]


def test_the_frozen_matching_cannot_tell_two_parts_of_the_same_quantity_apart():
    """Why the step pairs the parts itself: rule 1 pairs by a quantity on no other of the lines, and two order lines of 15 leave both
    parts of 15 uncertain, with the decider asked about each. With the step they are paired by their place, as their order lines
    stand, and nothing is asked: the parts are the same in everything, so no pairing can change what is compared but the delivery
    day, which is compared with the day of the order line each part answers."""
    purchase = po(order(["15", "15"]))
    split, records = split_combined(confirmation([confirmed("30")]), purchase)
    alone = match_lines(split, purchase, FakeDecider(None, 0.0))
    assert alone.pairs == [] and [(pair.po_line_ids, pair.doc_line_ids) for pair in alone.uncertain] == [(["1", "2"], ["1.1"]), (["1", "2"], ["1.2"])]
    decider = FakeDecider(None, 0.0)
    match = match_parts(split, purchase, records, decider)
    assert [(pair.po_line_ids, pair.doc_line_ids, pair.basis, pair.confidence, pair.kind) for pair in match.pairs] == [
        (["1"], ["1.1"], "code", 1.0, "matched"), (["2"], ["1.2"], "code", 1.0, "matched")]
    assert match.uncertain == [] and match.unmatched_po == [] and match.extra_doc == [] and decider.decisions == []


def test_a_date_later_than_the_second_order_line_only_is_a_difference_on_that_line_alone():
    """The supplier delivers all 30 on the later day: it is the day of order line 1 and later than that of order line 2, so the
    comparison flags the second order line only, with the document's day and its source, and the other fields of both are matches."""
    lines = [line("KM-1", "10", "12.50", unit="pc", basis="1", date=LATER), line("KM-1", "20", "12.50", unit="pc", basis="1", date=DAY)]
    purchase = po(lines)
    split, records, findings = findings_of(confirmation([confirmed("30", date=LATER)]), purchase)
    assert [(f.field, f.po_line_ids, f.doc_line_ids, f.detail, f.po_value.value, f.doc_value.value) for f in findings.flags] == [
        ("delivery_date", ["2"], ["1.2"], "later", DAY, LATER)]
    assert findings.uncompared == [] and ("delivery_date", ["1"], ["1.1"], LATER) in [
        (m.field, m.po_line_ids, m.doc_line_ids, m.value) for m in findings.matches]
    assert {(m.field, tuple(m.po_line_ids)) for m in findings.matches if m.po_line_ids == ["2"]} == {
        ("price", ("2",)), ("quantity", ("2",)), ("unit", ("2",)), ("line_presence", ("2",))}


def test_a_price_that_differs_from_both_order_lines_is_a_difference_on_each_of_them():
    """The price of each part is compared with its own order line as any price is: 13.50 against 12.50 is a flag on order line 1 and
    another on order line 2, each with the order's price and the supplier's, and the quantities, units and days are matches."""
    split, records, findings = findings_of(confirmation([confirmed("30", price="13.50")]), po(order(["10", "20"])))
    assert [(f.flag_id, f.field, f.po_line_ids, f.doc_line_ids, f.po_value.value, f.doc_value.value, f.detail) for f in findings.flags] == [
        ("F1", "price", ["1"], ["1.1"], "12.50", "13.50", "different"), ("F2", "price", ["2"], ["1.2"], "12.50", "13.50", "different")]
    assert findings.uncompared == [] and len([m for m in findings.matches if m.field != "price"]) == 8


def test_a_price_printed_with_fewer_decimals_is_the_same_price_for_both_parts():
    """The comparison reads prices at the precision of the order's price, so 12.50 printed as 12.5 is the same price."""
    split, records, findings = findings_of(confirmation([confirmed("30", price="12.5")]), po(order(["10", "20"])))
    assert findings.flags == [] and findings.uncompared == []


def test_a_part_of_the_quantity_is_left_to_the_matching_as_it_was():
    """The sum does not fit, so nothing is split, and the frozen matching and comparison see exactly the line they saw before."""
    purchase, document = po(order(["10", "20"])), confirmation([confirmed("25")])
    split, records, findings = findings_of(document, purchase)
    assert split is document and records == []
    assert findings == compare(match_lines(document, purchase, NoDecider()), document, purchase, "confirmation")
    assert {item.reason for item in findings.uncompared} == {"match uncertain"}


def test_the_lines_left_are_matched_by_the_frozen_matching_without_the_order_lines_of_the_split():
    """A plain line of the document is paired as before, an extra line stays extra and an order line nothing answers stays missing,
    while the order lines of the split are in no list of the lines left: they are paired already."""
    purchase = po([line("KM-2", "5", "3.20", unit="pc", basis="1", date=DAY), *order(["10", "20"]), line("KM-4", "7", "1.00", unit="pc", basis="1")])
    document = confirmation([confirmed("30"), confirmed("5", code="KM-2", price="3.20", desc="Pakking"), confirmed("2", code="KM-5", desc="Extra")])
    split, records = split_combined(document, purchase)
    match = match_parts(split, purchase, records, NoDecider())
    assert [(pair.po_line_ids, pair.doc_line_ids, pair.basis) for pair in match.pairs] == [
        (["1"], ["2"], "code"), (["2"], ["1.1"], "code"), (["3"], ["1.2"], "code")]
    assert match.unmatched_po == ["4"] and match.extra_doc == ["3"] and match.uncertain == []
    findings = compare(match, split, purchase, "confirmation")
    assert [(f.field, f.po_line_ids, f.doc_line_ids, f.detail) for f in findings.flags] == [
        ("line_presence", ["4"], [], "missing line"), ("line_presence", [], ["3"], "extra line")]


def test_the_pairs_of_the_split_stand_among_the_pairs_by_code_in_the_order_of_their_order_lines():
    """The frozen matching lists the pairs by code in the order of their first order line, then the others; the pairs of the split
    stand in that order among those it made itself, so that its record reads as if the matching had paired the parts."""
    purchase = po([*order(["10", "20"]), line("KM-2", "5", "3.20", unit="pc", basis="1"), line("KM-3", "7", "1.00", unit="pc", basis="1")])
    document = confirmation([confirmed("7", code="KM-3"), confirmed("5", code="KM-2", price="3.20"), confirmed("30")])
    split, records = split_combined(document, purchase)
    match = match_parts(split, purchase, records, NoDecider())
    assert [pair.po_line_ids for pair in match.pairs] == [["1"], ["2"], ["3"], ["4"]]
    assert [pair.doc_line_ids for pair in match.pairs] == [["3.1"], ["3.2"], ["2"], ["1"]]


def test_without_a_record_the_pairs_are_those_of_the_frozen_matching():
    purchase, document = po(order(["10", "20"])), confirmation([confirmed("20")])
    assert match_parts(document, purchase, [], NoDecider()) == match_lines(document, purchase, NoDecider())


# --- the made-up confirmations of aid/practice/combined ---

def practice(case):
    """The order and the confirmation of a practice case, read as the aid reads them: the PO reader and the template parser."""
    return read_with_parser(COMBINED / f"{case.name}.pdf", "confirmation"), read_po_pdf(COMBINED / f"po_{case.po_number}.pdf")


def goes_to_buyer(findings, line_id: str) -> bool:
    """Whether a finding of the comparison, a flag or an uncompared item, is about the line of the document or one of its parts."""
    return any(one == line_id or one.startswith(f"{line_id}.") for item in (*findings.flags, *findings.uncompared) for one in item.doc_line_ids)


@pytest.mark.parametrize("case", COMBINED_CASES, ids=[case.name for case in COMBINED_CASES])
def test_each_practice_confirmation_ends_as_its_expected_row_says(case):
    """Each confirmation of aid/practice/combined, read by the parser, with its order read by the PO reader and the setting's step,
    ends as its rows of expected.csv say: a line goes to the buyer, with a difference or a doubt on it, or not."""
    document, purchase = practice(case)
    split, records, findings = findings_of(document, purchase)
    rows = [row for row in expected(COMBINED) if row["file"] == f"{case.name}.pdf"]
    assert [(row["item_code"], row["quantity"]) for row in rows] == [(one.item_code.value, one.quantity.value) for one in document.lines]
    assert [goes_to_buyer(findings, one.line_id) for one in document.lines] == [row["to_buyer"] == "yes" for row in rows]


def test_the_practice_documents_that_match_are_split_and_the_ones_that_cannot_be_are_not():
    split = {case.name: [one.line_id for one in split_combined(*practice(case))[0].lines] for case in COMBINED_CASES}
    assert split == {
        "c01_matches": ["1.1", "1.2"], "c02_late_for_line_2": ["1.1", "1.2"], "c03_price_differs": ["1.1", "1.2"],
        "c04_partial_quantity": ["1"], "c05_prices_differ_on_the_order": ["1"], "c06_second_line_same_article": ["1", "2"],
        "c07_equal_quantities": ["1.1", "1.2"], "c08_three_order_lines": ["1.1", "1.2", "1.3"], "c09_beside_a_plain_line": ["1.1", "1.2", "2"]}


def test_the_practice_confirmation_with_a_late_date_is_a_difference_on_the_second_order_line_only():
    case = next(case for case in COMBINED_CASES if case.name == "c02_late_for_line_2")
    document, purchase = practice(case)
    split, records, findings = findings_of(document, purchase)
    [flag] = findings.flags
    assert (flag.field, flag.po_line_ids, flag.doc_line_ids, flag.detail, flag.po_value.value, flag.doc_value.value) == (
        "delivery_date", ["2"], ["1.2"], "later", "2026-11-16", "2026-12-21")
    assert flag.doc_value.source.line == document.lines[0].delivery_date.source.line and findings.uncompared == []


def test_the_practice_confirmation_with_a_price_that_differs_has_a_flag_on_each_order_line():
    case = next(case for case in COMBINED_CASES if case.name == "c03_price_differs")
    split, records, findings = findings_of(*practice(case))
    assert [(f.field, f.po_line_ids, f.po_value.value, f.doc_value.value) for f in findings.flags] == [
        ("price", ["1"], "12.50", "13.50"), ("price", ["2"], "12.50", "13.50")]
    assert {flag.doc_value.source.text for flag in findings.flags} == {split.lines[0].unit_price.source.text}


def test_the_practice_confirmation_beside_a_plain_line_pairs_the_plain_line_by_its_code():
    case = next(case for case in COMBINED_CASES if case.name == "c09_beside_a_plain_line")
    document, purchase = practice(case)
    split, records = split_combined(document, purchase)
    match = match_parts(split, purchase, records, NoDecider())
    assert [(pair.po_line_ids, pair.doc_line_ids) for pair in match.pairs] == [(["1"], ["1.1"]), (["2"], ["1.2"]), (["3"], ["2"])]
    assert [(record.line_id, [part.po_line_id for part in record.parts]) for record in records] == [("1", ["1", "2"])]


# --- what the review page says of a split ---

def test_the_page_says_one_line_for_a_split_in_both_languages(tmp_path, madeup_out):
    """A case in which a line was split (step 04_combined) has one row more in the list of what agrees, at its end, for the split: the
    order lines in the column of the lines and, in the column of the document, "regel 1 en 2 samen bevestigd op één regel", or in
    English "lines 1 and 2 confirmed together on one line". The rows of the comparison before it are what they were."""
    d, c, r = combined_run(tmp_path, madeup_out, "c02_late_for_line_2")
    view = load_case_view(c, d.store)
    *others, last = view.matches
    assert (last.item_id, last.field, last.line, last.po_value, last.doc_value) == (f"M{len(view.matches)}", "line_presence", "1, 2", "", "combined")
    assert page_rows([last], "nl") == [[last.item_id, "Regel aanwezig", "1, 2", "", "regel 1 en 2 samen bevestigd op één regel", "", "", ""]]
    assert page_rows([last], "en") == [[last.item_id, "Line present", "1, 2", "", "lines 1 and 2 confirmed together on one line", "", "", ""]]
    assert [row.item_id for row in others] == [f"M{n}" for n in range(1, len(others) + 1)] and all(row.doc_value != "combined" for row in others)
    assert [row.doc_value for row in others if row.field == "line_presence"] == ["matched", "matched"] and len(view.flags) == 1


def test_the_page_names_three_lines_with_a_comma_and_the_word_for_and(tmp_path, madeup_out):
    d, c, r = combined_run(tmp_path, madeup_out, "c08_three_order_lines")
    [last] = [row for row in load_case_view(c, d.store).matches if row.doc_value == "combined"]
    assert last.line == "1, 2, 3"
    assert page_rows([last], "nl")[0][4] == "regel 1, 2 en 3 samen bevestigd op één regel"
    assert page_rows([last], "en")[0][4] == "lines 1, 2 and 3 confirmed together on one line"


def test_a_case_without_a_split_has_no_such_row(tmp_path, madeup_out):
    """No row without the step: a case run with the setting off, one in which nothing was split, and one whose step file cannot be read
    show the rows of the comparison and no more, and the page never raises for the file."""
    for name, on in (("c01_matches", False), ("c04_partial_quantity", True)):
        d, c, r = combined_run(tmp_path / name, madeup_out, name, on=on)
        assert all(row.doc_value != "combined" for row in load_case_view(c, d.store).matches), name
    d, c, r = combined_run(tmp_path / "broken", madeup_out, "c02_late_for_line_2")
    shown = len(load_case_view(c, d.store).matches)
    for text in ("{not json", '{"combined": 7}', '{"combined": [{"line_id": "1"}]}', "[]"):
        (c.root / "steps" / "04_combined.json").write_text(text, encoding="utf-8")
        assert len(load_case_view(c, d.store).matches) == shown - 1, text


def test_the_two_languages_have_the_line_and_the_word_for_and():
    assert (STRINGS["nl"]["pair:combined"], STRINGS["nl"]["combined_and"]) == ("regel {lines} samen bevestigd op één regel", "en")
    assert (STRINGS["en"]["pair:combined"], STRINGS["en"]["combined_and"]) == ("lines {lines} confirmed together on one line", "and")
