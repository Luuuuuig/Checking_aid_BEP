"""Tests of the two checks of Task 14 of P31 (aid/proven_amounts.py; the reviewer's sweep of 7 December 2026): a price proven by its line
total, and a transport charge that states no quantity and no unit.

The first check gives a confirmation line that prints a line total and no unit price the price of its order line, when the line's
quantity times that price, per the order's price basis, is the printed total to the cent and the total stands on the line's own row of the
document. The second gives a transport charge that the matching paired with the order's free-text line for transport the quantity and the
unit of that order line, when its quantity is 1. The frozen matching and comparison (aid/matching.py, aid/comparison.py) are run here as
they are, on the document the step gives and the order, so that what the buyer would see is what they find. The documents are small
made-up ones; the scan is a searchable copy made with a stand-in for the OCR engine (aid/tests/test_supplier_llm.py). No test calls a
service, a model or the network. Made-up data only."""
import json
import random
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

from aid import own_words
from aid.comparison import compare
from aid.decider import NoDecider
from aid.matching import MatchResult, Pair, match_lines
from aid.practice.make import AMOUNTS_CASES
from aid.proven_amounts import (FREE_TEXT_CODES, TRANSPORT_WORDS, Charge, DocumentText, Total, document_text, names_transport,
                                prove_by_total, settle_transport)
from aid.readers import ocr_text
from aid.readers.llm_client import LlmResponse
from aid.readers.pdf_text import TextLine, extract_lines
from aid.readers.price_basis import fill_po_basis
from aid.readers.supplier_llm import read_supplier_document
from aid.schema import BasisDoubt, DocLine, DocValue, Document, SourceRef
from aid.tests.conftest import REPO_ROOT
from aid.tests.fakes import line, po
from aid.tests.test_mailbox import Replaying
from aid.tests.test_supplier_llm import cells, made

DAY = "2026-11-16"
ROW = "1 KM-3120 Kogelkraan DN25 6 st 167,40 16-11-2026"          # the row of a line that prints a line total and no price
AT = 8                                                           # the line of the page it stands on


def cited(text: str, value: str | None = None, row: str = ROW, number: int = AT, uncertain: bool = False) -> DocValue:
    """A value as a reader gives it: its text, its normal form, and the whole row it stands on as its source."""
    return DocValue(value=text if value is None else value, text=text, source=SourceRef(page=1, line=number, text=row), uncertain=uncertain)


def printed(row: str = ROW, number: int = AT, qty: str = "6", in_unit: str = "pc", code: str = "KM-3120", line_id: str = "1",
            **changes: DocValue) -> DocLine:
    """The line of a confirmation as a perfect reader reads a row that prints a line total and no price (a model is told that a line total
    is no price): the code, the description, the quantity and its unit and the delivery day, each citing the row, and no price at all.
    Any value can be given instead by its field name."""
    values = {"item_code": cited(code, row=row, number=number), "description": cited("Kogelkraan DN25", row=row, number=number),
              "quantity": cited(qty, row=row, number=number), "unit": cited("st", in_unit, row, number),
              "delivery_date": cited("16-11-2026", DAY, row, number)}
    return DocLine(line_id=line_id, **(values | changes))


def confirmed(*lines: DocLine, currency: str = "EUR") -> Document:
    return Document(kind="confirmation", currency=DocValue(value=currency, text=currency), lines=list(lines))


def ordered(price: str = "27.90", quantity: str = "6", basis: str | None = "1", unit: str = "pc", code: str = "KM-3120",
            desc: str = "Kogelkraan DN25", **more: str) -> DocLine:
    return line(code, quantity, price, desc=desc, date=DAY, unit=unit, basis=basis, **more)


def order(*lines: DocLine, currency: str = "EUR") -> Document:
    """The order as the comparison reads it: a line that states no price basis is per one (fill_po_basis)."""
    return fill_po_basis(po(list(lines), currency=currency))[0]


def text_of(*rows: tuple[int, str], confidence: dict[tuple[int, int], float] | None = None) -> DocumentText:
    """The lines of a document: (the line of page 1, its text), with the confidence OCR read some of them at."""
    return DocumentText(lines=tuple(TextLine(page=1, line=number, text=text, x0=50.0, top=100.0 + 14 * number) for number, text in rows),
                        confidence=confidence or {})


def prove(document: Document, purchase: Document, text: DocumentText | None = None):
    """The first check on a confirmation and its order: the pairs by the frozen matching, then the step."""
    match = match_lines(document, purchase, NoDecider())
    return prove_by_total(document, purchase, match, text if text is not None else text_of((AT, ROW))), match


def findings_of(document: Document, purchase: Document, match: MatchResult):
    return compare(match, document, purchase, "confirmation")


def price_of(findings) -> list[tuple]:
    """What the comparison found of the price, line by line: a match, a difference, or a reason it could not compare."""
    return sorted([("same", *m.po_line_ids, m.value) for m in findings.matches if m.field == "price"]
                  + [("different", *f.po_line_ids, f.po_value.value, f.doc_value.value) for f in findings.flags if f.field == "price"]
                  + [(u.reason, *u.po_line_ids) for u in findings.uncompared if u.field == "price"])


# --- the first check: a price proven by its line total ---

def test_a_total_that_is_the_quantity_times_the_order_price_gives_the_line_that_price():
    """6 pieces at 27,90 are 167,40, which the row prints: the line gets the order line's price as its unit price, with the total as its text
    and its row as its source and the origin "amount", and the price basis the order states with the same origin. The comparison, run as
    it is, compares that price as any price and finds it the same: no item for the price. The record says what was done."""
    purchase = order(ordered())
    (proven, [record]), match = prove(confirmed(printed()), purchase)
    [one] = proven.lines
    source = SourceRef(page=1, line=AT, text=ROW)
    assert one.unit_price == DocValue(value="27.90", text="167,40", source=source, origin="amount")
    assert one.price_basis == DocValue(value="1", text="167,40", source=source, origin="amount")
    assert (one.quantity, one.unit, one.net_price, one.discount_pct) == (printed().quantity, printed().unit, DocValue(), DocValue())
    assert record == Total(line_id="1", po_line_id="1", quantity="6", price="27.90", basis="1", expected="167.40", printed=["167,40"], given=True,
                           text="167,40", source=source, why=None)
    findings = findings_of(proven, purchase, match)
    assert price_of(findings) == [("same", "1", "27.90")] and findings.flags == [] and findings.uncompared == []


def test_the_comparison_leaves_the_same_line_total_only_without_the_step():
    """The line as the reader gives it, which is what the setting off leaves: "total only", as the made-up case MU06 shows today."""
    document, purchase = confirmed(printed()), order(ordered())
    match = match_lines(document, purchase, NoDecider())
    assert price_of(findings_of(document, purchase, match)) == [("total only", "1")]


