"""The safe mode on the ways suppliers print a line: values behind labels, price lines under the row, titles over two lines, a bare week number, unit
codes, two price columns, sentences of the foot. For each a right answer that closes and a wrong one that goes to the buyer."""
from datetime import date
from decimal import Decimal

import pytest

from aid.readers.row_columns import labelled, price_line
from aid.readers.row_proof import _proof_date
from aid.readers.row_sentences import Known, a_charge, a_term, about_the_order, judge
from aid.safe_mode import named_order
from aid.tests import safe_set
from aid.tests.test_row_columns import answered, go
from aid.tests.test_row_sentences import ROWS, TITLES, table

HEAD = [[(40, "Orderbevestiging")], [(40, "Uw inkooporder 250101")], [(40, "Datum: 21-10-2026")], [(40, "Valuta: EUR")], [(40, "Levering: DAP Rotterdam")]]
NAMES = {row[0]: row for row in ROWS}


def v(value, printed):
    return {"value": value, "printed": printed}


def case(tmp_path, madeup_out, lines, quotes, change=None, name="c"):
    """One confirmation of the order's three lines and its answer: `quotes` the row each entry quotes, `change` the fields of the entries by number."""
    form = answered(quotes)
    for number, fields in (change or {}).items():
        form["lines"][number - 1].update(fields)
    return go(tmp_path, madeup_out, lines, form, name)


def points(result):
    return [(a.rule_id, a.reason) for a in result.actions if a.route != "AUTO"]


def shop(price=("12,50", "12,50", "12,50"), quantity=None, more=()):
    """A web shop's confirmation: three lines of print for each article, each value behind its label."""
    lines, quotes = list(HEAD), []
    for at, row in enumerate(ROWS):
        count = (quantity or {}).get(at + 1, row[3])
        amount = f"{Decimal(count) * Decimal(price[at].replace(',', '.')):.2f}".replace(".", ",")
        quote = f"Aantal: {count} Prijs per stuk: € {price[at]} Totaal: € {amount}"
        lines += [[(40, row[2])], [(40, f"Artikelnummer: {row[1]}")], [(40, quote)], [(40, "Verwachte levering: maandag 16 november 2026")], [(40, "Gewicht: 1,85 kg per stuk")]]
        quotes.append(quote)
    lines[-1:] = [lines[-1], *[[(40, one)] for one in more]]
    return lines, quotes


def test_values_behind_labels_prove_the_line_of_a_web_shop(tmp_path, madeup_out):
    lines, quotes = shop()
    dates = {n: {"delivery_date": v("2026-11-16", "maandag 16 november 2026")} for n in (1, 2, 3)}
    right = case(tmp_path, madeup_out, lines, quotes, dates, "a")
    assert right.status == "closed", points(right)
    lines, quotes = shop(price=("12,50", "13,50", "12,50"))
    wrong = case(tmp_path, madeup_out, lines, quotes, dates, "b")
    assert wrong.status == "review" and [one[0] for one in points(wrong)] == ["S01"], points(wrong)
    lines, quotes = shop(quantity={2: "3"})
    wrong = case(tmp_path, madeup_out, lines, quotes, dates, "c")
    assert wrong.status == "review" and "S01" in [one[0] for one in points(wrong)], points(wrong)


def test_an_article_of_a_web_shop_that_the_answer_leaves_out_is_a_row_nobody_read(tmp_path, madeup_out):
    more = ["Garantieverlenging 3 jaar", "Artikelnummer: T4S-GAR3", "Aantal: 2 Prijs per stuk: € 12,95 Totaal: € 25,90"]
    lines, quotes = shop(more=more)
    result = case(tmp_path, madeup_out, lines, quotes, {n: {"delivery_date": v("2026-11-16", "maandag 16 november 2026")} for n in (1, 2, 3)})
    assert "S06" in [one[0] for one in points(result)], points(result)


SAP = ("Pos", "Artikel", "Omschrijving", "Hoeveelheid", "Eenheid")
XS_SAP = (40, 62, 130, 300, 380)


