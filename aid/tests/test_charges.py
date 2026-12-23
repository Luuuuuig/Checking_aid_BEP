"""Tests of the vocabulary of a standard charge (aid/charges.py): which descriptions are a carriage or packing charge and which are goods.
Made-up descriptions only. The rule is whole-description: every word must belong to the vocabulary, so a product that starts with a charge
word is never taken for a charge, and every doubt ends as it does today, with a question."""
import pytest

from aid.charges import DEFAULT_WORDS, charge_key, is_charge_text, shows_charge
from aid.schema import DocLine, DocValue

CHARGES = [
    "Carriage and packing", "Transportkosten", "Verpackung und Versand", "Vracht- en verpakkingskosten", "Verzendkosten", "Versandkosten",
    "Fracht und Verpackung", "Freight", "Freight charges", "Shipping and handling", "Packing and delivery", "Frais de port et d'emballage",
    "Emballage et transport", "Transport costs", "Transportation fee", "Verpakkingskosten", "Vrachtkosten", "Bezorgkosten", "Porto en verpakking",
    "Packaging", "Verpackungskosten", "Frachtpauschale", "Carriage costs 5%", "Fracht 25 kg", "VERZENDING EN VERPAKKING", "Transport & Verpackung",
    "Shipping", "Postage and packing", "Livraison et emballage", "Carriage charge",
]
GOODS = [
    "Transportband op maat", "Carriage bolt M8 x 40", "Verpakkingsdoos 40 x 40", "Pakking DN25", "Vlakke pakking 40 mm", "Packing ring 40 mm",
    "Packing", "Transport", "Delivery", "Handling", "Frachtbrief", "Verpakkingsmachine", "Kogelkraan DN25", "Koppeling 3/8", "Shipping container 20 ft",
    "Versandkarton klein", "Transportwagen", "Emballage tape 50 mm", "Portofoon", "Freight elevator", "Vrachtwagenband 315/80", "Carriage return",
    "Toeslag", "Kosten", "", "   ", "Porto 12345", "Transportkosten voor pallet 12", "Fee", "Kogelkraan en verpakking",
]


@pytest.mark.parametrize("text", CHARGES)
def test_a_description_made_only_of_charge_words_is_a_charge(text):
    assert is_charge_text(text, DEFAULT_WORDS), text


@pytest.mark.parametrize("text", GOODS)
def test_a_description_with_any_other_word_or_a_bare_ambiguous_word_is_no_charge(text):
    assert not is_charge_text(text, DEFAULT_WORDS), text


def test_there_are_at_least_twenty_cases_each_way():
    assert len(CHARGES) >= 20 and len(GOODS) >= 20


def test_the_words_come_from_the_setting_so_the_buyer_can_add_one():
    assert not is_charge_text("Hafenkosten", DEFAULT_WORDS) and is_charge_text("Hafenkosten", (*DEFAULT_WORDS, "hafen"))
    assert not is_charge_text("Carriage", ["freight"]) and is_charge_text("Freight", ["freight"])


def test_accents_and_capitals_do_not_matter():
    assert is_charge_text("EXPÉDITION ET EMBALLAGE", DEFAULT_WORDS) and is_charge_text("Frais d'expédition", DEFAULT_WORDS)


def test_the_key_of_a_charge_is_its_words_without_fillers_and_costs():
    assert charge_key("Carriage and packing") == charge_key("Packing & Carriage") == ("carriage", "packing")
    assert charge_key("Transportkosten") == charge_key("Transport costs") == ("transport",)
    assert charge_key("Verzendkosten 5%") == ("verzend",)


def _line(description: str, price: str | None, quantity: str | None = None) -> DocLine:
    return DocLine(line_id="1", description=DocValue(value=description, text=description),
                   quantity=DocValue(value=quantity, text=quantity), unit_price=DocValue(value=price, text=price))


def test_a_line_shows_a_charge_when_it_holds_its_words_and_its_amount():
    assert shows_charge(_line("Carriage & packing", "45.00"), "Carriage and packing", "45.00")
    assert shows_charge(_line("Transportkosten inclusief verpakking", "45.0", "1"), "Transportkosten", "45.00")
    assert not shows_charge(_line("Carriage and packing", "50.00"), "Carriage and packing", "45.00")
    assert not shows_charge(_line("Kogelkraan", "45.00"), "Carriage and packing", "45.00")
    assert not shows_charge(_line("Carriage and packing", "45.00", "2"), "Carriage and packing", "45.00")
    assert not shows_charge(_line("Carriage and packing", None), "Carriage and packing", "45.00")


def _doc(description, code=None, price="45.00", quantity=None, row="x 45,00", **more):
    from aid.schema import SourceRef
    source = SourceRef(page=1, line=1, text=row)
    return DocLine(line_id="9", item_code=DocValue(value=code, text=code), description=DocValue(value=description, text=description),
                   quantity=DocValue(value=quantity, text=quantity), unit_price=DocValue(value=price, text="45,00" if price else None, source=source), **more)