def test_the_price_is_given_per_the_basis_of_the_order():
    """500 pieces at 4,50 per 100 are 22,50: the line gets 4.50 and the basis 100, the order's own, so that the comparison converts
    nothing and finds the price the same."""
    row = "2 KM-3121 Sluitring M8 500 st 22,50 16-11-2026"
    purchase = order(ordered(price="4.50", quantity="500", basis="100", code="KM-3121", desc="Sluitring M8"))
    document = confirmed(printed(row=row, qty="500", code="KM-3121", line_id="2"))
    (proven, [record]), match = prove(document, purchase, text_of((AT, row)))
    assert (proven.lines[0].unit_price.value, proven.lines[0].price_basis.value, record.given, record.basis, record.expected) == (
        "4.50", "100", True, "100", "22.50")
    assert price_of(findings_of(proven, purchase, match)) == [("same", "1", "4.50")]


def test_the_order_price_after_its_discount_is_what_the_total_proves():
    """An order line at 10,00 less 10 percent is 9,00 net: 6 pieces are 54,00. The line gets that net price, 9.00, the one the comparison
    reads the order line's as, and the comparison finds it the same."""
    row = "1 KM-3120 Kogelkraan DN25 6 st 54,00 16-11-2026"
    purchase = order(ordered(price="10.00", discount="10"))
    (proven, [record]), match = prove(confirmed(printed(row=row)), purchase, text_of((AT, row)))
    assert (record.given, record.price, record.expected, proven.lines[0].unit_price.value) == (True, "9.00", "54.00", "9.00")
    assert price_of(findings_of(proven, purchase, match)) == [("same", "1", "9.00")]


def test_a_net_price_with_more_decimals_than_the_comparison_reads_is_compared_at_the_precision_it_reads():
    """An order line at 10,00 less 12,53 percent is 8,747 net; the comparison reads that at the cent, 8,75 (rounded half up), and finds a
    price the same that rounds to it. 100 pieces make 874,70, a total that allows only the prices from 8,74695 up to 8,74705, all of
    which round to 8,75: the line is given the price, and the comparison finds it the same at 8.75."""
    row = "1 KM-3120 Kogelkraan DN25 100 st 874,70 16-11-2026"
    purchase = order(ordered(price="10.00", quantity="100", discount="12.53"))
    (proven, [record]), match = prove(confirmed(printed(row=row, qty="100")), purchase, text_of((AT, row)))
    assert (record.given, record.price, record.expected, proven.lines[0].unit_price.value) == (True, "8.747", "874.70", "8.747")
    assert price_of(findings_of(proven, purchase, match)) == [("same", "1", "8.75")]


def test_the_net_price_of_the_order_is_what_the_total_proves_when_the_order_states_one():
    row = "1 KM-3120 Kogelkraan DN25 6 st 52,50 16-11-2026"
    purchase = order(ordered(price="10.00", net_price="8.75"))
    (proven, [record]), match = prove(confirmed(printed(row=row)), purchase, text_of((AT, row)))
    assert (record.given, record.price, proven.lines[0].unit_price.value) == (True, "8.75", "8.75")
    assert price_of(findings_of(proven, purchase, match)) == [("same", "1", "8.75")]


@pytest.mark.parametrize("total", ["167,41", "167,39", "168,40", "167,00", "16,74", "1.674,00"])
def test_a_total_that_is_not_exactly_that_sum_gives_no_price(total):
    """The total one cent off (and every other that is not the sum): the line keeps "total only", the step gives it no price, and the
    record names the total printed beside the order's price times the quantity, in words."""
    row = f"1 KM-3120 Kogelkraan DN25 6 st {total} 16-11-2026"
    document, purchase = confirmed(printed(row=row)), order(ordered())
    (proven, [record]), match = prove(document, purchase, text_of((AT, row)))
    assert proven == document and record.given is False and record.printed == [total] and record.expected == "167.40"
    assert record.text is None and record.source == SourceRef(page=1, line=AT, text=row) and total in record.why and "6 x 27.90 = 167.40" in record.why
    assert price_of(findings_of(proven, purchase, match)) == [("total only", "1")]


