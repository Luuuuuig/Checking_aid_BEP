"""Tests of what the order and the supplier say of a value that could not be compared, side by side, and of its cause (aid/review/pairs.py):
the words of each kind, from the records of the case alone, with nothing computed and no line guessed."""
import re
from html import unescape

import pytest

from aid.comparison import Findings, Uncompared
from aid.pipeline import CaseResult, ReviewItem
from aid.readers.ocr_text import OcrLine
from aid.review.app import load_case_view
from aid.review.i18n import STRINGS
from aid.review.pairs import Pair, Side, cause_text, pair_html, pairs_of, side_parts, side_text
from aid.review.row_notes import RowNotes
from aid.schema import BasisDoubt, DocLine, DocValue, Document, SourceRef
from aid.tests.conftest import deps
from aid.tests.test_review import decision_rows, run, shown_state

PRINTED = {"1": SourceRef(page=1, line=8, text="1 KM-0101 Klephuis 50 st 12,50"), "2": SourceRef(page=1, line=9, text="2 KM-0102 Slang 10 m 3,00")}


def line(line_id: str = "1", **values) -> DocLine:
    """A line of a document that states these values, each a normal form or a DocValue, all of them read on the line's own row; a price is per
    one, as the reading of a case settles it, unless the line says otherwise."""
    source, values = PRINTED[line_id], {"price_basis": "1"} | values
    return DocLine(line_id=line_id, item_code=DocValue(value=f"KM-010{line_id}", source=source), **{
        name: value if isinstance(value, DocValue) else DocValue(value=value, text=value, source=source) for name, value in values.items()})


def notes_of(reading: Document, ocr: dict | None = None) -> RowNotes:
    notes = RowNotes.__new__(RowNotes)                                       # without a case on disk: only its lines and what OCR read count here
    notes.lines, notes.parents, notes.ocr, notes.packs, notes.totals = {one.line_id: one for one in reading.lines}, {}, ocr or {}, {}, {}
    return notes


def pair_of(field: str, reason: str, ours: list[DocLine], theirs: list[DocLine], cart: bool = False, entered: dict | None = None, ocr: dict | None = None,
            currencies: tuple = ("EUR", "EUR"), **finding) -> Pair | None:
    order, reading = (Document(kind="po" if at == 0 else "confirmation", lines=lines, currency=DocValue(value=currencies[at]))
                      for at, lines in enumerate((ours, theirs)))
    found = Uncompared(**({"field": field, "reason": reason, "po_line_ids": [one.line_id for one in ours], "doc_line_ids": [one.line_id for one in theirs]}
                          | finding))
    result = CaseResult(case_id="made-up", status="review", version=None, findings=Findings(version=1, flags=[], matches=[], uncompared=[found]), actions=[],
                        write_entries=[], messages=[], digest_line="", review_items=[
                            ReviewItem(item_id="RI1", finding_id="U1", reason=reason, field=field, po_value=None, doc_value=None)])
    return pairs_of(result, order, reading, entered or {}, notes_of(reading, ocr), cart).get("RI1")


def said(pair: Pair, language: str = "nl") -> tuple[str, str, str]:
    return cause_text(pair, language), side_text(pair, pair.order, language), side_text(pair, pair.supplier, language)


@pytest.mark.parametrize(("field", "reason", "ours", "theirs", "nl", "en"), [
    ("price", "unknown unit conversion", {"unit_price": "4.80", "unit": "m"}, {"unit_price": "4.80", "unit": "pc"},
     ("De eenheid verschilt: m op de order, st bij de leverancier.", "4,80 per m", "4,80 per st"),
     ("The unit differs: m on the order, pc at the supplier.", "4.80 per m", "4.80 per pc")),
    ("quantity", "unknown unit conversion", {"quantity": "50", "unit": "m"}, {"quantity": "50", "unit": "pc"},
     ("De eenheid verschilt: m op de order, st bij de leverancier.", "50 m", "50 st"), ("The unit differs: m on the order, pc at the supplier.", "50 m", "50 pc")),
    ("price", "unknown unit conversion", {"unit_price": "3.20", "unit": "pc"}, {"unit_price": "3.20"},
     ("De leverancier noemt geen eenheid.", "3,20 per st", "3,20"), ("The supplier names no unit.", "3.20 per pc", "3.20")),
    ("price", "total only", {"unit_price": "64.00", "unit": "pc"}, {"unit": "pc"},
     ("", "64,00", "geen prijs per stuk"), ("", "64.00", "no unit price")),
    ("price", "different currency", {"unit_price": "12.50", "unit": "pc"}, {"unit_price": "12.50", "unit": "pc"},
     ("", "12,50 EUR", "12,50 USD"), ("", "12.50 EUR", "12.50 USD")),
    ("price", "different currency", {"unit_price": "480.00", "unit": "pc", "price_basis": "100"}, {"unit_price": "4.80", "unit": "pc", "price_basis": "1"},
     ("", "480,00 EUR per 100 st", "4,80 USD per st"), ("", "480.00 EUR per 100 pc", "4.80 USD per pc"))])
