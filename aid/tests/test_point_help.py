"""Tests of the help that stands beside a point on the tab "Beoordelen" (package P31, part 12c of its plan, rows 4.14, 4.28, 4.38 and
4.57 of the table of its design): beside a point "price above threshold" the other prices of its article, from the versions of the
order, the list "In Exact invoeren" and the tab "Prijslijst"; beside a point "no lead time known for the supplier" and one "no address
for the supplier" a field and one press that save the supplier's lead time or e-mail address into the settings, as the settings tab
saves them (aid/review/point_help.py, and the decision rows of aid/review/page.py); and a label of its own for a run that was cut off.
Made-up data only: the made-up set, made-up price lists and made-up settings files. No AI service and no network."""
import codecs
import json
import os
import re
from datetime import date, datetime
from html import escape, unescape
from pathlib import Path
from types import SimpleNamespace

import gradio
import pytest
from gradio.context import LocalContext

from aid.execution.by_hand import mark
from aid.execution.ops import WriteOp
from aid.execution.writer import PreparedWriter
from aid.messaging import SentRecord, record_sent
from aid.pipeline import CUT_OFF, UNADDRESSED, CaseResult, run_case
from aid.pricelist import ARTICLES_FILE, ARTICLES_FOLDER, store_current
from aid.review import point_help
from aid.review.app import FlagRow, build_app, load_case_view, page_rows
from aid.review.i18n import STRINGS, reason_label
from aid.review.page import _literal
from aid.schema import DocLine, DocValue
from aid.sources.upload import open_upload_case
from aid.tests.conftest import SETTINGS
from aid.tests.helpers import EXPORT_COLUMNS, confirmation_again, filed_on, newer_po
from aid.tests.test_pricelist import ARTICLE_COLUMNS, articles
from aid.tests.test_review import NOW, after_the_press, decide, items, run, sender_case, sending_page, shown_state

NL, EN = STRINGS["nl"], STRINGS["en"]
ODD_NAME = "Acme *B* <i>x</i> [l](http://e.example) & Co"          # a supplier's name with marks that Markdown and HTML would read
S07_SENDER = "verkoop@s07.example.com"
NO_DASH = re.compile("[\u2013\u2014]")                               # the page's words have no en dash and no em dash
# What the aid knows of article KM-0701 of order 250107 in the world of other_prints, oldest first: the price, its day, where it comes
# from and the detail of that (the version, the file, none).
EXPECTED = [("12.50", date(2026, 10, 19), "order", "1"), ("14.00", date(2026, 10, 19), "order", "3"),
            ("12.80", date(2026, 10, 25), "look", "orders.csv"), ("11.90", date(2026, 11, 2), "list", "artikelen.csv"),
            ("12.70", date(2026, 11, 4), "ticked", ""), ("13.00", date(2026, 11, 6), "seen", "3"), ("13.00", None, "list_now", "")]


# --- the worlds of the tests ---

def two_versions(tmp_path, madeup_out, **values):
    """The page of this PC with MU07's purchase order in two versions, 12,50 and 13,20 (version 2), and the case of a confirmation
    that quotes version 2 and asks 14,00: one point, "price above threshold", on line 1, whose order price is 13,20. Both versions
    print the date 19 October 2026; the store filed them on 20 and 21 October. Returns (the settings file, the Deps, the page, the
    case)."""
    path, d, page, _ = sending_page(tmp_path, madeup_out, **values)
    d.store.add(newer_po(tmp_path / "MU07_po_v2.pdf", "MU07", 2, {"1": "13.20"}))
    filed_on(d.store, "250107", "v1", datetime(2026, 10, 20, 9, 0))
    filed_on(d.store, "250107", "v2", datetime(2026, 10, 21, 9, 0))
    again = confirmation_again(tmp_path / "MU07_conf_again.pdf", "MU07", {"1": "14.00"}, quoted=2)
    case = open_upload_case(d.settings.cases_root, [again], "250107", "confirmation", NOW)
    assert [(item.reason, item.field) for item in run_case(case, d).review_items] == [("price above threshold", "price")]
    return path, d, page, case


