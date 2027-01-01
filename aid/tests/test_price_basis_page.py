"""Tests of the price basis on the review page (P29, section 6 of its core spec): where the price basis of a confirmation line came
from when its line did not state it, or that the line amount or the column title gives another basis than the one the reading gave,
said with the price in the decision row and in the column Reden of the lists, in both languages; the bases a row takes from step 02
of its case; and the reason of the doubt in the manual. The documents and the step files are made here, with the origin and the
doubt of each basis set by hand as the settlement of the reader (aid/readers/price_basis.py) sets them."""
import re
from datetime import datetime
from html import unescape
from pathlib import Path

from PIL import Image

from aid.case import Case
from aid.comparison import Findings, Flag, Match, Uncompared
from aid.pipeline import CaseResult, ReviewItem
from aid.review.app import FlagRow, LineBasis, _bases, build_app, load_case_view, page_rows
from aid.review.i18n import STRINGS
from aid.review.page import PointGroup, _describe, _group_html, _point_html, basis_note, basis_text
from aid.routing import CaseContext
from aid.schema import BasisDoubt, DocLine, DocValue, Document, SourceRef
from aid.sources.upload import open_upload_case
from aid.tests.conftest import deps
from aid.tests.test_hand_tab import manual_sections
from aid.tests.test_p25_review import blocks
from aid.tests.test_review import decision_rows, said, shown_state

NOW = datetime(2026, 11, 12, 9, 0)                                   # the clock of deps()
PO_ROW = SourceRef(page=1, line=8, text="1 PB-0201 Klemme 500 st 4,50 18-12-2026")
TITLE_ROW = SourceRef(page=1, line=9, text="Pos. Artikel Menge Preis je 100 Stück Liefertermin")
PRICE_ROW = SourceRef(page=1, line=10, text="10 PB-0201 Klemme 500 Stck 480,00 2400,00 18.12.2026")
WORDS_ROW = SourceRef(page=1, line=7, text="Prijs per stuk")
# A basis as the settlement leaves it: read in the title of the price column, proven by the line's own amount, assumed per one, stated
# on the line, and stated in words or in a title while the line's amount or the column title gives another basis.
TITLE = DocValue(value="100", text="Preis je 100 Stück", source=TITLE_ROW, origin="title")
AMOUNT = DocValue(value="100", text="2400,00", source=PRICE_ROW, origin="amount")
ASSUMED = DocValue(value="1", origin="assumed")
ON_LINE = DocValue(value="100", text="100", source=SourceRef(page=1, line=11, text="11 PB-0202 Moer 300 Stck 650,00 100 1950,00"))
DOUBT_AMOUNT = DocValue(value="1", text="per stuk", source=WORDS_ROW, uncertain=True, origin="title",
                        doubt=BasisDoubt(basis="100", by="amount", text="2400,00", source=PRICE_ROW))
DOUBT_TITLE = DocValue(value="10", text="per 10 stuks", source=SourceRef(page=1, line=3, text="Alle prijzen zijn per 10 stuks."),
                       uncertain=True, origin="title", doubt=BasisDoubt(basis="100", by="title", text="Preis je 100 Stück", source=TITLE_ROW))
SAID = {"nl": {"title": "Prijseenheid per 100, gelezen in een kolomtitel of de tekst van het document",
               "amount": "Prijseenheid per 100, afgeleid uit het regelbedrag",
               "assumed": "Prijseenheid aangenomen: per 1; de assistent vond er geen op de regel, in de kolomtitel of in het regelbedrag",
               "doubt_amount": "Het regelbedrag past bij prijseenheid per 100, maar de lezing gaf per 1",
               "doubt_title": "De kolomtitel noemt prijseenheid per 100, maar de lezing gaf per 10"},
        "en": {"title": "Price basis per 100, read in a column title or the text of the document",
               "amount": "Price basis per 100, worked out from the line amount",
               "assumed": "Price basis assumed: per 1; the assistant found none on the line, in the column title or in the line amount",
               "doubt_amount": "The line amount fits a price basis of per 100, but the reading gave per 1",
               "doubt_title": "The column title states a price basis of per 100, but the reading gave per 10"}}
TITLE_PLACE = {"nl": " (pagina 1, regel 9): Pos. Artikel Menge Preis je 100 Stück Liefertermin",
               "en": " (page 1, line 9): Pos. Artikel Menge Preis je 100 Stück Liefertermin"}
WORDS_PLACE = {"nl": " (pagina 1, regel 7): Prijs per stuk", "en": " (page 1, line 7): Prijs per stuk"}
SENTENCE_PLACE = {"nl": " (pagina 1, regel 3): Alle prijzen zijn per 10 stuks.", "en": " (page 1, line 3): Alle prijzen zijn per 10 stuks."}
# A price flag of PO line 1 against document line 1, whose basis per 100 was converted to the PO's per one: 480,00 per 100 is 4,80.
FLAG = Flag(flag_id="F1", field="price", po_line_ids=["1"], doc_line_ids=["1"], po_value=DocValue(value="4.50", text="4,50", source=PO_ROW),
            doc_value=DocValue(value="4.80", text="480,00", source=PRICE_ROW), detail="different")
DOUBTED = Uncompared(field="price", po_line_ids=["3"], doc_line_ids=["3"], reason="unreadable or unverified source")


def entry(basis: DocValue, po_basis: str | None = None, line_id: str = "1") -> LineBasis:
    return LineBasis(line_id=line_id, basis=basis, po_basis=po_basis)