def sap(net="12,50", gross="13,89", rate="10"):
    lines, quotes = [*HEAD, list(zip(XS_SAP, SAP))], []
    for row in ROWS:
        amount = lambda price: f"{Decimal(row[3]) * Decimal(price.replace(',', '.')):.2f}".replace(".", ",")      # noqa: E731
        lines += [list(zip(XS_SAP, (row[0], row[1], row[2], row[3], "ST"))), [(130, f"Brutoprijs {gross} EUR 1 ST {amount(gross)}")],
                  [(130, f"Klantkorting {rate}- % 1,39-")], [(130, f"Nettoprijs {net} EUR 1 ST {amount(net)}")], [(130, "Leverdatum: 16-11-2026")]]
        quotes.append(f"{row[0]} {row[1]} {row[2]} {row[3]} ST")
    return lines, quotes


def test_price_lines_under_the_row_give_its_price(tmp_path, madeup_out):
    lines, quotes = sap()
    right = case(tmp_path, madeup_out, lines, quotes, {n: {"discount_pct": "10"} for n in (1, 2, 3)}, "a")
    assert right.status == "closed", points(right)
    assert case(tmp_path, madeup_out, lines, quotes, name="b").status == "closed"               # the net price without a word about the discount
    lines, quotes = sap(net="12,70", gross="14,11")
    wrong = case(tmp_path, madeup_out, lines, quotes, name="c")
    assert wrong.status == "review" and {one[0] for one in points(wrong)} == {"S01"}, points(wrong)
    lines, quotes = sap(net="13,89", gross="13,89", rate="0")
    assert case(tmp_path, madeup_out, lines, quotes, {n: {"unit_price": v("12.50", "13,89"), "discount_pct": "10"} for n in (1, 2, 3)}, "d").status == "review"


WEEK = (*TITLES[:-1], "Week")


@pytest.mark.parametrize("printed,closes", [("47", True), ("49", False)])
def test_a_bare_number_under_week_is_a_week(tmp_path, madeup_out, printed, closes):
    rows = [(*row[:-1], printed) for row in ROWS]
    lines = table(WEEK, rows)
    result = case(tmp_path, madeup_out, lines, [" ".join(one for one in row if one) for row in rows], {n: {"delivery_date": v("2026-W47", "47")} for n in (1, 2, 3)})
    assert (not [one for one in points(result) if one[0] == "S01"]) == closes, points(result)


def test_titles_broken_over_two_lines_are_one_title(tmp_path, madeup_out):
    xs = (40, 62, 115, 250, 290, 345, 400, 470)
    top = [(40, "Pos"), (62, "Artikel"), (115, "Omschrijving"), (250, "Aantal"), (290, "Eenheid"), (345, "Eenheids-"), (400, "Bedrag"), (470, "Verzend-")]
    lines = [*HEAD, top, [(345, "prijs"), (470, "datum")]] + [list(zip(xs, row)) for row in ROWS]
    quotes = [" ".join(row) for row in ROWS]
    right = case(tmp_path, madeup_out, lines, quotes, name="a")
    assert right.status == "closed", points(right)
    dear = [(*row[:5], "12,70", f"{int(row[3]) * 127 // 10},{int(row[3]) * 127 % 10}0", row[-1]) for row in ROWS]
    lines = [*lines[:7], *[list(zip(xs, row)) for row in dear]]
    wrong = case(tmp_path, madeup_out, lines, [" ".join(row) for row in dear], name="b")
    assert wrong.status == "review" and {one[0] for one in points(wrong)} == {"S01"}


@pytest.mark.parametrize("code,closes", [("H87", True), ("PCE", True), ("C62", True), ("MTR", False), ("KGM", False), ("CT", False)])
def test_the_unit_codes_of_an_electronic_order(tmp_path, madeup_out, code, closes):
    rows = [(*row[:4], code, *row[5:]) for row in ROWS]
    result = case(tmp_path, madeup_out, table(TITLES, rows), [" ".join(row) for row in rows])
    assert (result.status == "closed") == closes, points(result)


def test_an_item_code_that_begins_like_a_packing_is_no_unit(tmp_path, madeup_out):
    from aid.readers.row_proof import _PACKING
    import re
    assert not re.search(rf"(?i)30\s*({_PACKING})(?![\w/-])", "30 BUS-20-25 Glijbus") and re.search(rf"(?i)30\s*({_PACKING})(?![\w/-])", "30 bus Lijm")