def other_prints(tmp_path, d) -> None:
    """What the aid knows of article KM-0701 of S07's order 250107 besides the two versions the case was compared with: a third
    version filed after the case ran (14,00, it prints the date of the first), a look from an export (12,80, filed on 25 October), the
    stored export of the supplier's articles (11,90, stored on 2 November), and two article prices entered on the list "In Exact
    invoeren" by price lists of S07: 12,70 ticked by the buyer on 4 November and 13,00 seen in version 3 on 6 November."""
    root = d.settings.cases_root
    d.store.add(newer_po(tmp_path / "MU07_po_v3.pdf", "MU07", 3, {"1": "14.00"}))
    columns = [*EXPORT_COLUMNS, "supplier"]
    lines = [",".join(columns), "250107,1,KM-0701,Artikel KM-0701,6,st,12.80,1,2026-11-30,S07", "250107,2,KM-0702,Artikel KM-0702,3,st,55.00,1,2026-11-30,S07"]
    (tmp_path / "orders.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    d.store.from_export(tmp_path / "orders.csv", {column: column for column in columns})
    filed_on(d.store, "250107", "e1", datetime(2026, 10, 25, 9, 0))
    store_current(root, articles(tmp_path / "artikelen.csv", [["KM-0701", "Klephuis", "11,90"]]), ARTICLE_COLUMNS, True,
                  datetime(2026, 11, 2, 9, 0), "S07")
    for price, listed, marked, how, by in (("12.70", "20261104T090000", datetime(2026, 11, 4, 10, 0), "entered", "buyer"),
                                          ("13.00", "20261106T090000", datetime(2026, 11, 6, 10, 0), "seen", "version 3")):
        prepared_price(root, price, listed, marked, how, by)


def prepared_price(root: Path, price: str, listed: str, marked: datetime, how: str | None = None, by: str = "buyer", supplier: str = "S07") -> str:
    """An article price of KM-0701 that the price list of `supplier` (made on `listed`, "20261104T090000") prepared on the list "In
    Exact invoeren", marked `how` ("entered", "seen" or "dropped") at `marked`; not marked when `how` is None. Returns its entry id."""
    prepared = root / "prepared"
    entry = PreparedWriter(prepared).apply(WriteOp(kind="article_price", po_number="", version=None, article_code="KM-0701", new_value=price),
                                           f"pricelist_{supplier}_{listed}", "P01", {}, marked)
    assert how is None or mark(prepared, [entry.entry_id], how, marked, by=by) == 1
    return entry.entry_id


def earlier_of(d, case, supplier: str = "S07", item_id: str = "RI1") -> point_help.History:
    """The history that help_of gives the point of the case, as the page's show gives it."""
    view = load_case_view(case, d.store)
    return point_help.help_of(case, view.flags + view.uncompared, supplier, d.store, d.settings.cases_root).earlier[item_id]


# --- row 4.14: the other prices of the article beside a point "price above threshold" ---

def test_the_reasons_that_get_help_are_those_of_the_routing_and_the_pipeline():
    """The help goes by the reasons as the routing and the pipeline write them: a price above the threshold (R05), a delivery date
    beyond what the aid may take over when no lead time is known (R03), and the question that has no address to go to."""
    assert point_help.PRICE_POINT == "price above threshold" and point_help.NO_LEAD_TIME == "no lead time known for the supplier"
    assert point_help.NO_ADDRESS == UNADDRESSED == "no address for the supplier"
    assert [point_help.kind_of(reason) for reason in ("price above threshold", "no lead time known for the supplier", "no address for the supplier",
                                                       "different", "", "new supplier")] == ["history", "lead_time", "address", None, None, None]


def test_the_other_prices_of_the_article_come_from_the_order_the_list_and_the_price_list(tmp_path, madeup_out):
    """Row 4.14. The point "price above threshold" on line 1 (KM-0701, order price 13,20 in version 2) has the prices that the aid
    knows of the article, oldest first, each with its day and where it comes from: the other versions of the order in the store (not
    the one the case was compared with) by the date they print, a look from an export by the day the store filed it and the name of
    the export, the supplier's purchase price of the stored export of articles (the tab "Prijslijst") with the day it was stored and
    the name of its file, the article prices that the list "In Exact invoeren" holds as entered or seen with the day of the mark, and
    last the supplier's price as the aid knows it now, which is the stored price with the entered prices laid over it, when that is
    another price. A price that was only prepared, one the buyer dropped and one that another supplier's list entered are none of
    these."""
    path, d, page, case = two_versions(tmp_path, madeup_out)
    other_prints(tmp_path, d)
    root = d.settings.cases_root
    prepared_price(root, "13.50", "20261108T090000", datetime(2026, 11, 8, 9, 0), "dropped")                          # dropped: never entered
    prepared_price(root, "13.60", "20261108T090100", datetime(2026, 11, 8, 9, 1))                                      # prepared, still open
    prepared_price(root, "13.70", "20261108T090200", datetime(2026, 11, 8, 9, 2), "entered", supplier="S01")          # another supplier's list
    history = earlier_of(d, case)
    assert [(one.price, one.day, one.source, one.detail) for one in history.entries] == EXPECTED and history.left_out == 0
    assert point_help.History((), 0) == ((), 0) and point_help.Earlier._fields == ("price", "day", "source", "detail")
    assert [(one.price, one.source) for one in earlier_of(d, case, "S01").entries if one.source not in ("order", "look")] == [("13.70", "ticked")]


def test_the_version_the_case_was_compared_with_is_not_among_the_other_prices(tmp_path, madeup_out):
    """The price of the version the case was compared with is the value the point shows already ("Inkooporder 13,20"); the other
    prints are the other versions, whichever came before or after it, and a look from an export of the same order."""
    path, d, page, case = two_versions(tmp_path, madeup_out)
    other_prints(tmp_path, d)
    assert [(one.source, one.detail) for one in earlier_of(d, case).entries if one.source in ("order", "look")] == [
        ("order", "1"), ("order", "3"), ("look", "orders.csv")]


def test_a_print_with_the_article_on_several_lines_is_read_by_the_line_of_the_point_and_per_its_basis(tmp_path, madeup_out):
    """A print that holds the article on one line gives its price; one that holds it on several gives the price of the line that has
    the point's line number (line 1) and none when no line has it (two deliveries of one article tell no line from another across
    prints); a price per 100 is shown per the basis of the point, per 1."""
    path, d, page, case = two_versions(tmp_path, madeup_out)
    columns = [*EXPORT_COLUMNS, "supplier"]
    for name, day, rows in (("a.csv", 25, ["250107,1,KM-0701,Artikel,6,st,12.80,1,2026-11-30,S07", "250107,3,KM-0701,Artikel,2,st,13.10,1,2026-12-14,S07"]),
                            ("b.csv", 26, ["250107,2,KM-0701,Artikel,6,st,12.90,1,2026-11-30,S07", "250107,3,KM-0701,Artikel,2,st,13.10,1,2026-12-14,S07"]),
                            ("c.csv", 27, ["250107,1,KM-0701,Artikel,6,st,1250.00,100,2026-11-30,S07", "250107,2,KM-0702,Artikel,3,st,55.00,1,2026-11-30,S07"])):
        (tmp_path / name).write_text("\n".join([",".join(columns), *rows]) + "\n", encoding="utf-8")
        d.store.from_export(tmp_path / name, {column: column for column in columns})
        filed_on(d.store, "250107", f"e{len(d.store.snapshots('250107'))}", datetime(2026, 10, day, 9, 0))
    assert [(one.price, one.day, one.detail) for one in earlier_of(d, case).entries if one.source == "look"] == [
        ("12.80", date(2026, 10, 25), "a.csv"), ("12.50", date(2026, 10, 27), "c.csv")]


def test_a_look_is_dated_by_the_day_it_was_filed_and_a_version_by_the_date_it_prints(tmp_path, madeup_out):
    """A version of the order is dated by the date the PO prints (version_date), whatever day the store filed it; a look from an
    export prints none and is dated by the day the store filed it, in the PC's own time."""
    path, d, page, case = two_versions(tmp_path, madeup_out)
    other_prints(tmp_path, d)
    assert [(d.store.filed_at("250107", "v1").date(), d.store.filed_at("250107", "v2").date())] == [(date(2026, 10, 20), date(2026, 10, 21))]
    assert [one.day for one in earlier_of(d, case).entries[:3]] == [date(2026, 10, 19), date(2026, 10, 19), date(2026, 10, 25)]
    filed_on(d.store, "250107", "e1", datetime(2026, 10, 27, 23, 30))
    assert earlier_of(d, case).entries[2].day == date(2026, 10, 27) and earlier_of(d, case).entries[2].source == "look"


def test_the_price_list_lines_are_the_stored_price_and_the_price_now(tmp_path, madeup_out):
    """The supplier's purchase price of the tab "Prijslijst": the stored price with its day and the name of its export, and when the
    entered prices make it another one, the price now (current_prices) without a day. A supplier whose name differs in capitals or
    spaces only is that supplier; an article the export lacks, a supplier without an export and a case without a supplier have
    no such line."""
    path, d, page, case = two_versions(tmp_path, madeup_out)
    root = d.settings.cases_root
    store_current(root, articles(tmp_path / "artikelen.csv", [["KM-0701", "Klephuis", "11,90"], ["KM-0702", "Pakking", "5,00"]]), ARTICLE_COLUMNS,
                  True, datetime(2026, 11, 2, 9, 0), "S07")

    def lines(supplier: str) -> list[tuple]:
        history = point_help.help_of(case, load_case_view(case, d.store).flags, supplier, d.store, root).earlier
        return [(one.price, one.day, one.source, one.detail) for one in history["RI1"].entries if one.source.startswith("list")]

    assert lines("S07") == [("11.90", date(2026, 11, 2), "list", "artikelen.csv")]             # nothing entered since: one line
    assert lines(" s 07 ") == lines("S07") and lines("S08") == [] and lines("") == []
    prepared_price(root, "11.90", "20261104T090000", datetime(2026, 11, 4, 9, 0), "entered")    # the same price entered: still one line
    assert lines("S07") == [("11.90", date(2026, 11, 2), "list", "artikelen.csv")]
    prepared_price(root, "12.10", "20261105T090000", datetime(2026, 11, 5, 9, 0), "entered")
    assert lines("S07") == [("11.90", date(2026, 11, 2), "list", "artikelen.csv"), ("12.10", None, "list_now", "")]
    articles_file = root / ARTICLES_FOLDER / ARTICLES_FILE
    data = json.loads(articles_file.read_text(encoding="utf-8"))
    data["suppliers"]["S07"]["prices"].pop("KM-0701")
    articles_file.write_text(json.dumps(data), encoding="utf-8")
    assert lines("S07") == []                                                                  # the export lacks the article


def test_a_price_of_another_basis_is_shown_per_the_basis_of_the_point():
    """price_per gives the line's net price per `basis` units (the unit price less its discount, per the basis of the point), so that
    a print that gives the price per 100 and one that gives it per 1 stand side by side as the same kind of number: 1250,00 per 100
    is 12,50 per 1; a line with no basis is per 1; a net price counts before the unit price; a price that is no number or a line
    without one gives none."""
    line = lambda **values: DocLine(line_id="1", **{name: DocValue(value=value) for name, value in values.items()})                # noqa: E731
    assert point_help.price_per(line(unit_price="1250.00", price_basis="100"), "1") == "12.50"
    assert point_help.price_per(line(unit_price="12.50", price_basis="1"), "100") == "1250.00"
    assert point_help.price_per(line(unit_price="12.50"), "1") == "12.50"
    assert point_help.price_per(line(unit_price="12.50", discount_pct="10"), "1") == "11.25"
    assert point_help.price_per(line(unit_price="12.50", net_price="11.00", discount_pct="10"), "1") == "11.00"
    assert point_help.price_per(line(unit_price="0.125", price_basis="1"), "1") == "0.125"        # the places the line prints
    assert point_help.price_per(line(unit_price="x"), "1") is None and point_help.price_per(line(), "1") is None


def test_the_sources_of_an_entered_price_are_told_by_its_mark():
    """An article price on the list "In Exact invoeren" that is entered or seen says how the aid knows it: ticked by the buyer, seen in
    version n of the order, seen in an export from Exact, or put into Exact by the aid through a route."""
    assert [point_help.entered_source(state, by) for state, by in (("entered", "buyer"), ("entered", None), ("seen", "version 3"),
                                                                   ("seen", "export"), ("entered", "exact"))] == [
        ("ticked", ""), ("ticked", ""), ("seen", "3"), ("seen_export", ""), ("written", "")]


def test_the_other_prices_are_few_and_the_oldest_are_left_out_with_a_sentence(tmp_path, madeup_out, monkeypatch):
    """At most MOST of the versions, looks and entered prices are given, the newest, and the history says how many older ones it
    leaves out; the two lines of the price list stay whatever their day."""
    path, d, page, case = two_versions(tmp_path, madeup_out)
    other_prints(tmp_path, d)
    d.store.add(newer_po(tmp_path / "MU07_po_v4.pdf", "MU07", 4, {"1": "14.10"}))
    assert point_help.MOST == 10 and len(earlier_of(d, case).entries) == 8
    monkeypatch.setattr(point_help, "MOST", 3)
    history = earlier_of(d, case)
    assert [(one.price, one.source) for one in history.entries] == [("12.80", "look"), ("11.90", "list"), ("12.70", "ticked"), ("13.00", "seen"),
                                                                   ("13.00", "list_now")] and history.left_out == 3
    html = unescape(point_help.earlier_html(history, "nl"))
    assert NL["earlier_title"].format(n=5) in html and NL["earlier_more"].format(n=3) in html
    assert EN["earlier_more"].format(n=3) in unescape(point_help.earlier_html(history, "en"))


def test_the_history_never_fails_the_page(tmp_path, madeup_out):
    """A list "In Exact invoeren" that cannot be read, a stored file of article prices that does not hold what the aid writes and a
    store that cannot say leave the prints of the order that can be read, and raise nothing."""
    path, d, page, case = two_versions(tmp_path, madeup_out)
    other_prints(tmp_path, d)
    root = d.settings.cases_root
    (root / "prepared" / "prepared_changes.csv").write_text("a;b;c\n1;2;3\n", encoding="utf-8")          # a list saved from a spreadsheet
    assert [one.source for one in earlier_of(d, case).entries] == ["order", "order", "look", "list"]
    (root / ARTICLES_FOLDER / ARTICLES_FILE).write_text("no json", encoding="utf-8")
    assert [one.source for one in earlier_of(d, case).entries] == ["order", "order", "look"]
    assert point_help.help_of(case, [], "S07", d.store, root) == point_help.PointHelp("S07", None, {})
    nowhere = point_help.help_of(case, load_case_view(case, d.store).flags, "S07", d.store, tmp_path / "nowhere")
    assert [one.source for one in nowhere.earlier["RI1"].entries] == ["order", "order", "look"]


def test_a_point_without_other_prices_has_no_history(tmp_path, madeup_out):
    """MU07 with its one version: nothing else is known of the article, so the point has no history, and a point that is no price
    point has none either; an empty history gives no HTML."""
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    case, _ = run(d, madeup_out, "MU07", "250107")
    view = load_case_view(case, d.store)
    assert point_help.help_of(case, view.flags, "S07", d.store, d.settings.cases_root).earlier == {}
    other = FlagRow(item_id="RI2", field="quantity", line="1", po_value="1", doc_value="2", po_source="", doc_source="", thumbnail=None, reason="different")
    assert point_help.help_of(case, [other], "S07", d.store, d.settings.cases_root).earlier == {}
    assert point_help.earlier_html(point_help.History((), 0), "nl") == "" and point_help.earlier_html(None, "en") == ""


# --- row 4.14 on the page ---

def decision_blocks(page, state: dict, language: str = "nl") -> dict:
    """What the review tab renders in the decision panel for the case of `state` in the language (gr.render, which a test can only
    reach through the page's own render function): the HTML of each point by its item id, its block with its notes under the choices, and
    each help row (class decision-help) by its item id, with its text, its field, its button, its note and the press bound to the button."""
    [renderable] = page.default_config.renderables
    token = LocalContext.blocks_config.set(page.default_config)
    try:
        renderable.apply(state, language)
    finally:
        LocalContext.blocks_config.reset(token)
    saves = [f for f in page.default_config.fns.values() if getattr(f, "rendered_in", None) is renderable]
    points, helps = {}, {}
    for row in page.default_config.blocks[renderable.container_id].children:
        classes, inside = row.elem_classes or [], everything(row)
        if "decision-row" in classes:
            radio = next(block for block in inside if isinstance(block, gradio.Radio))
            points[str(radio.key).rsplit("-", 1)[1]] = "".join(block.value for block in inside if isinstance(block, gradio.HTML)
                                                               and "case-effect" not in block.elem_classes)
        elif "decision-help" in classes:
            field = next(block for block in inside if isinstance(block, gradio.Textbox))
            button = next(block for block in inside if isinstance(block, gradio.Button))
            [press] = [f for f in saves if (button._id, "click") in f.targets]
            helps[str(field.key).rsplit("-", 1)[1]] = SimpleNamespace(
                row=row, text=next(block for block in inside if isinstance(block, gradio.HTML)).value, field=field, button=button,
                note=next(block for block in inside if isinstance(block, gradio.Markdown)), press=press,
                targets=sorted((type(page.default_config.blocks[target]).__name__, event) for target, event in press.targets))
    return {"points": points, "helps": helps}


def everything(block) -> list:
    """The block and every block under it, in order."""
    found = [block]
    for child in getattr(block, "children", None) or []:
        found += everything(child)
    return found


def earlier_lines(html: str) -> list[str]:
    """The lines of the fold "Andere prijzen van dit artikel" in a point's HTML, as plain text."""
    return [unescape(line) for line in re.findall(r"<li>(.*?)</li>", html)]


def test_a_price_point_shows_the_other_prices_of_its_article_in_both_languages(tmp_path, madeup_out):
    """Row 4.14 on the page: under the choices of the point "price above threshold", which has its reason and its values above them, stands a
    closed fold "Andere prijzen van dit artikel (n)" with one line per price, oldest first: the price in the form of the language (a
    decimal comma in Dutch, a point in English), where it comes from and its day as dd-mm-yyyy in both. The case shown holds the
    history in its state, so that the language switch reads no file again. A point without other prices has no fold."""
    path, d, page, case = two_versions(tmp_path, madeup_out)
    other_prints(tmp_path, d)
    state = shown_state(page, case)
    assert [(one.price, one.day, one.source, one.detail) for one in state["help"].earlier["RI1"].entries] == EXPECTED
    nl = decision_blocks(page, state)["points"]["RI1"]
    assert earlier_lines(nl) == [
        "12,50 · inkooporder, versie 1, 19-10-2026", "14,00 · inkooporder, versie 3, 19-10-2026",
        "12,80 · inkooporder, uit de export orders.csv, 25-10-2026",
        "11,90 · inkoopprijs op het tabblad Prijslijst, uit de export artikelen.csv, 02-11-2026",
        "12,70 · lijst In Exact invoeren, door u afgevinkt, 04-11-2026",
        "13,00 · lijst In Exact invoeren, gezien in versie 3 van de inkooporder, 06-11-2026",
        "13,00 · inkoopprijs op het tabblad Prijslijst nu, met wat u sindsdien hebt ingevoerd"]
    assert '<details class="ia-point-earlier"><summary>Andere prijzen van dit artikel (7)</summary>' in nl and "<details open" not in nl
    assert nl.index("ia-point-reason") < nl.index("ia-point-values") < nl.index("ia-point-earlier")
    en = decision_blocks(page, state, "en")["points"]["RI1"]
    assert earlier_lines(en) == [
        "12.50 · purchase order, version 1, 19-10-2026", "14.00 · purchase order, version 3, 19-10-2026",
        "12.80 · purchase order, from the export orders.csv, 25-10-2026",
        "11.90 · purchase price on the tab Price list, from the export artikelen.csv, 02-11-2026",
        "12.70 · list Enter in Exact, ticked by you, 04-11-2026",
        "13.00 · list Enter in Exact, seen in version 3 of the purchase order, 06-11-2026",
        "13.00 · purchase price on the tab Price list now, with what you entered since"]
    assert '<summary>Other prices of this article (7)</summary>' in en and not NO_DASH.search(unescape(nl + en))
    (tmp_path / "plain").mkdir()
    path, d, page, _ = sending_page(tmp_path / "plain", madeup_out)                                              # one version, nothing else
    case, _ = run(d, madeup_out, "MU07", "250107")
    assert "ia-point-earlier" not in decision_blocks(page, shown_state(page, case))["points"]["RI1"]


def test_the_names_of_the_history_are_shown_as_text(tmp_path, madeup_out):
    """The name of the export is shown as text: the history escapes it as HTML, so that a name with marks stays a name."""
    path, d, page, case = two_versions(tmp_path, madeup_out)
    root = d.settings.cases_root
    store_current(root, articles(tmp_path / "artikelen.csv", [["KM-0701", "Klephuis", "11,90"]]), ARTICLE_COLUMNS, True, datetime(2026, 11, 2, 9, 0), "S07")
    articles_file = root / ARTICLES_FOLDER / ARTICLES_FILE
    data = json.loads(articles_file.read_text(encoding="utf-8"))
    data["suppliers"]["S07"]["file"] = "<b>artikelen</b> & [x](http://e.example).xlsx"
    articles_file.write_text(json.dumps(data), encoding="utf-8")
    html = decision_blocks(page, shown_state(page, case))["points"]["RI1"]
    assert "&lt;b&gt;artikelen&lt;/b&gt; &amp; [x](http://e.example).xlsx" in html and "<b>artikelen" not in html
    for language in ("nl", "en"):
        history = point_help.History((point_help.Earlier("11.90", None, "list", "<b>x</b>"),), 0)
        assert "&lt;b&gt;x&lt;/b&gt;" in point_help.earlier_html(history, language) and "<b>x</b>" not in point_help.earlier_html(history, language)


def test_a_fault_of_the_help_never_stops_the_case_from_showing(tmp_path, madeup_out, monkeypatch):
    """The help only adds to the page: when reading it raises, the case is shown as it is, with a state whose help knows no
    supplier, no sender and no price."""
    path, d, page, case = two_versions(tmp_path, madeup_out)

    def broken(*args):
        raise RuntimeError("the help broke")

    monkeypatch.setattr(point_help, "help_of", broken)
    state = shown_state(page, case)
    assert state["help"] == point_help.PointHelp(None, None, {}) and sorted(state["lists"]) == ["flags", "matches", "uncompared"]
    assert "ia-point-earlier" not in decision_blocks(page, state)["points"]["RI1"] and len(state["lists"]["flags"]) == 1


# --- rows 4.28 and 4.38: the supplier's lead time and address, saved from the case ---

def settings_of(tmp_path, **values) -> tuple[Path, dict]:
    """A made-up settings file whose bytes are odd on purpose: a byte order mark, four spaces of indentation, the line ends of
    Windows, a number written as 5000.00, a letter written as an escape; with `values` among its keys. Returns its path and the data
    it was made from (odd_bytes of them are its bytes)."""
    data = json.loads(SETTINGS.model_dump_json()) | {"cases_root": "cases", "po_store_root": "po_store", "watched_folder": "inbox", "reader": "parser",
                                                       "buyer_name": "J\u00fcrgen", "supplier_lead_times": {"S01": 10, "S02": 12},
                                                       "supplier_emails": {"S01": "sales@s01.example.com"}} | values
    path = tmp_path / "settings.json"
    path.write_bytes(odd_bytes(data))
    return path, data


def odd_bytes(data: dict) -> bytes:
    """The bytes of settings_of's file for the data: json.dumps with an indentation of four spaces, the number 5000.00, a byte order
    mark and the line ends of Windows."""
    text = json.dumps(data, indent=4).replace('"authorization_limit": "5000"', '"authorization_limit": 5000.00')
    assert "5000.00" in text and "\\u00fcrgen" in text
    return codecs.BOM_UTF8 + text.replace("\n", "\r\n").encode("utf-8")


def test_a_lead_time_is_saved_as_the_settings_tab_saves_it_and_the_other_keys_stay_byte_for_byte(tmp_path):
    """save_lead_time writes supplier_lead_times and no other key: the file after it is the file before it with the value of that one
    key replaced where it stands, every other byte kept (the byte order mark, the indentation, the line ends of Windows, 5000.00, the
    escape), and the supplier is added at the end of the list, as the supplier form of the settings tab adds it. The answer holds
    the settings the file then has."""
    path, data = settings_of(tmp_path)
    saved = point_help.save_lead_time(path, "S07", "14", "nl")
    assert saved.status == "saved" and saved.settings.supplier_lead_times == {"S01": 10, "S02": 12, "S07": 14}
    assert path.read_bytes() == odd_bytes(data | {"supplier_lead_times": {"S01": 10, "S02": 12, "S07": 14}})
    assert (saved.problems, saved.error) == ({}, None)
    again = point_help.save_lead_time(path, "S02", " 0 ", "nl", "12")                                           # a listed supplier: its place stays
    assert again.status == "saved" and path.read_bytes() == odd_bytes(data | {"supplier_lead_times": {"S01": 10, "S02": 0, "S07": 14}})


def test_the_address_is_saved_the_same_way(tmp_path):
    """save_address writes supplier_emails and nothing else, the other keys byte for byte; a supplier that has an address gets the
    new one in its place."""
    path, data = settings_of(tmp_path)
    saved = point_help.save_address(path, "S07", " Verkoop@S07.example.com ", "nl")
    assert saved.status == "saved" and saved.settings.supplier_emails == {"S01": "sales@s01.example.com", "S07": "Verkoop@S07.example.com"}
    assert path.read_bytes() == odd_bytes(data | {"supplier_emails": {"S01": "sales@s01.example.com", "S07": "Verkoop@S07.example.com"}})
    assert point_help.save_address(path, "S01", "inkoop@s01.example.com", "nl", "sales@s01.example.com").status == "saved"
    assert path.read_bytes() == odd_bytes(data | {"supplier_emails": {"S01": "inkoop@s01.example.com", "S07": "Verkoop@S07.example.com"}})


def test_a_save_that_changes_nothing_writes_nothing(tmp_path):
    """The value is the one the settings hold already (also written otherwise: " 014 " for 14): the answer says "unchanged" and the
    file keeps its bytes and its modification time, as a save of the settings tab that changes nothing does."""
    path, _ = settings_of(tmp_path, supplier_lead_times={"S01": 10, "S07": 14}, supplier_emails={"S07": "verkoop@s07.example.com"})
    os.utime(path, ns=(1_700_000_000_000_000_000,) * 2)
    before, stamp = path.read_bytes(), path.stat().st_mtime_ns
    for saved in (point_help.save_lead_time(path, "S07", "14", "nl"), point_help.save_lead_time(path, "S07", " 014 ", "en"),
                  point_help.save_address(path, "S07", "verkoop@s07.example.com", "nl"), point_help.save_address(path, "S07", "  verkoop@s07.example.com", "en")):
        assert saved.status == "unchanged" and saved.settings.supplier_lead_times["S07"] == 14 and (saved.problems, saved.error) == ({}, None)
    assert path.read_bytes() == before and path.stat().st_mtime_ns == stamp


def test_a_save_writes_only_while_the_settings_hold_the_value_the_row_was_offered_with(tmp_path):
    """Second reader's finding: a press carries the value the settings held when the row was offered ("" for none) and writes only
    while the settings still hold it. Another value saved meanwhile (by the buyer in another tab, or on the settings tab) is not
    overwritten: the answer is "conflict" with the value held now, and the file keeps its bytes and its modification time. The same
    text as the one held is "unchanged" whatever was carried, and the value that was carried is the one that is replaced."""
    path, data = settings_of(tmp_path, supplier_emails={"Acme": "buyer-own@acme.example.com"}, supplier_lead_times={"Acme": 9})
    os.utime(path, ns=(1_700_000_000_000_000_000,) * 2)
    before, stamp = path.read_bytes(), path.stat().st_mtime_ns
    for saved, held in ((point_help.save_address(path, "Acme", "other@acme.example.com", "nl"), "buyer-own@acme.example.com"),
                        (point_help.save_lead_time(path, "Acme", "5", "en"), "9"),
                        (point_help.save_lead_time(path, "Acme", "5", "en", "7"), "9")):
        assert saved.status == "conflict" and saved.held == held and (saved.problems, saved.error) == ({}, None)
    assert path.read_bytes() == before and path.stat().st_mtime_ns == stamp
    for saved in (point_help.save_address(path, "Acme", " buyer-own@acme.example.com", "nl"), point_help.save_lead_time(path, "Acme", "09", "nl")):
        assert saved.status == "unchanged"
    assert path.read_bytes() == before and path.stat().st_mtime_ns == stamp
    assert point_help.save_lead_time(path, "Acme", "5", "nl", "9").status == "saved"             # the value carried is still the one held
    assert point_help.save_address(path, "Acme", "other@acme.example.com", "nl", "buyer-own@acme.example.com").status == "saved"
    assert json.loads(path.read_text(encoding="utf-8-sig"))["supplier_lead_times"]["Acme"] == 5


@pytest.mark.parametrize("text", ["abc", "-1", "1.5", "1,5", "366", "1e2", "14 dagen", "0x10"])
def test_a_lead_time_that_is_no_whole_number_of_days_from_0_to_365_is_refused(tmp_path, text):
    """The press refuses what the settings tab's supplier form refuses, in the language, and writes nothing."""
    path, _ = settings_of(tmp_path)
    before, stamp = path.read_bytes(), path.stat().st_mtime_ns
    for language in ("nl", "en"):
        saved = point_help.save_lead_time(path, "S07", text, language)
        assert saved.status == "refused" and saved.settings is None
        assert saved.problems == {"supplier_lead_time": STRINGS[language]["settings_problem:days"]}
    assert path.read_bytes() == before and path.stat().st_mtime_ns == stamp


@pytest.mark.parametrize("text", ["nonsense", "a@b", "a b@c.example.com", "@s07.example.com", "verkoop@", "a@b.example.com, c@d.example.com",
                                  "a@@b.example.com", "verkoop@s07.example.com\nx@y.example.com"])
def test_a_typed_address_that_is_no_address_is_refused(tmp_path, text):
    """An address is refused by the settings' own rule (is_address), in the language, and nothing is written."""
    path, _ = settings_of(tmp_path)
    before, stamp = path.read_bytes(), path.stat().st_mtime_ns
    for language in ("nl", "en"):
        saved = point_help.save_address(path, "S07", text, language)
        assert saved.status == "refused" and saved.problems == {"supplier_email": STRINGS[language]["settings_problem:address"]}
    assert path.read_bytes() == before and path.stat().st_mtime_ns == stamp


def test_nothing_typed_saves_nothing_and_takes_nothing_away(tmp_path):
    """An empty field is no lead time and no address: the settings tab's form takes a value away when its field is empty, and
    this press never does, so it says that something is to be filled in, and writes nothing, also for a supplier that has a value."""
    path, _ = settings_of(tmp_path)
    before, stamp = path.read_bytes(), path.stat().st_mtime_ns
    for text in (None, "", "   ", "\n"):
        for save in (point_help.save_lead_time, point_help.save_address):
            for supplier in ("S07", "S01"):
                assert save(path, supplier, text, "nl").status == "empty"
    assert path.read_bytes() == before and path.stat().st_mtime_ns == stamp


def test_a_settings_file_that_cannot_be_read_or_written_is_left_as_it_is(tmp_path):
    """A file that is gone, one that is no JSON and one the settings refuse give "failed" with the class of the error, never the
    value, and nothing is written or made."""
    gone = tmp_path / "none" / "settings.json"
    saved = point_help.save_lead_time(gone, "S07", "14", "nl")
    assert saved.status == "failed" and saved.error == "FileNotFoundError" and not gone.parent.exists()
    path, _ = settings_of(tmp_path)
    path.write_bytes(path.read_bytes()[:-20])
    cut = path.read_bytes()
    saved = point_help.save_address(path, "S07", "verkoop@s07.example.com", "nl")
    assert saved.status == "failed" and saved.error == "JSONDecodeError" and path.read_bytes() == cut
    path, _ = settings_of(tmp_path, price_pct="many")
    refused = path.read_bytes()
    saved = point_help.save_lead_time(path, "S07", "14", "nl")
    assert saved.status == "failed" and saved.error == "SettingsInvalid" and path.read_bytes() == refused


def test_the_supplier_is_named_as_the_case_names_it(tmp_path):
    """The name is used as the order gave it, a space and marks included, and is no trimmed or checked name of the supplier form: it is
    the key under which the aid looks the lead time and the address up for the case (supplier_address of aid/pipeline.py)."""
    path, _ = settings_of(tmp_path)
    assert point_help.save_lead_time(path, ODD_NAME + " ", "7", "nl").status == "saved"
    assert point_help.save_address(path, ODD_NAME + " ", "verkoop@s07.example.com", "nl").status == "saved"
    data = json.loads(path.read_bytes().decode("utf-8-sig"))
    assert data["supplier_lead_times"][ODD_NAME + " "] == 7 and data["supplier_emails"][ODD_NAME + " "] == "verkoop@s07.example.com"


# --- rows 4.28 and 4.38 on the page ---

def lead_time_case(tmp_path, madeup_out, **values):
    """MU14 with no lead time known for its supplier S14: the point "no lead time known for the supplier" on its delivery date. Returns
    (the settings file, the Deps, the page, the case)."""
    path, d, page, _ = sending_page(tmp_path, madeup_out, supplier_lead_times={"S01": 10}, **values)
    case, _ = run(d, madeup_out, "MU14", "250114")
    assert items(case) == [("RI1", "no lead time known for the supplier")]
    return path, d, page, case


def address_case(tmp_path, madeup_out, sender: str | None = S07_SENDER):
    """MU07 in review whose question to S07 the close could not send for want of an address, the case keeping the sender of the e-mail
    its confirmation came in (P26) unless `sender` is None: the item "no address for the supplier" beside the price point. Returns
    (the settings file, the Deps, the page, the case)."""
    path, d, page, _ = sending_page(tmp_path, madeup_out, send_via="file", supplier_emails={})
    case = sender_case(d, madeup_out, sender)
    decide(case, "RI1", "ask")
    after_the_press(page, case)
    assert items(case) == [("RI1", "price above threshold"), ("RI2", "no address for the supplier")]
    return path, d, page, case


def test_a_point_without_a_lead_time_has_a_field_and_one_press_that_saves_it(tmp_path, madeup_out):
    """Row 4.28. Under the point "no lead time known for the supplier" stand a line that names the supplier and what to do, the field
    "Levertijd in dagen" and the button "Levertijd opslaan", in the decision panel and not on the settings tab. The press saves the
    days into supplier_lead_times (the supplier as the case names it) as the settings tab saves them, and the note under the button
    says so. The same press again says that nothing changed and writes nothing. The field and the button follow the page's
    language."""
    path, d, page, case = lead_time_case(tmp_path, madeup_out)
    state = shown_state(page, case)
    assert (state["help"].supplier, state["help"].sender, state["help"].earlier) == ("S14", None, {})
    [one] = decision_blocks(page, state)["helps"].values()
    english = decision_blocks(page, state, "en")["helps"]["RI1"]
    assert (one.field.label, one.button.value, one.field.value in ("", None), one.field.interactive) == (NL["settings_supplier_lead_time"], NL["help_lead_save"], True, True)
    assert one.text == f'<p class="ia-help-text">{escape(NL["help_lead_text"].format(supplier="S14"))}</p>' and "S14" in one.text
    assert one.targets == [("Button", "click"), ("Textbox", "submit")] and one.note.value == "" and "row-note" in one.note.elem_classes
    assert (english.field.label, english.button.value) == (EN["settings_supplier_lead_time"], EN["help_lead_save"])
    before = json.loads(path.read_text(encoding="utf-8"))
    answer = one.press.fn("14", "nl")
    assert answer == {"__type__": "update", "value": NL["help_lead_saved"].format(supplier="S14", days=14), "elem_classes": ["row-note"]}
    after = json.loads(path.read_text(encoding="utf-8"))
    assert after["supplier_lead_times"] == {"S01": 10, "S14": 14} and {k: v for k, v in after.items() if k != "supplier_lead_times"} == {
        k: v for k, v in before.items() if k != "supplier_lead_times"}
    stamp, saved_bytes = path.stat().st_mtime_ns, path.read_bytes()
    assert one.press.fn("14", "nl") == {"__type__": "update", "value": NL["settings_buyer_unchanged"], "elem_classes": ["row-note"]}
    assert path.read_bytes() == saved_bytes and path.stat().st_mtime_ns == stamp
    assert one.press.fn("15", "nl")["value"] == NL["help_lead_saved"].format(supplier="S14", days=15)      # the row follows its own save
    assert english.press.fn("16", "en")["value"] == EN["help_lead_conflict"].format(supplier="S14", days=15)  # a row drawn before it does not
    assert json.loads(path.read_text(encoding="utf-8"))["supplier_lead_times"] == {"S01": 10, "S14": 15}


def test_the_press_of_a_lead_time_refuses_what_the_settings_refuse(tmp_path, madeup_out):
    """A field that is empty is answered ("Vul eerst het aantal dagen in."), a value that is no number of days is refused with the
    settings tab's own sentence and the label of its field, as a problem (the class refused), and the file stays as it was."""
    path, d, page, case = lead_time_case(tmp_path, madeup_out)
    [one] = decision_blocks(page, shown_state(page, case))["helps"].values()
    before, stamp = path.read_bytes(), path.stat().st_mtime_ns
    assert one.press.fn("", "nl") == {"__type__": "update", "value": NL["help_lead_empty"], "elem_classes": ["row-note", "refused"]}
    assert one.press.fn(None, "en")["value"] == EN["help_lead_empty"]
    refusal = one.press.fn("400", "nl")
    assert refusal == {"__type__": "update", "elem_classes": ["row-note", "refused"], "value": NL["settings_buyer_refused"].format(
        fields=f"{NL['settings_supplier_lead_time']}: {NL['settings_problem:days']}")}
    assert one.press.fn("abc", "en")["value"] == EN["settings_buyer_refused"].format(
        fields=f"{EN['settings_supplier_lead_time']}: {EN['settings_problem:days']}")
    assert path.read_bytes() == before and path.stat().st_mtime_ns == stamp
    path.unlink()                                                                       # the settings file is gone: the press says so
    failed = one.press.fn("14", "nl")
    assert failed["value"] == NL["settings_failed"].format(code="FileNotFoundError") and failed["elem_classes"] == ["row-note", "refused"]


def test_a_point_without_an_address_has_a_field_with_the_address_of_the_email_and_one_press(tmp_path, madeup_out):
    """Row 4.38. Under the item "no address for the supplier" stand a line that names the supplier and what to do, the field
    "E-mailadres voor vragen", filled with the address of the e-mail the confirmation came in when the case kept it (the sender,
    P26), and the button "Adres opslaan", beside that item and not beside the price point. One press saves that address into
    supplier_emails, as the settings tab does; the next close sends the question to the saved address."""
    path, d, page, case = address_case(tmp_path, madeup_out)
    state = shown_state(page, case)
    assert (state["help"].supplier, state["help"].sender) == ("S07", S07_SENDER)
    blocks = decision_blocks(page, state)
    assert sorted(blocks["points"]) == ["RI1", "RI2"] and list(blocks["helps"]) == ["RI2"]               # beside the item of the address only
    one = blocks["helps"]["RI2"]
    assert (one.field.label, one.field.value, one.button.value) == (NL["settings_supplier_email"], S07_SENDER, NL["help_address_save"])
    assert one.text == f'<p class="ia-help-text">{escape(NL["help_address_text_sender"].format(supplier="S07"))}</p>'
    answer = one.press.fn(S07_SENDER, "nl")
    assert answer == {"__type__": "update", "value": NL["help_address_saved"].format(supplier="S07", address=_literal(S07_SENDER)), "elem_classes": ["row-note"]}
    assert json.loads(path.read_text(encoding="utf-8"))["supplier_emails"] == {"S07": S07_SENDER}
    assert one.press.fn(S07_SENDER, "nl")["value"] == NL["settings_buyer_unchanged"]
    assert after_the_press(page, case)[1] is None                                         # the page's own actions use the saved address
    assert [json.loads(line)["to"] for line in (case.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()] == [[S07_SENDER]]


def test_the_line_under_the_close_asks_for_the_address_while_the_question_waits_for_it(tmp_path, madeup_out):
    """A question that a close could not send for want of an address needs no choice of its own, yet the next close without the address
    keeps the case open: the line said "Alles is besloten: u kunt de zaak afsluiten.". It says what to do, until the address is saved."""
    path, d, page, case = address_case(tmp_path, madeup_out, sender=None)
    state = shown_state(page, case)
    left = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "left_counted" and getattr(f, "rendered_in", None) is None)
    for language in ("nl", "en"):
        assert left(case.case_id, state, language) == STRINGS[language]["row_address_left"]
    assert NL["row_address_left"] == "Vraag niet verstuurd: vul het adres in bij het punt."
    one = decision_blocks(page, state)["helps"]["RI2"]
    one.press.fn("verkoop@s07.example.com", "nl")
    assert left(case.case_id, state, "nl") == NL["row_all_decided"]
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | {"supplier_emails": {}}), encoding="utf-8")
    decide(case, "RI2", "keep")
    assert left(case.case_id, state, "nl") == NL["row_all_decided"]


