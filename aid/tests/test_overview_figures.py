"""Tests of the two views of figures on the tab 'Overzicht' of the review page (aid/review/overview_figures.py, the figures of
aid/review/activity.py and aid/review/supplier_figures.py), through the handlers of the page by name, no browser. The orders and cases
are made up under tmp_path; a file that a press writes is read back."""
import csv
import re
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path

from aid.review import activity, look, supplier_figures
from aid.review.overview import literal
from aid.review.i18n import STRINGS
from aid.review.page import import_gradio
from aid.tests.css_rules import rule
from aid.tests.figures_fixture import put_case, put_order
from aid.tests.test_overview_tab import NOW, block_of, function, handler, inside, overview_page, tab_of

NL, EN = STRINGS["nl"], STRINGS["en"]
CLOSED = {"open": False, "read": False, "all": False, "said": None, "file": None}
WEEK = timedelta(days=7)


def page_of(tmp_path, share: bool = False, file: bool = True) -> tuple:
    """The review page on an empty PO store and cases root: (the page, the cases root)."""
    page, d, _, cases = overview_page(tmp_path, share=share, file=file)
    return page, cases


def weeks(cases: Path, count: int) -> None:
    """One case in each of the last `count` weeks."""
    for n in range(count):
        put_case(cases, f"2601{n:02d}", NOW - n * WEEK - timedelta(hours=1))


def opened(page, by="week", st=None, language="nl") -> tuple:
    """The fold opened: (the table, "Toon alles", the answer, the download, the state)."""
    return handler(page, "overview_activity_opened")(language, dict(CLOSED) if st is None else st, by)


def table_of(page, name, st, by="week", language="nl") -> tuple:
    """What a handler of the activity that reads gives, as (table, "Toon alles", state)."""
    table, more, note, download, st = handler(page, name)(language, st, by)
    return table, more, st


def rows(markup: str) -> list[list[str]]:
    """The rows of the table's body, each cell's words."""
    body = markup.split("<tbody>")[1].split("</tbody>")[0]
    return [[unescape(cell) for cell in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row)] for row in re.findall(r"<tr>(.*?)</tr>", body)]


def words(markup: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]*>", " ", markup))).strip()


def shown_more(update) -> bool:
    return update.get("visible") is True


def test_the_fold_is_closed_and_read_only_when_it_is_opened(tmp_path, monkeypatch):
    gr = import_gradio()

    def refused(*args, **kwargs):
        raise AssertionError("the figures were read before the fold was opened")

    monkeypatch.setattr(activity, "periods", refused)
    page = page_of(tmp_path)[0]
    fold = block_of(page, "overview-activity-fold")
    assert isinstance(fold, gr.Accordion) and fold.open is False and fold.label == "Wat de assistent deed"
    assert words(block_of(page, "overview-activity-table").value) == "Even geduld, de cijfers worden gelezen."
    assert [label for label, _ in block_of(page, "overview-activity-by").choices] == ["Per week", "Per maand"]
    for name in ("overview_activity_refreshed", "overview_activity_counted", "overview_activity_all"):      # closed: nothing is read
        table, more, st = table_of(page, name, dict(CLOSED))
        assert table == more == {"__type__": "update"}
    relabelled = handler(page, "overview_activity_relabel")("en", dict(CLOSED), "week")
    assert relabelled[0]["label"] == "What the assistant did" and relabelled[5] == {"__type__": "update"}
    for f in page.fns.values():
        if getattr(f.fn, "__name__", "").startswith("overview_activity"):
            assert (page._id, "load") not in f.targets and (tab_of(page)._id, "select") not in f.targets
    assert sorted(function(page, "overview_activity_refreshed").targets) == [(block_of(page, "overview-refresh")._id, "click")]