def test_both_sides_stand_as_their_document_gives_them(field, reason, ours, theirs, nl, en):
    """Order first, each value in the form of the language with the unit it is per where the two differ in that, the currency where that is
    the cause, and nothing converted: 480,00 per 100 does not become 4,80. The cause only where the finding holds it."""
    pair = pair_of(field, reason, [line(**ours)], [line(**theirs)], currencies=("EUR", "USD" if reason == "different currency" else "EUR"))
    assert (said(pair), said(pair, "en")) == (nl, en)


def test_a_side_without_the_value_says_so_and_quotes_its_line():
    """A total only: the supplier gives no unit price, so the line as he printed it stands under it, with its total. A unit other than pieces
    has "geen prijs per eenheid", as "per stuk" would name another unit; an order line without a price says so the same way."""
    pair = pair_of("price", "total only", [line(unit_price="64.00", unit="pc")], [line(unit="pc")])
    assert (pair.supplier.said, pair.supplier.quotes, pair.order.quotes) == ("none", [PRINTED["1"]], [])
    html = pair_html(pair, "nl", lambda source: f"<small>{source.text}</small>")
    assert re.sub(r"<[^>]+>", "", html) == f"Order 64,00 Leverancier: geen prijs per stuk{PRINTED['1'].text}"
    assert "<strong>64,00</strong>" in html and "<em>geen prijs per stuk</em>" in html           # in bold only what a document gives
    metres = pair_of("price", "total only", [line(unit_price="3.00", unit="m")], [line(unit="m")])
    assert said(metres) == ("", "3,00", "geen prijs per eenheid") and said(metres, "en")[2] == "no unit price"
    bare = pair_of("price", "no PO price", [line(unit="pc")], [line(unit_price="3.00", unit="pc")])
    assert said(bare) == ("", "geen prijs per stuk", "3,00") and bare.order.quotes == [PRINTED["1"]]


def test_two_order_lines_stand_together_only_where_the_finding_names_both():
    """A line that the supplier merged names both order values, in the order of the lines; two amounts stay two, though they are the same, while
    two days that are the same are said once. No sum is made. With a line of the finding that the record does not hold there is no pair, since
    half of it would look like the whole."""
    ours = [line("1", unit_price="24.00", quantity="4", unit="pc", delivery_date="2026-11-16"),
            line("2", unit_price="7.50", quantity="4", unit="pc", delivery_date="2026-11-16")]
    theirs = [line("1", unit_price="31.50", quantity="4", unit="pc", delivery_date="2026-11-23")]
    merged = {field: pair_of(field, "merged line", ours, theirs) for field in ("price", "quantity", "unit", "delivery_date")}
    assert said(merged["price"]) == ("De leverancier zet regel 1 en 2 op één regel.", "24,00 en 7,50", "31,50")
    assert said(merged["price"], "en") == ("The supplier puts lines 1 and 2 on one line.", "24.00 and 7.50", "31.50")
    assert [said(merged[field])[1:] for field in ("quantity", "unit", "delivery_date")] == [("4 en 4 st", "4 st"), ("st", "st"), ("16-11-2026", "23-11-2026")]
    assert side_parts(merged["price"], merged["price"].order, "nl") == ["24,00 en", "7,50"]          # a narrow cell may break between the two
    assert merged["price"].order.lines == [PRINTED["1"], PRINTED["2"]] and merged["price"].supplier.lines == [PRINTED["1"]]        # each marked
    mixed = pair_of("quantity", "merged line", [ours[0], line("2", quantity="10", unit="m")], theirs)
    assert said(mixed)[1] == "4 st en 10 m"
    assert pair_of("price", "merged line", ours, theirs, po_line_ids=["1", "2", "3"]) is None
    assert pair_of("price", "merged line", ours, theirs, doc_line_ids=["9"]) is None