def test_the_line_under_the_close_is_read_again_after_a_close_that_leaves_the_case_open(tmp_path, madeup_out):
    """A close that could not send the question leaves the case on the screen and changes no choice, so nothing else draws the line: it
    still said "Alles is besloten: u kunt de zaak afsluiten." from before the close. Without a case it is left as it is, since the
    next case that opens writes its own."""
    path, d, page, case = address_case(tmp_path, madeup_out, sender=None)
    [close_id] = [n for n, f in page.fns.items() if getattr(f.fn, "__name__", "") == "close"]
    [line] = [f for f in page.fns.values() if f.trigger_after == close_id and [getattr(o, "elem_id", None) for o in f.outputs] == ["review-left"]]
    assert line.fn(case.case_id, shown_state(page, case), "nl") == NL["row_address_left"]
    assert line.fn(None, None, "nl") == gradio.skip()


def test_a_question_of_the_run_without_an_address_is_a_point_to_decide_and_leaves_on_vragen(tmp_path, madeup_out):
    """MU11: the aid itself asks about the quantity, and the supplier has no address. No close sends that question by itself, so the
    line counts the point, the save of the address says to choose "Vragen", and "Vragen" then sends it."""
    path, d, page, _ = sending_page(tmp_path, madeup_out, send_via="file", supplier_emails={})
    case, _ = run(d, madeup_out, "MU11", "250111")
    [(item_id, reason)] = items(case)
    assert reason == UNADDRESSED
    state = shown_state(page, case)
    left = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "left_counted" and getattr(f, "rendered_in", None) is None)
    assert [left(case.case_id, state, language) for language in ("nl", "en")] == [NL["row_left_one"], EN["row_left_one"]]
    one = decision_blocks(page, state)["helps"][item_id]
    assert one.press.fn("verkoop@s11.example.com", "nl")["value"] == NL["help_address_saved"].format(
        supplier="S11", address=_literal("verkoop@s11.example.com")) + " " + NL["help_address_then_ask"]
    assert NL["help_address_then_ask"] == "Kies nu Vragen bij dit punt en sluit de zaak af: dan gaat de vraag alsnog."
    assert left(case.case_id, state, "nl") == NL["row_left_one"]
    decide(case, item_id, "ask")
    assert left(case.case_id, state, "nl") == NL["row_all_decided"]
    after_the_press(page, case)
    assert [json.loads(line)["to"] for line in (case.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()] == [
        ["verkoop@s11.example.com"]]
    for language in ("nl", "en"):
        help_text = STRINGS[language]["reason_help:no address for the supplier"]
        assert ("kies Vragen" if language == "nl" else "choose Ask") in help_text


def test_a_typed_address_is_saved_and_one_that_is_no_address_is_refused_on_the_page(tmp_path, madeup_out):
    """Without a sender kept with the case the field is empty and the buyer types the address; an empty field is answered, a typed
    text that is no address is refused with the settings tab's sentence and nothing is written, a typed address is saved."""
    path, d, page, case = address_case(tmp_path, madeup_out, sender=None)
    state = shown_state(page, case)
    assert (state["help"].supplier, state["help"].sender) == ("S07", None)
    one = decision_blocks(page, state)["helps"]["RI2"]
    assert one.field.value in ("", None) and one.text == f'<p class="ia-help-text">{escape(NL["help_address_text"].format(supplier="S07"))}</p>'
    before, stamp = path.read_bytes(), path.stat().st_mtime_ns
    assert one.press.fn("  ", "nl")["value"] == NL["help_address_empty"]
    for text in ("nonsense", "a@b", "a b@c.example.com"):
        refusal = one.press.fn(text, "nl")
        assert refusal["value"] == NL["settings_buyer_refused"].format(fields=f"{NL['settings_supplier_email']}: {NL['settings_problem:address']}")
        assert refusal["elem_classes"] == ["row-note", "refused"]
    assert path.read_bytes() == before and path.stat().st_mtime_ns == stamp
    assert one.press.fn("verkoop@s07.example.com", "en")["value"] == EN["help_address_saved"].format(supplier="S07", address=_literal("verkoop@s07.example.com"))
    assert json.loads(path.read_text(encoding="utf-8"))["supplier_emails"] == {"S07": "verkoop@s07.example.com"}


def test_a_press_after_another_value_was_saved_meanwhile_writes_nothing_and_says_so(tmp_path, madeup_out):
    """Second reader's finding, probe p_save.py: the row is drawn while the settings hold no lead time and no address; the buyer
    (another tab, or the settings tab) saves one; the press of the first row then writes nothing and says so in both languages, with
    the value now held shown as text, in the colour of a problem. The same text again is "unchanged"; after a press that saved, the
    next press replaces what that press saved (the row follows its own save)."""
    path, d, page, case = lead_time_case(tmp_path, madeup_out)
    [one] = decision_blocks(page, shown_state(page, case))["helps"].values()
    settings = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(settings | {"supplier_lead_times": {"S01": 10, "S14": 9}}), encoding="utf-8")
    before = path.read_bytes()
    for language in ("nl", "en"):
        assert one.press.fn("5", language) == {"__type__": "update", "elem_classes": ["row-note", "refused"],
                                               "value": STRINGS[language]["help_lead_conflict"].format(supplier="S14", days=9)}
    assert path.read_bytes() == before
    assert one.press.fn("9", "nl")["value"] == NL["settings_buyer_unchanged"] and path.read_bytes() == before
    (tmp_path / "address").mkdir()
    path, d, page, case = address_case(tmp_path / "address", madeup_out, sender=None)
    one = decision_blocks(page, shown_state(page, case))["helps"]["RI2"]
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | {"supplier_emails": {"S07": "o*wn_[x]@s07.example.com"}}), encoding="utf-8")
    before = path.read_bytes()
    for language in ("nl", "en"):
        answer = one.press.fn("other@s07.example.com", language)
        assert answer["value"] == STRINGS[language]["help_address_conflict"].format(supplier="S07", address=_literal("o*wn_[x]@s07.example.com"))
        assert answer["elem_classes"] == ["row-note", "refused"] and "\\*" in answer["value"]
    assert path.read_bytes() == before
    (tmp_path / "again").mkdir()
    path, d, page, case = lead_time_case(tmp_path / "again", madeup_out)
    [one] = decision_blocks(page, shown_state(page, case))["helps"].values()
    assert one.press.fn("14", "nl")["value"].startswith("Opgeslagen") and one.press.fn("15", "nl")["value"].startswith("Opgeslagen")
    assert json.loads(path.read_text(encoding="utf-8"))["supplier_lead_times"]["S14"] == 15