def test_the_opened_fold_shows_the_weeks_and_all_of_them_after_toon_alles(tmp_path):
    page, cases = page_of(tmp_path)
    weeks(cases, 15)
    table, more, note, download, st = opened(page)
    assert st["open"] is True and len(rows(table)) == 12 and shown_more(more) and note == "" and download["visible"] is False
    assert more["value"] == "Toon alle 15 weken" and opened(page, "month", language="en")[1]["value"] == "Show all 4 months"
    assert rows(table)[0][:2] == ["21-12-2026", "1"]
    table, more, st = table_of(page, "overview_activity_all", st)
    assert len(rows(table)) == 15 and more.get("visible") is False
    table, more, st = table_of(page, "overview_activity_counted", st, "month")                     # per month: the first periods again
    assert [row[0] for row in rows(table)] == ["december 2026", "november 2026", "oktober 2026", "september 2026"] and st["all"] is False
    assert len(rows(table_of(page, "overview_activity_refreshed", st)[0])) == 12
    closed = handler(page, "overview_activity_closed")(st)
    assert closed["open"] is False
    assert table_of(page, "overview_activity_refreshed", closed)[0] == {"__type__": "update"}


def test_no_cases_give_the_sentence_of_the_module(tmp_path):
    table, more, note, download, st = opened(page_of(tmp_path)[0])
    assert words(table) == NL["figures_none"] and more.get("visible") is False


def test_a_read_that_fails_is_one_line(tmp_path, monkeypatch):
    page = page_of(tmp_path)[0]

    def broken(*args, **kwargs):
        raise OSError("C:\\secret-folder")

    monkeypatch.setattr(activity, "periods", broken)
    table, more, note, download, st = opened(page)
    assert words(table) == "Dit deel kon niet worden gelezen (OSError). De rest van het overzicht staat er gewoon." and "secret" not in table


def test_the_file_for_excel_holds_all_periods_and_is_offered(tmp_path):
    from gradio.utils import get_upload_folder

    page, cases = page_of(tmp_path)
    weeks(cases, 15)
    st = opened(page)[4]
    note, download, st = handler(page, "overview_activity_saved")("nl", st, "week")
    [written] = list((cases / "overzichten").iterdir())
    assert written.name == "overzicht-week-2026-12-22.csv"
    with open(written, encoding="utf-8-sig", newline="") as f:
        table = list(csv.reader(f, delimiter=";"))
    assert len(table) == 16 and table[0][0] == NL["figures_col:week"] and table[1][0] == "2026-12-21"       # a day as Excel reads it
    served = Path(download["value"])
    assert served.read_bytes() == written.read_bytes() and served.is_relative_to(Path(get_upload_folder()).resolve())
    assert download["visible"] is True and download["label"] == "Download overzicht-week-2026-12-22.csv"
    assert note == NL["overview_figures_saved"].format(folder=literal(str(written.parent)))


def test_a_file_that_excel_holds_open_says_so(tmp_path, monkeypatch):
    page, cases = page_of(tmp_path)
    weeks(cases, 2)
    st = opened(page)[4]

    def held(*args, **kwargs):
        raise PermissionError("held")

    monkeypatch.setattr(activity, "write_table", held)
    note, download, st = handler(page, "overview_activity_saved")("nl", st, "week")
    assert note == NL["figures_file_failed"] and download["value"] is None and download["visible"] is False


def test_the_language_switch_draws_the_fold_and_the_answer_again(tmp_path):
    page, cases = page_of(tmp_path)
    weeks(cases, 3)
    st = opened(page)[4]
    st = handler(page, "overview_activity_saved")("nl", st, "week")[2]
    fold, by, save, note, download, table, more, st = handler(page, "overview_activity_relabel")("en", st, "week")
    assert fold["label"] == "What the assistant did" and save["value"] == "Save for Excel"
    assert more == {"visible": False, "value": "Show all 3 weeks", "__type__": "update"}
    assert note.startswith("Saved in the folder ") and download["label"] == "Download overzicht-week-2026-12-22.csv"
    assert [row[0] for row in rows(table)] == ["21-12-2026", "14-12-2026", "07-12-2026"] and EN["figures_col:week"] in words(table)
    assert "open" not in fold and "visible" not in save


def test_nothing_of_the_figures_stands_on_a_share_link_or_without_a_settings_file(tmp_path):
    for share, file in ((True, True), (False, False)):
        page = overview_page(tmp_path / f"{share}{file}", share=share, file=file)[0]
        assert not {getattr(block, "elem_id", None) for block in inside(tab_of(page))} & {"overview-activity", "overview-activity-fold"}
        assert not [f for f in page.fns.values() if getattr(f.fn, "__name__", "").startswith("overview_activity")]


