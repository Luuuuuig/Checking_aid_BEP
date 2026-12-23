"""The safe mode, round three: a fault of the mode, the order number and the head, rows nobody read, the total, notes and what the page says."""
from datetime import date

import pytest

from aid.readers import row_proof
from aid.readers.row_sentences import about_the_order
from aid.safe_mode import MODE_FAULT, asks_for_a_check, named_order
from aid.safety_check import SAFE_RULES
from aid.tests.test_row_columns import answered, cells, go, text_of
from aid.tests.test_row_sentences import ROWS, TEXT, TITLES, table


@pytest.mark.parametrize("method", ["quantity", "price", "delivery", "unit", "head", "changed", "unread", "source", "held"])
def test_a_proof_that_raises_gives_one_point_and_never_fails(tmp_path, madeup_out, monkeypatch, method):
    def broken(*args, **kwargs):
        raise ValueError("broken")
    monkeypatch.setattr(row_proof.Proof, method, broken)
    result = go(tmp_path, madeup_out, table(TITLES, ROWS), answered(TEXT))
    assert result.status == "review" and MODE_FAULT in [a.reason for a in result.actions], (result.status, result.error, result.actions)
    assert not result.write_entries


def test_a_proof_that_cannot_be_made_gives_the_same_point(tmp_path, madeup_out, monkeypatch):
    def broken(self, *args, **kwargs):
        raise KeyError("no proof")
    monkeypatch.setattr(row_proof.Proof, "__init__", broken)
    result = go(tmp_path, madeup_out, table(TITLES, ROWS), answered(TEXT))
    assert result.status == "review" and MODE_FAULT in [a.reason for a in result.actions], (result.status, result.error)


def test_a_week_without_a_year_under_a_row_does_not_fail_the_case(tmp_path, madeup_out):
    lines = table(TITLES, ROWS)
    lines.insert(len(lines) - 2, [(115, "Liefertermin: KW 47")])
    result = go(tmp_path, madeup_out, lines, answered(TEXT))
    assert result.status != "failed" and result.error is None


@pytest.mark.parametrize("label", ["Uw inkooporder", "Uw bestelling nr.", "Your PO:", "Ihre Bestell-Nr.", "Bestelnummer", "Your purchase order no."])
def test_another_order_number_after_its_label_holds_the_case(label):
    assert named_order(["Orderbevestiging 77", f"{label} 260199"], "250101") is not None
    assert named_order([f"{label} 260199", "Kenmerk 250101"], "250101") is None


def test_no_number_named_changes_nothing():
    assert named_order(["Uw order van 05-10-2026", "Your order 2026", "Ons ordernummer 884422"], "250101") is None


@pytest.mark.parametrize("currency", ["CHF", "USD", "GBP"])
def test_another_currency_on_the_page_holds_the_head(tmp_path, madeup_out, currency):
    lines = [*table(TITLES, ROWS), "", "", f"Alle bedragen in {currency}."]
    assert go(tmp_path, madeup_out, lines, answered(TEXT)).status == "review"


def test_another_delivery_term_on_the_page_holds_the_head(tmp_path, madeup_out):
    lines = [*table(TITLES, ROWS), "", "", "Levering geschiedt EXW ons magazijn."]
    assert go(tmp_path, madeup_out, lines, answered(TEXT)).status == "review"


def test_the_currency_behind_its_label_stands(tmp_path, madeup_out):
    lines = [*table(TITLES, ROWS), "", "", "Bank: USD rekening NL00 TEST 0000 0000 00"]
    assert go(tmp_path, madeup_out, lines, answered(TEXT)).status == "closed"      # "Valuta: EUR" in the head decides


def test_a_row_of_code_price_and_amount_and_a_charge_without_a_code_are_rows(tmp_path, madeup_out):
    for n, extra in enumerate(([(62, "KM-4499"), (115, "Koppeling"), (345, "85,00"), (400, "85,00")],
                               [(115, "Vracht en verpakking"), (400, "17,50")])):
        lines = table(TITLES, ROWS)
        lines.insert(len(lines) - 1 if n else len(lines), extra)
        result = go(tmp_path, madeup_out, lines, answered(TEXT), f"c{n}")
        assert result.status == "review", (extra, [a.reason for a in result.actions])


@pytest.mark.parametrize("total", ["Nettowaarde 275,00", "Order value EUR 275,00", "Gesamtbetrag netto: 275,00", "Waarde van de opdracht 275,00",
                                   "In totaliteit € 275,00", "Zahlbetrag 275,00"])
def test_a_total_that_the_lines_do_not_reach_holds_the_case_whatever_its_word(tmp_path, madeup_out, total):
    lines = [*table(TITLES, ROWS), "", "", total]
    result = go(tmp_path, madeup_out, lines, answered(TEXT))
    assert result.status == "review" and "C03" in [a.rule_id for a in result.actions], [a.reason for a in result.actions]


@pytest.mark.parametrize("under", [["Totaal 250,00"], ["Nettowaarde 250,00", "BTW 21% 52,50", "Te betalen 302,50"], ["Minimale orderwaarde 150,00"],
                                   ["Vracht 0,00", "Orderbedrag 250,00"], ["Bij betaling binnen 8 dagen 2% korting: 245,00 te voldoen"]])
def test_a_total_that_the_lines_reach_passes(tmp_path, madeup_out, under):
    result = go(tmp_path, madeup_out, [*table(TITLES, ROWS), "", "", *under], answered(TEXT))
    assert "C03" not in [a.rule_id for a in result.actions], [a.reason for a in result.actions]