def test_a_press_for_a_case_that_cannot_be_read_saves_nothing(tmp_path, madeup_out):
    """The supplier is read from the case when the button is pressed, not taken from the browser: a case whose saved result is gone
    names no supplier, so the press answers that it cannot be saved here, in the colour of a problem, and the file stays as it was."""
    path, d, page, case = lead_time_case(tmp_path, madeup_out)
    [one] = decision_blocks(page, shown_state(page, case))["helps"].values()
    before, stamp = path.read_bytes(), path.stat().st_mtime_ns
    (case.root / "steps" / "08_result.json").unlink()
    for language in ("nl", "en"):
        assert one.press.fn("14", language) == {"__type__": "update", "value": STRINGS[language]["help_unavailable"],
                                                "elem_classes": ["row-note", "refused"]}
    assert path.read_bytes() == before and path.stat().st_mtime_ns == stamp


def test_the_field_is_offered_only_while_the_supplier_has_no_value(tmp_path, madeup_out):
    """The help is offered while the settings hold no lead time, or no address, for the case's own supplier: once the value is
    saved, the case shown again (its point is still there, the case is not closed) offers no field for it."""
    path, d, page, case = lead_time_case(tmp_path, madeup_out)
    [one] = decision_blocks(page, shown_state(page, case))["helps"].values()
    assert one.press.fn("14", "nl")["value"] == NL["help_lead_saved"].format(supplier="S14", days=14)
    assert decision_blocks(page, shown_state(page, case))["helps"] == {} and list(decision_blocks(page, shown_state(page, case))["points"]) == ["RI1"]
    (tmp_path / "address").mkdir()
    path, d, page, case = address_case(tmp_path / "address", madeup_out)
    one = decision_blocks(page, shown_state(page, case))["helps"]["RI2"]
    assert one.press.fn(S07_SENDER, "nl")["value"].startswith("Opgeslagen")
    assert decision_blocks(page, shown_state(page, case))["helps"] == {}