def price_row(*bases: LineBasis, reason: str = "") -> FlagRow:
    """A price row of PO line 1 without values, with these bases."""
    return FlagRow(item_id="RI1", field="price", line="1", po_value="", doc_value="", po_source="", doc_source="", thumbnail=None,
                   reason=reason, bases=list(bases))


def made_case(cases_root: Path, lines: list[DocLine], findings: Findings, items: list[ReviewItem], po_basis: dict[str, str]) -> Case:
    """A confirmation case of PO 250107 in review, whose steps 02, 06 and 08 are written here as the pipeline writes them: the document
    with these lines, the routing context with the bases of the PO lines that state one, and the result with these findings and items.
    Its document is one blank page image, which nothing reads."""
    picture = cases_root.parent / "page.png"
    Image.new("RGB", (40, 20), "white").save(picture)
    case = open_upload_case(cases_root, [picture], "250107", "confirmation", NOW)
    case.write_step(2, "read_document", Document(kind="confirmation", lines=lines, reader="parser:made-up"))
    context = CaseContext(supplier="S07", po_number="250107", version=1, po_date={}, po_basis=po_basis, po_above_authorization=None,
                          supplier_lead_time_days=None, cases_seen_for_supplier=0, document_path=str(case.input_files[0]), kind="confirmation")
    case.write_step(6, "route", {"context": context.model_dump(mode="json"), "actions": []})
    case.write_step(8, "result", CaseResult(case_id=case.case_id, status="review", version=None, findings=findings, actions=[],
                                            write_entries=[], messages=[], review_items=items,
                                            digest_line="PO 250107: ter beoordeling, geen schrijfacties"))
    return case


