"""aid/readers/row_sentences.py: a sentence that says a line is not as ordered, and rule S08 that stops the line and quotes it."""
import pytest

from aid.readers.row_sentences import Known, changes_the_line, judge, named_lines
from aid.tests import safe_set
from aid.tests.test_row_columns import answered, go, table, text_of

HITS = [
    "Niet leverbaar, deze regel vervalt.", "Dit artikel is niet meer leverbaar", "Momenteel niet op voorraad", "Regel geannuleerd", "Deze positie is geschrapt",
    "Uitverkocht", "Position wird storniert, da nicht lieferbar.", "Entfällt ersatzlos", "Entfaellt", "Gestrichen", "Ausverkauft", "Not available - line cancelled.",
    "Discontinued item", "Currently out of stock", "Wordt vervangen door KM-9999", "Alternatief: KM-9999", "KM-9999 in plaats van het bestelde",
    "Ersetzt durch Typ B", "Ersatzartikel KM-9999", "statt DN25 liefern wir DN20", "Replaced by KM-9999", "Substitute offered", "DN20 instead of DN25",
    "Deellevering: 5 st nu", "Levering in twee delen", "Nalevering in januari", "Restant volgt", "De rest volgt later", "Backorder", "Back order: 12 pcs",
    "Teillieferung: 500 m KW 47", "Restmenge folgt", "Rest folgt", "Partial shipment", "The remainder follows", "The second half follows later.",
    "Onder voorbehoud van voorraad", "Nog niet bevestigd", "Levertijd nader te bepalen", "Prijs op aanvraag", "Vorbehaltlich Zulieferung", "Unter Vorbehalt",
    "Preis auf Anfrage", "Subject to availability", "Delivery date to be confirmed", "Delivery tbc", "Aantal gewijzigd", "Prijs aangepast", "Menge geändert",
    "Termin angepasst", "Quantity changed", "Order line amended", "Minimum afname 25 stuks", "Afgerond op verpakkingseenheid", "Mindestmenge 100",
    "Menge aufgerundet", "Minimum order quantity applies", "Rounded up to full boxes", "Toeslag spoedlevering EUR 45,00", "Meerprijs voor lakken",
    "Legierungszuschlag 4%", "Aufpreis Sonderfarbe", "Surcharge of EUR 12", "Prijs per 100 stuks", "Preis je 100 Stück", "Price per 1000 pieces",
    "Let op: levering 3 weken later dan vermeld", "Lieferung 2 Wochen später",
]
TELLS = [
    "Uit voorraad leverbaar", "De vervaldatum van de factuur is 30 dagen", "Vervaldatum 01-12-2026", "Geen toeslag", "Levering zonder toeslag",
    "Keine Zuschläge", "No surcharge applies", "Geen deelleveringen", "Prijzen ongewijzigd", "Unchanged", "Lieferung aus unserer Werkstatt",
    "Onze algemene voorwaarden zijn van toepassing", "Restmateriaal retour", "Subject to our general terms and conditions", "Made in Germany",
    "Verpakt per 12", "Geleverd op pallet", "Met dank voor uw order",
]


@pytest.mark.parametrize("sentence", HITS)
def test_a_sentence_that_changes_a_line(sentence):
    assert changes_the_line(sentence), sentence


@pytest.mark.parametrize("sentence", TELLS)
def test_a_sentence_that_only_tells(sentence):
    assert not changes_the_line(sentence), sentence


def test_a_price_basis_that_the_answer_names_is_no_change():
    assert changes_the_line("Prijs per 100 stuks") and not changes_the_line("Prijs per 100 stuks", names_per=True)


def test_the_lines_that_a_sentence_names():
    assert named_lines("Please note: item 2 is out of stock.") == ["2"] and named_lines("Regel 3 en positie 10 vervallen") == ["3", "10"]
    assert named_lines("Out of stock") == []


TITLES = ("Pos", "Artikel", "Omschrijving", "Aantal", "Eenheid", "Prijs", "Bedrag", "Leverdatum")
ROWS = [(str(n), f"KM-100{n}", safe_set.ORDER[str(n)][1], safe_set.ORDER[str(n)][2], "st", "12,50", f"{int(safe_set.ORDER[str(n)][2]) * 125 // 10},00",
         "16-11-2026") for n in (1, 2, 3)]
