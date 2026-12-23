"""The texts of the safe mode: the reason of each rule in Dutch and English, per line and per value, from the reasons the pipeline writes."""
from aid.review.i18n import STRINGS, reason_label
from aid.safe_mode import WHY_REASONS, reason_of


def test_the_reason_of_a_value_says_the_line_the_code_the_field_and_the_value_in_plain_words():
    record = {"why": "not on the row", "item_code": "KM-1002", "field": "price", "printed": "12,70", "line_id": "2", "po_line": "3"}
    assert reason_label(reason_of(record, "3"), STRINGS["nl"]) == "Regel 3 (KM-1002): prijs 12,70 staat niet op de regel van de bevestiging."
    assert reason_label(reason_of(record, "3"), STRINGS["en"]) == "Line 3 (KM-1002): the price 12,70 is not on the confirmation's line."


def test_every_why_and_every_field_has_a_text_in_both_languages_and_no_dash():
    for language in ("nl", "en"):
        strings = STRINGS[language]
        for why in WHY_REASONS:
            text = reason_label(reason_of({"why": why, "item_code": "A-1", "field": "quantity", "printed": "5"}, "1"), strings)
            assert text and "{" not in text and not {chr(8212), chr(8211)} & set(text), (language, why)
        for field in ("quantity", "price", "delivery_date", "currency", "incoterm"):
            assert strings[f"safe_field:{field}"]
        for rule in ("document names another order: 250102|250101", "line of the answer not on the confirmation: 2",
                     "sentence addressed to a program", "lines do not add up to the printed total: 35.00"):
            text = reason_label(rule, strings)
            assert text and "{" not in text and not {chr(8212), chr(8211)} & set(text), (language, rule)


def test_the_other_order_names_both_numbers():
    assert "250102" in reason_label("document names another order: 250102|250101", STRINGS["nl"])
    assert "250101" in reason_label("document names another order: 250102|250101", STRINGS["en"])


def test_a_reason_without_a_label_keeps_the_old_answer():
    assert reason_label("something else entirely", STRINGS["nl"]) is None
    assert reason_label("reading incomplete: 3 lines", STRINGS["nl"]).startswith("De lezing")
