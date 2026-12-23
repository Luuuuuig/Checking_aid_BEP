"""The sentences outside the lines that the second reader of the safe mode found missing (aid/readers/notes.py), and what no earlier confirmation of
the supplier hides."""
import pytest

from aid.readers.notes import apply_seen, find_notes
from aid.readers.pdf_text import TextLine


def lines(*texts):
    return [TextLine(page=1, line=n, text=text, x0=40, top=40 + 13 * n) for n, text in enumerate(texts, 1)]


@pytest.mark.parametrize("kind,sentence", [
    ("surcharge", "Kleine-ordertoeslag: EUR 12,50"), ("surcharge", "Dieselzuschlag 3% auf alle Positionen"), ("surcharge", "Zzgl. Zuschlaege EUR 20,00."),
    ("surcharge", "Zuschläge für Legierung EUR 4,00"), ("surcharge", "Door gestegen materiaalprijzen berekenen wij 4% extra op deze order."),
    ("bank", "Effective immediately, please remit to our updated account: NL91 ABNA 0417 1643 00"),
    ("bank", "Vanaf 1 januari betaalt u op rekening NL02 RABO 0123 4567 89, niet meer op het oude nummer."),
    ("payment", "Payment terms: 100% in advance."), ("payment", "Betaling: 50% aanbetaling, restant voor levering."),
    ("payment", "Levering vindt plaats na ontvangst van betaling."), ("payment", "Betalingsconditie: contant vooraf"),
    ("partial", "Levering onder voorbehoud van voorraad."), ("partial", "Deze bevestiging is onder voorbehoud van tussentijdse verkoop."),
    ("partial", "Liefermöglichkeit vorbehalten."), ("partial", "Liefermoeglichkeit vorbehalten."),
    ("partial", "All deliveries are subject to stock availability."), ("partial", "Die Liefertermine sind unverbindlich."),
    ("address", "Aflevering op: Europalaan 4, Utrecht (ander adres dan uw order)"),
    ("address", "Abweichende Lieferanschrift: Werk 2, Hafenstraße 5, 47119 Duisburg"),
    ("address", "We will ship to our Venlo warehouse instead; please collect there.")])
def test_a_missed_sentence_is_a_note(kind, sentence):
    assert kind in [note.kind for note in find_notes(lines("1 KM-1001 Slang 10 st 12,50", sentence), {(1, 1)})]


@pytest.mark.parametrize("sentence", ["Prijzen zijn exclusief BTW.", "Gaarne controleren en eventuele afwijkingen binnen 2 werkdagen melden.",
                                      "Wijzigingen voorbehouden.", "Betaling binnen 30 dagen na factuurdatum.", "Wij sturen geen extra pakbon.",
                                      "KvK 12345678 | BTW NL123456789B01 | IBAN NL91 ABNA 0417 1643 00"])
def test_an_ordinary_sentence_stays_no_note(sentence):
    assert find_notes(lines(sentence), set()) == []


def test_an_earlier_confirmation_hides_no_surcharge_freight_or_bank_details():
    text = lines("Kleine-ordertoeslag: EUR 12,50", "Verzendkosten EUR 15,00", "Nieuw rekeningnummer NL91 ABNA 0417 1643 00",
                 "Prijzen vrijblijvend.")
    first, seen = apply_seen(find_notes(text[:3], set()), text, set(), {}, "S01", "case1")
    again, seen = apply_seen(find_notes(text[:3], set()), text, set(), seen, "S01", "case2")
    assert [note.seen_in for note in again] == [None] * len(again) and len(again) == 3
    once, seen = apply_seen(find_notes(text[3:], set()), text, set(), seen, "S01", "case3")
    twice, _ = apply_seen(find_notes(text[3:], set()), text, set(), seen, "S01", "case4")
    assert once[0].seen_in is None and twice[0].seen_in == "case3"