TWO = ("Pos", "Artikel", "Omschrijving", "Besteld", "Leveren", "Bruto", "K1%", "K2%", "Netto", "Bedrag", "Leverdatum")
XS_TWO = (30, 50, 95, 235, 275, 320, 355, 385, 415, 455, 505)


@pytest.mark.parametrize("leveren,netto,closes", [(None, "12,50", True), ("4", "12,50", False), (None, "12,60", False)])
def test_an_ordered_and_a_delivered_column_and_a_gross_and_a_net_one(tmp_path, madeup_out, leveren, netto, closes):
    rows = []
    for row in ROWS:
        count = leveren or row[3]
        rows.append((row[0], row[1], row[2], row[3], count, "13,89", "10,00", "", netto, f"{Decimal(count) * Decimal(netto.replace(',', '.')):.2f}".replace(".", ","), row[-1]))
    lines = [*HEAD, list(zip(XS_TWO, TWO)), *[[cell for cell in zip(XS_TWO, row) if cell[1]] for row in rows]]
    result = case(tmp_path, madeup_out, lines, [" ".join(one for one in row if one) for row in rows], {n: {"unit_price": v("12.50", "12,50")} for n in (1, 2, 3)})
    assert (result.status == "closed") == closes, points(result)


def test_labels_of_the_head_above_their_values(tmp_path, madeup_out):
    def lines(day):
        head = [*HEAD[:2], *HEAD[3:], [(40, "Orderdatum:"), (200, "Uw referentie:"), (360, "Verwachte leverdatum:")], [(40, "21-10-2026"), (200, "250101"), (360, day)]]
        return [*head, *table(TITLES[:-1], [row[:-1] for row in ROWS])[-4:]]
    quotes = [" ".join(row[:-1]) for row in ROWS]
    right = case(tmp_path, madeup_out, lines("16-11-2026"), quotes, name="a")
    assert right.status == "closed", points(right)
    assert case(tmp_path, madeup_out, lines("30-11-2026"), quotes, name="b").status == "review"


def test_an_amount_that_no_reading_of_the_row_gives_is_a_doubt(tmp_path, madeup_out):
    rows = [list(row) for row in ROWS]
    rows[1][6] = "0,11"
    result = case(tmp_path, madeup_out, table(TITLES, [tuple(row) for row in rows]), [" ".join(row) for row in rows])
    assert result.status == "review" and "S01" in [one[0] for one in points(result)]


@pytest.mark.parametrize("line,charge", [("Verzendkosten € 14,95", True), ("Versandkosten 0,00 €", False), ("Verzendkosten gratis", False), ("Frachtkosten: 25,00 EUR", True),
                                         ("Shipping charge EUR 12.50", True), ("Verzendkosten onder € 500 bedragen € 14,95", False),
                                         ("Statiegeld pallets € 15,00 per stuk; bij retour volledig gecrediteerd.", False)])
def test_a_charge_of_the_foot(line, charge):
    assert a_charge(line) == charge


def test_a_charge_that_the_answer_leaves_out_goes_to_the_buyer(tmp_path, madeup_out):
    lines = [*table(TITLES, ROWS), [(345, "Verzendkosten"), (470, "14,95")]]
    result = case(tmp_path, madeup_out, lines, [" ".join(row) for row in ROWS])
    assert "S08" in [one[0] for one in points(result)], points(result)


NOTHING = Known(frozenset({Decimal("12.50")}), frozenset({Decimal(10)}), frozenset({"2026-11-16"}), True, lambda text: _proof_date(text, date(2026, 10, 21)))


@pytest.mark.parametrize("sentence", [
    "Controleer deze orderbevestiging en meld afwijkingen binnen 24 uur.", "Bitte prüfen Sie diese Auftragsbestätigung und melden Sie Abweichungen innerhalb von 24 Stunden.",
    "Please check this confirmation and report any discrepancy within 24 hours.", "Minimale orderwaarde € 50,00 (niet van toepassing op deze order).",
    "Mindestbestellwert 50,00 EUR (bei diesem Auftrag nicht relevant).", "Voor deze regel verwachten wij geen backorder.",
    "Wordt samen met de andere regels in één zending geleverd.", "Supplied on a drum, drum not returnable."])