def test_a_name_and_an_address_with_marks_are_shown_as_text(tmp_path, madeup_out):
    """The supplier's name and the sender's address are shown as text: in the line above the field as escaped HTML, in the answer as
    Markdown with every mark escaped (_literal), in the field as the value it is. The settings file gets the name as the case names it."""
    path, d, page, case = lead_time_case(tmp_path, madeup_out)
    case.write_step(8, "result", CaseResult.model_validate(case.read_step("result")).model_copy(update={"supplier": ODD_NAME}))
    one = decision_blocks(page, shown_state(page, case))["helps"]["RI1"]
    assert "Acme *B* &lt;i&gt;x&lt;/i&gt; [l](http://e.example) &amp; Co" in one.text and "<i>" not in one.text
    answer = one.press.fn("7", "nl")["value"]
    assert answer == NL["help_lead_saved"].format(supplier=_literal(ODD_NAME), days=7) and "\\*B\\*" in answer and "\\<i\\>" in answer
    assert json.loads(path.read_text(encoding="utf-8"))["supplier_lead_times"][ODD_NAME] == 7
    (tmp_path / "address").mkdir()
    path, d, page, case = address_case(tmp_path / "address", madeup_out)
    odd_sender = "o*dd_[x]@s07.example.com"
    meta = case.root / "case.json"
    meta.write_text(json.dumps(json.loads(meta.read_text(encoding="utf-8")) | {"sender": odd_sender}), encoding="utf-8")
    one = decision_blocks(page, shown_state(page, case))["helps"]["RI2"]
    assert one.field.value == odd_sender
    assert one.press.fn(odd_sender, "nl")["value"] == NL["help_address_saved"].format(supplier="S07", address=_literal(odd_sender))
    assert json.loads(path.read_text(encoding="utf-8"))["supplier_emails"] == {"S07": odd_sender}


