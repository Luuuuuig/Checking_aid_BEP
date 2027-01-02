"""Tests of one case on the tab "Beoordelen" as the page draws it: the comparison of its order with the supplier's document as one
table, the line that says what the chosen word of a point does, the line that says what "Zaak afsluiten" does now, and what the page
says after a close (aid/review/case_view.py), with the handlers that draw them and the style rules of aid/review/view_case.py."""
import inspect
import json
import re
import shutil
import subprocess
from html import escape, unescape

import gradio
import pytest

from aid.pipeline import LOOKS, ReviewItem
from aid.review import ai_message, case_view, look, page as page_module, price_review
from aid.review.app import FlagRow, LineBasis, build_app, close_case, decide, load_case_view
from aid.review.close import _records, standing_decisions
from aid.review.i18n import STRINGS
from aid.review.layout import LAYOUT_CSS
from aid.review.page import basis_text
from aid.review.pairs import side_text
from aid.review.row_notes import ScanNote
from aid.review.size_facts import day_words
from aid.review.view_case import CSS, JS
from aid.schema import DocValue, SourceRef
from aid.tests.conftest import deps, one_question_each
from aid.tests.css_rules import blocks, rule, selectors
from aid.tests.test_p25_review import unsure_case
from aid.tests.test_point_help import address_case, decision_blocks
from aid.tests.test_review import (LATER, bound, called, cart_case, decision_rows, handler_of, left_to_the_buyer, mailing, pressed_close, run,
                                   sending_page, shown_state)

LANGUAGES = ("nl", "en")


def words(html: str, language: str = "nl") -> str:
    """The text of drawn HTML as the page shows it in a language: the style rules of .ia-both hide the spans of the other one, in which each
    part that may not break has a span of its own."""
    html = re.sub(r'<span class="is-short">([^<]*)</span>', r"\1", html)
    html = re.sub(r'<span lang="(\w+)">(.*?)</span>', lambda one: one[2] if one[1] == language else "", html, flags=re.S)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<svg.*?</svg>|<wbr>", "", html, flags=re.S))).split())


def seen(html: str, language: str = "nl") -> str:
    """The words of drawn HTML that the eye reads: without the whole sentence that stands for a screen reader (case_view.told)."""
    return words(re.sub(r'<span class="ia-sr">[^<]*</span>', "", html), language)


def heard(html: str, language: str = "nl") -> str:
    """The words of drawn HTML that a screen reader says: without the few words that stand for the eye (case_view.told)."""
    return words(re.sub(r'<span aria-hidden="true">[^<]*</span>', "", html), language)


def rows_in(html: str, language: str = "nl") -> list[list[str]]:
    """The rows of the table in drawn HTML, each the text of its cells."""
    [body] = re.findall(r"<tbody>(.*?)</tbody>", html, flags=re.S)
    return [[words(cell, language) for cell in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, flags=re.S)]
            for row in re.findall(r"<tr>(.*?)</tr>", body, flags=re.S)]


def folded(html: str, language: str = "nl") -> list[str]:
    """The text of each entry behind "Hoe waarden zijn gevonden": a value, with what is said of it."""
    [fold] = re.findall(r'<details class="case-found">(.*?)</details>', html, flags=re.S) or [""]
    return [words(one, language) for one in re.findall(r"<div>(.*?)</div>", fold, flags=re.S)]


def current_of(c, d) -> dict:
    """The state the page keeps for the case on screen, as far as the comparison is drawn from it (show of aid/review/page.py)."""
    view = load_case_view(c, d.store)
    return {"case_id": c.case_id, "kind": c.kind, "compared": view.compared, "unpaired": view.unpaired, "pairs": view.pairs,
            "lists": {"flags": view.flags, "matches": view.matches, "uncompared": view.uncompared}}


def compared(c, d, **more) -> str:
    return case_view.comparison_html(case_view.comparison_of(c, current_of(c, d)), **more)


# --- the comparison as one table ---

def test_the_comparison_has_a_row_per_order_line_and_the_number_of_the_point_at_a_value_that_differs(tmp_path, madeup_out):
    """Design section 7.3: one row per order line with article, price, quantity, unit and date; a value that differs shows both values
    with the number of its point, a value that is the same shows once; the incoterm has a row of its own; and the head counts both."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    html = compared(c, d)
    assert words(re.search(r"<header>(.*?)</header>", html, re.S)[1]) == "Vergelijking 8 waarden gelijk, 1 punt"
    assert words(re.search(r"<thead>(.*?)</thead>", html, re.S)[1]) == "Regel Artikel Prijs Aantal Eenheid Leverdatum"
    assert rows_in(html) == [["1", "KM-0701 Klephuis DN25", "1 12,50 14,00", "3", "st", "16-11-2026"],
                             ["2", "KM-0702 Kogelkraan DN50", "55,00", "100", "st", "16-11-2026"],
                             ["", "Incoterm", "FCA Rotterdam"]]
    assert html.count('class="is-off"') == 1 and html.count('class="case-no"') == 1


def test_the_comparison_stands_in_both_languages_at_once(tmp_path, madeup_out):
    """Both languages stand in the page, so that a switch of the language asks the server for nothing: the words, and a number with
    the decimal mark of each."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    html = compared(c, d)
    assert rows_in(html, "en")[0] == ["1", "KM-0701 Klephuis DN25", "1 12.50 14.00", "3", "pc", "16-11-2026"]
    assert words(re.search(r"<header>(.*?)</header>", html, re.S)[1], "en") == "Comparison 8 values the same, 1 point"
    assert "ia-both" in re.match(r'<section class="([^"]+)"', html)[1].split()


def test_what_a_point_says_does_not_stand_under_the_table_too(tmp_path, madeup_out):
    """The reason of a point and the lines it was read on, with their place, stand in the point beside the table, and so not under it, on a
    confirmation and on a cart: the buyer read each of them twice. Once the case is closed no point stands beside the table, and the fold
    "Hoe waarden zijn gevonden" holds them."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    html = compared(c, d)
    assert html.rstrip().endswith("</tbody></table></div></section>") and folded(html) == []
    assert "Prijsverschil" not in html and "Klephuis DN25 3 st" not in html
    [ended] = folded(compared(c, d, ended=True))
    assert re.fullmatch(r"Prijs, regel 1 Prijsverschil boven de drempel Order: 1 KM-0701 Klephuis DN25 .* \(pagina 1, regel 8\) "
                        r"Leverancier: 1 KM-0701 Ventilgehäuse DN25 .* \(pagina 1, regel 8\)", ended), ended
    assert folded(compared(c, d, ended=True), "en")[0].startswith("Price, line 1 Price difference above the threshold Order: 1 KM-0701")
    cart = compared(cart_case(d, madeup_out, "CART02.png", "250202"), d)
    assert folded(cart) == [] and "case-read" not in cart + CSS


def test_a_value_that_differs_without_a_point_has_no_number_and_its_reason_in_the_fold(tmp_path, madeup_out):
    """MU12: the unit differs and carries no point, so nothing at the right names it: its reason and its two lines stand behind "Hoe waarden
    zijn gevonden". MU17 and MU11 have such a value too: a line the supplier leaves out, and a quantity rounded up to a pack."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU12", "250112")
    html = compared(c, d)
    assert rows_in(html)[0] == ["1", "KM-1201 Hydraulische slang 10 mm", "1 4,80 per m 4,80 per st", "2 50 m 50 st", "m st", "16-11-2026"]
    [unit] = folded(html)
    assert unit.startswith("Eenheid, regel 1 Verschil Order: 1 KM-1201 Hydraulische slang 10 mm 50 m 4,80") and unit.count("(pagina 1, regel 8)") == 2
    assert [one.split(" Order:")[0] for one in folded(compared(c, d, ended=True))[1:]] == [          # after a close the cause that its points said
        f"{name}, regel 1 De eenheid verschilt: m op de order, st bij de leverancier." for name in ("Prijs", "Aantal")]
    missing, _ = run(d, madeup_out, "MU17", "250117", now=LATER)
    assert folded(compared(missing, d)) == ["Regel aanwezig, regel 3 Regel ontbreekt Order: 3 KM-1703 Afdichtingsset pomp 2 st 48,20 1 16-11-2026 (pagina 1, regel 10)"]


@pytest.mark.parametrize(("case", "number", "cells"), [
    ("MU06", "250106", ["1 64,00 geen prijs per stuk", "2 38,75 geen prijs per stuk", "3 6,20 geen prijs per stuk"]),
    ("MU12", "250112", ["1 4,80 per m 4,80 per st", "2 50 m 50 st"]),
    ("MU13", "250113", ["1 3,20 per st 3,20", "2 25 st 25"]),
    ("MU19", "250119", ["1 24,00 en 7,50 31,50", "2 4 en 4 st 4 st", "3 st st", "4 16-11-2026 16-11-2026"])])
def test_a_value_that_could_not_be_compared_shows_what_both_documents_say(tmp_path, madeup_out, case, number, cells):
    """The cell of such a value held the reason only, or no more than its number. It shows the same pair as its point, order first."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, case, number)
    html = compared(c, d)
    found = [words(cell) for cell in re.findall(r'<td class="is-off"[^>]*>(.*?)</td>', html, flags=re.S) if 'class="case-no"' in cell]
    assert found == cells
    assert html.count('</b><div><span class="case-pair is-long">') == len(cells)       # the order's over the supplier's, in each cell alike
    view = load_case_view(c, d.store)
    assert [f"{n} {side_text(pair, pair.order, 'nl')} {side_text(pair, pair.supplier, 'nl')}" for n, pair in
            enumerate((view.pairs[row.item_id] for row in view.uncompared), 1)] == cells


def test_a_short_value_is_kept_on_one_line_and_a_long_one_may_break(tmp_path, madeup_out):
    """A date would break at its strokes in a narrow column. A pair may break before its arrow only, which stays with what the supplier
    says; and a week, of which the page shows the first and the last day, may break between those two only."""
    d = deps(tmp_path, madeup_out)
    price, _ = run(d, madeup_out, "MU07", "250107")
    html = compared(price, d)
    assert '<div class="is-short">16-11-2026</div>' in html
    assert re.search(r'<span class="case-pair"><span class="is-short">.*?</span><wbr><span class="is-short"><svg .*?</svg><strong>.*?</strong></span></span>', html)
    date, _ = run(d, madeup_out, "MU15", "250115")
    [pair] = re.findall(r'<span class="case-pair[^"]*">.*?</strong></span>', compared(date, d).split("</table>")[0])
    assert pair.startswith('<span class="case-pair is-long"><span class="is-short">16-11-2026</span><wbr><span class="is-long"><svg ')
    assert '<span class="is-short">30-11-2026</span>/<wbr><span class="is-short">04-12-2026</span></strong>' in pair, pair


def test_order_lines_that_the_supplier_merged_are_one_row(tmp_path, madeup_out):
    """MU19: "1, 2" with both articles, said to be merged once, under them, and not again in its four cells, which hold their values, each
    with the order's over the supplier's, so that the row reads in two lines."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU19", "250119")
    html = compared(c, d)
    rows = rows_in(html)
    assert html.count('<span class="case-pair is-long">') == html.count('<span class="case-pair') == 4
    assert rows[0] == ["1, 2", "KM-1901, KM-1902 Klephuis DN25 / Afdichtingsset DN25 samengevoegd", "1 24,00 en 7,50 31,50", "2 4 en 4 st 4 st",
                       "3 st st", "4 16-11-2026 16-11-2026"]
    assert rows[1][:3] == ["3", "KM-1903 Slangklem 20-32 mm", "0,85"]


@pytest.mark.parametrize(("case", "number", "line", "article", "said"), [
    ("MU17", "250117", "3", "KM-1703", "Staat niet op het document van de leverancier"),
    ("MU18", "250118", "", "KM-1803", "Regel 3 van de leverancier staat niet op uw inkooporder")])
def test_a_line_that_one_side_lacks_says_so_across_the_row(tmp_path, madeup_out, case, number, line, article, said):
    """Design section 7.3: a line that one side does not have says so across all fields; one only the supplier has stands last."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, case, number)
    html = compared(c, d)
    [row] = [row for row in rows_in(html) if row[1].startswith(article)]
    assert (row[0], len(row)) == (line, 3) and row[2].endswith(said)
    assert '<td class="is-off" colspan="4">' in html
    if case == "MU18":
        assert rows_in(html).index(row) == 2


def test_a_line_that_could_not_be_paired_says_so_once(tmp_path, madeup_out):
    """P25: the uncertain items of one line are one point; its row says so across its fields, with the number of that point."""
    d, c = unsure_case(tmp_path, madeup_out)
    rows = rows_in(compared(c, d))
    assert rows[0][0] == "1" and rows[0][2:] == ["1 Niet gekoppeld aan een regel van de leverancier"]


def test_what_is_said_of_a_line_that_could_not_be_paired_stands_once(tmp_path, madeup_out):
    """Each item of such a line holds the notes of the line, such as an article code that text recognition read otherwise: the point says
    them while the case is open, and after a close the fold holds them once, under the heading of the point."""
    d, c = unsure_case(tmp_path, madeup_out)
    current = current_of(c, d)
    note = ScanNote(line_id="1", name="item_code", read="KM-1001", source=SourceRef(page=1, line=8, text="1 KM-1081"), why="differs", ocr="KM-1081")
    lost = [row for row in current["lists"]["uncompared"] if row.item_id in current["unpaired"]]
    assert len(lost) > 1
    for row in lost:
        row.scans = [note]
    assert not any("KM-1081" in one for one in folded(case_view.comparison_html(case_view.comparison_of(c, current))))
    html = case_view.comparison_html(case_view.comparison_of(c, current), ended=True)
    assert folded(html)[0] == ("Regel 1: niet gekoppeld Koppeling van de regels onzeker De waarde van de leverancier is gelezen uit een scan, "
                           "maar niet bevestigd door tekstherkenning (OCR). OCR: KM-1081, gelezen: KM-1001")
    assert folded(html, "en")[0].startswith("Line 1: not paired ") and folded(html, "en")[0].endswith("OCR: KM-1081, read: KM-1001")
    assert html.count("KM-1081") == 2                                                            # once in each language


def test_a_cart_is_compared_without_a_date(tmp_path, madeup_out):
    """Design section 7.4: a cart has the comparison in the place of the documents, under a title of its own, and no date."""
    d = deps(tmp_path, madeup_out)
    c = cart_case(d, madeup_out, "CART02.png", "250202")
    found = case_view.comparison_of(c, current_of(c, d))
    html = case_view.comparison_html(found)
    assert found.cart and "is-only" in re.match(r'<section class="([^"]+)"', html)[1].split()
    assert words(html).startswith("Winkelwagen naast uw bestelling 0 waarden gelijk, 1 punt Regel Artikel")
    assert "Leverdatum" not in words(re.search(r"<thead>(.*?)</thead>", html, re.S)[1])
    assert "De winkelwagen noemt geen leverdatum: die is niet vergeleken." in words(html)


def test_a_case_that_was_not_compared_has_no_table(tmp_path, madeup_out):
    """A case without findings (a failed one) has nothing to put side by side."""
    d = deps(tmp_path, madeup_out)
    c, result = run(d, madeup_out, "MU05", "250105")
    assert result.findings is None and case_view.comparison_of(c, current_of(c, d)) is None


def test_the_texts_of_the_documents_are_escaped(tmp_path, madeup_out):
    """Review Focus 4 of the plan: marks in the names of an article show as text, in the table, in its fold and in a value as printed."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    current = current_of(c, d)
    step = json.dumps(c.read_step("po_versions"))
    assert "Klephuis DN25" in step
    c.write_step(1, "po_versions", json.loads(step.replace("Klephuis DN25", "Klep <b>&</b> huis")))
    current["lists"]["flags"][0].po_source = "p1 r8: <img src=x>"
    html = case_view.comparison_html(case_view.comparison_of(c, current), ended=True)
    assert "Klep &lt;b&gt;&amp;&lt;/b&gt; huis" in html and "&lt;img src=x&gt; (" in html
    assert "<img" not in html and "Klep <b>" not in html