def test_a_sentence_that_a_buyer_skips(sentence):
    assert judge(sentence, NOTHING) is None


@pytest.mark.parametrize("sentence", [
    "Liefertermin unverbindlich, da uns Vormaterial fehlt.", "Versand nur gegen Vorkasse.", "Die Bearbeitung erfolgt erst nach Klärung Ihres Kreditlimits.",
    "Wij leveren dit uitsluitend per volle doos van 25 stuks, u krijgt er dus 25.", "Wij wachten nog op uw akkoord op de tekening voordat wij gaan produceren.",
    "De levertijd is opgelopen tot tien weken.", "Aflevering ca. 5 werkdagen na de verzenddatum.", "Wij leveren in plaats hiervan het merk Nord.",
    "This will be sent to our Utrecht depot for you to collect.", "Controleer deze orderbevestiging: de prijs is gewijzigd.",
    "Minimale orderwaarde € 50,00: wij brengen het verschil in rekening."])
def test_a_sentence_that_a_buyer_must_see(sentence):
    assert judge(sentence, NOTHING) is not None


def test_a_sentence_about_the_shipping_date_is_about_all_lines_and_a_standard_term_is_none():
    assert about_the_order("Ship Date is ex our warehouse in Shenzhen; allow 3 weeks transit (sea freight).")
    assert a_term("Alle levertijden zijn indicatief en niet bindend.")


@pytest.mark.parametrize("line,number", [("Order 251505", "251505"), ("Bestellnummer WE-55012 Ihre Referenz: 251605", "251605"), ("Order 2600881 d.d. 02-11-2026", None),
                                         ("Order 02-11-2026", None), ("Order 951505", None)])
def test_another_order_under_a_loose_label_only_when_it_looks_like_ours(line, number):
    found = named_order(["Bevestiging 26-4471", line], "250101")
    assert (found is None) if number is None else (found is not None and number in found)
    assert named_order(["Uw order 250101", line], "250101") is None


def test_a_price_line_and_labels_as_read():
    kinds = lambda text: [(kind, str(value.value), value.title.net, value.title.gross) for kind, value in price_line(text, True)]      # noqa: E731
    assert kinds("Nettoprijs 24,00 EUR 100 ST 0,96") == [("price", "24.00", True, False), ("amount", "0.96", True, False)]
    assert kinds("Brutoprijs 5,00 EUR 1 ST 125,00") == [("price", "5.00", False, True)]
    assert kinds("Klantkorting 18- % 22,50-") == [("discount", "18", False, False)] and kinds("Levering franco huis") == [] and kinds("Totaal 125,00") == []
    found = labelled("Uw aantal: 12 st Ons aantal: 10 st", True, lambda text: None)
    assert [(kind, str(value.value), value.title.asked) for kind, value in found] == [("quantity", "12", True), ("quantity", "10", False)]


def test_a_confirmed_quantity_under_the_row_goes_before_the_ordered_one(tmp_path, madeup_out):
    titles = ("Item", "Material", "Description", "Order Qty", "UoM", "Net Price", "Net Value", "Delivery")
    def lines(given):
        found = [*HEAD, list(zip((40, 62, 115, 250, 295, 345, 400, 470), titles))]
        for row in ROWS:
            found += [list(zip((40, 62, 115, 250, 295, 345, 400, 470), row))]
            found += [[(115, f"Confirmed quantity: {given} PC on 16-11-2026")]] if row[1] == "KM-1002" and given else []
        return found
    quotes = [" ".join(row) for row in ROWS]
    assert case(tmp_path, madeup_out, lines(None), quotes, name="a").status == "closed"          # the ordered quantity is the only one
    assert case(tmp_path, madeup_out, lines("4"), quotes, name="b").status == "closed"
    wrong = case(tmp_path, madeup_out, lines("3"), quotes, name="c")
    assert wrong.status == "review" and "S01" in [one[0] for one in points(wrong)], points(wrong)