# --- "Cijfers per leverancier" ---

ASKED = ("from", "to", "supplier", "note", "download", "table", "state")
UNASKED = ("", "", "all")


def orders(tmp_path: Path, cases: Path, supplier: str = "S02") -> None:
    """An order of S01 in November with its confirmation, an order of the supplier in December without one, and an order of S01 of 2025."""
    version = put_order(tmp_path / "po_store", "260901", "S01", "2026-11-02")
    put_case(cases, "260901", datetime(2026, 11, 4, 10, 0), supplier="S01", version=version)
    put_order(tmp_path / "po_store", "260902", supplier, "2026-12-01")
    put_order(tmp_path / "po_store", "250901", "S01", "2025-03-03")


def asked(page, st, from_text="", to_text="", chosen="all", name="overview_suppliers_opened", language="nl") -> dict:
    """What a read of the suppliers' figures gives, by the names of its outputs."""
    return dict(zip(ASKED, handler(page, name)(language, st, from_text, to_text, chosen), strict=True))


def suppliers(markup: str) -> list[str]:
    return [row[0] for row in rows(markup)]


def test_the_supplier_fold_is_closed_and_read_only_when_it_is_opened(tmp_path, monkeypatch):
    gr = import_gradio()

    def refused(*args, **kwargs):
        raise AssertionError("the figures were read before the fold was opened")

    monkeypatch.setattr(supplier_figures, "figures", refused)
    page = page_of(tmp_path)[0]
    fold = block_of(page, "overview-suppliers-fold")
    assert isinstance(fold, gr.Accordion) and fold.open is False and fold.label == "Cijfers per leverancier"
    assert words(block_of(page, "overview-suppliers-table").value) == "Even geduld, de cijfers worden gelezen."
    assert block_of(page, "overview-suppliers-supplier").value == "all"
    closed = asked(page, dict(CLOSED), name="overview_suppliers_read")
    assert all(closed[name] == {"__type__": "update"} for name in ASKED if name != "state")
    relabelled = handler(page, "overview_suppliers_relabel")("en", dict(CLOSED))
    assert relabelled[0]["label"] == "Figures per supplier" and relabelled[-1] == {"__type__": "update"}
    for f in page.fns.values():
        if getattr(f.fn, "__name__", "").startswith("overview_suppliers"):
            assert (page._id, "load") not in f.targets and (tab_of(page)._id, "select") not in f.targets


def test_the_opened_fold_holds_the_year_so_far_and_every_supplier(tmp_path):
    page, cases = page_of(tmp_path)
    orders(tmp_path, cases)
    shown = asked(page, dict(CLOSED), *UNASKED)
    assert (shown["from"], shown["to"]) == ("01-01-2026", "22-12-2026") and shown["note"] == ""
    assert suppliers(shown["table"]) == ["S01", "S02"] and "01-01-2026" in words(shown["table"])
    assert shown["supplier"]["value"] == "all" and shown["supplier"]["choices"] == [("alle leveranciers", "all"), ("S01", "s:S01"), ("S02", "s:S02")]
    assert shown["state"]["asked"] == ["01-01-2026", "22-12-2026", "all"]


def test_a_period_and_a_supplier_can_be_chosen(tmp_path):
    page, cases = page_of(tmp_path)
    orders(tmp_path, cases)
    st = asked(page, dict(CLOSED), *UNASKED)["state"]
    one = asked(page, st, "01-01-2026", "22-12-2026", "s:S02", name="overview_suppliers_read")
    assert suppliers(one["table"]) == ["S02"] and one["supplier"]["value"] == "s:S02" and len(one["supplier"]["choices"]) == 3
    december = asked(page, st, "1-12-2026", "22-12-2026", "s:S01", name="overview_suppliers_read")     # S01 has no order in December
    assert words(december["table"]) == NL["figures_sup_none"] and december["supplier"]["value"] == "s:S01"
    assert ("S01", "s:S01") in december["supplier"]["choices"] and december["from"] == "01-12-2026"
    last_year = asked(page, st, "01-01-2025", "31-12-2025", name="overview_suppliers_read")
    assert suppliers(last_year["table"]) == ["S01"]