def test_the_help_is_offered_only_on_the_page_of_this_pc_with_its_settings_file(tmp_path, madeup_out):
    """On a public share link, and on a page built without a settings file, the settings tab offers nothing, so the points get no
    field and no press; their history still stands, since it only shows. The state still holds who the supplier is."""
    path, d, page, case = lead_time_case(tmp_path, madeup_out)
    assert len(decision_blocks(page, shown_state(page, case))["helps"]) == 1
    without = build_app(d)                                                                # no settings file
    assert shown_state(without, case)["help"].supplier == "S14" and decision_blocks(without, shown_state(without, case))["helps"] == {}
    (tmp_path / "shared").mkdir()
    path, d, shared, case = lead_time_case(tmp_path / "shared", madeup_out, share=True)
    assert shown_state(shared, case)["help"].supplier == "S14" and decision_blocks(shared, shown_state(shared, case))["helps"] == {}
    (tmp_path / "history").mkdir()
    path, d, shared, case = two_versions(tmp_path / "history", madeup_out, share=True)
    other_prints(tmp_path / "history", d)
    assert len(earlier_lines(decision_blocks(shared, shown_state(shared, case))["points"]["RI1"])) == 7


def test_the_help_adds_no_handler_and_no_listener_to_the_page(tmp_path, madeup_out):
    """The fields and the presses are made inside the render of the decision rows, so that the language switch, which that render
    follows, needs no listener of its own: the page's fixed handlers are the same with the help as without it, and a press is bound
    only for a row that has the help."""
    path, d, page, case = lead_time_case(tmp_path, madeup_out)
    fixed = sorted(getattr(f.fn, "__name__", "") for f in page.fns.values() if getattr(f, "rendered_in", None) is None)
    assert "help_saved" not in fixed and len(decision_blocks(page, shown_state(page, case))["helps"]) == 1
    assert sorted(getattr(f.fn, "__name__", "") for f in page.fns.values() if getattr(f, "rendered_in", None) is None) == fixed
    assert [getattr(f.fn, "__name__", "") for f in page.fns.values() if getattr(f, "rendered_in", None) is not None].count("help_saved") == 1