@pytest.mark.parametrize("note", [
    "I guessed the date from the header.", "This rests on an assumption about the unit.", "It could be a price per box.", "Possibly the old price.",
    "Mogelijk geldt dit per doos.", "Vermutlich ist der Nettopreis gemeint.", "The two figures are inconsistent.", "De leverancier moet dit nog bevestigen.",
    "Das sollte bestätigt werden.", "Verification is required here.", "This is worth a second look.", "Geschat op basis van het totaal.",
])
def test_a_note_in_doubt_asks_for_a_check(note):
    assert asks_for_a_check(note), note


@pytest.mark.parametrize("note", ["Matched by item code.", "No check needed; values match.", "Controle niet nodig.", "Keine Prüfung erforderlich.",
                                  "The supplier confirms the price.", "Week 47 converted to the Monday.", "Prijs per 100 omgerekend."])
def test_a_note_that_tells_asks_nothing(note):
    assert not asks_for_a_check(note), note


def test_the_trial_counts_the_rules_that_only_the_mode_has():
    assert {"S01", "S08", "C03", "M01"} <= SAFE_RULES


@pytest.mark.parametrize("sentence, said", [("Deze regel is niet leverbaar en vervalt.", "Voor regel 2"), ("Wij sturen de opvolger KM-8100.", "Voor regel 2")])
def test_the_page_says_what_closing_does_at_a_point_of_a_sentence(tmp_path, madeup_out, sentence, said):
    from aid.case import load_case
    from aid.review.effects import sentences
    from aid.review.facts_data import load_data
    from aid.review.i18n import STRINGS
    lines = table(TITLES, ROWS)
    lines.insert(len(lines) - 1, [(115, sentence)])
    result = go(tmp_path, madeup_out, lines, answered(TEXT))
    case_folder = next((tmp_path / "c").rglob("08_result.json")).parent.parent
    data = load_data(load_case(case_folder.parent, case_folder.name))
    (item_id,) = [item_id for item_id, (item, _) in data.items.items() if "|" in item.reason or item.reason.startswith("the document")]
    for language in ("nl", "en"):
        out = sentences(data, item_id, STRINGS[language], language, None, False)
        assert out["confirm"] == out["keep"] == STRINGS[language]["effect_line_left"], (result.status, out)


NO_DATE = TITLES[:-1]
FIRST_WEEK, SECOND_WEEK = "Levering week 47:", "Levering week 49:"


def grouped(tmp_path, madeup_out, lines, second, name="g"):
    """The three lines in two groups, each under a line with its week; the answer gives line 3 the week `second`."""
    form = answered([text_of(row[:-1]) for row in ROWS])
    for entry, week in zip(form["lines"], ("47", "47", second)):
        entry["delivery_date"] = {"value": f"2026-W{week}", "printed": f"week {week}"}
    return go(tmp_path, madeup_out, lines, form, name)


def test_a_week_above_a_group_of_rows_is_the_week_of_that_group(tmp_path, madeup_out):
    rows = [cells(*row[:-1]) for row in ROWS]
    lines = [*table(NO_DATE, []), [(62, FIRST_WEEK)], rows[0], rows[1], [(62, SECOND_WEEK)], rows[2]]
    right = grouped(tmp_path, madeup_out, lines, "49", "a")
    assert not [a.reason for a in right.actions if a.rule_id in ("S01", "S05", "S08")]
    wrong = grouped(tmp_path, madeup_out, lines, "47", "b")
    assert [a.rule_id for a in wrong.actions if a.route != "AUTO"] == ["S01"], [a.reason for a in wrong.actions]


def test_a_week_under_each_row_is_the_week_of_the_row_above_it(tmp_path, madeup_out):
    rows = [cells(*row[:-1]) for row in ROWS]
    lines = [*table(NO_DATE, []), rows[0], [(62, FIRST_WEEK)], rows[1], [(62, FIRST_WEEK)], rows[2], [(62, SECOND_WEEK)]]
    right = grouped(tmp_path, madeup_out, lines, "49", "c")
    assert not [a.reason for a in right.actions if a.rule_id in ("S01", "S05", "S08")]
    assert "S01" in [a.rule_id for a in grouped(tmp_path, madeup_out, lines, "47", "d").actions]


def test_the_values_of_a_row_make_no_sentence(tmp_path, madeup_out):
    titles = ("Pos", "Artikel", "Omschrijving", "Aantal", "Bruto", "Korting", "Netto", "Leverdatum")
    rows = [(row[0], row[1], "Afdichtkit 40x52x7", row[3], "13,89", "10%", "12,50", row[-1]) for row in ROWS]
    form = answered([text_of(row) for row in rows])
    for entry in form["lines"]:
        entry["description"] = "Slang"
        entry["discount_pct"] = "10"
    result = go(tmp_path, madeup_out, table(titles, rows), form)
    assert "S08" not in [a.rule_id for a in result.actions], [a.reason for a in result.actions]


@pytest.mark.parametrize("sentence", ["Onderstaande artikelen: 2 weken later leverbaar.", "De genoemde posities zijn vertraagd.",
                                      "Nachstehende Positionen verschieben sich.", "The following items are delayed."])
def test_a_sentence_about_the_lines_below_is_about_all_lines(sentence):
    assert about_the_order(sentence)


@pytest.mark.parametrize("text,read", [("vr 20-11-2026", "2026-11-20"), ("Fr. 20.11.2026", "2026-11-20"), ("Friday, 20 November 2026", "2026-11-20"),
                                       ("vrijdag 20-11-2026", "2026-11-20"), ("ma 20-11-2026", None), ("Mo 20.11.2026", None), ("do 19-11-2026", "2026-11-19"),
                                       ("Do 19.11.2026", "2026-11-19"), ("20-11-2026", "2026-11-20")])
def test_a_day_of_the_week_before_a_date_must_agree_with_it(text, read):
    assert row_proof._proof_date(text, date(2026, 11, 2)) == read
