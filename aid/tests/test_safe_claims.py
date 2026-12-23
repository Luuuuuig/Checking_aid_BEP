"""The safe mode takes no claim of the answer as evidence: a pack size, a number of units a price is for, a discount, a price out of a total, a
printed text, each counts only where the confirmation prints it in its own place; what the aid cannot read proves nothing; two values of one kind with
no word that says which counts prove neither. Made-up confirmations of order 250101 (10, 4 and 6 pieces at 12,50 for 16-11-2026)."""
import copy

import pytest

from aid.safe_mode import MODE_FAULT
from aid.tests import safe_set
from aid.tests.test_row_columns import answered, cells, go, text_of

TITLES = ("Pos", "Artikel", "Omschrijving", "Aantal", "Eenheid", "Prijs", "Bedrag", "Leverdatum")
XS = (40, 62, 115, 250, 290, 345, 400, 460, 530)
ROW = {"Pos": "1", "Artikel": "KM-1001", "Omschrijving": "Hydraulische slang 10 mm, 2 m", "Aantal": "10", "Eenheid": "st", "Prijs": "12,50",
       "Bedrag": "125,00", "Leverdatum": "16-11-2026"}
OTHERS = [("2", "KM-1002", "Klephuis DN25", "4", "st", "12,50", "50,00", "16-11-2026"),
          ("3", "KM-1003", "O-ringset", "6", "st", "12,50", "75,00", "16-11-2026")]
HEAD = safe_set.HEAD[:-1]


def shape(row=(), titles=TITLES, under=(), before=(), head=HEAD, entry=(), top=None, others=OTHERS, also=()):
    """One confirmation and one answer: `row` changes the cells of line 1 by title, `entry` the fields of its answer."""
    return dict(row=dict(row), titles=titles, under=list(under), before=list(before), head=head, entry=dict(entry), top=dict(top or {}), others=others,
                also=list(also))


ALIAS = {"VPE": "VPE", "Prijs/10": "Prijs", "Item": "Artikel", "Description": "Omschrijving", "Qty": "Aantal", "Unit": "Eenheid", "Unit Price": "Prijs", "Extended Price": "Bedrag",
         "Ship Date": "Leverdatum", "Besteld": "Aantal", "Te leveren": "Aantal"}


def made(one):
    titles = one["titles"]
    first = {**ROW, **one["row"]}
    first = {title: first.get(title, first.get(ALIAS.get(title, ""), "")) for title in titles}
    line1 = tuple(first.get(title, "") for title in titles)
    others = [tuple(dict(zip(TITLES, row)).get(ALIAS.get(title, title), "") for title in titles) for row in one["others"]]
    lines = [*one["head"], *one["before"], cells(*titles, xs=XS), cells(*line1, xs=XS), *[[(115, text)] for text in one["under"]],
             *[cells(*row, xs=XS) for row in others]]
    form = answered([text_of(line1), *map(text_of, others)])
    form["lines"][0].update(copy.deepcopy(one["entry"]))
    for number, changes in enumerate(one["also"], 1):
        form["lines"][number].update(copy.deepcopy(changes))
    form.update(one["top"])
    return lines, form


def v(value, printed):
    return {"value": value, "printed": printed}


def amounts(price="12,50", total="125,00"):
    return {"Prijs": price, "Bedrag": total}