TEXT = [text_of(row) for row in ROWS]


def under(tmp_path, madeup_out, at, *sentences, name="c"):
    lines = table(TITLES, ROWS)
    start = len(lines) - len(ROWS) + at + 1
    lines[start:start] = [[(115, one)] for one in sentences]
    return go(tmp_path, madeup_out, lines, answered(TEXT), name)


def points(result, rule):
    return [action for action in result.actions if action.rule_id == rule]


@pytest.mark.parametrize("sentence", ["Deze regel is niet leverbaar en vervalt.", "Levering in twee delen: 2 st nu, 2 st in week 50",
                                      "Prijs per 100 stuks", "Schema: 16-11-2026 2 stuks, 14-12-2026 2 stuks"])
def test_a_sentence_under_a_row_stops_that_line_and_is_quoted(tmp_path, madeup_out, sentence):
    result = under(tmp_path, madeup_out, 1, sentence)
    (point,) = points(result, "S08")
    said = "a sentence on the line the aid cannot judge" if sentence.startswith("Schema") else "the document says the line changed"      # a schedule says nothing plain
    assert result.status == "review" and point.reason == f"{said}: 2|{sentence}"
    assert not [action for action in result.actions if action.route == "AUTO" and set(action.finding_ids) & set(point.finding_ids)]


def test_a_sentence_that_only_tells_stops_nothing(tmp_path, madeup_out):
    result = under(tmp_path, madeup_out, 1, "Uit voorraad leverbaar, zonder toeslag.")
    assert result.status == "closed", [a.reason for a in result.actions]


def test_a_sentence_under_the_table_that_names_a_line(tmp_path, madeup_out):
    lines = [*table(TITLES, ROWS), "", "", "", "Let op: regel 2 is niet op voorraad en wordt niet geleverd."]
    (point,) = points(go(tmp_path, madeup_out, lines, answered(TEXT)), "S08")
    assert point.reason.startswith("the document says the line changed: 2|")


def test_a_surcharge_with_an_amount_under_the_table_stops_the_case(tmp_path, madeup_out):
    lines = [*table(TITLES, ROWS), "", "", "", "Toeslag spoedlevering EUR 45,00 wordt apart gefactureerd."]
    result = go(tmp_path, madeup_out, lines, answered(TEXT))
    (point,) = points(result, "S08")
    assert result.status == "review" and point.reason.startswith("the document says the line changed: 1, 2, 3|Toeslag")
    terms = [*table(TITLES, ROWS), "", "", "", "Voor orders onder EUR 100 rekenen wij een toeslag van EUR 15."]
    assert go(tmp_path, madeup_out, terms, answered(TEXT), "terms").status == "closed"


def test_a_line_with_a_point_already_gets_no_other(tmp_path, madeup_out):
    lines = table(TITLES, ROWS)
    lines[-2:-2] = [[(115, "Niet leverbaar")]]
    form = answered(TEXT, {"1": {"price": "9.00"}})
    result = go(tmp_path, madeup_out, lines, form)
    assert points(result, "S01") and not points(result, "S08"), [(a.rule_id, a.reason) for a in result.actions]


def test_at_most_five_points_of_sentences(tmp_path, madeup_out):
    from aid.safe_mode import changed_actions
    doubts = [(str(n), str(n), f"Niet leverbaar {n}") for n in range(1, 8)]
    made = changed_actions([], doubts, {})
    assert [one.rule_id for one in made] == ["S08"] * 5 and made[-1].reason.endswith("(+2)")
    assert len(changed_actions([], [("1", "1", "x" * 300)], {})[0].reason.split("|")[1]) == 140


