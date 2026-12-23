"""aid/readers/row_proof.py: which lines belong to a row (the block, a joined quote, a row found by its values) and which line of the head gives a date."""
import pytest

from aid.tests import safe_set
from aid.tests.test_row_columns import answered, cells, go, table, text_of
from aid.tests.test_row_sentences import ROWS, TEXT, TITLES, points
from aid.tests.test_safe_pipeline import run


def test_a_row_the_supplier_added_between_two_rows_is_not_read_by_the_row_above(tmp_path, madeup_out):
    lines = table(TITLES, ROWS)
    lines.insert(len(lines) - 2, cells("4", "KM-3999", "Montagepasta", "1", "st", "9,95", "9,95", "16-11-2026"))
    result = go(tmp_path, madeup_out, lines, answered(TEXT))
    assert result.status == "review" and points(result, "S06"), [(a.rule_id, a.reason) for a in result.actions]


HEADS = ("Pos", "Artikel", "Omschrijving", "Aantal", "Eenheid", "Prijs")
NODATE = [(str(n), f"KM-100{n}", safe_set.ORDER[str(n)][1], safe_set.ORDER[str(n)][2], "st", "12,50") for n in (1, 2, 3)]


def dated(tmp_path, madeup_out, line, value="2026-11-16", printed="16-11-2026", at_end=False, name="c"):
    lines = table(HEADS, NODATE)
    start = len(lines) - len(NODATE) - 1
    lines = lines + ["", "", line] if at_end else [*lines[:start], line, *lines[start:]]
    form = answered([text_of(row) for row in NODATE])
    for entry in form["lines"]:
        entry["delivery_date"] = {"value": value, "printed": printed}
    return go(tmp_path, madeup_out, lines, form, name)


@pytest.mark.parametrize("line", ["Levertijd: alle regels 16-11-2026", "Leverdatum 16-11-2026", "Liefertermin: 16-11-2026", "Delivery date: 16-11-2026",
                                  "Ship date 16-11-2026"])
def test_a_line_of_the_head_that_names_the_delivery_date(tmp_path, madeup_out, line):
    result = dated(tmp_path, madeup_out, line)
    assert not points(result, "S01"), [(a.rule_id, a.reason) for a in result.actions]


def test_the_same_line_under_the_table(tmp_path, madeup_out):
    result = dated(tmp_path, madeup_out, "Levering: 16-11-2026", at_end=True)
    assert not points(result, "S01"), [(a.rule_id, a.reason) for a in result.actions]


@pytest.mark.parametrize("line", ["Leverancier 16-11-2026", "Lieferbedingungen vom 16-11-2026", "Delivery address since 16-11-2026",
                                  "Leveringsvoorwaarden 16-11-2026", "Levering gevraagd, Datum: 16-11-2026"])
def test_a_line_of_the_head_that_names_no_delivery_date(tmp_path, madeup_out, line):
    result = dated(tmp_path, madeup_out, line)
    assert points(result, "S01"), line


def test_the_date_of_the_document_is_no_delivery_date_of_the_head(tmp_path, madeup_out):
    day, printed = "2026-10-21", "21-10-2026"                      # the Datum of safe_set.HEAD
    result = dated(tmp_path, madeup_out, f"Onze bevestiging en levering: {printed}", day, printed)
    assert points(result, "S01")


def test_a_row_of_another_line_is_not_borrowed_by_its_values(tmp_path, madeup_out):
    rows = [ROWS[0], ("2", "KM-1009", "Ander artikel", "4", "st", "12,50", "50,00", "16-11-2026"), ROWS[2]]
    lines = table(TITLES, rows)
    lines.append("KM-1002 Klephuis DN25 volgt apart.")
    form = answered([TEXT[0], "een regel die er niet staat", TEXT[2]])
    result = go(tmp_path, madeup_out, lines, form)
    assert any("row not found" in one.reason or "not read: 2 KM-1009" in one.reason for one in result.actions), [(a.rule_id, a.reason) for a in result.actions]