def test_a_day_that_cannot_be_read_or_a_first_day_after_the_last_is_said(tmp_path):
    page, cases = page_of(tmp_path)
    orders(tmp_path, cases)
    st = asked(page, dict(CLOSED), *UNASKED)["state"]
    for from_text, to_text, said in (("gisteren", "", NL["overview_all_unreadable"].format(example="01-12-2026")),
                                     ("01-12-2026", "01-11-2026", NL["overview_figures_order"])):
        shown = asked(page, st, from_text, to_text, name="overview_suppliers_read")
        assert shown["note"] == said and shown["table"] == {"__type__": "update"} and shown["download"]["visible"] is False


def test_a_supplier_read_that_fails_is_one_line(tmp_path, monkeypatch):
    page = page_of(tmp_path)[0]

    def broken(*args, **kwargs):
        raise ValueError("C:\\secret-folder")

    monkeypatch.setattr(supplier_figures, "figures", broken)
    shown = asked(page, dict(CLOSED), *UNASKED)
    assert words(shown["table"]) == "Dit deel kon niet worden gelezen (ValueError). De rest van het overzicht staat er gewoon."
    assert "secret" not in shown["table"]


def test_the_suppliers_file_holds_what_is_shown(tmp_path):
    from gradio.utils import get_upload_folder

    page, cases = page_of(tmp_path)
    orders(tmp_path, cases)
    st = asked(page, dict(CLOSED), *UNASKED)["state"]
    note, download, st = handler(page, "overview_suppliers_saved")("nl", st, "01-01-2026", "22-12-2026", "s:S02")
    [written] = list((cases / "overzichten").iterdir())
    with open(written, encoding="utf-8-sig", newline="") as f:
        table = list(csv.reader(f, delimiter=";"))
    assert [line[0] for line in table[1:2]] == ["S02"] and table[0][0] == NL["figures_sup:supplier"]
    assert not [line for line in table[1:] if line and line[0] == "S01"]
    served = Path(download["value"])
    assert served.read_bytes() == written.read_bytes() and served.is_relative_to(Path(get_upload_folder()).resolve())
    assert download["label"] == f"Download {written.name}" and note == NL["overview_figures_saved"].format(folder=literal(str(written.parent)))


def test_a_suppliers_file_that_excel_holds_open_says_so(tmp_path, monkeypatch):
    page, cases = page_of(tmp_path)
    orders(tmp_path, cases)
    st = asked(page, dict(CLOSED), *UNASKED)["state"]

    def held(*args, **kwargs):
        raise PermissionError("held")

    monkeypatch.setattr(supplier_figures, "write_table", held)
    note, download, st = handler(page, "overview_suppliers_saved")("nl", st, "", "", "all")
    assert note == NL["figures_file_failed"] and download["value"] is None and download["visible"] is False


def test_a_supplier_named_as_markup_is_text_in_the_figures(tmp_path):
    page, cases = page_of(tmp_path)
    orders(tmp_path, cases, supplier="<b>x</b>")
    shown = asked(page, dict(CLOSED), *UNASKED)
    assert "<b>x</b>" not in shown["table"] and "&lt;b&gt;x&lt;/b&gt;" in shown["table"]


def test_the_language_switch_draws_the_supplier_fold_again(tmp_path):
    page, cases = page_of(tmp_path)
    orders(tmp_path, cases)
    st = asked(page, dict(CLOSED), *UNASKED)["state"]
    st = handler(page, "overview_suppliers_saved")("nl", st, "", "", "all")[2]
    fold, from_day, to_day, supplier, show, save, note, download, table = handler(page, "overview_suppliers_relabel")("en", st)
    assert fold["label"] == "Figures per supplier" and (from_day["label"], to_day["label"], supplier["label"]) == ("From", "to", "Supplier")
    assert supplier["choices"][0] == ("all suppliers", "all") and "value" not in supplier and show["value"] == "Show"
    assert save["value"] == "Save for Excel" and note.startswith("Saved in the folder ") and download["label"].startswith("Download ")
    assert suppliers(table) == ["S01", "S02"] and EN["figures_sup:supplier"] in words(table)