def test_what_exact_holds_stands_in_the_place_of_the_printed_value():
    """The comparison takes the value that the buyer entered in Exact over the one on the order, and so does the line of the order here."""
    pair = pair_of("price", "unknown unit conversion", [line(unit_price="4.80", unit="m")], [line(unit_price="4.95", unit="pc")], entered={("1", "price"): "4.90"})
    assert said(pair)[1:] == ("4,90 per m", "4,95 per st")


def test_a_price_shows_the_discount_that_the_line_does_not_take_off_itself():
    """A price before discount beside a net price would look like a difference: the percentage stands with it, and a line that states its net
    price shows that one, which the comparison reads."""
    pair = pair_of("price", "unknown unit conversion", [line(unit_price="4.80", unit="m")], [line(unit_price="6.00", discount_pct="20", unit="pc")])
    assert said(pair)[2] == "6,00 min 20% per st" and said(pair, "en")[2] == "6.00 less 20% per pc"
    net = pair_of("price", "unknown unit conversion", [line(unit_price="4.80", unit="m")],
                  [line(unit_price="6.00", discount_pct="20", net_price="4.80", unit="pc")])
    assert said(net)[2] == "4,80 per st"


def test_a_value_that_was_not_read_with_certainty_is_not_shown_as_read():
    """A guess beside the other value would look like one that was read: the side says that it is not certain and quotes the printed line. On a
    scan the place of an uncertain value is itself a guess: the line comes from what OCR read of the same row, and there is none where nothing
    of the row was proven."""
    doubtful = DocValue(value="14.00", text="14,00", source=PRINTED["2"], uncertain=True)
    pair = pair_of("price", "unreadable or unverified source", [line(unit_price="12.50", unit="pc")], [line(unit_price=doubtful, unit="pc")])
    assert said(pair) == ("", "12,50", STRINGS["nl"]["side_unsure"]) and pair.supplier.quotes == [PRINTED["2"]] and pair.clear
    assert "14,00" not in pair_html(pair, "nl", lambda source: "")
    scan = {(1, 8): OcrLine(page=1, line=8, text=PRINTED["1"].text, confidence=0.9, box=(0, 0, 1, 1))}
    proven = pair_of("quantity", "unreadable or unverified source", [line(quantity="50", unit="pc")],
                     [line(quantity=DocValue(value="60", source=PRINTED["2"], uncertain=True), unit="pc")], ocr=scan)
    assert proven.supplier.said == "unsure" and proven.supplier.quotes == [PRINTED["1"]]


def test_a_price_basis_in_doubt_is_not_shown_as_certain():
    """The basis of the supplier is what the point is about (its sentence stands under the choices): the price stands without it."""
    doubt = DocValue(value="1", text="1", source=PRINTED["1"], uncertain=True, doubt=BasisDoubt(basis="100", by="amount"))
    pair = pair_of("price", "unreadable or unverified source", [line(unit_price="12.50", unit="pc")], [line(unit_price="12.50", unit="pc", price_basis=doubt)])
    assert said(pair)[2] == "12,50" and said(pair)[0] == ""


def test_a_price_whose_basis_is_not_known_does_not_say_per_one():
    """A reading that holds no basis for the supplier's price says nothing of it: the order's price then names its own."""
    pair = pair_of("price", "unknown price basis", [line(unit_price="12.50", unit="pc")], [line(unit_price="12.50", unit="pc", price_basis=DocValue())])
    assert said(pair) == ("", "12,50 per st", "12,50")