# Round three: what is left after the article's own properties holds a class of words, so the aid cannot say that the sentence changes nothing.
UNSURE = [
    "Wij leveren dit onderdeel niet.", "Er zijn maar 3 exemplaren beschikbaar.", "Het magazijn is leeg, stock is nul.", "Wij sturen de opvolger KM-8100.",
    "Die Ausführung weicht ab: verzinkt.", "Verzending schuift op.", "An energy surcharge will be added.", "Wij berekenen nu 7,35.", "Plus 3% handling.",
    "Line withdrawn by the factory.", "Delivery date is pending.", "Availability on request.", "Wij sturen 3 stuks.", "We expect about 6 weeks.",
]
PROPERTIES = [
    "Ab Lager lieferbar.", "HS-code 39174000.", "Land van oorsprong: Italië.", "Uw artikelnummer: 4420.", "Gewicht 2,5 kg.", "RoHS conform.", "Kein Gefahrgut.",
    "Not hazardous.", "Verpakt per 50 stuks.", "2 jaar garantie.", "Ersatzdichtung für Ventil V-12.", "Certificate of conformity available on request.",
    "Geen meerprijs.", "Levering zonder deelleveringen.", "Zeichnung 88-12 Rev. A.", "Materiaalcertificaat EN 10204 wordt meegeleverd.",
]
FOOTERS = [
    "Op al onze aanbiedingen en leveringen zijn de algemene voorwaarden van toepassing.", "Andere voorwaarden worden uitdrukkelijk niet aanvaard.",
    "Controleer deze bevestiging en meld afwijkingen binnen 2 werkdagen.", "Wijzigingen van de order uitsluitend schriftelijk.",
    "Annulering van een order is niet mogelijk.", "Betaling binnen 14 dagen 2% korting.", "Druk- en zetfouten voorbehouden.",
    "Indien u deze order wijzigt, kunnen wij kosten in rekening brengen.", "Retourzendingen zonder onze toestemming worden niet geaccepteerd.",
    "Abweichende Bedingungen erkennen wir nicht an.", "Änderungen bedürfen der Schriftform.", "Irrtümer und Änderungen vorbehalten.",
    "Delivery times are estimates only and are not binding.", "Aan deze bevestiging kunnen geen rechten worden ontleend.",
    "Uw inkooporder 250101 21-10-2026 EUR DAP Rotterdam", "Uw order 250101 d.d. 05-10-2026, onze referentie SO-77812.",
]
ELSEWHERE = [
    "Uw order is door ons geannuleerd.", "Deze bestelling kunnen wij niet uitvoeren.", "Alle prijzen zijn verhoogd.", "Der Auftrag verzögert sich.",
    "All items are currently out of stock.", "This order has been postponed to January.", "Artikel KM-1002 is niet op voorraad.",
    "Voor deze order geldt een toeslag van 2,5%.",
]


@pytest.mark.parametrize("sentence", UNSURE)
def test_a_sentence_the_aid_cannot_judge_stops_the_line_and_says_so(sentence):
    assert judge(sentence, Known(comma=True)) is not None, sentence


@pytest.mark.parametrize("sentence", PROPERTIES)
def test_a_property_of_the_article_passes(sentence):
    assert judge(sentence, Known(comma=True)) is None, sentence


@pytest.mark.parametrize("sentence", ELSEWHERE)
@pytest.mark.parametrize("place", ["above", "below"])
def test_a_sentence_elsewhere_about_the_order_counts(tmp_path, madeup_out, sentence, place):
    lines = table(TITLES, ROWS)
    lines = [*lines[:-4], sentence, *lines[-4:]] if place == "above" else [*lines, "", "", "", sentence]
    result = go(tmp_path, madeup_out, lines, answered(TEXT))
    assert result.status == "review" and points(result, "S08"), [a.reason for a in result.actions]


@pytest.mark.parametrize("place", ["above", "below"])
def test_the_footers_of_a_confirmation_stop_nothing(tmp_path, madeup_out, place):
    for n, sentence in enumerate(FOOTERS):
        lines = table(TITLES, ROWS)
        lines = [*lines[:-4], sentence, *lines[-4:]] if place == "above" else [*lines, "", "", "", sentence]
        result = go(tmp_path, madeup_out, lines, answered(TEXT), f"f{n}")
        assert result.status == "closed", (sentence, [a.reason for a in result.actions])