def test_a_line_that_the_supplier_split_keeps_one_row_and_says_so(tmp_path, madeup_out):
    """Several lines of the supplier that answer one order line: the row of the order line says that it was split."""
    d = deps(tmp_path, madeup_out)
    c, result = run(d, madeup_out, "MU07", "250107")
    matches = [match.model_copy(update={"value": "split", "doc_line_ids": ["2", "3"]}) if match.field == "line_presence" and match.po_line_ids == ["2"]
               else match for match in result.findings.matches]
    c.write_step(8, "result", result.model_copy(update={"findings": result.findings.model_copy(update={"matches": matches})}))
    assert rows_in(compared(c, d))[1] == ["2", "KM-0702 Kogelkraan DN50 gesplitst", "55,00", "100", "st", "16-11-2026"]


def test_how_values_were_found_stands_in_a_closed_fold(tmp_path, madeup_out):
    """Design section 7.3: how the other values were found stands behind "Hoe waarden zijn gevonden": here the order lines that the
    supplier confirmed together on one line. A value that differs says it at its point."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    assert "case-found" not in compared(c, d)
    c.write_step(4, "combined", {"combined": [{"line_id": "2", "item_code": "KM-0701", "quantity": "103", "unit": "pc", "parts": [
        {"line_id": "2.1", "po_line_id": "1", "quantity": "3"}, {"line_id": "2.2", "po_line_id": "2", "quantity": "100"}]}]})
    [fold] = re.findall(r'<details class="case-found">.*?</details>', compared(c, d), flags=re.S)
    assert words(fold) == "Hoe waarden zijn gevonden Regel aanwezig, regel 1, 2 regel 1 en 2 samen bevestigd op één regel"
    assert words(fold, "en").endswith("lines 1 and 2 confirmed together on one line")


def test_a_price_whose_basis_came_from_elsewhere_says_how(tmp_path, madeup_out):
    """What a row says of its price basis (basis_text) stands in the fold at the value it is about, for one that is the same; the point says
    it for one that differs, and the fold once the case is closed."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    current = current_of(c, d)
    basis = LineBasis(line_id="1", basis=DocValue(value="1", text="", origin="assumed"), po_basis="1")
    current["lists"]["flags"][0].bases = [basis]
    same = next(row for row in current["lists"]["matches"] if row.field == "price")
    same.bases = [basis.model_copy(update={"line_id": "2"})]
    found = case_view.comparison_of(c, current)
    said = {one: basis_text(same, one, place=False, markdown=False) for one in LANGUAGES}
    assert len(said["nl"]) == 1 and folded(case_view.comparison_html(found)) == [f"Prijs, regel 2 {said['nl'][0]}"]
    ended = case_view.comparison_html(found, ended=True)
    for one, name in (("nl", "Prijs, regel 1 "), ("en", "Price, line 1 ")):
        assert folded(ended, one)[0].startswith(name) and folded(ended, one)[0].endswith(said[one][0]) and len(folded(ended, one)) == 2


@pytest.mark.parametrize(("case", "number"), [("MU07", "250107"), ("MU12", "250112"), ("MU18", "250118"), ("MU19", "250119"), ("MU16", "250116")])
def test_the_state_of_a_case_that_left_the_screen_draws_the_same_comparison(tmp_path, madeup_out, case, number):
    """After a close the page draws the comparison without the pages of the documents (rows_of): the same rows as show keeps."""
    d = deps(tmp_path, madeup_out)
    c, result = run(d, madeup_out, case, number)
    now, then = current_of(c, d), case_view.rows_of(c)
    assert then == {name: now[name] for name in then}
    assert (result.findings is None) == (case == "MU16")
    assert case_view.comparison_html(case_view.comparison_of(c, then)) == case_view.comparison_html(case_view.comparison_of(c, now))


def test_a_closed_case_counts_no_point_and_a_case_not_compared_says_so(tmp_path, madeup_out):
    """After a close nothing is left to decide: the head counts what is the same only. A case that was closed without a comparison
    says that it was not compared, so that the middle of the page is not empty."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    html = compared(c, d, ended=True)
    assert words(re.search(r"<header>(.*?)</header>", html, re.S)[1]) == "Vergelijking 8 waarden gelijk"
    assert 'id="case-name-ended"' in html and 'id="case-name-now"' in compared(c, d)          # both may stand in one page
    assert words(case_view.comparison_html(None, ended=True)) == "Deze zaak is niet vergeleken."


# --- the switch between the documents and the comparison ---

def test_the_switch_is_the_one_row_choice_of_the_page(tmp_path, madeup_out):
    """Documenten / Vergelijking, drawn as the page's one-row choice (ia-seg of aid/review/layout.py) of two radio buttons, the
    documents first and chosen; it names its case, so that a case that opens starts with its documents. A cart, which has the
    comparison in the place of the documents, and a case that was not compared have none."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    html = case_view.switch_html(case_view.comparison_of(c, current_of(c, d)))
    assert words(html) == "Weergave Documenten Vergelijking" and words(html, "en") == "View Documents Comparison"
    assert re.match(r'<div class="ia-both ia-seg [^"]*" role="radiogroup" aria-labelledby="case-view-name"', html)
    assert f'data-case="{c.case_id}"' in html and '<div class="wrap"><label class="selected"><input type="radio" name="case-view" value="documents" checked>' in html
    assert re.findall(r'value="(\w+)"', html) == ["documents", "comparison"] and html.count("checked") == 1
    cart = cart_case(d, madeup_out, "CART02.png", "250202")
    assert case_view.switch_html(case_view.comparison_of(cart, current_of(cart, d))) == case_view.switch_html(None) == ""


# --- what the chosen word of a point does ---

ASKED = {"nl": "Bij afsluiten gaat er een vraag naar S07.", "en": "When you close, a question goes to S07."}


def effects(c, d, asked=ASKED) -> dict:
    current = current_of(c, d)
    return case_view.choice_effects(c, [*current["lists"]["flags"], *current["lists"]["uncompared"]], d, asked)


def test_each_choice_says_what_the_close_does_with_it(tmp_path, madeup_out):
    """What comes on the list "In Exact invoeren" for a value the close writes, that "Houden" changes and sends nothing, where the question
    goes, and that the case stays (aid/review/effects.py, and the words of the design, section 7.3, where it has none): in few words, so that
    a decided point keeps its height, with the whole sentence as their title and for a screen reader. The four stand in the page in both
    languages, and the style rules show the chosen one."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    [found] = effects(c, d).values()
    html = case_view.effects_html(found)
    lines = dict(re.findall(r'<p data-choice="(\w+)">(.*?)</p>', html, flags=re.S))
    said = {choice: seen(text) for choice, text in lines.items()}
    assert said["confirm"] == "Naar In Exact invoeren: 12,50 wordt 14,00."
    assert said["keep"] == "De order houdt 12,50. De leverancier hoort niets."
    whole = "Bij afsluiten komt op het tabblad In Exact invoeren te staan: prijs regel 1, van 12,50 naar 14,00."
    assert f'<span title="{whole}' in lines["confirm"] and f'<span class="ia-sr">{whole}' in lines["confirm"]
    assert "De inkooporder houdt 12,50;" in re.search(r'title="([^"]*)"', lines["keep"])[1]
    assert (said["ask"], said["unresolved"]) == (ASKED["nl"], "De zaak blijft ter beoordeling.") and len(said) == 4
    english = words(html, "en")
    assert "To Enter in Exact: 12.50 becomes 14.00." in seen(html, "en") and "price line 1, from 12.50 to 14.00." in english and ASKED["en"] in english and "The case stays for review." in english
    assert found.writes and html.startswith('<div class="ia-both case-effects">')
    assert "ask" not in effects(c, d, {})[next(iter(effects(c, d)))].said                     # a cart asks nothing


def test_the_tick_of_the_article_says_itself_what_it_does(tmp_path, madeup_out):
    """The tick "Ook de artikelprijs bijwerken" stands under the words of "Overnemen". Those do not say it once more, which would take a second
    line and move the tick away under the pointer; the whole sentence, for a screen reader and as their title, names it."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    [found] = effects(c, d).values()
    assert seen(found.said["confirm+article"]) == seen(found.said["confirm"]) == "Naar In Exact invoeren: 12,50 wordt 14,00."
    assert seen(found.said["confirm+article"], "en") == "To Enter in Exact: 12.50 becomes 14.00."
    assert "Ook de artikelprijs komt daar te staan." in heard(found.said["confirm+article"]) and "artikelprijs" not in heard(found.said["confirm"])


def test_take_over_says_that_nothing_is_prepared_where_the_close_writes_nothing(tmp_path, madeup_out):
    """Only a price, a quantity or a delivery date of one order line with a value of the supplier becomes a change (_Close.ops of
    aid/review/close.py): "Overnemen" on a total only, a unit or a merged line says that the buyer changes it in Exact himself."""
    d = deps(tmp_path, madeup_out)
    for case, number in (("MU06", "250106"), ("MU12", "250112"), ("MU19", "250119")):
        c, _ = run(d, madeup_out, case, number)
        for found in effects(c, d).values():
            assert not found.writes
            assert heard(found.said["confirm"]) == ("Let op: hiervoor zet de assistent niets klaar. Wilt u de waarde van de leverancier, "
                                                    "voer die dan zelf in Exact in; de zaak sluit wel af.")
            assert heard(found.said["keep"]).startswith("Er wordt niets gewijzigd en niets verstuurd.")


@pytest.mark.parametrize(("case", "number"), [("MU07", "250107"), ("MU06", "250106"), ("MU09", "250109"), ("MU10", "250110"), ("MU12", "250112"),
                                              ("MU13", "250113"), ("MU15", "250115"), ("MU17", "250117"), ("MU18", "250118"), ("MU19", "250119")])
def test_what_take_over_says_is_what_a_close_writes(tmp_path, madeup_out, case, number):
    """The sentence of "Overnemen" on each point against a real close with that choice on every point: it promises a change exactly
    where the close wrote one, with the value it wrote, which is the exact price where the point shows a rounded one."""
    d = deps(tmp_path, madeup_out)
    c, result = run(d, madeup_out, case, number)
    c.write_step(8, "result", result.model_copy(update={"status": "review"}))
    said = effects(c, d)
    for item_id in said:
        decide(c, item_id, "confirm")
    close_case(c, d)
    written = {entry["evidence"]["item_id"]: entry["op"]["new_value"] for entry in _records(c)[-1]["write_entries"] if "item_id" in entry["evidence"]}
    assert {item_id for item_id, found in said.items() if found.writes} == set(written)
    assert all(f" naar {day_words(value, 'nl').replace('.', ',')}." in words(said[item_id].said["confirm"]) for item_id, value in written.items())


def test_an_item_about_the_whole_case_and_a_look_in_exact_say_what_they_do(tmp_path, madeup_out):
    """A point without a finding is seen and changes nothing; on a change that the buyer looked up in Exact, "Overnemen" leaves it and
    "Houden" puts the old value back (LOOKS of aid/pipeline.py)."""
    d = deps(tmp_path, madeup_out)
    c, result = run(d, madeup_out, "MU07", "250107")
    more = [ReviewItem(item_id="RI2", finding_id=None, reason="new supplier", field=None, po_value=None, doc_value=None),
            ReviewItem(item_id="RI3", finding_id="F1", reason=LOOKS[0], field="price", po_value=None, doc_value=None)]
    c.write_step(8, "result", result.model_copy(update={"review_items": [*result.review_items, *more]}))
    said = {item_id: {choice: heard(text) for choice, text in found.said.items()} for item_id, found in effects(c, d).items()}
    assert said["RI2"]["confirm"] == said["RI2"]["keep"] == ("Overnemen en Houden betekenen hier hetzelfde: gezien, akkoord. Er wordt niets "
                                                             "gewijzigd of verstuurd.")
    assert (said["RI3"]["confirm"], said["RI3"]["keep"]) == ("De wijziging blijft staan.", "De oude waarde wordt teruggezet.")


# --- what "Zaak afsluiten" does now ---

def closing(c, d, goes: bool = True):
    return case_view.closing_of(c, standing_decisions(c, 5), d, goes)


def closing_words(c, d, language: str = "nl", **more) -> str:
    return does(case_view.closing_html(closing(c, d, **more), "S07"), language)


def does(html: str, language: str = "nl") -> str:
    """The words of the foot on what a close does, without the way to the message that stands behind them."""
    return words(html.replace(case_view.link(case_view.both("closing_message"), act="case-message"), ""), language)