def test_a_line_that_could_not_be_paired_and_a_row_with_values_have_no_pair():
    """The point of a line that could not be paired shows its two candidate lines, and an item with values of its own shows those."""
    assert pair_of("price", "match uncertain", [line(unit_price="12.50")], [line(unit_price="12.50")]) is None
    assert pairs_of(CaseResult(case_id="none", status="failed", version=None, findings=None, actions=[], write_entries=[], messages=[], review_items=[],
                               digest_line=""), Document(kind="po"), Document(kind="confirmation"), {}, RowNotes.__new__(RowNotes), False) == {}


def test_a_text_of_a_document_is_escaped():
    side = Side(said="given", values=[{"value": "<b>5</b>", "unit": "<i>"}])
    html = pair_html(Pair(field="quantity", order=side, supplier=side), "nl", lambda source: "")
    assert "<b>" not in html and "<i>" not in html and "&lt;b&gt;5&lt;/b&gt; &lt;i&gt;" in html


# --- on the page ---

@pytest.mark.parametrize(("case", "number", "points", "cause"), [
    ("MU06", "250106", ["Order 3 x 64,00 = 192,00 document gelijk 1 KM-0601 Magneetventiel 24 V 3 st 192,00 16-11-2026 pagina 1, regel 8",
                        "Order 2 x 38,75 = 77,50 document gelijk 2 KM-0602 Drukschakelaar 0-6 bar 2 st 77,50 16-11-2026 pagina 1, regel 9",
                        "Order 12 x 6,20 = 74,40 document gelijk 3 KM-0603 Vetpatroon 400 g 12 st 74,40 16-11-2026 pagina 1, regel 10"],
     "Alleen een totaalbedrag: de assistent kan 3 waarden niet vergelijken."),
    ("MU12", "250112", ["Order 4,80 per m Leverancier 4,80 per st", "Order 50 m Leverancier 50 st"], "De eenheid verschilt: m op de order, st bij de leverancier."),
    ("MU13", "250113", ["Order 3,20 per st Leverancier 3,20", "Order 25 st Leverancier 25"], "De leverancier noemt geen eenheid."),
    ("MU19", "250119", ["Order 24,00 en 7,50 Leverancier 31,50", "Order 4 en 4 st Leverancier 4 st", "Order st Leverancier st",
                        "Order 16-11-2026 Leverancier 16-11-2026"], "De leverancier zet regel 1 en 2 op één regel.")])
def test_a_point_that_could_not_be_compared_says_what_both_documents_say(tmp_path, madeup_out, case, number, points, cause):
    """Eleven of the seventeen points of the made-up batch said "Prijs, regel 1" and four choices only: the buyer had to look both values up. Each
    says them on one line under its heading, with "Toon" beside it as every other point has; the cause stands once above the points in the place of
    the reason ("Omrekening van de eenheid onbekend"), and the choices are what they were. For a total only the point gives the sum that the
    buyer would make: the price of the order times the quantity, against the total that the document prints."""
    from aid.review.page import build_app
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, case, number)
    page = build_app(d)
    state = shown_state(page, c)
    rows = list(decision_rows(page, state).values())
    above = page.default_config.blocks[page.default_config.renderables[0].container_id].children[1]
    assert above.elem_classes == ["case-shared"] and cause in above.value
    for row, wanted in zip(rows, points, strict=True):
        pair = re.search(r'<p class="ia-point-pair">.*?(?=<p class="ia-point-facts"|<details|$)', row.what.value, re.S)[0]
        assert " ".join(unescape(re.sub(r"<[^>]+>", " ", pair)).split()) == wanted
        assert "ia-point-reason" not in row.what.value and 'class="ia-show-evidence"' in row.what.value and "data-evidence" in row.what.value
        assert [value for _, value in row.radio.choices] == ["confirm", "keep", "ask", "unresolved"]
    view = load_case_view(c, d.store)
    assert {mark.item_id for mark in view.doc_marks} >= {row.item_id for row in view.uncompared} <= {mark.item_id for mark in view.po_marks}


def test_the_words_have_the_same_places_in_both_languages():
    for key in STRINGS["nl"]:
        if key.startswith(("cause:", "side_")):
            assert re.findall(r"\{\w+\}", STRINGS["nl"][key]) == re.findall(r"\{\w+\}", STRINGS["en"][key]), key