def test_the_words_are_the_specs_in_both_languages():
    """The sentences of a basis, the clause of the conversion and the label of the doubt, word for word as the core spec gives them,
    with the same fields in both languages, but for two later changes: the assumed basis says what the aid did, not that the document
    states none (P29 fix round, F8), and the doubt by the line amount says what the reading gave, as the doubt by the title does, not
    what the document states, since a basis carried from another line or cited where it is not printed is in doubt too (P29 fix wave,
    P1)."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    keys = ("basis:title", "basis:amount", "basis:assumed", "basis:doubt_amount", "basis:doubt_title", "basis:converted",
            "reason:price basis in doubt")
    assert [nl[key] for key in keys] == [
        "Prijseenheid per {basis}{converted}, gelezen in een kolomtitel of de tekst van het document",
        "Prijseenheid per {basis}{converted}, afgeleid uit het regelbedrag",
        "Prijseenheid aangenomen: per {basis}{converted}; de assistent vond er geen op de regel, in de kolomtitel of in het regelbedrag",
        "Het regelbedrag past bij prijseenheid per {other}, maar de lezing gaf per {basis}",
        "De kolomtitel noemt prijseenheid per {other}, maar de lezing gaf per {basis}",
        ", omgerekend naar per {po} zoals de inkooporder", "Prijseenheid in twijfel"]
    assert [en[key] for key in keys] == [
        "Price basis per {basis}{converted}, read in a column title or the text of the document",
        "Price basis per {basis}{converted}, worked out from the line amount",
        "Price basis assumed: per {basis}{converted}; the assistant found none on the line, in the column title or in the line amount",
        "The line amount fits a price basis of per {other}, but the reading gave per {basis}",
        "The column title states a price basis of per {other}, but the reading gave per {basis}",
        ", converted to per {po} as on the purchase order", "Price basis in doubt"]


def test_each_origin_has_its_sentence_in_both_languages():
    """A basis read in a title or in words, one the line's own amount proves and one assumed per one each have their sentence; the
    one of a title or words is followed, in the decision row, by the line it was read on, as the row says where a value was read."""
    for language in ("nl", "en"):
        said = SAID[language]
        assert basis_text(price_row(entry(TITLE)), language, place=True) == [said["title"] + TITLE_PLACE[language]]
        assert basis_text(price_row(entry(TITLE)), language, place=False) == [said["title"]]
        for origin, basis in (("amount", AMOUNT), ("assumed", ASSUMED)):
            assert basis_text(price_row(entry(basis)), language, place=True) == [said[origin]], (origin, language)
            assert basis_text(price_row(entry(basis)), language, place=False) == [said[origin]], (origin, language)
    untold = TITLE.model_copy(update={"source": None})                # a title without a source names no place
    assert basis_text(price_row(entry(untold)), "nl", place=True) == [SAID["nl"]["title"]]


def test_a_basis_in_doubt_says_both_bases():
    """A basis that the line's amount or the column title contradicts gets one sentence, that of its doubt, whatever its origin: the
    other basis first and the basis the reading gave last, followed in the decision row by where that one was read, for a doubt by
    the amount as for one by the title. A basis in doubt without a source names no place."""
    for language in ("nl", "en"):
        said = SAID[language]
        assert basis_text(price_row(entry(DOUBT_AMOUNT)), language, place=True) == [said["doubt_amount"] + WORDS_PLACE[language]]
        assert basis_text(price_row(entry(DOUBT_AMOUNT)), language, place=False) == [said["doubt_amount"]]
        assert basis_text(price_row(entry(DOUBT_TITLE)), language, place=True) == [said["doubt_title"] + SENTENCE_PLACE[language]]
        assert basis_text(price_row(entry(DOUBT_TITLE)), language, place=False) == [said["doubt_title"]]
    on_the_line = ON_LINE.model_copy(update={"uncertain": True, "doubt": BasisDoubt(basis="1", by="amount", text="1950,00", source=ON_LINE.source)})
    assert basis_text(price_row(entry(on_the_line)), "en", place=True) == [
        "The line amount fits a price basis of per 1, but the reading gave per 100 (page 1, line 11): 11 PB-0202 Moer 300 Stck "
        "650,00 100 1950,00"]
    untold = DOUBT_AMOUNT.model_copy(update={"source": None, "text": None})
    assert basis_text(price_row(entry(untold)), "nl", place=True) == [SAID["nl"]["doubt_amount"]]
    untold = DOUBT_TITLE.model_copy(update={"source": None, "text": None})
    assert basis_text(price_row(entry(untold)), "en", place=True) == [SAID["en"]["doubt_title"]]


def test_a_basis_the_line_amount_settled_names_no_place_for_its_doubt():
    """A basis that the line's own amount settled while the title of the price column states another (P29 fix round, F4) keeps the
    amount as its text and the price's own row as its source, which is not where a basis was read: its doubt by the title is said
    without a place in the decision row too (P29 fix wave, P2). A basis in doubt of any other origin, or of none, keeps its place
    (test_a_basis_in_doubt_says_both_bases)."""
    proven = AMOUNT.model_copy(update={"uncertain": True, "doubt": BasisDoubt(basis="1", by="title", text="Prijs per stuk", source=WORDS_ROW)})
    said = {"nl": "De kolomtitel noemt prijseenheid per 1, maar de lezing gaf per 100",
            "en": "The column title states a price basis of per 1, but the reading gave per 100"}
    for language in ("nl", "en"):
        assert basis_text(price_row(entry(proven)), language, place=True) == [said[language]]
        assert basis_text(price_row(entry(proven)), language, place=False) == [said[language]]


def test_the_conversion_is_said_only_on_a_difference_or_a_match():
    """An entry of a difference or a match carries the PO line's basis: when it is another than the document line's, the sentence
    says that the price was converted to it, since the row shows the converted price under the printed one's source. With the same
    basis, and on an uncompared row, which carries none, it says nothing of a conversion."""
    assert basis_text(price_row(entry(TITLE, po_basis="1")), "nl", place=True) == [
        "Prijseenheid per 100, omgerekend naar per 1 zoals de inkooporder, gelezen in een kolomtitel of de tekst van het document"
        + TITLE_PLACE["nl"]]
    assert basis_text(price_row(entry(TITLE, po_basis="1")), "en", place=False) == [
        "Price basis per 100, converted to per 1 as on the purchase order, read in a column title or the text of the document"]
    assert basis_text(price_row(entry(AMOUNT, po_basis="1000")), "nl", place=False) == [
        "Prijseenheid per 100, omgerekend naar per 1000 zoals de inkooporder, afgeleid uit het regelbedrag"]
    assert basis_text(price_row(entry(ASSUMED, po_basis="100")), "en", place=False) == [
        "Price basis assumed: per 1, converted to per 100 as on the purchase order; the assistant found none on the line, in the column title or in the line amount"]
    for same in (entry(TITLE, po_basis="100"), entry(TITLE)):
        assert basis_text(price_row(same), "nl", place=False) == [SAID["nl"]["title"]]


def test_a_basis_on_the_line_has_no_sentence():
    """A basis stated on the price's own line, without a doubt, is said nowhere: the decision row, the point's block in the decision
    panel of layout B and the lists show the row as they did before the price basis was settled."""
    plain = FlagRow(item_id="RI1", field="price", line="1", po_value="4.50", doc_value="4.80", po_source="p1 r8: " + PO_ROW.text,
                    doc_source="p1 r11: " + ON_LINE.source.text, thumbnail=None, reason="price above threshold")
    stated = plain.model_copy(update={"bases": [entry(ON_LINE, po_basis="1")]})
    assert basis_text(stated, "nl", place=True) == [] == basis_text(stated, "en", place=False)
    for language in ("nl", "en"):
        assert _describe(stated, language) == _describe(plain, language) and page_rows([stated], language) == page_rows([plain], language)
        assert _point_html(stated, language, 1) == _point_html(plain, language, 1) and "ia-point-basis" not in _point_html(stated, language, 1)


def test_the_line_is_named_only_in_a_row_of_several_lines():
    """A row of several document lines (the parts of a split line) names the line of each sentence, as the lists name a line, and a
    row of one line does not; the decision row escapes the line's id for Markdown, and the point's block in the decision panel of
    layout B, which escapes its text as HTML, has it as it is."""
    row = price_row(entry(ON_LINE, po_basis="100", line_id="1"), entry(ASSUMED, po_basis="1", line_id="2_a"))
    assert basis_text(row, "nl", place=False) == ["Regel 2_a: Prijseenheid aangenomen: per 1; de assistent vond er geen op de regel, in de kolomtitel of in het regelbedrag"]
    assert basis_text(row, "en", place=True) == ["Line 2\\_a: Price basis assumed: per 1; the assistant found none on the line, in the column title or in the line amount"]
    assert basis_text(price_row(entry(ASSUMED, po_basis="1", line_id="2_a")), "nl", place=True) == [SAID["nl"]["assumed"]]
    assert basis_text(row, "en", place=True, markdown=False) == [
        "Line 2_a: Price basis assumed: per 1; the assistant found none on the line, in the column title or in the line amount"]
    assert ('<p class="ia-point-basis">Line 2_a: Price basis assumed: per 1; the assistant found none on the line, in the column title '
            'or in the line amount</p>') in _point_html(row, "en", 1)


def test_the_block_of_a_point_escapes_the_line_of_its_basis():
    """The point's block in the decision panel of layout B escapes as HTML the sentence of the basis and the line it was read on,
    in both languages, and says the line once, as plain text, without the escapes of Markdown."""
    title = TITLE.model_copy(update={"source": SourceRef(page=1, line=9, text="Prijs <per 100> & *korting*")})
    for language, place in (("nl", "pagina 1, regel 9"), ("en", "page 1, line 9")):
        block = _point_html(price_row(entry(title)), language, 2)
        assert f'<p class="ia-point-basis">{SAID[language]["title"]} ({place}): Prijs &lt;per 100&gt; &amp; *korting*</p>' in block
        assert "<per 100>" not in block and "\\*" not in block


def test_the_column_reden_says_it_after_the_reason():
    """The column Reden of the lists says the sentences after the reason, without the place, which the column Bron leverancier
    gives; a match, which has no reason, says the sentence alone."""
    doubt = price_row(entry(DOUBT_AMOUNT), reason="price basis in doubt")
    assert page_rows([doubt], "nl") == [["RI1", "Prijs", "1", "", "", "Prijseenheid in twijfel · " + SAID["nl"]["doubt_amount"], "", ""]]
    assert page_rows([doubt], "en")[0][5] == "Price basis in doubt · " + SAID["en"]["doubt_amount"]
    match = FlagRow(item_id="M1", field="price", line="2", po_value="4.50", doc_value="4.50", po_source="", doc_source="", thumbnail=None,
                    bases=[entry(ASSUMED, po_basis="1", line_id="2")])
    assert page_rows([match], "nl") == [["M1", "Prijs", "2", "4,50", "4,50", SAID["nl"]["assumed"], "", ""]]
    split = price_row(entry(TITLE, po_basis="1"), entry(AMOUNT, po_basis="1", line_id="2"), reason="price above threshold")
    assert page_rows([split], "en")[0][5] == (
        "Price difference above the threshold · Line 1: Price basis per 100, converted to per 1 as on the purchase order, read in a column "
        "title or the text of the document · Line 2: Price basis per 100, converted to per 1 as on the purchase order, worked out from the "
        "line amount")


def test_a_price_row_takes_the_bases_of_its_document_lines_from_step_02(tmp_path):
    """The view gives a price row the basis of each document line of its finding, as step 02 holds the lines (a line id that stands
    twice: the last, as the comparison takes it), when one of them came from elsewhere than its line or is in doubt: a difference
    and a match with the basis of their PO line (a PO line that states none counts as per one), an uncompared item without one, and
    a second item on one finding as its first. A row whose basis stood on its line, and a row of another field, carry none."""
    lines = [DocLine(line_id="1", price_basis=ON_LINE), DocLine(line_id="2", price_basis=ASSUMED), DocLine(line_id="3", price_basis=DOUBT_AMOUNT),
             DocLine(line_id="4", price_basis=ON_LINE), DocLine(line_id="1", price_basis=TITLE)]
    findings = Findings(version=None, flags=[FLAG], matches=[Match(field="price", po_line_ids=["2"], doc_line_ids=["2"], value="210.00"),
                                                              Match(field="price", po_line_ids=["4"], doc_line_ids=["4"], value="650.00"),
                                                              Match(field="quantity", po_line_ids=["2"], doc_line_ids=["2"], value="300")],
                        uncompared=[DOUBTED])
    items = [ReviewItem(item_id="RI1", finding_id="F1", reason="price above threshold", field="price", po_value=FLAG.po_value,
                        doc_value=FLAG.doc_value),
             ReviewItem(item_id="RI2", finding_id="U1", reason="price basis in doubt", field="price", po_value=None, doc_value=None),
             ReviewItem(item_id="RI3", finding_id="F1", reason="new supplier", field="price", po_value=FLAG.po_value, doc_value=FLAG.doc_value)]
    view = load_case_view(made_case(tmp_path / "cases", lines, findings, items, {"2": "100", "4": "100"}))
    assert [(row.item_id, row.bases) for row in view.flags] == [("RI1", [entry(TITLE, po_basis="1")]), ("RI3", [entry(TITLE, po_basis="1")])]
    assert [(row.item_id, row.bases) for row in view.matches] == [("M1", [entry(ASSUMED, po_basis="100", line_id="2")]), ("M2", []), ("M3", [])]
    assert [(row.item_id, row.bases) for row in view.uncompared] == [("RI2", [entry(DOUBT_AMOUNT, line_id="3")])]
    assert [row[5] for row in page_rows(view.flags + view.matches + view.uncompared, "nl")] == [
        "Prijsverschil boven de drempel · Prijseenheid per 100, omgerekend naar per 1 zoals de inkooporder, gelezen in een kolomtitel of de "
        "tekst van het document",
        "Nieuwe leverancier · Prijseenheid per 100, omgerekend naar per 1 zoals de inkooporder, gelezen in een kolomtitel of de tekst van "
        "het document",
        "Prijseenheid aangenomen: per 1, omgerekend naar per 100 zoals de inkooporder; de assistent vond er geen op de regel, in de kolomtitel of in het regelbedrag", "", "",
        "Prijseenheid in twijfel · " + SAID["nl"]["doubt_amount"]]


def test_a_step_02_that_cannot_be_read_gives_no_bases(tmp_path):
    """The bases are read from step 02 once per view, and a step that is not there or cannot be read as a document gives none, as the
    values entered in Exact of a step that cannot be read: the rows then say nothing of a basis, and the case shows as before."""
    case = made_case(tmp_path / "cases", [DocLine(line_id="1", price_basis=TITLE)], Findings(version=None, flags=[FLAG], matches=[], uncompared=[]),
                     [ReviewItem(item_id="RI1", finding_id="F1", reason="price above threshold", field="price", po_value=FLAG.po_value,
                                 doc_value=FLAG.doc_value)], {})
    assert _bases(case) == {"1": TITLE} and load_case_view(case).flags[0].bases == [entry(TITLE, po_basis="1")]
    step = case.root / "steps" / "02_read_document.json"
    for broken in ("", "{", "[]", "null", '{"kind": "confirmation", "lines": 3}', '{"kind": "confirmation", "lines": [{"price_basis": {}}]}',
                   '{"kind": "confirmation", "lines": [{"line_id": "1", "price_basis": {"value": "100", "origin": "guessed"}}]}'):
        step.write_text(broken, encoding="utf-8")
        assert _bases(case) == {} and load_case_view(case).flags[0].bases == [], broken
    step.write_bytes(b"\xff\xfe{")
    assert _bases(case) == {}
    step.unlink()
    assert _bases(case) == {} and load_case_view(case).flags[0].bases == []


def test_a_decision_row_says_where_the_basis_came_from(tmp_path, madeup_out):
    """The decision rows of the review tab, rendered by the page as test_review.py renders them: in the point's block of the decision
    panel of layout B (_point_html, read back by said of test_review.py as a decision row said it before round 2 of the redesign)
    the sentence of the basis stands under the choice (_point_notes), a paragraph of its own (ia-point-basis), with the line it was
    read on as plain text escaped as HTML, and so for the doubt's row, which has no values. The two points of the case have room for
    the lines the values were read on, under each value. Merged truth of round 2 and P29: the block is HTML, no longer the Markdown of
    _describe."""
    d = deps(tmp_path, madeup_out)
    findings = Findings(version=None, flags=[FLAG], matches=[], uncompared=[DOUBTED])
    items = [ReviewItem(item_id="RI1", finding_id="F1", reason="price above threshold", field="price", po_value=FLAG.po_value,
                        doc_value=FLAG.doc_value),
             ReviewItem(item_id="RI2", finding_id="U1", reason="price basis in doubt", field="price", po_value=None, doc_value=None)]
    case = made_case(d.settings.cases_root, [DocLine(line_id="1", price_basis=TITLE), DocLine(line_id="3", price_basis=DOUBT_AMOUNT)],
                     findings, items, {})
    page = build_app(d)
    rows = decision_rows(page, shown_state(page, case))
    assert said(rows["RI1"].text) == (
        f"**Prijs, regel 1**\n\nPrijsverschil boven de drempel · Order 4,50 [{PO_ROW.text} (pagina 1, regel 8)] → Leverancier 4,80 "
        f"[{PRICE_ROW.text} (pagina 1, regel 10)]\n\n"
        "Prijseenheid per 100, omgerekend naar per 1 zoals de inkooporder, gelezen in een kolomtitel of de tekst van het document"
        f"{TITLE_PLACE['nl']}\n\n0,30 hoger per st (6,7 %)")
    assert said(rows["RI2"].text) == f"**Prijs, regel 3**\n\nPrijseenheid in twijfel\n\n{SAID['nl']['doubt_amount']}{WORDS_PLACE['nl']}"
    assert "ia-point-basis" not in rows["RI1"].what.value and rows["RI1"].notes.elem_classes == ["case-notes"]
    english = decision_rows(page, shown_state(page, case, "en"), "en")
    assert said(english["RI2"].text) == f"**Price, line 3**\n\nPrice basis in doubt\n\n{SAID['en']['doubt_amount']}{WORDS_PLACE['en']}"


def test_the_manual_says_where_a_basis_came_from_and_what_a_doubt_asks():
    """MANUAL 2.4 holds the reason of the doubt with its two labels, and no longer explains "unknown price basis" as two bases that the
    aid cannot tell apart, which the comparison converts; 2.2 quotes each sentence of a basis, the clause of the conversion and the
    label of the doubt word for word and names the step file that keeps the basis of a case that closed by itself; it says outright
    that a basis on its own line gets no sentence and no origin in the record (P29 fix wave, C3), and it gives the doubt as another
    basis that the line amount or the column title gives than the one read for the line, not as two bases of the confirmation, which
    would take in two titles that disagree over a line without a basis (P3). The title puts in doubt only a basis read in a title or
    in words, or one that the line amount settled, never one stated on the line, which is checked against its amount only; the page
    says where a basis came from only where the aid took it from a title or words, from the amount, or assumed it; the decision row
    cites the line where the reading placed the basis, and "de lezing" is what the aid read for the line (P29 fix wave 2, RP1, RP2,
    RP4). The Dutch guide quotes the assumed basis and the doubt; 3.15 names the version of the reading prompt."""
    manual, nl = manual_sections(), STRINGS["nl"]
    assert "A price whose basis stands on its own line gets no sentence" in manual["2.2"] and "keeps no origin" in manual["2.2"]
    assert "When the confirmation gives a line two bases" not in manual["2.2"]
    assert "When the line's own amount or the title of the price column gives another basis than the one read" not in manual["2.2"]
    for words in ("When the line's own amount gives another basis than the one read for the line, or the title of the price column, as "
                  "the aid reads it, gives another basis than one read in a title or in words, or than one that the line amount settled",
                  "A basis stated on the line is checked against its line amount only",
                  "Where the aid took a line's basis from a title or words, from the line amount, or assumed it, the page says so",
                  "by the line where the reading placed the basis, unless the line amount settled the basis",
                  "the reader's answer, or the aid's own reading of the column title"):
        assert words in manual["2.2"], words
    assert "did not stand on the line, the page says so" not in manual["2.2"] and "the stated basis was read" not in manual["2.2"]
    for number, old, new in (("1", "a price for which the confirmation gives two bases goes to the buyer",
                              "as does one whose basis did not stand on its line when the title of the price column gives another"),
                             ("3.12", "whose basis the line's amount or the column title contradicts",
                              "as does one whose basis did not stand on its line when the column title gives another"),
                             ("3.15", "a line amount or a column title that gives another basis puts it in doubt",
                              "while a basis that stands on the line itself is checked against its line amount only")):
        assert old not in manual[number] and new in manual[number], number
    assert "| price basis in doubt | Prijseenheid in twijfel | Price basis in doubt |" in manual["2.4"]
    assert "One side prices per 1, the other per 100 or similar, and the aid cannot tell." not in manual["2.4"]
    quoted = (nl["basis:title"].format(basis="100", converted=""), nl["basis:amount"].format(basis="100", converted=""),
              nl["basis:assumed"].format(basis="1", converted=""), nl["basis:converted"].format(po="1"),
              nl["basis:doubt_amount"].format(other="100", basis="1"), nl["basis:doubt_title"].format(other="100", basis="1"),
              nl["reason:price basis in doubt"])
    assert "**The price basis.**" in manual["2.2"] and "`steps/02_read_document.json`" in manual["2.2"]
    for words in quoted:
        assert f'"{words}"' in manual["2.2"], words
    for words in (nl["basis:assumed"].format(basis="1", converted=""), nl["reason:price basis in doubt"]):
        assert f'"{words}"' in manual["7"], words
    assert "version 2" in manual["3.15"]


LIMITS = ("first order line of the first page", "table on a later page", "second line of the titles",
          "A row above the column titles never is", "in words",
          "unless its words stand over the price column in a row right under the column titles", "names a unit price",
          "also when a row right above the column titles states another basis", "as the reading gives it", "per 10 or per 50",
          "equal to the line's quantity", "when nothing else states its basis", "net price column", '"E-Preis"', '"Preiseinheit"',
          "two titles", "unreadable without giving its text", "carried from another line", "may close by itself")


def test_the_manual_names_the_known_limits_of_the_price_basis():
    """MANUAL 2.2 lists, after the paragraph on the price basis, where the aid can still settle it wrongly, in the order of the
    practice set's README: where the aid reads a column title itself; a row between the titles and the first order line, read as a
    second line of the titles; a basis only in words, read by the aid only where its words stand over the price column in such a
    row; a title that names a unit price, which gives per 1 also under a basis stated right above the titles; the title of the unit
    column taken for the price column's where that column does not print the quantity or unit as the reading gives it; a price per
    10 or per 50 that states none; a basis equal to the quantity, assumed per 1 when nothing else states one; a net price column left
    out; a title it cannot read; two titles that disagree over a line without a basis, a basis marked unreadable without its text and
    a basis the reading gives where it is not printed, which come to the buyer by the label of their reason with no sentence on the
    basis; and a silent price per 100 or 1000 that matches the order's price per piece (P29 fix wave: S1, S4, P3; fix wave 2: RS1,
    RS3, RP2, RP3)."""
    section, nl, en = manual_sections()["2.2"], STRINGS["nl"], STRINGS["en"]
    limits = section[section.index("**Known limits of the price basis.**"):section.index("**The four decisions.**")]
    assert section.index("**The price basis.**") < section.index("**Known limits of the price basis.**")
    assert limits.count("\n- ") == 11 and all(words in limits for words in LIMITS), limits
    assert "unless it stands in a row right under the column titles" not in limits and "such a line is assumed per 1." not in limits
    unreadable = "unreadable or unverified source"
    assert f'"{nl["reason:" + unreadable]}" ({en["reason:" + unreadable]})' in limits


def test_the_manual_counts_a_line_without_a_basis_as_per_one_only_for_a_confirmation():
    """MANUAL 3.17 no longer says that a line without a basis counts as per one in every comparison: the order's lines without a basis
    are per one in the comparison of a confirmation, and a cart is compared with the order as it stands (P29 fix wave, P5)."""
    section = manual_sections()["3.17"]
    assert "in the comparison a line without a basis counts as per one either way" not in section
    assert "in the comparison of a confirmation an order line without a basis counts as per one either way" in section


# --- the price basis in layout B outside the block of a single point (the checks of the merge of P29 into round 2) ---

UNPAIRED_PRICE = Uncompared(field="price", po_line_ids=["1"], doc_line_ids=["1"], reason="match uncertain")
UNPAIRED_QUANTITY = Uncompared(field="quantity", po_line_ids=["1"], doc_line_ids=["1"], reason="match uncertain")
ELSEWHERE = {"nl": ("1 prijs buiten de punten hierboven is vergeleken met een prijseenheid die niet op de regel stond (uit een kolomtitel "
                    "of de tekst, uit het regelbedrag of aangenomen per 1). Onder \"Vergelijking\" staat welke en hoe.",
                    "2 prijzen buiten de punten hierboven zijn vergeleken met een prijseenheid die niet op hun regel stond (uit een "
                    "kolomtitel of de tekst, uit het regelbedrag of aangenomen per 1). Onder \"Vergelijking\" staat welke en hoe."),
             "en": ("1 price outside the points above was compared under a price basis that was not on its line (from a column title or "
                    "the text, from the line amount, or assumed per 1). Under \"Comparison\" you see which and how.",
                    "2 prices outside the points above were compared under a price basis that was not on their line (from a column title "
                    "or the text, from the line amount, or assumed per 1). Under \"Comparison\" you see which and how.")}


def test_the_block_of_a_line_that_could_not_be_paired_says_the_basis_of_its_price():
    """The block of a line that could not be paired (P25, _group_html) says what the price item of its line says of its basis, as the
    block of a single point does: a paragraph of its own (ia-point-basis) after the sentence of the cause and before the candidate
    lines, with the line it was read on as plain text, escaped as HTML, in both languages. Without the rows of the group the block is
    as it was, and a basis stated on the line says nothing."""
    group = PointGroup(1, ("RI1", "RI2"), 1, "missing")
    title = TITLE.model_copy(update={"source": SourceRef(page=1, line=9, text="Preis <je 100> & Stück")})
    candidates = {"RI1": ([DocLine(line_id="1", description=DocValue(value="Klem", text="Klem"))],
                          [DocLine(line_id="1", description=DocValue(value="Klemme", text="Klemme"))])}
    rows = [price_row(entry(title)).model_copy(update={"item_id": "RI1", "reason": "match uncertain"}),
            FlagRow(item_id="RI2", field="quantity", line="1", po_value="", doc_value="", po_source="", doc_source="", thumbnail=None,
                    reason="match uncertain")]
    for language, place in (("nl", "pagina 1, regel 9"), ("en", "page 1, line 9")):
        block = _group_html(group, candidates, language, rows)
        sentence = f'<p class="ia-point-basis">{SAID[language]["title"]} ({place}): Preis &lt;je 100&gt; &amp; Stück</p>'
        assert block.count('class="ia-point-basis"') == 1 and sentence in block, block
        assert block.index('<p class="ia-point-reason">') < block.index(sentence) < block.index('<dl class="ia-p25-lines">')
        assert "<je 100>" not in block
        assert _group_html(group, candidates, language) == _group_html(group, candidates, language, []) == block.replace(sentence, "")
        stated = [rows[0].model_copy(update={"bases": [entry(ON_LINE)]}), rows[1]]
        assert _group_html(group, candidates, language, stated) == block.replace(sentence, "")


def test_the_page_draws_the_basis_in_the_block_of_a_line_that_could_not_be_paired(tmp_path, madeup_out):
    """On the page the block of a line that could not be paired gets the rows of its items, so that the price basis read in a column
    title stands in it, in both languages, and the block keeps its one radio of three short words."""
    d = deps(tmp_path, madeup_out)
    findings = Findings(version=None, flags=[], matches=[], uncompared=[UNPAIRED_PRICE, UNPAIRED_QUANTITY])
    items = [ReviewItem(item_id="RI1", finding_id="U1", reason="match uncertain", field="price", po_value=None, doc_value=None),
             ReviewItem(item_id="RI2", finding_id="U2", reason="match uncertain", field="quantity", po_value=None, doc_value=None)]
    case = made_case(d.settings.cases_root, [DocLine(line_id="1", price_basis=TITLE)], findings, items, {})
    page = build_app(d)
    for language in ("nl", "en"):
        [block] = blocks(page, shown_state(page, case, language), language)
        assert f'<p class="ia-point-basis">{SAID[language]["title"]}{TITLE_PLACE[language]}</p>' in block.what.value
        assert [value for _, value in block.radio.choices] == ["keep", "ask", "unresolved"]


def test_the_panel_counts_the_prices_compared_under_a_basis_from_elsewhere():
    """A price compared under a basis that was not on its line (read in a title or words, worked out from the line amount, or
    assumed per 1) and that has no point in the decision panel, a match above all, is said only in the column Reden of the closed
    fold "Vergelijking"; the panel counts them under its points, in both languages, one and many, as plain text escaped as HTML. A
    row with a point in the panel, an uncompared row, a basis in doubt, a basis on its line and a row of another field are not
    counted, and with none left the panel says nothing."""
    assumed = FlagRow(item_id="M1", field="price", line="2", po_value="4.50", doc_value="4.50", po_source="", doc_source="",
                      thumbnail=None, bases=[entry(ASSUMED, po_basis="1", line_id="2")])
    amount = assumed.model_copy(update={"item_id": "M2", "line": "3", "bases": [entry(AMOUNT, po_basis="1", line_id="3")]})
    stated = assumed.model_copy(update={"item_id": "M3", "bases": [entry(ON_LINE, po_basis="1", line_id="2")]})
    quantity = assumed.model_copy(update={"item_id": "M4", "field": "quantity", "bases": []})
    shown = price_row(entry(TITLE, po_basis="1"), reason="price above threshold")
    unpaired = price_row(entry(TITLE)).model_copy(update={"item_id": "U9", "reason": "match uncertain"})
    flagged = shown.model_copy(update={"item_id": "F7"})                 # a difference without a review item: no point
    doubt = price_row(entry(DOUBT_AMOUNT)).model_copy(update={"item_id": "F8", "reason": "price basis in doubt"})
    lists = {"flags": [shown, doubt], "uncompared": [unpaired], "matches": [assumed, stated, quantity]}
    for language in ("nl", "en"):
        one, many = ELSEWHERE[language]
        assert basis_note(lists, {"RI1"}, language) == f'<p class="ia-basis-note">{one}</p>'.replace('"Vergelijking"', "&quot;Vergelijking&quot;").replace('"Comparison"', "&quot;Comparison&quot;")
        assert basis_note({**lists, "matches": [assumed, amount], "flags": [shown]}, {"RI1"}, language) == (
            f'<p class="ia-basis-note">{many}</p>'.replace('"Vergelijking"', "&quot;Vergelijking&quot;").replace('"Comparison"', "&quot;Comparison&quot;"))
        assert basis_note({**lists, "flags": [flagged]}, {"RI1"}, language).startswith('<p class="ia-basis-note">2 ')
        assert basis_note({"flags": [shown, doubt], "uncompared": [unpaired], "matches": [stated, quantity]}, {"RI1"}, language) == ""


def rendered(page, state: dict, language: str = "nl") -> list:
    """The children that the decision panel's render (decision_rows) gives for the case of `state` in the language, in their order, without the box
    of the messages that closing the case would send (review-outgoing, test_plain_messages.py), which stands under the points of every case."""
    from gradio.context import LocalContext
    [renderable] = page.default_config.renderables
    token = LocalContext.blocks_config.set(page.default_config)
    try:
        renderable.apply(state, language)
    finally:
        LocalContext.blocks_config.reset(token)
    children = page.default_config.blocks[renderable.container_id].children
    return [child for child in children if "case-of" not in (child.elem_classes or [])        # without the name of the case, out of sight
            and child.elem_id != "review-outgoing"]


def drawn_points(children) -> list:
    """The drawn blocks of the decision panel but the block of the messages that closing sends, with its presses and its fields, which
    follows them on every case."""
    message = ("review-outgoing", "review-own-edit", "review-ai-write", "review-ai-standard", "review-own")
    return [child for child in children if getattr(child, "elem_id", None) not in message and type(child).__name__ != "State"]


def test_the_page_draws_the_count_of_the_prices_under_a_basis_from_elsewhere(tmp_path, madeup_out):
    """On the page the count stands in the decision panel after the block of the last point, in the language of the page; a case
    whose prices all stood on their line has none."""
    d = deps(tmp_path, madeup_out)
    findings = Findings(version=None, flags=[FLAG], matches=[Match(field="price", po_line_ids=["2"], doc_line_ids=["2"], value="210.00")],
                        uncompared=[])
    items = [ReviewItem(item_id="RI1", finding_id="F1", reason="price above threshold", field="price", po_value=FLAG.po_value,
                        doc_value=FLAG.doc_value)]
    case = made_case(d.settings.cases_root, [DocLine(line_id="1", price_basis=TITLE), DocLine(line_id="2", price_basis=ASSUMED)],
                     findings, items, {})
    page = build_app(d)
    for language in ("nl", "en"):
        children = drawn_points(rendered(page, shown_state(page, case, language), language))
        assert [type(child).__name__ for child in children] == ["Row", "HTML"]
        assert "decision-row" in children[0].elem_classes and "ia-basis-note" in children[1].elem_classes
        assert unescape(re.sub(r"<[^>]+>", "", children[1].value)) == ELSEWHERE[language][0]
        assert list(decision_rows(page, shown_state(page, case, language), language)) == ["RI1"]
    case.write_step(2, "read_document", Document(kind="confirmation", lines=[DocLine(line_id="1", price_basis=TITLE),
                                                                            DocLine(line_id="2", price_basis=ON_LINE)], reader="parser:made-up"))
    assert [type(child).__name__ for child in drawn_points(rendered(page, shown_state(page, case)))] == ["Row"]


def test_a_price_whose_basis_is_in_doubt_marks_its_line_on_the_document(tmp_path, monkeypatch):
    """A price item whose basis is in doubt (K01) is not compared and has no values, so the documents marked none of its lines; the
    view now marks the line of the confirmation it names, by its unit price as step 02 read it, so that the buyer finds the line the
    block's head and its sentence of the basis name."""
    import aid.review.app as app
    asked = []
    monkeypatch.setattr(app, "_marks", lambda path, pages, read, ocr=None: asked.append(list(read)) or [])
    price = DocValue(value="4.80", text="480,00", source=PRICE_ROW)
    findings = Findings(version=None, flags=[], matches=[], uncompared=[DOUBTED])
    items = [ReviewItem(item_id="RI2", finding_id="U1", reason="price basis in doubt", field="price", po_value=None, doc_value=None)]
    case = made_case(tmp_path / "cases", [DocLine(line_id="3", price_basis=DOUBT_AMOUNT, unit_price=price)], findings, items, {})
    load_case_view(case)
    assert ("RI2", price) in asked[0]