def test_an_item_code_of_the_order_makes_the_line_no_charge():
    from aid.charges import is_standard_charge
    assert is_standard_charge(_doc("Transportkosten"), ["KM3140"]) and is_standard_charge(_doc("Transportkosten", "FRACHT"), ["KM3140"])
    assert not is_standard_charge(_doc("Transportkosten", "km-3140"), ["KM3140"])


def test_the_amount_is_one_that_is_read_without_doubt():
    from decimal import Decimal
    from aid.charges import amount_of
    assert amount_of(_doc("Transportkosten")) == Decimal("45.00") and amount_of(_doc("Transportkosten", quantity="1")) == 1 * Decimal("45.00")
    assert amount_of(_doc("Transportkosten", quantity="2")) is None                                    # a quantity above one
    assert amount_of(_doc("Transportkosten", price=None)) is None                                     # no amount
    assert amount_of(_doc("Transportkosten", row="x 99,00")) is None                                  # not on the line's own row
    assert amount_of(_doc("Transportkosten", discount_pct=DocValue(value="5", text="5"))) is None    # a discount
    assert amount_of(_doc("Transportkosten", price_basis=DocValue(value="100", text="100"))) is None  # per 100
    assert amount_of(_doc("Transportkosten", net_price=DocValue(value="40.00", text="40,00"))) is None    # two amounts


def test_an_order_that_has_a_line_for_the_kind_of_charge_is_not_given_a_second():
    from aid.charges import order_has_one
    order = [_doc("Koppeling"), _doc("Transportkosten")]
    assert order_has_one("Vracht en verpakking", order) and order_has_one("Carriage", order)       # transport is held
    assert not order_has_one("Verpakkingskosten", order) and not order_has_one("Verpakkingskosten", [_doc("Koppeling")])
    assert order_has_one("Verpakkingskosten", [*order, _doc("Packaging")])


# --- a bare ambiguous word counts when the line prints no item code; more cost words; a part delivery's number ---

BARE = ["Transport", "Handling", "Delivery", "Packing", "Levering", "Port"]
MORE = ["Transport bijdrage", "Bijdrage transport", "Transportbijdrage", "Palletkosten", "Vrachtkosten zending 1", "Verzendkosten levering 2"]
STILL_GOODS = ["Transportrolle", "Pakking DN25", "Packing set", "Pallet", "Palletwagen", "Zending 1", "Bijdrage", "Handling unit", "Vlakke pakking 40 mm"]


@pytest.mark.parametrize("text", BARE)
def test_a_bare_ambiguous_word_is_a_charge_only_when_the_line_prints_no_item_code(text):
    assert not is_charge_text(text, DEFAULT_WORDS) and not is_charge_text(text, DEFAULT_WORDS, has_code=True)
    assert is_charge_text(text, DEFAULT_WORDS, has_code=False)


@pytest.mark.parametrize("text", MORE)
def test_a_contribution_a_pallet_cost_and_the_number_of_a_part_delivery_are_charges(text):
    assert is_charge_text(text, DEFAULT_WORDS)


@pytest.mark.parametrize("text", STILL_GOODS)
def test_goods_stay_goods_with_or_without_a_code(text):
    assert not is_charge_text(text, DEFAULT_WORDS) and not is_charge_text(text, DEFAULT_WORDS, has_code=False)


def test_the_item_code_decides_for_a_bare_word_in_a_line():
    from aid.charges import is_standard_charge
    assert is_standard_charge(_doc("Transport"), []) and not is_standard_charge(_doc("Transport", "ART-9"), [])
    assert is_standard_charge(_doc("Transportkosten", "ART-9"), []) and not is_standard_charge(_doc("Pakking DN25"), [])


def test_every_reason_of_the_rule_has_a_label_in_both_languages():
    """The reasons as the route writes them (the held one with its amount, description and case, the others with their amount or case) must not
    show as "Andere reden" on the page."""
    from aid import charges
    from aid.review.i18n import STRINGS, reason_label
    reasons = [f"{charges.TAKEN_OVER}: 45.00", f"{charges.HELD}: 45.00 | Transportkosten | 250108_20261112T090000",
               f"{charges.SETTLED} 250108_20261112T090000", charges.ABOVE_MAX, f"{charges.AT_CLOSE}: 45.00"]
    for language in ("nl", "en"):
        labels = [reason_label(reason, STRINGS[language]) for reason in reasons]
        assert None not in labels and len(set(labels)) == len(labels), (language, labels)
    assert reason_label(charges.ABOVE_MAX, STRINGS["nl"]) == "Vracht- of verpakkingskosten boven het hoogste bedrag dat is ingesteld"
    assert reason_label(charges.ABOVE_MAX, STRINGS["en"]) == "Freight or packing costs above the highest amount that is set"