def test_the_foot_says_what_closing_does_as_soon_as_something_is_decided(tmp_path, madeup_out):
    """Design section 7.3: nothing before the first choice; then what a press does now, while points are open in few words on one line, as
    the line above it says how many are left and each point where its choice goes; and once all are decided the whole of it: the changes, the
    questions with their supplier, and the points that stay open by a choice."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU12", "250112")
    assert closing(c, d) is None and closing_words(c, d) == ""
    decide(c, "RI1", "ask")
    assert closing(c, d) == (0, 1, 1, 1)
    assert closing_words(c, d) == "Bij afsluiten: 1 bericht." and closing_words(c, d, "en") == "When you close: 1 message."
    decide(c, "RI2", "unresolved")
    assert closing(c, d) == (0, 1, 1, 0) and closing_words(c, d) == "Bij afsluiten: 1 bericht aan S07, 1 punt blijft open."
    assert closing_words(c, d, "en") == "When you close: 1 message to S07, 1 point stays open."
    decide(c, "RI2", "ask")                       # both points are about the unit of one line, so they go in one message
    assert closing(c, d) == (0, 1, 0, 0) and closing_words(c, d) == "Bij afsluiten: 1 bericht aan S07."
    decide(c, "RI1", "keep")
    decide(c, "RI2", "confirm")
    assert closing(c, d) == (0, 0, 0, 0) and closing_words(c, d) == "Bij afsluiten: geen nieuwe wijzigingen in Exact."


def test_the_foot_carries_whether_points_are_left_to_decide(tmp_path, madeup_out):
    """The line of what is left ("Nog 1 punt te besluiten.") and this one stand together while points are open; once none is left this
    one stands alone, which the style rules read from data-left."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU12", "250112")
    decide(c, "RI1", "keep")
    assert 'data-left="1"' in case_view.closing_html(closing(c, d), "S07")
    decide(c, "RI2", "unresolved")
    assert 'data-left="0"' in case_view.closing_html(closing(c, d), "S07")


def test_the_foot_counts_in_few_words_while_a_point_is_left():
    """The line stands beside no other of its length then: "Nog 2 punten te besluiten." above it, one line each."""
    open_still = lambda writes, asks: does(case_view.closing_html(case_view.Closing(writes, asks, 3, 2), "A supplier with a long name"))       # noqa: E731
    assert open_still(1, 0) == "Bij afsluiten: 1 wijziging." and open_still(3, 2) == "Bij afsluiten: 3 wijzigingen, 2 berichten."
    assert open_still(0, 0) == "Bij afsluiten: geen nieuwe wijzigingen in Exact."
    all_decided = case_view.closing_html(case_view.Closing(2, 0, 3, 0), None)
    assert words(all_decided) == "Bij afsluiten: 2 wijzigingen, 3 punten blijven open."
    assert words(all_decided, "en") == "When you close: 2 changes, 3 points stay open."
    # the name of a supplier can be longer than the two lines, which end in three dots then: the whole of it is the title
    named = case_view.closing_html(case_view.Closing(0, 1, 0, 0), 'Van "Dam" & <b>')
    assert 'data-title-nl="Bij afsluiten: 1 bericht aan Van &quot;Dam&quot; &amp; &lt;b&gt;."' in named and "data-title-en=" in named
    assert "'#review-work [data-title-nl]'" in look.PAGE_JS 
    # a long name is cut in the line, so that what stands behind it stays in sight
    assert does(case_view.closing_html(case_view.Closing(0, 1, 0, 0), "Van der Laan Bevestigingstechniek B.V.")) == (
        "Bij afsluiten: 1 bericht aan Van der Laan Bevestigin….")


def test_the_foot_says_once_that_the_approver_is_asked_again(tmp_path):
    """Design section 21.2: the request for approval stands in the foot, with its address where that fits and always in the title; the more a
    close does, the fewer words each part has. No block of its own pushes the points down when the first change is chosen."""
    told = lambda *counts, **more: does(case_view.closing_html(case_view.Closing(*counts), "S07", "approver@example.com", **more))       # noqa: E731
    assert told(0, 0, 0, 0) == "Bij afsluiten: verzoek aan approver@example.com om opnieuw te fiatteren."
    assert told(1, 0, 0, 0) == "Bij afsluiten: 1 wijziging, verzoek aan approver@example.com om opnieuw te fiatteren."
    assert told(1, 0, 0, 2) == "Bij afsluiten: 1 wijziging, opnieuw fiatteren."
    assert told(2, 1, 0, 0) == "Bij afsluiten: 2 wijzigingen, 1 bericht, opnieuw fiatteren."
    whole = case_view.closing_html(case_view.Closing(2, 1, 0, 0), "S07", "approver@example.com")
    assert ('data-title-nl="Bij afsluiten: 2 wijzigingen naar In Exact invoeren, 1 bericht aan S07, verzoek aan approver@example.com om opnieuw te '
            'fiatteren."') in whole
    assert "a request to approver@example.com to approve again" in whole
    assert "fiatteren" not in case_view.closing_html(case_view.Closing(2, 1, 0, 0), "S07")
    assert told(0, 1, 0, 0, standard=True) == "Bij afsluiten: 1 bericht (standaardtekst), opnieuw fiatteren."


def test_the_foot_leads_to_the_message_that_the_close_sends():
    """Design section 21.2: "Bericht bekijken" stands behind the line of the foot as soon as a question goes, and nowhere without one."""
    asks = case_view.closing_html(case_view.Closing(0, 1, 0, 0), "S07")
    assert words(asks).endswith("Bericht bekijken") and 'data-act="case-message"' in asks
    assert "case-message" not in case_view.closing_html(case_view.Closing(1, 0, 0, 0), "S07")
    assert "press.dataset.act === 'case-message'" in look.PAGE_JS and "'case-points'" in look.PAGE_JS


def test_the_message_stands_in_the_place_of_the_points(tmp_path, madeup_out):
    """Design section 21.2: the message is not under the points but in their place, opened from the foot (data-view of the panel) and by itself
    once a close was held for it, with the way back and the reason above it."""
    def view(messages, opened=0):
        return ai_message.view_html([ai_message.message_html(one, one.message, escape(one.message.body), "nl") for one in messages], "nl", opened)

    shown = view([outgoing_one()])
    assert "<details" not in shown and 'data-act="case-points"' in shown and "Terug naar de punten" in shown and "data-open" not in shown
    assert words(shown).startswith("Terug naar de punten Aan orders@s07.example.com Onderwerp:") and "Regel &lt;1&gt;" in shown
    held = view([outgoing_one()], 3)
    assert 'data-open="3"' in held and "Het bericht is veranderd." in held and view([], 3) == ""
    css = look.PAGE_CSS
    assert '#review-panel:not([data-view="message"]) :is(#review-outgoing, #review-own-edit, #review-ai-write, #review-ai-standard, #review-own) { display: none; }' in css
    assert '#review-panel[data-view="message"] #review-case > :not(.column:has(> #review-outgoing))' in css
    assert "caseMessaged()" in look.PAGE_JS and "drawn?.dataset.open" in look.PAGE_JS


def test_the_message_stays_open_until_the_buyer_goes_back_or_its_case_goes():
    """It stays while the list of the cases is drawn again, when for a moment no case is chosen; another case opens with its points, and so
    does the same one after the overview; a close that was held for it opens it, once for each time."""
    assert played(script_between("const caseMessage = ", "  const caseMessageShown = "), """
        let chosen = 'a', shown = true, open = ''; const panel = { dataset: {}, querySelector: () => ({ dataset: { open } }) };
        const selectedCase = () => chosen, document = { getElementById: (id) => id === 'review-panel' ? panel : shown ? {} : null };
        SCRIPT
        const see = () => { caseMessaged(); say(panel.dataset.view || ''); };
        see(); caseMessage.on = true; see(); chosen = undefined; see(); chosen = 'a'; see(); chosen = 'b'; see();
        caseMessage.on = true; see(); chosen = undefined; shown = false; see(); chosen = 'b'; shown = true; see();
        open = '1'; see(); caseMessage.on = false; see(); open = '2'; see();""") == [
        "", "message", "message", "message", "", "message", "", "", "message", "", "message"]


def test_a_message_that_may_have_left_shows_what_to_look_for_and_its_answers_under_each_other(tmp_path, madeup_out, monkeypatch):
    """Design section 21.2: the address and the subject stand at the point, by which the buyer looks in Sent items before he answers, and the
    two answers, in the words of the assistant, have a row each. No other point has either."""
    from aid.tests.test_halfway import half_way
    c, d, _, item = half_way(tmp_path, madeup_out, monkeypatch)
    page = build_app(d)
    drawn = decision_rows(page, shown_state(page, c))
    asks, other = drawn[item.item_id], next(row for item_id, row in drawn.items() if item_id != item.item_id)
    assert "ia-seg-stacked" in asks.radio.elem_classes and "ia-seg-stacked" not in other.radio.elem_classes
    assert [label for label, _ in asks.radio.choices] == [STRINGS["nl"]["short:sent"], STRINGS["nl"]["short:resend"]]
    said = words(asks.what.value)
    assert "Aan sales@s12.example.com Onderwerp Vraag over orderbevestiging PO 250112" in said and "Onderwerp" not in words(other.what.value)
    assert rule(look.PAGE_CSS, "#review-case .decision-row .ia-seg-stacked > .wrap:not(.hide)")["flex-direction"] == "column"


def outgoing_one():
    from aid.messaging import Message
    from aid.review.close import Outgoing
    message = Message(case_id="C1", template="supplier_question", to=["orders@s07.example.com"], cc=[], subject="PO 250107: 1 vraag",
                      body="Regel <1>: klopt dit?")
    return Outgoing(message=message, item_ids=["RI1"], supplier="S07", items=[], po_number="250107")


def test_the_changes_of_a_price_and_of_its_article_are_counted(tmp_path, madeup_out):
    """"Ook de artikelprijs bijwerken" makes a second change of the close, and a change that a close made already is not made again."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    decide(c, "RI1", "confirm")
    assert closing_words(c, d) == "Bij afsluiten: 1 wijziging naar In Exact invoeren."
    decide(c, "RI1", "confirm", article_update=True)
    assert closing(c, d).writes == 2 and closing_words(c, d) == "Bij afsluiten: 2 wijzigingen naar In Exact invoeren."


def test_a_question_that_cannot_go_leaves_its_point_open(tmp_path, madeup_out):
    """A supplier without an address, no mailbox, the test mode: the close sends no question and the case stays for it, so the foot
    promises none."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    decide(c, "RI1", "ask")
    assert closing_words(c, d) == "Bij afsluiten: 1 bericht aan S07."
    assert closing(c, d, goes=False) == (0, 0, 1, 0) and closing_words(c, d, goes=False) == "Bij afsluiten: 1 punt blijft open."


def test_a_point_about_a_question_that_did_not_go_stays_open(tmp_path, madeup_out):
    """The run could not ask S17 about the line that is missing: his address is not known. That point is one to decide, so the foot says
    nothing before the choice; with "Vragen" while the address is still not known that it stays open; and once the question can go, that
    it goes."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"supplier_emails": {}})})
    c, r = run(d, madeup_out, "MU17", "250117")
    assert [item.reason for item in r.review_items] == ["no address for the supplier"]
    assert closing(c, d) is None and closing_words(c, d) == ""
    decide(c, "RI1", "ask")
    assert closing_words(c, d, goes=False) == "Bij afsluiten: 1 punt blijft open."
    again = close_case(c, d)                      # it leaves an item of its own for the question, which is about the same point
    assert again.status == "review" and [item.item_id for item in again.review_items] == ["RI1", "RI2"]
    assert closing_words(c, d, goes=False) == "Bij afsluiten: 1 punt blijft open."
    assert closing_words(c, d) == "Bij afsluiten: 1 bericht aan S07."
    decide(c, "RI1", "keep")
    assert closing(c, d) == (0, 0, 0, 0) and close_case(c, d).status == "closed"


def asked_late(tmp_path, madeup_out):
    """The case of MU12, whose supplier had no address at the run, so that the run asked nothing, with the Deps once it is known."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    nobody, known = (d.model_copy(update={"settings": d.settings.model_copy(update={"supplier_emails": emails})})
                     for emails in ({}, {"S12": "sales@s12.example.com"}))
    c, r = run(nobody, madeup_out, "MU12", "250112")
    assert [(item.reason, item.field) for item in r.review_items] == [
        ("no address for the supplier", "unit"), ("unknown unit conversion", "price"), ("unknown unit conversion", "quantity")]
    return c, known


def test_three_points_are_asked_in_one_message(tmp_path, madeup_out):
    """The unit and the price, which a template each asked before, go in one message; the form of before sends two."""
    c, d = asked_late(tmp_path, madeup_out)
    for item_id in ("RI1", "RI2", "RI3"):
        decide(c, item_id, "ask")
    assert closing(c, one_question_each(d)) == (0, 2, 0, 0) and closing_words(c, one_question_each(d)) == "Bij afsluiten: 2 berichten aan S07."
    assert closing(c, d) == (0, 1, 0, 0) and closing_words(c, d) == "Bij afsluiten: 1 bericht aan S07."
    assert close_case(c, d).status == "waiting" and len(_records(c)[-1]["messages"]) == 1


def test_a_second_close_says_that_nothing_new_is_asked(tmp_path, madeup_out):
    """A case with a question out and points still open: the question stands and is not sent again, so the foot does not count it, also
    not for "Vragen" on another point that the same question covers."""
    c, d = asked_late(tmp_path, madeup_out)
    decide(c, "RI1", "ask")
    assert closing(c, d) == (0, 1, 2, 2)
    assert close_case(c, d).status == "review" and len(_records(c)[-1]["messages"]) == 1
    assert closing(c, d) == (0, 0, 2, 2) and closing_words(c, d) == "Bij afsluiten: geen nieuwe wijzigingen in Exact."
    decide(c, "RI2", "ask")
    assert closing(c, d) == (0, 0, 1, 1) and close_case(c, d).status == "review" and _records(c)[-1]["messages"] == []
    decide(c, "RI3", "keep")
    assert closing_words(c, d) == "Bij afsluiten: geen nieuwe wijzigingen in Exact."


@pytest.mark.parametrize("choices", [("confirm",), ("keep",), ("ask",), ("unresolved",)])
def test_what_the_foot_says_is_what_the_close_does(tmp_path, madeup_out, choices):
    """The numbers of the foot against the record of the close itself."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    c, _ = run(d, madeup_out, "MU07", "250107")
    decide(c, "RI1", choices[0], article_update=True)
    said = closing(c, d)
    result = close_case(c, d)
    record = _records(c)[-1]
    changes = [entry for entry in record["write_entries"] if entry["op"]["kind"] not in ("attach_document", "set_status")]
    asked = [message for message in record["messages"] if message["template"] != "reapproval"]
    assert (said.writes, said.asks) == (len(changes), len(asked)) and bool(said.left) == (result.status == "review")


# --- after a close ---

def ended(c, folder: str | None = None, language: str = "nl", **more) -> str:
    return words(case_view.ended_html(c, folder, **more), language)


def closed_with(d, madeup_out, choice: str, case: str = "MU07", number: str = "250107", **more):
    c, result = run(d, madeup_out, case, number)
    for item in result.review_items:
        decide(c, item.item_id, choice, **more)
    return c, close_case(c, d)


def test_after_a_close_the_panel_names_the_order_and_what_happened(tmp_path, madeup_out):
    """Design section 7.3: the order that was closed, in green what the close did, from its own record, and the way to "In Exact
    invoeren"; and the way back to the start page."""
    d = deps(tmp_path, madeup_out)
    c, result = closed_with(d, madeup_out, "confirm", article_update=True)
    assert result.status == "closed"
    html = case_view.ended_html(c)
    assert words(html) == ("Inkooporder 250107 · S07 Zaak afgesloten In Exact nog: 2 wijzigingen. In Exact invoeren Naar de startpagina")
    assert ended(c, language="en").startswith("Purchase order 250107 · S07 Case closed Still in Exact: 2 changes.")
    assert 'class="ia-notice tone-done"' in html and 'href="?tab=invoeren&amp;order=250107"' in html and 'data-act="case-overview"' in html