# --- row 4.57: a label for a run that was cut off ---

def cut_off_case(d, madeup_out):
    """A case whose run was cut off after a message (the case folder holds messages/sent.jsonl and no result), finished as review by
    the pipeline with the one item CUT_OFF, as the runner finishes it."""
    case = open_upload_case(d.settings.cases_root, [madeup_out / "MU17_conf.pdf"], "250117", "confirmation", NOW)
    record_sent(case, SentRecord(message_id="m1", to=["sales@s17.example.com"], subject="s", sent_at=NOW.isoformat(), template="line_missing_extra"))
    result = run_case(case, d)
    assert result.status == "review" and [item.reason for item in result.review_items] == [CUT_OFF]
    return case


def test_a_run_that_was_cut_off_has_a_label_of_its_own_in_both_languages(tmp_path, madeup_out):
    """Row 4.57. The reason "run cut off after writes: check the write log" had no label, so the page and the digest said "Andere
    reden" ("Another reason"); it has its own, a sentence that says what happened and what to do, in Dutch and in English, and the
    reason that no label names still says "other"."""
    assert CUT_OFF == "run cut off after writes: check the write log"
    labels = {language: reason_label(CUT_OFF, STRINGS[language]) for language in ("nl", "en")}
    assert all(labels.values()) and labels["nl"] != labels["en"]
    for language, label in labels.items():
        assert label != STRINGS[language]["reason:other"] and not NO_DASH.search(label) and "write log" not in label
    assert labels["nl"].startswith("De assistent is tijdens deze zaak gestopt") and labels["en"].startswith("The assistant stopped during this case")
    assert reason_label("a reason not known to the page", STRINGS["nl"]) is None
    path, d, page, _ = sending_page(tmp_path, madeup_out)
    case = cut_off_case(d, madeup_out)
    view = load_case_view(case)
    for language in ("nl", "en"):
        assert [row[5] for row in page_rows(view.flags, language)] == [labels[language]]
    nl = decision_blocks(page, shown_state(page, case))["points"]["RI1"]
    assert re.search(r"<strong>(.*?)</strong>", nl).group(1) == "Zaak afgebroken" and escape(labels["nl"]) in nl and NL["reason:other"] not in nl
    assert escape(labels["en"]) in decision_blocks(page, shown_state(page, case), "en")["points"]["RI1"]