def blocks(middle=None, date="16.11.2026"):
    """A German confirmation without a table: the article, its description and the line of its values, which the answer quotes."""
    lines, quotes = [*HEAD[:2], *HEAD[2:]], []
    for at, row in enumerate(ROWS, 1):
        amount = f"{Decimal(row[3]) * Decimal('12.50'):.2f}".replace(".", ",")
        quote = f"{row[3]} Stk x 12,50 EUR = {amount} EUR, Liefertermin {date}"
        lines += [[(40, f"{at}. Artikel {row[1]} (unsere Nr. SF-10041{at})")], [(56, row[2])]] + ([[(56, middle)]] if middle and at == 2 else []) + [[(56, quote)], [(56, "Gewicht: 1,85 kg je Stück")]]
        quotes.append(quote)
    return lines, quotes


def test_the_lines_above_a_quoted_row_that_name_its_article_belong_to_it(tmp_path, madeup_out):
    dates = {n: {"delivery_date": v("2026-11-16", "16.11.2026")} for n in (1, 2, 3)}
    lines, quotes = blocks()
    right = case(tmp_path, madeup_out, lines, quotes, dates, "a")
    assert right.status == "closed", points(right)
    lines, quotes = blocks("Nachfolgeartikel KM-1009 (verzinkt) wird geliefert")
    wrong = case(tmp_path, madeup_out, lines, quotes, dates, "b")
    assert [one[0] for one in points(wrong)] == ["S08"] and "2" in points(wrong)[0][1], points(wrong)


def test_a_price_title_that_says_without_tax_is_a_price(tmp_path, madeup_out):
    xs = (40, 62, 115, 235, 275, 320, 420, 490)
    for tax, status in (("excl.", "closed"), ("incl.", "review")):
        lines = [*HEAD, list(zip(xs, ("Pos", "Artikel", "Omschrijving", "Aantal", "Eenheid", f"Prijs {tax} btw", "Bedrag", "Leverdatum"))), *[list(zip(xs, row)) for row in ROWS]]
        assert case(tmp_path, madeup_out, lines, [" ".join(row) for row in ROWS], name=tax).status == status


@pytest.mark.parametrize("sentence", [
    "Onze werkplaats is tussen 24 december en 2 januari gesloten.", "Über Weihnachten ist unsere Werkstatt vom 24.12. bis 02.01. geschlossen.",
    "vielen Dank für Ihren Auftrag, den wir wie folgt bestätigen:", "De pakbon gaat met de zending mee, de factuur volgt per mail.", "Facturatie volgt na levering.",
    "Nieuw bij ons: slimme voorraadkasten vanaf € 39,- per maand.", "Ersatzteile sind zehn Jahre lang verfügbar.", "Your Purchase Order No.: 261074",
    "Ordered items cannot be returned once shipped.", "2. Artikel 30.44.1188"])
def test_a_sentence_of_every_letter(sentence):
    assert judge(sentence, NOTHING) is None


@pytest.mark.parametrize("sentence", [
    "Onze werkplaats is tussen 9 november en 20 november gesloten.", "Wij zijn van 12.11. tot 18.11. gesloten.", "Wij zijn de komende drie weken gesloten.",
    "We have adjusted the quantity to a full reel of 3,000.", "Nachfolgeartikel 30.44.1190 (verzinkt) wird geliefert",
    "Deze vier heb ik gereserveerd voor Van Dijk Techniek, jullie zijn daarna aan de beurt.", "Export licence required before we can ship this part.",
    "Orders below EUR 100.00 carry a small order fee of EUR 20.00; this fee applies to your order.", "Dank voor uw bestelling. De levering volgt later."])
def test_a_sentence_of_a_letter_that_changes_something(sentence):
    assert judge(sentence, NOTHING) is not None


def test_a_charge_that_is_added_to_the_invoice():
    assert a_charge("Freight: EUR 35.00 will be added to the invoice for this shipment.") and a_charge("Vrachtkosten van € 25,00 worden apart in rekening gebracht.")
    assert not a_charge("Freight is included in the price of EUR 35.00.")