def test_after_a_close_the_panel_says_what_is_left_in_exact_in_one_line(tmp_path, madeup_out):
    """The changes that stand on the list, with those that the run put there before the close, the attaching and the status stand together,
    and a change that a program made in Exact is not left to the buyer."""
    from aid.review.exact_work import Work
    d = deps(tmp_path, madeup_out)
    c, _ = closed_with(d, madeup_out, "confirm")
    said = ended(c, work=Work(2, True, True))
    assert "In Exact nog: 2 wijzigingen, bevestiging bijvoegen, status Bevestigd. In Exact invoeren" in said
    for of in (case_view.ended_html, case_view.after_html):          # the list that holds it: without a change the confirmation stands on "Bijvoegen"
        assert "data-enter-view" not in of(c, work=Work(2, True, True))
    records = _records(c)
    for entry in records[-1]["write_entries"]:
        entry["status"] = "done"
    c.write_step(9, "close", {"records": records})
    assert "Zaak afgesloten 1 wijziging is in Exact gemaakt. Naar de startpagina" in ended(c, work=Work(0, False, False))


def test_after_a_close_without_a_change_the_panel_says_so(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = closed_with(d, madeup_out, "keep")
    html = case_view.ended_html(c)
    assert "Zaak afgesloten Er is niets veranderd in Exact." in words(html) and "tab=invoeren" not in html
    from aid.review.exact_work import Work
    for of in (case_view.ended_html, case_view.after_html):                                        # but the confirmation still has to be attached
        assert 'href="?tab=invoeren&amp;order=250107" data-enter-view="attach">' in of(c, work=Work(0, True, True))


def test_after_a_question_the_panel_says_that_it_went_and_that_the_case_waits(tmp_path, madeup_out):
    """"De vraag is naar S07." in green stands for a question that the mailer took."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    c, result = closed_with(d, madeup_out, "ask")
    assert result.status == "waiting" and _records(c)[-1]["messages"][0]["status"] == "sent"
    assert "Zaak wacht op de leverancier De vraag is naar S07." in ended(c) and "tone-done" in case_view.ended_html(c)


def test_a_question_that_was_written_as_a_file_is_told_as_not_sent(tmp_path, madeup_out):
    """The settings write messages as files (with a folder): the supplier has nothing yet, so the notice has the colour of attention and says
    "Vraag niet verstuurd", where the file lies and that the buyer sends it himself, in place of a case that waits for its supplier. The
    changes made with it are still named, and the name of the folder stands as text. Two questions, one for each template, have the plural."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    c, result = closed_with(d, madeup_out, "ask")
    html = case_view.ended_html(c, "out & <b>")
    assert result.status == "waiting" and "tone-attention" in html and "tone-done" not in html and "<b>." not in html
    assert words(html) == ("Inkooporder 250107 · S07 Vraag niet verstuurd De vraag aan S07 staat als bestand in out & <b>. Stuur hem zelf. "
                           "Naar de startpagina")
    assert "Question not sent The question to S07 is a file in out & <b>. Send it yourself. To the start page" in words(html, "en")
    assert "wacht op" not in words(html) and "als bestand klaargezet" not in words(html)
    two, known = asked_late(tmp_path, madeup_out)
    for item_id in ("RI1", "RI2", "RI3"):
        decide(two, item_id, "ask")
    close_case(two, one_question_each(known))
    assert [message["status"] for message in _records(two)[-1]["messages"]] == ["sent", "sent"]
    assert "Vragen niet verstuurd De 2 vragen aan S12 staan als bestand in out. Stuur ze zelf." in ended(two, "out")
    assert "Questions not sent The 2 questions to S12 are files in out. Send them yourself." in ended(two, "out", "en")


def test_a_question_and_a_request_to_the_approver_as_files_are_told_in_one_sentence(tmp_path, madeup_out):
    """A close can write a request to the approver beside the questions. One sentence says that all of them lie in the folder and that the buyer
    sends them, in place of a second one with the folder once more."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    c, _ = closed_with(d, madeup_out, "ask")
    records = _records(c)
    [question] = records[-1]["messages"]
    records[-1]["messages"] = [question, question | {"template": "reapproval"}]
    c.write_step(9, "close", {"records": records})
    said = ended(c, "out")
    assert "Vraag niet verstuurd De vraag aan S07 en het verzoek om te fiatteren staan als bestand in out. Stuur ze zelf. Naar de startpagina" in said
    assert "The question to S07 and the request to approve are files in out. Send them yourself." in ended(c, "out", "en")
    records[-1]["messages"] = [question, question, question | {"template": "reapproval"}]
    c.write_step(9, "close", {"records": records})
    assert "Vragen niet verstuurd De 2 vragen aan S07 en het verzoek om te fiatteren staan als bestand in out. Stuur ze zelf. Naar" in ended(c, "out")


def test_a_request_to_the_approver_written_as_a_file_keeps_the_words_of_the_close(tmp_path, madeup_out):
    """No question to a supplier: the case is closed, and the sentence of the close says that its message lies in the folder."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    c, _ = closed_with(d, madeup_out, "confirm")
    said = ended(c, "out")
    assert "Zaak afgesloten In Exact nog: 1 wijziging." in said and "als bestand klaargezet (out)" in said and "Vraag" not in said


def test_the_panel_offers_the_next_case_over_its_whole_width(tmp_path, madeup_out):
    """At its foot the button to the oldest case that waits, with that case named under it in both languages; without one only the way
    back to the start page stands."""
    d = deps(tmp_path, madeup_out)
    c, _ = closed_with(d, madeup_out, "keep")
    following = {"nl": "Inkooporder 250109 (S09), <b>", "en": "Purchase order 250109 (S09), <b>"}
    html = case_view.ended_html(c, following=following)
    [foot] = re.findall(r"<footer>.*?</footer>", html, flags=re.S)
    assert words(foot) == "Volgende zaak openen Volgende in de wachtrij: Inkooporder 250109 (S09), <b>" and "<b>" not in foot
    assert words(foot, "en") == "Open the next case Next in queue: Purchase order 250109 (S09), <b>"
    assert 'class="ia-btn is-primary" data-act="case-next"' in foot
    assert "<footer>" not in case_view.ended_html(c) and ended(c).endswith("Naar de startpagina")


def test_a_close_that_leaves_something_to_look_up_is_no_green_notice(tmp_path, madeup_out):
    """A message whose hand-over was not confirmed, and a change that the assistant cannot put back: the buyer has to look himself, so
    the notice has the colour of attention and says what to do."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    c, _ = closed_with(d, madeup_out, "ask")
    records = _records(c)
    records[-1]["messages"][0]["unconfirmed"] = True
    c.write_step(9, "close", {"records": records})
    assert "tone-attention" in case_view.ended_html(c) and "De vraag is naar" not in ended(c) and "Niet zeker of het bericht is verstuurd" in ended(c)
    records[-1]["messages"][0]["unconfirmed"] = False
    c.write_step(9, "close", {"records": [*records[:-1], {**records[-1], "put_back_by_hand": ["set_status"]}]})
    assert "tone-attention" in case_view.ended_html(c) and "zet de oude waarde zelf terug in Exact." in ended(c)


def test_a_request_to_the_approver_is_no_question_to_the_supplier(tmp_path, madeup_out):
    """MU07 is above the limit of its approver, so a close that changes it asks him again: the panel says nothing of a question."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "out")
    c, _ = closed_with(d, madeup_out, "confirm")
    assert [(message["template"], message["status"]) for message in _records(c)[-1]["messages"]] == [("reapproval", "sent")]
    assert "De vraag" not in ended(c) and "In Exact nog: 1 wijziging." in ended(c)


# --- on the page ---

def switches(page) -> list[str]:
    """The names of the handlers that the switch of the language runs."""
    language = handler_of(page, "review_texts").inputs[0]
    return [getattr(f.fn, "__name__", "") for f in page.fns.values() if (language._id, "change") in f.targets]


def test_the_case_on_screen_draws_its_comparison_and_the_switch_beside_its_documents(tmp_path, madeup_out):
    """The two follow the state of the view, which the case chosen, a close and nothing else renews, so that a switch of the language draws
    neither again; a case that cannot be read, a document left to the buyer and no case have neither."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    assert bound(page, "comparison_drawn") == ([("State", "change")], ["State"], ["review-compare", "review-view"])
    drawn = called(page, "comparison_drawn", shown_state(page, c))
    assert drawn["review-compare"] == compared(c, d) and f'data-case="{c.case_id}"' in drawn["review-view"]
    nothing = {"review-compare": "", "review-view": ""}
    assert called(page, "comparison_drawn", None) == nothing
    assert called(page, "comparison_drawn", {**shown_state(page, c), "case_id": "no-such-case"}) == nothing


def test_the_line_above_the_foot_follows_each_choice_as_it_is_saved(tmp_path, madeup_out):
    """What "Zaak afsluiten" does, read again after the case is shown, after a choice and after a close that left the case in the review;
    nothing while no point has a choice, for a document left to the buyer, for a value no browser sends, and once the case is closed."""
    path, d, page, _ = sending_page(tmp_path, madeup_out, send_via="file")
    c, _ = run(d, madeup_out, "MU07", "250107")
    closing_told, state = handler_of_name(page, "closing_told"), shown_state(page, c)
    assert closing_told(c.case_id, state) == ""
    decide(c, "RI1", "ask")
    told = closing_told(c.case_id, state)
    assert does(told) == "Bij afsluiten: 1 bericht aan S07." and does(told, "en") == "When you close: 1 message to S07."
    decide(c, "RI1", "confirm")
    assert words(closing_told(c.case_id, state)) == "Bij afsluiten: 1 wijziging, verzoek aan approver@example.com om opnieuw te fiatteren."
    items = left_to_the_buyer(d, madeup_out, tmp_path)
    for other in (None, "", [], "../elsewhere", *items.values()):
        assert words(closing_told(other, None)) == "", other
    pressed_close(page, c)
    assert closing_told(c.case_id, state) == ""


def test_a_question_that_cannot_go_is_not_promised_at_the_foot(tmp_path, madeup_out):
    """Without an address the question does not go, so its point stays open; the address filled in under a point changes what "Vragen" does
    on each point of the case, without the page being drawn again."""
    path, d, page, c = address_case(tmp_path, madeup_out)
    closing_told, state = handler_of_name(page, "closing_told"), shown_state(page, c)
    assert words(closing_told(c.case_id, state)) == "Bij afsluiten: 1 punt blijft open."
    help_row = decision_blocks(page, state)["helps"]["RI2"]
    before = decision_rows(page, state)["RI1"].effect.value
    assert "Van S07 is geen e-mailadres bekend" in words(before)
    help_row.press.fn("sales@s07.example.com", "nl")
    again = [f for f in page.default_config.fns.values() if getattr(f.fn, "__name__", "") == "effects_redrawn"][-1]
    assert len(again.outputs) == 2 and again.queue is False
    after = again.fn()
    assert after[0] != before and "geen e-mailadres" not in words(after[0])
    assert does(closing_told(c.case_id, state)) == "Bij afsluiten: 1 bericht aan S07."
    pressed_close(page, c)                                                            # and so it is: the case waits for the supplier
    assert c.read_step("result")["status"] == "waiting"


def handler_of_name(page, name: str):
    """The function of the handlers of that name, which the page binds more than once."""
    [found] = {f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == name}
    return found


def test_a_close_shows_what_it_did_where_the_case_stood(tmp_path, madeup_out):
    """The case that was on screen is remembered, as the close takes it out of the list: the panel then says what the close did and names
    the oldest case that waits, and the middle shows the comparison of the closed case. Nothing while a case is on screen, for a case that is
    still in the review, for a document left to the buyer and for a case whose files cannot be read; a case that opens takes it away."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    run(d, madeup_out, "MU09", "250109", now=LATER)
    remembered, ended_now = handler_of_name(page, "case_remembered"), handler_of_name(page, "case_ended")
    assert remembered(c.case_id, None) == (c.case_id, "", "")
    kept = remembered(None, c.case_id)
    assert kept[0] == c.case_id and kept[1] == kept[2] == {"__type__": "update"}
    assert ended_now(None, c.case_id) == ("", "")                                   # it waits still
    decide(c, "RI1", "keep")
    pressed_close(page, c)
    panel, middle = ended_now(None, c.case_id)
    assert words(panel) == ("Inkooporder 250107 · S07 Zaak afgesloten Er is niets veranderd in Exact. Naar de startpagina Volgende zaak openen "
                            "Volgende in de wachtrij: Inkooporder 250109 (S09): 1 punt, 12-11-2026 09:01")
    assert "Next in queue: Purchase order 250109 (S09): 1 point, 12-11-2026 09:01" in words(panel, "en")
    assert 'class="ia-both case-compare"' in middle and 'id="case-name-ended"' in middle and rows_in(middle)[0][0] == "1"
    items = left_to_the_buyer(d, madeup_out, tmp_path)
    for chosen, last in ((c.case_id, c.case_id), (None, None), (None, next(iter(items.values()))), (None, "no-such-case"), (None, ["x"])):
        assert ended_now(chosen, last) == ("", ""), (chosen, last)


def test_the_handlers_of_a_case_skip_the_queue_and_add_none_to_the_switch(tmp_path, madeup_out):
    """Each answers at once beside the handlers of today, takes the case as the browser sent it, and shows no progress; the switch of the
    language runs none of them, as both languages stand in what they draw."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    own = {"comparison_drawn": True, "case_remembered": False, "case_ended": False, "closing_told": False, "place_named": False,
           "case_again_asked": False}
    for name, checked in own.items():
        found = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
        assert found and all((f.queue, f.show_progress, f.preprocess) == (False, "hidden", checked) for f in found), name
    assert not set(own) & set(switches(page))
    # the line of the foot is written by closing_told alone: another writer of it, on the choice of a case, would answer after it
    [closing_line] = {output for f in page.fns.values() if getattr(f.fn, "__name__", "") == "closing_told" for output in f.outputs}
    assert {getattr(f.fn, "__name__", "") for f in page.fns.values() if closing_line in f.outputs} == {"closing_told"}
    after = {name: sorted(getattr(page.fns[f.trigger_after].fn, "__name__", "") for f in page.fns.values()
                          if getattr(f.fn, "__name__", "") == name and f.trigger_after is not None) for name in own}
    assert after["case_ended"] == ["close", "handled_marked", "item_placed"] and after["closing_told"] == ["show", "shown_again"]


def test_the_button_that_places_a_document_names_the_order_of_the_field(tmp_path, madeup_out):
    """"Als bevestiging bij 250101 openen" once the field names an order that the assistant holds, so that a press says what it opens."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    assert bound(page, "place_named") == ([("review-place-choice", "change")], ["review-place-choice", "Taal"], ["review-place-go"])
    named = lambda choice, language="nl": called(page, "place_named", choice, language)["review-place-go"]["value"]          # noqa: E731
    assert named(" 250101 ") == "Als bevestiging bij 250101 openen" and named("250101", "en") == "Open as a confirmation of 250101"
    for choice in (None, "", "999999", ["250101"]):
        assert named(choice) == STRINGS["nl"]["place_go"], choice


def test_a_point_carries_what_each_choice_does_in_both_languages(tmp_path, madeup_out):
    """Under the choices of a point stands a sentence for each of them, in both languages, of which the style rules show that of the choice
    made; "Vragen" says where the question goes, by the settings as they are now."""
    path, d, page, _ = sending_page(tmp_path, madeup_out, send_via="file")
    c, _ = run(d, madeup_out, "MU07", "250107")
    row = decision_rows(page, shown_state(page, c))["RI1"]
    said = dict(re.findall(r'<p data-choice="(\w+)">(.*?)</p>', row.effect.value))
    assert sorted(said) == ["ask", "confirm", "keep", "unresolved"]
    assert "van 12,50 naar 14,00." in words(said["confirm"]) and "De inkooporder houdt 12,50;" in words(said["keep"])
    assert "from 12.50 to 14.00." in words(said["confirm"], "en") and words(said["ask"]) and words(said["ask"], "en")


@pytest.mark.parametrize(("case", "number"), [("MU06", "250106"), ("MU19", "250119")])
def test_a_point_that_the_buyer_changes_himself_offers_no_article_price(tmp_path, madeup_out, case, number):
    """Where a close writes nothing for "Overnemen" (a total only, a merged line), the tick for the article price would do nothing: its row
    says so by its class, of which the style rules take the tick away. Its handler is that of any point."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, case, number)
    page = build_app(d)
    rows = decision_rows(page, shown_state(page, c))
    by_hand = {item_id for item_id, row in rows.items() if "case-by-hand" in row.row.elem_classes}
    assert by_hand and all("hiervoor zet de assistent niets klaar." in words(rows[item_id].effect.value) for item_id in by_hand)
    plain, _ = run(d, madeup_out, "MU07", "250107", now=LATER)
    assert "case-by-hand" not in decision_rows(page, shown_state(page, plain))["RI1"].row.elem_classes


def test_the_article_price_of_a_point_has_the_tick_of_the_page(tmp_path, madeup_out):
    """The tick "Ook de artikelprijs bijwerken" is the tick of the shared parts (ia-tick of aid/review/layout.py), with its size and its words; the
    rules of a case give it no more than its distance to the choice above it, inside the room that the shared part keeps for its ring."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    page = build_app(d)
    tick = decision_rows(page, shown_state(page, c))["RI1"].tick
    assert isinstance(tick, gradio.Checkbox) and tick.label == STRINGS["nl"]["article_update"] and tick.elem_classes == ["ia-tick"]
    assert rule(CSS, "#review-case .decision-foot .ia-tick") == {"margin-top": "4px", "padding-top": "4px"}
    assert "checkbox-container" not in CSS


def test_a_word_pressed_while_the_one_before_it_is_being_saved_is_saved_too(tmp_path, madeup_out):
    """On a slow PC a buyer can press a second word of a point, or its tick, before the first is saved. The page library drops a press
    that comes while the same one is on its way, and the page would then show a word that was never saved: a point keeps the last press
    until the first is answered."""
    d = deps(tmp_path / "plain", madeup_out)
    for its_deps, case in ((d, run(d, madeup_out, "MU07", "250107")[0]), unsure_case(tmp_path / "unsure", madeup_out)):
        page = build_app(its_deps)
        assert decision_blocks(page, shown_state(page, case))["points"]
        [renderable] = page.default_config.renderables
        presses = [f for f in page.default_config.fns.values() if getattr(f, "rendered_in", None) is renderable
                   and any(event == "input" for _, event in f.targets)]
        assert presses and {f.trigger_mode for f in presses} == {"always_last"}


def test_the_panel_takes_no_press_while_it_shows_another_case_than_the_one_chosen(tmp_path, madeup_out):
    """On a slow PC the case chosen in the list takes seconds to come, and until then the panel shows the one before it, while "Zaak
    afsluiten" would close the one chosen. The points name the case they belong to, and the script takes the panel out of use until they
    are those of the case chosen. A document left to the buyer and a case that cannot be read have no points: the foot names those, once
    their view came."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    state, closing_told = shown_state(page, c), handler_of_name(page, "closing_told")
    decision_blocks(page, state)
    [renderable] = page.default_config.renderables
    first = page.default_config.blocks[renderable.container_id].children[0]
    assert first.value == f'<i data-case="{c.case_id}"></i>' and first.elem_classes == ["case-of"]
    assert closing_told(c.case_id, state) == ""                             # the view came before its points: not yet
    items = left_to_the_buyer(d, madeup_out, tmp_path)
    for left in (c.case_id, *items.values()):
        assert closing_told(left, None) == f'<i data-case="{left}"></i>', left
    assert closing_told(None, None) == closing_told("../elsewhere", None) == ""
    assert "if (panel.inert !== coming) panel.inert = coming;" in JS
    assert "opacity" in rule(CSS, "#review-panel[inert] > *") and rule(CSS, "#review-case .case-of") == {"display": "none"}


def test_a_question_that_was_put_away_does_not_pass_for_the_points_of_its_case():
    """The answer to "Opnieuw controleren" stays in the panel after "Annuleren" and names its case. The buyer went on to another case and came
    back: the panel took that name for the points of the case, stayed in use while it still showed the other case, and "Zaak afsluiten"
    closed one case under the title of the other. Only what the panel shows of a case says that it is there."""
    assert played(script_between("  let caseShown; ", "  const caseDocumentsShown = "), """
        let chosen, inside;                        // what stands in the panel: the place and the case that it names
        const panel = { inert: false, querySelectorAll: (asked) => {
          if (asked !== "[data-case]:not(#review-again *)") throw new Error(asked);
          return inside.filter(([place]) => place !== 'again').map(([, name]) => ({ dataset: { case: name } })); } };
        const document = { getElementById: () => panel }, selectedCase = () => chosen;
        SCRIPT
        for (const [now, stands] of [['a', [['points', 'a']]], ['b', [['points', 'a'], ['again', 'b']]], ['b', [['points', 'b'], ['again', 'b']]], ['b', [['again', 'b']]], ['', []]]) {
          chosen = now; inside = stands; caseComing(); say(panel.inert); }""") == [False, True, False, False, False]


def test_a_double_click_on_a_button_that_ends_a_case_is_one_press():
    """Many a buyer double clicks a button. "Volgende zaak openen" of the answer of a close stands where "Zaak afsluiten" stood: on a quick
    PC the second click of a double click would press it, and the next case would take the answer away unread. That second click (detail
    2) stops before anything hears it. A first click, and two quick ones on "Volgend open punt", which go on by two points, are heard. The
    second press of the mouse says that the buyer went on, so the stopped click says once more where the keyboard's place goes."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    guard = JS[JS.index("  // A double click on a button that ends a case"):]
    guard = guard[:guard.index("}, true);") + len("}, true);")]
    asked = [["#review-close > .row button", 1], ["#review-close > .row button", 2], ["#review-ended button", 2], ["#review-case-recheck", 2],
             ["#review-place-go", 2], ["#review-next-point", 2]]
    done = subprocess.run([node, "-e", f"""
        class Element {{ constructor(place) {{ this.place = place; }} closest(list) {{ return list.split(', ').includes(this.place) ? this : null; }} }}
        let heard = null;
        const gone = [], caseGoes = (press) => gone.push(press.place);
        const document = {{ addEventListener: (name, listener, down) => {{ if (name === 'click' && down) heard = listener; }} }};
        {guard}
        console.log(JSON.stringify({json.dumps(asked)}.map(([place, detail]) => {{
          let stopped = 0;
          heard({{ detail, target: new Element(place), preventDefault() {{ stopped += 1; }}, stopImmediatePropagation() {{ stopped += 1; }} }});
          return [stopped === 2, gone.splice(0).length === 1];
        }})));"""], capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [[False, False], [True, True], [True, True], [True, True], [True, True], [False, False]]


def test_the_keyboards_place_goes_on_after_a_press_that_goes_away():
    """A press that takes itself off the page would leave the keyboard at the top of the page: after a close it goes to the panel that says what
    the close did, or to the title of the next case where that opened by itself, after a press that ends in the start page to the way on
    there, and after the undo and after the press for all points, which go away while the case stays, to the title of the case."""
    goes = script_between("const caseGoes = ", "  const caseHeld = ")
    said = played("let caseLeft = '';\n" + goes, """
        SCRIPT
        for (const place of ['#review-close > .row:first-child > button', '#review-handled', '#review-place-go', '#review-case-recheck', '#review-undo button', '.decision-bulk button', '#review-next-point']) {
          caseLeft = ''; caseGoes({ matches: (list) => list.split(', ').includes(place) }); say(caseLeft); }""")
    assert said == ["ended", "start", "start", "start", "next", "next", ""] and JS.count("caseGoes(press)") == 2
    held = script_between("  const caseHeld = ", "  let caseListed = ")
    assert played(held, """
        const place = (name, h2) => ({ name, dataset: { act: name }, matches: (asked) => h2 && asked === 'h2', focus() { document.activeElement = this; } });
        const title = place('title', true), next = place('case-next'), first = place('start'), stands = {};
        const shownNow = (found) => Boolean(found);
        const document = { body: {}, activeElement: null, getElementById: () => ({}),
          querySelector: (asked) => (asked === '#review-case-title h2' ? title : stands[asked] || null),
          querySelectorAll: (asked) => ({ '#review-none button': [first], '#review-ended [data-act]': stands.opened ? [] : [next] })[asked] };
        let caseLeft;
        SCRIPT
        for (const [left, opened] of [['next', false], ['start', false], ['ended', false], ['ended', true], ['', false]]) {
          document.activeElement = document.body; caseLeft = left; stands.opened = opened; stands['#review-after .case-after'] = opened ? {} : null;
          caseHeld(); say(document.activeElement.name || ''); }""") == ["title", "start", "case-next", "title", ""]


def test_the_field_beside_a_point_leaves_room_for_its_button(tmp_path, madeup_out):
    """The panel is 360 pixels wide on a small screen, of which 285 are left beside the number of a point: the field of the lead time or
    of the address and its button stand there on one line, the library's own smallest widths together do not fit."""
    path, d, page, c = address_case(tmp_path, madeup_out)
    [found] = decision_blocks(page, shown_state(page, c))["helps"].values()
    assert found.field.min_width + 8 + 132 <= 285 and found.button.min_width <= 132


# --- the style rules and the script of a case ---

WIDE, NARROW, HALF, STACK = "(min-width: 1100px)", "(max-width: 1099.98px)", "(min-width: 860px) and (max-width: 1099.98px)", "(max-width: 859.98px)"
OPEN, ENDED = "#review-work:has(#review-case)", '#review-work:not([data-ia-read="1"]):has(.case-ended)'


def played(script: str, asked: str) -> list:
    """What this part of a page script answers to `asked`, played in node with the few things of a browser that `asked` gives it."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    done = subprocess.run([node, "-e", f"const said = [], say = (one) => said.push(one);\n{asked.replace('SCRIPT', script)}\nconsole.log(JSON.stringify(said));"],
                          capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def script_between(start: str, end: str, script: str = JS) -> str:
    return script[script.index(start):script.index(end)]


def test_beside_the_list_stand_the_documents_and_the_panel_also_after_a_close():
    """In a window of 1100 px or more the list, the documents and the panel stand beside each other as wide as the page's frame says, with
    a case on screen and after its close, when the comparison of the closed case stands in the middle and what the close did in the
    panel. The start page is away then, until the buyer goes back to it (data-ia-read): the answer is away under that."""
    three = "var(--ia-list-w) minmax(0, 1fr) var(--ia-panel-w)"
    for state in ("#review-work:has(#review-case)", '#review-work:not([data-ia-read="1"]):has(.case-ended)'):
        assert rule(CSS, state, WIDE) == {"grid-template-columns": three}, state
    away = {"display": "none"}
    assert rule(CSS, '#review-work:not([data-ia-read="1"]):has(.case-ended) #review-none') == away
    assert rule(CSS, '#review-work[data-ia-read="1"] #review-docs:not(:has(#review-evidence))') == away
    assert rule(CSS, '#review-work[data-ia-read="1"] #review-panel:not(:has(#review-case))') == away
    assert rule(CSS, "#review-docs:has(#review-evidence) #review-ended-compare") == away        # a case that opens has the middle for itself
    assert rule(CSS, "#review-panel:has(#review-case) #review-ended") == away


def test_under_1100px_the_list_stays_above_an_open_case_as_a_low_strip():
    """The defect that this layout repairs: under 1100 px the list of the cases lost its whole height once a case opened, so that the buyer could
    not leave the case. It gives none of its height away there, stands across the top with its title, its cases and its views, and scrolls
    sideways inside itself. The same after a close, when the answer stands in the place of the case."""
    for state in (OPEN, ENDED):
        strip = rule(CSS, f"{state} > #review-cases", NARROW)
        assert (strip["flex"], strip["flex-flow"]) == ("none", "row wrap"), state
        assert rule(CSS, f"{state} > #review-cases > #review-case-list", NARROW) == {"flex": "1 1 0", "min-width": "0"}, state
        assert rule(CSS, f"{state} > #review-cases > .ia-list-head", NARROW)["min-height"] == "0", state
    assert not [head for rules in blocks(CSS).values() for head, body in rules if "#review-cases" in head and body.get("display") == "none"]
    # one that broke its name, its words or the name of its group would make the whole strip higher: each is as wide as it needs, to a limit
    assert rule(CSS, "#review-case-list .wrap > label", NARROW) == {"width": "auto", "min-width": "190px", "max-width": "260px"}
    for part in ("#review-case-list .start-face span", "#review-case-list .ia-case-group"):
        assert rule(CSS, part, NARROW) == {"white-space": "nowrap"}, part
    assert rule(CSS, "#review-case-list .start-face span:first-child", NARROW)["text-overflow"] == "ellipsis"


def test_on_half_a_screen_the_points_stand_beside_the_documents():
    """The page beside Exact on half a screen (860 to 1099 px): under the strip the documents and the panel in two columns of one window, the
    panel 340 px, each scrolling in itself as in a wide window, so with "Zaak afsluiten" at the foot of the panel: nothing there is taken out of
    its frame. The same after a close."""
    for state in (OPEN, ENDED):
        frame = rule(CSS, state, HALF)
        assert (frame["grid-template-columns"], frame["grid-template-rows"], frame["height"]) == ("minmax(0, 1fr) 340px", "auto minmax(0, 1fr)", "100%")
        places = {part: rule(CSS, f"{state} > #{part}", HALF)["grid-area"] for part in ("review-cases", "review-docs", "review-panel")}
        assert places == {"review-cases": "1 / 1 / 2 / 3", "review-docs": "2 / 1", "review-panel": "2 / 2"}, state
    start = "#review-panel:not(:has(#review-case)) #review-close"                            # the answer above the start page: no case is open there
    for head, _ in [*blocks(CSS)[HALF], *blocks(CSS)[NARROW]]:
        assert head == start or "#review-close" not in head and "#review-documents" not in head, head


def test_in_a_smaller_window_the_points_come_before_the_documents():
    """Under 860 px everything stands under each other and the page scrolls: the strip, the points and the documents; the foot of the case is
    the last part and sticks to the foot of the window, so that it stands under the points and the documents alike."""
    column = rule(CSS, OPEN, STACK)
    assert (column["display"], column["flex-direction"], column["flex-wrap"]) == ("flex", "column", "nowrap")
    assert rule(CSS, "#review-panel:has(#review-case)", STACK) == {"display": "contents"}
    assert rule(CSS, f"{OPEN} > #review-docs", STACK)["order"] == "1"
    foot = rule(CSS, "#review-close", STACK)
    assert (foot["order"], foot["position"], foot["bottom"]) == ("2", "sticky", "0")
    assert "order" not in rule(CSS, "#review-case", STACK)


def test_a_page_is_drawn_no_wider_than_it_is_sharp():
    """A picture of a page has 1241 px of its own. In a wide window it stands 906 px wide at most in the middle of its column, so that more of
    the page is in view, on the white of a page, so that no box shows beside it. The mark of a point stands inside the frame of its page, by
    parts of it, so it keeps to its line at every width."""
    pages = rule(CSS, "#review-documents .doc-view .grid-container")
    assert (pages["max-width"], pages["margin"]) == ("824px", "0 auto")
    drawn = rule(CSS, "#review-documents .doc-view .thumbnail-lg")
    assert drawn["width"] == "110%" and 824 * 1.1 < 1241 / 1.3
    assert rule(CSS, "#review-documents .doc-view > .gallery-container")["background"] == "var(--ia-surface)"
    mark = look.PAGE_JS[look.PAGE_JS.index("const showMarkedLine = "):look.PAGE_JS.index("const showEvidence = ")]
    assert "ia-active-mark" in mark and "%`" in mark and "thumbnail-lg" in mark


def test_the_sentence_under_the_choices_is_that_of_the_chosen_word():
    """Of the sentences of a point the one of its choice shows, and none before there is one or while the note says that it was refused."""
    assert rule(CSS, ".case-effects > p")["display"] == "none"
    for choice in ("confirm", "keep", "ask", "unresolved"):
        assert rule(CSS, f'.decision-row:has(input[value="{choice}"]:checked) .case-effects > p[data-choice="{choice}"]') == {"display": "block"}
    assert rule(CSS, ".decision-row:has(.row-note.refused) .case-effects") == {"display": "none"}
    assert rule(CSS, "#review-case .case-by-hand .decision-foot > .form") == {"display": "none"}      # no tick where the close writes nothing


def test_the_write_chosen_to_undo_can_be_read_in_its_field():
    """The name of a write ("Prijs van de orderregel, regel 2: 0.95 -> 0.97") needs the whole width of the panel: its field stands on a line of its
    own with its button under it, keeps clear of its arrow, and ends a longer name with three dots."""
    assert rule(CSS, "#review-undo > .row")["flex-wrap"] == "wrap" and rule(CSS, "#review-undo > .row > .form")["flex"] == "1 1 100%"
    field = rule(CSS, "#review-panel .wrap-inner input")
    assert (field["padding-right"], field["text-overflow"], field["font-size"]) == ("32px", "ellipsis", "14px")
    assert rule(CSS, "#review-panel .wrap-inner") == {"padding": "0 12px"}
    # where everything stands under each other there is room for both on one line
    assert rule(CSS, "#review-undo > .row", STACK) == {"flex-wrap": "nowrap", "align-items": "end"}
    assert rule(CSS, "#review-undo > .row > .form", STACK) == {"flex": "1 1 auto"}


def test_a_list_to_choose_from_in_the_panel_closes_when_the_focus_leaves_it():
    """The page library leaves the choices of a list open over the panel when the Tab key or a press elsewhere takes the focus out of it. And the
    field of such a list shows the focus by its edge, as a field to type in does, without a second ring inside it: clear and not taken away, so that
    Windows still draws it where it chooses the colours itself."""
    assert rule(CSS, "#review-panel .block:not(:focus-within) .options") == {"display": "none"}
    assert rule(CSS, "#review-panel .wrap-inner input:focus-visible") == {"outline-color": "transparent"}
    assert rule(CSS, "#review-panel .options") == {"font-size": "14px", "line-height": "20px"}


def test_a_choice_that_was_refused_leaves_its_point_open():
    """A choice that the page refused (a question about a try-out document) stays pressed and is not saved, as its red line says. Its point then
    has no tick and is still to decide, as the foot counts it."""
    chosen, refused = '.decision-row:has(input:not([value="unresolved"]):checked)', ":has(.row-note.refused)"
    for part in (".ia-point-no", ".ia-point-no::after"):
        assert rule(CSS, f"{chosen}:not({refused}) {part}")
        assert not [head for head, _ in blocks(CSS)[""] if f"{chosen} {part}" in selectors(head)]
    assert rule(CSS, f".decision-row{refused} .ia-point-open") == {"display": "inline"}
    assert rule(CSS, f".decision-row{refused} .ia-point-decided") == {"display": "none"}


def test_the_press_that_closes_a_case_is_filled_once_every_point_is_decided():
    """While a point is open its button has an edge only, also while every open point is in view and nothing leads to the next one (data-open
    counts them, by the script of the page), and what is left stands at the foot; once none is left the line of what the close does stands
    there alone."""
    edged = rule(CSS, '#review-close:has(#review-next-point:not([data-open="0"])) > .row:first-child > button:not(#review-handled)')
    assert (edged["background"], edged["border"]) == ("var(--ia-surface)", "1px solid var(--ia-control)")
    assert rule(CSS, '#review-close:has(.case-closing[data-left="0"]) #review-left') == {"display": "none"}
    assert rule(CSS, "#review-panel:has(#review-place) #review-handled")["background"] == "var(--ia-surface)"      # the second way for a document


def test_the_table_of_a_comparison_gives_way_inside_its_cells():
    """The delivery date stands in the last column, and a table wider than its frame would cut it: a cell with a changed value breaks before
    the arrow, and two days, or the two values of a point that was not compared, stand under each other with the arrow under
    the number, so that the least width of the table is that of its longest words; the arrow stands beside the value of its own line, wherever
    that starts, as the two prices of merged lines may take two lines themselves. In a window under 1400 px the columns stand closer; the
    text of the first keeps its place under the head line. Under 1280 px, where the columns have no room for a number and a value beside
    each other's arrow, every changed value stands so, instead of in three crooked lines, and the head line gives its room to the switch."""
    assert rule(CSS, ".case-diff")["flex-wrap"] == "wrap" and rule(CSS, ".case-diff > :last-child") == {"flex": "1 1 0"}
    days = "td:not([colspan]) > .case-diff"
    assert rule(CSS, f"{days}:has(.is-long)") == {"flex-wrap": "nowrap"}
    assert rule(CSS, f"{days} > .case-no + div > .is-long > span") == {"position": "relative", "display": "block"}
    assert rule(CSS, f"{days} > .case-no + div > .is-long > wbr") == {"display": "none"}                # it would take a line between the two
    assert rule(CSS, f"{days} > .case-no + div > .is-long svg")["position"] == "absolute"
    narrow = "(max-width: 1399.98px)"
    assert rule(CSS, ".case-table thead th", narrow) == rule(CSS, ".case-table td", narrow) == {"padding-inline": "7px"}
    assert rule(CSS, ".case-table tr > :first-child", narrow) == {"padding-left": "10px"}
    small = "(max-width: 1279.98px)"
    assert rule(CSS, ".case-table thead th", small) == rule(CSS, ".case-table td", small) == {"padding-inline": "5px"}
    assert rule(CSS, f"{days}:has(> .case-no)", small) == rule(CSS, f"{days}:has(.is-long)")
    for part in (" > span", " > wbr", " svg"):
        assert rule(CSS, f"{days} > .case-no + div > .case-pair{part}", small) == rule(CSS, f"{days} > .case-no + div > .is-long{part}"), part
    assert rule(CSS, "#review-compare .case-compare:not(.is-only) > header > strong", small) == {"display": "none"}


def test_what_stands_under_a_point_in_a_column_keeps_its_own_height():
    """The page library gives the blocks of a row an equal share of it. In a column that is a share of the height, which would cut the last
    line of the longest one: the note "Opgeslagen." under the field of an address, which is longer than the text above it."""
    for block in ("#review-case .row.decision-row > .column", "#review-case .row.decision-help > *"):
        assert rule(CSS, block)["flex"] == "none", block


def test_the_way_to_the_message_leaves_the_line_of_the_foot_its_room():
    """While a point is open "Bericht bekijken" ends the line of what the close does, which was cut there: "Bij afsluiten: 2 wijzigingen, 1 vra…".
    With no way to the next open point beside the line above it, the link stands there, and the line has the whole width."""
    free = "#review-told:has(#review-next-point[hidden]) .case-closing[data-left=\"1\"]"
    assert rule(CSS, f"{free} > .ia-go") == {"bottom": "15px"} and rule(CSS, ".case-closing > .ia-go")["bottom"] == "-3px"        # one line of 18 px higher
    assert rule(CSS, f"#review-panel:has(.ia-outgoing) {free} > .case-does") == {"margin-right": "0"}


def test_the_line_after_a_close_and_the_answer_at_a_field_are_not_cut_by_round_corners():
    """The library gives each block round corners and cuts what goes past them: the letters at the start of the last line, and a line at its edge,
    which stood double above the line of the first point."""
    assert rule(CSS, "#review-case .row-note")["border-radius"] == "0"
    assert not [name for name in rule(look.PAGE_CSS, "#review-panel .case-after") if name.startswith("border")]


def test_the_press_that_closes_a_case_stands_still():
    """The foot has one height while a case is open: two lines under the button hold what is left, what the close does or the answer of a press,
    and a part that has nothing to say leaves its room. An answer that is longer than two lines stands above the button, where only the
    points give way, and gives the two lines back; once the buyer made his next choice the lines are there again for what it does."""
    lines = rule(CSS, "#review-told")
    assert (lines["height"], lines["flex"], lines["grid-template-rows"]) == ("36px", "none", "18px 18px")
    answer = rule(CSS, "#review-case + #review-close > #review-answer-row")
    assert (answer["height"], answer["margin"]) == (lines["height"], lines["margin"]) == ("36px", "10px 0 0")
    said = "#review-case + #review-close:has(#review-answer-text .prose p)"
    assert rule(CSS, f"{said}:not([data-said]) > #review-told") == {"display": "none"}
    long = rule(CSS, '#review-case + #review-close[data-said="long"] > #review-answer-row')
    assert (long["order"], long["height"]) == ("-1", "auto")
    assert rule(CSS, '#review-case + #review-close[data-said="read"] > #review-answer-row')["position"] == "absolute"        # a screen reader still finds it
    assert rule(CSS, ".case-closing")["-webkit-line-clamp"] == "2"
    assert rule(CSS, ".case-ended > footer")["padding"] == rule(CSS, "#review-close")["padding"] == "14px 20px"      # and the next case opens there
    assert rule(CSS, ".case-ended > footer > p")["min-height"] == "36px"


FOOT_HARNESS = """
    const text = { value: '' }, row = { clientHeight: 36, get scrollHeight() { return text.value.length > 90 ? 80 : 36; } };
    const foot = { dataset: {}, querySelector: () => ({ get textContent() { return text.value; } }) };
    const document = { getElementById: (id) => ({ 'review-close': foot, 'review-answer-row': row, 'review-case': {} })[id] };
    SCRIPT
    const state = () => say(foot.dataset.said || '');
"""


def test_the_answer_of_a_press_gives_way_to_the_next_choice():
    """A short answer stands in the two lines, a long one above the button; after the next choice neither. The same words again after another
    press stand there again."""
    said = played(script_between("const caseSaid = {", "  const caseOrders = "), FOOT_HARNESS + """
        caseFoot(); state();
        text.value = 'De zaak is nu: ter beoordeling.'; caseFoot(); state();
        caseSaidRead(true); state();
        caseSaidRead(false); state();
        text.value = 'x'.repeat(200); caseFoot(); state();
        caseSaidRead(true); state(); text.value = ''; caseFoot(); state();""")
    assert said == ["", "", "read", "", "long", "read", ""]


def test_the_answer_of_a_close_goes_when_the_buyer_does_what_it_asked_for():
    """A close refused while the fields of "Bericht aanpassen" are open says "sla uw bericht op of kies Annuleren": after either press the foot
    says again what a close does. The same refusal at the next close stands there again."""
    presses = script_between("    if (press.matches('#review-close > .row button", "    if (press.matches('.case-open-page')")
    said = played(script_between("const caseSaid = {", "  const caseOrders = ") + "const pressed = (press) => {\n" + presses + "  };", FOOT_HARNESS + """
        const at = (place) => ({ matches: (found) => found.includes(place), closest: (found) => (found.includes(place) ? {} : null) });
        text.value = 'Niet afgesloten: sla uw bericht op of kies Annuleren.'; caseFoot(); state();
        pressed(at('#review-own-acts')); state();
        pressed(at('#review-close > .row button')); state();
        pressed(at('.decision-help-field')); state();""")
    assert said == ["", "read", "", "read"]


def test_the_parts_above_the_points_keep_their_height_when_the_panel_is_full():
    """The parts of the panel stand under each other at their own height and the panel scrolls: a notice that gave way instead lost its last
    lines."""
    points = rule(CSS, "#review-case")
    assert (points["display"], points["grid-auto-rows"], points["align-content"], points["overflow-y"]) == ("grid", "max-content", "start", "auto")


def test_the_undo_stands_after_the_points_and_first_in_a_closed_case(tmp_path, madeup_out):
    """The undo of a write is seldom needed and four lines high: it stands where the points scroll and not at the foot, whose button it moved. A
    closed case opens again for it alone, and starts with it; its foot, which has no press to close, is there for the answer of the undo."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    ids = lambda part: [getattr(one, "elem_id", None) for one in getattr(part, "children", [])]          # noqa: E731
    [points] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "review-case"]
    [foot] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "review-close"]
    assert ids(points)[-3:] == ["review-case-recheck", "review-again", "review-undo"] and "review-undo" not in ids(foot)
    closed = "#review-close:not(:has(> .row:first-child > button))"
    open_for_it = "#review-panel:not(:has(#review-close > .row:first-child > button))"          # not a :has inside a :has, which the browser drops
    assert rule(CSS, f"{open_for_it} #review-case > #review-undo")["order"] == "-1"
    assert rule(CSS, "#review-case > #review-undo")["border-top"] == "1px solid var(--ia-hair)"
    assert rule(CSS, f"{closed} > #review-told") == {"display": "none"}
    assert rule(CSS, f"#review-case + {closed}:not(:has(#review-answer-text .prose p))") == {"display": "none"}


def test_the_answer_above_the_start_page_starts_where_the_page_under_it_starts():
    """After "Als afgehandeld noteren" the answer stands above the start page: with the same margin at its sides as the page, at each width, and
    as wide as the page, so that it takes one line where it can."""
    side = lambda text: text.split()[1]                                                                # noqa: E731
    answer = "#review-panel:not(:has(#review-case)) #review-close"
    for media in ("", "(max-width: 1319.98px)", NARROW):
        assert side(rule(CSS, answer, media)["padding"]) == side(rule(LAYOUT_CSS, ".ia-work", media)["padding"]), media
    assert rule(CSS, "#review-panel:not(:has(#review-case)) #review-answer-text .prose p") == {"max-width": "none"}


def test_the_rules_of_a_case_name_what_the_page_draws():
    """Every class of the comparison, the sentences and the answer of a close (case-...) that a style rule names is drawn by the page, by
    aid/review/case_view.py or by the script, so that no rule is left for a part that went."""
    named = {name for rules in blocks(CSS).values() for head, _ in rules for one in selectors(head) for name in re.findall(r"\.(case-[\w-]+)", one)}
    drawn = inspect.getsource(case_view) + inspect.getsource(page_module) + JS
    assert len(named) > 15 and [name for name in sorted(named) if name not in drawn and not name.startswith("case-col-")] == []


def test_the_script_of_a_case_keeps_to_its_own_names():
    """The scripts of all views run in one function: each name that this one declares starts with "case", and it draws no HTML of its own but
    the icons of the page."""
    declared = re.findall(r"^  (?:const|let) (\w+)", JS, flags=re.M)
    assert len(declared) > 15 and all(name.startswith("case") for name in declared) and len(set(declared)) == len(declared)
    assert "innerHTML" not in JS and "fetch(" not in JS and JS.count("insertAdjacentHTML") == JS.count("insertAdjacentHTML('afterbegin', caseIcons.") == 1
    for words_of in STRINGS.values():
        assert json.dumps({"openPage": words_of["open_page"], "pressPage": words_of["press_page"], "cases": words_of["review_cases"]}, ensure_ascii=False) in JS


def test_a_press_on_a_page_opens_it_in_a_tab_of_its_own(tmp_path, madeup_out):
    """The larger view of the page library drew a page four times smaller than the column does, so it never opens: the library offers none, and
    the press is stopped before the library hears it. It opens the picture of that page as the arrow in the head of its document does, also by
    the Enter key; the second click of a double click opens nothing more. The edge of a page falls outside its frame, so the keyboard's
    place on it is drawn inside the part in view."""
    page = build_app(deps(tmp_path, madeup_out))
    galleries = [block for block in page.blocks.values() if isinstance(block, gradio.Gallery)]
    assert [(one.allow_preview, one.buttons) for one in galleries] == [(False, [])] * 2 and "top-panel" not in CSS
    press = script_between("  document.addEventListener('click', (event) => {      // a press on a page", "  document.addEventListener('click', (event) => {\n    const block = ")
    opens = script_between("const casePageOpened = ", "const casePageInView = ")
    said = played(opens + press, """
        class Element { constructor(place) { this.place = place; } closest(asked) { return asked.split(', ').includes(this.place) ? this : null; } querySelector() { return { src: 'page-2.webp' }; } }
        const window = { open: (...given) => say(given) };
        let heard; const document = { addEventListener: (name, listener, down) => { if (name === 'click' && down === true) heard = listener; } };
        SCRIPT
        for (const [place, detail] of [['#review-documents .gallery-item', 1], ['#review-documents .gallery-item', 0], ['#review-documents .gallery-item', 2], ['#overview-case-pages .gallery-item', 1], ['label', 1]]) {
          let stopped = 0; heard({ detail, target: new Element(place), preventDefault() { stopped += 1; }, stopImmediatePropagation() { stopped += 1; } }); say(stopped); }""")
    opened = ["page-2.webp", "_blank", "noopener"]
    assert said == [opened, 2, opened, 2, 2, opened, 2, 0]             # the pages of a case file on "Overzicht" too
    ring = rule(CSS, "#review-documents .doc-view .thumbnail-lg:focus-visible::after")
    assert ring["outline"] == "2px solid var(--ia-ring)" and ring["position"] == "absolute" and float(ring["inset"].rstrip("%")) > 4.5


LINE_HARNESS = """
    const scrollTo = (at) => { frame.scrollTop = at; listeners.scroll?.({ target: frame }); };
    let chosen = 'a', points = [], loaded = true, listeners = {};
    const picture = () => ({ src: chosen, get complete() { return loaded; }, naturalWidth: 1241, loading: 'lazy' });
    let pictures = [picture(), picture()];
    const frame = { isConnected: true, scrollTop: 0, clientHeight: 300, querySelector: () => pictures[0], querySelectorAll: () => pictures, matches: () => true };
    const other = { ...frame, scrollTop: 50 };
    const row = (evidence, { drawn = true, required = true, decided = false } = {}) => ({ matches: () => required, querySelector: (what) =>
      what === '.ia-point-head' || what === 'fieldset input' ? drawn : what.includes('.row-note') ? decided : evidence && { dataset: { evidence: JSON.stringify(evidence) } } });
    const document = { querySelectorAll: () => points, querySelector: (what) => what.includes('case-of') ? { dataset: { case: chosen } } : what.includes('order') ? frame : other,
      addEventListener: (name, listener) => { listeners[name] = listener; } };
    const selectedCase = () => chosen, lineCentred = (scroll, page, box) => { say([pictures.indexOf(page) + 1, box]); scroll.scrollTop = 400; };
    SCRIPT
"""


def lined(asked: str) -> list:
    script = script_between("const casePages = ", "  const casePageOpened = ") + script_between("let caseLine = {", "  // \"Opnieuw controleren\" asks the server first")
    return played(script + script_between("  document.addEventListener('scroll', (event) => {\n    const scroll = event.target;", "  window.addEventListener('resize', () => { caseFoot"),
                  LINE_HARNESS + asked)


def test_a_case_opens_with_both_documents_at_the_line_of_its_first_open_point():
    """As the press "Toon" of that point does, by the same measure (lineCentred of the page's script), once the points and the pages up to the line
    are in, and once for a case; a document without a line for that point stays at its top. A decided point is passed over."""
    first, second = [["order", 1, [0, .1, 1, .2]]], [["order", 2, [0, .4, 1, .5]]]
    said = lined(f"""
        points = [row({json.dumps(first)}, {{ decided: true }}), row({json.dumps(second)}, {{ drawn: false }})]; caseLined(); say('points on their way');
        points = [row({json.dumps(first)}, {{ decided: true }}), row({json.dumps(second)})]; loaded = false; caseLined(); say(pictures.map((one) => one.loading).join());
        say(other.scrollTop); loaded = true; caseLined(); caseLined(); say('once');
        chosen = 'b'; points = [row(null)]; caseLined(); say(frame.scrollTop);""")
    assert said == ["points on their way", "eager,eager", 0, [2, [0, .4, 1, .5]], "once", 0]
    # a point that he may leave open, "Geen e-mailadres van de leverancier", is passed over too, unless nothing else is left
    free = f"row({json.dumps(first)}, {{ required: false }})"
    assert lined(f"points = [{free}, row({json.dumps(second)})]; caseLined();") == [[2, [0, .4, 1, .5]]]
    assert lined(f"points = [row({json.dumps(second)}, {{ decided: true }}), {free}]; caseLined();") == [[1, [0, .1, 1, .2]]]
    assert "lineCentred(scroll, image, box)" in look.PAGE_JS and look.PAGE_JS.count("const lineCentred = ") == 1
    lines = script_between("const caseLined = ", "  // \"Opnieuw controleren\" asks the server first")
    assert "focus" not in lines and "scrollIntoView" not in lines and "ia-active-mark" not in lines                # nothing else moves


def test_a_buyer_who_scrolls_meanwhile_is_not_pulled_back():
    """The pages of a scan take a moment: a document that the buyer scrolled in that moment stays where he put it. A scroll of the case before
    this one, whose pages stood in the same frame, counts for that case alone."""
    evidence = json.dumps([["order", 1, [0, .1, 1, .2]]])
    assert lined(f"loaded = false; points = [row({evidence})]; caseLined(); scrollTo(90); loaded = true; caseLined(); say(frame.scrollTop);") == [90]
    said = lined(f"""loaded = false; points = [row({evidence})]; caseLined(); scrollTo(90);
        chosen = 'b'; pictures = [picture()]; loaded = true; caseLined(); say(frame.scrollTop);""")
    assert said == [[1, [0, .1, 1, .2]], 400]


def test_the_arrow_keys_go_through_the_choices_of_a_point():
    """The page library gives each word of a choice a name of its own, so that the browser does not see one group: the script gives each
    point one stop of the Tab key, and the arrow keys, Home and End go through its words. They choose nothing: a choice is saved at once,
    and Space makes it."""
    keys = JS[JS.index("const caseStops = "):JS.index("const caseLaidOut = ")]
    assert "tabIndex" in keys and all(key in JS for key in ("ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp", "Home", "End"))
    moved = JS[JS.index("ArrowRight"):][:400]
    assert ".focus()" in moved and ".click()" not in moved and "caseStops();" in JS


def test_a_screen_reader_hears_which_point_a_choice_is_of_and_which_page_a_press_opens():
    """The page library names the choices of every point by a text beside them, which is no name to a screen reader, and each picture of
    a page "Thumbnail 1 of 1", in English and for both documents. The script names them by what stands on the page: the group by the
    word above the choices with the number and the heading of the point, the picture by its document and its page."""
    named = JS[JS.index("const caseName = "):JS.index("const caseLaidOut = ")]
    assert all(part in named for part in ("fieldset", ".ia-point-no", ".ia-point-head strong", "aria-label", ".gallery-item", "pressPage"))
    assert "caseNamed();" in JS[JS.index("const caseLaidOut = "):][:320]
    for words_of in STRINGS.values():
        assert json.dumps(words_of["press_page"], ensure_ascii=False) in JS
    # the pages of a case file on "Overzicht" too: their caption holds the file and, where there are more, the number of the page
    said = played(script_between("const caseName = ", "const caseNamed = ") + script_between("const caseNamed = ", "let caseKept = "), """
        const caseWords = { nl: { pressPage: '{name}, pagina {n}' } }, reviewLanguage = () => 'nl';
        const page = (alt) => ({ querySelector: () => ({ alt }), getAttribute: () => 'Thumbnail 1 of 2', setAttribute: (_, name) => say(name) });
        const document = { querySelectorAll: (what) => what.startsWith('#overview-case-pages') ? [page('$1.pdf'), page('bev (2).pdf (2/12)')] : [] };
        SCRIPT
        caseNamed();""")
    assert said == ["$1.pdf, pagina 1", "bev (2).pdf, pagina 2"]
    # the case list too, whose label stays in the language in which the page was made; every other group of choices of the page takes
    # the text above it, in the page's own script
    assert "'fieldset#review-case-list'" in named and "caseWords[reviewLanguage()].cases" in named
    others = look.PAGE_JS[look.PAGE_JS.index("const named = "):look.PAGE_JS.index("const railNames = ")]
    assert "'fieldset:not([aria-label])'" in others and "'aria-labelledby'" in others


def test_another_case_opens_at_the_first_line_of_its_documents():
    """The frames of the documents and the panel stay as the case changes, and with them how far the buyer had scrolled in the case before. Where
    that case stood on its comparison its documents were off the screen, and a frame off the screen takes no scroll and comes back with the
    old one, so the documents are put on the screen first."""
    picked = JS[JS.index("if (now && caseChosen.of !== now) {"):JS.index("const drawn = frame.querySelector('.case-view');")]
    assert "view: 'documents' };" in picked and "'#review-documents .grid-wrap, #review-case'" in picked and ".scrollTop = 0" in picked
    assert picked.index("frame.dataset.view = 'documents';") < picked.index(".scrollTop = 0")
    assert "caseFromTop();" in picked                                        # and the page, where that scrolls


def test_the_list_finds_the_open_case_once_its_place_has_the_width_it_keeps():
    """Under 1100 px the strip of the cases gets its place beside its title once the case stands on the screen, a moment after the choice.
    Brought into view at the choice, the case was cut or out of view in the strip from the second visit on. So the list looks for it when
    the case comes, once for each case and again after a visit to the start page."""
    assert played(script_between("  let caseListed = ", "  const caseLaidOut = "), """
        let chosen, open; const document = { getElementById: () => (open ? {} : null) }, selectedCase = () => chosen, caseInList = () => say(chosen);
        SCRIPT
        for (const step of [['a', false], ['a', true], ['a', true], ['b', true], [undefined, true], ['b', true], ['b', false], ['b', true]]) { [chosen, open] = step; caseFound(); }""") == ["a", "b", "b"]
    assert "caseViewed(); caseFound();" in JS and JS.count("caseInList();") == 2          # that, and a window that changes its size
    assert "if (!chosen && reviewShown) {\n      box.scrollTop = 0;\n      box.scrollLeft = 0; " in look.PAGE_JS          # and the start page has the list from its beginning


def test_another_case_of_the_order_opens_here_or_is_found_on_the_overview():
    """The link of a point or a notice that names another case: a case that waits for the buyer opens; a closed one is no longer in the list,
    so the tab "Overzicht" opens and seeks its order, also when its parts come in only then."""
    script = script_between("const caseSought = ", "  let caseLeft = ''")
    assert played(script, """
        let field = null; class Event { constructor(name) { this.name = name; } }
        const input = { value: '250107_20261112T090000', closest: () => ({ click: () => say('opened') }) };
        const document = { querySelectorAll: () => [input], querySelector: () => field };
        const placeOpened = (place) => say(place), carrierPressed = (one) => { say(one); return one.startsWith('#'); };
        const setTimeout = (next, wait) => { if (!field) field = { value: '', dispatchEvent: (event) => say([event.name, field.value]) }; next(); };
        SCRIPT
        caseOther('250107_20261112T090000'); caseOther('253119_20261223T150800');""") == [
        "opened", "overzicht", ["input", "253119"], 'button[data-overview="search"]', "#overview-find-go"]          # the press beside the field, or today's
    assert "press.matches('.ia-other-case [data-ia-go]')" in JS


def test_an_answer_of_a_close_is_not_left_above_a_narrow_window():
    """Under 860 px the page itself scrolls. After a press on "Zaak afsluiten" far down in it the answer stood out of view above the window, so
    the page goes to its first line, as for a case that opens."""
    answered = script_between("const caseAnswered = ", "  const caseRead = ")
    assert "if (found.matches('.case-ended')) caseFromTop();" in answered
    assert "getElementById('review-case')) && !startLeft" in answered           # a press that leads back to the start page takes the answer of its case along
    assert played(script_between("const caseFromTop = ", "  const caseInList = "), """
        const page = { scrollTop: 300 }, document = { getElementById: () => ({ closest: () => page }) };
        SCRIPT
        caseFromTop(); say(page.scrollTop);""") == [0]


def test_the_case_on_screen_is_brought_into_view_in_the_list():
    """"Volgende zaak openen" opens the oldest case, which can stand out of view in the list where the buyer had scrolled to a later one. Only the
    list scrolls for it, and not at all for a case that is in view: in the strip sideways, until the case before it starts at the edge or, where
    the two do not fit, the case itself; and in the list beside the case downwards, until it stands in the middle."""
    assert played(script_between("const caseInList = ", "  const caseViewed = "), """
        const box = (left, top, width, height) => ({ left, top, right: left + width, bottom: top + height });
        const strip = box(200, 0, 600, 46), low = box(200, 0, 300, 46), beside = box(0, 60, 250, 500);
        let list; const document = { getElementById: () => list };
        SCRIPT
        for (const [item, before, frame] of [[box(1000, 0, 190, 46), box(810, 0, 190, 46), strip], [box(1000, 0, 190, 46), box(810, 0, 190, 46), low], [box(100, 0, 190, 46), null, strip],
                                            [box(0, 900, 250, 46), box(0, 854, 250, 46), beside], [box(400, 0, 190, 46), box(210, 0, 190, 46), strip]]) {
          const label = { getBoundingClientRect: () => item, previousElementSibling: before && { getBoundingClientRect: () => before } };
          list = { scrollLeft: 0, scrollTop: 0, getBoundingClientRect: () => frame, querySelector: () => ({ closest: () => label }) };
          caseInList(); say([list.scrollLeft, list.scrollTop]); }""") == [[610, 0], [800, 0], [-100, 0], [0, 613], [0, 0]]


UNSEEN_HARNESS = """
    const rect = (top, bottom) => ({ getBoundingClientRect: () => ({ top, bottom }) });
    const row = (heading, choice) => ({ querySelector: (what) => what === 'fieldset' ? rect(choice - 36, choice) : rect(heading, heading + 24) });
    let rows = [], panel = [78, 657], foot = 657;
    const document = { getElementById: (id) => id === 'review-case' ? { ...rect(...panel), closest: () => rect(0, 768) } : rect(foot, 768) };
    const openPoints = () => rows;
    SCRIPT
    const unseen = (...given) => { rows = given.map((one) => row(...one)); say(openPointsUnseen().map((one) => rows.indexOf(one))); };
"""


def test_the_way_to_the_next_open_point_shows_only_while_one_is_out_of_view():
    """A press that leads to a point on screen is one more thing to read. A point is in view with its heading and its choices, in the part of the
    panel that scrolls; where the page scrolls, between the top of the window and the foot of the case. The press goes to an open point
    that is out of view, and the count of all open points stays for the button above it."""
    script = look.PAGE_JS[look.PAGE_JS.index("const openPointsUnseen = "):look.PAGE_JS.index("const clearEvidence = ")]
    assert played(script, UNSEEN_HARNESS + """
        unseen([90, 230], [280, 420]); unseen([90, 230], [560, 700]); unseen([40, 180], [280, 420]);
        panel = [158, 900]; foot = 335; unseen([170, 310], [360, 500]);""") == [[], [1], [0], [1]]
    navigate = look.PAGE_JS[look.PAGE_JS.index("const navigateReview = "):look.PAGE_JS.index("const lineCentred = ")]
    assert "next.hidden = openPointsUnseen().length === 0;" in navigate and "next.dataset.open = open;" in navigate
    assert "const points = openPointsUnseen();" in look.PAGE_JS
    follows = look.PAGE_JS[look.PAGE_JS.index("let navigationDue = false;"):][:700]
    assert "requestAnimationFrame" in follows and "'scroll', navigateSoon" in follows and "'resize', navigateSoon" in follows      # and by no timer


# --- the check of a case again ---

def test_a_check_again_that_opens_a_second_case_is_asked_first(tmp_path, madeup_out, monkeypatch):
    """"Opnieuw controleren" of a case in which something was decided opens a second one beside it, so the page asks first, with the sentence and
    the two answers of the tables of the start page. A case that the new one replaces needs no question: the script then goes on by itself.
    A value that no browser sends, and a case that cannot be read, go on too: the check itself says what is wrong with them."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    asked = lambda case_id: called(page, "case_again_asked", case_id)["review-again"]          # noqa: E731
    assert bound(page, "case_again_asked") == ([("review-again", "click")], ["Zaak"], ["review-again"])
    assert 'data-goes="1"' in asked(c.case_id) and f'data-case="{c.case_id}"' in asked(c.case_id) and words(asked(c.case_id)) == ""
    decide(c, "RI1", "keep")
    question = asked(c.case_id)
    assert words(question) == "Inkooporder 250107 opnieuw controleren? Dat opent een tweede zaak. De eerste blijft staan. Annuleren Opnieuw controleren"
    assert words(question, "en") == "Check purchase order 250107 again? That opens a second case. The first one stays. Cancel Check again"
    assert re.findall(r'data-act="([\w-]+)"', question) == ["again-no", "again-yes"] and "data-goes" not in question
    for other in (None, "", [], "../elsewhere", "no-such-case"):
        assert 'data-goes="1"' in asked(other), other
    monkeypatch.setattr("time.time_ns", lambda: 1_798_906_920_317_629_900)                  # a clock that steps seldom, as on Windows before Python 3.13
    first = re.search(r'data-at="(\d+)"', asked(c.case_id))[1]
    assert first != re.search(r'data-at="(\d+)"', asked(c.case_id))[1]                      # so that the page sees the same question asked twice


AGAIN_HARNESS = """
    class CustomEvent { constructor(name) { this.name = name; } }
    class Element { closest(asked) { return asked === '#review-case-recheck' ? this : null; } }
    let answer = null, chosen = 'a', heard; const attributes = {};
    const block = { querySelector: () => answer, querySelectorAll: () => [{ dispatchEvent: (event) => say(event.name) }], scrollIntoView() {}, getAttribute: (name) => attributes[name] ?? null,
      setAttribute: (name, value) => { attributes[name] = value; }, removeAttribute: (name) => { delete attributes[name]; } };
    let start = false;
    const document = { getElementById: (id) => id === 'review-again' ? (start ? null : block) : id === 'review-none' ? (start ? {} : null) : { focus: () => say('link') }, addEventListener: (name, listener) => { heard = listener; } };
    const selectedCase = () => chosen, press = () => { let stopped = false; heard({ target: new Element(), preventDefault() {}, stopImmediatePropagation() { stopped = true; } }); if (!stopped) say('checked'); };
    const carrierPressed = () => press();
    const answers = (at, of, goes) => { answer = { dataset: { at, case: of, ...(goes && { goes: '1' }) }, querySelector: () => ({ focus: () => say('cancel') }) }; caseAgainAsked(); say(attributes['data-put'] ? 'away' : 'asked'); };
    SCRIPT
"""


def again_played(asked: str) -> list:
    return played(script_between("const caseAgain = {", "  // The foot: the answer of the last press")
                  + script_between("  document.addEventListener('click', (event) => {\n    const block = ", "  document.addEventListener('click', (event) => {\n    if (!(event.target"),
                  AGAIN_HARNESS + asked)


def test_a_check_again_waits_for_its_answer_and_goes_on_without_one_where_nothing_is_lost():
    """The press goes to the server first and not to the handler of the page. A question takes the keyboard to "Annuleren" and stands in the place of
    the press; "Annuleren" puts the press back with the keyboard on it, "Opnieuw controleren" lets it through once. Without a question it is let
    through at once. A question of a case that is no longer on screen is away, also once the buyer comes back to that case, from another one or
    from the start page, where the panel holds no question at all; a list that is drawn again, with no choice for a moment, puts nothing away. An answer that was seen does nothing
    twice."""
    assert again_played("press(); answers('1', 'a'); caseAgainAsked(); caseAgainAnswered(false); say(attributes['data-put']);") == ["case-again", "cancel", "asked", "link", "1"]
    assert again_played("press(); answers('1', 'a'); caseAgainAnswered(true); press();") == ["case-again", "cancel", "asked", "link", "checked", "case-again"]
    assert again_played("press(); answers('1', 'a', true); caseAgainAsked();") == ["case-again", "checked", "asked"]
    assert again_played("answers('1', 'b'); answers('2', 'b', true);") == ["away", "away"]
    assert again_played("press(); answers('1', 'a'); chosen = 'b'; caseAgainAsked(); chosen = 'a'; caseAgainAsked(); say(attributes['data-put']);")[-1] == "1"
    assert again_played("press(); answers('1', 'a'); chosen = null; caseAgainAsked(); chosen = 'a'; caseAgainAsked(); say(attributes['data-put'] ?? 'asked');")[-1] == "asked"
    assert again_played("press(); answers('1', 'a'); chosen = null; start = true; caseAgainAsked(); chosen = 'a'; start = false; caseAgainAsked(); say(attributes['data-put']);")[-1] == "1"
    assert again_played("press(); answers('1', 'a'); caseAgainAnswered(false); press(); answers('2', 'a');")[-2:] == ["cancel", "asked"]
    assert "attributeFilter: ['class', 'data-at']" in JS                       # the page library changes that name alone when the same question comes again


def test_the_check_of_a_case_again_is_a_quiet_link_and_a_button_for_a_failed_case():
    """It stands in words after the last point, 24 px high, where a round arrow stood in the corner; a failed case has no points and this is what the
    buyer does with it, so it is a button with an edge under the text that says what went wrong. The question takes its place."""
    link = rule(CSS, "#review-case > #review-case-recheck")
    assert (link["min-height"], link["border"], link["background"], link["justify-self"]) == ("24px", "0", "none", "start") and "position" not in link
    failed = rule(CSS, "#review-case:has(> #review-failed) > #review-case-recheck")
    assert (failed["min-height"], failed["border"]) == ("36px", "1px solid var(--ia-control)")
    assert rule(CSS, "#review-case:has(> #review-again:not([data-put]) .ia-notice) > #review-case-recheck") == {"display": "none"}
    assert rule(CSS, "#review-again[data-put]") == rule(CSS, "#review-again:not(:has(.ia-notice))") == {"display": "none"}


def test_a_press_that_shows_a_point_brings_the_documents_back():
    """"Toon" under a point leads to its line in the documents, also from the comparison, which stood in their place."""
    show = look.PAGE_JS[look.PAGE_JS.index("evidenceCase = selectedCase();"):look.PAGE_JS.index("showMarkedLine(frame, page, box, button,")]
    assert "caseDocumentsShown();" in show and "const caseDocumentsShown = () => { caseChosen = { of: selectedCase(), view: 'documents' };" in JS


def test_the_way_back_to_the_overview_opens_the_view_the_buyer_had():
    """While a case is open no view of the list is the current one; which one was last chosen stands on #review-work."""
    block = JS[JS.index("const caseOverview"):JS.index("let caseLeft")]
    assert "one.dataset.iaView === work.dataset.iaOverview" in block and "|| views[0]" in block and "aria-current" not in block


def test_no_box_stands_round_the_points_while_the_page_fills_them():
    assert rule(CSS, "#review-panel .wrap.generating") == {"display": "none"}


def test_figures_of_one_width_are_not_used_for_values_that_can_be_a_date():
    """Among figures of one width the strokes of a date are as wide as a figure."""
    assert "font-variant-numeric" not in rule(CSS, ".case-table td")
    assert "font-variant-numeric" not in rule(CSS, ".decision-what .ia-point-value > strong")


def test_a_point_about_a_line_that_one_side_lacks_is_headed_by_the_line():
    """The field of such a point is that a line is there. "Regel aanwezig, regel 3" as its heading said the opposite of the reason under
    it ("Kon niet in de winkelwagen worden geplaatst")."""
    row = FlagRow(item_id="RI1", field="line_presence", line="3", po_value="KM-2003", doc_value="", po_source="", doc_source="", thumbnail=None,
                  reason="could not be placed in the cart")
    assert "<strong>Regel 3</strong>" in page_module._point_html(row, "nl", 1) and "<strong>Line 3</strong>" in page_module._point_html(row, "en", 1)
    bare = row.model_copy(update={"line": ""})
    assert "<strong>Regel</strong>" in page_module._point_html(bare, "nl", 1)


def test_the_english_page_has_one_word_for_a_point_and_one_for_an_article():
    """The Dutch page says "punt" and "artikel" everywhere. The English one said "item" for both, beside "Next open point" and
    "Article prices": no text of the page says it but "item code" (artikelcode), the folder Sent Items of Outlook, and the reason of
    a cart that the assistant paired by its items, whose words the webshop bar shares."""
    kept = {"reason:PO chosen by the items in the cart"}
    english = {key: re.sub(r"\{\w+\}|item codes?|sent items", "", text, flags=re.I) for key, text in STRINGS["en"].items() if isinstance(text, str) and key not in kept}
    assert [key for key, text in english.items() if re.search(r"\bitems?\b", text, re.I)] == []
    for module in (page_module, price_review):                       # and the few words of "Prijslijst" that stand beside their code
        assert not re.search(r"issing items|Item / supplier", inspect.getsource(module)), module.__name__