@pytest.mark.parametrize("printed,status", [("10", "closed"), ("6", "review")])
def test_two_order_lines_share_a_row_only_when_it_prints_their_sum(tmp_path, madeup_out, printed, status):
    rows = [ROWS[0], ROWS[1], ROWS[2]]
    both = ("1", "KM-1001", safe_set.ORDER["1"][1], printed, "st", "12,50", "", "16-11-2026")
    lines = table(TITLES, [both, rows[2]])
    one = text_of(both)
    form = answered([one, one, TEXT[2]])
    form["lines"][1].update(item_code="KM-1001", description=safe_set.ORDER["1"][1])      # the same article, as the row describes it
    for entry, share in zip(form["lines"], ("6", "4")):
        entry["quantity"] = {"value": share, "printed": printed}
    result = go(tmp_path, madeup_out, lines, form, printed)
    refused = any("row not found" in a.reason or a.rule_id == "S06" or a.rule_id == "S01" and "quantity" in a.reason for a in result.actions)
    assert refused == (status == "review"), [(a.rule_id, a.reason) for a in result.actions]


def test_a_block_of_labels_runs_to_the_next_row(tmp_path, madeup_out):
    lines = [*safe_set.HEAD[:-1]]
    quotes = []
    for n in (1, 2, 3):
        head = f"Regel {n} Artikel KM-100{n}"
        quotes.append(head)
        lines += [head, f"Omschrijving: {safe_set.ORDER[str(n)][1]}", "Referentie: geen", "Verpakking: doos", "Opmerking: geen",
                  f"Aantal: {safe_set.ORDER[str(n)][2]} st", "Prijs: 12,50", "Leverdatum: 16-11-2026"]
    result = go(tmp_path, madeup_out, lines, answered(quotes))
    assert not points(result, "S01"), [(a.rule_id, a.reason) for a in result.actions]


def test_a_joined_quote_takes_the_shortest_window(tmp_path, madeup_out):
    lines = [*safe_set.HEAD[:-1]]
    quotes = []
    for n in (1, 2, 3):
        a, b = f"KM-100{n} {safe_set.ORDER[str(n)][1]}", f"{safe_set.ORDER[str(n)][2]} st 12,50 16-11-2026"
        lines += [f"Levering franco huis voor deze positie {n}", a, b]
        quotes.append(f"{a} {b}")
    result = go(tmp_path, madeup_out, lines, answered(quotes))
    assert not points(result, "S01"), [(a.rule_id, a.reason) for a in result.actions]


def labelled(n, code, more=()):
    return [f"Artikel: {code}", f"Omschrijving: {safe_set.ORDER.get(str(n), ('', 'Montagepasta'))[1]}", f"Aantal: {safe_set.ORDER.get(str(n), ('', '', '1'))[2]} st",
            "Prijs: 12,50", "Leverdatum: 16-11-2026", *more, ["", ""]]


def blocks_of(tmp_path, madeup_out, added=(), two_lines=False):
    lines = [*safe_set.HEAD[:-1]]
    quotes = []
    for n in (1, 2, 3):
        block = labelled(n, f"KM-100{n}")
        lines += block[:-1] + [""]
        quotes.append(f"{block[0]} {block[1]}" if two_lines else block[0])
        if n == 1 and added:
            lines += labelled(4, "KM-3999")[:-1] + [""]
    return go(tmp_path, madeup_out, lines, answered(quotes))


def test_an_added_block_of_labels_is_seen(tmp_path, madeup_out):
    result = blocks_of(tmp_path, madeup_out, added=True)
    assert result.status == "review" and points(result, "S06"), [(a.rule_id, a.reason) for a in result.actions]


def test_a_quote_over_the_first_two_lines_of_a_block_keeps_the_rest_of_it(tmp_path, madeup_out):
    result = blocks_of(tmp_path, madeup_out, two_lines=True)
    assert not points(result, "S01") and not points(result, "S06"), [(a.rule_id, a.reason) for a in result.actions]


@pytest.mark.parametrize("price,count", [("12.50", 1), ("9.00", 2)])
def test_a_scan_is_one_point_and_one_for_each_real_difference(tmp_path, madeup_out, price, count):
    form = safe_set.perfect("MU05")
    form["lines"][0]["unit_price"] = {"value": price, "printed": price.replace(".", ",")}
    _, result, _ = run(tmp_path, madeup_out, "scan", safe_set.MADEUP / "MU05_conf.pdf", "250105", form, True)
    assert result.status == "review" and result.actions[0].rule_id == "S05" and len(result.review_items) <= count + 1, result.review_items