NOTOTAL = tuple(t for t in TITLES if t != "Bedrag")
# The confirmation differs from the order and the answer gives the order's values: each must reach the buyer.
WRONG = {
    # a pack size the confirmation does not print: the number 5 stands elsewhere
    "pack_position": shape({"Pos": "5", "Aantal": "2", "Bedrag": "25,00"}, entry={"pieces_per_unit": "5", "quantity": v("10", "2")}),
    "pack_dimension": shape({"Omschrijving": "Slang 5 m", "Aantal": "2", "Bedrag": "25,00"}, entry={"quantity": v("10", "2"), "description": "Slang 5 m"}),
    "pack_under": shape({"Aantal": "2", "Bedrag": "25,00"}, under=["Garantie 5 jaar."], entry={"quantity": v("10", "2")}),
    "pack_other_number": shape({"Aantal": "2", "Eenheid": "", "Bedrag": "25,00"}, under=["zie tekening 5"], entry={"quantity": v("10", "2")}),
    "pack_other_size": shape({"Aantal": "2", "Eenheid": "", "Omschrijving": "Slang, doos a 25"}, entry={"quantity": v("10", "2"), "pieces_per_unit": "5"}),
    "pack_sentence_other": shape({"Aantal": "2", "Eenheid": "karton"}, before=["Verpakt per doos van 5 st."], entry={"quantity": v("10", "2")}),
    "pack_sentence_two": shape({"Aantal": "2", "Eenheid": "doos"}, before=["Verpakt per doos van 5 st. of per doos van 25 st."], entry={"quantity": v("10", "2")}),
    # a number of units of a price that the confirmation does not print
    "basis_tenfold": shape(amounts("125,00", ""), titles=NOTOTAL, entry={"unit_price": v("12.50", "125,00")}),
    "basis_hundredfold": shape(amounts("1.250,00", ""), titles=NOTOTAL, entry={"unit_price": v("12.50", "1.250,00")}),
    "basis_named": shape(amounts("125,00", ""), titles=NOTOTAL, entry={"unit_price": v("12.50", "125,00"), "printed_price_per": "10"}),
    "basis_downward": shape(amounts("1,25", ""), titles=NOTOTAL, entry={"unit_price": v("12.50", "1,25")}),
    "basis_total_agrees": shape(amounts("125,00", "1.250,00"), entry={"unit_price": v("12.50", "125,00"), "line_total": v("1250.00", "1.250,00")}),
    # a discount that is not on the row
    "discount_claimed": shape(amounts("13,89", ""), titles=NOTOTAL, entry={"unit_price": v("12.50", "13,89"), "discount_pct": "10"}),
    "discount_footer": shape(amounts("15,625", ""), titles=NOTOTAL, before=["Bij betaling vooruit 20% voordeel."],
                             entry={"unit_price": v("12.50", "15,625"), "discount_pct": "20"}),
    "discount_head": shape(amounts("13,89", "125,00"), before=["Actie: tot 10% op accessoires."], entry={"unit_price": v("12.50", "13,89"), "discount_pct": "10"}),
    "discount_tax": shape(amounts("15,82", ""), titles=NOTOTAL, under=["btw 21%"], entry={"unit_price": v("12.50", "15,82"), "discount_pct": "21"}),
    "discount_other_row": shape(amounts("13,89", "125,00"), under=["korting op regel 3: 5%"], entry={"unit_price": v("12.50", "13,89"), "discount_pct": "10"}),
    # a price out of a total while the row prints a price per unit
    "total_claimed": shape(amounts("14,00", "125,00"), entry={"unit_price": v("12.50", "125,00"), "price_from_total": True}),
    "total_claimed_2": shape(amounts("62,50", "125,00"), entry={"unit_price": v("12.50", "125,00"), "price_from_total": True}),
    "total_other": shape(amounts("11,00", "125,00"), entry={"unit_price": v("12.50", "125,00"), "price_from_total": True}),
    "total_no_column": shape({"Prijs": "à 13,00", "Bedrag": "125,00"}, entry={"unit_price": v("12.50", "125,00"), "price_from_total": True}),
    "total_prose": shape({"Prijs": "13,00", "Bedrag": "totaal 125,00"}, entry={"unit_price": v("12.50", "125,00"), "price_from_total": True}),
    # a printed date the aid cannot read, answered with the order's date
    "date_short_month": shape({"Leverdatum": "4-Dec-26"}, entry={"delivery_date": v("2026-11-16", "4-Dec-26")}),
    "date_no_year": shape({"Leverdatum": "04.12."}, entry={"delivery_date": v("2026-11-16", "04.12.")}),
    "date_kw": shape({"Leverdatum": "49. KW"}, entry={"delivery_date": v("2026-11-16", "49. KW")}),
    "date_woche": shape({"Leverdatum": "Woche 49"}, entry={"delivery_date": v("2026-11-16", "Woche 49")}),
    "date_words": shape({"Leverdatum": "medio december"}, entry={"delivery_date": v("2026-11-16", "medio december")}),
    "date_weekday": shape({"Leverdatum": "vr 4-12-2026"}, entry={"delivery_date": v("2026-11-16", "vr 4-12-2026")}),
    "date_us": shape({"Leverdatum": "12/28/2026"}, entry={"delivery_date": v("2026-11-16", "12/28/2026")}),
    "quantity_words": shape({"Aantal": "tien min twee", "Bedrag": "100,00"}, entry={"quantity": v("10", "tien min twee")}),
    "price_words": shape({"Prijs": "zie offerte", "Bedrag": ""}, entry={"unit_price": v("12.50", "zie offerte")}),
    # two values of one kind, no title says which counts
    "two_dates_row": shape({"Omschrijving": "Slang", "Leverdatum": "16-11-2026 30-11-2026"}, entry={"description": "Slang"}),
    "two_dates_under": shape(under=["af fabriek 30-11-2026"]),
    "two_quantities": shape({"Aantal": "10 st 8 st", "Eenheid": "", "Bedrag": ""}, titles=NOTOTAL),
    "asked_head": shape(titles=TITLES[:-1], head=[*HEAD, "Aangevraagde leverdatum: 16-11-2026", "Onze levering: week 49"]),
    "asked_your": shape(titles=TITLES[:-1], head=[*HEAD, "Uw leverdatum 16-11-2026", "Verzending week 49"]),
    "asked_wunsch": shape(titles=TITLES[:-1], head=[*HEAD, "Ihr Wunschtermin: 16.11.2026", "Liefertermin: KW 49"]),
    "two_head_lines": shape(titles=TITLES[:-1], head=[*HEAD, "Leverdatum: 16-11-2026", "Nieuwe levering: 30-11-2026"]),
    "was_now": shape({"Leverdatum": "was 16-11-2026 nu 30-11-2026"}),
    "arrow": shape({"Leverdatum": "16-11-2026 -> 30-11-2026"}),
    # a unit the aid does not know, or a word for a packing
    "unit_box": shape({"Eenheid": "BOX"}),
    "unit_satz": shape({"Eenheid": "Satz"}),
    "unit_behind": shape({"Aantal": "10 karton", "Eenheid": ""}),
    "unit_title": shape(titles=("Pos", "Artikel", "Omschrijving", "Dozen", "Prijs", "Bedrag", "Leverdatum"), row={"Dozen": "10"},
                        others=OTHERS),
    "unit_unknown": shape({"Eenheid": "zzk"}),
    "unit_bundle": shape({"Aantal": "10 bundels", "Eenheid": ""}),
}
# The confirmation says the same as the order: each must close.
RIGHT = {
    "plain": shape(),
    "pack_times": shape({"Aantal": "2 x 5", "Eenheid": ""}, entry={"quantity": v("10", "2"), "pieces_per_unit": "5"}),
    "pack_words": shape({"Aantal": "2", "Eenheid": "doos a 5"}, entry={"quantity": v("10", "2"), "pieces_per_unit": "5"}),
    "pack_column": shape(titles=("Pos", "Artikel", "Omschrijving", "Aantal", "Eenheid", "VPE", "Prijs", "Bedrag", "Leverdatum"),
                         row={"Aantal": "2", "VPE": "5"},
                         entry={"quantity": v("10", "2"), "pieces_per_unit": "5"}, others=OTHERS),
    "pack_under": shape({"Aantal": "2", "Eenheid": ""}, under=["2 dozen van 5 stuks"], entry={"quantity": v("10", "2"), "pieces_per_unit": "5"}),
    "pack_sentence": shape({"Aantal": "2", "Eenheid": "doos"}, before=["Verpakt per doos van 5 st."],
                           entry={"quantity": v("10", "2"), "pieces_per_unit": "5"}),
    "basis_row": shape(amounts("125,00 per 10", "125,00"), entry={"unit_price": v("12.50", "125,00"), "printed_price_per": "10"}),
    "basis_title": shape({"Prijs/10": "125,00"}, titles=("Pos", "Artikel", "Omschrijving", "Aantal", "Eenheid", "Prijs/10", "Bedrag", "Leverdatum"),
                         entry={"unit_price": v("12.50", "125,00"), "printed_price_per": "10"},
                         others=[(*row[:5], "125,00", *row[6:]) for row in OTHERS], also=[{"unit_price": v("12.50", "125,00"), "printed_price_per": "10"}] * 2),
    "basis_sentence": shape(amounts("1.250,00", "125,00"), before=["Alle prijzen gelden per 100 stuks."],
                            entry={"unit_price": v("12.50", "1.250,00"), "printed_price_per": "100"}),
    "discount_row": shape(amounts("13,89 -10%", "125,00"), entry={"unit_price": v("12.50", "13,89"), "discount_pct": "10"}),
    "discount_column": shape(titles=("Pos", "Artikel", "Omschrijving", "Aantal", "Prijs", "Korting", "Bedrag", "Leverdatum"),
                             row={"Prijs": "15,625", "Korting": "20%"}, entry={"unit_price": v("12.50", "15,625"), "discount_pct": "20"}),
    "total_only": shape(titles=("Pos", "Artikel", "Omschrijving", "Aantal", "Eenheid", "Bedrag", "Leverdatum"),
                        entry={"unit_price": v("12.50", "125,00"), "price_from_total": True},
                        also=[{"unit_price": v("12.50", total), "price_from_total": True} for total in ("50,00", "75,00")]),
    "date_short_month": shape({"Leverdatum": "16-Nov-26"}, entry={"delivery_date": v("2026-11-16", "16-Nov-26")}),
    "date_no_year": shape({"Leverdatum": "16.11."}, entry={"delivery_date": v("2026-11-16", "16.11.")}),
    "date_month_words": shape({"Leverdatum": "16 november"}, entry={"delivery_date": v("2026-11-16", "16 november")}),
    "date_kw": shape({"Leverdatum": "47. KW"}, entry={"delivery_date": v("2026-11-16", "47. KW")}),
    "date_woche": shape({"Leverdatum": "Woche 47"}, entry={"delivery_date": v("2026-11-16", "Woche 47")}),
    "arrow_new": shape({"Leverdatum": "02-11-2026 -> 16-11-2026"}),
    "was_now": shape({"Leverdatum": "was 02-11-2026 nu 16-11-2026"}),
    "ext_price": shape(titles=("Pos", "Item", "Description", "Qty", "Unit", "Unit Price", "Extended Price", "Ship Date"),
                       row={"Unit": "pcs"}),
    "to_deliver": shape(titles=("Pos", "Artikel", "Omschrijving", "Besteld", "Te leveren", "Prijs", "Leverdatum"),
                        row={}),
    "pack_note_without_units": shape(titles=("Pos", "Artikel", "Omschrijving", "Aantal", "Prijs", "Bedrag", "Leverdatum"), under=["Verpakt per 10 stuks."]),
    "unit_pieces": shape({"Eenheid": "stuks"}),
    "unit_stk": shape({"Eenheid": "Stk"}),
}


@pytest.mark.parametrize("name", list(WRONG))
def test_a_claim_that_the_confirmation_does_not_print_is_no_proof(tmp_path, madeup_out, name):
    lines, form = made(WRONG[name])
    result = go(tmp_path, madeup_out, lines, form)
    assert result.status == "review", (name, result.status, result.error)
    assert MODE_FAULT not in [a.reason for a in result.actions], name            # held by a rule, not by a fault of the mode


@pytest.mark.parametrize("name", list(RIGHT))
def test_what_the_confirmation_prints_closes(tmp_path, madeup_out, name):
    lines, form = made(RIGHT[name])
    result = go(tmp_path, madeup_out, lines, form)
    assert result.status == "closed", (name, [a.reason for a in result.actions if a.route != "AUTO"], result.error)


def test_thousands_written_with_a_space_are_read(tmp_path, madeup_out):
    lines, form = made(shape(amounts("1 250,00", "12 500,00"), entry={"unit_price": v("1250.00", "1 250,00")}))
    result = go(tmp_path, madeup_out, lines, form)
    assert [a.reason for a in result.actions if a.route != "AUTO"] == ["price above threshold"], result.error      # the difference, and no more