def test_nothing_of_the_supplier_figures_stands_on_a_share_link_or_without_a_settings_file(tmp_path):
    for share, file in ((True, True), (False, False)):
        page = overview_page(tmp_path / f"{share}{file}", share=share, file=file)[0]
        assert not {getattr(block, "elem_id", None) for block in inside(tab_of(page))} & {"overview-suppliers", "overview-suppliers-fold"}
        assert not [f for f in page.fns.values() if getattr(f.fn, "__name__", "").startswith("overview_suppliers")]


def view_of(page, name: str) -> list:
    """What the view of a figure holds, in its order: the element ids of its parts, a row as the list of what it holds."""
    [fold] = [block for block in inside(tab_of(page)) if getattr(block, "elem_id", None) == f"overview-{name}-fold"]
    [column] = fold.children
    assert column.elem_classes == ["ia-ov-view"]                                                    # it holds the whole view, and nothing stands beside it
    found = []
    for part in column.children:
        held = [child for child in inside(part) if getattr(child, "elem_id", None)] if hasattr(part, "children") else []
        found.append(part.elem_id if held in ([], [part]) else [child.elem_id for child in held if child is not part])
    return found


def test_each_figure_is_a_view_with_its_title_the_save_button_the_answer_a_bar_and_the_table(tmp_path):
    page = page_of(tmp_path)[0]
    assert view_of(page, "activity") == ["overview-activity-head", "overview-activity-save", ["overview-activity-note", "overview-activity-download"],
                                         ["overview-activity-by", "overview-activity-more"], "overview-activity-table"]
    assert view_of(page, "suppliers") == [
        "overview-suppliers-head", "overview-suppliers-save", ["overview-suppliers-note", "overview-suppliers-download"],
        ["overview-suppliers-from", "overview-suppliers-to", "overview-suppliers-supplier", "overview-suppliers-show"], "overview-suppliers-table"]
    head = words(block_of(page, "overview-activity-head").value)                                      # both languages, the one of the page shown
    assert "Wat de assistent deed" in head and "What the assistant did" in head and "Zaken naar de week waarin ze binnenkwamen" in head
    head = words(block_of(page, "overview-suppliers-head").value)
    assert "Cijfers per leverancier" in head and "Figures per supplier" in head
    assert block_of(page, "overview-activity-save").value == block_of(page, "overview-suppliers-save").value == "Bewaren voor Excel"


def test_the_table_of_a_figure_scrolls_inside_itself_with_its_head_in_view(tmp_path):
    """Forty weeks scroll in the table and not on the page: the frame takes what the window leaves, and its head stays (the head of .ia-table)."""
    page, cases = page_of(tmp_path)
    weeks(cases, 15)
    orders(tmp_path, cases)
    for markup in (opened(page)[0], asked(page, dict(CLOSED), *UNASKED)["table"]):
        assert re.search(r'<div class="ia-fig-scroll" tabindex="0"[^>]*><table class="ia-table ia-fig-table[^"]*"><thead>', markup)
    frame = rule(look.OVERVIEW_CSS, ".ia-fig-scroll")
    assert (frame["overflow"], frame["min-height"], frame["grid-area"]) == ("auto", "0", "body")
    assert frame["margin"] == "0 -10px" and "5px 10px" == rule(look.FIGURES_CSS, ".ia-table.ia-fig-table td")["padding"]      # its words start under the title
    head = rule(look.PAGE_CSS, ".ia-table th")
    assert (head["position"], head["top"]) == ("sticky", "0")


def test_a_line_of_a_supplier_s_row_does_not_fold_in_two():
    """Two lines to an ordinary row: a column is as wide as its words, and the name of the supplier takes what is left. The fifth column is
    the exception: "Zonder aantal, niet geteld: 1" on one line pushed the last column out of view at 1280 pixels."""
    assert rule(look.FIGURES_CSS, ".ia-fig-line")["white-space"] == "nowrap"
    assert rule(look.FIGURES_CSS, ".ia-fig-sup td:nth-child(5) > .ia-fig-line")["white-space"] == "normal"
    assert supplier_figures.COLUMNS[4] == "prices"
    assert rule(look.FIGURES_CSS, ".ia-table.ia-fig-sup tbody th")["white-space"] == "normal"