def test_a_total_one_cent_off_is_never_made_the_same():
    """Over many quantities, prices and price bases, with the frozen comparison run as it is: a printed total one cent (or two) beside the
    sum is never a price the comparison finds the same, and the line stays "total only". The total that is the sum is given the order's
    price, which the comparison finds the same, wherever the total allows no price that the comparison would flag: every price that a
    fine grid holds and that makes the printed total, rounded to the cent, is one that rounds to the order's price at the precision the
    comparison reads it at. A line the step refuses though its total is the sum allows such a price, which the grid then finds."""
    rng, given, refused = random.Random(14), 0, 0
    for _ in range(600):
        basis, quantity = rng.choice(("1", "1", "100", "1000")), rng.choice((1, 2, 3, 6, 12, 24, 100, 150, 250, 500, 1000, 2500))
        decimals = rng.choice((2, 2, 3))
        price = (Decimal(rng.randint(1, 99999)) / 10 ** decimals).quantize(Decimal(1).scaleb(-decimals))
        exact = (Decimal(quantity) * price / Decimal(basis)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        for step in (-2, -1, 0, 1, 2):
            total = exact + Decimal(step) / 100
            if total <= 0 or total == Decimal(quantity):                       # (a total equal to the quantity is none: tested apart)
                continue
            text = f"{total:,.2f}".translate(str.maketrans(",.", ".,"))
            row = f"1 KM-3120 Kogelkraan DN25 {quantity} st {text} 16-11-2026"
            purchase = order(ordered(price=str(price), quantity=str(quantity), basis=basis))
            (proven, [record]), match = prove(confirmed(printed(row=row, qty=str(quantity))), purchase, text_of((AT, row)))
            outcome = price_of(findings_of(proven, purchase, match))
            if record.given:
                given += 1
                assert step == 0 and proven.lines[0].unit_price.value == str(price) and outcome == [("same", "1", format(price, "f"))], (row, price, basis)
                assert not allows_a_different_price(price, quantity, basis, total, max(2, decimals)), (row, price, basis)
            else:
                assert outcome == [("total only", "1")] and proven == confirmed(printed(row=row, qty=str(quantity))), (row, price, basis, step)
                if step == 0:
                    refused += 1
                    assert allows_a_different_price(price, quantity, basis, total, max(2, decimals)), (row, price, basis)
    assert given > 100 and refused > 20


def allows_a_different_price(price: Decimal, quantity: int, basis: str, total: Decimal, places: int) -> bool:
    """Whether a price exists, on a grid of a hundredth of a unit of the order price's last place, that makes the total (a supplier that
    rounds the total of its price to the cent) and that the comparison would find different from the order's: one that rounds, at
    `places` decimals half up, to another price than the order's does. The grid runs over two units of the last place on each side."""
    unit = Decimal(1).scaleb(-places)
    ordered_price = price.quantize(unit, rounding=ROUND_HALF_UP)
    fine = unit / 100
    for number in range(-200, 201):
        other = price + fine * number
        if other > 0 and (Decimal(quantity) * other / Decimal(basis)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == total:
            if other.quantize(unit, rounding=ROUND_HALF_UP) != ordered_price:
                return True
    return False


def test_a_total_that_allows_a_price_the_comparison_would_flag_gives_no_price():
    """10 pieces at 45,00 per 100 make 4,50, but so do 10 pieces at 45,04 per 100 (4,504): the total allows every price from 44,95 up to
    but not including 45,05, and the comparison finds only 44,995 up to 45,005 the same as the order's. The same at 3 decimals: 1 piece at
    0,125 prints 0,13 (rounded half up), a total that 0,128 makes as well. A total of 150 pieces at 1,07 per 100 (1,605, which prints 1,61)
    is the least obvious: the prices that make 1,61 run up to 1,0766, past the 1,075 where the comparison reads 1,08."""
    row = "1 KM-3120 Kogelkraan DN25 10 st 4,50 16-11-2026"
    purchase = order(ordered(price="45.00", quantity="10", basis="100"))
    (proven, [record]), match = prove(confirmed(printed(row=row, qty="10")), purchase, text_of((AT, row)))
    assert record.given is False and record.expected == "4.50" and "cannot tell" in record.why and "45.00" in record.why
    assert "from 44.95 up to but not including 45.05" in record.why and "from 44.995 up to but not including 45.005" in record.why
    assert price_of(findings_of(proven, purchase, match)) == [("total only", "1")]
    row = "1 KM-3120 Kogelkraan DN25 1 st 0,13 16-11-2026"
    purchase = order(ordered(price="0.125", quantity="1"))
    (proven, [record]), _ = prove(confirmed(printed(row=row, qty="1")), purchase, text_of((AT, row)))
    assert record.given is False and proven.lines[0].unit_price == DocValue()
    row = "1 KM-3120 Kogelkraan DN25 150 st 1,61 16-11-2026"
    purchase = order(ordered(price="1.07", quantity="150", basis="100"))
    (proven, [record]), _ = prove(confirmed(printed(row=row, qty="150")), purchase, text_of((AT, row)))
    assert record.given is False and record.expected == "1.61" and "up to but not including 1.0766" in record.why
    row = "1 KM-3120 Kogelkraan DN25 100 st 1,07 16-11-2026"                  # the same price with a total that is exact: given
    (proven, [record]), _ = prove(confirmed(printed(row=row, qty="100")), purchase, text_of((AT, row)))
    assert record.given is True and record.expected == "1.07"


def test_a_total_that_stands_on_no_row_of_the_document_gives_no_price():
    """The model's source names a row that holds the total, and the document's own text lines hold no such row (the total stands on a row
    of its own below the line, or the quote is not in the text at all): the total is not proven to stand on the line's own row."""
    document, purchase = confirmed(printed()), order(ordered())
    below = text_of((AT, "1 KM-3120 Kogelkraan DN25 6 st 16-11-2026"), (AT + 1, "Totaal regel 1: 167,40"))
    (proven, [record]), _ = prove(document, purchase, below)
    assert proven == document and record.given is False and record.printed == [] and "row" in record.why
    (proven, [record]), _ = prove(document, purchase, text_of((AT, "something else entirely")))
    assert proven == document and record.given is False and "row" in record.why
    (proven, [record]), _ = prove(document, purchase, text_of())
    assert proven == document and record.given is False and "no text" in record.why
    proven, [record] = prove_by_total(document, purchase, match_lines(document, purchase, NoDecider()), None)
    assert proven == document and record.given is False and "no text" in record.why


def test_the_total_must_stand_on_the_row_the_quantity_stands_on_and_not_on_a_row_a_value_of_the_line_cites():
    """The row of the line is the row its quantity cites. A total printed on the row above or below, which another value of the line cites
    (so that the comparison counts it as the line's total, and calls the line "total only"), is no total of the line's own row."""
    purchase = order(ordered())
    row, apart = "1 KM-3120 6 st 16-11-2026", "Kogelkraan DN25 167,40"
    for neighbour in (AT - 1, AT + 1):
        document = confirmed(printed(row=row, description=cited("Kogelkraan DN25", row=apart, number=neighbour)))
        (proven, [record]), match = prove(document, purchase, text_of((AT, row), (neighbour, apart)))
        assert proven == document and record.given is False and record.printed == [] and "row" in record.why, neighbour
        assert price_of(findings_of(proven, purchase, match)) == [("total only", "1")]


def test_the_row_is_found_by_the_quote_of_the_source_when_the_model_counts_its_line_wrongly():
    """A model counts the lines of a page in its own way: the row is the line of the page that holds the quote, so a line number that is
    one off still finds it, while a quote that stands on two lines is not told apart by anything but the number."""
    purchase = order(ordered())
    (proven, [record]), _ = prove(confirmed(printed(number=AT + 1)), purchase, text_of((AT, ROW)))
    assert record.given is True and proven.lines[0].unit_price.value == "27.90" and proven.lines[0].unit_price.source.line == AT
    twice = text_of((AT, ROW), (AT + 5, ROW))
    (_, [one]), _ = prove(confirmed(printed()), purchase, twice)
    assert one.given is True                                     # the number the model gives is one of the two lines
    (_, [none]), _ = prove(confirmed(printed(number=AT + 2)), purchase, twice)
    assert none.given is False


def test_the_quantity_must_stand_on_its_row_as_a_whole_number():
    """The row that the quote finds is the line's own row only when the quantity's text stands on it as a whole number: a 6 inside 167,40
    is no quantity of 6, and a quantity that the row does not print is no proof of a sum."""
    purchase = order(ordered())
    row = "1 KM-3120 Kogelkraan DN25 st 167,40 16-11-2026"
    document = confirmed(printed(row=row))
    (proven, [record]), _ = prove(document, purchase, text_of((AT, row)))
    assert proven == document and record.given is False and "row" in record.why and record.source is None
    for text in ("6 st", "6"):
        row = f"1 KM-3120 Kogelkraan DN25 {text} 167,40 16-11-2026"
        (_, [record]), _ = prove(confirmed(printed(row=row)), purchase, text_of((AT, row)))
        assert record.given is True, text


def test_a_line_that_prints_a_price_is_left_alone():
    """A line that states a unit price or a net price is compared as it is: the step looks at no line the comparison would not call
    total only."""
    purchase = order(ordered())
    for name in ("unit_price", "net_price"):
        document = confirmed(printed(**{name: cited("27,90", "27.90")}))
        (proven, records), _ = prove(document, purchase)
        assert proven is document and records == []


def test_a_line_that_states_a_discount_is_left_alone():
    """The total may be before or after the discount, which the step cannot tell: a line that states a discount keeps "total only"."""
    document, purchase = confirmed(printed(discount_pct=cited("10 %", "10"))), order(ordered())
    (proven, [record]), match = prove(document, purchase)
    assert proven == document and record.given is False and "discount" in record.why
    assert price_of(findings_of(proven, purchase, match)) == [("total only", "1")]


@pytest.mark.parametrize("unit", ["m", "box"])
def test_a_line_in_another_unit_than_its_order_line_is_left_alone(unit):
    """The comparison compares a price only in one unit, and a total in another unit proves no price per the order's unit."""
    document, purchase = confirmed(printed(in_unit=unit)), order(ordered())
    (proven, [record]), _ = prove(document, purchase)
    assert proven == document and record.given is False and "unit" in record.why and unit in record.why


def test_a_line_that_states_no_unit_is_left_alone_when_the_order_states_one():
    document, purchase = confirmed(printed(unit=DocValue())), order(ordered())
    (proven, [record]), _ = prove(document, purchase)
    assert proven == document and record.given is False and "unit" in record.why


def test_a_line_and_an_order_that_both_state_no_unit_are_in_the_same_unit():
    """As the comparison reads them: the step gives the price all the same."""
    document, purchase = confirmed(printed(unit=DocValue())), order(ordered(unit=""))
    (proven, [record]), match = prove(document, purchase)
    assert record.given is True and price_of(findings_of(proven, purchase, match)) == [("same", "1", "27.90")]


@pytest.mark.parametrize("name, why", [("quantity", "the quantity of the line is marked unreadable"), ("unit", None), ("item_code", None)])
def test_a_value_marked_uncertain_is_no_proof(name, why):
    """A quantity that the reader marks as unverified is no basis for a sum: the line is looked at and left, with the reason. A unit that
    it marks so makes the comparison say "unreadable or unverified source" for the price first, and an item code that it marks so makes the
    frozen matching leave the line to the decider as an uncertain pair: the step looks at neither, and gives nothing."""
    value = cited("6", row=ROW) if name == "quantity" else cited("st", "pc") if name == "unit" else cited("KM-3120")
    document = confirmed(printed(**{name: value.model_copy(update={"uncertain": True})}))
    (proven, records), _ = prove(document, order(ordered()))
    assert proven is document and [record.why for record in records] == ([why] if why else [])


def test_a_line_without_a_quantity_is_not_proven():
    document = confirmed(printed(quantity=DocValue()))
    (proven, records), _ = prove(document, order(ordered()))
    assert proven is document and [(record.given, record.why) for record in records] == [(False, "the line states no quantity")]


def test_a_price_basis_the_line_states_that_the_order_does_not_is_left_alone_and_the_same_one_is_kept():
    """A basis another than the order's means the supplier prices otherwise than the order: the line stays "total only". A basis equal to
    the order's is the line's own and is kept as it is."""
    purchase = order(ordered())
    other = confirmed(printed(price_basis=cited("per 100", "100")))
    (proven, [record]), _ = prove(other, purchase)
    assert proven == other and record.given is False and "price basis" in record.why
    own = printed(price_basis=cited("per stuk", "1"))
    (proven, [record]), _ = prove(confirmed(own), purchase)
    assert record.given is True and proven.lines[0].price_basis == own.price_basis
    doubted = confirmed(printed(price_basis=DocValue(value="1", text="1", uncertain=True)))
    (proven, records), _ = prove(doubted, purchase)                      # the comparison says "unreadable or unverified source" first
    assert proven is doubted and records == []
    settled_in_doubt = confirmed(printed(price_basis=DocValue(value="1", text="Prijs per stuk", origin="title",
                                                               doubt=BasisDoubt(basis="100", by="amount", text="167,40"))))
    (proven, [record]), _ = prove(settled_in_doubt, purchase)
    assert proven == settled_in_doubt and record.given is False and "in doubt" in record.why


def test_an_amount_equal_to_the_quantity_or_a_percentage_or_a_negative_amount_is_no_total():
    """The amounts of the row are those the comparison counts: not the quantity or the discount, and the step adds that a percentage is no
    total and a minus sign before an amount makes it no total."""
    purchase = order(ordered(price="1.00", quantity="10"))
    row = "1 KM-3120 Kogelkraan DN25 10 st 10,00 16-11-2026"                 # 10 pieces at 1,00 make 10,00, which is the quantity too
    document = confirmed(printed(row=row, qty="10"))
    (proven, records), _ = prove(document, purchase, text_of((AT, row)))
    assert proven is document and records == []
    row = "1 KM-3120 Kogelkraan DN25 10 st 10,00 12,00 16-11-2026"       # another amount makes the comparison call the line total only
    document = confirmed(printed(row=row, qty="10"))
    (proven, [record]), _ = prove(document, purchase, text_of((AT, row)))
    assert proven == document and record.given is False and record.printed == ["12,00"] and record.expected == "10.00"
    purchase = order(ordered())
    for row in ("1 KM-3120 Kogelkraan DN25 6 st 167,40 % 16-11-2026", "1 KM-3120 Kogelkraan DN25 6 st -167,40 16-11-2026",
                "1 KM-3120 Kogelkraan DN25 6 st 167,40% 16-11-2026", f"1 KM-3120 Kogelkraan DN25 6 st {chr(0x2212)}167,40 16-11-2026"):
        document = confirmed(printed(row=row))
        (proven, [record]), _ = prove(document, purchase, text_of((AT, row)))
        assert proven == document and record.given is False, row


def test_a_row_with_several_amounts_is_proven_by_the_one_that_is_the_sum():
    """A row that prints the net total and the total with tax, or any other amount beside the line total: the line total is the one that
    is the order's price times the quantity, and the record lists every amount printed."""
    row = "1 KM-3120 Kogelkraan DN25 6 st 167,40 202,55 16-11-2026"
    (proven, [record]), _ = prove(confirmed(printed(row=row)), order(ordered()), text_of((AT, row)))
    assert record.given is True and record.printed == ["167,40", "202,55"] and record.text == "167,40" and proven.lines[0].unit_price.text == "167,40"
    row = "1 KM-3120 Kogelkraan DN25 6 st 12,00 202,55 16-11-2026"
    (proven, [record]), _ = prove(confirmed(printed(row=row)), order(ordered()), text_of((AT, row)))
    assert record.given is False and record.printed == ["12,00", "202,55"]


def test_a_total_with_a_thousands_mark_is_read_as_the_comparison_reads_an_amount():
    row = "1 KM-3120 Kogelkraan DN25 100 st 2.790,00 16-11-2026"
    (proven, [record]), match = prove(confirmed(printed(row=row, qty="100")), order(ordered(quantity="100")), text_of((AT, row)))
    assert record.given is True and record.expected == "2790.00" and proven.lines[0].unit_price.text == "2.790,00"


def test_only_a_matched_pair_or_a_split_pair_is_looked_at():
    """A merged pair, an uncertain pair, an extra line and an order line left alone are no pair of one order line and the lines that answer
    it: nothing is given. Of a split pair (several lines answering one order line) each line is proven by its own total."""
    purchase = order(ordered(quantity="100"))
    row_a, row_b = "1 KM-3120 Kogelkraan DN25 60 st 1.674,00 16-11-2026", "2 KM-3120 Kogelkraan DN25 40 st 1.116,00 16-11-2026"
    document = confirmed(printed(row=row_a, qty="60"), printed(row=row_b, number=AT + 1, qty="40", line_id="2"))
    text = text_of((AT, row_a), (AT + 1, row_b))
    match = match_lines(document, purchase, NoDecider())
    assert [(p.kind, p.doc_line_ids) for p in match.pairs] == [("split", ["1", "2"])]
    proven, records = prove_by_total(document, purchase, match, text)
    assert [(r.line_id, r.given, r.expected) for r in records] == [("1", True, "1674.00"), ("2", True, "1116.00")]
    assert [one.unit_price.value for one in proven.lines] == ["27.90", "27.90"]
    merged = MatchResult(pairs=[Pair(po_line_ids=["1", "2"], doc_line_ids=["1"], basis="code", confidence=1.0, kind="merged")],
                         unmatched_po=[], extra_doc=[], uncertain=[])
    assert prove_by_total(document, order(ordered(), ordered(code="KM-3121")), merged, text) == (document, [])
    uncertain = MatchResult(pairs=[], unmatched_po=[], extra_doc=[],
                            uncertain=[Pair(po_line_ids=["1"], doc_line_ids=["1"], basis="description", confidence=0.7, kind="matched")])
    assert prove_by_total(document, purchase, uncertain, text) == (document, [])


def test_a_cart_and_a_document_without_a_match_are_left_alone():
    document = confirmed(printed()).model_copy(update={"kind": "cart"})
    match = match_lines(document, order(ordered()), NoDecider())
    assert prove_by_total(document, order(ordered()), match, text_of((AT, ROW))) == (document, [])


def test_an_order_line_without_a_price_or_with_an_unreadable_one_is_no_proof():
    """No PO price: the comparison says so, and the step has nothing to prove against; a price marked uncertain is no price to prove by."""
    document = confirmed(printed())
    for purchase in (order(ordered(price="")), order(ordered().model_copy(update={"unit_price": DocValue(value="27.90", text="27,90", uncertain=True)}))):
        (proven, records), _ = prove(document, purchase)
        assert proven is document and all(record.given is False for record in records)


def test_values_that_are_no_numbers_are_left_to_the_comparison_and_the_step_raises_for_none():
    """A price, a basis or a quantity that is no number in normal form is a reader's error, which the comparison finds as it does today:
    the step gives nothing for it and raises nothing, so that the case fails or goes on where it always did."""
    document = confirmed(printed())
    for purchase in (order(ordered(price="abc")), order(ordered(basis="x")), order(ordered(basis="0")), order(ordered(price="NaN"))):
        (proven, records), _ = prove(document, purchase)
        assert proven is document and records == [], purchase.lines[0]
    six = confirmed(printed(quantity=DocValue(value="six", text="6", source=cited("6").source)))
    (proven, records), _ = prove(six, order(ordered()))                  # the comparison's own check of the quantity raises first
    assert proven is six and records == []
    huge = confirmed(printed(quantity=DocValue(value="9" * 80, text="6", source=cited("6").source)))
    (proven, [record]), _ = prove(huge, order(ordered()))                # a number no document prints: no sum is worked out from it
    assert proven == huge and record.given is False and "no number" in record.why


def test_the_documents_given_are_not_changed():
    document, purchase = confirmed(printed()), order(ordered())
    before = (document.model_dump_json(), purchase.model_dump_json())
    (proven, _), _ = prove(document, purchase)
    assert proven is not document and (document.model_dump_json(), purchase.model_dump_json()) == before


def test_each_line_is_proven_by_its_own_total_and_the_others_are_left_as_they_are():
    """A line with a price, a line whose total is the sum and a line whose total is not: only the second gets a price."""
    row2, row3 = "2 KM-3121 Sluitring M8 500 st 22,50 16-11-2026", "3 KM-3122 Pakking 4 st 20,01 16-11-2026"
    own_row = "1 KM-3120 Kogelkraan DN25 6 st 27,90 16-11-2026"
    priced = printed(row=own_row, unit_price=cited("27,90", "27.90", row=own_row), price_basis=DocValue(value="1", origin="assumed"))
    document = confirmed(priced, printed(row=row2, number=AT + 1, qty="500", code="KM-3121", line_id="2"),
                         printed(row=row3, number=AT + 2, qty="4", code="KM-3122", line_id="3"))
    purchase = order(ordered(), ordered(price="4.50", quantity="500", basis="100", code="KM-3121"), ordered(price="5.00", quantity="4", code="KM-3122"))
    text = text_of((AT, own_row), (AT + 1, row2), (AT + 2, row3))
    (proven, records), match = prove(document, purchase, text)
    assert [(r.line_id, r.given) for r in records] == [("2", True), ("3", False)]
    assert [(one.unit_price.value, one.unit_price.origin) for one in proven.lines] == [("27.90", None), ("4.50", "amount"), (None, None)]
    assert price_of(findings_of(proven, purchase, match)) == [("same", "1", "27.90"), ("same", "2", "4.50"), ("total only", "3")]


# --- the first check on a scan ---

def test_a_total_on_a_scan_counts_only_from_a_row_read_at_a_confidence_of_090(tmp_path, monkeypatch):
    """The searchable copy of a scan: the total stands on the row of the quantity, and text recognition read the row at 0.99 or, with one
    weak box among its words, at 0.46. The step proves the price by the first and not by the second (the confidence of Task 5)."""
    words = "1 KM-3120 Pomp 230 V 5 st 421,00 16-11-2026".split()
    purchase = order(ordered(price="84.20", quantity="5", desc="Pomp 230 V"))
    for weak, given in (((), True), ((7,), False), ((2,), False)):
        copy, record, _ = made(tmp_path / f"scan{len(weak)}{weak[0] if weak else ''}", monkeypatch, [cells(300, *words, weak=weak)])
        [row] = [one for one in extract_lines(copy) if "KM-3120" in one.text]
        read = printed(row=row.text, number=row.line, qty="5")
        document = confirmed(read)
        match = match_lines(document, purchase, NoDecider())
        proven, [total] = prove_by_total(document, purchase, match, copy)
        assert total.given is given, (weak, total.why)
        if given:
            assert proven.lines[0].unit_price == DocValue(value="84.20", text="421,00", source=SourceRef(page=1, line=row.line, text=row.text),
                                                         origin="amount")
        else:
            assert proven == document and "0.46" in total.why and "0.90" in total.why


def test_the_text_of_a_document_is_its_lines_and_the_confidence_of_the_rows_ocr_read(tmp_path, monkeypatch):
    """A searchable copy has the lines of its text layer and, beside them, the confidence of each row OCR read; a PDF with text has no
    such confidence, and what is no PDF, or cannot be read, has no text."""
    copy, record, _ = made(tmp_path / "copy", monkeypatch, [cells(300, "1", "KM-3120", "6", "st", "167,40"), cells(400, "Totaal", "167,40", weak=(1,))])
    found = document_text(copy)
    assert [one.text for one in found.lines] == ["1 KM-3120 6 st 167,40", "Totaal 167,40"]
    assert found.confidence == {(one.page, one.line): one.confidence for one in record.lines} and sorted(found.confidence.values()) == [0.46, 0.99]
    empty = DocumentText()
    assert document_text(tmp_path / "missing.pdf") == empty
    (tmp_path / "page.png").write_bytes(b"\x89PNG\r\n")
    assert document_text(tmp_path / "page.png") == empty
    (tmp_path / "broken.pdf").write_bytes(b"not a pdf")
    assert document_text(tmp_path / "broken.pdf") == empty
    (copy.with_suffix(".ocr.json")).write_text("{not json", encoding="utf-8")        # a record that cannot be read: a copy that proves nothing
    assert document_text(copy) == empty


def test_the_text_of_a_pdf_with_text_is_its_lines_with_no_confidence(madeup_out):
    found = document_text(madeup_out / "MU06_conf.pdf")
    assert [one.text for one in found.lines if "KM-0601" in one.text] == ["1 KM-0601 Magneetventiel 24 V 3 st 192,00 16-11-2026"]
    assert found.confidence == {}


# --- the second check: a transport charge ---

FREE = "INK"                                                    # the item code of a free-text line in the buyer's ERP


def charge(price: str = "45,00", description: str = "Transportkosten", row: str | None = None, number: int = AT + 1, **changes: DocValue) -> DocLine:
    """A confirmation row that prints a position, a few words and an amount: a charge. It states no quantity and no unit, and its price is
    the amount."""
    row = row or f"90 {description} {price} 16-11-2026"
    values = {"description": cited(description, row=row, number=number), "unit_price": cited(price, price.replace(",", "."), row, number),
              "price_basis": DocValue(value="1", origin="assumed"), "delivery_date": cited("16-11-2026", DAY, row, number)}
    return DocLine(line_id="90", **(values | changes))


def free_text(price: str = "45.00", quantity: str = "1", description: str = "Transportkosten", code: str = FREE, unit: str = "pc") -> DocLine:
    return line(code, quantity, price, desc=description, date=DAY, unit=unit, basis="1")


def settle(document: Document, purchase: Document):
    match = match_lines(document, purchase, NoDecider())
    return settle_transport(document, purchase, match), match


def test_a_transport_charge_gets_the_quantity_and_the_unit_of_the_order_line_when_that_is_one():
    """The order has a free-text line for transport of 1 piece at 45,00; the charge prints "Transportkosten 45,00" and no quantity and no
    unit (the frozen matching pairs it by its description). It gets 1 and the order line's unit, so that the comparison, run as it is,
    compares its price as any price, finds the price, the quantity and the unit the same, and its date is the only point left."""
    document = confirmed(printed(), charge())
    purchase = order(ordered(), free_text())
    (proven, [record]), match = settle(document, purchase)
    [first, second] = proven.lines
    assert first == document.lines[0] and (second.quantity, second.unit) == (DocValue(value="1", origin="assumed"), DocValue(value="pc", origin="assumed"))
    assert second.unit_price == document.lines[1].unit_price and second.description == document.lines[1].description
    assert record == Charge(line_id="90", po_line_id="2", item_code="INK", quantity="1", unit="pc", given=True, why=None)
    findings = findings_of(proven, purchase, match)
    assert ("same", "2", "45.00") in price_of(findings) and not findings.flags
    assert [(m.field, m.po_line_ids) for m in findings.matches if m.po_line_ids == ["2"] and m.field in ("quantity", "unit")] == [
        ("quantity", ["2"]), ("unit", ["2"])]


def test_the_same_charge_without_the_step_goes_to_the_buyer_for_its_quantity_its_unit_and_its_price():
    document, purchase = confirmed(printed(), charge()), order(ordered(), free_text())
    match = match_lines(document, purchase, NoDecider())
    findings = findings_of(document, purchase, match)
    assert [(f.field, f.detail) for f in findings.flags if f.po_line_ids == ["2"]] == [("quantity", "missing on the document"), ("unit", "missing on the document")]
    assert [(u.field, u.reason) for u in findings.uncompared if u.po_line_ids == ["2"]] == [("price", "unknown unit conversion")]


def test_an_order_line_of_two_leaves_the_charge_alone():
    """The order line states 2 pieces at 22,50: the step does not guess that the charge is for both, and the charge goes to the buyer as it
    does today."""
    document, purchase = confirmed(printed(), charge()), order(ordered(), free_text(price="22.50", quantity="2"))
    (proven, [record]), _ = settle(document, purchase)
    assert proven == document and record.given is False and record.quantity is None and "2" in record.why


def test_a_charge_whose_price_differs_is_a_difference_with_both_prices():
    """Compared as any price: 52,00 against 45,00 is a flag with both prices, and the step accepts nothing."""
    document, purchase = confirmed(printed(), charge(price="52,00")), order(ordered(), free_text())
    (proven, [record]), match = settle(document, purchase)
    assert record.given is True
    assert price_of(findings_of(proven, purchase, match)) == [("different", "2", "45.00", "52.00"), ("total only", "1")]


@pytest.mark.parametrize("changes", [{"quantity": DocValue(value="1", text="1")}, {"unit": DocValue(value="pc", text="st")},
                                     {"quantity": DocValue(value="1", text="1"), "unit": DocValue(value="pc", text="st")},
                                     {"quantity": DocValue(value="1", text="1", uncertain=True)}, {"unit": DocValue(uncertain=True)}])
def test_a_charge_that_states_a_quantity_or_a_unit_is_left_alone(changes):
    """It is the plan's charge only: one that states neither. A quantity or a unit that is printed, or that the reader could not read, is
    the document's own to compare."""
    document, purchase = confirmed(printed(), charge(**changes)), order(ordered(), free_text())
    (proven, records), _ = settle(document, purchase)
    assert proven is document and records == []


def test_only_the_free_text_line_for_transport_of_the_order_counts():
    """The order line must carry a free-text code and the words of a transport, on its own description or on the charge's: an article
    line that a charge was paired with, a code that only begins like the free-text code, and a free-text line for something else are not
    touched, though the matching pairs each with the row (the same description on both)."""
    for code, words in (("KM-3121", "Transportkosten"), ("INKOOP", "Transportkosten"), ("INK", "Keuringsrapport 3.1")):
        document, purchase = confirmed(printed(), charge(description=words)), order(ordered(), free_text(code=code, description=words))
        match = match_lines(document, purchase, NoDecider())
        assert [(p.po_line_ids, p.doc_line_ids) for p in match.pairs] == [(["1"], ["1"]), (["2"], ["90"])], (code, words)
        assert settle_transport(document, purchase, match) == (document, []), (code, words)


def test_a_charge_that_names_transport_in_its_own_words_counts_when_the_order_line_is_a_free_text_line():
    """The supplier words the charge as it likes ("Vracht en verpakking", "Carriage"); the order's free-text line is the buyer's
    "Transportkosten". The pair is made here by hand, as a pairing by the supplier's own words makes it: the step reads the pair."""
    for words in ("Vracht en verpakking", "Fracht und Verpackung", "Carriage", "Carriage and packing", "Frachtkosten"):
        document, purchase = confirmed(printed(), charge(description=words)), order(ordered(), free_text())
        match = MatchResult(pairs=[Pair(po_line_ids=["1"], doc_line_ids=["1"], basis="code", confidence=1.0, kind="matched"),
                                   Pair(po_line_ids=["2"], doc_line_ids=["90"], basis="model", confidence=0.95, kind="matched")],
                            unmatched_po=[], extra_doc=[], uncertain=[])
        proven, [record] = settle_transport(document, purchase, match)
        assert record.given is True and proven.lines[1].quantity.value == "1", words


def test_a_pair_that_is_not_a_matched_pair_of_one_line_and_one_order_line_is_left_alone():
    document, purchase = confirmed(printed(), charge()), order(ordered(), free_text())
    for pair in (Pair(po_line_ids=["2"], doc_line_ids=["90"], basis="model", confidence=0.95, kind="split"),
                 Pair(po_line_ids=["1", "2"], doc_line_ids=["90"], basis="model", confidence=0.95, kind="merged")):
        match = MatchResult(pairs=[pair], unmatched_po=[], extra_doc=[], uncertain=[])
        assert settle_transport(document, purchase, match) == (document, [])
    uncertain = MatchResult(pairs=[], unmatched_po=[], extra_doc=[],
                            uncertain=[Pair(po_line_ids=["2"], doc_line_ids=["90"], basis="model", confidence=0.6, kind="matched")])
    assert settle_transport(document, purchase, uncertain) == (document, [])


def test_a_charge_without_a_price_or_an_order_line_without_one_is_left_alone():
    """Nothing is then compared, so nothing is given: the quantity and the unit would only hide that the supplier states no price."""
    purchase = order(ordered(), free_text())
    document = confirmed(printed(), charge(unit_price=DocValue()))
    assert settle(document, purchase)[0] == (document, [])
    document = confirmed(printed(), charge())
    assert settle(document, order(ordered(), free_text(price="")))[0] == (document, [])


def test_an_order_line_whose_quantity_or_unit_is_unreadable_is_not_given():
    """An order quantity marked unreadable: the charge is looked at and left, with the reason. An order unit marked unreadable makes the
    comparison say "unreadable or unverified source" for the price first, so the charge is not looked at at all."""
    document = confirmed(printed(), charge())
    bad = free_text().model_copy(update={"quantity": DocValue(value="1", text="1", uncertain=True)})
    (proven, [record]), _ = settle(document, order(ordered(), bad))
    assert proven == document and record.given is False and "unreadable" in record.why
    bad = free_text().model_copy(update={"unit": DocValue(value="pc", text="st", uncertain=True)})
    (proven, records), _ = settle(document, order(ordered(), bad))
    assert proven is document and records == []


def test_the_words_of_a_transport():
    """The words of the buyer's and the supplier's lines of the made-up set, in Dutch, German and English."""
    for text in ("Transportkosten", "Vracht en verpakking", "vrachtkosten", "Fracht und Verpackung", "Frachtkosten", "Carriage", "CARRIAGE",
                 "Carriage and packing", "Freight", "Verzendkosten", "Versandkosten", "Shipping and handling", "Bezorgkosten"):
        assert names_transport(text), text
    for text in ("Keuringsrapport 3.1", "Kogelkraan DN25", "Extra verpakking", "Montage en afstellen", "Gereedschapskosten", "", None, "  "):
        assert not names_transport(text), text
    assert all(word == word.casefold() for word in TRANSPORT_WORDS)
    assert FREE_TEXT_CODES is own_words.FREE_TEXT_CODES and FREE_TEXT_CODES == ("INK",)       # the reviewer's constant, the one source of the code


def test_the_documents_of_the_second_check_are_not_changed():
    document, purchase = confirmed(printed(), charge()), order(ordered(), free_text())
    before = (document.model_dump_json(), purchase.model_dump_json())
    (proven, _), _ = settle(document, purchase)
    assert proven is not document and (document.model_dump_json(), purchase.model_dump_json()) == before


def test_a_line_can_be_looked_at_by_one_check_only():
    """A transport charge that states no quantity is never a line with a total, and a line with a quantity and a total is never a charge:
    run one after the other the two checks give each line to one of them."""
    document = confirmed(printed(), charge())
    purchase = order(ordered(), free_text())
    match = match_lines(document, purchase, NoDecider())
    after_charge, charges = settle_transport(document, purchase, match)
    after_total, totals = prove_by_total(after_charge, purchase, match, text_of((AT, ROW), (AT + 1, "90 Transportkosten 45,00 16-11-2026")))
    assert [one.line_id for one in charges] == ["90"] and [one.line_id for one in totals] == ["1"]
    assert after_total.lines[0].unit_price.origin == "amount" and after_total.lines[1].quantity.value == "1"


# --- the practice confirmations of aid/practice/amounts, read as a perfect reader reads them ---

NOTHING = {"text": None, "source": None, "uncertain": False}


def said(text: str, row: TextLine) -> dict:
    """One value of an answer in the reading schema: its text, and the whole line it stands on as its source."""
    return {"text": text, "source": {"page": row.page, "line": row.line, "text": row.text}, "uncertain": False}


def amounts_answer(case, lines: list[TextLine]) -> str:
    """The answer of a perfect reader to a practice confirmation of the amounts (aid/practice/make.py): each value a row prints with its
    text as printed and the whole row as its source, in the reading schema of the LLM reader; a value the row does not print is not given
    (a model is told that a line total is no price). `lines` are the text lines of the document, the lines of a scan's searchable copy
    for a scan."""
    def row_of(prefix: str) -> TextLine:
        return next(one for one in lines if one.text.startswith(prefix))

    header = {"supplier": said(case.supplier, row_of(case.supplier)), "po_reference": said(case.po_number, row_of("Uw inkooporder")),
              "version_hint": NOTHING, "document_date": said("21-10-2026", row_of("Datum:")), "currency": said("EUR", row_of("Valuta:")),
              "incoterm": said("DAP Rotterdam", row_of("Leveringsvoorwaarden:")), "capture_date": NOTHING}
    rows = []
    for shown in case.shown:
        row = next(one for one in lines if one.text.startswith(f"{shown.pos} ") and (shown.code or shown.description) in one.text)
        texts = {"item_code": shown.code, "description": shown.description, "quantity": shown.quantity, "unit": shown.unit,
                 "unit_price": shown.price, "delivery_date": shown.date}
        rows.append({"line_id": shown.pos, "price_basis": NOTHING, "discount_pct": NOTHING, "net_price": NOTHING,
                     **{name: said(text, row) if text else NOTHING for name, text in texts.items()}})
    return json.dumps({"language": "nl", **header, "lines": rows})


class PerfectReader:
    """A model that answers any document with the reading of a perfect reader of one practice confirmation of the amounts."""
    name = "practice"

    def __init__(self, case, lines: list[TextLine]):
        self.answer = amounts_answer(case, lines)

    def complete(self, request):
        return LlmResponse(text=self.answer, model=self.name, input_tokens=1, output_tokens=1, seconds=0.0)


@pytest.fixture(scope="session")
def engine_said() -> dict:
    return {}


@pytest.fixture
def replayed_ocr(monkeypatch, engine_said) -> Replaying:
    """The real engine of aid/readers/ocr_text.py, replayed (Replaying of aid/tests/test_mailbox.py): a page is read once in the test
    session, and what the engine said is what a later test gets."""
    engine = Replaying(engine_said, ocr_text._engine)
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)
    return engine


def test_a_perfect_reader_reads_each_practice_confirmation_with_its_totals_and_no_price(madeup_out):
    """The reading of every confirmation with text of aid/practice/amounts, by the LLM reader: every value certain, a line that prints a
    total only has no price, and the document's quote of the row stands in the source of its quantity, where the step looks for the total."""
    folder = REPO_ROOT / "aid" / "practice" / "amounts"
    for case in AMOUNTS_CASES:
        if case.scan:
            continue
        pdf = folder / f"{case.name}.pdf"
        doc, _ = read_supplier_document(pdf, PerfectReader(case, extract_lines(pdf)))
        assert not [value for one in doc.lines for _, value in one if isinstance(value, DocValue) and value.uncertain], case.name
        for shown, read in zip(case.shown, doc.lines, strict=True):
            assert (read.unit_price.text, read.quantity.text) == (shown.price or None, shown.quantity or None), case.name
            assert (shown.total in read.quantity.source.text) if shown.total else True, case.name


def test_the_parts_of_a_combined_line_are_left_alone_and_a_repeated_id_changes_only_its_own_line():
    """The printed total of a line that combined_lines split is that of all its parts, so a part is not looked at (the ids the pipeline
    gives); and where two lines of a document have one id, as the comparison takes the last, only the last is given the price."""
    purchase = order(ordered())
    document = confirmed(printed())
    match = match_lines(document, purchase, NoDecider())
    assert prove_by_total(document, purchase, match, text_of((AT, ROW)), left={"1"}) == (document, [])
    first = printed(row="1 KM-3120 Kogelkraan DN25 6 st 12,00 16-11-2026", number=AT - 1)
    twice = confirmed(first, printed())
    match = MatchResult(pairs=[Pair(po_line_ids=["1"], doc_line_ids=["1"], basis="code", confidence=1.0, kind="matched")],
                        unmatched_po=[], extra_doc=[], uncertain=[])
    proven, [record] = prove_by_total(twice, purchase, match, text_of((AT, ROW)))
    assert record.given is True and proven.lines[0] == first and proven.lines[1].unit_price.value == "27.90"
    charged = confirmed(printed(), charge(), charge())
    purchase = order(ordered(), free_text())
    match = MatchResult(pairs=[Pair(po_line_ids=["2"], doc_line_ids=["90"], basis="description", confidence=1.0, kind="matched")],
                        unmatched_po=[], extra_doc=[], uncertain=[])
    proven, [record] = settle_transport(charged, purchase, match)
    assert record.given is True and [one.quantity.value for one in proven.lines] == ["6", None, "1"]


def test_a_charge_that_prints_no_date_still_has_its_date_missing_on_the_document():
    """The step gives a charge its order line's quantity and unit and nothing else: a charge that prints no delivery date is a date
    missing on the document, as the comparison reads it and the routing sends it to the buyer, and one that prints its date is compared on
    it. The price, the quantity and the unit of the charge are the same."""
    no_date = charge(delivery_date=DocValue())
    document, purchase = confirmed(printed(), no_date), order(ordered(), free_text())
    (proven, [record]), match = settle(document, purchase)
    assert record.given is True
    findings = findings_of(proven, purchase, match)
    assert [(f.field, f.po_line_ids, f.detail) for f in findings.flags] == [("delivery_date", ["2"], "missing on the document")]
    assert ("same", "2", "45.00") in price_of(findings) and [m.field for m in findings.matches if m.po_line_ids == ["2"]] == [
        "price", "quantity", "unit", "line_presence"]


def test_an_order_line_for_something_else_is_left_alone_though_the_charge_names_transport():
    """Second reading of P31, finding 6: the module's own words say that a free-text line for something else is left alone, but the check
    took the order line "or" the document line as naming transport, so that a free-text order line "Montage" (assembly) of quantity 1,
    paired by the supplier's own words with a document row "Transportkosten", was given the quantity 1 and its unit. The order line
    itself must name transport: here the order line says "Montage" (and, in the second case, the nothing that a line without a
    description says), the pair is made by hand as a pairing by the supplier's own words makes it, and the charge is left as it is
    with no record; the same pair with the order line "Transportkosten" gets its quantity and its unit."""
    for words in ("Montage", "Keuringsrapport 3.1", None):
        document, purchase = confirmed(printed(), charge(description="Transportkosten")), order(ordered(), free_text(description=words))
        match = MatchResult(pairs=[Pair(po_line_ids=["1"], doc_line_ids=["1"], basis="code", confidence=1.0, kind="matched"),
                                   Pair(po_line_ids=["2"], doc_line_ids=["90"], basis="model", confidence=0.95, kind="matched")],
                            unmatched_po=[], extra_doc=[], uncertain=[])
        assert settle_transport(document, purchase, match) == (document, []), words
    document, purchase = confirmed(printed(), charge(description="Transportkosten")), order(ordered(), free_text())
    proven, [record] = settle_transport(document, purchase, match)
    assert record.given is True and proven.lines[1].quantity.value == "1" and proven.lines[1].unit.value == "pc"
